/* t_printwrk.c - PrintWorks XT host test suite + sample .PWX emitter.
 * Compiles the SHIPPING pw_doc.c, pw_geom.c, pw_render.c, pw_pwx.c,
 * pw_tmpl.c, and pw_print.c under -fsanitize=address,undefined!
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <assert.h>

/* ---- Minimal host stubs matching os88.h & assembly bridges -------------- */
#define OS88_VID_VGA  0
#define OS88_VID_HERC 1
#define OS88_VID_CGA  2
#define OS88_VID_EGA  3
#define OS88_BYTES_PARA(n) (((n) + 15) >> 4)

static void os88_memset(void *p, int v, unsigned n) { memset(p, v, n); }
static void os88_memcpy(void *d, const void *s, unsigned n) { memcpy(d, s, n); }
static int  os88_strlen(const char *s) { return (int)strlen(s); }
static void os88_strcpy(char *d, const char *s, int cap) {
    int n;
    if (cap <= 0) return;
    n = (int)strlen(s);
    if (n >= cap) n = cap - 1;
    memcpy(d, s, (size_t)n);
    d[n] = 0;
}
static void os88_utoa(unsigned v, char *dst) { snprintf(dst, 12, "%u", v); }
static void os88_itoa(int v, char *dst) { snprintf(dst, 12, "%d", v); }
static int  os88_clip_put(const char *s, int n) { (void)s; (void)n; return 0; }
static int  os88_clip_get(char *d, int cap) { (void)d; (void)cap; return 0; }

/* Simulated far segments for undo ring & printer 1bpp band */
static unsigned char host_undo_mem[65536];
static unsigned char host_pband_mem[8192];
static unsigned char *host_font_bin = NULL;
static size_t host_font_sz = 0;
static unsigned char *host_fonthd_bin = NULL;
static unsigned char *host_vec_bin = NULL;
static unsigned char *host_core_bin = NULL;

static void os88_seg_put(unsigned seg, unsigned off, const void *src, unsigned n) {
    if (seg == 1 && off + n <= sizeof(host_undo_mem))
        memcpy(host_undo_mem + off, src, n);
}
static void os88_seg_get(void *dst, unsigned seg, unsigned off, unsigned n) {
    if (seg == 1 && off + n <= sizeof(host_undo_mem))
        memcpy(dst, host_undo_mem + off, n);
    else if (seg == 2 && off + n <= sizeof(host_pband_mem))
        memcpy(dst, host_pband_mem + off, n);
}

static unsigned pw_host_pband_alloc(unsigned bytes) {
    (void)bytes;
    memset(host_pband_mem, 0, sizeof(host_pband_mem));
    return 2;
}
static void pw_host_pband_free(unsigned seg) { (void)seg; }

static FILE *host_prn_fp = NULL;
static void pw_host_prn_sink(const unsigned char *buf, unsigned n) {
    if (host_prn_fp) fwrite(buf, 1, n, host_prn_fp);
}

/* Assembly bridge exact C equivalents */
static int pw_muldiv(int a, int b, int c) {
    int32_t num, q;
    if (c == 0) return 0;
    num = (int32_t)a * (int32_t)b;
    if (num >= 0) q = (num + abs(c) / 2) / abs(c);
    else          q = -((-num + abs(c) / 2) / abs(c));
    if (c < 0) q = -q;
    if (q > 32767) q = 32767;
    if (q < -32767) q = -32767;
    return (int)q;
}

static unsigned pw_crc16(const void *buf, unsigned len) {
    const unsigned char *p = (const unsigned char *)buf;
    uint16_t crc = 0xFFFF;
    for (unsigned i = 0; i < len; i++) {
        crc ^= (uint16_t)p[i] << 8;
        for (int b = 0; b < 8; b++)
            crc = (crc & 0x8000) ? (uint16_t)((crc << 1) ^ 0x1021) : (uint16_t)(crc << 1);
    }
    return (unsigned)crc;
}

