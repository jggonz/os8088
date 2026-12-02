/* xt_ui.c - Christmas Tree Decorator's interface: the entry of the UI lane
 * (XMASTREE-SPEC 8; brief US-01..US-07, US-10, US-11, US-12). It replaces
 * the runtime lane's temporary xt_stub.c: xmastree.c includes this file in
 * its place.
 *
 *   xt_ui_w.c    the widget table: keys, invalidation, drawing, focus
 *   xt_ui_au.c   the one door to the music (the audio lane's merge point)
 *   xt_ui_ed.c   the editor: toolbox, palette, placement, drag, Celebrate
 *   xt_ui_scr.c  Welcome and the two selectors, the scene flows
 *   xt_ui_dlg.c  Save / Load / Settings / Help / questions / insert disk
 *   this file    state, event dispatch, the menus and the resident seams
 *
 * The runtime's seams (xt.h) land here: input (key, click, mouse up), the
 * tick, the wake, the strip, the busy hook, the load refusal and the first
 * wake. Each input shim marks the gfx lock held, runs the overlay body,
 * then ONE sync that invalidates exactly what changed (xt_ui_w.c). */

#include "xt_ui.h"


int xu_scr = XU_S_WELCOME, xu_dlg, xu_ready, xu_locked, xu_mlevel;
static int xu_swap_pend;        /* Colour CGA Screen was chosen: the wake gives */
static int xu_swap_wait;        /* ticks until a handed-back scene is taken */
static int xu_swap_due;         /* ...and now: the wake takes it */
static int xu_swap_tries;      /* takes refused for memory so far */
static int xu_pend_go;          /* xu_pend waits for the wake (xu_run_pend) */
static int xu_inwake;           /* ...and runs there, the gfx lock free */
const char *xu_msg = 0;
static int xu_quit_ok;

void xu_quit(void);

/* the pulse's pointer poll (xt_tick): the last position seen */
static struct os88_mouse xu_mouse;
static int xu_mx = -1, xu_my = -1, xu_mt;
static int xu_lx, xu_ly;
static int xu_bykey;            /* the last input was a key: focus rings show */
static int xu_aheld;            /* an arrow is HELD (repeating): the cross moves alone */
/* qa2-16: the Shift that decides an arrow's step is the one REMEMBERED from
 * before it. An enhanced keyboard wraps a grey arrow in FAKE shifts (E0 2A
 * with Num Lock on, E0 AA while a real Shift is held) and the kernel's map
 * takes them for LShift, so the live map lies exactly while an arrow is
 * down. Sampled each tick while no arrow is down (xt_tick). */
static unsigned char xu_shf;

#include "xt_ui_w.c"
#include "xt_ui_au.c"
#include "xt_ui_ed.c"
#include "xt_ui_scr.c"
#include "xt_ui_dlg.c"

/* ---- messages ---------------------------------------------------------- */
void xu_say(const char *s) { xu_msg = s; }

/* the refusal's words: TU_R0 + r, one text per XT_R_* code. The table must
 * end at the scene's last code - a code past it would show whatever text
 * follows (it showed "SAVE YOUR SCENE") - so a new code fails the build */
#if XT_R_LAST != 26
#error "XT_R_LAST moved: add its TU_R text in art/ui/tx-ui.txt after TU_R26 and raise this"
#endif
const char *xu_reason(int r)
{
    if (r < 0 || r > XT_R_LAST) r = XT_R_LAST + 1;      /* unknown: "That did not work." below */
    if (r > XT_R_LAST) return TU_R25;
    if (r == XT_R_NOANCHOR && xt_vtm[XT_TM_NTOP] == 1) return TU_ONETOPPER;   /* qa1-03 */
    return TU_R0 + r;
}

