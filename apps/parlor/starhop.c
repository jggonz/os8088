#include "parlor.h"

/* Star Hop, Chinese checkers (§152). Columns are half steps. Two guard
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

int ground=1;
char *button1="Undo";
char *button2="Mode";

static int stride[6]={2,33,31,-2,-33,-31};
static int widths[17]={1,2,3,4,13,12,11,10,9,10,11,12,13,4,3,2,1};
static int opposite[7]={0,2,1,4,3,6,5};
static int seats[5][7]={
    {1,2,0}, {1,2,0}, {1,3,5,0}, {3,5,4,6,0}, {1,6,3,2,5,4,0}
};
static char *modes[5]={"Solo vs computer","2 players","3 players",
                       "4 players","6 players"};
static char *goals[7]={"","Red   > North","Blue  > South","Gold  > South east",
                       "Green > North west","Pink  > South west","Aqua  > North east"};
static char *wins[7]={"","Red wins!","Blue wins!","Gold wins!",
                     "Green wins!","Pink wins!","Aqua wins!"};
static unsigned char board[BOARD], camp[BOARD], legal[BOARD], visited[BOARD];
static int hole[NHOLES], homes[7][10];
static int mode, player, turn, winner, selected, focus, waiting;
static int targets[6], ntargets, trail[NHOLES], hops;
static int from[MEMORY], to[MEMORY], history, head_move;
static unsigned char queued[BOARD];
static int dirty[NHOLES], ndirty, badge;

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
    /* A solo undo rolls back a pair. Retire the oldest whole round
     * as soon as its first half is overwritten. */
    if (!mode && history==MEMORY) history-=2;
    if (history<MEMORY) ++history;
    if (home_count()==10) {
        winner=player;
        cue(1400);
        return;
    }
    ++turn;
    if (!seats[mode][turn]) turn=0;
    player=seats[mode][turn];
    cue(640);
    if (!mode && player==NORTH) {
        waiting=1;
        if (!later(5)) game_tick();
    }
}

static void activate(int q)
{
    int a;
    if (waiting || winner || !q) return;
    if (q==selected) {
        if (hops) finish_move(trail[0],q);
        else clear_marks();
    } else if (!hops && board[q]==player) {
        select_hole(q);
    } else if (legal[q]) {
        a=selected;
        move_ball(a,q);
        if (legal[q]==1) {
            finish_move(a,q);
        } else {
            trail[hops++]=a;
            visited[a]=1;
            select_hole(q);
            if (!ntargets) finish_move(trail[0],q);
            else cue(870);
        }
    } else {
        cue(170);
    }
}

/* Breadth-first jump reach for the north player. All intermediate landings
 * are empty again. Only the start must be lifted from the occupancy map.
 * A queue doubles as the list of flags to reset for the next marble. */
static int queue[NHOLES];
static int best, source, destination;
static int value(int q)
{
    int x,y;
    x=COL(q);
    if (x<0) x=-x;
    y=ROW(q);
    return y*16-x*3+(camp[q]==SOUTH ? 48 : 0);
}

static void consider(int a, int b)
{
    int score;
    score=value(b)-value(a)-ROW(a);
    if (score>best) {
        source=a;
        destination=b;
        best=score;
    }
}

static void search(int a)
{
    int head,tail,i,b,q,d;
    board[a]=0;
    queue[0]=a;
    visited[a]=1;
    tail=1;
    for (head=0;head<tail;++head) {
        q=queue[head];
        for (i=0;i<6;++i) {
            d=stride[i];
            b=q+d;
            if (board[b]==WALL) continue;
            if (!board[b]) {
                if (!head) consider(a,b);
            } else {
                b+=d;
                if (!board[b] && !visited[b]) {
                    visited[b]=1;
                    queue[tail++]=b;
                    consider(a,b);
                }
            }
        }
    }
    board[a]=NORTH;
    while (tail) visited[queue[--tail]]=0;
}

void game_tick(void)
{
    int i;
    if (!waiting) return;
    waiting=0;
    best=-30000;
    source=0;
    for (i=0;i<NHOLES;++i)
        if (board[hole[i]]==NORTH) search(hole[i]);
    if (source) {
        move_ball(source,destination);
        finish_move(source,destination);
    } else {
        /* No legal move. Record a pass so Undo still restores a round. */
        finish_move(0,0);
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
    } while (!mode && player==NORTH && history);
}

void game_button(int index)
{
    if (index==1) undo();
    else {
        mode=(mode+1)%5;
        game_new();
    }
}

void game_click(int x, int y)
{
    int row,col;
    if (y<10 || y>=248) return;
    row=(y-10)/14;
    col=(x-176+widths[row]*12);
    if (col<0 || col>=widths[row]*24) return;
    activate(OFF(row,col/24*2+1-widths[row]));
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
    if (ascii=='U') undo();
    else if (ascii==27) {
        if (selected) undo();
        else cursor_at(0);
    }
    else if (ascii=='M') game_button(2);
    else if (!waiting && !winner) {
        if (ascii==9 || scan==77 || scan==80) cycle(1);
        else if (scan==75 || scan==72) cycle(-1);
        else if (ascii==13 || ascii==32) {
            if (focus || selected) activate(focus?focus:selected);
            else cycle(1);
        }
    }
}

static void tile(int q)
{
    int y,phase,id;
    y=ROW(q);
    phase=y&1;
    id=board[q];
    if (q==focus && !id) id=31+phase;
    else {
        if (q==focus || q==selected) id+=7;
        else if (legal[q]) id=7;
        id+=phase*14;
    }
    sprite(id,168+COL(q)*12-phase*4,10+14*y);
}

static void sky(void)
{
    int y,p,x;
    label(40,12,"Turn",15,ground);
    sprite(28,0,212);
    sprite(29,280,212);
    sprite(30,80,32);
    sprite(30,248,14);
    sprite(30,64,122);
    sprite(30,272,114);
    sprite(30,96,202);
    sprite(30,224,224);
    for (y=0;y<17;++y) {
        p=y<4 || (y>=8 && y<=12);
        x=168-12*(widths[y]-1)-4*(y&1);
        sprite(33+p,x-8,10+14*y);
        sprite(35+p,x+24*widths[y],10+14*y);
    }
}

void game_draw(int full)
{
    static char score[16]="At goal  0/10";
    int n,q;
    if (full) {
        sky();
        ndirty=0;
        for (n=0;n<NHOLES;++n) {
            tile(hole[n]);
            queued[hole[n]]=0;
        }
    } else {
        while (ndirty) {
            q=dirty[--ndirty];
            queued[q]=0;
            tile(q);
        }
    }
    if (full || badge!=player) {
        sprite(player,8,12);
        badge=player;
    }
    n=home_count();
    score[8]=n==10?'1':' ';
    score[9]='0'+n%10;
    line(0,winner?wins[player]:goals[player]);
    line(1,modes[mode]);
    line(2,score);
    if (winner) {
        line(3,"All ten home!");
        line(4,"New starts a game");
    } else if (waiting) {
        line(3,"Computer thinking...");
        line(4,"");
    } else if (hops) {
        line(3,"Hop to a diamond or");
        line(4,"click ball to finish");
    } else if (selected) {
        line(3,ntargets?"Move to a diamond":"No move here");
        line(4,"Click ball to cancel");
    } else {
        line(3,"Choose a marble");
        line(4,"Tab / Enter or mouse");
    }
}
