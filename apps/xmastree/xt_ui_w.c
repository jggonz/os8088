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
int xu_wfull, xu_wpeak;         /* widgets refused for a full table; the most built */
#ifdef XU_WDEBUG
static char xu_wdb[32];         /* the last build's count, shown in the status line */
#endif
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
/* The plain chrome (DECISIONS, round 2, ruling 3): on an 8086/8088 a
 * control is one fill, a 1-px frame, its icon and its label - no bevel
 * rings, no drop shadow, no tab lift, a panel's single rule. One flag,
 * consulted where the bevel would be drawn; XU_FORCE_PLAIN shows it on a
 * faster CPU (QEMU answers a 386). */
static int xu_plain;

/* A widget's PAINTED extent (x1 y1 x2 y2, inclusive) into xu_e: its rect,
 * plus - beveled chrome only - a button's drop shadow right and down and a
 * tab's lift. The focus ring is drawn INSIDE the rect. The cutter
 * (xt_ui_box), the cull (xu_strip) and the invalidation all use it, and the
 * layouts keep it inside the control's own byte columns (xu_row), so one
 * control is one strip, composed once (rt's ruling-5 measure). */
static int xu_e[4];
static void xu_ext(int i)
{
    int k, s;
    k = xu_wk[i];
    s = (k == K_BTN || k == K_IBTN) && !xu_plain ? GK_DROPW : 0;
    xu_e[0] = xu_wx[i]; xu_e[1] = xu_wy[i] - (k == K_TAB && !xu_plain ? 2 : 0);
    xu_e[2] = xu_wx[i] + xu_ww[i] - 1 + s; xu_e[3] = xu_wy[i] + xu_wh[i] - 1 + s;
}

/* A frame 2 px thick: the room's focus ring (on = -1) and a selector card's
 * chosen frame (on = F_ON or 0). qa1-15: a card's selection shows in its
 * frame alone, so a move redraws no picture and no name - and from a key or
 * a click (the lock held), with no dialog up and nothing queued, it draws the
 * frame DIRECT: two frames through the kernel's clipped primitive, our
 * visible region armed (SPEC.md 11.3: nothing is armed in a callback; it
 * dies at the unlock, as xt_flush's does). Otherwise, a region the kernel
 * refuses included, the frame is invalidated as four thin rects. */
