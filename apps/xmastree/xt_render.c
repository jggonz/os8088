/* xt_render.c - the compose loop, dirty rectangles and the work queue
 * (XMASTREE-SPEC 7.1-7.3). Runtime lane.
 *
 * ONE renderer: any rectangle of the window is recomposed from state into
 * the band and committed by bx_out, a strip at a time. A full paint is the
 * same code over many strips. Nothing reads the glass, so a removal cannot
 * leave a trail: the strip is rebuilt from the base, the effects and the
 * scene's items in draw order.
 *
 * THE QUEUE holds DISPLAY rectangles (absolute, inclusive, x rounded out to
 * bytes). Overlapping or touching entries coalesce. It is drained a SLICE at
 * a time: one strip whose height is the least of the rect, what the band
 * holds and the slice budget (XT_SLICE_BYTES of band, about a tick of XT
 * work). The first slice of new work runs where the work arose - a click, a
 * key, a paint - so feedback is immediate; the rest continue from onwake,
 * one slice per wake, each wake re-posting the next. Input queued behind a
 * wake is served before it (the event ring is FIFO), and the music clock is
 * serviced after every slice. The timer never draws the room: effects only
 * post their small cells here. */

/* ---- the queue -------------------------------------------------------------- */
static int xt_q[XT_Q_MAX][4];           /* x1, y1, x2, y2: display, inclusive */
static int xt_qn;
int xt_pf_armed;                        /* the stopwatch's open spans */
static int xt_pf_full;
static int xt_pf_gapon;
#ifdef XT_UI_HAS_BOX
static int xt_nbx, xt_bxroom, xt_bx_stale = 1;  /* the cutter's boxes (below) */
int xt_inv_keep;                        /* the invalidation moves no box (a field's text) */
#endif
#ifdef XT_PF_LONGSTRIPS
int xt_pf_long[XT_PF_LONGN][6], xt_pf_nlong;  /* the long strips, for xmperf */
#endif
int xt_pf_rows, xt_pf_rrows;       /* rows composed; of them, room rows */
static int xt_spent;
int xt_win_hidden;                      /* 1 = nothing shows: nothing to draw */

void xt_queue_drop(void) { xt_qn = 0; }
int xt_queue_busy(void) { return xt_qn != 0; }

/* a long repaint is in flight (effects stand aside until it is done) */
int xt_queue_big(void)
{
    int i, rows;
    rows = 0;
    for (i = 0; i < xt_qn; i++) rows += xt_q[i][3] - xt_q[i][1] + 1;
    return rows > XT_BIG_ROWS;
}

/* the room's display rect, for the split below; meets / wholly inside */
static int xt_mx1, xt_my1, xt_mx2, xt_my2;     /* the room, display */
static int xt_meets_room(int x1, int y1, int x2, int y2)
{
    return x1 <= xt_mx2 && x2 >= xt_mx1 && y1 <= xt_my2 && y2 >= xt_my1;
}
static int xt_in_room(int x1, int y1, int x2, int y2)
{
    return x1 >= xt_mx1 && x2 <= xt_mx2 && y1 >= xt_my1 && y2 <= xt_my2;
}

/* One rect that is wholly inside the room or wholly outside it. Absorbs
 * every queued entry of the SAME side it overlaps - never a merge whose
 * union would straddle the room's edge, so a room strip never carries
 * chrome and a chrome strip never copies the room. */
/* qa1-17: the queue is full - the new rect (xt_nr) absorbs the queued entry
 * of the same side whose union with it grows least (by half perimeter: no
 * long), never one whose chrome union would meet the room. 0: none. */
static int xt_nr[4];
static int ovl_xt_q_absorb(int in)
{
    int i, g, bg, a0, a1, a2, a3;
    int *p, *best;
    best = 0; bg = 32767;
    for (i = 0; i < xt_qn; i++) {
        p = xt_q[i];
        a0 = p[0]; a1 = p[1]; a2 = p[2]; a3 = p[3];
        if (xt_in_room(a0, a1, a2, a3) != in) continue;
        g = a0 + a1 - a2 - a3;                  /* minus its half perimeter... */
        if (xt_nr[0] < a0) a0 = xt_nr[0];
        if (xt_nr[1] < a1) a1 = xt_nr[1];
        if (xt_nr[2] > a2) a2 = xt_nr[2];
        if (xt_nr[3] > a3) a3 = xt_nr[3];
        if (!in && xt_meets_room(a0, a1, a2, a3)) continue;
        g += a2 + a3 - a0 - a1;                 /* ...plus the union's: the growth */
        if (g < bg) { bg = g; best = p; }
    }
    if (!best) return 0;
    if (best[0] < xt_nr[0]) xt_nr[0] = best[0];
    if (best[1] < xt_nr[1]) xt_nr[1] = best[1];
    if (best[2] > xt_nr[2]) xt_nr[2] = best[2];
    if (best[3] > xt_nr[3]) xt_nr[3] = best[3];
    p = xt_q[--xt_qn];
    best[0] = p[0]; best[1] = p[1]; best[2] = p[2]; best[3] = p[3];
    return 1;
}

