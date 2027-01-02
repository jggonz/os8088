/* dm_ui.c - the table, the title and the loop inside the bracket (SPEC.md
 * 153.2). Nothing here calls a desktop drawing slot: the screen is ours, and
 * dm_video.inc draws on it. Seats are absolute; a VIEW seat is counted from
 * the person at this machine: 0 me, 1 right, 2 partner, 3 left. */

void dv_modeset10(void);
void dv_palreg(int reg, int value);
void dv_dac(const unsigned char *rgb);
void dv_sysfont(void);
void dv_fill(int xb, int y, int wb, int h, int colour);
void dv_blit(unsigned seg, unsigned off, int stride, unsigned pstep, int xb, int y, int wb, int h);
void dv_text(int xb, int y, const char *s, int ink, int paper);
void dv_rect(int x1, int y1, int x2, int y2, int colour);
void dv_cur_show(int x, int y);
void dv_cur_hide(void);
void dm_pack(const unsigned char *planes, int step, int n, unsigned char *out);
int  dm_muldiv(int a, int b, int c);

#define A_VGA  0
#define A_EGA  1
#define A_HERC 2
#define A_CGA  3
int adapter;
unsigned dv_seg;
unsigned dv_row[480];
int dv_h, dv_wb, dv_cstep;
int dv_step = 2;                        /* dv_blit's rows apart, in dv_row's bytes */
unsigned char dv_mono, dv_fh;
unsigned char dm_font[0x65 * 13];
static int L[DL_N];
static unsigned art;                    /* the art part's segment */
static unsigned char fsi[OS88_FSI_SIZE];
static unsigned char pal[48];

/* options, kept in the save file */
struct save {
    unsigned char sig, ver;
    unsigned char level, target, fast, sound, seating;
    unsigned char who;                  /* bits 0-3 the chairs people take, 4-5 W_* */
};
#define W_ONE    0                      /* the window's cards, and what they mean */
#define W_HERE   1
#define W_CABLE  2
#define PARTNERS 5                      /* chairs 1 and 3 */
static struct save opt = { 'D', 1, L_FRIENDLY, 100, 0, 1, 0, PARTNERS };

static int me;                          /* the seat at this machine */
static int crowd;                       /* the seats people share it from, or 0 (153.6) */
static int cover;                       /* 0 my tiles are up, 1 down, 2 down and asking */
static int screen;                      /* PL_TITLE or PL_TABLE */
static int quit;
static unsigned due;                    /* the next thing happens then */
static unsigned now;

/* ---- text ---------------------------------------------------------------- */
static char tb[82];
static int tn;
static void t0(void) { tn = 0; tb[0] = 0; }
static void ts(const char *s) { while (*s && tn < 81) tb[tn++] = *s++; tb[tn] = 0; }
static void tpad(int n) { while (tn < n && tn < 81) tb[tn++] = ' '; tb[tn] = 0; }
static void tnum(int v, int w)          /* right-aligned in w */
{
    static char d[6];
    int n;
    n = 0;
    do { d[n++] = (char)('0' + v % 10); v /= 10; } while (v);
    while (w-- > n) ts(" ");
    while (n) { tb[tn++] = d[--n]; }
    tb[tn] = 0;
}
static int slen(const char *s) { int n; n = 0; while (*s++) n++; return n; }

/* ---- sound: one tone at a time, a list of (hertz, ticks) ------------------- */
static const int sfx_clack[] = { 1400, 1, 420, 1, 0, 0 };
static const int sfx_knock[] = { 150, 1, 0, 2, 150, 1, 0, 0 };
static const int sfx_no[] = { 120, 3, 0, 0 };
static const int sfx_win[] = { 523, 2, 659, 2, 784, 2, 1047, 4, 784, 2, 1047, 6, 0, 0 };
static const int sfx_lose[] = { 392, 3, 370, 3, 349, 3, 330, 7, 0, 0 };
static const int sfx_tie[] = { 330, 3, 0, 1, 330, 3, 0, 0 };
/* the title's montuno, written for this game: two bars of A minor to E7 */
static const int tune[] = {
    440, 2, 523, 2, 659, 2, 880, 2, 0, 2, 659, 2, 523, 2, 587, 4, 698, 2, 880, 2,
    1175, 2, 0, 2, 880, 2, 698, 2, 587, 2, 415, 2, 494, 2, 659, 2, 831, 2, 0, 2,
    659, 2, 494, 2, 659, 4, 587, 2, 523, 2, 494, 2, 0, 2, 523, 2, 494, 2, 415, 2,
    440, 2, 523, 2, 659, 2, 880, 2, 0, 2, 988, 2, 880, 2, 1047, 4, 880, 2, 698, 2,
    587, 2, 0, 2, 698, 2, 880, 2, 698, 2, 659, 2, 494, 2, 415, 2, 330, 2, 0, 2,
    415, 2, 494, 2, 587, 4, 523, 2, 494, 2, 440, 4, 0, 4, 0, 0 };
static const int *song;
static int song_at, song_loop;
static unsigned song_due;

static void sing(const int *s, int loop)
{
    if (!opt.sound) { song = 0; return; }
    song = s;
    song_at = 0;
    song_loop = loop;
    song_due = os88_ticks();
}
static void hush(void) { song = 0; os88_snd_tone(0, 0, 0x40); }
static void sing_tick(void)
{
    int hz, n;
    if (!song || (int)(now - song_due) < 0) return;
    hz = song[song_at];
    n = song[song_at + 1];
    if (!n) {
        if (!song_loop) { song = 0; return; }
        song_at = 0;
        return;
    }
    song_at += 2;
    song_due = now + n;
    if (hz) os88_snd_tone(hz, n, 0x40);
}

/* ---- pictures --------------------------------------------------------------- */
static int ms_x, ms_y, ms_on, ms_btn;   /* the pointer */
static unsigned ms_due;                 /* it is in use until then */
static int cur_up;                      /* ...is on the screen */
static void cur_off(void) { if (cur_up) { dv_cur_hide(); cur_up = 0; } }
static void cur_on(void) { if (ms_on > 1 && !cur_up) { dv_cur_show(ms_x, ms_y); cur_up = 1; } }

static void pic(unsigned off, int xb, int y, int wb, int h)
{
    dv_blit(art, off, wb, (unsigned)(wb * h), xb, y, wb, h);
}
/* side: 0 L, 1 R, 2 T, 3 B */
static void half(int side, int n, int xb, int y)
{
    pic(L[DO_HALF] + (unsigned)((side * 10 + n) * 3 * L[DL_CH] * L[DL_PL]), xb, y, 3, L[DL_CH]);
}
static void upright(int t, int xb, int y)
{
    int s, h;
    h = L[DL_HH];
    s = 4 * h * L[DL_PL];
    pic(L[DO_HAND] + (unsigned)(tlo[t] * s), xb, y, 4, h);
    pic(L[DO_HAND] + (unsigned)((10 + thi[t]) * s), xb, y + h, 4, h);
}

