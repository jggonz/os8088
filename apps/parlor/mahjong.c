#include "parlor.h"

/* §153. Each square holds an aligned stack. Both neighbours are compared
 * at the height of the visible face, never at the floor of the board. */
int ground = 2;
char *button1 = "Hint";
char *button2 = "Undo";

#define COLS 14
#define ROWS 8
#define CELLS 112
#define TIER 128 /* padded stride keeps 8086 indexing a shift */
#define FACES 36
#define PAIRS 72
#define NONE -1
#define LEDGE 36
#define MARK 38

typedef unsigned char Byte;
static Byte spans[] = {
    6,10,12,14,14,12,10,6,
    0,4,8,10,10,8,4,0,
    0,0,2,6,6,2,0,0
};
static Byte height[CELLS], tiles[TIER*3];
static Byte path[PAIRS*2], history[PAIRS*2];
static int taken, selected, hint1, hint2, cursor, best1, best2;
static char *notice;
static char score[22] = "Pairs left   72";
static Byte damage[CELLS], pending[CELLS];
static int count;

static int free_tile(int p)
{
    int z;
    z=height[p];
    return z && (p%COLS==0 || height[p-1]<z ||
                 p%COLS==COLS-1 || height[p+1]<z);
}

static int face(int p)
{
    return tiles[(height[p]-1)*TIER+p];
}

/* Split one shuffled bag of pairs among the tiers. Each tier is peeled
 * from either end of two random nonempty rows. When only one row remains
 * its count must be even, so both ends are still distinct and free. */
static void deal(void)
{
    static Byte bag[PAIRS], active[ROWS], left[ROWS], right[ROWS];
    int i,j,r,z,n,k,a,b,p,q,base;
    for (i=0;i<PAIRS;++i) {
        j=rnd(i+1);
        bag[i]=bag[j];
        bag[j]=i>>1;
    }
    k=0;
    for (z=2;z>=0;--z) {
        n=0;
        for (r=0;r<ROWS;++r) {
            i=spans[z*ROWS+r];
            if (!i) continue;
            active[n++]=r;
            left[r]=r*COLS+(COLS-i)/2;
            right[r]=left[r]+i-1;
        }
        base=z*TIER;
        while (n) {
            i=rnd(n);
            a=active[i];
            if (n>1) {
                j=(i+1+rnd(n-1))%n;
                b=active[j];
                p=rnd(2) ? left[a]++ : right[a]--;
                q=rnd(2) ? left[b]++ : right[b]--;
                /* Remove the higher index first so a swap cannot
                 * displace the other active row. */
                if (i<j) { r=i; i=j; j=r; }
                r=active[i];
                if (left[r]>right[r]) active[i]=active[--n];
                r=active[j];
                if (left[r]>right[r]) active[j]=active[--n];
            } else {
                p=left[a]++;
                q=right[a]--;
                if (left[a]>right[a]) n=0;
            }
            path[k*2]=p;
            path[k*2+1]=q;
            tiles[base+p]=tiles[base+q]=bag[k++];
        }
    }
}

static void dirty(int p)
{
    if (p!=NONE && !pending[p]) {
        pending[p]=1;
        damage[count++]=p;
    }
}

static void forget(void)
{
    dirty(selected);
    dirty(hint1);
    dirty(hint2);
    dirty(cursor);
    selected=hint1=hint2=cursor=NONE;
}

/* Prefer the guaranteed continuation. A player can depart from the deal
 * by matching two of the four identical faces from different pairs. */
static void find_pair(void)
{
    static Byte first[FACES];
    int p,q,z,i;
    best1=best2=NONE;
    if (taken==PAIRS) return;
    z=taken<8 ? 3 : (taken<30 ? 2 : 1);
    p=path[2*taken];
    q=path[2*taken+1];
    if (height[p]==z && height[q]==z && free_tile(p) && free_tile(q)) {
        best1=p;
        best2=q;
        return;
    }
    for (i=0;i<FACES;++i) first[i]=CELLS;
    for (p=0;p<CELLS;++p) {
        if (!free_tile(p)) continue;
        i=face(p);
        if (first[i]<CELLS) {
            best1=first[i];
            best2=p;
            return;
        }
        first[i]=p;
    }
}