#define nr xt_nr
static void xt_inval1(int x1, int y1, int x2, int y2)
{
    int i, j, in, ov, u0, u1, u2, u3;
    nr[0] = x1; nr[1] = y1; nr[2] = x2; nr[3] = y2;
    in = xt_in_room(x1, y1, x2, y2);
again:
    i = 0;
    while (i < xt_qn) {
        ov = xt_q[i][0] <= nr[2] && nr[0] <= xt_q[i][2]
            && xt_q[i][1] <= nr[3] && nr[1] <= xt_q[i][3];
        if (ov) ov = xt_in_room(xt_q[i][0], xt_q[i][1], xt_q[i][2], xt_q[i][3]) == in;
        if (ov) {
            u0 = xt_q[i][0] < nr[0] ? xt_q[i][0] : nr[0];
            u1 = xt_q[i][1] < nr[1] ? xt_q[i][1] : nr[1];
            u2 = xt_q[i][2] > nr[2] ? xt_q[i][2] : nr[2];
            u3 = xt_q[i][3] > nr[3] ? xt_q[i][3] : nr[3];
            if (in || !xt_meets_room(u0, u1, u2, u3)) {
                nr[0] = u0; nr[1] = u1; nr[2] = u2; nr[3] = u3;
                xt_qn--;
                for (j = 0; j < 4; j++) xt_q[i][j] = xt_q[xt_qn][j];
                i = 0;
                continue;
            }
        }
        i++;
    }
    if (xt_qn == XT_Q_MAX) {            /* full (qa1-17): never the whole window - */
        if (ovl_xt_q_absorb(in)) goto again;    /* the entry it grows least joins it */
        xt_qn = 0;                      /* (none on its side) */
        xt_invalidate_all();
        return;
    }
    for (j = 0; j < 4; j++) xt_q[xt_qn][j] = nr[j];
    xt_qn++;
}

#undef nr

/* qa1-17 (3): does any queued rect meet this one? */
int xt_queue_meets(int x1, int y1, int x2, int y2)
{
    int i, *p;
    for (i = 0; i < xt_qn; i++) {
        p = xt_q[i];
        if (p[0] <= x2 && x1 <= p[2] && p[1] <= y2 && y1 <= p[3]) return 1;
    }
    return 0;
}

/* Add a display rect; x1/x2 are rounded out to whole bytes, the rect is cut
 * to the content box and then at the room's edges into the part inside the
 * room and up to four parts around it. */
void xt_invalidate(int x1, int y1, int x2, int y2)
{
    int j, cy1, cy2;
    if (xt_lay < 0 || xt_closing) return;
    if (x1 < xt_lr[XT_LR_CONT][0]) x1 = xt_lr[XT_LR_CONT][0];
    if (y1 < xt_lr[XT_LR_CONT][1]) y1 = xt_lr[XT_LR_CONT][1];
    j = xt_lr[XT_LR_CONT][0] + xt_lr[XT_LR_CONT][2] - 1;
    if (x2 > j) x2 = j;
    j = xt_lr[XT_LR_CONT][1] + xt_lr[XT_LR_CONT][3] - 1;
    if (y2 > j) y2 = j;
    if (x2 < x1 || y2 < y1) return;
    x1 &= ~7; x2 |= 7;
    xt_mx1 = xt_lr[XT_LR_ROOM][0]; xt_my1 = xt_lr[XT_LR_ROOM][1];
    xt_mx2 = xt_mx1 + XT_ROOM_W - 1; xt_my2 = xt_my1 + (int)xt_rows - 1;
#ifdef XT_UI_HAS_BOX
    if (!xt_inv_keep && (xt_bxroom || !xt_in_room(x1, y1, x2, y2))) xt_bx_stale = 1;
#endif
    /* inside a dialog's panel the room is not composed: one rect, not cut
     * at the room's edges (qa1-14: a typed letter is one strip) */
    if (!xt_meets_room(x1, y1, x2, y2) || xt_in_room(x1, y1, x2, y2)
        || xt_ui_covered(x1, y1, x2 - x1 + 1, y2 - y1 + 1)) {
        xt_inval1(x1, y1, x2, y2);
        return;
    }
    if (y1 < xt_my1) xt_inval1(x1, y1, x2, xt_my1 - 1);             /* above */
    if (y2 > xt_my2) xt_inval1(x1, xt_my2 + 1, x2, y2);             /* below */
    cy1 = y1 > xt_my1 ? y1 : xt_my1;
    cy2 = y2 < xt_my2 ? y2 : xt_my2;
    if (x1 < xt_mx1) xt_inval1(x1, cy1, xt_mx1 - 1, cy2);           /* left */
    if (x2 > xt_mx2) xt_inval1(xt_mx2 + 1, cy1, x2, cy2);           /* right */
    xt_inval1(x1 > xt_mx1 ? x1 : xt_mx1, cy1, x2 < xt_mx2 ? x2 : xt_mx2, cy2);
}

/* The whole window, as its REGIONS: the room, the toolbox, the action bar,
 * the status line, and the room column's gaps (left of the room, above it,
 * below it when there is no action bar). */
void xt_invalidate_all(void)
{
    int ox, oy, rx, ry, rb, cb;
    xt_qn = 0;
#ifdef XT_UI_HAS_BOX
    xt_bx_stale = 2;    /* a new layout's table is built by the first strip's seam */
#endif
    xt_pf_mark(XT_PF_FULL);
    xt_pf_full = 1;
    ox = xt_lr[XT_LR_CONT][0]; oy = xt_lr[XT_LR_CONT][1];
    rx = xt_lr[XT_LR_ROOM][0]; ry = xt_lr[XT_LR_ROOM][1];
    rb = ry + (int)xt_rows;                     /* below the room */
    cb = xt_lr[XT_LR_STAT][3] ? xt_lr[XT_LR_STAT][1] : oy + xt_lr[XT_LR_CONT][3];
    if (xt_lr[XT_LR_ACT][3]) cb = xt_lr[XT_LR_ACT][1];
    xt_invalidate_region(XT_LR_ROOM);
    if (ry > oy) xt_invalidate(rx, oy, rx + XT_ROOM_W - 1, ry - 1);
    if (rx > ox) xt_invalidate(ox, oy, rx - 1, cb - 1);
    if (cb > rb) xt_invalidate(rx, rb, rx + XT_ROOM_W - 1, cb - 1);
    xt_invalidate_region(XT_LR_TOOL);
    xt_invalidate_region(XT_LR_ACT);
    xt_invalidate_region(XT_LR_STAT);
}

/* a layout region by index (XT_LR_*) */
void xt_invalidate_region(int which)
{
    if (xt_lr[which][2] <= 0 || xt_lr[which][3] <= 0) return;
    xt_invalidate(xt_lr[which][0], xt_lr[which][1],
        xt_lr[which][0] + xt_lr[which][2] - 1, xt_lr[which][1] + xt_lr[which][3] - 1);
}

