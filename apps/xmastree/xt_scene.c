/* Scene model: state, definitions, room/tree meta, draw order, geometry,
 * placement test and hit test. XMASTREE-SPEC 4.5, 4.6, 5.3, 6.
 * OS-free: no os88_* call but memset/memcpy. See xt_scene.h for the contract. */
#include "xt_scene.h"

/* ------------------------------------------------------------------ state */
XTItem xt_item[XT_ITEMS_MAX];
XTByte xt_room, xt_tree, xt_anchor, xt_fx, xt_nitems;
char xt_name[XT_NAME_LEN];
XTWord xt_rev, xt_saved_rev;
XTByte xt_readonly;
XTByte xt_scratch[XT_TREEMETA_MAX];
XTByte xt_scr_kind;
XTWord xt_scr_id;
static XTByte xt_rmbuf[XT_ROOMMETA_MAX];
static XTByte xt_tmbuf[XT_TREEMETA_MAX];
const XTByte *xt_vrm = xt_rmbuf;
const XTByte *xt_vtm = xt_tmbuf;
static XTByte xt_ord[XT_ITEMS_MAX];
static XTWord xt_nord, xt_nbel;
XTInt xt_bx1, xt_by1, xt_bx2, xt_by2;
XTInt xt_pt_x, xt_pt_y, xt_pt_rx, xt_pt_ry;
XTInt xt_pt_bx1, xt_pt_by1, xt_pt_bx2, xt_pt_by2;
XTByte xt_pt_attach, xt_pt_reason;
XTByte xt_pt_rec[8];

#define VRB(o) (xt_vrm[(o)])
#define VRW(o) xt_rd16(xt_vrm + (o))
#define VTB(o) (xt_vtm[(o)])
#define VTW(o) xt_rd16(xt_vtm + (o))

/* -------------------------------------------------------- byte packing */
XTWord xt_rd16(const XTByte *p) { return (XTWord)(p[0] | ((XTWord)p[1] << 8)); }
void xt_wr16(XTByte *p, XTWord v) { p[0] = (XTByte)(v & 255); p[1] = (XTByte)((v >> 8) & 255); }

/* The in-memory XTItem IS the 8-byte record of 6.1 (def, var, x, y, attach,
 * seq: 1+1+2+2+1+1 with no padding, little-endian on the 8086 and on every
 * host the harness runs on; the harness checks the offsets). The SAVE image
 * (xt_codec.c) is written and read through explicit offsets all the same. */
void xt_item_pack(XTByte *d, XTWord s) { os88_memcpy(d, &xt_item[s], 8); }

/* --------------------------------------------------------- definitions */
static XTDef xt_dcache;
static XTByte xt_dvalid;
static XTByte xt_dbuf[16];

void xt_def_flush(void) { xt_dvalid = 0; }

XTDef *xt_def(XTWord id)
{
    if (xt_dvalid && xt_dcache.id == id) return &xt_dcache;
    xt_dvalid = 0;
    if (id == 0 || id > 255 || !xt_defrec(id, xt_dbuf) || xt_dbuf[0] != id) return 0;
    xt_dcache.id = xt_dbuf[0]; xt_dcache.cat = xt_dbuf[1]; xt_dcache.surf = xt_dbuf[2];
    xt_dcache.flags = xt_dbuf[3]; xt_dcache.nvar = xt_dbuf[4]; xt_dcache.nframes = xt_dbuf[5];
    xt_dcache.spr0 = xt_rd16(xt_dbuf + 6);
    xt_dcache.w = xt_dbuf[8]; xt_dcache.h = xt_dbuf[9];
    xt_dcache.px = xt_dbuf[10]; xt_dcache.py = xt_dbuf[11];
    xt_dcache.tab = xt_dbuf[12]; xt_dcache.slot = xt_dbuf[13];
    xt_dcache.name = xt_rd16(xt_dbuf + 14);
    xt_dvalid = 1;
    return &xt_dcache;
}

