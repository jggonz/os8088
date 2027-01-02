#define STARHOP
#include "parlor.h"

/* Star Hop, Chinese checkers (§155.3). Columns are half steps. Two guard
 * rows all round make even a double step from a tip safe to inspect.
 * Zero is the empty hole and a sentinel for "no selection". */
#define NHOLES 121
#define WALL 9
#define OFF(y,x) (((y)+2)*32+16+(x))
#define ROW(q) (((q)>>5)-2)
#define COL(q) (((q)&31)-16)
#define BOARD (21*32)
#define SOUTH 1
#define NORTH 2
#define MEMORY 32

static int stride[6]={2,33,31,-2,-33,-31};
static int widths[17]={1,2,3,4,13,12,11,10,9,10,11,12,13,4,3,2,1};
static int opposite[7]={0,2,1,4,3,6,5};
static int seats[6][7]={
    {1,2,0}, {1,2,0}, {1,3,5,0}, {3,5,4,6,0},
    {1,6,3,2,5,4,0}, {1,6,3,2,5,4,0}
};
static unsigned char board[BOARD], camp[BOARD], legal[BOARD], visited[BOARD];
static int hole[NHOLES], homes[7][10];
static int mode=5, player, turn, winner, selected, focus, waiting;
static int targets[6], ntargets, trail[NHOLES], hops;
static int from[MEMORY], to[MEMORY], history, head_move;
static unsigned char queued[BOARD];
static int dirty[NHOLES], ndirty;

static void mark(int q)
{
    if (q && !queued[q]) {
        dirty[ndirty++]=q;
        queued[q]=1;
    }
}

static void cursor_at(int q)
{
    mark(focus);
    focus=q;
    mark(q);
}

static void clear_marks(void)
{
    int q;
    cursor_at(0);
    mark(selected);
    selected=0;
    while (ntargets) {
        q=targets[--ntargets];
        legal[q]=0;
        mark(q);
    }
}

static void clear_chain(void)
{
    while (hops) visited[trail[--hops]]=0;
    clear_marks();
}

static int zone(int y, int x)
{
    if (y<4) return NORTH;
    if (y>12) return SOUTH;
    if (y<8) {
        if (x < -y) return 3;
        if (x > y) return 5;
    } else {
        if (x < y-16) return 6;
        if (x > 16-y) return 4;
    }
    return 0;
}

void game_new(void)
{
    static int filled[7];
    int y,x,q,i,c,k;
    clear_chain();
    turn=winner=waiting=history=head_move=0;
    player=seats[mode][0];
    for (i=0;i<7;++i) filled[i]=0;
    for (i=0;i<BOARD;++i) board[i]=WALL;
    i=0;
    for (y=0;y<17;++y) {
        for (x=1-widths[y];x<widths[y];x+=2) {
            q=OFF(y,x);
            hole[i++]=q;
            board[q]=0;
            c=zone(y,x);
            camp[q]=c;
            if (c) {
                homes[c][filled[c]++]=q;
                for (k=0;seats[mode][k];++k)
                    if (c==seats[mode][k]) board[q]=c;
            }
            mark(q);
        }
    }
}

static int home_count(void)
{
    int i,n,c;
    n=0;
    c=opposite[player];
    for (i=0;i<10;++i)
        if (board[homes[c][i]]==player) ++n;
    return n;
}

static void move_ball(int a, int b)
{
    board[b]=board[a];
    board[a]=0;
    mark(a);
    mark(b);
}

/* One legal destination at most on each ray. Once the first hop lands,
 * ordinary steps and any previous landing in this turn are unavailable. */
static void select_hole(int q)
{
    int i,m,d;
    clear_marks();
    selected=q;
    mark(q);
    for (i=0;i<6;++i) {
        d=stride[i];
        m=q+d;
        if (board[m]==WALL) continue;
        if (board[m]) {
            m+=d;
            if (board[m] || visited[m]) continue;
            legal[m]=2;
        } else {
            if (hops) continue;
            legal[m]=1;
        }
        targets[ntargets++]=m;
        mark(m);
    }
}

static void finish_move(int a, int b)
{
    clear_chain();
    from[head_move]=a;
    to[head_move]=b;
    head_move=(head_move+1)%MEMORY;
    /* Never keep part of an old computer round. Five full six-seat
     * rounds fit in the same ring as sixteen two-seat rounds. */
    if (mode==5 && history==30) history-=6;
    if (!mode && history==MEMORY) history-=2;
    if (history<MEMORY) ++history;
    if (home_count()==10) {
        winner=player;
        waiting=0;
        cue(1400);
        return;
    }
    ++turn;
    if (!seats[mode][turn]) turn=0;
    player=seats[mode][turn];
    cue(640);
    waiting=turn!=0 && (mode==0 || mode==5);
}

/* Only an input callback launches the first reply. The timer callback
 * schedules the rest iteratively, even on a kernel without timers. */
static void end_turn(int a, int b)
{
    finish_move(a,b);
    if (waiting && !later(5)) game_tick();
}

static void activate(int q)
{
    int a;
    if (waiting || winner || !q) return;
    if (q==selected) {
        if (hops) end_turn(trail[0],q);
        else clear_marks();
    } else if (!hops && board[q]==player) {
        select_hole(q);
    } else if (legal[q]) {
        a=selected;
        move_ball(a,q);
        if (legal[q]==1) {
            end_turn(a,q);
        } else {
            trail[hops++]=a;
            visited[a]=1;
            select_hole(q);
            if (!ntargets) end_turn(trail[0],q);
            else cue(870);
        }
    } else {
        cue(170);
    }
}

