/* dm_win.c - the window on the desktop (SPEC.md 153.4, 153.5): it opens the
 * game, and it holds the serial port, which may only be opened from here. */

unsigned dm_load(void *buf, unsigned cap);      /* dm_file.inc */
int dm_save(const void *buf, unsigned n);
int dm_ck_room(void);
const char *bp_ck_msg(void);

#define CON_W  456                      /* the content: 252 rows, or 136 on a CGA */
#define WIN_W  (CON_W + 2)
#define WIN_H  (252 + 20)
#define WIN_HS (136 + 20)
#define SAVE_N (sizeof(struct save) + sizeof(struct match))
#define P_COL  26                       /* the pictures' parts (domino.asm) */
#define P_BW   27

static void *win;
static int starting, no_timer, port;            /* port 0 Automatic, 1, 2, PORT_ROOM */
static int room;                        /* opened from a WireGames room (153.8) */
static unsigned char kept;              /* opt.who as the file had it */
static unsigned char sbuf[512];
static struct os88_pt org;
static int prefer[6] = { WIN_W, WIN_H, WIN_W, WIN_H, WIN_W, WIN_HS };

static const char *const about[] = {
    "Cuban Dominoes", "", "Double nine, four seats, two pairs.",
    "One to four players at one computer,", "or two on a cable or in a WireGames", "room.", 0 };

static const char *game_items[] = { "Play" };
static const char *cable_items[] = { "Automatic", "COM1", "COM2", "Disconnect", "Room Match" };
static struct os88_menuset menus = { "Dominoes", 0, 2,
    { { "Game", game_items, 1 }, { "Cable", cable_items, 4 } } };

/* ---- the layout (153.7). Everything is from the content's corner ------------- */
#define TXT_X  176
#define TXT_N  33
#define ROWS   7                        /* six lines of steps, then the note */
static struct os88_video scr;
static int big, colour;                 /* more than 200 rows; 4 planes or more */
static int pic_y, pic_h, cap_y, cap_h, pan_y, pan_b, row_y, row_h, btn_y, btn_h;
static int ch_h, ch_y[4];               /* chairs: their height and tops, by seat */
static const int ch_x[4] = { 67, 118, 67, 16 };
static const char *note;                /* the panel's last line */
static int pics;                        /* the pictures' part, 0 none */

static int card(void) { return opt.who >> 4; }
static int card_x(int i) { return 8 + i * 152; }
static void layout(void)
{
    os88_wm_content(win, &org);
    os88_wm_display(win, &scr);
    big = scr.h > 250;
    colour = scr.bpp >= 4;
    pic_y = big ? 8 : 3;     pic_h = big ? 64 : 32;
    cap_y = big ? 74 : 37;   cap_h = big ? 14 : 10;
    pan_y = big ? 94 : 49;   pan_b = big ? 246 : 133;
    row_y = big ? 103 : 53;  row_h = big ? 16 : 9;
    btn_y = big ? 222 : 118; btn_h = big ? 18 : 13;
    ch_h = big ? 24 : 19;
    ch_y[2] = pan_y + (big ? 8 : 3);
    ch_y[0] = pan_b - (big ? 8 : 3) - ch_h;
    ch_y[1] = ch_y[3] = (ch_y[0] + ch_y[2]) >> 1;
}
static int may_draw(void)               /* outside a paint: only what shows */
{
    if (!os88_win_visible(win)) return 0;
    layout();
    return os88_wm_clip_set(win) == 0;
}
static void ink(int c, int mono) { os88_set_color(colour ? c : mono); }
static void rect(int x1, int y1, int x2, int y2) { os88_gfx_frame(org.x + x1, org.y + y1, org.x + x2, org.y + y2); }
static void fill(int x1, int y1, int x2, int y2) { os88_gfx_fill(org.x + x1, org.y + y1, org.x + x2, org.y + y2); }
static void text(int x, int y, const char *s, int fore, int back) { os88_font_run(org.x + x, org.y + y, s, fore, back); }

