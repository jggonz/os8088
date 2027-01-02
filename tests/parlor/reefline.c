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
    assert(result==SHELL && who==SHELL && wins[SHELL]==1);
    for (p=TOP; p<=FLOOR+6; ++p) {
        if (sea[p]!=3) continue;
        for (i=1; i<4; ++i) {
            assert(p+i*axis<AREA && sea[p+i*axis]==3);
        }
        break;
    }
    assert(p<=FLOOR+6);
    game_key('U',0);
    assert(!result && who==SHELL && !wins[SHELL]);
    for (i=0; i<AREA; ++i) assert(sea[i]<3);
}

static void scores(int red, int gold)
{
    assert(wins[SHELL]==red && wins[PEARL]==gold);
}

static void match(void)
{
    int i;
    game_new();
    for (i=1; i<=2; ++i) {
        sequence("1212121");
        scores(i,i-1);
        game_key(13,0);
        assert(!result && !moves && who==SHELL && column==3);
        assert(nspots==7);
        game_draw(0);
        sequence("12121232");
        assert(result==PEARL && who==PEARL);
        scores(i,i);
        game_key(' ',0);
        game_key('U',0);        /* no undo across rounds */
        assert(!result && !moves && who==SHELL);
        scores(i,i);
    }
    sequence("257771314744647214154617633623313656555222");
    assert(result==DRAW && moves==42 && who==PEARL);
    scores(2,2);
    game_key('U',0);
    assert(moves==41 && !result && who==PEARL);
    scores(2,2);
    sequence("2");
    assert(result==DRAW);
    game_key(13,0);
    scores(2,2);
    assert(nspots==42 && !moves);
    sequence("12121232");
    scores(2,3);
    game_key('H',0);
    game_key('5',0);
    assert(moves==8 && column==1 && result==PEARL);
    game_key('U',0);
    scores(2,2);
    assert(!result && moves==7 && who==PEARL);
    sequence("2");
    scores(2,3);
    game_key(' ',0);
    scores(0,0);
    assert(!result && !moves && local && who==SHELL);
}

static void hints(void)
{
    game_new();
    sequence("17273");
    game_key('H',0);
    assert(column==3 && who==PEARL && moves==5);   /* block Red */
    game_new();
    sequence("142537");
    game_key('H',0);
    assert(column==5 && who==SHELL && moves==6);   /* block Gold */
    game_new();
    sequence("172737");
    game_key('H',0);
    assert(column==3);                             /* Red wins first */
    sequence(" ");
    assert(result==SHELL);
    game_key(13,0);
    sequence("1727375");
    game_key('H',0);
    assert(column==6);                             /* Gold wins first */
    sequence("\r");
    assert(result==PEARL);
    scores(1,1);
}

static void controls(void)
{
    game_new();
    game_draw(1);
    game_click(15,0);
    game_click(408,267);
    game_click(16,268);
    game_click(16,-1);
    assert(!moves);
    game_click(16,0);
    assert(moves==1 && history[0]==0);
    assert(nspots==1 && dirty_cell[FLOOR]);
    game_key(0,75);
    assert(column==6);
    game_key(0,77);
    assert(column==0);
    game_click(407,267);
    game_click(71,140);
    game_click(72,140);
    assert(moves==4 && history[1]==6 && history[2]==0 && history[3]==1);
    sequence("1111");
    game_key('1',0);
    assert(full_column && moves==8);
    game_key('H',0);
    assert(!full_column && column!=0 && moves==8);
}

int main(void)
{
    int i,j,p;
    game_new();
    game_draw(1);
    timers=1;
    game_click(52,130);
    game_key('H',0);
    game_key(0,75);
    game_click(407,0);
    assert(!column && nspots==1);
    game_draw(0);
    assert(!moves && falling==TOP);
    for (i=1; i<=4; ++i) {
        game_tick();
        assert(!moves && falling==TOP+STRIDE*i);
        assert(nspots==2 && dirty_cell[falling-STRIDE] && dirty_cell[falling]);
        game_draw(0);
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

    game_click(16,1);
    game_draw(0);
    timers=0;                          /* timer refused during the fall */
    game_tick();
    assert(!falling && moves==2 && who==SHELL);
    assert(nspots==3 && dirty_cell[TOP] && dirty_cell[FLOOR]);
    game_key('M',0);
    assert(local);
    for (timers=0; timers<=1; ++timers) {
        check_win("1212121",STRIDE);
        check_win("1122334",1);
        check_win("12234334464",STRIDE-1);
        check_win("76654554424",STRIDE+1);
        game_new();
        sequence("7677317536452224316741666725444332235");
        scores(1,0);                  /* two lines earn one point */
        game_new();
        sequence("237663541377752246443146241622557313515761");
        assert(result==PEARL && moves==42);
        scores(0,1);                  /* victory before draw */
        match();
        hints();
    }

    timers=0;
    controls();
    hints();
    game_button(2);
    assert(!local && !moves);
    scores(0,0);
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
        scores(result==SHELL,result==PEARL);
        game_key('U',0);
        scores(0,0);
        assert(!result && who==SHELL && moves==2*(j-1));
    }
    puts("Reef Line: timers, controls, four axes, draws, matches, hints and solo undo passed");
    return 0;
}
