/* Lexical (§153). A one-cell border prevents wrap during word scans.
 * Each tentative letter remembers its original rack slot in berth.
 * Only the letter and unpadded square number travel over the cable. */
#define SIDE 15
#define PITCH 17
#define CENTER 144
#define RACK 7
#define EDGE '#'

static char stock[] =
    "AAAAAAAAABBCCDDDDEEEEEEEEEEEEFFGGGHHIIIIIIIIIJKLLLLMMNNNNNN"
    "OOOOOOOOPPQRRRRRRSSSSTTTTTTUUUUVVWWXYYZ";
static char bag[sizeof(stock)], rack[RACK*2];
static char chart[PITCH*PITCH], berth[PITCH*PITCH], water[PITCH*PITCH];
static int placed[RACK], count, left, committed, captain, score[2], passes;
static int cur, step, armed, done, instructions, deals;
static char *message, *mistake;
static char recent[3][23];
static unsigned lx_seed;
static unsigned char queued[PITCH*PITCH];
static int changes[SIDE*SIDE], changed_count;

/* Column A..H of rows 1..8, reflected about the central rank and file.
 * 1/2 double/triple the letter, 3/4 double/triple the word, 5 marks H8. */
static char *premiums[] = {
    "40000003", "01000000", "00200200", "00030010",
    "10000000", "02000100", "00300000", "40000005"
};

static void dirty(int pos)
{
    if (pos && !queued[pos]) {
        queued[pos] = 1;
        changes[changed_count++] = pos;
    }
}

static void aim(int pos)
{
    dirty(cur);
    cur = pos;
    dirty(cur);
}

int face(int letter)
{
    static char values[] = {1,3,3,2,1,4,2,4,1,8,5,1,3,1,1,3,10,1,1,1,1,4,4,8,4,10};
    if (letter<'A' || letter>'Z') return 0;
    return values[letter-'A'];
}

static char take(int i)
{
    char letter;
    letter = bag[i];
    bag[i] = bag[--left];
    return letter;
}

/* Only drawing from the bag advances this stream. Local UI shuffles
 * use the OS random source and can never change the next shared draw. */
static char draw_tile(void)
{
    lx_seed = (lx_seed*25173u+13849u)&65535u;
    return take((lx_seed>>1)%left);
}

static void refill(int side)
{
    int i;
    for (i=side*RACK; i<(side+1)*RACK && left; ++i)
        if (!rack[i]) rack[i] = draw_tile();
}

static void deal_tiles(unsigned seed, int tutorial)
{
    int i, j, x, y, p;
    lx_seed = seed;
    captain = score[0] = score[1] = count = committed = passes = 0;
    done = instructions = changed_count = 0;
    cur = CENTER;
    step = 1;
    armed = -1;
    message = 0;
    for (i=0; i<3; ++i) recent[i][0]=0;
    for (i=0; i<PITCH*PITCH; ++i) {
        chart[i] = EDGE;
        berth[i] = queued[i] = 0;
    }
    for (y=0; y<SIDE; ++y) {
        for (x=0; x<SIDE; ++x) {
            p = PITCH*(y+1)+x+1;
            chart[p] = 0;
            water[p] = premiums[y<8 ? y : 14-y][x<8 ? x : 14-x]-'0';
        }
    }
    left = sizeof(stock)-1;
    for (i=0; i<left; ++i) bag[i] = stock[i];
    for (i=0; i<2*RACK; ++i) rack[i] = 0;
    if (tutorial) {
        for (i=0; i<10; ++i) {
            for (j=0; bag[j]!="PIXELLOGIC"[i]; ++j) {}
            rack[i<5 ? i : i+2] = take(j);
        }
    }
    refill(0);
    refill(1);
}

void lx_deal(unsigned seed)
{
    deal_tiles(seed,1);
}

void game_new(void)
{
    deal_tiles(rnd(32767),!deals);
    deals=1;
}

/* Remember the first real word for the history. A one-tile play may
 * extend both axes. Only newly covered squares contribute premiums. */
static int word_start, word_step;
static int word(int p, int stride)
{
    int total, len, multiplier, start, v, bonus;
    while (chart[p-stride] >= 'A') p -= stride;
    start=p;
    total=len=0;
    multiplier=1;
    while (chart[p] >= 'A') {
        v=face(chart[p]);
        if (berth[p]) {
            bonus=water[p];
            if (bonus==1 || bonus==2) v*=bonus+1;
            if (bonus>=3) multiplier*=bonus==4 ? 3 : 2;
        }
        total+=v;
        ++len;
        p+=stride;
    }
    if (len<2) return 0;
    if (!word_start) {
        word_start=start;
        word_step=stride;
    }
    return total*multiplier;
}

