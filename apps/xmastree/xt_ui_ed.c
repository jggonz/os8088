/* xt_ui_ed.c - the editor: toolbox, palette, swatches, room effects, the
 * Holiday Radio, the action bar, the status line, placement, selection,
 * drag, keyboard placement, and the Celebrate view (XMASTREE-SPEC 8.2-8.4;
 * brief US-04..US-07, US-11). UI lane.
 *
 * Everything here is an ovl_ function except the pointer poll in xt_ui.c's
 * xt_tick, which is the only per-tick path: it compares the pointer with
 * the last position and returns when it has not moved, so an idle hover
 * costs one os88_mouse a tick and never a placement test. */

int xu_tab, xu_ppage, xu_tool, xu_tvar, xu_kcur, xu_kx, xu_ky;
int xu_pal[XU_PALMAX], xu_npal, xu_cpp;
int xu_drag = -1, xu_dgx, xu_dgy, xu_dpx, xu_dpy, xu_dmoved, xu_dnx, xu_dny;
int xu_mi = -1;                 /* the meter's widget, -1 none */
static int xu_swdef;            /* the def the swatches show, 0 none */
static int xu_cellh, xu_cellw;
int xu_ri = -1, xu_rclear;      /* the room widget; no other widget meets the room */

/* ---- the palette: the bank's defs of this tab, in slot order ----------- */
void xu_pal_build(void)
{
    int id, k, j, slot;
    static unsigned char sl[XU_PALMAX];
    XTDef *d;
    xu_npal = 0;
    if (!xt_bank_ok()) return;
    for (id = 1; id < XT_DEFIX_MAX; id++) {
        d = xt_def((XTWord)id);
        if (!d) continue;
        if (xu_tab == XU_TAB_MORE) continue;
        if (d->tab != xu_tab) continue;
        slot = d->slot;
        if (xu_npal >= XU_PALMAX) break;
        for (k = xu_npal; k > 0 && sl[k - 1] > slot; k--) { sl[k] = sl[k - 1]; xu_pal[k] = xu_pal[k - 1]; }
        sl[k] = (unsigned char)slot; xu_pal[k] = id;
        xu_npal++;
    }
    j = xu_cpp > 0 ? (xu_npal + xu_cpp - 1) / xu_cpp : 1;
    if (xu_ppage >= j) xu_ppage = j ? j - 1 : 0;
}

/* the def a placed item has, 0 none */
static int xu_seldef(void)
{
    if (xt_sel < 0 || xt_sel >= XT_ITEMS_MAX) return 0;
    return xt_item[xt_sel].def;
}

/* the swatches show the picked tool, else the selected item */
static int xu_swatch_def(void)
{
    XTDef *d;
    int id;
    id = xu_tool ? xu_tool : xu_seldef();
    if (!id) return 0;
    d = xt_def((XTWord)id);
    if (!d || d->nvar < 2) return 0;
    return id;
}

int xu_ed_swatch_colour(int var)
{
    const char *s;
    int c;
    if (!xu_swdef) return -1;
    s = bx_str(XU_CAT(XU_CAT_SWATCH + xu_swdef));
    while (var > 0 && *s) { s++; var--; }
    c = *s;
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

/* a cell's art: the bank's palette icon (XMASTREE-SPEC 4.3), else the
 * decoration's own sprite when it fits the cell (both drawn by the room
 * compositor through the row map, so they have the room's aspect on every
 * adapter), else just its name. The drape defs' own sprites are the little
 * stamps a path repeats, which say nothing in a cell: until the bank carries
 * icons for them, the UI's own stand in. */
static int xu_icon(int def)
{
    switch (def) {
    case 13: return XT_S_IC_TINSEL;
    case 14: return XT_S_IC_BEADS;
    case 15: return XT_S_IC_LIGHTS;
    }
    return 0;
}

/* A cell's icon has its OWN row map (XMASTREE-SPEC 3.3's parity rule): the
 * room's map shrinks a 40-row icon to 17 rows on CGA, an unreadable smudge
 * in a cell with twice that height free. An icon is shown in n display rows,
 * at most twice the room's scale, never stretched past 1:1, and never taller
 * than the cell leaves (xu_imap_for); xr_spr then draws it through this map
 * with the "room" narrowed to the icon (rows = n). */
#define XU_IMAP 48
static int xu_imap[XU_IMAP], xu_iinv[2];
static int xu_imh, xu_imn;              /* the map's (h, n), to skip a rebuild */
static int xu_imap_for(int h, int avail)
{
    int n, d, t;
    n = h * (int)(xt_rows >> 3) / 21;          /* twice the room's scale (h * R / 168) */
    if (n > h) n = h;
    if (n > avail) n = avail;
    if (n > XU_IMAP) n = XU_IMAP;
    if (n < 1) return 0;
    if (h == xu_imh && n == xu_imn) return n;
    for (d = 0; d < n; d++) {
        t = (int)((unsigned)(2 * d + 1) * (unsigned)h / (unsigned)(2 * n));
        if ((t & 1) != (d & 1)) t = t + 1 < h ? t + 1 : t - 1;
        xu_imap[d] = t;
    }
    xu_imh = h; xu_imn = n;
    return n;
}

static unsigned char xu_sh[4];
void xu_ed_cell(int i)
{
    int x, y, w, h, def, fh, rows, sx, sy, sw, ic, sz;
    unsigned seg, off, spr;
    XTDef *d;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i];
    def = xu_pal[xu_ppage * xu_cpp + xu_wn[i]];
    fh = bx_fonth(xu_wfo[i]);
    if (xt_bpp < 4) {   /* 1 bpp: the black-outlined decoration on white; the chosen one's name inverted */
        sx = xu_wf[i] & F_ON;
        bx_fill(x, y, x + w - 1, y + h - 1, XT_C_WHITE);
        if (sx) bx_fill(x + 1, y + h - fh - 3, x + w - 2, y + h - 2, XT_C_BLACK);
        gk_text(x + 2, y + h - fh - 2, w - 4, xu_wl[i], sx ? XT_C_WHITE : XT_C_BLACK, xu_wfo[i], GK_CENTRE | GK_FIT);
    } else {
        sx = (xu_wf[i] & F_ON) ? XT_C_GOLD : 9;
        if (xu_gnd) {                   /* the face is the navy ground: only the 2 px frame */
            bx_fill(x, y, x + w - 1, y + 1, sx);
            bx_fill(x, y + h - 2, x + w - 1, y + h - 1, sx);
            bx_fill(x, y + 2, x + 1, y + h - 3, sx);
            bx_fill(x + w - 2, y + 2, x + w - 1, y + h - 3, sx);
        } else {
            bx_fill(x, y, x + w - 1, y + h - 1, sx);
            bx_fill(x + 2, y + 2, x + w - 3, y + h - 3, XT_C_NAVY);
        }
        gk_text(x + 2, y + h - fh - 2, w - 4, xu_wl[i], XT_C_WHITE, xu_wfo[i], GK_CENTRE | GK_FIT);
    }
    d = xt_def((XTWord)def);
    seg = xt_bank_seg();
    if (!d || !seg) return;
    /* the bank's icon (XMASTREE-SPEC 4.3) when the item itself is too big,
     * else the selected variant's own first frame */
    sx = (def == xu_tool) ? xu_tvar : 0;
    if (sx >= d->nvar) sx = 0;
    spr = d->spr0 + sx * d->nframes;
    sw = d->w;
    os88_seg_get(xu_sh, seg, 10, 2);
    off = xp_w(xu_sh);
    if (off && def < XT_DEFIX_MAX && xt_def_ix[def]) {
        os88_seg_get(xu_sh, seg, off + (xt_def_ix[def] - 1) * 2, 2);
        if (xp_w(xu_sh) != 0xFFFFu) { spr = xp_w(xu_sh); sw = 0; }
    }
    ic = sw ? xu_icon(def) : 0;
    off = ic ? 0 : xt_spr_at(spr);
    if (off) {
        seg = xt_spr_seg;
        os88_seg_get(xu_sh, seg, off, 4);
        if (!sw) sw = xu_sh[0] * 8;
        rows = xu_imap_for(xp_w(xu_sh + 2), h - fh - 6);
        if (sw <= w - 6 && rows > 0) {
            sx = x + (w - sw) / 2;
            sy = y + 3 + (h - fh - 6 - rows) / 2;
            xr_setup(xu_imap, xu_iinv, rows);
            xr_view(sx & ~7, sy);
            xr_spr(seg, off, sx & 7, 0);
            xr_setup((const int *)xt_rowmap, (const int *)xt_rowinv, (int)xt_rows);
            xr_view(xt_lr[XT_LR_ROOM][0], xt_lr[XT_LR_ROOM][1]);
            return;
        }
    }
    if (!ic) return;
    sz = (int)bx_size(ic);
    bx_spr(x + (w - (sz & 255)) / 2, y + 3 + (h - fh - 6 - (sz >> 8)) / 2, ic);
}

