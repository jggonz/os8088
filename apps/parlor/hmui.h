/* Hangman (§155.5). The landscape is static. Cache the state visible in
 * every key and slot, so a correct guess touches only that key and its
 * occurrences. The scene painter adds one small patch for a miss. */
#include "hmfile.h"
#include "hmscene.h"
static int help_open;
static char *seating[]={"Play a friend","Return to solo"};
#define RAIL_MODE duel_mode
#include "rail.h"

void hm_tint(int k,int bright,int paper);

static void hm_letter(int c,int x,int y,int paper)
{
    hm_tint(c-'A',paper!=7 && paper!=14,paper);
    sprite(-1,x,y);
}

static void hm_keyboard(int full)
{
    static unsigned char drawn[26];
    static int paper[]={7,3,4,14};
    int i,x,y,k,state;
    x=16;
    y=182;
    for (i=0;i<26;++i) {
        if (i==10) { x=32; y=214; }
        if (i==19) { x=72; y=246; }
        k=layout[i]-'A';
        state=keys[k];
        if (!state && k==selection && phase==PICK && !solving) state=3;
        if (full || drawn[k]!=state) {
            drawn[k]=state;
            sprite(29+state,x,y);
            hm_letter(layout[i],x+8,y+6,paper[state]);
        }
        x+=40;
    }
}

static void hm_word(int full)
{
    static char *heading;
    static unsigned char letters[LIMIT];
    static int count;
    int i,c,x,n,w;
    char *s;
    s=phase==SETTING ? "SECRET WORD" : (solving ? "YOUR SOLUTION" : topic);
    if (full || heading!=s) {
        heading=s;
        if (!full) box(8,130,408,16,0);
        w=os88_strlen(s)*4;
        rail_text(212-w,130,s,14,0);
        box(24,138,176-w,2,14);
        box(224+w,138,176-w,2,14);
    }
    n=phase==SETTING ? LIMIT : length;
    if (full || count!=n) {
        if (!full) box(8,148,408,28,0);
        count=n;
        full=1;
    }
    w=n<=8 ? 48 : 32;
    x=208-(n*w)/2+w/2-8;
    for (i=0;i<n;++i) {
        c=0;
        if (phase==SETTING) {
            if (i<length) c='*';
        } else if (solving) {
            if (i<entry_len) c=entry[i];
        } else if (phase==LOST || keys[answer[i]-'A']) c=answer[i];
        if (full) box(x-4,170,24,2,14);
        if (full || letters[i]!=c) {
            letters[i]=c;
            if (c=='*') rail_text(x+4,150,"*",15,0);
            else if (c) hm_letter(c,x,150,0);
            else if (!full) box(x,150,16,16,0);
        }
        x+=w;
    }
}

static void hm_score(int full)
{
    static int last,points,shown;
    static char round[]="ROUND 1 OF 5";
    static char tries[]="6 tries left";
    static char digits[8],errors_seen[LIVES];
    int i,x;
    if (full) {
        box(424,0,176,288,0);
        rail_frame(424,0,176,288);
        box(432,12,24,2,14);
        box(568,12,24,2,14);
        box(428,20,168,2,14);
        sprite(0,440,22);
        rail_text(496,28,"George",15,0);
        box(432,50,160,2,14);
        rail_text(440,54,"Score",15,0);
        box(428,72,168,2,14);
        rail_text(488,74,"MISSES",14,0);
        box(432,82,48,2,14);
        box(544,82,48,2,14);
        box(428,144,168,2,14);
        rail_frame(430,152,164,64);
        sprite(1,448,178);
        sprite(2,552,178);
    }
    if (full || last!=round_no) {
        round[6]='0'+round_no;
        rail_text(464,4,duel_mode ? " LOCAL DUEL " : round,14,0);
        last=round_no;
    }
    if (full || points!=score) {
        points=score;
        os88_utoa(score,digits);
        if (!full) box(560,54,24,16,0);
        rail_text(584-8*os88_strlen(digits),54,digits,15,0);
    }
    /* Four large keys fit. Switch to a tighter row for the last two
     * attempts. A change of layout invalidates every previous key. */
    if (!full && (shown>4)!=(misses>4)) {
        box(432,92,160,28,0);
        full=1;
    }
    for (i=0;i<LIVES;++i) {
        if (!full && errors_seen[i]==errors[i]) continue;
        errors_seen[i]=errors[i];
        if (i>=misses) {
            if (!full && i<shown) {
                if (misses>4) box(446+i*24,94,22,22,0);
                else box(440+i*40,92,32,28,0);
            }
            continue;
        }
        if (misses<=4) {
            x=448+i*40;
            sprite(31,x-8,92);
        } else {
            x=448+i*24;
            box(x-2,94,22,22,mono ? 15 : 12);
            box(x,96,18,20,4);
        }
        if (errors[i]=='?') rail_text(x+4,98,"?",15,4);
        else hm_letter(errors[i],x,98,4);
    }
    if (full || shown!=misses) {
        shown=misses;
        tries[0]='0'+LIVES-misses;
        rail_text(464,122,misses==5 ? " 1 try left " : tries,15,0);
    }
}

