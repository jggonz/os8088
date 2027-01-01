/* dm_rules.c - the rules and the computer seats (SPEC.md 152.1). No OS call
 * and no picture: hosttest/ runs this file as it is. On a cable both machines
 * run it from one seed, so nothing here may look at anything but `m`. */

struct match m;
unsigned char tlo[NTILES], thi[NTILES];
int ai_slot, ai_end;
static int dbls[4];

void rules_init(void)
{
    int a, b, n;
    n = 0;
    for (a = 0; a < 10; a++)
        for (b = a; b < 10; b++) { tlo[n] = (unsigned char)a; thi[n] = (unsigned char)b; n++; }
}

/* two 16-bit generators of different periods, as one machine word each */
static unsigned rnd(unsigned n)
{
    word b;
    m.ra = m.ra * 25173u + 13849u;
    b = m.rb;
    b ^= b << 7;
    b ^= b >> 9;
    b ^= b << 8;
    m.rb = b;
    return ((m.ra ^ b) >> 3) % n;
}

void match_new(word sa, word sb, int target, int level)
{
    m.ra = sa;
    m.rb = sb ? sb : 0x6ac1;
    m.score[0] = 0;
    m.score[1] = 0;
    m.plays = 0;
    m.hands = 0;
    m.points = 0;
    m.target = (unsigned char)target;
    m.level = (unsigned char)level;
    m.opener = (unsigned char)rnd(4);
    hand_deal();
}

void hand_deal(void)
{
    static unsigned char deck[NTILES];
    int i, j, t, again;
    for (i = 0; i < NTILES; i++) deck[i] = (unsigned char)i;
    do {
        for (i = NTILES - 1; i > 0; i--) {
            j = (int)rnd((unsigned)(i + 1));
            t = deck[i]; deck[i] = deck[j]; deck[j] = (unsigned char)t;
        }
        for (i = 0; i < 4; i++) dbls[i] = 0;
        again = 0;
        for (i = 0; i < DECK; i++) {
            t = deck[i];
            if (tlo[t] == thi[t]) {
                j = i / HANDSZ;
                dbls[j]++;
                if (dbls[j] >= 5) again = 1;
            }
        }
    } while (again);
    for (i = 0; i < DECK; i++) m.hand[i] = deck[i];
    for (i = 0; i < 40; i++) m.lacks[i] = 0;
    for (i = 0; i < 4; i++) m.left[i] = HANDSZ;
    m.chlo = CHMID;
    m.chhi = CHMID - 1;
    m.end[0] = NONE;
    m.end[1] = NONE;
    m.passes = 0;
    m.winner = NONE;
    m.how = H_OUT;
    m.turn = m.opener;
    m.hands++;
    m.phase = P_PLAY;
}

int tile_fits(int tile, int end)
{
    int n;
    if (m.chlo > m.chhi) return 1;
    n = m.end[end];
    return tlo[tile] == n || thi[tile] == n;
}

int can_play(int seat)
{
    int i, t, h;
    h = (seat << 3) + (seat << 1);     /* x HANDSZ */
    for (i = 0; i < HANDSZ; i++) {
        t = m.hand[h + i];
        if (t != NONE && (tile_fits(t, 0) || tile_fits(t, 1))) return 1;
    }
    return 0;
}

int pips_left(int seat)
{
    int i, t, h, n;
    h = (seat << 3) + (seat << 1);     /* x HANDSZ */
    n = 0;
    for (i = 0; i < HANDSZ; i++) {
        t = m.hand[h + i];
        if (t != NONE) n += tlo[t] + thi[t];
    }
    return n;
}

/* seat NONE: nobody scores */
static void hand_end(int seat, int how)
{
    int team;
    m.how = (unsigned char)how;
    m.winner = (unsigned char)seat;
    m.points = 0;
    m.phase = P_HAND;
    if (seat == NONE) { m.opener = (unsigned char)((m.opener + 1) & 3); return; }
    team = seat & 1;
    m.points = (unsigned)(pips_left((seat + 1) & 3) + pips_left((seat + 3) & 3));
    m.score[team] += m.points;
    m.opener = (unsigned char)seat;
    if (m.score[team] >= m.target) m.phase = P_MATCH;
}

