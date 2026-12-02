/* xt.h - Christmas Tree Decorator's shared header (SPEC.md 140,
 * docs/XMASTREE-SPEC.md). Lead-owned: a lane that needs a line here writes a
 * REQUEST in its log. Version constants, the logical room, the band, and the
 * seams every lane's module plugs into. No storage is defined here. */
#ifndef XT_H
#define XT_H

/* the scene lane's contract first: it owns XTWord/XTInt/XTByte and the
 * scene's types, and splits its cold half into the overlay (XT_SCENE_OVL) */
#define XT_SCENE_OVL
#include "xt_scene.h"
#include "xt_ids.h"            /* generated: stamp, room/tree packs (art lane) */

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
#define XT_MIN_FREE_KB 172       /* +12: the music bank rides the eager carve */

/* the outer window's floor is per DISPLAY (xt_lay_min, xt_pf_minsize):
 * the whole room at that display's R, the toolbox at XT_TOOL_FIT and the
 * bars of the layout the display gets (DECISIONS qa1-07) */

/* EGA colour indices the shell names */
#define XT_C_BLACK     0
#define XT_C_NAVY      1
#define XT_C_GREEN     2
#define XT_C_RED       4
#define XT_C_DGREY     8
#define XT_C_LGREEN    10
#define XT_C_LRED      12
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

/* ---- the room compositor (xt_draw.inc, XR-API.md; draw lane) ------------- */
void xr_setup(const int *rowmap, const int *rowinv, int rows);
void xr_view(int x, int y);
void xr_basesegs(unsigned s0, unsigned s1, unsigned s2, unsigned s3);
void xr_base(void);
void xr_glass(unsigned seg, unsigned off, int x, int y, int wb, int h);
void xr_dots(const int *xy, int n, int size);
void xr_spr(unsigned seg, unsigned off, int lx, int ly);
int  xr_opaque(unsigned seg, unsigned off, int px, int py);
void xr_pic(unsigned seg, unsigned off, int dx, int dy, int mapped);
void xr_outline(int lx1, int ly1, int lx2, int ly2, int colour, int dashed);
void xr_decimate(unsigned seg);
unsigned xr_fletcher(unsigned seg, unsigned off, unsigned len);

/* ===================== RUNTIME (rt lane): the seams ===================== *
 * Everything below is defined by xt_layout.c, xt_render.c, xt_pack.c,
 * xt_fx.c and xt_platform.c. The UI lane builds on these; it never draws
 * outside a strip and never reads the glass.                              */

/* ---- the cold half: loading, validation, layout (the overlay) ---------- */
#define xp_load ovl_xp_load
#define xp_reload ovl_xp_reload
#define xp_init ovl_xp_init
#define xt_hook_meta ovl_xt_hook_meta
#define xt_hook_activate ovl_xt_hook_activate
#define xt_art_have ovl_xt_art_have
#define xt_art_sync ovl_xt_art_sync
#define xt_bank_open ovl_xt_bank_open
#define xt_bank_close ovl_xt_bank_close
#define xt_part_need ovl_xt_part_need
#define xt_layout ovl_xt_layout
#define xt_lay_min ovl_xt_lay_min
#define xt_rowmap_build ovl_xt_rowmap_build
#define xt_fx_reset ovl_xt_fx_reset

/* ---- layout (8.1): absolute display rects, x y w h ---------------------- */
#define XT_LR_CONT    0         /* the whole content box */
#define XT_LR_ROOM    1         /* the room: w <= 448, h = R rows, x % 8 == 0 */
#define XT_LR_TOOL    2         /* the toolbox, right of the room */
#define XT_LR_ACT     3         /* the action bar under the room (absent: 0x0) */
#define XT_LR_STAT    4         /* the status line (absent: 0x0) */
#define XT_LR_COUNT   5
#define XT_LAY_FULL    0
#define XT_LAY_MID     1
#define XT_LAY_COMPACT 2
#define XT_FULL_W     632       /* 8.1's thresholds */
#define XT_FULL_H     400
#define XT_MID_H      240
#define XT_FULL_STAT  16
#define XT_FULL_ACT   40
#define XT_MID_STAT   12
#define XT_MID_ACT    28
#define XT_CENTRE_SPARE 64     /* more spare rows than this: centre the room */
extern int xt_lr[XT_LR_COUNT][4];
extern int xt_lay;              /* XT_LAY_*, -1 before the first paint */
extern int xt_lay_bpp;          /* the depth it was laid out for */
extern XTWord xt_rowmap[XT_ROOM_H];     /* display row -> logical row */
extern XTWord xt_rowinv[XT_ROOM_H + 1]; /* logical row -> first display row */
extern XTWord xt_rows;          /* R */
void xt_rowmap_build(XTWord r);
XTWord xt_rows_for(XTWord sw, XTWord sh);
int  xt_rows_of(XTInt y1, XTInt y2, XTInt *d1, XTInt *d2);   /* static outs */
int  xt_layout(int ox, int oy, int cw, int ch, int bpp, int sw, int sh, int dch, int *r_changed);
void xt_lay_min(int sw, int sh, int dch, int *mw, int *mh);  /* the content box's minimum */
#define XT_TOOL_FIT   184       /* the toolbox width its labels are laid out for (8.1) */
void xt_layout_forget(void);
int  xt_to_logical(int sx, int sy, int *lx, int *ly);   /* 0 = outside the room */
int  xt_to_display_y(int ly);

