/* xc_view.c - the colour-CGA screen's compositor in C (XMASTREE-SPEC 14, the
 * twin of 7.1-7.4): the damage queue, the logical -> screen mapping, the
 * room composed in the windowed app's order, the software pointer and the
 * effects. Colour-CGA lane.
 *
 * Everything is composed into the FRAME (xc_draw.inc) and committed as the
 * damaged rectangle only. A strip is at most XC_SLICE bytes of frame, so a
 * whole-screen repaint is ten or so strips and the loop services the music
 * and the input between them (14.4). */

int xt_quality = XT_Q_AUTO;             /* the setting (xt_fx.c is the window's) */
int xc_screen = XC_S_WELCOME;
int xc_strip, xc_tab;
int xc_px = 160, xc_py = 100, xc_pon;
int xc_sel_slot = -1, xc_pv_on;
static int xc_pv_def, xc_pv_var, xc_pv_lx, xc_pv_ly, xc_pv_valid;
const char *xc_msg;
unsigned xc_msg_t;

/* ---- the queue: SCREEN rects, x in whole bytes (4 px), inclusive ---------- */
#define XC_Q_MAX   32
#define XC_SLICE   640                  /* frame bytes a slice: 8 full rows, under ~60 ms on the XT */
static int xc_q[XC_Q_MAX][4];           /* bx1, y1, bx2, y2 */
static int xc_qn;

int xc_busy_q(void) { return xc_qn != 0; }

void xc_inval(int x1, int y1, int x2, int y2)
{
    static int nr[4];
    int i, j;
    if (x1 < 0) x1 = 0;
    if (y1 < 0) y1 = 0;
    if (x2 > XC_W - 1) x2 = XC_W - 1;
    if (y2 > XC_H - 1) y2 = XC_H - 1;
    if (x2 < x1 || y2 < y1) return;
    nr[0] = x1 >> 2; nr[1] = y1; nr[2] = x2 >> 2; nr[3] = y2;
    i = 0;
    while (i < xc_qn) {                 /* absorb what it overlaps or touches */
        if (xc_q[i][0] <= nr[2] + 1 && nr[0] <= xc_q[i][2] + 1
            && xc_q[i][1] <= nr[3] + 1 && nr[1] <= xc_q[i][3] + 1) {
            if (xc_q[i][0] < nr[0]) nr[0] = xc_q[i][0];
            if (xc_q[i][1] < nr[1]) nr[1] = xc_q[i][1];
            if (xc_q[i][2] > nr[2]) nr[2] = xc_q[i][2];
            if (xc_q[i][3] > nr[3]) nr[3] = xc_q[i][3];
            xc_qn--;
            for (j = 0; j < 4; j++) xc_q[i][j] = xc_q[xc_qn][j];
            i = 0;
            continue;
        }
        i++;
    }
    if (xc_qn == XC_Q_MAX) {            /* full: fold into the newest */
        i = xc_qn - 1;
        if (xc_q[i][0] < nr[0]) nr[0] = xc_q[i][0];
        if (xc_q[i][1] < nr[1]) nr[1] = xc_q[i][1];
        if (xc_q[i][2] > nr[2]) nr[2] = xc_q[i][2];
        if (xc_q[i][3] > nr[3]) nr[3] = xc_q[i][3];
        xc_qn--;
    }
    for (j = 0; j < 4; j++) xc_q[xc_qn][j] = nr[j];
    xc_qn++;
}

/* The windowed app's stopwatch (xt_native.inc, XMASTREE-SPEC 7.3), with the
 * same slots: INPUT marked by the interface, FIRST at the end of the first
 * slice after it, DONE when the queue drains, SLICE each slice, FULL a
 * whole-screen invalidate to drained. tests/xmascga4perf.py reads _xt_pf. */
int xc_pf_first, xc_pf_done, xc_pf_full;
void xc_pf_input(void) { xt_pf_mark(XT_PF_INPUT); xc_pf_first = 1; xc_pf_done = 1; }

void xc_inval_all(void)
{
    xc_qn = 0;
    xc_inval(0, 0, XC_W - 1, XC_H - 1);
    xt_pf_mark(XT_PF_FULL); xc_pf_full = 1;
}

/* the scene's hook (xt_scene.h): a LOGICAL rect -> the screen pixels a
 * sprite there can reach (sprites are rounded up to whole bytes and rows) */
void xt_dirty(XTInt x1, XTInt y1, XTInt x2, XTInt y2)
{
    xc_inval(XC_SX(x1) - 1, XC_SY(y1) - 1, XC_SX(x2) + 4, XC_SY(y2) + 2);
}