static int old_tile(int p)
{
    return chart[p]>='A' && !berth[p];
}

int evaluate(void)
{
    int i, low, high, p, stride, points, linked;
    mistake = "Place letters first";
    if (!count) return 0;
    low = high = placed[0];
    stride = count>1 && low/PITCH!=placed[1]/PITCH ? PITCH : 1;
    linked = 0;
    points = count==RACK ? 50 : 0;
    for (i=0; i<count; ++i) {
        p = placed[i];
        if ((stride==1 && p/PITCH!=low/PITCH) ||
            (stride==PITCH && p%PITCH!=low%PITCH)) {
            mistake = "Use one row or column";
            return 0;
        }
        if (p<low) low=p;
        if (p>high) high=p;
        if (old_tile(p-1) || old_tile(p+1) ||
            old_tile(p-PITCH) || old_tile(p+PITCH)) linked=1;
    }
    for (p=low; p<high; p+=stride)
        if (!chart[p]) {
            mistake = "Fill the gap";
            return 0;
        }
    if (!committed && (!chart[CENTER] || count==1)) {
        mistake = "Cover center, 2+ tiles";
        return 0;
    }
    if (committed && !linked) {
        mistake = "Touch an old letter";
        return 0;
    }
    word_start=0;
    points += word(low,stride);
    for (i=0; i<count; ++i) points += word(placed[i],PITCH+1-stride);
    return points;
}

static void fail(char *why)
{
    message = why;
    cue(180);
}

static void place_tile(int p, int slot)
{
    placed[count++]=p;
    berth[p]=slot+1;
    chart[p]=rack[slot];
    rack[slot]=0;
    dirty(p);
}

static void put(int slot)
{
    int next;
    if (!cur) {
        fail("Choose another square");
        return;
    }
    armed = -1;
    place_tile(cur,slot+RACK*captain);
    next = cur+step;
    while (chart[next]>='A') next+=step;
    aim(chart[next]==EDGE ? 0 : next);
    cue(600);
}

static void recall(int i)
{
    int p;
    p = placed[i];
    rack[berth[p]-1] = chart[p];
    chart[p] = berth[p] = 0;
    --count;
    for (; i<count; ++i) placed[i] = placed[i+1];
    aim(p);
}

static void turn(void)
{
    int i;
    armed = -1;
    if (!left) {
        for (i=0; i<RACK; ++i)
            if (rack[captain*RACK+i]) break;
        if (i==RACK) done=1;
    }
    if (passes==2) done=1;
    if (done) {
        aim(0);
        cue(1200);
    } else {
        captain = 1-captain;
        step = 1;
        aim(committed ? 0 : CENTER);
    }
}

/* Sort the outgoing set. Two peers can have the same letters in a
 * different order, but their bags must agree at every index. */
static void exchange(void)
{
    int i,j;
    static char returned[RACK];
    char c;
    for (i=0; i<RACK; ++i) {
        c=rack[captain*RACK+i];
        j=i;
        while (j && returned[j-1]>c) {
            returned[j]=returned[j-1];
            --j;
        }
        returned[j]=c;
        rack[captain*RACK+i]=draw_tile();
    }
    for (i=0; i<RACK; ++i) bag[left++]=returned[i];
}

static void record_play(int kind, int points)
{
    int p,n;
    char *s;
    os88_strcpy(recent[2],recent[1],23);
    os88_strcpy(recent[1],recent[0],23);
    s=recent[0];
    os88_strcpy(s,captain ? "P2 " : "P1 ",23);
    if (kind!=1) {
        os88_strcpy(s+3,kind==2 ? "PASS" : "SWAP",20);
        return;
    }
    n=3;
    p=word_start;
    while (chart[p]>='A' && n<12) {
        s[n++]=chart[p];
        p+=word_step;
    }
    s[n++]=' ';
    s[n++]='A'+word_start%PITCH-1;
    os88_utoa(word_start/PITCH,s+n);
    n=os88_strlen(s);
    s[n++]=' ';
    s[n++]='+';
    os88_utoa(points,s+n);
}

/* Commit and publish at the same boundary for Play, Pass and Swap.
 * All validation precedes emission, scoring and advancing the draw stream. */
