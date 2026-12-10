/*
 * dg_os88.c - os8088 platform backend for doomgeneric (SPEC.md 141)
 *
 * Runs as native 32-bit flat i386 code inside kern_mega's SEG_FLAT32 /
 * SEG_CALL32 environment (SPEC.md 50.6.11). Implements DG_Init, DG_DrawFrame,
 * DG_SleepMs, DG_GetTicksMs, DG_GetKey, DG_SetWindowTitle, and the entry point
 * os88_doom_main(uint32_t cmd).
 *
 * Supports four output formats from DOOM's native 320x200x8bpp CMAP256 buffer:
 *   - Fullscreen VGA Mode 13h (320x200x256 direct hardware DAC + A000:0 blit)
 *   - Windowed VESA 8bpp      (320x200x8bpp remapped into DAC 16..255)
 *   - Windowed VGA/EGA 4bpp   (320x200x4bpp 4x4 Bayer ordered dither to os8088's 16 colors)
 *   - Windowed 1bpp Herc/CGA  (320x200x1bpp 4x4 Bayer luminance dither)
 */
#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>

#include "doomgeneric.h"
#include "doomkeys.h"
#include "d_event.h"
#include "i_video.h"

#include "os88doom.h"

/* Exported by i_video.c under -DCMAP256 */
extern boolean palette_changed;
extern struct color colors[256];

/* Exit escape state in os88libc.c */
extern int       os88_setjmp(uint32_t *buf);
extern uint32_t *os88_exit_jmpbuf(void);
extern int       os88_exit_armed;
extern int       os88_exit_code;

/* 64KB-aligned output staging buffer: lives inside ONE 64KB arena window */
static uint8_t stage_fb[65536] __attribute__((aligned(65536)));
static uint8_t stage_pal[768];

static os88_sysinfo_t g_info;
static os88_input_t   g_in;
static os88_present_t g_pres;

static uint8_t  g_cur_vid_kind = 0;
static uint8_t  g_cur_vid_bpp  = 4;
static uint8_t  g_in_fsx       = 0;
static uint8_t  g_want_quit    = 0;
static uint8_t  g_pal_valid    = 0;
static uint8_t  g_last_fmt     = 0xFF;

/* os8088's 16-color VGA palette (matches apps/os88rgb.inc rgb_pal8088) */
static const uint8_t os88_pal16[16][3] = {
    { 0x00, 0x00, 0x00 }, { 0x00, 0x00, 0xAA }, { 0x00, 0xAA, 0x00 }, { 0x00, 0xAA, 0xAA },
    { 0xAA, 0x00, 0x00 }, { 0xAA, 0x00, 0xAA }, { 0xAA, 0x55, 0x00 }, { 0xAA, 0xAA, 0xAA },
    { 0x55, 0x55, 0x55 }, { 0x55, 0x55, 0xFF }, { 0x55, 0xFF, 0x55 }, { 0x55, 0xFF, 0xFF },
    { 0xFF, 0x55, 0x55 }, { 0xFF, 0x55, 0xFF }, { 0xFF, 0xFF, 0x55 }, { 0xFF, 0xFF, 0xFF }
};

/* 4x4 Bayer threshold matrix centered around 0 (-15..+15, scaled for RGB) */
static const int8_t bayer4[16] = {
    -15,  +1, -11,  +5,
     +9,  -7, +13,  -3,
     -9,  +7, -13,  +3,
    +15,  -1, +11,  -5
};

/* Precomputed LUTs rebuilt only when DOOM updates PLAYPAL */
static uint8_t vga4_dith[256][16];  /* [doom_idx][(y&3)*4 + (x&3)] -> 0..15 */
static uint8_t vesa8_lut[256];      /* doom_idx -> DAC 16..255 */
static uint8_t mono_luma[256];      /* doom_idx -> 0..255 luminance */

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
        /* Weighted perceptual RGB distance */
        int d = dr * dr * 3 + dg * dg * 6 + db * db * 2;
        if (d < best_d) {
            best_d = d;
            best = i;
        }
    }
    return (uint8_t)best;
}

