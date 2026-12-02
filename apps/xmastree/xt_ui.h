/* xt_ui.h - the UI lane's own header (XMASTREE-SPEC 8; UI lane).
 *
 * The UI is ONE widget table rebuilt from state after every event: each
 * screen, toolbox, bar and dialog is a builder that lays its widgets out
 * from the layout's regions (xt_lr[]) and the current state, and every
 * widget carries a cache KEY (its rect, state, label and content). A rebuild
 * invalidates exactly the widgets whose key changed, so the queue only ever
 * holds what really changed, and the strip seam draws every widget that
 * meets the strip from the table - the same data that draws a control is
 * the data its click and its focus are tested against.
 *
 * Size: every screen, builder, dialog and action is an ovl_ function (the
 * eager overlay); every string is a text handle (xt_uitx.h, records in the
 * core art part). Resident: the seams, the pointer poll of the tick (hover
 * and drag) and the bss of the table. */
#ifndef XT_UI_H
#define XT_UI_H
#include "xt_uitx.h"

#define XT_C_LGREY 7            /* EGA light grey (xt.h names the rest) */

/* ---- screens and dialogs ------------------------------------------------ */
#define XU_S_WELCOME   0
#define XU_S_SPACE     1
#define XU_S_TREE      2
#define XU_S_EDIT      3
#define XU_S_CELEB     4
#define XU_D_NONE      0
#define XU_D_SAVE      1
#define XU_D_LOAD      2
#define XU_D_SET       3
#define XU_D_HELP      4
#define XU_D_ASK       5        /* a question: up to three answers */
#define XU_D_DISK      6        /* insert the disk: Retry / Cancel */

/* ---- widget kinds ----------------------------------------------------- */
#define K_PANEL   1             /* navy panel, gold double rule */
#define K_FILL    2             /* a flat bar: n = colour */
#define K_LABEL   3             /* text: n = colour, f = font, a = align */
#define K_SPR     4             /* core art sprite: n = art id */
#define K_BTN     5             /* push button (n = the action's index) */
#define K_TAB     6
#define K_CELL    7             /* palette cell: n = index on the page */
#define K_SWATCH  8             /* colour swatch: n = variant */
#define K_TOGGLE  9             /* Fire / Snow row: label left, ON/OFF pill */
#define K_CARD    10            /* selector card: n = position on the page */
#define K_METER   11            /* the Holiday Radio's level meter */
#define K_SLOT    12            /* a save slot row: n = slot */
#define K_FIELD   13            /* the scene-name field */
#define K_ROOM    14            /* the room as a focus stop (rt draws it) */
#define K_IBTN    16            /* push button with an icon (n = its art id) */
#define K_COLS    17            /* a label in two columns split at '|': n = colour */
#define K_TEXTBAR 15            /* status text on a grey bar: n = colour */

/* widget flags */
#define F_DIS     1             /* disabled: drawn greyed, never focused */
#define F_ON      2             /* selected / active / toggled on */
#define F_PRESS   4             /* drawn pressed until the button is released */
#define F_FOC     8             /* takes focus */
#define F_PRIM    16            /* the screen's primary (gold) button */
#define F_FOCUS   32            /* has the focus now (key) */
#define F_RIGHT   64            /* label: right-aligned */
#define F_CENTRE  128           /* label: centred */

/* ---- actions (a widget's xu_wa) ---------------------------------------- */
#define A_NONE     0
#define A_NEW      1
#define A_CONT     2
#define A_LOAD     3
#define A_SETT     4
#define A_HELP     5
#define A_QUIT     6
#define A_CARD     7
#define A_PPREV    8
#define A_PNEXT    9
#define A_BACK     10
#define A_USE      11
#define A_RPREV    12
#define A_RPLAY    13
#define A_RNEXT    14
#define A_TAB      15
#define A_CELL     16
#define A_PALPREV  17
#define A_PALNEXT  18
#define A_SWATCH   19
#define A_FIRE     20
#define A_SNOW     21
#define A_LIGHTS   22
#define A_UNDO     23
#define A_REDO     24
#define A_CLEAR    25
#define A_SAVE     26
#define A_CELEB    27
#define A_ROOM     28
#define A_SLOT     29
#define A_FIELD    30
#define A_OK       31
#define A_CANCEL   32
#define A_ANS      33           /* n = answer 0..2 */
#define A_HPREV    34
#define A_HNEXT    35
#define A_HPAGE    36           /* n = help page */
#define A_OPT      37           /* n = setting row * 8 + value */
#define A_PAGE     38           /* compact toolbox page tabs: n */
#define A_RETRY    39
#define A_DELETE   40