static const unsigned char xu_rc[4] = {XT_C_DGREY, XT_C_BLACK, XT_C_GOLD, XT_C_WHITE};
static void xu_ring_go(int i, int on)
{
    int x, y, x2, y2;
    x = xu_wx[i]; y = xu_wy[i]; x2 = x + xu_ww[i] - 1; y2 = y + xu_wh[i] - 1;
    if (on >= 0 && xu_locked && !xu_dlg && !xt_queue_busy() && xt_bpp <= 4 && !os88_wm_clip_set(xt_win)) {
        os88_set_color(xu_rc[on + (xt_bpp == 1)]);
        os88_gfx_frame(x, y, x2, y2);
        os88_gfx_frame(x + 1, y + 1, x2 - 1, y2 - 1);
        return;
    }
    xt_invalidate(x, y, x2, y + 1);
    xt_invalidate(x, y2 - 1, x2, y2);
    xt_invalidate(x, y + 2, x + 1, y2 - 2);
    xt_invalidate(x2 - 1, y + 2, x2, y2 - 2);
}
static void xu_inv(int i)
{
    if (xu_quiet || xu_ww[i] <= 0) return;
    if (xu_wk[i] == K_ROOM) { xu_ring_go(i, -1); return; }   /* the room redraws itself: its focus ring */
    xu_ext(i);
    xt_invalidate(xu_e[0], xu_e[1], xu_e[2], xu_e[3]);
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
    if (i >= (xu_dlg && xu_dlg0 == XU_WMAX ? XU_WMAX - XU_DRES : XU_WMAX)) {
        xu_wfull++;                     /* never silent (qa1-04) */
        return -1;
    }
    if ((flags & F_FOC) && !(flags & F_DIS) && act == xu_fa && n == xu_fn) flags |= F_FOCUS;
    if (act && act == xu_pa && n == xu_pn && !(flags & F_DIS)) flags |= F_PRESS;
    /* the room's focus is shown by F_ON (its ring), never by F_FOCUS: a click
     * that focuses the room must not repaint it */
    key = x + y * 3 + w * 5 + h * 7 + kind * 11
        + (kind == K_CARD ? flags & ~(F_ON | F_FOCUS | F_PRESS) : kind == K_ROOM || !xu_bykey ? flags & ~F_FOCUS : flags) * 13
        + act * 17 + n * 19 + xu_strkey(label) * 23 + xu_xk;
    xu_xk = 0;
    k = xu_cf;
    xu_cf = -1;
    if (i < xu_onw && xu_wkey[i] == key) {
        if (kind == K_CARD) {           /* the same card: its frame alone if chosen or not */
            if ((xu_wf[i] ^ flags) & F_ON) xu_ring_go(i, flags & F_ON);
            xu_wf[i] = (unsigned char)flags;
        }
        xu_nw++;
        return i;
    }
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
#ifdef XU_FORCE_PLAIN
    xu_plain = 1;
#else
    xu_plain = os88_cpu() == OS88_CPU_8086;
#endif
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
    if (xu_nw > xu_wpeak) xu_wpeak = xu_nw;
#ifdef XU_WDEBUG
    {
        char *p;
        p = xu_num(xu_cpy(xu_wdb, "W "), xu_nw);
        p = xu_num(xu_cat(p, " pk "), xu_wpeak);
        xu_num(xu_cat(p, " full "), xu_wfull);
    }
#endif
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

/* The key moves by exactly what the next build's xu_add will compute
 * (F_FOCUS * 13), so a focus change repaints a control once, not again at
 * the next event. The room shows its focus through F_ON: nothing to do. */
static void xu_set_focus(int i)
{
    int j;
    for (j = 0; j < xu_nw; j++)
        if (xu_wf[j] & F_FOCUS) {
            xu_wf[j] &= ~F_FOCUS;
            if (xu_wk[j] != K_ROOM && xu_wk[j] != K_CARD && xu_bykey) { xu_wkey[j] -= F_FOCUS * 13; xu_inv(j); }
        }
    if (i < 0) { xu_fa = A_NONE; return; }
    xu_fa = xu_wa[i]; xu_fn = xu_wn[i];
    xu_wf[i] |= F_FOCUS;
    if (xu_wk[i] != K_ROOM && xu_wk[i] != K_CARD && xu_bykey) { xu_wkey[i] += F_FOCUS * 13; xu_inv(i); }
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

/* The strip being composed (xu_strip): its rect, and 1 when its ground is
 * the navy every panel's face is (a chrome strip: the runtime's bx_new
 * ground outside the room), so a navy face or bar need not be filled. */
static int xu_sx1, xu_sy1, xu_sx2, xu_sy2, xu_gnd;

/* 1 = the strip lies inside (x1, y1)..(x2, y2), inclusive */
static int xu_within(int x1, int y1, int x2, int y2)
{
    return xu_sx1 >= x1 && xu_sy1 >= y1 && xu_sx2 <= x2 && xu_sy2 <= y2;
}

/* a fill only where the strip is: a rule the strip misses costs no call */
static void xu_rule(int x1, int y1, int x2, int y2, int c)
{
    if (x2 < xu_sx1 || x1 > xu_sx2 || y2 < xu_sy1 || y1 > xu_sy2) return;
    bx_fill(x1, y1, x2, y2, c);
}

/* a 1-px frame, its corners cut by `cut` px - only the sides the strip meets */
static void xu_ring(int x, int y, int w, int h, int c, int cut)
{
    int x2, y2;
    x2 = x + w - 1; y2 = y + h - 1;
    xu_rule(x + cut, y, x2 - cut, y, c);
    xu_rule(x + cut, y2, x2 - cut, y2, c);
    xu_rule(x, y + cut, x, y2 - cut, c);
    xu_rule(x2, y + cut, x2, y2 - cut, c);
}

/* a navy panel with a gold double rule (the kit's rounded flat box and a
 * square one inside it, the same pixels): on the navy ground only the
 * rules, and only the ones the strip reaches (DECISIONS: perf ruling 2;
 * rt measured 34 strips at 6-10 ms each for the whole box) */
static void xu_panel(int x, int y, int w, int h, int over)
{
    int c;
    /* a dialog's panel (over) hides what is under it: its face is filled */
    if (xu_gnd && !over && xu_within(x + 4, y + 4, x + w - 5, y + h - 5)) return;
    c = (xu_mono() ? xu_rpm : xu_rp)[GK_R_OUTLINE];
    if (!xu_gnd || over) bx_fill(x + 1, y + 1, x + w - 2, y + h - 2, XT_C_NAVY);
    xu_ring(x, y, w, h, c, 1);
    if (w > 8 && h > 8 && !xu_plain) xu_ring(x + 2, y + 2, w - 4, h - 4, c, 0);
}

static int xu_bstate(int f)
{
    if (f & F_DIS) return GK_B_DISABLED;
    if (f & F_PRESS) return GK_B_PRESSED;
    if (f & (F_PRIM | F_ON)) return GK_B_HILITE;
    return GK_B_NORMAL;
}

/* A kit button whose drop shadow is two checker fills (DROP where x + y is
 * even, the navy ground elsewhere) instead of the kit's screen door, which
 * is one band call a ROW - most of a button's cost on the XT (rt's widget
 * profile). The same pixels: every button stands on a navy ground. */
static void xu_btn(int x, int y, int w, int h, const char *l, int fo, int st)
{
    int d;
    const unsigned char *r;
    if (xu_plain && !(st == GK_B_DISABLED && xu_mono())) {
        /* plain: the frame, the face, the label - two fills and a text
         * (pressed: the label one pixel down-right; 1 bpp disabled keeps
         * the kit's screen door, the only readable grey there) */
        r = xu_mono() ? xu_rbm : xu_rb;
        bx_fill(x, y, x + w - 1, y + h - 1, r[GK_R_OUTLINE]);
        bx_fill(x + 1, y + 1, x + w - 2, y + h - 2, r[st == GK_B_HILITE ? GK_R_HILITE : st == GK_B_FOCUS ? GK_R_FOCUS : GK_R_FACE]);
        if (l != TU_EMPTY) {            /* a handle (131.10.7): never dereference it */
            d = st == GK_B_PRESSED;
            gk_textbox(x + 1 + d, y + d, w - 2, h, l,
                r[st == GK_B_HILITE ? GK_R_HILITETX : st == GK_B_FOCUS ? GK_R_FOCUSTX : st == GK_B_DISABLED ? GK_R_DISABLED : GK_R_TEXT],
                fo, GK_CENTRE | GK_FIT);
        }
        return;
    }
    if (st == GK_B_PRESSED) { gk_button(x, y, w, h, l, fo, st); return; }   /* no shadow */
    gk_button(x, y, w, h, l, fo, st | GK_B_FLAT);
    d = (xu_mono() ? xu_rbm : xu_rb)[GK_R_DROP];
    bx_dither(x + w, y + GK_DROPW, x + w + GK_DROPW - 1, y + h + GK_DROPW - 1, d, XT_C_NAVY, 0);
    bx_dither(x + GK_DROPW, y + h, x + w - 1, y + h + GK_DROPW - 1, d, XT_C_NAVY, 0);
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
        xu_btn(x, y, w, h, xu_wl[i], xu_wfo[i], xu_bstate(f));
        return;
    }
    xu_btn(x, y, w, h, TU_EMPTY, xu_wfo[i], xu_bstate(f));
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

/* The Holiday Radio's level: a lit bar in LED rows (green, red above two
 * thirds) on black inside a sunken well - at most three band fills, and the
 * well only when the strip reaches it (DECISIONS: perf ruling 4). The tick
 * invalidates only the span between the old and the new level (xu_meter_to). */
static int xu_mend(int i, int lv)
{
    return xu_wx[i] + 1 + (xu_ww[i] - 2) * lv / XU_MLEVELS;     /* <= 200 x 9: no overflow */
}

static void xu_meter(int i)
{
    int x, y, w, h, e, r, x2, y2;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i];
    x2 = x + w - 2; y2 = y + h - 2;
    if (!xu_plain && !xu_within(x + 1, y + 1, x2, y2)) {
        xu_theme(0);
        gk_box(x, y, w, h, GK_SUNKEN, -1);
    }
    e = xu_mend(i, xu_mlevel);
    r = xu_mend(i, XU_MLEVELS * 2 / 3);
    if (e > x + 1) bx_dither(x + 1, y + 1, (e < r ? e : r) - 1, y2, XT_C_LGREEN, XT_C_GREEN, 1);
    if (e > r) bx_dither(r, y + 1, e - 1, y2, XT_C_LRED, XT_C_RED, 1);
    if (e <= x2) bx_fill(e, y + 1, x2, y2, XT_C_BLACK);
}

/* the tick's meter step: the level becomes lv; queue the span that changed */
void xu_meter_to(int lv)
{
    int a, b, i;
    i = xu_mi;
    if (lv == xu_mlevel) return;
    a = xu_mend(i, xu_mlevel); b = xu_mend(i, lv);
    xu_mlevel = lv;
    if (a > b) { i = a; a = b; b = i; i = xu_mi; }
    xt_invalidate(a, xu_wy[i] + 1, b - 1, xu_wy[i] + xu_wh[i] - 2);
}

/* The toggle's switch: a face, a corner-cut outline and the word - five
 * fills and one text where the kit's flat button rings it three times
 * (DECISIONS: the single-draw cost ruling). Colours are the theme's roles:
 * on = HILITE (gold; white at 1 bpp), off = FACE. */
static void xu_switch(int x, int y, int w, int h, const char *l, int fo, int on)
{
    const unsigned char *r;
    int x2, y2, tw;
    r = xu_mono() ? xu_rbm : xu_rb;
    x2 = x + w - 1; y2 = y + h - 1;
    bx_fill(x + 1, y + 1, x2 - 1, y2 - 1, r[on ? GK_R_HILITE : GK_R_FACE]);
    if (xu_plain) goto word;            /* plain: the face says it */
    bx_fill(x + 1, y, x2 - 1, y, r[GK_R_OUTLINE]);
    bx_fill(x + 1, y2, x2 - 1, y2, r[GK_R_OUTLINE]);
    bx_fill(x, y + 1, x, y2 - 1, r[GK_R_OUTLINE]);
    bx_fill(x2, y + 1, x2, y2 - 1, r[GK_R_OUTLINE]);
word:
    tw = bx_twidth(l, fo);
    bx_text(x + (w - tw) / 2, y + (h - bx_fonth(fo)) / 2, l, r[on ? GK_R_HILITETX : GK_R_TEXT], fo);
}

static void xu_toggle(int i)
{
    int x, y, w, h, f, pw, fh;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i]; f = xu_wf[i];
    xu_theme(1);
    gk_box(x, y, w, h, GK_FLAT | GK_ROUND, xu_gnd ? -1 : XT_C_NAVY);    /* the face is the ground */
    xu_theme(0);
    fh = bx_fonth(xu_wfo[i]);
    if (xu_wn[i] && xu_lay != XT_LAY_COMPACT) bx_spr(x + 4, y + (h - (int)(bx_size(xu_wn[i]) >> 8)) / 2, xu_wn[i]);
    bx_text(x + (xu_lay == XT_LAY_COMPACT ? 4 : 22), y + (h - fh) / 2, xu_wl[i],
        (f & F_DIS) && !xu_mono() ? XT_C_DGREY : XT_C_WHITE, xu_wfo[i]);   /* 1 bpp: grey is black; N/A says it */
    pw = w / 3;
    if (f & F_DIS) {                    /* rare: the kit's greying (a screen door at 1 bpp) */
        gk_button(x + w - pw - 2, y + 2, pw, h - 4, TU_NA, xu_wfo[i], GK_B_DISABLED | GK_B_FLAT);
        return;
    }
    xu_switch(x + w - pw - 2, y + 2, pw, h - 4, (f & F_ON) ? TU_ON : TU_OFF, xu_wfo[i], f & F_ON);
}

