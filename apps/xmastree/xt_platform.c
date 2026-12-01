/* xt_platform.c - the native shell: window, menus, callbacks and the paint
 * strip loop (SPEC.md 140, docs/XMASTREE-SPEC.md). Modelled on
 * apps/boratype/bt_platform.c (lifecycle, onmove, fullscreen) and
 * apps/byteopoly/bp_app.c (desktop-sized window, menus). Started by the
 * skeleton; the Runtime lane owns it from here.
 *
 * Everything on the glass goes through the band core and the game kit: each
 * strip is composed in the 16 KB band and put down with one bx_out, so no
 * pixel is written twice and no raw gfx call is made from here. Resident:
 * every callback a key, click or tick reaches. Cold (ovl_*): launch, the
 * menu commands and the About card. */

int xt_readonly;
static void *xt_win;
static unsigned xt_band, xt_art, xt_snd;
static int xt_bpp, xt_setup_bpp = -1;
static int xt_full, xt_about_up, xt_timer_ok, xt_closing, xt_route;
static struct os88_video xt_video;
static struct os88_pt xt_org;
static struct os88_size xt_sz;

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
static const char *xt_file_items[] = {"Quit  Ctrl+Q"};
static const char *xt_deco_items[] = {"\001Choose a room...", "\001Choose a tree..."};
static const char *xt_music_items[] = {"Play", "Stop"};
static const char *xt_help_items[] = {"About Tree Decorator"}; /* the full name ran off a VGA screen */
static struct os88_menuset xt_menus = {"Tree Decorator", 0, 4,
    {{"File", xt_file_items, 1}, {"Decorate", xt_deco_items, 2},
     {"Music", xt_music_items, 2}, {"Help", xt_help_items, 1}}};

/* ---- painting ------------------------------------------------------------ */
/* The band and the kit's colours for the window's CURRENT display: bx_setup
 * at every paint (the art part may have moved since; onmove may not call the
 * kernel), gk_init and the theme only when the depth changed. */
static void xt_pf_setup(void)
{
    bx_setup(xt_band, 0, XT_BAND_BYTES, xt_art, xt_bpp);
    if (xt_setup_bpp != xt_bpp) {
        gk_init(xt_bpp);
        gk_theme(xt_bpp >= 4 ? xt_roles : 0);
        xt_setup_bpp = xt_bpp;
    }
}

static const char *xt_pf_route(void)
{
    if (xt_readonly) return "Read-only: another copy is open";
    if (xt_route == GKM_FM) return "Music: FM synthesis";
    if (xt_route == GKM_SPK) return "Music: PC speaker";
    return "Music: no sound device";
}

/* One strip's face: the room (renderer seam), then the title panel. Every
 * call clips to the strip, so the panel is drawn whole for each strip. */
static void xt_pf_compose(int cx, int cy, int cw, int ch)
{
    int pw, ph, px, py, top, ink;
    xt_room_strip(cx, cy, cw, ch);
    pw = cw - 48; if (pw > 448) pw = 448; if (pw < 200) pw = cw - 8;
    ph = ch - 48; if (ph > 168) ph = 168; if (ph < 96) ph = ch - 8;
    px = cx + (cw - pw) / 2;
    py = cy + (ch - ph) / 2;
    top = gk_panel(px, py, pw, ph, 22, "Christmas Tree Decorator", XT_F_BIG16, GK_SHADOW);
    ink = gk_role(GK_R_TEXT);
    bx_spr(px + (pw - 16) / 2, top + 8, XT_S_STAR);
    gk_textbox(px + 8, top + 30, pw - 16, 16, "Your room, your tree, your decorations.",
        ink, XT_F_TEXT13, GK_CENTRE | GK_FIT);
    gk_textbox(px + 8, top + 50, pw - 16, 16, xt_pf_route(), ink, XT_F_TEXT13, GK_CENTRE | GK_FIT);
    gk_textbox(px + 8, top + 74, pw - 16, 12, "F full screen    Esc leave it    Ctrl+Q quit",
        ink, XT_F_TEXT10, GK_CENTRE | GK_FIT);
}

/* The whole content box, in strips the band holds (Boratype's tf_render
 * loop, apps/boratype/bt_face.c:701-721). x and w are widened to multiples
 * of 8; bx_out clips to the window. */
static void xt_pf_paint(void)
{
    int x, y, w, bottom, rows, n;
    os88_wm_content(xt_win, &xt_org);
    if (os88_wm_geom(xt_win, &xt_sz) != 0) return;
    os88_wm_display(xt_win, &xt_video);
    xt_bpp = xt_video.bpp;
    xt_pf_setup();
    x = xt_org.x & ~7;
    w = (xt_org.x - x + xt_sz.w + 7) & ~7;
    y = xt_org.y;
    bottom = y + xt_sz.h;
    rows = bx_rows(x, y, w, xt_sz.h);
    if (rows <= 0) return;
    while (y < bottom) {
        n = bottom - y;
        if (n > rows) n = rows;
        bx_new(x, y, w, n, XT_C_NAVY);
        xt_pf_compose(xt_org.x, xt_org.y, xt_sz.w, xt_sz.h);
        bx_out();
        y += n;
    }
}

/* A self-initiated repaint from a lock-held callback: arm the clip first. */
static void xt_pf_redraw(void)
{
    if (!xt_win || os88_wm_clip_set(xt_win) != 0) return;
    xt_pf_paint();
    if (xt_about_up) os88_about_card_d(xt_win, xt_about_lines);
    os88_wm_grow(xt_win);
}