/* focus groups: Tab walks groups, arrows stay inside one */
#define G_NONE  0
#define G_TABS  1
#define G_PAL   2
#define G_SW    3
#define G_FX    4
#define G_RADIO 5
#define G_ACT   6
#define G_ROOM  7
#define G_LIST  8
#define G_FLD   9
#define G_BTNS  10
#define G_OPT0  11              /* settings rows: G_OPT0 + row */

/* The widget table (qa1-04): a screen and the dialog over it share it.
 * Under a dialog the screen gets at most XU_WMAX - XU_DRES, so the
 * dialog's own controls - Settings is the largest, 30 - always fit and
 * a dialog always keeps its way out. A full table counts in xu_wfull
 * (a test reads it; XU_WDEBUG says it on the status line). */
#define XU_WMAX   96
#define XU_DRES   32
#define XU_PALMAX 24            /* decorations on one tab */
#define XU_MLEVELS 8            /* the radio meter's steps (xa_level: 0..8) */
#define XU_MTICKS  6            /* ticks a meter step: 3 a second at most */
#define XU_SWAP_TICKS 18        /* a handed-back scene is taken a second after launch */

/* the editor's toolbox tabs (the def table's `tab`) */
#define XU_TAB_TREE   0
#define XU_TAB_ROOM   1
#define XU_TAB_LIGHTS 2
#define XU_TAB_MORE   3         /* COMPACT only: effects, actions, radio */

/* the question dialog's intents (what its answers do) */
#define Q_MSG      0            /* OK only */
#define Q_CLEAR    1            /* Clear / Cancel */
#define Q_TREE     2            /* Remap / Remove tree decorations / Cancel */
#define Q_ROOM     3            /* Keep what fits / Start bare / Cancel */
#define Q_UNSAVED  4            /* Save / Don't save / Cancel, then xu_then */
#define Q_REPLACE  5            /* Replace / Cancel (save over another scene) */
#define Q_DAMAGED  6            /* Load another / New scene / Cancel */

/* what to do once the unsaved prompt (or the save it led to) is answered */
#define T_NONE     0
#define T_NEW      1
#define T_LOAD     2
#define T_QUIT     3
#define T_WELCOME  4

/* pending work the insert-disk dialog retries */
#define P_NONE     0
#define P_START    1            /* xt_scene_start(room, tree) */
#define P_TREE     2            /* the staged tree, mode xu_pmode */
#define P_ROOM     3            /* the staged room, mode xu_pmode */
#define P_SLOT     4            /* load slot xu_parg */
#define P_UNDO     5
#define P_REDO     6
#define P_BANK     7            /* the decoration bank */
#define P_SWAP     8            /* a scene handed back by the colour CGA program */
#define P_STAGET   9            /* stage tree xu_seltree (its meta read): from the wake */
#define P_STAGER   10           /* stage room xu_selroom */
#define P_THUMB    11           /* the page's pictures: from the wake, after the page row (qa1-20) */

/* ---- the catalog text record (tx-cat.txt: numbered lines) --------------- */
#define XU_CAT_DEF    0         /* + def id: the decoration's name in a palette cell (7 characters) */
#define XU_CAT_NAME   224       /* + def id: its full name, for the status line */
#define XU_CAT_CITY   64        /* + room id */
#define XU_CAT_LABEL  80        /* + room id */
#define XU_CAT_TREE   96        /* + tree id */
#define XU_CAT_SWATCH 112       /* + def id: one hex EGA colour a variant */
#define XU_CAT_LSTYLE 176       /* + var: a light string's style (def 15) */
#define XU_CAT_DISK   208       /* + pack: the disk that holds it, in words */
#define XU_CAT(n) XT_TXN(XT_TX_CAT, (n))

/* ---- the table (xt_ui_w.c) --------------------------------------------- */
extern int xu_wx[XU_WMAX], xu_wy[XU_WMAX], xu_ww[XU_WMAX], xu_wh[XU_WMAX];
extern unsigned char xu_wk[XU_WMAX], xu_wa[XU_WMAX], xu_wn[XU_WMAX], xu_wf[XU_WMAX];
extern unsigned char xu_wfo[XU_WMAX], xu_wg[XU_WMAX];
extern const char *xu_wl[XU_WMAX];
extern int xu_nw, xu_dlg0;      /* widgets; the first of the open dialog's */
extern int xu_fa, xu_fn;        /* the focused widget, by (action, n) */