/* the keyboard placement cursor: a small cross over the room */
static int xu_cur_rect(int *r)
{
    if (!xu_kcur || xt_lay < 0) return 0;
    r[0] = xt_lr[XT_LR_ROOM][0] + xu_kx - 4;
    r[1] = xt_to_display_y(xu_ky) - 4;
    r[2] = r[0] + 8; r[3] = r[1] + 8;
    return 1;
}

void xu_ed_cursor_dirty(void)
{
    static int r[4];
    if (xu_cur_rect(r)) xt_invalidate(r[0], r[1], r[2], r[3]);
}

void xu_ed_cursor(int i)
{
    static int r[4];
    int cx, cy;
    (void)i;
    if (xu_scr != XU_S_EDIT || !xu_cur_rect(r)) return;
    cx = r[0] + 4; cy = r[1] + 4;
    bx_fill(r[0], cy - 1, r[2], cy + 1, XT_C_BLACK);
    bx_fill(cx - 1, r[1], cx + 1, r[3], XT_C_BLACK);
    bx_fill(r[0] + 1, cy, r[2] - 1, cy, XT_C_WHITE);
    bx_fill(cx, r[1] + 1, cx, r[3] - 1, XT_C_WHITE);
}

/* ---- builders ------------------------------------------------------------ */
static int xu_fh(int f) { return bx_fonth(f); }

/* A row of n equal slots in [x, x + w), each a whole number of bytes and the
 * first on a byte column, centred. A control drawn in a slot with its extent
 * (xu_ext) ending before the slot does shares no byte with its neighbour,
 * so the strip cutter composes it once (rt: shared bytes drew each ~3x).
 * Sets xu_rx, the first slot's x; returns the slot's width. A cell or tab
 * takes the slot less 2; a button less 5 (its 3 px shadow, then 2). */
static int xu_rx;
static int xu_row(int x, int w, int n)
{
    int s, e;
    e = x + w;
    xu_rx = (x + 7) & ~7;
    s = ((e - xu_rx) / n) & ~7;
    if (s < 8) s = 8;
    xu_rx += ((e - xu_rx - n * s) / 2) & ~7;
    return s;
}

/* The Holiday Radio: title, meter, track, previous / play-pause / next,
 * the route in effect. full = 0 is the one-line form (selectors, COMPACT). */
void xu_radio_build(int x, int y, int w, int h, int full)
{
    int i, bw, bh, yy, fs, tx;
    fs = xu_fsm;
    /* the transport icons are black ink: on a 1 bpp face (black) and in
     * COMPACT the buttons say it in text instead */
    tx = xu_lay == XT_LAY_COMPACT || xt_bpp < 4;
    if (!full) {
        bh = h;
        bw = (xu_lay == XT_LAY_COMPACT) ? 24 : 32;
        i = (x + w - 3 * bw) & ~7;      /* the buttons' first byte column */
        xu_cf = fs; xu_add(K_LABEL, A_NONE, XT_C_WHITE, x, y, i - x - 4, h, xu_au_title(xu_au_track), 0);
        x = i;
        xu_cg = G_RADIO; xu_cf = fs; xu_add(K_IBTN, A_RPREV, XT_S_PREV, x, y, bw - 5, bh, tx ? TU_PREV : TU_EMPTY, F_FOC);
        xu_cg = G_RADIO; xu_cf = fs; xu_add(K_IBTN, A_RPLAY, xu_au_play ? XT_S_PAUSE : XT_S_PLAY, x + bw, y, bw - 5, bh,
            !tx ? TU_EMPTY : xu_au_play ? TU_PAUSE : TU_PLAY, F_FOC);
        xu_cg = G_RADIO; xu_cf = fs; xu_add(K_IBTN, A_RNEXT, XT_S_NEXT, x + 2 * bw, y, bw - 5, bh, tx ? TU_NEXT : TU_EMPTY, F_FOC);
        return;
    }
    xu_add(K_PANEL, A_NONE, 0, x, y, w, h, 0, 0);
    yy = y + 5;
    i = xu_add(K_LABEL, A_NONE, XT_C_GOLD, x + 4, yy, w - 8, xu_fh(xu_fbody), TU_RADIO, F_CENTRE);
    if (i >= 0 && xu_lay == XT_LAY_FULL) {
        xu_add(K_SPR, A_NONE, XT_S_NOTE, x + 10, yy + 1, 8, 11, 0, 0);
        xu_add(K_SPR, A_NONE, XT_S_NOTE, x + w - 18, yy + 1, 8, 11, 0, 0);
    }
    yy += xu_fh(xu_fbody) + 3;
    bh = xu_lay == XT_LAY_FULL ? 18 : 10;
    xu_mi = xu_add(K_METER, A_NONE, 0, x + 8, yy, w - 16, bh, 0, 0);
    yy += bh + 3;
    xu_cf = fs; xu_add(K_LABEL, A_NONE, XT_C_WHITE, x + 4, yy, w - 8, xu_fh(fs), xu_au_title(xu_au_track), F_CENTRE);
    yy += xu_fh(fs) + 3;
    bh = xu_lay == XT_LAY_FULL ? 22 : 16;
    bw = xu_row(x + 6, w - 12, 3);
    xu_cg = G_RADIO; xu_add(K_IBTN, A_RPREV, XT_S_PREV, xu_rx, yy, bw - 5, bh, tx ? TU_PREV : TU_EMPTY, F_FOC);
    xu_cg = G_RADIO; xu_add(K_IBTN, A_RPLAY, xu_au_play ? XT_S_PAUSE : XT_S_PLAY, xu_rx + bw, yy, bw - 5, bh,
        !tx ? TU_EMPTY : xu_au_play ? TU_PAUSE : TU_PLAY, F_FOC);
    xu_cg = G_RADIO; xu_add(K_IBTN, A_RNEXT, XT_S_NEXT, xu_rx + 2 * bw, yy, bw - 5, bh, tx ? TU_NEXT : TU_EMPTY, F_FOC);
    yy += bh + 4;
    if (xu_lay == XT_LAY_FULL && yy + xu_fh(XT_F_TEXT08) <= y + h - 3) {
        xu_cf = XT_F_TEXT08; xu_add(K_LABEL, A_NONE, XT_C_LGREY, x + 4, yy, w - 8, xu_fh(XT_F_TEXT08), xu_au_route(), F_CENTRE);
    }
}

