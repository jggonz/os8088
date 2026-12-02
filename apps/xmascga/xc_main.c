/* xc_main.c - XMASCGA's shell (XMASTREE-SPEC 14.1, 14.3, 14.5; SPEC.md 53).
 * Colour-CGA lane.
 *
 * The program's whole life after its launch checks is ONE os88_fsx_run
 * bracket. os88_main refuses where the mode is not offered (Hercules, a
 * crowded heap, kern_small's machine) in plain words, claims the frame, sets
 * up the music and makes a small window - the bracket needs a window to
 * belong to. Its first wake takes the gfx lock and enters the bracket; the
 * entry sets CGA 320 x 200 four-colour, the palette, and runs the loop
 * below until the user leaves. Returning is the only exit: the kernel puts
 * the desktop mode, palette and clock back (SPEC.md 53.6). The wake then
 * starts XMASTREE.O88 with the scene when the user chose "Back to the
 * window", and closes the window.
 *
 * Inside the bracket: no desktop drawing slot, ever; keys from
 * os88_fsx_key, the mouse from os88_mouse with the buttons edge-detected
 * here; the clock polled (os88_ticks, gkm_tick) and the idle loop paced by
 * the vertical retrace. The entry is resident; it calls the eager overlay. */

void *xc_win;
unsigned char xc_kind;
int xc_swapped;
static int xc_wait;                     /* ticks*2 waited for the starter to close */
static int xc_started, xc_closing, xc_fail;
static unsigned xc_snd;
static unsigned char xc_fsi[OS88_FSI_SIZE];
static struct os88_video xc_video;
static struct os88_mouse xc_mouse;
static int xc_mbtn = 1;
static int xc_mlx = -1, xc_mly = -1;    /* where the mouse was last seen */
static int xc_tick_armed;                 /* held at entry: no click until released */

static int ovl_xc_prepare(void);
static void xc_refuse(const char *why);
static const char *ovl_xc_to_window(void);
static int ovl_xc_reenter(void);
static const char xc_m_refused[] = "XMASTREE.O88 would not start.";

/* ---- what the shared sources expect of their host --------------------------- */
XTWord xt_rows = XC_H;                  /* the pack swap records it */
int xt_depth_mono(void) { return 2; }   /* every art read is depth 2 */
unsigned xt_band;                       /* the pack reader's sector: in the frame's claim */
void xc_band_fix(void) { if (!xt_band && xc_fseg) xt_band = os88_seg_sub(xc_fseg, XC_BAND_PARA, 32); }
void xt_busy_hook(int on) { if (on) xc_band_fix(); }
void xt_base_decimate(unsigned base, int planes, int rows) { (void)base; (void)planes; (void)rows; }
void xt_alertdone(int button) { (void)button; }
void xt_pf_noop(void) { }
/* the reader asks for a wake when a split load (MIDI route) had to undo its
 * half-done room swap: the loop re-reads the owed room on its next pass */
static int xc_kick;
void xt_kick(void) { xc_kick = 1; }
/* polled from the loop and between a load's rows; TICK is the longest gap
 * between two polls, which is what decides a stuck note (gkmus re-arms per
 * poll) */
void xt_music_tick(void)
{
    if (xc_tick_armed) xt_pf_span(xt_loading ? XT_PF_TICKLOAD : XT_PF_TICK, XT_PF_TICK);
    xt_pf_mark(XT_PF_TICK);
    xc_tick_armed = 1;
    gkm_tick(); xa_tick();
}