/* ---- dispatch ------------------------------------------------------------- */
void xu_act(int i)
{
    int a, n;
    a = xu_wa[i]; n = xu_wn[i];
    if (xu_wf[i] & F_FOC) { xu_fa = a; xu_fn = n; }
    if (xu_dlg) { xu_dlg_act(a, n); return; }
    if (xu_scr == XU_S_EDIT || xu_scr == XU_S_CELEB) xu_ed_act(a, n);
    else xu_scr_act(a, n);
}

int xu_click(int x, int y)
{
    int i;
    i = xu_hit(x, y);
    if (i == -2) {                          /* a greyed control says why */
        if (xu_wa[xu_hd] == A_FIRE) xu_say(TU_NOFIRE);
        else if (xu_wa[xu_hd] == A_SAVE && xt_readonly) xu_say(TU_READONLY_SAVE);
        else if (xu_wa[xu_hd] == A_OPT && xt_readonly) xu_say(TU_READONLY_SAVE);
        return 1;
    }
    if (i >= 0 && xu_wa[i] == A_ROOM) {
        if (!xu_dlg) xu_ed_room_click(x, y);
        return 1;
    }
    if (i < 0) return 1;
    xu_bykey = 0;
    xu_pa = xu_wa[i]; xu_pn = xu_wn[i];
    xu_act(i);
    return 1;
}

int xu_key(int ascii, int scan)
{
    int i;
    /* Esc with nothing to cancel leaves full screen (the platform's) */
    if (ascii == 27 && xt_full && !xu_dlg && xu_scr == XU_S_EDIT && !xu_tool && xt_sel < 0) return 0;
    if (ascii == 17) {                      /* Ctrl+Q: through the unsaved prompt */
        if (xu_dlg) xu_close_dlg();
        xu_scr_act(A_QUIT, 0);
        return 1;
    }
    if (!ascii && scan == 0x3B) { if (!xu_dlg) xu_scr_act(A_HELP, 0); return 1; }    /* F1 */
    xu_bykey = 1;
    if (xu_dlg) {
        if (xu_dlg_key(ascii, scan)) return 1;
    } else {
        switch (ascii) {
        case 'n': case 'N': xu_au_skip(1); return 1;
        case 'p': case 'P': xu_au_skip(-1); return 1;
        case ' ': xu_au_toggle(); return 1;
        case 'm': case 'M': xu_au_mute(); return 1;
        case 19:                            /* Ctrl+S */
            if (xu_scr == XU_S_EDIT) xu_ed_act(A_SAVE, 0);
            return 1;
        }
        if (!ascii && scan == 0x3C && xu_scr == XU_S_EDIT) { xu_ed_act(A_SAVE, 0); return 1; }   /* F2 */
        if (!ascii && scan == 0x3D) { xu_scr_act(A_LOAD, 0); return 1; }                          /* F3 */
        if (xu_scr == XU_S_EDIT || xu_scr == XU_S_CELEB) { if (xu_ed_key(ascii, scan)) return 1; }
        else if (xu_scr_key(ascii, scan)) return 1;
    }
    if (ascii == 9) { xu_focus_group(1); return 1; }
    if (!ascii && scan == 0x0F) { xu_focus_group(-1); return 1; }
    if (ascii == 13) {
        i = xu_find(xu_fa, xu_fn);
        if (i >= 0) xu_act(i);
        return 1;
    }
    if (!ascii && (scan == 0x48 || scan == 0x50 || scan == 0x4B || scan == 0x4D)) {
        xu_focus_move(scan == 0x4B ? -1 : scan == 0x4D ? 1 : 0, scan == 0x48 ? -1 : scan == 0x50 ? 1 : 0);
        return 1;
    }
    if (ascii == 27 && xu_scr == XU_S_WELCOME) return 0;
    return 0;
}