/* ---- the three cards ---------------------------------------------------------- */
static void tile(int x, int y, int a, int b)    /* no pictures: a domino */
{
    static const unsigned pips[10] = { 0, 0x10, 0x101, 0x111, 0x145, 0x155, 0x16d, 0x17d, 0x1ef, 0x1ff };
    int h, i, px, py;
    os88_set_color(OS88_BLACK);
    rect(x, y, x + 57, y + 29);
    fill(x + 29, y + 4, x + 29, y + 25);
    for (h = 0; h < 2; h++) {
        for (i = 0; i < 9; i++)
            if (pips[h ? b : a] & (1 << i)) {
                px = x + h * 28 + 5 + (i % 3) * 8;
                py = y + 5 + (i / 3) * 8;
                fill(px, py, px + 3, py + 3);
            }
    }
}
/* dm_font is the game's and is filled again at each entry: here, a band */
#define BAND 16
static const unsigned pic_at[3] = { 0, 17 * 64, 2 * 17 * 64 };    /* ...in one plane */
static void picture(int i)
{
    int x, y, r, n;
    unsigned seg, at;
    unsigned char *to;
    x = card_x(i);
    seg = pics ? os88_part_seg(pics) : 0;
    if (seg && pics == P_BW) {
        at = pic_at[i];
        if (!big) at = (at >> 1) + 3 * 17 * 64;
        if (!os88_gfx_blit1_seg(seg, at, 17, org.x + x, org.y + pic_y, 136, pic_h)) return;
    } else if (seg && big) {
        at = pic_at[i] << 2;
        for (y = 0; y < pic_h; y += BAND) {
            to = dm_font;
            for (n = 0; n < 4; n++) {
                os88_seg_get(to, seg, at, 17 * BAND);
                to += 17 * BAND;
                at += 17 * 64;
            }
            at -= 4 * 17 * 64 - 17 * BAND;
            if (!os88_gfx_blitp(dm_font, 17 * BAND, 17, org.x + x, org.y + pic_y + y, 136, BAND)) continue;
            to = dm_font;
            for (r = 0; r < BAND; r++, to += 17) {
                dm_pack(to, 17 * BAND, 17, (unsigned char *)tb);
                os88_gfx_blit4(tb, 68, org.x + x, org.y + pic_y + y + r, 136, 1);
            }
        }
        return;
    }
    tile(x + 39, pic_y + ((pic_h - 30) >> 1), i == 2 ? 2 : i ? 4 : 1, i == 2 ? 2 : i ? 1 : 9);
}
static const char *const cap[3] = { "     Just me     ", "  Friends here   ", "  Two computers  " };
static void draw_card(int i)
{
    int x, on;
    x = card_x(i);
    on = i == card();
    ink(on ? OS88_BLUE : OS88_WHITE, on ? OS88_BLACK : OS88_WHITE);
    rect(x - 2, pic_y - 2, x + 137, cap_y + cap_h + 1);
    ink(on ? OS88_BLUE : OS88_BLACK, OS88_BLACK);
    rect(x - 1, pic_y - 1, x + 136, cap_y + cap_h);
    if (big) {
        ink(on ? OS88_BLUE : OS88_WHITE, on ? OS88_BLACK : OS88_WHITE);
        fill(x, cap_y - 2, x + 135, cap_y + 2);
        fill(x, cap_y + 11, x + 135, cap_y + cap_h - 1);
    } else {
        ink(on ? OS88_BLUE : OS88_WHITE, on ? OS88_BLACK : OS88_WHITE);
        fill(x, pic_y + pic_h, x + 135, cap_y);
        fill(x, cap_y + 9, x + 135, cap_y + cap_h - 1);
    }
    text(x, cap_y + (big ? 3 : 1), cap[i], on ? OS88_WHITE : OS88_BLACK, on ? (colour ? OS88_BLUE : OS88_BLACK) : OS88_WHITE);
}

