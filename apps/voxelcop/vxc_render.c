/*
 * vxc_render.c - VoxelCopter software voxel space renderer, sprites, HUD,
 *                armored cockpit console, and multi-adapter presentation.
 *
 * Pure 32-bit integer math, zero floating point, zero libc includes.
 */
#include "vxc_render.h"
#include "vxc_host.h"
#include "vxc_libc.h"
#include "vxc_world.h"
#include "vxc_sim.h"

/* ------------------------------------------------------------------------- */
/* Framebuffers & exported state                                             */
/* ------------------------------------------------------------------------- */

#ifdef VXC_HOST_TEST
uint8_t g_fb[65536] __attribute__((aligned(64)));
uint8_t g_stage_win[65536] __attribute__((aligned(64)));
#else
uint8_t g_fb[65536] __attribute__((aligned(65536)));
uint8_t g_stage_win[65536] __attribute__((aligned(65536)));
#endif
uint8_t g_ybuf[VXC_FB_W];
vxc_perf_t g_perf;

/* ------------------------------------------------------------------------- */
/* Precomputed tables & static caches                                        */
/* ------------------------------------------------------------------------- */

#define VXC_NUM_TIERS   3
#define VXC_PROJ_SCALE  120

typedef struct {
    uint16_t width;        /* 160 or 320 */
    uint8_t  doubled;      /* 1 for 160w, 0 for 320w */
    uint8_t  n_slices;
    int16_t  z[VXC_MAX_SLICES];
    uint32_t proj_inv_z[VXC_MAX_SLICES]; /* (VXC_PROJ_SCALE << 12) / z */
    int16_t  h_proj[VXC_MAX_SLICES][256];
    int16_t  h_proj_max[VXC_MAX_SLICES];
    uint8_t  fog_band[VXC_MAX_SLICES];
    uint8_t  use_mip[VXC_MAX_SLICES];
    uint8_t  yclip_bucket[VXC_MAX_SLICES];
} vxc_tier_t;

static vxc_tier_t g_tiers[VXC_NUM_TIERS];
static uint32_t   g_row_off[VXC_FB_H];

/* 16 depth buckets of terrain ybuf snapshots for 3D sprite occlusion */
static uint8_t  g_yclip[VXC_YCLIP_BUCKETS][VXC_FB_W];
static int16_t  g_yclip_z[VXC_YCLIP_BUCKETS];

/* Static armored cockpit background bezel (rows 148..199) */
static uint8_t  g_cockpit_bg[VXC_COCKPIT_H * VXC_FB_W];
static uint8_t  g_cockpit_bg_valid;
static uint8_t  g_cockpit_fb_dirty;
static uint8_t  g_cockpit_dirty_vram;
static uint8_t  g_center_dirty_vram;
static uint8_t  g_right_dirty_vram;
static uint32_t s_center_hash;
static uint32_t s_att_hash;
static uint8_t  s_att_perf_on;

/* Incremental radar terrain contour cache (64x44) */
#define RADAR_X 8
#define RADAR_Y 152
#define RADAR_W 64
#define RADAR_H 44
static uint8_t  g_radar_terr[RADAR_H * RADAR_W];
static uint8_t  g_radar_row_cur;

/* Windowed presentation LUTs */
static uint8_t  g_pal_valid;
static uint8_t  g_pal_dirty;
static uint8_t  g_last_win_fmt = 0xFFu;
static uint8_t  g_vesa8_lut[256];
static uint8_t  g_vesa8_pal[720];     /* 240 * 3 8-bit RGB for DAC 16..255 */
static uint8_t  g_vga4_hi[16][256];   /* [(y&3)*4 + (x&3)][px] << 4 */
static uint8_t  g_vga4_lo[16][256];   /* [(y&3)*4 + (x&3)][px] */
static uint8_t  g_mono_luma[256];

/* os8088's 16-color VGA palette (matches apps/os88rgb.inc rgb_pal8088) */
static const uint8_t g_os88_pal16[16][3] = {
    { 0x00, 0x00, 0x00 }, { 0x00, 0x00, 0xAA }, { 0x00, 0xAA, 0x00 }, { 0x00, 0xAA, 0xAA },
    { 0xAA, 0x00, 0x00 }, { 0xAA, 0x00, 0xAA }, { 0xAA, 0x55, 0x00 }, { 0xAA, 0xAA, 0xAA },
    { 0x55, 0x55, 0x55 }, { 0x55, 0x55, 0xFF }, { 0x55, 0xFF, 0x55 }, { 0x55, 0xFF, 0xFF },
    { 0xFF, 0x55, 0x55 }, { 0xFF, 0x55, 0xFF }, { 0xFF, 0xFF, 0x55 }, { 0xFF, 0xFF, 0xFF }
};

/* 4x4 Bayer threshold matrix centered around 0 (-15..+15) */
static const int8_t g_bayer4[16] = {
    -15,  +1, -11,  +5,
     +9,  -7, +13,  -3,
     -9,  +7, -13,  +3,
    +15,  -1, +11,  -5
};

/* Current frame view geometry shared between slice, sprite, and HUD passes */
static int32_t g_view_h = VXC_COCKPIT_Y;
static int32_t g_horizon = 68;
static int32_t g_cam_z = 64;
static int32_t g_cam_cos = VXC_TRIG_ONE;
static int32_t g_cam_sin = 0;

/* ------------------------------------------------------------------------- */
/* Built-in crisp 5x7 bitmap font (ASCII 32..95, 5 column bytes per glyph)   */
/* ------------------------------------------------------------------------- */

static const uint8_t g_font5x7[64][5] = {
    { 0x00, 0x00, 0x00, 0x00, 0x00 }, /* 32 ' ' */
    { 0x00, 0x00, 0x5F, 0x00, 0x00 }, /* 33 '!' */
    { 0x00, 0x07, 0x00, 0x07, 0x00 }, /* 34 '"' */
    { 0x14, 0x7F, 0x14, 0x7F, 0x14 }, /* 35 '#' */
    { 0x24, 0x2A, 0x7F, 0x2A, 0x12 }, /* 36 '$' */
    { 0x23, 0x13, 0x08, 0x64, 0x62 }, /* 37 '%' */
    { 0x36, 0x49, 0x55, 0x22, 0x50 }, /* 38 '&' */
    { 0x00, 0x05, 0x03, 0x00, 0x00 }, /* 39 '\'' */
    { 0x00, 0x1C, 0x22, 0x41, 0x00 }, /* 40 '(' */
    { 0x00, 0x41, 0x22, 0x1C, 0x00 }, /* 41 ')' */
    { 0x14, 0x08, 0x3E, 0x08, 0x14 }, /* 42 '*' */
    { 0x08, 0x08, 0x3E, 0x08, 0x08 }, /* 43 '+' */
    { 0x00, 0x50, 0x30, 0x00, 0x00 }, /* 44 ',' */
    { 0x08, 0x08, 0x08, 0x08, 0x08 }, /* 45 '-' */
    { 0x00, 0x60, 0x60, 0x00, 0x00 }, /* 46 '.' */
    { 0x20, 0x10, 0x08, 0x04, 0x02 }, /* 47 '/' */
    { 0x3E, 0x51, 0x49, 0x45, 0x3E }, /* 48 '0' */
    { 0x00, 0x42, 0x7F, 0x40, 0x00 }, /* 49 '1' */
    { 0x42, 0x61, 0x51, 0x49, 0x46 }, /* 50 '2' */
    { 0x21, 0x41, 0x45, 0x4B, 0x31 }, /* 51 '3' */
    { 0x18, 0x14, 0x12, 0x7F, 0x10 }, /* 52 '4' */
    { 0x27, 0x45, 0x45, 0x45, 0x39 }, /* 53 '5' */
    { 0x3C, 0x4A, 0x49, 0x49, 0x30 }, /* 54 '6' */
    { 0x01, 0x71, 0x09, 0x05, 0x03 }, /* 55 '7' */
    { 0x36, 0x49, 0x49, 0x49, 0x36 }, /* 56 '8' */
    { 0x06, 0x49, 0x49, 0x29, 0x1E }, /* 57 '9' */
    { 0x00, 0x36, 0x36, 0x00, 0x00 }, /* 58 ':' */
    { 0x00, 0x56, 0x36, 0x00, 0x00 }, /* 59 ';' */
    { 0x08, 0x14, 0x22, 0x41, 0x00 }, /* 60 '<' */
    { 0x14, 0x14, 0x14, 0x14, 0x14 }, /* 61 '=' */
    { 0x00, 0x41, 0x22, 0x14, 0x08 }, /* 62 '>' */
    { 0x02, 0x01, 0x51, 0x09, 0x06 }, /* 63 '?' */
    { 0x32, 0x49, 0x79, 0x41, 0x3E }, /* 64 '@' */
    { 0x7E, 0x11, 0x11, 0x11, 0x7E }, /* 65 'A' */
    { 0x7F, 0x49, 0x49, 0x49, 0x36 }, /* 66 'B' */
    { 0x3E, 0x41, 0x41, 0x41, 0x22 }, /* 67 'C' */
    { 0x7F, 0x41, 0x41, 0x22, 0x1C }, /* 68 'D' */
    { 0x7F, 0x49, 0x49, 0x49, 0x41 }, /* 69 'E' */
    { 0x7F, 0x09, 0x09, 0x09, 0x01 }, /* 70 'F' */
    { 0x3E, 0x41, 0x49, 0x49, 0x7A }, /* 71 'G' */
    { 0x7F, 0x08, 0x08, 0x08, 0x7F }, /* 72 'H' */
    { 0x00, 0x41, 0x7F, 0x41, 0x00 }, /* 73 'I' */
    { 0x20, 0x40, 0x41, 0x3F, 0x01 }, /* 74 'J' */
    { 0x7F, 0x08, 0x14, 0x22, 0x41 }, /* 75 'K' */
    { 0x7F, 0x40, 0x40, 0x40, 0x40 }, /* 76 'L' */
    { 0x7F, 0x02, 0x0C, 0x02, 0x7F }, /* 77 'M' */
    { 0x7F, 0x04, 0x08, 0x10, 0x7F }, /* 78 'N' */
    { 0x3E, 0x41, 0x41, 0x41, 0x3E }, /* 79 'O' */
    { 0x7F, 0x09, 0x09, 0x09, 0x06 }, /* 80 'P' */
    { 0x3E, 0x41, 0x51, 0x21, 0x5E }, /* 81 'Q' */
    { 0x7F, 0x09, 0x19, 0x29, 0x46 }, /* 82 'R' */
    { 0x46, 0x49, 0x49, 0x49, 0x31 }, /* 83 'S' */
    { 0x01, 0x01, 0x7F, 0x01, 0x01 }, /* 84 'T' */
    { 0x3F, 0x40, 0x40, 0x40, 0x3F }, /* 85 'U' */
    { 0x1F, 0x20, 0x40, 0x20, 0x1F }, /* 86 'V' */
    { 0x3F, 0x40, 0x38, 0x40, 0x3F }, /* 87 'W' */
    { 0x63, 0x14, 0x08, 0x14, 0x63 }, /* 88 'X' */
    { 0x07, 0x08, 0x70, 0x08, 0x07 }, /* 89 'Y' */
    { 0x61, 0x51, 0x49, 0x45, 0x43 }, /* 90 'Z' */
    { 0x00, 0x7F, 0x41, 0x41, 0x00 }, /* 91 '[' */
    { 0x02, 0x04, 0x08, 0x10, 0x20 }, /* 92 '\' */
    { 0x00, 0x41, 0x41, 0x7F, 0x00 }, /* 93 ']' */
    { 0x04, 0x02, 0x01, 0x02, 0x04 }, /* 94 '^' */
    { 0x40, 0x40, 0x40, 0x40, 0x40 }, /* 95 '_' */
};

/* ------------------------------------------------------------------------- */
/* Timing & tiny integer helpers                                             */
/* ------------------------------------------------------------------------- */

static uint32_t pit_dt_to_us(uint32_t dt)
{
    /* 1,000,000 / 1,193,182 = 0.838095; 858 / 1024 = 0.83789 (0.02% error) */
    if (dt > 2000000u) dt = 2000000u;
    return (dt * 858u) >> 10;
}

static inline void put_px(int32_t x, int32_t y, uint8_t c, int32_t max_y)
{
    if ((uint32_t)x < VXC_FB_W && y >= 0 && y < max_y)
        g_fb[g_row_off[y] + x] = c;
}

static inline void put_px_clip(int32_t x, int32_t y, uint8_t c,
                               const uint8_t *yclip)
{
    if ((uint32_t)x < VXC_FB_W && y >= 0 && y < (int32_t)yclip[x])
        g_fb[g_row_off[y] + x] = c;
}