/* ---- the track (153.2) -------------------------------------------------------- */
static unsigned char cell[CHMAX], len[CHMAX];   /* a tile's first cell, cells */
static int cx, cy;                              /* where() answers */
static int cells;                               /* cells on the track */

static void where(int c)
{
    int r, k, n, p;
    n = L[DL_COLS];
    p = n + 2;
    r = 0;
    while (c >= p) { c -= p; r++; }
    k = 0;
    if (c >= n) { k = c - n + 1; c = n - 1; }
    if (r & 1) c = n - 1 - c;
    cx = L[DL_X0] + c * 3;
    cy = L[DL_Y0] + (r * 3 + k) * L[DL_CH];
}
/* may a double lie across here? not at a corner, nor between two rows */
static int across(int c)
{
    int n, r;
    n = L[DL_COLS];
    r = 0;
    while (c >= n + 2) { c -= n + 2; r++; }
    if (c >= n) return 0;
    if (c == 0 && r) return 0;
    return !(c == n - 1 && r < 3);
}
static int is_dbl(int i) { return tlo[m.tile[i]] == thi[m.tile[i]]; }

/* the line from cell s on, in order: the cell after it */
static int lay_from(int s)
{
    int i;
    for (i = m.chlo; i <= m.chhi; i++) {
        cell[i] = (unsigned char)s;
        len[i] = (unsigned char)(is_dbl(i) && across(s) ? 1 : 2);
        s += len[i];
    }
    return s;
}
static void lay_all(void)
{
    int s, e, i;
    if (m.chlo > m.chhi) return;
    if (m.chlo == m.chhi) { lay_from(L[DL_COLS] + 2 + (L[DL_COLS] >> 1) - 1); return; }
    e = 0;
    for (i = m.chlo; i <= m.chhi; i++) e += is_dbl(i) ? 1 : 2;
    s = (cells - e) >> 1;
    while (s > 1 && lay_from(s) > cells - 1) s--;
    lay_from(s);
}
/* the tile just played: 1 when the whole line had to be laid again */
static int lay_one(int end)
{
    int p;
    if (m.chlo == m.chhi) { lay_all(); return 0; }
    if (end) {
        p = cell[m.chhi - 1] + len[m.chhi - 1];
        len[m.chhi] = (unsigned char)(is_dbl(m.chhi) && across(p) ? 1 : 2);
        cell[m.chhi] = (unsigned char)p;
        if (p + len[m.chhi] <= cells - 1) return 0;
    } else {
        p = cell[m.chlo + 1] - 1;
        len[m.chlo] = (unsigned char)(is_dbl(m.chlo) && across(p) ? 1 : 2);
        p -= len[m.chlo] - 1;
        if (p >= 1) { cell[m.chlo] = (unsigned char)p; return 0; }
    }
    lay_all();
    return 1;
}

static void draw_tile(int i)
{
    int a, b, x, y, t;
    t = m.tile[i];
    a = tlo[t]; b = thi[t];
    if (!m.flip[i]) { a = b; b = tlo[t]; }
    where(cell[i]);
    x = cx; y = cy;
    if (len[i] == 1) {
        y -= L[DL_CH] >> 1;
        half(2, a, x, y);
        half(3, b, x, y + L[DL_CH]);
        return;
    }
    where(cell[i] + 1);
    if (cx > x) { half(0, a, x, y); half(1, b, cx, cy); }
    else if (cx < x) { half(1, a, x, y); half(0, b, cx, cy); }
    else { half(2, a, x, y); half(3, b, cx, cy); }
}

/* the arrow at an open end. how: 0 rub it out, 1 white, 2 gold */
static unsigned char mark_cell[2], mark_how[2];
static void mark(int end, int how)
{
    int c, n, x, y, d;
    if (m.chlo > m.chhi) return;
    if (end) { c = cell[m.chhi] + len[m.chhi]; n = c - 1; }
    else { c = cell[m.chlo] - 1; n = c + 1; }
    mark_cell[end] = (unsigned char)c;
    mark_how[end] = (unsigned char)how;
    where(c);
    x = cx; y = cy;
    if (!how) { dv_fill(x, y, 3, L[DL_CH], C_FELT); return; }
    where(n);
    d = cx > x ? 0 : cx < x ? 2 : cy > y ? 1 : 3;
    pic(L[DO_ARROW] + (unsigned)((how == 2 ? 4 + d : d) * 3 * L[DL_CH] * L[DL_PL]), x, y, 3, L[DL_CH]);
}
static void unmark(int end)             /* before the line grows */
{
    if (!mark_how[end]) return;
    where(mark_cell[end]);
    dv_fill(cx, cy, 3, L[DL_CH], C_FELT);
    mark_how[end] = 0;
}

static void draw_line(void)
{
    int i, top;
    top = L[DL_BANDY] + L[DL_BANDH];
    dv_fill(0, top, L[DL_W], L[DL_HANDY] - 3 - top, C_FELT);
    for (i = m.chlo; i <= m.chhi; i++) draw_tile(i);
    mark_how[0] = mark_how[1] = 0;
}

/* ---- names, racks, score --------------------------------------------------------- */
static const char *const robot[4] = { "TITO", "CHUCHO", "LOLA", "PEPE" };
static int peer_seat(void) { return link_host ? (link_seating ? 1 : 2) : 0; }
static int view(int seat) { return (seat - me) & 3; }
static const char *const person[4] = { "PLAYER 1", "PLAYER 2", "PLAYER 3", "PLAYER 4" };
static const char *const passes[4] = { "PLAYER 1 passes", "PLAYER 2 passes", "PLAYER 3 passes", "PLAYER 4 passes" };
static int person_at(int seat) { return (crowd >> seat) & 1; }
static int heads(int mask) { int n; for (n = 0; mask; mask >>= 1) n += mask & 1; return n; }
static void seat_people(void)           /* who is at this machine, for this match */
{
    crowd = 0;
    cover = 0;
    if (link_match) return;
    me = 0;
    if ((opt.who >> 4) != W_HERE || heads(opt.who & 15) < 2) return;
    crowd = opt.who & 15;
    cover = 1;
    while (!person_at(me)) me++;
}
static const char *name(int seat)
{
    if (person_at(seat)) return person[seat];
    if (seat == me) return "YOU";
    if (link_match && seat == peer_seat()) return link_seating ? "RIVAL" : "AMIGO";
    return robot[seat];
}