void os88_paint(void *win)
{
    xt_pf_paint();
    if (xt_about_up) os88_about_card_d(win, xt_about_lines);
    os88_wm_grow(win);
}

/* ---- commands --------------------------------------------------------------- */
static void xt_pf_quit(void)
{
    os88_onclose(xt_win);
    os88_wm_close(xt_win);
}

/* SPEC.md 11.2's latch: the kernel repaints the window whole either way. */
static void xt_pf_fullscreen(int on)
{
    if (on == xt_full) return;
    if (os88_fullscreen(xt_win, on) == 0) xt_full = on;
    else os88_toast("Full screen is busy", 0);
}

static void xt_pf_music(int play)
{
    if (play && !xt_readonly) gkm_play(0, 1);
    else gkm_stop();
}

/* ---- callbacks ------------------------------------------------------------- */
void os88_onkey(int ascii, int scan, void *win)
{
    (void)win;
    if (ascii == 17) { xt_pf_quit(); return; }              /* Ctrl+Q */
    if (!ascii && scan == OS88_SCAN_ENTER) {                /* Alt+Enter, ascii 0 */
        xt_pf_fullscreen(!xt_full); return;
    }
    if (xt_about_up) { xt_about_up = 0; xt_pf_redraw(); return; }
    if (ascii == 'f' || ascii == 'F') { xt_pf_fullscreen(!xt_full); return; }
    if (ascii == 27) { if (xt_full) xt_pf_fullscreen(0); return; }
    if (xt_ui_key(ascii, scan)) xt_pf_redraw();
}

void os88_onclick(int x, int y, void *win)
{
    (void)win;
    if (xt_about_up) { xt_about_up = 0; xt_pf_redraw(); return; }
    if (xt_ui_click(x, y)) xt_pf_redraw();
}

void os88_onmouseup(int x, int y, void *win)
{
    (void)win;
    xt_ui_mouseup(x, y);
}

/* The window was resized or landed on another display (SPEC.md 11.98): ask
 * the depth again; a full repaint follows, so nothing is drawn here. */
void os88_onresize(int w, int h, void *win)
{
    (void)w; (void)h;
    os88_wm_display(win, &xt_video);
    if (xt_video.bpp != xt_bpp) { xt_bpp = xt_video.bpp; xt_setup_bpp = -1; }
}

/* One-shot: re-armed every tick (gk.h: gkm_tick belongs here). */
void os88_ontimer(void *win)
{
    gkm_tick();
    xt_tick();
    os88_wm_timer(win, 1);
}

void os88_onwake(void *win)
{
    (void)win;
    xt_wake();
}

int os88_onclose(void *win)
{
    if (xt_closing) return 1;
    xt_closing = 1;
    os88_wm_timer(win, 0);
    gkm_done();
    if (xt_full) { xt_full = 0; os88_fullscreen(win, 0); }
    return 1;
}

/* Inside a compaction: assignments only (SPEC.md 66). The band is ours; the
 * eager carve moves as one, so re-read the runtime's relocated part rows.
 * The core art reaches bx_setup at the next paint; the sound bank is read by
 * gkm_tick between paints, so it is re-pointed now. */
void os88_onmove(unsigned was, unsigned now)
{
    if (xt_band == was) { xt_band = now; bx_bseg = now; }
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
    if (menu == 0) xt_pf_quit();
    else if (menu == 2) { xt_pf_music(item == 0); xt_pf_redraw(); }
    else if (menu == 3) ovl_xt_about(win);
}

static void *ovl_xt_main(void)
{
    /* kern_small's 128KB machine (and a crowded heap) refuses here, in plain
     * words, before anything is claimed (XMASTREE-SPEC: kern_small). */
    if (os88_mem_total_kb() < XT_MIN_FREE_KB) { os88_toast("Needs more free memory", 0); return 0; }
    xt_readonly = xt_other_instance();
    os88_video(&xt_video);
    xt_bpp = xt_video.bpp;
    os88_key_down(OS88_SCAN_ALT);       /* arms the kernel's Alt+Enter latch */
    xt_art = os88_part_seg(0);
    xt_snd = os88_part_seg(1);
    xt_band = os88_mem_claim_p(XT_BAND_PARAS);
    if (!xt_band || !xt_art || !xt_snd) { os88_toast("Not enough memory", 0); return 0; }
    os88_mem_movable(xt_band, 1);
    xt_pf_setup();
    bx_setart2(xt_snd);
    xt_route = gkm_init(XT_A2_MUSIC, XT_A2_SFX);
    if (xt_readonly) gkm_volume(0, 0);
    xt_win = os88_wm_create(0, OS88_MBAR_H, xt_video.w, xt_video.dock_top - OS88_MBAR_H,
        "Christmas Tree Decorator", &xt_class);
    if (!xt_win) { gkm_done(); return 0; }
    os88_wm_minsize(xt_win, XT_MIN_W, XT_MIN_H);
    os88_menu_set(xt_win, &xt_menus);
    xt_timer_ok = os88_wm_timer(xt_win, 1) == 0;
    return xt_win;
}

/* The callbacks the runtime names stay resident; their bodies are cold. */
void os88_about(void *win) { ovl_xt_about(win); }
void os88_oncmd(int item, int menu, void *win) { ovl_xt_oncmd(item, menu, win); }
void *os88_main(void) { return ovl_xt_main(); }