static void hline(int32_t x0, int32_t x1, int32_t y, uint8_t c, int32_t max_y)
{
    if (y < 0 || y >= max_y) return;
    if (x0 > x1) { int32_t t = x0; x0 = x1; x1 = t; }
    if (x0 < 0) x0 = 0;
    if (x1 >= (int32_t)VXC_FB_W) x1 = (int32_t)VXC_FB_W - 1;
    if (x0 > x1) return;
    uint8_t *dst = g_fb + g_row_off[y] + x0;
    int32_t n = x1 - x0 + 1;
    while (n-- > 0) *dst++ = c;
}

static void hline_clip(int32_t x0, int32_t x1, int32_t y, uint8_t c,
                       const uint8_t *yclip)
{
    if (y < 0 || y >= g_view_h) return;
    if (x0 > x1) { int32_t t = x0; x0 = x1; x1 = t; }
    if (x0 < 0) x0 = 0;
    if (x1 >= (int32_t)VXC_FB_W) x1 = (int32_t)VXC_FB_W - 1;
    uint8_t *row = g_fb + g_row_off[y];
    for (int32_t x = x0; x <= x1; x++) {
        if (y < (int32_t)yclip[x])
            row[x] = c;
    }
}

static void vline(int32_t x, int32_t y0, int32_t y1, uint8_t c, int32_t max_y)
{
    if ((uint32_t)x >= VXC_FB_W) return;
    if (y0 > y1) { int32_t t = y0; y0 = y1; y1 = t; }
    if (y0 < 0) y0 = 0;
    if (y1 >= max_y) y1 = max_y - 1;
    if (y0 > y1) return;
    uint8_t *dst = g_fb + g_row_off[y0] + x;
    for (int32_t y = y0; y <= y1; y++) {
        *dst = c;
        dst += VXC_FB_W;
    }
}

static void fill_rect(int32_t x0, int32_t y0, int32_t w, int32_t h,
                      uint8_t c, int32_t max_y)
{
    int32_t x1 = x0 + w - 1;
    int32_t y1 = y0 + h - 1;
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 >= (int32_t)VXC_FB_W) x1 = (int32_t)VXC_FB_W - 1;
    if (y1 >= max_y) y1 = max_y - 1;
    if (x0 > x1 || y0 > y1) return;
    int32_t span = x1 - x0 + 1;
    for (int32_t y = y0; y <= y1; y++) {
        uint8_t *dst = g_fb + g_row_off[y] + x0;
        for (int32_t i = 0; i < span; i++) dst[i] = c;
    }
}

static void fill_rect_clip(int32_t x0, int32_t y0, int32_t w, int32_t h,
                           uint8_t c, const uint8_t *yclip)
{
    int32_t x1 = x0 + w - 1;
    int32_t y1 = y0 + h - 1;
    if (x0 < 0) x0 = 0;
    if (y0 < 0) y0 = 0;
    if (x1 >= (int32_t)VXC_FB_W) x1 = (int32_t)VXC_FB_W - 1;
    if (y1 >= g_view_h) y1 = g_view_h - 1;
    if (x0 > x1 || y0 > y1) return;
    for (int32_t x = x0; x <= x1; x++) {
        int32_t lim = (int32_t)yclip[x];
        int32_t ye = (y1 < lim) ? y1 : (lim - 1);
        if (y0 > ye) continue;
        uint8_t *dst = g_fb + g_row_off[y0] + x;
        for (int32_t y = y0; y <= ye; y++) {
            *dst = c;
            dst += VXC_FB_W;
        }
    }
}

static void fill_circle_clip(int32_t cx, int32_t cy, int32_t r,
                             uint8_t c, const uint8_t *yclip)
{
    if (r <= 0) {
        put_px_clip(cx, cy, c, yclip);
        return;
    }
    int32_t r2 = r * r;
    for (int32_t dy = -r; dy <= r; dy++) {
        int32_t py = cy + dy;
        if (py < 0 || py >= g_view_h) continue;
        int32_t rem = r2 - dy * dy;
        int32_t dx = 0;
        while ((dx + 1) * (dx + 1) <= rem) dx++;
        hline_clip(cx - dx, cx + dx, py, c, yclip);
    }
}

static void draw_line(int32_t x0, int32_t y0, int32_t x1, int32_t y1,
                      uint8_t c, int32_t max_y)
{
    int32_t dx = vxc_abs32(x1 - x0);
    int32_t sx = x0 < x1 ? 1 : -1;
    int32_t dy = -vxc_abs32(y1 - y0);
    int32_t sy = y0 < y1 ? 1 : -1;
    int32_t err = dx + dy;
    for (;;) {
        put_px(x0, y0, c, max_y);
        if (x0 == x1 && y0 == y1) break;
        int32_t e2 = err << 1;
        if (e2 >= dy) { err += dy; x0 += sx; }
        if (e2 <= dx) { err += dx; y0 += sy; }
    }
}

static void draw_line_clip(int32_t x0, int32_t y0, int32_t x1, int32_t y1,
                           uint8_t c, const uint8_t *yclip)
{
    int32_t dx = vxc_abs32(x1 - x0);
    int32_t sx = x0 < x1 ? 1 : -1;
    int32_t dy = -vxc_abs32(y1 - y0);
    int32_t sy = y0 < y1 ? 1 : -1;
    int32_t err = dx + dy;
    for (;;) {
        put_px_clip(x0, y0, c, yclip);
        if (x0 == x1 && y0 == y1) break;
        int32_t e2 = err << 1;
        if (e2 >= dy) { err += dy; x0 += sx; }
        if (e2 <= dx) { err += dx; y0 += sy; }
    }
}

static void draw_char(int32_t x, int32_t y, char ch, uint8_t fg, int32_t max_y)
{
    if (ch >= 'a' && ch <= 'z') ch = (char)(ch - 32);
    if (ch < 32 || ch > 95) ch = '?';
    if (ch == ' ') return;
    const uint8_t *col = g_font5x7[(int)(ch - 32)];
    if (x >= 0 && x + 5 <= (int32_t)VXC_FB_W && y >= 0 && y + 7 <= max_y) {
        uint8_t *base = g_fb + g_row_off[y] + x;
        for (int cx = 0; cx < 5; cx++) {
            uint8_t bits = col[cx];
            if (bits) {
                uint8_t *d = base + cx;
                if (bits & 0x01u) d[0]    = fg;
                if (bits & 0x02u) d[320]  = fg;
                if (bits & 0x04u) d[640]  = fg;
                if (bits & 0x08u) d[960]  = fg;
                if (bits & 0x10u) d[1280] = fg;
                if (bits & 0x20u) d[1600] = fg;
                if (bits & 0x40u) d[1920] = fg;
            }
        }
        return;
    }
    for (int cx = 0; cx < 5; cx++) {
        uint8_t bits = col[cx];
        if (!bits) continue;
        for (int cy = 0; cy < 7; cy++) {
            if (bits & (1u << cy))
                put_px(x + cx, y + cy, fg, max_y);
        }
    }
}

static void draw_char_2x(int32_t x, int32_t y, char ch, uint8_t fg,
                         uint8_t shadow, int32_t max_y)
{
    if (ch >= 'a' && ch <= 'z') ch = (char)(ch - 32);
    if (ch < 32 || ch > 95) ch = '?';
    if (ch == ' ') return;
    const uint8_t *col = g_font5x7[(int)(ch - 32)];
    for (int cx = 0; cx < 5; cx++) {
        uint8_t bits = col[cx];
        if (!bits) continue;
        for (int cy = 0; cy < 7; cy++) {
            if (bits & (1u << cy)) {
                fill_rect(x + cx * 2 + 1, y + cy * 2 + 1, 2, 2, shadow, max_y);
                fill_rect(x + cx * 2, y + cy * 2, 2, 2, fg, max_y);
            }
        }
    }
}

static void draw_text(int32_t x, int32_t y, const char *s, uint8_t fg, int32_t max_y)
{
    while (*s) {
        draw_char(x, y, *s++, fg, max_y);
        x += 6;
    }
}

static void draw_text_shadow(int32_t x, int32_t y, const char *s,
                             uint8_t fg, uint8_t sh, int32_t max_y)
{
    draw_text(x + 1, y + 1, s, sh, max_y);
    draw_text(x, y, s, fg, max_y);
}

static void draw_text_center(int32_t cx, int32_t y, const char *s,
                             uint8_t fg, uint8_t sh, int32_t max_y)
{
    int32_t len = (int32_t)vxc_strlen(s);
    int32_t x = cx - (len * 6 - 1) / 2;
    draw_text_shadow(x, y, s, fg, sh, max_y);
}

static void draw_text_2x_center(int32_t cx, int32_t y, const char *s,
                                uint8_t fg, uint8_t sh, int32_t max_y)
{
    int32_t len = (int32_t)vxc_strlen(s);
    int32_t x = cx - (len * 12 - 2) / 2;
    while (*s) {
        draw_char_2x(x, y, *s++, fg, sh, max_y);
        x += 12;
    }
}

static void draw_rect_outline(int32_t x, int32_t y, int32_t w, int32_t h,
                              uint8_t c, int32_t max_y)
{
    hline(x, x + w - 1, y, c, max_y);
    hline(x, x + w - 1, y + h - 1, c, max_y);
    vline(x, y, y + h - 1, c, max_y);
    vline(x + w - 1, y, y + h - 1, c, max_y);
}

static void draw_bevel_box(uint8_t *buf, int32_t bw, int32_t x, int32_t y,
                           int32_t w, int32_t h, uint8_t fill,
                           uint8_t hi, uint8_t lo)
{
    for (int32_t yy = y; yy < y + h; yy++) {
        uint8_t *r = buf + yy * bw;
        for (int32_t xx = x; xx < x + w; xx++) r[xx] = fill;
    }
    for (int32_t xx = x; xx < x + w; xx++) {
        buf[y * bw + xx] = hi;
        buf[(y + h - 1) * bw + xx] = lo;
    }
    for (int32_t yy = y; yy < y + h; yy++) {
        buf[yy * bw + x] = hi;
        buf[yy * bw + x + w - 1] = lo;
    }
}

/* ------------------------------------------------------------------------- */
/* Initialization & palette LUTs                                             */
/* ------------------------------------------------------------------------- */

static void build_tier(vxc_tier_t *t, uint16_t width, uint8_t n_slices,
                       int32_t z0, int32_t z_max)
{
    t->width = width;
    t->doubled = (width == 160u) ? 1u : 0u;
    t->n_slices = n_slices;
    int32_t denom = (int32_t)(n_slices - 1);
    int32_t denom2 = denom * denom;
    int32_t span = z_max - z0;

    for (uint32_t s = 0; s < n_slices; s++) {
        int32_t lin = ((int32_t)s * span) / denom;
        int32_t quad = ((int32_t)(s * s) * span) / denom2;
        int32_t z = z0 + (lin + quad * 2) / 3;
        if (s > 0 && z <= t->z[s - 1]) z = t->z[s - 1] + 1;
        if (z > z_max) z = z_max;
        t->z[s] = (int16_t)z;
        t->proj_inv_z[s] = ((uint32_t)VXC_PROJ_SCALE << 12) / (uint32_t)z;
        t->yclip_bucket[s] = (uint8_t)((s * VXC_YCLIP_BUCKETS) / (uint32_t)n_slices);

        for (int32_t h = 0; h < 256; h++) {
            t->h_proj[s][h] = (int16_t)((h * VXC_PROJ_SCALE) / z);
        }
        t->h_proj_max[s] = t->h_proj[s][255];

        int32_t band = 0;
        if (z > 48) {
            band = ((z - 48) * (VXC_FOG_BANDS - 1)) / (z_max - 48);
            if (band < 0) band = 0;
            if (band >= VXC_FOG_BANDS) band = VXC_FOG_BANDS - 1;
        }
        t->fog_band[s] = (uint8_t)band;
        t->use_mip[s] = (z >= 72) ? 1u : 0u;
    }
}

static uint8_t nearest_pal16(int32_t r, int32_t g, int32_t b)
{
    if (r < 0) r = 0; else if (r > 255) r = 255;
    if (g < 0) g = 0; else if (g > 255) g = 255;
    if (b < 0) b = 0; else if (b > 255) b = 255;
    int32_t best = 0;
    int32_t best_d = 0x7FFFFFFF;
    /* Slight chroma preservation keeps lush greens/blues from collapsing to gray */
    int32_t cr = r, cg = g, cb = b;
    int32_t maxc = (r > g ? (r > b ? r : b) : (g > b ? g : b));
    int32_t minc = (r < g ? (r < b ? r : b) : (g < b ? g : b));
    if (maxc - minc > 24) {
        int32_t avg = (r + g + b) / 3;
        cr = vxc_clamp32(avg + ((r - avg) * 3) / 2, 0, 255);
        cg = vxc_clamp32(avg + ((g - avg) * 3) / 2, 0, 255);
        cb = vxc_clamp32(avg + ((b - avg) * 3) / 2, 0, 255);
    }
    for (int32_t i = 0; i < 16; i++) {
        int32_t dr = cr - (int32_t)g_os88_pal16[i][0];
        int32_t dg = cg - (int32_t)g_os88_pal16[i][1];
        int32_t db = cb - (int32_t)g_os88_pal16[i][2];
        int32_t d = dr * dr * 3 + dg * dg * 5 + db * db * 2;
        if (d < best_d) {
            best_d = d;
            best = i;
        }
    }
    return (uint8_t)best;
}