static const char *call[4];             /* what a seat is saying, by view */
static unsigned call_due[4];
static void draw_name(int v)
{
    int seat, hot, x, y, ink, paper, band;
    const char *s;
    if (!v) return;
    seat = (me + v) & 3;
    hot = m.phase == P_PLAY && m.turn == seat;
    s = call[v] ? call[v] : name(seat);
    band = dv_mono ? C_WHITE : C_WOOD;
    ink = dv_mono ? C_BLACK : C_IVORY;
    paper = band;
    if (hot || call[v]) { ink = dv_mono ? C_WHITE : C_BLACK; paper = dv_mono ? C_BLACK : C_GOLD; }
    x = L[DL_RX + v - 1];
    y = L[DL_BANDY] + ((L[DL_BANDH] - L[DL_FH] + 1) >> 1);
    t0(); ts(" "); ts(s); ts(" ");
    v = (20 - tn) >> 1;
    dv_fill(x, y, v, L[DL_FH], band);
    dv_fill(x + v + tn, y, 20 - v - tn, L[DL_FH], band);
    dv_text(x + v, y, tb, ink, paper);
}
static void draw_rack(int v)
{
    int n, i, x, y, h;
    n = m.left[(me + v) & 3];
    x = L[DL_RX + v - 1];
    h = L[DL_BACKH];
    y = L[DL_SCH] - L[DL_RAILH] - h;
    for (i = 0; i < n; i++) pic(L[DO_BACK], x + i * 2, y, 2, h);
    if (n < HANDSZ)
        dv_blit(art, L[DO_SCENE] + (unsigned)(y * L[DL_W] + x + n * 2), L[DL_W],
            (unsigned)(L[DL_W] * L[DL_SCH]), x + n * 2, y, 20 - n * 2, h);
}
/* the side the scores show first: mine, or TEAM A at a shared table */
static int ours(void) { return crowd ? 0 : me & 1; }
static void draw_score(void)
{
    int y, f;
    f = L[DL_FH];
    y = f > 8 ? 4 : 1;
    t0(); ts(crowd ? " TEAM A" : " US    "); tnum(m.score[ours()], 4); ts(" ");
    dv_text(1, y, tb, C_WHITE, C_BLACK);
    t0(); ts(crowd ? " TEAM B" : " THEM  "); tnum(m.score[1 - ours()], 4); ts(" ");
    dv_text(1, y + f, tb, C_WHITE, C_BLACK);
    dv_rect(8, y - 1, 8 + 12 * 8 - 1, y + 2 * f, C_GOLD);
}

static void hint(const char *s)         /* the status line's right half */
{
    int y;
    y = L[DL_STATY];
    dv_fill(33, y, L[DL_W] - 33, L[DL_STATH], C_BLACK);
    dv_text(L[DL_W] - 1 - slen(s), y + (L[DL_STATH] > L[DL_FH]), s, C_IVORY, C_BLACK);
}
static const char *said;
static void say(const char *s)          /* ...and its left */
{
    if (said == s) return;
    said = s;
    t0(); ts(" "); ts(s); tpad(33);
    dv_text(0, L[DL_STATY] + (L[DL_STATH] > L[DL_FH]), tb, C_GOLD, C_BLACK);
}

/* ---- my tiles ---------------------------------------------------------------------- */
static unsigned char ord[HANDSZ];       /* place on the glass -> slot */
static int sel, sel_end;                /* the place chosen, the end to play at */
static int my_turn;                     /* the glass shows that it is */
static int mine(int p) { return m.hand[me * HANDSZ + ord[p]]; }
static int fits(int p)                  /* bit 0 the chlo end, bit 1 the chhi one */
{
    int t;
    t = mine(p);
    if (t == NONE) return 0;
    return (tile_fits(t, 0) ? 1 : 0) | (tile_fits(t, 1) ? 2 : 0);
}
static void sort_hand(void)
{
    int i, j, k;
    for (i = 0; i < HANDSZ; i++) ord[i] = (unsigned char)i;
    for (i = 1; i < HANDSZ; i++)
        for (j = i; j > 0 && mine(j) < mine(j - 1); j--) {
            k = ord[j]; ord[j] = ord[j - 1]; ord[j - 1] = (unsigned char)k;
        }
}
static int hand_x(int p) { return L[DL_HANDX] + p * 5; }
static void frame(int p, int colour)
{
    int x, y, b;
    x = hand_x(p) * 8;
    y = L[DL_HANDY];
    b = y + 2 * L[DL_HH];
    dv_rect(x - 2, y - 2, x + 33, b, colour);
    if (L[DL_FH] > 8) dv_rect(x - 3, y - 3, x + 34, b + 1, colour);
}
static void draw_mine(int p)
{
    int t, x;
    t = mine(p);
    x = hand_x(p);
    if (t == NONE) dv_fill(x, L[DL_HANDY], 4, 2 * L[DL_HH], C_FELT);
    else upright(t, x, L[DL_HANDY]);
    frame(p, C_FELT);
    dv_fill(x + 1, L[DL_MARKY], 2, L[DL_MARKH], my_turn && fits(p) ? C_GOLD : C_FELT);
    if (my_turn && p == sel) frame(p, C_GOLD);
}
static void face_down(int p)
{
    int x, y, h;
    x = hand_x(p);
    y = L[DL_HANDY];
    h = 2 * L[DL_HH];
    dv_fill(x, y, 4, h, C_NAVY);
    dv_rect(x * 8 + 1, y + 1, x * 8 + 30, y + h - 2, C_GOLD);
    dv_rect(x * 8 + 6, y + (h >> 2), x * 8 + 25, y + h - 1 - (h >> 2), C_GOLD);
}
static void ask(void)                   /* whose tiles they are, over them */
{
    int y, h, f, w;
    f = L[DL_FH];
    w = 36;
    h = 2 * f + (f > 8 ? 13 : 5);
    y = L[DL_HANDY] + ((2 * L[DL_HH] - h) >> 1);
    f += f > 8 ? 2 : 1;
    w = (L[DL_W] - 36) >> 1;
    dv_fill(w, y, 36, h, C_BLACK);
    dv_rect(w * 8 + 1, y, w * 8 + 286, y + h - 1, C_GOLD);
    t0(); ts(person[me]); ts(", it is your turn");
    dv_text(w + 5, y + (f > 10 ? 6 : 2), tb, C_GOLD, C_BLACK);
    dv_text(w + 5, y + (f > 10 ? 6 : 2) + f, "ENTER turns your tiles up", C_WHITE, C_BLACK);
}
static void draw_hand(void)
{
    int p, y;
    y = L[DL_HANDY] - 3;
    dv_fill(0, y, L[DL_W], L[DL_STATY] - y, C_FELT);
    pic(L[DO_CUP], L[DL_CUPX], L[DL_CUPY], L[DL_CUPW], L[DL_CUPH]);
    pic(L[DO_CIG], L[DL_CIGX], L[DL_CIGY], L[DL_CIGW], L[DL_CIGH]);
    for (p = 0; p < HANDSZ; p++)
        if (mine(p) != NONE) { if (cover) face_down(p); else draw_mine(p); }
    if (cover == 2) ask();
}
static void show_ends(void)
{
    int f;
    f = my_turn ? fits(sel) : 0;
    if (m.chlo > m.chhi) return;
    mark(0, (f & 1) && !sel_end ? 2 : 1);
    mark(1, (f & 2) && sel_end ? 2 : 1);
}
static const char keys_play[] = "\x81\x82 Select  ENTER Play  F1 Help  ESC Menu";
static void prompt(void)
{
    if (my_turn && fits(sel) == 3 && m.chlo <= m.chhi && m.end[0] != m.end[1])
        say("YOUR TURN: \x83\x84 picks the end");
    else if (my_turn) say("YOUR TURN");
}
static void choose(int p, int end)
{
    int old, f;
    old = sel;
    sel = p;
    f = fits(p);
    if (end == 2) end = f == 1 ? 0 : 1;
    if (f && !(f & (end ? 2 : 1))) end = 1 - end;
    sel_end = end;
    cur_off();
    if (old != p) {
        if (my_turn) frame(old, C_FELT);
        dv_fill(hand_x(old) + 1, L[DL_MARKY], 2, L[DL_MARKH], my_turn && fits(old) ? C_GOLD : C_FELT);
        frame(p, C_GOLD);
    }
    show_ends();
    prompt();
}

