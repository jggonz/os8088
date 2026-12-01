/* xt_audio.h - XMASTREE's Holiday Radio and sound effects (Music lane).
 * Over the game kit's second player (apps/cc/gkmus.inc with GKM_V2,
 * SPEC.md 133.8.6) and the bank tools/os88xmmus.py builds from
 * apps/xmastree/music/ (its track and effect names: music/xt_tracks.h).
 *
 * The package includes, in this order: gk.h, then this file; xt_audio.c
 * once. The shim defines GKM_V2 and GKM_NV 8 before cc/gkmus.inc.
 *
 * Calls run on the UI task (the timer callback is the UI task). None draws,
 * none blocks, none touches a file. */
#ifndef XT_AUDIO_H
#define XT_AUDIO_H

/* the route the player chooses from (the Settings choice). These are the
 * settings image's route codes (DECISIONS 2026-12-01, xt_codec.c), not
 * gkmus's GKM_R_* - xt_audio.c maps them. */
#define XA_R_AUTO   0           /* FM when tones go to a card, else speaker */
#define XA_R_OFF    1
#define XA_R_SPK    2
#define XA_R_FM     3
#define XA_R_MIDI   4           /* hardware MIDI (MPU-401): a manual choice */
#define XA_NROUTES  5

/* the radio's state */
#define XA_ST_STOP  0
#define XA_ST_PLAY  1
#define XA_ST_PAUSE 2

#include "music/xt_tracks.h"     /* XA_NTRACKS, XA_SFX_*, the titles */

/* the cold calls live in the overlay part (ovl_*, SPEC.md 73.14); these
 * names are what a caller writes. Never take their address. */
#define xa_init       ovl_xa_init
#define xa_done       ovl_xa_done
#define xa_set_route  ovl_xa_set_route
#define xa_set_mt32   ovl_xa_set_mt32
#define xa_route_ok   ovl_xa_route_ok
#define xa_route_name ovl_xa_route_name
#define xa_restore    ovl_xa_restore

int  xa_init(int music_id, int sfx_id); /* the bank art IDs; answers the effective route (GKM_*) */
void xa_done(void);                     /* at close: everything released, the MPU closed */
void xa_tick(void);                     /* every timer tick, AFTER gkm_tick: the radio's next track, the meter */

/* The state the getters read: written ONLY by xt_audio.c. The getters are
 * macros (a call each was 10 bytes of code for one load). */
extern int xa_cur, xa_st, xa_rep, xa_shuf, xa_ch, xa_m32, xa_mus, xa_fx, xa_lvl, xa_bits;

#define xa_ntracks()  XA_NTRACKS
#define xa_title(n)   ((unsigned)(n) < XA_NTRACKS ? xa_titles[n] : 0)
#define xa_credit(n)  ((unsigned)(n) < XA_NTRACKS ? xa_credits[n] : 0)
#define xa_secs(n)    ((unsigned)(n) < XA_NTRACKS ? (int)xa_secs_t[n] : 0)   /* once through */
#define xa_track()    (xa_cur + 0)      /* the radio's track, 0-based (also while stopped) */
#define xa_state()    (xa_st + 0)       /* XA_ST_* */
#define xa_repeat()   (xa_rep + 0)
#define xa_shuffle()  (xa_shuf + 0)
#define xa_music()    (xa_mus + 0)
#define xa_sfx_on()   (xa_fx + 0)
#define xa_route()    (xa_ch + 0)       /* the choice, XA_R_* */
#define xa_mt32()     (xa_m32 + 0)
#define xa_level()    (xa_lvl + 0)      /* 0..8, a decaying meter from what really sounds */
#define xa_voices()   (xa_bits + 0)     /* gkm_level's last answer: low struck, high holding */

void xa_play(int n);                    /* track n from its start (also makes it the track) */
void xa_start(void);                    /* the current track from its start: launch, Play after Stop */
void xa_toggle(void);                   /* the Play/Pause button */
void xa_pause(int on);
void xa_stop(void);
void xa_next(void);                     /* shuffle-aware */
void xa_prev(void);                     /* the track played before (or the one above) */
void xa_set_repeat(int on);             /* 1: the track repeats; 0: the radio moves on */
void xa_set_shuffle(int on);

void xa_set_music(int on);              /* off: silence now; on: the track again (if the radio plays) */
void xa_set_sfx(int on);

void xa_set_route(int choice);          /* XA_R_*; a playing track moves in place */
int  xa_route_ok(int choice);           /* 1 selectable on this machine, 0 grey it */
void xa_set_mt32(int on);               /* the MIDI map: 0 General MIDI, 1 MT-32 */
const char *xa_route_name(void);        /* what actually sounds: "FM (OPL2)", "PC speaker", ... */

void xa_sfx(int id);                    /* XA_SFX_*: rate-limited, never holds a note */

/* The saved settings, field for field as the settings image keeps them
 * (route, music, effects, repeat, shuffle, track; the MIDI map when the
 * image has a field for it, else 0): applied in one call at launch, before
 * xa_start. A value out of range keeps that setting's default. Saving
 * reads the getters above. */
void xa_restore(int route, int music, int sfx, int repeat, int shuffle, int track, int mt32);

#endif