static void rebuild_palette_luts(void)
{
    /* VGA4 Bayer 4x4 ordered dither LUTs + 1bpp luminance */
    for (int32_t i = 0; i < 256; i++) {
        int32_t r = (int32_t)g_pal8[i][0];
        int32_t g = (int32_t)g_pal8[i][1];
        int32_t b = (int32_t)g_pal8[i][2];
        g_mono_luma[i] = (uint8_t)((r * 77 + g * 150 + b * 29) >> 8);
        for (int32_t m = 0; m < 16; m++) {
            int32_t off = (int32_t)g_bayer4[m] * 3;
            uint8_t idx = nearest_pal16(r + off, g + off, b + off);
            g_vga4_lo[m][i] = idx;
            g_vga4_hi[m][i] = (uint8_t)(idx << 4);
        }
    }

    /* VESA8: remap indices 0..239 -> DAC 16..255, preserve desktop 0..15 */
    for (int32_t i = 0; i < 240; i++) {
        g_vesa8_pal[i * 3 + 0] = g_pal8[i][0];
        g_vesa8_pal[i * 3 + 1] = g_pal8[i][1];
        g_vesa8_pal[i * 3 + 2] = g_pal8[i][2];
        g_vesa8_lut[i] = (uint8_t)(i + 16);
    }
    for (int32_t i = 240; i < 256; i++) {
        int32_t r = (int32_t)g_pal8[i][0];
        int32_t g = (int32_t)g_pal8[i][1];
        int32_t b = (int32_t)g_pal8[i][2];
        int32_t best = 0;
        int32_t best_d = 0x7FFFFFFF;
        for (int32_t j = 0; j < 240; j++) {
            int32_t dr = r - (int32_t)g_pal8[j][0];
            int32_t dg = g - (int32_t)g_pal8[j][1];
            int32_t db = b - (int32_t)g_pal8[j][2];
            int32_t d = dr * dr + dg * dg + db * db;
            if (d < best_d) {
                best_d = d;
                best = j;
            }
        }
        g_vesa8_lut[i] = (uint8_t)(best + 16);
    }

    g_pal_valid = 1;
    g_pal_dirty = 1;
}

static void build_cockpit_bg(void)
{
    uint8_t *bg = g_cockpit_bg;
    vxc_memset(bg, (int)PAL_HUD_PANEL, sizeof(g_cockpit_bg));

    /* Subtle riveted gunmetal panel texture & glare shield ridge */
    for (int32_t x = 0; x < (int32_t)VXC_FB_W; x++) {
        bg[0 * VXC_FB_W + x] = PAL_BLACK;
        bg[1 * VXC_FB_W + x] = PAL_LTGRAY;
        bg[2 * VXC_FB_W + x] = PAL_HUD_BEVEL;
        bg[3 * VXC_FB_W + x] = PAL_STEEL;
        bg[(VXC_COCKPIT_H - 1) * VXC_FB_W + x] = PAL_BLACK;
    }

    /* Subtle horizontal brushing on steel deck */
    for (int32_t y = 4; y < (int32_t)VXC_COCKPIT_H - 1; y++) {
        uint8_t c = ((y & 3) == 0) ? PAL_DKGRAY : ((y & 1) ? PAL_HUD_PANEL : PAL_STEEL);
        uint8_t *row = bg + y * VXC_FB_W;
        for (int32_t x = 0; x < (int32_t)VXC_FB_W; x++) {
            row[x] = c;
        }
    }

    /* Recessed Left MFD bezel (Radar Scope) */
    draw_bevel_box(bg, (int32_t)VXC_FB_W, RADAR_X - 2, (RADAR_Y - VXC_COCKPIT_Y) - 2,
                   RADAR_W + 4, RADAR_H + 4, PAL_BLACK, PAL_DKGRAY, PAL_LTGRAY);
    /* Recessed Center Tactical Console */
    draw_bevel_box(bg, (int32_t)VXC_FB_W, 78, 3, 164, 46, PAL_HUD_DARK, PAL_DKGRAY, PAL_LTGRAY);
    /* Divider inside Center Console */
    for (int32_t y = 6; y < 46; y++) {
        bg[y * VXC_FB_W + 132] = PAL_STEEL;
        bg[y * VXC_FB_W + 190] = PAL_STEEL;
    }
    /* Recessed Right MFD bezel (Attitude Ball + Perf) */
    draw_bevel_box(bg, (int32_t)VXC_FB_W, 246, 2, RADAR_W + 4, RADAR_H + 4,
                   PAL_BLACK, PAL_DKGRAY, PAL_LTGRAY);

    /* Armored corner rivets */
    static const uint16_t rivet_x[8] = { 3, 74, 74, 3, 243, 316, 316, 243 };
    static const uint8_t rivet_y[8] = { 5, 5, 46, 46, 5, 5, 46, 46 };
    for (int i = 0; i < 8; i++) {
        int32_t rx = rivet_x[i], ry = rivet_y[i];
        bg[ry * VXC_FB_W + rx] = PAL_LTGRAY;
        bg[(ry + 1) * VXC_FB_W + rx] = PAL_BLACK;
        bg[ry * VXC_FB_W + rx + 1] = PAL_BLACK;
    }

    g_cockpit_bg_valid = 1;
    g_cockpit_fb_dirty = 1;
    g_cockpit_dirty_vram = 1;
    g_center_dirty_vram = 1;
    g_right_dirty_vram = 1;
    s_att_hash = 0xFFFFFFFFu;
}

void vxc_render_init(void)
{
    for (uint32_t y = 0; y < VXC_FB_H; y++) {
        g_row_off[y] = y * VXC_FB_W;
    }

    build_tier(&g_tiers[VXC_DET_LOW],  160u, 56u, 6, 320);
    build_tier(&g_tiers[VXC_DET_MED],  160u, 76u, 6, 400);
    build_tier(&g_tiers[VXC_DET_HIGH], 320u, 88u, 6, 440);

    vxc_memset(g_fb, 0, sizeof(g_fb));
    vxc_memset(g_stage_win, 0, sizeof(g_stage_win));
    vxc_memset(g_ybuf, 0, sizeof(g_ybuf));
    vxc_memset(g_radar_terr, (int)PAL_HUD_DARK, sizeof(g_radar_terr));
    vxc_memset(&g_perf, 0, sizeof(g_perf));
    g_radar_row_cur = 0;
    g_pal_valid = 0;
    g_pal_dirty = 1;
    g_last_win_fmt = 0xFFu;
    g_cockpit_bg_valid = 0;
    g_cockpit_fb_dirty = 1;
    g_cockpit_dirty_vram = 1;
    g_center_dirty_vram = 1;
    g_right_dirty_vram = 1;
    s_att_hash = 0xFFFFFFFFu;
}

void vxc_render_palette_changed(void)
{
    g_pal_valid = 0;
    g_pal_dirty = 1;
    g_last_win_fmt = 0xFFu;
    g_cockpit_bg_valid = 0;
    g_cockpit_fb_dirty = 1;
    g_cockpit_dirty_vram = 1;
    g_center_dirty_vram = 1;
    g_right_dirty_vram = 1;
    s_att_hash = 0xFFFFFFFFu;
}

void vxc_render_invalidate_cockpit(void)
{
    g_cockpit_bg_valid = 0;
    g_cockpit_fb_dirty = 1;
    g_cockpit_dirty_vram = 1;
    g_center_dirty_vram = 1;
    g_right_dirty_vram = 1;
    s_att_hash = 0xFFFFFFFFu;
}

/* ------------------------------------------------------------------------- */
/* Voxel slice & sky C reference implementations                             */
/* ------------------------------------------------------------------------- */

void vxc_render_slice_320_c(vxc_slice_params_t *p)
{
    uint8_t *fb = p->fb;
    uint8_t *ybuf = p->ybuf;
    const uint16_t *map = p->map;
    const int16_t *hproj = p->hproj;
    const uint8_t *fog = p->fog;
    uint32_t u = p->u;
    uint32_t v = p->v;
    const uint32_t du = p->du;
    const uint32_t dv = p->dv;
    const int32_t base_y = p->base_y;
    const int32_t x_end = p->x_end;
    int32_t open_cols = p->open_cols;
    int32_t new_max = 0;

    for (int32_t x = p->x_start; x < x_end; x++) {
        uint32_t yold = ybuf[x];
        if (yold > 0) {
            uint32_t idx = ((v >> 23) << 9) | (u >> 23);
            uint16_t cell = map[idx];
            int32_t sy = base_y - (int32_t)hproj[cell & 0xFFu];
            if (sy < 0) sy = 0;
            if ((uint32_t)sy < yold) {
                uint8_t c = fog[cell >> 8];
                uint8_t *dst = fb + g_row_off[sy] + x;
                uint32_t n = yold - (uint32_t)sy;
                do {
                    *dst = c;
                    dst += VXC_FB_W;
                } while (--n);
                ybuf[x] = (uint8_t)sy;
                yold = (uint32_t)sy;
                if (sy == 0) open_cols--;
            }
            if ((int32_t)yold > new_max) new_max = (int32_t)yold;
        }
        u += du;
        v += dv;
    }

    p->open_cols = open_cols;
    p->max_ybuf = new_max;
}

void vxc_render_slice_320_mip_c(vxc_slice_params_t *p)
{
    uint8_t *fb = p->fb;
    uint8_t *ybuf = p->ybuf;
    const uint16_t *map = p->map;
    const int16_t *hproj = p->hproj;
    const uint8_t *fog = p->fog;
    uint32_t u = p->u;
    uint32_t v = p->v;
    const uint32_t du = p->du;
    const uint32_t dv = p->dv;
    const int32_t base_y = p->base_y;
    const int32_t x_end = p->x_end;
    int32_t open_cols = p->open_cols;
    int32_t new_max = 0;

    for (int32_t x = p->x_start; x < x_end; x++) {
        uint32_t yold = ybuf[x];
        if (yold > 0) {
            uint32_t idx = ((v >> 24) << 8) | (u >> 24);
            uint16_t cell = map[idx];
            int32_t sy = base_y - (int32_t)hproj[cell & 0xFFu];
            if (sy < 0) sy = 0;
            if ((uint32_t)sy < yold) {
                uint8_t c = fog[cell >> 8];
                uint8_t *dst = fb + g_row_off[sy] + x;
                uint32_t n = yold - (uint32_t)sy;
                do {
                    *dst = c;
                    dst += VXC_FB_W;
                } while (--n);
                ybuf[x] = (uint8_t)sy;
                yold = (uint32_t)sy;
                if (sy == 0) open_cols--;
            }
            if ((int32_t)yold > new_max) new_max = (int32_t)yold;
        }
        u += du;
        v += dv;
    }

    p->open_cols = open_cols;
    p->max_ybuf = new_max;
}

void vxc_render_slice_160_c(vxc_slice_params_t *p)
{
    uint8_t *fb = p->fb;
    uint8_t *ybuf = p->ybuf;
    const uint16_t *map = p->map;
    const int16_t *hproj = p->hproj;
    const uint8_t *fog = p->fog;
    uint32_t u = p->u;
    uint32_t v = p->v;
    const uint32_t du = p->du;
    const uint32_t dv = p->dv;
    const int32_t base_y = p->base_y;
    const int32_t x_end = p->x_end;
    int32_t open_cols = p->open_cols;
    int32_t new_max = 0;

    for (int32_t x = p->x_start; x < x_end; x++) {
        int32_t px = x << 1;
        uint32_t yold = ybuf[px];
        if (yold > 0) {
            uint32_t idx = ((v >> 23) << 9) | (u >> 23);
            uint16_t cell = map[idx];
            int32_t sy = base_y - (int32_t)hproj[cell & 0xFFu];
            if (sy < 0) sy = 0;
            if ((uint32_t)sy < yold) {
                uint8_t c = fog[cell >> 8];
                uint16_t cc = (uint16_t)c | ((uint16_t)c << 8);
                uint8_t *dst = fb + g_row_off[sy] + px;
                uint32_t n = yold - (uint32_t)sy;
                do {
                    *(uint16_t *)dst = cc;
                    dst += VXC_FB_W;
                } while (--n);
                ybuf[px] = (uint8_t)sy;
                ybuf[px + 1] = (uint8_t)sy;
                yold = (uint32_t)sy;
                if (sy == 0) open_cols--;
            }
            if ((int32_t)yold > new_max) new_max = (int32_t)yold;
        }
        u += du;
        v += dv;
    }

    p->open_cols = open_cols;
    p->max_ybuf = new_max;
}