/* a shared table turns to the next person, whose tiles stay down */
static void turn_to(int seat)
{
    int v, moved;
    cur_off();
    moved = seat != me;
    me = seat;
    cover = 2;
    my_turn = 0;
    if (moved) {
        sort_hand();
        sel = 0;
        for (v = 1; v < 4; v++) { call[v] = 0; draw_rack(v); draw_name(v); }
    }
    draw_hand();
    say("Only this player looks, please");
}
static void tiles_up(void)
{
    if (cover != 2) return;
    cur_off();
    cover = 0;
    draw_hand();
}

static void draw_table(void)
{
    int v, band;
    cur_off();
    screen = PL_TABLE;
    link_place = PL_TABLE;
    said = 0;
    dv_blit(art, L[DO_SCENE], L[DL_W], (unsigned)(L[DL_W] * L[DL_SCH]), 0, 0, L[DL_W], L[DL_SCH]);
    band = dv_mono ? C_WHITE : C_WOOD;
    dv_fill(0, L[DL_BANDY], L[DL_W], L[DL_BANDH], band);
    for (v = 1; v < 4; v++) {
        dv_fill(L[DL_RX + v - 1], L[DL_SCH] - L[DL_RAILH], 20, L[DL_RAILH], band);
        draw_rack(v);
        call[v] = 0;
        draw_name(v);
    }
    if (!dv_mono) {
        dv_fill(0, L[DL_BANDY] + L[DL_BANDH] - 1, L[DL_W], 1, C_BLACK);
    }
    draw_score();
    draw_line();
    draw_hand();
    dv_fill(0, L[DL_STATY], L[DL_W], L[DL_STATH], C_BLACK);
    hint(keys_play);
    show_ends();
    prompt();
}

/* ---- a tile crosses the table: an outline, turned over and back ------------------------- */
static void fly(int x1, int y1, int i)
{
    int x2, y2, w, h, n, x, y;
    where(cell[i]);
    x2 = cx * 8; y2 = cy;
    w = 48; h = L[DL_CH];
    if (len[i] == 1) { w = 24; h *= 2; y2 -= L[DL_CH] >> 1; }
    else {
        where(cell[i] + 1);
        if (cx * 8 < x2) x2 = cx * 8;
        if (cy != y2) { w = 24; h *= 2; }
    }
    for (n = 1; n < 6; n++) {
        x = x1 + (x2 - x1) / 6 * n;
        y = y1 + (y2 - y1) * n / 6;
        dv_rect(x, y, x + w - 1, y + h - 1, -1);
        os88_fsx_wait(OS88_FSXW_TICK);
        now = os88_ticks();
        sing_tick();
        dv_rect(x, y, x + w - 1, y + h - 1, -1);
    }
}

static void pace(int brisk, int easy) { due = os88_ticks() + (opt.fast ? brisk : easy); }

static void says(int v, const char *s)
{
    call[v] = s;
    call_due[v] = os88_ticks() + 24;
    draw_name(v);
}

static void turn_done(int was)          /* the names after seat `was` moved */
{
    int v;
    v = view(was);
    if (v) draw_name(v);
    v = view(m.turn);
    if (v && m.phase == P_PLAY) draw_name(v);
    if (m.phase != P_PLAY) { pace(18, 30); return; }
    pace(9, 20);
}

static void do_play(int seat, int slot, int end)
{
    int v, x, y, i, p;
    v = view(seat);
    if (m.chlo > m.chhi) end = 1;
    cur_off();
    if (play(seat, slot, end)) return;
    my_turn = 0;
    i = end ? m.chhi : m.chlo;
    if (v) {
        x = L[DL_RX + v - 1] * 8 + m.left[seat] * 16;
        y = L[DL_SCH] - L[DL_RAILH] - L[DL_BACKH];
        draw_rack(v);
    } else {
        for (p = 0; ord[p] != slot; p++) ;
        x = hand_x(p) * 8;
        y = L[DL_HANDY];
        for (p = 0; p < HANDSZ; p++) {
            if (ord[p] == slot) draw_mine(p);
            else dv_fill(hand_x(p) + 1, L[DL_MARKY], 2, L[DL_MARKH], C_FELT);
        }
        said = 0;
        say("");
    }
    unmark(0);
    unmark(1);
    if (lay_one(end)) draw_line();
    else {
        fly(x, y, i);
        draw_tile(i);
    }
    sing(sfx_clack, 0);
    show_ends();
    if (v && m.left[seat] == 1) says(v, "ONE LEFT");
    if (!v && crowd && m.phase == P_PLAY) { cover = 1; draw_hand(); }
    turn_done(seat);
}