/* Score a hole in the moving team's frame of reference. The lattice
 * uses half columns, so x and y have the same parity. Rotating by 60
 * degrees amounts to two exact halvings, even in the two side arms.
 * Bring lagging pieces toward the axis and fill the far camp first. */
static int value(int q)
{
    int x,y,t;
    x=COL(q);
    y=ROW(q)-8;
    if (player>2) {
        if (player>=5) x=-x;
        t=(x+y)/2;
        x=(x-3*y)/2;
        y=(player&1)?t:-t;
    } else if (player==SOUTH) y=-y;
    if (x<0) x=-x;
    return (8+y)*16-3*x+(camp[q]==opposite[player]?64:0);
}

/* A jump is the first choice for a hint. A focused landing always has
 * priority over this default. The side panel uses the same answer as
 * Enter without changing the board, the selection or the search state. */
static int landing(void)
{
    int i,q,pick,high,v;
    high=-30000;
    pick=0;
    for (i=0;i<ntargets;++i) {
        q=targets[i];
        v=value(q)+(legal[q]==2?512:0);
        if (v>high) {
            high=v;
            pick=q;
        }
    }
    return pick;
}

int suggested(void)
{
    return selected && !focus && !hops ? landing() : 0;
}

/* The queue doubles as the list of visited flags to reset. A later hop
 * may not use the marble's starting square as a bridge. A hint stops
 * after the initial six rays so its landing can be played in one click.
 * A computer turn searches all the reachable landings. */
static int queue[NHOLES];
static int best, source, destination;

static void search(int a,int hint)
{
    int head,tail,i,b,q,d,base,v,jump;
    base=value(a);
    base+=base/16;               /* prefer a marble farther from home */
    board[a]=0;
    queue[0]=a;
    visited[a]=1;
    tail=1;
    for (head=0;head<tail;++head) {
        q=queue[head];
        for (i=0;i<6;++i) {
            d=stride[i];
            b=q+d;
            jump=board[b];
            if (jump==WALL) continue;
            if (jump) {
                b+=d;
                if (board[b] || visited[b]) continue;
                if (!hint) {
                    visited[b]=1;
                    queue[tail++]=b;
                }
            } else if (head) continue;
            v=value(b)-base;
            if (hint && jump) v+=512;
            if (v>best) {
                source=a;
                destination=b;
                best=v;
            }
        }
    }
    board[a]=player;
    while (tail) visited[queue[--tail]]=0;
}

static void choose_move(int hint)
{
    int i,q;
    best=-30000;
    source=destination=0;
    for (i=0;i<NHOLES;++i) {
        q=hole[i];
        if (board[q]==player) search(q,hint);
    }
}

static void hint_move(void)
{
    if (selected && ntargets) {
        cursor_at(landing());
        return;
    }
    choose_move(1);
    if (source) {
        select_hole(source);
        cursor_at(destination);
    } else cue(170);
}

void game_tick(void)
{
    /* Keep the whole CPU round busy, including the search itself.
     * finish_move publishes the next seat or ends the game. */
    while (waiting) {
        choose_move(0);
        if (source) move_ball(source,destination);
        /* A forced pass is recorded as 0 -> 0 and undoes normally. */
        finish_move(source,destination);
        if (!waiting || later(5)) return;
    }
}

static void undo(void)
{
    int i;
    if (selected) {
        if (hops) move_ball(selected,trail[0]);
        clear_chain();
        return;
    }
    cursor_at(0);
    waiting=0;
    if (!history) return;
    do {
        --history;
        head_move=(head_move+MEMORY-1)%MEMORY;
        i=head_move;
        if (to[i]) move_ball(to[i],from[i]);
        if (winner) winner=0;
        else {
            if (!turn) while (seats[mode][turn+1]) ++turn;
            else --turn;
            player=seats[mode][turn];
        }
    } while ((mode==0 || mode==5) && turn && history);
}

void game_button(int index)
{
    if (index==1) undo();
    else {
        mode=(mode+1)%6;
        game_new();
    }
}

void game_click(int x, int y)
{
    int row,col;
    if (y<8 || y>=280) return;
    row=(y-8)>>4;
    col=x-208+widths[row]*14;
    if (col<0 || col>=widths[row]*28) return;
    activate(OFF(row,col/28*2+1-widths[row]));
}

static void cycle(int delta)
{
    int i,n,start,q;
    n=selected?ntargets:NHOLES;
    if (!n) return;
    start=0;
    if (focus) {
        while (start<n && (selected?targets[start]:hole[start])!=focus) ++start;
    } else if (delta>0) start=n-1;
    for (i=0;i<n;++i) {
        start+=delta;
        if (start>=n) start=0;
        if (start<0) start=n-1;
        q=selected?targets[start]:hole[start];
        if (selected || board[q]==player) {
            cursor_at(q);
            return;
        }
    }
}

void game_key(int ascii, int scan)
{
    int q;
    if (ascii=='U') undo();
    else if (ascii==27) {
        if (selected) undo();
        else cursor_at(0);
    }
    else if (ascii=='M') game_button(2);
    else if (!waiting && !winner) {
        if (ascii=='H') hint_move();
        else if (ascii==9 || scan==77 || scan==80) cycle(1);
        else if (scan==75 || scan==72) cycle(-1);
        else if (ascii==13 || ascii==32) {
            if (focus) activate(focus);
            else if (selected) {
                q=suggested();
                activate(q?q:selected);
            } else hint_move();
        }
    }
}

#ifndef PARLOR_HOST
#include "shui.h"
#else
/* Host rule tests consume the same dirty queue between inputs. */
void game_draw(int full)
{
    (void)full;
    while (ndirty) queued[dirty[--ndirty]]=0;
}
#endif
