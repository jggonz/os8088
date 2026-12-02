/* xt_layout.c - the row map (XMASTREE-SPEC 3.3) and the window layout (8.1).
 * Runtime lane.
 *
 * The ROW MAP is OS-free: under XT_HOST it builds with target-width types so
 * the host harness (apps/xmastree/hosttest/xt_rowmap_test.c) compares this
 * production builder with the formula for every R in use. The LAYOUT half
 * names the window's regions in display pixels and is target-only.
 *
 * R, the rows a display shows the room in, is a fact about the DISPLAY's
 * geometry - 336 * pixel aspect, which is 448 * screen_h / screen_w - and
 * never about the window's size: the base buffer is decimated to R rows
 * (4.2), so an R that followed the window would cost a pack read per resize.
 * A window too short for R rows shows the top of the room (the minimum size
 * keeps that from happening on any display's own desktop). */

#ifndef XT_TYPES
#define XT_TYPES
#ifdef XT_HOST
typedef uint16_t XTWord;
typedef int16_t XTInt;
#else
typedef unsigned XTWord;
typedef int XTInt;
#endif
#endif

/* display row d -> the logical row it shows; logical row -> the first d
 * with s(d) >= row ([336] = R, so [y2 + 1] - 1 is the last d at or above
 * y2). Built once per R. */
XTWord xt_rowmap[XT_ROOM_H];
XTWord xt_rowinv[XT_ROOM_H + 1];
XTWord xt_rows;                 /* R of the maps above; 0 = never built */

/* XMASTREE-SPEC 3.3, exactly:
 *     t = (d * 672 + 336) / (2 * R)
 *     s = t when t == d (mod 2), else t + 1, unless t + 1 > 335 or it would
 *         not exceed s(d - 1); then t - 1.
 * d * 672 overflows 16 bits, so t walks as a quotient and remainder:
 * (d*672 + 336) / (2R) = ((2d + 1) * 168) / R, and each step adds 336. */
void xt_rowmap_build(XTWord r)
{
    XTWord d, q, rem, qs, rs, t, s, prev, row;
    if (r < 1) r = 1;
    if (r > XT_ROOM_H) r = XT_ROOM_H;
    xt_rows = r;
    q = (XTWord)(168 / r); rem = (XTWord)(168 % r);
    qs = (XTWord)(336 / r); rs = (XTWord)(336 % r);
    prev = 0;
    for (d = 0; d < r; d++) {
        t = q;
        if ((t & 1) == (d & 1)) s = t;
        else {
            s = (XTWord)(t + 1);
            if (s > XT_ROOM_H - 1 || (d && s <= prev)) s = (XTWord)(t - 1);
        }
        xt_rowmap[d] = s;
        prev = s;
        q = (XTWord)(q + qs); rem = (XTWord)(rem + rs);
        if (rem >= r) { rem = (XTWord)(rem - r); q++; }
    }
    d = 0;
    for (row = 0; row <= XT_ROOM_H; row++) {
        while (d < r && xt_rowmap[d] < row) d++;
        xt_rowinv[row] = d;
    }
}

/* R for a screen w x h: round(448 * h / w), kept in 16 bits as
 * (56h + w/16) / (w/8). VGA 640x480 336, EGA 640x350 245, Hercules 720x348
 * 217, CGA 640x200 140, VESA 800x600 and 1024x768 336. */
XTWord xt_rows_for(XTWord sw, XTWord sh)
{
    XTWord r;
    if (sw < 8) return XT_ROOM_H;
    r = (XTWord)((XTWord)(56 * sh + sw / 16) / (sw / 8));
    if (r < 1) r = 1;
    if (r > XT_ROOM_H) r = XT_ROOM_H;
    /* 3.3's formula is not strictly increasing for an ODD R of 253 or more:
     * the last display row (even) needs an even source row, and t + 1 = 336
     * falls back to 334 under the 335 its predecessor took. No shipped
     * display has such an R; one that would gets R - 1. */
    if (r >= 253 && (r & 1)) r--;
    return r;
}

/* Logical rows y1..y2 (inclusive) -> display rows *d1..*d2 of the current
 * map; 0 when no display row shows any of them. */
int xt_rows_of(XTInt y1, XTInt y2, XTInt *d1, XTInt *d2)
{
    if (y1 < 0) y1 = 0;
    if (y2 > XT_ROOM_H - 1) y2 = XT_ROOM_H - 1;
    if (y2 < y1 || !xt_rows) return 0;
    *d1 = (XTInt)xt_rowinv[y1];
    *d2 = (XTInt)(xt_rowinv[y2 + 1] - 1);
    return *d1 <= *d2;
}

#ifndef XT_HOST
/* ---- the layout (8.1) ------------------------------------------------------
 * Every rect is ABSOLUTE screen pixels, x, y, w, h; an absent region has
 * w = h = 0. The room's x is a multiple of 8 and its width is 448 (columns
 * are never resampled), less what the content box cuts off on the right. */
int xt_lr[XT_LR_COUNT][4];
int xt_lay = -1;                /* XT_LAY_*, -1 = not laid out */
int xt_lay_bpp;                 /* the depth the layout was made for */
static int xt_lk_ox, xt_lk_oy, xt_lk_w, xt_lk_h, xt_lk_bpp, xt_lk_sw, xt_lk_sh;

static void xt_lr_set(int i, int x, int y, int w, int h)
{
    if (w < 0) w = 0;
    if (h < 0) h = 0;
    xt_lr[i][0] = x; xt_lr[i][1] = y; xt_lr[i][2] = w; xt_lr[i][3] = h;
}

