/* xt_ui_au.c - the UI's one door to the music and effects (UI lane).
 *
 * Every call the screens make to the player goes through these wrappers,
 * over the Holiday Radio (xt_audio.h, the music lane's xa_* over gkmus v2).
 * The platform starts it: xa_init and xa_restore from the settings image at
 * launch, xa_start after the first room has loaded (xt_platform.c). The UI
 * only drives it and, before a settings save, copies what it holds back into
 * the image (xu_au_store).
 *
 * Settings (xt_cfg, XMASTREE-SPEC 10.3): route XA_R_* (0 auto 1 off 2 speaker
 * 3 FM 4 MIDI); music on; effects on; repeat; shuffle; last track; byte 8 the
 * MIDI map (0 General MIDI, 1 MT-32). */

int xu_au_ntracks(void) { return xa_ntracks(); }

/* the player's activity, 0..8, a decaying meter of what really sounds */
int xu_au_level(void) { return xa_state() == XA_ST_PLAY ? xa_level() : 0; }

/* XU_SFX_* are XA_SFX_* in the same order (xt_ui.h) */
void xu_au_sfx(int which)
{
    if (!xt_readonly) xa_sfx(which);
}

const char *xu_au_title(int n) { return xa_title(n); }
const char *xu_au_credit(int n) { return xa_credit(n); }
const char *xu_au_route(void) { return xa_music() ? xt_route_text() : TU_MUSICOFF; }

/* a route choice can be offered (Settings greys the rest) */
int xu_au_avail(int route) { return xa_route_ok(route); }

/* the image's audio fields into the player (after Settings changes one) */
void xu_au_apply(void)
{
    if (xt_readonly) return;
    xa_set_route(xt_cfg[XT_CFG_ROUTE]);
    xa_set_sfx(xt_cfg[XT_CFG_EFFECTS]);
    xa_set_repeat(xt_cfg[XT_CFG_REPEAT]);
    xa_set_shuffle(xt_cfg[XT_CFG_SHUFFLE]);
    xa_set_mt32(xt_cfg[XT_CFG_MIDIMAP]);
    if (xt_cfg[XT_CFG_MUSIC] != (XTByte)xa_music()) xt_music(xt_cfg[XT_CFG_MUSIC]);
}

/* what the player holds back into the image, before it is saved */
void xu_au_store(void)
{
    xt_cfg[XT_CFG_ROUTE] = (XTByte)xa_route();
    xt_cfg[XT_CFG_MUSIC] = (XTByte)xa_music();
    xt_cfg[XT_CFG_EFFECTS] = (XTByte)xa_sfx_on();
    xt_cfg[XT_CFG_REPEAT] = (XTByte)xa_repeat();
    xt_cfg[XT_CFG_SHUFFLE] = (XTByte)xa_shuffle();
    xt_cfg[XT_CFG_TRACK] = (XTByte)xa_track();
    xt_cfg[XT_CFG_MIDIMAP] = (XTByte)xa_mt32();
}

/* Play/Pause: with the music off, Play turns it on */
void xu_au_toggle(void)
{
    if (xt_readonly) return;
    if (!xa_music()) { xt_music(1); return; }
    if (xa_state() == XA_ST_STOP) xa_start();
    else xa_toggle();
}

void xu_au_skip(int d)
{
    if (xt_readonly) return;
    if (d > 0) xa_next(); else xa_prev();
}

void xu_au_mute(void)
{
    xt_music(!xa_music());
}
