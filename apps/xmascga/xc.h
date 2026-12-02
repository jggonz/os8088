/* xc.h - XMASCGA, the colour-CGA screen of Christmas Tree Decorator
 * (XMASTREE-SPEC 14). One package of its own, built from the windowed app's
 * scene, history, codec, save transport, pack reader and audio sources
 * (#include, never a copy) plus the 2bpp compositor and the 320 x 200
 * interface here. Prefix xc_ (C), ovl_xc_ (the overlay), _xc_ (asm). */
#ifndef XC_H_INCLUDED
#define XC_H_INCLUDED

/* The free heap below which the launch is refused (os88_mem_total_kb, from
 * the first wake): frame 16 KB + room 24 KB + tree 14 KB + XTDEC4 28 KB +
 * a load's record 26 KB + a picker's preview 16 KB, with room to spare.
 * kern_small's 128 KB machine answers here (XMASTREE-SPEC 1.2, 14.1). */
#define XC_MIN_FREE_KB 140

/* ---- the screen ---------------------------------------------------------- */
#define XC_W         320
#define XC_H         200
#define XC_STRIDE    80
#define XC_PIC_BYTES 16000u     /* a 320 x 200 2bpp picture */
#define XC_PIC_PARAS 1000
/* the frame's claim also holds the pack reader's 512-byte BAND (xt_band:
 * the header sector it reads), at a 512-byte boundary past the picture */
#define XC_BAND_PARA   1024
#define XC_FRAME_PARAS (XC_BAND_PARA + 32)
/* palette 0, high intensity (XMASTREE-SPEC 14.1) */
#define XC_BLACK     0
#define XC_GREEN     1
#define XC_RED       2
#define XC_YELLOW    3

/* logical (448 x 336) -> screen (320 x 200): x * 5 / 7, y * 25 / 42, floored
 * for any sign (the offsets keep the dividend positive) */
#define XC_SX(lx)    ((((lx) + 448) * 5) / 7 - 320)
#define XC_SY(ly)    ((((ly) + 336) * 25) / 42 - 200)

/* ---- parts (xmascga.asm's table) ---------------------------------------- */
#define XC_P_SOUND   0          /* XTSOUND.BIN, eager: the music banks (256..) */
#define XC_P_DEC4    2          /* XTDEC4.BIN, lazy: every decoration at depth 2 */

/* ---- the strip (14.3): the bottom 64 rows when it is up ------------------ */
#define XC_STRIP_Y   136
#define XC_TAB_Y     136
#define XC_CELL_Y    144
#define XC_CELL_W    40
#define XC_CELL_H    24
#define XC_STAT_Y    192
#define XC_CELLS     16         /* 8 x 2 a page */

/* ---- screens ------------------------------------------------------------- */
#define XC_S_WELCOME  0
#define XC_S_ROOMS    1
#define XC_S_TREES    2
#define XC_S_EDIT     3
#define XC_S_CELEB    4
#define XC_S_SLOTS    5
#define XC_S_SETTINGS 6
#define XC_S_HELP     7
#define XC_S_ASK      8

/* strip tabs */
#define XC_T_TREE    0
#define XC_T_ROOM    1
#define XC_T_LIGHTS  2
#define XC_T_SCENE   3
#define XC_T_MUSIC   4
#define XC_T_MENU    5
#define XC_NTABS     6

/* ---- asm (xc_draw.inc, xc_native.inc) ------------------------------------ */
extern unsigned xc_fseg, xc_vseg;
extern int xc_cx1, xc_cy1, xc_cx2, xc_cy2;
unsigned xc_ds(void);
void xc_clip(int x1, int y1, int x2, int y2);
void xc_copy(unsigned seg, int bx1, int y1, int bx2, int y2);
void xc_commit(int bx1, int y1, int bx2, int y2);
void xc_fill(int x1, int y1, int x2, int y2, int colour);
void xc_hline(int x1, int x2, int y, int colour, int dash);
void xc_vline(int x, int y1, int y2, int colour, int dash);
void xc_dot(int x, int y, int colour);
void xc_spr(unsigned seg, unsigned off, int sx, int sy);
void xc_text(int x, int y, const char *s, int ink, int paper);
void xc_half(unsigned seg, unsigned off, int bx, int y);
void xc_grab(void *buf, int bx, int y, int nb, int nr, int back);
int  xc_font_copy(void);
void xc_palette(void);
int  xc_muldiv(int a, int b, int c);
int  xc_shift(void);            /* BIOS shift state: bit0/1 Shift, bit2 Ctrl */
int  xt_pkg_start(const char *name, const void *doc);   /* xt_cgaswap.inc */

/* ---- xc_view.c ----------------------------------------------------------- */
extern int xc_screen, xc_strip, xc_tab;
extern int xc_px, xc_py, xc_pon;
void xc_inval(int x1, int y1, int x2, int y2);
void xc_inval_all(void);
int  xc_busy_q(void);
void xc_drain(void);
void xc_ptr_move(int x, int y);
void xc_ptr_hide(void);
int  xc_room_drawn(void);
void xc_fx_reset(void);
void xc_fx_tick(void);
int  xc_fx_tier(void);
void xc_sel(int slot);
void xc_pv(int def, int var, int lx, int ly, int valid);
void xc_pv_off(void);
extern int xc_sel_slot, xc_pv_on;
void xc_draw_icon(int def, int var, int x, int y, int w, int h);
void xc_icon_flush(void);
void xc_icon_warm(int def);
void xc_status(const char *s);
void xc_pf_input(void);
extern const char *xc_msg;
extern unsigned xc_msg_t;

/* ---- xc_ui.c ------------------------------------------------------------- */
void xc_ui_key(int key);
void xc_ui_click(int x, int y, int down, int up);
void xc_ui_drag(int x, int y);
void xc_ui_compose(int y1, int y2);     /* a full-screen panel's rows */
void xc_ui_strip(int y1, int y2);       /* the strip and the message bar */
void xc_ui_tick(void);
extern int xc_quit, xc_after;

/* ---- xc_main.c ------------------------------------------------------------ */
extern void *xc_win;
extern unsigned char xc_kind;   /* the window's display, OS88_VID_* */
extern int xc_swapped;          /* launched with the window's scene */
extern const char *xc_back_msg;  /* the window refused: re-enter the editor saying this */
extern int xc_img;              /* a read scene image in xt_scratch, its bytes; 0 none (qa2-17) */
extern XTByte xc_img_slot, xc_img_dirty, xc_img_lost;
void ovl_xc_palette_build(void);
void ovl_xc_owed(void);
void xc_band_fix(void);
void ovl_xc_begin(void);
void ovl_xc_end(void);

#endif
