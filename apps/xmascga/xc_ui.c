/* xc_ui.c - the 320 x 200 interface (XMASTREE-SPEC 14.3): forty columns of
 * the kernel's 8x8 glyphs, the room full screen, a pop-up toolbox strip over
 * the bottom 64 rows, and full-screen panels for Welcome, the two pickers,
 * the save slots, Settings and Help. Keyboard-complete and mouse-complete;
 * every change of the scene is one of the scene lane's commands, never a
 * rule of its own. Colour-CGA lane.
 *
 * Resident: what a key, a click, a drag or a tick reaches. Cold (ovl_*):
 * the panels' composers and the flows behind a menu choice. */

#include "../xmastree/xt_decnames.h"

int xc_quit, xc_after;

/* ---- the catalog's words (XMASTREE-SPEC 5.1, 5.2; xt_ids.h spells them) ---- */
static const char *const xc_city[16] = {
    "Kyiv", "Lviv", "Paris", "London", "Berlin", "Prague", "Amsterdam", "Stockholm",
    "New York", "Miami", "San Francisco", "Seattle", "Barcelona", "Tokyo", "Rome", "Istanbul"};
static const char *const xc_label[16] = {
    "Balcony Apartment", "Old Town Flat", "Attic Apartment", "Bay Window Flat",
    "Altbau Apartment", "Rooftop Loft", "Canal House", "Nordic Studio",
    "Brick Loft", "Oceanfront Condo", "Victorian Flat", "Rainy City Studio",
    "Eixample Apartment", "Compact Studio", "Courtyard Flat", "Bosphorus Apartment"};
static const char *const xc_treename[16] = {
    "Classic Fir", "Noble Fir", "Blue Spruce", "Scotch Pine", "Slim Fir", "Snowy Fir",
    "Silver Tinsel", "Little Pine", "Scrawny Spruce", "Crooked Pine", "One-Sided Fir",
    "Long-Legged Fir", "Potted Spruce", "Twin-Top Fir", "Droopy Pine", "Tabletop Tree"};

/* ---- state ------------------------------------------------------------------- */
static int xc_wsel;                     /* Welcome's focus */
static int xc_pk_sel, xc_pk_mode, xc_pk_room; /* pickers: 0 new scene, 1 change */
static unsigned xc_pk_t;                /* when the focus last moved */
static int xc_pk_shown = -1;            /* the preview on the glass */
static int xc_pick_def, xc_pick_var;    /* the palette's pick, 0 none */
static int xc_sfocus, xc_kroom = 1;     /* strip focus; keys drive the room */
static int xc_drag = -1, xc_drag_dx, xc_drag_dy, xc_drag_moved;
static int xc_back;                     /* the screen a panel returns to */
static int xc_sl_save, xc_sl_sel, xc_sl_len;
static char xc_sl_name[XT_NAME_LEN];
static int xc_st_sel, xc_help_pg;
static unsigned char xc_tabdef[3][24];  /* the palette: def ids by tab */
static int xc_ntab[3];
static char xc_buf[44];
static int xc_msg_up;

/* ask: a box over the screen with up to three buttons */
#define XC_A_QUIT    1
#define XC_A_CLEAR   2
#define XC_A_ROOM    3
#define XC_A_TREE    4
#define XC_A_DISCARD 5
#define XC_A_WELCOME 6
#define XC_A_DISK    7                  /* the insert-disk prompt: Retry / Cancel */
static int xc_retry;                    /* what Retry repeats: XC_R_* */
#define XC_R_PICK    1                  /* ovl_xc_use_pick */
#define XC_R_SLOT    2                  /* the slot load in xc_ask_arg */
#define XC_R_PREVIEW 3                  /* a picker's preview */
#define XC_R_OWED    4                  /* the room a split load owes */
#define XC_R_SAVE    5                  /* ovl_xc_slot_do's save: the program disk was out */
#define XC_R_WINDOW  6                  /* Back to the window: the program disk was out (qa2-22) */
static int xc_ask, xc_ask_sel, xc_ask_nb, xc_ask_ret, xc_ask_arg;
static const char *xc_ask_l1, *xc_ask_l2, *xc_ask_b[3];

/* a text row the current slice reaches: the composers test it BEFORE they
 * build a line, so a slice pays only for the lines it shows */
static int xc_rowvis(int row) { return row * 8 <= xc_cy2 && row * 8 + 7 >= xc_cy1; }

static void xc_tx(int col, int row, const char *s, int ink, int paper)
{
    if (xc_rowvis(row)) xc_text(col * 8, row * 8, s, ink, paper);
}

static void xc_rows(int r1, int r2) { xc_inval(0, r1 * 8, XC_W - 1, r2 * 8 + 7); }

static int xc_len(const char *s) { int n = 0; while (s[n]) n++; return n; }

/* a number into xc_buf at `at`, returns the end */
static int xc_num(int at, unsigned v)
{
    static char nb[7];
    int i;
    os88_utoa(v, nb);
    for (i = 0; nb[i]; i++) xc_buf[at++] = nb[i];
    xc_buf[at] = 0;
    return at;
}

static int xc_cat(int at, const char *s)
{
    while (*s && at < 40) xc_buf[at++] = *s++;
    xc_buf[at] = 0;
    return at;
}

/* in the overlay: its words are the only resident cost of a new code */
static const char *ovl_xc_why(int r)
{
    switch (r) {
    case XT_R_FULL: return "128 items: remove one first";
    case XT_R_UNIQUE: return "Only one cat per room";
    case XT_R_NOWALL: return "That goes on a wall";
    case XT_R_NOSHELF: return "That needs a mantel or sill";
    case XT_R_NOFLOOR: return "That goes on the floor";
    case XT_R_NOTREE: return "Put it on the branches";
    case XT_R_STAND: return "Not on the stand or pot";
    case XT_R_NOANCHOR: return "The tree has its topper";
    case XT_R_NOPATH: return "No free garland path left";
    case XT_R_FAR: return "Bring it over the tree";
    case XT_R_SURFACE: return "No surface for that here";
    case XT_R_EDGE: return "Inside the room, please";
    case XT_R_NOHEAT: return "No fireplace in this room";
    case XT_R_NOTHING: return "Nothing to undo";
    case XT_R_HIDDEN: return "The tree hides that";
    default: return "That cannot go there";
    }
}

static const char *xc_ferr(int r)
{
    switch (r) {
    case XT_F_EMPTY: return "Nothing saved there yet";
    case XT_F_NOMEDIA: return "Insert the program disk";
    case XT_F_NOFOLDER: return "No SYSTEM\\APPDATA on the disk";
    case XT_F_READONLY: return "Read-only: another copy is open";
    case XT_F_PROTECT: return "The disk is write-protected";
    case XT_F_FULL: return "The disk is full";
    case XT_F_VERIFY: return "Saved badly: kept the old one";
    case XT_F_CORRUPT: return "That save is damaged";
    case XT_F_NEWER: return "Saved by a newer version";
    case XT_F_SCENE: return "Its room or tree disk is missing";
    default: return "Disk trouble: try again";
    }
}

static const char *xc_perr(void)
{
    switch (xp_err) {
    case XP_E_MISSING: return "Insert the disk with XMCGA.XPK";
    case XP_E_BUILD: return "XMCGA.XPK is from another build";
    case XP_E_NOMEM: return "Not enough memory for that";
    case XP_E_NODISK: return "No disk in the drive";
    default: return "XMCGA.XPK is damaged";
    }
}

/* ---- screens ------------------------------------------------------------------- */
static void xc_go(int screen)
{
    if (screen != XC_S_ROOMS && screen != XC_S_TREES) xc_preview_drop();
    xc_pk_shown = -1;
    xc_screen = screen;
    xc_inval_all();
    if (screen == XC_S_CELEB) xc_ptr_hide();
}

static void xc_strip_set(int on)
{
    if (on == xc_strip) return;
    xc_strip = on;
    xc_kroom = !on;
    xc_inval(0, XC_STRIP_Y, XC_W - 1, XC_H - 1);
}

/* the palette of a tab, from the bank's defs (5.3 +12 tab, +13 slot) */
void ovl_xc_palette_build(void)
{
    int id, t;
    XTDef *d;
    xc_icon_flush();                    /* the bank was (re)opened */
    xc_ntab[0] = xc_ntab[1] = xc_ntab[2] = 0;
    for (id = 1; id < 64; id++) {
        d = xt_def((XTWord)id);
        if (!d || d->tab > 2 || xc_ntab[d->tab] >= 24) continue;
        t = d->tab;
        xc_tabdef[t][xc_ntab[t]++] = (unsigned char)id;
        xc_icon_warm(id);
    }
}

/* ---- the scene's commands, with their sounds and words ---------------------- */
static void xc_did(int r, int sfx)
{
    if (r == XT_R_OK) { if (sfx >= 0) xa_sfx(sfx); xc_inval(0, XC_STAT_Y, XC_W - 1, XC_H - 1); }
    else if (r != XT_R_NOOP) { xa_sfx(XA_SFX_INVALID); xc_status(ovl_xc_why(r)); }
}

static void xc_cmd_fx(int fx)
{
    xc_did(xt_cmd_effects((XTByte)fx), XA_SFX_CLICK);
    xc_fx_reset();
    xc_rows(18, 24);
}