/* the palette grid and its paging row */
static int xu_pal_grid(int x, int y, int w, int rows, int cellh)
{
    int k, n, idx, i, f, pages, cw, ph;
    cw = xu_row(x, w, 3);
    x = xu_rx;
    xu_cellw = cw; xu_cellh = cellh;
    xu_cpp = rows * 3;
    xu_pal_build();
    for (k = 0; k < xu_cpp; k++) {
        idx = xu_ppage * xu_cpp + k;
        if (idx >= xu_npal) break;
        n = xu_pal[idx];
        f = F_FOC | (n == xu_tool ? F_ON : 0);
        xu_xk = xu_tool == n ? xu_tvar : 0;
        xu_cg = G_PAL; xu_cf = XT_F_TEXT08; xu_add(K_CELL, A_CELL, k, x + (k % 3) * cw, y + (k / 3) * cellh, cw - 2, cellh - 2,
            XU_CAT(XU_CAT_DEF + n), f);
    }
    y += rows * cellh;
    pages = (xu_npal + xu_cpp - 1) / xu_cpp;
    if (!xu_npal) {
        i = xu_add(K_LABEL, A_NONE, XT_C_WHITE, x, y - rows * cellh, 3 * cw - 2, cellh, TU_NOITEMS, F_CENTRE);
        return y;
    }
    if (pages <= 1) return y;
    ph = xu_fh(xu_fsm) + 4;
    /* under the first and last cells' columns, each in its own bytes */
    xu_cg = G_PAL; xu_cf = xu_fsm; xu_add(K_BTN, A_PALPREV, 0, x, y, 24, ph, TU_LT, F_FOC | (xu_ppage ? 0 : F_DIS));
    xu_num(xu_cat(xu_num(xu_cpy(xu_sq[1], TU_PAGE), xu_ppage + 1), TU_OF), pages);
    xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_WHITE, x + 32, y, 3 * cw - 64, ph, xu_sq[1], F_CENTRE);
    xu_cg = G_PAL; xu_cf = xu_fsm; xu_add(K_BTN, A_PALNEXT, 0, x + 3 * cw - 32, y, 24, ph, TU_GT, F_FOC | (xu_ppage + 1 < pages ? 0 : F_DIS));
    return y + ph + 2;
}

/* the swatch row (when the tool or the selection has variants) */
static int xu_swatches(int x, int y, int w, int label)
{
    int v, n, sw, cur, i, f;
    XTDef *d;
    xu_swdef = xu_swatch_def();
    if (!xu_swdef) return y;
    d = xt_def((XTWord)xu_swdef);
    n = d ? d->nvar : 0;
    if (n > 8) n = 8;
    if (n < 2) return y;
    cur = xu_tool ? xu_tvar : (xt_sel >= 0 ? xt_item[xt_sel].var : 0);
    if (label) {
        xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_GOLD, x, y, w, xu_fh(xu_fsm), TU_COLOURS, F_CENTRE);
        y += xu_fh(xu_fsm) + 1;
    }
    sw = (w - 4) / 8;
    if (sw > 20) sw = 20;
    x += (w - n * sw) / 2;
    for (v = 0; v < n; v++) {
        f = F_FOC | (v == cur ? F_ON : 0);
        xu_xk = xu_swdef;
        xu_cg = G_SW; xu_add(K_SWATCH, A_SWATCH, v, x + v * sw, y, sw - 3, xu_lay == XT_LAY_COMPACT ? 9 : sw - 4,
            TU_V1 + v, f);
    }
    return y + (xu_lay == XT_LAY_COMPACT ? 10 : sw - 2);
}

static int xu_heat(void) { return (xt_rm_b(XT_RM_FLAGS) & XT_RF_HEAT) != 0 && xt_room != 0; }

/* Room effects (Room tab) or the lights (Lights tab) */
/* the effects rows. form: 0 FULL (headed, one switch a row), 1 COMPACT's
 * More page (both kinds, unheaded), 2 MID (unheaded, Fire and Snow side by
 * side, so a second row of cells fits) */
