/* xt_audio.c - XMASTREE's Holiday Radio and sound effects (Music lane).
 * The interface and its rules are xt_audio.h; the player underneath is
 * apps/cc/gkmus.inc's second player (SPEC.md 133.8.6), which owns every
 * resource (FM channels, the tone tier, the MPU-401) and releases them
 * itself at stop, pause, re-route and close. This file only decides WHAT
 * plays: the track, the next one, shuffle and repeat, the settings, the
 * effects' rate limit and a meter.
 *
 * Included once by the package's C (after gk.h). The functions a frame can
 * call (xa_tick, xa_sfx, the buttons) are resident; set-up and the Settings
 * page's answers are ovl_* (the package's overlay part, SPEC.md 73.14),
 * renamed in xt_audio.h so a caller writes xa_init, never ovl_xa_init. */
#include "xt_audio.h"

int xa_cur;                             /* the radio's track */
int xa_st;                              /* XA_ST_* */
int xa_rep, xa_shuf, xa_ch, xa_m32;
int xa_mus = 1, xa_fx = 1;
int xa_lvl, xa_bits;
static int xa_live;                     /* the track was heard to start: its end moves on */
static unsigned xa_seed;
static unsigned char xa_hist[8];        /* the tracks before, for Previous */
static int xa_nh;
static unsigned xa_fxend, xa_fxt;       /* the effect sounding: its end, its start */
static int xa_fxid = -1, xa_fxpri;

/* ---- resident: the radio ------------------------------------------------- */
void xa_set_repeat(int on) { xa_rep = on != 0; }
void xa_set_shuffle(int on) { xa_shuf = on != 0; }

/* Sound the radio's track from its start, when the radio plays and there is
 * a route; otherwise make sure nothing does. Once through (the radio moves
 * on at its end) unless the track repeats. */
static void xa_begin(int n)
{
    xa_cur = n;
    xa_live = 0;
    if (xa_st != XA_ST_PLAY || !xa_mus || xa_ch == XA_R_OFF) { gkm_stop(); return; }
    gkm_play(n, xa_rep);
    xa_live = gkm_playing() >= 0;
}

static void xa_hpush(void)
{
    int i;
    if (xa_nh == 8) {
        for (i = 0; i < 7; i++) xa_hist[i] = xa_hist[i + 1];
        xa_nh = 7;
    }
    xa_hist[xa_nh++] = (unsigned char)xa_cur;
}

/* the next track: the one below, or with shuffle any but this one */
static int xa_pick(void)
{
    int r;
    if (!xa_shuf) return (xa_cur + 1) % XA_NTRACKS;
    xa_seed = xa_seed * 25173u + 13849u;
    r = (int)((xa_seed >> 4) % (XA_NTRACKS - 1));
    return r >= xa_cur ? r + 1 : r;
}

void xa_play(int n)
{
    if ((unsigned)n >= XA_NTRACKS) return;
    if (n != xa_cur) xa_hpush();
    xa_st = XA_ST_PLAY;
    xa_begin(n);
}

void xa_start(void)
{
    xa_st = XA_ST_PLAY;
    xa_begin(xa_cur);
}

void xa_stop(void)
{
    xa_st = XA_ST_STOP;
    xa_live = 0;
    gkm_stop();
}

void xa_pause(int on)
{
    if (on) {
        if (xa_st != XA_ST_PLAY) return;
        xa_st = XA_ST_PAUSE;
        gkm_pause(1);                   /* every note off, every resource back */
    } else {
        if (xa_st != XA_ST_PAUSE) return;
        xa_st = XA_ST_PLAY;
        if (gkm_playing() >= 0) gkm_pause(0);   /* from the same place */
        else xa_begin(xa_cur);          /* music or the route came back meanwhile */
    }
}

void xa_toggle(void)
{
    if (xa_st == XA_ST_PLAY) xa_pause(1);
    else if (xa_st == XA_ST_PAUSE) xa_pause(0);
    else xa_start();
}

void xa_next(void) { xa_play(xa_pick()); }

void xa_prev(void)
{
    int n = xa_nh ? xa_hist[--xa_nh] : (xa_cur + XA_NTRACKS - 1) % XA_NTRACKS;
    xa_st = XA_ST_PLAY;
    xa_begin(n);
}

void xa_set_music(int on)
{
    xa_mus = on != 0;
    gkm_volume(xa_mus, xa_fx);          /* off: the player stops and releases */
    if (!xa_mus) xa_live = 0;
    else if (xa_st == XA_ST_PLAY && gkm_playing() < 0) xa_begin(xa_cur);
}