/* ---- the room: the pointer as a placement cursor ------------------------------ */
static int xc_lx(int sx) { return (sx * 7 + 3) / 5; }
static int xc_ly(int sy) { return (sy * 42 + 12) / 25; }
static int xc_in_room(int y) { return !xc_strip || y < XC_STRIP_Y; }

static void xc_room_hover(int x, int y)
{
    int lx, ly, v;
    if (!xt_room) return;
    lx = xc_lx(x); ly = xc_ly(y);
    if (xc_drag >= 0) {
        if (!xc_drag_moved && (x - xc_drag_dx) == 0 && (y - xc_drag_dy) == 0) return;
        xc_drag_moved = 1;
        v = xt_place_test_ex(xt_item[xc_drag].def, lx, ly, xc_drag);
        xc_pv(xt_item[xc_drag].def, xt_item[xc_drag].var, xt_pt_rx, xt_pt_ry, v);
        return;
    }
    if (!xc_pick_def || !xc_in_room(y)) { xc_pv_off(); return; }
    v = xt_place_test((XTWord)xc_pick_def, lx, ly);
    xc_pv(xc_pick_def, xc_pick_var, v ? xt_pt_rx : lx, v ? xt_pt_ry : ly, v);
}

static void xc_room_press(int x, int y)
{
    int lx, ly, r, s;
    lx = xc_lx(x); ly = xc_ly(y);
    if (xc_pick_def) {
        r = xt_cmd_place((XTWord)xc_pick_def, lx, ly, (XTByte)xc_pick_var);
        xc_did(r, XA_SFX_PLACE);
        if (r == XT_R_OK) { xc_sel(-1); xc_fx_reset(); }
        return;
    }
    s = xt_hit(lx, ly);
    xc_sel(s);
    if (s >= 0) {
        xa_sfx(XA_SFX_PICK);
        xc_drag = s; xc_drag_dx = x; xc_drag_dy = y; xc_drag_moved = 0;
    }
}

static void xc_room_release(int x, int y)
{
    int s;
    s = xc_drag;
    xc_drag = -1;
    if (s < 0) return;
    xc_pv_off();
    if (!xc_drag_moved) return;
    xc_did(xt_cmd_move((XTWord)s, xc_lx(x), xc_ly(y)), XA_SFX_PLACE);
}

/* nudge the selection by (dx, dy) logical pixels: one move command */
static void xc_nudge(int dx, int dy)
{
    int x, y, surf;
    if (xc_sel_slot < 0) return;
    x = (int)xt_item[xc_sel_slot].x; y = (int)xt_item[xc_sel_slot].y;
    surf = xt_item[xc_sel_slot].attach & 7;
    if (surf >= XT_S_TREE) { x += xt_tree_x(); y += xt_tree_y(); }
    xc_did(xt_cmd_move((XTWord)xc_sel_slot, x + dx, y + dy), -1);
}

/* ---- the strip ------------------------------------------------------------------ */
static const char *const xc_tabname[XC_NTABS] = {"Tree", "Room", "Lights", "Scene", "Music", "Menu"};
static const unsigned char xc_tabcol[XC_NTABS + 1] = {0, 6, 12, 20, 27, 34, 40};

/* Scene, Music and Menu tabs: items at (row, col) */
static const unsigned char xc_it_n[3] = {13, 8, 7};
static const unsigned char xc_it_rc[3][13][2] = {
    {{18, 1}, {18, 21}, {19, 1}, {19, 21}, {20, 1}, {20, 11}, {20, 21}, {21, 1}, {21, 21},
     {22, 1}, {22, 21}, {23, 1}, {23, 21}},
    {{18, 1}, {18, 8}, {18, 17}, {19, 1}, {19, 21}, {20, 1}, {20, 21}, {21, 1}},
    {{18, 1}, {18, 21}, {19, 1}, {19, 21}, {20, 1}, {20, 21}, {21, 1}}};

static int xc_ncells(void)
{
    if (xc_tab <= XC_T_LIGHTS) return xc_ntab[xc_tab];
    return xc_it_n[xc_tab - XC_T_SCENE];
}

static const char *xc_onoff(int on) { return on ? "On" : "Off"; }

/* the label of item i of the current item tab into xc_buf */
static const char *xc_item_label(int i)
{
    int at;
    static const char *const lights[3] = {"Off", "Steady", "Twinkle"};
    xc_buf[0] = 0;
    if (xc_tab == XC_T_SCENE) {
        switch (i) {
        case 0:
            if (!(xt_rm_b(XT_RM_FLAGS) & XT_RF_HEAT)) return "Fire: none here";
            at = xc_cat(0, "Fire: "); xc_cat(at, xc_onoff(xt_fx & XT_FX_FIRE)); break;
        case 1: at = xc_cat(0, "Snow: "); xc_cat(at, xc_onoff(xt_fx & XT_FX_SNOW)); break;
        case 2: at = xc_cat(0, "Lights: "); xc_cat(at, lights[XT_FX_LIGHTS(xt_fx) % 3]); break;
        case 3: at = xc_cat(0, "Tree spot "); at = xc_num(at, xt_anchor + 1U);
                at = xc_cat(at, "/"); xc_num(at, xt_rm_b(XT_RM_NANCHOR)); break;
        case 4: return xt_undo_count() ? "Undo" : "(Undo)";
        case 5: return xt_redo_count() ? "Redo" : "(Redo)";
        case 6: return "Clear room";
        case 7: return "Change room";
        case 8: return "Change tree";
        case 9: return "Celebrate";
        case 10: return xc_sel_slot >= 0 ? "Remove item" : "(Remove item)";
        case 11: return xc_sel_slot >= 0 ? "Send back" : "(Send back)";
        default: return xc_sel_slot >= 0 ? "Bring forward" : "(Bring forward)";
        }
        return xc_buf;
    }
    if (xc_tab == XC_T_MUSIC) {
        switch (i) {
        case 0: return "Prev";
        case 1: return xa_state() == XA_ST_PLAY ? "Pause" : "Play";
        case 2: return "Next";
        case 3: at = xc_cat(0, "Repeat: "); xc_cat(at, xc_onoff(xa_repeat())); break;
        case 4: at = xc_cat(0, "Shuffle: "); xc_cat(at, xc_onoff(xa_shuffle())); break;
        case 5: at = xc_cat(0, "Music: "); xc_cat(at, xc_onoff(xa_music())); break;
        case 6: at = xc_cat(0, "Effects: "); xc_cat(at, xc_onoff(xa_sfx_on())); break;
        default: return "Sound settings";
        }
        return xc_buf;
    }
    switch (i) {
    case 0: return "Save scene";
    case 1: return "Open scene";
    case 2: return "Settings";
    case 3: return "Help";
    case 4: return "Welcome screen";
    case 5: return "Back to the window";
    default: return "Leave to desktop";
    }
}

/* the status row: a message while it is fresh, else the pick and the track */
static void xc_status_row(void)
{
    int at;
    const char *t;
    if (xc_msg) {                       /* padded to 40 in one pass: no cell twice */
        for (at = 0; at < 40 && xc_msg[at]; at++) xc_buf[at] = xc_msg[at];
        while (at < 40) xc_buf[at++] = ' ';
        xc_buf[40] = 0;
        xc_tx(0, 24, xc_buf, XC_YELLOW, XC_BLACK);
        return;
    }
    at = 0;
    if (xc_pick_def) {
        at = xc_cat(0, xt_dec_name[xc_pick_def]);
        if (xt_def((XTWord)xc_pick_def) && xt_def((XTWord)xc_pick_def)->nvar > 1) {
            at = xc_cat(at, " "); at = xc_num(at, xc_pick_var + 1U);
            at = xc_cat(at, "/"); at = xc_num(at, xt_def((XTWord)xc_pick_def)->nvar);
        }
    } else if (xc_sel_slot >= 0) at = xc_cat(0, xt_dec_name[xt_item[xc_sel_slot].def]);
    else at = xc_cat(0, "Tab: tools");
    at = xc_cat(at, "  ");
    t = xa_state() == XA_ST_PLAY ? xa_title(xa_track()) : "Music paused";
    at = xc_cat(at, t ? t : "");
    while (at < 40) xc_buf[at++] = ' ';
    xc_buf[40] = 0;
    xc_tx(0, 24, xc_buf, XC_GREEN, XC_BLACK);
}