static int xu_fx_rows(int x, int y, int w, int tab, int form)
{
    int rh, k, bw, f, lt, tw;
    rh = xu_fh(xu_fbody) + (form == 2 ? 5 : 8);  /* a kit button's three rings each side round its text */
    if (tab == XU_TAB_ROOM || form == 1) {
        if (!form) {
            xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_GOLD, x, y, w, xu_fh(xu_fsm), TU_EFFECTS, F_CENTRE);
            y += xu_fh(xu_fsm) + 2;
        }
        tw = w;
        k = x;
        if (form == 2) { tw = xu_row(x, w, 2); k = xu_rx; tw -= 2; }   /* side by side: a slot each */
        xu_cg = G_FX; xu_add(K_TOGGLE, A_FIRE, XT_S_FLAME, k, y, tw, rh, TU_FIRE,
            F_FOC | (xu_heat() ? ((xt_fx & XT_FX_FIRE) ? F_ON : 0) : F_DIS));
        if (form != 2) y += rh + 2;
        else k += tw + 2;
        xu_cg = G_FX; xu_add(K_TOGGLE, A_SNOW, XT_S_SNOWF, k, y, tw, rh, TU_SNOW, F_FOC | ((xt_fx & XT_FX_SNOW) ? F_ON : 0));
        y += rh + 2;
    }
    if (tab == XU_TAB_LIGHTS || form == 1) {
        if (!form) {
            xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_GOLD, x, y, w, xu_fh(xu_fsm), TU_LIGHTS, F_CENTRE);
            y += xu_fh(xu_fsm) + 2;
        }
        lt = XT_FX_LIGHTS(xt_fx);
        bw = xu_row(x, w, 3);
        for (k = 0; k < 3; k++) {
            f = F_FOC | (lt == k ? F_ON : 0);
            xu_cg = G_FX; xu_cf = xu_fsm; xu_add(K_BTN, A_LIGHTS, k, xu_rx + k * bw, y, bw - 5, form == 1 ? rh - 2 : rh - 2 - GK_DROPW, TU_LOFF + k, f);
        }
        y += rh;
    }
    return y;
}

/* the actions: Undo, Clear Room, Save Scene, Celebrate! */
static void xu_actions(int x, int y, int w, int h, int compact)
{
    int i, bw, g, fu, fc, fs;
    xu_cg = G_ACT;
    fu = F_FOC | (xt_undo_count() ? 0 : F_DIS);
    fc = F_FOC | ((xt_nitems || xt_fx) ? 0 : F_DIS);
    fs = F_FOC | (xt_readonly ? F_DIS : 0);
    if (compact) {                      /* two rows of three, TEXT08 */
        bw = xu_row(x, w, 3);
        x = xu_rx;
        xu_add(K_BTN, A_UNDO, 0, x, y, bw - 5, h, TU_UNDO, fu);
        xu_cg = G_ACT; xu_add(K_BTN, A_REDO, 0, x + bw, y, bw - 5, h, TU_REDO, F_FOC | (xt_redo_count() ? 0 : F_DIS));
        xu_add(K_BTN, A_CLEAR, 0, x + 2 * bw, y, bw - 5, h, TU_CLEAR, fc);
        y += h + 2;
        xu_add(K_BTN, A_SAVE, 0, x, y, bw - 5, h, TU_SAVE, fs);
        xu_add(K_BTN, A_LOAD, 0, x + bw, y, bw - 5, h, TU_LOADB, F_FOC);
        xu_add(K_BTN, A_CELEB, 0, x + 2 * bw, y, bw - 5, h, TU_CELEB, F_FOC | F_PRIM);
        return;
    }
    bw = xu_row(x + 8, w - 8, 4);
    y += (h - (h * 6 / 10)) / 2;
    h = h * 6 / 10;
    g = xu_rx;
    xu_add(K_IBTN, A_UNDO, XT_S_UNDO, g, y, bw - 5, h, TU_UNDO, fu);
    xu_add(K_IBTN, A_CLEAR, XT_S_BRUSH, g + bw, y, bw - 5, h, TU_CLEARROOM, fc);
    xu_add(K_IBTN, A_SAVE, XT_S_DISK, g + 2 * bw, y, bw - 5, h, TU_SAVESCENE, fs);
    xu_cg = G_ACT; xu_add(K_IBTN, A_CELEB, XT_S_TREEIC, g + 3 * bw, y, bw - 5, h, TU_CELEBRATE, F_FOC | F_PRIM);
}

/* the status line: items placed, the message, the scene's state */
static void xu_status(int x, int y, int w, int h)
{
    int i, cw;
    char *p;
    p = xu_cpy(xu_sq[0], TU_ITEMS);
    xu_num(p, xt_nitems);
#ifdef XU_WDEBUG
    xu_cpy(xu_sq[0], xu_wdb);
#endif
    w -= 16;                            /* the window's grow box sits in the corner */
    cw = (w / 5) & ~7;                  /* the message takes the middle three fifths; */
    i = (x + w - cw) & ~7;              /* each bar in bytes of its own */
    /* the counter, and the message from the tab on: one widget, so a
     * placement (both change) draws one ground and one strip */
    xu_xk = xu_strkey(xu_msg);
    xu_cf = xu_fsm; xu_add(K_TEXTBAR, A_NONE, cw >> 3, x, y, i - x, h, xu_sq[0], 0);
    if (xt_readonly) p = (char *)TU_READONLY;
    else if (xt_scene_dirty()) p = (char *)TU_UNSAVED;
    else if (xt_cur_slot < XT_SLOTS && xt_name[0]) p = xt_name;
    else p = (char *)TU_SAVED;
    xu_cf = xu_fsm; xu_add(K_TEXTBAR, A_NONE, XT_C_BLACK, i, y, x + w - i, h, p, F_RIGHT);
}

/* COMPACT (CGA windowed): the toolbox is pages - Tree / Room / Light items,
 * and More: the effects, the actions and the radio - and the message line
 * at its foot; every action stays one click (or the menus) away. */