/* ----------------------------------------------------------------- meta */
int xt_room_meta_check(const XTByte *m, XTWord len)
{
    XTWord i;
    if (len < XT_RM_LEN || len > XT_ROOMMETA_MAX) return XT_R_BADMETA;
    if (m[XT_RM_ID] < 1 || m[XT_RM_ID] > 16) return XT_R_BADMETA;
    if (m[XT_RM_NANCHOR] < 1 || m[XT_RM_NANCHOR] > 3 || m[XT_RM_NSHELF] > 6) return XT_R_BADMETA;
    for (i = 0; i < m[XT_RM_NANCHOR]; i++)
        if (xt_rd16(m + XT_RM_ANCHOR + 4 * i) >= XT_ROOM_W ||
            xt_rd16(m + XT_RM_ANCHOR + 4 * i + 2) >= XT_ROOM_H) return XT_R_BADMETA;
    return 0;
}

int xt_tree_meta_check(const XTByte *m, XTWord len)
{
    XTWord w, h, off, p, n, np;
    if (len < XT_TM_GRID || len > XT_TREEMETA_MAX) return XT_R_BADMETA;
    if (m[XT_TM_ID] < 1 || m[XT_TM_ID] > 16) return XT_R_BADMETA;
    w = xt_rd16(m + XT_TM_W); h = xt_rd16(m + XT_TM_H);
    if (w == 0 || w > 240 || (w & 7) || h == 0 || h > 272) return XT_R_BADMETA;
    if (xt_rd16(m + XT_TM_STANDY) > h || xt_rd16(m + XT_TM_PIVX) > w || xt_rd16(m + XT_TM_PIVY) > h)
        return XT_R_BADMETA;
    if (m[XT_TM_NTOP] < 1 || m[XT_TM_NTOP] > 2 || m[XT_TM_NDRAPE] > 5 || m[XT_TM_NSTRING] > 4)
        return XT_R_BADMETA;
    if (m[XT_TM_GW] > 60 || m[XT_TM_GH] > 68) return XT_R_BADMETA;
    off = (XTWord)(XT_TM_GRID + ((XTWord)m[XT_TM_GW] * m[XT_TM_GH] + 7) / 8);
    np = (XTWord)(m[XT_TM_NDRAPE] + m[XT_TM_NSTRING]);
    for (p = 0; p < np; p++) {
        if (off >= len) return XT_R_BADMETA;
        n = m[off];
        if (n == 0 || n > 40) return XT_R_BADMETA;
        off = (XTWord)(off + 1 + 2 * n);
        if (off > len) return XT_R_BADMETA;
    }
    if (off > len) return XT_R_BADMETA;
    return 0;
}

void xt_room_meta_set(const XTByte *m, XTWord len) { os88_memcpy(xt_rmbuf, m, len); }
void xt_tree_meta_set(const XTByte *m, XTWord len) { os88_memcpy(xt_tmbuf, m, len); }
XTWord xt_rm_w(XTWord off) { return xt_rd16(xt_vrm + off); }
XTByte xt_rm_b(XTWord off) { return xt_vrm[off]; }
XTWord xt_tm_w(XTWord off) { return xt_rd16(xt_vtm + off); }
XTByte xt_tm_b(XTWord off) { return xt_vtm[off]; }
void xt_view_live(void) { xt_vrm = xt_rmbuf; xt_vtm = xt_tmbuf; }

XTByte xt_room_cell(XTInt cx, XTInt cy)
{
    XTWord idx;
    if (cx < 0 || cx >= 56 || cy < 0 || cy >= 42) return 0;
    idx = (XTWord)(cy * 56 + cx);
    return (XTByte)((VRB(XT_RM_GRID + (idx >> 2)) >> ((idx & 3) * 2)) & 3);
}

XTInt xt_anchor_x(XTWord n) { return n < VRB(XT_RM_NANCHOR) ? (XTInt)VRW(XT_RM_ANCHOR + 4 * n) : 0; }
XTInt xt_anchor_y(XTWord n) { return n < VRB(XT_RM_NANCHOR) ? (XTInt)VRW(XT_RM_ANCHOR + 4 * n + 2) : 0; }

int xt_tree_canopy(XTInt lx, XTInt ly)
{
    XTWord gw, cx, cy, idx;
    if (lx < 0 || ly < 0) return 0;
    gw = VTB(XT_TM_GW); cx = (XTWord)lx >> 2; cy = (XTWord)ly >> 2;
    if (cx >= gw || cy >= VTB(XT_TM_GH)) return 0;
    idx = (XTWord)(cy * gw + cx);
    return (VTB(XT_TM_GRID + (idx >> 3)) >> (idx & 7)) & 1;
}

