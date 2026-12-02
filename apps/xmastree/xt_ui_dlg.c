/* xt_ui_dlg.c - the dialogs: Save and Load (four slots, name entry,
 * replace), Settings, Help (keys, how to, credits), questions (clear,
 * change tree / room, unsaved changes, damaged scene), insert-disk and
 * messages (XMASTREE-SPEC 8.2, 10, 11; brief US-01, US-07, US-08, US-10).
 * UI lane; every function an ovl_.
 *
 * A dialog is more widgets after the screen's, on a panel centred in the
 * content box; while one is open only its widgets take clicks and focus,
 * and the screen's widgets wholly under its panel are not drawn. */

int xu_qkind, xu_then, xu_pend, xu_pmode, xu_parg, xu_pid;
int xu_dslot, xu_hpage, xu_htop, xu_nlen;
char xu_name[16];
static char xu_dq[2][64];       /* the question's two lines */
static int xu_dcode;            /* the insert-disk dialog's XP_E_* */
static int xu_hlines;           /* help lines that fit */
static int xu_dw[4];            /* the panel: x y w h */

/* the settings as Settings opened: closing it writes SYSTEM.CFG only when
 * they changed - a dialog that touches no disk never pauses the radio (qa3-09) */
static XTByte xu_cfg0[XT_CFG_LEN];

void xu_open(int dlg)
{
    int k;
    if (dlg == XU_D_SET) { xu_au_store(); os88_memcpy(xu_cfg0, xt_cfg, XT_CFG_LEN); }
    xu_dlg = dlg;
    xu_fa = A_NONE;
    xu_ed_drop();
    xu_drag = -1;
    if (dlg == XU_D_SAVE || dlg == XU_D_LOAD) {
        xu_dslot = xt_cur_slot < XT_SLOTS ? xt_cur_slot : 0;
        if (dlg == XU_D_SAVE && xt_cur_slot >= XT_SLOTS)
            for (k = XT_SLOTS - 1; k >= 0; k--) if (xt_dir_st[k] == XT_SLOT_EMPTY) xu_dslot = k;
        if (dlg == XU_D_LOAD) {
            if (xt_cfg[XT_CFG_SLOT] < XT_SLOTS) xu_dslot = xt_cfg[XT_CFG_SLOT];
            if (xt_dir_st[xu_dslot] != XT_SLOT_USED)
                for (k = XT_SLOTS - 1; k >= 0; k--) if (xt_dir_st[k] == XT_SLOT_USED) xu_dslot = k;
        }
        xu_fa = A_SLOT; xu_fn = xu_dslot;
        if (dlg == XU_D_SAVE) {
            xu_cpy(xu_name, xt_name[0] ? xt_name : XU_CAT(XU_CAT_CITY + xt_room));
            xu_name[15] = 0;
            for (xu_nlen = 0; xu_name[xu_nlen]; xu_nlen++) ;
            xu_fa = A_FIELD; xu_fn = 0;
        }
    }
    if (dlg == XU_D_ASK || dlg == XU_D_DISK) { xu_fa = A_ANS; xu_fn = 0; }
}

void xu_close_dlg(void)
{
    int k;
    if (xu_dlg == XU_D_SET) {
        xu_au_store();
        for (k = 0; k < XT_CFG_LEN && xu_cfg0[k] == xt_cfg[k]; k++) ;
        if (k < XT_CFG_LEN) xt_files_cfg_save();
    }
    xu_dlg = XU_D_NONE;
    xu_fa = A_NONE;
    if (xu_scr == XU_S_EDIT) { xu_fa = A_CELL; xu_fn = 0; }
}

/* a question (Q_*): two lines; their text is copied */
void xu_ask(int kind, const char *l1, const char *l2)
{
    xu_qkind = kind;
    xu_cpy(xu_dq[0], l1);
    xu_cpy(xu_dq[1], l2);
    xu_open(XU_D_ASK);
}

/* a file result as a message (XT_F_*): nothing for OK and EMPTY */
void xu_fmsg(int f)
{
    if (f == XT_F_OK) return;
    if (f == XT_F_EMPTY) { xu_say(TU_SLOTEMPTY); return; }
    if (f < XT_F_EMPTY || f > XT_F_SCENE) f = XT_F_IO;
    xu_ask(Q_MSG, TU_F_HEAD, TU_F1 + (f - XT_F_NOMEDIA));
}