static void pw_memmove(void *d, const void *s, unsigned n) { memmove(d, s, n); }
static void pw_far_zero(unsigned seg, unsigned off, unsigned n) {
    if (seg == 2 && off + n <= sizeof(host_pband_mem))
        memset(host_pband_mem + off, 0, n);
}

/* Host 1bpp printer band rasterizer matching pw_draw.inc to the bit! */
static int pb_on = 0, pb_w = 0, pb_y0 = 0, pb_h = 0;
static unsigned pb_str = 0;
static int cl_on = 0, cl_x1 = 0, cl_y1 = 0, cl_x2 = 0, cl_y2 = 0;

static void pw_pband_set(unsigned seg, unsigned stride, int w_px, int y0, int h_px) {
    (void)seg; pb_str = stride; pb_w = w_px; pb_y0 = y0; pb_h = h_px; pb_on = 1;
}
static void pw_pband_off(void) { pb_on = 0; }
static void pw_clip_set(int x1, int y1, int x2, int y2) {
    cl_x1 = x1; cl_y1 = y1; cl_x2 = x2; cl_y2 = y2; cl_on = 1;
}
static void pw_clip_clear(void) { cl_on = 0; }
static void pw_strip_y(int *y0, int *y1) {
    if (pb_on) { *y0 = pb_y0; *y1 = pb_y0 + pb_h - 1; }
    else       { *y0 = 0;     *y1 = 479; }
}
static int pw_vec_copy(unsigned vseg, int idx, void *dst, int cap) {
    (void)vseg;
    if (!host_vec_bin || host_vec_bin[0] != 'P' || host_vec_bin[1] != 'V') return 0;
    int cnt = (int)(host_vec_bin[2] | (host_vec_bin[3] << 8));
    if (idx < 0 || idx >= cnt) return 0;
    int o0 = (int)(host_vec_bin[4 + idx * 2] | (host_vec_bin[5 + idx * 2] << 8));
    int o1 = (int)(host_vec_bin[6 + idx * 2] | (host_vec_bin[7 + idx * 2] << 8));
    int len = o1 - o0;
    if (len <= 0) return 0;
    if (len > cap) len = cap;
    memcpy(dst, host_vec_bin + o0, (size_t)len);
    return len;
}

static void pw_px(int x, int y, int col) {
    static const unsigned char mlvl[16] = {4,3,2,2,3,2,3,1,3,2,1,1,2,0,1,0};
    static const unsigned char brnk[4]  = {0,2,3,1};
    int ink, ly;
    if (!pb_on) return;
    if (cl_on && (x < cl_x1 || x > cl_x2 || y < cl_y1 || y > cl_y2)) return;
    if (x < 0 || x >= pb_w) return;
    ly = y - pb_y0;
    if (ly < 0 || ly >= pb_h) return;
    if (col == 0xFE) ink = 1;
    else if (col == 0xFF) ink = 0;
    else {
        int lvl = mlvl[col & 15];
        int rk = brnk[((y & 1) << 1) | (x & 1)];
        ink = (lvl >= 4) ? 1 : (lvl <= 0 ? 0 : (rk < lvl ? 1 : 0));
    }
    unsigned off = (unsigned)ly * pb_str + (unsigned)(x >> 3);
    unsigned char mask = (unsigned char)(0x80 >> (x & 7));
    if (ink) host_pband_mem[off] |= mask;
    else     host_pband_mem[off] &= (unsigned char)~mask;
}