void vxc_render_slice_160_mip_c(vxc_slice_params_t *p)
{
    uint8_t *fb = p->fb;
    uint8_t *ybuf = p->ybuf;
    const uint16_t *map = p->map;
    const int16_t *hproj = p->hproj;
    const uint8_t *fog = p->fog;
    uint32_t u = p->u;
    uint32_t v = p->v;
    const uint32_t du = p->du;
    const uint32_t dv = p->dv;
    const int32_t base_y = p->base_y;
    const int32_t x_end = p->x_end;
    int32_t open_cols = p->open_cols;
    int32_t new_max = 0;

    for (int32_t x = p->x_start; x < x_end; x++) {
        int32_t px = x << 1;
        uint32_t yold = ybuf[px];
        if (yold > 0) {
            uint32_t idx = ((v >> 24) << 8) | (u >> 24);
            uint16_t cell = map[idx];
            int32_t sy = base_y - (int32_t)hproj[cell & 0xFFu];
            if (sy < 0) sy = 0;
            if ((uint32_t)sy < yold) {
                uint8_t c = fog[cell >> 8];
                uint16_t cc = (uint16_t)c | ((uint16_t)c << 8);
                uint8_t *dst = fb + g_row_off[sy] + px;
                uint32_t n = yold - (uint32_t)sy;
                do {
                    *(uint16_t *)dst = cc;
                    dst += VXC_FB_W;
                } while (--n);
                ybuf[px] = (uint8_t)sy;
                ybuf[px + 1] = (uint8_t)sy;
                yold = (uint32_t)sy;
                if (sy == 0) open_cols--;
            }
            if ((int32_t)yold > new_max) new_max = (int32_t)yold;
        }
        u += du;
        v += dv;
    }

    p->open_cols = open_cols;
    p->max_ybuf = new_max;
}

void vxc_sky_fill_320_c(uint8_t *fb, const uint8_t *ybuf,
                        const uint8_t *sky, uint32_t yaw_col)
{
    for (uint32_t x = 0; x < VXC_FB_W; x++) {
        uint32_t ymax = ybuf[x];
        if (ymax == 0) continue;
        const uint8_t *col = sky + (((yaw_col + (x >> 1)) & (VXC_SKY_W - 1u)) * VXC_SKY_H);
        uint8_t *dst = fb + x;
        uint32_t lim = (ymax <= VXC_SKY_H) ? ymax : VXC_SKY_H;
        for (uint32_t y = 0; y < lim; y++) {
            *dst = col[y];
            dst += VXC_FB_W;
        }
        if (ymax > VXC_SKY_H) {
            uint8_t hc = col[VXC_SKY_H - 1u];
            for (uint32_t y = VXC_SKY_H; y < ymax; y++) {
                *dst = hc;
                dst += VXC_FB_W;
            }
        }
    }
}

void vxc_sky_fill_160_c(uint8_t *fb, const uint8_t *ybuf,
                        const uint8_t *sky, uint32_t yaw_col)
{
    for (uint32_t x = 0; x < 160u; x++) {
        uint32_t px = x << 1;
        uint32_t ymax = ybuf[px];
        if (ymax == 0) continue;
        const uint8_t *col = sky + (((yaw_col + x) & (VXC_SKY_W - 1u)) * VXC_SKY_H);
        uint8_t *dst = fb + px;
        uint32_t lim = (ymax <= VXC_SKY_H) ? ymax : VXC_SKY_H;
        for (uint32_t y = 0; y < lim; y++) {
            uint8_t c = col[y];
            uint16_t cc = (uint16_t)c | ((uint16_t)c << 8);
            *(uint16_t *)dst = cc;
            dst += VXC_FB_W;
        }
        if (ymax > VXC_SKY_H) {
            uint8_t hc = col[VXC_SKY_H - 1u];
            uint16_t cc = (uint16_t)hc | ((uint16_t)hc << 8);
            for (uint32_t y = VXC_SKY_H; y < ymax; y++) {
                *(uint16_t *)dst = cc;
                dst += VXC_FB_W;
            }
        }
    }
}

/* ------------------------------------------------------------------------- */
/* World -> screen projection for entities, projectiles, particles           */
/* ------------------------------------------------------------------------- */

typedef struct {
    int32_t sx;
    int32_t sy;
    int32_t dist;      /* map cells forward */
    int32_t scale_px;  /* approximate pixels per 1.0 map unit */
    uint8_t bucket;
    uint8_t visible;
} vxc_proj_pt_t;

static void project_world(int32_t wx_fp, int32_t wy_fp, int32_t wz_88,
                          vxc_proj_pt_t *out)
{
    int32_t dx = wx_fp - g_sim.px;
    int32_t dy = wy_fp - g_sim.py;

    /* Wrap difference into [-256, +256) in 16.16 fixed point */
    dx = (dx + (256 << 16)) & ((512 << 16) - 1);
    dx -= (256 << 16);
    dy = (dy + (256 << 16)) & ((512 << 16) - 1);
    dy -= (256 << 16);

    /* Shift down to 64 units/cell so trig products stay well within int32_t */
    dx >>= 10;
    dy >>= 10;

    int32_t fwd = (dx * g_cam_cos + dy * g_cam_sin) >> 14;
    if (fwd < 128) { /* closer than 2 map cells */
        out->visible = 0;
        return;
    }
    int32_t side = (-dx * g_cam_sin + dy * g_cam_cos) >> 14;
    int32_t sx = 160 + (side * 160) / fwd;
    if (sx < -64 || sx >= (int32_t)VXC_FB_W + 64) {
        out->visible = 0;
        return;
    }

    int32_t dist_cells = fwd >> 6;
    if (dist_cells < 2) dist_cells = 2;
    int32_t hz = wz_88 >> 8;
    int32_t sy = g_horizon + ((g_cam_z - hz) * VXC_PROJ_SCALE * 64) / fwd;
    if (sy < -64 || sy >= g_view_h + 64) {
        out->visible = 0;
        return;
    }

    /* Pick largest yclip bucket captured at or before dist_cells */
    uint8_t b = 0;
    for (uint8_t i = 0; i < VXC_YCLIP_BUCKETS; i++) {
        if (g_yclip_z[i] <= dist_cells) b = i;
        else break;
    }

    out->sx = sx;
    out->sy = sy;
    out->dist = dist_cells;
    out->scale_px = (VXC_PROJ_SCALE * 64) / fwd;
    if (out->scale_px < 1) out->scale_px = 1;
    out->bucket = b;
    out->visible = 1;
}

static const uint8_t *bucket_yclip(int32_t dist, uint8_t bucket)
{
    if (dist < g_yclip_z[0]) {
        /* Closer than first terrain slice: never occluded by terrain */
        static uint8_t full_open[VXC_FB_W];
        static uint8_t init_h;
        if (init_h != (uint8_t)g_view_h) {
            vxc_memset(full_open, (int)g_view_h, sizeof(full_open));
            init_h = (uint8_t)g_view_h;
        }
        return full_open;
    }
    return g_yclip[bucket];
}

/* ------------------------------------------------------------------------- */
/* 3D procedural sprite & particle renderer                                  */
/* ------------------------------------------------------------------------- */

static uint8_t g_sort_idx[VXC_MAX_ENTS];
static int16_t g_sort_dist[VXC_MAX_ENTS];

