/* Test the guest rules plus every layout path through the host stubs. */
#include "../../apps/parlor/hangman.c"

static void type_keys(const char *s)
{
    while (*s) {
        game_key(*s++,0);
        game_draw(0);
    }
}

static void letter_click(char c)
{
    int i=c-'A';
    game_click(28+24*(i%13),206+28*(i/13));
    game_draw(0);
}

static void bank(void)
{
    int i,j;
    char *past[BANK];
    assert(BANK<=256 && BANK==PER_TOPIC*sizeof(topics)/sizeof(topics[0]));
    for (i=0;i<BANK;++i) {
        game_new();
        game_draw(1);
        assert(phase==PICK && length>=3 && length<=LIMIT);
        for (j=0;j<length;++j) assert(answer[j]>='A' && answer[j]<='Z');
        for (j=0;j<i;++j) assert(strcmp(answer,past[j])!=0);
        past[i]=answer;
        type_keys(answer);
        assert(phase==WON && wins==i+1 && streak==wins && !misses);
    }
    assert(!left_in_bag);
    type_keys("\r");
    assert(phase==PICK && left_in_bag==BANK-1);
}

static void duel(void)
{
    unsigned previous=wins;
    game_button(2);
    type_keys("BI\r");
    assert(phase==SETTING && length==2);
    type_keys("\bANAN");
    letter_click('A');
    assert(!strcmp(secret,"BANANA"));
    assert(!guesses && drawn_letters[0]=='*');
    type_keys("\r");
    assert(phase==PICK && remaining==6 && !drawn_letters[0]);
    game_click(15,192); game_click(328,206);
    game_click(40,191); game_click(40,248);
    assert(!guesses);
    letter_click('A');
    assert(remaining==3 && drawn_letters[1]=='A' && drawn_letters[3]=='A');
    type_keys("AAZZ");
    assert(guesses==2 && misses==1 && remaining==3 && drawn_misses==1);
    game_button(1);
    assert(hint_used && guesses==3 && remaining>0 && remaining<3);
    game_button(1);
    assert(guesses==3);
    type_keys("BNC");
    assert(wins==previous+1 && phase==WON && misses==1);
    type_keys("\r");
    assert(phase==PICK && !drawn_misses && !hint_used);
}

static void loss(void)
{
    unsigned previous=wins;
    game_button(2);
    type_keys("ABCDEFGHIJKLM\r");
    assert(phase==PICK && length==12);
    type_keys("MMNOPQ");
    assert(misses==5 && phase==PICK);
    letter_click('Z');
    assert(phase==LOST && drawn_misses==6 && !streak && wins==previous);
    assert(!memcmp(drawn_letters,"ABCDEFGHIJKL",12));
    type_keys("ABCDEFGHIJKL");
    assert(phase==LOST && remaining==12 && guesses==6);
    game_button(2);
    type_keys("ABC\033");
    assert(phase==PICK && answer!=secret);
}

static void repeated_word(void)
{
    game_button(2);
    type_keys("ZZZ\r?");
    assert(phase==WON && streak==1 && guesses==1 && !misses);
    game_button(2);
    type_keys("ABC\rA");
    game_new();                          /* Abandoning a round ends a streak. */
    assert(!streak && !guesses);
}

int main(void)
{
    bank();
    duel();
    loss();
    repeated_word();
    puts("Hangman: all words, categories, replay, duel, mouse, streak, hint and loss passed.");
    return 0;
}
