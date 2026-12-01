/* xa_hosttest.c - apps/xmastree/xt_audio.c compiled for the HOST over a
 * stub player, under ASan/UBSan (tests/unit/t_xaudio.py builds and runs
 * it). The stub models only what xt_audio.c relies on: gkm_play makes a
 * song current unless music is off or the route is Off, a once-song ends
 * after its length in ticks, gkm_volume(0, ...) stops, gkm_pause freezes.
 * What it checks is the RADIO's logic - the guest looks (xmjukespk/fm/midi)
 * check the sound. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define GKM_NONE 0
#define GKM_FM 1
#define GKM_SPK 2
#define GKM_MIDI 3
#define GKM_R_AUTO 0
#define GKM_R_FM 1
#define GKM_R_SPK 2
#define GKM_R_MIDI 3
#define GKM_R_OFF 4
#define GKM_R_MT32 8
#define GKM_AV_FM 1
#define GKM_AV_SPK 2
#define GKM_AV_MIDI 4
#define GKM_AV_CARD 8

static unsigned now;                    /* the OS tick */
static int cur = -1, loop, left, on = 3, ovr, pz, avail = GKM_AV_SPK, sfx_calls, last_sfx = -1;
static int plays, stops;

unsigned os88_ticks(void) { return now; }
int gkm_init(int a, int b) { (void)a; (void)b; return GKM_SPK; }
int gkm_route_now(void) { return (ovr & 7) == GKM_R_OFF ? GKM_NONE : ((ovr & 7) == GKM_R_MIDI ? GKM_MIDI : GKM_SPK); }
void gkm_stop(void) { cur = -1; pz = 0; stops++; }
void gkm_play(int s, int l)
{
    gkm_stop();
    if (!(on & 1) || gkm_route_now() == GKM_NONE) return;
    cur = s; loop = l; left = 40 + s; plays++;
}
int gkm_playing(void) { return cur; }
void gkm_volume(int m, int f) { on = (m ? 1 : 0) | (f ? 2 : 0); if (!m) gkm_stop(); }
void gkm_pause(int p) { if (cur >= 0) pz = p; }
int gkm_route(int c) { ovr = c; if (cur >= 0 && !pz && gkm_route_now() == GKM_NONE) gkm_stop(); return gkm_route_now(); }
int gkm_avail(void) { return avail; }
int gkm_level(void) { return cur >= 0 && !pz ? 0x0301 : 0; }
void gkm_sfx(int id) { sfx_calls++; last_sfx = id; }
void gkm_done(void) { gkm_stop(); }
static void tick(void)                  /* gkm_tick's model, then the radio's */
{
    now++;
    if (cur >= 0 && !pz && --left <= 0) { if (loop) left = 40 + cur; else cur = -1; }
}

#include "../../apps/xmastree/xt_audio.c"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

static void run(int n) { while (n--) { tick(); xa_tick(); } }

