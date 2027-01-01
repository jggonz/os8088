/* dm_win.c - the window on the desktop (SPEC.md 152.4, 152.5): it opens the
 * game, and it holds the serial port, which may only be opened from here. */

unsigned dm_load(void *buf, unsigned cap);      /* dm_file.inc */
int dm_save(const void *buf, unsigned n);

#define WIN_W 330
#define WIN_H 150
#define SAVE_N (sizeof(struct save) + sizeof(struct match))

static void *win;
static int starting, no_timer, port;            /* port 0 Automatic, 1, 2 */
static unsigned char sbuf[512];
static struct os88_pt org;

static const char *const about[] = {
    "Cuban Dominoes", "", "Double nine, four seats, two pairs.",
    "One player, or two on a null modem.", 0 };

static const char *game_items[] = { "Play" };
static const char *cable_items[] = { "Automatic", "COM1", "COM2", "Disconnect" };
static struct os88_menuset menus = { "Dominoes", 0, 2,
    { { "Game", game_items, 1 }, { "Cable", cable_items, 4 } } };

static const char *cable_line(void)
{
    if (link_state == LS_OFF) return "Cable: not connected";
    if (link_state == LS_UP) return link_match ? "Cable: match in progress" : "Cable: the other computer is there";
    if (link_state == LS_LOST) return "Cable: the other computer went quiet";
    return "Cable: looking for the other computer";
}

static void tile(int x, int y, int a, int b)
{
    static const unsigned pips[10] = { 0, 0x10, 0x101, 0x111, 0x145, 0x155, 0x16d, 0x17d, 0x1ef, 0x1ff };
    int h, i, px, py;
    os88_set_color(OS88_BLACK);
    os88_gfx_frame(x, y, x + 57, y + 29);
    os88_gfx_vline(x + 29, y + 4, y + 25);
    for (h = 0; h < 2; h++) {
        for (i = 0; i < 9; i++)
            if (pips[h ? b : a] & (1 << i)) {
                px = x + h * 28 + 5 + (i % 3) * 8;
                py = y + 5 + (i / 3) * 8;
                os88_gfx_fill(px, py, px + 3, py + 3);
            }
    }
}
static void status(const char *s)
{
    t0(); ts(s); tpad(38);
    os88_wm_content(win, &org);
    os88_font_run(org.x + 12, org.y + 106, tb, OS88_BLACK, OS88_WHITE);
}
void os88_paint(void *w)
{
    (void)w;
    os88_wm_content(win, &org);
    tile(org.x + 12, org.y + 12, 9, 6);
    tile(org.x + 70, org.y + 12, 6, 6);
    tile(org.x + 128, org.y + 12, 6, 2);
    os88_font_run(org.x + 200, org.y + 16, "Four seats,", OS88_BLACK, OS88_WHITE);
    os88_font_run(org.x + 200, org.y + 28, "double nine", OS88_BLACK, OS88_WHITE);
    os88_set_color(OS88_BLACK);
    os88_gfx_frame(org.x + 12, org.y + 56, org.x + 131, org.y + 81);
    os88_gfx_frame(org.x + 13, org.y + 57, org.x + 130, org.y + 80);
    os88_font_run(org.x + 56, org.y + 65, "Play", OS88_BLACK, OS88_WHITE);
    os88_font_run(org.x + 144, org.y + 65, "or press ENTER", OS88_BLACK, OS88_WHITE);
    status(cable_line());
}

/* ---- the save: the options, then the match if one is open ------------------ */
static void save_read(void)
{
    unsigned n;
    struct save *s;
    n = dm_load(sbuf, sizeof sbuf);
    s = (struct save *)sbuf;
    if (n != SAVE_N || s->sig != 'D' || s->ver != 1) return;
    if (s->target != 100 && s->target != 150 && s->target != 200) return;
    os88_memcpy(&opt, sbuf, sizeof(struct save));
    opt.level &= 1; opt.fast &= 1; opt.sound &= 1; opt.seating &= 1;
    os88_memcpy(&m, sbuf + sizeof(struct save), sizeof(struct match));
    if (!match_ok()) { os88_memset(&m, 0, sizeof(struct match)); m.chlo = 1; }
}
static int save_write(void)
{
    os88_memcpy(sbuf, &opt, sizeof(struct save));
    os88_memcpy(sbuf + sizeof(struct save), &m, sizeof(struct match));
    /* a cable match cannot be gone on with alone */
    if (link_match || m.phase == P_MATCH) sbuf[sizeof(struct save)] = P_IDLE;
    return dm_save(sbuf, SAVE_N);
}