static void ovl_xc_strip(int y1, int y2)
{
    int i, n, x, y, d, ink, paper, c1, c2;
    const char *s;
    c1 = xc_cx1; c2 = xc_cx2;
    if (y1 <= XC_TAB_Y + 7) {
        xc_fill(0, XC_TAB_Y, XC_W - 1, XC_TAB_Y + 7, XC_BLACK);
        for (i = 0; i < XC_NTABS; i++) {
            ink = i == xc_tab ? XC_BLACK : XC_GREEN;
            paper = i == xc_tab ? XC_YELLOW : XC_BLACK;
            xc_tx(xc_tabcol[i] + 1, 17, xc_tabname[i], ink, paper);
        }
    }
    if (y2 >= XC_CELL_Y && y1 < XC_STAT_Y) {
        xc_fill(0, XC_CELL_Y, XC_W - 1, XC_STAT_Y - 1, XC_BLACK);
        n = xc_ncells();
        if (xc_tab <= XC_T_LIGHTS) {
            for (i = (xc_sfocus / XC_CELLS) * XC_CELLS; i < n && i < (xc_sfocus / XC_CELLS + 1) * XC_CELLS; i++) {
                x = (i % 8) * XC_CELL_W; y = XC_CELL_Y + ((i % XC_CELLS) / 8) * XC_CELL_H;
                if (y > y2 || y + XC_CELL_H - 1 < y1) continue;
                if (x > c2 || x + XC_CELL_W - 1 < c1) continue;     /* not this slice's cells */
                d = xc_tabdef[xc_tab][i];
                xc_draw_icon(d, d == xc_pick_def ? xc_pick_var : 0, x + 2, y + 2, XC_CELL_W - 4, XC_CELL_H - 4);
                xc_clip(c1, y1, c2, y2);
                if (d == xc_pick_def) {
                    xc_hline(x, x + XC_CELL_W - 1, y, XC_YELLOW, 0);
                    xc_hline(x, x + XC_CELL_W - 1, y + XC_CELL_H - 1, XC_YELLOW, 0);
                    xc_vline(x, y, y + XC_CELL_H - 1, XC_YELLOW, 0);
                    xc_vline(x + XC_CELL_W - 1, y, y + XC_CELL_H - 1, XC_YELLOW, 0);
                }
                if (i == xc_sfocus && !xc_kroom) {
                    xc_hline(x + 1, x + XC_CELL_W - 2, y + 1, XC_GREEN, 1);
                    xc_hline(x + 1, x + XC_CELL_W - 2, y + XC_CELL_H - 2, XC_GREEN, 1);
                    xc_vline(x + 1, y + 1, y + XC_CELL_H - 2, XC_GREEN, 1);
                    xc_vline(x + XC_CELL_W - 2, y + 1, y + XC_CELL_H - 2, XC_GREEN, 1);
                }
            }
            if (n > XC_CELLS) xc_tx(37, 23, xc_sfocus < XC_CELLS ? "1/2" : "2/2", XC_RED, XC_BLACK);
        } else {
            for (i = 0; i < n; i++) {
                if (!xc_rowvis(xc_it_rc[xc_tab - XC_T_SCENE][i][0])) continue;
                s = xc_item_label(i);
                ink = s[0] == '(' ? XC_RED : XC_YELLOW;
                paper = XC_BLACK;
                if (i == xc_sfocus && !xc_kroom) { paper = ink; ink = XC_BLACK; }
                xc_tx(xc_it_rc[xc_tab - XC_T_SCENE][i][1], xc_it_rc[xc_tab - XC_T_SCENE][i][0], s, ink, paper);
            }
            if (xc_tab == XC_T_MUSIC) {
                s = xa_title(xa_track());
                xc_tx(1, 22, s ? s : "", XC_GREEN, XC_BLACK);
                xc_tx(1, 23, "Sound: ", XC_GREEN, XC_BLACK);
                xc_tx(8, 23, xa_route_name(), XC_GREEN, XC_BLACK);
            }
        }
    }
    if (y2 >= XC_STAT_Y) xc_status_row();
}

/* the message bar alone, when the strip is down */
static void ovl_xc_msgbar(void) { xc_status_row(); }

/* ask box over the room (rows 9..15) */
static void ovl_xc_askbox(void)
{
    int i, x, ink, paper;
    xc_fill(24, 72, 295, 127, XC_BLACK);
    xc_hline(26, 293, 74, XC_YELLOW, 0); xc_hline(26, 293, 125, XC_YELLOW, 0);
    xc_vline(26, 74, 125, XC_YELLOW, 0); xc_vline(293, 74, 125, XC_YELLOW, 0);
    xc_tx(4, 10, xc_ask_l1, XC_YELLOW, XC_BLACK);
    if (xc_ask_l2) xc_tx(4, 11, xc_ask_l2, XC_GREEN, XC_BLACK);
    x = 4;
    for (i = 0; i < xc_ask_nb; i++) {
        ink = i == xc_ask_sel ? XC_BLACK : XC_YELLOW;
        paper = i == xc_ask_sel ? XC_YELLOW : XC_BLACK;
        xc_tx(x, 14, xc_ask_b[i], ink, paper);
        x += xc_len(xc_ask_b[i]) + 2;
    }
}

void xc_ui_strip(int y1, int y2)
{
    if (xc_screen == XC_S_CELEB) return;
    if (xc_strip && y2 >= XC_STRIP_Y) ovl_xc_strip(y1, y2);
    else if (xc_msg && y2 >= XC_STAT_Y) ovl_xc_msgbar();
    if (xc_ask && y2 >= 72 && y1 <= 127) ovl_xc_askbox();
}

/* ---- full-screen panels ------------------------------------------------------- */
static const char *const xc_wtext[7] = {"New scene", "Continue my scene", "Open a saved scene",
    "Settings", "Help", "Back to the window", "Leave to the desktop"};

static int xc_welcome_ok(int i)
{
    if (i == 1) return xt_room != 0 || xt_cfg[XT_CFG_SLOT] < XT_SLOTS;
    return 1;
}

static void ovl_xc_welcome(void)
{
    int i, ink, paper;
    xc_tx(8, 2, "CHRISTMAS TREE DECORATOR", XC_YELLOW, XC_BLACK);
    xc_tx(12, 3, "the colour screen", XC_GREEN, XC_BLACK);
    for (i = 0; i < 7; i++) {
        ink = xc_welcome_ok(i) ? XC_YELLOW : XC_RED;
        paper = XC_BLACK;
        if (i == xc_wsel) { paper = ink; ink = XC_BLACK; }
        xc_tx(10, 7 + 2 * i, xc_wtext[i], ink, paper);
    }
    xc_tx(2, 22, "Arrows choose, Enter opens, Esc leaves", XC_GREEN, XC_BLACK);
    if (xc_msg) xc_tx(0, 23, xc_msg, XC_RED, XC_BLACK);
    else if (xt_readonly) xc_tx(2, 23, "Read-only: another copy is open", XC_RED, XC_BLACK);
    if (xa_state() == XA_ST_PLAY && xa_title(xa_track()))
        xc_tx(2, 24, xa_title(xa_track()), XC_GREEN, XC_BLACK);
}

static void ovl_xc_picker(int y1, int y2)
{
    int i, base, ink, paper, tree, sx, sy;
    unsigned off;
    tree = xc_screen == XC_S_TREES;
    xc_tx(1, 1, tree ? "CHOOSE YOUR TREE" : "CHOOSE YOUR SPACE", XC_YELLOW, XC_BLACK);
    xc_tx(29, 1, xc_pk_sel < 8 ? "page 1/2" : "page 2/2", XC_GREEN, XC_BLACK);
    base = xc_pk_sel < 8 ? 0 : 8;
    for (i = 0; i < 8; i++) {
        ink = XC_YELLOW; paper = XC_BLACK;
        if (base + i == xc_pk_sel) { ink = XC_BLACK; paper = XC_YELLOW; }
        xc_tx(1, 4 + 2 * i, tree ? xc_treename[base + i] : xc_city[base + i], ink, paper);
    }
    /* the preview: the room at half size, or the tree as it stands */
    if (y2 >= 24 && y1 <= 127) {
        if (xc_pre_seg && xc_pre_id == xc_pk_sel + 1 && xc_pre_kind == (tree ? XP_KIND_TREE : XP_KIND_ROOM)) {
            if (!tree) xc_half(xc_pre_seg, 0, 38, 24);
            else {
                xc_clip(152, 24 > y1 ? 24 : y1, 319, 127 < y2 ? 127 : y2);
                off = 0;
                sx = 152 + ((168 - (int)os88_peek(xc_pre_seg, 0) * 4) >> 1);
                sy = 24;
                xc_spr(xc_pre_seg, off, sx, sy);
            }
        } else xc_tx(23, 9, "(preview)", XC_GREEN, XC_BLACK);
    }
    if (!tree) {
        xc_tx(19, 17, xc_city[xc_pk_sel], XC_YELLOW, XC_BLACK);
        xc_tx(19, 18, xc_label[xc_pk_sel], XC_GREEN, XC_BLACK);
    } else xc_tx(19, 17, xc_treename[xc_pk_sel], XC_YELLOW, XC_BLACK);
    xc_tx(1, 21, tree ? "Enter: use this tree" : "Enter: use this space", XC_YELLOW, XC_BLACK);
    xc_tx(1, 22, "PgUp/PgDn: page   Esc: back", XC_GREEN, XC_BLACK);
    if (xc_msg) xc_tx(0, 23, xc_msg, XC_RED, XC_BLACK);
}

