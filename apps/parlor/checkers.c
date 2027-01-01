#define CHECKERS
#include "parlor.h"

void ck_file(int save);
int board_hit(int x,int y);
#ifdef PARLOR_HOST
static int shift, mono, pressed, redraw, board_redraw;
static char span[23];
int parlor_diff(char *old,char *s);
#endif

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
static int men[3],help_open;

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
    men[RED]=a;
    men[IVORY]=b;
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
    help_open=0;
    for (i=0;i<KEEP;++i) start[i]=endpos[i]=0;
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
        note="No history";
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
    start[head]=endpos[head]=0;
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

/* Black examines all legal moves, with four diagonal probes per move.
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
    note=jumps ? "Jump required" : "Try a free man";
}

/* Prefer the focused landing, then the move gaining the most on this
 * turn. A selected source narrows the choices, including forced chains. */
static int proposal(void)
{
    int i,n,v,b,q;
    b=-1;
    n=-1;
    for (i=0;i<nmoves;++i) {
        if (picked && picked!=src[i]) continue;
        q=dst[i];
        if (picked && focus==q) return i;
        v=q%10>=3 && q%10<=6;
        if (!picked && focus==src[i]) v+=16;
        if (over[i] && board[over[i]]>2) v+=4;
        if ((turn==RED && q<20) || (turn==IVORY && q>80)) v+=8;
        if (v>b) { b=v; n=i; }
    }
    return n;
}

int board_hit(int x,int y)
{
    if (help_open) return 9;
    if (y>=288) {
        if (x<384) return 4+x/96;
        return 8;
    }
    if (x<424 || x>=592) return 0;
    if (y>=222 && y<250) return 1;
    if (y>=254 && y<282) return x<504 ? 2 : (x>=512 ? 3 : 0);
    return 0;
}

void game_click(int x,int y)
{
    int b;
    b=board_hit(x,y);
    if (b==1) game_key(13,0);
    else if (b==2) game_key('U',0);
    else if (b==3) game_key('H',0);
    else if (b==8) game_key('M',0);
    else if (b==9) game_key(27,0);
    else if (b) game_key(0,55+b);
    else if (x>=24 && x<408 && y>=16 && y<288) {
        focus=0;
        choose(11+((y-16)/34)*10+(x-24)/48);
    }
}