/* fonts and sizes of the current layout */
extern int xu_fbig, xu_fbody, xu_fsm, xu_lay;

/* state */
extern int xu_scr, xu_dlg, xu_ready, xu_locked;
extern int xu_tab, xu_ppage, xu_tool, xu_tvar, xu_kcur, xu_kx, xu_ky;
extern int xu_selroom, xu_seltree, xu_spage, xu_chg;
extern int xu_qkind, xu_then, xu_pend, xu_pmode, xu_parg, xu_pid;
extern int xu_dslot, xu_hpage, xu_htop, xu_nlen, xu_mlevel;
extern int xu_pal[XU_PALMAX], xu_npal, xu_cpp;
extern const char *xu_msg;
extern char xu_name[16];
extern char xu_sb[64], xu_sq[2][64];

/* ---- functions (every one an ovl_: the eager overlay) ------------------ */
#define xu_build ovl_xu_build
#define xu_sync ovl_xu_sync
#define xu_add ovl_xu_add
#define xu_draw ovl_xu_draw
#define xu_strip ovl_xu_strip
#define xu_prior ovl_xu_prior
#define xu_meter_to ovl_xu_meter_to
#define xu_mend ovl_xu_mend
#define xu_ext ovl_xu_ext
#define xu_rule ovl_xu_rule
#define xu_within ovl_xu_within
#define xu_imap_for ovl_xu_imap_for
#define xu_hit ovl_xu_hit
#define xu_focus_fix ovl_xu_focus_fix
#define xu_focus_move ovl_xu_focus_move
#define xu_focus_group ovl_xu_focus_group
#define xu_find ovl_xu_find
#define xu_say ovl_xu_say
#define xu_reason ovl_xu_reason
#define xu_cpy ovl_xu_cpy
#define xu_cat ovl_xu_cat
#define xu_num ovl_xu_num
#define xu_key ovl_xu_key
#define xu_click ovl_xu_click
#define xu_mouseup ovl_xu_mouseup
#define xu_act ovl_xu_act
#define xu_start ovl_xu_start
#define xu_go ovl_xu_go
#define xu_ed_build ovl_xu_ed_build
#define xu_cols ovl_xu_cols
#define xu_ed_key ovl_xu_ed_key
#define xu_ed_act ovl_xu_ed_act
#define xu_ed_room_click ovl_xu_ed_room_click
#define xu_ed_drop ovl_xu_ed_drop
#define xu_ed_after ovl_xu_ed_after
#define xu_ed_pick ovl_xu_ed_pick
#define xu_ed_kpreview ovl_xu_ed_kpreview
#define xu_ed_cursor_dirty ovl_xu_ed_cursor_dirty
#define xu_pal_build ovl_xu_pal_build
#define xu_scr_build ovl_xu_scr_build
#define xu_scr_act ovl_xu_scr_act
#define xu_scr_key ovl_xu_scr_key
#define xu_sel_use ovl_xu_sel_use
#define xu_dlg_build ovl_xu_dlg_build
#define xu_dlg_act ovl_xu_dlg_act
#define xu_dlg_key ovl_xu_dlg_key
#define xu_lkey ovl_xu_lkey
#define xu_echo ovl_xu_echo
#define xu_ask ovl_xu_ask
#define xu_open ovl_xu_open
#define xu_close_dlg ovl_xu_close_dlg
#define xu_disk ovl_xu_disk
#define xu_needprog ovl_xu_needprog
#define xu_np_drop ovl_xu_np_drop
#define xu_run_pend ovl_xu_run_pend
#define xu_btn ovl_xu_btn
#define xu_switch ovl_xu_switch
#define xu_do_pend ovl_xu_do_pend
#define xu_pend_cancel ovl_xu_pend_cancel
#define xu_then_go ovl_xu_then_go
#define xu_new_scene ovl_xu_new_scene
#define xu_save_to ovl_xu_save_to
#define xu_fmsg ovl_xu_fmsg
#define xu_menus_sync ovl_xu_menus_sync
#define xu_swap_go ovl_xu_swap_go
#define xu_cga_ok ovl_xu_cga_ok
#define xu_cmd ovl_xu_cmd
#define xu_radio_build ovl_xu_radio_build
#define xu_au_apply ovl_xu_au_apply
#define xu_au_title ovl_xu_au_title
#define xu_au_credit ovl_xu_au_credit
#define xu_au_toggle ovl_xu_au_toggle
#define xu_au_skip ovl_xu_au_skip
#define xu_au_mute ovl_xu_au_mute
#define xu_au_avail ovl_xu_au_avail
#define xu_au_route ovl_xu_au_route
#define xu_au_store ovl_xu_au_store