static void draw_entity_sprite(const vxc_ent_t *e, const vxc_proj_pt_t *pt,
                               const uint8_t *yclip)
{
    int32_t x = pt->sx;
    int32_t y = pt->sy;
    int32_t s = pt->scale_px;
    uint32_t tick = g_sim.sim_tick;
    int32_t locked = (g_sim.locked_ent >= 0 && &g_sim.ents[g_sim.locked_ent] == e);

    switch (e->type) {
    case ENT_BASE_LZ: {
        int32_t w = vxc_clamp32(s * 6, 8, 56);
        int32_t h = vxc_clamp32(s * 2, 3, 18);
        fill_rect_clip(x - w / 2, y - h / 2, w, h, PAL_GRAY, yclip);
        fill_rect_clip(x - w / 2 + 2, y - h / 2 + 1, w - 4, h - 2, PAL_DKGRAY, yclip);
        /* White H marking */
        if (w >= 12) {
            fill_rect_clip(x - 3, y - 2, 1, 5, PAL_WHITE, yclip);
            fill_rect_clip(x + 2, y - 2, 1, 5, PAL_WHITE, yclip);
            hline_clip(x - 3, x + 2, y, PAL_WHITE, yclip);
        }
        /* Corner beacon lights */
        uint8_t bc = ((tick >> 3) & 1u) ? PAL_HUD_AMBER : PAL_HUD_GREEN;
        put_px_clip(x - w / 2, y - h / 2, bc, yclip);
        put_px_clip(x + w / 2, y - h / 2, bc, yclip);
        put_px_clip(x - w / 2, y + h / 2, PAL_HUD_GREEN, yclip);
        put_px_clip(x + w / 2, y + h / 2, PAL_HUD_GREEN, yclip);
        /* Small beacon mast */
        int32_t mh = vxc_clamp32(s * 4, 4, 24);
        draw_line_clip(x + w / 2 - 2, y - h / 2, x + w / 2 - 2, y - h / 2 - mh, PAL_LTGRAY, yclip);
        if ((tick >> 2) & 1u)
            fill_circle_clip(x + w / 2 - 2, y - h / 2 - mh, 1, PAL_HUD_BRRED, yclip);
        break;
    }

    case ENT_SURVIVOR: {
        int32_t h = vxc_clamp32(s * 3, 4, 18);
        /* Pulsing cyan/white flare smoke column */
        int32_t fh = h * 3 + (int32_t)((tick * 3) & 7);
        int32_t sway = (int32_t)((tick >> 2) & 3) - 1;
        for (int32_t i = 0; i < fh; i += 2) {
            uint8_t fc = (i < fh / 3) ? PAL_WHITE : ((i < (fh * 2) / 3) ? PAL_HUD_CYAN : PAL_HUD_BLUE);
            put_px_clip(x + 2 + (sway * i) / (fh + 1), y - i, fc, yclip);
        }
        /* Waving figure */
        fill_rect_clip(x - 1, y - h, 3, h, PAL_HUD_ORANGE, yclip);
        put_px_clip(x, y - h - 1, PAL_WHITE, yclip);
        if ((tick >> 2) & 1u) {
            draw_line_clip(x - 1, y - h + 1, x - 3, y - h - 2, PAL_HUD_YELLOW, yclip);
            draw_line_clip(x + 1, y - h + 1, x + 3, y - h - 2, PAL_HUD_YELLOW, yclip);
        }
        break;
    }

    case ENT_SAM: {
        int32_t w = vxc_clamp32(s * 4, 5, 28);
        int32_t h = vxc_clamp32(s * 2, 3, 14);
        /* Armored olive hull */
        fill_rect_clip(x - w / 2, y - h, w, h, PAL_HUD_OLIVE, yclip);
        hline_clip(x - w / 2, x + w / 2, y, PAL_BLACK, yclip);
        /* Angled twin missile tubes */
        int32_t tl = vxc_clamp32(s * 3, 3, 16);
        draw_line_clip(x - 1, y - h, x + tl, y - h - tl, PAL_LTGRAY, yclip);
        draw_line_clip(x + 1, y - h, x + tl + 2, y - h - tl + 1, PAL_GRAY, yclip);
        /* Red warning blink */
        if ((tick >> 2) & 1u)
            fill_circle_clip(x, y - h - 1, 1, PAL_HUD_BRRED, yclip);
        break;
    }

    case ENT_RADAR: {
        int32_t h = vxc_clamp32(s * 6, 8, 42);
        int32_t bw = vxc_clamp32(s * 3, 4, 18);
        /* Lattice tower */
        draw_line_clip(x - bw / 2, y, x, y - h, PAL_LTGRAY, yclip);
        draw_line_clip(x + bw / 2, y, x, y - h, PAL_GRAY, yclip);
        if (h >= 12) {
            hline_clip(x - bw / 3, x + bw / 3, y - h / 2, PAL_STEEL, yclip);
            hline_clip(x - bw / 4, x + bw / 4, y - (h * 3) / 4, PAL_STEEL, yclip);
        }
        /* Rotating parabolic dish */
        int32_t spin = (vxc_cos((int32_t)((tick * 16) & 1023)) * (bw / 2 + 2)) >> VXC_TRIG_SHIFT;
        if (spin < 0) spin = -spin;
        if (spin < 2) spin = 2;
        fill_rect_clip(x - spin, y - h - 2, spin * 2 + 1, 3, PAL_WHITE, yclip);
        put_px_clip(x, y - h - 3, PAL_HUD_AMBER, yclip);
        if ((tick >> 3) & 1u)
            put_px_clip(x, y - h - 4, PAL_HUD_BRRED, yclip);
        break;
    }

    case ENT_BOAT: {
        int32_t w = vxc_clamp32(s * 6, 7, 40);
        int32_t h = vxc_clamp32(s * 2, 3, 12);
        /* White wake foam */
        hline_clip(x - w / 2 - 3, x + w / 2 + 3, y + 1, PAL_WHITE, yclip);
        /* Dark hull */
        fill_rect_clip(x - w / 2, y - h, w, h, PAL_DKGRAY, yclip);
        hline_clip(x - w / 2 + 1, x + w / 2 - 1, y - h, PAL_STEEL, yclip);
        /* Bridge & deck turret */
        fill_rect_clip(x - w / 6, y - h - h / 2 - 1, w / 3 + 1, h / 2 + 2, PAL_GRAY, yclip);
        draw_line_clip(x + 1, y - h - 1, x + w / 3, y - h - 3, PAL_HUD_AMBER, yclip);
        break;
    }

    case ENT_CHOPPER: {
        int32_t w = vxc_clamp32(s * 5, 6, 36);
        int32_t h = vxc_clamp32(s * 2, 3, 12);
        /* Gunship fuselage & cockpit glint */
        fill_rect_clip(x - w / 2, y - h / 2, w, h, PAL_HUD_OLIVE, yclip);
        fill_rect_clip(x - w / 4, y - h / 2 + 1, w / 2, h / 2, PAL_HUD_CYAN, yclip);
        /* Tail boom & vertical fin */
        draw_line_clip(x - w / 2, y, x - w, y - 1, PAL_DKGRAY, yclip);
        vline(x - w, y - h / 2 - 2, y + 1, PAL_GRAY, g_view_h);
        /* Animated spinning main rotor disc */
        int32_t rr = (vxc_cos((int32_t)((tick * 96) & 1023)) * (w + 2)) >> VXC_TRIG_SHIFT;
        if (rr < 0) rr = -rr;
        if (rr < w / 2) rr = w / 2;
        hline_clip(x - rr, x + rr, y - h / 2 - 2, PAL_LTGRAY, yclip);
        put_px_clip(x, y - h / 2 - 1, PAL_BLACK, yclip);
        break;
    }

    case ENT_TREE: {
        int32_t h = vxc_clamp32(s * 4, 4, 26);
        int32_t r = vxc_clamp32(s * 2, 2, 12);
        /* Trunk */
        fill_rect_clip(x - (r > 5 ? 1 : 0), y - h / 2, r > 5 ? 2 : 1, h / 2 + 1, PAL_HUD_ORANGE, yclip);
        /* Layered foliage canopy */
        fill_circle_clip(x, y - h + r / 2, r, PAL_HUD_DKGREEN, yclip);
        fill_circle_clip(x - 1, y - h + r / 3, (r * 2) / 3, PAL_HUD_GREEN, yclip);
        break;
    }

    case ENT_PALM: {
        int32_t h = vxc_clamp32(s * 5, 5, 30);
        int32_t r = vxc_clamp32(s * 2, 2, 12);
        /* Slightly curved trunk */
        draw_line_clip(x, y, x + 2, y - h, PAL_HUD_AMBER, yclip);
        /* Radiating fronds */
        int32_t tx = x + 2, ty = y - h;
        draw_line_clip(tx, ty, tx - r, ty + 2, PAL_HUD_GREEN, yclip);
        draw_line_clip(tx, ty, tx + r, ty + 2, PAL_HUD_GREEN, yclip);
        draw_line_clip(tx, ty, tx - r, ty - 2, PAL_HUD_BRGREEN, yclip);
        draw_line_clip(tx, ty, tx + r, ty - 2, PAL_HUD_BRGREEN, yclip);
        draw_line_clip(tx, ty, tx, ty - r / 2 - 1, PAL_HUD_BRGREEN, yclip);
        break;
    }

    case ENT_ROCK: {
        int32_t w = vxc_clamp32(s * 3, 3, 20);
        int32_t h = vxc_clamp32(s * 2, 2, 14);
        fill_rect_clip(x - w / 2, y - h, w, h, PAL_STEEL, yclip);
        hline_clip(x - w / 2 + 1, x + w / 2 - 1, y - h, PAL_LTGRAY, yclip);
        hline_clip(x - w / 2, x + w / 2, y, PAL_DKGRAY, yclip);
        break;
    }

    default:
        break;
    }

    /* Subtle lock highlight ticks around sprite */
    if (locked && e->flags & ENTF_HOSTILE) {
        int32_t r = vxc_clamp32(s * 3, 6, 18);
        draw_line_clip(x - r, y - r, x - r + 3, y - r, PAL_HUD_BRRED, yclip);
        draw_line_clip(x + r, y - r, x + r - 3, y - r, PAL_HUD_BRRED, yclip);
        draw_line_clip(x - r, y + r, x - r + 3, y + r, PAL_HUD_BRRED, yclip);
        draw_line_clip(x + r, y + r, x + r - 3, y + r, PAL_HUD_BRRED, yclip);
    }
}

static void render_sprites_and_fx(void)
{
    int32_t n = 0;
    vxc_proj_pt_t pts[VXC_MAX_ENTS];

    for (int32_t i = 0; i < VXC_MAX_ENTS; i++) {
        const vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE)) continue;
        if (e->flags & ENTF_RESCUED) continue;
        project_world(e->x, e->y, e->z, &pts[i]);
        if (!pts[i].visible) continue;
        g_sort_idx[n] = (uint8_t)i;
        g_sort_dist[n] = (int16_t)pts[i].dist;
        n++;
    }

    /* Insertion sort back-to-front (largest dist first) */
    for (int32_t i = 1; i < n; i++) {
        uint8_t idx = g_sort_idx[i];
        int16_t d = g_sort_dist[i];
        int32_t j = i - 1;
        while (j >= 0 && g_sort_dist[j] < d) {
            g_sort_idx[j + 1] = g_sort_idx[j];
            g_sort_dist[j + 1] = g_sort_dist[j];
            j--;
        }
        g_sort_idx[j + 1] = idx;
        g_sort_dist[j + 1] = d;
    }

    for (int32_t i = 0; i < n; i++) {
        uint8_t idx = g_sort_idx[i];
        const vxc_proj_pt_t *pt = &pts[idx];
        draw_entity_sprite(&g_sim.ents[idx], pt, bucket_yclip(pt->dist, pt->bucket));
    }

    /* Projectiles */
    for (int32_t i = 0; i < VXC_MAX_PROJS; i++) {
        const vxc_proj_t *pr = &g_sim.projs[i];
        if (pr->type == PROJ_NONE) continue;
        vxc_proj_pt_t pt;
        project_world(pr->x, pr->y, pr->z, &pt);
        if (!pt.visible) continue;
        const uint8_t *yc = bucket_yclip(pt.dist, pt.bucket);

        switch (pr->type) {
        case PROJ_VULCAN:
            fill_circle_clip(pt.sx, pt.sy, pt.dist < 60 ? 1 : 0, PAL_HUD_YELLOW, yc);
            break;
        case PROJ_ROCKET:
            fill_circle_clip(pt.sx, pt.sy, pt.dist < 80 ? 2 : 1, PAL_FIRE_BASE + 12, yc);
            put_px_clip(pt.sx, pt.sy, PAL_WHITE, yc);
            break;
        case PROJ_HELLFIRE:
            fill_circle_clip(pt.sx, pt.sy, pt.dist < 90 ? 2 : 1, PAL_HUD_ORANGE, yc);
            put_px_clip(pt.sx, pt.sy, PAL_WHITE, yc);
            break;
        case PROJ_SAM:
            fill_circle_clip(pt.sx, pt.sy, pt.dist < 100 ? 2 : 1, PAL_HUD_BRRED, yc);
            put_px_clip(pt.sx - 1, pt.sy + 1, PAL_LTGRAY, yc);
            break;
        default:
            put_px_clip(pt.sx, pt.sy, PAL_HUD_YELLOW, yc);
            break;
        }
    }

    /* Particles */
    for (int32_t i = 0; i < VXC_MAX_PARTS; i++) {
        const vxc_part_t *pa = &g_sim.parts[i];
        if (pa->type == PART_NONE || pa->life == 0) continue;
        vxc_proj_pt_t pt;
        project_world(pa->x, pa->y, pa->z, &pt);
        if (!pt.visible) continue;
        const uint8_t *yc = bucket_yclip(pt.dist, pt.bucket);
        int32_t r = (pt.scale_px * (int32_t)(pa->size ? pa->size : 1)) / 2;
        if (r > 10) r = 10;

        uint8_t c = pa->color;
        if (pa->type == PART_FIRE && pa->max_life > 0) {
            int32_t heat = ((int32_t)pa->life * 15) / (int32_t)pa->max_life;
            c = (uint8_t)(PAL_FIRE_BASE + vxc_clamp32(heat, 0, 15));
        } else if (pa->type == PART_SMOKE) {
            c = (pa->life > pa->max_life / 2) ? PAL_GRAY : PAL_DKGRAY;
        } else if (pa->type == PART_FLARE) {
            c = ((g_sim.sim_tick >> 1) & 1u) ? PAL_HUD_CYAN : PAL_WHITE;
        } else if (pa->type == PART_SPARK) {
            c = PAL_HUD_YELLOW;
            r = 0;
        }

        fill_circle_clip(pt.sx, pt.sy, r, c, yc);
    }
}

/* ------------------------------------------------------------------------- */
/* Transparent phosphor-green HUD & overlays                                 */
/* ------------------------------------------------------------------------- */

