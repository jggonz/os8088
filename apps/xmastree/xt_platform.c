/* xt_platform.c - the native shell: window, menus, callbacks, the timer and
 * the wake that drains the work queue (SPEC.md 140, XMASTREE-SPEC 7.3, 8.1,
 * 12). Modelled on apps/boratype/bt_platform.c (lifecycle, onmove,
 * fullscreen) and apps/byteopoly/bp_app.c (desktop-sized window, menus).
 * Runtime lane.
 *
 * Every pixel goes through the band core: a strip is composed in the 16 KB
 * band and put down with one bx_out, so none is written twice. Nothing is
 * drawn here directly: paint queues its damage, a click or key queues what
 * its command dirtied, and the queue is drained a SLICE at a time - the
 * first slice at once (feedback), the rest from onwake, which re-posts
 * itself while work remains (xt_render.c). The timer runs the music, the
 * effects and the UI's pulse and never draws the room.
 *
 * Resident: every callback a key, click, tick or wake reaches. Cold (ovl_*):
 * launch, the menu commands, the About card, the first load. */

void *xt_win;
int xt_closing, xt_bpp;
unsigned xt_band;                       /* the band (a pack header borrows it) */
static unsigned xt_art, xt_snd;
static int xt_setup_bpp = -1;
int xt_full;                            /* the window is full screen (UI reads it) */
static int xt_about_up, xt_timer_ok, xt_route;
static int xt_reload_owed, xt_start_owed;
static struct os88_video xt_video;
static struct os88_pt xt_org;
static struct os88_size xt_sz;
static struct os88_rect xt_dmg;

/* The kit's ROLE TABLE in GK_R_* order (gk.h): a navy ground, green faces,
 * gold outlines and a red title bar. A 1bpp display gets the kit's own mono
 * table (gk_theme(0)). */
static const unsigned char xt_roles[GK_ROLES] = {
    XT_C_GOLD, XT_C_GREEN, 10, XT_C_BLACK,      /* outline face light shade */
    XT_C_WHITE, XT_C_WHITE, XT_C_RED, 12,       /* field text title titlelt */
    XT_C_GOLD, XT_C_NAVY, XT_C_WHITE, XT_C_GOLD,/* titletx focus focustx hilite */
    XT_C_BLACK, 8, XT_C_BLACK, XT_C_WHITE};     /* hilitetx disabled drop key */

static const char *xt_about_lines[] = {"Christmas Tree Decorator", XT_ABOUT_VER,
    "Decorate a whole room for the holidays", "",
    "F: full screen   Esc: leave it   Ctrl+Q: quit", 0};

int xt_depth_mono(void) { return xt_bpp < 4; }

/* ---- the band ---------------------------------------------------------------
 * bx_setup at every slice (the art part may have moved since; onmove may not
 * call the kernel), gk_init and the theme only when the depth changed. */
void xt_pf_band(void)
{
    bx_setup(xt_band, 0, XT_BAND_BYTES, xt_art, xt_bpp);
    if (xt_setup_bpp != xt_bpp) {
        gk_init(xt_bpp);
        gk_theme(xt_bpp >= 4 ? xt_roles : 0);
        xt_setup_bpp = xt_bpp;
    }
}

const char *xt_route_text(void)
{
    if (xt_readonly) return "Read-only: another copy is open";
    return xa_route_name();
}

/* ---- geometry and layout ------------------------------------------------------
 * The content box and its display, laid out again only when origin, size,
 * depth or the display moved. 0 = nothing shows (minimised). */
/* The tallest content box this display gives a window: the desktop between
 * the menu bar and the dock, less the title bar and the bottom frame. */
static int xt_pf_dch(void)
{
    return xt_video.dock_top - OS88_MBAR_H - OS88_TITLE_H - 1;
}

/* The window refuses to shrink below the layout its DISPLAY gets (8.1,
 * DECISIONS qa1-07): set at creation and again when a resize notice says
 * the display changed (never from a paint: the cell re-applies the size). */