static char xu_ml[2][64];              /* COMPACT's message, as one or two lines */
static void xu_tool_compact(int x, int y, int w, int h)
{
    int i, k, th, tw, yy, rh, fh;
    th = xu_fh(XT_F_TEXT08) + 4;
    tw = xu_row(x, w, 4);               /* the whole width: 4 x 48 px holds "Lights" */
    for (k = 0; k < 4; k++) {
        xu_cg = G_TABS; xu_add(K_TAB, A_TAB, k, xu_rx + k * tw, y + 2, tw - 2, th, TU_TAB_TREE + k,
            F_FOC | (xu_tab == k ? F_ON : 0));
    }
    yy = y + th + 3;
    fh = xu_fh(XT_F_TEXT08) + 2;
    if (xu_tab != XU_TAB_MORE) {
        rh = (h - th - 3 - fh - 12 - 13 - 2) / 2;
        if (rh > 44) rh = 44;
        yy = xu_pal_grid(x, yy, w, 2, rh);
        yy = xu_swatches(x, yy, w, 0);
    } else {
        rh = fh + 5;                    /* the actions: room for the kit's rings round TEXT08 */
        yy = xu_fx_rows(x + 2, yy, w - 4, XU_TAB_MORE, 1);
        xu_actions(x + 2, yy + 1, w - 4, rh, 1);
        yy += 2 * rh + 5;
        xu_radio_build(x + 2, yy, w - 4, rh, 0);
        yy += rh + 2;
    }
    /* the message, clear of the grow box: wider than the toolbox, it breaks
     * at the last space that fits onto a second line above (qa2-07) */
    xu_cpy(xu_ml[0], xu_msg ? xu_msg : TU_EMPTY);
#ifdef XU_WDEBUG
    xu_cpy(xu_ml[0], xu_wdb);
#endif
    xu_ml[1][0] = 0;
    w -= 20;
    if (yy + 2 * fh <= y + h && bx_twidth(xu_ml[0], XT_F_TEXT08) > w) {
        rh = -1;
        for (k = 0; xu_ml[0][k]; k++)
            if (xu_ml[0][k] == ' ') {
                xu_ml[0][k] = 0;
                i = bx_twidth(xu_ml[0], XT_F_TEXT08);
                xu_ml[0][k] = ' ';
                if (i > w) break;
                rh = k;
            }
        if (rh > 0) { xu_ml[0][rh] = 0; xu_cpy(xu_ml[1], xu_ml[0] + rh + 1); }
    }
    k = xu_ml[1][0] != 0;
    if (yy + 2 * fh <= y + h) {         /* the upper line, empty while one does */
        xu_cf = XT_F_TEXT08; xu_add(K_LABEL, A_NONE, XT_C_WHITE, x + 2, y + h - 2 * fh, w, fh, k ? xu_ml[0] : TU_EMPTY, 0);
    }
    xu_cf = XT_F_TEXT08; xu_add(K_LABEL, A_NONE, XT_C_WHITE, x + 2, y + h - fh, w, fh, xu_ml[k], 0);
}

static void xu_tool_full(int x, int y, int w, int h)
{
    int i, yy, fixed, rows, cellh, radio, th, full, tabh, k, tw;
    full = xu_lay == XT_LAY_FULL;
    xu_add(K_PANEL, A_NONE, 0, x + 2, y + 2, w - 4, h - 4, 0, 0);
    yy = y + 6;
    xu_cf = xu_fbig; xu_add(K_LABEL, A_NONE, XT_C_GOLD, x + 6, yy, w - 12, xu_fh(xu_fbig), TU_DECORATE, F_CENTRE);
    if (full) {
        xu_add(K_SPR, A_NONE, XT_S_HOLLY, x + 10, yy + 1, 16, 12, 0, 0);
        xu_add(K_SPR, A_NONE, XT_S_HOLLY, x + w - 26, yy + 1, 16, 12, 0, 0);
    }
    yy += xu_fh(xu_fbig) + 4;
    tabh = xu_fh(xu_fbody) + 6;
    tw = xu_row(x + 6, w - 12, 3);
    for (k = 0; k < 3; k++) {
        xu_cg = G_TABS; xu_add(K_TAB, A_TAB, k, xu_rx + k * tw, yy, tw - 2, tabh, TU_TAB_TREE + k,
            F_FOC | (xu_tab == k ? F_ON : 0));
    }
    yy += tabh + 3;
    radio = full ? 104 : 60;
    /* what lies under the grid: paging, swatches, the tab's own rows */
    k = full ? xu_fh(xu_fsm) + 2 : 0;          /* a section's header, FULL only */
    fixed = xu_fh(xu_fsm) + 6 + k + 20;
    if (xu_tab == XU_TAB_ROOM) fixed += k + (full ? 2 : 1) * (xu_fh(xu_fbody) + 10);
    if (xu_tab == XU_TAB_LIGHTS) fixed += k + xu_fh(xu_fbody) + 8;
    th = y + h - 4 - radio - 4 - yy - fixed;
    /* a cell holds a 48 x 40 picture (XMASTREE-SPEC 4.3 icons) over its
     * name: as many rows of those as fit, at most three */
    k = (int)xt_rowinv[40] + xu_fh(XT_F_TEXT08) + 8;
    rows = th / k;
    if (rows > 3) rows = 3;
    if (rows < 1) rows = 1;
    cellh = th / rows;
    if (cellh > k + 6) cellh = k + 6;
    yy = xu_pal_grid(x + 5, yy, w - 10, rows, cellh);
    yy = xu_swatches(x + 6, yy + 1, w - 12, full);
    yy = xu_fx_rows(x + 8, yy + 2, w - 16, xu_tab, full ? 0 : 2);
    xu_radio_build(x + 6, y + h - 6 - radio, w - 12, radio, 1);
}

/* Celebrate (US-11): the same room, the toolbox and bars give way to a
 * card; nothing in the scene changes. Esc or the button returns. */