void xt_dirty_room_all(void) { xc_inval_all(); }

/* ---- the software pointer ---------------------------------------------------
 * Not composed into the frame: shown by drawing it INTO the frame, committing
 * its little box and taking the frame's bytes back, so the frame stays the
 * picture without it and hiding it is one commit of the box. */
static unsigned char xc_pbuf[3 * 12];
static int xc_pbx, xc_pby, xc_pnb, xc_pnr;
static unsigned char xc_prec[4 + 11 * 4];       /* a 2bpp sprite record */
static const char *const xc_parrow[11] = {
    "X.......", "XX......", "XYX.....", "XYYX....", "XYYYX...", "XYYYYX..",
    "XYYYYYX.", "XYYYXXXX", "XYXYX...", "XX.XYX..", "....XX.."};

static void xc_ptr_build(void)
{
    int r, c, m, k;
    xc_prec[0] = 2; xc_prec[1] = 2; xc_prec[2] = 11; xc_prec[3] = 0;
    for (r = 0; r < 11; r++)
        for (k = 0; k < 2; k++) {
            m = 0; c = 0;
            for (c = 0; c < 4; c++) {
                m <<= 2;
                if (xc_parrow[r][k * 4 + c] != '.') m |= 3;
            }
            xc_prec[4 + r * 4 + k] = (unsigned char)m;
            m = 0;
            for (c = 0; c < 4; c++) {
                m <<= 2;
                if (xc_parrow[r][k * 4 + c] == 'Y') m |= XC_YELLOW;
            }
            xc_prec[4 + r * 4 + 2 + k] = (unsigned char)m;
        }
}

static void xc_ptr_draw(void)
{
    xc_pbx = xc_px >> 2; xc_pby = xc_py;
    xc_pnb = 3; if (xc_pbx + 3 > XC_STRIDE) xc_pnb = XC_STRIDE - xc_pbx;
    xc_pnr = 11; if (xc_pby + 11 > XC_H) xc_pnr = XC_H - xc_pby;
    xc_grab(xc_pbuf, xc_pbx, xc_pby, xc_pnb, xc_pnr, 0);
    xc_clip(0, 0, XC_W - 1, XC_H - 1);
    xc_spr(xc_ds(), (unsigned)xc_prec, xc_px, xc_py);
    xc_commit(xc_pbx, xc_pby, xc_pbx + xc_pnb - 1, xc_pby + xc_pnr - 1);
    xc_grab(xc_pbuf, xc_pbx, xc_pby, xc_pnb, xc_pnr, 1);
    xc_pon = 1;
}

void xc_ptr_hide(void)
{
    if (!xc_pon) return;
    xc_commit(xc_pbx, xc_pby, xc_pbx + xc_pnb - 1, xc_pby + xc_pnr - 1);
    xc_pon = 0;
}

void xc_ptr_move(int x, int y)
{
    if (x < 0) x = 0;
    if (x > XC_W - 1) x = XC_W - 1;
    if (y < 0) y = 0;
    if (y > XC_H - 1) y = XC_H - 1;
    if (xc_pon && x == xc_px && y == xc_py) return;
    xc_ptr_hide();
    xc_px = x; xc_py = y;
    if (xc_screen != XC_S_CELEB) xc_ptr_draw();
}

/* ---- sprites of the bank --------------------------------------------------------- */
static unsigned char xc_sh[4];
int xc_sw, xc_shh;                      /* the last sprite's screen size */

/* sprite `spr`'s record: offset in xt_spr_seg, size in xc_sw/xc_shh; 0 none */
static unsigned xc_spr_at(unsigned spr)
{
    unsigned off;
    off = xt_spr_at(spr);
    if (!off) return 0;
    os88_seg_get(xc_sh, xt_spr_seg, off, 4);
    if (!(xc_sh[1] & 2)) return 0;      /* not a depth-2 record */
    xc_sw = xc_sh[0] * 4; xc_shh = xc_sh[2] | (xc_sh[3] << 8);
    return off;
}

/* draw sprite `spr` with its top left at the LOGICAL point (lx, ly), or
 * centred on it when centre is set; skipped when it misses the clip */
static void xc_lspr(unsigned spr, int lx, int ly, int centre)
{
    unsigned off;
    int sx, sy;
    off = xc_spr_at(spr);
    if (!off) return;
    sx = XC_SX(lx); sy = XC_SY(ly);
    if (centre) { sx -= xc_sw >> 1; sy -= xc_shh >> 1; }
    if (sx > xc_cx2 || sx + xc_sw <= xc_cx1 || sy > xc_cy2 || sy + xc_shh <= xc_cy1) return;
    xc_spr(xt_spr_seg, off, sx, sy);
}

