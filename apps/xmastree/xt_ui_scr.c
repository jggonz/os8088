/* xt_ui_scr.c - Welcome, Choose Your Space, Choose Your Tree, and the
 * actions every screen shares (XMASTREE-SPEC 8.2; brief US-01..US-03).
 * UI lane; every function an ovl_.
 *
 * The selectors are two logical pages of eight (four across, two down); the
 * MID and COMPACT layouts show half a page - four cards - at a time and
 * page by four, so every card keeps its thumbnail, name and label (on a
 * 142-row CGA window too). The selection is an id, not a position, so it survives paging
 * and a revisit. A card's picture is its thumbnail part when the runtime
 * has one (xu_thumb) and a drawn stand-in until then. */

int xu_selroom = 1, xu_seltree = 1, xu_spage, xu_chg;
static int xu_back;             /* the screen Back returns to */
static int xu_cpp_sel;          /* cards a page: 8, COMPACT 4 */
static int xu_fcard;            /* a card's name font */

/* ---- thumbnails (XMASTREE-SPEC 4.7; the runtime's xt_thumb_* seam) -------
 * The part that holds the page's pictures is fetched by xu_thumb_need from
 * the input path (a disk read: never from a paint) and dropped when the
 * selector closes; a card draws its picture with xr_pic when the part is
 * here and fits the card, else its drawn stand-in. */
static int xu_thumb_off;        /* the program disk was declined: cards go without pictures */
void xu_thumb_need(void)
{
    int kind, id;
    /* pictures are wanted ONLY while a selector is the screen on show, and
     * never while a choice's load (and its own disk prompts) is under way:
     * qa2-15 - the 360 KB set asked for the program disk with the editor up */
    if (xu_scr != XU_S_SPACE && xu_scr != XU_S_TREE) {
        xt_thumb_close(); xu_thumb_off = 0;
        xu_np_drop();                   /* a pictures prompt left over: gone with its selector */
        return;
    }
    if (xu_thumb_off || xu_dlg || xu_pend != P_NONE || xt_loading) return;
    kind = xu_scr == XU_S_SPACE ? XP_KIND_ROOM : XP_KIND_TREE;
    id = xu_spage * xu_cpp_sel + 1;
    /* the pictures' part is on the program disk: ask for it, never a
     * silent stand-in (qa3-04); Cancel leaves the cards their names */
    if (xt_thumb_at(kind, id)) return;
    /* qa1-20: a page turn (or a selector opening) from a key or a click
     * answers at once - the callback's slice draws the page row first
     * (xu_prior) and the read runs from the wake; keys and clicks wait */
    if (xu_locked) { xu_pend = P_THUMB; xu_run_pend(); return; }
    if (xt_thumb_open(kind, id) < 0
        && (xp_err == XP_E_MISSING || xp_err == XP_E_NODISK)) xu_needprog(-2);
}

static unsigned char xu_th[4];
/* card picture: 1 drawn, 0 not (here or not fitting) */
static int xu_thumb(int kind, int id, int x, int y, int w, int h)
{
    unsigned off;
    int pw, rows;
    off = xt_thumb_at(kind == 1 ? XP_KIND_ROOM : XP_KIND_TREE, id);
    if (!off) return 0;
    os88_seg_get(xu_th, xt_thumb_seg, off, 4);
    pw = xu_th[0] * 8;
    rows = xp_w(xu_th + 2);
    if (rows > XT_ROOM_H) return 0;
    rows = xt_rowinv[rows];
    if (pw > w || rows > h) return 0;
    /* trees share one scale on one floor line (art 4.7): they stand on the
     * card's floor above the name; rooms are centred */
    xr_pic(xt_thumb_seg, off, (x + (w - pw) / 2) & ~7, kind == 1 ? y + (h - rows) / 2 : y + h - rows, 1);
    return 1;
}

static int xu_sel_id(void) { return xu_scr == XU_S_SPACE ? xu_selroom : xu_seltree; }

