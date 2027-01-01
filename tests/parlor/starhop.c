/* Exercise the shipping game with the Parlor host stubs. */
#define STARHOP
#include "../../apps/parlor/parlor.h"

/* Exercise both kernel policies and refusal partway through a round. */
static int grants, scheduled;
static int timer(int ticks)
{
    assert(ticks==5);
    if (!grants) return 0;
    --grants;
    ++scheduled;
    return 1;
}
#define later timer
#include "../../apps/parlor/starhop.c"
#undef later

static void click(int row, int col)
{
    game_click(208+14*col,16+16*row);
    game_draw(0);
}

static void setup(void)
{
    int i,c,j,count;
    static int totals[6]={20,20,30,40,60,60};
    for (mode=0;mode<6;++mode) {
        game_new();
        game_draw(1);
        count=0;
        for (i=0;i<NHOLES;++i) {
            assert(board[hole[i]]!=WALL);
            if (board[hole[i]]) ++count;
            for (j=0;j<i;++j) assert(hole[j]!=hole[i]);
        }
        assert(count==totals[mode]);
        for (c=1;c<=6;++c) {
            for (i=0;i<10;++i) assert(camp[homes[c][i]]==c);
        }
    }
}

static void local(void)
{
    mode=1;
    game_new();
    game_draw(1);
    click(0,0);                         /* Enemy. */
    assert(!selected);
    click(16,0);                        /* Own back row blocked. */
    assert(selected && !ntargets);
    click(13,-1);
    assert(ntargets==2);
    click(10,0);                        /* Neither a step nor a hop. */
    assert(selected==OFF(13,-1));
    click(12,-2);
    assert(!selected && player==NORTH);
    assert(board[OFF(12,-2)]==SOUTH && !board[OFF(13,-1)]);
    game_button(1);
    assert(player==SOUTH && !board[OFF(12,-2)]);
    game_key(9,15);
    game_key(13,28);
    assert(selected==OFF(13,-3));
    game_key(9,15);
    game_key(13,28);
    assert(player==NORTH);
    game_key('U',0);
    assert(!history);
}

static void chains(void)
{
    int i;
    mode=1;
    game_new();
    for (i=0;i<NHOLES;++i) board[hole[i]]=0;
    board[OFF(8,-4)]=SOUTH;
    board[OFF(8,-2)]=NORTH;
    board[OFF(7,1)]=SOUTH;
    click(8,-4);
    click(8,0);
    assert(hops==1 && ntargets==1 && selected==OFF(8,0));
    assert(legal[OFF(6,2)]==2 && !legal[OFF(8,-4)]);
    click(7,-1);                        /* No step after a jump. */
    click(7,1);                         /* Cannot switch balls. */
    assert(selected==OFF(8,0));
    game_button(1);                     /* Undo partial turn. */
    assert(!hops && !history && board[OFF(8,-4)]==SOUTH);
    click(8,-4);
    click(8,0);
    click(8,0);                         /* End early. */
    assert(player==NORTH && board[OFF(8,0)]==SOUTH);
    game_button(1);
    click(8,-4);
    click(8,0);
    assert(!suggested());                /* Enter can finish a chain. */
    game_key('H',0);
    assert(focus==OFF(6,2) && legal[focus]==2);
    game_key(13,28);                     /* Turn ends at last landing. */
    assert(player==NORTH && !hops && history==1);
    assert(board[OFF(6,2)]==SOUTH && board[OFF(8,-2)]==NORTH);
    game_button(1);
    assert(!board[OFF(6,2)] && board[OFF(8,-4)]==SOUTH);
}

static void final_move(void)
{
    int i;
    mode=1;
    game_new();
    for (i=0;i<NHOLES;++i) board[hole[i]]=0;
    for (i=0;i<9;++i) board[homes[NORTH][i]]=SOUTH;
    board[OFF(4,4)]=SOUTH;
    click(4,4);
    click(3,3);
    assert(winner==SOUTH && home_count()==10);
    click(3,3);
    assert(!selected);
    game_button(1);
    assert(!winner && home_count()==9);
}

static void computer(void)
{
    unsigned char before[BOARD];
    int i;
    mode=0;
    game_new();
    memcpy(before,board,sizeof board);
    click(13,-1);
    click(12,-2);
    assert(history==2 && !waiting && player==SOUTH);
    assert(board[OFF(12,-2)]==SOUTH);
    game_button(1);
    assert(!history && !memcmp(before,board,sizeof board));
    for (i=0;i<NHOLES;++i) board[hole[i]]=0;
    board[OFF(5,-3)]=NORTH;
    board[OFF(6,-2)]=SOUTH;
    board[OFF(8,0)]=SOUTH;
    turn=1;
    player=NORTH;
    waiting=1;
    game_tick();
    assert(board[OFF(9,1)]==NORTH && !board[OFF(5,-3)]);
    assert(player==SOUTH && !waiting);
}