/* A palette cell: def's icon (the bank's icons table) or its variant's own
 * sprite, centred in the screen box (x, y, w, h) and cut to it. */
/* A palette cell's icon. The lookup (the def, the bank's icons table, the
 * sprite table) was most of a cell's cost on the XT, so a def's first look
 * is kept: its record's offset in the bank and its size. Offsets survive a
 * compaction (the bank's SEGMENT is asked each time); xc_icon_flush drops
 * the cache when the bank is (re)opened. A picked colour (var > 0) is
 * looked up each time. */
#define XC_ICON_N 64
static unsigned xc_ic_off[XC_ICON_N];
static unsigned char xc_ic_w[XC_ICON_N], xc_ic_h[XC_ICON_N];
void xc_icon_flush(void) { os88_memset(xc_ic_off, 0, sizeof(xc_ic_off)); }

/* def's icon (colour var): its record's offset in xt_spr_seg and its size
 * in xc_sw/xc_shh, kept for var 0; 0 = none */
static unsigned xc_icon_look(int def, int var)
{
    XTDef *d;
    unsigned spr, off, seg;
    static unsigned char ic[2];
    seg = xt_bank_seg();
    if (var == 0 && def > 0 && def < XC_ICON_N && xc_ic_off[def] && seg) {
        xt_spr_seg = seg;
        xc_sw = xc_ic_w[def]; xc_shh = xc_ic_h[def];
        return xc_ic_off[def];
    }
    d = xt_def((XTWord)def);
    if (!d) return 0;
    spr = d->spr0 + var * d->nframes;
    if (seg && var == 0) {              /* the icons table (4.3), by def index */
        os88_seg_get(ic, seg, 10, 2);
        off = ic[0] | (ic[1] << 8);
        if (off) {
            os88_seg_get(ic, seg, off + 2 * (unsigned)(xt_def_ix[def] - 1), 2);
            if ((ic[0] & ic[1]) != 0xFF) spr = ic[0] | (ic[1] << 8);
        }
    }
    off = xc_spr_at(spr);
    if (off && var == 0 && def > 0 && def < XC_ICON_N && xt_spr_seg == seg && xc_sw < 256 && xc_shh < 256) {
        xc_ic_off[def] = off; xc_ic_w[def] = (unsigned char)xc_sw; xc_ic_h[def] = (unsigned char)xc_shh;
    }
    return off;
}

/* the palette's defs looked up once, before the bracket (ovl_xc_palette_build) */
void xc_icon_warm(int def) { xc_icon_look(def, 0); }

void xc_draw_icon(int def, int var, int x, int y, int w, int h)
{
    unsigned off;
    off = xc_icon_look(def, var);
    if (!off) return;
    xc_clip(x, y, x + w - 1, y + h - 1);
    xc_spr(xt_spr_seg, off, x + ((w - xc_sw) >> 1), y + ((h - xc_shh) >> 1));
}

/* ---- the room's items ------------------------------------------------------------- */
static int xc_lit(int slot);

/* garlands are stamped along their path; light strings are a bulb a point */
static void xc_path_item(int slot, XTDef *d, int surf)
{
    unsigned off, n, j, k, steps;
    int tx, ty, ax, ay, bx, by, dx, dy, adx, ady, spr, var, col, fr;
    var = xt_item[slot].var;
    off = xt_tree_path((XTWord)((xt_item[slot].attach >> 4)
                        + (surf == XT_S_STRING ? xt_tm_b(XT_TM_NDRAPE) : 0)));
    if (!off) return;
    n = xt_tm_b(off);
    tx = xt_tree_x() - d->px; ty = xt_tree_y() - d->py;
    ax = (int)xt_tm_b(off + 1); ay = 2 * (int)xt_tm_b(off + 2);
    if (surf == XT_S_STRING) {
        fr = xc_lit(slot);
        for (j = 0; j < n; j++) {
            ax = (int)xt_tm_b(off + 1 + 2 * j); ay = 2 * (int)xt_tm_b(off + 2 + 2 * j);
            col = var == 0 ? (int)(j & 3) : var == 1 ? 1 : var == 2 ? ((j & 1) ? 2 : 0) : ((j & 1) ? 1 : 3);
            if (XT_FX_LIGHTS(xt_fx) == XT_LIGHTS_TWINKLE) fr = ((j + (unsigned)xc_lit(slot)) & 1);
            xc_lspr(d->spr0 + col * d->nframes + fr, tx + ax, ty + ay, 0);
        }
        return;
    }
    spr = d->spr0 + var * d->nframes;
    for (j = 1; j < n; j++) {
        bx = (int)xt_tm_b(off + 1 + 2 * j); by = 2 * (int)xt_tm_b(off + 2 + 2 * j);
        dx = bx - ax; dy = by - ay;
        adx = dx < 0 ? -dx : dx; ady = dy < 0 ? -dy : dy;
        steps = (unsigned)((adx > ady ? adx : ady) / 6 + 1);
        for (k = 0; k < steps; k++)
            xc_lspr(spr, tx + ax + dx * (int)k / (int)steps, ty + ay + dy * (int)k / (int)steps, 0);
        ax = bx; ay = by;
    }
    xc_lspr(spr, tx + ax, ty + ay, 0);
}

