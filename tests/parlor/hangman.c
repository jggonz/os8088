/* Exercise the same match, duel and keyboard inputs as the desktop. */
#include "../../apps/parlor/hangman.c"

static void type_keys(const char *s)
{
    while (*s) {
        game_key(*s++,0);
        assert(!note || strlen(note)<=18);
        game_draw(0);
    }
}

static void bank(void)
{
    static char *past[BANK];
    int i,j;
    assert(BANK<=256 && BANK==PER_TOPIC*sizeof(topics)/sizeof(topics[0]));
    assert(!strcmp(topics[1],"Retro Tech"));
    game_new();
    for (i=0;i<(int)BANK;++i) {
        if (i) type_keys("\r");
        assert(round_no==1+i%5 && score==120*(round_no-1));
        assert(phase==PICK && length>=3 && length<=LIMIT);
        assert(answer==words[word_id] && topic==topics[word_id/PER_TOPIC]);
        assert(selection==24 && left_in_bag==BANK-1-i);
        for (j=0;j<length;++j) assert(answer[j]>='A' && answer[j]<='Z');
        for (j=0;j<i;++j) assert(strcmp(answer,past[j])!=0);
        past[i]=answer;
        type_keys(answer);
        assert(phase==WON && wins==(unsigned)i+1 && streak==wins && !misses);
        assert(score==120*round_no && !remaining);
    }
    assert(!left_in_bag);
    type_keys("\r");
    assert(phase==PICK && left_in_bag==BANK-1 && round_no==1 && !score);
    game_new();
    assert(left_in_bag==BANK-2);
    left_in_bag=4;                     /* early restart near the bag boundary */
    game_new();
    assert(left_in_bag==BANK-1);
}

static void match(void)
{
    int i;
    game_new();
    for (i=0;i<2;++i) {
        type_keys("/");
        type_keys(answer);
        type_keys("\r\r");
    }
    assert(round_no==3 && score==240);
    for (i=1;i<=6;++i) {
        type_keys("/X\r");
        assert(misses==i && errors[i-1]=='?' && !keys['X'-'A']);
    }
    assert(phase==LOST && !streak && score==240 && guesses==6);
    type_keys("ABC/?");
    assert(phase==LOST && guesses==6 && !solving && !hint_used);
    type_keys("\r");
    assert(round_no==4 && !guesses && !misses);
    for (i=0;i<LIVES;++i) assert(!errors[i]);
    for (i=0;i<5;++i) type_keys("/X\r");
    type_keys(answer);
    assert(phase==WON && score==310);
    type_keys("\r");
    assert(round_no==5 && score==310);
    type_keys(answer);
    assert(phase==WON && score==430);
    type_keys("\r");
    assert(round_no==1 && !score && phase==PICK);
}

static void keyboard(void)
{
    int i,x,y;
    game_button(3);
    assert(solving);
    game_click(15,182); game_click(16,181);
    game_click(48,182); game_click(16,210);
    game_click(392,214); game_click(72,274);
    assert(!entry_len);
    for (i=0;i<26;++i) {
        x=i<10 ? 16+40*i : i<19 ? 32+40*(i-10) : 72+40*(i-19);
        y=i<10 ? 182 : i<19 ? 214 : 246;
        game_click(x,y);
        game_click(x+31,y+27);
        assert(entry_len==2 && entry[0]==layout[i] && entry[1]==layout[i]);
        type_keys("\b\b");
    }
    type_keys("\r");
    assert(solving && !misses);
    type_keys("ABC\033");
    assert(!solving && !entry_len && !guesses);
    game_key(0,77);
    assert(selection==25);
    game_key(0,77);
    assert(!selection);
    game_key(0,75);
    type_keys("\r\r");
    assert(selection==25 && guesses==1 && keys[25]);
}

static void duel(void)
{
    int i,prior=left_in_bag;
    unsigned previous=wins;
    game_key(0,63);
    type_keys("BI\r");
    assert(duel_mode && phase==SETTING && length==2);
    type_keys("\bANAN");
    game_click(32,214);
    assert(!strcmp(secret,"BANANA") && !guesses && selection==24);
    for (i=0;i<26;++i) assert(!keys[i]);
    type_keys("\r");
    assert(phase==PICK && remaining==6 && answer==secret);
    game_click(32,214);
    assert(remaining==3 && keys[0]==1);
    type_keys("AAZZ");
    assert(guesses==2 && misses==1 && remaining==3 && errors[0]=='Z');
    game_button(1);
    assert(hint_used && guesses==3 && remaining>0 && remaining<3);
    type_keys("?");
    assert(guesses==3 && misses==1);
    type_keys("BNC");
    assert(wins==previous+1 && phase==WON && score==110);
    type_keys("\r");
    assert(phase==SETTING && round_no==1 && !score && !misses && !hint_used);
    assert(!secret[0] && !length && left_in_bag==prior);
    type_keys("KEYBOARD\rKEBADINST");
    assert(!note && remaining==3 && misses==4 && !memcmp(errors,"INST",4));
    assert(selection==24);
    type_keys("\r");
    assert(keys[24]==1 && remaining==2);
    type_keys("/KEYBOARX\bD\r");
    assert(phase==WON && !remaining && guesses==12 && score==80);
    game_key(0,63);
    assert(!duel_mode && !score && !solving && left_in_bag==prior-1);
    for (i=0;i<=LIMIT;++i) assert(!secret[i] && !entry[i]);
}

static void solutions(void)
{
    unsigned previous=wins;
    game_button(2);
    type_keys("ABCDEFGHIJKLM\r");
    assert(phase==PICK && length==12);
    type_keys("MMNOPQ");
    assert(misses==5 && phase==PICK);
    type_keys("/ABCDEFGHIJK\r");
    assert(phase==LOST && !streak && wins==previous);
    assert(!memcmp(errors,"MNOPQ?",6) && !score && guesses==6);
    type_keys("\rBANANA\rA/BANANAS\r");
    assert(!solving && misses==1 && guesses==2 && remaining==3);
    type_keys("/BANANA\r");
    assert(phase==WON && score==110 && guesses==4 && !remaining);
    type_keys("\rZZZ\r?");
    assert(phase==WON && streak==2 && guesses==1 && score==120);
    type_keys("\rABC\rA");
    game_new();
    assert(!streak && !guesses && !duel_mode && !score);
    game_button(2);
    type_keys("ABC\033");
    assert(phase==PICK && answer!=secret && !duel_mode);
}

int main(void)
{
    bank();
    match();
    keyboard();
    duel();
    solutions();
    puts("Hangman: all 240 words, rounds, scoring, QWERTY, duel, hints and solutions passed.");
    return 0;
}