/* ---- into the bracket ---------------------------------------------------------- */
static int kd;
static int art_part;
static int ready(void)          /* the best screen there is, and its pictures */
{
    int have, i, k;
    have = os88_fsx_pick(win, (1 << OS88_FSXM_VGA12) | (1 << OS88_FSXM_VGA0D)
        | (1 << OS88_FSXM_HERC) | (1 << OS88_FSXM_CGA640), &kd);
    k = kd & 255;
    if (have & (1 << OS88_FSXM_VGA12)) adapter = A_VGA;
    else if (k == OS88_VID_EGA && (have & (1 << OS88_FSXM_VGA0D))) adapter = A_EGA;
    else if (have & (1 << OS88_FSXM_HERC)) adapter = A_HERC;
    else if (have & (1 << OS88_FSXM_CGA640)) adapter = A_CGA;
    else { os88_toast("No screen for it", 0); return 0; }
    op_quiet = 1;
    i = os88_part_fetch(adapter);
    if (i && adapter < A_HERC && (have & (1 << OS88_FSXM_CGA640))) {
        adapter = A_CGA;        /* no memory for colour: black and white then */
        op_quiet = 1;
        i = os88_part_fetch(adapter);
    }
    op_quiet = 0;
    if (i) { os88_toast("Not enough memory", 0); return 0; }
    art_part = adapter;
    art = os88_part_seg(art_part);
    os88_seg_get(L, art, 0, DL_N * 2);
    dv_mono = (unsigned char)(L[DL_PL] == 1);
    dv_fh = (unsigned char)L[DL_FH];
    os88_seg_get(dm_font, art, L[DO_FONT], (unsigned)(0x65 * L[DL_FH]));
    if (L[DL_FH] == 8) dv_sysfont();
    return 1;
}
void os88_onwake(void *w)
{
    int r;
    (void)w;
    if (!starting) return;
    starting = 0;
    if (!ready()) return;
    os88_gfx_lock();
    r = os88_fsx_run(dm_bracket, win, kd & 0xff00);
    os88_gfx_unlock();
    os88_part_drop(art_part);
    art = 0;
    if (r || failed) { os88_toast("The screen is busy", 0); return; }
    if (save_write()) os88_toast("Match not saved", 0);
}
static void go(void)
{
    if (starting) return;
    starting = 1;
    status("One moment...");
    if (os88_wm_wake(win)) starting = 0;
}

/* ---- events ------------------------------------------------------------------------ */
void os88_onkey(int ascii, int scan, void *w)
{
    (void)scan; (void)w;
    if (ascii == 13 || ascii == ' ' || ascii == 'f' || ascii == 'F') go();
}
void os88_onclick(int x, int y, void *w)
{
    (void)w;
    os88_wm_content(win, &org);
    x -= org.x; y -= org.y;
    if (x >= 12 && x < 132 && y >= 56 && y < 82) go();
}
void os88_oncmd(int item, int menu, void *w)
{
    (void)w;
    if (menu == 0) { go(); return; }
    if (item == 3) link_close();
    else {
        link_close();
        port = item;
        link_open(port);
        if (link_state == LS_OFF) { status(bp_ck_msg()); return; }
        /* without a timer a search cannot move on, and a named port is
         * still good: the game itself talks (kern_small) */
        no_timer = os88_wm_timer(win, 2) != 0;
        if (no_timer && !port) { link_close(); status("Name the port: COM1 or COM2"); return; }
    }
    status(cable_line());
}
void os88_ontimer(void *w)
{
    static int shown;
    int k;
    (void)w;
    if (link_state == LS_OFF) return;
    link_poll();
    k = link_state * 2 + link_match;
    if (k != shown && os88_win_visible(win)) { shown = k; status(cable_line()); }
    os88_wm_timer(win, 2);
}
void os88_about(void *w) { os88_about_card(w, about); }
int os88_onclose(void *w)
{
    (void)w;
    os88_wm_timer(win, 0);
    link_close();
    return 1;
}
void os88_onmove(unsigned was, unsigned now_)
{
    (void)was; (void)now_;
    if (art) art = os88_part_seg(art_part);
}

static struct os88_class cls = { OS88_CLASS_LEN, 0,
    os88_t_paint, os88_t_onkey, os88_t_onclick, os88_t_about,
    os88_t_onwake, os88_t_onclose, 0, 0, 0, 0, os88_t_ontimer, 0, 0 };

void *os88_main(void)
{
    rules_init();
    m.chlo = 1;
    save_read();
    win = os88_wm_create(150, 120, WIN_W, WIN_H, "Cuban Dominoes", &cls);
    if (!win) return 0;
    os88_menu_set(win, &menus);
    return win;
}
