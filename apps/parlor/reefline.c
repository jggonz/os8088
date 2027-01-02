#define REEFLINE
#include "parlor.h"

/* Reef Line, §155.4. A pearl or a shell sinks until it hits the reef.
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

static unsigned char sea[AREA], floor_at[COLS], history[ROWS*COLS];
static int moves, who, result, local, column, falling, full_column;
static unsigned char dirty_cell[AREA], pending[ROWS*COLS];
static int nspots, wins[3];
static int axes[]={1,STRIDE,STRIDE-1,STRIDE+1};

static void change(int p)
{
    if (!dirty_cell[p]) {
        dirty_cell[p]=1;
        pending[nspots++]=p;
    }
}

/* Keep pending changes through a reset, e.g. when the board has been
 * obscured. Only occupied holes and a cancelled fall need clearing. */
static void new_round(void)
{
    int i;
    if (falling) {
        later(0);
        change(falling);
    }
    falling=result=moves=full_column=0;
    for (i=TOP; i<FLOOR+COLS; ++i) {
        if (sea[i]) {
            sea[i]=0;
            change(i);
        }
    }
    for (i=0; i<COLS; ++i) floor_at[i]=FLOOR+i;
    column=3;
    who=SHELL;
}

void game_new(void)
{
    wins[SHELL]=wins[PEARL]=0;
    new_round();
}

/* Count either side of an actual or hypothetical move. Only a real
 * win sets the bright border in the cell id (3 or 4). */
static int line_at(unsigned char *cells, int p, int stride, int player, int mark)
{
    int a,b,n;
    a=p;
    b=p;
    n=1;
    while (cells[a-stride]==player) { a-=stride; ++n; }
    while (cells[b+stride]==player) { b+=stride; ++n; }
    if (mark && n>=4) {
        for (; a<=b; a+=stride) {
            cells[a]=player+2;
            change(a);
        }
    }
    return n;
}

/* The save validator runs the same scan on a scratch board. */
#define chain(p,stride,player,mark) line_at(sea,p,stride,player,mark)

/* At most three probes per column: attack, defend and avoid providing
 * support for a win right above. A probe never makes another probe.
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
        a=value(p,who);
        if (a==1024) return c;
        b=value(p,3-who);
        v=2*a+b;
        if (p>=TOP+STRIDE && value(p-STRIDE,3-who)==1024) v-=512;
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
    for (i=0; i<4; ++i)
        if (chain(p,axes[i],who,1)>=4) result=who;
    if (result) ++wins[who];
    else if (moves==COLS*ROWS) result=DRAW;
    if (result) {
        cue(result==DRAW ? 360 : 1040);
        return;
    }
    cue(who==SHELL ? 480 : 640);
    who=3-who;
    if (!local && who==PEARL) {
        column=choose();
        falling=TOP+column;
    }
}

/* WM_TIMER is one-shot. If the kernel refuses, finish the drop and
 * its possible computer reply synchronously. Mark only visible positions
 * so a refused fall has no intermediate holes to repaint. */
static void advance(void)
{
    while (falling) {
        if (falling<floor_at[column]) {
            if (later(1)) {
                change(falling);
                return;
            }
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
    advance();
}

static void drop(int c)
{
    if (result || falling) return;
    column=c;
    full_column=floor_at[c]<TOP;
    if (full_column) {
        cue(170);
        return;
    }
    falling=TOP+c;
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
    full_column=0;
    if (falling) {
        later(0);
        change(falling);
        falling=0;
        if (local || who==SHELL) return;
    }
    if (!moves) return;
    if (result) {
        if (result!=DRAW) --wins[who];
        for (p=TOP; p<FLOOR+COLS; ++p)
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
    if (index==1) undo();
    else {
        local=!local;
        game_new();
    }
}

void game_click(int x, int y)
{
    if (x>=16 && x<408 && y>=0 && y<268) drop((x-16)/56);
}

void game_key(int ascii, int scan)
{
    if (ascii=='M') game_button(2);
    else if (ascii=='U' || ascii==8) undo();
    else if (falling) return;
    else if (ascii==13 || ascii==' ') {
        if (!result) drop(column);
        else if (wins[who]==3) game_new();
        else new_round();
    } else if (result) return;
    else if (ascii>='1' && ascii<='7') drop(ascii-'1');
    else if (ascii=='H' || scan==75 || scan==77) {
        if (ascii=='H') column=choose();
        else column=(column+(scan==75 ? 6 : 1))%COLS;
        full_column=0;
    }
}

#ifndef PARLOR_HOST
#include "rfui.h"
#else
void game_draw(int full)
{
    (void)full;
    while (nspots) dirty_cell[pending[--nspots]]=0;
}
#endif
