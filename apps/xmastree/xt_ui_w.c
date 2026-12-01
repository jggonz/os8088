/* xt_ui_w.c - the widget table: build, keys and invalidation, drawing,
 * hit tests and focus (XMASTREE-SPEC 8; UI lane). See xt_ui.h.
 *
 * A builder calls xu_add() for every widget in drawing order. xu_add()
 * compares the new widget's KEY with the one that stood at that index in
 * the previous build and invalidates the old and the new rect only when it
 * differs, so an event that changes one button's state queues that button
 * and nothing else (CLAUDE.md, Performance rule 1). The strip seam then
 * draws, for each strip the queue hands it, the widgets that meet it. */

int xu_wx[XU_WMAX], xu_wy[XU_WMAX], xu_ww[XU_WMAX], xu_wh[XU_WMAX];
unsigned char xu_wk[XU_WMAX], xu_wa[XU_WMAX], xu_wn[XU_WMAX], xu_wf[XU_WMAX];
unsigned char xu_wfo[XU_WMAX], xu_wg[XU_WMAX];
const char *xu_wl[XU_WMAX];
static int xu_wkey[XU_WMAX];
int xu_nw, xu_dlg0, xu_fa, xu_fn;
int xu_pa, xu_pn;               /* the control drawn pressed until mouse up */
int xu_xk;                      /* content the next xu_add's key must cover */
int xu_cg;                      /* the focus group of the widgets added now */
int xu_cf = -1;                 /* the next widget's font, -1 the body font */
int xu_hd;                      /* the greyed widget the last xu_hit found */
static int xu_onw;              /* the previous build's count */
static int xu_quiet;            /* a full repaint is coming: no rects */
static int xu_lk[6];            /* the layout the table was built for */
int xu_fbig, xu_fbody, xu_fsm, xu_lay;
static int xu_dr[4];            /* the open dialog's panel, x y w h */

/* The role tables (gk.h GK_R_* order). Buttons: light grey faces, black
 * text, a gold face for the primary; panels: the same but a GOLD outline
 * (the concept's navy panels with gold rules). The mono twins keep text
 * black on white controls and white on the black panels. */
static const unsigned char xu_rb[GK_ROLES] = {
    0, 7, 15, 8, 15, 0, 1, 9, 14, 1, 15, 14, 0, 8, 0, 15};
static const unsigned char xu_rp[GK_ROLES] = {
    14, 7, 15, 8, 15, 0, 1, 9, 14, 1, 15, 14, 0, 8, 0, 15};
/* 1 bpp (SPEC.md 39.4: grey is a dither there, so no state may rest on
 * one): on the black ground a control is a white outline round a black
 * face with white text, and the chosen one - a default button, the tab
 * shown, an ON switch - is inverted, a white face with black text; a
 * disabled label is white under gk's 1 bpp screen door */
static const unsigned char xu_rbm[GK_ROLES] = {
    15, 0, 15, 0, 0, 15, 0, 15, 15, 0, 15, 15, 0, 15, 0, 15};
static const unsigned char xu_rpm[GK_ROLES] = {
    15, 0, 15, 0, 0, 15, 0, 15, 15, 0, 15, 15, 0, 15, 0, 15};

static int xu_mono(void) { return xt_bpp < 4; }

/* ---- strings: handles resolved, numbers, all into 64-byte buffers -------- */
char xu_sb[64], xu_sq[2][64];
static char *xu_lim;

char *xu_cpy(char *d, const char *s)
{
    xu_lim = d + 63;
    *d = 0;
    return xu_cat(d, s);
}

char *xu_cat(char *d, const char *s)
{
    s = bx_str(s);
    while (*s && d < xu_lim) *d++ = *s++;
    *d = 0;
    return d;
}

char *xu_num(char *d, int n)
{
    static char t[6];
    int k;
    k = 0;
    if (n < 0) n = 0;
    do { t[k++] = (char)('0' + n % 10); n = n / 10; } while (n && k < 5);
    while (k && d < xu_lim) *d++ = t[--k];
    *d = 0;
    return d;
}