/* ---- the panel: its diagram ------------------------------------------------------ */
static void chair(int s)
{
    int x, y, on, back;
    const char *n;
    x = ch_x[s]; y = ch_y[s];
    on = card() == W_HERE ? (opt.who >> s) & 1 : !s;
    n = !on ? robot[s] : card() == W_HERE ? "PERSON" : "YOU";
    back = on ? (colour ? OS88_RED : OS88_BLACK) : OS88_WHITE;
    os88_set_color(back);
    fill(x + 1, y + 1, x + 48, y + ch_h - 2);
    os88_set_color(OS88_BLACK);
    rect(x, y, x + 49, y + ch_h - 1);
    t0(); tnum(s + 1, 0);
    text(x + 21, y + (big ? 3 : 1), tb, on ? OS88_WHITE : OS88_BLACK, back);
    text(x + 1 + ((48 - slen(n) * 8) >> 1), y + (big ? 13 : 10), n, on ? OS88_WHITE : OS88_BLACK, back);
}
static void computer(int x, int y, int on, const char *s)
{
    int h;
    h = big ? 34 : 24;
    os88_set_color(OS88_BLACK);
    rect(x, y, x + 45, y + h);
    rect(x + 1, y + 1, x + 44, y + h - 1);
    ink(on ? OS88_GREEN : OS88_WHITE, on ? OS88_BLACK : OS88_WHITE);
    fill(x + 5, y + 4, x + 40, y + h - 4);
    os88_set_color(on ? OS88_WHITE : OS88_BLACK);
    fill(x + 14, y + (h >> 1) - 4, x + 31, y + (h >> 1) + 4);
    os88_set_color(on ? OS88_BLACK : OS88_WHITE);
    fill(x + 22, y + (h >> 1) - 3, x + 23, y + (h >> 1) + 3);
    os88_set_color(OS88_BLACK);
    rect(x - 2, y + h + 2, x + 47, y + h + (big ? 10 : 7));
    text(x + ((46 - slen(s) * 8) >> 1), y + h + (big ? 15 : 10), s, OS88_BLACK, OS88_WHITE);
}
static const char *const port_name[4] = { "Auto", "COM1", "COM2", "Room" };
static void draw_cable(void)            /* the two machines and what is between */
{
    int y, x, up;
    up = link_state == LS_UP;
    y = pan_y + (big ? 42 : 14);
    computer(18, y, 1, "HERE");
    computer(120, y, up, "THERE");
    y += big ? 40 : 28;
    os88_set_color(OS88_WHITE);
    fill(68, y, 115, y + 2);
    ink(up ? OS88_RED : OS88_BLACK, OS88_BLACK);
    if (up) fill(68, y, 115, y + 2);
    else for (x = 68; x < 112; x += 12) fill(x, y, x + 5, y + 2);
    text(76, y + (big ? 9 : 6), port_name[port], OS88_BLACK, OS88_WHITE);
}
static void draw_diagram(void)
{
    int i;
    if (card() == W_CABLE) { draw_cable(); return; }
    ink(OS88_GREEN, OS88_BLACK);
    fill(70, ch_y[2] + ch_h + 2, 113, ch_y[0] - 3);
    os88_set_color(OS88_WHITE);
    i = (ch_y[0] + ch_y[2] + ch_h) >> 1;
    fill(80, i - 4, 102, i + 4);
    os88_set_color(OS88_BLACK);
    fill(91, i - 3, 91, i + 3);
    for (i = 0; i < 4; i++) chair(i);
}

/* ---- ...its steps ----------------------------------------------------------------- */
static const char *const steps[4][6] = {
    { "You take chair 1. LOLA, opposite,", "is your partner. CHUCHO and PEPE", "are the other pair.",
      "Match a tile to either end of the", "line. F1 in the game explains all", "the rules and the keys." },
    { "1 Click a chair or press 1 to 4:", "  a person or the computer.", "2 Chairs 1 and 3 are TEAM A,",
      "  chairs 2 and 4 are TEAM B.", "3 Press Play. At your turn press", "  ENTER to turn your tiles up." },
    { "1 Join the two serial ports with", "  a null modem cable.", "2 Open Dominoes on both, and",
      "  press Connect on both.", 0, 0 },
    { "1 Room match: over the network,", "  with no cable.", "2 Both connect by themselves. If",
      "  not, press Connect on both.", 0, 0 } };