static int xt_min_w, xt_min_h, xt_min_key;
static void xt_pf_minsize(void)
{
    int key;
    key = xt_video.w ^ (xt_video.h << 4) ^ xt_video.dock_top;
    if (key == xt_min_key && xt_min_w) return;
    xt_min_key = key;
    xt_lay_min(xt_video.w, xt_video.h, xt_pf_dch(), &xt_min_w, &xt_min_h);
    os88_wm_minsize(xt_win, xt_min_w + 2, xt_min_h + OS88_TITLE_H + 1);
}

static int xt_pf_geom(void)
{
    static int rch;
    os88_wm_content(xt_win, &xt_org);
    if (os88_wm_geom(xt_win, &xt_sz) != 0) return 0;
    os88_wm_display(xt_win, &xt_video);
    xt_bpp = xt_video.bpp;
    if (xt_layout(xt_org.x, xt_org.y, xt_sz.w, xt_sz.h, xt_bpp, xt_video.w, xt_video.h, xt_pf_dch(), &rch)) {
        xr_setup((const int *)xt_rowmap, (const int *)xt_rowinv, (int)xt_rows);
        xr_view(xt_lr[XT_LR_ROOM][0], xt_lr[XT_LR_ROOM][1]);
        xt_invalidate_all();
        if (xp_stale() || !xt_bank_ok() || xt_start_owed) { xt_reload_owed = 1; xt_kick(); }
    }
    return 1;
}

/* ---- the queue's two doors ------------------------------------------------------ */
/* One wake in flight at a time: every kick while one is queued is the same
 * request, and a duplicate both costs a dispatch and reads as "an event is
 * waiting" to the slice loop, ending its run early. The ring drops its
 * oldest record when full, so a wake can be lost: the timer forgets a kick
 * older than XT_KICK_TICKS and asks again. */
static int xt_kicked;
void xt_kick(void)
{
    if (!xt_win || xt_closing || xt_kicked) return;
    xt_kicked = 1;
    os88_wm_wake(xt_win);
}

/* A slice NOW, from a callback that holds the lock (click, key, menu,
 * paint): the clip is armed for the whole uncovered content, which is right
 * because only queued rects are drawn. The rest continues from onwake. */
void xt_flush(void)
{
    if (!xt_win || xt_closing || !xt_queue_busy()) return;
    if (os88_wm_clip_set(xt_win) != 0) { xt_queue_drop(); return; }
    if (xt_render_slice()) xt_kick();
    else if (xt_about_up) os88_about_card_d(xt_win, xt_about_lines);
    os88_wm_grow(xt_win);
    xt_music_tick();                    /* a slice ran: the music's turn */
}

int xt_fx_visible(void)
{
    if (!xt_win || xt_closing || xt_about_up || !xt_ui_room_shown() || xt_ui_modal()) return 0;
    if (os88_wm_geom(xt_win, &xt_sz) != 0 || os88_wm_obscured(xt_win)) return 0;
    return os88_wm_top() == xt_win;
}

/* ---- paint -------------------------------------------------------------------- */
/* xt_cbn: one of our own input callbacks is running. A paint the kernel
 * makes INSIDE it (Full Screen from a key or a menu: os88_fullscreen
 * repaints the window before it returns) sits on that callback's frames and
 * the kernel's - the deepest stack this package had (MartyPC: 144 B before
 * the first slice ran, 360 at the widget kit). It only queues and kicks; the
 * wake draws it from a shallow stack (DECISIONS: stack <= 368). */
static int xt_cbn;

void os88_paint(void *win)
{
    (void)win;
    if (!xt_pf_geom()) { xt_queue_drop(); return; }
    if (os88_wm_damage(xt_win, &xt_dmg)) xt_invalidate_all();
    else xt_invalidate(xt_dmg.x1, xt_dmg.y1, xt_dmg.x2, xt_dmg.y2);
    if (xt_cbn) { xt_kick(); return; }
    xt_flush();
    os88_wm_grow(xt_win);
}

/* ---- commands ---------------------------------------------------------------------- */
/* Quit: the close negotiation first (xt_ui_may_close may ask to save) */
void xt_pf_quit(void)
{
    if (os88_onclose(xt_win)) os88_wm_close(xt_win);
}

