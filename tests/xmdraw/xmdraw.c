/* xmdraw.c - the gate fixture of XMASTREE's room compositor (see xmdraw.asm).
 * The synthetic data are the formulas of tools/os88xmref.py, evaluated here
 * identically; the scene list is its generated xmdscript.h. Everything runs
 * from os88_main (UI task, so the file writes are legal), then the window
 * shows one room through the ordinary strip loop. */
#include "os88.h"
#include "xmdscript.h"

int bx_rows(int x, int y, int w, int h);
void bx_new(int x, int y, int w, int h, int colour);
int bx_out(void);
void bx_setup(unsigned seg, void *band, unsigned cap, unsigned artseg, int bpp);
void bx_fill(int x1, int y1, int x2, int y2, int colour);

void xr_setup(const int *rowmap, const int *rowinv, int rows);
void xr_view(int x, int y);
void xr_basesegs(unsigned s0, unsigned s1, unsigned s2, unsigned s3);
void xr_base(void);
void xr_glass(unsigned seg, unsigned off, int x, int y, int wb, int h);
void xr_dots(const int *xy, int n, int size);
void xr_spr(unsigned seg, unsigned off, int lx, int ly);
int xr_opaque(unsigned seg, unsigned off, int px, int py);
void xr_pic(unsigned seg, unsigned off, int dx, int dy, int mapped);
void xr_outline(int lx1, int ly1, int lx2, int ly2, int colour, int dashed);
void xr_decimate(unsigned seg);
unsigned xr_fletcher(unsigned seg, unsigned off, unsigned len);

void xd_put(unsigned seg, unsigned off, const void *buf, unsigned n);
void xd_now(unsigned *t);
void xd_since(unsigned *t0, unsigned *acc);

#define XD_BANDP 1024                    /* 16 KB */
#define XD_BASEP 4744                    /* 4 x 18,816 + the glass mask */
#define XD_GLASSP 4704

static struct os88_video xd_v;
static void *xd_win;
static unsigned xd_band, xd_base, xd_bseg[4], xd_gseg;
static unsigned xd_sseg[2], xd_soff[2][XD_NSPR], xd_poff[2][XD_NPIC];
static unsigned char xd_row[300];
static int xd_baseR, xd_basenp, xd_fail, xd_scenes, xd_np, xd_R;
static char xd_name[] = "XD00.BIN";
static char xd_title[] = "XMDRAW done 00/28";
static unsigned xd_t0[2];
#define XD_NT 16
static unsigned xd_tm[XD_NT * 2];
static unsigned xd_chk[4];

static struct os88_class xd_cls = {OS88_CLASS_LEN, OS88_WF_OWNBG,
    os88_t_paint, os88_t_onkey, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0};

static const int *xd_map(int R)
{
    if (R == 245) return xd_map245;
    if (R == 217) return xd_map217;
    if (R == 140) return xd_map140;
    return xd_map336;
}

static const int *xd_inv(int R)
{
    if (R == 245) return xd_inv245;
    if (R == 217) return xd_inv217;
    if (R == 140) return xd_inv140;
    return xd_inv336;
}

/* ---- the formulas (== os88xmref.py) ------------------------------------- */
static int xd_opq(unsigned wb, unsigned h, unsigned seed, unsigned x, unsigned y)
{
    unsigned w, half, cx;
    w = wb * 8;
    half = (y * (w >> 1)) / h + 1;
    cx = w >> 1;
    if (x + half < cx || x >= cx + half) return 0;
    if ((y & 7) == 3 && ((x ^ seed) & 15) == 5) return 0;
    return 1;
}

/* one sprite record at seg:off; answers its length */
static unsigned xd_gen_spr(unsigned seg, unsigned off, unsigned wb, unsigned h,
                           unsigned seed, int mono)
{
    unsigned y, c, b, x, k, ns, bit, at;
    ns = mono ? 2 : 5;
    xd_row[0] = wb; xd_row[1] = mono; xd_row[2] = h & 255; xd_row[3] = h >> 8;
    xd_put(seg, off, xd_row, 4);
    at = off + 4;
    for (y = 0; y < h; y++) {
        for (c = 0; c < wb * ns; c++) xd_row[c] = 0;
        for (c = 0; c < wb; c++) {
            for (b = 0; b < 8; b++) {
                x = c * 8 + b;
                if (!xd_opq(wb, h, seed, x, y)) continue;
                bit = 0x80 >> b;
                xd_row[c] |= bit;
                if (mono) {
                    if (((x + y * 3 + seed) >> 1) & 1) xd_row[wb + c] |= bit;
                } else {
                    for (k = 0; k < 4; k++)
                        if (((x * 3 + y * 5 + k * 7 + seed) >> 2) & 1)
                            xd_row[(k + 1) * wb + c] |= bit;
                }
            }
        }
        xd_put(seg, at, xd_row, wb * ns);
        at += wb * ns;
    }
    return at - off;
}