static int in_room(void) { return card() == W_CABLE && port == PORT_ROOM; }
static const char *step_line(int i)
{
    const char *s;
    s = steps[in_room() ? 3 : card()][i];
    if (s) return s;
    if (i == 4 && in_room()) {
        if (link_state == LS_SEEK) return dm_ck_room() == 2 ? "3 Calling the other computer..." : "3 Waiting for the network...";
        if (link_state == LS_LOST) return "3 It went quiet: waiting for it.";
    }
    if (i == 4) {
        if (link_state == LS_SEEK) return "3 Looking for the other computer";
        if (link_state == LS_UP) return "3 They have found each other.";
        if (link_state == LS_LOST) return "3 It went quiet: check the cable";
        return "3 Wait until they find each other";
    }
    if (link_state != LS_UP) return "4 Press Play on both.";
    return link_host ? "4 Press Play on both. You deal." : "4 Press Play on both. They deal.";
}
static const char *note_line(void)
{
    static const char *const people[5] = { "", "", "Two people, two computer players.",
        "Three people, a computer player.", "Four people." };
    if (note) return note;
    if (card() == W_CABLE) {
        if (link_state != LS_UP) return "";
        if (link_match) return "Your match is waiting.";
        return link_host ? "Your menu has partners or rivals." : "The other menu has the settings.";
    }
    if (m.phase == P_PLAY || m.phase == P_HAND) return "Your match is waiting.";
    return card() == W_HERE ? people[heads(opt.who & 15)] : "";
}
static void draw_row(int i)
{
    int now_at;
    const char *s;
    s = i == ROWS - 1 ? note_line() : step_line(i);
    t0(); ts(s); tpad(TXT_N);
    text(TXT_X, row_y + i * row_h, tb, i == ROWS - 1 && colour ? OS88_BLUE : OS88_BLACK, OS88_WHITE);
    if (card() != W_CABLE || i == ROWS - 1) return;
    now_at = link_state == LS_OFF ? 2 : link_state == LS_UP ? 5 : 4;    /* the step they are at */
    if (i != now_at) return;
    tb[1] = 0;
    text(TXT_X, row_y + i * row_h, tb, OS88_WHITE, colour ? OS88_RED : OS88_BLACK);
}

/* ---- ...and its buttons --------------------------------------------------------------- */
static void button(int i, const char *s, int off)
{
    int x;
    x = TXT_X + i * 92;
    os88_set_color(OS88_BLACK);
    if (off) os88_gfx_pen(1);
    rect(x, btn_y, x + 83, btn_y + btn_h - 1);
    if (!i) rect(x + 1, btn_y + 1, x + 82, btn_y + btn_h - 2);      /* ENTER's */
    t0(); tpad((10 - slen(s)) >> 1); ts(s); tpad(10);
    text(x + 2, btn_y + ((btn_h - 8) >> 1), tb, off ? OS88_DGRAY : OS88_BLACK, OS88_WHITE);
    if (off) os88_gfx_pen(0);
}
/* a room's Play waits for its port, which no bracket may open, and for the peer */
static int play_off(void) { return in_room() && link_state < LS_UP; }
static void draw_buttons(void)
{
    button(0, "Play", play_off());
    game_items[0] = play_off() ? "\1Play" : "Play";
    if (card() != W_CABLE) return;
    button(1, link_state == LS_OFF ? "Connect" : "Disconnect", 0);
    t0(); ts("Port: "); ts(port_name[port]);
    os88_memcpy(sbuf, tb, 12);
    button(2, (const char *)sbuf, 0);
}