/* SPEC.md 11.2's latch: the kernel repaints the window whole either way. */
void xt_pf_fullscreen(int on)
{
    if (on == xt_full) return;
    if (os88_fullscreen(xt_win, on) == 0) xt_full = on;
    else os88_toast("Full screen is busy", 0);
}

void xt_music(int play)
{
    if (xt_readonly) return;            /* the second copy stays silent */
    xa_set_music(play);
    if (play && xa_state() != XA_ST_PLAY) xa_start();
}

/* ---- the hand-off with XMASCGA.O88 (XMASTREE-SPEC 14.5) -------------------------
 * The UI gives from xt_wake (lock free) and takes once its bank is open;
 * these two make room for the other program and take it back. */
int xt_swapped;                         /* xt_swap_arg's answer at launch */

/* Every art claim, now: the room base, the tree, both banks, the thumbnails
 * - XMASCGA loads into that memory while this window closes. */
void xt_pf_release(void)
{
    xt_queue_drop();
    xt_thumb_close();
    xt_bank_close();
    if (xt_base) { os88_mem_free(xt_base); xt_base = 0; }
    if (xt_tree_seg) { os88_mem_free(xt_tree_seg); xt_tree_seg = 0; }
}

/* The give was refused and the window stays: all of it is owed (xp_stale
 * names a room or tree without its record), and the next wake reads it. */
void xt_pf_reacquire(void)
{
    xt_reload_owed = 1;
    xt_kicked = 0;
    xt_kick();
}

/* ---- callbacks ------------------------------------------------------------------- */
int xt_fx_quiet;
static int xt_aside;                    /* the last wake stepped aside for input */

static void xt_onkey(int ascii, int scan)
{
    xt_perf_input();
    xt_fx_quiet = 2;
    xt_music_tick();                    /* round 3 item 1: before the input's work */
    if (!ascii && scan == OS88_SCAN_ENTER) {                /* Alt+Enter, ascii 0 */
        xt_pf_fullscreen(!xt_full); return;
    }
    if (xt_about_up) { xt_about_up = 0; xt_invalidate_all(); xt_flush(); return; }
    /* the UI first: a key it consumed is not the platform's */
    if (xt_ui_key(ascii, scan)) { xt_music_tick(); xt_flush(); return; }    /* build, tick, slice */
    if (ascii == 17) { xt_pf_quit(); return; }              /* Ctrl+Q */
    if (ascii == 'f' || ascii == 'F') { xt_pf_fullscreen(!xt_full); return; }
    if (ascii == 27 && xt_full) { xt_pf_fullscreen(0); return; }
    xt_flush();
}

void os88_onkey(int ascii, int scan, void *win)
{
    (void)win;
    xt_cbn++;
    xt_onkey(ascii, scan);
    xt_cbn--;
}

void os88_onclick(int x, int y, void *win)
{
    (void)win;
    xt_perf_input();
    xt_fx_quiet = 2;
    xt_music_tick();                    /* round 3 item 1: before the input's work */
    xt_cbn++;
    if (xt_about_up) { xt_about_up = 0; xt_invalidate_all(); }
    else xt_ui_click(x, y);             /* the UI says what it dirtied */
    xt_cbn--;
    xt_music_tick();                    /* ...and between its build and its slice */
    xt_flush();
    xt_perf_settle();
}

void os88_onmouseup(int x, int y, void *win)
{
    int a;
    (void)win;
    /* a mouse-up is an input only when none is still drawing (a click's own
     * release must not restart its stopwatch), and only when it had
     * something to end (a placement's release has not) */
    a = !xt_pf_armed;
    if (a) xt_perf_input();
    if (!xt_ui_mouseup(x, y) && a) xt_pf_armed = 0;
    xt_flush();
}

/* The window was resized or landed on another display (SPEC.md 11.98): the
 * queued rects are void and a full repaint follows, so nothing is drawn
 * here; the next paint lays out again. */
void os88_onresize(int w, int h, void *win)
{
    (void)w; (void)h;
    os88_wm_display(win, &xt_video);
    if (xt_video.bpp != xt_bpp) { xt_bpp = xt_video.bpp; xt_setup_bpp = -1; }
    xt_queue_drop();
    xt_layout_forget();
    xt_pf_minsize();                    /* another display: another floor */
}

