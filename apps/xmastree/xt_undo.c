/* Commands and history. XMASTREE-SPEC 6.4, 6.6.
 *
 * Every command is ONE undo step and reports the logical rectangles it
 * dirtied through xt_dirty(). History is a ring of XT_UNDO_MAX compact
 * records plus ONE whole-scene snapshot. A slot-level record (place, move,
 * remove, recolour, order) holds the slot's old and new 8-byte records. A
 * snapshot-backed record (clear, set tree, set room, a seq renumber) holds
 * nothing: its undo and its redo are the same SWAP of the live scene with
 * the snapshot. Taking a new snapshot overwrites the old one, so every
 * record up to and including the previous snapshot-backed one is dropped
 * (they could not be undone any more). Storage cost: see the report. */
#include "xt_scene.h"

#ifndef XT_EFFECTS_DIRTY
#define XT_EFFECTS_DIRTY 1      /* an effect switch is a command that marks the scene unsaved */
#endif

#define HK_SLOT 1               /* [1] slot, [2..9] old record, [10..17] new record */
#define HK_SEQ2 2               /* [1] a, [2] b, [3..6] old a, new a, old b, new b */
#define HK_FX 3                 /* [3] old, [4] new */
#define HK_ANCH 4               /* [3] old, [4] new */
#define HK_SNAP 5
#define HREC 18

static XTByte xt_h[XT_UNDO_MAX][HREC];
static XTWord xt_hb, xt_hn, xt_hc;      /* oldest, stored, applied */
static XTItem xt_snap_it[XT_ITEMS_MAX];
static XTByte xt_snap_room, xt_snap_tree, xt_snap_anchor, xt_snap_fx;
static XTByte xt_csnap;                 /* the command in flight is snapshot-backed */
static XTByte xt_o8[8], xt_n8[8];
XTInt xt_last_slot = -1;

void xt_hist_reset(void) { xt_hb = 0; xt_hn = 0; xt_hc = 0; xt_csnap = 0; }
XTWord xt_undo_count(void) { return xt_hc; }
XTWord xt_redo_count(void) { return (XTWord)(xt_hn - xt_hc); }

static XTByte *xt_hrec(XTWord j) { return xt_h[(xt_hb + j) % XT_UNDO_MAX]; }

static XTByte *xt_hpush(void)
{
    XTByte *p;
    xt_hn = xt_hc;                                  /* a new command drops the redo tail */
    if (xt_hn == XT_UNDO_MAX) { xt_hb = (XTWord)((xt_hb + 1) % XT_UNDO_MAX); xt_hn--; }
    p = xt_hrec(xt_hn);
    os88_memset(p, 0, HREC);
    xt_hn++; xt_hc = xt_hn;
    return p;
}

/* Take the whole-scene snapshot (ids passed because a set-room/tree has
 * already switched the live ones). Drops the redo tail and every record the
 * overwritten snapshot made undoable. */
static void xt_snap_begin(XTByte old_room, XTByte old_tree)
{
    XTWord k, last = XT_UNDO_MAX;
    xt_hn = xt_hc;
    for (k = 0; k < xt_hn; k++) if (xt_hrec(k)[0] == HK_SNAP) last = k;
    if (last != XT_UNDO_MAX) {
        xt_hb = (XTWord)((xt_hb + last + 1) % XT_UNDO_MAX);
        xt_hn = (XTWord)(xt_hn - last - 1);
        xt_hc = xt_hn;
    }
    os88_memcpy(xt_snap_it, xt_item, sizeof(xt_item));
    xt_snap_room = old_room; xt_snap_tree = old_tree;
    xt_snap_anchor = xt_anchor; xt_snap_fx = xt_fx;
}

static int xt_snap_swap(void)
{
    XTWord i;
    XTByte o_room = xt_room, o_tree = xt_tree, o_anchor = xt_anchor, o_fx = xt_fx, t;
    XTByte *a = (XTByte *)xt_item, *b = (XTByte *)xt_snap_it;
    int r = xt_activate(xt_snap_room, xt_snap_tree);
    if (r) return r;
    xt_anchor = xt_snap_anchor; xt_fx = xt_snap_fx;
    xt_snap_room = o_room; xt_snap_tree = o_tree; xt_snap_anchor = o_anchor; xt_snap_fx = o_fx;
    for (i = 0; i < (XTWord)sizeof(xt_item); i++) { t = a[i]; a[i] = b[i]; b[i] = t; }
    xt_order_rebuild();
    xt_dirty_all();
    return 0;
}