/* ---- invalidation and the work queue (7.2, 7.3) ------------------------- *
 * Never draw directly: say what changed and the queue recomposes it in
 * bounded slices. A display rect is absolute and inclusive; a logical one
 * (xt_dirty, the scene's hook) is room space.                              */
#define XT_Q_MAX       48       /* queued display rects (40 snow cells fit) */
#define XT_SLICE_PIT   47700u   /* a slice's time: 40 ms of pit_now (838 ns) */
#define XT_KICK_TICKS  3        /* a wake not served in 3 ticks is posted again */
#define XT_WAKE_SLICES 6        /* slices one wake may run while nothing is queued */
#define XT_SLICE_RUN   3        /* strips past 40 ms one wake slice may run (round 3 item 3) */
extern int xt_slice_long;       /* the wake's slice: it ends for input, not for 40 ms */
#define XT_MIN_ROWS    8        /* a strip's floor: its fixed cost (the tree's
                                 * clip, the chrome's panel, bx_out's call) is
                                 * worth ~2-6 rows on the XT (xmperf) */
#define XT_FIRST_UNIT  120u     /* pit units per byte column per row, a first
                                 * guess (a room row is ~5.5 ms on the XT) */

#define XT_BOX_MAX     40       /* widget boxes the strip cutter keeps */
#define XT_CUT_SIDE    24       /* a side part narrower than this rides with the box */
#define XT_GROUND_BYTES 8192    /* a strip no box meets: at most this much band
                                 * (~37 ms of bx_out on the XT) */
/* ui -> rt, the strip cutter (DECISIONS, performance round, ruling 1): widget
 * i's PAINTED extent into xt_bx (x1 y1 x2 y2, display, inclusive); 1 a box,
 * 0 not one (panels, the room, fills, hidden), -1 past the table's end.
 * Called under the lock once a slice; never draws or invalidates. Compiled
 * only when xt_ui.h defines XT_UI_HAS_BOX. */
#define XT_UI_HAS_BOX           /* ui2: the UI provides xt_ui_box (xt_ui_w.c) */
#define xt_ui_box ovl_xt_ui_box /* overlay code: the cutter calls it from the overlay */
extern int xt_bx[4];
int xt_ui_box(int i);

void xt_invalidate(int x1, int y1, int x2, int y2);
void xt_invalidate_all(void);
void xt_invalidate_region(int which);   /* XT_LR_* */
void xt_dirty_room_all(void);
void xt_queue_drop(void);
int  xt_queue_busy(void);
int  xt_queue_big(void);        /* 1 = a large repaint is in flight */
#define XT_BIG_ROWS    64       /* ...more rows than this queued */
int  xt_render_slice(void);     /* lock held, clip armed: 1 = more remains */
int  xt_queue_meets(int x1, int y1, int x2, int y2);    /* a queued rect meets it */
void xt_kick(void);             /* post a wake: the queue drains from onwake */
void xt_flush(void);            /* lock-held callbacks: draw a slice NOW */
int  xt_flush_room(void);       /* the UI's click, before its rebuild: the room
                                 * rect it changed as ONE strip (round 2 (a)) */
extern int xt_one;              /* that flush: one strip, a room rect to XT_ONE_ROWS */
#define XT_ONE_ROWS    96
extern int xt_slice_bytes_max;  /* measurement: the largest slice spent */

/* ---- the editor overlay (7.1): selection and placement preview ---------- */
extern int xt_sel;              /* the selected slot, -1 none */
void xt_select(int slot);
void xt_preview(int def, int var, int x, int y, int valid);  /* pivot, room logical */
void xt_preview_off(void);

