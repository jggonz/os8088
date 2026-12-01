/* xt.h - Christmas Tree Decorator's shared header (SPEC.md 140,
 * docs/XMASTREE-SPEC.md). Lead-owned: a lane that needs a line here writes a
 * REQUEST in its log. Version constants, the logical room, the band, and the
 * seams every lane's module plugs into. No storage is defined here. */
#ifndef XT_H
#define XT_H

/* ---- version ------------------------------------------------------------ */
#define XT_VER_MAJOR   0
#define XT_VER_MINOR   1
#define XT_ABOUT_VER   "Version 0.1 (skeleton)"

/* ---- the room's logical space (XMASTREE-SPEC: display model) -------------
 * Every placed item, zone, anchor and mask is in these coordinates; a
 * display shows them through the parity-preserving row map. */
#define XT_ROOM_W      448
#define XT_ROOM_H      336
#define XT_ROOM_STRIDE 56       /* bytes a 1bpp/planar row (448 / 8) */

/* ---- the band (apps/breadxt/draw.inc): one 16 KB movable claim ---------- */
#define XT_BAND_PARAS  1024     /* os88_mem_claim_p: 1024 paragraphs = 16 KB */
#define XT_BAND_BYTES  16384

/* The free heap below which the launch is refused with a toast: kern_small's
 * 128KB machine and a crowded heap answer here, not halfway through a load.
 * PLACEHOLDER - XMASTREE-SPEC pins the measured working set. */
#define XT_MIN_FREE_KB 160

/* the outer window's floor (os88_wm_minsize): a CGA desktop window fits */
#define XT_MIN_W       320
#define XT_MIN_H       140

/* EGA colour indices the shell names */
#define XT_C_BLACK     0
#define XT_C_NAVY      1
#define XT_C_GREEN     2
#define XT_C_RED       4
#define XT_C_GOLD      14
#define XT_C_WHITE     15

/* ---- the band core (apps/breadxt/draw.inc, SPEC.md 130.6.2) ------------- */
void bx_setup(unsigned seg, void *band, unsigned cap, unsigned artseg, int bpp);
void bx_setart2(unsigned seg);
int  bx_rows(int x, int y, int w, int h);
void bx_new(int x, int y, int w, int h, int colour);
void bx_fill(int x1, int y1, int x2, int y2, int colour);
int  bx_spr(int x, int y, int id);
int  bx_text(int x, int y, const char *s, int colour, int font);
int  bx_twidth(const char *s, int font);
int  bx_fonth(int font);
unsigned bx_size(int id);
int  bx_out(void);
extern unsigned bx_bseg;        /* the band's claim; os88_onmove keeps it */

/* ---- native bridges (xt_native.inc) ------------------------------------- */
int  xt_data_enter(void);       /* 0 = in SYSTEM/APPDATA, -1 = not reached */
void xt_data_back(void);
int  xt_other_instance(void);   /* 1 = another XMASTREE window is live */
int  xt_decomp(unsigned srcseg, unsigned srcoff, unsigned packed,
               unsigned dstseg, unsigned raw);    /* LZ4 -> dstseg:0; 0 / -1 */
int  xt_ask(const char *message, void *window, int buttons); /* 0 up / -1 */

/* ---- shell state (xt_platform.c) ---------------------------------------- */
extern int xt_readonly;         /* a second instance: no saves */

/* ---- SEAMS: each lane's module defines these; xt_stub.c holds the empty
 * bodies until it does (delete a stub when its module lands). All run on the
 * UI task with the gfx lock held unless noted. --------------------------- */
/* Compose the room into the CURRENT strip (between bx_new and bx_out).
 * (x, y, w, h) is the window's content box in screen pixels. Renderer. */
void xt_room_strip(int x, int y, int w, int h);
/* Input: answer 1 when the state changed and the window is owed a redraw. UI. */
int  xt_ui_key(int ascii, int scan);
int  xt_ui_click(int x, int y);
void xt_ui_mouseup(int x, int y);
/* the 18.2 Hz pulse, after gkm_tick (never draws, never blocks). */
void xt_tick(void);
/* os88_onwake: NO gfx lock; file slots legal (deferred saves). Scene. */
void xt_wake(void);
/* the alert's answer (xt_ask): the button, -1 dismissed. UI. */
void xt_alertdone(int button);

#endif