/* a seq that puts a new/moved item on top of its rank (renumbers, under a
 * snapshot, in the rare case the 8-bit field is spent) */
static XTByte xt_seq_for(XTByte rank, XTInt ign)
{
    int m = xt_seq_extreme(rank, ign, 1);
    if (m < 0) return 0;
    if (m == 255) {
        if (!xt_csnap) { xt_snap_begin(xt_room, xt_tree); xt_csnap = 1; }
        xt_renumber(rank, 0);
        m = xt_seq_extreme(rank, ign, 1);
    }
    return (XTByte)(m + 1);
}

static void xt_set_seq(XTWord s, XTByte seq)
{
    xt_bounds_item(s); xt_dirty_cur();
    xt_item_pack(xt_n8, s);
    xt_n8[7] = seq;
    xt_slot_set(s, xt_n8);
}

static void xt_apply_fx(XTByte nfx)
{
    XTByte diff = (XTByte)(xt_fx ^ nfx);
    XTWord s;
    if ((diff & XT_FX_FIRE) && xt_rm_w(XT_RM_HEAT + 4) && xt_rm_w(XT_RM_HEAT + 6))
        xt_dirty((XTInt)xt_rm_w(XT_RM_HEAT), (XTInt)xt_rm_w(XT_RM_HEAT + 2),
                 (XTInt)(xt_rm_w(XT_RM_HEAT) + xt_rm_w(XT_RM_HEAT + 4) - 1),
                 (XTInt)(xt_rm_w(XT_RM_HEAT + 2) + xt_rm_w(XT_RM_HEAT + 6) - 1));
    if ((diff & XT_FX_SNOW) && xt_rm_w(XT_RM_GLASS + 6))
        xt_dirty((XTInt)xt_rm_w(XT_RM_GLASS), (XTInt)xt_rm_w(XT_RM_GLASS + 2),
                 (XTInt)(xt_rm_w(XT_RM_GLASS) + 8 * xt_rm_b(XT_RM_GLASS + 4) - 1),
                 (XTInt)(xt_rm_w(XT_RM_GLASS + 2) + xt_rm_w(XT_RM_GLASS + 6) - 1));
    if (diff & XT_FX_LIGHTS_MASK)
        for (s = 0; s < XT_ITEMS_MAX; s++)
            if (xt_item[s].def && (xt_item[s].attach & 7) == XT_S_STRING) { xt_bounds_item(s); xt_dirty_cur(); }
    xt_fx = nfx;
}

static int xt_hist_apply(XTByte *p, int fwd)
{
    XTByte *cur, *to;
    int r;
    switch (p[0]) {
    case HK_SLOT:
        cur = p + (fwd ? 2 : 10); to = p + (fwd ? 10 : 2);
        if (cur[0]) { xt_bounds_rec(cur); xt_dirty_cur(); }
        xt_slot_set(p[1], to);
        if (to[0]) { xt_bounds_rec(to); xt_dirty_cur(); }
        break;
    case HK_SEQ2:
        xt_set_seq(p[1], fwd ? p[4] : p[3]);
        xt_set_seq(p[2], fwd ? p[6] : p[5]);
        break;
    case HK_FX:
        xt_apply_fx(fwd ? p[4] : p[3]);
        break;
    case HK_ANCH:
        xt_dirty_tree();
        xt_anchor = fwd ? p[4] : p[3];
        xt_dirty_tree();
        break;
    default:
        r = xt_snap_swap();
        if (r) return r;
        break;
    }
    if (p[0] != HK_FX || XT_EFFECTS_DIRTY) xt_rev++;
    return 0;
}

int xt_undo(void)
{
    int r;
    xt_stage_cancel();
    if (!xt_hc) return XT_R_NOTHING;
    r = xt_hist_apply(xt_hrec((XTWord)(xt_hc - 1)), 0);
    if (r) return r;
    xt_hc--;
    return 0;
}

int xt_redo(void)
{
    int r;
    xt_stage_cancel();
    if (xt_hc >= xt_hn) return XT_R_NOTHING;
    r = xt_hist_apply(xt_hrec(xt_hc), 1);
    if (r) return r;
    xt_hc++;
    return 0;
}

/* finish a slot command: the record is old [2..9] -> new [10..17], or a
 * snapshot record when the command had to take the snapshot. */