void game_key(int ascii,int scan)
{
    int d,i,p;
    if (scan==59 || ascii=='?' || help_open) {
        help_open=!help_open;
        board_redraw=1;
        return;
    }
    if (scan==60) {
        game_new();
        board_redraw=1;
    } else if (scan==61 || scan==62) ck_file(scan==61);
    else if (ascii=='U') game_button(1);
    else if (ascii=='M') game_button(2);
    else if (!waiting && !won) {
        if (ascii=='H' || ascii==13) {
            i=proposal();
            if (i>=0) {
                picked=src[i];
                focus=dst[i];
                note=0;
                if (ascii==13) {
                    focus=0;
                    choose(dst[i]);
                }
            }
        } else if (ascii==27) {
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
        } else if (ascii==' ') {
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
    x=24+(p%10-1)*48;
    y=16+(p/10-1)*34;
    sprite(tile&31,x,y);
    if (tile>=32) {
        sprite(18,x,y);
        sprite(18,x,y+30);
    }
}

static void paint_board(int full)
{
    static Byte target[100];
    int p,i,t;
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
}

/* The board and panel share an even logical y grid. Each label owns
 * sixteen rows on the short desktop, eight within that band elsewhere. */
static void text_at(int x,int y,char *s,int fg,int bg)
{
    label(x,y+(shift || y>=288 ? 0 : 4),s,fg,bg);
}

static void update(int id,int x,int y,char *s,int fg)
{
    static char old[14][23];
    int a;
    a=parlor_diff(old[id],s);
    if (a>=0 && span[0]) text_at(x+a*8,y,span,fg,0);
}

static void trim(int x,int y,int w,int h)
{
    box(x,y,w,2,14);
    box(x,y+h-2,w,2,6);
    box(x,y+2,2,h-4,14);
    box(x+w-2,y+2,2,h-4,14);
}

static void backdrop(void)
{
    int i;
    static char single[2];
    /* The sixty-four tiles fill the rectangular hole between the rails. */
    box(0,0,416,16,0);
    box(0,16,24,272,0);
    box(408,16,8,272,0);
    box(22,16,2,272,14);
    box(408,16,2,272,14);
    for (i=0;i<8;++i) {
        single[0]='A'+i;
        text_at(44+48*i,0,single,15,0);
        single[0]='8'-i;
        text_at(8,24+34*i,single,15,0);
    }
    box(416,0,184,288,0);
    trim(416,0,184,288);
    box(428,22,160,2,6);
    box(420,46,176,2,14);
    text_at(480,48,"CAPTURED",14,0);
    box(424,54,48,2,14);
    box(552,54,40,2,14);
    box(424,94,168,2,6);
    text_at(464,96,"RECENT MOVES",14,0);
    box(424,102,32,2,14);
    box(568,102,24,2,14);
    box(424,160,168,2,6);
    trim(422,164,172,54);
    box(470,168,2,46,14);
    sprite(16,432,2);
    sprite(19,544,4);
    sprite(20,544,26);
    text_at(472,4,"Red",15,0);
}

static void captured(int side_id,int y,int full)
{
    static int before[3];
    int n,i,dx,x;
    n=12-men[side_id];
    if (!full && n==before[side_id]) return;
    before[side_id]=n;
    if (!full) box(424,y,168,14,0);
    dx=n>10 ? 8 : 16;
    x=504-(n/2)*dx;
    for (i=0;i<n;++i) sprite(18+side_id,x+dx*i,y);
}

static void notation(char *s,int a,int b)
{
    int d;
    d=b-a;
    s[0]='A'+a%10-1;
    s[1]='9'-a/10;
    s[2]=(d==9 || d==-9 || d==11 || d==-11) ? '-' : 'x';
    s[3]='A'+b%10-1;
    s[4]='9'-b/10;
    s[5]=0;
}

/* Each history slot holds the previous turn's endpoints. This also
 * restores the right three records after undoing a series of captures. */
static void moves_list(void)
{
    int i,j,a,b,player;
    static char move[6];
    a=prev;
    b=dest;
    player=chain ? turn : 3-turn;
    for (i=0;i<3;++i) {
        if (a) notation(move,a,b);
        else move[0]=0;
        update(5+i,432,112+i*16,a ? (player==RED ? "Red" :
               (solo ? "CPU" : "Black")) : "",15);
        update(8+i,536,112+i*16,move,15);
        player=3-player;
        j=(head+KEEP-1-i)&(KEEP-1);
        a=start[j];
        b=endpos[j];
    }
}

static void info(int full)
{
    static char digits[6],move[6];
    static int oldmode,oldman;
    int i,player;
    if (full || solo!=oldmode) {
        sprite(solo ? 17 : 25,432,24);
        oldmode=solo;
    }
    update(0,472,26,solo ? "CPU" : "Black",15);
    update(1,424,4,turn==RED ? ">" : "",14);
    update(2,424,26,turn==IVORY ? ">" : "",14);
    update(3,568,4,os88_utoa(men[RED],digits),15);
    update(4,568,26,os88_utoa(men[IVORY],digits),15);
    captured(IVORY,64,full);
    captured(RED,80,full);
    moves_list();
    player=(won==RED || won==IVORY) ? won : turn;
    if (full || player!=oldman) {
        sprite(20+player,424,174);
        oldman=player;
    }
    update(11,480,166,won ? (won==DRAW ? "DRAW" :
        (won==RED ? "RED WINS!" : "BLACK WINS!")) :
        (waiting ? "CPU TURN" : (turn==RED ? (solo ? "YOUR TURN" : "RED TURN") :
        "BLACK TURN")),14);
    update(12,480,182,note ? note : (won ? "F2 new game" : (chain ?
        "Jump again" : (jumps ? "Jump required" : "Choose a move"))),15);
    i=proposal();
    if (i>=0 && !won && !waiting) notation(move,src[i],dst[i]);
    else move[0]=0;
    update(13,512,198,move,14);
}

static void action(int id)
{
    int x,bg,down;
    down=pressed==id;
    if (id==1) {
        box(424,222,168,28,down ? 6 : 15);
        box(426,224,164,24,14);
        box(426,248,164,2,down ? 15 : 6);
        sprite(jumps ? 23 : 24,432,226);
        text_at(536,228,"Enter",0,14);
    } else {
        bg=down ? 0 : 3;
        x=id==2 ? 424 : 512;
        box(x,254,80,28,down ? 8 : 11);
        box(x+2,256,76,24,bg);
        text_at(x+24,260,id==2 ? "Undo" : "Hint",15,bg);
    }
}

static void footer(int id)
{
    static char *names[]={"Help","New","Save","Load"};
    static char *shortcuts[]={"F1","F2","F3","F4"};
    int x,down;
    x=((id-4)<<6)+((id-4)<<5);
    down=pressed==id;
    box(x,288,id==8 ? 216 : 96,16,0);
    text_at(x+8,288,id==8 ? " M" : shortcuts[id-4],down ? 15 : 0,down ? 0 : 14);
    text_at(x+32,288,id==8 ? (solo ? "Mode   vs CPU" : "Mode   two players") :
            names[id-4],15,0);
}

static void controls(int full)
{
    static int last,wasjump,wassolo;
    int i;
    for (i=1;i<=8;++i) {
        if (!full && i!=last && i!=pressed && !(i==1 && wasjump!=jumps) &&
            !(i==8 && wassolo!=solo)) continue;
        if (i<=3) action(i);
        else footer(i);
    }
    last=pressed;
    wasjump=jumps;
    wassolo=solo;
}

static void rules(void)
{
    static char *rows[]={
        "CHECKERS     /     Red opens",
        "Take all opposing pieces or leave no legal move.",
        "Men step diagonally forward. Kings go both ways.",
        "A jump is mandatory. Continue with the same piece.",
        "Reach the far edge to crown and finish your turn.",
        "Click a man and a marked square, or use Tab and Space.",
        "H suggests a move. Enter plays the displayed move.",
        "U undoes a turn. M toggles CPU and two-player mode.",
        "F2 starts over. F3 saves. F4 restores.",
        "Click or press a key to return."
    };
    int i;
    box(0,0,600,304,0);
    trim(24,18,552,268);
    for (i=0;i<10;++i) text_at(64,34+i*24,rows[i],i && i!=9 ? 15 : 14,0);
}

void game_draw(int full)
{
    if (help_open) {
        if (full) rules();
        return;
    }
    if (full) backdrop();
    paint_board(full);
    info(full);
    controls(full);
}

#ifndef PARLOR_HOST
#include "ckfile.h"
#endif