static unsigned xd_gen_pic(unsigned seg, unsigned off, unsigned wb, unsigned h,
                           unsigned seed, int mono)
{
    unsigned k, r, c, at;
    xd_row[0] = wb; xd_row[1] = 0; xd_row[2] = h & 255; xd_row[3] = h >> 8;
    xd_put(seg, off, xd_row, 4);
    at = off + 4;
    for (k = 0; k < (mono ? 1u : 4u); k++)
        for (r = 0; r < h; r++) {
            for (c = 0; c < wb; c++)
                xd_row[c] = ((r * 9 + c * 5 + k * 17 + seed) ^ (c << 2)) & 255;
            xd_put(seg, at, xd_row, wb);
            at += wb;
        }
    return at - off;
}

/* the base for np planes at R rows: 336 generated, then xr_decimate */
static void xd_gen_base(int np, int R)
{
    unsigned k, r, c;
    if (xd_baseR == R && xd_basenp >= np) return;
    for (k = 0; k < (unsigned)np; k++) {
        for (r = 0; r < 336; r++) {
            for (c = 0; c < 56; c++)
                xd_row[c] = (r * 7 + c * 13 + k * 61 + (r >> 2) * (c >> 1)) & 255;
            xd_put(xd_bseg[k], r * 56, xd_row, 56);
        }
    }
    xr_setup(xd_map(R), xd_inv(R), R);
    for (k = 0; k < (unsigned)np; k++) xr_decimate(xd_bseg[k]);
    xd_baseR = R;
    xd_basenp = np;
}

static void xd_gen_glass(void)
{
    unsigned x, y, c, b, v;
    for (y = 0; y < (unsigned)xd_glass[3]; y++) {
        for (c = 0; c < (unsigned)xd_glass[2]; c++) {
            v = 0;
            for (b = 0; b < 8; b++) {
                x = c * 8 + b;
                if ((x * 3 + y * 5) % 7 < 4) v |= 0x80 >> b;
            }
            xd_row[c] = v;
        }
        xd_put(xd_gseg, y * xd_glass[2], xd_row, xd_glass[2]);
    }
}

static int xd_gen_all(void)
{
    unsigned i, m, at;
    for (m = 0; m < 2; m++) {
        at = 0;
        for (i = 0; i < XD_NSPR; i++) {
            xd_soff[m][i] = at;
            at += xd_gen_spr(xd_sseg[m], at, xd_spr[i * 3], xd_spr[i * 3 + 1],
                             xd_spr[i * 3 + 2], m);
        }
        for (i = 0; i < XD_NPIC; i++) {
            xd_poff[m][i] = at;
            at += xd_gen_pic(xd_sseg[m], at, xd_pic[i * 3], xd_pic[i * 3 + 1],
                             xd_pic[i * 3 + 2], m);
        }
    }
    xd_gen_glass();
    return 1;
}

/* the compositor's settings for a depth and layout, view at vx, vy */
static void xd_use(int np, int R, int vx, int vy)
{
    xd_gen_base(np, R);
    bx_setup(xd_band, 0, XD_BANDP * 16, 0, np);
    xr_setup(xd_map(R), xd_inv(R), R);
    xr_view(vx, vy);
    xr_basesegs(xd_bseg[0], xd_bseg[1], xd_bseg[2], xd_bseg[3]);
    xr_glass(xd_gseg, 0, xd_glass[0], xd_glass[1], xd_glass[2], xd_glass[3]);
    xd_np = np;
    xd_R = R;
}

/* one op of the script at p; answers the words it took */
static int xd_op(const int *p)
{
    int m;
    m = xd_np == 1;
    switch (p[0]) {
    case XD_OP_BASE: xr_base(); return 1;
    case XD_OP_SPR: xr_spr(xd_sseg[m], xd_soff[m][p[1]], p[2], p[3]); return 4;
    case XD_OP_PIC: xr_pic(xd_sseg[m], xd_poff[m][p[1]], p[2], p[3], p[4]); return 5;
    case XD_OP_DOTS: xr_dots(xd_dots + p[1] * 2, p[2], p[3]); return 4;
    case XD_OP_OUT: xr_outline(p[1], p[2], p[3], p[4], p[5], p[6]); return 7;
    }
    return 1;
}

