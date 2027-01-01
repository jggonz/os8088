/* Exercise both kernel timer outcomes without a host clock. */
#include "../../apps/parlor/parlor.h"
static int timers;
static int timer(int ticks)
{
    assert(ticks==0 || ticks==1);
    return timers;
}
#define later timer
#include "../../apps/parlor/reefline.c"

static void sequence(char *s)
{
    int frames;
    while (*s) {
        assert(!result);
        game_key(*s++,0);
        game_draw(0);
        for (frames=0; falling; ++frames) {
            assert(frames<10);
            game_tick();
            game_draw(0);
        }
    }
}

static void check_win(char *s, int axis)
{
    int i,p;
    game_new();
    game_draw(1);
    sequence(s);
    assert(result==SHELL);
    for (p=TOP; p<=FLOOR+6; ++p) {
        if (sea[p]!=3) continue;
        for (i=1; i<4; ++i) {
            assert(p+i*axis<AREA && sea[p+i*axis]==3);
        }
        break;
    }
    assert(p<=FLOOR+6);
    game_key('U',0);
    assert(!result && who==SHELL);
    for (i=0; i<AREA; ++i) assert(sea[i]<3);
}

int main(void)
{
    int i,j,p;
    game_new();
    game_draw(1);
    timers=1;
    game_click(52,130);
    assert(!moves && falling==TOP);
    for (i=1; i<=4; ++i) {
        game_tick();
        assert(!moves && falling==TOP+STRIDE*i);
    }
    game_tick();
    assert(moves==1 && who==PEARL && falling);
    game_key('U',0);
    assert(!moves && !falling && !sea[FLOOR] && who==SHELL);
    sequence("4");
    assert(moves==2 && who==SHELL && !falling);
    game_button(1);
    assert(!moves && who==SHELL);
    game_click(92,130);
    game_button(1);
    game_tick();                   /* late tick after cancel */
    assert(!moves && !falling);

    game_key('M',0);
    assert(local);
    for (timers=0; timers<=1; ++timers) {
        check_win("1212121",STRIDE);
        check_win("1122334",1);
        check_win("12234334464",STRIDE-1);
        check_win("76654554424",STRIDE+1);
        game_new();
        sequence("1111111");
        assert(full_column && moves==6 && !result);
        game_new();
        sequence("257771314744647214154617633623313656555222");
        assert(result==DRAW && moves==42);
        game_key('U',0);
        assert(moves==41 && !result);
    }

    timers=0;
    game_new();
    sequence("142537");
    assert(choose()==5);                 /* occupy the winning gap */
    game_new();
    sequence("172736");
    assert(choose()==3);                 /* stop horizontal four */
    game_new();
    sequence("172737");
    assert(choose()==6);                 /* take win first */
    game_button(2);
    assert(!local && !moves);
    for (i=0; i<150; ++i) {
        game_new();
        game_draw(1);
        for (j=0; j<42 && !result; ++j) {
            int c=rnd(7);
            while (floor_at[c]<TOP) c=(c+1)%COLS;
            game_key('1'+c,0);
            game_draw(0);
            assert(!falling && (who==SHELL || result));
            for (c=0; c<COLS; ++c)
                for (p=TOP+c; p<=FLOOR+c; p+=STRIDE)
                    assert((sea[p]!=0)==(p>floor_at[c]));
        }
        assert(result);
    }
    puts("Reef Line: timers, full column, four axes, draw, undo, attack and defence OK");
    return 0;
}