/* the insert-disk dialog: what is missing, in plain words, and the file */
void xu_disk(int code)
{
    char *p;
    const char *msg;
    int pk;
    if (code == XP_E_NOMEM) {           /* not a disk problem: its own message, one OK (qa1-02) */
        msg = xu_pend_cancel();
        xu_ask(Q_MSG, TU_DK4, msg);
        return;
    }
    xu_dcode = code;
    pk = xp_err_pack;
    if (pk < 0 || pk >= XP_NPACKS) pk = 0;
    p = xu_cpy(xu_dq[1], XU_CAT(XU_CAT_DISK + pk));
    p = xu_cat(p, TU_PAREN1);
    p = xu_cat(p, xp_pack_file(pk));
    xu_cat(p, TU_PAREN2);
    if (code < XP_E_MISSING || code > XP_E_NODISK) code = XP_E_MISSING;
    xu_cpy(xu_dq[0], TU_DK1 + (code - XP_E_MISSING));
    xu_open(XU_D_DISK);
}

/* The program disk is out (XT_F_NEEDPROG: scene's saves and loads, the
 * selectors' pictures): ask for it by name. `what` is the slot a save
 * retries, -1 a load (xu_pend retries it), -2 the pictures, -3 the
 * Colour CGA Screen hand-off. */
#define XU_DC_PROG 99                   /* xu_dcode: the program disk */
static int xu_npwhat;
void xu_needprog(int what)
{
    xu_npwhat = what;
    xu_dcode = XU_DC_PROG;
    xu_cpy(xu_dq[0], TU_NEEDPROG1);
    xu_cpy(xu_dq[1], TU_NEEDPROG2);
    xu_open(XU_D_DISK);
}

/* the selector closed: a pictures prompt still up goes with it (qa2-15) */
void xu_np_drop(void)
{
    if (xu_dlg == XU_D_DISK && xu_dcode == XU_DC_PROG && xu_npwhat == -2) xu_close_dlg();
}

/* ---- drawing a slot row ----------------------------------------------- */
void xu_dlg_slot(int i)
{
    int x, y, w, h, n, st, f, ink, fh, cw;
    static char buf[64];
    char *p;
    x = xu_wx[i]; y = xu_wy[i]; w = xu_ww[i]; h = xu_wh[i];
    n = xu_wn[i]; st = xt_dir_st[n]; f = xu_wf[i];
    ink = (f & F_ON) ? XT_C_GOLD : (xt_bpp < 4 ? XT_C_WHITE : 7);
    if (xu_plain) { bx_fill(x, y, x + w - 1, y + h - 1, XT_C_BLACK); bx_fill(x + 1, y + 1, x + w - 2, y + h - 2, ink); }
    else gk_box(x, y, w, h, GK_RAISED | GK_ROUND, ink);
    ink = (f & F_DIS) ? XT_C_DGREY : XT_C_BLACK;
    fh = bx_fonth(xu_wfo[i]);
    buf[0] = (char)('1' + n); buf[1] = 0;
    gk_textbox(x + 4, y, 16, h, buf, ink, xu_fbig, GK_CENTRE);
    cw = (w - 28) / 2;
    if (st == XT_SLOT_USED) p = xt_dir_name[n][0] ? xt_dir_name[n] : (char *)TU_UNNAMED;
    else p = (char *)(TU_ST_EMPTY + (st > 3 ? 0 : st));
    gk_textbox(x + 24, y, cw, h, p, ink, xu_wfo[i], GK_LEFT | GK_FIT);
    if (st != XT_SLOT_USED) return;
    p = xu_cat(xu_cpy(buf, XU_CAT(XU_CAT_CITY + xt_dir_room[n])), TU_COMMA);
    p = xu_cat(p, XU_CAT(XU_CAT_TREE + xt_dir_tree[n]));
    xu_cat(xu_num(xu_cat(p, TU_DASH), xt_dir_items[n]), TU_ITEMSW);
    gk_textbox(x + 24 + cw, y, w - 28 - cw, h, buf, ink, xu_fsm, GK_RIGHT | GK_FIT);
    (void)fh;
}