/* The bounds in xt_bx1..by2 lie wholly inside the foliage profile: four corners and the middle (qa2-14). */
int xt_item_hidden(void)
{
    XTInt tx = xt_tree_x(), ty = xt_tree_y(), x1, y1, x2, y2;
    if (xt_bx2 < xt_bx1 || xt_by2 < xt_by1) return 0;
    x1 = (XTInt)(xt_bx1 - tx); y1 = (XTInt)(xt_by1 - ty); x2 = (XTInt)(xt_bx2 - tx); y2 = (XTInt)(xt_by2 - ty);
    return xt_tree_canopy(x1, y1) && xt_tree_canopy(x2, y1) && xt_tree_canopy(x1, y2) && xt_tree_canopy(x2, y2)
        && xt_tree_canopy((XTInt)((x1 + x2) >> 1), (XTInt)((y1 + y2) >> 1));
}

XTInt xt_tree_x(void)
{
    XTInt v = (XTInt)(xt_anchor_x(xt_anchor) - (XTInt)VTW(XT_TM_PIVX));
    return (XTInt)((v + 4) & ~7);
}
XTInt xt_tree_y(void) { return (XTInt)(xt_anchor_y(xt_anchor) - (XTInt)VTW(XT_TM_PIVY)); }
XTInt xt_tree_base_x(void) { return (XTInt)(xt_tree_x() + (XTInt)VTW(XT_TM_PIVX)); }
XTInt xt_tree_base_y(void) { return (XTInt)(xt_tree_y() + (XTInt)VTW(XT_TM_PIVY)); }

XTWord xt_tree_path(XTWord n)
{
    XTWord off, k;
    if (n >= (XTWord)(VTB(XT_TM_NDRAPE) + VTB(XT_TM_NSTRING))) return 0;
    off = (XTWord)(XT_TM_GRID + ((XTWord)VTB(XT_TM_GW) * VTB(XT_TM_GH) + 7) / 8);
    for (k = 0; k < n; k++) off = (XTWord)(off + 1 + 2 * VTB(off));
    return off;
}

/* ------------------------------------------------------------ draw order */
static const XTByte xt_rank_tab[8] = { 0, 1, 8, 2, 6, 7, 4, 5 };
XTByte xt_rank(XTByte attach) { return xt_rank_tab[attach & 7]; }

XTWord xt_item_layer(XTWord s)
{
    XTByte r = xt_rank(xt_item[s].attach);
    return r < 3 ? r : (r < 8 ? XT_L_ATTACH : XT_L_FLOOR);
}

static int xt_before(XTWord a, XTWord b)
{
    XTByte ra = xt_rank(xt_item[a].attach), rb = xt_rank(xt_item[b].attach);
    if (ra != rb) return ra < rb;
    if (xt_item[a].seq != xt_item[b].seq) return xt_item[a].seq < xt_item[b].seq;
    return a < b;
}

static void xt_ord_insert(XTWord s)
{
    XTWord p = xt_nord;
    while (p > 0 && xt_before(s, xt_ord[p - 1])) { xt_ord[p] = xt_ord[p - 1]; p--; }
    xt_ord[p] = (XTByte)s;
    xt_nord++;
}

static void xt_ord_remove(XTWord s)
{
    XTWord p = 0;
    while (p < xt_nord && xt_ord[p] != s) p++;
    if (p == xt_nord) return;
    while (p + 1 < xt_nord) { xt_ord[p] = xt_ord[p + 1]; p++; }
    xt_nord--;
}

XTWord xt_scene_order(XTWord pos) { return pos < xt_nord ? xt_ord[pos] : 0; }
XTWord xt_scene_nbelow(void) { return xt_nbel; }

void xt_slot_set(XTWord s, const XTByte *r)
{
    if (xt_item[s].def) {
        if (xt_rank(xt_item[s].attach) < 3) xt_nbel--;
        xt_ord_remove(s);
    }
    if (r && r[0]) {
        os88_memcpy(&xt_item[s], r, 8);
        xt_ord_insert(s);
        if (xt_rank(r[6]) < 3) xt_nbel++;
    } else {
        os88_memset(&xt_item[s], 0, sizeof(XTItem));
    }
    xt_nitems = (XTByte)xt_nord;
}