/* ---- the table ----------------------------------------------------------- */
static void xu_inv(int i)
{
    if (xu_quiet || xu_ww[i] <= 0) return;
    xt_invalidate(xu_wx[i] - XU_GROW, xu_wy[i] - XU_GROW,
        xu_wx[i] + xu_ww[i] - 1 + XU_GROW, xu_wy[i] + xu_wh[i] - 1 + XU_GROW);
}

static int xu_strkey(const char *s)
{
    int k;
    k = 0;
    if ((unsigned)s >= 0x1000 && (unsigned)s < 0x2000) return (int)s;
    while (s && *s) k = k * 31 + *s++;
    return k;
}

int xu_add(int kind, int act, int n, int x, int y, int w, int h, const char *label, int flags)
{
    int i, key, k;
    i = xu_nw;
    if (i >= XU_WMAX) return -1;
    if ((flags & F_FOC) && !(flags & F_DIS) && act == xu_fa && n == xu_fn) flags |= F_FOCUS;
    if (act && act == xu_pa && n == xu_pn && !(flags & F_DIS)) flags |= F_PRESS;
    key = x + y * 3 + w * 5 + h * 7 + kind * 11 + flags * 13 + act * 17 + n * 19
        + xu_strkey(label) * 23 + xu_xk;
    xu_xk = 0;
    k = xu_cf;
    xu_cf = -1;
    if (i < xu_onw && xu_wkey[i] == key) { xu_nw++; return i; }
    if (i < xu_onw) xu_inv(i);
    xu_wx[i] = x; xu_wy[i] = y; xu_ww[i] = w; xu_wh[i] = h;
    xu_wk[i] = (unsigned char)kind; xu_wa[i] = (unsigned char)act;
    xu_wn[i] = (unsigned char)n; xu_wf[i] = (unsigned char)flags;
    xu_wfo[i] = (unsigned char)(k >= 0 ? k : xu_fbody); xu_wg[i] = (unsigned char)xu_cg;
    xu_wl[i] = label;
    xu_wkey[i] = key;
    xu_inv(i);
    xu_nw++;
    return i;
}

/* the layout's fonts */
static void xu_fonts(void)
{
    xu_lay = xt_lay;
    if (xt_lay == XT_LAY_FULL) { xu_fbig = XT_F_BIG16; xu_fbody = XT_F_TEXT13; xu_fsm = XT_F_TEXT10; }
    else if (xt_lay == XT_LAY_MID) { xu_fbig = XT_F_BIG12; xu_fbody = XT_F_TEXT10; xu_fsm = XT_F_TEXT08; }
    else { xu_fbig = XT_F_TEXT10; xu_fbody = XT_F_TEXT08; xu_fsm = XT_F_TEXT08; }
}

void xu_build(void)
{
    int i;
    xu_fonts();
    xu_cg = G_NONE;
    xu_dlg0 = XU_WMAX;
    if (xu_dlg == XU_D_HELP)        /* Help covers the content: nothing under it is built */
        xu_add(K_FILL, A_NONE, XT_C_NAVY, xt_lr[XT_LR_CONT][0], xt_lr[XT_LR_CONT][1],
            xt_lr[XT_LR_CONT][2], xt_lr[XT_LR_CONT][3], 0, 0);
    else if (xu_scr == XU_S_EDIT || xu_scr == XU_S_CELEB) xu_ed_build();
    else xu_scr_build();
    if (xu_dlg) {
        xu_dlg0 = xu_nw;
        xu_cg = G_NONE;
        xu_dlg_build();
        xu_dr[0] = xu_wx[xu_dlg0]; xu_dr[1] = xu_wy[xu_dlg0];
        xu_dr[2] = xu_ww[xu_dlg0]; xu_dr[3] = xu_wh[xu_dlg0];
    }
    for (i = xu_nw; i < xu_onw; i++) xu_inv(i);
}

/* Rebuild from state, invalidating what changed, then keep the focus on
 * something that takes it and the menus' greying true. */
void xu_sync(void)
{
    if (!xu_ready || xt_lay < 0) return;
    xu_thumb_need();
    xu_onw = xu_nw;
    xu_nw = 0;
    xu_build();
    xu_focus_fix();
    xu_menus_sync();
    if (xt_queue_busy() && !xu_locked) xt_kick();
}