static void draw_hud(void)
{
    char buf[48];
    const int32_t vh = g_view_h;
    const uint8_t hg = PAL_HUD_GREEN;
    const uint8_t hd = PAL_HUD_DKGREEN;
    const uint8_t hb = PAL_HUD_BRGREEN;

    /* Subtle red damage border flash */
    if (g_sim.damage_flash > 0) {
        hline(0, 319, 0, PAL_HUD_BRRED, vh);
        hline(0, 319, 1, PAL_HUD_RED, vh);
        hline(0, 319, vh - 1, PAL_HUD_BRRED, vh);
        hline(0, 319, vh - 2, PAL_HUD_RED, vh);
        vline(0, 0, vh - 1, PAL_HUD_BRRED, vh);
        vline(319, 0, vh - 1, PAL_HUD_BRRED, vh);
    }

    /* Skip flight tape/ladders/reticle on the title screen so the vista shines */
    if (g_sim.state == VXC_ST_TITLE) {
        draw_text_2x_center(160, 22, "VOXELCOPTER", PAL_HUD_AMBER, PAL_BLACK, vh);
        draw_text_center(160, 46, "1 EMERALD  2 CANYON  3 FROST  4 VOLCANO",
                         PAL_WHITE, PAL_BLACK, vh);
        vxc_snprintf(buf, sizeof(buf), "MISSION: %s",
                     g_missions[g_sim.mission_id & 3].name);
        draw_text_center(160, 60, buf, hb, PAL_BLACK, vh);
        draw_text_center(160, vh - 20, "ENTER PLAY   B BENCH   ALT+ENTER FULL",
                         PAL_HUD_CYAN, PAL_BLACK, vh);
        if (g_sim.toast_timer > 0 && g_sim.toast[0]) {
            draw_text_center(160, vh - 32, g_sim.toast, hb, PAL_BLACK, vh);
        }
        return;
    }

    /* Scrolling heading tape (top center) */
    int32_t yaw_deg = (int32_t)((((uint32_t)g_sim.yaw >> 8) & 1023u) * 360u) >> 10;
    int32_t tape_x0 = 100;
    int32_t tape_x1 = 220;
    hline(tape_x0, tape_x1, 12, hg, vh);
    for (int32_t off = -60; off <= 60; off += 5) {
        int32_t d = (yaw_deg + off) % 360;
        if (d < 0) d += 360;
        int32_t rem = d % 15;
        if (rem != 0) continue;
        int32_t tx = 160 + off;
        if (tx < tape_x0 || tx > tape_x1) continue;
        if (d % 90 == 0) {
            vline(tx, 9, 12, hb, vh);
            const char *card = (d == 0) ? "E" : (d == 90) ? "S" : (d == 180) ? "W" : "N";
            draw_char(tx - 2, 2, card[0], hb, vh);
        } else if (d % 45 == 0) {
            vline(tx, 10, 12, hg, vh);
        } else {
            put_px(tx, 11, hd, vh);
        }
    }
    /* Heading caret & numeric box */
    vline(160, 12, 15, hb, vh);
    vxc_snprintf(buf, sizeof(buf), "%03d", (int)yaw_deg);
    draw_text_shadow(151, 16, buf, hb, PAL_BLACK, vh);

    /* Objective bearing caret on heading tape */
    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        const vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE) || !(e->flags & ENTF_OBJECTIVE))
            continue;
        if (e->flags & ENTF_RESCUED) continue;
        int32_t dx = ((e->x - g_sim.px + (256 << 16)) & ((512 << 16) - 1)) - (256 << 16);
        int32_t dy = ((e->y - g_sim.py + (256 << 16)) & ((512 << 16) - 1)) - (256 << 16);
        int32_t bear = vxc_atan2_1024(dy >> 8, dx >> 8);
        int32_t diff = bear - ((g_sim.yaw >> 8) & 1023);
        while (diff > 512) diff -= 1024;
        while (diff < -512) diff += 1024;
        int32_t deg_diff = (diff * 360) >> 10;
        int32_t cx = 160 + vxc_clamp32(deg_diff, -58, 58);
        put_px(cx, 14, PAL_HUD_AMBER, vh);
        put_px(cx - 1, 13, PAL_HUD_AMBER, vh);
        put_px(cx + 1, 13, PAL_HUD_AMBER, vh);
        break;
    }

    /* Left ladder: airspeed KT & collective % */
    uint32_t spd_q = (uint32_t)(vxc_isqrt32(
        (uint32_t)((g_sim.vx >> 8) * (g_sim.vx >> 8) +
                   (g_sim.vy >> 8) * (g_sim.vy >> 8))));
    int32_t knots = (int32_t)(spd_q >> 2);
    const int32_t readout_y = vh < 100 ? vh / 2 - 4 : 70;
    vline(28, 34, 114, hg, vh);
    for (int32_t y = 38; y <= 110; y += 12) {
        hline(25, 28, y, hd, vh);
    }
    vxc_snprintf(buf, sizeof(buf), "%dKT", (int)knots);
    draw_text_shadow(4, readout_y, buf, hb, PAL_BLACK, vh);
    vxc_snprintf(buf, sizeof(buf), "C%d%%", (int)g_sim.collective);
    draw_text_shadow(4, readout_y + 10, buf, hg, PAL_BLACK, vh);

    /* Right ladder: radar AGL altitude */
    uint8_t ground_h = vxc_terrain_h_fp(g_sim.px, g_sim.py);
    int32_t agl = (g_sim.pz >> 8) - (int32_t)ground_h;
    if (agl < 0) agl = 0;
    vline(291, 34, 114, hg, vh);
    for (int32_t y = 38; y <= 110; y += 12) {
        hline(291, 294, y, hd, vh);
    }
    vxc_snprintf(buf, sizeof(buf), "%dM", (int)agl);
    draw_text_shadow(296, readout_y, buf, hb, PAL_BLACK, vh);
    draw_text_shadow(296, readout_y + 10, "AGL", hg, PAL_BLACK, vh);

    /* Center gun reticle */
    int32_t rx = 160, ry = vh / 2;
    hline(rx - 10, rx - 4, ry, hg, vh);
    hline(rx + 4, rx + 10, ry, hg, vh);
    vline(rx, ry - 8, ry - 3, hg, vh);
    vline(rx, ry + 3, ry + 8, hg, vh);
    put_px(rx, ry, hb, vh);
    /* Horizon pitch ticks */
    hline(rx - 22, rx - 15, g_horizon, hd, vh);
    hline(rx + 15, rx + 22, g_horizon, hd, vh);

    /* Hit marker X */
    if (g_sim.hit_marker > 0) {
        draw_line(rx - 6, ry - 6, rx - 2, ry - 2, hb, vh);
        draw_line(rx + 6, ry - 6, rx + 2, ry - 2, hb, vh);
        draw_line(rx - 6, ry + 6, rx - 2, ry + 2, hb, vh);
        draw_line(rx + 6, ry + 6, rx + 2, ry + 2, hb, vh);
    }

    /* Target-lock diamond + distance readout */
    if (g_sim.locked_ent >= 0 && g_sim.locked_ent < VXC_MAX_ENTS) {
        const vxc_ent_t *te = &g_sim.ents[g_sim.locked_ent];
        if ((te->flags & ENTF_ALIVE) && te->type != ENT_NONE) {
            vxc_proj_pt_t pt;
            project_world(te->x, te->y, te->z, &pt);
            if (pt.visible) {
                int32_t d = 7;
                draw_line(pt.sx, pt.sy - d, pt.sx + d, pt.sy, PAL_HUD_AMBER, vh);
                draw_line(pt.sx + d, pt.sy, pt.sx, pt.sy + d, PAL_HUD_AMBER, vh);
                draw_line(pt.sx, pt.sy + d, pt.sx - d, pt.sy, PAL_HUD_AMBER, vh);
                draw_line(pt.sx - d, pt.sy, pt.sx, pt.sy - d, PAL_HUD_AMBER, vh);
                vxc_snprintf(buf, sizeof(buf), "%dM", (int)pt.dist * 4);
                draw_text_shadow(pt.sx - 10, pt.sy + d + 2, buf, PAL_HUD_AMBER, PAL_BLACK, vh);
            }
        }
    }

    /* SAM lock blinking warning */
    if (g_sim.sam_warning > 0 && ((g_sim.sim_tick >> 2) & 1u)) {
        draw_text_center(160, 30, "SAM LOCK", PAL_HUD_BRRED, PAL_BLACK, vh);
    }

    /* The briefing and pause overlay already carry their own titles. */
    if (g_sim.state != VXC_ST_BRIEF && g_sim.toast_timer > 0 && g_sim.toast[0] &&
        !(g_sim.paused && vxc_strcmp(g_sim.toast, "PAUSED") == 0)) {
        draw_text_center(160, vh - 16, g_sim.toast, hb, PAL_BLACK, vh);
    }

    /* State overlays */
    if (g_sim.state == VXC_ST_BRIEF) {
        const vxc_mission_desc_t *m = &g_missions[g_sim.mission_id & 3];
        draw_text_center(160, 42, m->name, PAL_HUD_AMBER, PAL_BLACK, vh);
        if (m->brief1) draw_text_center(160, 56, m->brief1, PAL_WHITE, PAL_BLACK, vh);
        if (m->brief2) draw_text_center(160, 68, m->brief2, PAL_LTGRAY, PAL_BLACK, vh);
        draw_text_center(160, 88, "ENTER LAUNCH", hb, PAL_BLACK, vh);
    } else if (g_sim.state == VXC_ST_WIN) {
        draw_text_2x_center(160, 38, "MISSION CLEAR", hb, PAL_BLACK, vh);
        vxc_snprintf(buf, sizeof(buf), "SCORE %u", (unsigned)g_sim.score);
        draw_text_center(160, 62, buf, PAL_HUD_AMBER, PAL_BLACK, vh);
        draw_text_center(160, 78, "ENTER NEXT MISSION", PAL_WHITE, PAL_BLACK, vh);
    } else if (g_sim.state == VXC_ST_DEAD) {
        draw_text_2x_center(160, 38, "AIRCRAFT LOST", PAL_HUD_BRRED, PAL_BLACK, vh);
        vxc_snprintf(buf, sizeof(buf), "SCORE %u", (unsigned)g_sim.score);
        draw_text_center(160, 62, buf, PAL_HUD_AMBER, PAL_BLACK, vh);
        draw_text_center(160, 78, "ENTER RETRY", PAL_WHITE, PAL_BLACK, vh);
    } else if (g_sim.state == VXC_ST_BENCH) {
        vxc_snprintf(buf, sizeof(buf), "BENCH %u/%u",
                     (unsigned)g_sim.bench_frame, (unsigned)VXC_BENCH_FRAMES);
        draw_text_center(160, 28, buf, PAL_HUD_CYAN, PAL_BLACK, vh);
    }

    if (g_sim.paused) {
        draw_text_2x_center(160, vh / 2 - 7, "PAUSED", PAL_HUD_YELLOW, PAL_BLACK, vh);
    }
}

/* ------------------------------------------------------------------------- */
/* Armored Comanche Cockpit Console (y = 148..199)                           */
/* ------------------------------------------------------------------------- */

static void draw_cockpit_radar(void)
{
    const int32_t cx = RADAR_X + RADAR_W / 2;
    const int32_t cy = RADAR_Y + RADAR_H / 2;
    const int32_t cell_step = g_sim.radar_zoom ? 2 : 4; /* map cells per radar pixel */
    const int32_t px_cell = g_sim.px >> 16;
    const int32_t py_cell = g_sim.py >> 16;

    /* Incremental terrain elevation contour sweep (8 rows/frame, zero muls/px!) */
    const uint8_t wl = g_missions[g_sim.mission_id & 3].water_level;
    const int32_t cos_s = g_cam_cos * cell_step;
    const int32_t sin_s = g_cam_sin * cell_step;
    const int32_t dx_wx = -sin_s;
    const int32_t dx_wy = cos_s;
    const int32_t base_px_fp = (px_cell << VXC_TRIG_SHIFT) - (RADAR_W / 2) * dx_wx;
    const int32_t base_py_fp = (py_cell << VXC_TRIG_SHIFT) - (RADAR_W / 2) * dx_wy;

    for (int32_t pass = 0; pass < 8; pass++) {
        int32_t ry = g_radar_row_cur;
        int32_t fwd = -(ry - RADAR_H / 2);
        int32_t wx_fp = base_px_fp + fwd * cos_s;
        int32_t wy_fp = base_py_fp + fwd * sin_s;
        uint8_t *rrow = g_radar_terr + ry * RADAR_W;
        for (int32_t rx = 0; rx < RADAR_W; rx++) {
            uint8_t h = vxc_terrain_h(wx_fp >> VXC_TRIG_SHIFT, wy_fp >> VXC_TRIG_SHIFT);
            uint8_t c;
            if (h <= wl)
                c = PAL_HUD_DARK;
            else if (h < 60)
                c = PAL_HUD_SHADE;
            else if (h < 120)
                c = PAL_HUD_DKGREEN;
            else
                c = PAL_HUD_GREEN;
            rrow[rx] = c;
            wx_fp += dx_wx;
            wy_fp += dx_wy;
        }
        g_radar_row_cur++;
        if (g_radar_row_cur >= RADAR_H) g_radar_row_cur = 0;
    }

    /* Blit cached radar terrain into MFD */
    for (int32_t ry = 0; ry < RADAR_H; ry++) {
        vxc_memcpy(g_fb + g_row_off[RADAR_Y + ry] + RADAR_X,
                   g_radar_terr + ry * RADAR_W, RADAR_W);
    }

    /* Subtle range crosshair */
    hline(RADAR_X, RADAR_X + RADAR_W - 1, cy, PAL_HUD_SHADE, VXC_FB_H);
    vline(cx, RADAR_Y, RADAR_Y + RADAR_H - 1, PAL_HUD_SHADE, VXC_FB_H);

    /* Rotating white radar sweep beam */
    int32_t sang = (int32_t)((g_sim.sim_tick * 18) & 1023);
    int32_t bx = cx + ((vxc_cos(sang) * 24) >> VXC_TRIG_SHIFT);
    int32_t by = cy + ((vxc_sin(sang) * 20) >> VXC_TRIG_SHIFT);
    draw_line(cx, cy, bx, by, PAL_LTGRAY, VXC_FB_H);

    /* Entity blips in heading-up radar coordinates */
    for (int32_t i = 0; i < VXC_MAX_ENTS; i++) {
        const vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE) || (e->flags & ENTF_RESCUED))
            continue;
        if (e->type == ENT_TREE || e->type == ENT_PALM || e->type == ENT_ROCK)
            continue;

        int32_t dx = ((e->x - g_sim.px + (256 << 16)) & ((512 << 16) - 1)) - (256 << 16);
        int32_t dy = ((e->y - g_sim.py + (256 << 16)) & ((512 << 16) - 1)) - (256 << 16);
        dx >>= 16;
        dy >>= 16;

        int32_t fwd = (dx * g_cam_cos + dy * g_cam_sin) >> VXC_TRIG_SHIFT;
        int32_t side = (-dx * g_cam_sin + dy * g_cam_cos) >> VXC_TRIG_SHIFT;
        int32_t rx = cx + side / cell_step;
        int32_t ry = cy - fwd / cell_step;
        if (rx < RADAR_X + 1 || rx >= RADAR_X + RADAR_W - 1 ||
            ry < RADAR_Y + 1 || ry >= RADAR_Y + RADAR_H - 1)
            continue;

        if (e->type == ENT_BASE_LZ) {
            fill_rect(rx - 1, ry - 1, 3, 3, PAL_HUD_BRGREEN, VXC_FB_H);
        } else if (e->type == ENT_SURVIVOR) {
            uint8_t sc = ((g_sim.sim_tick >> 2) & 1u) ? PAL_WHITE : PAL_HUD_CYAN;
            fill_rect(rx - 1, ry - 1, 2, 2, sc, VXC_FB_H);
        } else if (e->type == ENT_RADAR) {
            put_px(rx, ry - 1, PAL_HUD_AMBER, VXC_FB_H);
            hline(rx - 1, rx + 1, ry, PAL_HUD_AMBER, VXC_FB_H);
            put_px(rx, ry + 1, PAL_HUD_AMBER, VXC_FB_H);
        } else if (e->flags & ENTF_HOSTILE) {
            put_px(rx, ry - 1, PAL_HUD_BRRED, VXC_FB_H);
            hline(rx - 1, rx + 1, ry, PAL_HUD_RED, VXC_FB_H);
        }
    }

    /* Player icon at center */
    put_px(cx, cy, PAL_WHITE, VXC_FB_H);
}

