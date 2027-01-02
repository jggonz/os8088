/* Exercise the guest serializer and rules with a one-sector mock disk. */
#include "../../apps/parlor/starhop.c"
#include "../../apps/parlor/shfile.h"

static unsigned char disk[512], before[BOARD];
static int transfers, fail_io;

int sh_transfer(int save,unsigned char *sector)
{
    assert(!((uintptr_t)sector&511));
    ++transfers;
    if (fail_io) return -1;
    if (save) memcpy(disk,sector,512);
    else memcpy(sector,disk,512);
    return 0;
}

static void file(int save,char *expected)
{
    char *status=sh_file(save);
    assert(strlen(status)<=18 && !strcmp(status,expected));
}

static void roundtrip(void)
{
    int m=mode,p=player,h=history,w=winner,t=turn;
    memcpy(before,board,BOARD);
    file(1,"Game saved");
    mode=1;
    game_new();
    activate(OFF(13,-1));
    assert(selected);
    file(0,"Game loaded");
    assert(!memcmp(before,board,BOARD) && !waiting && !selected && !hops && !ntargets);
    assert(m==mode && p==player && h==history && w==winner && t==turn);
}

static void games(void)
{
    static unsigned char oldest[BOARD];
    int m,i;
    for (m=0;m<(int)(sizeof seats/sizeof seats[0]);++m) {
        mode=m;
        game_new();
        roundtrip();
        if (m==0 || m==5) {
            activate(OFF(13,-1)); activate(OFF(12,-2));
            assert(!waiting && history==(m?6:2));
            roundtrip();
            undo();
            assert(!history && board[OFF(13,-1)]==SOUTH && !board[OFF(12,-2)]);
        }
        if (m==5) {
            for (i=0;i<8;++i) {
                if (i==3) memcpy(oldest,board,BOARD);
                game_key('H',0);
                game_key(13,28);
                if (hops) game_key(13,28);
            }
            assert(history==30 && !turn);
            roundtrip();
            for (i=0;i<5;++i) undo();
            assert(!history && !memcmp(oldest,board,BOARD));
        }
    }
    mode=1;
    game_new();
    for (i=0;i<10;++i) {
        activate(OFF(13,-1)); activate(OFF(12,-2));
        activate(OFF(3,-1)); activate(OFF(4,-2));
        activate(OFF(12,-2)); activate(OFF(13,-1));
        activate(OFF(4,-2)); activate(OFF(3,-1));
    }
    assert(history==MEMORY && head_move==8);
    roundtrip();
    for (i=0;i<MEMORY;++i) undo();
    assert(!history && player==SOUTH && board[OFF(13,-1)]==SOUTH);
    assert(board[OFF(3,-1)]==NORTH);
}

static void chain(void)
{
    int n;
    mode=1;
    game_new();
    move_ball(OFF(13,-1),OFF(8,-4));
    move_ball(OFF(3,-1),OFF(8,-2));
    move_ball(OFF(13,1),OFF(7,1));
    activate(OFF(8,-4)); activate(OFF(8,0));
    assert(hops==1);
    n=transfers;
    file(1,"Finish jump first");
    file(0,"Finish jump first");
    assert(transfers==n && hops==1);
    activate(OFF(6,2));
    assert(history==1 && !hops);
    roundtrip();
    undo();
    assert(board[OFF(8,-4)]==SOUTH && !board[OFF(6,2)]);
    waiting=1;
    n=transfers;
    file(1,"Computer moving");
    file(0,"Computer moving");
    assert(transfers==n);
    waiting=0;
}

static void win(void)
{
    int i;
    mode=1;
    game_new();
    for (i=0;i<9;++i) {
        board[homes[NORTH][i]]=SOUTH;
        board[homes[SOUTH][i]]=NORTH;
    }
    move_ball(homes[NORTH][9],OFF(8,0));
    move_ball(homes[SOUTH][9],OFF(4,4));
    activate(OFF(4,4)); activate(OFF(3,3));
    assert(winner==SOUTH);
    roundtrip();
    undo();
    assert(!winner && home_count()==9);
}

/* Recompute the check word so bad fields reach semantic checks. */
static void damage(int offset,int byte)
{
    unsigned sum;
    unsigned char old=disk[offset];
    disk[offset]=byte;
    sum=sh_sum(disk);
    disk[510]=sum;
    disk[511]=sum>>8;
    file(0,"No valid save");
    assert(!memcmp(before,board,BOARD) && mode==2 && !turn && !history);
    assert(selected==OFF(13,-1));
    disk[offset]=old;
}

static void malformed(void)
{
    mode=1;
    game_new();
    activate(OFF(13,-1)); activate(OFF(12,-2));
    file(1,"Game saved");
    mode=2;
    game_new();
    activate(OFF(13,-1));
    memcpy(before,board,BOARD);
    fail_io=1;
    file(1,"Save failed");
    file(0,"No valid save");
    fail_io=0;
    disk[510]^=1;
    file(0,"No valid save");
    damage(0,'X'); damage(2,0); damage(3,6); damage(4,2);
    damage(4,0);                         /* Wrong mover in undo record. */
    damage(5,NORTH); damage(6,33); damage(7,1);
    damage(8,0); damage(8,3); damage(8,7);
    damage(129,0); damage(129,122); damage(130,255);
    damage(129,disk[130]); damage(129,61); /* Occupied or unreachable. */
    damage(509,1);
}

int main(void)
{
    games();
    chain();
    win();
    malformed();
    puts("Star Hop save, round undo, jumps, win and rejected records passed.");
    return 0;
}