static void xd_run_script(void)
{
    const int *p;
    int n, bytes;
    p = xd_script;
    n = 0;
    while (*p == XD_SCENE) {
        xd_use(p[1], p[2], p[8], p[9]);
        bx_new(p[3], p[4], p[5], p[6], p[7]);
        bytes = p[1] * (p[5] / 8) * p[6];
        p += 10;
        while (*p != XD_OP_END) p += xd_op(p);
        p++;
        xd_name[2] = '0' + n / 10;
        xd_name[3] = '0' + n % 10;
        if (os88_file_write_seg(xd_name, xd_band, bytes)) xd_fail++;
        n++;
    }
    xd_scenes = n;
}

/* ---- timing: each slot is 32 bits of 838 ns units --------------------- */
static void xd_t(int slot) { xd_tm[slot * 2] = 0; xd_tm[slot * 2 + 1] = 0; }
static void xd_go(void) { xd_now(xd_t0); }
static void xd_stop(int slot) { xd_since(xd_t0, xd_tm + slot * 2); }

/* a whole room's height of strips, `rows` each, timing `what` per strip */
static void xd_strips(int slot, int rows, int what)
{
    int y, n;
    xd_t(slot);
    for (y = 0; y < xd_R; y += rows) {
        n = xd_R - y;
        if (n > rows) n = rows;
        bx_new(0, y, 448, n, -1);
        xd_go();
        if (what == 0) xr_base();
        else xr_spr(xd_sseg[xd_np == 1], xd_soff[xd_np == 1][0], 104, 8);
        xd_stop(slot);
    }
}

static void xd_reps(int slot, int what, int lx)
{
    int i, m;
    m = xd_np == 1;
    xd_t(slot);
    for (i = 0; i < 16; i++) {
        xd_go();
        if (what == 1) xr_spr(xd_sseg[m], xd_soff[m][1], lx, 20);
        else if (what == 2) xr_dots(xd_dots, XD_NDOTS, 2);
        else if (what == 3) xr_pic(xd_sseg[m], xd_poff[m][0], 64, 0, 0);
        else if (what == 4) xr_outline(10, 10, 41, 41, 15, 0);
        else if (what == 5) xd_chk[0] = xr_fletcher(xd_band, 0, 16384);
        else if (what == 6) xr_spr(xd_sseg[m], xd_soff[m][2], lx, 20);
        xd_stop(slot);
    }
}

static void xd_timing(void)
{
    xd_use(4, 336, 0, 0);
    xd_strips(0, 56, 0);                 /* 0 base, colour, the whole room */
    xd_strips(1, 56, 1);                 /* 1 tree 240x272 aligned, colour */
    bx_new(0, 0, 448, 48, 1);
    xd_reps(2, 1, 35);                   /* 2 ornament 32x32 shift 3, x16 */
    xd_reps(3, 1, 32);                   /* 3 ornament aligned, x16 */
    xd_reps(4, 2, 0);                    /* 4 snow, 16 dots of 2x2, x16 */
    xd_reps(5, 3, 0);                    /* 5 thumbnail 128x96 (48 rows), x16 */
    xd_reps(6, 4, 0);                    /* 6 outline 32x32, x16 */
    xd_reps(7, 5, 0);                    /* 7 fletcher over 16 KB, x16 */
    xd_reps(8, 6, 37);                   /* 8 tiny 8x5 shift 5, x16 */
    xd_use(1, 336, 0, 0);
    xd_strips(9, 224, 0);                /* 9 base, mono, the whole room */
    xd_strips(10, 224, 1);               /* 10 tree, mono */
    bx_new(0, 0, 448, 48, 0);
    xd_reps(11, 1, 35);                  /* 11 ornament mono shift 3, x16 */
    xd_reps(12, 1, 32);                  /* 12 ornament mono aligned, x16 */
    xd_use(4, 245, 0, 0);
    xd_strips(13, 56, 0);                /* 13 base, EGA rows */
    xd_strips(14, 56, 1);                /* 14 tree, EGA rows */
    xd_t(15);                            /* 15 decimate one plane to 245 */
    xd_go();
    xr_decimate(xd_bseg[0]);
    xd_stop(15);
    xd_baseR = 0;
    if (os88_file_write("XDTIME.BIN", xd_tm, sizeof(xd_tm))) xd_fail++;
}

/* ---- the look: a room through the ordinary strip loop ----------------- */
static struct os88_pt xd_org;
static struct os88_size xd_sz;

