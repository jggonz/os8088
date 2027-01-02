/* dm_link.c - the cable (SPEC.md 153.4), or a WireGames room's network, which
 * carries the same frames (153.8). Frames and port search are
 * apps/os88cable.inc's, through Byteopoly's bridge bp_ck_*. hosttest/t_link.c
 * runs two of these against each other over a bad wire, so every word of
 * state is in this file and time comes from os88_ticks(). */

#define LINK_VER 1
#define F_HELLO  1
#define F_START  2
#define F_SYNC   3
#define BPF_N    24             /* the bridge's table length */

typedef struct { word crc, retry, frame, overrun, resync, rx, tx, chatdrop; } BPDiag;
BPDiag bp_diag;                 /* the bridge counts bad frames in it */
const unsigned char bpl_lens[BPF_N] = {     /* with the CRC */
    0, 8, 12, 14, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 };

int bp_ck_match(void);           /* the room's seat + 1, 0 no room */
int bp_ck_open(int port);
void bp_ck_close(void);
void bp_ck_tick(void);
int bp_ck_heard(void);
int bp_ck_send(const unsigned char *body, unsigned n);
int bp_ck_recv(unsigned char *body);
unsigned bp_ck_rand(void);
void dm_ck_flush(void);          /* what is staged, out: legal in the bracket */

int link_state, link_host, link_place, link_peer, link_match, link_bad;
int link_seating, link_target, link_level, link_begin, link_tile, link_end;
word link_sa, link_sb;
int link_room;                  /* 0 the cable, else this machine's seat in the room + 1 */
static word me_id, peer_id;             /* the two nonces */
static word match_id;                   /* 0: none */
static word peer_match, peer_plays, peer_index;
static unsigned char peer_tile, peer_end;
static word my_index;                   /* my last play, 0xFFFF none */
static unsigned char my_tile, my_end;
static word heard_at, sent_at, polled;
static unsigned char beat, ver_bad;
static unsigned char fr[32];

static word get2(int i) { return (word)(fr[i] | (fr[i + 1] << 8)); }
static void put2(int i, word v) { fr[i] = (unsigned char)(v & 255); fr[i + 1] = (unsigned char)(v >> 8); }

static void fresh(void)                 /* no play crosses from match to match */
{
    my_index = 0xffff;
    peer_match = 0;
    peer_index = 0xffff;
    peer_plays = 0;
}

/* The higher nonce hosts, and in a room that is seat 0, its maker: the top
 * bit is the seat's (155.8), so the two are never equal either */
static word nonce(word v)
{
    if (link_room == 1) v |= 0x8000u;
    else if (link_room) v &= 0x7fff;
    return v ? v : 1;
}

void link_open(int port)
{
    link_room = port == PORT_ROOM ? bp_ck_match() : 0;
    me_id = nonce((word)(bp_ck_rand() ^ os88_ticks()));
    peer_id = 0;
    link_match = 0;
    link_bad = 0;
    link_begin = 0;
    ver_bad = 0;
    match_id = 0;
    fresh();
    link_state = bp_ck_open(port) ? LS_OFF : LS_SEEK;
    sent_at = (word)os88_ticks();
}

void link_close(void)
{
    bp_ck_close();
    link_state = LS_OFF;
    link_match = 0;
}

static void hello(void)
{
    fr[0] = F_HELLO;
    fr[1] = LINK_VER;
    put2(2, me_id);
    fr[4] = (unsigned char)link_place;
    fr[5] = 0;
    bp_ck_send(fr, 6);
}

static void start(void)
{
    fr[0] = F_START;
    put2(1, match_id);
    put2(3, link_sa);
    put2(5, link_sb);
    fr[7] = (unsigned char)link_seating;
    fr[8] = (unsigned char)link_target;
    fr[9] = (unsigned char)link_level;
    bp_ck_send(fr, 10);
}

/* the last byte also says which hand the check is of: between a hand's end
 * and the next deal the two machines hold different tables at one count */
