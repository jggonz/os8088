/* Exercise the shipping solo match serializer on a one-sector mock disk. */
#include "../../apps/parlor/hangman.c"
#include "../../apps/parlor/hmfile.h"

static unsigned char disk[512],good[512],live[512],check[512];
static int transfers,fail_io;

int hm_transfer(int save,unsigned char *sector)
{
    assert(!((uintptr_t)sector&511));
    ++transfers;
    if (fail_io) return -1;
    if (save) memcpy(disk,sector,512);
    else memcpy(sector,disk,512);
    return 0;
}

static void file(int save,char *expected)
{
    char *s=hm_file(save);
    assert(!strcmp(s,expected) && strlen(s)<=18);
}

static void type(const char *s)
{
    while (*s) game_key(*s++,0);
}

static void roundtrip(void)
{
    int id=word_id,left=remaining,count=guesses,points=score;
    file(1,"Match saved");
    game_new();
    file(0,"Match loaded");
    assert(word_id==id && words[id]==answer && topics[id/PER_TOPIC]==topic);
    assert(remaining==left && (int)strlen(answer)==length);
    assert(guesses==count && score==points);
    assert(!solving && !duel_mode && !entry_len && !entry[0] && !secret[0]);
    hm_pack(check);
    assert(!memcmp(disk,check,512));
}

static void matches(void)
{
    int i,c;
    static unsigned char used[BANK];
    game_new();
    roundtrip();
    for (c='A';strchr(answer,c);++c) {}
    game_key(c,0);
    game_key(c,0);
    type("/ZZZ\r?");
    assert(misses==2 && errors[0]==c && errors[1]=='?' && hint_used);
    game_key(0,75);
    roundtrip();
    type("/");
    type(answer);
    type("\r");
    assert(phase==WON && !remaining && score==100);
    roundtrip();
    type("\r");
    for (i=0;i<LIVES;++i) type("/ZZZ\r");
    assert(phase==LOST && misses==LIVES && score==100 && round_no==2);
    roundtrip();
    type("\r");
    /* Include both extremes of the bag and all five score boundaries. */
    left_in_bag=0;
    game_new();
    for (i=0;i<(int)BANK;++i) {
        assert(!used[word_id] && left_in_bag==BANK-1-i);
        used[word_id]=1;
        type(answer);
        assert(phase==WON && score==120*round_no);
        roundtrip();
        game_key(13,0);
    }
    assert(left_in_bag==BANK-1 && round_no==1 && score==0);
}

/* Enumerate possible scores independently of the file range checks. */
static void scores(void)
{
    static unsigned char possible[ROUNDS+1][61];
    int prior,tens,award;
    left_in_bag=0;
    game_new();
    left_in_bag=5;
    possible[0][0]=1;
    for (prior=0;prior<ROUNDS;++prior) {
        for (tens=0;tens<=60;++tens) {
            score=10*tens;
            round_no=prior+1;
            hm_pack(check);
            assert(hm_load(check)==possible[prior][tens]);
            if (!possible[prior][tens]) continue;
            possible[prior+1][tens]=1;
            for (award=7;award<=12;++award)
                possible[prior+1][tens+award]=1;
        }
    }
    game_new();
}

static void privacy(void)
{
    int n;
    file(1,"Match saved");
    memcpy(good,disk,512);
    n=transfers;
    type("/TEST");
    assert(solving);
    file(1,"Finish entry first");
    file(0,"Finish entry first");
    assert(solving && entry_len==4);
    game_key(27,0);
    game_button(2);
    type("SECRET");
    assert(phase==SETTING);
    file(1,"Solo only");
    game_key(13,0);
    assert(phase==PICK && duel_mode);
    file(1,"Solo only");
    file(0,"Solo only");
    type("SECRET");
    assert(phase==WON);
    file(1,"Solo only");
    assert(transfers==n && !memcmp(disk,good,512));
    game_new();
    file(0,"Match loaded");
    assert(!duel_mode && !secret[0] && answer==words[word_id]);
}

/* Recompute the check word so semantic damage reaches validation. */
static void damage(int offset,int value)
{
    unsigned sum;
    memcpy(disk,good,512);
    disk[offset]=value;
    sum=hm_sum(disk);
    disk[510]=sum;
    disk[511]=sum>>8;
    file(0,"No valid save");
    hm_pack(check);
    assert(!memcmp(live,check,512));
}

static void invalid(void)
{
    int c,hit;
    left_in_bag=0;
    game_new();
    hit=answer[0];
    for (c='A';strchr(answer,c);++c) {}
    game_key(c,0);
    type("/ZZZ\r");
    file(1,"Match saved");
    memcpy(good,disk,512);
    game_new();
    type("?");
    hm_pack(live);
    fail_io=1;
    file(1,"Save failed");
    file(0,"No valid save");
    fail_io=0;
    disk[510]^=1;
    file(0,"No valid save");
    damage(0,'X'); damage(2,2); damage(3,0); damage(3,6);
    damage(4,1); damage(5,BANK); damage(6,SETTING); damage(6,LOST);
    damage(7,26); damage(8,1); damage(9,7); damage(10,BANK); damage(11,1);
    damage(12+c-'A',0); damage(12+c-'A',1); damage(12+hit-'A',2);
    damage(38,'?'); damage(39,c); damage(39,hit); damage(40,'X');
    damage(44,BANK); damage(44,good[5]); damage(44,good[45]);
    damage(509,1);
}

int main(void)
{
    matches();
    scores();
    privacy();
    invalid();
    puts("Hangman saves, scores, shuffled bag, errors, duel privacy and rejection passed.");
    return 0;
}