static int xc_fx_frame(int slot, int nframes);

static void xc_item(int slot)
{
    XTDef *d;
    int surf, x, y, spr, var;
    d = xt_def(xt_item[slot].def);
    if (!d) return;
    surf = xt_item[slot].attach & 7;
    if (surf == XT_S_DRAPE || surf == XT_S_STRING) { xc_path_item(slot, d, surf); return; }
    x = (int)xt_item[slot].x; y = (int)xt_item[slot].y;
    if (d->flags & XT_DF_SNAPBASE) { x = xt_tree_base_x(); y = xt_tree_base_y(); }
    else if (surf >= XT_S_TREE) { x += xt_tree_x(); y += xt_tree_y(); }
    var = xt_item[slot].var;
    if (surf == XT_S_TOPPER) {          /* its look on this tree: xt_look (qa1-12) */
        xt_look(d, var, surf, x, y);
        xc_lspr(xt_look_spr, xt_look_x, xt_look_y, 0);
        return;
    }
    spr = d->spr0 + var * d->nframes + xc_fx_frame(slot, d->nframes);
    xc_lspr((unsigned)spr, x - d->px, y - d->py, 0);
}

/* the selection frame and the placement preview (7.1's overlay) */
static void xc_box(int x1, int y1, int x2, int y2, int c, int dash)
{
    xc_hline(x1, x2, y1, c, dash); xc_hline(x1, x2, y2, c, dash);
    xc_vline(x1, y1, y2, c, dash); xc_vline(x2, y1, y2, c, dash);
}

static void xc_overlay(void)
{
    XTDef *d;
    int x1, y1, x2, y2;
    if (xc_sel_slot >= 0) {
        xt_bounds_item((XTWord)xc_sel_slot);
        if (xt_bx2 >= xt_bx1) {
            x1 = XC_SX(xt_bx1) - 1; y1 = XC_SY(xt_by1) - 1;
            x2 = XC_SX(xt_bx2) + 2; y2 = XC_SY(xt_by2) + 1;
            xc_box(x1 - 1, y1 - 1, x2 + 1, y2 + 1, XC_BLACK, 0);
            xc_box(x1, y1, x2, y2, XC_YELLOW, 0);
        }
    }
    if (xc_pv_on) {
        d = xt_def((XTWord)xc_pv_def);
        if (!d) return;
        xt_look(d, xc_pv_var, -1, xc_pv_lx, xc_pv_ly);     /* qa1-12 */
        x1 = xt_look_x; y1 = xt_look_y;
        xc_lspr(xt_look_spr, x1, y1, 0);
        x2 = XC_SX(x1 + xt_look_w - 1) + 2; y2 = XC_SY(y1 + xt_look_h - 1) + 1;
        x1 = XC_SX(x1) - 1; y1 = XC_SY(y1) - 1;
        if (xc_pv_valid) {
            xc_box(x1 - 1, y1 - 1, x2 + 1, y2 + 1, XC_BLACK, 0);
            xc_box(x1, y1, x2, y2, XC_GREEN, 0);
        } else xc_box(x1, y1, x2, y2, XC_RED, 1);
    }
}

static void xc_dirty_box(int lx1, int ly1, int lx2, int ly2)
{
    xc_inval(XC_SX(lx1) - 3, XC_SY(ly1) - 3, XC_SX(lx2) + 6, XC_SY(ly2) + 4);
}

static void xc_dirty_sel(int slot)
{
    if (slot < 0) return;
    xt_bounds_item((XTWord)slot);
    if (xt_bx2 >= xt_bx1) xc_dirty_box(xt_bx1, xt_by1, xt_bx2, xt_by2);
}

void xc_sel(int slot)
{
    if (slot == xc_sel_slot) return;
    xc_dirty_sel(xc_sel_slot);
    xc_sel_slot = slot;
    xc_dirty_sel(slot);
}