static void blocked(void)
{
    int i, n, best, who, tie;
    best = 999;
    who = 0;
    tie = 0;
    for (i = 0; i < 4; i++) {
        n = pips_left(i);
        if (n < best) { best = n; who = i; tie = 0; }
        else if (n == best && ((i ^ who) & 1)) tie = 1;
    }
    if (tie) hand_end(NONE, H_TIE); else hand_end(who, H_BLOCK);
}

static void next_turn(void)
{
    int i;
    m.plays++;
    m.turn = (unsigned char)((m.turn + 1) & 3);
    for (i = 0; i < 4; i++) if (can_play(i)) return;
    blocked();
}

int play(int seat, int slot, int end)
{
    int t, at, n;
    if (m.phase != P_PLAY || seat != m.turn) return -1;
    if (slot < 0 || slot >= HANDSZ) return -1;
    t = m.hand[seat * HANDSZ + slot];
    if (t == NONE || !tile_fits(t, end)) return -1;
    if (m.chlo > m.chhi) {
        at = CHMID;
        m.chlo = CHMID;
        m.chhi = CHMID;
        m.flip[at] = 1;
        m.end[0] = tlo[t];
        m.end[1] = thi[t];
    } else {
        n = m.end[end];
        if (end) {
            at = ++m.chhi;
            m.flip[at] = (unsigned char)(tlo[t] == n);
        } else {
            at = --m.chlo;
            m.flip[at] = (unsigned char)(thi[t] == n);
        }
        m.end[end] = (unsigned char)(tlo[t] == n ? thi[t] : tlo[t]);
    }
    m.tile[at] = (unsigned char)t;
    m.by[at] = (unsigned char)seat;
    m.hand[seat * HANDSZ + slot] = NONE;
    m.left[seat]--;
    m.passes = 0;
    if (!m.left[seat]) { m.plays++; hand_end(seat, H_OUT); }
    else next_turn();
    return 0;
}

void pass(int seat)
{
    if (m.phase != P_PLAY || seat != m.turn) return;
    m.lacks[seat * 10 + m.end[0]] = 1;
    m.lacks[seat * 10 + m.end[1]] = 1;
    m.passes++;
    next_turn();
}

/* ---- a computer seat ---------------------------------------------------
 * It knows its own tiles, the line, and who passed on what: nothing a person
 * in that seat would not. */
static int seen(int n, int seat)        /* tiles with n on the table or held */
{
    int i, t, c;
    c = 0;
    for (i = m.chlo; i <= m.chhi; i++) {
        t = m.tile[i];
        if (tlo[t] == n || thi[t] == n) c++;
    }
    for (i = 0; i < HANDSZ; i++) {
        t = m.hand[seat * HANDSZ + i];
        if (t != NONE && (tlo[t] == n || thi[t] == n)) c++;
    }
    return c;
}

static int held(int n, int seat, int but)   /* of those, the ones I hold */
{
    int i, t, c;
    c = 0;
    for (i = 0; i < HANDSZ; i++) {
        t = m.hand[seat * HANDSZ + i];
        if (i != but && t != NONE && (tlo[t] == n || thi[t] == n)) c++;
    }
    return c;
}