void os88_paint(void *w)
{
    int i;
    (void)w;
    layout();
    for (i = 0; i < 3; i++) { picture(i); draw_card(i); }
    ink(OS88_BLUE, OS88_BLACK);
    rect(6, pan_y, 449, pan_b);
    draw_diagram();
    for (i = 0; i < ROWS; i++) draw_row(i);
    draw_buttons();
}
static void tell(const char *s)         /* the panel's last line says this */
{
    note = s;
    if (may_draw()) draw_row(ROWS - 1);
}
static void show_cable(void)            /* the link moved on */
{
    int i;
    if (card() != W_CABLE || !may_draw()) return;
    draw_cable();
    for (i = 2; i < ROWS; i++) if (i != 3) draw_row(i);
    draw_buttons();
}
static void pick_card(int i)
{
    int was, k;
    was = card();
    if (i == was) return;
    if (link_state >= LS_UP) { tell("Press Disconnect first."); return; }
    link_close();
    if (i == W_HERE && heads(opt.who & 15) < 2) opt.who = PARTNERS;
    opt.who = (unsigned char)(i << 4 | (opt.who & 15));
    note = 0;
    if (!may_draw()) return;
    draw_card(was);
    draw_card(i);
    if (i == W_CABLE || was == W_CABLE) {
        os88_set_color(OS88_WHITE);
        fill(7, pan_y + 1, TXT_X - 1, pan_b - 1);
        fill(TXT_X + 92, btn_y, 448, btn_y + btn_h - 1);
        draw_diagram();
        draw_buttons();
    } else for (k = 0; k < 4; k++) chair(k);
    for (k = 0; k < ROWS; k++) draw_row(k);
}
static void sit(int s)                  /* a person, or the computer */
{
    if (card() != W_HERE) return;
    if (heads((opt.who ^ (1 << s)) & 15) < 2) { tell("Two people at least, or Just me."); return; }
    opt.who ^= (unsigned char)(1 << s);
    note = 0;
    if (!may_draw()) return;
    chair(s);
    draw_row(ROWS - 1);
}

/* ---- the cable ------------------------------------------------------------------------- */
static int port_held(void)              /* the room's port, still ours */
{
    int r;
    r = dm_ck_room();
    return r == 1 || r == 2;
}
static int shown;                       /* what the window shows of the link */
static int link_look(void) { return dm_ck_room() * 16 + link_state * 2 + link_match; }
static void connect(int p)
{
    link_close();
    port = p;
    note = 0;
    link_open(port);
    if (link_state == LS_OFF) note = port_held() ? "The network is busy. Try again." : bp_ck_msg();
    else {
        /* without a timer a search cannot move on, and a named port is
         * still good: the game itself talks (kern_small) */
        no_timer = os88_wm_timer(win, 2) != 0;
        if (room && !link_room) { note = "The room match is left for now."; shown = link_look(); }
        if (no_timer && (!port || link_room)) { link_close(); note = "Choose the port: COM1 or COM2."; }
        else if (no_timer) note = "Now press Play on both.";
    }
    show_cable();
}
static void disconnect(void)
{
    link_close();
    note = 0;
    show_cable();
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
    if (opt.who > 0x2f || heads(opt.who & 15) < 2) opt.who = PARTNERS;     /* (an older file) */
    os88_memcpy(&m, sbuf + sizeof(struct save), sizeof(struct match));
    if (!match_ok()) { os88_memset(&m, 0, sizeof(struct match)); m.chlo = 1; }
}
static int save_write(void)
{
    os88_memcpy(sbuf, &opt, sizeof(struct save));
    os88_memcpy(sbuf + sizeof(struct save), &m, sizeof(struct match));
    /* (a room chose its card, not the player) */
    if (room && card() == W_CABLE) ((struct save *)sbuf)->who = kept;
    /* a cable match cannot be gone on with alone */
    if (link_match || m.phase == P_MATCH) sbuf[sizeof(struct save)] = P_IDLE;
    return dm_save(sbuf, SAVE_N);
}