static int hm_preview(int full)
{
    static char *last;
    static int pick,caption;
    int action,c;
    char *s;
    action=0;
    c=selection+'A';
    s="YOUR GUESS";
    if (phase==SETTING || solving) {
        action=solving ? 4 : 3;
        s=solving ? "TYPE THE WORD" : "TYPE 3-12 LETTERS";
        c=0;
    } else if (phase!=PICK) {
        action=round_no==ROUNDS ? 2 : 1;
        s=phase==WON ? "WORD SOLVED" : "WORD REVEALED";
        c=0;
    }
    if (note) s=note;
    if (full || last!=s) {
        last=s;
        if (!full) box(434,156,156,16,0);
        rail_text(512-4*os88_strlen(s),156,s,14,0);
    }
    /* Solve and a result share an empty selector but different prompts. */
    if (full || pick!=c || caption!=action) {
        caption=action;
        if (c && !pick && !full) {
            box(448,176,128,32,0);
            sprite(1,448,178);
            sprite(2,552,178);
        }
        pick=c;
        if (c) {
            sprite(32,496,178);
            hm_letter(c,504,184,14);
        } else {
            box(448,176,128,32,0);
            s=action==1 ? "Next round" :
              (action==2 ? "New match" : "Enter to submit");
            rail_text(512-os88_strlen(s)*4,184,s,15,0);
        }
    }
    return action;
}

static void hm_help(void)
{
    static char *lines[]={
        "HANGMAN             Five words",
        "Solve before six misses complete the figure.",
        "Type or click a key. Repeated guesses are free.",
        "Left / Right    Choose a letter",
        "Enter           Guess or start the next round",
        "?   Hint reveals a letter once per word",
        "/   Solve the whole word, then press Enter",
        "A wrong solution costs one try. Esc cancels.",
        "Score 60 per word plus 10 per unused try.",
        "F5  Duel   Set a hidden word for a friend.",
        "F2  New solo match     F3  Save     F4  Load",
        "Only solo matches are saved, between guesses.",
        "F1 or click to return"
    };
    int i;
    box(0,0,424,288,0);
    rail_frame(0,0,424,288);
    for (i=0;i<13;++i)
        rail_text(20,14+20*i,lines[i],i==0 || i==12 ? 14 : 15,0);
}

void game_draw(int full)
{
    static int previous;
    if (previous!=duel_mode) full=1;
    previous=duel_mode;
    if (help_open) {
        if (full) hm_help();
    } else {
        if (full) {
            box(0,0,424,288,0);
            rail_frame(0,0,424,288);
            box(4,128,416,2,14);
        }
        hm_scene(full);
        hm_word(full);
        hm_keyboard(full);
    }
    hm_score(full);
    rail_controls(full,hm_preview(full));
}

static void board_key(int ascii,int scan)
{
    if (scan==59 || help_open) {
        help_open=!help_open;
        board_redraw=1;
    } else if (scan==60) game_new();
    else if (scan==61 || scan==62) note=hm_file(scan==61);
    else game_key(ascii,scan);
}

static void board_click(int x,int y)
{
    int id;
    static int chars[]={0,13,'?','/',0,0,0,0,0};
    id=board_hit(x,y);
    if (id || help_open) board_key(chars[id],id>=4 ? 55+id : 0);
    else if (x<424) game_click(x,y);
    else if (y>=176 && y<212 && x>=436 && x<588) {
        if (x<480) board_key(0,75);
        else if (x>=544) board_key(0,77);
        else board_key(13,0);
    }
}

static void board_tick(void) {}