static void xu_celeb_build(void)
{
    int x, y, w, h, i, fh, yy;
    char *p;
    x = xt_lr[XT_LR_TOOL][0]; y = xt_lr[XT_LR_TOOL][1];
    w = xt_lr[XT_LR_TOOL][2]; h = xt_lr[XT_LR_TOOL][3];
    xu_add(K_PANEL, A_NONE, 0, x + 2, y + 2, w - 4, h - 4, 0, 0);
    fh = xu_fh(xu_fbig);
    xu_add(K_SPR, A_NONE, XT_S_STAR, x + w / 2 - 8, y + 10, 16, 16, 0, 0);
    xu_cf = xu_fbig; xu_add(K_LABEL, A_NONE, XT_C_GOLD, x + 6, y + 30, w - 12, fh, TU_MERRY, F_CENTRE);
    yy = y + 34 + fh;
    xu_add(K_LABEL, A_NONE, XT_C_WHITE, x + 6, yy, w - 12, xu_fh(xu_fbody), XU_CAT(XU_CAT_CITY + xt_room), F_CENTRE);
    yy += xu_fh(xu_fbody) + 2;
    xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_WHITE, x + 6, yy, w - 12, xu_fh(xu_fsm), XU_CAT(XU_CAT_LABEL + xt_room), F_CENTRE);
    yy += xu_fh(xu_fsm) + 2;
    p = xu_cat(xu_cpy(xu_sq[1], XU_CAT(XU_CAT_TREE + xt_tree)), TU_DASH);
    xu_cat(xu_num(p, xt_nitems), xt_nitems == 1 ? TU_DECO1 : TU_DECOS);
    xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_WHITE, x + 6, yy, w - 12, xu_fh(xu_fsm), xu_sq[1], F_CENTRE);
    yy += xu_fh(xu_fsm) + 2;
    if (xt_cur_slot < XT_SLOTS && xt_name[0]) {
        xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_GOLD, x + 6, yy, w - 12, xu_fh(xu_fsm), xt_name, F_CENTRE);
        yy += xu_fh(xu_fsm) + 2;
    }
    i = y + h - 12 - 2 * (xu_fh(xu_fbody) + 8);     /* the button's top */
    if (i - yy >= 30)
        xu_add(K_SPR, A_NONE, XT_S_TREEIC, x + w / 2 - 8, yy + (i - yy - 18) / 2, 16, 18, 0, 0);
    xu_cg = G_BTNS; xu_add(K_BTN, A_BACK, 0, x + 12, y + h - 12 - 2 * (xu_fh(xu_fbody) + 8), w - 24, xu_fh(xu_fbody) + 8,
        TU_KEEPDECO, F_FOC | F_PRIM);
    xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_LGREY, x + 6, y + h - 10 - xu_fh(xu_fsm), w - 12, xu_fh(xu_fsm), TU_ESCBACK, F_CENTRE);
    if (xt_lr[XT_LR_ACT][2] > 0) {                  /* the greeting under the room */
        x = xt_lr[XT_LR_ACT][0]; y = xt_lr[XT_LR_ACT][1];
        w = xt_lr[XT_LR_ACT][2]; h = xt_lr[XT_LR_ACT][3];
        xu_add(K_FILL, A_NONE, XT_C_NAVY, x, y, w, h, 0, 0);
        i = h > 40 ? xu_fbig : xu_fsm;
        xu_cf = i; xu_add(K_LABEL, A_NONE, XT_C_GOLD, x + 30, y + (h - xu_fh(i)) / 2, w - 60, xu_fh(i), TU_GREET, F_CENTRE);
        if (h > 20) {
            xu_add(K_SPR, A_NONE, XT_S_HOLLY, x + 10, y + (h - 12) / 2, 16, 12, 0, 0);
            xu_add(K_SPR, A_NONE, XT_S_HOLLY, x + w - 26, y + (h - 12) / 2, 16, 12, 0, 0);
        }
    }
    if (xt_lr[XT_LR_STAT][2] > 0) {
        xu_cf = xu_fsm; xu_add(K_TEXTBAR, A_NONE, XT_C_BLACK, xt_lr[XT_LR_STAT][0], xt_lr[XT_LR_STAT][1],
            xt_lr[XT_LR_STAT][2], xt_lr[XT_LR_STAT][3], TU_CELEBHINT, 0);
    }
}

void xu_ed_build(void)
{
    int x, y, w, h, rx, ry, rw, rh, j;
    rx = xt_lr[XT_LR_ROOM][0]; ry = xt_lr[XT_LR_ROOM][1];
    rw = xt_lr[XT_LR_ROOM][2]; rh = (int)xt_rows;
    xu_mi = -1;
    if (xu_lay != XT_LAY_COMPACT && xu_tab == XU_TAB_MORE) xu_tab = XU_TAB_TREE;
    if (xu_scr == XU_S_CELEB) {
        xu_ri = -1;
        xu_celeb_build();
    } else {
        /* the room's focus ring shows for keyboard focus only (F_ON): a
         * click that focuses the room repaints nothing of it; the keyboard
         * cursor invalidates its own little rect (xu_ed_cursor_dirty) */
        xu_cg = G_ROOM;
        xu_ri = xu_add(K_ROOM, A_ROOM, 0, rx, ry, rw, rh, 0,
            F_FOC | (xu_fa == A_ROOM && xu_bykey && !xu_dlg ? F_ON : 0));
        x = xt_lr[XT_LR_TOOL][0]; y = xt_lr[XT_LR_TOOL][1];
        w = xt_lr[XT_LR_TOOL][2]; h = xt_lr[XT_LR_TOOL][3];
        if (w > 40) {
            if (xu_lay == XT_LAY_COMPACT) {
                xu_add(K_FILL, A_NONE, XT_C_NAVY, x, y, w, h, 0, 0);
                xu_tool_compact(x, y, w, h);
            } else xu_tool_full(x, y, w, h);
        }
        x = xt_lr[XT_LR_ACT][0]; y = xt_lr[XT_LR_ACT][1];
        w = xt_lr[XT_LR_ACT][2]; h = xt_lr[XT_LR_ACT][3];
        if (w > 0 && h > 8) {
            xu_add(K_FILL, A_NONE, XT_C_NAVY, x, y, w, h, 0, 0);
            xu_add(K_FILL, A_NONE, XT_C_GOLD, x, y + 1, w, 1, 0, 0);
            xu_actions(x, y, w, h, 0);
        }
        x = xt_lr[XT_LR_STAT][0]; y = xt_lr[XT_LR_STAT][1];
        w = xt_lr[XT_LR_STAT][2]; h = xt_lr[XT_LR_STAT][3];
        if (w > 0 && h > 0) xu_status(x, y, w, h);
    }
    /* is the room's rect met by anything but the room widget? */
    xu_rclear = 1;
    for (j = 0; j < xu_nw; j++) {
        if (j == xu_ri) continue;
        if (xu_wx[j] < rx + rw && xu_wx[j] + xu_ww[j] > rx
            && xu_wy[j] < ry + rh && xu_wy[j] + xu_wh[j] > ry) { xu_rclear = 0; break; }
    }
}

/* ---- actions --------------------------------------------------------------- */
static void xu_msg_def(int def, const char *tail)
{
    char *p;
    p = xu_cpy(xu_sb, XU_CAT(XU_CAT_NAME + def));
    xu_cat(p, tail);
    xu_say(xu_sb);
}

/* a command's answer: a sound, a message, the disk dialog when art is missing */
void xu_ed_after(int r, const char *done)
{
    if (r == XT_R_OK) {
        if (done) xu_say(done);
        return;
    }
    if (r == XT_R_NOOP) return;
    if (r == XT_R_NOMEDIA) { xu_disk(xp_err); return; }
    xu_au_sfx(XU_SFX_INVALID);
    xu_say(xu_reason(r));
}

/* the hint for a picked decoration, by the surface it wants */
static const char *xu_hint(int def)
{
    XTDef *d;
    int s;
    d = xt_def((XTWord)def);
    if (!d) return TU_EMPTY;
    s = d->surf;
    if (s & XT_SM(XT_S_TOPPER)) return TU_H_TOPPER;
    if (s & (XT_SM(XT_S_DRAPE) | XT_SM(XT_S_STRING))) return TU_H_DRAPE;
    if (s & XT_SM(XT_S_TREE)) return TU_H_TREE;
    if (d->flags & XT_DF_SNAPBASE) return TU_H_SKIRT;
    if (s & XT_SM(XT_S_SHELF)) return TU_H_SHELF;
    if (s & XT_SM(XT_S_WALL)) return TU_H_WALL;
    return TU_H_FLOOR;
}

void xu_ed_drop(void)
{
    if (!xu_tool) return;
    xu_tool = 0;
    xt_preview_off();
    xu_say(TU_EMPTY);
}