static void xu_field(int i)
{
    int x, y, w, h, tx, fh;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i];
    xu_theme(0);
    if (xu_plain) { bx_fill(x, y, x + w - 1, y + h - 1, XT_C_BLACK); bx_fill(x + 1, y + 1, x + w - 2, y + h - 2, XT_C_WHITE); }
    else gk_box(x, y, w, h, GK_SUNKEN2, XT_C_WHITE);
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
    case K_PANEL: xu_panel(x, y, w, h, i == xu_dlg0); break;
    case K_FILL:
        if (!xu_gnd || xu_wn[i] != XT_C_NAVY) bx_fill(x, y, x + w - 1, y + h - 1, xu_wn[i]);
        break;
    case K_LABEL:
        gk_textbox(x, y, w, h, xu_wl[i], (f & F_DIS) ? XT_C_DGREY : xu_wn[i], xu_wfo[i],
            ((f & F_CENTRE) ? GK_CENTRE : (f & F_RIGHT) ? GK_RIGHT : GK_LEFT) | GK_FIT);
        break;
    case K_COLS:
        xu_cols(i);
        break;
    case K_TEXTBAR:                     /* n = a tab in 8 px units, or 0 */
        bx_fill(x, y, x + w - 1, y + h - 1, xu_mono() ? XT_C_WHITE : 7);
        m = xu_wn[i] << 3;
        gk_textbox(x + 4, y, (m ? m : w) - 8, h, xu_wl[i], XT_C_BLACK, xu_wfo[i],
            ((f & F_RIGHT) ? GK_RIGHT : GK_LEFT) | GK_FIT);
        /* the editor's counter and message are ONE widget on one ground: a
         * placement that changes both is one strip, not two */
        if (m) gk_textbox(x + m + 4, y, w - m - 8, h, xu_msg, XT_C_BLACK, xu_wfo[i], GK_LEFT | GK_FIT);
        break;
    case K_SPR: bx_spr(x, y, xu_wn[i]); break;
    case K_BTN: xu_btn(x, y, w, h, xu_wl[i], xu_wfo[i], xu_bstate(f)); break;
    case K_IBTN: xu_button(i); break;
    case K_TAB:
        if (xu_plain) xu_btn(x, y, w, h, xu_wl[i], xu_wfo[i], (f & F_ON) ? GK_B_HILITE : GK_B_NORMAL);
        else gk_tab(x, y, w, h, xu_wl[i], xu_wfo[i], (f & F_ON) ? 1 : 0);
        break;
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
        if (f & F_ON) { xu_ring(x, y, w, h, XT_C_GOLD, 0); xu_ring(x + 1, y + 1, w - 2, h - 2, XT_C_BLACK, 0); }
        xu_ed_cursor(i);
        return;
    }
    /* the focus ring: 2 px INSIDE the rect (its extent stays the control's
     * own; a cell's inside its selection ring), and only while the keyboard
     * drives - a click moves the focus without a redraw. Gold, as Help
     * says; black on a gold face (primary, selected) and on a 1 bpp light
     * face; white on a 1 bpp dark one. */
    /* (a card: the keyboard's focus in a selector IS the chosen card, which
     * its frame shows) */
    if ((f & F_FOCUS) && xu_bykey && k != K_FIELD && k != K_CARD && w > 10 && h > 10) {
        m = (f & (F_ON | F_PRIM)) && k != K_CELL;
        c = xu_mono() ? (m || k == K_CELL ? XT_C_BLACK : XT_C_WHITE) : m ? XT_C_BLACK : XT_C_GOLD;
        if (k == K_CELL) { x += 2; y += 2; w -= 4; h -= 4; }
        xu_ring(x, y, w, h, c, 0);
        xu_ring(x + 1, y + 1, w - 2, h - 2, c, 0);
    }
}