/* One-shot: re-armed every tick. The music, then the effects (which only
 * queue cells and kick), then the UI's pulse. */
void os88_ontimer(void *win)
{
    if (xt_kicked && ++xt_kicked > XT_KICK_TICKS + 1) { xt_kicked = 0; if (xt_queue_busy()) xt_kick(); }
    xt_music_tick();
    if (xt_fx_quiet) xt_fx_quiet--;     /* input first: no effects step within */
    else xt_fx_tick();                  /* 2 ticks of a key or a click (qa1-14) */
    xt_tick();
    os88_wm_timer(win, 1);
}

/* The UI task without the lock: art that must be (re)read, the UI's and the
 * scene's deferred work, then one slice of the queue under the lock. */
void os88_onwake(void *win)
{
    int more, n;
    xt_kicked = 0;                      /* this is it: the next kick posts */
    if (xt_closing || win != xt_win) return;
    /* input before animation (qa1-14): a key or a click already queued is
     * served first - this wake steps aside ONCE and is posted again behind
     * it (once: a stream of mouse moves must not starve the drawing) */
    if (!xt_aside && os88_evq_pending()) { xt_aside = 1; xt_fx_quiet = 2; xt_kick(); return; }
    xt_aside = 0;
    if (xt_start_owed) {
        xt_start_owed = 0;
        xt_slice_start();
        if (xa_music() && !xt_readonly) xa_start();     /* the radio, after the load */
    }
    if (xt_reload_owed || xp_owed) {
        xt_reload_owed = 0;
        xp_owed = 0;                    /* once: a refusal says so and waits */
        if (xt_bank_open() != 0) xt_load_failed(XP_E_NOMEM);
        if (xp_stale()) { if (xp_reload() != 0) xt_load_failed(xp_err); }
        xt_def_flush();
        xt_fx_reset();
        xt_invalidate_all();
    }
    xt_wake();
    /* round 3 item 1: the music's turn first (a kernel repaint of the
     * screen may have run since), then a moved layout's widget build as its
     * own step, with another turn before the first strip */
    xt_music_tick();
    if (xt_lay >= 0 && xt_ui_relayout()) xt_music_tick();
    /* Slices back to back while nothing else is queued for us: a posted wake
     * is not served until the next pass, and that gap (~20 ms on the XT)
     * after every 40 ms slice cost a third of a long repaint. Each slice is
     * its own lock and is followed by the music clock; any queued event -
     * a key, a click, a paint - ends the run, so input is never behind more
     * than one slice. XT_WAKE_SLICES bounds the run so the timer's effects
     * and hover still get their turn. */
    for (n = 0; n < XT_WAKE_SLICES && xt_queue_busy(); n++) {
        more = 0;
        os88_gfx_lock();
        if (os88_wm_geom(xt_win, &xt_sz) != 0 || os88_wm_clip_set(xt_win) != 0) xt_queue_drop();
        else {
            xt_slice_long = 1;
            more = xt_render_slice();
            xt_slice_long = 0;
            if (!more && xt_about_up) os88_about_card_d(xt_win, xt_about_lines);
            os88_wm_grow(xt_win);
        }
        os88_gfx_unlock();
        xt_music_tick();
        if (!more || os88_evq_pending()) break;
    }
    if (xt_queue_busy()) xt_kick();
}

int os88_onclose(void *win)
{
    if (xt_closing) return 1;
    if (!xt_ui_may_close()) return 0;   /* the UI asked first (unsaved work) */
    xt_closing = 1;
    xt_queue_drop();
    os88_wm_timer(win, 0);
    xa_done();
    if (xt_full) { xt_full = 0; os88_fullscreen(win, 0); }
    return 1;
}

/* Inside a compaction: assignments only (SPEC.md 66). The band, the room
 * base and the tree are ours by was/now; the eager carve and every fetched
 * part are re-read from the runtime's rows (they may be the ones moving).
 * The base's plane segments are NOT kept: the compose loop derives them per
 * strip with os88_seg_sub. */
