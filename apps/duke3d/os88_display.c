/*
 * os88_display.c - os8088 platform backend for Build Engine / Duke3D (SPEC.md 144)
 *
 * Implements Engine/src/display.h + 2-stack cooperative coroutine driver
 * os88_duke_main(uint32_t cmd) running inside kern_mega's SEG_FLAT32 / SEG_CALL32.
 *
 * Four output formats from Build's 320x200x8bpp framebuffer:
 *   - Fullscreen VGA Mode 13h (320x200x256 direct 6-bit DAC + A000:0 blit)
 *   - Windowed VESA 8bpp      (320x200x8bpp remapped into DAC 16..255)
 *   - Windowed VGA/EGA 4bpp   (320x200x4bpp 4x4 Bayer ordered dither)
 *   - Windowed 1bpp Herc/CGA  (320x200x1bpp 4x4 Bayer luminance dither)
 */
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>

#include "platform.h"
#include "build.h"
#include "display.h"
#include "engine.h"
#include "draw.h"
#include "cache.h"
#include "SDL.h"

#include "os88duke.h"

/* Upstream entry point (compiled with -Dmain=duke_main) */
int duke_main(int argc, char **argv);

/* Exit escape state in os88libc.c */
extern int       os88_setjmp(uint32_t *buf);
extern uint32_t *os88_exit_jmpbuf(void);
extern int       os88_exit_armed;
extern int       os88_exit_code;

/* Globals required by Engine/src/display.h and Game/src/ */
int32_t xres = 320, yres = 200, bytesperline = 320, imageSize = 64000, maxpages = 1;
uint8_t *screen = NULL, vesachecked = 1;
int32_t buffermode = 0, origbuffermode = 0, linearmode = 1;
uint8_t permanentupdate = 0, vgacompatible = 1;
uint8_t *frameplace = NULL, *frameoffset = NULL;
uint8_t lastPalette[768];

int screencapture(char *filename, uint8_t inverseit)
{
    (void)filename;
    (void)inverseit;
    return 0;
}

int32_t total_render_time = 1;
int32_t total_rendered_frames = 0;

static uint8_t     g_fb[320u * 200u];
static SDL_Surface g_sdl_surface = { 320, 200, g_fb };
SDL_Surface       *surface = &g_sdl_surface;

/* 64KB-aligned output staging buffer: lives inside ONE 64KB arena window */
static uint8_t stage_fb[65536] __attribute__((aligned(65536)));
static uint8_t stage_pal[768];

/* Active palette: 6-bit RGB (0..63) and 8-bit RGB (0..255) */
static uint8_t g_pal6[256][3];
static uint8_t g_pal8[256][3];
static uint8_t g_pal_changed = 1;
static uint8_t g_lut_valid   = 0;   /* bit (1 << fmt): that format's LUT matches g_pal8 */
static uint8_t g_last_fmt    = 0xFF;

static os88_sysinfo_t g_info;
static os88_input_t   g_in;
static os88_present_t g_pres;

static uint8_t g_cur_vid_kind = 0;
static uint8_t g_cur_vid_bpp  = 4;
static uint8_t g_in_fsx       = 0;
static uint8_t g_want_quit    = 0;

/* Coroutine state */
static uint32_t g_host_esp    = 0;
static uint32_t g_game_esp    = 0;
static int      g_in_coro     = 0;
static int      g_coro_started = 0;
static int      g_game_done   = 0;
static uint32_t g_slice_t0    = 0;

/* os8088's 16-color VGA palette */
static const uint8_t os88_pal16[16][3] = {
    { 0x00, 0x00, 0x00 }, { 0x00, 0x00, 0xAA }, { 0x00, 0xAA, 0x00 }, { 0x00, 0xAA, 0xAA },
    { 0xAA, 0x00, 0x00 }, { 0xAA, 0x00, 0xAA }, { 0xAA, 0x55, 0x00 }, { 0xAA, 0xAA, 0xAA },
    { 0x55, 0x55, 0x55 }, { 0x55, 0x55, 0xFF }, { 0x55, 0xFF, 0x55 }, { 0x55, 0xFF, 0xFF },
    { 0xFF, 0x55, 0x55 }, { 0xFF, 0x55, 0xFF }, { 0xFF, 0xFF, 0x55 }, { 0xFF, 0xFF, 0xFF }
};

static const int8_t bayer4[16] = {
    -15,  +1, -11,  +5,
     +9,  -7, +13,  -3,
     -9,  +7, -13,  +3,
    +15,  -1, +11,  -5
};