/* ---- builders --------------------------------------------------------- */
static int xu_dpanel(int w, int h, const char *title)
{
    int cx, cy, cw, ch, i, fb;
    cx = xt_lr[XT_LR_CONT][0]; cy = xt_lr[XT_LR_CONT][1];
    cw = xt_lr[XT_LR_CONT][2]; ch = xt_lr[XT_LR_CONT][3];
    if (w > cw - 8) w = cw - 8;
    if (h > ch - 4) h = ch - 4;
    xu_dw[0] = (cx + (cw - w) / 2) & ~7;   /* on the byte grid: its rows are */
    xu_dw[1] = cy + (ch - h) / 2; xu_dw[2] = w; xu_dw[3] = h;
    xu_add(K_PANEL, A_NONE, 0, xu_dw[0], xu_dw[1], w, h, 0, 0);
    fb = bx_fonth(xu_fbig);
    xu_cf = xu_fbig; xu_add(K_LABEL, A_NONE, XT_C_GOLD, xu_dw[0] + 6, xu_dw[1] + 5, w - 12, fb, title, F_CENTRE);
    return xu_dw[1] + 8 + fb;
}

/* a row of n buttons, centred at y; labels consecutive from `first` */
static void xu_dbuttons(int y, int n, const char *first, int act, int bh)
{
    int k, bw, x, w;
    w = xu_dw[2] - 20;
    if (w > n * 160) w = n * 160;
    bw = xu_row(xu_dw[0] + (xu_dw[2] - w) / 2, w, n);  /* a byte-column slot each */
    x = xu_rx;
    for (k = 0; k < n; k++) {
        xu_cg = G_BTNS; xu_add(K_BTN, act, k, x + k * bw, y, bw - 6, bh, first + k,
            F_FOC | (k == 0 ? F_PRIM : 0));
    }
}

static int xu_bh(void) { return bx_fonth(xu_fbody) + (xu_lay == XT_LAY_COMPACT ? 4 : 10); }

static void xu_ask_build(void)
{
    int y, fh, n, i, bh, w;
    static const unsigned char nb[7] = {1, 2, 3, 3, 3, 2, 3};
    fh = bx_fonth(xu_fbody);
    bh = xu_bh();
    w = xu_lay == XT_LAY_FULL ? 460 : 420;
    y = xu_dpanel(w, bx_fonth(xu_fbig) + 3 * fh + bh + 30,
        xu_dlg == XU_D_DISK ? TU_DISKTITLE : TU_QT0 + xu_qkind);
    i = xu_add(K_LABEL, A_NONE, XT_C_WHITE, xu_dw[0] + 10, y + 2, xu_dw[2] - 20, fh, xu_dq[0], F_CENTRE);
    i = xu_add(K_LABEL, A_NONE, XT_C_WHITE, xu_dw[0] + 10, y + 4 + fh, xu_dw[2] - 20, fh, xu_dq[1], F_CENTRE);
    (void)i;
    y = xu_dw[1] + xu_dw[3] - bh - 8;
    if (xu_dlg == XU_D_DISK) {
        n = xu_dcode == XP_E_NOMEM ? 1 : 2;
        xu_dbuttons(y, n, n == 1 ? TU_QB0 : TU_RETRY, A_ANS, bh);
        return;
    }
    n = nb[xu_qkind];
    xu_dbuttons(y, n, TU_QB0 + xu_qkind * 3, A_ANS, bh);
}

static void xu_slots_build(void)
{
    int y, rh, k, i, f, save, fh, bh;
    save = xu_dlg == XU_D_SAVE;
    fh = bx_fonth(xu_fbody);
    rh = fh + (xu_lay == XT_LAY_COMPACT ? 3 : 10);
    bh = xu_bh();
    y = xu_dpanel(xu_lay == XT_LAY_FULL ? 480 : 440,
        bx_fonth(xu_fbig) + 4 * (rh + 3) + (save ? rh + 6 : 0) + bh + 28,
        save ? TU_SAVETITLE : TU_LOADTITLE);
    for (k = 0; k < XT_SLOTS; k++) {
        f = F_FOC | (k == xu_dslot ? F_ON : 0);
        if (!save && xt_dir_st[k] != XT_SLOT_USED) f |= F_DIS;
        xu_xk = xt_dir_st[k] * 7 + xt_dir_items[k] * 3 + xt_dir_room[k] + xt_dir_tree[k] * 17
            + xu_strkey(xt_dir_name[k]);
        xu_cg = G_LIST; xu_add(K_SLOT, A_SLOT, k, xu_dw[0] + 10, y, xu_dw[2] - 20, rh, 0, f);
        y += rh + 3;
    }
    if (save) {
        i = xu_add(K_LABEL, A_NONE, XT_C_WHITE, xu_dw[0] + 10, y + 2, 78, rh, TU_NAMEL, 0);
        xu_cg = G_FLD; xu_add(K_FIELD, A_FIELD, 0, xu_dw[0] + 96, y + 2, xu_dw[2] - 106, rh, xu_name, F_FOC);
    }
    y = xu_dw[1] + xu_dw[3] - bh - 8;
    i = xu_dw[0] + (xu_dw[2] / 2 & ~7);     /* the middle, on the grid */
    xu_cg = G_BTNS; xu_add(K_BTN, A_OK, 0, i - 128, y, 114, bh, save ? TU_SAVE : TU_LOADB,
        F_FOC | F_PRIM | ((!save && xt_dir_st[xu_dslot] != XT_SLOT_USED) || (save && !xu_nlen) ? F_DIS : 0));
    xu_cg = G_BTNS; xu_add(K_BTN, A_CANCEL, 0, i + 8, y, 114, bh, TU_CANCEL, F_FOC);
}