static void ovl_xc_slots(void)
{
    int i, ink, paper, at;
    xc_tx(1, 1, xc_sl_save ? "SAVE YOUR SCENE" : "OPEN A SAVED SCENE", XC_YELLOW, XC_BLACK);
    for (i = 0; i < XT_SLOTS; i++) {
        if (!xc_rowvis(4 + 3 * i) && !xc_rowvis(5 + 3 * i)) continue;
        ink = XC_YELLOW; paper = XC_BLACK;
        if (i == xc_sl_sel) { ink = XC_BLACK; paper = XC_YELLOW; }
        at = xc_num(0, i + 1U); at = xc_cat(at, "  ");
        if (xt_dir_st[i] == XT_SLOT_USED) at = xc_cat(at, xt_dir_name[i][0] ? xt_dir_name[i] : "(no name)");
        else if (xt_dir_st[i] == XT_SLOT_EMPTY) at = xc_cat(at, "(empty)");
        else if (xt_dir_st[i] == XT_SLOT_NEWER) at = xc_cat(at, "(newer version)");
        else at = xc_cat(at, "(damaged)");
        xc_tx(2, 4 + 3 * i, xc_buf, ink, paper);
        if (xt_dir_st[i] == XT_SLOT_USED && xt_dir_room[i] >= 1 && xt_dir_room[i] <= 16
            && xt_dir_tree[i] >= 1 && xt_dir_tree[i] <= 16) {
            at = xc_cat(0, xc_city[xt_dir_room[i] - 1]); at = xc_cat(at, ", ");
            at = xc_cat(at, xc_treename[xt_dir_tree[i] - 1]); at = xc_cat(at, ", ");
            at = xc_num(at, xt_dir_items[i]); xc_cat(at, " items");
            xc_tx(5, 5 + 3 * i, xc_buf, XC_GREEN, XC_BLACK);
        }
    }
    if (xc_sl_save) {
        xc_tx(2, 17, "Name:", XC_GREEN, XC_BLACK);
        for (i = 0; i < 15; i++) xc_buf[i] = i < xc_sl_len ? xc_sl_name[i] : '.';
        xc_buf[15] = 0;
        xc_tx(8, 17, xc_buf, XC_YELLOW, XC_BLACK);
        xc_tx(2, 20, "Type a name. Enter saves there.", XC_GREEN, XC_BLACK);
    } else xc_tx(2, 20, "Enter opens the chosen scene.", XC_GREEN, XC_BLACK);
    xc_tx(2, 21, "Up/Down choose a slot. Esc: back", XC_GREEN, XC_BLACK);
    if (xt_dir_err) xc_tx(2, 23, xc_ferr(xt_dir_err == XT_F_NEEDPROG ? XT_F_NOMEDIA : xt_dir_err), XC_RED, XC_BLACK);
}

#define XC_ST_N 7
static const char *const xc_routes[XA_NROUTES] = {"Auto", "Off", "Speaker", "FM", "MIDI"};
static const char *const xc_quals[4] = {"Auto", "Low", "Normal", "High"};

static void ovl_xc_settings(void)
{
    int i, j, x, ink, paper, cur, n, ok;
    static const char *const label[XC_ST_N] = {"Sound", "Music", "Effects", "Repeat",
                                                "Shuffle", "Quality", "MIDI map"};
    xc_tx(1, 1, "SETTINGS", XC_YELLOW, XC_BLACK);
    for (i = 0; i < XC_ST_N; i++) {
        if (!xc_rowvis(4 + 2 * i)) continue;
        xc_tx(1, 4 + 2 * i, label[i], i == xc_st_sel ? XC_YELLOW : XC_GREEN, XC_BLACK);
        n = i == 0 ? XA_NROUTES : i == 5 ? 4 : 2;
        cur = i == 0 ? xa_route() : i == 1 ? xa_music() : i == 2 ? xa_sfx_on() : i == 3 ? xa_repeat()
            : i == 4 ? xa_shuffle() : i == 5 ? xt_quality : xa_mt32();
        x = 10;
        for (j = 0; j < n; j++) {
            ok = i != 0 || xa_route_ok(j);
            if (i == 0) xc_buf[0] = 0;
            ink = ok ? XC_YELLOW : XC_RED; paper = XC_BLACK;
            if (j == cur) { paper = ink; ink = XC_BLACK; }
            if (i == 0) xc_tx(x, 4, xc_routes[j], ink, paper);
            else if (i == 5) xc_tx(x, 14, xc_quals[j], ink, paper);
            else if (i == 6) xc_tx(x, 16, j ? "MT-32" : "General MIDI", ink, paper);
            else xc_tx(x, 4 + 2 * i, j ? "On" : "Off", ink, paper);
            x += (i == 0 ? xc_len(xc_routes[j]) : i == 5 ? xc_len(xc_quals[j]) : i == 6 ? (j ? 5 : 12) : (j ? 2 : 3)) + 1;
        }
    }
    xc_tx(1, 19, "Now playing through:", XC_GREEN, XC_BLACK);
    xc_tx(22, 19, xa_route_name(), XC_YELLOW, XC_BLACK);
    xc_tx(1, 22, "Up/Down choose, Left/Right change", XC_GREEN, XC_BLACK);
    xc_tx(1, 23, "Esc saves and goes back", XC_GREEN, XC_BLACK);
}

static const char *const xc_help1[] = {
    "HELP: DECORATING",
    "Tab or the right button: the toolbox",
    "Pick an item, then click the room",
    "Green frame: it fits. Red: it will not",
    "Click an item to choose it; drag moves",
    "Del removes it. C: its next colour",
    "[ and ]: send back, bring forward",
    "Arrows move the pointer (Shift: far)",
    "Enter is a click; with a chosen item",
    "  and nothing picked, arrows nudge it",
    "Ctrl+Z undo, Ctrl+Y redo, Ctrl+S save",
    "N next song, P previous, Space pause",
    "M music on/off.  F: back to the window",
    "Esc: put the pick down, close, go back",
    0};
static const char *const xc_help2[] = {
    "HELP: THE TOOLBOX",
    "Tree, Room, Lights: the decorations",
    "  (PgUp/PgDn change tab, 1-6 jump)",
    "Scene: fire, snow, lights, undo, clear,",
    "  change the room or tree, celebrate",
    "Music: the Holiday Radio",
    "Menu: save, open, settings, help",
    "",
    "Scenes are the window's own saves:",
    "what you save here opens there too.",
    "Rooms and trees come from XMCGA.XPK;",
    "keep it beside XMASCGA.O88.",
    0};

static void ovl_xc_help(void)
{
    int i;
    const char *const *t;
    t = xc_help_pg ? xc_help2 : xc_help1;
    for (i = 0; t[i]; i++) xc_tx(1, 1 + i + (i ? 1 : 0), t[i], i ? XC_GREEN : XC_YELLOW, XC_BLACK);
    xc_tx(1, 23, xc_help_pg ? "PgUp: page 1   Esc: back" : "PgDn: page 2   Esc: back", XC_YELLOW, XC_BLACK);
}

static void ovl_xc_panel(int y1, int y2)
{
    xc_fill(0, y1, XC_W - 1, y2, XC_BLACK);
    if (xc_screen == XC_S_WELCOME) ovl_xc_welcome();
    else if (xc_screen == XC_S_ROOMS || xc_screen == XC_S_TREES) ovl_xc_picker(y1, y2);
    else if (xc_screen == XC_S_SLOTS) ovl_xc_slots();
    else if (xc_screen == XC_S_SETTINGS) ovl_xc_settings();
    else if (xc_screen == XC_S_HELP) ovl_xc_help();
}

void xc_ui_compose(int y1, int y2)
{
    ovl_xc_panel(y1, y2);
    if (xc_ask && y2 >= 72 && y1 <= 127) ovl_xc_askbox();
}

/* ---- flows (cold) ------------------------------------------------------------------ */
static void xc_ask_open(int kind, const char *l1, const char *l2, const char *b0,
                        const char *b1, const char *b2)
{
    xc_ask = kind; xc_ask_sel = 0;
    xc_ask_l1 = l1; xc_ask_l2 = l2;
    xc_ask_b[0] = b0; xc_ask_b[1] = b1; xc_ask_b[2] = b2;
    xc_ask_nb = b2 ? 3 : b1 ? 2 : 1;
    xc_ask_ret = xc_screen;             /* the screen stays: the box sits on it */
    xc_inval(24, 72, 295, 127);
}

static void xc_ask_close(void)
{
    xc_ask = 0;
    xc_screen = xc_ask_ret;
    xc_inval_all();
}

/* the editor after a new or loaded scene */
static void ovl_xc_enter_editor(void)
{
    xc_sel_slot = -1; xc_pv_on = 0; xc_drag = -1;
    xc_pick_def = 0; xc_pick_var = 0;
    xc_fx_reset();
    xc_strip = 1; xc_kroom = 0; xc_tab = XC_T_TREE; xc_sfocus = 0;
    xc_go(XC_S_EDIT);
}

static void ovl_xc_picker_open(int tree, int mode)
{
    xc_pk_mode = mode;
    xc_pk_sel = tree ? (xt_tree ? xt_tree - 1 : 0) : (xt_room ? xt_room - 1 : 0);
    xc_pk_t = os88_ticks();
    xc_go(tree ? XC_S_TREES : XC_S_ROOMS);
}

static void ovl_xc_slots_open(int save)
{
    int i;
    xc_sl_save = save;
    xt_files_dir();
    xc_sl_sel = xt_cur_slot < XT_SLOTS ? xt_cur_slot : 0;
    xc_sl_len = 0;
    for (i = 0; i < XT_NAME_LEN - 1 && xt_name[i]; i++) xc_sl_name[xc_sl_len++] = xt_name[i];
    xc_sl_name[xc_sl_len] = 0;
    xc_back = xc_screen == XC_S_ASK ? XC_S_EDIT : xc_screen;
    xc_go(XC_S_SLOTS);
}

