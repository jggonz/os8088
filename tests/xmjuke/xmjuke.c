/* xmjuke - the game kit's second music player (GKM_V2, SPEC.md 133.8.6) as a
 * jukebox over XMASTREE's Holiday Radio library (apps/xmastree/music/,
 * compiled by tools/os88xmmus.py into this package's one art part), driven
 * through the SAME radio the game calls (apps/xmastree/xt_audio.c, included
 * below, its cold half in this package's overlay part as in the game's). A
 * gate package, not shipped: every route heard and captured before the
 * player is wired into the game.
 *
 *   Up/Down choose, Enter plays, N/B next/previous, P play/pause in place,
 *   S stop, M / X music / effects on and off, E repeat, H shuffle
 *   R the route choice: Auto, Off, Speaker, FM, MIDI (the settings image's
 *     order; a song moves in place)
 *   T the MIDI map: GM / MT-32
 *   0..7 the effects (rate-limited, xa_sfx)
 *   A the TOUR (the captures' script): each track from its start for 8 s,
 *     then track 1 again with pause, resume, a route change, music off (2 s)
 *     and on, and stop, then every effect - each step at a fixed OS tick
 *     after the A. */
#include "os88.h"
#include "gk.h"
#include "../../apps/xmastree/xt_audio.c"

void bx_setup(unsigned seg, void *band, unsigned cap, unsigned artseg, int bpp);

static void *jk_win;
static struct os88_pt jk_org;
static unsigned char jk_band[16];
static int jk_sel, jk_auto = -1;
static unsigned jk_due;
static char jk_line[48];

static const char *const jk_chname[XA_NROUTES] = {"Auto", "Off", "Speaker", "FM", "MIDI"};