static void draw_cockpit_bar(int32_t x, int32_t y, int32_t w, int32_t h,
                             int32_t val, int32_t max_val, uint8_t fg)
{
    draw_rect_outline(x, y, w, h, PAL_STEEL, VXC_FB_H);
    int32_t fill = (max_val > 0) ? (val * (w - 2)) / max_val : 0;
    fill = vxc_clamp32(fill, 0, w - 2);
    if (fill > 0)
        fill_rect(x + 1, y + 1, fill, h - 2, fg, VXC_FB_H);
}

static void draw_lamp(int32_t x, int32_t y, const char *label, int on, uint8_t on_col)
{
    fill_rect(x, y, 22, 8, on ? on_col : PAL_DKGRAY, VXC_FB_H);
    draw_text(x + 2, y + 1, label, on ? PAL_BLACK : PAL_GRAY, VXC_FB_H);
}

static void draw_cockpit_center(void)
{
    char buf[32];

    /* Left column: HULL & FUEL bars */
    draw_text(82, 154, "HUL", PAL_LTGRAY, VXC_FB_H);
    uint8_t hc = (g_sim.hull > 50) ? PAL_HUD_GREEN : (g_sim.hull > 25 ? PAL_HUD_AMBER : PAL_HUD_BRRED);
    draw_cockpit_bar(102, 154, 28, 6, g_sim.hull, 100, hc);

    draw_text(82, 164, "FUL", PAL_LTGRAY, VXC_FB_H);
    uint8_t fc = (g_sim.fuel > 300) ? PAL_HUD_CYAN : PAL_HUD_AMBER;
    draw_cockpit_bar(102, 164, 28, 6, g_sim.fuel, 1000, fc);

    /* Status annunciator lamps */
    draw_lamp(82, 175, "HVR", g_sim.hover_assist, PAL_HUD_GREEN);
    draw_lamp(107, 175, "LCK", g_sim.locked_ent >= 0, PAL_HUD_AMBER);
    draw_lamp(82, 185, "SAM", g_sim.sam_warning > 0 && ((g_sim.sim_tick >> 2) & 1u), PAL_HUD_BRRED);
    draw_lamp(107, 185, "LND", g_sim.at_base, PAL_HUD_BRGREEN);

    /* Middle column: weapon ammo counters */
    vxc_snprintf(buf, sizeof(buf), "GUN %3d", (int)g_sim.ammo_gun);
    draw_text(136, 154, buf, PAL_HUD_YELLOW, VXC_FB_H);
    vxc_snprintf(buf, sizeof(buf), "RKT %3d", (int)g_sim.ammo_rockets);
    draw_text(136, 164, buf, PAL_HUD_ORANGE, VXC_FB_H);
    vxc_snprintf(buf, sizeof(buf), "HF  %3d", (int)g_sim.ammo_hellfire);
    draw_text(136, 174, buf, PAL_HUD_BRRED, VXC_FB_H);

    /* Winch bar if active */
    if (g_sim.winch_pct > 0) {
        draw_text(136, 185, "WNCH", PAL_HUD_CYAN, VXC_FB_H);
        draw_cockpit_bar(162, 185, 26, 6, g_sim.winch_pct, 100, PAL_HUD_CYAN);
    } else {
        vxc_snprintf(buf, sizeof(buf), "HST %2d", (int)g_sim.hostiles_left);
        draw_text(136, 185, buf, PAL_LTGRAY, VXC_FB_H);
    }

    /* Right column: objectives & score */
    vxc_snprintf(buf, sizeof(buf), "RDR %d", (int)g_sim.radars_left);
    draw_text(194, 154, buf, PAL_HUD_AMBER, VXC_FB_H);
    vxc_snprintf(buf, sizeof(buf), "SRV %d/%d", (int)g_sim.surv_saved, (int)g_sim.surv_total);
    draw_text(194, 164, buf, PAL_HUD_CYAN, VXC_FB_H);
    if (g_sim.surv_aboard > 0) {
        vxc_snprintf(buf, sizeof(buf), "ABD %d", (int)g_sim.surv_aboard);
        draw_text(194, 174, buf, PAL_HUD_BRGREEN, VXC_FB_H);
    }
    vxc_snprintf(buf, sizeof(buf), "%06u", (unsigned)(g_sim.score % 1000000u));
    draw_text(194, 185, buf, PAL_WHITE, VXC_FB_H);
}

static void draw_cockpit_right_mfd(void)
{
    const int32_t mx = 248;
    const int32_t my = 152;
    const int32_t mw = RADAR_W;
    const int32_t mh = RADAR_H;
    const int32_t cx = mx + mw / 2;
    const int32_t cy = my + mh / 2;

    /* Skip full right-MFD redraw if attitude and perf-overlay state are unchanged */
    uint32_t att_hash = ((uint32_t)(uint16_t)g_sim.roll << 16) ^
                        ((uint32_t)(uint16_t)g_sim.pitch << 1) ^
                        (uint32_t)(g_sim.show_perf ? 1u : 0u);
    if (!g_sim.show_perf && att_hash == s_att_hash && !s_att_perf_on) {
        return;
    }
    s_att_hash = att_hash;
    s_att_perf_on = (uint8_t)(g_sim.show_perf ? 1u : 0u);
    g_right_dirty_vram = 1;

    /* Artificial horizon attitude ball driven by pitch/roll */
    int32_t roll_ang = ((int32_t)g_sim.roll * 4) & 1023;
    int32_t sc = vxc_cos(roll_ang);
    int32_t ss = vxc_sin(roll_ang);
    int32_t pitch_off = (int32_t)g_sim.pitch / 2;

    const int32_t d_span = (mw - 1) * ss;
    for (int32_t y = 0; y < mh; y++) {
        int32_t dy = y - mh / 2 + pitch_off;
        uint8_t *dst = g_fb + g_row_off[my + y] + mx;
        int32_t d = dy * sc - (mw / 2) * ss;
        int32_t d_end = d + d_span;
        if (d < 0 && d_end < 0) {
            vxc_memset(dst, (int)PAL_HUD_BLUE, mw);
        } else if (d >= 0 && d_end >= 0) {
            vxc_memset(dst, (int)PAL_HUD_OLIVE, mw);
        } else {
            for (int32_t x = 0; x < mw; x++) {
                dst[x] = (d < 0) ? PAL_HUD_BLUE : PAL_HUD_OLIVE;
                d += ss;
            }
        }
    }

    /* Pitch reference lines & white horizon aircraft symbol */
    hline(cx - 12, cx - 4, cy, PAL_WHITE, VXC_FB_H);
    hline(cx + 4, cx + 12, cy, PAL_WHITE, VXC_FB_H);
    put_px(cx, cy, PAL_HUD_YELLOW, VXC_FB_H);
    hline(cx - 6, cx + 6, cy - 8, PAL_LTGRAY, VXC_FB_H);
    hline(cx - 6, cx + 6, cy + 8, PAL_LTGRAY, VXC_FB_H);

    /* Telemetry overlay on Right MFD when show_perf != 0 */
    if (g_sim.show_perf) {
        char buf[24];
        const char *mode = g_sim.use_asm ? "ASM" : "C";
        const char *det = (g_sim.detail == VXC_DET_HIGH) ? "HI" :
                          (g_sim.detail == VXC_DET_MED) ? "MD" : "LO";
        vxc_snprintf(buf, sizeof(buf), "%u.%u %s",
                     (unsigned)(g_perf.fps_x10 / 10u),
                     (unsigned)(g_perf.fps_x10 % 10u),
                     mode);
        draw_text_shadow(mx + 2, my + 2, buf, PAL_WHITE, PAL_BLACK, VXC_FB_H);
        vxc_snprintf(buf, sizeof(buf), "%uMS %s",
                     (unsigned)(g_perf.total_us / 1000u), det);
        draw_text_shadow(mx + 2, my + 12, buf, PAL_HUD_AMBER, PAL_BLACK, VXC_FB_H);
        vxc_snprintf(buf, sizeof(buf), "%u/%u/%u",
                     (unsigned)(g_perf.terrain_us / 1000u),
                     (unsigned)(g_perf.sky_us / 1000u),
                     (unsigned)(g_perf.sprites_us / 1000u));
        draw_text_shadow(mx + 2, my + 26, buf, PAL_HUD_GREEN, PAL_BLACK, VXC_FB_H);
        vxc_snprintf(buf, sizeof(buf), "H%u B%u",
                     (unsigned)(g_perf.hud_us / 1000u),
                     (unsigned)(g_perf.blit_us / 1000u));
        draw_text_shadow(mx + 2, my + 36, buf, PAL_HUD_CYAN, PAL_BLACK, VXC_FB_H);
    }
}

static uint32_t center_console_hash(void)
{
    uint32_t h = 2166136261u;
    uint32_t sam_blink = (g_sim.sam_warning > 0 && ((g_sim.sim_tick >> 2) & 1u)) ? 1u : 0u;
    uint32_t lck = (g_sim.locked_ent >= 0) ? 1u : 0u;
    uint32_t vals[16] = {
        (uint32_t)g_sim.hull, (uint32_t)g_sim.fuel,
        (uint32_t)g_sim.hover_assist, lck, sam_blink, (uint32_t)g_sim.at_base,
        (uint32_t)g_sim.ammo_gun, (uint32_t)g_sim.ammo_rockets,
        (uint32_t)g_sim.ammo_hellfire, (uint32_t)g_sim.winch_pct,
        (uint32_t)g_sim.hostiles_left, (uint32_t)g_sim.radars_left,
        (uint32_t)g_sim.surv_saved, (uint32_t)g_sim.surv_total,
        (uint32_t)g_sim.surv_aboard, g_sim.score
    };
    for (int i = 0; i < 16; i++) {
        h ^= vals[i];
        h *= 16777619u;
    }
    return h;
}

static void draw_cockpit(void)
{
    if (!g_cockpit_bg_valid) build_cockpit_bg();
    uint32_t chash = center_console_hash();
    if (g_cockpit_fb_dirty) {
        vxc_memcpy(g_fb + g_row_off[VXC_COCKPIT_Y], g_cockpit_bg, sizeof(g_cockpit_bg));
        g_cockpit_fb_dirty = 0;
        draw_cockpit_center();
        s_center_hash = chash;
        g_center_dirty_vram = 1;
    } else if (chash != s_center_hash) {
        /* Redraw center console only when values actually change */
        for (uint32_t ry = 4u; ry < 48u; ry++) {
            vxc_memcpy(g_fb + g_row_off[VXC_COCKPIT_Y + ry] + 80u,
                       g_cockpit_bg + ry * VXC_FB_W + 80u, 160u);
        }
        draw_cockpit_center();
        s_center_hash = chash;
        g_center_dirty_vram = 1;
    }
    draw_cockpit_radar();
    draw_cockpit_right_mfd();
}

/* ------------------------------------------------------------------------- */
/* Full frame rendering pipeline                                             */
/* ------------------------------------------------------------------------- */