/* a room's stand-in: wall, floor, a window - coloured per room */
static void xu_room_sketch(int x, int y, int w, int h, int id)
{
    static const unsigned char wall[16] = {14, 14, 6, 2, 7, 14, 1, 9, 4, 15, 6, 3, 12, 6, 12, 3};
    int fy, wx, wy, ww, wh;
    bx_fill(x, y, x + w - 1, y + h - 1, wall[(id - 1) & 15]);
    fy = y + h * 2 / 3;
    bx_fill(x, fy, x + w - 1, y + h - 1, 6);
    ww = w / 3; wh = h / 3;
    wx = x + w / 2 - ww / 2; wy = y + h / 6;
    bx_fill(wx, wy, wx + ww - 1, wy + wh - 1, XT_C_WHITE);
    bx_fill(wx + 2, wy + 2, wx + ww - 3, wy + wh - 3, 11);
    bx_fill(wx + ww / 2, wy + 2, wx + ww / 2, wy + wh - 3, XT_C_WHITE);
}

void xu_scr_card(int i)
{
    int x, y, w, h, id, sel, th, fh, tw, ty, kind;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i];
    id = xu_spage * xu_cpp_sel + xu_wn[i] + 1;
    /* the chosen card is told by its 2 px frame ALONE (qa1-15: a selection
     * move redraws two frames, never a picture or a name): gold, the one
     * bright frame on the page - the others recede to dark grey, and on
     * 1 bpp to none */
    sel = xu_wf[i] & F_ON;
    kind = xu_scr == XU_S_SPACE ? 1 : 2;
    bx_fill(x, y, x + w - 1, y + h - 1, sel ? XT_C_GOLD : (xt_bpp < 4 ? XT_C_NAVY : XT_C_DGREY));
    bx_fill(x + 2, y + 2, x + w - 3, y + h - 3, XT_C_NAVY);
    xu_fcard = xu_lay == XT_LAY_FULL ? xu_fbig : xu_fbody;
    fh = bx_fonth(xu_fcard);
    th = h - 8 - fh - (kind == 1 ? bx_fonth(xu_fsm) + 1 : 0);
    tw = w - 8;
    ty = y + 4;
    if (xu_thumb(kind, id, x + 4, ty, tw, th)) ;
    else if (kind == 1) xu_room_sketch(x + 4, ty, tw, th, id);
    else {
        bx_spr(x + w / 2 - 8, ty + th / 2 - 9, XT_S_TREEIC);
        bx_fill(x + w / 2 - 14, ty + th - 3, x + w / 2 + 13, ty + th - 2, XT_C_DGREY);
    }
    ty += th + 2;
    gk_text(x + 3, ty, w - 6, kind == 1 ? XU_CAT(XU_CAT_CITY + id) : XU_CAT(XU_CAT_TREE + id),
        XT_C_WHITE, xu_fcard, GK_CENTRE | GK_FIT);
    if (kind == 1)
        gk_text(x + 3, ty + fh + 1, w - 6, XU_CAT(XU_CAT_LABEL + id), XT_C_WHITE, xu_fsm, GK_CENTRE | GK_FIT);
}

/* ---- Welcome --------------------------------------------------------- */
static int xu_usable(void)
{
    int k;
    for (k = 0; k < XT_SLOTS; k++) if (xt_dir_st[k] == XT_SLOT_USED) return 1;
#ifdef XT_SW_MISSING
    if (xt_sw_seg) return 1;            /* a handed-back scene is still held (qa2-17) */
#endif
    return 0;
}

static int xu_damaged(void)
{
    int k;
    for (k = 0; k < XT_SLOTS; k++) if (xt_dir_st[k] == XT_SLOT_BAD) return 1;
    return 0;
}