static void xt_finish_slot(XTWord slot, const XTByte *o, const XTByte *n)
{
    XTByte *p;
    if (xt_csnap) { p = xt_hpush(); p[0] = HK_SNAP; xt_csnap = 0; }
    else {
        p = xt_hpush(); p[0] = HK_SLOT; p[1] = (XTByte)slot;
        if (o) os88_memcpy(p + 2, o, 8);
        if (n) os88_memcpy(p + 10, n, 8);
    }
    xt_rev++;
}

static int xt_same8(const XTByte *a, const XTByte *b)
{
    XTWord i;
    for (i = 0; i < 8; i++) if (a[i] != b[i]) return 0;
    return 1;
}

static int xt_ready(XTWord slot)
{
    if (!xt_room || !xt_tree) return XT_R_NOSCENE;
    if (slot < XT_ITEMS_MAX && !xt_item[slot].def) return XT_R_BADIDX;
    if (slot >= XT_ITEMS_MAX && slot != 0xFFFF) return XT_R_BADIDX;
    return 0;
}

int xt_cmd_place(XTWord def, XTInt x, XTInt y, XTByte var)
{
    XTDef *d;
    int slot, r = xt_ready(0xFFFF);
    if (r) return r;
    if (!xt_place_test(def, x, y)) return xt_pt_reason;
    d = xt_def(def);
    if (var >= (d->nvar ? d->nvar : 1)) return XT_R_NOVARIANT;
    slot = xt_slot_free();
    if (slot < 0) return XT_R_FULL;
    xt_csnap = 0;
    xt_pt_rec[1] = var;
    xt_pt_rec[7] = xt_seq_for(xt_rank(xt_pt_rec[6]), -1);
    os88_memset(xt_o8, 0, 8);
    os88_memcpy(xt_n8, xt_pt_rec, 8);
    xt_bounds_rec(xt_n8); xt_dirty_cur();
    xt_slot_set((XTWord)slot, xt_n8);
    xt_finish_slot((XTWord)slot, xt_o8, xt_n8);
    xt_last_slot = slot;
    return 0;
}

int xt_cmd_move(XTWord slot, XTInt x, XTInt y)
{
    XTByte rk;
    int r = xt_ready(slot);
    if (r) return r;
    xt_item_pack(xt_o8, slot);
    if (!xt_place_test_ex(xt_o8[0], x, y, (XTInt)slot)) return xt_pt_reason;
    os88_memcpy(xt_n8, xt_pt_rec, 8);
    xt_n8[1] = xt_o8[1];
    rk = xt_rank(xt_n8[6]);
    xt_n8[7] = xt_o8[7];
    if (xt_same8(xt_o8, xt_n8)) return XT_R_NOOP;
    xt_csnap = 0;
    if (rk != xt_rank(xt_o8[6])) xt_n8[7] = xt_seq_for(rk, (XTInt)slot);
    xt_bounds_rec(xt_o8); xt_dirty_cur();
    xt_bounds_rec(xt_n8); xt_dirty_cur();
    xt_slot_set(slot, xt_n8);
    xt_finish_slot(slot, xt_o8, xt_n8);
    xt_last_slot = (XTInt)slot;
    return 0;
}

int xt_cmd_remove(XTWord slot)
{
    int r = xt_ready(slot);
    if (r) return r;
    xt_item_pack(xt_o8, slot);
    xt_bounds_rec(xt_o8); xt_dirty_cur();
    xt_slot_set(slot, 0);
    os88_memset(xt_n8, 0, 8);
    xt_csnap = 0;
    xt_finish_slot(slot, xt_o8, xt_n8);
    return 0;
}

int xt_cmd_recolour(XTWord slot, XTByte var)
{
    XTDef *d;
    int r = xt_ready(slot);
    if (r) return r;
    d = xt_def(xt_item[slot].def);
    if (!d || var >= d->nvar) return XT_R_NOVARIANT;
    if (xt_item[slot].var == var) return XT_R_NOOP;
    xt_item_pack(xt_o8, slot);
    os88_memcpy(xt_n8, xt_o8, 8);
    xt_n8[1] = var;
    xt_bounds_rec(xt_o8); xt_dirty_cur();
    xt_slot_set(slot, xt_n8);
    xt_csnap = 0;
    xt_finish_slot(slot, xt_o8, xt_n8);
    return 0;
}