/* ---- the first wake: the bank, the settings, the slots, Welcome -------- */
void xu_start(void)
{
    if (xt_bank_open() != 0) xu_pend = P_BANK;
    xt_quality = xt_cfg[XT_CFG_QUALITY];        /* the platform loaded the image */
    xt_files_dir();
    xu_scr = XU_S_WELCOME;
    xu_fa = A_NEW; xu_fn = 0;
    xu_msg = xt_readonly ? TU_READONLY : TU_WELCOMEHINT;
    xu_ready = 1;
    if (xu_pend == P_BANK) { xu_disk(XP_E_MISSING); return; }
#ifdef XT_SW_MISSING
    /* a scene handed back by the colour CGA program (the platform asked
     * xt_swap_arg at launch): straight into the editor with it */
    /* a scene handed back by the colour CGA program: taken a second from
     * now, when that program has closed and given its memory back (its
     * first wake and ours race the giver's exit) */
    if (!xt_readonly && xt_swap_arg()) { xu_swap_wait = XU_SWAP_TICKS; xu_swap_tries = 0; xu_say(TU_SWAPWAIT); }
#endif
}

void xu_quit(void)
{
    xu_quit_ok = 1;
    xt_pf_quit();
}

/* ---- menus (SPEC.md 12.2): one string per item; an item is greyed by
 * pointing at its OS88_MENU_DIS byte and live by pointing past it -------- */
#define XU_NMENU 22
#define XU_M_CGA 13                     /* Decorate > Colour CGA Screen */
static const char *const xu_ms[XU_NMENU] = {
    "\001New Scene...", "\001Load Scene...", "\001Save Scene...", "\001Settings...", "\001Quit  Ctrl+Q",
    "\001Undo  Ctrl+Z", "\001Redo  Ctrl+Y", "\001Remove  Del", "\001Clear Room...",
    "\001Change Space...", "\001Change Tree...", "\001Celebrate!", "\001Full Screen  F",
    "\001Colour CGA Screen",
    "\001Play/Pause  Space", "\001Next Track  N", "\001Previous  P", "\001Music On/Off  M",
    "\001Keys...", "\001How to Decorate...", "\001Credits...", "\001About Tree Decorator"};
/* the reason the item is grey, when it is the display's (SPEC.md 47) */
static const char xu_m_nocga[] = "\001Colour CGA: CGA only";   /* qa2-10: inside MENU_MAXW (24 cells cut on Hercules) */
static const char *xu_mp[XU_NMENU];
struct os88_menuset xt_ui_menus = {"Tree Decorator", 0, 4,
    {{"File", xu_mp, 5}, {"Decorate", xu_mp + 5, 9}, {"Music", xu_mp + 14, 4}, {"Help", xu_mp + 18, 4}}};

/* The colour CGA program can take the scene: the hand-off is built in
 * (xt_cgaswap.c, included before this file) and this window's display
 * offers CGA 320 x 200 (os88_fsx_caps, SPEC.md 53). */
static int xu_cga_kind;
static int xu_cga_ok(void)
{
#ifdef XT_SW_MISSING
    return xt_win && (os88_fsx_caps(xt_win, &xu_cga_kind) & (1 << OS88_FSXM_CGA320)) != 0;
#else
    return 0;
#endif
}

void xu_menus_sync(void)
{
    int k, ed, on, cga;
    ed = xu_scr == XU_S_EDIT && !xu_dlg;
    cga = xu_cga_ok();
    for (k = 0; k < XU_NMENU; k++) {
        on = 1;
        switch (k) {
        case 0: case 1: case 3: on = !xu_dlg; break;
        case 2: on = ed && !xt_readonly; break;
        case 5: on = ed && xt_undo_count(); break;
        case 6: on = ed && xt_redo_count(); break;
        case 7: on = ed && xt_sel >= 0; break;
        case 8: on = ed && (xt_nitems || xt_fx); break;
        case 9: case 10: case 11: on = ed; break;
        case XU_M_CGA:
#ifdef XT_SW_MISSING
            if (!cga) { xu_mp[k] = xu_m_nocga; continue; }
#endif
            on = cga && ed && !xt_readonly;
            break;
        }
        xu_mp[k] = xu_ms[k] + (on ? 1 : 0);
    }
}