static uint8_t vga4_dith[256][16];
static uint8_t vesa8_lut[256];
static uint8_t mono_luma[256];

static uint8_t nearest_pal16(int r, int g, int b)
{
    if (r < 0) r = 0; else if (r > 255) r = 255;
    if (g < 0) g = 0; else if (g > 255) g = 255;
    if (b < 0) b = 0; else if (b > 255) b = 255;
    int best = 0;
    int best_d = 0x7FFFFFFF;
    for (int i = 0; i < 16; i++) {
        int dr = r - (int)os88_pal16[i][0];
        int dg = g - (int)os88_pal16[i][1];
        int db = b - (int)os88_pal16[i][2];
        int d = dr * dr * 3 + dg * dg * 6 + db * db * 2;
        if (d < best_d) {
            best_d = d;
            best = i;
        }
    }
    return (uint8_t)best;
}

/* Rebuild only the table the presented format reads; VGA13 needs none */
static void rebuild_palette_luts(uint8_t fmt)
{
    g_lut_valid |= (uint8_t)(1u << fmt);
    if (fmt == OS88_FMT_MONO1) {
        for (int i = 0; i < 256; i++) {
            int r = g_pal8[i][0];
            int g = g_pal8[i][1];
            int b = g_pal8[i][2];
            mono_luma[i] = (uint8_t)((r * 77 + g * 150 + b * 29) >> 8);
        }
        return;
    }
    if (fmt == OS88_FMT_VGA4) {
        for (int i = 0; i < 256; i++) {
            int r = g_pal8[i][0];
            int g = g_pal8[i][1];
            int b = g_pal8[i][2];
            for (int m = 0; m < 16; m++) {
                int off = (int)bayer4[m] * 3;
                vga4_dith[i][m] = nearest_pal16(r + off, g + off, b + off);
            }
        }
        return;
    }
    if (fmt != OS88_FMT_VESA8)
        return;

    for (int i = 0; i < 240; i++) {
        stage_pal[i * 3 + 0] = g_pal8[i][0];
        stage_pal[i * 3 + 1] = g_pal8[i][1];
        stage_pal[i * 3 + 2] = g_pal8[i][2];
        vesa8_lut[i] = (uint8_t)(i + 16);
    }
    for (int i = 240; i < 256; i++) {
        int r = g_pal8[i][0], g = g_pal8[i][1], b = g_pal8[i][2];
        int best = 0, best_d = 0x7FFFFFFF;
        for (int j = 0; j < 240; j++) {
            int dr = r - (int)g_pal8[j][0];
            int dg = g - (int)g_pal8[j][1];
            int db = b - (int)g_pal8[j][2];
            int d = dr * dr + dg * dg + db * db;
            if (d < best_d) { best_d = d; best = j; }
        }
        vesa8_lut[i] = (uint8_t)(best + 16);
    }
}

/* --- Keyboard & Mouse ------------------------------------------------------ */
static uint8_t prev_kmap[16];
static uint8_t lastkey = 0;
static int16_t mouse_rel_x = 0;
static int16_t mouse_rel_y = 0;
static int16_t mouse_buttons = 0;
static int     g_grab_input = 1;

static int is_ext_scancode(int sc)
{
    switch (sc) {
    case 0x47: case 0x48: case 0x49:
    case 0x4B: case 0x4D:
    case 0x4F: case 0x50: case 0x51:
    case 0x52: case 0x53:
        return 1;
    default:
        return 0;
    }
}

uint8_t _readlastkeyhit(void)
{
    return lastkey;
}

static void emit_scancode(uint8_t raw)
{
    lastkey = raw;
    keyhandler();
}