void xa_set_sfx(int on)
{
    xa_fx = on != 0;
    gkm_volume(xa_mus, xa_fx);
}

/* An effect, at most one start a tick: a sounding effect is not cut by a
 * lesser one, nor restarted by itself (a drag over many places is one pick,
 * not a buzz). The player keys each step on the tone tier at 40h with a
 * lease, so nothing it starts can be left holding. */
void xa_sfx(int id)
{
    unsigned now;
    int p;
    if (!xa_fx || (unsigned)id >= XA_NSFX) return;
    now = os88_ticks();
    p = id == XA_SFX_CELEBRATE ? 3 : (id == XA_SFX_SAVED || id == XA_SFX_INVALID) ? 2 : 1;
    if ((int)(now - xa_fxend) < 0) {    /* one still sounding */
        if (p < xa_fxpri) return;
        if (p == xa_fxpri && (id == xa_fxid || now == xa_fxt)) return;
    }
    xa_fxid = id;
    xa_fxpri = p;
    xa_fxt = now;
    xa_fxend = now + xa_sfxlen[id];
    gkm_sfx(id);
}

/* Every tick, after gkm_tick: the meter from what the player really did,
 * and the radio's next track when this one has ended. */
void xa_tick(void)
{
    int v = gkm_level(), m = (v | (v >> 8)) & 0xFF, n = 0;
    xa_bits = v;
    while (m) { n += m & 1; m >>= 1; }
    if (n > xa_lvl) xa_lvl = n;
    else if (xa_lvl) xa_lvl--;
    if (xa_st == XA_ST_PLAY && xa_live && gkm_playing() < 0) {
        if (xa_rep) xa_begin(xa_cur);
        else { xa_hpush(); xa_begin(xa_pick()); }
    }
}

/* ---- cold (the overlay): set-up, Settings, close ---------------------------- */
int ovl_xa_init(int music_id, int sfx_id)
{
    int r = gkm_init(music_id, sfx_id);
    xa_seed = os88_ticks() | 1;
    return r;
}

void ovl_xa_done(void)
{
    xa_st = XA_ST_STOP;
    xa_live = 0;
    gkm_done();
}

void ovl_xa_set_route(int choice)
{
    if ((unsigned)choice >= XA_NROUTES) return;
    xa_ch = choice;
    xa_live = 0;
    gkm_route(choice | (choice == XA_R_MIDI && xa_m32 ? GKM_R_MT32 : 0));
    if (xa_st != XA_ST_PLAY) return;
    if (gkm_playing() >= 0) xa_live = 1;        /* moved in place */
    else xa_begin(xa_cur);                      /* from Off: the track again */
}

void ovl_xa_set_mt32(int on)
{
    xa_m32 = on != 0;
    if (xa_ch == XA_R_MIDI) ovl_xa_set_route(XA_R_MIDI);
}

int ovl_xa_route_ok(int choice)
{
    int av = gkm_avail();
    if (choice == XA_R_FM) return (av & GKM_AV_FM) != 0;
    if (choice == XA_R_SPK) return (av & GKM_AV_SPK) != 0;
    if (choice == XA_R_MIDI) return (av & GKM_AV_MIDI) != 0;
    return (unsigned)choice < XA_NROUTES;
}

const char *ovl_xa_route_name(void)
{
    int r;
    if (!xa_mus || xa_ch == XA_R_OFF) return "Off";
    r = gkm_route_now();
    if (r == GKM_FM) return "FM (OPL2)";
    if (r == GKM_SPK) return "PC speaker";
    if (r == GKM_MIDI) return xa_m32 ? "MIDI (MT-32)" : "MIDI (General MIDI)";
    return "No sound";
}

void ovl_xa_cfg_get(unsigned char *b)
{
    b[0] = (unsigned char)(0x10 | xa_ch);
    b[1] = (unsigned char)(xa_mus | xa_fx << 1 | xa_rep << 2 | xa_shuf << 3 | xa_m32 << 4);
    b[2] = (unsigned char)xa_cur;
}

void ovl_xa_cfg_set(const unsigned char *b)
{
    int f = b[1];
    if ((b[0] & 0xF0) != 0x10 || f > 31) return;    /* not ours: the defaults stand */
    if (b[2] < XA_NTRACKS) xa_cur = b[2];
    xa_rep = (f >> 2) & 1;
    xa_shuf = (f >> 3) & 1;
    xa_m32 = (f >> 4) & 1;
    xa_fx = (f >> 1) & 1;
    xa_set_music(f & 1);
    ovl_xa_set_route((b[0] & 15) < XA_NROUTES ? b[0] & 15 : XA_R_AUTO);
}