/* ---- the UI's strip seam: compose the chrome that meets this strip -------
 * (x, y, w, h) display; called for EVERY strip after the room, inside
 * bx_new/bx_out: draw with bx_ and gk_ only, reject cheaply. UI lane.      */
void xt_ui_strip(int x, int y, int w, int h);
#define xt_ui_panel ovl_xt_ui_panel
int  xt_ui_panel(int *r);       /* an open dialog's panel, x y w h: 1, else 0 */
#define xt_prior ovl_xt_prior
void xt_prior(int x, int y, int w, int h);   /* the acted-on rect: drains first */
#define xt_ui_relayout ovl_xt_ui_relayout
int  xt_ui_relayout(void);      /* a moved layout's widget rebuild, now: 1 = it ran */

/* ---- packs, art claims and lazy parts (4, 11, 12) ------------------------ */
extern int xp_owed;
extern unsigned xt_band;        /* the drawing band's claim (a load borrows it) */             /* a split load was undone: the old room is owed */
#define XP_NPACKS      6        /* XMBASE, XMROOM1, XMROOM2, XMMONO, XMCGA, XMSTART */
#define XP_P_START     5        /* XMSTART.XPK's index (pack id 6): the alternate */
#define XP_FORMAT      1
#define XP_DIR_MAX     62
#define XP_CHUNKS_MAX  6
#define XP_RECORD_MAX  65024u
#define XP_WINDOW      32768u   /* one read: op_self's window */
#define XP_VOLS        4        /* volumes scanned for a content disk */
#define XP_VK_REMOVABLE 0       /* VK_REMOVABLE (os88api.inc) */
#define XP_KIND_ROOM   1
#define XP_KIND_TREE   2
#define XP_META_HEAD   1536     /* a record's head + the largest meta */
#define XP_ROOM_EST    50000u   /* progress estimates, bytes */
#define XP_TREE_EST    20000
#define XP_OK          0
#define XP_E_MISSING   1        /* the pack is on no disk in reach */
#define XP_E_BUILD     2        /* another build's pack (stamp, format, entry) */
#define XP_E_DAMAGED   3        /* a checksum, the directory or a record */
#define XP_E_NOMEM     4        /* not enough memory: the scene is kept */
#define XP_E_NODISK    5        /* no disk in the drive */
#define XT_PLANE_BYTES 18816    /* 56 x 336 */
#define XT_PLANE_PARAS 1176
#define XT_BASE_PARAS  5216     /* 83,456 B: 4 planes + 8 KB glass */
#define XT_BASE_PARAS_MONO 1688 /* 27,008 B */
#define XT_GLASS_MAX   8192
#define XT_TREE_WB_MAX 30       /* 240 px */
#define XT_TREE_H_MAX  272
#define XT_TREE_RAW_MAX (4 + XT_TREE_H_MAX * XT_TREE_WB_MAX * 5)
extern int xp_err, xp_err_pack; /* the last refusal (XP_E_*) and its pack */
const char *xp_pack_file(int pack);
void xp_init(void);             /* main: banks the launch folder */
int  xp_load(int room, int tree);       /* 0 = keep that one; all or nothing */
int  xp_stale(void);            /* the art no longer fits the display */
int  xp_reload(void);           /* re-read it for the display (onwake) */
extern unsigned xt_base, xt_tree_seg;   /* claims 3 and 4, 0 = none */
extern int xt_base_room, xt_base_rows, xt_base_depth, xt_tree_id, xt_tree_depth;
extern unsigned xt_glass_paras;
extern int xt_loading;          /* a load is running */
/* the radio across disk work (qa3-09, xt_pack.c): hold before an
 * operation's first disk call, owe at its end; the timer resumes it 3 ticks
 * later (xt_mus_tick while xt_mus_wait), repaint or not */
#define xt_mus_hold ovl_xt_mus_hold
#define xt_mus_owe ovl_xt_mus_owe
#define xt_mus_tick ovl_xt_mus_tick
void xt_mus_hold(void);
void xt_mus_owe(void);
void xt_mus_tick(void);
extern int xt_mus_wait;
extern struct os88_place xt_home;
void xt_base_decimate(unsigned base, int planes, int rows);
void xt_base_strip(unsigned base);
unsigned xt_glass_seg(unsigned base);
/* lazy parts, by row of the shim's table (fetched bracketed home, movable;
 * re-resolve os88_part_seg at every use) */
