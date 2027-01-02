/* Reef Line (§155.4). The guide stays in its hole until the disk lands.
 * Changes to the selection and changes to the field share one dirty list. */
#include "rffile.h"
static int help_open;
static char *notice;
static char *seating[]={"vs CPU","2 players"};
#define RAIL_MODE local
#include "rail.h"

static void rf_hole(int p,int guide)
{
    int i,k;
    i=p-TOP;
    k=p==falling ? who : (p==guide ? 5 : sea[p]);
    sprite(k,16+56*(i%STRIDE),40+38*(i/STRIDE));
}

static void rf_board(int full)
{
    static int previous,shown,landing;
    int c,y,p,x,guide,token;
    guide=floor_at[column];
    /* A direct drop in another column needs no second preview.
     * A disk already on course covers its guide on arrival. */
    if (result || guide<TOP || (falling && guide!=landing)) guide=0;
    if (full) {
        box(0,0,424,40,0);
        box(0,40,8,228,0);
        box(416,40,8,228,0);
        box(0,268,424,20,0);
        rail_frame(0,0,424,288);
        for (y=40;y<268;y+=38) {
            p=y==40 ? 35 : (y==230 ? 36 : 34);
            sprite(p,8,y);
            sprite(p,408,y);
        }
        for (c=0;c<COLS;++c) {
            if (c!=column) sprite(6+c,24+56*c,4);
            sprite(37,16+56*c,268);
            for (p=TOP+c;p<=FLOOR+c;p+=STRIDE) rf_hole(p,guide);
        }
    } else if (landing!=guide) {
        if (landing) change(landing);
        if (guide) change(guide);
    }
    landing=guide;
    while (nspots) {
        p=pending[--nspots];
        dirty_cell[p]=0;
        if (!full) rf_hole(p,guide);
    }
    token=6+who*7+column;
    if (full || shown!=token) {
        if (!full && previous!=column) {
            x=24+56*previous;
            sprite(6+previous,x,4);
        }
        x=24+56*column;
        sprite(token,x,4);
        if (full || previous!=column) sprite(38,x+8,32);
        shown=token;
        previous=column;
    }
}

static void rf_score(int full)
{
    static char digit[]="0";
    static char col[]="Col 0";
    static int tally[3],turn,owner[3],last[3];
    int i,j,k,y;
    if (full) {
        box(424,0,176,288,0);
        rail_frame(424,0,176,288);
        rail_text(476,4,"BEST OF 5",14,0);
        box(432,12,36,2,14);
        box(556,12,36,2,14);
        box(428,20,168,2,14);
        box(432,46,160,2,14);
        box(428,72,168,2,14);
        rail_text(472,74,"LAST MOVES",14,0);
        box(432,82,32,2,14);
        box(560,82,32,2,14);
        box(428,150,168,2,14);
        rail_frame(430,156,164,60);
        sprite(32,448,182);
        sprite(33,552,182);
    }
    for (k=1;k<=2;++k) {
        y=k==1 ? 22 : 48;
        if (full) {
            sprite(k==1 ? 27 : 28+local,440,y);
            rail_text(480,y+4,k==1 ? "George" : (local ? "P2" : "CPU"),15,0);
            sprite(29+k,544,y+4);
        }
        if (full || tally[k]!=wins[k]) {
            tally[k]=wins[k];
            digit[0]='0'+wins[k];
            rail_text(576,y+4,digit,15,0);
        }
        if (full || turn!=who) rail_text(430,y+4,who==k ? ">" : " ",14,0);
    }
    turn=who;
    for (i=0;i<3;++i) {
        j=moves-i;
        y=92+i*20;
        if (j<=0) {
            if (owner[i]) box(432,y,160,16,0);
            owner[i]=0;
            continue;
        }
        k=(j&1) ? 1 : 2;
        if (full || owner[i]!=k) {
            sprite(29+k,440,y);
            rail_text(472,y,k==1 ? "George" : (local ? "P2    " : "CPU   "),15,0);
        }
        if (full || !owner[i] || last[i]!=history[j-1]) {
            last[i]=history[j-1];
            col[4]='1'+last[i];
            rail_text(544,y,col,15,0);
        }
        owner[i]=k;
    }
}

static int rf_preview(int full)
{
    static char *old;
    static int shown;
    int token,match;
    char *s;
    match=wins[who]==3;
    if (notice) s=notice;
    else if (result==DRAW) s="ROUND DRAWN";
    else if (match) s=who==1 ? "RED WINS MATCH" : "GOLD WINS MATCH";
    else if (result) s=who==1 ? "RED WINS ROUND" : "GOLD WINS ROUND";
    else if (full_column) s="COLUMN FULL";
    else if (local) s=who==1 ? "RED TURN" : "GOLD TURN";
    else s=who==1 ? "YOUR TURN" : "CPU TURN";
    if (full || s!=old) {
        if (!full) box(434,160,156,16,0);
        rail_text(512-os88_strlen(s)*4,160,s,14,0);
        old=s;
    }
    token=6+who*7+column;
    if (full || (shown!=token && falling!=TOP+column)) {
        sprite(token,496,180);
        shown=token;
    }
    return match ? 2 : (result ? 1 : 0);
}

static void rf_help(void)
{
    static char *lines[]={
        "REEF LINE            Four in a row",
        "Line up four disks across, down or diagonally.",
        "Red starts. Win three rounds to take the match.",
        "A draw replays the round without scoring.",
        "Left / Right   Choose a column",
        "Enter / Space  Drop or continue after a round",
        "1 to 7         Drop directly, or click a column",
        "H   Suggest a column      U   Undo a turn",
        "Undo takes back the computer reply too.",
        "M   Switch between solo and two local players",
        "F2  Start a new match in this mode",
        "F3  Save after landing    F4  Resume a match",
        "F1 or click to return"
    };
    int i;
    box(0,0,424,288,0);
    rail_frame(0,0,424,288);
    for (i=0;i<13;++i)
        rail_text(20,14+20*i,lines[i],i==0 || i==12 ? 14 : 15,0);
}

void game_draw(int full)
{
    static int oldmode;
    if (oldmode!=local) full=1;
    oldmode=local;
    if (help_open) {
        if (full) rf_help();
    } else rf_board(full);
    rf_score(full);
    rail_controls(full,rf_preview(full));
}

static void board_key(int ascii,int scan)
{
    notice=0;
    if (scan==59 || ascii=='?' || help_open) {
        help_open=!help_open;
        board_redraw=1;
    } else if (scan==60) game_new();
    else if (scan==61 || scan==62) notice=rf_file(scan==61);
    else game_key(ascii,scan);
}

static void board_click(int x,int y)
{
    int id;
    static int chars[]={0,13,'U','H',0,0,0,0,'M'};
    id=board_hit(x,y);
    if (id || help_open) board_key(chars[id],id>=4 && id<=7 ? 55+id : 0);
    else if (x<424) {
        notice=0;
        game_click(x,y);
    } else if (y>=178 && y<212 && x>=436 && x<588) {
        if (x<480) board_key(0,75);
        else if (x>=544) board_key(0,77);
        else board_key(13,0);
    }
}

static void board_tick(void)
{
    notice=0;
    game_tick();
}