/* ---- panels over the table ------------------------------------------------------------- */
static int panel;                       /* 0 none, 1 a hand is over, 2 help, 3 the menu */
static int px, py, pw, ph;
static void box(int w, int h)
{
    int top;
    cur_off();
    top = screen == PL_TABLE ? L[DL_BANDY] + L[DL_BANDH] : 0;
    px = (L[DL_W] - w) >> 1;
    py = top + ((L[DL_STATY] - top - h) >> 1);
    pw = w; ph = h;
    dv_fill(px, py, w, h, dv_mono ? C_BLACK : C_NAVY);
    dv_rect(px * 8 + 1, py + 1, (px + w) * 8 - 2, py + h - 2, C_GOLD);
    if (L[DL_FH] > 8) dv_rect(px * 8 + 3, py + 3, (px + w) * 8 - 4, py + h - 4, C_GOLD);
}
static void ptext(int col, int y, const char *s, int ink) { dv_text(px + col, y, s, ink, dv_mono ? C_BLACK : C_NAVY); }
static void pmid(int y, const char *s, int ink) { ptext((pw - slen(s)) >> 1, y, s, ink); }

static void hand_over(void)
{
    int i, s, k, t, rh, y, f, us;
    const char *a, *b;
    a = crowd ? "TEAM A" : "US";
    b = crowd ? "TEAM B" : "THEM";
    panel = 1;
    my_turn = 0;
    f = L[DL_FH];
    rh = (L[DL_CH] > f ? L[DL_CH] : f) + (f > 8 ? 3 : 1);
    box(78, 4 * rh + 4 * f + (f > 8 ? 26 : 8));
    y = py + (f > 8 ? 7 : 3);
    us = m.winner != NONE && (m.winner & 1) == ours();
    t0();
    if (m.how == H_TIE) ts("TRANQUE! Level on pips, nobody scores.");
    else {
        if (m.how == H_BLOCK) { ts("TRANQUE! Fewest pips: "); ts(name(m.winner)); }
        else if (m.winner == me && !crowd) ts("DOMINO! You went out.");
        else { ts("DOMINO! "); ts(name(m.winner)); ts(" went out."); }
    }
    pmid(y, tb, C_GOLD);
    y += f + (f > 8 ? 5 : 1);
    for (i = 0; i < 4; i++) {
        s = (me + i) & 3;
        ptext(1, y + ((rh - f) >> 1), name(s), C_WHITE);
        k = 9;
        for (t = 0; t < HANDSZ; t++) {
            int v;
            v = m.hand[s * HANDSZ + t];
            if (v == NONE) continue;
            half(0, tlo[v], px + k, y);
            half(1, thi[v], px + k + 3, y);
            k += 6;
        }
        t0(); tnum(pips_left(s), 4);
        ptext(pw - 7, y + ((rh - f) >> 1), tb, C_IVORY);
        y += rh;
    }
    y += f > 8 ? 4 : 1;
    t0();
    if (m.how != H_TIE) { ts(us ? a : b); ts(" +"); tnum(m.points, 0); ts("      "); }
    ts(a); ts(" "); tnum(m.score[ours()], 0); ts("   "); ts(b); ts(" "); tnum(m.score[1 - ours()], 0);
    ts("   to "); tnum(m.target, 0);
    pmid(y, tb, C_WHITE);
    y += f + (f > 8 ? 3 : 0);
    if (m.phase == P_MATCH) {
        t0();
        if (crowd) { ts(us ? a : b); ts(" WINS THE MATCH!"); }
        else ts(us ? "YOUR SIDE WINS THE MATCH!" : "THEY WIN THE MATCH.");
        if (!m.score[us ? 1 - ours() : ours()]) ts("  POLLONA!");
        pmid(y, tb, C_GOLD);
        pmid(y + f + (f > 8 ? 3 : 0), "ENTER  Back to the title", C_IVORY);
    } else {
        t0(); ts(name(m.opener)); ts(m.opener == me && !crowd ? " open the next hand." : " opens the next hand.");
        pmid(y, tb, C_IVORY);
        pmid(y + f + (f > 8 ? 3 : 0), "ENTER  Deal", C_GOLD);
    }
    cur_off();
    draw_score();
    sing(m.how == H_TIE ? sfx_tie : us || crowd ? sfx_win : sfx_lose, 0);
    said = 0;
    say(m.phase == P_MATCH ? "MATCH OVER" : "HAND OVER");
}

static const char *const help[] = {
    "HOW TO PLAY",
    "",
    "Four play, in two pairs: you and the seat opposite. The set is",
    "double nine. Each takes ten tiles and fifteen sleep, unseen.",
    "Play goes round to the right. Match a tile to either end of the",
    "line. If you can play you must. If nothing fits, you pass.",
    "",
    "A hand ends when somebody plays their last tile, or when nobody",
    "can play: TRANQUE. Then the lowest hand wins. The winning pair",
    "scores the pips left in the other pair's hands.",
    "",
    "\x81 \x82  choose a tile       \x83 \x84 or TAB  choose the end",
    "ENTER or SPACE  play it     ESC  menu     F  leave full screen",
    "Mouse: click a tile to choose it, then click it again or an arrow.",
    "A gold bar under a tile means that it fits.",
    "",
    "ENTER  Go on",
    0 };
static void help_show(void)
{
    int i, n, y, f;
    panel = 2;
    f = L[DL_FH];
    if (f > 8) f += 2;
    for (n = 0; help[n]; n++) ;
    box(70, n * f + 14);
    y = py + 7;
    for (i = 0; i < n; i++) {
        if (i == 0 || i == n - 1) pmid(y, help[i], C_GOLD);
        else ptext(2, y, help[i], C_IVORY);
        y += f;
    }
}

/* ---- the title ---------------------------------------------------------------------------- */
#define I_GO     0
#define I_NEW    1
#define I_SEATS  2
#define I_LEVEL  3
#define I_TARGET 4
#define I_SPEED  5
#define I_SOUND  6
#define I_HELP   7
#define I_LEAVE  8
#define I_WHO    9
static unsigned char item[9];
static int items, at;
static int title_link;                  /* the link state the menu shows */
static int menu_x, menu_top, menu_w, menu_ground;      /* on the title, or in a box */
static int menu_y(int i) { return menu_top + i * (L[DL_FH] > 8 ? L[DL_FH] + 1 : 8); }