/* The strip seam's body: rebuild when the layout moved (quietly: the
 * runtime repaints the window whole then), then draw what meets the strip -
 * every widget culled by its rect and margin BEFORE any drawing call.
 * Under an open dialog, a widget the dialog's panel covers is skipped. */
/* The rebuild a moved layout owes (quietly: the runtime repaints the window
 * whole then): 1 when it ran. The wake asks first (round 3 item 1: the
 * build and the first strip each get a music tick of their own); the strip
 * asks again, and finds it done. */
int xt_ui_relayout(void)
{
    if (!xu_ready || (xt_lay == xu_lk[0] && xt_lr[XT_LR_CONT][0] == xu_lk[1] && xt_lr[XT_LR_CONT][1] == xu_lk[2]
        && xt_lr[XT_LR_CONT][2] == xu_lk[3] && xt_lr[XT_LR_CONT][3] == xu_lk[4] && xt_bpp == xu_lk[5]))
        return 0;
    xu_lk[0] = xt_lay; xu_lk[1] = xt_lr[XT_LR_CONT][0]; xu_lk[2] = xt_lr[XT_LR_CONT][1];
    xu_lk[3] = xt_lr[XT_LR_CONT][2]; xu_lk[4] = xt_lr[XT_LR_CONT][3]; xu_lk[5] = xt_bpp;
    xu_quiet = 1;
    xu_onw = 0; xu_nw = 0;
    xu_build();
    xu_focus_fix();
    xu_quiet = 0;
    return 1;
}