/* A LOGICAL room rect (inclusive) -> the display rows that show it (7.2). */
void xt_dirty(XTInt x1, XTInt y1, XTInt x2, XTInt y2)
{
    static XTInt d1, d2;
    if (x1 < 0) x1 = 0;
    if (x2 > XT_ROOM_W - 1) x2 = XT_ROOM_W - 1;
    if (x2 < x1 || xt_lay < 0) return;
    if (!xt_rows_of(y1, y2, &d1, &d2)) return;
    xt_invalidate(xt_lr[XT_LR_ROOM][0] + x1, xt_lr[XT_LR_ROOM][1] + d1,
                  xt_lr[XT_LR_ROOM][0] + x2, xt_lr[XT_LR_ROOM][1] + d2);
}

void xt_dirty_room_all(void) { xt_invalidate_region(XT_LR_ROOM); }

/* ---- the editor overlay: selection and placement preview (7.1) ------------- */
int xt_sel = -1;                        /* the selected slot, -1 none */
int xt_pv_on, xt_pv_def, xt_pv_var, xt_pv_x, xt_pv_y, xt_pv_valid;

/* qa1-10: THE overlay rect - the selection frame (k 0) or the preview with
 * its outline (k 1): the item's bounds on this tree (xt_bounds_item, or the
 * preview's def through xt_look) grown by the frame's 2 px, into xt_ov_n -
 * one helper for the draw (xt_overlay) and the invalidation. [4] is the
 * preview's validity (its outline's colour); x1 > x2: none. */
static int xt_ov_r[10], xt_ov_n[5];     /* the rects last invalidated, 5 each; the current */

static int xt_ov_rect(int k)
{
    XTDef *d;
    int *r;
    r = xt_ov_n;
    r[0] = 1; r[2] = 0; r[4] = k ? xt_pv_valid : 0;
    if (k) {
        if (!xt_pv_on || !(d = xt_def((XTWord)xt_pv_def))) return 0;
        xt_look(d, xt_pv_var, -1, xt_pv_x, xt_pv_y);    /* a topper: small on a small tree */
        xt_bx1 = xt_look_x; xt_by1 = xt_look_y;
        xt_bx2 = xt_look_x + xt_look_w - 1; xt_by2 = xt_look_y + xt_look_h - 1;
    } else {
        if (xt_sel < 0) return 0;
        xt_bounds_item((XTWord)xt_sel);
        if (xt_bx2 < xt_bx1) return 0;
    }
    r[0] = xt_bx1 - 2; r[1] = xt_by1 - 2; r[2] = xt_bx2 + 2; r[3] = xt_by2 + 2;
    return 1;
}

/* What was last invalidated is remembered; when the current rect differs -
 * the item was dragged, undone, deleted or re-looked on another tree, the
 * selection or the preview changed - the OLD rect and the new one are
 * dirtied (xt_dirty rounds them out to bytes). Run by every change below
 * and at the start of every slice, so nothing that moves an item has to
 * know about the frame. */
void xt_overlay_sync(void)
{
    int k, j, *o;
    if (xt_sel < 0 && !xt_pv_on && xt_ov_r[0] > xt_ov_r[2] && xt_ov_r[5] > xt_ov_r[7]) return;  /* none, none drawn */
    for (k = 0; k < 2; k++) {
        o = xt_ov_r + k * 5;
        xt_ov_rect(k);
        for (j = 0; j < 5 && o[j] == xt_ov_n[j]; j++) ;
        if (j == 5) continue;
        if (o[0] <= o[2]) xt_dirty(o[0], o[1], o[2], o[3]);
        os88_memcpy(o, xt_ov_n, 10);
        if (o[0] <= o[2]) xt_dirty(o[0], o[1], o[2], o[3]);
    }
}

void xt_select(int slot)
{
    if (slot == xt_sel) return;
    xt_sel = slot;
    xt_overlay_sync();
}

/* Show the placement preview of (def, var) with its pivot at room point
 * (x, y); valid picks the outline. Moving it dirties old and new only. */
void xt_preview(int def, int var, int x, int y, int valid)
{
    if (xt_pv_on && def == xt_pv_def && var == xt_pv_var && x == xt_pv_x && y == xt_pv_y
        && valid == xt_pv_valid) return;
    xt_pv_on = 1; xt_pv_def = def; xt_pv_var = var; xt_pv_x = x; xt_pv_y = y; xt_pv_valid = valid;
    xt_overlay_sync();
}

void xt_preview_off(void)
{
    if (!xt_pv_on) return;
    xt_pv_on = 0;
    xt_overlay_sync();
}

/* ---- composing one strip ------------------------------------------------------
 * The strip's logical window: columns sl_x1..sl_x2, rows sl_y1..sl_y2 (the
 * rows its display rows show). An item outside it is not visited. */
static int xt_sl_x1, xt_sl_x2, xt_sl_y1, xt_sl_y2;

/* slot's look on this tree (xt_look: sprite xt_look_spr, size xt_look_w/h),
 * its room-logical top left into xt_ox/xt_oy, xt_osmall; and its def */
static int xt_ox, xt_oy, xt_osmall;
static XTDef *xt_item_origin(int slot)
{
    XTDef *d;
    int surf, x, y;
    d = xt_def(xt_item[slot].def);
    if (!d) return 0;
    x = (int)xt_item[slot].x; y = (int)xt_item[slot].y;
    surf = xt_item[slot].attach & 7;
    if (surf >= XT_S_TREE) { x += xt_tree_x(); y += xt_tree_y(); }
    xt_osmall = xt_look(d, xt_item[slot].var, surf, x, y);
    xt_ox = xt_look_x; xt_oy = xt_look_y;
    return d;
}

