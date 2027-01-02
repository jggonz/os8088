/* Exercise the shipping record with a mock one-sector disk. */
#include "../../apps/parlor/parlor.h"
static int sounds,timers;
static void sound(int hz) { assert(hz); ++sounds; }
#define cue sound
#define later(t) ((t) && timers)
#include "../../apps/parlor/reefline.c"
#include "../../apps/parlor/rffile.h"

static unsigned char disk[512],good[512],before[AREA],saved[512],live[512];
static int transfers,fail_io;

int rf_transfer(int save,unsigned char *sector)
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
    int previous=sounds;
    char *s=rf_file(save);
    assert(!strcmp(s,expected) && strlen(s)<=18);
    assert(previous==sounds);
}

static void play(char *s)
{
    while (*s) {
        assert(!falling && !result);
        game_key(*s++,0);
    }
}

static void roundtrip(void)
{
    int p,turn=who;
    static unsigned char levels[COLS];
    memcpy(before,sea,AREA);
    memcpy(levels,floor_at,COLS);
    file(1,"Match saved");
    game_key('M',0);
    game_draw(0);
    file(0,"Match loaded");
    assert(!falling && !full_column && who==turn);
    assert(local==disk[3] && wins[SHELL]==disk[4] && wins[PEARL]==disk[5]);
    assert(moves==disk[6] && column==disk[7] && result==disk[8]);
    assert(!memcmp(sea,before,AREA) && !memcmp(floor_at,levels,COLS));
    assert(!memcmp(history,disk+9,moves));
    for (p=TOP;p<FLOOR+COLS;++p)
        assert((sea[p]!=0)==(dirty_cell[p]!=0));
    game_draw(0);
}

static void matches(void)
{
    local=1;
    game_new();
    roundtrip();
    play("112");
    game_key(0,77);
    roundtrip();
    assert(column==2 && who==PEARL);
    play("2334");
    assert(result==SHELL && wins[SHELL]==1);
    roundtrip();
    game_key(13,0);
    play("17273717"); /* Gold vertical. */
    assert(result==PEARL && wins[PEARL]==1);
    roundtrip();
    game_key(13,0);
    play("12234334464");
    game_key(13,0);
    play("76654554424");
    roundtrip();
    assert(wins[SHELL]==3 && wins[PEARL]==1 && result==SHELL);
    game_key('U',0);
    assert(!result && moves==10 && wins[SHELL]==2 && who==SHELL);
    game_key('4',0);
    game_key(13,0);
    assert(!wins[SHELL] && !wins[PEARL] && !moves);
    play("257771314744647214154617633623313656555222");
    assert(result==DRAW && moves==42);
    roundtrip();
    game_key('U',0);
    assert(!result && who==PEARL && moves==41 && !wins[PEARL]);
    game_new();
    play("237663541377752246443146241622557313515761");
    assert(result==PEARL && moves==42);   /* Last hole wins over a draw. */
    roundtrip();
    game_key(13,0);
    play("7677317536452224316741666725444332235");
    assert(result==SHELL);                /* Two highlighted axes. */
    roundtrip();
}

static void solo(void)
{
    int n;
    local=0;
    game_new();
    timers=1;
    game_key('4',0);
    assert(falling);
    n=transfers;
    file(1,"Disk falling");
    file(0,"Disk falling");
    assert(transfers==n && falling);
    timers=0;
    game_tick();
    assert(!falling && moves==2);
    roundtrip();
    game_key('U',0);
    assert(!moves && who==SHELL);
}

/* Recompute the check word so malformed records reach replay. */
static void reject(void)
{
    unsigned sum=rf_sum(disk);
    disk[510]=sum;
    disk[511]=sum>>8;
    file(0,"No valid save");
    rf_pack(saved);
    assert(!memcmp(saved,live,512) && !memcmp(before,sea,AREA) && !nspots);
    memcpy(disk,good,512);
}

static void damage(int offset,int value)
{
    disk[offset]=value;
    reject();
}

static void invalid(void)
{
    local=1;
    game_new();
    play("1212121");
    game_draw(0);
    file(1,"Match saved");
    memcpy(good,disk,512);
    game_key('M',0);
    play("56");
    game_draw(0);
    rf_pack(live);
    memcpy(before,sea,AREA);
    fail_io=1;
    file(1,"Save failed");
    file(0,"No valid save");
    fail_io=0;
    disk[510]^=1;
    file(0,"No valid save");
    damage(0,'X'); damage(2,2); damage(3,2);
    damage(4,0); damage(4,4); damage(5,3);
    damage(6,43); damage(7,7); damage(8,DRAW);
    damage(8,0); damage(9,7); damage(509,1);
    damage(6,8);                    /* Drop after a win. */
    disk[8]=0;
    memset(disk+9,0,7);
    reject();                       /* Seventh disk in one column. */
    disk[3]=disk[8]=0;
    damage(15,4);                   /* Missing computer reply. */
}

int main(void)
{
    matches();
    solo();
    invalid();
    puts("Reef Line saves, scores, highlighted wins, draw, undo and rejection passed.");
    return 0;
}
