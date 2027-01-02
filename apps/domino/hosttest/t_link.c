/* Two machines on a bad cable (SPEC.md 153.4): each plays whole matches over
 * frames that are lost, doubled and held up, and a cable that is pulled. The
 * tables must agree at every shared count. Then the same in a WireGames room
 * (155.8), where frames also pass each other and seat 0 must always deal.
 *                                              make dominohost */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../dm.h"
static unsigned clock_;
static unsigned os88_ticks(void) { return clock_ & 0xffff; }
#include "../dm_rules.c"
#include "../dm_link.c"

#define Q 64
static struct { unsigned char b[Q][32]; int n[Q], due[Q], head, tail; } wire[2];
static int who, pulled, loss = 20, seated[2], in_room, late;
static void die(const char *s) { printf("FAIL: %s (tick %u)\n", s, clock_); exit(1); }

unsigned bp_ck_rand(void) { return rand() & 0xffff; }
int bp_ck_open(int p) { (void)p; return 0; }
int bp_ck_match(void) { return in_room ? who + 1 : 0; }
void bp_ck_close(void) {}
void bp_ck_tick(void) {}
void dm_ck_flush(void) {}
int bp_ck_heard(void) { return 1; }
int bp_ck_send(const unsigned char *b, unsigned n)
{
    int copies = rand() % 10 ? 1 : 2, w = 1 - who;
    if (n + 2 != bpl_lens[b[0]]) die("a frame's length is not its table's");
    if (pulled || rand() % 100 < loss) return 0;
    while (copies--) {
        int i = wire[w].tail % Q;
        if (wire[w].tail - wire[w].head >= Q) return 0;
        memcpy(wire[w].b[i], b, n); wire[w].n[i] = n; wire[w].due[i] = clock_ + rand() % 9; wire[w].tail++;
    }
    return 0;
}
int bp_ck_recv(unsigned char *b)
{
    int i = wire[who].head % Q, k, j;
    if (in_room)                        /* whichever is due: a network keeps no order */
        for (k = wire[who].head; k < wire[who].tail; k++) {
            j = k % Q;
            if (wire[who].due[j] >= wire[who].due[i]) continue;
            late++;
            { unsigned char t[32]; int n = wire[who].n[i], d = wire[who].due[i];
              memcpy(t, wire[who].b[i], 32); memcpy(wire[who].b[i], wire[who].b[j], 32); memcpy(wire[who].b[j], t, 32);
              wire[who].n[i] = wire[who].n[j]; wire[who].n[j] = n;
              wire[who].due[i] = wire[who].due[j]; wire[who].due[j] = d; }
        }
    if (wire[who].head == wire[who].tail || wire[who].due[i] > (int)clock_) return 0;
    memcpy(b, wire[who].b[i], wire[who].n[i]); wire[who].head++;
    return wire[who].n[i];
}

/* every word a machine owns, swapped as one */
#define ALL(X) X(m) X(link_state) X(link_host) X(link_place) X(link_peer) X(link_match) X(link_bad) \
    X(link_seating) X(link_target) X(link_level) X(link_begin) X(link_tile) X(link_end) X(link_sa) X(link_sb) \
    X(me_id) X(peer_id) X(match_id) X(peer_match) X(peer_plays) X(peer_index) X(peer_tile) X(peer_end) \
    X(my_index) X(my_tile) X(my_end) X(heard_at) X(sent_at) X(beat) X(ver_bad) X(link_room) X(polled)
static struct {
#define X(v) __typeof__(v) v##_;
    ALL(X)
#undef X
} box[2];
static void leave(void) {
#define X(v) memcpy(&box[who].v##_, &v, sizeof v);
    ALL(X)
#undef X
}
static void enter(int w) { who = w;
#define X(v) memcpy(&v, &box[w].v##_, sizeof v);
    ALL(X)
#undef X
}

static word trace[2][4000]; static int seen_[2];
static void note(void) { if (m.plays < 4000) { trace[who][m.plays] = match_check(); if (m.plays > seen_[who]) seen_[who] = m.plays; } }

