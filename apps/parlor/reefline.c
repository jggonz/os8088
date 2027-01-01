#include "parlor.h"

/* Reef Line, §155. A pearl or a shell sinks until it hits the reef.
 * Sentinel edges make the four line scans independent of screen geometry.
 * The falling piece is a sprite only. It enters the position on landing. */
#define COLS 7
#define ROWS 6
#define STRIDE 9
#define AREA 72
#define TOP 10
#define FLOOR 55
#define SHELL 1
#define PEARL 2
#define DRAW 3

int ground=1;
char *button1="Undo";
char *button2="Mode";

static unsigned char sea[AREA], floor_at[COLS], history[ROWS*COLS];
static int moves, who, result, local, column, falling, full_column;
static unsigned char dirty_cell[AREA], pending[ROWS*COLS];
static int nspots, header, report;
static char tally[24];
static int axes[]={1,STRIDE,STRIDE-1,STRIDE+1};

static void change(int p)
{
    if (!dirty_cell[p]) {
        dirty_cell[p]=1;
        pending[nspots++]=p;
    }
}

void game_new(void)
{
    int i;
    if (falling) later(0);
    nspots=falling=result=moves=full_column=0;
    for (i=0; i<AREA; ++i) {
        sea[i]=0;
        dirty_cell[i]=0;
    }
    for (i=0; i<COLS; ++i) floor_at[i]=FLOOR+i;
    column=3;
    who=SHELL;
    header=-1;
    report=1;
}

/* Count either side of an actual or hypothetical move. Only a real
 * win sets the bright border in the cell id (3 or 4). */
static int chain(int p, int stride, int player, int mark)
{
    int a,b,n;
    a=p;
    b=p;
    n=1;
    while (sea[a-stride]==player) { a-=stride; ++n; }
    while (sea[b+stride]==player) { b+=stride; ++n; }
    if (mark && n>=4) {
        for (; a<=b; a+=stride) {
            sea[a]=player+2;
            change(a);
        }
    }
    return n;
}

/* At most three probes per column: attack, defend and avoid providing
 * support for the shell right above. A probe never makes another probe.
 * Prefer the central channels if there is no tactical difference. */
static int value(int p, int player)
{
    int i,n,v;
    v=0;
    for (i=0; i<4; ++i) {
        n=chain(p,axes[i],player,0);
        if (n>=4) return 1024;
        if (n==3) v+=18;
        else if (n==2) v+=4;
    }
    return v;
}

static int choose(void)
{
    static int order[]={3,2,4,1,5,0,6};
    int i,c,p,a,b,v,best,pick;
    best=-2048;
    pick=0;
    for (i=0; i<COLS; ++i) {
        c=order[i];
        p=floor_at[c];
        if (p<TOP) continue;
        a=value(p,PEARL);
        if (a==1024) return c;
        b=value(p,SHELL);
        v=2*a+b;
        if (p>=TOP+STRIDE && value(p-STRIDE,SHELL)==1024) v-=512;
        if (v>best) {
            best=v;
            pick=c;
        }
    }
    return pick;
}

static void land(void)
{
    int i,p;
    p=falling;
    falling=0;
    sea[p]=who;
    floor_at[column]-=STRIDE;
    history[moves++]=column;
    change(p);
    report=1;
    for (i=0; i<4; ++i)
        if (chain(p,axes[i],who,1)>=4) result=who;
    if (!result && moves==COLS*ROWS) result=DRAW;
    if (result) {
        cue(result==DRAW ? 360 : 1040);
        return;
    }
    cue(who==SHELL ? 480 : 640);
    who=3-who;
    if (!local && who==PEARL) {
        column=choose();
        falling=TOP+column;
        change(falling);
    }
}

/* WM_TIMER is one-shot. If the kernel refuses, finish the drop and
 * its possible computer reply synchronously without a delay loop. */
static void advance(void)
{
    while (falling) {
        if (falling<floor_at[column]) {
            if (later(1)) return;
            change(falling);
            falling=floor_at[column];
        }
        land();
    }
}

void game_tick(void)
{
    if (!falling) return;
    change(falling);
    falling+=STRIDE;
    change(falling);
    advance();
}