#define XT_P_DECC      3        /* XTDECC.BIN: colour defs, icons, sprites < BANK2 */
#define XT_P_DECR      4        /* XTDECR.BIN: colour sprites >= XT_SPR_BANK2 */
#define XT_P_DECM      5        /* XTDECM.BIN: the mono bank, every sprite */

#define XT_DEFIX_MAX   64       /* def ids cached by index */
#define XT_P_THR1      6        /* XTTHR1.BIN .. XTTHT2.BIN: colour thumbnails, */
#define XT_P_THM       10       /* 8 a part; XTTHM.BIN: all 32 mono (4.7) */
int  xt_part_need(int part);    /* 0 = here (fetched now or before) */
void xt_part_drop(int part);
int  xt_bank_open(void);        /* the bank for the current depth */
void xt_bank_close(void);
unsigned xt_bank_seg(void);     /* the def bank's segment NOW, 0 = not here */
int  xt_bank_ok(void);          /* the bank(s) for this depth are open */
/* sprite `spr` (a GLOBAL index): its record's offset, 0 = none, and the
 * segment of the bank that holds it in xt_spr_seg - both good until the
 * next callback (parts move between callbacks, never inside one) */
unsigned xt_spr_at(unsigned spr);
extern unsigned xt_spr_seg;
/* xt_look (an item's sprite and box on this tree, qa1-12): xt_scene.h */
/* Thumbnails (4.7; the UI's selectors). xt_thumb_open fetches the part that
 * holds (kind, id) at this depth - a DISK read, so from a command, never a
 * paint - and drops any other thumbnail part (one at a time: they share the
 * eighth claim with the pack scratch, and a pack load drops it first).
 * xt_thumb_at answers the picture's offset for xr_pic, 0 when its part is
 * not here (open it again), with the part's segment in xt_thumb_seg - good
 * until the next callback. kind: XP_KIND_ROOM / XP_KIND_TREE, id 1..16. */
#define xt_thumb_open ovl_xt_thumb_open
int  xt_thumb_open(int kind, int id);   /* 0 here, -1 refused (xp_err says) */
unsigned xt_thumb_at(int kind, int id);
void xt_thumb_close(void);
extern unsigned xt_thumb_seg;

/* ---- effects (7.4) ------------------------------------------------------ */
#define XT_Q_AUTO      0
#define XT_Q_LOW       1
#define XT_Q_NORMAL    2
#define XT_Q_HIGH      3
#define XT_SNOW_POOL   40
#define XT_SNOW_LOW    12
#define XT_SNOW_NORMAL 24
#define XT_SNOW_HIGH   40
#define XT_SNOW_ROWS   4        /* a dot's cell: logical rows y .. y+3 */
#define XT_CAT_IDLE_TICKS 55    /* ~3 s between the cat's idle frames */
#define XT_DEF_STRING  XT_DEC_LIGHTS    /* 5.3's light string */
#define XT_DEF_CAT     XT_DEC_CAT
#define XT_SPR_FLAME   XT_SPR_FLAME_S   /* 9 flame sprites: size*3 + frame */
extern int xt_quality;          /* XT_Q_* (settings) */
int  xt_fx_tier(void);
void xt_fx_reset(void);         /* after a room change or an effect switch */
void xt_fx_tick(void);
int  xt_fx_frame(int slot, int nframes);
void xt_fx_compose(unsigned base);
int  xt_fx_visible(void);       /* visible, unobscured, active */

/* ---- shell (xt_platform.c) ---------------------------------------------- */
extern void *xt_win;
extern int xt_closing;
extern int xt_bpp;              /* the window's display depth now */
int  xt_depth_mono(void);       /* 1 = the art for this display is mono */
void xt_pf_band(void);          /* bx_setup for this strip (parts move) */
void xt_busy_hook(int on);      /* a long load starts (1) / ends (0). UI */
void xt_load_failed(int code);  /* a pack load refused: XP_E_*, xp_err_pack. UI */
void xt_slice_start(void);      /* the first wake: open the first scene. UI */
const char *xt_route_text(void);/* the music route in effect, in words */
void xt_music(int play);
void xt_music_tick(void);       /* the music clock: gkm_tick, then xa_tick */