void xu_cmd(int item, int menu)
{
    int k;
    k = (menu == 0 ? 0 : menu == 1 ? 5 : menu == 2 ? 14 : 18) + item;
    if (k < 0 || k >= XU_NMENU || *xu_mp[k] == '\001') return;      /* greyed */
    xu_bykey = 0;
    switch (k) {
    case 0: xu_scr_act(A_NEW, 0); return;
    case 1: xu_scr_act(A_LOAD, 0); return;
    case 2: xu_ed_act(A_SAVE, 0); return;
    case 3: xu_scr_act(A_SETT, 0); return;
    case 4: if (xu_dlg) xu_close_dlg(); xu_scr_act(A_QUIT, 0); return;
    case 5: xu_ed_act(A_UNDO, 0); return;
    case 6: xu_ed_act(A_REDO, 0); return;
    case 7: xu_ed_act(A_DELETE, 0); return;
    case 8: xu_ed_act(A_CLEAR, 0); return;
    case 9: xu_change(XU_S_SPACE); return;
    case 10: xu_change(XU_S_TREE); return;
    case 11: xu_ed_act(A_CELEB, 0); return;
    case 12: xt_pf_fullscreen(!xt_full); return;
    case XU_M_CGA:                      /* the hand-off is file work: from the wake */
        xu_ed_drop(); xt_select(-1);
        xu_swap_pend = 1;
        xu_say(TU_CGAGO);
        xt_kick();
        return;
    case 14: xu_au_toggle(); return;
    case 15: xu_au_skip(1); return;
    case 16: xu_au_skip(-1); return;
    case 17: xu_au_mute(); return;
    case 21: os88_about(xt_win); return;
    }
    if (k >= 18 && k <= 20 && !xu_dlg) { xu_hpage = k - 18; xu_htop = 0; xu_open(XU_D_HELP); }
}

/* Decorate > Colour CGA Screen, from the wake (no lock; file work legal):
 * the live scene goes to XMASCGA.O88 in the launch folder, which starts,
 * and this window closes WITHOUT the unsaved prompt - the scene, unsaved
 * state and slot included, goes on there (XMASTREE-SPEC 14.5). */
void xu_swap_go(void)
{
#ifdef XT_SW_MISSING
    int r;
    xu_swap_pend = 0;
    if (!xu_cga_ok() || xu_scr != XU_S_EDIT || xu_dlg) return;
    /* this window's art goes back BEFORE the other program loads, so it
     * loads low and leaves one hole for this program to come back into
     * (it asks 140 KB free at its first wake); a refusal re-reads it */
    r = ovl_xt_swap_out("XMASCGA.O88", &xt_home);  /* probe, release, give, reload (qa2-11) */
    if (r == XT_F_OK) { xu_quit(); return; }
    if (r == XT_F_NEEDPROG) { xu_needprog(-3); xu_sync(); return; }    /* a content disk is in (qa2-22) */
    xu_say(TU_EMPTY);
    if (r == XT_SW_MISSING) xu_ask(Q_MSG, TU_CGAMISS1, TU_CGAMISS2);
    else if (r == XT_SW_NOMEM) xu_ask(Q_MSG, TU_CGANOMEM1, TU_CGANOMEM2);
    else if (r == XT_SW_REFUSED) xu_ask(Q_MSG, TU_CGAREF1, TU_CGAREF2);
    else if (r >= XT_F_NOMEDIA && r <= XT_F_SCENE) xu_ask(Q_MSG, TU_CGAFAIL, TU_F1 + (r - XT_F_NOMEDIA));
    else xu_ask(Q_MSG, TU_CGAFAIL, TU_F1 + (XT_F_IO - XT_F_NOMEDIA));
    xu_sync();
#else
    xu_swap_pend = 0;
#endif
}