/* ---- the loop ------------------------------------------------------------------ */
/* the mouse in desktop pixels -> the 320 x 200 screen */
static void xc_poll_mouse(void)
{
    int mx, my, down, b;
    os88_mouse(&xc_mouse);
    mx = xc_muldiv(xc_mouse.x, XC_W, xc_video.w);
    my = xc_muldiv(xc_mouse.y, XC_H, xc_video.h);
    if (mx > XC_W - 1) mx = XC_W - 1;
    if (my > XC_H - 1) my = XC_H - 1;
    b = xc_mouse.btn & 3;
    /* only when the MOUSE moved: the arrow keys move the pointer too, and
     * comparing with xc_px would put it back under the mouse every poll */
    if (mx != xc_mlx || my != xc_mly) {
        xc_mlx = mx; xc_mly = my;
        if (xc_screen == XC_S_CELEB && !xc_pon) { xc_px = mx; xc_py = my; }
        else { xc_ptr_move(mx, my); xc_ui_drag(mx, my); }
    }
    down = b & ~xc_mbtn;
    if (down) xc_pf_input();
    if (down || (xc_mbtn & ~b)) xc_ui_click(mx, my, down, xc_mbtn & ~b);
    xc_mbtn = b;
}

/* The exclusive main (SPEC.md 53.1): resident, entered by the kernel through
 * wm_pkgcall. Returns to leave. */
void xc_entry(void)
{
    int k;
    if (os88_fsx_mode(OS88_FSXM_CGA320, xc_fsi) != 0) { xc_fail = 1; return; }
    xc_vseg = xc_fsi[OS88_FSI_SEG] | (xc_fsi[OS88_FSI_SEG + 1] << 8);
    if (xc_fsi[OS88_FSI_W] != 64 || xc_fsi[OS88_FSI_W + 1] != 1 || xc_fsi[OS88_FSI_H] != 200
        || xc_fsi[OS88_FSI_H + 1] || xc_fsi[OS88_FSI_BPP] != 2 || xc_fsi[OS88_FSI_STRIDE] != 80
        || xc_fsi[OS88_FSI_BSTEP] != 0 || xc_fsi[OS88_FSI_BSTEP + 1] != 0x20) { xc_fail = 2; return; }
    xc_palette();
    ovl_xc_begin();
    while (!xc_quit) {
        k = os88_fsx_key(0);
        if (k) { xc_pf_input(); xc_ui_key(k); }
        xc_poll_mouse();
        xt_music_tick();
        xc_fx_tick();
        if (xc_kick) { xc_kick = 0; ovl_xc_owed(); }
        xc_ui_tick();
        if (xc_busy_q()) xc_drain();
        else os88_fsx_wait(OS88_FSXW_VSYNC);
    }
    xc_ptr_hide();
    ovl_xc_end();
}

/* ---- callbacks ----------------------------------------------------------------- */
/* A refusal from the wake: a toast lives no longer than the instance that
 * raised it (the loader re-homes only an ENTRY's), so the small window stays
 * up four seconds saying it, then closes itself. */
static const char *xc_wmsg;

static void xc_say(void *win)
{
    static struct os88_pt o;
    os88_wm_content(win, &o);
    os88_font_run(o.x + 8, o.y + 8, "Colour screen:", OS88_BLACK, OS88_WHITE);
    os88_font_run(o.x + 8, o.y + 20, xc_wmsg, OS88_BLACK, OS88_WHITE);
}

void os88_paint(void *win) { if (xc_wmsg) xc_say(win); }   /* else the kernel's fill */

static void xc_refuse(const char *why)
{
    xc_wmsg = why;
    os88_toast(why, 0);
    os88_gfx_lock();
    xc_say(xc_win);
    os88_gfx_unlock();
}

/* the timer is either the refusal's close (xc_wmsg) or the wait for the
 * window that started us to finish closing (xc_wait) */
void os88_ontimer(void *win)
{
    if (win != xc_win || xc_closing) return;
    if (!xc_started && !xc_wmsg) { os88_wm_wake(xc_win); return; }
    xc_closing = 1;
    os88_wm_close(xc_win);
}

/* everything art: before handing over (the window loads into the same
 * memory while we are still open) and at close */
static void xc_free_art(void)
{
    xc_preview_drop();
    xt_bank_close();
    if (xt_base) { os88_mem_free(xt_base); xt_base = 0; }
    if (xt_tree_seg) { os88_mem_free(xt_tree_seg); xt_tree_seg = 0; }
    if (xc_fseg) { os88_mem_free(xc_fseg); xc_fseg = 0; xt_band = 0; }
}