/* the keyboard cursor's preview of the picked tool */
void xu_ed_kpreview(void)
{
    int ok;
    if (!xu_tool || !xu_kcur) return;
    ok = xt_place_test((XTWord)xu_tool, xu_kx, xu_ky);
    xt_preview(xu_tool, xu_tvar, xt_pt_rx, xt_pt_ry, ok);
}

static void xu_kcur_at(int x, int y)
{
    xu_ed_cursor_dirty();
    if (x < 0) x = 0;
    if (x > XT_ROOM_W - 1) x = XT_ROOM_W - 1;
    if (y < 0) y = 0;
    if (y > XT_ROOM_H - 1) y = XT_ROOM_H - 1;
    xu_kx = x; xu_ky = y; xu_kcur = 1;
    xu_ed_cursor_dirty();
}

void xu_ed_pick(int def)
{
    XTDef *d;
    int s;
    xu_tool = def;
    xu_tvar = 0;
    xt_select(-1);
    xu_au_sfx(XU_SFX_PICK);
    xu_msg_def(def, xu_hint(def));
    d = xt_def((XTWord)def);
    s = d ? d->surf : 0;
    if (xu_bykey) {                     /* keyboard: straight to the room */
        os88_mouse(&xu_mouse);          /* a pointer that has not moved since keeps the cursor */
        xu_mx = xu_mouse.x; xu_my = xu_mouse.y;
        if (s & (XT_SM(XT_S_TREE) | XT_SM(XT_S_TOPPER) | XT_SM(XT_S_DRAPE) | XT_SM(XT_S_STRING)))
            xu_kcur_at(xt_tree_x() + (int)xt_tm_w(XT_TM_W) / 2, xt_tree_y() + (int)xt_tm_w(XT_TM_H) / 2);
        else if (!xu_kcur) xu_kcur_at(XT_ROOM_W / 2, XT_ROOM_H * 3 / 4);
        xu_fa = A_ROOM; xu_fn = 0;
        xu_ed_kpreview();
    }
}

/* the pivot of slot s in room coordinates */
static void xu_pivot(int s)
{
    xu_dpx = xt_item[s].x; xu_dpy = xt_item[s].y;
    if ((xt_item[s].attach & 15) >= XT_S_TREE) { xu_dpx += xt_tree_x(); xu_dpy += xt_tree_y(); }
}

static void xu_select(int s)
{
    xt_select(s);
    if (s >= 0) {
        xu_msg_def(xt_item[s].def, TU_SELECTED);
        xu_au_sfx(XU_SFX_CLICK);
    }
}

/* Enter or a click on the room: place the tool, or select what is there */
static void xu_room_at(int lx, int ly)
{
    int r;
    if (xu_tool) {
        r = xt_cmd_place((XTWord)xu_tool, lx, ly, (XTByte)xu_tvar);
        if (r == XT_R_OK) {
            xu_au_sfx(XU_SFX_PLACE);
            xu_msg_def(xu_tool, TU_PLACED);
            xt_preview_off();
            if (xu_kcur) xu_ed_kpreview();
        } else xu_ed_after(r, 0);
        return;
    }
    xu_select(xt_hit(lx, ly));
}

void xu_ed_room_click(int x, int y)
{
    static int lx, ly;
    if (!xt_to_logical(x, y, &lx, &ly)) return;
    if (xu_kcur) { xu_ed_cursor_dirty(); xu_kcur = 0; }
    xu_fa = A_ROOM; xu_fn = 0;
    xu_room_at(lx, ly);
    if (!xu_tool && xt_sel >= 0) {
        xu_drag = xt_sel; xu_dgx = lx; xu_dgy = ly; xu_dmoved = 0;
        xu_pivot(xt_sel);
        xu_dnx = xu_dpx; xu_dny = xu_dpy;
    }
}

/* the end of a drag: ONE move command, however far it went */
static void xu_drag_end(int x, int y)
{
    static int lx, ly;
    int s, r;
    s = xu_drag;
    xu_drag = -1;
    if (s < 0) return;
    xt_preview_off();
    if (!xu_dmoved) return;
    if (xt_to_logical(x, y, &lx, &ly)) { xu_dnx = xu_dpx + lx - xu_dgx; xu_dny = xu_dpy + ly - xu_dgy; }
    r = xt_cmd_move((XTWord)s, xu_dnx, xu_dny);
    xt_select(s);
    if (r == XT_R_OK) { xu_au_sfx(XU_SFX_PLACE); xu_msg_def(xt_item[s].def, TU_MOVED); }
    else xu_ed_after(r, 0);
}

void xu_mouseup(int x, int y)
{
    xu_pa = A_NONE;
    if (xu_scr == XU_S_EDIT && !xu_dlg) xu_drag_end(x, y);
}

/* nudge the selection by (dx, dy): one move command */
static void xu_nudge(int dx, int dy);

/* the room's arrows, already stepped - and summed over every repeat that
 * was queued (xt_ui_key coalesces them, qa1-11): ONE nudge, or one cursor
 * move and ONE preview draw */
static void xu_ed_move(int dx, int dy)
{
    if (xt_sel >= 0 && !xu_tool) { xu_nudge(dx, dy); return; }
    if (!xu_kcur) xu_kcur_at(XT_ROOM_W / 2, XT_ROOM_H * 3 / 4);
    else xu_kcur_at(xu_kx + dx, xu_ky + dy);
    /* held (ruling 4): one preview costs more than a repeat on the XT, so
     * the cross moves alone and the sprite comes back when the key stops */
    if (xu_aheld) xt_preview_off();
    else xu_ed_kpreview();
}

static void xu_nudge(int dx, int dy)
{
    int s, r;
    s = xt_sel;
    xu_pivot(s);
    r = xt_cmd_move((XTWord)s, xu_dpx + dx, xu_dpy + dy);
    xt_select(s);
    if (r != XT_R_OK) xu_ed_after(r, 0);
    xu_pivot(s);
    xu_kcur_at(xu_dpx, xu_dpy);
}

static int xu_fx_set(int fx)
{
    int r;
    r = xt_cmd_effects((XTByte)fx);
    xt_fx_reset();
    return r;
}