static void xu_welcome(int cx, int cy, int cw, int ch)
{
    int i, pw, ph, px, py, bw, bh, k, yy, compact, fb, fh, col;
    compact = xu_lay == XT_LAY_COMPACT;
    fb = bx_fonth(xu_fbig); fh = bx_fonth(xu_fbody);
    bh = fh + (compact ? 4 : 10);
    pw = compact ? cw - 16 : 380;
    ph = compact ? ch - 8 : 6 + 22 + fb + fh + 14 + 6 * (bh + 6) + bh + 22;
    if (ph > ch - 8) ph = ch - 8;
    px = cx + (cw - pw) / 2; py = cy + (ch - ph) / 2;
    xu_add(K_PANEL, A_NONE, 0, px, py, pw, ph, 0, 0);
    yy = py + 6;
    if (!compact) {
        xu_add(K_SPR, A_NONE, XT_S_HOLLY, px + 16, yy + 4, 16, 12, 0, 0);
        xu_add(K_SPR, A_NONE, XT_S_STAR, px + pw / 2 - 8, yy, 16, 16, 0, 0);
        xu_add(K_SPR, A_NONE, XT_S_HOLLY, px + pw - 32, yy + 4, 16, 12, 0, 0);
        yy += 20;
    }
    xu_cf = xu_fbig; xu_add(K_LABEL, A_NONE, XT_C_GOLD, px + 6, yy, pw - 12, fb, TU_APPTITLE, F_CENTRE);
    yy += fb + 2;
    xu_add(K_LABEL, A_NONE, XT_C_WHITE, px + 6, yy, pw - 12, fh, TU_TAGLINE, F_CENTRE);
    yy += fh + (compact ? 4 : 12);
    /* six buttons: one column, or two columns of three on COMPACT - each
     * in byte columns of its own (the strip cutter draws it once) */
    bw = compact ? xu_row(px + 6, pw - 12, 2) : 200;
    i = compact ? xu_rx : (px + (pw - bw) / 2) & ~7;
    for (k = 0; k < 6; k++) {
        col = compact ? k / 3 : 0;
        xu_cg = G_BTNS; xu_add(K_BTN, A_NEW + k, 0, i + col * bw,
            yy + (compact ? k % 3 : k) * (bh + (compact ? 3 : 6)), compact ? bw - 6 : bw, bh, TU_NEWSCENE + k,
            F_FOC | (k == 0 ? F_PRIM : 0) | (k == 1 && !xu_usable() ? F_DIS : 0));
    }
    yy += (compact ? 3 : 6) * (bh + (compact ? 3 : 6));
    if (xu_damaged()) {
        xu_cf = xu_fsm; xu_add(K_LABEL, A_NONE, XT_C_LRED, px + 6, yy - 2, pw - 12, bx_fonth(xu_fsm), TU_SOMEDAMAGED, F_CENTRE);
    }
    xu_radio_build(px + 10, py + ph - (compact ? 14 : 28), pw - 20, compact ? 12 : 20, 0);
}

