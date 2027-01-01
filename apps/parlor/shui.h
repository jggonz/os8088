/* Star Hop (§154.3). The reference uses three separate surfaces: felt,
 * the roster and the control rail. Only a new layout redraws the roster. */
#include "shboard.h"
#include "shfile.h"

extern int sh_buttons;
static int help_open;
static char *notice;
static char *teams[7]={"","Red","Blue","Gold","Violet","Green","Aqua"};
static char *seating[6]={"vs CPU","2 players","3 players","4 players",
                         "6 players","vs 5 CPUs"};

static void sh_text(int x,int y,char *s,int fg,int bg)
{
    label(x,y+(shift || y>=288 ? 0 : 4),s,fg,bg);
}

static void sh_frame(int x,int y,int w,int h)
{
    box(x+2,y,w-4,2,14);
    box(x,y+2,2,h-4,14);
    box(x+w-2,y+2,2,h-4,14);
    box(x+2,y+h-2,w-4,2,mono ? 15 : 6);
}

static void sh_cells(int full)
{
    static unsigned char last[BOARD];
    int i,q,k;
    if (full) {
        sh_star();
        ndirty=NHOLES;
        for (i=0;i<NHOLES;++i) dirty[i]=hole[i];
    }
    while (ndirty) {
        q=dirty[--ndirty];
        queued[q]=0;
        k=board[q];
        if (k) {
            if (q==selected || q==focus) k+=7;
        } else if (q==focus) k=14;
        else if (legal[q]) k=7;
        if (full || last[q]!=k) {
            last[q]=k;
            sh_cell(q,k);
        }
    }
}

static int sh_y(int n)
{
    return n ? 22+22*n : 4;
}

static void sh_roster(int full)
{
    static char *cpu[6]={"You","CPU 1","CPU 2","CPU 3","CPU 4","CPU 5"};
    static char *go[7]={"","North","South","Lower right","Upper left",
                       "Lower left","Upper right"};
    static int oldturn;
    int i,y,k,ai;
    if (full) {
        box(416,0,184,288,0);
        sh_frame(420,0,180,288);
        box(424,24,172,2,14);
        sh_text(472,26,"OPPONENTS",14,0);
        box(428,34,36,2,14);
        box(552,34,40,2,14);
        for (i=0;seats[mode][i];++i) {
            y=sh_y(i);
            k=seats[mode][i];
            ai=mode==0 || mode==5;
            sprite(ai && i ? k : 0,440,y);
            sh_text(480,y+2,ai ? cpu[i] : teams[k],15,0);
            sprite(6+k,560,y);
        }
        if (i<6) {
            if (i<4) {
                sh_text(432,88,"Race to the far",14,0);
                sh_text(432,104,"point of the star",14,0);
            }
            if (i==2) {
                sh_text(432,68,"FIRST TO TEN",15,0);
                sh_text(432,122,"H  Suggest a move",15,0);
            }
        }
        sh_frame(426,156,168,60);
    }
    if (full || oldturn!=turn) {
        if (!full) box(424,sh_y(oldturn)+2,12,16,0);
        y=sh_y(turn);
        sh_text(428,y+2,">",14,0);
        if (mode==2 || mode==3) {
            box(432,120,152,16,0);
            sh_text(432,120,"Goal",15,0);
            sh_text(480,120,go[player],14,0);
        }
        if (mode<4) {
            static char tally[]="Home  0/10";
            i=home_count();
            tally[5]=i==10 ? '1' : ' ';
            tally[6]='0'+i%10;
            sh_text(480,138,tally,15,0);
        }
        oldturn=turn;
    }
}

/* Translate the live keyboard destination into exactly the same preview
 * as a mouse selection. No search or mutation occurs in the painter. */
static int sh_preview(int full)
{
    static char *turns[7]={"","RED TURN","BLUE TURN","GOLD TURN",
                           "VIOLET TURN","GREEN TURN","AQUA TURN"};
    static char *victory[7]={"","RED WINS","BLUE WINS","GOLD WINS",
                             "VIOLET WINS","GREEN WINS","AQUA WINS"};
    static char *previous;
    static int shown,over;
    char *s;
    int dest,mid,kind,action;
    dest=focus;
    if (selected && !dest && !hops) dest=suggested();
    kind=dest ? legal[dest] : 0;
    action=2;
    mid=0;
    if (winner) { action=6; s=victory[winner]; }
    else if (waiting) { action=5; s=turns[player]; }
    else {
        s=(mode==5 || mode==0) ? "YOUR TURN" : turns[player];
        if (selected) {
            if (kind==2) {
                action=0;
                mid=board[(selected+dest)>>1];
            } else if (kind==1) action=1;
            else if (hops) { action=3; s="HOP OR FINISH"; }
            else { action=4; s="NO MOVE HERE"; }
        }
    }
    if (notice) s=notice;
    if (full || s!=previous) {
        box(432,160,156,16,0);
        sh_text(510-os88_strlen(s)*4,160,s,14,0);
        previous=s;
    }
    if (full || shown!=player) {
        sprite(6+player,448,190);
        shown=player;
    }
    if (full) {
        sprite(14,464,176);
        sprite(13,552,190);
    }
    if (full || mid!=over) {
        if (mid) sprite(6+mid,496,190);
        else box(496,190,24,20,0);
        over=mid;
    }
    return action;
}