static void hint(void)
{
    int i,q;
    assert(mode==5);
    game_new();
    game_draw(1);
    assert(player==SOUTH && !selected && !focus && !suggested());
    for (i=0;i<6;++i) {
        game_key('M',0);
        game_draw(1);
        assert(mode==i && !history && !winner && !waiting);
    }
    game_key('H',0);
    assert(selected==OFF(14,-2) && focus==OFF(12,0));
    assert(legal[focus]==2 && !suggested() && !history);
    assert(ndirty<=7);                  /* One source and up to six rays. */
    game_key(27,1);
    assert(!selected && !focus && !history);
    game_key(13,28);
    assert(selected && focus && legal[focus]==2);
    game_key(27,1);
    game_click(208,280);
    game_click(193,272);
    assert(!selected);
    click(14,-2);
    q=suggested();
    assert(q==OFF(12,0) && !focus);
    game_key(13,28);
    assert(board[q]==SOUTH && history==6 && !waiting);
    game_key('U',0);
    assert(!history && !board[q]);
    mode=1;
    game_new();
    click(13,-1);                       /* Only adjacent steps. */
    game_key('H',0);
    assert(legal[focus]==1);
    game_key(32,57);
    assert(player==NORTH);
    game_key(27,1);
    assert(history==1);                 /* Esc never undoes a whole ply. */
}

static void cpu_rounds(void)
{
    static int order[]={1,6,3,2,5,4};
    unsigned char before[BOARD],after[BOARD];
    int i,j,k;
    mode=5;
    game_new();
    memcpy(before,board,sizeof board);
    for (i=0;i<=5;++i) {
        grants=i;
        scheduled=0;
        game_key('H',0);
        game_key(13,28);
        for (j=1;j<=i;++j) {
            assert(turn==j && player==order[j] && waiting);
            assert(history==j && !winner);
            game_key('H',0);
            assert(!focus && !selected);
            game_tick();
        }
        assert(scheduled==i && history==6 && !waiting);
        assert(player==SOUTH && !turn && !winner);
        if (!i) memcpy(after,board,sizeof board);
        else assert(!memcmp(after,board,sizeof board));
        for (k=0;k<6;++k) {
            assert(before[from[k]]==order[k]);
            assert(board[to[k]]==order[k]);
            assert(!board[from[k]]);
        }
        game_key('U',0);
        assert(!history && !turn && !memcmp(before,board,sizeof board));
    }
    grants=5;
    click(13,1);
    click(12,2);
    game_tick();
    game_tick();
    assert(waiting && history==3);
    game_key('U',0);                    /* In-flight opponent response. */
    game_tick();                        /* Stale timer after Undo. */
    assert(!history && !waiting && !memcmp(before,board,sizeof board));
    grants=0;
}

static void six_seat_history(void)
{
    static unsigned char states[8][BOARD];
    int i,j;
    mode=5;
    game_new();
    for (i=0;i<8;++i) {
        memcpy(states[i],board,sizeof board);
        game_key('H',0);
        game_key(13,28);
        if (hops) game_key(13,28);
        assert(!waiting && !winner && !turn);
        assert(history==(i<5?(i+1)*6:30));
    }
    for (j=7;j>=3;--j) {
        game_key('U',0);
        assert(!turn && player==SOUTH);
        assert(!memcmp(states[j],board,sizeof board));
    }
    assert(!history);
    game_key('U',0);
    assert(!memcmp(states[3],board,sizeof board));
}

static void complete_games(void)
{
    int plies;
    /* Let the shipping move chooser play every seat of every layout. */
    for (mode=1;mode<=4;++mode) {
        game_new();
        for (plies=0;plies<600 && !winner;++plies) {
            choose_move(0);
            if (source) {
                assert(board[source]==player && !board[destination]);
                move_ball(source,destination);
            }
            finish_move(source,destination);
        }
        assert(winner==player && home_count()==10);
        game_key('U',0);
        assert(!winner && home_count()==9);
    }
}

static void bounded_history(void)
{
    int i;
    mode=1;
    game_new();
    for (i=0;i<10;++i) {
        click(13,-1); click(12,-2);
        click(3,-1);  click(4,-2);
        click(12,-2); click(13,-1);
        click(4,-2);  click(3,-1);
    }
    assert(history==MEMORY);
    for (i=0;i<40;++i) game_button(1);
    assert(!history && player==SOUTH && board[OFF(13,-1)]==SOUTH);
    assert(board[OFF(3,-1)]==NORTH);
}

int main(void)
{
    hint();
    setup();
    local();
    chains();
    final_move();
    computer();
    bounded_history();
    cpu_rounds();
    six_seat_history();
    complete_games();
    puts("Star Hop: six modes, hints, hop chains, timer refusal, AI games and undo passed.");
    return 0;
}