/* ---- the selectors ------------------------------------------------- */
static void xu_selector(int cx, int cy, int cw, int ch)
{
    int i, k, n, compact, cols, cw2, chh, gx, gy, fb, fh, fs, yy, bh, by, first, pages, cards_h;
    char *p;
    compact = xu_lay == XT_LAY_COMPACT;
    /* one row of four unless FULL: a thumbnail is 96 logical rows through
     * the room's own map (70 on EGA, 40 on CGA), and two rows of cards
     * with their names would leave it no room on those */
    xu_cpp_sel = xu_lay == XT_LAY_FULL ? 8 : 4;
    pages = 16 / xu_cpp_sel;
    if (xu_spage >= pages) xu_spage = pages - 1;
    fb = bx_fonth(xu_fbig); fh = bx_fonth(xu_fbody); fs = bx_fonth(xu_fsm);
    xu_add(K_PANEL, A_NONE, 0, cx + 4, cy + 2, cw - 8, ch - 4, 0, 0);
    yy = cy + 6;
    xu_cf = xu_fbig; xu_add(K_LABEL, A_NONE, XT_C_GOLD, cx + 10, yy, cw - 20, fb,
        xu_scr == XU_S_SPACE ? TU_CHOOSESPACE : TU_CHOOSETREE, F_CENTRE);
    if (!compact) {
        xu_add(K_SPR, A_NONE, XT_S_HOLLY, cx + cw / 2 - 150, yy + 2, 16, 12, 0, 0);
        xu_add(K_SPR, A_NONE, XT_S_HOLLY, cx + cw / 2 + 134, yy + 2, 16, 12, 0, 0);
        yy += fb + 2;
        xu_add(K_FILL, A_NONE, XT_C_GOLD, cx + 40, yy + fh / 2, 90, 1, 0, 0);
        xu_add(K_FILL, A_NONE, XT_C_GOLD, cx + cw - 130, yy + fh / 2, 90, 1, 0, 0);
        /* the tree selector's subtitle is per page, as the concept has it:
         * the familiar trees first, then the characterful ones */
        xu_add(K_LABEL, A_NONE, XT_C_WHITE, cx + 130, yy, cw - 260, fh,
            xu_scr == XU_S_SPACE ? TU_SPACESUB : xu_spage * xu_cpp_sel < 8 ? TU_TREESUB1 : TU_TREESUB, F_CENTRE);
        yy += fh + 6;
    } else yy += fb + 3;
    /* the cards */
    cols = 4;
    cw2 = xu_row(cx + 10, cw - 20, cols);       /* a byte-column slot a card */
    bh = fh + (compact ? 4 : 10);
    cards_h = cy + ch - (compact ? 2 * (bh + 3) + 6 : bh + 14 + fh + 12 + 8) - yy;
    chh = xu_cpp_sel == 4 ? cards_h : cards_h / 2;
    gx = xu_rx; gy = yy;
    first = xu_spage * xu_cpp_sel + 1;
    for (k = 0; k < xu_cpp_sel; k++) {
        n = first + k;
        xu_xk = n * 4 + (xt_thumb_at(xu_scr == XU_S_SPACE ? XP_KIND_ROOM : XP_KIND_TREE, n) ? 64 : 0);
        xu_cg = G_LIST; xu_add(K_CARD, A_CARD, k, gx + (k % cols) * cw2, gy + (k / cols) * chh + 2, cw2 - 4, chh - 4,
            xu_scr == XU_S_SPACE ? XU_CAT(XU_CAT_CITY + n) : XU_CAT(XU_CAT_TREE + n),
            F_FOC | (n == xu_sel_id() ? F_ON : 0));
    }
    yy = gy + (xu_cpp_sel == 4 ? 1 : 2) * chh + 2;
    /* the page row */
    p = xu_cpy(xu_sq[1], TU_PAGE);
    xu_num(xu_cat(xu_num(p, xu_spage + 1), TU_OF), pages);
    k = compact ? 72 : 128;
    i = (cx + cw / 2) & ~7;                     /* the row's middle, on the grid */
    xu_cg = G_TABS; xu_add(K_BTN, A_PPREV, 0, i - 72 - k, yy, k - 6, bh, TU_PREVPAGE, F_FOC | (xu_spage ? 0 : F_DIS));
    /* COMPACT has no status line to say why the cards are bare: the page
     * row says it instead (qa3-13); the arrows and names still show the page */
    if (compact && xu_thumb_off) xu_add(K_LABEL, A_NONE, XT_C_WHITE, i - 72, yy, 144, bh, TU_NOPICSC, F_CENTRE);
    else xu_add(K_LABEL, A_NONE, XT_C_WHITE, i - 64, yy, 128, bh, xu_sq[1], F_CENTRE);
    xu_cg = G_TABS; xu_add(K_BTN, A_PNEXT, 0, i + 72, yy, k - 6, bh, TU_NEXTPAGE,
        F_FOC | (xu_spage + 1 < pages ? 0 : F_DIS));
    yy += bh + (compact ? 3 : 8);
    /* the radio, Back and Use This */
    by = compact ? yy : cy + ch - bh - 12 - (xt_lr[XT_LR_STAT][3] ? 0 : 0);
    if (!compact) {
        xu_add(K_PANEL, A_NONE, 0, cx + 14, by - 6, cw / 2 - 24, bh + 12, 0, 0);
        xu_radio_build(cx + 24, by, cw / 2 - 44, bh, 0);
    } else xu_radio_build(cx + 10, by, cw / 2 - 20, bh, 0);   /* one row with Back and Use */
    /* Back and Use This: right-aligned slots on the grid */
    i = (cx + cw - (compact ? 10 : 24)) & ~7;
    k = compact ? ((cw / 2 - 16) / 2) & ~7 : 168;
    xu_cg = G_BTNS; xu_add(K_IBTN, A_BACK, XT_S_UNDO, i - k - (compact ? k : 112), by,
        (compact ? k : 112) - 6, bh, TU_BACK, F_FOC);
    xu_cg = G_BTNS; xu_add(K_IBTN, A_USE, XT_S_TREEIC, i - k, by,
        k - 6, bh, xu_scr == XU_S_SPACE ? TU_USESPACE : TU_USETREE, F_FOC | F_PRIM);
}