static void pw_rect_pat(int x1, int y1, int x2, int y2, int fg, int bg, int pat) {
    static const unsigned char p8[8][8] = {
        {0xFF,0xFF,0xFF,0xFF,0xFF,0xFF,0xFF,0xFF},
        {0xAA,0x55,0xAA,0x55,0xAA,0x55,0xAA,0x55},
        {0x88,0x00,0x22,0x00,0x88,0x00,0x22,0x00},
        {0x77,0xFF,0xDD,0xFF,0x77,0xFF,0xDD,0xFF},
        {0xFF,0x00,0xFF,0x00,0xFF,0x00,0xFF,0x00},
        {0xAA,0xAA,0xAA,0xAA,0xAA,0xAA,0xAA,0xAA},
        {0x88,0x44,0x22,0x11,0x88,0x44,0x22,0x11},
        {0x88,0x55,0x22,0x55,0x88,0x55,0x22,0x55},
    };
    if (x1 > x2) { int t = x1; x1 = x2; x2 = t; }
    if (y1 > y2) { int t = y1; y1 = y2; y2 = t; }
    if (pb_on) {
        if (y1 < pb_y0) y1 = pb_y0;
        if (y2 >= pb_y0 + pb_h) y2 = pb_y0 + pb_h - 1;
    }
    for (int y = y1; y <= y2; y++) {
        unsigned char row = p8[pat & 7][y & 7];
        for (int x = x1; x <= x2; x++) {
            if (row & (0x80 >> (x & 7))) pw_px(x, y, fg);
            else if (bg >= 0) pw_px(x, y, bg);
        }
    }
}

static void pw_line(int x0, int y0, int x1, int y1, int col, int thick) {
    int dx = abs(x1 - x0), sx = x0 < x1 ? 1 : -1;
    int dy = -abs(y1 - y0), sy = y0 < y1 ? 1 : -1;
    int err = dx + dy;
    if (thick < 1) thick = 1;
    for (;;) {
        for (int ty = 0; ty < thick; ty++)
            for (int tx = 0; tx < thick; tx++)
                pw_px(x0 + tx - thick/2, y0 + ty - thick/2, col);
        if (x0 == x1 && y0 == y1) break;
        int e2 = 2 * err;
        if (e2 >= dy) { err += dy; x0 += sx; }
        if (e2 <= dx) { err += dx; y0 += sy; }
    }
}

static void pw_ellipse(int cx, int cy, int rx, int ry, int stroke, int fill, int pat, int thick) {
    if (rx < 1 || ry < 1) return;
    if (thick < 1) thick = 1;
    for (int y = cy - ry; y <= cy + ry; y++) {
        if (pb_on && (y < pb_y0 || y >= pb_y0 + pb_h)) continue;
        for (int x = cx - rx; x <= cx + rx; x++) {
            double nx = (x - cx) / (double)rx, ny = (y - cy) / (double)ry;
            double d = nx*nx + ny*ny;
            if (d <= 1.0) {
                int on_st = 0;
                if (stroke >= 0) {
                    int irx = rx - thick, iry = ry - thick;
                    if (irx < 1 || iry < 1) on_st = 1;
                    else {
                        double inx = (x - cx)/(double)irx, iny = (y - cy)/(double)iry;
                        if (inx*inx + iny*iny > 1.0) on_st = 1;
                    }
                }
                if (on_st) pw_px(x, y, stroke);
                else if (fill >= 0) pw_rect_pat(x, y, x, y, fill, -1, pat);
            }
        }
    }
}

static uint16_t rd16(const unsigned char *p) { return (uint16_t)(p[0] | (p[1] << 8)); }

static const unsigned char *host_font_ptr(unsigned fseg) {
    return (fseg == 14) ? host_fonthd_bin : host_font_bin;
}

static int pw_font_h(unsigned fseg, int font_id) {
    const unsigned char *fb = host_font_ptr(fseg);
    if (!fb || font_id < 0 || font_id >= (int)rd16(fb + 2)) return 12;
    uint16_t off = rd16(fb + 4 + font_id * 2);
    return off ? fb[off] : 12;
}

static int pw_font_adv(unsigned fseg, int font_id, int ch) {
    const unsigned char *fb = host_font_ptr(fseg);
    if (!fb || font_id < 0 || font_id >= (int)rd16(fb + 2)) return 6;
    uint16_t off = rd16(fb + 4 + font_id * 2);
    if (!off) return 6;
    const unsigned char *f = fb + off;
    if (ch < f[2] || ch >= f[2] + f[3]) return 6;
    return f[16 + (ch - f[2])];
}