static void build_menu(void)
{
    items = 0;
    if (m.phase != P_IDLE && m.phase != P_MATCH) item[items++] = I_GO;
    item[items++] = I_NEW;
    if (link_state >= LS_UP) { if (link_host) item[items++] = I_SEATS; }
    else if (items == 1) item[items++] = I_WHO;     /* (between matches) */
    item[items++] = I_LEVEL;
    item[items++] = I_TARGET;
    item[items++] = I_SPEED;
    item[items++] = I_SOUND;
    item[items++] = I_HELP;
    if (items < 8) item[items++] = I_LEAVE;
    if (at >= items) at = items - 1;
}
static void draw_item(int i)
{
    int k, pad;
    static char line[50];
    k = item[i];
    t0();
    if (k == I_GO) ts("Go on with the match");
    else if (k == I_NEW) {
        if (link_state < LS_UP) ts("New match");
        else if (link_host) ts("New match with the other computer");
        else ts("The other computer deals");
    } else if (k == I_SEATS) ts(opt.seating ? "You two sit as: rivals" : "You two sit as: partners");
    else if (k == I_WHO) {
        ts("At this computer: ");
        k = opt.who >> 4 == W_HERE ? opt.who & 15 : 0;
        if (heads(k) < 2) ts("one player");
        else if (heads(k) == 2) ts(k == 5 || k == 10 ? "two, partners" : "two, rivals");
        else ts(heads(k) == 3 ? "three players" : "four players");
    } else if (k == I_LEVEL) ts(opt.level ? "Computer players: sharp" : "Computer players: friendly");
    else if (k == I_TARGET) { ts("Play to: "); tnum(opt.target, 0); }
    else if (k == I_SPEED) ts(opt.fast ? "Pace: brisk" : "Pace: relaxed");
    else if (k == I_SOUND) ts(opt.sound ? "Sound: on" : "Sound: off");
    else if (k == I_HELP) ts("How to play");
    else ts("Leave the table");
    for (k = 0; tb[k]; k++) line[k] = tb[k];
    line[k] = 0;
    pad = (menu_w - k) >> 1;
    t0(); tpad(pad); ts(line); tpad(menu_w);
    if (i == at) dv_text(menu_x, menu_y(i), tb, C_BLACK, C_GOLD);
    else dv_text(menu_x, menu_y(i), tb, C_IVORY, menu_ground);
}
static void draw_menu(void)
{
    int i;
    cur_off();
    build_menu();
    title_link = link_state * 2 + link_host;
    for (i = 0; i < items; i++) draw_item(i);
    i = menu_y(items);                  /* (8 lines at most: a shorter list cleans up) */
    dv_fill(menu_x, i, menu_w, menu_y(8) - i, menu_ground);
}
/* Esc at the table: the same menu in a box, and no disk is read for it */
static void menu_show(void)
{
    int top;
    panel = 3;
    link_place = PL_TITLE;
    top = L[DL_FH] > 8 ? 8 : 4;
    box(50, 8 * (L[DL_FH] > 8 ? L[DL_FH] + 1 : 8) + 2 * top);
    menu_x = px + 1;
    menu_w = 48;
    menu_top = py + top;
    menu_ground = dv_mono ? C_BLACK : C_NAVY;
    at = 0;
    draw_menu();
}

/* The picture comes off the disk a pass of its rows at a time and is not kept.
 * The menu is there first and works: step() asks for one pass between two
 * looks at the keyboard, so the picture fades in behind it (153.2). */
static int title_at, title_n, title_part;       /* the next pass, passes, the first's part */
static const char *notice;                      /* a line over the menu */

int art_fetch(int i);                           /* dm_win.c: a part, 0 done */

static void draw_notice(void)
{
    if (!notice) return;
    dv_text((L[DL_W] - slen(notice)) >> 1, menu_y(0) - L[DL_FH] - 3, notice, C_BLACK, C_GOLD);
}
static void draw_title(void)
{
    screen = PL_TITLE;
    link_place = PL_TITLE;
    panel = 0;
    notice = 0;
    cur_off();
    hush();
    title_part = adapter == A_VGA ? 4 : adapter == A_EGA ? 12 : adapter == A_HERC ? 20 : 24;
    title_n = adapter < A_HERC ? 8 : adapter == A_HERC ? 4 : 2;
    title_at = 0;
    menu_x = 16;
    menu_w = L[DL_W] - 32;
    menu_top = L[DL_ROWS];
    menu_ground = C_FELT;
    dv_fill(0, 0, L[DL_W], menu_top, C_BLACK);
    dv_fill(0, menu_top, 16, L[DL_H] - menu_top, C_BLACK);
    dv_fill(menu_x + menu_w, menu_top, 16, L[DL_H] - menu_top, C_BLACK);
    dv_fill(menu_x, menu_top, menu_w, L[DL_H] - menu_top, C_FELT);
    draw_menu();
}
static void title_pass(void)
{
    int i, first, h, top, wb;
    unsigned seg, pstep, low;
    i = title_part + title_at;
    wb = L[DL_W];
    if (art_fetch(i)) {                 /* no room for it: the plain table */
        cur_off();
        dv_fill(0, 0, wb, menu_top, C_FELT);
        dv_fill(0, menu_top, 16, L[DL_H] - menu_top, C_FELT);
        dv_fill(menu_x + menu_w, menu_top, 16, L[DL_H] - menu_top, C_FELT);
        pic(L[DO_SCENE], 0, 0, wb, L[DL_SCH]);
        title_at = title_n;
    } else {
        /* pass k's first row: k with its bits turned round */
        for (first = 0, h = 1; h < title_n; h <<= 1) first = first << 1 | ((title_at & h) != 0);
        h = (L[DL_H] - first + title_n - 1) / title_n;
        top = (menu_top - first + title_n - 1) / title_n;
        seg = os88_part_seg(i);
        pstep = (unsigned)(wb * h);
        low = (unsigned)(wb * top);
        cur_off();
        dv_step = 2 * title_n;
        dv_blit(seg, 0, wb, pstep, 0, first, wb, top);
        first += top * title_n;
        dv_blit(seg, low, wb, pstep, 0, first, 16, h - top);
        dv_blit(seg, low + menu_x + menu_w, wb, pstep, menu_x + menu_w, first, 16, h - top);
        dv_step = 2;
        os88_part_drop(i);
        title_at++;
    }
    draw_notice();
    if (title_at >= title_n) sing(tune, 1);     /* (the disk would hold its notes) */
}

