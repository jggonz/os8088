#define HANGMAN
#include "parlor.h"

/* Hangman (§155.5). In a duel the setter's secret stays masked on the
 * stage and the keyboard. Six missed letters complete the puppet. */
#define PER_TOPIC 20
#define LIMIT 12
#define LIVES 6
#define PICK 0
#define SETTING 1
#define WON 2
#define LOST 3
#define ROUNDS 5

static char *topics[]={
    "Wild West", "Retro Tech", "On the farm", "Travel", "At sea",
    "Music", "Outdoors", "Animals", "Fruit", "Workshop",
    "Kitchen", "Sports"
};

/* The same-size groups let a single shuffled bag give both word and clue. */
static char *words[]={
    "SHERIFF","CANYON","COWBOY","COWGIRL","HORSESHOE",
    "BANDANA","CACTUS","SADDLE","SALOON","WAGON",
    "RANCH","STAGECOACH","PRAIRIE","LASSO","TUMBLEWEED",
    "GOLD","MINER","RODEO","SPURS","OUTLAW",

    "PIXEL","FLOPPY","DISK","MONITOR","KEYBOARD",
    "TRACKBALL","MEMORY","TERMINAL","SOFTWARE","PRINTER",
    "MOUSE","PROCESSOR","CURSOR","BASIC","MODEM",
    "JOYSTICK","SPRITE","CARTRIDGE","ASSEMBLY","PROGRAM",

    "BARN","TRACTOR","PUMPKIN","CHICKEN","GOAT",
    "CORN","WHEAT","ORCHARD","MEADOW","SHEEP",
    "ROOSTER","DUCK","PITCHFORK","HARVEST","TURKEY",
    "SCARECROW","DONKEY","LAMB","CALF","PASTURE",

    "TRAIN","AIRPLANE","BALLOON","PASSPORT","SUITCASE",
    "RAILROAD","AIRPORT","BICYCLE","COMPASS","FERRY",
    "TICKET","HOTEL","POSTCARD","STATION","TUNNEL",
    "HARBOR","BACKPACK","JOURNEY","VOYAGE","SUBWAY",

    "ANCHOR","OCTOPUS","HORIZON","TREASURE","PIRATE",
    "LIGHTHOUSE","ISLAND","CORAL","SAILBOAT","SHELL",
    "CAPTAIN","DOLPHIN","JELLYFISH","LOBSTER","SUBMARINE",
    "WHALE","REEF","TIDE","SEAGULL","SHARK",

    "PIANO","GUITAR","TRUMPET","VIOLIN","CELLO",
    "DRUM","FLUTE","HARMONICA","SAXOPHONE","BANJO",
    "ORCHESTRA","MELODY","RHYTHM","SINGER","CHORUS",
    "CONCERT","OPERA","CLARINET","TROMBONE","CYMBAL",

    "MOUNTAIN","SUNRISE","FOREST","DESERT","THUNDER",
    "WATERFALL","RIVER","JUNGLE","CAVE","PINE",
    "VOLCANO","RAINBOW","GLACIER","BLIZZARD","VALLEY",
    "LIGHTNING","SUNFLOWER","CAMPFIRE","BREEZE","WILLOW",

    "ZEBRA","GIRAFFE","RHINO","TIGER","RABBIT",
    "LEOPARD","WOMBAT","PENGUIN","KANGAROO","PANDA",
    "ELEPHANT","RACCOON","EAGLE","FALCON","SQUIRREL",
    "BUTTERFLY","BEETLE","LIZARD","KOALA","OTTER",

    "CHERRY","BANANA","MANGO","PAPAYA","PEACH",
    "APRICOT","AVOCADO","GRAPE","APPLE","MELON",
    "ORANGE","COCONUT","BERRY","PLUM","LEMON",
    "PINEAPPLE","KIWI","PEAR","LIME","NECTARINE",

    "HAMMER","WRENCH","SCREWDRIVER","BENCH","NAIL",
    "SAWDUST","CHISEL","LADDER","PLANK","PLYWOOD",
    "DRILL","PAINT","CLAMP","WIRE","BOLT",
    "RULER","SANDPAPER","PLIERS","TOOLBOX","MALLET",

    "FORK","SPOON","LADLE","MIXER","OVEN",
    "KETTLE","PLATE","BOWL","PANCAKE","WAFFLE",
    "SPATULA","SAUCEPAN","COFFEE","HONEY","COOKIE",
    "PIZZA","POTATO","BREAD","CHEESE","SANDWICH",

    "BASEBALL","SOCCER","CRICKET","BASKETBALL","GOLF",
    "TENNIS","HOCKEY","ARCHERY","RUGBY","CYCLING",
    "SWIMMING","SKIING","SURFING","SKATING","BOWLING",
    "DIVING","VOLLEYBALL","MARATHON","FENCING","BOXING"
};
#define BANK (sizeof(words)/sizeof(words[0]))

static unsigned char bag[BANK];
static int left_in_bag;
static char secret[LIMIT+1];
static char *answer,*topic;
static int phase, length, remaining, misses, guesses, hint_used;
static unsigned wins, streak;
static unsigned char keys[26];
static int round_no, score, word_id, selection, duel_mode, solving, entry_len;
static char entry[LIMIT+1], errors[LIVES];
static char *note;
static char layout[]="QWERTYUIOPASDFGHJKLZXCVBNM";