/* Settings: rows of choices. Row r's values are consecutive labels from
 * TU_SR<r>; value v of the row is the setting xu_set_val(r, v). */
static const unsigned char xu_set_n[7] = {5, 2, 2, 2, 2, 4, 2};
static int xu_set_now(int r)
{
    static const unsigned char route_of[5] = {0, 3, 2, 4, 1};   /* Auto FM Speaker MIDI Off */
    int v, k;
    switch (r) {
    case 0:
        v = xt_cfg[XT_CFG_ROUTE];
        for (k = 0; k < 5; k++) if (route_of[k] == v) return k;
        return 0;
    case 1: return xt_cfg[XT_CFG_MUSIC] ? 0 : 1;
    case 2: return xt_cfg[XT_CFG_EFFECTS] ? 0 : 1;
    case 3: return xt_cfg[XT_CFG_REPEAT] ? 0 : 1;
    case 4: return xt_cfg[XT_CFG_SHUFFLE] ? 0 : 1;
    case 6: return xt_cfg[XT_CFG_MIDIMAP] ? 1 : 0;
    }
    return xt_cfg[XT_CFG_QUALITY];
}

static void xu_set_apply(int r, int v)
{
    static const unsigned char route_of[5] = {0, 3, 2, 4, 1};
    switch (r) {
    case 0: xt_cfg[XT_CFG_ROUTE] = route_of[v]; break;
    case 1: xt_cfg[XT_CFG_MUSIC] = (XTByte)!v; break;
    case 2: xt_cfg[XT_CFG_EFFECTS] = (XTByte)!v; break;
    case 3: xt_cfg[XT_CFG_REPEAT] = (XTByte)!v; break;
    case 4: xt_cfg[XT_CFG_SHUFFLE] = (XTByte)!v; break;
    case 5: xt_cfg[XT_CFG_QUALITY] = (XTByte)v; xt_quality = v; xt_fx_reset(); return;
    case 6: xt_cfg[XT_CFG_MIDIMAP] = (XTByte)v; break;
    }
    xu_au_apply();
}