/* ---- focus ---------------------------------------------------------------- */
static int xu_takes(int i)
{
    if (i < 0 || i >= xu_nw) return 0;
    if (xu_dlg && i < xu_dlg0) return 0;
    return (xu_wf[i] & (F_FOC | F_DIS)) == F_FOC;
}

int xu_find(int act, int n)
{
    int i;
    for (i = 0; i < xu_nw; i++)
        if (xu_wa[i] == act && xu_wn[i] == n && xu_takes(i)) return i;
    return -1;
}

static void xu_set_focus(int i)
{
    int j;
    for (j = 0; j < xu_nw; j++)
        if (xu_wf[j] & F_FOCUS) { xu_wf[j] &= ~F_FOCUS; xu_wkey[j]++; xu_inv(j); }
    if (i < 0) { xu_fa = A_NONE; return; }
    xu_fa = xu_wa[i]; xu_fn = xu_wn[i];
    xu_wf[i] |= F_FOCUS; xu_wkey[i]++;
    xu_inv(i);
}

/* the focus must rest on a live control: keep it, else the first of its
 * group, else the first control of the screen or dialog */
void xu_focus_fix(void)
{
    int i, g;
    i = xu_find(xu_fa, xu_fn);
    if (i >= 0) { if (!(xu_wf[i] & F_FOCUS)) xu_set_focus(i); return; }
    g = -1;
    for (i = 0; i < xu_nw; i++) if (xu_wf[i] & F_FOCUS) { g = xu_wg[i]; break; }
    for (i = 0; i < xu_nw; i++) if (xu_takes(i) && xu_wg[i] == g) { xu_set_focus(i); return; }
    for (i = 0; i < xu_nw; i++) if (xu_takes(i)) { xu_set_focus(i); return; }
    xu_set_focus(-1);
}

static int xu_cur(void)
{
    int i;
    for (i = 0; i < xu_nw; i++) if ((xu_wf[i] & F_FOCUS) && xu_takes(i)) return i;
    return -1;
}

/* Tab: the first live control of the next (dir 1) or previous group */
void xu_focus_group(int dir)
{
    int c, i, k, g;
    c = xu_cur();
    g = c >= 0 ? xu_wg[c] : -1;
    i = c;
    for (k = 0; k < xu_nw; k++) {
        i += dir;
        if (i >= xu_nw) i = 0;
        if (i < 0) i = xu_nw - 1;
        if (xu_takes(i) && xu_wg[i] != g) break;
    }
    if (k == xu_nw) return;
    if (dir < 0) {                      /* back to the FIRST control of that group */
        g = xu_wg[i];
        while (i > 0 && xu_takes(i - 1) && xu_wg[i - 1] == g) i--;
    }
    xu_set_focus(i);
}

/* arrows: the nearest live control of the same group in that direction */
void xu_focus_move(int dx, int dy)
{
    int c, i, best, bd, cx, cy, ex, ey, d, s;
    c = xu_cur();
    if (c < 0) { xu_focus_fix(); return; }
    cx = xu_wx[c] + xu_ww[c] / 2; cy = xu_wy[c] + xu_wh[c] / 2;
    best = -1; bd = 32000;
    for (i = 0; i < xu_nw; i++) {
        if (i == c || !xu_takes(i) || xu_wg[i] != xu_wg[c]) continue;
        ex = xu_wx[i] + xu_ww[i] / 2 - cx; ey = xu_wy[i] + xu_wh[i] / 2 - cy;
        d = dx ? ex * dx : ey * dy;     /* along the arrow */
        s = dx ? ey : ex;               /* across it */
        if (s < 0) s = -s;
        if (d <= 0) continue;
        d = d + s * 2;
        if (d < bd) { bd = d; best = i; }
    }
    if (best >= 0) xu_set_focus(best);
}