static void xd_room(int vx, int vy)
{
    int m;
    m = xd_np == 1;
    xr_base();
    xr_dots(xd_dots, XD_NDOTS, 2);
    xr_spr(xd_sseg[m], xd_soff[m][3], 0, 300);
    xr_spr(xd_sseg[m], xd_soff[m][0], 104, 40);
    xr_spr(xd_sseg[m], xd_soff[m][1], 150, 120);
    xr_spr(xd_sseg[m], xd_soff[m][1], 203, 170);
    xr_spr(xd_sseg[m], xd_soff[m][4], 260, 230);
    xr_spr(xd_sseg[m], xd_soff[m][2], 181, 90);
    xr_outline(148, 118, 183, 153, 15, 1);
    xr_pic(xd_sseg[m], xd_poff[m][0], vx + 456, vy, 0);
}

static void xd_paint(void)
{
    int x1, w, y1, y2, rows, n, vx, vy, R, h;
    os88_wm_content(xd_win, &xd_org);
    if (os88_wm_geom(xd_win, &xd_sz) != 0) return;
    x1 = xd_org.x & ~7;
    w = (xd_org.x + xd_sz.w - x1) & ~7;
    y1 = xd_org.y;
    y2 = y1 + xd_sz.h - 1;
    h = xd_sz.h;
    R = h >= 336 ? 336 : h >= 245 ? 245 : h >= 217 ? 217 : 140;
    vx = (xd_org.x + 7) & ~7;
    vy = xd_org.y;
    xd_use(xd_v.bpp >= 4 ? 4 : 1, R, vx, vy);
    rows = bx_rows(x1, y1, w, xd_sz.h);
    if (rows < 1 || w <= 0) return;
    while (y1 <= y2) {
        n = y2 - y1 + 1;
        if (n > rows) n = rows;
        bx_new(x1, y1, w, n, xd_np == 1 ? 0 : 1);
        xd_room(vx, vy);
        bx_out();
        y1 += n;
    }
}

void os88_paint(void *win) { (void)win; xd_paint(); }

void os88_onkey(int ascii, int scan, void *win)
{
    (void)ascii; (void)scan; (void)win;
}

void *os88_main(void)
{
    unsigned ok;
    os88_video(&xd_v);
    xd_band = os88_mem_claim_p(XD_BANDP);
    xd_base = os88_mem_claim_p(XD_BASEP);
    xd_sseg[0] = os88_mem_claim_p(3240);
    xd_sseg[1] = os88_mem_claim_p(1240);
    if (!xd_band || !xd_base || !xd_sseg[0] || !xd_sseg[1]) return 0;
    xd_bseg[0] = os88_seg_sub(xd_base, 0, 1176);
    xd_bseg[1] = os88_seg_sub(xd_base, 1176, 1176);
    xd_bseg[2] = os88_seg_sub(xd_base, 2352, 1176);
    xd_bseg[3] = os88_seg_sub(xd_base, 3528, 1176);
    xd_gseg = os88_seg_sub(xd_base, XD_GLASSP, 40);
    xd_gen_all();
    xd_run_script();
    /* xr_opaque against the formula: a few points of the tree and orn */
    ok = 0;
    if (xr_opaque(xd_sseg[0], xd_soff[0][0], 120, 100) != xd_opq(30, 272, 1, 120, 100)) ok++;
    if (xr_opaque(xd_sseg[0], xd_soff[0][0], 3, 3) != 0) ok++;
    if (xr_opaque(xd_sseg[1], xd_soff[1][1], 16, 16) != xd_opq(4, 32, 2, 16, 16)) ok++;
    if (xr_opaque(xd_sseg[0], xd_soff[0][1], 32, 0) != 0) ok++;
    if (xr_opaque(xd_sseg[0], xd_soff[0][1], -1, 5) != 0) ok++;
    if (xr_opaque(xd_sseg[0], xd_soff[0][0], 119, 0) != 1) ok++;
    if (ok) xd_fail++;
    xd_timing();
    xd_title[12] = '0' + xd_scenes / 10;
    xd_title[13] = '0' + xd_scenes % 10;
    if (xd_fail) { xd_title[7] = 'F'; xd_title[8] = 'A'; xd_title[9] = 'I'; xd_title[10] = 'L'; }
    xd_win = os88_wm_create(0, OS88_MBAR_H, xd_v.w, xd_v.dock_top - OS88_MBAR_H, xd_title, &xd_cls);
    return xd_win;
}