static void xu_set_build(void)
{
    static const unsigned char route_of[5] = {0, 3, 2, 4, 1};
    int y, rh, r, v, i, lw, bw, f, n, x, fs, bh, st, c, lx;
    /* COMPACT (qa1-04: every row readable and the way out on the glass in
     * a 200-line window): the four on/off rows go two to a line, so five
     * lines of 17 px hold buttons tall enough for the kit's rings round a
     * TEXT08 label; no route line (the radio says it) */
    c = xu_lay == XT_LAY_COMPACT;
    rh = bx_fonth(xu_fbody) + (c ? 9 : 8);
    st = rh + 2;
    bh = xu_bh();
    y = xu_dpanel(c ? 480 : 520,        /* MID too: "Speaker" fits its button */
        bx_fonth(xu_fbig) + (c ? 5 : 8) * st + bh + (c ? 22 : 30), TU_SETTITLE);
    fs = xu_lay == XT_LAY_FULL ? xu_fsm : XT_F_TEXT08;
    for (r = 0; r < 7; r++) {
        lx = xu_dw[0] + 10; lw = c ? 110 : xu_lay == XT_LAY_FULL ? 150 : 120;
        i = xu_dw[2] - lw - 24;
        if (c && r >= 1 && r <= 4) {    /* COMPACT: half a line each */
            lx += ((r - 1) & 1) * (xu_dw[2] / 2 & ~7);
            lw = 86; i = xu_dw[2] / 2 - 110;
        }
        xu_add(K_LABEL, A_NONE, XT_C_WHITE, lx, y, lw, rh, TU_SR0 + r, 0);
        n = xu_set_n[r];
        bw = xu_row(lx + 4 + lw, i, n);
        x = xu_rx;
        for (v = 0; v < n; v++) {
            f = F_FOC | (xu_set_now(r) == v ? F_ON : 0);
            if (r == 0 && !xu_au_avail(route_of[v])) f |= F_DIS;
            if (r == 6 && !xu_au_avail(XA_R_MIDI)) f |= F_DIS;
            if (xt_readonly && r != 5) f |= F_DIS;
            xu_cg = (G_OPT0 + r); xu_cf = fs; xu_add(K_BTN, A_OPT, r * 8 + v, x + v * bw, y, bw - 5, rh - 2, TU_SV0 + r * 5 + v, f | 0);
        }
        if (!c || (r != 1 && r != 3)) y += st;
    }
    if (!c) xu_add(K_LABEL, A_NONE, XT_C_GOLD, xu_dw[0] + 10, y + 1, xu_dw[2] - 20, rh, xu_au_route(), F_CENTRE);
    y = xu_dw[1] + xu_dw[3] - bh - (c ? 4 : 8);
    xu_cg = G_BTNS; xu_add(K_BTN, A_OK, 0, xu_dw[0] + (xu_dw[2] / 2 & ~7) - 64, y, 120, bh, TU_DONE, F_FOC | F_PRIM);
}

/* Help: Keys / How to / Credits; lines from the help record, the credits
 * page followed by each track's title and credit (the audio lane's) */
static int xu_help_n(void)
{
    if (xu_hpage == 0) return TH_KEYS_N;
    if (xu_hpage == 1) return TH_HOWTO_N;
    return TH_CREDITS_N + 2 * xu_au_ntracks();
}

static const char *xu_help_line(int k, int *colour)
{
    *colour = XT_C_WHITE;
    if (xu_hpage == 0) return XT_T(TH_KEYS + k);
    if (xu_hpage == 1) return XT_T(TH_HOWTO + k);
    if (k < TH_CREDITS_N) return XT_T(TH_CREDITS + k);
    k -= TH_CREDITS_N;
    if (!(k & 1)) { *colour = XT_C_GOLD; return xu_au_title(k >> 1); }
    return xu_au_credit(k >> 1);
}

static void xu_help_build(void)
{
    int y, k, i, lh, tw, n, bh, top;
    static int colour;
    const char *s;
    bh = xu_bh();
    lh = bx_fonth(xu_fsm) + 1;
    y = xu_dpanel(1000, 1000, TU_HELPTITLE);
    tw = xu_row(xu_dw[0] + 8, xu_dw[2] - 16, 3);
    for (k = 0; k < 3; k++) {
        xu_cg = G_TABS; xu_add(K_TAB, A_HPAGE, k, xu_rx + k * tw, y, tw - 2, bx_fonth(xu_fbody) + 6, TU_HP0 + k,
            F_FOC | (xu_hpage == k ? F_ON : 0));
    }
    y += bx_fonth(xu_fbody) + 10;
    xu_hlines = (xu_dw[1] + xu_dw[3] - bh - 14 - y) / lh;
    n = xu_help_n();
    if (xu_htop > n - xu_hlines) xu_htop = n - xu_hlines;
    if (xu_htop < 0) xu_htop = 0;
    top = xu_htop;
    for (k = 0; k < xu_hlines && top + k < n; k++) {
        s = xu_help_line(top + k, &colour);
        xu_cf = xu_fsm; xu_add(K_COLS, A_NONE, colour, xu_dw[0] + 14, y + k * lh, xu_dw[2] - 28, lh, s, 0);
    }
    y = xu_dw[1] + xu_dw[3] - bh - 8;
    xu_cg = G_BTNS; xu_add(K_BTN, A_HPREV, 0, xu_dw[0] + 16, y, 86, bh, TU_UP, F_FOC | (xu_htop ? 0 : F_DIS));
    xu_cg = G_BTNS; xu_add(K_BTN, A_HNEXT, 0, xu_dw[0] + 112, y, 86, bh, TU_DOWN, F_FOC | (xu_htop + xu_hlines < n ? 0 : F_DIS));
    xu_cg = G_BTNS; xu_add(K_BTN, A_OK, 0, xu_dw[0] + ((xu_dw[2] - 136) & ~7), y, 120, bh, TU_CLOSE, F_FOC | F_PRIM);
}

