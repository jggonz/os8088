#include "parlor.h"

/* English draughts. The ten-square stride puts an impassable rim around
 * the playing area. A jump tests its neighbour before its landing. */
int ground=6;
char *button1="Undo";
char *button2="Mode";

#define RED 1
#define IVORY 2
#define WALL 7
#define DRAW 3
#define KEEP 32
typedef unsigned char Byte;
static Byte board[100], dark[32], shown[100];
static int delta[]={-11,-9,9,11};
static int turn, chain, jumps, picked, focus, won, quiet, waiting;
static int solo=1;
static int prev, dest, nmoves;
static char *note;
static char totals[]="Red 12      Ivory 12";

/* A man has two exits, a king four. Twelve kings bound the list. */
static Byte src[48], dst[48], over[48];
static Byte past[KEEP*32], side[KEEP], start[KEEP], endpos[KEEP], age[KEEP];
static int head, saved;

static int owner(int v)
{
    if (!v || v==WALL) return 0;
    return (v&1) ? RED : IVORY;
}

static void generate(void)
{
    int i,j,p,v,q,r,m;
    nmoves=0;
    jumps=chain!=0;
    for (i=0;i<32;++i) {
        p=dark[i];
        if (chain && p!=chain) continue;
        v=board[p];
        if (owner(v)!=turn) continue;
        for (j=(v==IVORY ? 2 : 0); j<(v==RED ? 2 : 4); ++j) {
            q=p+delta[j];
            m=0;
            if (board[q]) {
                if (owner(board[q])!=3-turn) continue;
                r=q+delta[j];
                if (board[r]) continue;
                if (!jumps) {
                    nmoves=0;
                    jumps=1;
                }
                m=q;
                q=r;
            } else if (jumps) continue;
            src[nmoves]=p;
            dst[nmoves]=q;
            over[nmoves++]=m;
        }
    }
}

static void tally(void)
{
    int i,a,b,s;
    a=b=0;
    for (i=0;i<32;++i) {
        s=owner(board[dark[i]]);
        if (s==RED) ++a;
        if (s==IVORY) ++b;
    }
    totals[4]=a>=10 ? '1' : ' ';
    totals[5]='0'+a%10;
    totals[18]=b>=10 ? '1' : ' ';
    totals[19]='0'+b%10;
}

void game_new(void)
{
    int p,x,y,i;
    for (p=0;p<100;++p) board[p]=WALL;
    i=0;
    for (y=1;y<=8;++y)
        for (x=1;x<=8;++x) {
            p=y*10+x;
            board[p]=0;
            if ((x+y)&1) {
                dark[i++]=p;
                board[p]=y<4 ? IVORY : (y>5 ? RED : 0);
            }
        }
    turn=RED;
    prev=dest=head=saved=won=chain=quiet=waiting=picked=focus=0;
    note=0;
    tally();
    generate();
}

/* One history entry for the entire turn, including every forced jump. */
static void remember(void)
{
    int i;
    for (i=0;i<32;++i) past[(head<<5)+i]=board[dark[i]];
    side[head]=turn;
    start[head]=prev;
    endpos[head]=dest;
    age[head]=quiet;
    head=(head+1)&(KEEP-1);
    if (saved<KEEP) ++saved;
}

static void undo(void)
{
    int i;
    if (!saved) {
        note="No earlier turns";
        return;
    }
    /* Return control to the human, even mid-combination or after a win. */
    do {
        head=(head+KEEP-1)&(KEEP-1);
        --saved;
        turn=side[head];
    } while (solo && turn==IVORY && saved);
    for (i=0;i<32;++i) board[dark[i]]=past[(head<<5)+i];
    prev=start[head];
    dest=endpos[head];
    quiet=age[head];
    won=waiting=chain=picked=focus=0;
    note="Turn undone";
    tally();
    generate();
}

static void play(int n)
{
    int p,q,v,m,crown;
    p=src[n];
    q=dst[n];
    v=board[p];
    m=over[n];
    if (!chain) {
        remember();
        prev=p;
    }
    dest=q;
    board[p]=0;
    if (m) board[m]=0;
    crown=(v==RED && q<20) || (v==IVORY && q>80);
    board[q]=v+(crown ? 2 : 0);
    picked=focus=0;
    note=0;
    quiet=(m || v<=IVORY) ? 0 : quiet+1;
    if (m) tally();
    if (m && !crown) {
        chain=q;
        generate();
        if (nmoves) {
            picked=q;
            cue(660);
            return;
        }
    }
    /* A man stops on his king row even if the new king could jump. */
    chain=0;
    turn=3-turn;
    generate();
    if (!nmoves) won=3-turn;
    else if (quiet>=80) won=DRAW;
    cue(won ? 1040 : (crown ? 920 : (m ? 740 : 380)));
}

/* Ivory examines all legal moves, with four diagonal probes per move.
 * Prefer another jump, then a crown. Price immediate loss of this piece
 * and value captured kings more highly. No recursive search on the XT. */