void os88_onwake(void *win)
{
    int r;
    const char *m;
    if (xc_started || win != xc_win || xc_closing) return;
    /* The window that started us (14.5) closed itself from its own wake, but
     * its close completes on this UI task AFTER our wake returns - inside the
     * bracket it would complete only when we leave, after we had started the
     * window again (a second copy, read-only, short of memory). So: give the
     * task back, two ticks at a time, until no XMASTREE window is left or
     * about 3 s have passed. kern_small has no timer: straight on. */
    if (xc_swapped && xc_wait < 30 && xt_other_instance()
        && os88_wm_timer(xc_win, 2) == 0) { xc_wait++; return; }
    xc_started = 1;
    xt_readonly = (XTByte)xt_other_instance();
    r = ovl_xc_prepare();
    while (r == 0) {
        os88_gfx_lock();
        r = os88_fsx_run(xc_entry, xc_win, 0);
        os88_gfx_unlock();
        if (r != 0) xc_fail = 3;
        if (xc_fail == 1 || xc_fail == 3) xc_refuse("The screen is busy");
        else if (xc_fail == 2) xc_refuse("Mode refused");
        else if (xc_after == 1 && (m = ovl_xc_to_window()) != 0) {
            /* qa2-19: the window would not start (memory, a refusal) after
             * the probe said it was there - nothing is lost: back into the
             * editor with the scene, saying why */
            if (ovl_xc_reenter() == 0) { xc_back_msg = m; continue; }
            xc_refuse(m == xc_m_refused ? "XMASTREE would not start" : m);  /* a toast is 24 */
        }
        break;
    }
    if (xc_wmsg && os88_wm_timer(xc_win, 73) == 0) return;   /* ontimer closes */
    xc_closing = 1;
    os88_wm_close(xc_win);
}

int os88_onclose(void *win)
{
    (void)win;
    xc_closing = 1;
    xa_done();
    xc_free_art();
    return 1;
}

/* inside a compaction: assignments only (SPEC.md 66) */
void os88_onmove(unsigned was, unsigned now)
{
    if (xc_fseg == was) { xc_fseg = now; xt_band = 0; }    /* xc_band_fix re-derives it */
    if (xt_base == was) xt_base = now;
    if (xt_tree_seg == was) xt_tree_seg = now;
    if (xc_pre_seg == was) xc_pre_seg = now;
    xc_snd = os88_part_seg(XC_P_SOUND);
    bx_setart2(xc_snd);
}

static struct os88_class xc_class = {OS88_CLASS_LEN, OS88_WF_NOANIM,
    os88_t_paint, 0, 0, 0, os88_t_onwake, os88_t_onclose, 0, 0, 0, 0, os88_t_ontimer, 0, 0};

/* ---- cold: the launch checks and the work the wake does (the overlay) -------- */
static void *ovl_xc_main(void)
{
    static int kind;
    int caps;
    xc_swapped = xt_swap_arg();         /* first: os88_arg_file is read-and-clear */
    os88_video(&xc_video);
    caps = os88_fsx_caps(0, &kind);
    if (!(caps & (1 << OS88_FSXM_CGA320))) { os88_toast("Needs a CGA, EGA or VGA", 0); return 0; }
    xc_kind = (unsigned char)kind;
    if (xc_font_copy() != 0) { os88_toast("No 8x8 font", 0); return 0; }
    xp_init();
    xc_snd = os88_part_seg(XC_P_SOUND);
    if (!xc_snd) { os88_toast("Not enough memory", 0); return 0; }
    bx_setart2(xc_snd);
    xa_init(XT_A2_MUSIC, XT_A2_SFX);
    xt_files_cfg_load();
    xa_restore(xt_cfg[XT_CFG_ROUTE], xt_cfg[XT_CFG_MUSIC], xt_cfg[XT_CFG_EFFECTS],
        xt_cfg[XT_CFG_REPEAT], xt_cfg[XT_CFG_SHUFFLE], xt_cfg[XT_CFG_TRACK], xt_cfg[XT_CFG_MIDIMAP]);
    xt_quality = xt_cfg[XT_CFG_QUALITY] < 4 ? xt_cfg[XT_CFG_QUALITY] : XT_Q_AUTO;
    xc_win = os88_wm_create((xc_video.w - 288) >> 1, (xc_video.h - 56) >> 1, 288, 56,
        "Tree Decorator: colour", &xc_class);
    if (!xc_win) { xa_done(); return 0; }
    os88_wm_wake(xc_win);
    return xc_win;
}