void vxc_render_frame(uint32_t (*clock_fn)(void), void (*poll_fn)(void), uint8_t height)
{
    uint32_t t0 = clock_fn ? clock_fn() : 0u;
    uint32_t t1, t2, t3, t4;

    /* Leave briefing and title text at full size on a 200-line desktop. */
    const int compact = height < VXC_FB_H;
    const int cockpit_on = g_sim.cockpit_on &&
        (!compact || g_sim.state == VXC_ST_PLAY || g_sim.state == VXC_ST_BENCH);
    g_view_h = (int32_t)height - (cockpit_on ? (int32_t)VXC_COCKPIT_H : 0);
    g_horizon = (compact ? g_view_h / 2 - 4 : (cockpit_on ? 68 : 92)) - (int32_t)g_sim.pitch;
    g_horizon = vxc_clamp32(g_horizon, 20, g_view_h - 16);

    uint32_t ang = ((uint32_t)g_sim.yaw >> 8) & VXC_ANG_MASK;
    g_cam_cos = vxc_cos((int32_t)ang);
    g_cam_sin = vxc_sin((int32_t)ang);
    g_cam_z = g_sim.pz >> 8;

    uint8_t det = g_sim.detail;
    if (det >= VXC_NUM_TIERS) det = VXC_DET_MED;
    const vxc_tier_t *tier = &g_tiers[det];
    const int32_t w = (int32_t)tier->width;
    const int32_t half_w = w >> 1;

    /* Reset ybuf to bottom of active viewport */
    vxc_memset(g_ybuf, g_view_h, sizeof(g_ybuf));
    for (uint32_t b = 0; b < VXC_YCLIP_BUCKETS; b++) g_yclip_z[b] = 9999;
    uint32_t yclip_filled = 0;

    /* Precompute camera 9.23 wrap position and per-z column delta */
    const uint32_t px_923 = ((uint32_t)g_sim.px) << 7;
    const uint32_t py_923 = ((uint32_t)g_sim.py) << 7;
    const int32_t  left_dx = g_cam_cos + g_cam_sin;
    const int32_t  left_dy = g_cam_sin - g_cam_cos;
    const int32_t  du_per_z = ((-g_cam_sin) << 9) / half_w;
    const int32_t  dv_per_z = (g_cam_cos << 9) / half_w;

    vxc_slice_params_t sp;
    sp.fb = g_fb;
    sp.ybuf = g_ybuf;
    sp.x_start = 0;
    sp.x_end = w;
    sp.open_cols = w;
    sp.max_ybuf = g_view_h;

    const int use_asm =
#ifdef VXC_HAVE_ASM
        (g_sim.use_asm != 0);
#else
        0;
    (void)use_asm;
#endif

    /* Front-to-back voxel terrain raycast with active-span narrowing */
    const uint32_t sh = tier->doubled ? 1u : 0u;
    int32_t x_lo = 0;
    int32_t x_hi = w;
    for (uint32_t s = 0; s < tier->n_slices; s++) {
        if (sp.open_cols <= 0) break;

        while (x_lo < x_hi && g_ybuf[x_lo << sh] == 0) x_lo++;
        while (x_hi > x_lo && g_ybuf[(x_hi - 1) << sh] == 0) x_hi--;
        if (x_lo >= x_hi) break;

        /* Snapshot ybuf into 16 evenly spaced occlusion buckets */
        uint32_t bucket = tier->yclip_bucket[s];
        while (yclip_filled <= bucket && yclip_filled < VXC_YCLIP_BUCKETS) {
            vxc_memcpy(g_yclip[yclip_filled], g_ybuf, VXC_FB_W);
            g_yclip_z[yclip_filled] = tier->z[s];
            yclip_filled++;
        }

        int32_t z = tier->z[s];
        int32_t base_y = g_horizon + ((g_cam_z * (int32_t)tier->proj_inv_z[s]) >> 12);

        /* Slice skip when tallest possible voxel stays below max ybuf */
        if (base_y - (int32_t)tier->h_proj_max[s] >= sp.max_ybuf) continue;

        uint32_t du = (uint32_t)(du_per_z * z);
        uint32_t dv = (uint32_t)(dv_per_z * z);
        sp.map = tier->use_mip[s] ? g_mipmap : g_terrain;
        sp.hproj = tier->h_proj[s];
        sp.fog = g_fog[tier->fog_band[s]];
        sp.u = px_923 + ((uint32_t)(z * left_dx) << 9) + (uint32_t)x_lo * du;
        sp.v = py_923 + ((uint32_t)(z * left_dy) << 9) + (uint32_t)x_lo * dv;
        sp.du = du;
        sp.dv = dv;
        sp.x_start = x_lo;
        sp.x_end = x_hi;
        sp.base_y = base_y;

#ifdef VXC_HAVE_ASM
        if (use_asm) {
            if (tier->doubled) {
                if (tier->use_mip[s]) vxc_render_slice_160_mip_asm(&sp);
                else                  vxc_render_slice_160_asm(&sp);
            } else {
                if (tier->use_mip[s]) vxc_render_slice_320_mip_asm(&sp);
                else                  vxc_render_slice_320_asm(&sp);
            }
        } else
#endif
        {
            if (tier->doubled) {
                if (tier->use_mip[s]) vxc_render_slice_160_mip_c(&sp);
                else                  vxc_render_slice_160_c(&sp);
            } else {
                if (tier->use_mip[s]) vxc_render_slice_320_mip_c(&sp);
                else                  vxc_render_slice_320_c(&sp);
            }
        }

        if (poll_fn && (s & 31u) == 31u) poll_fn();
    }

    while (yclip_filled < VXC_YCLIP_BUCKETS) {
        vxc_memcpy(g_yclip[yclip_filled], g_ybuf, VXC_FB_W);
        g_yclip_z[yclip_filled] = 9999;
        yclip_filled++;
    }

    t1 = clock_fn ? clock_fn() : 0u;

    /* Panoramic sky fill above terrain horizon */
    uint32_t yaw_col = (ang >> 2) & (VXC_SKY_W - 1u);
#ifdef VXC_HAVE_ASM
    if (use_asm) {
        if (tier->doubled) vxc_sky_fill_160_asm(g_fb, g_ybuf, g_sky, yaw_col);
        else               vxc_sky_fill_320_asm(g_fb, g_ybuf, g_sky, yaw_col);
    } else
#endif
    {
        if (tier->doubled) vxc_sky_fill_160_c(g_fb, g_ybuf, g_sky, yaw_col);
        else               vxc_sky_fill_320_c(g_fb, g_ybuf, g_sky, yaw_col);
    }

    t2 = clock_fn ? clock_fn() : 0u;

    /* Depth-sorted & terrain-occluded 3D sprites, projectiles, particles */
    render_sprites_and_fx();

    t3 = clock_fn ? clock_fn() : 0u;
    if (poll_fn) poll_fn();

    /* HUD overlays & optional armored cockpit console */
    draw_hud();
    if (cockpit_on) {
        draw_cockpit();
        /* Keep the cache at its Mode 13h address across window switches. */
        if (compact)
            vxc_memcpy(g_fb + g_row_off[g_view_h], g_fb + g_row_off[VXC_COCKPIT_Y],
                       VXC_FB_W * VXC_COCKPIT_H);
    } else if (!g_cockpit_fb_dirty) {
        /* The 200-line view just overwrote the cached panel and bezels. */
        vxc_render_invalidate_cockpit();
    }

    t4 = clock_fn ? clock_fn() : 0u;

    if (clock_fn) {
        g_perf.terrain_us = pit_dt_to_us(t1 - t0);
        g_perf.sky_us     = pit_dt_to_us(t2 - t1);
        g_perf.sprites_us = pit_dt_to_us(t3 - t2);
        g_perf.hud_us     = pit_dt_to_us(t4 - t3);
    }
}

/* ------------------------------------------------------------------------- */
/* Windowed & Fullscreen Mode 13h presentation                               */
/* ------------------------------------------------------------------------- */

void vxc_render_present_windowed(uint8_t vid_kind, uint8_t vid_bpp,
                                 uint8_t force_pal)
{
    if (!g_pal_valid) rebuild_palette_luts();

    uint8_t fmt;
    if (vid_kind == 4u && vid_bpp == 8u) {
        fmt = VC_FMT_VESA8;
    } else if (vid_bpp == 1u) {
        fmt = VC_FMT_MONO1;
    } else {
        fmt = VC_FMT_VGA4;
    }

    uint8_t send_pal = (uint8_t)((force_pal || g_pal_dirty || fmt != g_last_win_fmt) ? 1u : 0u);
    g_last_win_fmt = fmt;

    if (fmt == VC_FMT_VESA8) {
        const uint8_t *lut = g_vesa8_lut;
        const uint8_t *src = g_fb;
        uint8_t *dst = g_stage_win;
        for (uint32_t i = 0; i < VXC_FB_W * VXC_FB_H; i++) {
            dst[i] = lut[src[i]];
        }
    } else if (fmt == VC_FMT_VGA4) {
#ifdef VXC_HAVE_ASM
        if (g_sim.use_asm) {
            vxc_dither_vga4_asm(g_stage_win, g_fb, &g_vga4_hi[0][0], &g_vga4_lo[0][0]);
        } else
#endif
        {
            uint8_t *dst = g_stage_win;
            for (uint32_t y = 0; y < VXC_FB_H; y++) {
                uint32_t rm = (y & 3u) << 2;
                const uint8_t *srow = g_fb + g_row_off[y];
                for (uint32_t x = 0; x < VXC_FB_W; x += 2u) {
                    uint8_t hi = g_vga4_hi[rm + (x & 3u)][srow[x]];
                    uint8_t lo = g_vga4_lo[rm + ((x + 1u) & 3u)][srow[x + 1u]];
                    *dst++ = (uint8_t)(hi | lo);
                }
            }
        }
    } else {
        /* 1bpp MSB-first Bayer luminance dither (40 bytes/row) */
        uint8_t *dst = g_stage_win;
        for (uint32_t y = 0; y < VXC_FB_H; y++) {
            uint32_t rm = (y & 3u) << 2;
            const uint8_t *srow = g_fb + g_row_off[y];
            for (uint32_t x = 0; x < VXC_FB_W; x += 8u) {
                uint8_t b = 0;
                for (uint32_t k = 0; k < 8u; k++) {
                    int32_t thr = 128 + ((int32_t)g_bayer4[rm + ((x + k) & 3u)] * 7);
                    if ((int32_t)g_mono_luma[srow[x + k]] >= thr)
                        b |= (uint8_t)(0x80u >> k);
                }
                *dst++ = b;
            }
        }
    }

    vc_present_t pres;
    pres.fb_ptr = (uint32_t)(uintptr_t)g_stage_win;
    pres.pal_ptr = (uint32_t)(uintptr_t)(fmt == VC_FMT_VESA8 ? g_vesa8_pal : &g_pal6[0][0]);
    pres.fmt = fmt;
    pres.pal_dirty = send_pal;
    pres.pad[0] = 0;
    pres.pad[1] = 0;
    os88_hostcall(HC_PRESENT, (uint32_t)(uintptr_t)&pres, 0, 0);
    if (send_pal) g_pal_dirty = 0;
}

void vxc_render_present_fsx(uint16_t fsi_seg, uint8_t force_pal,
                            int use_direct_vram)
{
    uint8_t send_pal = (uint8_t)((force_pal || g_pal_dirty) ? 1u : 0u);
    if (send_pal) {
        os88_hostcall(HC_SET_PAL, (uint32_t)(uintptr_t)&g_pal6[0][0], 0, 0);
        g_pal_dirty = 0;
    }

#ifdef VXC_HAVE_ASM
    if (use_direct_vram && fsi_seg != 0) {
        uint32_t vh = g_sim.cockpit_on ? VXC_COCKPIT_Y : VXC_FB_H;
        vxc_vga13_blit_rect_asm(fsi_seg, g_fb, 0u, 0u, 80u, vh);
        if (g_sim.cockpit_on) {
            if (g_cockpit_dirty_vram || force_pal) {
                vxc_vga13_blit_rect_asm(fsi_seg, g_fb, VXC_COCKPIT_Y, 0u, 80u, VXC_COCKPIT_H);
                g_cockpit_dirty_vram = 0;
                g_center_dirty_vram = 0;
                g_right_dirty_vram = 0;
            } else {
                /* Active radar always; center & right MFDs only when dirty */
                vxc_vga13_blit_rect_asm(fsi_seg, g_fb, RADAR_Y, 2u, 16u, RADAR_H);
                if (g_center_dirty_vram) {
                    vxc_vga13_blit_rect_asm(fsi_seg, g_fb, RADAR_Y, 20u, 40u, RADAR_H);
                    g_center_dirty_vram = 0;
                }
                if (g_right_dirty_vram) {
                    vxc_vga13_blit_rect_asm(fsi_seg, g_fb, RADAR_Y, 62u, 16u, RADAR_H);
                    g_right_dirty_vram = 0;
                }
            }
        }
        return;
    }
#else
    (void)fsi_seg;
    (void)use_direct_vram;
#endif

    vc_present_t pres;
    pres.fb_ptr = (uint32_t)(uintptr_t)g_fb;
    pres.pal_ptr = (uint32_t)(uintptr_t)&g_pal6[0][0];
    pres.fmt = VC_FMT_VGA13;
    pres.pal_dirty = send_pal;
    pres.pad[0] = 0;
    pres.pad[1] = 0;
    os88_hostcall(HC_PRESENT, (uint32_t)(uintptr_t)&pres, 0, 0);
    g_cockpit_dirty_vram = 0;
}