/* the status line of a full-screen panel */
static void xu_scr_status(void)
{
    int i, a;
    char *p;
    if (xt_lr[XT_LR_STAT][3] <= 0) return;
    if (xu_scr == XU_S_WELCOME) p = (char *)xu_msg;
    else {
        a = xu_spage * xu_cpp_sel + 1;
        p = xu_cpy(xu_sq[0], xu_scr == XU_S_SPACE ? TU_SPACES : TU_TREES);
        p = xu_num(xu_cat(xu_num(p, a), TU_DASHN), a + xu_cpp_sel - 1);
        xu_cat(p, TU_OF16);
        p = xu_sq[0];
        if (xu_thumb_off) p = (char *)TU_NOPICS;     /* the program disk was declined (qa3-04) */
    }
#ifdef XU_WDEBUG
    p = xu_wdb;
#endif
    xu_cf = xu_fsm; xu_add(K_TEXTBAR, A_NONE, XT_C_BLACK, xt_lr[XT_LR_STAT][0], xt_lr[XT_LR_STAT][1],
        xt_lr[XT_LR_STAT][2] - 16, xt_lr[XT_LR_STAT][3], p, 0);
}

void xu_scr_build(void)
{
    int cx, cy, cw, ch;
    cx = xt_lr[XT_LR_CONT][0]; cy = xt_lr[XT_LR_CONT][1];
    cw = xt_lr[XT_LR_CONT][2]; ch = xt_lr[XT_LR_CONT][3] - xt_lr[XT_LR_STAT][3];
    xu_ri = -1; xu_mi = -1; xu_rclear = 0;
    xu_add(K_FILL, A_NONE, XT_C_NAVY, cx, cy, cw, ch, 0, 0);
    if (xu_scr == XU_S_WELCOME) xu_welcome(cx, cy, cw, ch);
    else xu_selector(cx, cy, cw, ch);
    xu_scr_status();
}

/* ---- flows ---------------------------------------------------------------- */
void xu_go(int scr)
{
    if (scr == xu_scr) return;
    if (xu_scr == XU_S_EDIT) { xu_ed_drop(); if (xu_kcur) { xu_ed_cursor_dirty(); xu_kcur = 0; } }
    xu_scr = scr;
    xu_fa = A_NONE;
    if (scr == XU_S_WELCOME) { xu_fa = A_NEW; xu_fn = 0; }
    if (scr == XU_S_SPACE || scr == XU_S_TREE) {
        xu_cpp_sel = xu_lay == XT_LAY_FULL ? 8 : 4;      /* as the selector lays out (qa2-23: MID is 4 a page) */
        xu_spage = (xu_sel_id() - 1) / xu_cpp_sel;
        xu_fa = A_CARD; xu_fn = (xu_sel_id() - 1) % xu_cpp_sel;
    }
    if (scr == XU_S_EDIT) { xu_fa = A_CELL; xu_fn = 0; }
    if (scr == XU_S_CELEB) { xu_fa = A_BACK; xu_fn = 0; }
    xu_msg = TU_EMPTY;
    if (scr == XU_S_EDIT) xu_say(TU_EDITHINT);
}

/* New Scene: the space, then the tree, then a bare editor */
void xu_new_scene(void)
{
    xu_chg = 0;
    xu_back = xt_room ? XU_S_EDIT : XU_S_WELCOME;
    if (xt_room) { xu_selroom = xt_room; xu_seltree = xt_tree; }
    xu_go(XU_S_SPACE);
}