/* ---- into the bracket ---------------------------------------------------------- */
static int kd;
static int art_part;
static void get_pics(void)
{
    layout();
    pics = colour ? P_COL : P_BW;
    op_quiet = 1;
    if (os88_part_fetch(pics)) pics = 0;
    else os88_part_movable(pics);
    op_quiet = 0;
}
/* a part for the game; the window's pictures make room for it if they must */
int art_fetch(int i)
{
    int r;
    op_quiet = 1;
    r = os88_part_fetch(i);
    if (r && pics) {
        os88_part_drop(pics);
        pics = 0;
        r = os88_part_fetch(i);
    }
    op_quiet = 0;
    return r;
}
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
    i = art_fetch(adapter);
    if (i && adapter < A_HERC && (have & (1 << OS88_FSXM_CGA640))) {
        adapter = A_CGA;        /* no memory for colour: black and white then */
        i = art_fetch(adapter);
    }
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
    note = 0;
    if (!pics) get_pics();
    if (r || failed) { os88_toast("The screen is busy", 0); return; }
    if (save_write()) os88_toast("Match not saved", 0);
}
static void go(void)
{
    if (starting) return;
    if (play_off()) { tell(link_state == LS_OFF ? "Press Connect first." : "Not yet: no answer so far."); return; }
    if (card() == W_CABLE && !no_timer) {
        if (link_state == LS_OFF) { connect(port); return; }
        if (link_state == LS_SEEK) { tell("Not yet: still looking."); return; }
    }
    starting = 1;
    tell("Fetching the table and tiles...");
    if (os88_wm_wake(win)) starting = 0;
}

/* ---- events ------------------------------------------------------------------------ */
void os88_onkey(int ascii, int scan, void *w)
{
    (void)w;
    scan &= 255;
    if (ascii == 13 || ascii == ' ' || ascii == 'f' || ascii == 'F') go();
    else if (scan == 0x4b) pick_card(card() ? card() - 1 : 2);
    else if (scan == 0x4d || ascii == 9) pick_card(card() == 2 ? 0 : card() + 1);
    else if (ascii >= '1' && ascii <= '4') sit(ascii - '1');
}
void os88_onclick(int x, int y, void *w)
{
    int i;
    (void)w;
    layout();
    x -= org.x; y -= org.y;
    if (y < pan_y) {
        for (i = 0; i < 3; i++)
            if (x >= card_x(i) - 2 && x < card_x(i) + 138) { pick_card(i); return; }
        return;
    }
    if (y >= btn_y && y < btn_y + btn_h && x >= TXT_X) {
        i = (x - TXT_X) / 92;
        if (!i) { go(); return; }
        if (card() != W_CABLE) return;
        if (i == 1) { if (link_state == LS_OFF) connect(port); else disconnect(); }
        else if (link_state != LS_OFF) tell("Press Disconnect first.");
        else { if (++port > (room ? PORT_ROOM : 2)) port = 0; note = 0; show_cable(); }
        return;
    }
    for (i = 0; i < 4; i++)
        if (x >= ch_x[i] && x < ch_x[i] + 50 && y >= ch_y[i] && y < ch_y[i] + ch_h) { sit(i); return; }
}
void os88_oncmd(int item, int menu, void *w)
{
    (void)w;
    if (menu == 0) { go(); return; }
    pick_card(W_CABLE);
    if (item == 3) disconnect(); else connect(item == 4 ? PORT_ROOM : item);
}
void os88_ontimer(void *w)
{
    int k;
    (void)w;
    if (link_state == LS_OFF) {
        if (!port_held()) return;
        bp_ck_close();                  /* the card was busy: let go of it now */
        os88_wm_timer(win, 2);
        return;
    }
    link_poll();
    if (dm_ck_room() == 3) {            /* no card, no driver */
        link_close();
        note = bp_ck_msg();
        show_cable();
        return;
    }
    k = link_look();
    if (k != shown) { shown = k; note = 0; show_cable(); }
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
    room = bp_ck_match();               /* (the ticket is the entry proc's alone to read) */
    save_read();
    if (room) {
        kept = opt.who;
        opt.who = (unsigned char)(W_CABLE << 4 | (kept & 15));
        port = PORT_ROOM;
        menus.menu[1].nitems = 5;
    }
    win = os88_wm_create(88, 90, WIN_W, WIN_H, "Cuban Dominoes", &cls);
    if (!win) return 0;
    os88_wm_prefer(win, prefer);
    get_pics();
    os88_menu_set(win, &menus);
    if (room) {                         /* asked for here, opened by the first tick */
        link_open(port);
        os88_wm_timer(win, 2);
    }
    return win;
}