static void ovl_xc_cfg_save(void)
{
    xt_cfg[XT_CFG_ROUTE] = (XTByte)xa_route();
    xt_cfg[XT_CFG_MUSIC] = (XTByte)xa_music();
    xt_cfg[XT_CFG_EFFECTS] = (XTByte)xa_sfx_on();
    xt_cfg[XT_CFG_REPEAT] = (XTByte)xa_repeat();
    xt_cfg[XT_CFG_SHUFFLE] = (XTByte)xa_shuffle();
    xt_cfg[XT_CFG_TRACK] = (XTByte)xa_track();
    xt_cfg[XT_CFG_QUALITY] = (XTByte)xt_quality;
    xt_cfg[XT_CFG_SLOT] = xt_cur_slot;
    xt_cfg[XT_CFG_MIDIMAP] = (XTByte)xa_mt32();
    if (!xt_readonly) xt_files_cfg_save();
}

/* A pack could not be read. Missing: the insert-disk prompt, naming the
 * pack's file, whose Retry repeats `retry`. Anything else: the status line.
 * A negative `retry`: the program disk is out (XT_F_NEEDPROG) - the same
 * prompt asks for it, in words already resident (the image is full). */
static void ovl_xc_pack_fail(int retry)
{
    const char *l1;
    l1 = "Insert the disk with XMCGA.XPK";
    if (retry < 0) { retry = -retry; l1 = xc_ferr(XT_F_NOMEDIA); }   /* the program disk (XT_F_NEEDPROG) */
    else if (xp_err != XP_E_MISSING && xp_err != XP_E_NODISK) { xc_status(xc_perr()); xa_sfx(XA_SFX_INVALID); return; }
    xc_retry = retry;
    xc_ask_open(XC_A_DISK, l1, "in any drive, then choose Retry.", "Retry", "Cancel", 0);
}

/* The room a split load had to give back (xt_pack.c's xp_owed): read it
 * again, or ask for its disk. */
void ovl_xc_owed(void)
{
    xp_owed = 0;
    if (xp_stale() && xp_reload() != 0) ovl_xc_pack_fail(XC_R_OWED);
    xc_inval_all();
}

/* ---- opening a scene: TWO COMMITTED STEPS (qa2-17) -------------------------------
 * Step 1 reads the scene's image - a slot's file from APPDATA on the program
 * disk, or the hand-off file (read and deleted) - into xt_scratch, and is
 * done: xc_img holds its length. Step 2 makes it live, loading the room and
 * the tree from whatever disk is in; an insert-disk prompt there Retries
 * STEP 2 ONLY, so it never asks for the program disk again, and Cancel goes
 * to the start screen with the scene that was live (or none). Nothing else
 * writes xt_scratch while the prompt is up (it is modal). */
int xc_img;
XTByte xc_img_slot, xc_img_dirty, xc_img_lost;

static int ovl_xc_apply(void)
{
    int e;
    if (!xc_img) return XT_F_EMPTY;
    e = xt_scene_apply(xt_scratch, (XTWord)xc_img);
    if (e == XT_R_NOMEDIA || e == XT_R_BADMETA) return XT_F_SCENE;    /* step 2 owed */
    xc_img = 0;
    if (e) return XT_F_CORRUPT;
    xt_cur_slot = xc_img_slot;
    if (xc_img_dirty) xt_saved_rev = (XTWord)(xt_rev + 1);          /* still unsaved */
    return XT_F_OK;
}

static int ovl_xc_read_slot(int slot)
{
    int r;
    xc_img = 0;
    if (slot < 0 || slot >= XT_SLOTS) return XT_F_BADARG;
    r = xt_load_image(0, (XTWord)slot);                 /* step 1 */
    if (r) return r;
    xc_img = (int)xt_flen; xc_img_slot = (XTByte)slot; xc_img_dirty = 0;
    return ovl_xc_apply();                              /* step 2 */
}

/* a scene is on screen: load its art and open the editor, or say why not */
static void ovl_xc_loaded(int r)
{
    if (r == XT_F_OK) { ovl_xc_enter_editor(); xc_status("Scene opened"); return; }
    if (r == XT_F_SCENE) { ovl_xc_pack_fail(XC_R_SLOT); return; }
    if (r == XT_F_NEEDPROG) { ovl_xc_pack_fail(-XC_R_SLOT); return; }   /* the program disk */
    xc_status(xc_ferr(r));
    xa_sfx(XA_SFX_INVALID);
}

static void ovl_xc_use_pick(void)
{
    int id, r;
    id = xc_pk_sel + 1;
    if (xc_screen == XC_S_ROOMS) {
        if (xc_pk_mode == 0) { xc_pk_room = id; ovl_xc_picker_open(1, 0); return; }
        if (id == xt_room) { xc_go(XC_S_EDIT); return; }
        r = xt_stage_room((XTWord)id);
        if (r) { ovl_xc_pack_fail(XC_R_PICK); return; }
        xc_screen = XC_S_EDIT;
        xc_inval_all();
        if (!xt_nitems) { xt_cmd_set_room(XT_ROOM_KEEP, 0); xc_preview_drop(); xc_fx_reset(); xc_go(XC_S_EDIT); return; }
        xc_ask_arg = id;
        xc_ask_open(XC_A_ROOM, "Move to the new room:", "keep what fits, or start bare?",
                    "Keep what fits", "Start bare", "Cancel");
        return;
    }
    if (xc_pk_mode == 0) {
        xc_preview_drop();
        r = xt_scene_start((XTWord)xc_pk_room, (XTWord)id, 0);
        if (r) { ovl_xc_pack_fail(XC_R_PICK); return; }
        xt_cur_slot = 255;
        ovl_xc_enter_editor();
        return;
    }
    if (id == xt_tree) { xc_go(XC_S_EDIT); return; }
    r = xt_stage_tree((XTWord)id);
    if (r) { ovl_xc_pack_fail(XC_R_PICK); return; }
    xc_screen = XC_S_EDIT;
    xc_inval_all();
    xc_ask_open(XC_A_TREE, "A new tree: move the decorations", "to it, or take them off?",
                "Move them", "Take off", "Cancel");
}

static int xc_left_from;
static void ovl_xc_leave(int after)
{
    int r;
    /* qa2-19: back to the window only when the window is there - asked
     * BEFORE anything is torn down, so a missing XMASTREE.O88 leaves you
     * where you were, scene and all, with the reason */
    if (after == 1) {
        r = ovl_xt_swap_ready("XMASTREE.O88", &xt_home);
        /* not even our own file there: a content disk is in (qa2-22) */
        if (r == XT_F_NEEDPROG || r == XT_F_NOMEDIA) { ovl_xc_pack_fail(-XC_R_WINDOW); return; }
        if (r) { xa_sfx(XA_SFX_INVALID); xc_status("XMASTREE.O88 not found"); return; }
        xc_left_from = xc_screen;       /* where a late refusal brings you back (qa2-21) */
    }
    if (xt_room && xt_scene_dirty() && after == 0 && !xt_readonly) {
        xc_ask_arg = after;
        xc_ask_open(XC_A_QUIT, "Your scene is not saved.", 0, "Save", "Leave", "Cancel");
        return;
    }
    xc_after = after;
    xc_quit = 1;
}

static void ovl_xc_slot_do(void);
static void ovl_xc_ask_answer(int b)
{
    int kind, r;
    kind = xc_ask;
    xc_ask_close();
    if (kind == XC_A_QUIT) {
        if (b == 1) { xc_after = xc_ask_arg; xc_quit = 1; }
        else if (b == 0) {
            if (xt_cur_slot < XT_SLOTS) {
                r = xt_files_save_slot(xt_cur_slot);
                if (r == XT_F_OK) { xc_after = xc_ask_arg; xc_quit = 1; }
                else xc_status(xc_ferr(r));
            } else ovl_xc_slots_open(1);
        }
    } else if (kind == XC_A_CLEAR) {
        if (b == 0) { xc_sel(-1); xc_did(xt_cmd_clear(), XA_SFX_REMOVE); xc_fx_reset(); xc_inval_all(); }
    } else if (kind == XC_A_ROOM) {
        if (b < 2) { xc_sel(-1); r = xt_cmd_set_room((XTByte)(b ? XT_ROOM_BARE : XT_ROOM_KEEP), 0);
                     if (r) xc_status(xc_perr()); xc_fx_reset(); }
        else xt_stage_cancel();
        xc_preview_drop();
        xc_go(XC_S_EDIT);
    } else if (kind == XC_A_TREE) {
        if (b < 2) { xc_sel(-1); r = xt_cmd_set_tree((XTByte)(b ? XT_TREE_RESET : XT_TREE_REMAP));
                     if (r) xc_status(xc_perr()); }
        else xt_stage_cancel();
        xc_preview_drop();
        xc_go(XC_S_EDIT);
    } else if (kind == XC_A_DISCARD) {
        if (b == 0) ovl_xc_loaded(ovl_xc_read_slot(xc_ask_arg));
        else xc_go(XC_S_SLOTS);
    } else if (kind == XC_A_DISK) {
        if (b == 0) {
            if (xc_retry == XC_R_PICK) ovl_xc_use_pick();
            else if (xc_retry == XC_R_SLOT)     /* step 2 again when step 1 is done */
                ovl_xc_loaded(xc_img ? ovl_xc_apply() : ovl_xc_read_slot(xc_ask_arg));
            else if (xc_retry == XC_R_OWED) xt_kick();
            else if (xc_retry == XC_R_SAVE) ovl_xc_slot_do();
            else if (xc_retry == XC_R_WINDOW) ovl_xc_leave(1);
            else xc_pk_shown = -1;          /* the tick asks for the preview again */
        } else if (xc_retry == XC_R_SAVE) xc_status("Your scene is not saved.");
        else if (xc_retry == XC_R_SLOT) {   /* the scene that was live, its art back */
            xc_img = 0;
            xt_art_sync();
            xc_wsel = 0;
            xc_go(XC_S_WELCOME);
        }
    } else if (kind == XC_A_WELCOME) {
        if (b == 0) { xc_preview_drop(); xc_wsel = 0; xc_go(XC_S_WELCOME); }
    }
}

