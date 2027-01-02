/* REEFLINE.SAV (§155.4). The columns are the entire position. Replay
 * silently on a scratch board and never apply a drop to the live game. */
#ifdef PARLOR_HOST
#include <stdint.h>
typedef uintptr_t RfOffset;
#else
typedef unsigned RfOffset;
#endif
static unsigned char rf_space[1023];
int rf_transfer(int save,unsigned char *sector);

static unsigned rf_sum(unsigned char *b)
{
    int i;
    unsigned n;
    n=1;
    for (i=0;i<510;++i) n=(n*31u+b[i])&65535u;
    return n;
}

static void rf_pack(unsigned char *b)
{
    int i;
    unsigned sum;
    b[0]='R'; b[1]='L'; b[2]=1; b[3]=local;
    b[4]=wins[SHELL]; b[5]=wins[PEARL];
    b[6]=moves; b[7]=column; b[8]=result;
    for (i=0;i<moves;++i) b[9+i]=history[i];
    for (i=9+moves;i<510;++i) b[i]=0;
    sum=rf_sum(b);
    b[510]=sum;
    b[511]=sum>>8;
}

static int rf_load(unsigned char *b)
{
    int i,j,c,p,n,end,side,prior;
    unsigned sum;
    unsigned char *cells,*floor;
    n=b[6];
    if (b[0]!='R' || b[1]!='L' || b[2]!=1 || b[3]>1 ||
        n>COLS*ROWS || b[7]>=COLS || b[8]>DRAW) return 0;
    /* Before the current round neither side could have won three.
     * A solo game can never stop on a computer decision. */
    for (i=SHELL;i<=PEARL;++i) {
        prior=b[3+i]-(b[8]==i);
        if (prior<0 || prior>2) return 0;
    }
    if (!b[3] && !b[8] && (n&1)) return 0;
    sum=rf_sum(b);
    if (b[510]!=(sum&255) || b[511]!=(sum>>8)) return 0;
    for (i=9+n;i<510;++i) if (b[i]) return 0;

    /* The checked zero padding doubles as an empty board with sentinels. */
    cells=b+9+COLS*ROWS;
    floor=cells+AREA;
    for (c=0;c<COLS;++c) floor[c]=FLOOR+c;
    side=SHELL;
    p=end=0;
    for (i=0;i<n;++i) {
        c=b[9+i];
        if (end || c>=COLS || floor[c]<TOP) return 0;
        p=floor[c];
        floor[c]-=STRIDE;
        cells[p]=side;
        for (j=0;j<4;++j)
            if (line_at(cells,p,axes[j],side,0)>=4) end=side;
        side=3-side;
    }
    if (!end && n==COLS*ROWS) end=DRAW;
    if (end!=b[8]) return 0;

    local=b[3]; wins[SHELL]=b[4]; wins[PEARL]=b[5];
    moves=n; column=b[7]; result=end;
    who=end ? 3-side : side;
    full_column=0;
    for (i=0;i<n;++i) history[i]=b[9+i];
    for (c=0;c<COLS;++c) floor_at[c]=floor[c];
    for (i=TOP;i<FLOOR+COLS;++i) {
        if (sea[i]==cells[i]) continue;
        sea[i]=cells[i];
        change(i);
    }
    if (end==SHELL || end==PEARL)
        for (j=0;j<4;++j) chain(p,axes[j],who,1);
    return 1;
}

static char *rf_file(int save)
{
    unsigned char *b;
    if (falling) return "Disk falling";
    b=rf_space+((0-(RfOffset)rf_space)&511);
    if (save) {
        rf_pack(b);
        return rf_transfer(1,b) ? "Save failed" : "Match saved";
    }
    if (rf_transfer(0,b) || !rf_load(b)) return "No valid save";
    return "Match loaded";
}