static void poll_host_input(void)
{
    os88_hostcall(HC_POLL_INPUT, (uint32_t)(uintptr_t)&g_in, 0, 0);

    g_cur_vid_kind = g_in.vid_kind;
    g_cur_vid_bpp  = g_in.vid_bpp;
    uint8_t now_fsx = (g_in.flags & OS88_IN_FSX) ? 1 : 0;
    if (now_fsx != g_in_fsx || (g_in.flags & OS88_IN_MODECHG)) {
        g_in_fsx = now_fsx;
        g_last_fmt = 0xFF;
    }
    if (g_in.flags & OS88_IN_QUIT) {
        g_want_quit = 1;
    }
    if (g_in.flags & OS88_IN_PAUSE_TOG) {
        emit_scancode(0x59);
        emit_scancode(0x59 | 0x80u);
    }

    int active = (g_in.flags & (OS88_IN_FOCUSED | OS88_IN_FSX)) != 0;
    int alt_down = active && ((g_in.keymap[0x38 >> 3] >> (0x38 & 7)) & 1);

    for (int sc = 1; sc < 128; sc++) {
        uint8_t cur = active ? ((g_in.keymap[sc >> 3] >> (sc & 7)) & 1u) : 0u;
        if (alt_down && sc == 0x1C) cur = 0; /* Alt+Enter reserved for OS FSX toggle */
        uint8_t prv = (prev_kmap[sc >> 3] >> (sc & 7)) & 1u;
        if (cur != prv) {
            if (cur) prev_kmap[sc >> 3] |= (uint8_t)(1u << (sc & 7));
            else     prev_kmap[sc >> 3] &= (uint8_t)~(1u << (sc & 7));
            if (is_ext_scancode(sc))
                emit_scancode(0xE0);
            emit_scancode((uint8_t)(cur ? sc : (sc | 0x80)));
        }
    }

    if (g_in_fsx) {
        mouse_rel_x += g_in.mouse_dx;
        mouse_rel_y += g_in.mouse_dy;
        /* os8088 mouse_btn: bit 0 left, bit 1 right -> Build: bit 0 left, bit 1 right */
        mouse_buttons = (int16_t)(g_in.mouse_btn & 3);
    } else {
        mouse_buttons = 0;
    }
}

void initkeys(void)
{
    memset(prev_kmap, 0, sizeof(prev_kmap));
    lastkey = 0;
}

void uninitkeys(void)
{
}

int setupmouse(void)
{
    mouse_rel_x = mouse_rel_y = 0;
    mouse_buttons = 0;
    moustat = 1;
    return 1;
}

void readmousexy(short *x, short *y)
{
    if (x) *x = (short)(mouse_rel_x << 2);
    if (y) *y = (short)(mouse_rel_y << 2);
    mouse_rel_x = 0;
    mouse_rel_y = 0;
}

void readmousebstatus(short *bstatus)
{
    if (bstatus) *bstatus = mouse_buttons;
}

/* --- Timer (120 Hz driven by pit_now via HC_AUDIO_POLL) -------------------- */
static uint32_t g_timer_hz   = 0;
static uint32_t g_pit_last   = 0;
static uint64_t g_pit_acc    = 0;
static void (*g_user_timercb)(void) = NULL;

void (*installusertimercallback(void (*callback)(void)))(void)
{
    void (*old)(void) = g_user_timercb;
    g_user_timercb = callback;
    return old;
}

int inittimer(int tickspersecond)
{
    if (g_timer_hz) return 0;
    g_timer_hz = (tickspersecond > 0) ? (uint32_t)tickspersecond : 120u;
    g_pit_last = os88_hostcall(HC_AUDIO_POLL, 0, 0, 0);
    g_pit_acc  = 0;
    g_user_timercb = NULL;
    return 0;
}

void uninittimer(void)
{
    g_timer_hz = 0;
    g_user_timercb = NULL;
}

int gettimerfreq(void)
{
    return (int)g_timer_hz;
}

void sampletimer(void)
{
    if (!g_timer_hz) return;
    os88_audio_poll();
    uint32_t now = os88_hostcall(HC_AUDIO_POLL, 0, 0, 0);
    uint32_t dt  = now - g_pit_last;
    g_pit_last = now;
    /* Cap single jump at 250 ms so pausing in menus doesn't cause huge catch-up */
    if (dt > OS88_PIT_HZ / 4u) dt = OS88_PIT_HZ / 4u;
    g_pit_acc += (uint64_t)dt * (uint64_t)g_timer_hz;
    uint32_t n = (uint32_t)(g_pit_acc / OS88_PIT_HZ);
    if (n > 0) {
        g_pit_acc -= (uint64_t)n * OS88_PIT_HZ;
        totalclock += (int32_t)n;
        if (g_user_timercb) {
            for (uint32_t i = 0; i < n; i++)
                g_user_timercb();
        }
    }
}

uint32_t getticks(void)
{
    os88_audio_poll();
    return os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
}