static void ovl_xc_welcome_do(int i)
{
    int r;
    if (!xc_welcome_ok(i)) { xa_sfx(XA_SFX_INVALID); return; }
    xa_sfx(XA_SFX_CLICK);
    if (i == 0) ovl_xc_picker_open(0, 0);
    else if (i == 1) {
        if (xt_room) { ovl_xc_enter_editor(); return; }
        xc_ask_arg = xt_cfg[XT_CFG_SLOT];
        r = ovl_xc_read_slot(xc_ask_arg);
        ovl_xc_loaded(r);
    } else if (i == 2) ovl_xc_slots_open(0);
    else if (i == 3) { xc_back = XC_S_WELCOME; xc_st_sel = 0; xc_go(XC_S_SETTINGS); }
    else if (i == 4) { xc_back = XC_S_WELCOME; xc_help_pg = 0; xc_go(XC_S_HELP); }
    else ovl_xc_leave(i == 5 ? 1 : 0);
}

static void ovl_xc_slot_do(void)
{
    int r;
    if (xc_sl_save) {
        xc_sl_name[xc_sl_len] = 0;
        xt_name_set(xc_sl_name);
        r = xt_files_save_slot((XTWord)xc_sl_sel);
        if (r == XT_F_OK) { xa_sfx(XA_SFX_SAVED); ovl_xc_cfg_save(); xc_go(xc_back); xc_status("Saved"); }
        else if (r == XT_F_NEEDPROG) ovl_xc_pack_fail(-XC_R_SAVE);   /* asks for the program disk */
        else { xa_sfx(XA_SFX_INVALID); xc_status(xc_ferr(r)); xc_rows(23, 24); }
        return;
    }
    if (xt_dir_st[xc_sl_sel] != XT_SLOT_USED) { xa_sfx(XA_SFX_INVALID); return; }
    if (xt_room && xt_scene_dirty()) {
        xc_ask_arg = xc_sl_sel;
        xc_ask_open(XC_A_DISCARD, "Open it and lose unsaved work?", 0, "Open", "Cancel", 0);
        return;
    }
    xc_ask_arg = xc_sl_sel;
    ovl_xc_loaded(ovl_xc_read_slot(xc_sl_sel));
    if (xc_screen == XC_S_EDIT) ovl_xc_cfg_save();
}

static void ovl_xc_settings_change(int dir)
{
    int v, n;
    n = xc_st_sel == 0 ? XA_NROUTES : xc_st_sel == 5 ? 4 : 2;
    v = xc_st_sel == 0 ? xa_route() : xc_st_sel == 1 ? xa_music() : xc_st_sel == 2 ? xa_sfx_on()
        : xc_st_sel == 3 ? xa_repeat() : xc_st_sel == 4 ? xa_shuffle() : xc_st_sel == 5 ? xt_quality : xa_mt32();
    do { v = (v + n + dir) % n; } while (xc_st_sel == 0 && !xa_route_ok(v));
    if (xc_st_sel == 0) xa_set_route(v);
    else if (xc_st_sel == 1) xa_set_music(v);
    else if (xc_st_sel == 2) xa_set_sfx(v);
    else if (xc_st_sel == 3) xa_set_repeat(v);
    else if (xc_st_sel == 4) xa_set_shuffle(v);
    else if (xc_st_sel == 5) { xt_quality = v; xc_fx_reset(); }
    else xa_set_mt32(v);
    xc_inval_all();
}

static void ovl_xc_strip_do(int i)
{
    int d, f;
    if (xc_tab <= XC_T_LIGHTS) {
        d = xc_tabdef[xc_tab][i];
        if (!d) return;
        if (d == xc_pick_def) {                 /* the same cell again: its next colour */
            f = xt_def((XTWord)d) ? xt_def((XTWord)d)->nvar : 1;
            xc_pick_var = f > 1 ? (xc_pick_var + 1) % f : 0;
        } else { xc_pick_def = d; xc_pick_var = 0; }
        xc_sel(-1);
        xa_sfx(XA_SFX_PICK);
        xc_strip_set(0);                        /* the whole room to place in */
        xc_status("Click the room to place. Tab: tools");
        xc_inval(0, XC_STRIP_Y, XC_W - 1, XC_H - 1);
        return;
    }
    if (xc_tab == XC_T_SCENE) {
        switch (i) {
        case 0: if (xt_rm_b(XT_RM_FLAGS) & XT_RF_HEAT) xc_cmd_fx(xt_fx ^ XT_FX_FIRE);
                else xc_status(ovl_xc_why(XT_R_NOHEAT)); break;
        case 1: xc_cmd_fx(xt_fx ^ XT_FX_SNOW); break;
        case 2: f = (XT_FX_LIGHTS(xt_fx) + 1) % 3;
                xc_cmd_fx((xt_fx & ~XT_FX_LIGHTS_MASK) | (f << XT_FX_LIGHTS_SHIFT)); break;
        case 3: xc_sel(-1); xc_did(xt_cmd_anchor((XTWord)((xt_anchor + 1) % xt_rm_b(XT_RM_NANCHOR))), XA_SFX_PLACE);
                break;
        case 4: xc_sel(-1); xc_did(xt_undo(), XA_SFX_CLICK); xc_fx_reset(); break;
        case 5: xc_sel(-1); xc_did(xt_redo(), XA_SFX_CLICK); xc_fx_reset(); break;
        case 6: xc_ask_open(XC_A_CLEAR, "Clear every decoration and", "effect? (the room and tree stay)",
                            "Clear", "Cancel", 0); break;
        case 7: ovl_xc_picker_open(0, 1); break;
        case 8: ovl_xc_picker_open(1, 1); break;
        case 9: xc_strip = 0; xa_sfx(XA_SFX_CELEBRATE); xc_go(XC_S_CELEB); break;
        case 10: if (xc_sel_slot >= 0) { d = xc_sel_slot; xc_sel(-1); xc_did(xt_cmd_remove((XTWord)d), XA_SFX_REMOVE); } break;
        case 11: if (xc_sel_slot >= 0) xc_did(xt_cmd_order((XTWord)xc_sel_slot, XT_ORD_DOWN), XA_SFX_CLICK); break;
        default: if (xc_sel_slot >= 0) xc_did(xt_cmd_order((XTWord)xc_sel_slot, XT_ORD_UP), XA_SFX_CLICK); break;
        }
        xc_rows(17, 24);
        return;
    }
    if (xc_tab == XC_T_MUSIC) {
        switch (i) {
        case 0: xa_prev(); break;
        case 1: xa_toggle(); break;
        case 2: xa_next(); break;
        case 3: xa_set_repeat(!xa_repeat()); break;
        case 4: xa_set_shuffle(!xa_shuffle()); break;
        case 5: xa_set_music(!xa_music()); break;
        case 6: xa_set_sfx(!xa_sfx_on()); break;
        default: xc_back = XC_S_EDIT; xc_st_sel = 0; xc_go(XC_S_SETTINGS); return;
        }
        if (i >= 3) ovl_xc_cfg_save();
        xc_rows(17, 24);
        return;
    }
    switch (i) {
    case 0: ovl_xc_slots_open(1); break;
    case 1: ovl_xc_slots_open(0); break;
    case 2: xc_back = XC_S_EDIT; xc_st_sel = 0; xc_go(XC_S_SETTINGS); break;
    case 3: xc_back = XC_S_EDIT; xc_help_pg = 0; xc_go(XC_S_HELP); break;
    case 4: xc_ask_open(XC_A_WELCOME, "Go to the welcome screen?", "(your scene stays open)",
                        "Go", "Cancel", 0); break;
    case 5: ovl_xc_leave(1); break;
    default: ovl_xc_leave(0); break;
    }
}

/* ---- keys ------------------------------------------------------------------------ */
#define XC_K_ESC   0x01
#define XC_K_BS    0x0E
#define XC_K_TAB   0x0F
#define XC_K_ENTER 0x1C
#define XC_K_F1    0x3B
#define XC_K_UP    0x48
#define XC_K_PGUP  0x49
#define XC_K_LEFT  0x4B
#define XC_K_RIGHT 0x4D
#define XC_K_DOWN  0x50
#define XC_K_PGDN  0x51
#define XC_K_DEL   0x53

static int xc_dir(int scan, int *dx, int *dy);