static void xu_change(int scr)
{
    xu_chg = 1;
    xu_back = XU_S_EDIT;
    xu_selroom = xt_room; xu_seltree = xt_tree;
    xu_go(scr);
}

/* the scene began (a new one, or one loaded): the editor, clean */
static void xu_begin(const char *msg)
{
    xu_ed_drop();
    xt_select(-1);
    xt_fx_reset();
    xu_tab = XU_TAB_TREE; xu_ppage = 0;
    xu_go(XU_S_EDIT);
    xu_say(msg);
}

/* a stage's counts as "N of M" into xu_sq[1]; the question's second line */
static void xu_stage_line(const char *head, const char *tail)
{
    char *p;
    p = xu_num(xu_cpy(xu_sq[1], head), xt_stage_removed());
    p = xu_num(xu_cat(p, TU_OF), xt_stage_total());
    xu_cat(p, tail);
}

/* A new scene has started: no slot's yet, named after its room */
static void xu_start_done(const char *msg)
{
    xt_start_part = 0;
    xt_cur_slot = 255;
#ifdef XT_SW_MISSING
    ovl_xt_sw_done();                   /* the player moved on: a held hand-off goes (qa2-17) */
#endif
    xu_cpy(xu_sb, XU_CAT(XU_CAT_CITY + xt_room));
    xt_name_set(xu_sb);
    xt_scene_mark_saved();
    xu_begin(msg);
}

/* Ask for the pending work (xu_pend): it runs from the next wake, on the
 * wake's shallow stack, never from inside the click or key that asked -
 * a room or tree load reached 416 of the UI task's 512 bytes from there
 * (DECISIONS, the stack ruling). Input waits until it has run. */
void xu_run_pend(void)
{
    xu_pend_go = 1;
    xt_kick();
}

/* Run the work an insert-disk dialog may retry (from xt_wake only); r is
 * the answer of the load xt_wake already ran for P_START/TREE/ROOM/SLOT. */
void xu_do_pend(int r)
{
    int p;
    p = xu_pend;
    xu_pend = P_NONE;
    switch (p) {
    case P_START:
        if (r == XT_R_NOMEDIA || r == XT_R_BADMETA) { xu_pend = P_START; xu_disk(xp_err); return; }
        if (r) { xu_say(xu_reason(r)); return; }
        xu_start_done(TU_NEWHINT);
        return;
    case P_STAGET:
    case P_STAGER:                      /* the selector's choice, staged in the wake */
        if (r) {
            xt_stage_cancel();
            if (r == XT_R_NOMEDIA || r == XT_R_BADMETA) { xu_pend = p; xu_disk(xp_err); }
            else xu_say(xu_reason(r));
            return;
        }
        xu_pmode = 0;
        /* ask whenever something is placed there, so a reset is always on
         * offer; a bare tree or room has nothing to ask (DECISIONS qa1-06) */
        if (!xt_stage_total()) {
            xu_pend = p == P_STAGET ? P_TREE : P_ROOM;
            xu_run_pend();
            return;
        }
        xu_stage_line(TU_STAGEHEAD, p == P_STAGET ? TU_STAGETREE : TU_STAGEROOM);
        xu_ask(p == P_STAGET ? Q_TREE : Q_ROOM, p == P_STAGET ? TU_Q_TREE1 : TU_Q_ROOM1, xu_sq[1]);
        return;
    case P_TREE:
    case P_ROOM:
        if (r == XT_R_NOMEDIA || r == XT_R_BADMETA) { xu_pend = p; xu_disk(xp_err); return; }
        xt_fx_reset();
        xt_select(-1);
        xu_go(XU_S_EDIT);
        xu_ed_after(r, p == P_TREE ? TU_TREECHANGED : TU_ROOMCHANGED);
        return;
    case P_SLOT:
        if (r == XT_F_SCENE) { xu_pend = P_SLOT; xu_disk(xp_err); return; }
        if (r == XT_F_NEEDPROG) { xu_pend = P_SLOT; xu_needprog(-1); return; }  /* Retry loads again */
        if (r != XT_F_OK) { xu_fmsg(r); return; }
        xt_cfg[XT_CFG_SLOT] = (XTByte)xu_parg;
#ifdef XT_SW_MISSING
        ovl_xt_sw_done();               /* the player moved on: a held hand-off goes (qa2-17) */
#endif
        xu_begin(TU_LOADED);
        return;
    case P_UNDO: xu_ed_act(A_UNDO, 0); return;
    case P_REDO: xu_ed_act(A_REDO, 0); return;
    case P_BANK:
        if (xt_bank_open() != 0) { xu_pend = P_BANK; xu_disk(XP_E_MISSING); return; }
        xt_def_flush();
        return;
#ifdef XT_SW_MISSING
    case P_SWAP:                        /* the colour CGA program's scene (14.5) */
        if (xu_scr != XU_S_WELCOME || (xu_dlg && xu_dlg != XU_D_DISK)) return;  /* the player moved on */
        r = xt_swap_arg() ? xt_swap_take() : XT_F_EMPTY;
        if (r == XT_F_OK) { xu_begin(TU_SWAPBACK); return; }
        /* the giver still holds its memory: ask again in a second, thrice */
        if (r == XT_F_SCENE && xp_err == XP_E_NOMEM && ++xu_swap_tries < 4) { xu_swap_wait = XU_SWAP_TICKS; return; }
        if (r == XT_F_SCENE) { xu_pend = P_SWAP; xu_disk(xp_err); return; }
        xu_say(TU_WELCOMEHINT);
        if (r != XT_F_EMPTY) xu_fmsg(r);
        return;
#endif
    }
}