/* --- Frame presentation ---------------------------------------------------- */
static void present_frame(void)
{
    int need_pal = g_pal_changed;
    g_pal_changed = 0;

    uint8_t fmt;
    if (g_in_fsx) {
        fmt = OS88_FMT_VGA13;
    } else if (g_cur_vid_kind == 4 && g_cur_vid_bpp == 8) {
        fmt = OS88_FMT_VESA8;
    } else if (g_cur_vid_bpp == 1) {
        fmt = OS88_FMT_MONO1;
    } else {
        fmt = OS88_FMT_VGA4;
    }
    if (!(g_lut_valid & (1u << fmt)))
        rebuild_palette_luts(fmt);

    int pal_dirty = need_pal || (fmt != g_last_fmt);
    g_last_fmt = fmt;

    const uint8_t *src = g_fb;

    if (fmt == OS88_FMT_VGA13) {
        memcpy(stage_fb, src, 320u * 200u);
        if (pal_dirty) {
            for (int i = 0; i < 256; i++) {
                stage_pal[i * 3 + 0] = g_pal6[i][0];
                stage_pal[i * 3 + 1] = g_pal6[i][1];
                stage_pal[i * 3 + 2] = g_pal6[i][2];
            }
        }
    } else if (fmt == OS88_FMT_VESA8) {
        const uint8_t *lut = vesa8_lut;
        uint8_t *dst = stage_fb;
        for (int i = 0; i < 320 * 200; i++)
            dst[i] = lut[src[i]];
        if (pal_dirty) {
            for (int i = 0; i < 240; i++) {
                stage_pal[i * 3 + 0] = g_pal8[i][0];
                stage_pal[i * 3 + 1] = g_pal8[i][1];
                stage_pal[i * 3 + 2] = g_pal8[i][2];
            }
        }
    } else if (fmt == OS88_FMT_VGA4) {
        uint8_t *dst = stage_fb;
        for (int y = 0; y < 200; y++) {
            int row_m = (y & 3) << 2;
            const uint8_t *srow = src + y * 320;
            if ((y & 63) == 63) os88_audio_poll();
            for (int x = 0; x < 320; x += 2) {
                uint8_t p0 = vga4_dith[srow[x]][row_m + (x & 3)];
                uint8_t p1 = vga4_dith[srow[x + 1]][row_m + ((x + 1) & 3)];
                *dst++ = (uint8_t)((p0 << 4) | p1);
            }
        }
    } else {
        uint8_t *dst = stage_fb;
        for (int y = 0; y < 200; y++) {
            int row_m = (y & 3) << 2;
            const uint8_t *srow = src + y * 320;
            if ((y & 63) == 63) os88_audio_poll();
            for (int x = 0; x < 320; x += 8) {
                uint8_t b = 0;
                for (int k = 0; k < 8; k++) {
                    int thr = 128 + ((int)bayer4[row_m + ((x + k) & 3)] * 7);
                    if ((int)mono_luma[srow[x + k]] >= thr)
                        b |= (uint8_t)(0x80u >> k);
                }
                *dst++ = b;
            }
        }
    }

    g_pres.fb_ptr    = (uint32_t)(uintptr_t)stage_fb;
    g_pres.pal_ptr   = (uint32_t)(uintptr_t)stage_pal;
    g_pres.fmt       = fmt;
    g_pres.pal_dirty = (uint8_t)pal_dirty;
    os88_hostcall(HC_PRESENT, (uint32_t)(uintptr_t)&g_pres, 0, 0);
}

/* --- Build display.h API --------------------------------------------------- */
static int g_plat_inited = 0;

void _platform_init(int argc, char **argv, const char *title, const char *iconName)
{
    (void)iconName;
    if (!g_plat_inited) {
        g_plat_inited = 1;
        _argc = argc;
        _argv = argv;
        memset(g_fb, 0, sizeof(g_fb));
        memset(prev_kmap, 0, sizeof(prev_kmap));
        os88_set_startup_yielding(0);
    }
    if (title)
        os88_hostcall(HC_SET_TITLE, (uint32_t)(uintptr_t)title, 0, 0);
}

void getvalidvesamodes(void)
{
    validmodecnt = 1;
    vidoption = 1;
    validmode[0] = 0;
    validmodexdim[0] = 320;
    validmodeydim[0] = 200;
}