static void ovl_xc_key_panel(int a, int sc)
{
    int n;
    if (xc_screen == XC_S_WELCOME) {
        if (sc == XC_K_UP || sc == XC_K_DOWN) {
            n = xc_wsel;
            do { n = (n + (sc == XC_K_UP ? 6 : 1)) % 7; } while (!xc_welcome_ok(n));
            xc_wsel = n; xa_sfx(XA_SFX_CLICK); xc_rows(6, 21);
        } else if (sc == XC_K_ENTER) ovl_xc_welcome_do(xc_wsel);
        else if (sc == XC_K_ESC) ovl_xc_leave(0);
        else if (a == 'f' || a == 'F') ovl_xc_leave(1);
        return;
    }
    if (xc_screen == XC_S_ROOMS || xc_screen == XC_S_TREES) {
        n = xc_pk_sel;
        if (sc == XC_K_UP) n = (n + 15) % 16;
        else if (sc == XC_K_DOWN) n = (n + 1) % 16;
        else if (sc == XC_K_PGUP || sc == XC_K_PGDN || sc == XC_K_LEFT || sc == XC_K_RIGHT) n = (n + 8) % 16;
        else if (sc == XC_K_ENTER) { ovl_xc_use_pick(); return; }
        else if (sc == XC_K_ESC) {
            if (xc_screen == XC_S_TREES && xc_pk_mode == 0) { ovl_xc_picker_open(0, 0); xc_pk_sel = xc_pk_room - 1; return; }
            xc_go(xc_pk_mode ? XC_S_EDIT : XC_S_WELCOME);
            return;
        }
        if (n != xc_pk_sel) {
            if ((n < 8) != (xc_pk_sel < 8)) xc_inval_all();
            else { xc_rows(4 + 2 * (xc_pk_sel & 7), 4 + 2 * (xc_pk_sel & 7)); xc_rows(4 + 2 * (n & 7), 4 + 2 * (n & 7)); xc_rows(17, 18); }
            xc_pk_sel = n; xc_pk_t = os88_ticks(); xa_sfx(XA_SFX_CLICK);
            xc_inval(152, 24, XC_W - 1, 127);
        }
        return;
    }
    if (xc_screen == XC_S_SLOTS) {
        /* the name takes a keypad digit as a digit (Num Lock on): the one
         * place a keypad key is not navigation (DECISIONS, qa2-02) */
        if (xc_sl_save && a >= '0' && a <= '9' && sc >= 0x47 && xc_sl_len < XT_NAME_LEN - 1) sc = 0;
        if (sc == XC_K_UP) { xc_sl_sel = (xc_sl_sel + 3) % 4; xc_rows(3, 17); }
        else if (sc == XC_K_DOWN) { xc_sl_sel = (xc_sl_sel + 1) % 4; xc_rows(3, 17); }
        else if (sc == XC_K_ENTER) ovl_xc_slot_do();
        else if (sc == XC_K_ESC) xc_go(xc_back);
        else if (xc_sl_save && sc == XC_K_BS) { if (xc_sl_len) xc_sl_len--; xc_rows(17, 17); }
        else if (xc_sl_save && a >= 32 && a < 127 && xc_sl_len < XT_NAME_LEN - 1) {
            xc_sl_name[xc_sl_len++] = (char)a; xc_rows(17, 17);
        }
        return;
    }
    if (xc_screen == XC_S_SETTINGS) {
        if (sc == XC_K_UP) { xc_st_sel = (xc_st_sel + XC_ST_N - 1) % XC_ST_N; xc_inval_all(); }
        else if (sc == XC_K_DOWN) { xc_st_sel = (xc_st_sel + 1) % XC_ST_N; xc_inval_all(); }
        else if (sc == XC_K_LEFT) ovl_xc_settings_change(-1);
        else if (sc == XC_K_RIGHT || sc == XC_K_ENTER) ovl_xc_settings_change(1);
        else if (sc == XC_K_ESC) { ovl_xc_cfg_save(); xc_go(xc_back); }
        return;
    }
    if (xc_screen == XC_S_HELP) {
        if (sc == XC_K_PGDN || sc == XC_K_DOWN || sc == XC_K_RIGHT) { xc_help_pg = 1; xc_inval_all(); }
        else if (sc == XC_K_PGUP || sc == XC_K_UP || sc == XC_K_LEFT) { xc_help_pg = 0; xc_inval_all(); }
        else if (sc == XC_K_ESC || sc == XC_K_ENTER) xc_go(xc_back);
    }
}

static void ovl_xc_key_ask(int sc)
{
    if (sc == XC_K_LEFT || sc == XC_K_UP) xc_ask_sel = (xc_ask_sel + xc_ask_nb - 1) % xc_ask_nb;
    else if (sc == XC_K_RIGHT || sc == XC_K_DOWN || sc == XC_K_TAB) xc_ask_sel = (xc_ask_sel + 1) % xc_ask_nb;
    else if (sc == XC_K_ENTER) { ovl_xc_ask_answer(xc_ask_sel); return; }
    else if (sc == XC_K_ESC) { ovl_xc_ask_answer(xc_ask_nb - 1); return; }
    xc_inval(24, 72, 295, 127);
}

/* the editor's keys */
static void xc_key_edit(int a, int sc, int sh)
{
    int n, step, dx, dy;
    static int ddx, ddy;
    if (a == 26) { xc_sel(-1); xc_did(xt_undo(), XA_SFX_CLICK); xc_fx_reset(); return; }   /* Ctrl+Z */
    if (a == 25) { xc_sel(-1); xc_did(xt_redo(), XA_SFX_CLICK); xc_fx_reset(); return; }   /* Ctrl+Y */
    if (a == 19) { ovl_xc_slots_open(1); return; }                                         /* Ctrl+S */
    if (a == 17) { ovl_xc_leave(0); return; }                                              /* Ctrl+Q */
    if (sc == XC_K_TAB) { xc_strip_set(!xc_strip); if (!xc_strip) xc_pv_off(); return; }
    if (sc == XC_K_F1) { xc_back = XC_S_EDIT; xc_help_pg = 0; xc_go(XC_S_HELP); return; }
    if (sc == XC_K_ESC) {
        if (xc_drag >= 0) { xc_drag = -1; xc_pv_off(); }
        else if (xc_pick_def) { xc_pick_def = 0; xc_pv_off(); xc_inval(0, XC_STRIP_Y, XC_W - 1, XC_H - 1); }
        else if (xc_sel_slot >= 0) xc_sel(-1);
        else if (xc_strip && xc_tab != XC_T_MENU) { xc_tab = XC_T_MENU; xc_sfocus = 0; xc_kroom = 0; xc_rows(17, 24); }
        else xc_strip_set(!xc_strip);
        return;
    }
    if (xc_dir(sc, &ddx, &ddy) || sc == XC_K_PGUP || sc == XC_K_PGDN) a = 0;   /* keypad keys under NumLock are not digits */
    if (sc == XC_K_PGUP || sc == XC_K_PGDN || (a >= '1' && a <= '6')) {
        if (!xc_strip) xc_strip_set(1);
        xc_tab = a >= '1' && a <= '6' ? a - '1' : (xc_tab + (sc == XC_K_PGUP ? XC_NTABS - 1 : 1)) % XC_NTABS;
        xc_sfocus = 0; xc_kroom = 0;
        xa_sfx(XA_SFX_PAGE);
        xc_rows(17, 24);
        return;
    }
    if (sc == XC_K_DEL && xc_sel_slot >= 0) { n = xc_sel_slot; xc_sel(-1); xc_did(xt_cmd_remove((XTWord)n), XA_SFX_REMOVE); return; }
    if (a == 'c' || a == 'C') {
        if (xc_pick_def) {
            n = xt_def((XTWord)xc_pick_def) ? xt_def((XTWord)xc_pick_def)->nvar : 1;
            xc_pick_var = n > 1 ? (xc_pick_var + 1) % n : 0;
            xa_sfx(XA_SFX_CLICK);
            xc_inval(0, XC_STAT_Y, XC_W - 1, XC_H - 1);
            if (xc_pv_on) xc_room_hover(xc_px, xc_py);
            return;
        }
        if (xc_sel_slot >= 0) xc_did(xt_cmd_cycle((XTWord)xc_sel_slot), XA_SFX_CLICK);
        return;
    }
    if (a == '[' && xc_sel_slot >= 0) { xc_did(xt_cmd_order((XTWord)xc_sel_slot, XT_ORD_DOWN), XA_SFX_CLICK); return; }
    if (a == ']' && xc_sel_slot >= 0) { xc_did(xt_cmd_order((XTWord)xc_sel_slot, XT_ORD_UP), XA_SFX_CLICK); return; }
    if (a == 'n' || a == 'N') { xa_next(); xc_rows(17, 24); return; }
    if (a == 'p' || a == 'P') { xa_prev(); xc_rows(17, 24); return; }
    if (a == ' ') { xa_toggle(); xc_rows(17, 24); return; }
    if (a == 'm' || a == 'M') { xa_set_music(!xa_music()); xc_rows(17, 24); return; }
    if (a == 'f' || a == 'F') { ovl_xc_leave(1); return; }
    if (!xc_dir(sc, &ddx, &ddy)) {
        if (sc == XC_K_ENTER) {
            if (xc_kroom || !xc_strip) { xc_ui_click(xc_px, xc_py, 1, 0); xc_ui_click(xc_px, xc_py, 0, 1); }
            else if (xc_tab > XC_T_LIGHTS || xc_sfocus < xc_ncells()) ovl_xc_strip_do(xc_sfocus);
        }
        return;
    }
    dx = ddx; dy = ddy;
    if (!xc_kroom && xc_strip) {                /* move the strip's focus */
        n = xc_ncells();
        if (!n) return;
        step = xc_tab <= XC_T_LIGHTS ? (dy ? 8 : 1) : 1;
        xc_sfocus = (xc_sfocus + (dx + dy < 0 ? n * 8 - step : step)) % n;
        xc_rows(17, 24);
        return;
    }
    step = sh & 3 ? 16 : 4;
    if (xc_sel_slot >= 0 && !xc_pick_def) { xc_nudge(dx * (sh & 3 ? 8 : 2), dy * (sh & 3 ? 8 : 2)); return; }
    xc_ptr_move(xc_px + dx * step, xc_py + dy * step);
    xc_ui_drag(xc_px, xc_py);
}