/* ---- begin, go on ----------------------------------------------------------------------- */
static void hand_begin(void)
{
    panel = 0;
    my_turn = 0;
    cover = crowd != 0;
    sel = 0;
    sel_end = 1;
    sort_hand();
    lay_all();
    draw_table();
    pace(12, 26);
}
static void match_begin(word a, word b)
{
    hush();
    match_new(a, b, link_match ? link_target : opt.target, link_match ? link_level : opt.level);
    if (link_match) me = link_host ? 0 : link_seating ? 1 : 2;
    seat_people();
    hand_begin();
}
static void resume(void)
{
    hush();
    if (screen == PL_TITLE) { seat_people(); sort_hand(); }
    panel = 0;
    my_turn = 0;
    draw_table();
    if (m.phase == P_PLAY) pace(6, 12);
    else due = os88_ticks();                /* step() puts its panel back */
}
static void new_match(void)
{
    word a, b;
    a = (word)(os88_ticks() ^ (os88_rand() << 3));
    b = (word)(os88_rand() ^ now * 7);
    if (link_state >= LS_UP) {
        if (!link_host || link_state != LS_UP || link_peer == PL_DESK) { sing(sfx_no, 0); return; }
        link_seating = opt.seating;
        link_target = opt.target;
        link_level = opt.level;
        link_start(a, b);
    } else link_match = 0;
    match_begin(a, b);
}

static void menu_do(int i, int step)
{
    int k;
    k = item[i];
    if (k == I_GO) { if (!step) resume(); return; }
    if (k == I_NEW) { if (!step) new_match(); return; }
    if (k == I_HELP) { if (!step) help_show(); return; }
    if (k == I_LEAVE) { if (!step) quit = 1; return; }
    if (k == I_SEATS) opt.seating ^= 1;
    else if (k == I_WHO) {              /* one, partners, rivals, three, four */
        static const unsigned char ring[5] = { 0, 5, 3, 7, 15 };
        int n;
        k = opt.who >> 4 == W_HERE ? opt.who & 15 : 0;
        for (n = 4; n && ring[n] != k; n--) ;
        n += step < 0 ? 4 : 1;
        if (n > 4) n -= 5;
        opt.who = (unsigned char)(n ? W_HERE << 4 | ring[n] : opt.who & 15);
    }
    else if (k == I_LEVEL) opt.level ^= 1;
    else if (k == I_SPEED) opt.fast ^= 1;
    else if (k == I_SOUND) { opt.sound ^= 1; if (!opt.sound) hush(); else if (title_at >= title_n) sing(tune, 1); }
    else if (k == I_TARGET) {
        if (step < 0) opt.target = (unsigned char)(opt.target == 100 ? 200 : opt.target - 50);
        else opt.target = (unsigned char)(opt.target == 200 ? 100 : opt.target + 50);
    }
    cur_off();
    draw_item(i);
}

/* ---- input ------------------------------------------------------------------------------- */
static void play_mine(void)
{
    int f, t, end;
    word index;
    f = fits(sel);
    if (!my_turn || !f) { sing(sfx_no, 0); return; }
    t = mine(sel);
    end = m.chlo > m.chhi ? 1 : sel_end;
    index = m.plays;
    if (link_match) link_played(index, t, end);
    do_play(me, ord[sel], end);
}
static void move_sel(int d)
{
    int p, n;
    p = sel;
    for (n = 0; n < HANDSZ; n++) {
        p += d;
        if (p < 0) p = HANDSZ - 1;
        if (p >= HANDSZ) p = 0;
        if (mine(p) != NONE) break;
    }
    choose(p, 2);
}
static void go_on(void)                 /* Enter on a panel */
{
    if (panel == 2) {
        panel = 0;
        if (screen == PL_TITLE) draw_title();
        else if (m.phase == P_PLAY) draw_table();
        else { draw_table(); hand_over(); }
        return;
    }
    panel = 0;
    if (m.phase == P_MATCH) { hush(); if (!link_match) m.phase = P_IDLE; draw_title(); return; }
    hush();
    hand_deal();
    hand_begin();
}
static void key(int k)
{
    int c, s;
    c = k & 255;
    s = (k >> 8) & 255;
    if (c == 'f' || c == 'F') { quit = 1; return; }
    if (panel && panel != 3) {
        if (c == 13 || c == ' ' || c == 27) go_on();
        return;
    }
    if (s == 0x3b) { help_show(); return; }
    if (screen == PL_TITLE || panel == 3) {
        if (c == 27) { if (panel) resume(); else quit = 1; return; }
        if (c == 13 || c == ' ') { menu_do(at, 0); return; }
        if (s == 0x4b) menu_do(at, -1);
        else if (s == 0x4d) menu_do(at, 1);
        else if (s == 0x48 || s == 0x50) {
            c = at;
            at += s == 0x48 ? items - 1 : 1;
            if (at >= items) at -= items;
            cur_off();
            draw_item(c);
            draw_item(at);
        }
        return;
    }
    if (c == 27) { menu_show(); return; }
    if (cover == 2 && (c == 13 || c == ' ')) { tiles_up(); return; }
    if (!my_turn) return;
    if (c == 13 || c == ' ') play_mine();
    else if (s == 0x4b) move_sel(-1);
    else if (s == 0x4d) move_sel(1);
    else if (s == 0x48 || s == 0x50 || c == 9) choose(sel, 1 - sel_end);
}
static int in_cell(int end, int x, int y)   /* the arrow, with room to miss */
{
    where(mark_cell[end]);
    return x >= cx * 8 - 8 && x < cx * 8 + 32 && y >= cy - 4 && y < cy + L[DL_CH] + 4;
}
static void click(int x, int y)
{
    int i, f;
    if (panel && panel != 3) { go_on(); return; }
    if (screen == PL_TITLE || panel == 3) {
        if (x < menu_x * 8 || x >= (menu_x + menu_w) * 8) { if (panel) resume(); return; }
        for (i = 0; i < items; i++)
            if (y >= menu_y(i) && y < menu_y(i + 1)) {
                f = at;
                at = i;
                cur_off();
                draw_item(f);
                draw_item(i);
                menu_do(i, 0);
                return;
            }
        return;
    }
    if (y >= L[DL_STATY]) {
        i = (x >> 3) - (L[DL_W] - 1 - slen(keys_play));
        if (i >= 33) menu_show();
        else if (i >= 23) help_show();
        else if (i >= 11) { if (cover == 2) tiles_up(); else play_mine(); }
        return;
    }
    if (cover == 2 && y >= L[DL_HANDY]) { tiles_up(); return; }
    if (!my_turn) return;
    if (y >= L[DL_HANDY] - 4) {
        for (i = 0; i < HANDSZ; i++) {
            f = hand_x(i) * 8;
            if (x < f - 4 || x >= f + 36 || mine(i) == NONE) continue;
            if (i != sel) { choose(i, 2); return; }
            f = fits(i);
            if (f == 3 && m.chlo <= m.chhi && m.end[0] != m.end[1]) { sing(sfx_no, 0); prompt(); return; }
            play_mine();
            return;
        }
        return;
    }
    if (m.chlo > m.chhi) { play_mine(); return; }
    f = fits(sel);
    for (i = 0; i < 2; i++)
        if (in_cell(i, x, y) && (f & (i ? 2 : 1))) { sel_end = i; play_mine(); return; }
}