static void rebuild_palette_luts(void)
{
    /* 1. VGA 4bpp 4x4 Bayer ordered dither LUT + 1bpp luma */
    for (int i = 0; i < 256; i++) {
        int r = colors[i].r;
        int g = colors[i].g;
        int b = colors[i].b;
        mono_luma[i] = (uint8_t)((r * 77 + g * 150 + b * 29) >> 8);
        for (int m = 0; m < 16; m++) {
            int off = (int)bayer4[m] * 3;  /* +/- 45 RGB dither spread */
            vga4_dith[i][m] = nearest_pal16(r + off, g + off, b + off);
        }
    }

    /* 2. VESA 8bpp: pack 240 entries into DAC 16..255, keeping desktop 0..15.
     * Map DOOM indices 0..239 -> DAC 16..255 directly, and remap 240..255 to
     * nearest entry in 0..239 (or 0..15 if identical). */
    for (int i = 0; i < 240; i++) {
        stage_pal[i * 3 + 0] = colors[i].r;
        stage_pal[i * 3 + 1] = colors[i].g;
        stage_pal[i * 3 + 2] = colors[i].b;
        vesa8_lut[i] = (uint8_t)(i + 16);
    }
    for (int i = 240; i < 256; i++) {
        int r = colors[i].r, g = colors[i].g, b = colors[i].b;
        int best = 0, best_d = 0x7FFFFFFF;
        for (int j = 0; j < 240; j++) {
            int dr = r - (int)colors[j].r;
            int dg = g - (int)colors[j].g;
            int db = b - (int)colors[j].b;
            int d = dr * dr + dg * dg + db * db;
            if (d < best_d) { best_d = d; best = j; }
        }
        vesa8_lut[i] = (uint8_t)(best + 16);
    }
    g_pal_valid = 1;
}

/* --- Keyboard & Mouse event queue ------------------------------------------ */
#define KEYQ_SIZE 64
static uint16_t keyq[KEYQ_SIZE];  /* bit 8 = pressed, bits 0..7 = doom key */
static uint8_t  keyq_head = 0;
static uint8_t  keyq_tail = 0;
static uint8_t  prev_kmap[16];
static uint8_t  prev_mbtn = 0;

static void keyq_push(int pressed, uint8_t dkey)
{
    if (dkey == 0) return;
    uint8_t next = (uint8_t)((keyq_tail + 1) & (KEYQ_SIZE - 1));
    if (next == keyq_head) return;
    keyq[keyq_tail] = (uint16_t)((pressed ? 0x100u : 0u) | dkey);
    keyq_tail = next;
}

/* XT Set-1 make scancode (0x00..0x7F) -> DOOM keycode */
static const uint8_t scancode_to_doom[128] = {
    /* 0x00 */ 0, KEY_ESCAPE, '1', '2', '3', '4', '5', '6',
    /* 0x08 */ '7', '8', '9', '0', KEY_MINUS, KEY_EQUALS, KEY_BACKSPACE, KEY_TAB,
    /* 0x10 */ 'q', 'w', 'e', 'r', 't', 'y', 'u', 'i',
    /* 0x18 */ 'o', 'p', '[', ']', KEY_ENTER, KEY_FIRE, 'a', 's',
    /* 0x20 */ 'd', 'f', 'g', 'h', 'j', 'k', 'l', ';',
    /* 0x28 */ '\'', '`', KEY_RSHIFT, '\\', 'z', 'x', 'c', 'v',
    /* 0x30 */ 'b', 'n', 'm', ',', '.', '/', KEY_RSHIFT, KEYP_MULTIPLY,
    /* 0x38 */ KEY_LALT, KEY_USE, 0, KEY_F1, KEY_F2, KEY_F3, KEY_F4, KEY_F5,
    /* 0x40 */ KEY_F6, KEY_F7, KEY_F8, KEY_F9, KEY_F10, 0, 0, KEY_HOME,
    /* 0x48 */ KEY_UPARROW, KEY_PGUP, KEY_MINUS, KEY_LEFTARROW, '5', KEY_RIGHTARROW, KEY_EQUALS, KEY_END,
    /* 0x50 */ KEY_DOWNARROW, KEY_PGDN, KEY_INS, KEY_DEL, 0, 0, 0, KEY_F11,
    /* 0x58 */ KEY_F12, 0, 0, 0, 0, 0, 0, 0,
    /* 0x60 */ 0, 0, 0, 0, 0, 0, 0, 0,
    /* 0x68 */ 0, 0, 0, 0, 0, 0, 0, 0,
    /* 0x70 */ 0, 0, 0, 0, 0, 0, 0, 0,
    /* 0x78 */ 0, 0, 0, 0, 0, 0, 0, 0
};