int xt_cmd_cycle(XTWord slot)
{
    XTDef *d;
    int r = xt_ready(slot);
    if (r) return r;
    d = xt_def(xt_item[slot].def);
    if (!d || d->nvar < 2) return XT_R_NOVARIANT;
    return xt_cmd_recolour(slot, (XTByte)((xt_item[slot].var + 1) % d->nvar));
}

int xt_cmd_order(XTWord slot, XTWord op)
{
    XTByte rk;
    XTWord pos, other;
    XTByte *p;
    int m, r = xt_ready(slot);
    if (r) return r;
    rk = xt_rank(xt_item[slot].attach);
    xt_item_pack(xt_o8, slot);
    os88_memcpy(xt_n8, xt_o8, 8);
    xt_csnap = 0;
    if (op == XT_ORD_FRONT) {
        m = xt_seq_extreme(rk, (XTInt)slot, 1);
        if (m < 0 || (int)xt_o8[7] > m) return XT_R_NOOP;
        xt_n8[7] = xt_seq_for(rk, (XTInt)slot);
    } else if (op == XT_ORD_BACK) {
        m = xt_seq_extreme(rk, (XTInt)slot, 0);
        if (m < 0 || (int)xt_o8[7] < m) return XT_R_NOOP;
        if (m > 0) xt_n8[7] = (XTByte)(m - 1);
        else {
            xt_snap_begin(xt_room, xt_tree); xt_csnap = 1;
            xt_renumber(rk, 1);
            xt_n8[7] = 0;
        }
    } else if (op == XT_ORD_UP || op == XT_ORD_DOWN) {
        for (pos = 0; pos < xt_nitems && xt_scene_order(pos) != slot; pos++) {}
        if (op == XT_ORD_UP) pos++; else if (pos == 0) return XT_R_NOOP; else pos--;
        if (pos >= xt_nitems) return XT_R_NOOP;
        other = xt_scene_order(pos);
        if (xt_rank(xt_item[other].attach) != rk) return XT_R_NOOP;
        p = xt_hpush();
        p[0] = HK_SEQ2; p[1] = (XTByte)slot; p[2] = (XTByte)other;
        p[3] = xt_item[slot].seq; p[4] = xt_item[other].seq;
        p[5] = xt_item[other].seq; p[6] = xt_item[slot].seq;
        xt_set_seq(slot, p[4]);
        xt_set_seq(other, p[6]);
        xt_rev++;
        return 0;
    } else return XT_R_BADARG;
    xt_bounds_rec(xt_o8); xt_dirty_cur();
    xt_slot_set(slot, xt_n8);
    xt_finish_slot(slot, xt_o8, xt_n8);
    return 0;
}

int xt_cmd_effects(XTByte fx)
{
    XTByte *p;
    int r = xt_ready(0xFFFF);
    if (r) return r;
    if ((fx & 0xF0) || XT_FX_LIGHTS(fx) == 3) return XT_R_BADFX;
    if ((fx & XT_FX_FIRE) && !(xt_rm_b(XT_RM_FLAGS) & XT_RF_HEAT)) return XT_R_NOHEAT;
    if (fx == xt_fx) return XT_R_NOOP;
    p = xt_hpush();
    p[0] = HK_FX; p[3] = xt_fx; p[4] = fx;
    xt_apply_fx(fx);
    if (XT_EFFECTS_DIRTY) xt_rev++;
    return 0;
}

int xt_cmd_anchor(XTWord n)
{
    XTByte *p;
    int r = xt_ready(0xFFFF);
    if (r) return r;
    if (n >= xt_rm_b(XT_RM_NANCHOR)) return XT_R_BADARG;
    if (n == xt_anchor) return XT_R_NOOP;
    p = xt_hpush();
    p[0] = HK_ANCH; p[3] = xt_anchor; p[4] = (XTByte)n;
    xt_dirty_tree();
    xt_anchor = (XTByte)n;
    xt_dirty_tree();
    xt_rev++;
    return 0;
}

int xt_cmd_clear(void)
{
    XTWord s;
    XTByte *p;
    int r = xt_ready(0xFFFF);
    if (r) return r;
    if (!xt_nitems && !xt_fx) return XT_R_NOOP;
    xt_snap_begin(xt_room, xt_tree);
    for (s = 0; s < XT_ITEMS_MAX; s++) os88_memset(&xt_item[s], 0, sizeof(XTItem));
    xt_order_rebuild();
    xt_fx = 0;
    xt_dirty_all();
    p = xt_hpush(); p[0] = HK_SNAP;
    xt_rev++;
    return 0;
}

