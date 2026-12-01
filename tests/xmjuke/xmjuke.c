/* xmjuke - the game kit's second music player (GKM_V2, SPEC.md 133.8.6) as a
 * jukebox over XMASTREE's Holiday Radio library (apps/xmastree/music/,
 * compiled by tools/os88xmmus.py into this package's one art part). A gate
 * package, not shipped: it lets every route be heard and captured before
 * the player is wired into the game.
 *
 *   Up/Down choose, Enter plays (looping), O plays once, N/B next/previous
 *   P pause / resume in place, S stop, M / X music / effects on and off
 *   R the route choice: Auto, FM, Speaker, MIDI, Off (moves a song in place)
 *   T the MIDI map: GM / MT-32
 *   0..7 the effects
 *   A the TOUR (the captures' script): each track from its start for 8 s,
 *     then track 1 again with pause, resume, a route change and stop, then
 *     every effect - each step at a fixed OS tick after the A. */
#include "os88.h"
#include "gk.h"
#include "../../apps/xmastree/music/xt_tracks.h"

void bx_setup(unsigned seg, void *band, unsigned cap, unsigned artseg, int bpp);

static void *jk_win;
static struct os88_pt jk_org;
static unsigned char jk_band[16];
static int jk_sel, jk_choice, jk_mt32, jk_music = 1, jk_fx = 1, jk_auto = -1;
static unsigned jk_due;
static int jk_meter;
static char jk_line[48];

static const char *const jk_rtname[4] = {"none", "FM", "speaker", "MIDI"};
static const char *const jk_chname[5] = {"Auto", "FM", "Speaker", "MIDI", "Off"};

static void jk_status(void)
{
    int r = gkm_route_now(), av = gkm_avail(), i;
    os88_strcpy(jk_line, "choice ", 40);
    os88_strcpy(jk_line + 7, jk_chname[jk_choice], 10);
    os88_strcpy(jk_line + os88_strlen(jk_line), jk_mt32 ? " MT-32" : " GM", 8);
    os88_strcpy(jk_line + os88_strlen(jk_line), " -> ", 6);
    os88_strcpy(jk_line + os88_strlen(jk_line), jk_rtname[r & 3], 10);
    os88_strcpy(jk_line + os88_strlen(jk_line), "      ", 8);
    os88_font_run(jk_org.x + 8, jk_org.y + 4, jk_line, 0, 15);
    os88_strcpy(jk_line, "has: ", 40);
    os88_strcpy(jk_line + 5, (av & GKM_AV_FM) ? "FM " : "-- ", 4);
    os88_strcpy(jk_line + 8, (av & GKM_AV_MIDI) ? "MPU " : "--- ", 5);
    os88_strcpy(jk_line + 12, (av & GKM_AV_CARD) ? "card" : "spkr", 5);
    os88_strcpy(jk_line + 16, jk_music ? " M:on " : " M:off", 7);
    os88_strcpy(jk_line + 22, jk_fx ? " X:on " : " X:off", 7);
    os88_font_run(jk_org.x + 8, jk_org.y + 14, jk_line, 0, 15);
    jk_line[0] = '[';
    for (i = 0; i < 8; i++)
        jk_line[1 + i] = (char)((jk_meter >> i) & 1 ? '#' : ((jk_meter >> (8 + i)) & 1 ? '=' : '.'));
    jk_line[9] = ']';
    jk_line[10] = 0;
    os88_font_run(jk_org.x + 8, jk_org.y + 24, jk_line, 0, 15);
}
static void jk_rows(void)
{
    int i, p = gkm_playing();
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
static void jk_choose(int c)
{
    jk_choice = c;
    gkm_route(c | (c == GKM_R_MIDI && jk_mt32 ? GKM_R_MT32 : 0));
}
void os88_onkey(int ascii, int scan, void *win)
{
    if (scan == 0x48 && jk_sel > 0) jk_sel--;
    else if (scan == 0x50 && jk_sel < XA_NTRACKS - 1) jk_sel++;
    else if (ascii == 13 || ascii == ' ') gkm_play(jk_sel, 1);
    else if (ascii == 'o' || ascii == 'O') gkm_play(jk_sel, 0);
    else if (ascii == 'n' || ascii == 'N') { jk_sel = (jk_sel + 1) % XA_NTRACKS; gkm_play(jk_sel, 1); }
    else if (ascii == 'b' || ascii == 'B') { jk_sel = (jk_sel + XA_NTRACKS - 1) % XA_NTRACKS; gkm_play(jk_sel, 1); }
    else if (ascii == 'p' || ascii == 'P') { static int pz; pz ^= 1; gkm_pause(pz); }
    else if (ascii == 's' || ascii == 'S') { gkm_stop(); jk_auto = -1; }
    else if (ascii == 'm' || ascii == 'M') { jk_music ^= 1; gkm_volume(jk_music, jk_fx); }
    else if (ascii == 'x' || ascii == 'X') { jk_fx ^= 1; gkm_volume(jk_music, jk_fx); }
    else if (ascii == 'r' || ascii == 'R') jk_choose((jk_choice + 1) % 5);
    else if (ascii == 't' || ascii == 'T') { jk_mt32 ^= 1; jk_choose(jk_choice); }
    else if (ascii == 'a' || ascii == 'A') { jk_auto = 0; jk_due = os88_ticks(); }
    else if (ascii >= '0' && ascii <= '7') gkm_sfx(ascii - '0');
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
        gkm_play(k, 1);
        jk_due += JK_TRACK;
    } else if (k == base) {              /* track 1 again: the in-place checks */
        jk_sel = 0;
        gkm_play(0, 1);
        jk_due += 55;
    } else if (k == base + 1) { gkm_pause(1); jk_due += 18; }
    else if (k == base + 2) { gkm_pause(0); jk_due += 55; }
    else if (k == base + 3) { jk_choose(GKM_R_SPK); jk_due += 55; }
    else if (k == base + 4) { jk_choose(GKM_R_AUTO); jk_due += 55; }
    else if (k == base + 5) { gkm_stop(); jk_due += 18; }
    else if (k < base + 6 + XA_NSFX) { gkm_sfx(k - base - 6); jk_due += 18; }
    else jk_auto = -1;
    jk_redraw(win);
}
void os88_ontimer(void *win)
{
    int m;
    gkm_tick();
    m = gkm_level();
    jk_meter = m;
    jk_tour(win);
    if (os88_wm_clip_set(win) == 0) jk_status();
    os88_wm_timer(win, 1);
}
int os88_onclose(void *win)
{
    (void)win;
    gkm_done();
    return 1;
}
static struct os88_class jk_cls = {OS88_CLASS_LEN, 0,
    os88_t_paint, os88_t_onkey, 0, 0, 0, os88_t_onclose, 0, 0, 0, 0, os88_t_ontimer, 0, 0};
void *os88_main(void)
{
    bx_setup(0, jk_band, sizeof(jk_band), os88_part_seg(0), 1);
    gkm_init(0, 1);
    jk_win = os88_wm_create(60, 30, 300, 160, "Holiday Radio jukebox", &jk_cls);
    if (jk_win) os88_wm_timer(jk_win, 1);
    return jk_win;
}