/* ---- the stopwatch (xt_native.inc): 838 ns units, read by the perf row ---- */
#define XT_PF_INPUT    0        /* mark: an input that produced work */
#define XT_PF_FIRST    1        /* span: input -> end of its first slice */
#define XT_PF_DONE     2        /* span: input -> the queue drained */
#define XT_PF_SLICE    3        /* span: one slice (lock held) */
#define XT_PF_TICK     4        /* span: music tick -> music tick (not loading) */
#define XT_PF_FULL     5        /* span: a whole-window invalidate -> drained */
#define XT_PF_LOAD     6        /* span: one pack load */
#define XT_PF_TICKLOAD 7        /* span: music tick gap while a load runs */
#define XT_PF_PHASE    8        /* mark: a strip's phase began */
#define XT_PF_COMPOSE  9        /* sum/count: xt_room_compose */
#define XT_PF_UI       10       /* sum/count: xt_ui_strip */
#define XT_PF_OUT      11       /* sum/count: bx_out */
#define XT_PF_GAP      12       /* sum/count: a slice's end to the next one's start */
extern unsigned xt_pf[84];      /* {mark lo hi, last lo hi, max lo hi} x 14 */
#define XT_PF_STRIP    13       /* span: one strip; the longest are kept below */
#define XT_PF_LONGN    6        /* -DXT_PF_LONGSTRIPS: strips of 55 ms+: x y w rows chrome box */
extern int xt_pf_long[XT_PF_LONGN][6], xt_pf_nlong;
void xt_pf_add(int i, int from);
extern int xt_pf_rows;          /* rows composed (the perf row reads it) */
extern int xt_pf_rrows;         /* ...of them inside the room */
void xt_pf_mark(int i);
void xt_pf_span(int i, int from);
unsigned xt_pf_elapsed(int from);   /* since mark[from], <= 65535 (55 ms) */
void xt_perf_input(void);       /* UI: call where an input starts work */
extern int xt_pf_armed;         /* 0 when no input is drawing */
void xt_perf_settle(void);      /* an input's callback ends: drained -> DONE */
void xt_perf_reset(void);       /* zero every max */

/* ---- SEAMS: each lane's module defines these; xt_stub.c holds the bodies
 * until it does (delete a stub when its module lands). All run on the UI
 * task with the gfx lock held unless noted. ------------------------------ */
/* Input. Say what changed with xt_invalidate() or xt_dirty(). xt_ui_key is
 * asked FIRST and answers 1 when it CONSUMED the key (the platform's Ctrl+Q,
 * F and Esc-in-full-screen then do not run); xt_ui_click's answer is not
 * read - it invalidates what it changed itself. UI. */
int  xt_ui_key(int ascii, int scan);
int  xt_ui_click(int x, int y);
int  xt_ui_mouseup(int x, int y);   /* 1: it had something to end (a press, a drag) */
/* close negotiation: 0 = not now (the UI is asking to save). UI. */
int  xt_ui_may_close(void);
/* the menu bar the window carries, and its commands (os88_oncmd). UI. */
extern struct os88_menuset xt_ui_menus;
void xt_ui_cmd(int item, int menu, void *win);
/* 0 while a full-screen panel covers the room: no room compose, no effects. UI. */
int  xt_ui_room_shown(void);
int  xt_ui_covered(int x, int y, int w, int h);    /* inside an open dialog's panel */
int  xt_ui_modal(void);         /* a dialog or a selector is up: the effects stand still */
extern int xt_inv_keep;         /* xt_invalidate: this rect moves no UI box */
extern int xt_fx_quiet;         /* timer ticks left with no effects step (input first) */
/* platform verbs the UI may call (xt_platform.c) */
void xt_pf_quit(void);
void xt_pf_fullscreen(int on);
/* XMASTREE-SPEC 14.5, the hand-off with XMASCGA.O88: the UI takes
 * (xt_swap_take once its bank is open) and gives (from xt_wake); rt's side:
 * xt_swapped - xt_swap_arg's answer, first in the entry proc (a launch BY a
 * hand-off skips the memory refusal: the giver is still alive);
 * xt_pf_release - free every art claim now, just before the give;
 * xt_pf_reacquire - the give was refused: all of it is owed to the next wake. */
extern int xt_swapped;
void xt_pf_release(void);
void xt_pf_reacquire(void);
extern int xt_full;
void os88_about(void *win);
/* the 18.2 Hz pulse, after gkm_tick (never draws, never blocks). */
void xt_tick(void);
/* os88_onwake: NO gfx lock; file slots legal (deferred saves). Scene. */
void xt_wake(void);
/* the alert's answer (xt_ask): the button, -1 dismissed. UI. */
void xt_alertdone(int button);

#endif