static void poll_host_input(void)
{
    os88_hostcall(HC_POLL_INPUT, (uint32_t)(uintptr_t)&g_in, 0, 0);

    g_cur_vid_kind = g_in.vid_kind;
    g_cur_vid_bpp  = g_in.vid_bpp;
    uint8_t now_fsx = (g_in.flags & OS88_IN_FSX) ? 1 : 0;
    if (now_fsx != g_in_fsx || (g_in.flags & OS88_IN_MODECHG)) {
        g_in_fsx = now_fsx;
        g_last_fmt = 0xFF; /* force palette reload on next present */
    }
    if (g_in.flags & OS88_IN_QUIT) {
        g_want_quit = 1;
    }
    if (g_in.flags & OS88_IN_PAUSE_TOG) {
        keyq_push(1, KEY_PAUSE);
        keyq_push(0, KEY_PAUSE);
    }

    /* Mask out keyboard when windowed and not focused; release any held keys */
    int active = (g_in.flags & (OS88_IN_FOCUSED | OS88_IN_FSX)) != 0;
    int alt_down = active && ((g_in.keymap[0x38 >> 3] >> (0x38 & 7)) & 1);

    for (int sc = 1; sc < 128; sc++) {
        uint8_t cur = active ? ((g_in.keymap[sc >> 3] >> (sc & 7)) & 1u) : 0u;
        /* Never forward Alt+Enter into DOOM (that is the fullscreen toggle) */
        if (alt_down && sc == 0x1C) cur = 0;
        uint8_t prv = (prev_kmap[sc >> 3] >> (sc & 7)) & 1u;
        if (cur != prv) {
            if (cur) prev_kmap[sc >> 3] |= (uint8_t)(1u << (sc & 7));
            else     prev_kmap[sc >> 3] &= (uint8_t)~(1u << (sc & 7));
            uint8_t dk = scancode_to_doom[sc];
            if (dk) keyq_push((int)cur, dk);
        }
    }

    /* Mouse events (in fullscreen or when host reports relative motion) */
    if (g_in_fsx && (g_in.mouse_dx != 0 || g_in.mouse_dy != 0 || g_in.mouse_btn != prev_mbtn)) {
        event_t ev;
        ev.type  = ev_mouse;
        ev.data1 = g_in.mouse_btn & 3;
        ev.data2 = (int)g_in.mouse_dx * 8;
        ev.data3 = -(int)g_in.mouse_dy * 8;
        D_PostEvent(&ev);
        prev_mbtn = g_in.mouse_btn;
    }
}

/* --- doomgeneric platform callbacks ---------------------------------------- */
void DG_Init(void)
{
    memset(prev_kmap, 0, sizeof(prev_kmap));
    keyq_head = keyq_tail = 0;
    g_pal_valid = 0;
    g_last_fmt = 0xFF;
}

