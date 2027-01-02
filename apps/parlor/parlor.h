/* Parlor private interface. All board coordinates are logical pixels.
 * The CGA desktop consumes one scanline per pair of logical rows. */
#ifndef PARLOR_H
#define PARLOR_H

extern int ground;
extern char *button1;
extern char *button2;
void game_new(void);
void game_draw(int full);
void game_click(int x, int y);
void game_key(int ascii, int scan);
void game_button(int index);
void game_tick(void);

#if defined(CHECKERS) || defined(STARHOP) || defined(REEFLINE) || defined(HANGMAN) || defined(LEXICAL)
#define PLAY_W 600
#define PLAY_H 304
#else
#define PLAY_W 352
#define PLAY_H 256
#endif

#ifdef PARLOR_HOST
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define os88_strlen strlen
static char *os88_utoa(unsigned n, char *s) { snprintf(s,6,"%u",n); return s; }
static void os88_strcpy(char *d, const char *s, unsigned n)
{ if (n) snprintf(d,n,"%s",s); }
static int rnd(int n) { assert(n>0); return rand()%n; }
static int later(int ticks) { return 0; }
static void cue(int hz) {}
static void line(int row, char *s)
{ assert(row>=0 && row<5 && strlen(s)<=22); }
static void sprite(int id, int x, int y)
{ assert(id>=0 && x>=0 && !(x%8) && x<PLAY_W && y>=0 && !(y%2) && y<PLAY_H); }
static void box(int x, int y, int w, int h, int color)
{ assert(x>=0 && y>=0 && w>0 && h>0 && x+w<=PLAY_W && y+h<=PLAY_H); }
static void label(int x, int y, char *s, int ink, int paper)
{ assert(x>=0 && y>=0 && x+8*strlen(s)<=PLAY_W && y+16<=PLAY_H); }
#else
#include "os88.h"
void line(int row, char *s);
void sprite(int id, int x, int y);
void box(int x, int y, int w, int h, int color);
void label(int x, int y, char *s, int ink, int paper);
void cue(int hz);
int later(int ticks);
int rnd(int n);
#include "desktop.h"
#if defined(CHECKERS) || defined(STARHOP) || defined(REEFLINE) || defined(HANGMAN)
#include "boarddesk.h"
#endif
#endif
#endif