/* ---- hit test: the topmost live widget under (x, y), -1 none ------------ */
int xu_hit(int x, int y)
{
    int i, lo;
    lo = xu_dlg ? xu_dlg0 : 0;
    for (i = xu_nw - 1; i >= lo; i--) {
        if (x < xu_wx[i] || y < xu_wy[i] || x >= xu_wx[i] + xu_ww[i] || y >= xu_wy[i] + xu_wh[i]) continue;
        if (xu_wa[i] == A_NONE) continue;
        if (xu_wf[i] & F_DIS) { xu_hd = i; return -2; }
        return i;
    }
    return -1;
}

/* ---- drawing ----------------------------------------------------------- */
static void xu_theme(int panel)
{
    if (xu_mono()) gk_theme(panel ? xu_rpm : xu_rbm);
    else gk_theme(panel ? xu_rp : xu_rb);
}

/* a 1-px frame (four fills) */
static void xu_ring(int x, int y, int w, int h, int c)
{
    bx_fill(x, y, x + w - 1, y, c);
    bx_fill(x, y + h - 1, x + w - 1, y + h - 1, c);
    bx_fill(x, y + 1, x, y + h - 2, c);
    bx_fill(x + w - 1, y + 1, x + w - 1, y + h - 2, c);
}

static void xu_panel(int x, int y, int w, int h)
{
    xu_theme(1);
    gk_box(x, y, w, h, GK_FLAT | GK_ROUND, XT_C_NAVY);
    if (w > 8 && h > 8) gk_box(x + 2, y + 2, w - 4, h - 4, GK_FLAT, -1);
    xu_theme(0);
}

static int xu_bstate(int f)
{
    if (f & F_DIS) return GK_B_DISABLED;
    if (f & F_PRESS) return GK_B_PRESSED;
    if (f & (F_PRIM | F_ON)) return GK_B_HILITE;
    return GK_B_NORMAL;
}

/* a button; n = an icon (core art id) drawn before the label */
/* a help line: the part before '|' in the first column, the rest a
 * quarter of the way across (the font is proportional) */
static char xu_cb[64];
static void xu_cols(int i)
{
    int k, off;
    xu_cpy(xu_cb, xu_wl[i]);
    for (k = 0; xu_cb[k] && xu_cb[k] != '|'; k++)
        ;
    off = xu_ww[i] / 4;
    if (off < 100) off = 100;
    if (!xu_cb[k]) off = xu_ww[i];
    else xu_cb[k++] = 0;
    gk_textbox(xu_wx[i], xu_wy[i], off, xu_wh[i], xu_cb, xu_wn[i], xu_wfo[i], GK_LEFT | GK_FIT);
    if (off < xu_ww[i])
        gk_textbox(xu_wx[i] + off, xu_wy[i], xu_ww[i] - off, xu_wh[i], xu_cb + k, xu_wn[i], xu_wfo[i], GK_LEFT | GK_FIT);
}

static void xu_button(int i)
{
    int x, y, w, h, iw, tw, sz, f, fh, p;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i]; f = xu_wf[i];
    if (xu_lay == XT_LAY_COMPACT || xu_mono()) {     /* the icons are black ink */
        gk_button(x, y, w, h, xu_wl[i], xu_wfo[i], xu_bstate(f));
        return;
    }
    gk_button(x, y, w, h, TU_EMPTY, xu_wfo[i], xu_bstate(f));
    sz = (int)bx_size(xu_wn[i]);
    iw = sz & 255;
    tw = bx_twidth(xu_wl[i], xu_wfo[i]);
    p = (f & F_PRESS) ? 1 : 0;
    x = x + (w - iw - 6 - tw) / 2 + p;
    bx_spr(x, y + (h - (sz >> 8)) / 2 + p, xu_wn[i]);
    fh = bx_fonth(xu_wfo[i]);
    bx_text(x + iw + 6, y + (h - fh) / 2 + p, xu_wl[i],
        (f & F_DIS) ? XT_C_DGREY : XT_C_BLACK, xu_wfo[i]);
}