/* draw sprite `spr` of the bank with its top left at logical (lx, ly) */
static void xt_draw_spr(unsigned spr, int lx, int ly)
{
    unsigned off;
    off = xt_spr_at(spr);
    if (off) xr_spr(xt_spr_seg, off, lx, ly);
}

/* is logical (x, y) on an opaque pixel of any of a path item's stamps? */
static int xt_path_opaque(int slot, XTDef *d, int x, int y);

/* ---- path-stamped items (5.3 flag bit3: tinsel, beads, light strings) ------
 * The item's sprite is stamped at every point of its tree path, pivot on the
 * point - the same extent the scene's xt_bounds_rec gives it. A light
 * string's var is its STYLE and every stamp is a bulb (DECISIONS: var 0
 * multicolour i mod 4, 1 warm white, 2 red/green, 3 blue/white; bank
 * colours 0 red 1 warm white 2 green 3 blue; frame 0 dim, 1 lit). */
static XTWord xt_path_of(int slot)
{
    XTByte a, surf;
    a = xt_item[slot].attach;
    surf = (XTByte)(a & 7);
    if (surf != XT_S_DRAPE && surf != XT_S_STRING) return 0;
    return xt_tree_path((XTWord)((a >> 4) + (surf == XT_S_STRING ? xt_vtm[XT_TM_NDRAPE] : 0)));
}

static int xt_bulb_colour(int style, int j)
{
    if (style == 1) return 1;
    if (style == 2) return (j & 1) ? 2 : 0;
    if (style == 3) return (j & 1) ? 1 : 3;
    return j & 3;
}

/* the sprite of stamp j: a bulb's colour and state, else the variant */
static unsigned xt_stamp_spr(int slot, XTDef *d, int j)
{
    int mode, fr;
    if (xt_item[slot].def != XT_DEF_STRING || d->nframes < 2)
        return d->spr0 + xt_item[slot].var * d->nframes;
    mode = XT_FX_LIGHTS(xt_fx);
    if (mode == XT_LIGHTS_OFF) fr = 0;
    else if (mode == XT_LIGHTS_STEADY) fr = 1;
    else fr = (j + xt_fx_frame(slot, 2)) % 3 != 0;   /* two in three lit, moving */
    return d->spr0 + xt_bulb_colour(xt_item[slot].var, j) * d->nframes + fr;
}

static void xt_draw_path(int slot, XTDef *d)
{
    XTWord off, n, j;
    int tx, ty, ax, ay;
    off = xt_path_of(slot);
    if (!off) return;
    n = xt_vtm[off];
    tx = xt_tree_x() - d->px; ty = xt_tree_y() - d->py;
    for (j = 0; j < n; j++) {
        ax = tx + xt_vtm[off + 1 + 2 * j];
        ay = ty + 2 * xt_vtm[off + 2 + 2 * j];
        if (ax > xt_sl_x2 || ax + d->w - 1 < xt_sl_x1
            || ay > xt_sl_y2 || ay + d->h - 1 < xt_sl_y1) continue;
        xt_draw_spr(xt_stamp_spr(slot, d, (int)j), ax, ay);
    }
}

static int xt_path_opaque(int slot, XTDef *d, int x, int y)
{
    XTWord off, n, j;
    int tx, ty, ax, ay;
    unsigned so;
    off = xt_path_of(slot);
    if (!off) return 0;
    n = xt_vtm[off];
    tx = xt_tree_x() - d->px; ty = xt_tree_y() - d->py;
    for (j = 0; j < n; j++) {
        ax = tx + xt_vtm[off + 1 + 2 * j];
        ay = ty + 2 * xt_vtm[off + 2 + 2 * j];
        if (x < ax || x >= ax + d->w || y < ay || y >= ay + d->h) continue;
        so = xt_spr_at(xt_stamp_spr(slot, d, (int)j));
        if (so && xr_opaque(xt_spr_seg, so, x - ax, y - ay)) return 1;
    }
    return 0;
}

static void xt_draw_slot(unsigned seg, int slot)
{
    XTDef *d;
    d = xt_item_origin(slot);
    if (!d) return;
    if (d->flags & XT_DF_PATH) { xt_draw_path(slot, d); return; }
    if (xt_ox > xt_sl_x2 || xt_ox + xt_look_w - 1 < xt_sl_x1
        || xt_oy > xt_sl_y2 || xt_oy + xt_look_h - 1 < xt_sl_y1) return;
    xt_draw_spr(xt_look_spr + (xt_osmall ? 0 : xt_fx_frame(slot, d->nframes)), xt_ox, xt_oy);
}

static void xt_overlay(unsigned seg)
{
    int *r;
    r = xt_ov_n;                        /* the rects the invalidation uses */
    if (xt_ov_rect(0)) {
        xr_outline(r[0], r[1], r[2], r[3], XT_C_BLACK, 0);
        xr_outline(r[0] + 1, r[1] + 1, r[2] - 1, r[3] - 1, XT_C_GOLD, 0);
    }
    if (xt_ov_rect(1)) {
        if (seg) xt_draw_spr(xt_look_spr, r[0] + 2, r[1] + 2);     /* its look */
        if (xt_pv_valid) {
            xr_outline(r[0], r[1], r[2], r[3], XT_C_BLACK, 0);
            xr_outline(r[0] + 1, r[1] + 1, r[2] - 1, r[3] - 1, XT_C_LGREEN, 0);
        } else {
            xr_outline(r[0] + 1, r[1] + 1, r[2] - 1, r[3] - 1, XT_C_LRED, 1);
        }
    }
}

/* Compose the room's part of the current strip (sx, sy, sw, sn: display),
 * in XMASTREE-SPEC 7.1's order. */