/* Lay the window out for content (ox, oy, cw x ch) on a sw x sh display of
 * depth bpp. Returns 1 when anything moved (the caller repaints whole), 0
 * when the key is the one already laid out. Rebuilds the row map only when
 * R changes; *r_changed says so (the room base must then be re-made). */
/* The layout a DISPLAY gets (DECISIONS qa1-07): from its width and the
 * tallest content box it can give a window (dch), never from how far a
 * window was squeezed - so a VGA window is FULL at any size it can have,
 * and COMPACT is CGA's. Its stat and action bar heights into xt_lo_st /
 * xt_lo_ac. */
static int xt_lo_st, xt_lo_ac;
static int xt_lay_of(int sw, int dch)
{
    if (sw >= XT_FULL_W && dch >= XT_FULL_H) { xt_lo_st = XT_FULL_STAT; xt_lo_ac = XT_FULL_ACT; return XT_LAY_FULL; }
    if (dch >= XT_MID_H) { xt_lo_st = XT_MID_STAT; xt_lo_ac = XT_MID_ACT; return XT_LAY_MID; }
    xt_lo_st = 0; xt_lo_ac = 0;
    return XT_LAY_COMPACT;
}

/* The smallest CONTENT box that layout still works in on this display: the
 * whole room (R rows x 448, plus a byte of alignment), the toolbox at the
 * width its labels were laid out for, and that layout's bars - but never
 * more than the display can give. */
void xt_lay_min(int sw, int sh, int dch, int *mw, int *mh)
{
    int lay, h;
    lay = xt_lay_of(sw, dch);
    h = (int)xt_rows_for((XTWord)sw, (XTWord)sh) + xt_lo_st + xt_lo_ac;
    if (lay == XT_LAY_FULL && h < XT_FULL_H) h = XT_FULL_H;
    if (lay == XT_LAY_MID && h < XT_MID_H) h = XT_MID_H;
    if (h > dch) h = dch;
    *mh = h;
    *mw = XT_ROOM_W + XT_TOOL_FIT + 7;
    if (*mw > sw) *mw = sw;
}

int xt_layout(int ox, int oy, int cw, int ch, int bpp, int sw, int sh, int dch, int *r_changed)
{
    int rx, room_w, r, stat_h, act_h, spare, top, right;
    *r_changed = 0;
    if (xt_lay >= 0 && ox == xt_lk_ox && oy == xt_lk_oy && cw == xt_lk_w && ch == xt_lk_h
        && bpp == xt_lk_bpp && sw == xt_lk_sw && sh == xt_lk_sh) return 0;
    xt_lk_ox = ox; xt_lk_oy = oy; xt_lk_w = cw; xt_lk_h = ch;
    xt_lk_bpp = bpp; xt_lk_sw = sw; xt_lk_sh = sh;
    r = (int)xt_rows_for((XTWord)sw, (XTWord)sh);
    if ((XTWord)r != xt_rows) { xt_rowmap_build((XTWord)r); *r_changed = 1; }
    xt_lay_bpp = bpp;
    right = ox + cw;
    rx = (ox + 7) & ~7;
    room_w = right - rx;
    if (room_w > XT_ROOM_W) room_w = XT_ROOM_W;
    xt_lay = xt_lay_of(sw, dch);
    stat_h = xt_lo_st; act_h = xt_lo_ac;
    /* the room at the top of its column and the spare height to the action
     * bar - until the box is much taller than the layout needs (VESA), or
     * is the whole screen (fullscreen: CGA's 640x200 has 60 spare rows,
     * qa2-13), when the room is centred in it. The offset is EVEN: the row
     * map's dither and an interleaved card's banks keep their parity. */
    spare = ch - r - act_h - stat_h;
    if (spare < 0) spare = 0;
    top = oy;
    if (spare > XT_CENTRE_SPARE || (cw >= sw && ch >= sh)) top = oy + ((spare / 2) & ~1);
    xt_lr_set(XT_LR_CONT, ox, oy, cw, ch);
    xt_lr_set(XT_LR_ROOM, rx, top, room_w, r);
    xt_lr_set(XT_LR_TOOL, rx + XT_ROOM_W, oy, right - (rx + XT_ROOM_W), ch - stat_h);
    if (act_h) xt_lr_set(XT_LR_ACT, ox, top + r, rx + XT_ROOM_W - ox, oy + ch - stat_h - (top + r));
    else xt_lr_set(XT_LR_ACT, ox, oy, 0, 0);
    if (stat_h) xt_lr_set(XT_LR_STAT, ox, oy + ch - stat_h, cw, stat_h);
    else xt_lr_set(XT_LR_STAT, ox, oy, 0, 0);
    return 1;
}

void xt_layout_forget(void) { xt_lay = -1; }

/* Room display point -> logical point (hit tests). 0 when outside the room. */
int xt_to_logical(int sx, int sy, int *lx, int *ly)
{
    int dx, dy;
    dx = sx - xt_lr[XT_LR_ROOM][0];
    dy = sy - xt_lr[XT_LR_ROOM][1];
    if (xt_lay < 0 || dx < 0 || dy < 0 || dx >= xt_lr[XT_LR_ROOM][2] || dy >= (int)xt_rows) return 0;
    *lx = dx;
    *ly = (int)xt_rowmap[dy];
    return 1;
}

/* Logical row -> display y of the first display row at or below it. */
int xt_to_display_y(int ly)
{
    if (ly < 0) ly = 0;
    if (ly > XT_ROOM_H) ly = XT_ROOM_H;
    return xt_lr[XT_LR_ROOM][1] + (int)xt_rowinv[ly];
}
#endif