void xt_order_rebuild(void)
{
    XTWord s;
    xt_nord = 0; xt_nbel = 0;
    for (s = 0; s < XT_ITEMS_MAX; s++)
        if (xt_item[s].def) {
            xt_ord_insert(s);
            if (xt_rank(xt_item[s].attach) < 3) xt_nbel++;
        }
    xt_nitems = (XTByte)xt_nord;
}

int xt_slot_free(void)
{
    XTWord s;
    for (s = 0; s < XT_ITEMS_MAX; s++) if (!xt_item[s].def) return (int)s;
    return -1;
}

int xt_seq_extreme(XTByte rank, XTInt ignore, int want_max)
{
    XTWord p;
    int best = -1;
    XTByte s;
    for (p = 0; p < xt_nord; p++) {
        s = xt_ord[p];
        if ((XTInt)s == ignore || xt_rank(xt_item[s].attach) != rank) continue;
        if (best < 0 || (want_max ? xt_item[s].seq > best : xt_item[s].seq < best)) best = xt_item[s].seq;
    }
    return best;
}

/* seq values of one rank renumbered from `base`, keeping their order. The
 * draw order is unchanged (a monotone relabel), so no reorder is needed. */
void xt_renumber(XTByte rank, XTByte base)
{
    XTWord p;
    XTByte s, n = base;
    for (p = 0; p < xt_nord; p++) {
        s = xt_ord[p];
        if (xt_rank(xt_item[s].attach) == rank) xt_item[s].seq = n++;
    }
}

/* ------------------------------------------------------------- geometry */
static XTByte xt_tb[8];
static XTInt xt_ex(void) { xt_bx1 = 0; xt_by1 = 0; xt_bx2 = -1; xt_by2 = -1; return 0; }

void xt_bounds_rec(const XTByte *r)
{
    XTDef *d = xt_def(r[0]);
    XTInt x, y, px, py, minx, maxx, miny, maxy, tx, ty, ax, ay;
    XTWord w, h, off, j, n, pn;
    XTByte surf, fl;
    if (!d) { xt_ex(); return; }
    w = d->w; h = d->h; px = d->px; py = d->py; fl = d->flags;
    surf = (XTByte)(r[6] & 7);
    x = (XTInt)xt_rd16(r + 2); y = (XTInt)xt_rd16(r + 4);
    tx = xt_tree_x(); ty = xt_tree_y();
    off = 0;
    if (surf == XT_S_DRAPE || surf == XT_S_STRING) {
        pn = (XTWord)((r[6] >> 4) + (surf == XT_S_STRING ? VTB(XT_TM_NDRAPE) : 0));
        off = xt_tree_path(pn);
    }
    if (off) {
        n = VTB(off);
        minx = maxx = (XTInt)VTB(off + 1); miny = maxy = (XTInt)(2 * VTB(off + 2));
        for (j = 1; j < n; j++) {
            ax = (XTInt)VTB(off + 1 + 2 * j); ay = (XTInt)(2 * VTB(off + 2 + 2 * j));
            if (ax < minx) minx = ax;
            if (ax > maxx) maxx = ax;
            if (ay < miny) miny = ay;
            if (ay > maxy) maxy = ay;
        }
        xt_bx1 = (XTInt)(tx + minx - px); xt_bx2 = (XTInt)(tx + maxx + (XTInt)w - 1 - px);
        xt_by1 = (XTInt)(ty + miny - py); xt_by2 = (XTInt)(ty + maxy + (XTInt)h - 1 - py);
    } else {
        if (fl & XT_DF_SNAPBASE) { x = xt_tree_base_x(); y = xt_tree_base_y(); }
        else if (surf >= XT_S_TREE) { x = (XTInt)(x + tx); y = (XTInt)(y + ty); }
        xt_look(d, r[1], surf, x, y);   /* its look on this tree: a small topper (qa1-12) */
        xt_bx1 = (XTInt)xt_look_x; xt_by1 = (XTInt)xt_look_y;
        xt_bx2 = (XTInt)(xt_bx1 + xt_look_w - 1); xt_by2 = (XTInt)(xt_by1 + xt_look_h - 1);
    }
    if (xt_bx1 < 0) xt_bx1 = 0;
    if (xt_by1 < 0) xt_by1 = 0;
    if (xt_bx2 > XT_ROOM_W - 1) xt_bx2 = XT_ROOM_W - 1;
    if (xt_by2 > XT_ROOM_H - 1) xt_by2 = XT_ROOM_H - 1;
    if (xt_bx2 < xt_bx1 || xt_by2 < xt_by1) xt_ex();
}