static void machine(int *wait)
{
    int s, peer, slot;
    link_poll();
    if (link_bad) die(link_bad == 1 ? "the tables disagreed" : "a restart that was none");
    if (link_begin) {
        link_begin = 0; link_match = 1;
        match_new(link_sa, link_sb, link_target, link_level);
        seated[who] = link_seating ? 1 : 2;
        seen_[who] = 0; note();
    }
    if (!link_match) return;
    if (*wait > 0) { --*wait; return; }
    *wait = rand() % 12;
    if (m.phase == P_HAND) { hand_deal(); return; }
    if (m.phase != P_PLAY) return;
    s = m.turn;
    peer = link_host ? (link_seating ? 1 : 2) : 0;
    if (!can_play(s)) pass(s);
    else if (s == seated[who]) {
        word at = m.plays; int e, t;
        if (!link_clear() || link_state != LS_UP) return;
        for (slot = rand() % 10;; slot = (slot + 1) % 10) {     /* a person: anything legal */
            t = m.hand[s * 10 + slot];
            if (t == NONE) continue;
            e = rand() & 1;
            if (tile_fits(t, e) || tile_fits(t, e = 1 - e)) break;
        }
        if (play(s, slot, e)) die("mine was refused");
        link_played(at, t, e);
    } else if (s == peer) {
        if (!link_take()) return;
        for (slot = 0; slot < 10 && m.hand[s * 10 + slot] != link_tile; slot++) ;
        if (slot == 10 || play(s, slot, link_end)) die("the peer's play does not fit this table");
    } else { ai_choose(s); play(s, ai_slot, ai_end); }
    note();
}

static void sixty(int port)
{
    int w, g, wait[2] = {0, 0}, lost = 0, n = 0;
    srand(5);
    memset(wire, 0, sizeof wire);
    memset(box, 0, sizeof box);
    in_room = port == PORT_ROOM;
    for (w = 0; w < 2; w++) { enter(w); m.chlo = 1; clock_ = 100; link_open(port); link_place = PL_TITLE; leave(); }
    for (g = 0; g < 60; g++) {
        int host, done, i; unsigned began = clock_;
        loss = g % 3 * 20;
        for (i = 0; i < 400; i++) { clock_++; for (w = 0; w < 2; w++) { enter(w); link_poll(); leave(); } }
        enter(0); host = link_host ? 0 : 1; if (link_state != LS_UP) die("never linked"); leave();
        if (in_room && host) die("seat 0 is not the host");
        enter(1 - host); if (link_host) die("two hosts"); leave();
        enter(host);
        link_seating = g & 1; link_target = 100; link_level = g >> 1 & 1;
        { word a = rand(), b = rand(); link_start(a, b); match_new(a, b, 100, link_level); }
        seated[host] = 0; seen_[host] = 0; note(); leave();
        do {
            clock_++;
            if (clock_ - began > 400000) die("a match never ended");
            pulled = (clock_ / 700) % 5 == 4;
            for (w = 0, done = 1; w < 2; w++) {
                enter(w); machine(&wait[w]);
                if (link_state == LS_LOST) lost++;
                if (!link_match || link_begin || m.phase != P_MATCH) done = 0;
                leave();
            }
        } while (!done);
        pulled = 0;
        if (seen_[0] != seen_[1]) die("the matches are not the same length");
        for (i = 0; i <= seen_[0]; i++) { if (trace[0][i] != trace[1][i]) die("the tables differ at a play"); n++; }
        if (memcmp(&box[0].m_, &box[1].m_, sizeof m)) die("the matches ended differently");
    }
    if (!lost) die("the pulled cable was never noticed");
    if (in_room && !late) die("no frame passed another");
    printf("%s: 60 matches, %d plays alike on both machines, %d ticks without a peer\n", in_room ? "room" : "cable", n, lost);
}

/* the nonce's top bit is the seat's, whatever is drawn, a tie's redraw too */
static void seats(void)
{
    int i, w;
    in_room = 1;
    for (i = 0; i < 20000; i++)
        for (w = 0; w < 2; w++) {
            who = w;
            link_open(PORT_ROOM);
            if (!me_id || me_id >> 15 != !w) die("a nonce without its seat's bit");
            fr[0] = F_HELLO; fr[1] = LINK_VER; put2(2, me_id); fr[4] = 0;
            take();
            if (!me_id || me_id >> 15 != !w) die("a second nonce without its seat's bit");
        }
}

int main(void)
{
    rules_init();
    sixty(0);
    seats();
    sixty(PORT_ROOM);
    return 0;
}