/* ============================ prompts: set tree / room ====================== */
static XTInt xt_ob[4], xt_nb[4];        /* canopy boxes (px) of the old and the staged tree */
static XTWord xt_st_total, xt_st_removed;
static XTInt xt_rx, xt_ry;

XTWord xt_stage_total(void) { return xt_st_total; }
XTWord xt_stage_removed(void) { return xt_st_removed; }
void xt_stage_cancel(void) { xt_scr_kind = 0; xt_view_live(); }

static void xt_canopy_box(const XTByte *tm, XTInt *box)
{
    XTWord gw = tm[XT_TM_GW], gh = tm[XT_TM_GH], cx, cy, idx;
    XTInt x1 = 999, y1 = 999, x2 = -1, y2 = -1;
    for (cy = 0; cy < gh; cy++)
        for (cx = 0; cx < gw; cx++) {
            idx = (XTWord)(cy * gw + cx);
            if ((tm[XT_TM_GRID + (idx >> 3)] >> (idx & 7)) & 1) {
                if ((XTInt)cx < x1) x1 = (XTInt)cx;
                if ((XTInt)cx > x2) x2 = (XTInt)cx;
                if ((XTInt)cy < y1) y1 = (XTInt)cy;
                if ((XTInt)cy > y2) y2 = (XTInt)cy;
            }
        }
    if (x2 < 0) {
        box[0] = 0; box[1] = 0; box[2] = (XTInt)(xt_rd16(tm + XT_TM_W) - 1); box[3] = (XTInt)(xt_rd16(tm + XT_TM_H) - 1);
        return;
    }
    box[0] = (XTInt)(x1 * 4); box[1] = (XTInt)(y1 * 4); box[2] = (XTInt)(x2 * 4 + 3); box[3] = (XTInt)(y2 * 4 + 3);
}

/* nearest foliage cell to (xt_rx, xt_ry) within 16 px and above the stand;
 * moves the point into it. 0 when there is none. */
static int xt_snap_canopy(void)
{
    XTInt r, cx0, cy0, cx, cy, dx, dy, d, bd, bx, by, sy;
    sy = (XTInt)xt_rd16(xt_vtm + XT_TM_STANDY);
    cx0 = (XTInt)(xt_rx >> 2); cy0 = (XTInt)(xt_ry >> 2);
    for (r = 0; r <= XT_REMAP_RANGE; r++) {
        bd = 999; bx = by = 0;
        for (cy = (XTInt)(cy0 - r); cy <= cy0 + r; cy++)
            for (cx = (XTInt)(cx0 - r); cx <= cx0 + r; cx++) {
                dx = (XTInt)(cx > cx0 ? cx - cx0 : cx0 - cx);
                dy = (XTInt)(cy > cy0 ? cy - cy0 : cy0 - cy);
                if (dx != r && dy != r) continue;       /* ring r only */
                if (cx < 0 || cy < 0 || cy * 4 >= sy) continue;
                d = (XTInt)(dx + dy);
                if (d < bd && xt_tree_canopy((XTInt)(cx * 4), (XTInt)(cy * 4))) { bd = d; bx = cx; by = cy; }
            }
        if (bd < 999) {
            bx = (XTInt)(bx * 4); by = (XTInt)(by * 4);         /* the cell's top-left, split out: no multiply before a test */
            if (xt_rx < bx) xt_rx = bx; else if (xt_rx > bx + 3) xt_rx = (XTInt)(bx + 3);
            if (xt_ry < by) xt_ry = by; else if (xt_ry > by + 3) xt_ry = (XTInt)(by + 3);
            if (xt_ry >= sy) xt_ry = (XTInt)(sy - 1);
            return 1;
        }
    }
    return 0;
}

/* One tree-attached record onto the tree in the xt_vtm view: 1 and the record
 * rewritten when it still attaches, 0 when it cannot. */
