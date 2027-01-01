#include "parlor.h"

/* Hangman (§153). In a duel the setter's secret stays masked on the
 * stage and the keyboard. Six missed letters complete the puppet. */
#define PER_TOPIC 20
#define LIMIT 12
#define LIVES 6
#define PICK 0
#define SETTING 1
#define WON 2
#define LOST 3

int ground=0;
char *button1="Hint";
char *button2="Duel";

static char *topics[]={
    "Wild West", "Computer room", "On the farm", "Travel", "At sea",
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
static unsigned char keys[26], drawn_keys[26], drawn_letters[LIMIT];
static int drawn_misses, clear_word;
static char *note;
static char life_text[]="Misses 0/6";
static char record[23];
static char letter[2];

static void begin_round(void)
{
    int i;
    if (phase==PICK && guesses) streak=0;
    for (i=0;i<26;++i) keys[i]=0;
    phase=PICK;
    misses=guesses=hint_used=0;
    clear_word=1;
    note="Type or click a letter";
}

/* Draw without replacement. No per-turn scan of the word bank. */
void game_new(void)
{
    int i,n;
    begin_round();
    if (!left_in_bag) {
        for (i=0;i<BANK;++i) bag[i]=i;
        left_in_bag=BANK;
    }
    i=rnd(left_in_bag);
    n=bag[i];
    bag[i]=bag[--left_in_bag];
    answer=words[n];
    topic=topics[n/PER_TOPIC];
    remaining=length=os88_strlen(answer);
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
    if (hits) {
        keys[k]=1;
        remaining-=hits;
        if (!remaining) {
            phase=WON;
            if (wins<9999) ++wins;
            if (streak<9999) ++streak;
            cue(1250);
        } else {
            note=hits==1?"Good guess!":"Several matches!";
            cue(830);
        }
    } else {
        keys[k]=2;
        ++misses;
        if (misses==LIVES) {
            phase=LOST;
            streak=0;
            cue(130);
        } else {
            note=misses==LIVES-1?"Last chance!":"Try another letter";
            cue(270);
        }
    }
}

void game_button(int index)
{
    int i,n;
    if (index==2) {
        if (phase==SETTING) {
            game_new();
            return;
        }
        begin_round();
        phase=SETTING;
        secret[0]=0;
        answer=secret;
        topic="Duel";
        length=remaining=0;
        return;
    }
    if (phase!=PICK) return;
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
    (void)scan;
    if (phase==SETTING) {
        if (ascii==8 && length) {
            secret[--length]=0;
        } else if (ascii>='A' && ascii<='Z' && length<LIMIT) {
            secret[length++]=ascii;
            secret[length]=0;
        } else if (ascii==13 && length>=3) {
            phase=PICK;
            remaining=length;
            clear_word=1;
            note="Pass to the guesser";
        } else if (ascii==27) game_new();
        return;
    }
    if (phase!=PICK) {
        if (ascii==13) game_new();
    } else if (ascii>='A' && ascii<='Z') guess(ascii);
    else if (ascii=='?') game_button(1);
}

void game_click(int x,int y)
{
    if (x>=16 && x<328 && y>=192 && y<248)
        game_key('A'+(x-16)/24+13*((y-192)/28),0);
}

void game_tick(void) {}

/* The post, timber frame and distant mesas are independent of the puzzle. */
static void stage(void)
{
    int i;
    box(0,0,352,112,9);
    box(0,112,352,22,12);
    box(0,134,352,10,6);
    sprite(36,208,62);                    /* mesa */
    sprite(37,8,36);
    sprite(37,208,28);
    sprite(37,280,50);
    sprite(38,8,78);
    sprite(38,304,78);
    sprite(39,272,8);
    for (i=0;i<4;++i) sprite(40,80,20+i*28);
    sprite(35,96,20);
    box(64,6,144,14,0);
    box(66,8,140,10,6);
    box(66,8,140,2,14);
    box(72,12,48,2,14);
    box(136,14,62,2,14);
    box(64,128,48,6,0);
    box(68,128,40,2,14);
    box(48,138,72,2,14);
    box(224,136,88,2,14);
    box(16,146,320,38,6);
    box(18,148,316,34,14);
    box(20,150,312,30,15);
}

/* No full scene repaint for an input. A missed guess adds exactly one
 * stamp. The rope and sky are restored only when the puppet is retired. */
static void puppet(int full)
{
    static int x[6]={152,168,152,184,160,176};
    static int y[6]={32,64,64,64,88,88};
    if (full || drawn_misses>misses) {
        if (!full) box(152,32,48,78,9);
        sprite(41,168,20);
        drawn_misses=0;
    }
    while (drawn_misses<misses) {
        sprite(29+drawn_misses,x[drawn_misses],y[drawn_misses]);
        ++drawn_misses;
    }
}

static void puzzle(int full)
{
    int i,x,n,value;
    n=phase==SETTING ? LIMIT : length;
    if (full || clear_word) {
        if (!full) box(20,150,312,30,15);
        for (i=0;i<n;++i) drawn_letters[i]=255;
        clear_word=0;
    }
    x=(180-12*n)&~7;
    for (i=0;i<n;++i,x+=24) {
        if (phase==SETTING) value=i<length?'*':0;
        else value=(phase==LOST || keys[answer[i]-'A'])?answer[i]:0;
        if (value!=drawn_letters[i]) {
            if (drawn_letters[i]==255) box(x,172,16,2,0);
            if (!value && drawn_letters[i]!=255) box(x,154,16,16,15);
            if (value=='*') box(x+4,158,8,8,0);
            else if (value) sprite(value-'A',x,154);
            drawn_letters[i]=value;
        }
    }
}

static void keyboard(int full)
{
    int i,x,y,k;
    for (i=0;i<26;++i) {
        k=keys[i];
        if (!full && drawn_keys[i]==k) continue;
        x=16+(i%13)*24;
        y=192+(i/13)*28;
        sprite(26+k,x,y);
        letter[0]='A'+i;
        label(x+8,y+8,letter,k?15:0,k?(k==1?2:4):15);
        drawn_keys[i]=k;
    }
}

void game_draw(int full)
{
    int pos;
    if (full) stage();
    puppet(full);
    puzzle(full);
    keyboard(full);
    if (phase==SETTING) {
        line(0,"Duel - set a word");
        line(1,"Type 3 to 12 letters");
        line(2,"Backspace erases");
        line(3,"Enter starts play");
        line(4,"Duel returns to solo");
        return;
    }
    life_text[7]='0'+misses;
    os88_strcpy(record,"Won ",sizeof(record));
    os88_utoa(wins,record+4);
    pos=os88_strlen(record);
    os88_strcpy(record+pos,"  Streak ",sizeof(record)-pos);
    os88_utoa(streak,record+pos+9);
    line(0,topic);
    line(1,life_text);
    line(2,record);
    if (phase==PICK) {
        line(3,note);
        line(4,hint_used?"Hint used":"One free hint (?)");
    } else {
        line(3,phase==WON?"You saved the sheriff!":"Word revealed");
        line(4,"Enter plays again");
    }
}