static void xu_meter(int i)
{
    int x, y, w, h, k, n, bh, c, lv;
    static const unsigned char shape[12] = {3, 5, 7, 6, 8, 5, 7, 9, 6, 4, 6, 3};
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i];
    xu_theme(0);
    gk_box(x, y, w, h, GK_SUNKEN, XT_C_BLACK);
    n = (w - 6) / 6;
    if (n > 12) n = 12;
    lv = xu_mlevel;
    for (k = 0; k < n; k++) {
        bh = (shape[(k + lv) % 12] * lv * (h - 6)) / 90;
        if (bh > h - 6) bh = h - 6;
        if (bh <= 0) bh = 1;
        c = bh > (h - 6) * 2 / 3 ? 12 : 10;
        bx_fill(x + 4 + k * 6, y + h - 3 - bh, x + 7 + k * 6, y + h - 4, c);
    }
}

static void xu_toggle(int i)
{
    int x, y, w, h, f, pw, fh;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i]; f = xu_wf[i];
    xu_theme(1);
    gk_box(x, y, w, h, GK_FLAT | GK_ROUND, XT_C_NAVY);
    xu_theme(0);
    fh = bx_fonth(xu_wfo[i]);
    if (xu_wn[i] && xu_lay != XT_LAY_COMPACT) bx_spr(x + 4, y + (h - (int)(bx_size(xu_wn[i]) >> 8)) / 2, xu_wn[i]);
    bx_text(x + (xu_lay == XT_LAY_COMPACT ? 4 : 22), y + (h - fh) / 2, xu_wl[i],
        (f & F_DIS) ? XT_C_DGREY : XT_C_WHITE, xu_wfo[i]);
    pw = w / 3;
    gk_button(x + w - pw - 2, y + 2, pw, h - 4,
        (f & F_DIS) ? TU_NA : (f & F_ON) ? TU_ON : TU_OFF, xu_wfo[i],
        ((f & F_DIS) ? GK_B_DISABLED : (f & F_ON) ? GK_B_HILITE : GK_B_NORMAL) | GK_B_FLAT);
}

static void xu_field(int i)
{
    int x, y, w, h, tx, fh;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i];
    xu_theme(0);
    gk_box(x, y, w, h, GK_SUNKEN2, XT_C_WHITE);
    fh = bx_fonth(xu_wfo[i]);
    tx = bx_text(x + 4, y + (h - fh) / 2, xu_name, XT_C_BLACK, xu_wfo[i]);
    if (xu_wf[i] & F_FOCUS) bx_fill(x + 5 + tx, y + 3, x + 5 + tx, y + h - 4, XT_C_BLACK);
}

void xu_draw(int i)
{
    int x, y, w, h, f, k, c, m;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i]; f = xu_wf[i];
    k = xu_wk[i];
    switch (k) {
    case K_PANEL: xu_panel(x, y, w, h); break;
    case K_FILL: bx_fill(x, y, x + w - 1, y + h - 1, xu_wn[i]); break;
    case K_LABEL:
        gk_textbox(x, y, w, h, xu_wl[i], (f & F_DIS) ? XT_C_DGREY : xu_wn[i], xu_wfo[i],
            ((f & F_CENTRE) ? GK_CENTRE : (f & F_RIGHT) ? GK_RIGHT : GK_LEFT) | GK_FIT);
        break;
    case K_COLS:
        xu_cols(i);
        break;
    case K_TEXTBAR:
        bx_fill(x, y, x + w - 1, y + h - 1, xu_mono() ? XT_C_WHITE : 7);
        gk_textbox(x + 4, y, w - 8, h, xu_wl[i], xu_wn[i], xu_wfo[i],
            ((f & F_RIGHT) ? GK_RIGHT : GK_LEFT) | GK_FIT);
        break;
    case K_SPR: bx_spr(x, y, xu_wn[i]); break;
    case K_BTN: gk_button(xu_wx[i], xu_wy[i], xu_ww[i], xu_wh[i], xu_wl[i], xu_wfo[i], xu_bstate(xu_wf[i])); break;
    case K_IBTN: xu_button(i); break;
    case K_TAB: gk_tab(x, y, w, h, xu_wl[i], xu_wfo[i], (f & F_ON) ? 1 : 0); break;
    case K_CELL: xu_ed_cell(i); break;
    case K_SWATCH:      /* 1 bpp: no colour to show, so the variant's number, inverted when chosen */
        c = xu_mono() ? -1 : xu_ed_swatch_colour(xu_wn[i]);
        bx_fill(x, y, x + w - 1, y + h - 1, (f & F_ON) ? XT_C_WHITE : XT_C_BLACK);
        m = xu_mono() && (f & F_ON);
        bx_fill(x + 2, y + 2, x + w - 3, y + h - 3, c >= 0 ? c : m ? XT_C_BLACK : xu_mono() ? XT_C_WHITE : 7);
        if (c < 0) gk_textbox(x, y, w, h, xu_wl[i], m ? XT_C_WHITE : XT_C_BLACK, XT_F_TEXT08, GK_CENTRE);
        break;
    case K_TOGGLE: xu_toggle(i); break;
    case K_CARD: xu_scr_card(i); break;
    case K_METER: xu_meter(i); break;
    case K_SLOT: xu_dlg_slot(i); break;
    case K_FIELD: xu_field(i); break;
    case K_ROOM:
        if (f & F_FOCUS) { xu_ring(x, y, w, h, XT_C_GOLD); xu_ring(x + 1, y + 1, w - 2, h - 2, XT_C_BLACK); }
        xu_ed_cursor(i);
        return;
    }
    if ((f & F_FOCUS) && k != K_FIELD) xu_ring(x - 2, y - 2, w + 4, h + 4, xu_mono() ? XT_C_WHITE : XT_C_GOLD);
}