static void xc_dirty_pv(void)
{
    XTDef *d;
    if (!xc_pv_on) return;
    d = xt_def((XTWord)xc_pv_def);
    if (!d) return;
    xt_look(d, xc_pv_var, -1, xc_pv_lx, xc_pv_ly);
    xc_dirty_box(xt_look_x, xt_look_y, xt_look_x + xt_look_w - 1, xt_look_y + xt_look_h - 1);
}

void xc_pv(int def, int var, int lx, int ly, int valid)
{
    if (xc_pv_on && def == xc_pv_def && var == xc_pv_var && lx == xc_pv_lx
        && ly == xc_pv_ly && valid == xc_pv_valid) return;
    xc_dirty_pv();
    xc_pv_on = 1; xc_pv_def = def; xc_pv_var = var;
    xc_pv_lx = lx; xc_pv_ly = ly; xc_pv_valid = valid;
    xc_dirty_pv();
}

void xc_pv_off(void)
{
    if (!xc_pv_on) return;
    xc_dirty_pv();
    xc_pv_on = 0;
}

/* ---- effects (7.4 at depth 2) ------------------------------------------------- */
static int xc_qeff, xc_fx_ticks, xc_fx_phase, xc_snow_n, xc_fire_shown = -1;
static int xc_snow_xy[XT_SNOW_POOL * 2];
static int xc_twinkle_s, xc_cat_frame, xc_cat_ticks;
static unsigned char xc_string_lit[XT_ITEMS_MAX / 8];
static unsigned xc_fx_last;
static int xc_gx, xc_gy, xc_gwb, xc_gh;
static const int xc_snow_per_q[4] = {0, XT_SNOW_LOW, XT_SNOW_NORMAL, XT_SNOW_HIGH};
static const int xc_rate_per_q[4] = {0, 4, 2, 1};

int xc_fx_tier(void)
{
    if (xt_quality != XT_Q_AUTO) return xt_quality;
    if (!xc_qeff) xc_qeff = os88_cpu() == OS88_CPU_8086 ? XT_Q_LOW : XT_Q_NORMAL;
    return xc_qeff;
}

static int xc_glass_box(void)
{
    if (!xt_base) return 0;
    xc_gx = (int)xt_rm_w(XT_RM_GLASS); xc_gy = (int)xt_rm_w(XT_RM_GLASS + 2);
    xc_gwb = (int)xt_rm_b(XT_RM_GLASS + 4); xc_gh = (int)xt_rm_w(XT_RM_GLASS + 6);
    return xc_gwb && xc_gh;
}

static unsigned xc_glass_seg(void)
{
    if (!xt_glass_paras || !xt_base) return 0;
    return os88_seg_sub(xt_base, XC_PIC_PARAS, xt_glass_paras);
}

static void xc_dot_dirty(int x, int y)
{
    int sx, sy;
    sx = XC_SX(x); sy = XC_SY(y);
    xc_inval(sx, sy, sx + 1, sy);
}

static void xc_snow_spawn(int i, int anywhere)
{
    xc_snow_xy[i * 2] = xc_gx + (int)((unsigned)os88_rand() % (unsigned)(xc_gwb * 8 - 2));
    xc_snow_xy[i * 2 + 1] = xc_gy + (anywhere ? (int)((unsigned)os88_rand() % (unsigned)xc_gh) : 0);
}

void xc_fx_reset(void)
{
    int i, want;
    for (i = 0; i < xc_snow_n; i++) xc_dot_dirty(xc_snow_xy[i * 2], xc_snow_xy[i * 2 + 1]);
    xc_snow_n = 0;
    xc_fire_shown = -1;
    want = (xt_fx & XT_FX_SNOW) && xc_glass_box() ? xc_snow_per_q[xc_fx_tier()] : 0;
    for (i = 0; i < want; i++) xc_snow_spawn(i, 1);
    xc_snow_n = want;
    for (i = 0; i < xc_snow_n; i++) xc_dot_dirty(xc_snow_xy[i * 2], xc_snow_xy[i * 2 + 1]);
}

static int xc_hx, xc_hy, xc_hw, xc_hh;
static int xc_heat_box(void)
{
    if (!xt_base || !(xt_rm_b(XT_RM_FLAGS) & XT_RF_HEAT)) return 0;
    xc_hx = (int)xt_rm_w(XT_RM_HEAT); xc_hy = (int)xt_rm_w(XT_RM_HEAT + 2);
    xc_hw = (int)xt_rm_w(XT_RM_HEAT + 4); xc_hh = (int)xt_rm_w(XT_RM_HEAT + 6);
    return xc_hw > 0 && xc_hh > 0;
}

