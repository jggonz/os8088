#include "parlor.h"

/* LexiBay (§152). The chart has a one-tile reef around all four sides,
 * so a word, jump over existing letters, or arrow never wraps a row.
 * The visible chart doubles as the preview. A nonzero berth remembers
 * which rack slot must get its letter back until the play is confirmed. */
#define SIDE 11
#define PITCH 13
#define CENTER 84
#define RACK 7
#define EDGE '#'
#define SEA 0
#define SWELL 1
#define ROSE 2
#define LETTER 9
#define EMPTY 35
#define MARK 36

int ground = 1;
char *button1 = "Play";
char *button2 = "Pass";
static char stock[] =
    "AAAAAAABBCCDDDEEEEEEEEEFFGGHHIIIIIIJKLLLLMMNNNNNOOOOOOPPQ"
    "RRRRRSSSSSTTTTTUUUUVWXYZ";
static char bag[sizeof(stock)], rack[RACK*2];
static char chart[PITCH*PITCH], berth[PITCH*PITCH], water[PITCH*PITCH];
static int placed[RACK], count, left, committed, captain, score[2], passes;
static int cur, step, armed, done, instructions, deals;
static char *message;
static char scores[23], sailing[23], preview[23];

/* Adjacent edits can touch the same cell. Queue each address at most once.
 * F2 and window exposures repaint all 121 cells, typing changes at most two. */
static unsigned char queued[PITCH*PITCH], changes[SIDE*SIDE];
static int changed_count, rack_cache[RACK];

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

static int face(int letter)
{
    if (letter=='A' || letter=='E' || letter=='I' ||
        letter=='O' || letter=='U') return 1;
    if (letter=='J' || letter=='Q' || letter=='X' || letter=='Z') return 4;
    return 2;
}

static char take(int i)
{
    char letter;
    letter = bag[i];
    bag[i] = bag[--left];
    return letter;
}

static void refill(int side)
{
    int i;
    for (i=side*RACK; i<(side+1)*RACK && left; ++i)
        if (!rack[i]) rack[i] = take(rnd(left));
}

void game_new(void)
{
    int i, j, x, y, p;
    captain = score[0] = score[1] = count = committed = passes = 0;
    done = instructions = changed_count = 0;
    cur = CENTER;
    step = 1;
    armed = -1;
    message = 0;
    for (i=0; i<PITCH*PITCH; ++i) {
        chart[i] = EDGE;
        berth[i] = queued[i] = 0;
    }
    for (y=0; y<SIDE; ++y) {
        for (x=0; x<SIDE; ++x) {
            p = PITCH*(y+1)+x+1;
            chart[p] = 0;
            water[p] = (x+y)&1;
            if (((x==1 || x==9) && (y==2 || y==8)) ||
                ((x==2 || x==8) && (y==1 || y==9)) ||
                ((x==0 || x==10 || x==5) && y==5) ||
                ((y==0 || y==10) && x==5))
                water[p] = ROSE;
        }
    }
    left = sizeof(stock)-1;
    for (i=0; i<left; ++i) bag[i] = stock[i];
    for (i=0; i<2*RACK; ++i) rack[i] = 0;
    /* The first hand teaches a crossing at A. The starter letters are
     * removed from the same stock as a regular deal. F2 deals freely. */
    if (!deals) {
        for (i=0; i<7; ++i) {
            for (j=0; bag[j]!="SAILBAY"[i]; ++j) {}
            rack[i<4 ? i : i+3] = take(j);
        }
        deals = 1;
    }
    refill(0);
    refill(1);
}

/* A singleton contributes nothing. Each full horizontal or vertical word
 * containing new letters contributes its face sum exactly once. */
static int word(int p, int stride)
{
    int total, len;
    while (chart[p-stride] >= 'A') p -= stride;
    total = len = 0;
    while (chart[p] >= 'A') {
        total += face(chart[p]);
        ++len;
        p += stride;
    }
    return len>1 ? total : 0;
}

static int old_tile(int p)
{
    return chart[p]>='A' && !berth[p];
}

static char *mistake;