void xt_bounds_item(XTWord s) { xt_item_pack(xt_tb, s); xt_bounds_rec(xt_tb); }

void xt_dirty_cur(void)
{
    if (xt_bx2 >= xt_bx1 && xt_by2 >= xt_by1) xt_dirty(xt_bx1, xt_by1, xt_bx2, xt_by2);
}
void xt_dirty_all(void) { xt_dirty(0, 0, XT_ROOM_W - 1, XT_ROOM_H - 1); }

/* the tree sprite and everything bound to it (an anchor or tree change) */
void xt_dirty_tree(void)
{
    XTWord s;
    XTInt x = xt_tree_x(), y = xt_tree_y();
    xt_bx1 = x; xt_by1 = y;
    xt_bx2 = (XTInt)(x + (XTInt)VTW(XT_TM_W) - 1); xt_by2 = (XTInt)(y + (XTInt)VTW(XT_TM_H) - 1);
    if (xt_bx1 < 0) xt_bx1 = 0;
    if (xt_by1 < 0) xt_by1 = 0;
    if (xt_bx2 > XT_ROOM_W - 1) xt_bx2 = XT_ROOM_W - 1;
    if (xt_by2 > XT_ROOM_H - 1) xt_by2 = XT_ROOM_H - 1;
    xt_dirty_cur();
    for (s = 0; s < XT_ITEMS_MAX; s++)
        if (xt_item[s].def && (xt_item[s].attach & 7) >= XT_S_TREE) { xt_bounds_item(s); xt_dirty_cur(); }
}

/* -------------------------------------------------------- placement test */
static XTInt xt_abs(XTInt v) { return v < 0 ? (XTInt)-v : v; }
static XTInt xt_cx, xt_cy, xt_lx, xt_ly;
static XTWord xt_occ[3];    /* used topper / drape / string indices */
static XTByte xt_pfl;       /* def flags of the test in progress */
static XTByte xt_ph;        /* its sprite height (a topper's reach above the tree) */

static int xt_cheb(XTInt dx, XTInt dy)
{
    dx = xt_abs(dx); dy = xt_abs(dy);
    return dx > dy ? dx : dy;
}

/* One surface, cursor already in xt_cx/cy (room) and xt_lx/ly (tree-local).
 * 0 = fits and xt_pt_x/y/attach are set, else the reason. */
