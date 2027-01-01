/* cc -DPARLOR_HOST tests/parlor/checkers.c -o build/checkershost */
#include "../../apps/parlor/checkers.c"

static int file_action;
void ck_file(int save) { file_action=save+1; }

int parlor_diff(char *old,char *s)
{
    assert(strlen(s)<=22);
    if (!redraw && !strcmp(old,s)) return -1;
    strcpy(old,s);
    strcpy(span,s);
    return 0;
}

static void blank(void)
{
    int i;
    game_new();
    solo=0;
    for (i=0;i<32;++i) board[dark[i]]=0;
}

static void click(int p)
{
    game_click(48+(p%10-1)*48,32+(p/10-1)*34);
    game_draw(0);
}

static void opening(void)
{
    Byte original[100];
    game_new();
    assert(turn==RED && !jumps && nmoves==7 && solo);
    memcpy(original,board,100);
    game_draw(1);
    game_key(9,0);
    assert(focus==61);
    game_key(' ',0);
    assert(picked==61);
    game_draw(0);
    assert(shown[52]==6 && shown[61]==7);
    game_key(9,0);
    assert(focus==52);
    game_key(13,0);
    assert(saved==2 && turn==RED && !waiting); /* no timer on host */
    game_key('U',0);
    assert(!saved && !memcmp(original,board,100));
    game_button(2);
    assert(!solo);
    click(61);
    click(52);
    assert(turn==IVORY && saved==1 && board[52]==RED);
    game_button(1);
    assert(!saved && !memcmp(original,board,100));
}

static void multiple_jump(void)
{
    blank();
    board[81]=board[85]=board[67]=RED;
    board[72]=board[54]=board[76]=IVORY;
    generate();
    assert(jumps);
    click(67);
    assert(!picked); /* cannot slide while another checker can take */
    click(81);
    click(63);
    assert(chain==63 && !board[72] && turn==RED);
    click(85);
    assert(chain==63 && picked==63);
    click(45);
    assert(turn==IVORY && !chain && board[45]==RED && !board[54]);
    game_button(1);
    assert(turn==RED && !chain && board[81]==RED && !board[45]);
    assert(board[72]==IVORY && board[54]==IVORY);
    click(81);
    click(63);
    game_button(1);
    assert(!chain && !saved && board[81]==RED && !board[63]);
}

static void crowning(void)
{
    blank();
    board[32]=RED;
    board[23]=board[25]=IVORY;
    generate();
    click(32);
    click(14);
    assert(board[14]==RED+2 && turn==IVORY && !chain && board[25]);
    blank();
    board[34]=RED+2;
    board[45]=IVORY;
    generate();
    assert(jumps && nmoves==1);
    click(34);
    click(56);
    assert(won==RED && !board[45] && board[56]==RED+2);
    game_button(1);
    assert(!won && jumps && board[34]==RED+2);
}

static void blocked(void)
{
    blank();
    board[72]=IVORY;
    board[81]=board[83]=board[61]=board[63]=RED;
    generate();
    click(63);
    click(54);
    assert(won==RED && board[72]==IVORY && nmoves==0);
    blank();
    board[12]=IVORY+2;
    board[81]=RED+2;
    quiet=79;
    generate();
    play(0);
    assert(won==DRAW);
}

static void opponent(void)
{
    int i,n;
    blank();
    board[32]=IVORY;
    board[54]=RED;
    turn=IVORY;
    generate();
    assert(dst[computer()]==41); /* 43 would immediately be captured */
    for (n=0;n<40;++n) {
        solo=1;
        game_new();
        for (i=0;i<256 && !won;++i) {
            assert(nmoves>0 && nmoves<=48 && turn==RED);
            play(rnd(nmoves));
            reply();
            game_draw(0);
            if (chain) continue;
            if ((i%7)==1 && saved && !won) {
                undo();
                assert(turn==RED && !won && !chain);
            }
        }
    }
}

static void panel_moves(void)
{
    char s[6];
    game_new();
    solo=0;
    click(63); click(54);
    click(32); click(43);
    assert(jumps && turn==RED && saved==2);
    game_click(540,266);         /* Hint selects D4 x B6 */
    assert(picked==54 && focus==32);
    game_click(540,236);         /* Jump */
    assert(men[IVORY]==11 && saved==3 && prev==54 && dest==32);
    notation(s,prev,dest);
    assert(!strcmp(s,"D4xB6"));
    assert(start[2]==32 && endpos[2]==43 && start[1]==63 && endpos[1]==54);
    game_click(460,266);         /* Undo */
    assert(men[IVORY]==12 && saved==2 && prev==32 && dest==43);
    game_key('H',0);
    game_key(13,0);
    assert(men[IVORY]==11 && saved==3);
    game_click(230,294);
    assert(file_action==2);
    game_click(340,294);
    assert(file_action==1);
    game_key(0,59);
    assert(help_open && board_redraw);
    game_draw(1);
    game_click(22,34);
    assert(!help_open);
    game_click(120,294);
    assert(!saved && !prev && !dest);
    shift=mono=1;
    for (pressed=0;pressed<=8;++pressed) game_draw(1);
    pressed=0;
}

int main(void)
{
    opening();
    multiple_jump();
    crowning();
    blocked();
    opponent();
    panel_moves();
    puts("Checkers: captures, chains, crowns, draw, blocked loss, undo and CPU passed");
    return 0;
}