static int xt_remap_rec(XTByte *r)
{
    XTByte s = (XTByte)(r[6] & 7), idx = (XTByte)(r[6] >> 4);
    XTWord off, dx, dy, obw, obh, nbw, nbh;
    off = 0;
    if (s == XT_S_TOPPER) {
        if (idx >= xt_vtm[XT_TM_NTOP]) return 0;
        xt_wr16(r + 2, xt_rd16(xt_vtm + XT_TM_TOPPER + 4 * idx));
        xt_wr16(r + 4, xt_rd16(xt_vtm + XT_TM_TOPPER + 4 * idx + 2));
        return 1;
    }
    if (s == XT_S_DRAPE) { if (idx >= xt_vtm[XT_TM_NDRAPE]) return 0; off = xt_tree_path(idx); }
    if (s == XT_S_STRING) {
        if (idx >= xt_vtm[XT_TM_NSTRING]) return 0;
        off = xt_tree_path((XTWord)(xt_vtm[XT_TM_NDRAPE] + idx));
    }
    if (s == XT_S_DRAPE || s == XT_S_STRING) {
        if (!off) return 0;
        xt_wr16(r + 2, xt_vtm[off + 1]); xt_wr16(r + 4, (XTWord)(2 * xt_vtm[off + 2]));
        return 1;
    }
    /* an ornament: scale by the ratio of the canopy boxes, then snap to foliage */
    obw = (XTWord)(xt_ob[2] - xt_ob[0] + 1); obh = (XTWord)(xt_ob[3] - xt_ob[1] + 1);
    nbw = (XTWord)(xt_nb[2] - xt_nb[0] + 1); nbh = (XTWord)(xt_nb[3] - xt_nb[1] + 1);
    dx = xt_rd16(r + 2); dy = xt_rd16(r + 4);
    dx = (XTWord)((XTInt)dx < xt_ob[0] ? 0 : dx - (XTWord)xt_ob[0]); if (dx >= obw) dx = (XTWord)(obw - 1);
    dy = (XTWord)((XTInt)dy < xt_ob[1] ? 0 : dy - (XTWord)xt_ob[1]); if (dy >= obh) dy = (XTWord)(obh - 1);
    xt_rx = (XTInt)(xt_nb[0] + (XTInt)((dx * (nbw >> 2)) / (obw >> 2 ? obw >> 2 : 1)));
    xt_ry = (XTInt)(xt_nb[1] + (XTInt)((dy * (nbh >> 2)) / (obh >> 2 ? obh >> 2 : 1)));
    if (!xt_snap_canopy()) return 0;
    xt_wr16(r + 2, (XTWord)xt_rx); xt_wr16(r + 4, (XTWord)xt_ry);
    return 1;
}

/* a wall / floor-back item the (viewed) tree would now hide wholly: it does not fit (qa2-14) */
static int xt_hid_item(XTWord s)
{
    XTByte a = (XTByte)(xt_item[s].attach & 7);
    XTDef *d = xt_def(xt_item[s].def);
    if (!d || (d->flags & XT_DF_SNAPBASE) || (a != XT_S_WALL && a != XT_S_FLOORBACK)) return 0;
    xt_bounds_item(s);
    return xt_item_hidden();
}

static void xt_count_tree(void)
{
    XTWord s;
    xt_st_total = 0; xt_st_removed = 0;
    for (s = 0; s < XT_ITEMS_MAX; s++) {
        if (!xt_item[s].def || (xt_item[s].attach & 7) < XT_S_TREE) continue;
        xt_st_total++;
        xt_item_pack(xt_o8, s);
        if (!xt_remap_rec(xt_o8)) xt_st_removed++;
    }
    for (s = 0; s < XT_ITEMS_MAX; s++)
        if (xt_hid_item(s)) { xt_st_total++; xt_st_removed++; }
}

/* room items other than the skirt-like ones that snap to the tree */
static int xt_room_item(XTWord s)
{
    XTDef *d;
    if (!xt_item[s].def || (xt_item[s].attach & 7) >= XT_S_TREE) return 0;
    d = xt_def(xt_item[s].def);
    return !(d && (d->flags & XT_DF_SNAPBASE));
}

static void xt_count_room(void)
{
    XTWord s;
    xt_st_total = 0; xt_st_removed = 0;
    for (s = 0; s < XT_ITEMS_MAX; s++) {
        if (!xt_room_item(s)) continue;
        xt_st_total++;
        if (xt_try_surface(xt_item[s].def, (XTByte)(xt_item[s].attach & 7), (XTInt)xt_item[s].x, (XTInt)xt_item[s].y))
            xt_st_removed++;
    }
}