/* the files' own helpers: overlay too (one rename each, no other change) */
#define xu_actions ovl_xu_actions
#define xu_answer ovl_xu_answer
#define xu_ask_build ovl_xu_ask_build
#define xu_begin ovl_xu_begin
#define xu_bh ovl_xu_bh
#define xu_bstate ovl_xu_bstate
#define xu_button ovl_xu_button
#define xu_celeb_build ovl_xu_celeb_build
#define xu_change ovl_xu_change
#define xu_continue ovl_xu_continue
#define xu_cur ovl_xu_cur
#define xu_cur_rect ovl_xu_cur_rect
#define xu_damaged ovl_xu_damaged
#define xu_dbuttons ovl_xu_dbuttons
#define xu_dlg_slot ovl_xu_dlg_slot
#define xu_dpanel ovl_xu_dpanel
#define xu_drag_end ovl_xu_drag_end
#define xu_ed_cell ovl_xu_ed_cell
#define xu_ed_cursor ovl_xu_ed_cursor
#define xu_ed_swatch_colour ovl_xu_ed_swatch_colour
#define xu_fh ovl_xu_fh
#define xu_field ovl_xu_field
#define xu_fonts ovl_xu_fonts
#define xu_fx_rows ovl_xu_fx_rows
#define xu_fx_set ovl_xu_fx_set
#define xu_heat ovl_xu_heat
#define xu_help_build ovl_xu_help_build
#define xu_help_line ovl_xu_help_line
#define xu_help_n ovl_xu_help_n
#define xu_hint ovl_xu_hint
#define xu_icon ovl_xu_icon
#define xu_inv ovl_xu_inv
#define xu_ring_go ovl_xu_ring_go
#define xu_kcur_at ovl_xu_kcur_at
#define xu_meter ovl_xu_meter
#define xu_mono ovl_xu_mono
#define xu_msg_def ovl_xu_msg_def
#define xu_nudge ovl_xu_nudge
#define xu_ed_move ovl_xu_ed_move
#define xu_pal_grid ovl_xu_pal_grid
#define xu_panel ovl_xu_panel
#define xu_pivot ovl_xu_pivot
#define xu_quit ovl_xu_quit
#define xu_ring ovl_xu_ring
#define xu_room_at ovl_xu_room_at
#define xu_room_sketch ovl_xu_room_sketch
#define xu_scr_card ovl_xu_scr_card
#define xu_scr_status ovl_xu_scr_status
#define xu_sel_back ovl_xu_sel_back
#define xu_sel_id ovl_xu_sel_id
#define xu_seldef ovl_xu_seldef
#define xu_select ovl_xu_select
#define xu_selector ovl_xu_selector
#define xu_set_apply ovl_xu_set_apply
#define xu_set_build ovl_xu_set_build
#define xu_set_focus ovl_xu_set_focus
#define xu_set_now ovl_xu_set_now
#define xu_slots_build ovl_xu_slots_build
#define xu_stage_line ovl_xu_stage_line
#define xu_status ovl_xu_status
#define xu_strkey ovl_xu_strkey
#define xu_swatch_def ovl_xu_swatch_def
#define xu_swatches ovl_xu_swatches
#define xu_takes ovl_xu_takes
#define xu_theme ovl_xu_theme
#define xu_thumb ovl_xu_thumb
#define xu_thumb_need ovl_xu_thumb_need
#define xu_toggle ovl_xu_toggle
#define xu_tool_compact ovl_xu_tool_compact
#define xu_tool_full ovl_xu_tool_full
#define xu_usable ovl_xu_usable
#define xu_welcome ovl_xu_welcome

