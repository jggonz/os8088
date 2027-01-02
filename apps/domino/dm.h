/* dm.h - Cuban Dominoes (SPEC.md 153): what its files share. */
#ifndef DM_H
#define DM_H

typedef unsigned short word;    /* 16 bits here and in hosttest/ */

#define NTILES  55
#define HANDSZ  10
#define NONE    255
#define DECK    40              /* tiles dealt, so the longest line */
#define CHMID   40              /* the opener's place in the chain arrays */
#define CHMAX   80

/* ---- the match (dm_rules.c) ------------------------------------------- */
#define P_IDLE  0               /* no match */
#define P_PLAY  1
#define P_HAND  2               /* a hand is over, its score counted */
#define P_MATCH 3               /* ...and with it the match */

#define H_OUT   0               /* how a hand ended: a seat went out */
#define H_BLOCK 1               /* tranque */
#define H_TIE   2               /* tranque, and nobody scores */

#define L_FRIENDLY 0
#define L_SHARP    1

/* One match, all bytes and words, so a save is a copy. Order is the save
 * file's: change SAVE_VER with it. */
struct match {
    unsigned char phase;
    unsigned char turn;
    unsigned char opener;       /* who opened this hand */
    unsigned char level;
    unsigned char winner;       /* the seat that won the last hand, NONE a tie */
    unsigned char how;          /* H_* */
    unsigned char passes;       /* in a row */
    unsigned char target;       /* 100, 150 or 200 */
    unsigned char hand[4 * HANDSZ];     /* tiles, NONE where one was played */
    unsigned char left[4];      /* tiles a seat still holds */
    unsigned char lacks[4 * 10];        /* a seat passed on this number */
    unsigned char tile[CHMAX];  /* the line: chlo..chhi are in use */
    unsigned char flip[CHMAX];  /* 1: the tile's larger number faces chhi */
    unsigned char by[CHMAX];    /* who laid it */
    unsigned char chlo, chhi;   /* chlo > chhi: the table is empty */
    unsigned char end[2];       /* the open numbers, at chlo and at chhi */
    word score[2];          /* seats 0 and 2, seats 1 and 3 */
    word points;            /* what the last hand scored */
    word plays;             /* plays and passes since the match began */
    word hands;             /* hands dealt */
    word ra, rb;            /* the generator */
};
extern struct match m;
extern unsigned char tlo[NTILES], thi[NTILES];  /* a tile's numbers */

void rules_init(void);
void match_new(word sa, word sb, int target, int level);
void hand_deal(void);
int  tile_fits(int tile, int end);      /* end 0 (chlo) or 1 (chhi) */
int  can_play(int seat);
int  play(int seat, int slot, int end);         /* 0 done, -1 not legal */
void pass(int seat);
void ai_choose(int seat);               /* -> ai_slot, ai_end */
extern int ai_slot, ai_end;
int  pips_left(int seat);
word match_check(void);
int  match_ok(void);                    /* a saved match makes sense */

/* ---- the art part's directory, in words (SPEC.md 153.3) ---------------- */
#define DL_MAGIC 0
#define DL_W     1              /* the screen, in bytes across and rows */
#define DL_H     2
#define DL_PL    3              /* planes: 4 or 1 */
#define DL_FH    4              /* the font's rows */
#define DL_CH    5              /* a track cell: 3 bytes by this */
#define DL_HH    6              /* half a hand tile: 4 bytes by this */
#define DL_COLS  7              /* the track's cells a row */
#define DL_X0    8              /* ...its first byte column and first row */
#define DL_Y0    9
#define DL_SCH   10             /* the street picture's rows */
#define DL_BANDY 11             /* the table's edge, with the names on it */
#define DL_BANDH 12
#define DL_HANDX 13
#define DL_HANDY 14
#define DL_MARKY 15             /* "this one fits" under a tile */
#define DL_MARKH 16
#define DL_STATY 17
#define DL_STATH 18
#define DL_BACKH 19             /* a rival's tile: 2 bytes by this */
#define DL_RAILH 20
#define DL_RX    21             /* racks: right, partner, left (by view seat - 1) */
#define DL_CUPX  24
#define DL_CUPY  25
#define DL_CUPW  26
#define DL_CUPH  27
#define DL_CIGX  28
#define DL_CIGY  29
#define DL_CIGW  30
#define DL_CIGH  31
#define DO_SCENE 32             /* offsets in the part */
#define DO_HALF  33             /* board halves: L, R, T, B by 10 numbers */
#define DO_HAND  34             /* hand halves: T, B by 10 */
#define DO_BACK  35
#define DO_ARROW 36             /* towards right, down, left, up; white, gold */
#define DO_CUP   37
#define DO_CIG   38
#define DO_FONT  39
#define DO_PAL   40
#define DL_ROWS  41             /* rows of text the title's menu starts at */
#define DL_N     42

/* palette slots */
#define C_BLACK 0
#define C_FELT  1
#define C_IVORY 2
#define C_TAN   3
#define C_GOLD  4
#define C_WHITE 5
#define C_WOOD  6
#define C_NAVY  7

/* characters the font adds */
#define CH_IEXCL "\x7f"
#define CH_NTIL  "\x80"
#define CH_LEFT  "\x81"
#define CH_RIGHT "\x82"
#define CH_UP    "\x83"
#define CH_DOWN  "\x84"

/* ---- the cable (dm_link.c) --------------------------------------------- */
#define PL_DESK  0
#define PL_TITLE 1
#define PL_TABLE 2

#define LS_OFF   0
#define LS_SEEK  1              /* the port is being searched for a peer */
#define LS_UP    2
#define LS_LOST  3              /* a peer was there and has gone quiet */

#define PORT_ROOM 3             /* link_open's: a WireGames room, over the network (153.8) */

extern int link_room;           /* 0 the cable, else the seat in the room + 1 */
extern int link_state, link_host, link_place, link_peer;  /* peer's PL_* */
extern int link_match;          /* the match on the table is a cable one */
extern int link_bad;            /* 1 the tables disagreed, 2 the peer restarted */
extern int link_seating;        /* 0 partners, 1 rivals */
extern int link_target, link_level;     /* a START's */
extern int link_begin;          /* a START arrived: the UI begins that match */
void link_open(int port);
void link_close(void);
void link_poll(void);
void link_start(word sa, word sb);
void link_played(word index, int tile, int end);
int  link_clear(void);          /* the peer has my last play */
int  link_take(void);           /* the peer's play for m.plays: 1, in link_tile/end */
extern int link_tile, link_end;
extern word link_sa, link_sb;
#endif