static int xt_try(XTByte s)
{
    XTWord i, off, j, np, base;
    XTInt best, d, ax, ay, qx, qy, qxc, qyc;
    int bi, bd;
    xt_pt_attach = s;
    switch (s) {
    case XT_S_WALL: case XT_S_FLOOR: case XT_S_FLOORBACK:
        if (s == XT_S_FLOORBACK && (xt_pfl & XT_DF_SNAPBASE)) {
            xt_pt_x = xt_tree_base_x(); xt_pt_y = xt_tree_base_y();
            return 0;
        }
        if (xt_cx < 0 || xt_cx >= XT_ROOM_W || xt_cy < 0 || xt_cy >= XT_ROOM_H) return XT_R_EDGE;
        if (xt_room_cell(xt_cx >> 3, xt_cy >> 3) != (s == XT_S_WALL ? 1 : 2))
            return s == XT_S_WALL ? XT_R_NOWALL : XT_R_NOFLOOR;
        xt_pt_x = xt_cx; xt_pt_y = xt_cy;
        return 0;
    case XT_S_SHELF:
        bi = -1; bd = XT_SNAP_RANGE + 1;
        for (i = 0; i < VRB(XT_RM_NSHELF); i++) {
            off = (XTWord)(XT_RM_SHELF + 6 * i);
            if (xt_cx < (XTInt)VRW(off) || xt_cx > (XTInt)VRW(off + 2)) continue;
            d = xt_abs((XTInt)(xt_cy - (XTInt)VRW(off + 4)));
            if (d < bd) { bd = d; bi = (int)i; }
        }
        if (bi < 0) return XT_R_NOSHELF;
        xt_pt_x = xt_cx; xt_pt_y = (XTInt)VRW(XT_RM_SHELF + 6 * (XTWord)bi + 4);
        return 0;
    case XT_S_TREE:
        if (xt_lx < 0 || xt_lx >= (XTInt)VTW(XT_TM_W) || xt_ly < 0 || xt_ly >= (XTInt)VTW(XT_TM_H))
            return XT_R_NOTREE;
        if (xt_ly >= (XTInt)VTW(XT_TM_STANDY)) return XT_R_STAND;
        xt_pt_x = xt_lx; xt_pt_y = xt_ly;
        if (xt_tree_canopy(xt_lx, xt_ly)) return 0;
        /* off the foliage: the nearest foliage cell whose centre is within 12 px (Chebyshev), above the stand */
        best = XT_SNAP_RANGE + 1; ax = ay = 0;
        for (qy = (XTInt)((xt_ly >> 2) - 3); qy <= (xt_ly >> 2) + 3; qy++)
            for (qx = (XTInt)((xt_lx >> 2) - 3); qx <= (xt_lx >> 2) + 3; qx++) {
                if (qx < 0 || qy < 0) continue;
                qxc = (XTInt)(qx * 4 + 2); qyc = (XTInt)(qy * 4 + 2);
                if (qyc >= (XTInt)VTW(XT_TM_STANDY)) continue;
                d = (XTInt)xt_cheb((XTInt)(xt_lx - qxc), (XTInt)(xt_ly - qyc));
                if (d < best && xt_tree_canopy(qxc, qyc)) { best = d; ax = qxc; ay = qyc; }
            }
        if (best > XT_SNAP_RANGE) return XT_R_NOTREE;
        xt_pt_x = ax; xt_pt_y = ay;
        return 0;
    case XT_S_TOPPER:
        best = 1000; bi = -1;
        for (i = 0; i < VTB(XT_TM_NTOP); i++) {
            if (xt_occ[0] & (1 << i)) continue;
            ax = (XTInt)VTW(XT_TM_TOPPER + 4 * i); ay = (XTInt)VTW(XT_TM_TOPPER + 4 * i + 2);
            d = (XTInt)xt_cheb((XTInt)(xt_lx - ax), (XTInt)(xt_ly - ay));
            if (d < best) { best = d; bi = (int)i; }
        }
        if (bi < 0) return XT_R_NOANCHOR;
        if (xt_lx < -16 || xt_lx >= (XTInt)VTW(XT_TM_W) + 16 || xt_ly < -(XTInt)xt_ph || xt_ly >= (XTInt)VTW(XT_TM_H)) return XT_R_FAR;   /* the box grown by the topper's height above and 16 px aside */
        xt_pt_x = (XTInt)VTW(XT_TM_TOPPER + 4 * (XTWord)bi);
        xt_pt_y = (XTInt)VTW(XT_TM_TOPPER + 4 * (XTWord)bi + 2);
        xt_pt_attach = (XTByte)(s | (bi << 4));
        return 0;
    default: /* DRAPE, STRING */
        base = s == XT_S_STRING ? VTB(XT_TM_NDRAPE) : 0;
        np = s == XT_S_STRING ? VTB(XT_TM_NSTRING) : VTB(XT_TM_NDRAPE);
        best = 1000; bi = -1;
        for (i = 0; i < np; i++) {
            if (xt_occ[s == XT_S_STRING ? 2 : 1] & (1 << i)) continue;
            off = xt_tree_path((XTWord)(base + i));
            if (!off) continue;
            qx = 0; qy = 0;
            for (j = 0; j < VTB(off); j++) {
                ax = (XTInt)VTB(off + 1 + 2 * j); ay = (XTInt)(2 * VTB(off + 2 + 2 * j));
                d = (XTInt)xt_cheb((XTInt)(xt_lx - ax), (XTInt)(xt_ly - ay));
                if (d < best) { best = d; bi = (int)i; }
                if (j) {
                    d = (XTInt)xt_cheb((XTInt)(xt_lx - ((ax + qx) >> 1)), (XTInt)(xt_ly - ((ay + qy) >> 1)));
                    if (d < best) { best = d; bi = (int)i; }
                }
                qx = ax; qy = ay;
            }
        }
        if (bi < 0) return XT_R_NOPATH;
        if (xt_lx < 0 || xt_lx >= (XTInt)VTW(XT_TM_W) || xt_ly < 0 || xt_ly >= (XTInt)VTW(XT_TM_H)) return XT_R_FAR;
        off = xt_tree_path((XTWord)(base + (XTWord)bi));
        xt_pt_x = (XTInt)VTB(off + 1); xt_pt_y = (XTInt)(2 * VTB(off + 2));
        xt_pt_attach = (XTByte)(s | (bi << 4));
        return 0;
    }
}