/* used before their file */
void xu_ed_cell(int i);
int  xu_ed_swatch_colour(int var);
void xu_ed_cursor(int i);
void xu_scr_card(int i);
void xu_dlg_slot(int i);
extern int xu_ri, xu_rclear, xu_hd, xu_pa, xu_pn, xu_xk, xu_mi, xu_cg, xu_cf;
extern int xu_drag, xu_dgx, xu_dgy, xu_dpx, xu_dpy, xu_dmoved, xu_dnx, xu_dny;
const char *bx_str(const char *s);

void xu_build(void);
void xu_sync(void);
int  xu_add(int kind, int act, int n, int x, int y, int w, int h, const char *label, int flags);
void xu_draw(int i);
void xu_strip(int x, int y, int w, int h);
void xu_prior(int x, int y);    /* the acted-on widget drains first (round 3 item 2) */
void xu_meter_to(int lv);
/* the band core's row dither (apps/breadxt/draw.inc): pat 1 = c1 on even
 * rows, c2 on odd */
void bx_dither(int x1, int y1, int x2, int y2, int c1, int c2, int pat);
/* the runtime's hand-off release (requested from rt for xt.h): every art
 * claim - room base, tree, decoration banks, thumbnails - freed at once,
 * the window about to close. A LOCAL stand-in is below until rt's lands. */
void xt_pf_release(void);
void xt_pf_reacquire(void);     /* a refused hand-off: the art is owed again (next wake) */
int  xu_hit(int x, int y);
void xu_focus_fix(void);
void xu_focus_move(int dx, int dy);
void xu_focus_group(int dir);
int  xu_find(int act, int n);
void xu_say(const char *s);
const char *xu_reason(int r);
char *xu_cpy(char *d, const char *s);
char *xu_cat(char *d, const char *s);
char *xu_num(char *d, int n);
int  xu_key(int ascii, int scan);
int  xu_click(int x, int y);
void xu_mouseup(int x, int y);
void xu_act(int i);
void xu_start(void);
void xu_go(int scr);
void xu_ed_build(void);
int  xu_ed_key(int ascii, int scan);
void xu_ed_act(int a, int n);
void xu_ed_room_click(int x, int y);
void xu_ed_drop(void);
void xu_ed_after(int r, const char *done);
void xu_ed_pick(int def);
void xu_ed_kpreview(void);
void xu_ed_cursor_dirty(void);
void xu_pal_build(void);
void xu_scr_build(void);
void xu_thumb_need(void);
void xu_scr_act(int a, int n);
int  xu_scr_key(int ascii, int scan);
void xu_sel_use(void);
void xu_dlg_build(void);
void xu_dlg_act(int a, int n);
int  xu_dlg_key(int ascii, int scan);
int  xu_lkey(const char *s);
int  xu_echo(int k0, int empty);    /* qa1-14: only the name changed */
extern int xu_echoed;           /* the last key was such an echo: no build */
void xu_ask(int kind, const char *l1, const char *l2);
void xu_open(int dlg);
void xu_close_dlg(void);
void xu_disk(int code);
void xu_needprog(int what);
void xu_np_drop(void);
void xu_run_pend(void);
void xu_do_pend(int r);
const char *xu_pend_cancel(void); /* drop xu_pend as Cancel does; what to say */
void xu_then_go(void);
void xu_new_scene(void);
int  xu_save_to(int slot);
void xu_fmsg(int f);
void xu_menus_sync(void);
void xu_swap_go(void);
void xu_cmd(int item, int menu);
void xu_radio_build(int x, int y, int w, int h, int full);
void xu_au_apply(void);
const char *xu_au_title(int n);
const char *xu_au_credit(int n);
void xu_au_toggle(void);
void xu_au_skip(int d);
void xu_au_mute(void);
int  xu_au_avail(int route);
const char *xu_au_route(void);
void xu_au_store(void);
/* resident (per event, per tick) */
int  xu_au_ntracks(void);
int  xu_au_level(void);
void xu_au_sfx(int which);
#define xu_au_track xa_track()
#define xu_au_play (xa_state() == XA_ST_PLAY)

/* sound effect numbers (the audio lane's XA_SFX_* order) */
#define XU_SFX_PICK    0
#define XU_SFX_PLACE   1
#define XU_SFX_REMOVE  2
#define XU_SFX_INVALID 3
#define XU_SFX_SAVED   4
#define XU_SFX_CELEB   5
#define XU_SFX_PAGE    6
#define XU_SFX_CLICK   7

#endif