/* Use This Space / Use This Tree */
void xu_sel_use(void)
{
    int r, tree;
    tree = xu_scr == XU_S_TREE;
    if (!xu_chg) {
        if (!tree) { xu_go(XU_S_TREE); return; }
        xt_start_part = 0;              /* a new start, not a Retry of one */
        xu_pend = P_START;
        xu_run_pend();
        return;
    }
    if ((tree ? xu_seltree : xu_selroom) == (tree ? xt_tree : xt_room)) { xu_go(XU_S_EDIT); return; }
    /* the stage reads the new meta off its disk: from the wake, where an
     * insert-disk dialog's Retry finds it again (qa3-02) */
    xu_pend = tree ? P_STAGET : P_STAGER;
    xu_run_pend();
}

/* Cancel at an insert-disk dialog (or a memory refusal): xu_pend is
 * dropped and whatever it had half done is settled - a new scene that has
 * one of its two loads keeps it (DECISIONS qa2-08), any other change puts
 * the art back to what the scene names. What to tell the player. */
const char *xu_pend_cancel(void)
{
    int p, part;
    p = xu_pend;
    xu_pend = P_NONE;
    if (p == P_TREE || p == P_ROOM || p == P_STAGET || p == P_STAGER) xt_stage_cancel();
    part = p == P_START ? xt_start_part : 0;
    xt_start_part = 0;
    if (part && xt_room && xt_tree) {
        xu_start_done(part & 1 ? TU_TREENOT : TU_SPACENOT);
        return part & 1 ? TU_TREENOT : TU_SPACENOT;
    }
    if (part) {                         /* the very first scene: the other half is still owed */
        xu_go(part & 1 ? XU_S_TREE : XU_S_SPACE);
        return part & 1 ? TU_TREENOT : TU_SPACENOT;
    }
    xt_art_sync();
    return TU_KEPT;
}

/* the selector's Back */
static void xu_sel_back(void)
{
    if (xu_scr == XU_S_TREE && !xu_chg) { xu_go(XU_S_SPACE); return; }
    xu_go(xu_back);
}

/* Continue: the last slot, or the first that loads */
static void xu_continue(void)
{
    int k, s;
#ifdef XT_SW_MISSING
    if (xt_sw_seg) { xu_pend = P_SWAP; xu_run_pend(); return; }   /* the held hand-off first */
#endif
    s = xt_cfg[XT_CFG_SLOT];
    if (s < XT_SLOTS && xt_dir_st[s] == XT_SLOT_BAD) { xu_ask(Q_DAMAGED, TU_Q_DMG1, TU_Q_DMG2); return; }
    if (s >= XT_SLOTS || xt_dir_st[s] != XT_SLOT_USED)
        for (s = 0, k = 0; k < XT_SLOTS; k++) if (xt_dir_st[k] == XT_SLOT_USED) { s = k; break; }
    xu_parg = s;
    xu_pend = P_SLOT;
    xu_run_pend();
}