int32_t _setgamemode(uint8_t davidoption, int32_t daxdim, int32_t daydim)
{
    (void)davidoption;
    if (daxdim != 320 || daydim != 200)
        return -1;

    getvalidvesamodes();
    setupmouse();

    xdim = xres = 320;
    ydim = yres = 200;
    bytesperline = 320;
    vesachecked = 1;
    vgacompatible = 1;
    linearmode = 1;
    qsetmode = 200;
    activepage = visualpage = 0;
    frameoffset = frameplace = g_fb;

    if (horizlookup)  { free(horizlookup);  horizlookup = NULL; }
    if (horizlookup2) { free(horizlookup2); horizlookup2 = NULL; }
    horizlookup  = (int32_t *)malloc(ydim * 4 * sizeof(int32_t));
    horizlookup2 = (int32_t *)malloc(ydim * 4 * sizeof(int32_t));

    for (int i = 0, j = 0; i <= ydim; i++, j += bytesperline)
        ylookup[i] = j;

    horizycent = (ydim * 4) >> 1;
    oxyaspect = oxdimen = oviewingrange = -1;
    setBytesPerLine(bytesperline);
    setview(0L, 0L, xdim - 1, ydim - 1);
    setbrightness(curbrightness, palette);
    if (searchx < 0) {
        searchx = halfxdimen;
        searchy = ydimen >> 1;
    }
    return 0;
}

int VBE_setPalette(uint8_t *palettebuffer)
{
    /* Build passes 256 * 4-byte BGRX entries in 0..63 VGA DAC range */
    for (int i = 0; i < 256; i++) {
        uint8_t b = palettebuffer[i * 4 + 0] & 63u;
        uint8_t g = palettebuffer[i * 4 + 1] & 63u;
        uint8_t r = palettebuffer[i * 4 + 2] & 63u;
        g_pal6[i][0] = r;
        g_pal6[i][1] = g;
        g_pal6[i][2] = b;
        g_pal8[i][0] = (uint8_t)((r << 2) | (r >> 4));
        g_pal8[i][1] = (uint8_t)((g << 2) | (g >> 4));
        g_pal8[i][2] = (uint8_t)((b << 2) | (b >> 4));
    }
    g_pal_changed = 1;
    g_lut_valid = 0;
    return 1;
}

int VBE_getPalette(int32_t start, int32_t num, uint8_t *palettebuffer)
{
    for (int i = 0; i < num; i++) {
        int idx = start + i;
        if (idx < 0 || idx >= 256) continue;
        palettebuffer[i * 4 + 0] = g_pal6[idx][2];
        palettebuffer[i * 4 + 1] = g_pal6[idx][1];
        palettebuffer[i * 4 + 2] = g_pal6[idx][0];
        palettebuffer[i * 4 + 3] = 0;
    }
    return 1;
}

void _handle_events(void)
{
    sampletimer();
    os88_audio_poll();
    poll_host_input();
    if (g_want_quit) {
        os88_duke_yield();
        return;
    }
    if (!g_in_fsx) {
        uint32_t now = os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
        if (now - g_slice_t0 >= 25u) {
            os88_duke_yield();
            g_slice_t0 = os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
        }
    }
}

void _nextpage(void)
{
    sampletimer();
    os88_audio_poll();
    poll_host_input();
    present_frame();
    if (total_rendered_frames == 0)
        os88_log("os88_display: first frame\n");
    total_rendered_frames++;
    os88_duke_yield();
}

void _updateScreenRect(int32_t x, int32_t y, int32_t w, int32_t h)
{
    (void)x; (void)y; (void)w; (void)h;
    present_frame();
}

void _idle(void)
{
    sampletimer();
    os88_audio_poll();
    poll_host_input();
    os88_duke_yield();
}

void *_getVideoBase(void)
{
    return g_fb;
}

void _uninitengine(void)
{
}

void setvmode(int mode) { (void)mode; }
uint8_t readpixel(uint8_t *location) { return *location; }
void drawpixel(uint8_t *location, uint8_t pixel) { *location = pixel; }
static uint8_t g_col16 = 0;
void setcolor16(uint8_t color) { g_col16 = color; }
void drawpixel16(int32_t offset)
{
    if (offset >= 0 && offset < (int32_t)sizeof(g_fb))
        g_fb[offset] = g_col16;
}
void fillscreen16(int32_t input1, int32_t input2, int32_t input3)
{
    (void)input1; (void)input3;
    memset(g_fb, input2 & 0xFF, sizeof(g_fb));
}
void clear2dscreen(void)
{
    memset(g_fb, 0, sizeof(g_fb));
}
void drawline16(int32_t XStart, int32_t YStart, int32_t XEnd, int32_t YEnd, uint8_t Color)
{
    (void)XStart; (void)YStart; (void)XEnd; (void)YEnd; (void)Color;
}