static int xc_dir(int scan, int *dx, int *dy)
{
    *dx = 0; *dy = 0;
    if (scan == XC_K_LEFT) *dx = -1;
    else if (scan == XC_K_RIGHT) *dx = 1;
    else if (scan == XC_K_UP) *dy = -1;
    else if (scan == XC_K_DOWN) *dy = 1;
    else return 0;
    return 1;
}

void xc_ui_key(int key)
{
    int a, sc;
    a = key & 0xFF; sc = (key >> 8) & 0xFF;
    if (a == 0xE0) a = 0;
    if (xc_ask) { ovl_xc_key_ask(sc); return; }
    if (xc_screen == XC_S_CELEB) {
        if (sc == XC_K_ESC || sc == XC_K_ENTER || a == ' ') { xc_strip = 1; xc_go(XC_S_EDIT); }
        return;
    }
    if (xc_screen == XC_S_EDIT) { xc_key_edit(a, sc, xc_shift()); return; }
    ovl_xc_key_panel(a, sc);
}

/* ---- the mouse --------------------------------------------------------------------- */
static void ovl_xc_click_panel(int x, int y)
{
    int row, col, i;
    row = y >> 3; col = x >> 3;
    if (xc_screen == XC_S_WELCOME) {
        if (row >= 7 && row <= 19 && !(row & 1) == 0) {
            i = (row - 7) >> 1;
            if (i == xc_wsel) ovl_xc_welcome_do(i);
            else if (xc_welcome_ok(i)) { xc_wsel = i; xc_rows(6, 21); }
        }
        return;
    }
    if (xc_screen == XC_S_ROOMS || xc_screen == XC_S_TREES) {
        if (row >= 4 && row <= 18 && col < 18 && !(row & 1)) {
            i = (xc_pk_sel & 8) + ((row - 4) >> 1);
            if (i == xc_pk_sel) ovl_xc_use_pick();
            else { xc_pk_sel = i; xc_pk_t = os88_ticks(); xc_inval_all(); }
        } else if (row == 1 && col >= 29) { xc_pk_sel = (xc_pk_sel + 8) % 16; xc_pk_t = os88_ticks(); xc_inval_all(); }
        else if (row == 21) ovl_xc_use_pick();
        else if (row == 22) ovl_xc_key_panel(27, XC_K_ESC);
        return;
    }
    if (xc_screen == XC_S_SLOTS) {
        if (row >= 4 && row < 16) {
            i = (row - 4) / 3;
            if (i == xc_sl_sel) ovl_xc_slot_do();
            else { xc_sl_sel = i; xc_rows(3, 17); }
        } else if (row == 21) xc_go(xc_back);
        return;
    }
    if (xc_screen == XC_S_SETTINGS) {
        if (row >= 4 && row < 4 + 2 * XC_ST_N && !(row & 1)) {
            i = (row - 4) >> 1;
            if (i != xc_st_sel) { xc_st_sel = i; xc_inval_all(); }
            else ovl_xc_settings_change(1);
        } else if (row == 23) { ovl_xc_cfg_save(); xc_go(xc_back); }
        return;
    }
    if (xc_screen == XC_S_HELP) {
        if (row == 23 && col < 13) { xc_help_pg = !xc_help_pg; xc_inval_all(); }
        else xc_go(xc_back);
    }
}

static void ovl_xc_click_ask(int x, int y)
{
    int i, c, col;
    if (y < 112 || y > 119) return;
    col = x >> 3; c = 4;
    for (i = 0; i < xc_ask_nb; i++) {
        if (col >= c && col < c + xc_len(xc_ask_b[i])) { ovl_xc_ask_answer(i); return; }
        c += xc_len(xc_ask_b[i]) + 2;
    }
}

static void ovl_xc_click_strip(int x, int y)
{
    int i, n, row, col, t;
    xc_kroom = 0;
    if (y < XC_CELL_Y) {
        for (t = 0; t < XC_NTABS; t++)
            if (x >> 3 >= xc_tabcol[t] && x >> 3 < xc_tabcol[t + 1]) {
                if (t != xc_tab) { xc_tab = t; xc_sfocus = 0; xa_sfx(XA_SFX_PAGE); }
                xc_rows(17, 24);
            }
        return;
    }
    if (y >= XC_STAT_Y) return;
    n = xc_ncells();
    if (xc_tab <= XC_T_LIGHTS) {
        i = (xc_sfocus / XC_CELLS) * XC_CELLS + ((y - XC_CELL_Y) / XC_CELL_H) * 8 + x / XC_CELL_W;
        if (x >= 296 && y >= 184 && n > XC_CELLS) { xc_sfocus = xc_sfocus < XC_CELLS ? XC_CELLS : 0; xc_rows(17, 24); return; }
        if (i < n) { xc_sfocus = i; ovl_xc_strip_do(i); }
        return;
    }
    row = y >> 3; col = x >> 3;
    for (i = 0; i < n; i++) {
        t = xc_tab - XC_T_SCENE;
        if (row == xc_it_rc[t][i][0] && col >= xc_it_rc[t][i][1]
            && col < xc_it_rc[t][i][1] + xc_len(xc_item_label(i))) {
            xc_sfocus = i; ovl_xc_strip_do(i); return;
        }
    }
}

/* down / up are the buttons that went down or up at this poll (bit 0 left,
 * bit 1 right) */
void xc_ui_click(int x, int y, int down, int up)
{
    if (xc_screen == XC_S_CELEB) { if (down) { xc_strip = 1; xc_go(XC_S_EDIT); } return; }
    if (xc_ask) { if (down & 1) ovl_xc_click_ask(x, y); return; }
    if (xc_screen != XC_S_EDIT) { if (down & 1) ovl_xc_click_panel(x, y); return; }
    if (down & 2) {                             /* right: put the pick down, or the strip */
        if (xc_pick_def) { xc_pick_def = 0; xc_pv_off(); xc_inval(0, XC_STRIP_Y, XC_W - 1, XC_H - 1); }
        else xc_strip_set(!xc_strip);
        return;
    }
    if (down & 1) {
        if (!xc_in_room(y)) ovl_xc_click_strip(x, y);
        else { xc_kroom = 1; xc_room_press(x, y); }
    }
    if (up & 1) xc_room_release(x, y);
}

void xc_ui_drag(int x, int y)
{
    if (xc_screen != XC_S_EDIT || xc_ask) return;
    if (!xc_strip && xc_drag < 0 && y >= XC_H - 2 && !xc_pick_def) { xc_strip_set(1); return; }
    xc_room_hover(x, y);
}

/* the loop's pulse: a message's end, a picker's preview once the focus rests */
void xc_ui_tick(void)
{
    int r, kind;
    if (xc_msg && (unsigned)(os88_ticks() - xc_msg_t) > 54) {
        xc_msg = 0;
        xc_inval(0, xc_screen == XC_S_EDIT ? XC_STAT_Y : XC_STAT_Y - 8, XC_W - 1, XC_H - 1);
    }
    if ((xc_screen == XC_S_ROOMS || xc_screen == XC_S_TREES) && xc_pk_shown != xc_pk_sel
        && (unsigned)(os88_ticks() - xc_pk_t) > 9 && !xc_busy_q()) {
        kind = xc_screen == XC_S_TREES ? XP_KIND_TREE : XP_KIND_ROOM;
        xc_pk_shown = xc_pk_sel;
        r = xc_preview_load(kind, xc_pk_sel + 1);
        if (r && !xc_ask) ovl_xc_pack_fail(XC_R_PREVIEW);
        xc_inval(152, 24, XC_W - 1, 127);
    }
    (void)xc_msg_up;
}

/* ---- the bracket's first and last words (cold) --------------------------------------- */
void ovl_xc_begin(void)
{
    xc_ptr_build();
    xc_ptr_move(xc_px, xc_py);
    xc_inval_all();
    if (xa_music() && !xt_readonly) xa_start();
    xc_wsel = xc_welcome_ok(1) ? 1 : 0;
    if (xc_back_msg) {                  /* the window would not start: back where you were */
        if (xt_room && xc_left_from != XC_S_WELCOME) ovl_xc_enter_editor();
        else xc_go(XC_S_WELCOME);       /* qa2-21: not an empty editor */
        xc_status(xc_back_msg);
        xc_back_msg = 0;
        if (xt_room) xt_kick();         /* its art, freed for the window, is owed */
        return;
    }
    if (xc_img) { ovl_xc_loaded(ovl_xc_apply()); return; }        /* the hand-off's step 2 */
    if (xc_img_lost) { xc_img_lost = 0; xc_status(xc_ferr(XT_F_CORRUPT)); }
}

void ovl_xc_end(void)
{
    xa_stop();
    ovl_xc_cfg_save();
}