static int worth(int seat, int slot, int end)
{
    int t, v, n, o, a, b, last;
    t = m.hand[seat * HANDSZ + slot];
    a = tlo[t];
    b = thi[t];
    v = a + b;
    if (a == b) v += 6;
    if (m.level == L_FRIENDLY) return v + (int)rnd(14);
    if (m.chlo > m.chhi)
        return v + 5 * (held(a, seat, slot) + held(b, seat, slot));
    o = m.end[1 - end];
    n = a == m.end[end] ? b : a;            /* the number I leave open */
    v += 5 * held(n, seat, slot);
    a = (seat + 1) & 3;
    if (m.lacks[a * 10 + n]) v += m.lacks[a * 10 + o] ? 24 : 10;
    a = (seat + 3) & 3;
    if (m.lacks[a * 10 + n]) v += 5;
    a = (seat + 2) & 3;
    if (m.lacks[a * 10 + n]) v -= 9;
    last = m.by[end ? m.chhi : m.chlo];     /* whose number do I cover? */
    if (last == a) v -= 7;
    else if (last != seat) v += 4;
    /* nobody left to answer either end: that ends the hand */
    if (seen(n, seat) == 10 && !held(n, seat, slot)
        && (n == o || (seen(o, seat) == 10 && !held(o, seat, slot)))) {
        b = pips_left(seat) - tlo[t] - thi[t];
        if (b < 8 * m.left[(seat + 1) & 3] && b < 8 * m.left[(seat + 3) & 3]) v += 40;
        else v -= 40;
    }
    return v;
}

void ai_choose(int seat)
{
    int i, e, t, v, best;
    best = -999;
    ai_slot = -1;
    ai_end = 1;
    for (i = 0; i < HANDSZ; i++) {
        t = m.hand[seat * HANDSZ + i];
        if (t == NONE) continue;
        for (e = 1; e >= 0; e--) {
            if (!tile_fits(t, e)) continue;
            if (!e && (m.chlo > m.chhi || m.end[0] == m.end[1])) continue;
            v = worth(seat, i, e);
            if (v > best) { best = v; ai_slot = i; ai_end = e; }
        }
    }
}

/* both machines' tables in one word: hands, ends, scores, generator */
word match_check(void)
{
    word c;
    int i;
    c = m.ra ^ (m.rb << 1) ^ m.plays;
    for (i = 0; i < DECK; i++) c = (c << 3 | c >> 13) ^ m.hand[i];
    c += m.end[0] * 31u + m.end[1] * 17u;
    return c ^ (m.score[0] << 8) ^ m.score[1];
}

/* a match read off a disk: could this be one? No index in it may leave its
 * table, and no tile may be in two places */
int match_ok(void)
{
    static unsigned char have[NTILES];
    int i, n, t, last;
    if (m.phase == P_IDLE) return 1;
    if (m.phase > P_HAND || m.turn > 3 || m.opener > 3 || m.level > 1 || m.how > H_TIE
        || m.passes > 4 || (m.winner > 3 && m.winner != NONE)) return 0;
    if (m.target != 100 && m.target != 150 && m.target != 200) return 0;
    if (m.score[0] > 999 || m.score[1] > 999 || m.points > 999 || !(m.ra | m.rb)) return 0;
    for (i = 0; i < NTILES; i++) have[i] = 0;
    for (i = 0; i < DECK; i++) {
        t = m.hand[i];
        if (t == NONE) continue;
        if (t >= NTILES || have[t]) return 0;
        have[t] = 1;
    }
    for (i = 0; i < 4; i++) {
        n = 0;
        for (t = 0; t < HANDSZ; t++) if (m.hand[i * HANDSZ + t] != NONE) n++;
        if (m.left[i] != n) return 0;
    }
    if (m.chlo > m.chhi) return m.chlo == m.chhi + 1;
    if (m.chhi >= CHMAX || m.chhi - m.chlo >= DECK) return 0;
    last = m.end[0];
    for (i = m.chlo; i <= m.chhi; i++) {
        t = m.tile[i];
        if (t >= NTILES || have[t] || m.by[i] > 3 || m.flip[i] > 1) return 0;
        have[t] = 1;
        if ((m.flip[i] ? tlo[t] : thi[t]) != last) return 0;
        last = m.flip[i] ? thi[t] : tlo[t];
    }
    return last == m.end[1];
}