static int accept_turn(int kind, int remote)
{
    int i,p,points;
    static unsigned char action[15];
    points=0;
    if (kind==1) {
        points=evaluate();
        if (!points) {
            if (!remote) fail(mistake);
            return 0;
        }
    } else if (count || (kind==3 && left<RACK)) {
        if (!remote) fail(count ? "Recall tiles first" : "Too few tiles to trade");
        return 0;
    }
    if (!remote) {
        for (i=0; i<15; ++i) action[i]=0;
        action[0]=count;
        for (i=0; i<count; ++i) {
            p=placed[i];
            action[1+i*2]=(p/PITCH-1)*SIDE+p%PITCH-1;
            action[2+i*2]=chart[p];
        }
        lx_emit(kind,action);
    }
    message=0;
    record_play(kind,points);
    if (kind==1) {
        for (i=0; i<count; ++i) {
            berth[placed[i]]=0;
            dirty(placed[i]);
        }
        score[captain]+=points;
        committed+=count;
        count=passes=0;
        refill(captain);
        cue(880);
    } else if (kind==2) {
        ++passes;
        message="One more pass ends it";
    } else {
        exchange();
        passes=0;
        message="Rack traded";
    }
    turn();
    if (done) message=score[0]==score[1] ? "Draw" :
                       score[0]>score[1] ? "Player 1 wins!" : "Player 2 wins!";
    return 1;
}

int lx_apply(int kind, unsigned char *data)
{
    int saved,i,j,p,c;
    if (done || count || kind<1 || kind>3) return 0;
    if (kind!=1) return !data[0] && accept_turn(kind,1);
    if (!data[0] || data[0]>RACK) return 0;
    saved=cur;
    for (i=0; i<data[0]; ++i) {
        p=data[1+2*i];
        c=data[2+2*i];
        if (p>=SIDE*SIDE || c<'A' || c>'Z') break;
        p=(p/SIDE+1)*PITCH+p%SIDE+1;
        if (chart[p]) break;
        for (j=0; j<RACK; ++j)
            if (rack[captain*RACK+j]==c) break;
        if (j==RACK) break;
        place_tile(p,captain*RACK+j);
    }
    if (i==data[0] && accept_turn(1,1)) return 1;
    while (count) recall(count-1);
    aim(saved);
    return 0;
}

static void shuffle_rack(void)
{
    int i,j;
    char *hand,c;
    if (count) {
        fail("Recall tiles first");
        return;
    }
    armed=-1;
    hand=rack+captain*RACK;
    for (i=RACK-1; i>0; --i) {
        j=rnd(i+1);
        c=hand[j];
        hand[j]=hand[i];
        hand[i]=c;
    }
}

void game_button(int index)
{
    if (done) return;
    instructions=0;
    message=0;
    accept_turn(index==1 ? 1 : 2,0);
}

void game_key(int ascii, int scan)
{
    int i, move, p;
    if (scan==59 || ascii=='?') {
        instructions=!instructions;
        return;
    }
    instructions=0;
    if (done) return;
    message=0;
    if (ascii>='A' && ascii<='Z') {
        for (i=0; i<RACK; ++i)
            if (rack[captain*RACK+i]==ascii) {
                put(i);
                return;
            }
        fail("Letter not in rack");
        return;
    }
    if (ascii==13) accept_turn(1,0);
    else if (scan==61) accept_turn(3,0);
    else if (scan==62) game_button(2);
    else if (scan==65) shuffle_rack();
    else if (ascii==8 || ascii==27 || scan==66) {
        armed=-1;
        if (count) recall(count-1);
        if (ascii!=8) while (count) recall(count-1);
    } else if (ascii==9 || ascii==' ') {
        step=PITCH+1-step;
        dirty(cur);
    } else {
        move=0;
        if (scan==75) move=-1;
        if (scan==77) move=1;
        if (scan==72) move=-PITCH;
        if (scan==80) move=PITCH;
        if (!move) return;
        p=cur ? cur : CENTER;
        do { p+=move; } while (chart[p]>='A');
        if (!chart[p]) aim(p);
    }
}

void pick_slot(int i)
{
    if (done || i<0 || i>=RACK) return;
    instructions=0;
    message=0;
    if (rack[captain*RACK+i]) armed=armed==i ? -1 : i;
}

void pick_cell(int p)
{
    int i;
    if (done || p<0 || p>=PITCH*PITCH || chart[p]==EDGE) return;
    instructions=0;
    message=0;
    if (berth[p]) {
        armed=-1;
        for (i=0; i<count; ++i)
            if (placed[i]==p) {
                recall(i);
                return;
            }
    } else if (chart[p]) fail("Already played");
    else if (armed>=0) {
        aim(p);
        put(armed);
    } else if (cur==p) game_key(9,0);
    else aim(p);
}