void os88_onmove(unsigned was, unsigned now)
{
    if (xt_band == was) { xt_band = now; bx_bseg = now; }
    if (xt_base == was) xt_base = now;
    if (xt_tree_seg == was) xt_tree_seg = now;
    xt_art = os88_part_seg(0);
    xt_snd = os88_part_seg(1);
    bx_setart2(xt_snd);
}

static struct os88_class xt_class = {OS88_CLASS_LEN, OS88_WF_SIZABLE | OS88_WF_OWNBG,
    os88_t_paint, os88_t_onkey, os88_t_onclick, os88_t_about, os88_t_onwake,
    os88_t_onclose, os88_t_onmouseup, os88_t_onresize, 0, 0, os88_t_ontimer, 0, 0};

/* ---- cold: launch, menus, About (the overlay) ----------------------------- */
static void ovl_xt_about(void *win)
{
    xt_about_up = 1;
    os88_about_card(win, xt_about_lines);
}

static void ovl_xt_oncmd(int item, int menu, void *win)
{
    xt_music_tick();                    /* round 3 item 1: before the command's work */
    xt_cbn++;
    xt_ui_cmd(item, menu, win);
    xt_cbn--;
    xt_flush();
}

static void *ovl_xt_main(void)
{
    xt_swapped = xt_swap_arg();         /* first: os88_arg_file is read-and-clear */
    /* kern_small's 128KB machine (and a crowded heap) refuses here, in plain
     * words, before anything is claimed (XMASTREE-SPEC 1.2). */
    if (!xt_swapped && os88_mem_total_kb() < XT_MIN_FREE_KB) {
        os88_toast("Needs more free memory", 0);    /* a hand-off's giver is still */
        return 0;                                   /* alive: the UI's take retries */
    }
    xt_readonly = (XTByte)xt_other_instance();
    xp_init();
    os88_video(&xt_video);
    xt_bpp = xt_video.bpp;
    /* R is the display's: the first load decimates to it before any paint */
    xt_rowmap_build(xt_rows_for((XTWord)xt_video.w, (XTWord)xt_video.h));
    os88_key_down(OS88_SCAN_ALT);       /* arms the kernel's Alt+Enter latch */
    xt_art = os88_part_seg(0);
    xt_snd = os88_part_seg(1);
    xt_band = os88_mem_claim_p(XT_BAND_PARAS);
    if (!xt_band || !xt_art || !xt_snd) { os88_toast("Not enough memory", 0); return 0; }
    os88_mem_movable(xt_band, 1);
    xt_pf_band();
    bx_setart2(xt_snd);
    xt_route = xa_init(XT_A2_MUSIC, XT_A2_SFX);
    /* the settings image's audio fields (defaults when there is none): music
     * ON by default on every route, speaker included; the radio starts after
     * the first room has loaded (xt_onwake), so the load does not stutter it */
    xt_files_cfg_load();
    xa_restore(xt_cfg[XT_CFG_ROUTE], xt_cfg[XT_CFG_MUSIC], xt_cfg[XT_CFG_EFFECTS],
        xt_cfg[XT_CFG_REPEAT], xt_cfg[XT_CFG_SHUFFLE], xt_cfg[XT_CFG_TRACK], xt_cfg[XT_CFG_MIDIMAP]);
    if (xt_readonly) { xa_set_music(0); xa_set_sfx(0); }
    xt_win = os88_wm_create(0, OS88_MBAR_H, xt_video.w, xt_video.dock_top - OS88_MBAR_H,
        "Christmas Tree Decorator", &xt_class);
    if (!xt_win) { xa_done(); return 0; }
    xt_pf_minsize();
    os88_menu_set(xt_win, &xt_ui_menus);
    xt_timer_ok = os88_wm_timer(xt_win, 1) == 0;
    xt_start_owed = 1;                  /* the first room: from the first wake,
                                         * which the first paint posts */
    return xt_win;
}

/* The callbacks the runtime names stay resident; their bodies are cold. */
void os88_about(void *win) { ovl_xt_about(win); }
void os88_oncmd(int item, int menu, void *win) { ovl_xt_oncmd(item, menu, win); }
void *os88_main(void) { return ovl_xt_main(); }