/* One surface for a given pivot: the keep-what-fits test and remap use it. */
int xt_try_surface(XTWord def, XTByte s, XTInt x, XTInt y)
{
    XTDef *d = xt_def(def);
    int r;
    if (!d) return XT_R_NODEF;
    xt_pfl = d->flags; xt_ph = d->h;
    xt_cx = x; xt_cy = y; xt_lx = (XTInt)(x - xt_tree_x()); xt_ly = (XTInt)(y - xt_tree_y());
    xt_occ[0] = xt_occ[1] = xt_occ[2] = 0;
    r = xt_try(s);
    return r;
}

static void xt_pt_room(void)
{
    XTByte s = (XTByte)(xt_pt_attach & 7);
    XTDef *d = xt_def(xt_pt_rec[0]);
    xt_pt_rx = xt_pt_x; xt_pt_ry = xt_pt_y;
    if (d && (d->flags & XT_DF_SNAPBASE)) { xt_pt_rx = xt_tree_base_x(); xt_pt_ry = xt_tree_base_y(); }
    else if (s >= XT_S_TREE) { xt_pt_rx = (XTInt)(xt_pt_x + xt_tree_x()); xt_pt_ry = (XTInt)(xt_pt_y + xt_tree_y()); }
}

int xt_place_test_ex(XTWord defid, XTInt x, XTInt y, XTInt ign)
{
    static const XTByte order[8] = { XT_S_TOPPER, XT_S_DRAPE, XT_S_STRING, XT_S_TREE,
                                     XT_S_SHELF, XT_S_WALL, XT_S_FLOOR, XT_S_FLOORBACK };
    XTDef *d;
    XTWord i, same;
    XTByte surf, k, s, nfail, lastr, pre;
    int ok, r;
    xt_pt_reason = 0; xt_pt_x = x; xt_pt_y = y; xt_pt_rx = x; xt_pt_ry = y; xt_pt_attach = 0;
    os88_memset(xt_pt_rec, 0, 8);
    xt_pt_bx1 = 0; xt_pt_by1 = 0; xt_pt_bx2 = -1; xt_pt_by2 = -1;
    d = xt_def(defid);
    if (!d) { xt_pt_reason = XT_R_NODEF; return 0; }
    if (!xt_room || !xt_tree) { xt_pt_reason = XT_R_NOSCENE; return 0; }
    surf = d->surf; xt_pfl = d->flags; xt_ph = d->h;
    xt_cx = x; xt_cy = y; xt_lx = (XTInt)(x - xt_tree_x()); xt_ly = (XTInt)(y - xt_tree_y());
    pre = 0; same = 0;
    xt_occ[0] = xt_occ[1] = xt_occ[2] = 0;
    for (i = 0; i < XT_ITEMS_MAX; i++) {
        if (!xt_item[i].def || (XTInt)i == ign) continue;
        if (xt_item[i].def == defid) same++;
        s = (XTByte)(xt_item[i].attach & 7);
        if (s >= XT_S_TOPPER) xt_occ[s - XT_S_TOPPER] |= (XTWord)(1 << (xt_item[i].attach >> 4));
    }
    if (ign < 0 && xt_nitems >= XT_ITEMS_MAX) pre = XT_R_FULL;
    else if ((xt_pfl & XT_DF_UNIQUE) && same) pre = XT_R_UNIQUE;
    ok = 0; nfail = 0; lastr = 0;
    for (k = 0; k < 8 && !ok; k++) {
        s = order[k];
        if (!(surf & XT_SM(s))) continue;
        r = xt_try(s);
        if (r == 0) ok = 1; else { nfail++; lastr = (XTByte)r; }
    }
    if (!ok) {
        xt_pt_x = x; xt_pt_y = y;
        for (s = 0; s < 8 && !(surf & XT_SM(s)); s++) {}
        xt_pt_attach = s;
        if (s >= XT_S_TREE) { xt_pt_x = xt_lx; xt_pt_y = xt_ly; }
        xt_pt_reason = nfail == 1 ? lastr : XT_R_SURFACE;
    }
    xt_pt_rec[0] = (XTByte)defid;
    xt_wr16(xt_pt_rec + 2, (XTWord)xt_pt_x); xt_wr16(xt_pt_rec + 4, (XTWord)xt_pt_y);
    xt_pt_rec[6] = xt_pt_attach;
    xt_bounds_rec(xt_pt_rec);
    xt_pt_bx1 = xt_bx1; xt_pt_by1 = xt_by1; xt_pt_bx2 = xt_bx2; xt_pt_by2 = xt_by2;
    xt_pt_room();
    s = (XTByte)(xt_pt_attach & 7);
    if (!xt_pt_reason && (s == XT_S_WALL || s == XT_S_FLOORBACK) && !(xt_pfl & XT_DF_SNAPBASE) && xt_item_hidden())
        xt_pt_reason = XT_R_HIDDEN;
    if (pre) xt_pt_reason = pre;
    return xt_pt_reason == 0;
}