/* ======================= the resident seams (xt.h) ======================= */
/* Held arrows in the room (qa1-11): a key event only adds its step here -
 * a few far calls, so the typematic repeats never back up behind a draw -
 * and the tick moves the cursor (or nudges) ONCE for everything that came
 * since, with one preview draw. A run is one arrow held: it ends at the
 * first tick that reads the key up. It steps 1 px for its first half
 * second (the typematic delay), then 8; Shift steps 8. MartyPC 5150 before
 * this: 19 px in a 3-second hold. */
static int xu_adx, xu_ady, xu_ascan, xu_aend;
static unsigned xu_at0, xu_aendt;
static void xu_arrows_go(int pv)
{
    int dx, dy;
    dx = xu_adx; dy = xu_ady;
    if (!dx && !dy && !pv) return;
    xu_adx = 0; xu_ady = 0;
    xu_locked = 1;
    xu_bykey = 1;
    if (xu_scr == XU_S_EDIT && !xu_dlg && xu_fa == A_ROOM) {
        if (dx || dy) xu_ed_move(dx, dy);
        if (pv) xu_ed_kpreview();       /* the keys stopped: the sprite where they left it */
    }
    /* a cursor move changes no widget: its own rect is invalidated, and a
     * rebuild each tick would eat the time the repeats need (a nudge does
     * change the scene: it syncs) */
    if (!(xu_tool && xt_sel < 0)) xu_sync();
    xu_locked = 0;
    /* qa1-16: this runs from the TICK as well as from a key, and xu_sync does
     * not kick while locked - so whatever it queued (a nudged item's rect)
     * waited for the next input. Kick here, in both cases. */
    if (xt_queue_busy()) xt_kick();
}

int xt_ui_key(int ascii, int scan)
{
    int r;
    unsigned t;
    if (!xu_ready) return 0;
    if (xu_pend_go) return 1;           /* a load is asked for: it runs first */
    /* qa2-02/qa1-09 (DECISIONS): the keypad's scan codes ARE the navigation
     * keys - arrows, Home, End, PgUp, PgDn, Del - whatever ascii says (Num
     * Lock, or Shift with it off, makes them digits) and the Shift flags
     * decide the step. The one exception: a digit typed into the name field. */
    if (scan >= 0x47 && scan <= 0x53 && scan != 0x4A && scan != 0x4C && scan != 0x4E && scan != 0x52
        && !(ascii && xu_fa == A_FIELD)) ascii = 0;
    if (!ascii && (scan == 0x48 || scan == 0x50 || scan == 0x4B || scan == 0x4D)
        && xu_scr == XU_S_EDIT && !xu_dlg && xu_fa == A_ROOM) {
        t = os88_ticks();
        /* a repeat still buffered after its key came up is not a step: on
         * the VGA XT the keyboard's backlog of a held arrow went on moving
         * the cursor for a second after the release, and ate the next key */
        if (((scan == xu_ascan && xu_aheld) || (scan == xu_aend && t - xu_aendt < 18)) && !os88_key_down(scan))
            return 1;                   /* (a tap is never held: a late one still counts) */
        if (scan != xu_ascan) { xu_ascan = scan; xu_at0 = t; xu_aend = 0; }   /* a new press */
        if (t - xu_at0 >= 9) xu_aheld = 1;      /* the typematic delay is past: it repeats */
        r = xu_shf || xu_aheld ? 8 : 1;
        if (scan == 0x48) xu_ady -= r;
        else if (scan == 0x50) xu_ady += r;
        else if (scan == 0x4B) xu_adx -= r;
        else xu_adx += r;
        return 1;                       /* the tick moves it */
    }
    xu_arrows_go(0);                    /* what a run left, before anything else */
    xu_locked = 1;
    r = xu_key(ascii, scan);
    if (xu_echoed) xu_echoed = 0;       /* the field's text alone (qa1-14) */
    else if (r) { xu_sync(); xu_prior(-1, 0); }     /* the focused widget, first; a key
                                         * the UI passes on (F, Ctrl+Q) changed nothing
                                         * of it: no ~100 ms build (round 3) */
    xu_locked = 0;
    return r;                           /* 1: consumed, the platform does not see it */
}