static void xt_room_compose(int sx, int sy, int sw, int sn)
{
    int rx, ry, d0, d1, x1, x2, pos, n, nb;
    unsigned bank, base;
    rx = xt_lr[XT_LR_ROOM][0]; ry = xt_lr[XT_LR_ROOM][1];
    x1 = sx < rx ? rx : sx;
    x2 = sx + sw - 1;
    if (x2 > rx + xt_lr[XT_LR_ROOM][2] - 1) x2 = rx + xt_lr[XT_LR_ROOM][2] - 1;
    d0 = sy - ry; d1 = sy + sn - 1 - ry;
    if (d0 < 0) d0 = 0;
    if (d1 > (int)xt_rows - 1) d1 = (int)xt_rows - 1;
    if (x2 < x1 || d1 < d0) return;
    base = xt_base;
    if (!base || xp_stale()) {          /* no art (yet): the room's ground */
        bx_fill(x1, ry + d0, x2, ry + d1, XT_C_DGREY);
        return;
    }
    xt_sl_x1 = x1 - rx; xt_sl_x2 = x2 - rx;
    xt_sl_y1 = (int)xt_rowmap[d0]; xt_sl_y2 = (int)xt_rowmap[d1];
    xt_base_strip(base);                            /* 1: the base */
    xt_fx_compose(base);                            /* 2, 3: snow, fire */
    bank = xt_bank_seg();
    n = (int)xt_nitems;
    nb = (int)xt_scene_nbelow();
    for (pos = 0; bank && pos < nb; pos++)          /* 4: layers 0..2 */
        xt_draw_slot(bank, (int)xt_scene_order((XTWord)pos));
    if (xt_tree_seg && !xp_stale())                 /* 5: the tree */
        xr_spr(xt_tree_seg, 0, xt_tree_x(), xt_tree_y());
    for (pos = nb; bank && pos < n; pos++)          /* 6: layers 4, 5 */
        xt_draw_slot(bank, (int)xt_scene_order((XTWord)pos));
    xt_overlay(bank);                               /* 7: the editor's */
}

/* ---- the slice -----------------------------------------------------------------
 * Strips off the queue, under the lock with the clip armed, until the slice
 * has run XT_SLICE_PIT (40 ms on the pit_now clock): TIME, not bytes, because
 * a strip's cost is its pixels AND its calls, and a faster machine should
 * simply do more. A strip's height is what is left of the slice over the
 * measured cost of a row at its width (xt_unit: pit units per byte column
 * per row, learnt from strips tall enough that their fixed cost does not
 * dominate), never below XT_MIN_ROWS - one-row strips pay the fixed cost per
 * row, which made a whole-window paint 45 s on the XT. Returns 1 when work
 * remains. */
int xt_slice_bytes_max;                 /* the most band bytes a slice spent */
/* Row costs are learnt per KIND of strip - [0] the room, [1] chrome - since
 * the two differ several-fold per byte column (the room composes a base, a
 * tree and items; chrome is fills and text). */
static unsigned xt_unit[2] = {XT_FIRST_UNIT, XT_FIRST_UNIT};

#ifdef XT_UI_HAS_BOX
/* ---- the cutter: strips on WIDGET boundaries (DECISIONS, performance round,
 * ruling 1) -----------------------------------------------------------------
 * A widget costs nearly the same however few of its rows a strip holds (an
 * action button 34-39 ms on the XT), so a strip that cuts a widget pays for
 * it once a piece: a whole-window paint drew each widget about seven times.
 * The UI names its widgets' painted extents (xt_ui_box, xt.h); they are
 * copied here when the table may have changed (xt_bx_stale: any invalidation
 * that is not wholly inside a room no box meets - a widget whose rect moved
 * invalidated it), and each strip is one box's columns down to the box's
 * bottom (bound by the band only: a slice may run one widget long) or rows
 * no box meets (ground and panel borders: bound by the band and
 * XT_GROUND_BYTES). Boxes are only a cost model: a stale list cuts badly,
 * never wrongly, since every queued pixel is still composed. Flat arrays:
 * the scan runs once a strip on an 8088. The cutter is overlay code (one far
 * call a strip, ~47 us): the resident image has no room for it. */
int xt_bx[4];
static int xt_b1[XT_BOX_MAX], xt_b2[XT_BOX_MAX], xt_b3[XT_BOX_MAX], xt_b4[XT_BOX_MAX];
static int xt_cut_box;                  /* this strip is one box's column */

static void ovl_xt_boxes(void)
{
    int i, r;
    xt_bx_stale = xt_bx_stale == 2;     /* 2: the table may be rebuilt by the next strip */
    xt_nbx = 0; xt_bxroom = 0;
    for (i = 0; xt_nbx < XT_BOX_MAX && (r = xt_ui_box(i)) >= 0; i++) {
        if (!r || xt_bx[2] < xt_bx[0] || xt_bx[3] < xt_bx[1]) continue;
        xt_b1[xt_nbx] = xt_bx[0]; xt_b2[xt_nbx] = xt_bx[1];
        xt_b3[xt_nbx] = xt_bx[2]; xt_b4[xt_nbx] = xt_bx[3];
        if (xt_meets_room(xt_bx[0], xt_bx[1], xt_bx[2], xt_bx[3])) xt_bxroom = 1;
        xt_nbx++;
    }
}

static void ovl_xt_qpush(int x1, int y1, int x2, int y2)
{
    xt_q[xt_qn][0] = x1; xt_q[xt_qn][1] = y1; xt_q[xt_qn][2] = x2; xt_q[xt_qn][3] = y2;
    xt_qn++;
}

/* Cut the queue head on the boxes; returns the most rows its strip may take,
 * 0 when no box meets the head. When no box starts within XT_MIN_ROWS of the
 * head's top, the strip is the rows down to the first box (ground and panel
 * borders only). Otherwise it is a BAND: the rows from the top to the lowest
 * bottom of the boxes there, grown until no box straddles its bottom edge -
 * so no widget is cut by a row edge - and of that band, the columns from the
 * head's left to the right edge of its leftmost box, grown until no box
 * straddles that edge (neighbours sharing a byte column ride together). The
 * head becomes that piece; the band right of it and the rows below are
 * queued again. A side part narrower than XT_CUT_SIDE rides with the piece:
 * each strip pays bx_new, the seam's widget walk, bx_out and a gap. */