int xt_place_test(XTWord def, XTInt x, XTInt y) { return xt_place_test_ex(def, x, y, -1); }

int xt_hit(XTInt x, XTInt y)
{
    XTInt p;
    XTWord s;
    for (p = (XTInt)xt_nord - 1; p >= 0; p--) {
        s = xt_ord[p];
        xt_bounds_item(s);
        if (x >= xt_bx1 && x <= xt_bx2 && y >= xt_by1 && y <= xt_by2 && xt_px_opaque(s, x, y)) return (int)s;
    }
    return -1;
}

/* --------------------------------------------------------- scene control */
int xt_scene_dirty(void) { return xt_rev != xt_saved_rev; }
void xt_scene_mark_saved(void) { xt_saved_rev = xt_rev; }

void xt_name_set(const char *s)
{
    XTWord i;
    for (i = 0; i < XT_NAME_LEN; i++) xt_name[i] = 0;
    for (i = 0; i < XT_NAME_LEN - 1 && s[i]; i++)
        xt_name[i] = (s[i] >= 32 && s[i] < 127) ? s[i] : '?';
}

/* Make (room, tree) current through the activate hook. 0 keeps the current. */
int xt_activate(XTWord room, XTWord tree)
{
    XTWord r = (room && room != xt_room) ? room : 0;
    XTWord t = (tree && tree != xt_tree) ? tree : 0;
    if (!r && !t) return 0;
    xt_view_live();
    if (xt_hook_activate(r, t)) return XT_R_NOMEDIA;
    if (r) xt_room = (XTByte)r;
    if (t) xt_tree = (XTByte)t;
    return 0;
}

int xt_start_part;

int xt_scene_start(XTWord room, XTWord tree, XTWord anchor)
{
    XTWord s;
    int r, part;
    if (room < 1 || room > 16 || tree < 1 || tree > 16) return XT_R_BADARG;
    r = xt_activate(room, tree);
    if (r) {
        /* two loads (DECISIONS qa2-08): the part that loaded is the new
         * scene's now - a Retry asks only for the other, a Cancel keeps it */
        part = 0;
        if (room != xt_room && xt_art_have(1, room)) { xt_room = (XTByte)room; part |= 1; }
        if (tree != xt_tree && xt_art_have(2, tree)) { xt_tree = (XTByte)tree; part |= 2; }
        if (!part) return r;
        xt_start_part |= part;
    }
    for (s = 0; s < XT_ITEMS_MAX; s++) os88_memset(&xt_item[s], 0, sizeof(XTItem));
    xt_order_rebuild();
    xt_anchor = (XTByte)(anchor < VRB(XT_RM_NANCHOR) ? anchor : 0);
    xt_fx = 0;
    for (s = 0; s < XT_NAME_LEN; s++) xt_name[s] = 0;
    xt_hist_reset();
    xt_scr_kind = 0;
    xt_rev = 0; xt_saved_rev = 0;
    xt_dirty_all();
    if (!r) xt_start_part = 0;
    return r;
}