int xt_ui_click(int x, int y)
{
    if (!xu_ready || xu_pend_go) return 0;
    xu_arrows_go(0);
    xu_locked = 1;
    xu_click(x, y);
    /* a placed item, before the rebuild (round 2 (a)) - the editor's own
     * click only: a selector's or a dialog's (a load) keeps the stack shallow */
    if (xu_scr == XU_S_EDIT && !xu_dlg && !xu_pend_go && !xt_loading) xt_flush_room();
    xu_sync();
    xu_prior(x, y);                     /* the widget it acted on, first (round 3 item 2) */
    xu_locked = 0;
    return 0;
}

int xt_ui_mouseup(int x, int y)
{
    /* nothing drawn pressed and nothing dragged (a placement's release):
     * nothing to end, no ~100 ms build (round 3) */
    if (!xu_ready || (xu_pa == A_NONE && xu_drag < 0)) return 0;
    xu_locked = 1;
    xu_mouseup(x, y);
    xu_sync();
    xu_locked = 0;
    return 1;
}

void xt_ui_cmd(int item, int menu, void *win)
{
    (void)win;
    if (!xu_ready) return;
    xu_locked = 1;
    xu_cmd(item, menu);
    xu_sync();
    xt_music_tick();                    /* round 3 item 1: between the build and the slice */
    xt_flush();
    xu_locked = 0;
}

/* the close negotiator: unsaved work asks first (SPEC.md 75.1) */
int xt_ui_may_close(void)
{
    if (xu_quit_ok || !xu_ready || !xt_room || !xt_scene_dirty() || xt_readonly) return 1;
    xu_locked = 1;
    if (xu_dlg) xu_close_dlg();
    xu_then = T_QUIT;
    xu_ask(Q_UNSAVED, TU_Q_UNS1, TU_Q_UNS2);
    xu_sync();
    xt_flush();
    xu_locked = 0;
    return 0;
}

int xu_echoed;

/* qa1-14: a dialog or a selector is up - the effects stand still (music plays) */
int xt_ui_modal(void)
{
    return xu_ready && (xu_dlg || xu_scr == XU_S_SPACE || xu_scr == XU_S_TREE);
}

int xt_ui_room_shown(void)
{
    return !xu_ready || ((xu_scr == XU_S_EDIT || xu_scr == XU_S_CELEB) && xu_dlg != XU_D_HELP);
}

void xt_ui_strip(int x, int y, int w, int h)
{
    if (xu_ready) xu_strip(x, y, w, h);
}

/* The pulse: the meter falls or follows the music; while a decoration is
 * picked or an item dragged, the pointer is polled and the preview follows
 * it - only when it moved. Never draws: it queues and kicks. */