void xu_strip(int x, int y, int w, int h)
{
    int i, x2, y2, g, k, rx, ry;
    xt_ui_relayout();
    x2 = x + w; y2 = y + h;
    xu_sx1 = x; xu_sy1 = y; xu_sx2 = x2 - 1; xu_sy2 = y2 - 1;
    rx = xt_lr[XT_LR_ROOM][0]; ry = xt_lr[XT_LR_ROOM][1];
    /* the runtime cuts every rect at the room's edges and grounds a strip
     * outside the room in navy: a strip that misses the room is on navy */
    xu_gnd = x >= rx + xt_lr[XT_LR_ROOM][2] || x2 <= rx || y >= ry + (int)xt_rows || y2 <= ry;
    /* a strip wholly inside a room nothing else meets (snow, fire, a
     * placement): only the room widget's focus ring and cursor */
    if (xu_rclear && !xu_dlg && xu_scr == XU_S_EDIT && !xu_gnd && x >= rx && y >= ry
        && x2 <= rx + xt_lr[XT_LR_ROOM][2] && y2 <= ry + (int)xt_rows) {
        if (xu_ri >= 0 && ((xu_wf[xu_ri] & F_ON) || xu_kcur)) { xu_theme(0); xu_draw(xu_ri); }
        return;
    }
    xu_theme(0);
    for (i = 0; i < xu_nw; i++) {
        k = xu_wk[i];                   /* xu_ext, inline: this runs a widget a strip */
        g = (k == K_BTN || k == K_IBTN) && !xu_plain ? GK_DROPW : 0;
        if (xu_wx[i] >= x2 || xu_wy[i] - (k == K_TAB && !xu_plain ? 2 : 0) >= y2
            || xu_wx[i] + xu_ww[i] + g <= x || xu_wy[i] + xu_wh[i] + g <= y) continue;
        /* under an open dialog: nothing beneath draws in a strip the
         * dialog's panel covers (qa2-03) */
        if (xu_dlg && i < xu_dlg0 && xu_within(xu_dr[0], xu_dr[1], xu_dr[0] + xu_dr[2] - 1, xu_dr[1] + xu_dr[3] - 1))
            continue;
        if (xu_dlg && i < xu_dlg0 && xu_wx[i] >= xu_dr[0] && xu_wy[i] >= xu_dr[1]
            && xu_wx[i] + xu_ww[i] <= xu_dr[0] + xu_dr[2] && xu_wy[i] + xu_wh[i] <= xu_dr[1] + xu_dr[3])
            continue;
        xu_draw(i);
    }
}