static void jk_cat(const char *t)
{
    os88_strcpy(jk_line + os88_strlen(jk_line), t, 40 - os88_strlen(jk_line));
}
static void jk_status(void)
{
    int i, m = xa_voices(), c;
    jk_line[0] = 0;
    jk_cat(jk_chname[xa_route()]);
    jk_cat(xa_mt32() ? " MT-32 -> " : " -> ");
    jk_cat(xa_route_name());
    jk_cat("            ");
    os88_font_run(jk_org.x + 8, jk_org.y + 4, jk_line, 0, 15);
    jk_line[0] = 0;
    for (c = 0; c < XA_NROUTES; c++) jk_cat(xa_route_ok(c) ? "+" : "-");
    jk_cat(xa_music() ? " M:on " : " M:off");
    jk_cat(xa_sfx_on() ? " X:on " : " X:off");
    jk_cat(xa_repeat() ? " rep" : " ---");
    jk_cat(xa_shuffle() ? " shf" : " ---");
    os88_font_run(jk_org.x + 8, jk_org.y + 14, jk_line, 0, 15);
    jk_line[0] = '[';
    for (i = 0; i < 8; i++)
        jk_line[1 + i] = (char)((m >> i) & 1 ? '#' : ((m >> (8 + i)) & 1 ? '=' : '.'));
    jk_line[9] = ']';
    for (i = 0; i < 8; i++) jk_line[10 + i] = (char)(i < xa_level() ? '|' : ' ');
    jk_line[18] = (char)("SPZ"[xa_state()]);
    jk_line[19] = 0;
    os88_font_run(jk_org.x + 8, jk_org.y + 24, jk_line, 0, 15);
}
static void jk_rows(void)
{
    int i, p = xa_state() == XA_ST_STOP ? -1 : xa_track();
    for (i = 0; i < XA_NTRACKS; i++) {
        jk_line[0] = (char)(i == jk_sel ? '>' : ' ');
        jk_line[1] = (char)(p == i ? '*' : ' ');
        os88_strcpy(jk_line + 2, xa_titles[i], 26);
        while (os88_strlen(jk_line) < 27) os88_strcpy(jk_line + os88_strlen(jk_line), " ", 2);
        os88_font_run(jk_org.x + 8, jk_org.y + 38 + i * 10, jk_line, 0, 15);
    }
}
void os88_paint(void *win)
{
    os88_wm_content(win, &jk_org);
    jk_status();
    jk_rows();
}
static void jk_redraw(void *win)
{
    if (os88_wm_clip_set(win) == 0) os88_paint(win);
}
void os88_onkey(int ascii, int scan, void *win)
{
    if (scan == 0x48 && jk_sel > 0) jk_sel--;
    else if (scan == 0x50 && jk_sel < XA_NTRACKS - 1) jk_sel++;
    else if (ascii == 13 || ascii == ' ') xa_play(jk_sel);
    else if (ascii == 'n' || ascii == 'N') { xa_next(); jk_sel = xa_track(); }
    else if (ascii == 'b' || ascii == 'B') { xa_prev(); jk_sel = xa_track(); }
    else if (ascii == 'p' || ascii == 'P') xa_toggle();
    else if (ascii == 's' || ascii == 'S') { xa_stop(); jk_auto = -1; }
    else if (ascii == 'm' || ascii == 'M') xa_set_music(!xa_music());
    else if (ascii == 'x' || ascii == 'X') xa_set_sfx(!xa_sfx_on());
    else if (ascii == 'e' || ascii == 'E') xa_set_repeat(!xa_repeat());
    else if (ascii == 'h' || ascii == 'H') xa_set_shuffle(!xa_shuffle());
    else if (ascii == 'r' || ascii == 'R') xa_set_route((xa_route() + 1) % XA_NROUTES);
    else if (ascii == 't' || ascii == 'T') xa_set_mt32(!xa_mt32());
    else if (ascii == 'a' || ascii == 'A') { jk_auto = 0; jk_due = os88_ticks(); }
    else if (ascii >= '0' && ascii <= '7') xa_sfx(ascii - '0');
    else return;
    jk_redraw(win);
}
/* THE TOUR: step k at a fixed tick after A (146 ticks = 8.0 s a track). */
#define JK_TRACK 146
static void jk_tour(void *win)
{
    int k = jk_auto, base = XA_NTRACKS;
    if (k < 0 || (int)(os88_ticks() - jk_due) < 0) return;
    jk_auto++;
    if (k < base) {                      /* each track from its start */
        jk_sel = k;
        xa_play(k);
        jk_due += JK_TRACK;
    } else if (k == base) {              /* track 1 again: the in-place checks */
        jk_sel = 0;
        xa_play(0);
        jk_due += 55;
    } else if (k == base + 1) { xa_pause(1); jk_due += 18; }
    else if (k == base + 2) { xa_pause(0); jk_due += 55; }
    else if (k == base + 3) { xa_set_route(XA_R_SPK); jk_due += 55; }
    else if (k == base + 4) { xa_set_route(XA_R_AUTO); jk_due += 55; }
    else if (k == base + 5) { xa_set_music(0); jk_due += 36; }    /* mute: silence */
    else if (k == base + 6) { xa_set_music(1); jk_due += 36; }    /* the track again */
    else if (k == base + 7) { xa_stop(); jk_due += 18; }
    else if (k < base + 8 + XA_NSFX) { xa_sfx(k - base - 8); jk_due += 18; }
    else jk_auto = -1;
    jk_redraw(win);
}
void os88_ontimer(void *win)
{
    gkm_tick();
    xa_tick();
    jk_tour(win);
    if (os88_wm_clip_set(win) == 0) jk_status();
    os88_wm_timer(win, 1);
}
int os88_onclose(void *win)
{
    (void)win;
    xa_done();
    return 1;
}
static struct os88_class jk_cls = {OS88_CLASS_LEN, 0,
    os88_t_paint, os88_t_onkey, 0, 0, 0, os88_t_onclose, 0, 0, 0, 0, os88_t_ontimer, 0, 0};
void *os88_main(void)
{
    bx_setup(0, jk_band, sizeof(jk_band), os88_part_seg(0), 1);
    xa_init(0, 1);
    jk_win = os88_wm_create(60, 30, 300, 160, "Holiday Radio jukebox", &jk_cls);
    if (jk_win) os88_wm_timer(jk_win, 1);
    return jk_win;
}