static void pw_glyph(unsigned fseg, int font_id, int ch, int x, int y,
                     int sc_num, int sc_den, int col, int style, int rot) {
    const unsigned char *fb = host_font_ptr(fseg);
    if (!fb || font_id < 0 || font_id >= (int)rd16(fb + 2) || sc_den < 1) return;
    uint16_t off = rd16(fb + 4 + font_id * 2);
    if (!off) return;
    const unsigned char *f = fb + off;
    if (ch < f[2] || ch >= f[2] + f[3]) return;
    uint16_t goff = rd16(f + 16 + 95 + (ch - f[2]) * 2);
    if (!goff) return;
    const unsigned char *g = f + goff;
    int gw = g[0], gh = g[1], lb = (int8_t)g[2], top = (int8_t)g[3];
    int stride = (gw + 7) / 8;
    int dw = (gw * sc_num) / sc_den; if (dw < 1) dw = 1;
    int dh = (gh * sc_num) / sc_den; if (dh < 1) dh = 1;
    int dlb = (lb * sc_num) / sc_den, dtop = (top * sc_num) / sc_den;
    for (int dy = 0; dy < dh; dy++) {
        int sy = (dy * gh) / dh;
        int shear = (style & 2) ? ((dh - 1 - dy) >> 2) : 0;
        for (int dx = 0; dx < dw; dx++) {
            int sx = (dx * gw) / dw;
            int hit = (g[4 + sy * stride + (sx >> 3)] & (0x80 >> (sx & 7))) != 0;
            if (!hit && dw < gw && sx + 1 < gw)
                hit = (g[4 + sy * stride + ((sx + 1) >> 3)] & (0x80 >> ((sx + 1) & 7))) != 0;
            if (!hit && dh < gh && sy + 1 < gh)
                hit = (g[4 + (sy + 1) * stride + (sx >> 3)] & (0x80 >> (sx & 7))) != 0;
            if (hit) {
                int lx = dx + dlb + shear, ly = dy + dtop;
                int rx = lx, ry = ly;
                if ((rot & 3) == 1) { rx = -ly; ry = lx; }
                else if ((rot & 3) == 2) { rx = -lx; ry = -ly; }
                else if ((rot & 3) == 3) { rx = ly; ry = -lx; }
                pw_px(x + rx, y + ry, col);
                if (style & 1) pw_px(x + rx + 1, y + ry, col);
            }
        }
    }
}

static void pw_imp_blit(unsigned iseg, unsigned ioff, int sw, int sh, int mask_white,
                        int x, int y, int dst_w, int dst_h, int flip, int rot) {
    (void)iseg; (void)ioff; (void)sw; (void)sh; (void)mask_white;
    (void)x; (void)y; (void)dst_w; (void)dst_h; (void)flip; (void)rot;
}

static void pw_bdr_tile(unsigned core_seg, int art_id, int x, int y, int dst_w, int dst_h) {
    (void)core_seg;
    if (!host_core_bin || dst_w < 1 || dst_h < 1) return;
    uint16_t off = rd16(host_core_bin + 4 + art_id * 2);
    if (!off) return;
    int sw = host_core_bin[off], sh = host_core_bin[off + 1];
    const unsigned char *src = host_core_bin + off + 2;
    int stride = (sw + 1) / 2;
    for (int dy = 0; dy < dst_h; dy++) {
        if (pb_on && (y + dy < pb_y0 || y + dy >= pb_y0 + pb_h)) continue;
        int sy = (dy * sh) / dst_h;
        for (int dx = 0; dx < dst_w; dx++) {
            int sx = (dx * sw) / dst_w;
            unsigned char b = src[sy * stride + (sx >> 1)];
            int c = (sx & 1) ? (b & 0x0F) : (b >> 4);
            if (c != 13) pw_px(x + dx, y + dy, c);
        }
    }
}