/* The strip cutter's boxes (xt_ui_box, xt.h; the runtime's cutter): widget
 * i's PAINTED extent (xu_ext) - so a strip holds whole widgets and each is composed once a
 * repaint. Panels, flat fills and the room are not boxes (a panel draws
 * only the rules a strip touches; the room is the runtime's); nor is a
 * widget the open dialog's panel hides. 1 a box, 0 not one, -1 past the
 * table. Called under the lock once a slice: never draws, never invalidates. */
/* qa1-14: the strip lies inside the open dialog's panel, which fills its
 * face - the renderer composes no room under it. Resident: once a strip. */
/* round 3 item 5: the open dialog's panel drains first (xt_render.c) */
int xt_ui_panel(int *r)
{
    int j;
    if (!xu_dlg || !xu_ready) return 0;
    for (j = 0; j < 4; j++) r[j] = xu_dr[j];
    return 1;
}

/* round 3 item 2: the widget an input acted on - the one under a click
 * (x >= 0), the focused one after a key - is the first rect drawn */
void xu_prior(int x, int y)
{
    int i;
    if (xu_pend == P_THUMB) for (i = 0; i < xu_nw && xu_wl[i] != xu_sq[1]; i++) ;   /* the page row */
    else if (x < 0) i = xu_find(xu_fa, xu_fn);
    else for (i = xu_nw - 1; i >= 0; i--)
        if (x >= xu_wx[i] && y >= xu_wy[i] && x < xu_wx[i] + xu_ww[i] && y < xu_wy[i] + xu_wh[i]
            && xu_wa[i] != A_NONE) break;
    /* the room acted on: its rect went first (xt_flush_room) and the room
     * is first anyway - the status bar's counter and message are next,
     * ahead of Undo, Clear Room and the saved field (RT-QUEUE 7) */
    if (i >= 0 && xu_wa[i] == A_ROOM)
        for (i = 0; i < xu_nw && xu_wk[i] != K_TEXTBAR; i++) ;
    if (i >= 0 && i < xu_nw) xt_prior(xu_wx[i], xu_wy[i], xu_ww[i], xu_wh[i]);
}