static int xc_lit(int slot)
{
    if (XT_FX_LIGHTS(xt_fx) == XT_LIGHTS_OFF) return 0;
    if (XT_FX_LIGHTS(xt_fx) == XT_LIGHTS_STEADY) return 1;
    return (xc_string_lit[slot >> 3] >> (slot & 7)) & 1;
}

static int xc_fx_frame(int slot, int nframes)
{
    if (nframes <= 1) return 0;
    if (xt_item[slot].def == XT_DEF_CAT) return xc_cat_frame % nframes;
    return (xc_fx_phase + slot) % nframes;
}

static void xc_dirty_slot(int slot)
{
    xt_bounds_item((XTWord)slot);
    if (xt_bx2 >= xt_bx1) xt_dirty(xt_bx1, xt_by1, xt_bx2, xt_by2);
}

/* The effects' clock, polled from the bracket's loop (14.4): a step at the
 * tier's rate moves state and dirties only the cells that changed. Not while
 * a panel covers the room, nor while a big repaint is queued. */
void xc_fx_tick(void)
{
    unsigned now;
    int i, x, y, nx, ny, pos, n, slot, def, strings, f;
    XTDef *d;
    now = os88_ticks();
    if (now == xc_fx_last) return;
    xc_fx_last = now;
    if (!xt_base || (xc_screen != XC_S_EDIT && xc_screen != XC_S_CELEB)) return;
    if (xc_qn > 2) return;
    if (xc_cat_ticks) xc_cat_ticks--;
    if (++xc_fx_ticks < xc_rate_per_q[xc_fx_tier()]) return;
    xc_fx_ticks = 0;
    xc_fx_phase++;
    if (xc_snow_n && xc_glass_box()) {
        for (i = 0; i < xc_snow_n; i++) {
            x = xc_snow_xy[i * 2]; y = xc_snow_xy[i * 2 + 1];
            ny = y + 2 + ((xc_fx_phase + i) & 1) * 2;
            nx = x + (((xc_fx_phase >> 1) + i) % 3) - 1;
            if (nx < xc_gx) nx = xc_gx;
            if (nx > xc_gx + xc_gwb * 8 - 2) nx = xc_gx + xc_gwb * 8 - 2;
            xc_dot_dirty(x, y);
            if (ny > xc_gy + xc_gh - 2) xc_snow_spawn(i, 0);
            else { xc_snow_xy[i * 2] = nx; xc_snow_xy[i * 2 + 1] = ny; }
            xc_dot_dirty(xc_snow_xy[i * 2], xc_snow_xy[i * 2 + 1]);
        }
    } else if ((xt_fx & XT_FX_SNOW) && xc_glass_box()) xc_fx_reset();
    if ((xt_fx & XT_FX_FIRE) && xc_heat_box()) {
        f = xc_fx_phase % 3;
        if (f != xc_fire_shown) {
            xc_fire_shown = f;
            xt_dirty(xc_hx, xc_hy, xc_hx + xc_hw - 1, xc_hy + xc_hh - 1);
        }
    } else if (xc_fire_shown >= 0) {
        xc_fire_shown = -1;
        if (xc_heat_box()) xt_dirty(xc_hx, xc_hy, xc_hx + xc_hw - 1, xc_hy + xc_hh - 1);
    }
    n = (int)xt_nitems;
    strings = 0;
    for (pos = 0; pos < n; pos++) {
        slot = (int)xt_scene_order((XTWord)pos);
        def = xt_item[slot].def;
        if (def == XT_DEF_STRING) {
            if (XT_FX_LIGHTS(xt_fx) != XT_LIGHTS_TWINKLE) continue;
            if (strings++ != xc_twinkle_s) continue;
            xc_string_lit[slot >> 3] ^= (unsigned char)(1 << (slot & 7));
            xc_dirty_slot(slot);
        } else if (def == XT_DEF_CAT) {
            if (xc_cat_ticks) continue;
            xc_cat_frame++;
            xc_dirty_slot(slot);
        } else {
            d = xt_def((XTWord)def);
            if (d && d->nframes > 1) xc_dirty_slot(slot);
        }
    }
    if (strings) { xc_twinkle_s++; if (xc_twinkle_s >= strings) xc_twinkle_s = 0; }
    if (!xc_cat_ticks) xc_cat_ticks = XT_CAT_IDLE_TICKS;
}