static int evaluate(void)
{
    int i, low, high, p, stride, points, linked;
    mistake = "Place letters first";
    if (!count) return 0;
    low = high = placed[0];
    stride = count>1 && low/PITCH!=placed[1]/PITCH ? PITCH : 1;
    linked = 0;
    points = count==RACK ? 12 : 0;
    for (i=0; i<count; ++i) {
        p = placed[i];
        if ((stride==1 && p/PITCH!=low/PITCH) ||
            (stride==PITCH && p%PITCH!=low%PITCH)) {
            mistake = "Use one row or column";
            return 0;
        }
        if (p<low) low=p;
        if (p>high) high=p;
        if (water[p]==ROSE) points+=5;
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
    points += word(low,stride);
    for (i=0; i<count; ++i) points += word(placed[i],PITCH+1-stride);
    return points;
}

static void fail(char *why)
{
    message = why;
    cue(180);
}

static void put(int slot)
{
    int next;
    if (!cur) {
        fail("Choose another square");
        return;
    }
    slot += RACK*captain;
    armed = -1;
    placed[count++] = cur;
    berth[cur] = slot+1;
    chart[cur] = rack[slot];
    rack[slot] = 0;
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

static void play(void)
{
    int i, points;
    points = evaluate();
    if (!points) {
        fail(mistake);
        return;
    }
    for (i=0; i<count; ++i) {
        berth[placed[i]]=0;
        dirty(placed[i]);
    }
    score[captain] += points;
    committed += count;
    count = passes = 0;
    refill(captain);
    cue(880);
    turn();
}

static void trade(void)
{
    int i;
    static char returned[RACK];
    if (count || left<RACK) {
        fail(count ? "Recall tiles first" : "Too few tiles to trade");
        return;
    }
    for (i=0; i<RACK; ++i) {
        returned[i]=rack[captain*RACK+i];
        rack[captain*RACK+i]=take(rnd(left));
    }
    for (i=0; i<RACK; ++i) bag[left++]=returned[i];
    passes=0;
    message="Rack traded";
    turn();
}

void game_button(int index)
{
    instructions = 0;
    message = 0;
    if (done) return;
    if (index==1) play();
    else if (count) fail("Recall tiles first");
    else {
        ++passes;
        message="One more pass ends it";
        turn();
    }
}

void game_key(int ascii, int scan)
{
    int i, move, p;
    if (scan==59 || ascii=='?') {
        instructions=!instructions;
        return;
    }
    instructions=0;
    message=0;
    if (done) return;
    if (ascii>='A' && ascii<='Z') {
        for (i=0; i<RACK; ++i)
            if (rack[captain*RACK+i]==ascii) {
                put(i);
                return;
            }
        fail("Letter not in rack");
        return;
    }
    if (ascii==13) play();
    else if (scan==61) trade();
    else if (scan==62) game_button(2);
    else if (ascii==8 || ascii==27) {
        armed=-1;
        if (count) recall(count-1);
        if (ascii==27) while (count) recall(count-1);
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

void game_click(int x, int y)
{
    int i, p;
    instructions=0;
    message=0;
    if (done) return;
    if (y>=220) {
        if (x<64) game_key(8,0);
        else if (x>=288) trade();
        else {
            i=(x-64)/32;
            if (rack[captain*RACK+i]) armed=armed==i ? -1 : i;
        }
        return;
    }
    p=PITCH*(1+y/20)+x/32+1;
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

void game_tick(void) {}

static void paint_square(int p)
{
    int x, y, id;
    x=(p%PITCH-1)*32;
    y=(p/PITCH-1)*20;
    id=water[p];
    if (chart[p]) id=LETTER+chart[p]-'A';
    else if (p==cur) id+=step==1 ? 3 : 6;
    sprite(id,x,y);
    if (berth[p]) sprite(MARK,x,y+18);
}

static void show_status(void)
{
    int n,points;
    if (instructions) {
        line(0,"LexiBay   F1 to close");
        line(1,"Cross words. Stars +5");
        line(2,"Use all 7 for +12");
        line(3,"Players judge spelling");
        line(4,"F3 trade  F4 pass x2");
        return;
    }
    os88_strcpy(scores,"Tide ",23);
    os88_utoa(score[0],scores+5);
    n=os88_strlen(scores);
    os88_strcpy(scores+n,"   Surf ",23-n);
    os88_utoa(score[1],scores+n+8);
    line(0,scores);
    if (done) {
        line(1,score[0]==score[1] ? "Draw!" :
               score[0]>score[1] ? "Tide wins!" : "Surf wins!");
        line(2,passes==2 ? "Both players passed" : "Empty rack");
        line(3,"");
        line(4,"F2 for another match");
        return;
    }
    os88_strcpy(sailing,captain ? "Surf    Bag " : "Tide    Bag ",23);
    os88_utoa(left,sailing+12);
    line(1,sailing);
    os88_strcpy(preview,step==1 ? "Across" : "Down",23);
    if (count) {
        points=evaluate();
        n=os88_strlen(preview);
        os88_strcpy(preview+n,"    Play +",23-n);
        os88_utoa(points,preview+n+10);
    } else os88_strcpy(preview+os88_strlen(preview),"    Stars +5",14);
    line(2,preview);
    if (message) line(3,message);
    else if (armed>=0) line(3,"Click a square");
    else if (!cur) line(3,"Pick a square or Play");
    else if (count) line(3,"Enter play  Esc clear");
    else line(3,"Type or pick from rack");
    line(4,"Tab turns    F1 rules");
}

void game_draw(int full)
{
    int x,y,i,id,c;
    if (full) {
        for (y=1; y<=SIDE; ++y)
            for (x=1; x<=SIDE; ++x) paint_square(y*PITCH+x);
        box(0,220,352,36,6);
        sprite(37,0,226);
        sprite(38,288,226);
    }
    while (changed_count) {
        i=changes[--changed_count];
        queued[i]=0;
        if (!full) paint_square(i);
    }
    for (i=0; i<RACK; ++i) {
        c=rack[captain*RACK+i];
        id=c ? LETTER+c-'A' : EMPTY;
        if (armed==i) id+=64;
        if (full || rack_cache[i]!=id) {
            rack_cache[i]=id;
            sprite(id&63,64+i*32,228);
            if (armed==i) sprite(MARK,64+i*32,246);
        }
    }
    show_status();
}