static int computer(void)
{
    int i,j,p,q,m,v,t,d,s,score,best,choice,extra,danger;
    best=-1000;
    choice=0;
    for (i=0;i<nmoves;++i) {
        p=src[i];
        q=dst[i];
        m=over[i];
        v=board[p];
        t=board[m];
        board[p]=0;
        if (m) board[m]=0;
        score=m && t>2 ? 36 : 0;
        if (v==IVORY) {
            if (q>80) score+=48;
            else score+=q/10;
            if (p<20) score-=5;
        }
        if (q%10>=3 && q%10<=6) score+=5;
        extra=danger=0;
        for (j=0;j<4;++j) {
            d=delta[j];
            s=board[q+d];
            if (s!=RED && s!=RED+2) continue;
            if (m && (v>2 || j>=2) && !board[q+d+d]) extra=1;
            if ((s>2 || j>=2) && !board[q-d]) danger=1;
        }
        if (extra) score+=90;
        else if (danger) score-=v>2 ? 80 : 50;
        if (m) board[m]=t;
        board[p]=v;
        if (score>best || (score==best && rnd(2))) {
            best=score;
            choice=i;
        }
    }
    return choice;
}

static void reply(void)
{
    while (solo && turn==IVORY && !won) {
        if (later(4)) {
            waiting=1;
            return;
        }
        play(computer());  /* kern_small has no timer */
    }
}

void game_tick(void)
{
    if (!waiting) return;
    waiting=0;
    play(computer());
    reply();
}

void game_button(int index)
{
    if (index==1) {
        undo();
        return;
    }
    solo=!solo;
    waiting=focus=0;
    picked=chain;
    note=0;
    reply();
}

static int legal(int p)
{
    int i;
    for (i=0;i<nmoves;++i)
        if (src[i]==picked && dst[i]==p) return i;
    return -1;
}

static void choose(int p)
{
    int n,i;
    if (won || waiting) return;
    note=0;
    n=legal(p);
    if (n>=0) {
        play(n);
        reply();
        return;
    }
    if (chain) return;
    if (!p || p==picked) {
        picked=0;
        return;
    }
    for (i=0;i<nmoves;++i) {
        if (src[i]==p) {
            picked=p;
            return;
        }
    }
    note=jumps ? "A jump is required" : "Choose a free piece";
}

void game_click(int x,int y)
{
    focus=0;
    if (x>=16 && x<336 && y>=0 && y<256)
        choose(11+(y>>5)*10+(x-16)/40);
}

void game_key(int ascii,int scan)
{
    int d,i,p;
    if (ascii=='U') game_button(1);
    else if (ascii=='M') game_button(2);
    else if (!waiting && !won) {
        if (ascii==27) {
            focus=0;
            choose(0);
        } else if (ascii==9) {
            /* Walk legal sources or destinations only. */
            p=0;
            for (i=0;i<nmoves;++i) {
                if (picked && src[i]!=picked) continue;
                d=picked ? dst[i] : src[i];
                if (d>focus && (!p || d<p)) p=d;
            }
            if (!p) {
                for (i=0;i<nmoves;++i) {
                    if (picked && src[i]!=picked) continue;
                    d=picked ? dst[i] : src[i];
                    if (!p || d<p) p=d;
                }
            }
            focus=p;
        } else if (ascii==13 || ascii==' ') {
            if (focus) {
                p=focus;
                focus=0;
                choose(p);
            }
        } else {
            d=scan==72 ? -10 : (scan==80 ? 10 : (scan==75 ? -1 : (scan==77 ? 1 : 0)));
            if (!d) return;
            if (!focus) focus=picked ? picked : src[0];
            else if (board[focus+d]!=WALL) focus+=d;
        }
    }
}

static void square(int p,int tile)
{
    int x,y;
    shown[p]=tile;
    x=16+(p%10-1)*40;
    y=(p/10-1)<<5;
    sprite(tile&31,x,y);
    if (tile>=32) {
        sprite(18,x,y);
        sprite(18,x,y+28);
    }
}

void game_draw(int full)
{
    static Byte target[100];
    int p,i,t;
    if (full) {
        for (i=0;i<8;++i) {
            sprite(16,0,i<<5);
            sprite(17,336,i<<5);
        }
    }
    /* Mark landings once instead of searching the move list in every
     * empty square. Compare before calling the painter on the XT. */
    if (picked)
        for (i=0;i<nmoves;++i)
            if (src[i]==picked) target[dst[i]]=1;
    for (i=0;i<32;++i) {
        p=dark[i];
        t=board[p];
        if (p==picked) t+=6;
        else if (target[p]) {
            target[p]=0;
            t=6;
        }
        else if (p==dest || p==prev) t+=11;
        if (p==focus) t+=32;
        if (full || shown[p]!=t) square(p,t);
        /* The light squares change only under the keyboard cursor. */
        p+=(p&1) ? 1 : -1;
        t=p==focus ? 37 : 5;
        if (full || shown[p]!=t) square(p,t);
    }
    if (won) line(0,won==DRAW ? "Draw by 40 moves" :
                   (won==RED ? "Red wins!" : "Ivory wins!"));
    else line(0,waiting ? "Ivory is thinking" :
              (turn==RED ? "Red to move" : "Ivory to move"));
    line(1,totals);
    line(2,won ? "F2 for another game" : (chain ? "Jump again" :
           (note ? note : (picked ? "Move to a diamond" :
           (jumps ? "Jump required" : "Select a piece")))));
    line(3,solo ? "Red (dark) vs computer" : "Two players - Red dark");
    line(4,"Tab + Space   U Undo");
}