static void sh_button(int id,int action)
{
    int x,w,y,bg,down;
    static char *key[]={"F1","F2","F3","F4"," M"};
    static char *name[]={"Help","New","Save","Load","Mode"};
    down=pressed==id;
    if (id>=4) {
        x=((id-4)<<6)+((id-4)<<5);
        box(x,288,id==8 ? 216 : 96,16,0);
        sh_text(x+8,288,key[id-4],down ? 15 : 0,down ? 0 : 14);
        sh_text(x+32,288,name[id-4],15,0);
        if (id==8) sh_text(x+80,288,seating[mode],14,0);
        return;
    }
    x=id==3 ? 520 : 432;
    w=id==1 ? 160 : 72;
    y=id==1 ? 220 : 254;
    bg=id==1 ? 14 : (down ? 0 : 3);
    box(x+2,y,w-4,2,down ? 8 : 15);
    box(x,y+2,w,24,down ? 8 : (id==1 ? 14 : 11));
    box(x+2,y+26,w-4,2,down ? 15 : (mono ? 15 : 6));
    box(x+2,y+2,w-4,24,bg);
    if (id==1) {
        sprite(sh_buttons+action,440,y+6);
        sh_text(536,y+6,"Enter",0,bg);
    } else sh_text(x+20,y+6,id==2 ? "Undo" : "Hint",15,bg);
}

static void sh_controls(int full,int action)
{
    static int lastkey,lastaction;
    int i;
    if (full) {
        for (i=1;i<=8;++i) sh_button(i,action);
    } else {
        if (lastkey!=pressed) {
            if (lastkey) sh_button(lastkey,action);
            if (pressed) sh_button(pressed,action);
        }
        if (lastaction!=action && lastkey!=1 && pressed!=1)
            sprite(sh_buttons+action,440,226);
    }
    lastkey=pressed;
    lastaction=action;
}

static void sh_help(void)
{
    static char *lines[]={
        "STAR HOP           Chinese checkers",
        "Take all ten marbles to the opposite tip.",
        "Click a marble, then a marked hole.",
        "Step one hole or hop across any marble.",
        "Keep hopping or click your marble to stop.",
        "A hop leaves the other marble in play.",
        "Tab or arrows   Browse marbles or holes",
        "Enter / Space   Pick, move or end a chain",
        "H   Suggest a move    Esc   Cancel a pick",
        "U   Undo a turn, including CPU replies",
        "M   New game with the next seating",
        "F3  Save on this disk     F4  Load",
        "Finish a jump chain before saving.",
        "F1 or click to return"
    };
    int i;
    box(0,0,416,288,0);
    sh_frame(0,0,416,288);
    for (i=0;i<14;++i)
        sh_text(24,12+18*i,lines[i],i==0 || i==13 ? 14 : 15,0);
}

void game_draw(int full)
{
    if (help_open) {
        if (full) sh_help();
    } else sh_cells(full);
    sh_roster(full);
    sh_controls(full,sh_preview(full));
}

int board_hit(int x,int y)
{
    if (y>=288) return x>=384 ? 8 : 4+x/96;
    if (x<432 || x>=592) return 0;
    if (y>=220 && y<248) return 1;
    if (y>=254 && y<282) return x<504 ? 2 : (x>=520 ? 3 : 0);
    return 0;
}

static void board_key(int ascii,int scan)
{
    notice=0;
    if (scan==59 || ascii=='?' || help_open) {
        help_open=!help_open;
        board_redraw=1;
    } else if (scan==60 || (winner && ascii==13)) {
        later(0);
        game_new();
    } else if (scan==61 || scan==62) {
        notice=sh_file(scan==61);
        if (scan==62) board_redraw=1;
    } else {
        if (ascii=='M') {
            later(0);
            board_redraw=1;
        }
        game_key(ascii,scan);
    }
}

static void board_click(int x,int y)
{
    int id;
    static int chars[]={0,13,'U','H',0,0,0,0,'M'};
    id=board_hit(x,y);
    if (id || help_open) board_key(chars[id],id>=4 && id<=7 ? 55+id : 0);
    else if (x<416) {
        notice=0;
        game_click(x,y);
    }
}

static void board_tick(void)
{
    notice=0;
    game_tick();
}