static int ovl_xt_cut_head(int inroom)
{
    int i, t, x1, y1, x2, y2, yb, ce, bl, more;
    xt_cut_box = 0;
    if (xt_bx_stale) ovl_xt_boxes();
    if (inroom && !xt_bxroom) return 0;         /* the room, no dialog over it */
    x1 = xt_q[0][0]; y1 = xt_q[0][1]; x2 = xt_q[0][2]; y2 = xt_q[0][3];
    t = 32767; yb = -1;
    for (i = 0; i < xt_nbx; i++) {
        if (xt_b1[i] > x2 || xt_b3[i] < x1 || xt_b2[i] > y2 || xt_b4[i] < y1) continue;
        if (xt_b2[i] < t) t = xt_b2[i];
        if (xt_b2[i] < y1 + XT_MIN_ROWS && xt_b4[i] > yb) yb = xt_b4[i];
    }
    if (t == 32767) return 0;
    if (yb < 0) return t - y1;                  /* rows no box meets */
    if (yb > y2) yb = y2;
    bl = 32767; ce = x2;
    for (i = 0; i < xt_nbx; i++)                /* the band's leftmost box */
        if (xt_b1[i] <= x2 && xt_b3[i] >= x1 && xt_b2[i] <= yb && xt_b4[i] >= y1 && xt_b1[i] < bl) {
            bl = xt_b1[i]; ce = xt_b3[i] | 7;
        }
    do {                                        /* no box across its right edge */
        more = 0;
        if (ce >= x2) { ce = x2; break; }
        for (i = 0; i < xt_nbx; i++)
            if (xt_b2[i] <= yb && xt_b4[i] >= y1 && xt_b1[i] <= ce && xt_b3[i] > ce) {
                ce = xt_b3[i] | 7; more = 1;
            }
    } while (more);
    if (x2 - ce < XT_CUT_SIDE) ce = x2;
    if (xt_qn + 2 > XT_Q_MAX) ce = x2;          /* full: the band's whole width */
    else {
        if (ce < x2) ovl_xt_qpush(ce + 1, y1, x2, yb);
        if (yb < y2) ovl_xt_qpush(x1, yb + 1, x2, y2);
        xt_q[0][2] = ce; xt_q[0][3] = yb;
    }
    xt_cut_box = 1;
    return yb - y1 + 1;
}
#endif

/* The room before the chrome: a placement's first feedback is the room
 * (DECISIONS: first feedback <= 100 ms), and a status bar or a button that
 * changed with it waits for the next strip. */
int xt_one;

/* Round 2 (a): the click's own first strip, from the UI's click BEFORE its
 * widget rebuild - the room rect the click changed, a placed item's whole
 * (to XT_ONE_ROWS), so the first pixels after a placement are the item's
 * and not the ~100 ms rebuild's; nothing when no room rect is queued (a
 * chrome rect would draw the widgets before they are rebuilt). The rest -
 * the chrome the click changed - follows in the click's own slice and the
 * wake. */
int xt_flush_room(void)
{
    int i;
    for (i = 0; i < xt_qn; i++)
        if (xt_in_room(xt_q[i][0], xt_q[i][1], xt_q[i][2], xt_q[i][3])) break;
    if (i == xt_qn) return 0;
    xt_one = 1;
    xt_flush();
    xt_one = 0;
    return 1;
}

/* Round 3 items 2 + 5: ONE priority rule. The rect that drains first is an
 * open dialog's panel (the modal over a screen still repainting beneath
 * it: qa3-11), else the widget the last input acted on (xt_prior: a
 * selector's card, the focused field), else the room (a placement). The
 * first queued rect that meets it is cut to the part inside, which goes
 * to the head; the rest of it is queued behind. With nothing queued there
 * any more, the acted-on rect is spent. */
static int xt_pri[4], xt_pri_on, xt_pr[4];

void xt_prior(int x, int y, int w, int h)
{
    xt_pri[0] = x; xt_pri[1] = y; xt_pri[2] = x + w - 1; xt_pri[3] = y + h - 1;
    xt_pri_on = 1;
}

static int ovl_xt_pri_first(void)
{
    int i, j, t, a, b;
    if (xt_ui_panel(xt_pr)) { xt_pr[2] += xt_pr[0] - 1; xt_pr[3] += xt_pr[1] - 1; }
    else if (xt_pri_on) for (j = 0; j < 4; j++) xt_pr[j] = xt_pri[j];
    else return 0;
    xt_pr[0] &= ~7; xt_pr[2] |= 7;              /* whole bytes, like every queued rect */
    for (i = 0; i < xt_qn; i++)
        if (xt_q[i][0] <= xt_pr[2] && xt_pr[0] <= xt_q[i][2] && xt_q[i][1] <= xt_pr[3] && xt_pr[1] <= xt_q[i][3])
            break;
    if (i == xt_qn) { xt_pri_on = 0; return 0; }
    if (xt_qn + 4 <= XT_Q_MAX) {                /* the part inside first, the rest behind */
        a = xt_q[i][1] > xt_pr[1] ? xt_q[i][1] : xt_pr[1];
        b = xt_q[i][3] < xt_pr[3] ? xt_q[i][3] : xt_pr[3];
        if (xt_q[i][1] < a) ovl_xt_qpush(xt_q[i][0], xt_q[i][1], xt_q[i][2], a - 1);
        if (xt_q[i][3] > b) ovl_xt_qpush(xt_q[i][0], b + 1, xt_q[i][2], xt_q[i][3]);
        if (xt_q[i][0] < xt_pr[0]) { ovl_xt_qpush(xt_q[i][0], a, xt_pr[0] - 1, b); xt_q[i][0] = xt_pr[0]; }
        if (xt_q[i][2] > xt_pr[2]) { ovl_xt_qpush(xt_pr[2] + 1, a, xt_q[i][2], b); xt_q[i][2] = xt_pr[2]; }
        xt_q[i][1] = a; xt_q[i][3] = b;
    }
    if (i) for (j = 0; j < 4; j++) { t = xt_q[0][j]; xt_q[0][j] = xt_q[i][j]; xt_q[i][j] = t; }
    return 1;
}

