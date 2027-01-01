/* The rules and the computer seats by themselves (SPEC.md 153.1): a few
 * thousand hands, every play checked against a second reading of the rules,
 * and a second copy of the match run beside the first, as a cable does it.
 *     make dominohost */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../dm.h"
#include "../dm_rules.c"

static void die(const char *s) { printf("FAIL: %s (hand %u, play %u)\n", s, m.hands, m.plays); exit(1); }

static void consistent(void)
{
    int n[NTILES] = {0}, i, held = 0, s;
    for (s = 0; s < 4; s++) {
        int c = 0;
        for (i = 0; i < HANDSZ; i++) if (m.hand[s * 10 + i] != NONE) { n[m.hand[s * 10 + i]]++; c++; }
        if (c != m.left[s]) die("a seat's count is wrong");
        held += c;
    }
    for (i = m.chlo; i <= m.chhi; i++) {
        int t = m.tile[i], a = m.flip[i] ? tlo[t] : thi[t], b = m.flip[i] ? thi[t] : tlo[t];
        n[t]++; held++;
        if (i == m.chlo && a != m.end[0]) die("left end");
        if (i == m.chhi && b != m.end[1]) die("right end");
        if (i > m.chlo) {
            int u = m.tile[i - 1], p = m.flip[i - 1] ? thi[u] : tlo[u];
            if (p != a) die("two tiles touch on different numbers");
        }
    }
    if (held != DECK) die("a tile was lost");
    for (i = 0; i < NTILES; i++) if (n[i] > 1) die("a tile is in two places");
}

int main(void)
{
    int g, longest = 0, outs = 0, blocks = 0, ties = 0, passes = 0, wins[2] = {0, 0}, hands = 0;
    rules_init();
    for (g = 0; g < 3000; g++) {
        int levels = g & 1;
        match_new((word)(g * 7919 + 1), (word)(g * 104729 + 3), g % 3 ? 100 : 200, levels);
        while (m.phase != P_MATCH) {
            if (m.phase == P_HAND) {
                struct match keep = m;
                hand_deal();
                if (keep.winner != NONE && m.turn != keep.winner) die("the winner opens");
                if (keep.winner == NONE && m.points) die("a tie scores nothing");
            }
            consistent();
            while (m.phase == P_PLAY) {
                if (!match_ok()) die("a real match called false");
                int s = m.turn, before = m.left[s], turns = m.plays, sc = m.score[0] + m.score[1];
                struct match was = m, a;
                if (!can_play(s)) { pass(s); passes++; if (m.phase != P_PLAY && m.how == H_OUT) die("a pass went out"); }
                else {
                    ai_choose(s);
                    if (ai_slot < 0) die("no choice though one fits");
                    { int sl = ai_slot, e = ai_end;
                      if (play((s + 1) & 3, sl, e) == 0) die("played out of turn");
                      if (play(s, sl, e)) die("its choice is not legal");
                      a = m; m = was; ai_choose(s); play(s, ai_slot, ai_end);
                      if (match_check() != (m = a, match_check())) die("two machines differ"); }
                    if (m.left[s] != before - 1) die("count");
                }
                if (m.plays != (word)(turns + 1)) die("plays must go up by one");
                if (m.phase == P_PLAY) { consistent(); if (m.turn != ((s + 1) & 3)) die("turn"); }
                else {
                    int w = m.winner, o = 0, i, low = 999;
                    if (m.chhi - m.chlo + 1 > longest) longest = m.chhi - m.chlo + 1;
                    hands++;
                    if (m.how == H_OUT) { outs++; if (w != s || m.left[s]) die("who went out"); }
                    else {
                        if (m.how == H_TIE) ties++; else blocks++;
                        for (i = 0; i < 4; i++) { if (can_play(i)) die("blocked, yet a tile fits"); if (pips_left(i) < low) low = pips_left(i); }
                    }
                    if (w != NONE) {
                        o = pips_left((w + 1) & 3) + pips_left((w + 3) & 3);
                        if (m.how == H_BLOCK && pips_left(w) != low) die("blocked: the lowest wins");
                    }
                    if (m.score[0] + m.score[1] != sc + o || m.points != o) die("score");
                }
            }
        }
        wins[m.score[1] > m.score[0]]++;
    }
    /* a damaged save: whatever is let in, nothing may leave its table (ASan) */
    { int k, n, in = 0;
      struct match good;
      match_new(3, 4, 100, 1);
      for (k = 0; k < 25 && m.phase == P_PLAY; k++) { if (can_play(m.turn)) { ai_choose(m.turn); play(m.turn, ai_slot, ai_end); } else pass(m.turn); }
      good = m;
      for (k = 0; k < 200000; k++) {
        m = good;
        ((unsigned char *)&m)[rand() % sizeof m] = (unsigned char)rand();
        if (!match_ok()) continue;
        in++;
        for (n = 0; n < 200 && m.phase == P_PLAY; n++) { if (can_play(m.turn)) { ai_choose(m.turn); play(m.turn, ai_slot, ai_end); } else pass(m.turn); }
      }
      if (!in) die("no changed save was harmless"); }
    /* sharp seats against friendly ones: the level has to mean something */
    { int w[2] = {0, 0};
      for (g = 0; g < 2000; g++) {
        match_new((word)(g * 31 + 5), (word)(g * 977 + 1), 100, 0);
        while (m.phase != P_MATCH) {
            if (m.phase == P_HAND) hand_deal();
            while (m.phase == P_PLAY) { m.level = m.turn & 1; if (can_play(m.turn)) { ai_choose(m.turn); play(m.turn, ai_slot, ai_end); } else pass(m.turn); }
        }
        w[m.score[1] > m.score[0]]++;
      }
      printf("sharp beats friendly in %d of 2000 matches\n", w[1]);
      if (w[1] < 1050) die("the sharp level is no better"); }
    printf("%d hands: %d out, %d blocked, %d tied; %d passes; longest line %d; sides won %d and %d\n",
           hands, outs, blocks, ties, passes, longest, wins[0], wins[1]);
    if (longest > 37) die("a line longer than the track allows for");
    if (!blocks || !ties || !passes) die("something never happened");
    return 0;
}