void xu_dlg_build(void)
{
    switch (xu_dlg) {
    case XU_D_SAVE: case XU_D_LOAD: xu_slots_build(); return;
    case XU_D_SET: xu_set_build(); return;
    case XU_D_HELP: xu_help_build(); return;
    }
    xu_ask_build();
}

/* ---- actions ------------------------------------------------------------- */
/* Save the live scene in `slot` under xu_name: 1 saved */
int xu_save_to(int slot)
{
    int r;
    char *p;
    if (xt_readonly) { xu_ask(Q_MSG, TU_F_HEAD, TU_F1 + (XT_F_READONLY - XT_F_NOMEDIA)); return 0; }
    xt_stage_cancel();
    xt_name_set(xu_name);
    r = xt_files_save_slot((XTWord)slot);
    if (r == XT_F_NEEDPROG) { xu_needprog(slot); return 0; }
    if (r != XT_F_OK) { xu_fmsg(r); return 0; }
    xt_dir_st[slot] = XT_SLOT_USED;
    xu_cpy(xt_dir_name[slot], xt_name);
    xt_dir_name[slot][XT_NAME_LEN - 1] = 0;
    xt_dir_room[slot] = xt_room; xt_dir_tree[slot] = xt_tree; xt_dir_items[slot] = xt_nitems;
    xt_cfg[XT_CFG_SLOT] = (XTByte)slot;
    xu_au_store();
    xt_files_cfg_save();
    xu_au_sfx(XU_SFX_SAVED);
    p = xu_cat(xu_cpy(xu_sb, TU_SAVEDAS), xt_name);
    xu_num(xu_cat(p, TU_INSLOT), slot + 1);
    xu_say(xu_sb);
    return 1;
}

void xu_then_go(void)
{
    int t;
    t = xu_then;
    xu_then = T_NONE;
    if (t == T_NEW) xu_new_scene();
    else if (t == T_LOAD) xu_open(XU_D_LOAD);
    else if (t == T_QUIT) xu_quit();
    else if (t == T_WELCOME) xu_go(XU_S_WELCOME);
}

static void xu_answer(int k)
{
    int q, r;
    q = xu_qkind;
    if (xu_dlg == XU_D_DISK) {
        xu_close_dlg();
        if (xu_dcode == XU_DC_PROG && xu_npwhat != -1) {    /* a save or the pictures */
            if (xu_npwhat == -2) { if (k) { xu_thumb_off = 1; xu_say(TU_NOPICS); } return; }
            if (xu_npwhat == -3) { if (!k) { xu_swap_pend = 1; xt_kick(); } return; }   /* the hand-off again */
            if (k == 0) xu_save_to(xu_npwhat);
            else xu_say(TU_NPSAVE);     /* the scene stays unsaved, said plainly */
            return;
        }
        if (k == 0 && xu_dcode != XP_E_NOMEM && xu_pend != P_NONE) { xu_run_pend(); return; }
        xu_say(xu_pend_cancel());
        return;
    }
    xu_close_dlg();
    switch (q) {
    case Q_CLEAR:
        if (k) return;
        xt_select(-1);
        r = xt_cmd_clear();
        xt_fx_reset();
        if (r == XT_R_OK) xu_au_sfx(XU_SFX_REMOVE);
        xu_ed_after(r, TU_CLEARED);
        return;
    case Q_TREE:
    case Q_ROOM:
        if (k == 2) { xt_stage_cancel(); xu_say(TU_KEPT); return; }
        xu_pmode = k;
        xu_pend = q == Q_TREE ? P_TREE : P_ROOM;
        xu_run_pend();
        return;
    case Q_UNSAVED:
        if (k == 2) { xu_then = T_NONE; return; }
        if (k == 0) {
            if (xt_cur_slot < XT_SLOTS) { if (!xu_save_to(xt_cur_slot)) { xu_then = T_NONE; return; } }
            else { xu_open(XU_D_SAVE); return; }
        }
        xu_then_go();
        return;
    case Q_REPLACE:
        if (k) { xu_open(XU_D_SAVE); return; }
        if (xu_save_to(xu_dslot) && xu_then) xu_then_go();
        return;
    case Q_DAMAGED:
        if (k == 0) xu_open(XU_D_LOAD);
        else if (k == 1) xu_new_scene();
        return;
    }
}