int xt_ui_covered(int x, int y, int w, int h)
{
    return xu_dlg && xu_ready && x >= xu_dr[0] + 1 && y >= xu_dr[1] + 1
        && x + w <= xu_dr[0] + xu_dr[2] - 1 && y + h <= xu_dr[1] + xu_dr[3] - 1;
}

/* qa1-14: a typed character changed the Save dialog's name and nothing
 * else but, at an empty name, whether Save is grey. The field's key moves
 * by what the next build's xu_add will compute from the new text (k0:
 * xu_lkey of the old one), Save's by its F_DIS, only they are invalidated,
 * and no build runs: the echo is the field's strip. 0: build as before. */
int xu_lkey(const char *s)
{
    return xu_strkey(s);
}

int xu_echo(int k0, int empty)
{
    int i, f, b;
    if (xu_fa != A_FIELD || xu_pa == A_OK) return 0;
    f = -1; b = -1;
    for (i = xu_dlg0; i < xu_nw; i++) {
        if (xu_wa[i] == A_FIELD) f = i;
        else if (xu_wa[i] == A_OK) b = i;
    }
    if (f < 0 || b < 0) return 0;
    xt_inv_keep = 1;                    /* no box moves */
    xu_wkey[f] += (xu_strkey(xu_wl[f]) - k0) * 23;
    xu_inv(f);
    if (!empty != !(xu_wf[b] & F_DIS)) {
        xu_wf[b] ^= F_DIS;
        xu_wkey[b] += xu_wf[b] & F_DIS ? F_DIS * 13 : -(F_DIS * 13);
        xu_inv(b);
    }
    xt_inv_keep = 0;
    return 1;
}

int xt_ui_box(int i)
{
    int k;
    if (!xu_ready || xt_lay < 0 || i >= xu_nw) return -1;
    k = xu_wk[i];
    if (k == K_PANEL || k == K_FILL || k == K_ROOM || xu_ww[i] <= 0) return 0;
    if (xu_dlg && i < xu_dlg0 && xu_wx[i] >= xu_dr[0] && xu_wy[i] >= xu_dr[1]
        && xu_wx[i] + xu_ww[i] <= xu_dr[0] + xu_dr[2] && xu_wy[i] + xu_wh[i] <= xu_dr[1] + xu_dr[3])
        return 0;
    xu_ext(i);
    xt_bx[0] = xu_e[0]; xt_bx[1] = xu_e[1]; xt_bx[2] = xu_e[2]; xt_bx[3] = xu_e[3];
    return 1;
}