/* the actions of Welcome, the selectors and the radio */
void xu_scr_act(int a, int n)
{
    int id;
    switch (a) {
    case A_NEW:
        if (xu_scr == XU_S_EDIT && xt_scene_dirty()) { xu_then = T_NEW; xu_ask(Q_UNSAVED, TU_Q_UNS1, TU_Q_UNS2); return; }
        xu_new_scene();
        return;
    case A_CONT: xu_continue(); return;
    case A_LOAD:
        if (xu_scr == XU_S_EDIT && xt_scene_dirty()) { xu_then = T_LOAD; xu_ask(Q_UNSAVED, TU_Q_UNS1, TU_Q_UNS2); return; }
        xu_open(XU_D_LOAD);
        return;
    case A_SETT: xu_open(XU_D_SET); return;
    case A_HELP: xu_hpage = 0; xu_htop = 0; xu_open(XU_D_HELP); return;
    case A_QUIT:
        if (xt_room && xt_scene_dirty() && !xt_readonly) { xu_then = T_QUIT; xu_ask(Q_UNSAVED, TU_Q_UNS1, TU_Q_UNS2); return; }
        xu_quit();
        return;
    case A_CARD:
        id = xu_spage * xu_cpp_sel + n + 1;
        if (id == xu_sel_id()) { xu_sel_use(); return; }    /* a second click, or Enter, uses it */
        if (xu_scr == XU_S_SPACE) xu_selroom = id; else xu_seltree = id;
        xu_au_sfx(XU_SFX_CLICK);
        xu_say(xu_scr == XU_S_SPACE ? XU_CAT(XU_CAT_LABEL + id) : XU_CAT(XU_CAT_TREE + id));
        return;
    case A_PPREV: if (xu_spage) { xu_spage--; xu_au_sfx(XU_SFX_PAGE); } return;
    case A_PNEXT: if ((xu_spage + 1) * xu_cpp_sel < 16) { xu_spage++; xu_au_sfx(XU_SFX_PAGE); } return;
    case A_BACK: xu_sel_back(); return;
    case A_USE: xu_sel_use(); return;
    case A_RPREV: xu_au_skip(-1); return;
    case A_RNEXT: xu_au_skip(1); return;
    case A_RPLAY: xu_au_toggle(); return;
    }
}

/* the selectors' keys: arrows walk the cards (and page at the edges),
 * PgUp / PgDn page, Enter uses, Esc goes back */
int xu_scr_key(int ascii, int scan)
{
    int id, cur, cpp;
    if (xu_scr == XU_S_WELCOME) return 0;
    cpp = xu_cpp_sel;
    if (ascii == 27) { xu_sel_back(); return 1; }
    cur = xu_find(xu_fa, xu_fn);
    if (ascii || cur < 0 || xu_wa[cur] != A_CARD) {
        if (!ascii && (scan == 0x49 || scan == 0x51)) { xu_scr_act(scan == 0x49 ? A_PPREV : A_PNEXT, 0); return 1; }
        return 0;
    }
    id = xu_sel_id();
    switch (scan) {
    case 0x4B: id--; break;
    case 0x4D: id++; break;
    case 0x48: id -= 4; break;
    case 0x50: id += 4; break;
    case 0x49: id -= cpp; break;
    case 0x51: id += cpp; break;
    default: return 0;
    }
    if (id < 1 || id > 16) return 1;
    if (xu_scr == XU_S_SPACE) xu_selroom = id; else xu_seltree = id;
    xu_spage = (id - 1) / cpp;
    xu_fa = A_CARD; xu_fn = (id - 1) % cpp;
    xu_say(xu_scr == XU_S_SPACE ? XU_CAT(XU_CAT_LABEL + id) : XU_CAT(XU_CAT_TREE + id));
    return 1;
}