static void ovl_xt_room_first(void)
{
    int i, j, t;
    if (ovl_xt_pri_first()) return;
    if (xt_qn < 2) return;
    for (i = 0; i < xt_qn; i++)
        if (xt_in_room(xt_q[i][0], xt_q[i][1], xt_q[i][2], xt_q[i][3])) break;
    if (i == 0 || i == xt_qn) return;
    for (j = 0; j < 4; j++) { t = xt_q[0][j]; xt_q[0][j] = xt_q[i][j]; xt_q[i][j] = t; }
}

static int xt_render_strip(void)
{
    int x, y, w, h, n, rows, bpr, ground, inroom, cols, kind, learn, cutr, shown;
    unsigned t0, left, per, cost;
    ovl_xt_room_first();
    x = xt_q[0][0]; y = xt_q[0][1];
    w = xt_q[0][2] - x + 1; h = xt_q[0][3] - y + 1;
    kind = !(x >= xt_lr[XT_LR_ROOM][0] && x + w <= xt_lr[XT_LR_ROOM][0] + XT_ROOM_W
             && y >= xt_lr[XT_LR_ROOM][1] && y < xt_lr[XT_LR_ROOM][1] + (int)xt_rows);
    cutr = 0;
#ifdef XT_UI_HAS_BOX
    cutr = ovl_xt_cut_head(!kind);
    w = xt_q[0][2] - x + 1; h = xt_q[0][3] - y + 1;     /* a band's piece */
#endif
    rows = bx_rows(x, y, w, h);
    if (rows <= 0) { xt_qn = 0; return 0; }
    cols = w >> 3;
    bpr = cols * (xt_lay_bpp >= 4 ? 4 : 1);
    learn = 0;
#ifdef XT_UI_HAS_BOX
    if (kind || xt_cut_box) {
        /* a box whole, or rows no box meets as tall as XT_GROUND_BYTES */
        n = xt_cut_box ? cutr : XT_GROUND_BYTES / bpr;
        if (!xt_cut_box && cutr && n > cutr) n = cutr;
        if (n < 1) n = 1;
    } else
#endif
    {
    t0 = xt_pf_elapsed(XT_PF_SLICE);
    left = t0 < XT_SLICE_PIT ? XT_SLICE_PIT - t0 : 0;
    per = xt_unit[kind] < 65535u / (unsigned)cols ? xt_unit[kind] * (unsigned)cols : 65535u;
    /* a slice that has already drawn does not START a strip its floor would
     * carry past the budget: that strip opens the next slice instead */
    if (xt_spent && per > left / XT_MIN_ROWS) return -1;
    n = (int)(left / per);
    if (n < XT_MIN_ROWS) n = XT_MIN_ROWS;
    if (cutr && n > cutr) n = cutr;             /* stop at a box (a dialog) */
    learn = n >= XT_MIN_ROWS;                   /* tall enough to learn from */
    }
    if (xt_one && !kind && n < XT_ONE_ROWS) n = XT_ONE_ROWS;  /* the click's item, whole */
    t0 = xt_pf_elapsed(XT_PF_SLICE);
    if (n > h) n = h;
    if (n > rows) n = rows;
    xt_spent += n * bpr;
    /* a strip wholly inside the room is covered by the base: no ground fill */
    inroom = xt_base && !kind && y + n <= xt_lr[XT_LR_ROOM][1] + (int)xt_rows;
    /* under a dialog's panel the room is not composed: the panel fills its
     * face (qa1-14: a typed letter's strip is the field, not the room) */
    cutr = xt_ui_covered(x, y, w, n);   /* (cutr is spent: the panel's face) */
    shown = !cutr && xt_ui_room_shown();
    ground = cutr || (inroom && shown) ? -1 : XT_C_NAVY;
    xt_pf_mark(XT_PF_STRIP);
    bx_new(x, y, w, n, ground);
    xt_pf_rows += n;
    if (!kind) xt_pf_rrows += n;
    xt_pf_mark(XT_PF_PHASE);
    if (shown) xt_room_compose(x, y, w, n);
    xt_pf_add(XT_PF_COMPOSE, XT_PF_PHASE);
    xt_pf_mark(XT_PF_PHASE);
    xt_ui_strip(x, y, w, n);
    xt_pf_add(XT_PF_UI, XT_PF_PHASE);
    xt_pf_mark(XT_PF_PHASE);
    bx_out();
    xt_pf_add(XT_PF_OUT, XT_PF_PHASE);
    xt_pf_span(XT_PF_STRIP, XT_PF_STRIP);
#ifdef XT_PF_LONGSTRIPS                  /* a measurement build: the strips of 55 ms+ */
    if (xt_pf_nlong < XT_PF_LONGN && xt_pf_elapsed(XT_PF_STRIP) == 65535u) {
        cost = (unsigned)xt_pf_nlong++;
        xt_pf_long[cost][0] = x; xt_pf_long[cost][1] = y; xt_pf_long[cost][2] = w;
        xt_pf_long[cost][3] = n; xt_pf_long[cost][4] = kind;
#ifdef XT_UI_HAS_BOX
        xt_pf_long[cost][5] = xt_cut_box;
#endif
    }
#endif
    if (learn) {
        cost = xt_pf_elapsed(XT_PF_SLICE) - t0;
        per = cost / (unsigned)n / (unsigned)cols + 1;
        xt_unit[kind] = (xt_unit[kind] >> 1) + (per >> 1) + 1;
    }
    xt_q[0][1] += n;
    if (xt_q[0][1] > xt_q[0][3]) {
        xt_qn--;
        if (xt_qn) { xt_q[0][0] = xt_q[xt_qn][0]; xt_q[0][1] = xt_q[xt_qn][1];
                     xt_q[0][2] = xt_q[xt_qn][2]; xt_q[0][3] = xt_q[xt_qn][3]; }
    }
    return xt_qn != 0;
}