/* snow where the glass is, then the flame (7.1 steps 2, 3) */
static void xc_fx_compose(void)
{
    unsigned g, off;
    int i, x, y, f;
    if (xc_snow_n && xc_glass_box()) {
        g = xc_glass_seg();
        for (i = 0; g && i < xc_snow_n; i++) {
            x = xc_snow_xy[i * 2] - xc_gx; y = xc_snow_xy[i * 2 + 1] - xc_gy;
            if (x < 0 || y < 0 || y >= xc_gh || x >= xc_gwb * 8) continue;
            if (!(os88_peek(g, (unsigned)(y * xc_gwb + (x >> 3))) & (0x80 >> (x & 7)))) continue;
            x = XC_SX(xc_snow_xy[i * 2]); y = XC_SY(xc_snow_xy[i * 2 + 1]);
            xc_dot(x, y, XC_YELLOW);
            xc_dot(x + 1, y, XC_YELLOW);
        }
    }
    if (xc_fire_shown >= 0 && xc_heat_box()) {
        f = xc_hw < 48 ? 0 : xc_hw < 80 ? 1 : 2;
        off = xc_spr_at(XT_SPR_FLAME + f * 3 + xc_fire_shown);
        if (!off) return;
        x = XC_SX(xc_hx) + ((XC_SX(xc_hx + xc_hw) - XC_SX(xc_hx) - xc_sw) >> 1);
        y = XC_SY(xc_hy + xc_hh) - xc_shh;
        xc_spr(xt_spr_seg, off, x, y);
    }
}

/* ---- one strip -------------------------------------------------------------------- */
int xc_room_drawn(void) { return xc_screen == XC_S_EDIT || xc_screen == XC_S_CELEB || xc_screen == XC_S_ASK; }

static void xc_compose(int bx1, int y1, int bx2, int y2)
{
    int pos, n, nb;
    xc_clip(bx1 * 4, y1, bx2 * 4 + 3, y2);
    if (!xc_room_drawn()) {
        xt_pf_mark(XT_PF_PHASE);
        xc_ui_compose(y1, y2);
        xt_pf_add(XT_PF_UI, XT_PF_PHASE);
        return;
    }
    if (xc_strip && y1 >= XC_STRIP_Y && xc_screen == XC_S_EDIT) {
        xt_pf_mark(XT_PF_PHASE);
        xc_ui_strip(y1, y2);            /* opaque: the room under it is not composed */
        xt_pf_add(XT_PF_UI, XT_PF_PHASE);
        return;
    }
    xt_pf_mark(XT_PF_PHASE);
    if (xt_base) xc_copy(xt_base, bx1, y1, bx2, y2);
    else xc_fill(bx1 * 4, y1, bx2 * 4 + 3, y2, XC_BLACK);
    if (xt_base && xt_tree_seg) {
        xc_fx_compose();
        n = (int)xt_nitems;
        nb = (int)xt_scene_nbelow();
        for (pos = 0; pos < nb; pos++) xc_item((int)xt_scene_order((XTWord)pos));
        xt_pf_mark(12);                 /* slot 12: the tree sprite alone */
        xc_spr(xt_tree_seg, 0, XC_SX(xt_tree_x()), XC_SY(xt_tree_y()));
        xt_pf_add(12, 12);
        for (pos = nb; pos < n; pos++) xc_item((int)xt_scene_order((XTWord)pos));
        if (xc_screen != XC_S_CELEB) xc_overlay();
    }
    xt_pf_add(XT_PF_COMPOSE, XT_PF_PHASE);
    xc_clip(bx1 * 4, y1, bx2 * 4 + 3, y2);
    xt_pf_mark(XT_PF_PHASE);
    xc_ui_strip(y1, y2);
    xt_pf_add(XT_PF_UI, XT_PF_PHASE);
}

static int xc_band_end(int y)
{
    if (y < XC_CELL_Y) return XC_CELL_Y - 1;
    if (y < XC_CELL_Y + XC_CELL_H) return XC_CELL_Y + XC_CELL_H - 1;
    if (y < XC_STAT_Y) return XC_STAT_Y - 1;
    return XC_H - 1;
}

/* One strip of the queue: at most XC_SLICE frame bytes, composed, committed,
 * and the pointer put back over it when they meet. */