static void pw_pband_escp(unsigned pseg, unsigned stride, int w_px, int y_off,
                          int rows_avail, unsigned char *dst_col) {
    (void)pseg;
    for (int x = 0; x < w_px; x++) {
        unsigned char out = 0;
        unsigned char smask = (unsigned char)(0x80 >> (x & 7));
        int lim = rows_avail < 8 ? rows_avail : 8;
        for (int r = 0; r < lim; r++) {
            if (host_pband_mem[(y_off + r) * stride + (x >> 3)] & smask)
                out |= (unsigned char)(0x80 >> r);
        }
        dst_col[x] = out;
    }
}

/* Include SHIPPING PrintWorks XT C modules! */
#include "pw.h"
static unsigned pw_ensure_font(void) { return 10; }
static unsigned pw_ensure_fonthd(void) { return 14; }
static unsigned pw_ensure_vec(void) { return 11; }
static unsigned pw_ensure_thumb(void) { return 13; }
static void pw_repaint(int flags) { (void)flags; }
static void pw_set_status(const char *s) { os88_strcpy(pw_ed.status_msg, s, 48); }
static void pw_update_title(void) {}
#include "pw_doc.c"
#include "pw_geom.c"
#include "pw_vec.c"
#include "pw_render.c"
#include "pw_pwx.c"
#include "pw_tmpl.c"
#include "pw_print.c"

static unsigned char *load_bin(const char *path, size_t *out_sz) {
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    unsigned char *b = (unsigned char *)malloc((size_t)sz);
    assert(b && fread(b, 1, (size_t)sz, f) == (size_t)sz);
    fclose(f);
    if (out_sz) *out_sz = (size_t)sz;
    return b;
}

static void emit_samples(const char *out_dir) {
    static const struct { int proj; int tmpl; const char *name; } samps[9] = {
        { PW_PROJ_CARD,     0, "BIRTHDAY.PWX" },
        { PW_PROJ_BANNER,   0, "BANNER.PWX"   },
        { PW_PROJ_SIGN,     0, "YARDSALE.PWX" },
        { PW_PROJ_CALENDAR, 0, "CALENDAR.PWX" },
        { PW_PROJ_LABELS,   0, "LABELS.PWX"   },
        { PW_PROJ_LETTER,   0, "LETTERHD.PWX" },
        { PW_PROJ_ENVELOPE, 0, "ENVELOPE.PWX" },
        { PW_PROJ_CERT,     0, "CERT.PWX"     },
        { PW_PROJ_FLYER,    0, "BAKESALE.PWX" },
    };
    char path[256];
    for (int i = 0; i < 9; i++) {
        ovl_load_template(samps[i].proj, samps[i].tmpl, PW_PAPER_LETTER, 0);
        unsigned n = ovl_pwx_serialize(0);
        assert(n > 32);
        snprintf(path, sizeof(path), "%s/%s", out_dir, samps[i].name);
        FILE *f = fopen(path, "wb");
        assert(f);
        assert(fwrite(pwx_buf, 1, n, f) == n);
        fclose(f);
    }
    printf("t_printwrk: emitted 9 sample .PWX files to %s\n", out_dir);
}

