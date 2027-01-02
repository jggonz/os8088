/* cc -DPARLOR_HOST tests/parlor/mahjong.c -o build/mjhost */
#include "../../apps/parlor/mahjong.c"

/* Count tiles independently of the status strip and check every level. */
static void check_deal(void)
{
    int freq[FACES]={0}, i,j,t;
    for (i=0; i<CELLS; ++i) {
        assert(height[i]<=3);
        for (j=0; j<height[i]; ++j) {
            t=tiles[j*TIER+i];
            assert(t<FACES);
            ++freq[t];
        }
    }
    for (i=0; i<FACES; ++i) assert(freq[i]==4);
}

static void click(int p)
{
    game_click(20+24*(p%COLS),16+32*(p/COLS));
}

static void solve(void)
{
    int a,b,i;
    for (i=0; i<PAIRS; ++i) {
        game_key('H',0);
        a=hint1;
        b=hint2;
        assert(a!=b && a>=0 && b>=0 && free_tile(a) && free_tile(b));
        assert(a==path[i*2] && b==path[i*2+1] && face(a)==face(b));
        game_draw(0);
        click(a);
        assert(selected==a);
        game_draw(0);
        click(b);
        assert(taken==i+1 && count==2);
        game_draw(0);
    }
    for (i=0; i<CELLS; ++i) assert(!height[i]);
    assert(best1==NONE && best2==NONE);
}

int main(void)
{
    int i,n;
    Byte before[sizeof tiles];
    for (n=0; n<256; ++n) {
        srand(n+1);
        game_new();
        check_deal();
        game_draw(1);
        assert(!count);
        click(6); /* middle of first row */
        assert(!taken && selected==NONE && !count);
        click(4); /* free left edge */
        assert(selected==4 && count==1);
        game_draw(0);
        click(6);
        assert(selected==4 && !taken);
        click(4);
        assert(selected==NONE);
        game_key(9,0);
        assert(cursor==4);
        game_key(' ',0);
        assert(selected==4);
        game_key(27,0);
        assert(selected==NONE);
        game_key('H',0);
        game_key(13,0);
        assert(taken==1);
        game_button(2);
        assert(!taken);
        memcpy(before,tiles,sizeof tiles);
        solve();
        for (i=PAIRS; i>0; --i) {
            game_key('U',0);
            assert(taken==i-1);
            game_draw(0);
        }
        check_deal();
        game_key('H',0);
        game_key(13,0);
        game_key('R',0);
        assert(!taken && !memcmp(before,tiles,sizeof tiles));
    }

    /* Two identical faces stacked on themselves are a dead end. */
    memset(height,0,sizeof height);
    height[0]=2;
    tiles[0]=tiles[TIER]=3;
    taken=PAIRS-1;
    find_pair();
    assert(best1==NONE && best2==NONE);
    /* Resolve a different pair than the original path, then recover. */
    game_new();
    for (i=0; i<CELLS; ++i) {
        if (free_tile(i) && i!=best1 && i!=best2) break;
    }
    assert(i<CELLS);
    n=best1;
    tiles[(height[i]-1)*TIER+i]=face(n);
    click(i);
    click(n);
    assert(taken==1);
    game_button(2);
    assert(!taken && free_tile(i) && free_tile(n));
    puts("Mahjong: 256 solved and reversed deals, replay, keyboard and blocking passed");
    return 0;
}