static void drop(int c)
{
    if (result || falling) return;
    column=c;
    report=1;
    full_column=floor_at[c]<TOP;
    if (full_column) {
        cue(170);
        return;
    }
    falling=TOP+c;
    change(falling);
    advance();
}

static void retract(void)
{
    int p;
    column=history[--moves];
    floor_at[column]+=STRIDE;
    p=floor_at[column];
    sea[p]=0;
    change(p);
}

static void undo(void)
{
    int p;
    report=1;
    full_column=0;
    if (falling) {
        later(0);
        change(falling);
        falling=0;
        if (local || who==SHELL) return;
    }
    if (!moves) return;
    if (result) {
        for (p=TOP; p<=FLOOR+6; ++p)
            if (sea[p]>2) {
                sea[p]-=2;
                change(p);
            }
        result=0;
    }
    retract();
    /* In solo mode return to the last human decision, including when
     * the computer has not yet finished sinking its pearl. */
    if (!local && (moves&1)) retract();
    who=(moves&1)+1;
}

void game_button(int index)
{
    int i,p;
    if (index==1) undo();
    else {
        /* Keep the static frame on a mode change. Only the occupied
         * channels and the selection marker need to be repainted. */
        if (falling) {
            later(0);
            change(falling);
            falling=0;
        }
        for (i=0; i<COLS; ++i) {
            for (p=FLOOR+i; p>floor_at[i]; p-=STRIDE) {
                sea[p]=0;
                change(p);
            }
            floor_at[i]=FLOOR+i;
        }
        moves=result=full_column=0;
        local=!local;
        column=3;
        who=SHELL;
        report=1;
    }
}

void game_click(int x, int y)
{
    if (x>=32 && x<312) drop((x-32)/40);
}

void game_key(int ascii, int scan)
{
    if (ascii=='M') game_button(2);
    else if (ascii=='U' || ascii==8) undo();
    else if (ascii>='1' && ascii<='7') drop(ascii-'1');
    else if (ascii==13 || ascii==' ') drop(column);
    else if (!result && !falling && (scan==75 || scan==77)) {
        column=(column+(scan==75 ? 6 : 1))%COLS;
        if (full_column) report=1;
        full_column=0;
    }
}

static void draw_cell(int p)
{
    int i;
    i=p-TOP;
    sprite(p==falling ? who : sea[p], 32+40*(i%STRIDE), 32+36*(i/STRIDE));
}

static void frame_reef(void)
{
    int i;
    sprite(5,0,32);
    sprite(6,320,32);
    box(26,26,292,4,11);
    box(26,30,4,220,11);
    box(30,30,284,2,2);
    box(30,32,2,216,2);
    box(312,32,2,216,2);
    box(30,248,284,2,2);
    box(314,30,4,220,0);
    box(26,250,292,4,0);
    for (i=0; i<COLS; ++i) sprite(7+i,32+40*i,2);
}

static void panel_text(void)
{
    int n;
    if (result==SHELL) line(0,"Shells win!");
    else if (result==PEARL) line(0,"Pearls win!");
    else if (result==DRAW) line(0,"Reef full! Draw");
    else if (full_column) line(0,"Column full");
    else if (who==SHELL) line(0,local ? "Shells to play" : "Your turn - shells");
    else line(0,local ? "Pearls to play" : "Computer - pearls");
    os88_strcpy(tally,"Shells ",24);
    os88_utoa((moves+1)/2,tally+7);
    n=os88_strlen(tally);
    os88_strcpy(tally+n,"   Pearls ",24-n);
    os88_utoa(moves/2,tally+n+10);
    line(1,tally);
    line(2,local ? "Two players   M solo" : "Solo    M two players");
    line(3,result ? "New for another round" : "Four in a line wins");
    line(4,"1-7 drop    U undo");
}

void game_draw(int full)
{
    int c,p;
    if (full) {
        frame_reef();
        for (c=0; c<COLS; ++c)
            for (p=TOP+c; p<=FLOOR+c; p+=STRIDE) draw_cell(p);
    }
    while (nspots) {
        p=pending[--nspots];
        dirty_cell[p]=0;
        if (!full) draw_cell(p);
    }
    if (full || header!=column) {
        if (!full && header>=0) sprite(7+header,32+40*header,2);
        sprite(14,32+40*column,18);
        header=column;
    }
    if (full || report) {
        panel_text();
        report=0;
    }
}