void _joystick_init(void) {}
void _joystick_deinit(void) {}
int  _joystick_update(void) { return 0; }
int  _joystick_axis(int axis) { (void)axis; return 0; }
int  _joystick_hat(int hat) { (void)hat; return -1; }
int  _joystick_button(int button) { (void)button; return 0; }

/* SDL compatibility stubs */
SDL_GrabMode SDL_WM_GrabInput(SDL_GrabMode mode)
{
    if (mode != SDL_GRAB_QUERY)
        g_grab_input = (mode == SDL_GRAB_ON) ? 1 : 0;
    return g_grab_input ? SDL_GRAB_ON : SDL_GRAB_OFF;
}
int SDL_ShowCursor(int toggle) { return toggle ? 1 : 0; }
void SDL_QuitSubSystem(Uint32 flags) { (void)flags; }
void SDL_Quit(void) {}

/* --- Coroutine driver & SEG_CALL32 entry point ----------------------------- */
static char *g_argv[4];

void os88_duke_yield(void)
{
    if (!g_in_coro) return;
    g_in_coro = 0;
    os88_coro_swap(&g_game_esp, g_host_esp);
    g_in_coro = 1;
}

static void duke_coro_entry(void)
{
    g_in_coro = 1;
    int argc = 0;
    g_argv[argc++] = "duke3d";
    g_argv[argc]   = NULL;
    duke_main(argc, g_argv);
    g_game_done = 1;
    g_want_quit = 1;
    os88_duke_yield();
    for (;;) {}
}

static void coro_start(uint32_t stack_top)
{
    uint32_t *sp = (uint32_t *)(uintptr_t)stack_top;
    *--sp = (uint32_t)(uintptr_t)duke_coro_entry; /* ret EIP */
    *--sp = 0; /* ebp */
    *--sp = 0; /* edi */
    *--sp = 0; /* esi */
    *--sp = 0; /* ebx */
    g_game_esp = (uint32_t)(uintptr_t)sp;
    g_coro_started = 1;
}

static void coro_resume(void)
{
    if (g_game_done || g_want_quit) return;
    g_slice_t0 = os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
    g_in_coro = 1;
    os88_coro_swap(&g_host_esp, g_game_esp);
    g_in_coro = 0;
}

static uint32_t run_cmd(uint32_t cmd)
{
    if (cmd == DUKE_CMD_INIT) {
        if (g_coro_started) return 0;
        os88_hostcall(HC_GET_INFO, (uint32_t)(uintptr_t)&g_info, 0, 0);
        g_cur_vid_kind = g_info.vid_kind;
        g_cur_vid_bpp  = g_info.vid_bpp;
        g_in_fsx       = g_info.in_fsx;
        g_want_quit    = 0;

        /* Reserve 192KB below host stack for game coroutine stack */
        uint32_t game_stack_top = (g_info.stack_bottom - 16u) & ~15u;
        uint32_t heap_end       = g_info.stack_bottom - (192u * 1024u);
        os88_libc_init(g_info.bss_end, heap_end);
        os88_float_init(g_info.has_x87);
        os88_set_startup_yielding(1);

        coro_start(game_stack_top);
        coro_resume();
        return g_want_quit ? 2u : 0u;
    }

    if (!g_coro_started) return 1u;

    if (cmd == DUKE_CMD_STEP) {
        poll_host_input();
        if (g_want_quit || g_game_done) return 2u;
        coro_resume();
        return (g_want_quit || g_game_done) ? 2u : 0u;
    }

    if (cmd == DUKE_CMD_FSX_LOOP) {
        g_in_fsx = 1;
        g_last_fmt = 0xFF;
        present_frame();
        while (!g_want_quit && !g_game_done) {
            poll_host_input();
            if (!g_in_fsx || g_want_quit || g_game_done) break;
            coro_resume();
        }
        g_last_fmt = 0xFF;
        if (!g_want_quit && !g_game_done) {
            g_in_fsx = 0;
            present_frame();
        }
        return (g_want_quit || g_game_done) ? 2u : 0u;
    }

    return 0;
}

uint32_t os88_duke_main(uint32_t cmd)
{
    if (os88_setjmp(os88_exit_jmpbuf()) != 0) {
        os88_exit_armed = 0;
        g_in_coro = 0;
        g_game_done = 1;
        return 0x80000000u | (uint32_t)(os88_exit_code & 0xFF);
    }
    os88_exit_armed = 1;
    uint32_t res = run_cmd(cmd);
    os88_exit_armed = 0;
    return res;
}