static void begin_round(void)
{
    int i;
    if (phase==PICK && guesses) streak=0;
    for (i=0;i<26;++i) keys[i]=0;
    for (i=0;i<LIVES;++i) errors[i]=0;
    for (i=0;i<=LIMIT;++i) secret[i]=entry[i]=0;
    misses=guesses=hint_used=solving=entry_len=0;
    selection='Y'-'A';
    note=0;
    if (duel_mode) {
        score=0;
        phase=SETTING;
        topic="Duel";
        answer=secret;
        length=remaining=0;
        return;
    }
    phase=PICK;
    i=rnd(left_in_bag);
    word_id=bag[i];
    bag[i]=bag[--left_in_bag];
    answer=words[word_id];
    topic=topics[word_id/PER_TOPIC];
    remaining=length=os88_strlen(answer);
}

/* Keep drawing from the same bag across matches. After early restarts
 * make sure there are five distinct words left before a match starts. */
void game_new(void)
{
    int i;
    if (left_in_bag<ROUNDS) {
        for (i=0;i<(int)BANK;++i) bag[i]=i;
        left_in_bag=BANK;
    }
    round_no=1;
    score=duel_mode=0;
    begin_round();
}

static void solved(void)
{
    phase=WON;
    score+=60+10*(LIVES-misses);
    if (wins<9999) ++wins;
    if (streak<9999) ++streak;
    cue(1250);
}

static void miss(int c)
{
    errors[misses++]=c;
    if (misses==LIVES) {
        phase=LOST;
        streak=0;
        cue(130);
    } else {
        if (misses==LIVES-1) note="Last chance!";
        cue(270);
    }
}

static void guess(int c)
{
    int i,hits,k;
    k=c-'A';
    if (keys[k]) {
        note="Already guessed";
        return;
    }
    hits=0;
    for (i=0;i<length;++i) if (answer[i]==c) ++hits;
    ++guesses;
    if (!hits) {
        keys[k]=2;
        miss(c);
        return;
    }
    keys[k]=1;
    remaining-=hits;
    if (!remaining) solved();
    else cue(830);
}

/* A successful solution fills the same key states as individual guesses.
 * A failed one has its own entry in the miss list and marks no keys. */
static void submit(void)
{
    int i,k;
    if (!entry_len) {
        note="Enter a word";
        return;
    }
    for (i=0;i<length && answer[i]==entry[i];++i) {}
    solving=0;
    entry[0]=0;
    if (i==length && entry_len==length) {
        for (i=0;i<length;++i) {
            k=answer[i]-'A';
            if (!keys[k]) ++guesses;
            keys[k]=1;
        }
        remaining=0;
        solved();
    } else {
        ++guesses;
        miss('?');
    }
    entry_len=0;
}

void game_button(int index)
{
    int i,n;
    note=0;
    if (index==2) {
        if (duel_mode) game_new();
        else {
            duel_mode=1;
            round_no=1;
            begin_round();
        }
        return;
    }
    if (phase!=PICK) return;
    if (index==3) {
        solving=!solving;
        entry_len=0;
        entry[0]=0;
        return;
    }
    if (solving) return;
    if (hint_used) {
        note="Hint already used";
        return;
    }
    n=rnd(remaining);
    for (i=0;i<length;++i) {
        if (!keys[answer[i]-'A'] && !n--) {
            hint_used=1;
            guess(answer[i]);
            return;
        }
    }
}

void game_key(int ascii,int scan)
{
    note=0;
    if (scan==63) game_button(2);
    else if (phase==SETTING) {
        /* Do not move the selector or mark keys while the setter types. */
        if (ascii==8 && length) secret[--length]=0;
        else if (ascii>='A' && ascii<='Z' && length<LIMIT) {
            secret[length++]=ascii;
            secret[length]=0;
        } else if (ascii==13) {
            if (length<3) note="Use 3-12 letters";
            else {
                phase=PICK;
                remaining=length;
                note="Pass to guesser";
            }
        } else if (ascii==27) game_new();
    } else if (phase!=PICK) {
        if (ascii!=13) return;
        if (duel_mode) begin_round();
        else if (round_no==ROUNDS) game_new();
        else {
            ++round_no;
            begin_round();
        }
    } else if (ascii=='/') game_button(3);
    else if (solving) {
        if (ascii==27) game_button(3);
        else if (ascii==8 && entry_len) entry[--entry_len]=0;
        else if (ascii>='A' && ascii<='Z' && entry_len<LIMIT) {
            entry[entry_len++]=ascii;
            entry[entry_len]=0;
        } else if (ascii==13) submit();
    } else if (ascii>='A' && ascii<='Z') guess(ascii);
    else if (ascii=='?') game_button(1);
    else if (scan==75) selection=selection ? selection-1 : 25;
    else if (scan==77) selection=selection==25 ? 0 : selection+1;
    else if (ascii==13) guess('A'+selection);
}

void game_click(int x,int y)
{
    int first,count;
    y-=182;
    if (y<0 || y>=92 || (y&31)>=28) return;
    if (y<32) {
        first=0; count=10; x-=16;
    } else if (y<64) {
        first=10; count=9; x-=32;
    } else {
        first=19; count=7; x-=72;
    }
    if (x>=0 && x<count*40 && x%40<32) game_key(layout[first+x/40],0);
}

void game_tick(void) {}

#ifndef PARLOR_HOST
#include "hmui.h"
#else
void game_draw(int full) { (void)full; }
#endif