int xt_slice_long;
static XTByte xt_kbq[4];
static int ovl_xt_input_pending(void)
{
    os88_seg_get(xt_kbq, 0x40, 0x1A, 4);        /* the ROM's type-ahead head, tail */
    return xt_kbq[0] != xt_kbq[2] || xt_kbq[1] != xt_kbq[3] || os88_evq_pending();
}

int xt_render_slice(void)
{
    int more, n;
    if (xt_lay >= 0 && !xt_closing) xt_overlay_sync();     /* qa1-10: a moved item's frame */
    xt_spent = 0;
    more = xt_qn != 0;
    if (!more) return 0;
    if (xt_pf_gapon) xt_pf_add(XT_PF_GAP, XT_PF_GAP);
    xt_pf_mark(XT_PF_SLICE);
    xt_pf_band();
#ifdef XT_UI_HAS_BOX
#endif
    n = 0;
    while (more > 0) {
        more = xt_render_strip();       /* -1: the next strip opens the next slice */
        if (xt_one) break;              /* the click's flush: its first strip only */
        if (xt_pf_elapsed(XT_PF_SLICE) < XT_SLICE_PIT) continue;
        /* round 3 item 3: the wake's slice goes on past its 40 ms - under the
         * same lock, the music's turn between strips - until input waits
         * (a key in the ROM's buffer, a click in the kernel's queue) or
         * XT_SLICE_RUN strips have run (the cursor and the timer's turn) */
        if (!xt_slice_long || ++n >= XT_SLICE_RUN || more < 0 || ovl_xt_input_pending()) break;
        xt_music_tick();
    }
    xt_pf_span(XT_PF_SLICE, XT_PF_SLICE);
    if (xt_spent > xt_slice_bytes_max) xt_slice_bytes_max = xt_spent;
    if (xt_pf_armed == 2) { xt_pf_span(XT_PF_FIRST, XT_PF_INPUT); xt_pf_armed = 1; }
    if (!xt_qn && !xt_one) {           /* (the click's room strip is not its end: the
                                         * chrome it changed is queued after it) */
        if (xt_pf_armed) { xt_pf_span(XT_PF_DONE, XT_PF_INPUT); xt_pf_armed = 0; }
        if (xt_pf_full) { xt_pf_span(XT_PF_FULL, XT_PF_FULL); xt_pf_full = 0; }
    }
    xt_pf_gapon = xt_qn != 0;
    if (xt_pf_gapon) xt_pf_mark(XT_PF_GAP);
    return xt_qn != 0;
}

void xt_perf_input(void) { xt_pf_mark(XT_PF_INPUT); xt_pf_armed = 2; }
/* the end of an input's callback: nothing queued after its room strip */
void xt_perf_settle(void) { if (xt_pf_armed == 1 && !xt_qn) { xt_pf_span(XT_PF_DONE, XT_PF_INPUT); xt_pf_armed = 0; } }

void xt_perf_reset(void)
{
    int i;
#ifdef XT_PF_LONGSTRIPS
    xt_pf_nlong = 0;
#endif
    for (i = 0; i < 14; i++) {
        xt_pf[i * 6 + 4] = 0; xt_pf[i * 6 + 5] = 0;
        if (i >= XT_PF_COMPOSE) { xt_pf[i * 6 + 2] = 0; xt_pf[i * 6 + 3] = 0; }
    }
    xt_pf_rows = 0; xt_pf_rrows = 0;
}

void xt_music_tick(void)
{
    if (xt_mus_wait) xt_mus_tick();     /* qa3-09: 3 ticks after the disk work */
    xt_pf_span(xt_loading ? XT_PF_TICKLOAD : XT_PF_TICK, XT_PF_TICK);
    xt_pf_mark(XT_PF_TICK);
    gkm_tick();
    xa_tick();
}

/* ---- per-pixel opacity (the scene's hit test) ---------------------------------- */
int xt_px_opaque(XTWord slot, XTInt x, XTInt y)
{
    XTDef *d;
    unsigned off;
    d = xt_item_origin((int)slot);
    if (!d) return 0;
    if (d->flags & XT_DF_PATH) return xt_path_opaque((int)slot, d, x, y);
    off = xt_spr_at(xt_look_spr);         /* xt_item_origin's look */
    if (!off) return 0;
    return xr_opaque(xt_spr_seg, off, x - xt_ox, y - xt_oy);
}

/* ---- the base: copy and decimate (the asm compositor does the bytes) ---------- */
/* the base's plane segments, re-derived at every use (it may have moved;
 * kern_mega: os88_seg_sub, never arithmetic) */
static unsigned xt_bp[4];
static void xt_base_planes(unsigned base, int np)
{
    int k;
    for (k = 0; k < np; k++) xt_bp[k] = os88_seg_sub(base, k * XT_PLANE_PARAS, XT_PLANE_PARAS);
    for (; k < 4; k++) xt_bp[k] = 0;
}

void xt_base_strip(unsigned base)
{
    xt_base_planes(base, xt_base_depth ? 1 : 4);
    xr_basesegs(xt_bp[0], xt_bp[1], xt_bp[2], xt_bp[3]);
    xr_base();
}

/* a freshly decoded base (336 rows a plane) -> the layout's R, in place */
void xt_base_decimate(unsigned base, int planes, int rows)
{
    int k;
    (void)rows;
    xt_base_planes(base, planes);
    for (k = 0; k < planes; k++) xr_decimate(xt_bp[k]);
}

/* the glass mask's segment (logical rows), 0 = none */
unsigned xt_glass_seg(unsigned base)
{
    if (!xt_glass_paras) return 0;
    return os88_seg_sub(base, (xt_base_depth ? 1 : 4) * XT_PLANE_PARAS, xt_glass_paras);
}
