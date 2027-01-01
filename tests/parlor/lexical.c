/* Same rules for the local player and the receiving end of a cable. */
#include "../../apps/parlor/parlor.h"
static void lx_emit(int kind, unsigned char *data);
#include "../../apps/parlor/lexrules.h"

static int sent, kinds[8];
static unsigned char packets[8][15];

static void lx_emit(int kind, unsigned char *data)
{
    assert(sent<8);
    assert(captain==(sent&1));
    kinds[sent]=kind;
    memcpy(packets[sent++],data,15);
}

static void keys(char *s)
{
    while (*s) game_key(*s++,0);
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

static void local_and_remote(unsigned seed)
{
    int i;
    unsigned saved;
    char saved_bag[sizeof(bag)], saved_rack[sizeof(rack)];
    unsigned char bad[15]={2,112,'P',113,'I'};
    sent=0;
    lx_deal(seed);
    inventory();
    assert(left==84 && !memcmp(rack,"PIXEL",5) && !memcmp(rack+7,"LOGIC",5));
    keys("P");
    game_button(1);
    assert(!sent && count==1);
    keys("IXEL");
    assert(evaluate()==28);
    game_key(13,0);
    assert(sent==1 && score[0]==28 && captain==1);
    assert(!strcmp(recent[0],"P1 PIXEL H8 +28"));
    assert(packets[0][1]==112 && packets[0][2]=='P');
    inventory();
    pick_cell(9*PITCH+12); /* L9, immediately below existing L */
    keys("\tOGIC");
    assert(evaluate()==16);
    game_button(1);
    assert(score[1]==16 && captain==0 && !strcmp(recent[0],"P2 LOGIC L8 +16"));
    assert(!strcmp(recent[1],"P1 PIXEL H8 +28"));
    assert(sent==2 && !count);
    inventory();

    pick_slot(0);
    pick_cell(15*PITCH+15);
    game_button(1);
    assert(!evaluate() && count==1 && sent==2);   /* disconnected */
    game_key(0,65);
    assert(count==1);
    game_key(0,66);
    assert(!count);
    inventory();
    for (i=0; i<5; ++i) game_key(0,65);
    game_key(0,61);
    game_key(0,61);
    assert(sent==4 && kinds[2]==3 && kinds[3]==3);
    saved=lx_seed;
    memcpy(saved_bag,bag,left);
    memcpy(saved_rack,rack,sizeof(rack));
    game_key(0,62);
    game_button(2);
    assert(sent==6 && done && score[0]==28 && score[1]==16);
    inventory();

    /* Reject malformed or illegal turns without committing the valid prefix. */
    lx_deal(seed);
    assert(!lx_apply(0,bad) && !lx_apply(2,bad) && !lx_apply(3,bad));
    bad[0]=8;
    assert(!lx_apply(1,bad));
    bad[0]=2;
    bad[3]=225;
    assert(!lx_apply(1,bad));
    bad[3]=112;
    assert(!lx_apply(1,bad));
    bad[3]=114;
    assert(!lx_apply(1,bad));
    bad[4]=0xff;
    assert(!lx_apply(1,bad));
    assert(!count && !captain && cur==CENTER && !chart[cur]);
    assert(!memcmp(rack,"PIXEL",5));
    inventory();
    for (i=0; i<6; ++i) {
        assert(lx_apply(kinds[i],packets[i]));
        if (!i) assert(!lx_apply(1,packets[0]));
        inventory();
    }
    assert(lx_seed==saved && !memcmp(saved_bag,bag,left));
    assert(!memcmp(saved_rack,rack,sizeof(rack)));
    assert(done && sent==6 && score[0]==28 && score[1]==16);
    assert(!lx_apply(2,packets[4]));
}

int main(void)
{
    int i, p;
    game_new();
    assert(face('X')==8 && face('Q')==10 && face('P')==3);
    assert(water[CENTER]==5 && water[18]==4 && water[15*PITCH+8]==3);
    assert(water[2*PITCH+2]==1 && water[3*PITCH+6]==2);
    for (i=0; i<100; ++i) local_and_remote(i*641u);
    game_new();
    committed=2;
    p=3*PITCH+3;
    chart[p-1]='A';
    chart[p-PITCH]='I';
    rack[0]='X';
    pick_slot(0);
    pick_cell(p);
    assert(evaluate()==50);              /* triple letter applies both ways */
    game_key(8,0);
    assert(!count && rack[0]=='X');
    game_new();
    pick_cell(8*PITCH+2);
    for (i=0; i<RACK; ++i) {
        rack[i]='A';
        game_key('A',0);
    }
    assert(evaluate()==64);              /* (7 x 2) + 50 */
    sent=0;
    left=0;
    game_button(1);
    assert(done && score[0]==64);
    puts("Lexical: scores, history, inventory and ordered cable turns OK");
    return 0;
}