/* A replay restores the original deal, including the order hints use. */
static void replay(void)
{
    int p,r,x,z;
    taken=count=0;
    selected=hint1=hint2=cursor=NONE;
    notice="Find matching tiles";
    p=0;
    for (r=0;r<ROWS;++r) {
        for (x=0;x<COLS;++x) {
            z=0;
            while (z<3 && x>=(COLS-spans[z*ROWS+r])/2 &&
                   x<(COLS+spans[z*ROWS+r])/2) ++z;
            height[p]=z;
            pending[p]=0;
            if (z) dirty(p);
            ++p;
        }
    }
    find_pair();
}

void game_new(void)
{
    deal();
    replay();
}

static void choose(int p)
{
    int a;
    a=selected;
    forget();
    if (p==NONE || p==a) {
        notice="Find matching tiles";
        return;
    }
    if (!free_tile(p)) {
        selected=a;
        notice="Both sides blocked";
        cue(160);
        return;
    }
    dirty(p);
    if (a==NONE || face(p)!=face(a)) {
        selected=p;
        notice=a==NONE ? "Pick its twin" : "New tile selected";
        cue(560);
        return;
    }
    history[taken*2]=a;
    history[taken*2+1]=p;
    ++taken;
    --height[a];
    --height[p];
    find_pair();
    notice="Pair cleared!";
    cue(taken==PAIRS ? 1320 : 880);
}

void game_click(int x,int y)
{
    int p;
    if (x>=8 && x<344 && y>=0 && y<256) {
        p=(y>>5)*COLS+(x-8)/24;
        if (height[p] && (y&31)>=6-2*height[p]) {
            choose(p);
            return;
        }
    }
    choose(NONE);
}

void game_button(int index)
{
    int a,b;
    forget();
    if (index==1) {
        hint1=best1;
        hint2=best2;
        dirty(hint1);
        dirty(hint2);
        notice="Try the marked pair";
    } else if (taken) {
        --taken;
        a=history[taken*2];
        b=history[taken*2+1];
        ++height[a];
        ++height[b];
        dirty(a);
        dirty(b);
        find_pair();
        notice="Pair restored";
        cue(420);
    } else notice="Nothing to undo";
}

/* Tab walks the free tiles only. Space or Enter plays the marked tile. */
void game_key(int ascii,int scan)
{
    int p,i;
    if (ascii=='H') game_button(1);
    else if (ascii=='U') game_button(2);
    else if (ascii=='R') replay();
    else if (ascii==27) choose(NONE);
    else if (ascii==9 || scan==75 || scan==77) {
        p=cursor;
        dirty(cursor);
        dirty(hint1);
        dirty(hint2);
        hint1=hint2=NONE;
        for (i=0;i<CELLS;++i) {
            if (scan==75) p=p<=0 ? CELLS-1 : p-1;
            else p=p==CELLS-1 ? 0 : p+1;
            if (free_tile(p)) {
                dirty(p);
                cursor=p;
                break;
            }
        }
    } else if (ascii==13 || ascii==' ') {
        if (cursor!=NONE) choose(cursor);
        else if (hint1!=NONE) {
            p=hint2;
            choose(hint1);
            choose(p);
        }
    }
}

void game_tick(void) {}

/* A face plus up to two exposed ledges fit one 24x32 damage rectangle.
 * Higher stacks sit two scanlines higher per tier (one on CGA). */
static void paint_tile(int p,int full)
{
    int x,y,z,gap;
    x=8+24*(p%COLS);
    y=(p/COLS)<<5;
    z=height[p];
    if (!z) {
        if (!full) box(x,y,24,32,ground);
        return;
    }
    gap=6-z*2;
    if (gap && !full) box(x,y,24,gap,ground);
    y+=gap;
    sprite(face(p),x,y);
    if (z>1) sprite(LEDGE+z-2,x,y+28);
    if (p==selected || p==hint1 || p==hint2 || p==cursor) {
        sprite(MARK+(p==cursor),x,y);
        sprite(MARK+(p==cursor),x,y+24);
    }
}

void game_draw(int full)
{
    int p,i;
    if (full) {
        for (p=0;p<CELLS;++p)
            if (height[p]) paint_tile(p,1);
    }
    for (i=0;i<count;++i) {
        p=damage[i];
        if (!full) paint_tile(p,0);
        pending[p]=0;
    }
    count=0;
    os88_utoa(PAIRS-taken,score+13);
    if (taken==PAIRS) {
        line(0,"All 144 cleared!");
        line(1,"F2 deals another game");
    } else {
        line(0,best1==NONE ? "No pairs left. Undo!" : notice);
        line(1,score);
    }
    line(2,"Free on left or right");
    line(3,"Tab + Space   H Hint");
    line(4,"U Undo    R Replay");
}