/* From the first wake, lock free, desktop still up: the memory, the frame,
 * the decoration bank and (when the window handed us its scene) that scene,
 * so every refusal is a toast on the desktop rather than a screen that
 * cannot say it. kern_small's 128 KB machine refuses here (14.1). 0 = go. */
static int ovl_xc_prepare(void)
{
    if (os88_mem_total_kb() < XC_MIN_FREE_KB) { xc_refuse("Needs more free memory"); return -1; }
    xc_fseg = os88_mem_claim_p(XC_FRAME_PARAS);
    if (!xc_fseg) { xc_refuse("Not enough memory"); return -1; }
    os88_mem_movable(xc_fseg, 1);
    xc_band_fix();
    if (xt_bank_open() != 0) { xc_refuse("Cannot read XTDEC4.BIN"); return -1; }
    ovl_xc_palette_build();
    if (xc_swapped) {                   /* step 1 (qa2-17): read and deleted now */
        xc_img = (int)ovl_xt_swap_fetch();
        xc_img_slot = xt_sw_slot; xc_img_dirty = xt_sw_dirty;
        if (!xc_img) xc_img_lost = 1;
    }
    return 0;
}

const char *xc_back_msg;

/* the frame and the bank again after ovl_xc_to_window let them go and the
 * window refused (qa2-19); the hand-off file it wrote is withdrawn, so the
 * window never opens a scene that went on here. 0 = re-enter the bracket. */
static int ovl_xc_reenter(void)
{
    if (xt_data_enter() == 0) { os88_file_delete(xt_sw_name); xt_data_back(); }
    xc_quit = 0; xc_after = 0;
    xc_fseg = os88_mem_claim_p(XC_FRAME_PARAS);
    if (!xc_fseg) return -1;
    os88_mem_movable(xc_fseg, 1);
    xc_band_fix();
    if (xt_bank_open() != 0) return -1;
    ovl_xc_palette_build();
    xp_owed = 1;                        /* the room and tree: xc_kick's reload */
    return 0;
}

/* "Back to the window" (14.5): XMASTREE.O88 from the launch folder, with the
 * scene when there is one. Lock free (OSAPI_PKG_START). 0 = it started, else
 * what to say. */
static const char *ovl_xc_to_window(void)
{
    static struct os88_place here;
    int r;
    /* the window must be there before anything is let go (qa2-11's mirror) */
    r = ovl_xt_swap_ready("XMASTREE.O88", &xt_home);
    if (r == XT_SW_MISSING) return "XMASTREE.O88 not found";
    if (r) return xc_ferr(XT_F_NOMEDIA);
    xc_free_art();                      /* the window loads beside us */
    if (xt_room && xt_tree) r = xt_swap_give("XMASTREE.O88", &xt_home);
    else {
        os88_file_here(&here);
        if (os88_file_goto_q_mark(xt_home.clus, xt_home.vol) != 0) return "Insert the program disk";
        r = xt_sw_why(xt_pkg_start("XMASTREE.O88", 0));
        if (r == XT_SW_MISSING) r = XT_SW_REFUSED;     /* probed: LD_EBAD is a refusal (qa2-21) */
        os88_file_goto_q_mark(here.clus, here.vol);
    }
    if (r == XT_F_OK) return 0;
    if (r == XT_SW_MISSING) return "XMASTREE.O88 not found";
    if (r == XT_SW_NOMEM) return "Not enough memory";
    if (r == XT_SW_REFUSED) return xc_m_refused;
    if (r == XT_F_NOFOLDER) return "No SYSTEM\\APPDATA folder";
    if (r == XT_F_NOMEDIA) return "Insert the program disk";
    return "Cannot pass the scene";
}

void *os88_main(void) { return ovl_xc_main(); }