void DG_DrawFrame(void)
{
    if (!DG_ScreenBuffer) return;

    int need_pal = palette_changed || !g_pal_valid;
    if (need_pal) {
        rebuild_palette_luts();
        palette_changed = false;
    }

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

    int pal_dirty = need_pal || (fmt != g_last_fmt);
    g_last_fmt = fmt;

    const uint8_t *src = (const uint8_t *)DG_ScreenBuffer;

    if (fmt == OS88_FMT_VGA13) {
        /* 320x200x8bpp raw indices + 6-bit VGA DAC triples */
        memcpy(stage_fb, src, 320u * 200u);
        if (pal_dirty) {
            for (int i = 0; i < 256; i++) {
                stage_pal[i * 3 + 0] = (uint8_t)(colors[i].r >> 2);
                stage_pal[i * 3 + 1] = (uint8_t)(colors[i].g >> 2);
                stage_pal[i * 3 + 2] = (uint8_t)(colors[i].b >> 2);
            }
        }
    } else if (fmt == OS88_FMT_VESA8) {
        /* 320x200x8bpp remapped into DAC 16..255 (keeping desktop 0..15) */
        const uint8_t *lut = vesa8_lut;
        uint8_t *dst = stage_fb;
        for (int i = 0; i < 320 * 200; i++) {
            dst[i] = lut[src[i]];
        }
        if (pal_dirty) {
            for (int i = 0; i < 240; i++) {
                stage_pal[i * 3 + 0] = colors[i].r;
                stage_pal[i * 3 + 1] = colors[i].g;
                stage_pal[i * 3 + 2] = colors[i].b;
            }
        }
    } else if (fmt == OS88_FMT_VGA4) {
        /* 320x200x4bpp packed nibbles (high nibble = even x, low nibble = odd x) */
        uint8_t *dst = stage_fb;
        for (int y = 0; y < 200; y++) {
            int row_m = (y & 3) << 2;
            const uint8_t *srow = src + y * 320;
            if ((y & 63) == 63) os88_audio_poll();  /* SPEC.md 141.6.4 */
            for (int x = 0; x < 320; x += 2) {
                uint8_t p0 = vga4_dith[srow[x]][row_m + (x & 3)];
                uint8_t p1 = vga4_dith[srow[x + 1]][row_m + ((x + 1) & 3)];
                *dst++ = (uint8_t)((p0 << 4) | p1);
            }
        }
    } else {
        /* 320x200x1bpp MSB-first Bayer luminance dither (40 bytes/row) */
        uint8_t *dst = stage_fb;
        for (int y = 0; y < 200; y++) {
            int row_m = (y & 3) << 2;
            const uint8_t *srow = src + y * 320;
            if ((y & 63) == 63) os88_audio_poll();  /* SPEC.md 141.6.4 */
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

void DG_SleepMs(uint32_t ms)
{
    os88_hostcall(HC_YIELD, ms, 0, 0);
    os88_audio_poll();              /* TryRunTics' wait feeds the sound (141.6.4) */
}

uint32_t DG_GetTicksMs(void)
{
    os88_audio_poll();              /* the game loop's clock reads (141.6.4) */
    return os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
}

int DG_GetKey(int *pressed, unsigned char *doomKey)
{
    if (keyq_head == keyq_tail) return 0;
    uint16_t ev = keyq[keyq_head];
    keyq_head = (uint8_t)((keyq_head + 1) & (KEYQ_SIZE - 1));
    *pressed = (ev & 0x100u) ? 1 : 0;
    *doomKey = (unsigned char)(ev & 0xFFu);
    return 1;
}

void DG_SetWindowTitle(const char *title)
{
    if (title)
        os88_hostcall(HC_SET_TITLE, (uint32_t)(uintptr_t)title, 0, 0);
}

/* --- Main entry point called by DOOM.O88 via SEG_CALL32 -------------------- */
static int g_initialized = 0;
static char g_mb_str[8];
static char *g_argv[6];

static uint32_t run_cmd(uint32_t cmd)
{
    if (cmd == DOOM_CMD_INIT) {
        if (g_initialized) return 0;
        os88_hostcall(HC_GET_INFO, (uint32_t)(uintptr_t)&g_info, 0, 0);
        g_cur_vid_kind = g_info.vid_kind;
        g_cur_vid_bpp  = g_info.vid_bpp;
        g_in_fsx       = g_info.in_fsx;
        g_want_quit    = 0;

        os88_libc_init(g_info.bss_end, g_info.stack_bottom);
        os88_float_init(g_info.has_x87);    /* before M_LoadDefaults' atof */

        /* Choose DOOM zone heap size (in MiB), leaving ~1 MiB for malloc/buffers */
        uint32_t avail = (g_info.stack_bottom > g_info.bss_end)
                       ? (g_info.stack_bottom - g_info.bss_end) : 0;
        uint32_t mb = avail / (1024u * 1024u);
        if (mb > 2) mb -= 1;
        if (mb > 6) mb = 6;
        if (mb < 2) mb = 2;
        snprintf(g_mb_str, sizeof(g_mb_str), "%u", mb);

        int argc = 0;
        g_argv[argc++] = "doom";
        if (g_info.wad_name[0]) {
            g_argv[argc++] = "-iwad";
            g_argv[argc++] = g_info.wad_name;
        }
        g_argv[argc++] = "-mb";
        g_argv[argc++] = g_mb_str;
        g_argv[argc]   = NULL;

        doomgeneric_Create(argc, g_argv);
        g_initialized = 1;
        return 0;
    }

    if (!g_initialized) return 1;

    if (cmd == DOOM_CMD_STEP) {
        poll_host_input();
        if (g_want_quit) return 2;
        doomgeneric_Tick();
        return g_want_quit ? 2u : 0u;
    }

    if (cmd == DOOM_CMD_FSX_LOOP) {
        g_in_fsx = 1;
        g_last_fmt = 0xFF;
        /* Force immediate redraw into Mode 13h on entry */
        DG_DrawFrame();
        while (!g_want_quit) {
            poll_host_input();
            if (!g_in_fsx || g_want_quit) break;
            doomgeneric_Tick();
        }
        g_last_fmt = 0xFF;
        /* Re-render staging buffer for windowed format when leaving FSX */
        if (!g_want_quit) {
            g_in_fsx = 0;
            DG_DrawFrame();
        }
        return g_want_quit ? 2u : 0u;
    }

    return 0;
}

uint32_t os88_doom_main(uint32_t cmd)
{
    if (os88_setjmp(os88_exit_jmpbuf()) != 0) {
        os88_exit_armed = 0;
        return 0x80000000u | (uint32_t)(os88_exit_code & 0xFF);
    }
    os88_exit_armed = 1;
    uint32_t res = run_cmd(cmd);
    os88_exit_armed = 0;
    return res;
}