void xc_drain(void)
{
    int bx1, y1, bx2, y2, n, w;
    if (!xc_qn) return;
    bx1 = xc_q[0][0]; y1 = xc_q[0][1]; bx2 = xc_q[0][2]; y2 = xc_q[0][3];
    w = bx2 - bx1 + 1;
    n = XC_SLICE / w;
    if (n < 1) n = 1;
    if (y1 + n - 1 < y2) y2 = y1 + n - 1;
    /* the strip's bands are slices of their own - the tabs, each row of
     * cells, the status line - so a band's icons and text are drawn once and
     * the room is never composed under it */
    if (xc_strip && xc_screen == XC_S_EDIT && xc_room_drawn()) {
        if (y1 < XC_STRIP_Y) { if (y2 >= XC_STRIP_Y) y2 = XC_STRIP_Y - 1; }
        else y2 = xc_q[0][3] < xc_band_end(y1) ? xc_q[0][3] : xc_band_end(y1);
        /* a row of cells is eight icons, ~70 ms on the XT: wider than half
         * the screen it goes as two slices of four cells (40 bytes, a cell
         * boundary), the rows under the band queued on their own. Only the
         * icon tabs: a text tab's lines cross that boundary, and a line cut
         * sideways takes xc_text's slow body twice */
        if (xc_tab <= XC_T_LIGHTS && y1 >= XC_CELL_Y && y1 < XC_STAT_Y && w > 40
            && xc_qn + 2 <= XC_Q_MAX) {
            if (xc_q[0][3] > y2) {
                xc_q[xc_qn][0] = bx1; xc_q[xc_qn][1] = y2 + 1;
                xc_q[xc_qn][2] = bx2; xc_q[xc_qn][3] = xc_q[0][3];
                xc_qn++;
            }
            xc_q[xc_qn][0] = bx1 + 40; xc_q[xc_qn][1] = y1;
            xc_q[xc_qn][2] = bx2; xc_q[xc_qn][3] = y2;
            xc_qn++;
            bx2 = bx1 + 39;
            xc_q[0][2] = bx2; xc_q[0][3] = y2;
        }
    }
    xt_pf_mark(XT_PF_SLICE);
    xc_compose(bx1, y1, bx2, y2);
    xt_pf_mark(XT_PF_PHASE);
    xc_commit(bx1, y1, bx2, y2);
    xt_pf_add(XT_PF_OUT, XT_PF_PHASE);
    xt_pf_span(XT_PF_SLICE, XT_PF_SLICE);
    if (xc_pf_first) { xc_pf_first = 0; xt_pf_span(XT_PF_FIRST, XT_PF_INPUT); }
    xc_q[0][1] = y2 + 1;
    if (xc_q[0][1] > xc_q[0][3]) {
        xc_qn--;
        if (xc_qn) { xc_q[0][0] = xc_q[xc_qn][0]; xc_q[0][1] = xc_q[xc_qn][1];
                     xc_q[0][2] = xc_q[xc_qn][2]; xc_q[0][3] = xc_q[xc_qn][3]; }
    }
    if (xc_pon && xc_pbx <= bx2 && xc_pbx + xc_pnb - 1 >= bx1
        && xc_pby <= y2 && xc_pby + xc_pnr - 1 >= y1) xc_ptr_draw();
    if (!xc_qn) {
        if (xc_pf_done) { xc_pf_done = 0; xt_pf_span(XT_PF_DONE, XT_PF_INPUT); }
        if (xc_pf_full) { xc_pf_full = 0; xt_pf_span(XT_PF_FULL, XT_PF_FULL); }
    }
}

/* the scene's per-pixel hit test (xt_scene.h): the slot's 2bpp mask under the
 * room point (x, y), mapped to the screen */
int xt_px_opaque(XTWord slot, XTInt x, XTInt y)
{
    XTDef *d;
    unsigned off;
    int surf, ox, oy, sx, sy, var;
    static unsigned char mb[1];
    d = xt_def(xt_item[slot].def);
    if (!d) return 0;
    surf = xt_item[slot].attach & 7;
    if (surf == XT_S_DRAPE || surf == XT_S_STRING) return 1;   /* the bounds will do */
    ox = (int)xt_item[slot].x; oy = (int)xt_item[slot].y;
    if (d->flags & XT_DF_SNAPBASE) { ox = xt_tree_base_x(); oy = xt_tree_base_y(); }
    else if (surf >= XT_S_TREE) { ox += xt_tree_x(); oy += xt_tree_y(); }
    ox -= d->px; oy -= d->py;
    var = xt_item[slot].var;
    off = xc_spr_at(d->spr0 + var * d->nframes);
    if (!off) return 0;
    sx = XC_SX(x) - XC_SX(ox); sy = XC_SY(y) - XC_SY(oy);
    if (sx < 0 || sy < 0 || sx >= xc_sw || sy >= xc_shh) return 0;
    os88_seg_get(mb, xt_spr_seg, off + 4 + (unsigned)sy * (unsigned)(xc_sw >> 1) + (unsigned)(sx >> 2), 1);
    return (mb[0] >> (6 - 2 * (sx & 3))) & 3 ? 1 : 0;
}

void xc_status(const char *s)
{
    xc_msg = s;
    xc_msg_t = os88_ticks();
    xc_inval(0, XC_STAT_Y - 8, XC_W - 1, XC_H - 1);   /* Welcome says it a row higher */
}