int xt_stage_tree(XTWord id)
{
    XTWord n;
    xt_stage_cancel();
    if (id < 1 || id > 16) return XT_R_BADARG;
    n = xt_hook_meta(2, id, xt_scratch, XT_TREEMETA_MAX);
    if (!n) return XT_R_NOMEDIA;
    if (xt_tree_meta_check(xt_scratch, n) || xt_scratch[XT_TM_ID] != id) return XT_R_BADMETA;
    xt_scr_kind = 2; xt_scr_id = id;
    xt_st_total = 0; xt_st_removed = 0;
    if (xt_tree) {
        xt_canopy_box(xt_vtm, xt_ob);
        xt_canopy_box(xt_scratch, xt_nb);
        xt_vtm = xt_scratch;
        xt_count_tree();
        xt_view_live();
    }
    return 0;
}

int xt_stage_room(XTWord id)
{
    XTWord n;
    xt_stage_cancel();
    if (id < 1 || id > 16) return XT_R_BADARG;
    n = xt_hook_meta(1, id, xt_scratch, XT_ROOMMETA_MAX);
    if (!n) return XT_R_NOMEDIA;
    if (xt_room_meta_check(xt_scratch, n) || xt_scratch[XT_RM_ID] != id) return XT_R_BADMETA;
    xt_scr_kind = 1; xt_scr_id = id;
    xt_st_total = 0; xt_st_removed = 0;
    if (xt_room) {
        xt_vrm = xt_scratch;
        xt_count_room();
        xt_view_live();
    }
    return 0;
}

int xt_cmd_set_tree(XTByte mode)
{
    XTWord s;
    XTByte *p, o_room = xt_room, o_tree = xt_tree;
    int r = xt_ready(0xFFFF);
    if (r) return r;
    if (xt_scr_kind != 2) return XT_R_NOSTAGE;
    if (mode > XT_TREE_RESET) return XT_R_BADARG;
    if (xt_scr_id == xt_tree) { xt_stage_cancel(); return XT_R_NOOP; }
    r = xt_activate(0, xt_scr_id);
    if (r) return r;
    xt_scr_kind = 0;
    xt_snap_begin(o_room, o_tree);
    for (s = 0; s < XT_ITEMS_MAX; s++) {
        if (!xt_item[s].def || (xt_item[s].attach & 7) < XT_S_TREE) continue;
        xt_item_pack(xt_o8, s);
        if (mode == XT_TREE_REMAP && xt_remap_rec(xt_o8)) xt_slot_set(s, xt_o8);
        else xt_slot_set(s, 0);
    }
    if (mode == XT_TREE_REMAP)
        for (s = 0; s < XT_ITEMS_MAX; s++)
            if (xt_hid_item(s)) xt_slot_set(s, 0);
    xt_dirty_all();
    p = xt_hpush(); p[0] = HK_SNAP;
    xt_rev++;
    return 0;
}

int xt_cmd_set_room(XTByte mode, XTWord anchor)
{
    XTWord s;
    XTByte *p, o_room = xt_room, o_tree = xt_tree;
    int r = xt_ready(0xFFFF);
    if (r) return r;
    if (xt_scr_kind != 1) return XT_R_NOSTAGE;
    if (mode > XT_ROOM_BARE) return XT_R_BADARG;
    if (xt_scr_id == xt_room) { xt_stage_cancel(); return XT_R_NOOP; }
    r = xt_activate(xt_scr_id, 0);
    if (r) return r;
    xt_scr_kind = 0;
    xt_snap_begin(o_room, o_tree);
    for (s = 0; s < XT_ITEMS_MAX; s++) {
        if (!xt_room_item(s)) continue;
        if (mode == XT_ROOM_KEEP &&
            !xt_try_surface(xt_item[s].def, (XTByte)(xt_item[s].attach & 7), (XTInt)xt_item[s].x, (XTInt)xt_item[s].y)) {
            xt_item_pack(xt_o8, s);
            xt_wr16(xt_o8 + 2, (XTWord)xt_pt_x); xt_wr16(xt_o8 + 4, (XTWord)xt_pt_y);
            xt_slot_set(s, xt_o8);
        } else xt_slot_set(s, 0);
    }
    xt_anchor = (XTByte)(anchor < xt_rm_b(XT_RM_NANCHOR) ? anchor : 0);
    if (!(xt_rm_b(XT_RM_FLAGS) & XT_RF_HEAT)) xt_fx &= (XTByte)~XT_FX_FIRE;
    xt_dirty_all();
    p = xt_hpush(); p[0] = HK_SNAP;
    xt_rev++;
    return 0;
}
