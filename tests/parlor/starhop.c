/* Exercise the shipping game with the Parlor host stubs. */
#include "../../apps/parlor/starhop.c"

static void click(int row, int col)
{
    game_click(176+12*col,16+14*row);
    game_draw(0);
}

static void setup(void)
{
    int i,c,j,count;
    static int totals[5]={20,20,30,40,60};
    for (mode=0;mode<5;++mode) {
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
    click(6,2);                         /* Turn ends at last landing. */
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
    setup();
    local();
    chains();
    final_move();
    computer();
    bounded_history();
    puts("Star Hop: star, five modes, move legality, hop chains, win, CPU and undo passed.");
    return 0;
}