int main(void)
{
    int i, k, seen[XA_NTRACKS];

    CHECK(xa_init(256, 257) == GKM_SPK);
    CHECK(xa_state() == XA_ST_STOP && xa_music() && xa_sfx_on() && xa_route() == XA_R_AUTO);
    /* the radio plays on through the list, wrapping */
    xa_start();
    CHECK(xa_state() == XA_ST_PLAY && gkm_playing() == 0);
    for (i = 0; i < XA_NTRACKS + 1; i++) {
        k = xa_track();
        run(40 + k + 1);
        CHECK(xa_track() == (k + 1) % XA_NTRACKS && gkm_playing() == xa_track());
    }
    /* repeat holds the track */
    xa_set_repeat(1);
    k = xa_track();
    run(200);
    CHECK(xa_track() == k);
    xa_set_repeat(0);
    /* shuffle: never the same track twice running, every track reached */
    memset(seen, 0, sizeof(seen));
    xa_set_shuffle(1);
    for (i = 0; i < 400; i++) {
        k = xa_track();
        xa_next();
        CHECK(xa_track() != k && (unsigned)xa_track() < XA_NTRACKS);
        seen[xa_track()]++;
    }
    for (i = 0; i < XA_NTRACKS; i++) CHECK(seen[i] > 0);
    /* previous walks the history back, then the list */
    xa_set_shuffle(0);
    xa_play(2); xa_play(5); xa_play(7);
    xa_prev(); CHECK(xa_track() == 5);
    xa_prev(); CHECK(xa_track() == 2);
    /* pause keeps the place; stop and play; toggle */
    xa_play(3);
    run(5);
    xa_toggle(); CHECK(xa_state() == XA_ST_PAUSE && pz == 1);
    run(500); CHECK(xa_track() == 3 && gkm_playing() == 3);      /* frozen, not advanced */
    xa_toggle(); CHECK(xa_state() == XA_ST_PLAY && pz == 0 && gkm_playing() == 3);
    xa_stop(); CHECK(xa_state() == XA_ST_STOP && gkm_playing() < 0);
    run(300); CHECK(gkm_playing() < 0 && xa_track() == 3);       /* a stopped radio stays stopped */
    xa_toggle(); CHECK(xa_state() == XA_ST_PLAY && gkm_playing() == 3);
    /* music off: silence, no advancing, no spinning; on: the track again */
    xa_set_music(0);
    i = plays;
    run(300);
    CHECK(gkm_playing() < 0 && plays == i && xa_track() == 3 && xa_level() == 0);
    xa_set_music(1); CHECK(gkm_playing() == 3);
    /* route Off: the same; back to Auto restarts */
    xa_set_route(XA_R_OFF); CHECK(gkm_playing() < 0);
    i = plays; run(300); CHECK(plays == i);
    CHECK(!strcmp(xa_route_name(), "Off"));
    xa_set_route(XA_R_AUTO); CHECK(gkm_playing() == 3 && !strcmp(xa_route_name(), "PC speaker"));
    /* paused across a route change: still paused, resumes */
    xa_pause(1); xa_set_route(XA_R_SPK); CHECK(xa_state() == XA_ST_PAUSE);
    xa_pause(0); CHECK(gkm_playing() == 3 && pz == 0);
    /* availability */
    avail = GKM_AV_SPK;
    CHECK(xa_route_ok(XA_R_AUTO) && xa_route_ok(XA_R_SPK) && xa_route_ok(XA_R_OFF));
    CHECK(!xa_route_ok(XA_R_FM) && !xa_route_ok(XA_R_MIDI) && !xa_route_ok(9) && !xa_route_ok(-1));
    avail = GKM_AV_SPK | GKM_AV_FM | GKM_AV_MIDI;
    CHECK(xa_route_ok(XA_R_FM) && xa_route_ok(XA_R_MIDI));
    xa_set_mt32(1); xa_set_route(XA_R_MIDI);
    CHECK(ovr == (GKM_R_MIDI | GKM_R_MT32) && !strcmp(xa_route_name(), "MIDI (MT-32)"));
    xa_set_route(7); CHECK(xa_route() == XA_R_MIDI);              /* refused */
    /* effects: one start a tick; a lesser one never cuts a greater; a
     * sounding one is not restarted by itself; off means none */
    run(50);
    i = sfx_calls;
    xa_sfx(XA_SFX_PICK); xa_sfx(XA_SFX_PLACE);                     /* same tick, same rank */
    CHECK(sfx_calls == i + 1 && last_sfx == XA_SFX_PICK);
    xa_sfx(XA_SFX_PICK); CHECK(sfx_calls == i + 1);                 /* itself, still sounding */
    xa_sfx(XA_SFX_CELEBRATE); CHECK(sfx_calls == i + 2);           /* a greater one cuts in */
    run(2); xa_sfx(XA_SFX_CLICK); CHECK(sfx_calls == i + 2);       /* not cut by a lesser */
    run(xa_sfxlen[XA_SFX_CELEBRATE]); xa_sfx(XA_SFX_CLICK); CHECK(sfx_calls == i + 3);
    run(5); xa_sfx(XA_NSFX); xa_sfx(-1); CHECK(sfx_calls == i + 3);
    xa_set_sfx(0); run(5); xa_sfx(XA_SFX_SAVED); CHECK(sfx_calls == i + 3 && !(on & 2));
    xa_set_sfx(1); CHECK(on == 3);
    /* the meter rises with sound and falls to 0 in silence */
    run(3); CHECK(xa_level() >= 1);
    xa_stop(); run(9); CHECK(xa_level() == 0);
    /* settings: field by field, and garbage keeps the defaults */
    xa_set_route(XA_R_AUTO); xa_set_repeat(0); xa_set_shuffle(0); xa_set_mt32(0); xa_play(1);
    xa_set_sfx(0);
    xa_restore(XA_R_FM, 1, 1, 1, 1, 6, 0);
    CHECK(xa_route() == XA_R_FM && ovr == GKM_R_FM && xa_repeat() && xa_shuffle() && !xa_mt32()
          && xa_track() == 6 && xa_sfx_on() && xa_music());
    xa_restore(7, 1, 1, 9, 9, 200, 9);
    CHECK(xa_route() == XA_R_AUTO && xa_track() == 6 && !xa_repeat() && !xa_shuffle() && !xa_mt32());
    xa_restore(XA_R_MIDI, 0, 0, 0, 0, 2, 1);
    CHECK(ovr == (GKM_R_MIDI | GKM_R_MT32) && !xa_music() && !xa_sfx_on() && xa_track() == 2);
    xa_restore(XA_R_OFF, 1, 1, 0, 0, 2, 0);
    CHECK(ovr == GKM_R_OFF && !strcmp(xa_route_name(), "Off"));
    xa_restore(XA_R_SPK, 1, 1, 0, 0, 2, 0);
    CHECK(ovr == GKM_R_SPK);
    xa_done(); CHECK(gkm_playing() < 0 && xa_state() == XA_ST_STOP);
    /* the getters */
    CHECK(xa_ntracks() == XA_NTRACKS && xa_title(0) && !xa_title(XA_NTRACKS) && !xa_credit(-1));
    CHECK(xa_secs(0) > 40 && xa_secs(0) < 100);
    printf("xa_hosttest: %s (%d failure(s))\n", fails ? "FAIL" : "ok", fails);
    return fails != 0;
}