void xt_tick(void)
{
    int ok, n, d;
    if (!xu_ready) return;
    if (!xu_ascan && !os88_key_down(0x48) && !os88_key_down(0x50) && !os88_key_down(0x4B)
        && !os88_key_down(0x4D)) xu_shf = os88_key_down(0x2A) || os88_key_down(0x36);
    if (!xu_locked) {                   /* the arrows since the last tick: one move */
        n = 0;
        if (xu_ascan && !os88_key_down(xu_ascan)) {
            if (xu_aheld) { xu_aend = xu_ascan; xu_aendt = os88_ticks(); }     /* its backlog is stale */
            xu_ascan = 0; n = xu_aheld; xu_aheld = 0;
        }
        xu_arrows_go(n);
    }
    if (xu_swap_wait && --xu_swap_wait == 0) { xu_swap_due = 1; xt_kick(); }
    /* the meter: at most three steps a second, each queueing only the span
     * of the bar that changed (a fill or two on the XT) */
    if (++xu_mt >= XU_MTICKS) {
        xu_mt = 0;
        n = xu_au_level();
        if (n > XU_MLEVELS) n = XU_MLEVELS;
        if (n < xu_mlevel) n = xu_mlevel - 1;
        if (n != xu_mlevel && xu_mi >= 0 && xu_mi < xu_nw && xu_wk[xu_mi] == K_METER) {
            xu_meter_to(n);
            xt_kick();
        }
    }
    if (xu_scr != XU_S_EDIT || xu_dlg || (!xu_tool && xu_drag < 0)) return;
    os88_mouse(&xu_mouse);
    if (xu_mouse.x == xu_mx && xu_mouse.y == xu_my) return;
    xu_mx = xu_mouse.x; xu_my = xu_mouse.y;
    if (!xt_to_logical(xu_mx, xu_my, &xu_lx, &xu_ly)) {
        if (xu_drag < 0 && !xu_kcur) { xt_preview_off(); xt_kick(); }
        return;
    }
    if (xu_drag >= 0) {
        if (!(xu_mouse.btn & 1)) return;
        n = xu_lx - xu_dgx; d = xu_ly - xu_dgy;
        if (!xu_dmoved && n < 3 && n > -3 && d < 3 && d > -3) return;
        xu_dmoved = 1;
        xu_dnx = xu_dpx + n; xu_dny = xu_dpy + d;
        ok = xt_place_test_ex(xt_item[xu_drag].def, xu_dnx, xu_dny, xu_drag);
        xt_preview(xt_item[xu_drag].def, xt_item[xu_drag].var, xt_pt_rx, xt_pt_ry, ok);
    } else {
        if (xu_kcur) { xu_ed_cursor_dirty(); xu_kcur = 0; }
        ok = xt_place_test((XTWord)xu_tool, xu_lx, xu_ly);
        xt_preview(xu_tool, xu_tvar, xt_pt_rx, xt_pt_ry, ok);
    }
    xt_kick();
}

/* the wake (no gfx lock): the UI's deferred file work */
void xt_wake(void)
{
    int p, r;
    if (!xu_ready) return;
    if (xu_swap_pend) xu_swap_go();
    if (xu_swap_due) { xu_swap_due = 0; xu_pend = P_SWAP; xu_pend_go = 1; }
    if (xu_pend_go) {
        xu_pend_go = 0;
        xu_inwake = 1;
        /* the load itself on the wake's own frame, the shallowest the UI
         * task's stack gets (rt: one overlay call deeper reached 386 of 512) */
        p = xu_pend;
        r = 0;
        if (p == P_START || p == P_SLOT) xt_stage_cancel();
        if (p == P_START) r = xt_scene_start((XTWord)xu_selroom, (XTWord)xu_seltree, 0);
        else if (p == P_TREE) r = xt_cmd_set_tree((XTByte)xu_pmode);
        else if (p == P_ROOM) r = xt_cmd_set_room((XTByte)xu_pmode, 0);
        else if (p == P_SLOT) r = xt_files_load_slot((XTWord)xu_parg);
        else if (p == P_STAGET) r = xt_stage_tree((XTWord)xu_seltree);   /* a meta read: */
        else if (p == P_STAGER) r = xt_stage_room((XTWord)xu_selroom);   /* the disk again */
        xu_do_pend(r);
        xu_inwake = 0;
        xu_sync();
    }
}
void xt_alertdone(int button) { (void)button; }

/* a long load starts: say so where the user is looking, and draw it now -
 * under the click's or key's lock, or the wake's own (xu_do_pend); the
 * kernel's progress bar does the rest */
void xt_busy_hook(int on)
{
    if (!on || !xu_ready) return;
    xu_say(TU_LOADING);
    if (xu_locked) { xu_sync(); xt_flush(); }
    else if (xu_inwake) { os88_gfx_lock(); xu_sync(); xt_flush(); os88_gfx_unlock(); }
}

/* a load the runtime made itself failed (a display change's reload) */
void xt_load_failed(int code)
{
    if (!xu_ready) return;
    xu_pend = P_NONE;
    xu_disk(code);
    xu_sync();
}

void xt_slice_start(void)
{
    xu_start();
    xu_sync();
}