static struct os88_mouse mouse;
static struct os88_video desk;
static void poll_mouse(void)
{
    int x, y, b;
    os88_mouse(&mouse);
    x = desk.w == L[DL_W] * 8 ? mouse.x : dm_muldiv(mouse.x, L[DL_W] * 8, desk.w);
    y = desk.h == L[DL_H] ? mouse.y : dm_muldiv(mouse.y, L[DL_H], desk.h);
    if (x > L[DL_W] * 8 - 1) x = L[DL_W] * 8 - 1;
    if (y > L[DL_H] - 1) y = L[DL_H] - 1;
    if (x != ms_x || y != ms_y) {
        cur_off();
        ms_x = x; ms_y = y;
        ms_due = now + 55;
        ms_on = ms_on < 2 ? ms_on + 1 : 2;     /* nobody moved it yet: unseen */
    }
    b = mouse.btn & 1;
    if (b) ms_due = now + 55;
    if (b && !ms_btn) { ms_btn = b; click(x, y); }
    ms_btn = b;
}

/* ---- what happens by itself --------------------------------------------------------------- */
static void step(void)
{
    int s, v, i;
    for (v = 1; v < 4; v++)
        if (call[v] && (int)(now - call_due[v]) >= 0) {
            call[v] = 0;
            if (!panel && screen == PL_TABLE) { cur_off(); draw_name(v); }
        }
    if (link_bad) {
        link_match = 0;
        i = link_bad;
        link_bad = 0;
        if (m.phase == P_MATCH) return;         /* it was over: no news */
        m.phase = P_IDLE;
        draw_title();
        notice = i == 1 ? " The two tables disagree: match ended. " : " The other computer left the match. ";
        draw_notice();
        return;
    }
    if (link_begin) {
        link_begin = 0;
        link_match = 1;
        match_begin(link_sa, link_sb);
        return;
    }
    if (screen == PL_TITLE || panel == 3) {
        if ((!panel || panel == 3) && title_link != link_state * 2 + link_host) draw_menu();
        if (screen == PL_TITLE && !panel && title_at < title_n
            && !(ms_on > 1 && (int)(now - ms_due) < 0))
            title_pass();       /* (a press during a read would be missed: a moving mouse waits) */
        return;
    }
    if (panel || (int)(now - due) < 0) return;
    if (m.phase != P_PLAY) { if (m.phase != P_IDLE) hand_over(); return; }
    if (link_match && link_state != LS_UP) {
        cur_off();
        say(link_room ? "LINK LOST: waiting" : "CABLE LOST: waiting");
        return;
    }
    s = m.turn;
    v = view(s);
    if (!can_play(s)) {
        cur_off();
        sing(sfx_knock, 0);
        if (v) { pass(s); says(v, "PASO!"); }
        else { said = 0; say(crowd ? passes[s] : "NOTHING FITS: you pass"); pass(s); my_turn = 0; }
        turn_done(s);
        if (!v) due = os88_ticks() + 30;
        return;
    }
    if (person_at(s) && (cover || v)) {
        if (cover != 2) turn_to(s);
        return;
    }
    if (!v) {
        if (my_turn) { prompt(); return; }
        if (link_match && !link_clear()) { cur_off(); say(link_room ? "Waiting for the network" : "Waiting for the cable"); return; }
        my_turn = 1;
        cur_off();
        for (i = 0; i < HANDSZ; i++) if (fits(i)) break;
        sel = i;
        sel_end = fits(i) == 1 ? 0 : 1;
        for (i = 0; i < HANDSZ; i++) if (fits(i)) dv_fill(hand_x(i) + 1, L[DL_MARKY], 2, L[DL_MARKH], C_GOLD);
        frame(sel, C_GOLD);
        show_ends();
        said = 0;
        prompt();
        return;
    }
    if (link_match && s == peer_seat()) {
        if (!link_take()) {
            cur_off();
            say(link_peer == PL_TABLE ? "The other computer's turn" : "The other player is away");
            return;
        }
        for (i = 0; i < HANDSZ; i++) if (m.hand[s * HANDSZ + i] == link_tile) break;
        if (i == HANDSZ || !tile_fits(link_tile, link_end)) { link_bad = 1; return; }
        do_play(s, i, link_end);
        return;
    }
    cur_off();
    t0();
    say(crowd ? "The computer plays" : s == ((me + 2) & 3) ? "Your partner's turn" : "Their turn");
    ai_choose(s);
    do_play(s, ai_slot, ai_end);
}

/* ---- the bracket ----------------------------------------------------------------------------- */
static int fsi_w(int i) { return fsi[i] | (fsi[i + 1] << 8); }
static const unsigned char modes[4] = { OS88_FSXM_VGA12, OS88_FSXM_VGA0D, OS88_FSXM_HERC, OS88_FSXM_CGA640 };
static int failed;

static void set_palette(void)
{
    int i;
    if (dv_mono) return;
    os88_seg_get(pal, art, L[DO_PAL], adapter == A_VGA ? 48 : 16);
    for (i = 0; i < 16; i++) dv_palreg(i, adapter == A_VGA ? i : pal[i]);
    if (adapter == A_VGA) dv_dac(pal);
}

/* The exclusive main (SPEC.md 53.1): resident, and returning is the exit. */
void dm_bracket(void)
{
    int y, k, banks, stride;
    failed = 1;
    if (os88_fsx_mode(modes[adapter], fsi)) return;
    failed = 0;
    dv_seg = fsi_w(OS88_FSI_SEG);
    if (adapter == A_EGA) dv_modeset10();
    banks = adapter == A_HERC ? 4 : adapter == A_CGA ? 2 : 1;
    stride = L[DL_W];
    dv_wb = stride;
    dv_h = L[DL_H];
    dv_cstep = adapter == A_CGA ? 2 : 1;
    for (y = 0; y < dv_h; y++)
        dv_row[y] = (unsigned)(y / banks * stride) + (unsigned)(y % banks) * 0x2000u;
    cells = L[DL_COLS] * 4 + 6;
    set_palette();
    os88_video(&desk);
    quit = 0;
    cur_up = 0;
    ms_on = 0;
    ms_btn = 1;
    now = os88_ticks();
    seat_people();
    sort_hand();
    lay_all();
    draw_title();
    while (!quit) {
        now = os88_ticks();
        k = os88_fsx_key(0);
        if (k) key(k);
        poll_mouse();
        link_poll();
        step();
        sing_tick();
        cur_on();
        os88_fsx_wait(OS88_FSXW_FRAME);
    }
    hush();
    cur_off();
    link_place = PL_DESK;
}