void xu_dlg_act(int a, int n)
{
    int r;
    switch (a) {
    case A_ANS: xu_answer(n); return;
    case A_SLOT:
        if (n == xu_dslot && xu_dlg == XU_D_LOAD && !xu_bykey) { xu_dlg_act(A_OK, 0); return; }
        xu_dslot = n;
        return;
    case A_CANCEL:
        xu_close_dlg();
        xu_then = T_NONE;
        return;
    case A_OPT:
        xu_set_apply(n >> 3, n & 7);
        return;
    case A_HPAGE: xu_hpage = n; xu_htop = 0; return;
    case A_HPREV: xu_htop -= xu_hlines - 1; return;
    case A_HNEXT: xu_htop += xu_hlines - 1; return;
    case A_FIELD: return;
    case A_OK:
        if (xu_dlg == XU_D_SAVE) {
            if (!xu_nlen) return;
            if (xt_dir_st[xu_dslot] == XT_SLOT_USED && xu_dslot != xt_cur_slot) {
                r = xu_dslot;
                xu_ask(Q_REPLACE, TU_Q_REP1, xt_dir_name[r]);
                xu_dslot = r;
                return;
            }
            xu_close_dlg();
            if (xu_save_to(xu_dslot) && xu_then) xu_then_go();
            return;
        }
        if (xu_dlg == XU_D_LOAD) {
            if (xt_dir_st[xu_dslot] != XT_SLOT_USED) return;
            xu_close_dlg();
            xu_parg = xu_dslot;
            xu_pend = P_SLOT;
            xu_run_pend();
            return;
        }
        xu_close_dlg();
        return;
    }
}

/* a dialog's keys: name entry, the slot list, help scrolling, Esc, Enter */
int xu_dlg_key(int ascii, int scan)
{
    int i, q;
    if (ascii == 27) {
        if (xu_dlg == XU_D_ASK) {
            q = xu_qkind;
            xu_answer(q == Q_MSG ? 0 : (q == Q_CLEAR || q == Q_REPLACE) ? 1 : 2);
        } else if (xu_dlg == XU_D_DISK) xu_answer(1);
        else xu_dlg_act(A_CANCEL, 0);
        return 1;
    }
    if (xu_dlg == XU_D_SAVE && (ascii == 8 || (ascii >= 32 && ascii < 127))) {
        q = xu_nlen;
        i = xu_lkey(xu_name);
        if (ascii == 8) { if (xu_nlen) xu_name[--xu_nlen] = 0; }
        else if (xu_nlen < XT_NAME_LEN - 1) { xu_name[xu_nlen++] = (char)ascii; xu_name[xu_nlen] = 0; }
        /* the field, and Save's grey at an empty name: no build (qa1-14) */
        if (q != xu_nlen) xu_echoed = xu_echo(i, !xu_nlen);
        return 1;
    }
    if (xu_dlg == XU_D_HELP && !ascii) {
        if (scan == 0x48) { xu_htop--; return 1; }
        if (scan == 0x50) { xu_htop++; return 1; }
        if (scan == 0x49) { xu_dlg_act(A_HPREV, 0); return 1; }
        if (scan == 0x51) { xu_dlg_act(A_HNEXT, 0); return 1; }
        if (scan == 0x4B || scan == 0x4D) { xu_hpage = (xu_hpage + (scan == 0x4D ? 1 : 2)) % 3; xu_htop = 0; return 1; }
    }
    i = xu_find(xu_fa, xu_fn);
    if ((xu_dlg == XU_D_SAVE || xu_dlg == XU_D_LOAD) && !ascii && (scan == 0x48 || scan == 0x50)) {
        if (i >= 0 && xu_wa[i] == A_SLOT) {
            q = xu_dslot + (scan == 0x50 ? 1 : -1);
            if (q >= 0 && q < XT_SLOTS) { xu_dslot = q; xu_fa = A_SLOT; xu_fn = q; }
            return 1;
        }
    }
    if (ascii == 13 && (xu_dlg == XU_D_SAVE || xu_dlg == XU_D_LOAD) && i >= 0
        && (xu_wa[i] == A_SLOT || xu_wa[i] == A_FIELD)) {
        if (xu_wa[i] == A_SLOT) xu_dslot = xu_wn[i];
        xu_dlg_act(A_OK, 0);
        return 1;
    }
    return 0;
}