/* The strip seam's body: rebuild when the layout moved (quietly: the
 * runtime repaints the window whole then), then draw what meets the strip.
 * Under an open dialog, a widget the dialog's panel covers is skipped. */
void xu_strip(int x, int y, int w, int h)
{
    int i, x2, y2;
    if (xt_lay != xu_lk[0] || xt_lr[XT_LR_CONT][0] != xu_lk[1] || xt_lr[XT_LR_CONT][1] != xu_lk[2]
        || xt_lr[XT_LR_CONT][2] != xu_lk[3] || xt_lr[XT_LR_CONT][3] != xu_lk[4] || xt_bpp != xu_lk[5]) {
        xu_lk[0] = xt_lay; xu_lk[1] = xt_lr[XT_LR_CONT][0]; xu_lk[2] = xt_lr[XT_LR_CONT][1];
        xu_lk[3] = xt_lr[XT_LR_CONT][2]; xu_lk[4] = xt_lr[XT_LR_CONT][3]; xu_lk[5] = xt_bpp;
        xu_quiet = 1;
        xu_onw = 0; xu_nw = 0;
        xu_build();
        xu_focus_fix();
        xu_quiet = 0;
    }
    xu_theme(0);
    x2 = x + w; y2 = y + h;
    /* a strip wholly inside a room nothing else meets (snow, fire, a
     * placement): only the room widget's focus ring and cursor */
    if (xu_rclear && !xu_dlg && xu_scr == XU_S_EDIT && x >= xt_lr[XT_LR_ROOM][0] && y >= xt_lr[XT_LR_ROOM][1]
        && x2 <= xt_lr[XT_LR_ROOM][0] + xt_lr[XT_LR_ROOM][2] && y2 <= xt_lr[XT_LR_ROOM][1] + (int)xt_rows) {
        if (xu_ri >= 0) xu_draw(xu_ri);
        return;
    }
    for (i = 0; i < xu_nw; i++) {
        if (xu_wx[i] - XU_GROW >= x2 || xu_wy[i] - XU_GROW >= y2
            || xu_wx[i] + xu_ww[i] + XU_GROW <= x || xu_wy[i] + xu_wh[i] + XU_GROW <= y) continue;
        if (xu_dlg && i < xu_dlg0 && xu_wx[i] >= xu_dr[0] && xu_wy[i] >= xu_dr[1]
            && xu_wx[i] + xu_ww[i] <= xu_dr[0] + xu_dr[2] && xu_wy[i] + xu_wh[i] <= xu_dr[1] + xu_dr[3])
            continue;
        xu_draw(i);
    }
}