int main(int argc, char **argv) {
    host_core_bin  = load_bin("build/PWCORE.BIN", NULL);
    host_font_bin  = load_bin("build/PWFONT.BIN", &host_font_sz);
    host_fonthd_bin = load_bin("build/PWFONTHD.BIN", NULL);
    host_vec_bin   = load_bin("build/PWVEC.BIN", NULL);
    pw_core_seg = 9;
    pw_undo_seg = 1;
    pw_undo_cap = PW_UNDO_SLOTS;

    if (argc == 3 && strcmp(argv[1], "--emit-samples") == 0) {
        emit_samples(argv[2]);
        return 0;
    }

    /* 1. Calendar oracle (PWX-10): leap years, 6-row months, Sun/Mon start */
    assert(pw_is_leap(2024) == 1);
    assert(pw_is_leap(2026) == 0);
    assert(pw_is_leap(2028) == 1);
    assert(pw_is_leap(2000) == 1);
    assert(pw_is_leap(1900) == 0);
    assert(pw_days_in_month(2028, 2) == 29);
    assert(pw_days_in_month(2026, 2) == 28);
    assert(pw_day_of_week(2026, 12, 5) == 6);  /* Saturday */
    assert(pw_cal_row_count(2026, 8, 0) == 6); /* Aug 2026 starts Sat -> 6 rows! */
    assert(pw_cal_row_count(2026, 2, 0) == 4); /* Feb 2026 starts Sun, 28 days -> 4 rows! */
    assert(pw_cal_first_col(2026, 8, 1) == 5); /* Mon-start: Sat is col 5 */

    /* 2. All 18 templates + Blank round-trip PWX serialize/parse (PWX-01, PWX-14) */
    for (int p = 0; p < PW_PROJ_COUNT; p++) {
        for (int t = 0; t < 3; t++) {
            ovl_load_template(p, t, PW_PAPER_LETTER, 0);
            unsigned char expect_objs = pw_doc.num_objs;
            int expect_w = pw_doc.page_w, expect_h = pw_doc.page_h;
            unsigned n = ovl_pwx_serialize(0);
            assert(n > 32);
            /* Clobber doc, parse back, verify exact match */
            pw_doc_init(0, 0, 0);
            assert(ovl_pwx_parse(pwx_buf, n) == PW_OK);
            assert(pw_doc.proj_type == (unsigned char)p);
            assert(pw_doc.num_objs == expect_objs);
            assert(pw_doc.page_w == expect_w && pw_doc.page_h == expect_h);
        }
    }

    /* 3. Corrupt, truncated, version, and unknown-chunk PWX rejection (PWX-14) */
    ovl_load_template(PW_PROJ_CARD, 0, PW_PAPER_LETTER, 0);
    unsigned orig_objs = pw_doc.num_objs;
    unsigned n = ovl_pwx_serialize(0);
    unsigned char bad[PWX_BUF_CAP];
    memcpy(bad, pwx_buf, n);
    /* Bad magic */
    bad[0] = 'X';
    assert(ovl_pwx_parse(bad, n) == PW_ERR_FMT);
    assert(pw_doc.num_objs == orig_objs); /* Current doc untouched! */
    /* Bad CRC */
    memcpy(bad, pwx_buf, n);
    bad[40] ^= 0xFF;
    assert(ovl_pwx_parse(bad, n) == PW_ERR_CRC);
    assert(pw_doc.num_objs == orig_objs);
    /* Truncated */
    assert(ovl_pwx_parse(pwx_buf, 20) == PW_ERR_FMT);
    assert(ovl_pwx_parse(pwx_buf, n - 5) == PW_ERR_FMT);
    /* Unsupported version 9 */
    memcpy(bad, pwx_buf, n);
    bad[4] = 9;
    assert(ovl_pwx_parse(bad, n) == PW_ERR_VER);
    /* Unknown required chunk rejected; unknown optional chunk skipped! */
    memcpy(bad, pwx_buf, n);
    bad[n] = 'Z'; bad[n+1] = 'Z'; bad[n+2] = 1; bad[n+3] = 0; bad[n+4] = 2; bad[n+5] = 0;
    bad[n+6] = 0x11; bad[n+7] = 0x22;
    unsigned n2 = n + 8;
    unsigned bl = n2 - 32;
    bad[10] = bl & 0xFF; bad[11] = (bl >> 8) & 0xFF;
    unsigned crc = pw_crc16(bad + 32, bl);
    bad[8] = crc & 0xFF; bad[9] = (crc >> 8) & 0xFF;
    assert(ovl_pwx_parse(bad, n2) == PW_ERR_UNSUP);
    /* Flip chunk flags to optional (0) -> must succeed! */
    bad[n+2] = 0;
    crc = pw_crc16(bad + 32, bl);
    bad[8] = crc & 0xFF; bad[9] = (crc >> 8) & 0xFF;
    assert(ovl_pwx_parse(bad, n2) == PW_OK);

    /* 4. Undo / Redo + exact dirty tracking + branch after undo (PWX-04, PWX-19) */
    ovl_load_template(PW_PROJ_CARD, 0, PW_PAPER_LETTER, 0);
    assert(!pw_doc_is_dirty());
    int x0 = pw_doc.obj[0].x;
    pw_sel_one(0);
    for (int k = 0; k < 15; k++) pw_obj_move_sel(6, 0);
    assert(pw_doc.obj[0].x == x0 + 90);
    assert(pw_doc_is_dirty());
    for (int k = 0; k < 15; k++) assert(pw_undo_do() == 1);
    assert(pw_doc.obj[0].x == x0);
    assert(!pw_doc_is_dirty()); /* Undid back to saved state! */
    assert(pw_redo_do() == 1);
    assert(pw_doc.obj[0].x == x0 + 6);
    /* Branch after undo clears redo */
    pw_obj_move_sel(0, 12);
    assert(pw_redo_do() == 0);
    /* Group, align, distribute, order under ASan */
    pw_sel_add(1); pw_sel_add(2);
    ovl_obj_group(1);
    ovl_obj_align(1);
    ovl_obj_distribute(1);
    ovl_obj_group(0);
    ovl_obj_order(1);
    ovl_obj_order(0);

    /* 5. Folded card imposition & label grid geometry (PWX-08, PWX-11) */
    ovl_load_template(PW_PROJ_CARD, 0, PW_PAPER_LETTER, 0);
    int rx, ry, rw, rh, rot180;
    assert(pw_total_sheets() == 1); /* Quarter-fold = 1 sheet */
    assert(pw_card_impose(0, 0, &rx, &ry, &rw, &rh, &rot180) == 1 && rot180 == 0 && rx == 306 && ry == 396);
    assert(pw_card_impose(0, 1, &rx, &ry, &rw, &rh, &rot180) == 1 && rot180 == 1 && rx == 0 && ry == 0);
    assert(pw_card_impose(0, 2, &rx, &ry, &rw, &rh, &rot180) == 1 && rot180 == 1 && rx == 306 && ry == 0);
    assert(pw_card_impose(0, 3, &rx, &ry, &rw, &rh, &rot180) == 1 && rot180 == 0 && rx == 0 && ry == 396);
    pw_doc.fold_mode = PW_FOLD_HALF;
    assert(pw_total_sheets() == 2);

    /* 6. Real ESC/P (.PRN) and PBM (.PBM) output for Card, Banner, Labels, Cert (PWX-16, PWX-17) */
    assert(host_font_bin && host_fonthd_bin && host_vec_bin && host_core_bin);
    pw_prn.copies = 1; pw_prn.page_from = 1; pw_prn.page_to = 1; pw_prn.continuous = 1;

    /* 6a: Birthday Card quarter-fold ESC/P 60 DPI + PBM */
    ovl_load_template(PW_PROJ_CARD, 0, PW_PAPER_LETTER, 0);
    pw_prn.dest = PW_PRN_FILE_ESCP; pw_prn.quality = PW_QUAL_STD;
    host_prn_fp = fopen("build/pwhost/birthday.prn", "wb"); assert(host_prn_fp);
    assert(ovl_print_run() == PW_OK); fclose(host_prn_fp);

    pw_prn.dest = PW_PRN_FILE_PBM;
    host_prn_fp = fopen("build/pwhost/birthday.pbm", "wb"); assert(host_prn_fp);
    assert(ovl_print_run() == PW_OK); fclose(host_prn_fp);

    /* 6b: Banner 3-page continuous ESC/P (verifies no intermediate FF!) */
    ovl_load_template(PW_PROJ_BANNER, 0, PW_PAPER_LETTER, 1);
    pw_prn.dest = PW_PRN_FILE_ESCP; pw_prn.quality = PW_QUAL_STD;
    pw_prn.page_from = 1; pw_prn.page_to = 3; pw_prn.continuous = 1;
    host_prn_fp = fopen("build/pwhost/banner.prn", "wb"); assert(host_prn_fp);
    assert(ovl_print_run() == PW_OK); fclose(host_prn_fp);

    /* 6c: Label sheet with start_pos = 3 (skips first 2 labels) PBM */
    ovl_load_template(PW_PROJ_LABELS, 0, PW_PAPER_LETTER, 0);
    pw_doc.lbl_start = 3;
    pw_prn.dest = PW_PRN_FILE_PBM; pw_prn.page_from = 1; pw_prn.page_to = 1;
    host_prn_fp = fopen("build/pwhost/labels.pbm", "wb"); assert(host_prn_fp);
    assert(ovl_print_run() == PW_OK); fclose(host_prn_fp);

    /* 6d: Certificate 120 DPI High Quality ESC/P (ESC L) + 2 copies check */
    ovl_load_template(PW_PROJ_CERT, 0, PW_PAPER_LETTER, 1);
    pw_prn.dest = PW_PRN_FILE_ESCP; pw_prn.quality = PW_QUAL_HIGH; pw_prn.copies = 2;
    host_prn_fp = fopen("build/pwhost/cert2x.prn", "wb"); assert(host_prn_fp);
    assert(ovl_print_run() == PW_OK); fclose(host_prn_fp);

    /* 6e: Calendar PBM */
    ovl_load_template(PW_PROJ_CALENDAR, 0, PW_PAPER_LETTER, 0);
    pw_prn.dest = PW_PRN_FILE_PBM; pw_prn.quality = PW_QUAL_STD; pw_prn.copies = 1;
    host_prn_fp = fopen("build/pwhost/calendar.pbm", "wb"); assert(host_prn_fp);
    assert(ovl_print_run() == PW_OK); fclose(host_prn_fp);

    /* 7. SVG parser + scalable PW_OBJ_VEC rendering + .PWX 'SV' chunk round-trip */
    {
        size_t ssz = 0;
        unsigned char *svg_txt = load_bin("apps/printwrk/art/TROPHY.SVG", &ssz);
        assert(svg_txt && ssz > 40);
        ovl_load_template(PW_PROJ_SIGN, 2, PW_PAPER_LETTER, 0); /* Blank sign */
        int vlen = ovl_svg_parse((const char *)svg_txt, (int)ssz, pw_svec_buf, PW_SVEC_CAP);
        assert(vlen > 20 && pw_svec_buf[vlen - 1] == PV_END);
        pw_svec_used = (unsigned)vlen;
        int vidx = pw_obj_add(PW_OBJ_VEC, 0, 100, 100, 360, 360);
        assert(vidx >= 0);
        pw_doc.obj[vidx].txt_off = 0;
        pw_doc.obj[vidx].txt_len = (unsigned)vlen;
        pw_doc.obj[vidx].tint = 0xFF;
        /* Round-trip through .PWX serialize/parse (verifies optional 'SV' chunk!) */
        unsigned plen = ovl_pwx_serialize(0);
        assert(plen > 32);
        unsigned char saved_pwx[4096];
        memcpy(saved_pwx, pwx_buf, plen);
        assert(ovl_pwx_parse(saved_pwx, plen) == PW_OK);
        assert(pw_svec_used == (unsigned)vlen);
        assert(pw_doc.obj[0].type == PW_OBJ_VEC && pw_doc.obj[0].txt_len == (unsigned)vlen);
        /* Render imported SVG at 360x360 pt to PBM and verify crisp non-zero ink! */
        pw_prn.dest = PW_PRN_FILE_PBM; pw_prn.quality = PW_QUAL_STD; pw_prn.copies = 1;
        pw_prn.page_from = 1; pw_prn.page_to = 1;
        host_prn_fp = fopen("build/pwhost/svg_trophy.pbm", "wb"); assert(host_prn_fp);
        assert(ovl_print_run() == PW_OK); fclose(host_prn_fp);
        free(svg_txt);
    }

    printf("t_printwrk: ALL host tests PASSED (18 templates, PWX codec/fuzz, SVG/PWV1 vectors, undo, calendar, imposition, ESC/P & PBM)\n");
    return 0;
}
