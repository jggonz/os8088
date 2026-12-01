/* xt_ui_au.c - the UI's one door to the music and effects (UI lane).
 *
 * Every call the screens make to the player goes through these wrappers, so
 * the audio lane's merge (xt_audio.h, the xa_* player over gkmus v2:
 * routes, pause, the level, titles and credits) is a change to THIS FILE
 * only. Until it lands they drive the game kit's v1 player (gkm_*): one
 * placeholder song, play and stop, no route choice, no level - the meter
 * stays flat because nothing real is measured, and the titles and credits
 * are the catalog's stand-in lines (art/ui/tx-cat.txt 176.., 192..).
 *
 * Settings (xt_cfg, XMASTREE-SPEC 10.3): route 0 auto 1 off 2 speaker 3 FM
 * 4 MIDI; music on; effects on; repeat; shuffle; last track. */

int xu_au_track;                /* the track the radio shows */
int xu_au_on = 1;               /* music wanted (the setting) */
int xu_au_play;                 /* playing now (not paused) */
static int xu_au_sfx_on = 1;

int xu_au_ntracks(void) { return 1; }

/* the player's activity, 0..9 (v2: gkm_level's struck voices) */
int xu_au_level(void) { return 0; }

void xu_au_sfx(int which)
{
    if (!xu_au_sfx_on || xt_readonly) return;
    (void)which;
    gkm_sfx(0);                         /* the placeholder bank has one effect */
}

const char *xu_au_title(int n) { return XU_CAT(XU_CAT_TITLE + n); }
const char *xu_au_credit(int n) { return XU_CAT(XU_CAT_CREDIT + n); }
const char *xu_au_route(void) { return xu_au_on ? xt_route_text() : TU_MUSICOFF; }

/* a route choice can be offered (Settings greys the rest) */
int xu_au_avail(int route)
{
    return route <= 1;                  /* v1: Auto and Off only */
}

static void xu_au_go(void)
{
    if (xu_au_on && !xt_readonly) { gkm_play(xu_au_track, 1); xu_au_play = 1; }
    else { gkm_stop(); xu_au_play = 0; }
}

/* the settings into the player (launch, and after Settings) */
void xu_au_apply(void)
{
    int was;
    was = xu_au_play;
    xu_au_on = xt_cfg[XT_CFG_MUSIC] && xt_cfg[XT_CFG_ROUTE] != 1;
    xu_au_sfx_on = xt_cfg[XT_CFG_EFFECTS];
    xu_au_track = xt_cfg[XT_CFG_TRACK] < xu_au_ntracks() ? xt_cfg[XT_CFG_TRACK] : 0;
    gkm_volume(1, xu_au_sfx_on);
    if (!xu_au_on && was) xu_au_go();
}

/* a new scene's festive start: music ON by default on every route */
void xu_au_start(void)
{
    if (xu_au_on && !xu_au_play) xu_au_go();
}

void xu_au_toggle(void)
{
    if (!xu_au_on) { xu_au_on = 1; xt_cfg[XT_CFG_MUSIC] = 1; }
    else if (xu_au_play) { gkm_stop(); xu_au_play = 0; return; }
    xu_au_go();
}

void xu_au_skip(int d)
{
    int n;
    n = xu_au_ntracks();
    xu_au_track = (xu_au_track + d + n) % n;
    xt_cfg[XT_CFG_TRACK] = (XTByte)xu_au_track;
    if (xu_au_play) xu_au_go();
}

void xu_au_mute(void)
{
    xu_au_on = !xu_au_on;
    xt_cfg[XT_CFG_MUSIC] = (XTByte)xu_au_on;
    xu_au_go();
}