void xu_ed_act(int a, int n)
{
    int r, def, fx;
    switch (a) {
    case A_TAB:
        if (xu_tab == n) return;
        xu_tab = n; xu_ppage = 0;
        xu_au_sfx(XU_SFX_PAGE);
        return;
    case A_CELL:
        def = xu_pal[xu_ppage * xu_cpp + n];
        if (def == xu_tool && !xu_bykey) { xu_ed_drop(); return; }
        xu_ed_pick(def);
        return;
    case A_PALPREV: if (xu_ppage) { xu_ppage--; xu_au_sfx(XU_SFX_PAGE); } return;
    case A_PALNEXT:
        if ((xu_ppage + 1) * xu_cpp < xu_npal) { xu_ppage++; xu_au_sfx(XU_SFX_PAGE); }
        return;
    case A_SWATCH:
        /* a light string's variant is its style (DECISIONS: decoration details) */
        if (xu_tool) { xu_tvar = n; xu_ed_kpreview(); if (xu_swdef == 15) xu_say(XU_CAT(XU_CAT_LSTYLE + n)); return; }
        if (xt_sel >= 0) xu_ed_after(xt_cmd_recolour((XTWord)xt_sel, (XTByte)n),
            xu_swdef == 15 ? XU_CAT(XU_CAT_LSTYLE + n) : TU_RECOLOURED);
        return;
    case A_FIRE:
        if (!xu_heat()) { xu_say(TU_NOFIRE); return; }
        fx = xt_fx ^ XT_FX_FIRE;
        xu_ed_after(xu_fx_set(fx), (fx & XT_FX_FIRE) ? TU_FIREON : TU_FIREOFF);
        return;
    case A_SNOW:
        fx = xt_fx ^ XT_FX_SNOW;
        xu_ed_after(xu_fx_set(fx), (fx & XT_FX_SNOW) ? TU_SNOWON : TU_SNOWOFF);
        return;
    case A_LIGHTS:
        fx = (xt_fx & ~XT_FX_LIGHTS_MASK) | (n << XT_FX_LIGHTS_SHIFT);
        xu_ed_after(xu_fx_set(fx), TU_LOFFM + n);
        return;
    case A_UNDO:
    case A_REDO:
        xt_select(-1);
        r = a == A_UNDO ? xt_undo() : xt_redo();
        if (r == XT_R_NOMEDIA) xu_pend = a == A_UNDO ? P_UNDO : P_REDO;
        xt_fx_reset();
        xu_ed_after(r, a == A_UNDO ? TU_UNDONE : TU_REDONE);
        return;
    case A_DELETE:
        if (xt_sel < 0) { xu_say(TU_SELFIRST); return; }
        r = xt_sel;
        def = xt_item[r].def;
        xt_select(-1);
        r = xt_cmd_remove((XTWord)r);
        if (r == XT_R_OK) { xu_au_sfx(XU_SFX_REMOVE); xu_msg_def(def, TU_REMOVED); }
        else xu_ed_after(r, 0);
        return;
    case A_CLEAR: xu_ask(Q_CLEAR, TU_Q_CLEAR1, TU_Q_CLEAR2); return;
    case A_SAVE:
        if (xt_readonly) { xu_say(TU_READONLY_SAVE); return; }
        xu_then = T_NONE;
        xu_open(XU_D_SAVE);
        return;
    case A_LOAD: xu_scr_act(A_LOAD, 0); return;
    case A_CELEB:
        xu_ed_drop(); xt_select(-1);
        if (xu_kcur) { xu_ed_cursor_dirty(); xu_kcur = 0; }
        xu_au_sfx(XU_SFX_CELEB);
        xu_go(XU_S_CELEB);
        return;
    case A_BACK: xu_go(XU_S_EDIT); return;
    case A_ROOM:
        if (!xu_kcur) xu_kcur_at(XT_ROOM_W / 2, XT_ROOM_H * 3 / 4);
        else xu_room_at(xu_kx, xu_ky);
        return;
    }
    xu_scr_act(a, n);                   /* the radio and the rest are shared */
}

/* the editor's own keys (after the dialog's and the global ones) */
int xu_ed_key(int ascii, int scan)
{
    int shift, step, i, s, dx, dy;
    XTDef *d;
    if (xu_scr == XU_S_CELEB) {
        if (ascii == 27 || ascii == 13) { xu_go(XU_S_EDIT); return 1; }
        return 0;
    }
    shift = xu_shf;                     /* remembered from before the key (qa2-16) */
    step = shift ? 8 : 1;
    i = xu_find(xu_fa, xu_fn);
    switch (ascii) {
    case 27:
        if (xu_tool) { xu_ed_drop(); return 1; }
        if (xt_sel >= 0) { xt_select(-1); xu_say(TU_EMPTY); return 1; }
        if (xu_kcur) { xu_ed_cursor_dirty(); xu_kcur = 0; return 1; }
        return 0;
    case 26: xu_ed_act(A_UNDO, 0); return 1;
    case 25: xu_ed_act(A_REDO, 0); return 1;
    case '[': case ']':
        if (xt_sel >= 0) xu_ed_after(xt_cmd_order((XTWord)xt_sel, ascii == '[' ? XT_ORD_BACK : XT_ORD_FRONT),
            ascii == '[' ? TU_TOBACK : TU_TOFRONT);
        return 1;
    case 'c': case 'C':
        if (xu_tool) {
            s = xu_swatch_def();
            if (s) { d = xt_def((XTWord)s); xu_tvar = d ? (xu_tvar + 1) % d->nvar : 0; xu_ed_kpreview(); }
        } else if (xt_sel >= 0) xu_ed_after(xt_cmd_cycle((XTWord)xt_sel), TU_RECOLOURED);
        return 1;
    }
    if (!ascii && scan == 0x53) { xu_ed_act(A_DELETE, 0); return 1; }
    dx = 0; dy = 0;
    if (!ascii) {
        if (scan == 0x48) dy = -1;
        else if (scan == 0x50) dy = 1;
        else if (scan == 0x4B) dx = -1;
        else if (scan == 0x4D) dx = 1;
        else if (scan == 0x49 || scan == 0x51) {
            if (i >= 0 && xu_wa[i] == A_ROOM && !xu_tool) {     /* walk the selection */
                s = xt_sel;
                for (dx = 0; dx < XT_ITEMS_MAX; dx++) {
                    s += scan == 0x51 ? 1 : -1;
                    if (s >= XT_ITEMS_MAX) s = 0;
                    if (s < 0) s = XT_ITEMS_MAX - 1;
                    if (xt_item[s].def) break;
                }
                if (dx < XT_ITEMS_MAX) { xu_select(s); xu_pivot(s); xu_kcur_at(xu_dpx, xu_dpy); }
                else xu_say(TU_NOTHINGHERE);
                return 1;
            }
            xu_ed_act(scan == 0x49 ? A_PALPREV : A_PALNEXT, 0);
            return 1;
        }
    }
    if (dx || dy) {
        if (i >= 0 && xu_wa[i] == A_ROOM) { xu_ed_move(dx * step, dy * step); return 1; }
        xu_focus_move(dx, dy);
        return 1;
    }
    return 0;
}