static void sync(void)
{
    fr[0] = F_SYNC;
    put2(1, match_id);
    put2(3, m.plays);
    put2(5, my_index);
    fr[7] = my_tile;
    fr[8] = my_end;
    put2(9, match_check());
    fr[11] = (unsigned char)(link_place | (m.hands << 2));
    bp_ck_send(fr, 12);
}

static void take(void)
{
    word id;
    if (fr[0] == F_HELLO) {
        if (fr[1] != LINK_VER) { ver_bad = 1; return; }
        id = get2(2);
        if (id == me_id) {              /* a tie, or our own echo: draw again */
            me_id = nonce((word)(me_id * 5 + bp_ck_rand()));
            return;
        }
        if (peer_id && id != peer_id && link_match) link_bad = 2;
        peer_id = id;
        bp_ck_heard();
        link_host = me_id > id;
        link_peer = fr[4] & 3;
        if (link_state != LS_UP) link_state = LS_UP;
        heard_at = (word)os88_ticks();
        return;
    }
    if (!peer_id) return;
    heard_at = (word)os88_ticks();
    link_state = LS_UP;
    if (fr[0] == F_START) {
        id = get2(1);
        if (link_host || id == match_id || !id) return;
        if (link_place == PL_DESK) return;      /* it comes again */
        match_id = id;
        link_sa = get2(3);
        link_sb = get2(5);
        link_seating = fr[7] & 1;
        link_target = fr[8];
        link_level = fr[9] & 1;
        fresh();
        link_begin = 1;
        return;
    }
    link_peer = fr[11] & 3;
    peer_match = get2(1);
    if (!link_match || peer_match != match_id) return;
    peer_plays = get2(3);
    peer_index = get2(5);
    peer_tile = fr[7];
    peer_end = fr[8];
    if (peer_plays == m.plays && (fr[11] >> 2) == (m.hands & 63)
        && !link_begin && get2(9) != match_check()) link_bad = 1;
}

/* often: from the window's timer, and from the loop in the bracket, where
 * the port may not be opened or moved */
void link_poll(void)
{
    word now;
    int n;
    if (link_state == LS_OFF) return;
    now = (word)os88_ticks();
    if (link_room) {                    /* the card: once a tick (155.8) */
        if (now == polled) return;
        polled = now;
    }
    if (link_place == PL_DESK) bp_ck_tick();
    for (n = 0; n < 4; n++) {
        if (!bp_ck_recv(fr)) break;
        take();
    }
    now = (word)os88_ticks();
    if (link_state == LS_UP && (word)(now - heard_at) > 91) link_state = LS_LOST;
    dm_ck_flush();
    if ((word)(now - sent_at) < 5) return;
    sent_at = now;
    beat++;
    /* (a START taken but not begun: our table is still the old match's) */
    if (!link_match || link_begin || !(beat & 7)) hello();
    else if (link_host && peer_match != match_id) start();
    else sync();
    dm_ck_flush();
}

/* the host deals: the joiner's SYNCs carry the new id once it has it */
void link_start(word sa, word sb)
{
    link_sa = sa;
    link_sb = sb;
    match_id = (word)(match_id + bp_ck_rand() | 1);
    fresh();
    link_match = 1;
    link_bad = 0;
}

void link_played(word index, int tile, int end)
{
    my_index = index;
    my_tile = (unsigned char)tile;
    my_end = (unsigned char)end;
    sent_at = (word)(os88_ticks() - 5);         /* now, not in a while */
    beat = 0;
}

int link_clear(void)
{
    if (my_index == 0xffff) return 1;
    return peer_match == match_id && (word)(peer_plays - my_index - 1) < 0x8000u;
}

int link_take(void)
{
    if (!link_match || peer_match != match_id || peer_index != m.plays) return 0;
    if (peer_tile >= NTILES || peer_end > 1) return 0;
    link_tile = peer_tile;
    link_end = peer_end;
    return 1;
}
