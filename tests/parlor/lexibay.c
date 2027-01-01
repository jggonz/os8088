/* Exercise the shipping callbacks and rules with the host drawing assertions. */
#include "../../apps/parlor/lexibay.c"

static void keys(char *s)
{
    while (*s) {
        game_key(*s++,0);
        game_draw(0);
    }
}

static void inventory(void)
{
    int n[26]={0};
    int i;
    for (i=0; stock[i]; ++i) ++n[stock[i]-'A'];
    for (i=0; i<left; ++i) --n[bag[i]-'A'];
    for (i=0; i<2*RACK; ++i)
        if (rack[i]) --n[rack[i]-'A'];
    for (i=0; i<PITCH*PITCH; ++i)
        if (chart[i]>='A') --n[chart[i]-'A'];
    for (i=0; i<26; ++i) assert(!n[i]);
}

int main(void)
{
    int i,j;
    game_new();
    game_draw(1);
    inventory();
    keys("S");
    game_button(1);
    assert(!score[0] && count==1);
    keys("AIL");
    assert(evaluate()==11);
    game_key(13,0);
    assert(captain==1 && score[0]==11 && !count && !cur);
    inventory();

    /* The B and Y bridge the existing A and score it once. */
    game_click(208,90);
    keys("\tBY");
    assert(chart[CENTER+1+PITCH]=='Y');
    assert(evaluate()==5);
    game_button(1);
    assert(captain==0 && score[1]==5);
    inventory();
    game_click(16,10);
    game_key(rack[0],0);
    game_key(rack[1],0);
    assert(!evaluate());
    game_button(1);
    assert(!captain && count==2 && score[0]==11);
    game_button(2);
    assert(!captain && !passes);
    game_click(16,10);
    assert(count==1 && !chart[14]);
    keys("\033");
    assert(count==0);
    inventory();
    game_click(320,238);
    assert(captain==1);
    inventory();
    game_button(2);
    game_button(2);
    assert(done && passes==2);
    game_draw(0);

    /* A tile on a rose forms two words, bonus paid once. */
    game_new();
    committed=2;
    chart[CENTER-1]='A';
    chart[CENTER-PITCH]='I';
    rack[0]='T';
    game_click(80,238);
    game_click(176,110);
    assert(evaluate()==11);
    game_click(16,238);
    assert(!count && rack[0]=='T');
    game_key('T',0);
    game_click(240,110);
    game_key(rack[1],0);
    assert(!evaluate());             /* gap */
    game_click(208,130);
    game_key(rack[2],0);
    assert(!evaluate());             /* bent */
    keys("\033");
    assert(!count);
    game_new();
    game_click(16,110);
    for (i=0; i<7; ++i) {
        rack[i]='A';
        game_key('A',0);
    }
    assert(evaluate()==7+10+12);
    left=0;
    game_button(1);
    assert(done && score[0]==29);
    game_draw(0);

    /* Queue and deal invariants across refused moves, trades and restarts. */
    for (i=0; i<100; ++i) {
        game_new();
        game_draw(1);
        for (j=0; j<300; ++j) {
            switch (rnd(8)) {
            case 0: game_button(1); break;
            case 1: game_click(rnd(352),rnd(256)); break;
            case 2: game_key(0, 59+rnd(22)); break;
            case 3: game_key(8,0); break;
            case 4: game_key(27,0); break;
            case 5: game_key(9,0); break;
            case 6: game_click(64+rnd(224),238); break;
            default: game_key(rack[RACK*captain+rnd(7)],0); break;
            }
            inventory();
            game_draw(0);
        }
    }
    puts("LexiBay: crosses, compass, recall, exchanges, passes and inventory OK");
    return 0;
}
