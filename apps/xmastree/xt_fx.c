/* xt_fx.c - the effects engine (XMASTREE-SPEC 7.4). Runtime lane.
 *
 * Fixed pools, no allocation. Every effect is a REDRAW of a small cell
 * through the work queue (there is no palette cycling): a step moves state
 * and dirties the cells that changed; the compose loop draws what state
 * says. So a step costs its cells and nothing else, a covered window costs
 * nothing, and none of it touches the scene's revision (effects are not
 * commands: XMASTREE-SPEC 6.3).
 *
 *   snow    a pool of dots in LOGICAL space inside the room's glass box,
 *           drawn only where the glass mask is set; a step moves each dot
 *           and dirties one small cell (old and new together);
 *   fire    a 3-frame flame in the heat opening (one cell a step);
 *   lights  twinkle toggles one light string's frame a step;
 *   cat     an idle frame every few seconds;
 *   candles two flame frames.
 *
 * Gated on: the window visible, unobscured and the active one, no long
 * repaint in progress, and at least one thing enabled. With everything off
 * a tick returns at once. Quality (Low/Normal/High, Auto = Low on an 8088 by
 * os88_cpu()) sets the step rate and the pool size. */

int xt_quality = XT_Q_AUTO;             /* the setting */
static int xt_qeff;                     /* what Auto resolved to */
static int xt_fx_ticks;                 /* ticks since the last step */
static int xt_fx_phase;                 /* steps taken: frames derive from it */
static int xt_snow_n;                   /* live dots */
static int xt_snow_xy[XT_SNOW_POOL * 2];
static int xt_fire_shown = -1;          /* the flame frame last drawn, -1 none */
static int xt_twinkle_s;                /* the light string twinkle is on */
static unsigned char xt_string_lit[XT_ITEMS_MAX / 8];   /* per slot, bit set = lit */
static int xt_cat_frame, xt_cat_ticks;

static unsigned char xt_fx_sh[4];       /* a flame sprite's head */
static XTWord xt_fx_rev = 0xFFFFu;      /* the revision xt_fx_nanim counted */
static int xt_fx_nanim;
static const int xt_snow_per_q[4] = {0, XT_SNOW_LOW, XT_SNOW_NORMAL, XT_SNOW_HIGH};
static const int xt_rate_per_q[4] = {0, 4, 2, 1};

/* the tier in effect */
int xt_fx_tier(void)
{
    if (xt_quality != XT_Q_AUTO) return xt_quality;
    if (!xt_qeff) xt_qeff = os88_cpu() == OS88_CPU_8086 ? XT_Q_LOW : XT_Q_NORMAL;
    return xt_qeff;
}

/* the glass box (4.5 +24) from the live room meta; 0 = no glass */
static int xt_gx, xt_gy, xt_gwb, xt_gh;
static int xt_glass_box(void)
{
    if (!xt_base) return 0;
    xt_gx = (int)xt_rm_w(XT_RM_GLASS);
    xt_gy = (int)xt_rm_w(XT_RM_GLASS + 2);
    xt_gwb = (int)xt_rm_b(XT_RM_GLASS + 4);
    xt_gh = (int)xt_rm_w(XT_RM_GLASS + 6);
    return xt_gwb && xt_gh;
}

/* qa1-17: a step dirties ONE rect - the bounding box of the dots it moved,
 * old and new places, in the room's one glass pane - not a rect per dot;
 * and that box is kept: while it is still queued the next step waits (a
 * step never queues behind its own last). (Bands of the pane would not
 * help: the dots are spread over all of it.) A dot is 2 px wide on two
 * consecutive DISPLAY rows from rowinv[y] (xr_dots, size 2), so the box is
 * named in display space: logical rows would miss a dot the row map skips. */
static int xt_sb[4];                    /* x1 y1 x2 y2, logical room space */
static int xt_sbd[4];                   /* the last step's box, display space */

static void xt_band_add(int x, int y)
{
    if (y < 0 || y >= XT_ROOM_H) return;
    if (xt_sb[0] > xt_sb[2]) { xt_sb[0] = x; xt_sb[1] = y; xt_sb[2] = x + 1; xt_sb[3] = y; return; }
    if (x < xt_sb[0]) xt_sb[0] = x;
    if (x + 1 > xt_sb[2]) xt_sb[2] = x + 1;
    if (y < xt_sb[1]) xt_sb[1] = y;
    if (y > xt_sb[3]) xt_sb[3] = y;
}

static void xt_bands_open(void) { xt_sb[0] = 1; xt_sb[2] = 0; }

static void xt_bands_flush(void)
{
    if (xt_lay < 0 || xt_sb[0] > xt_sb[2]) return;
    xt_sbd[0] = xt_lr[XT_LR_ROOM][0] + xt_sb[0];
    xt_sbd[1] = xt_lr[XT_LR_ROOM][1] + (int)xt_rowinv[xt_sb[1]];
    xt_sbd[2] = xt_lr[XT_LR_ROOM][0] + xt_sb[2];
    xt_sbd[3] = xt_lr[XT_LR_ROOM][1] + (int)xt_rowinv[xt_sb[3]] + 1;     /* xr_dots: 2 rows */
    xt_invalidate(xt_sbd[0], xt_sbd[1], xt_sbd[2], xt_sbd[3]);
}

static void xt_snow_spawn(int i, int anywhere)
{
    xt_snow_xy[i * 2] = xt_gx + (int)((unsigned)os88_rand() % (unsigned)(xt_gwb * 8 - 2));
    xt_snow_xy[i * 2 + 1] = xt_gy + (anywhere ? (int)((unsigned)os88_rand() % (unsigned)xt_gh) : 0);
}

/* A new room, a new tier, snow toggled: start the pool afresh (dirtying the
 * dots that were showing). */
void xt_fx_reset(void)
{
    int i, want;
    xt_bands_open();
    for (i = 0; i < xt_snow_n; i++)
        xt_band_add(xt_snow_xy[i * 2], xt_snow_xy[i * 2 + 1]);
    xt_bands_flush();
    xt_snow_n = 0;
    xt_fire_shown = -1;
    xt_fx_rev = 0xFFFFu;                        /* a new scene: count again */
    want = (xt_fx & XT_FX_SNOW) && xt_glass_box() ? xt_snow_per_q[xt_fx_tier()] : 0;
    for (i = 0; i < want; i++) xt_snow_spawn(i, 1);
    xt_snow_n = want;
    xt_bands_open();
    for (i = 0; i < xt_snow_n; i++) xt_band_add(xt_snow_xy[i * 2], xt_snow_xy[i * 2 + 1]);
    xt_bands_flush();
}

/* the heat opening (4.5 +16), or 0 */
static int xt_hx, xt_hy, xt_hw, xt_hh;
static int xt_heat_box(void)
{
    if (!xt_base || !(xt_rm_b(XT_RM_FLAGS) & XT_RF_HEAT)) return 0;
    xt_hx = (int)xt_rm_w(XT_RM_HEAT); xt_hy = (int)xt_rm_w(XT_RM_HEAT + 2);
    xt_hw = (int)xt_rm_w(XT_RM_HEAT + 4); xt_hh = (int)xt_rm_w(XT_RM_HEAT + 6);
    return xt_hw > 0 && xt_hh > 0;
}

/* the frame an animated item shows now (the compose loop asks) */
int xt_fx_frame(int slot, int nframes)
{
    int def;
    if (nframes <= 1) return 0;
    def = xt_item[slot].def;
    if (def == XT_DEF_STRING) {
        if (XT_FX_LIGHTS(xt_fx) == XT_LIGHTS_OFF) return 0;
        if (XT_FX_LIGHTS(xt_fx) == XT_LIGHTS_STEADY) return 1;
        return (xt_string_lit[slot >> 3] >> (slot & 7)) & 1;
    }
    if (def == XT_DEF_CAT) return xt_cat_frame % nframes;
    return (xt_fx_phase + slot) % nframes;      /* candles and the like */
}

/* steps ----------------------------------------------------------------------- */
static void xt_dirty_slot(int slot)
{
    xt_bounds_item((XTWord)slot);
    if (xt_bx2 >= xt_bx1) xt_dirty(xt_bx1, xt_by1, xt_bx2, xt_by2);
}

static void xt_snow_step(void)
{
    int i, x, y, nx, ny;
    if (!xt_glass_box()) { xt_snow_n = 0; return; }
    xt_bands_open();
    for (i = 0; i < xt_snow_n; i++) {
        x = xt_snow_xy[i * 2]; y = xt_snow_xy[i * 2 + 1];
        ny = y + 2 + ((xt_fx_phase + i) & 1) * 2;       /* 2 or 4 rows: parity kept */
        nx = x + (((xt_fx_phase >> 1) + i) % 3) - 1;     /* drift -1..1 */
        if (nx < xt_gx) nx = xt_gx;
        if (nx > xt_gx + xt_gwb * 8 - 2) nx = xt_gx + xt_gwb * 8 - 2;
        if (ny > xt_gy + xt_gh - 2) {                   /* off the bottom: respawn */
            xt_band_add(x, y);
            xt_snow_spawn(i, 0);
            xt_band_add(xt_snow_xy[i * 2], xt_snow_xy[i * 2 + 1]);
            continue;
        }
        xt_snow_xy[i * 2] = nx; xt_snow_xy[i * 2 + 1] = ny;
        xt_band_add(x, y);                      /* old and new places */
        xt_band_add(nx, ny);
    }
    xt_bands_flush();
}

static void xt_fire_step(void)
{
    int f;
    if (!(xt_fx & XT_FX_FIRE) || !xt_heat_box()) {
        if (xt_fire_shown >= 0 && xt_heat_box()) xt_dirty(xt_hx, xt_hy, xt_hx + xt_hw - 1, xt_hy + xt_hh - 1);
        xt_fire_shown = -1;
        return;
    }
    f = xt_fx_phase % 3;
    if (f == xt_fire_shown) return;
    xt_fire_shown = f;
    xt_dirty(xt_hx, xt_hy, xt_hx + xt_hw - 1, xt_hy + xt_hh - 1);
}

/* twinkle: one light string flips a step; the cat idles every few seconds;
 * candles flicker - each dirties only its own bounds */
static void xt_items_step(void)
{
    int pos, n, slot, def, strings;
    XTDef *d;
    n = (int)xt_nitems;
    strings = 0;
    for (pos = 0; pos < n; pos++) {
        slot = (int)xt_scene_order((XTWord)pos);
        def = xt_item[slot].def;
        if (def == XT_DEF_STRING) {
            if (XT_FX_LIGHTS(xt_fx) != XT_LIGHTS_TWINKLE) continue;
            if (strings++ != xt_twinkle_s) continue;
            xt_string_lit[slot >> 3] ^= (unsigned char)(1 << (slot & 7));
            xt_dirty_slot(slot);
        } else if (def == XT_DEF_CAT) {
            if (xt_cat_ticks) continue;
            xt_cat_frame++;
            xt_dirty_slot(slot);
        } else {
            d = xt_def((XTWord)def);
            if (d && d->nframes > 1) xt_dirty_slot(slot);
        }
    }
    if (strings) { xt_twinkle_s++; if (xt_twinkle_s >= strings) xt_twinkle_s = 0; }
}

/* How many placed items animate (the cat, light strings, candles...):
 * counted again only when a command moved the revision, so a scene with
 * nothing animated and the effects off costs a tick two compares. */
static int xt_fx_anim(void)
{
    int s, def;
    XTDef *d;
    if (xt_rev == xt_fx_rev) return xt_fx_nanim;
    xt_fx_rev = xt_rev;
    xt_fx_nanim = 0;
    for (s = 0; s < XT_ITEMS_MAX; s++) {
        def = xt_item[s].def;
        if (!def) continue;
        if (def == XT_DEF_STRING || def == XT_DEF_CAT) { xt_fx_nanim++; continue; }
        d = xt_def((XTWord)def);
        if (d && d->nframes > 1) xt_fx_nanim++;
    }
    return xt_fx_nanim;
}

/* Anything to animate at all? (zero work when nothing is on) */
static int xt_fx_any(void)
{
    if (xt_fx & (XT_FX_FIRE | XT_FX_SNOW)) return 1;
    if (xt_fire_shown >= 0) return 1;           /* the fire still to put out */
    return xt_fx_anim() != 0;
}

/* The 18.2 Hz pulse (from ontimer, after the music). Never draws. */
void xt_fx_tick(void)
{
    int rate;
    if (!xt_base || !xt_fx_any()) return;
    if (!xt_fx_visible()) return;
    if (xt_queue_busy() && xt_queue_big()) return;  /* a repaint is running */
    if (xt_cat_ticks) xt_cat_ticks--;
    rate = xt_rate_per_q[xt_fx_tier()];
    if (++xt_fx_ticks < rate) return;
    xt_fx_ticks = 0;
    xt_fx_phase++;
    if (xt_snow_n && xt_queue_meets(xt_sbd[0], xt_sbd[1], xt_sbd[2], xt_sbd[3]))
        xt_fx_phase--;                  /* the last step still queued: wait */
    else if (xt_snow_n) xt_snow_step();
    else if ((xt_fx & XT_FX_SNOW) && xt_glass_box()) xt_fx_reset();
    xt_fire_step();
    xt_items_step();
    if (!xt_cat_ticks) xt_cat_ticks = XT_CAT_IDLE_TICKS;
    xt_kick();
}

/* Compose: snow dots where the glass is, then the flame (7.1 steps 2, 3). */
void xt_fx_compose(unsigned base)
{
    unsigned bank, g, f, spr;
    if (xt_snow_n && xt_glass_box()) {
        g = xt_glass_seg(base);
        if (g) { xr_glass(g, 0, xt_gx, xt_gy, xt_gwb, xt_gh); xr_dots(xt_snow_xy, xt_snow_n, 2); }
    }
    if (xt_fire_shown >= 0 && xt_heat_box()) {
        f = xt_hw < 48 ? 0 : xt_hw < 80 ? 1 : 2;        /* flame size by opening */
        spr = XT_SPR_FLAME + f * 3 + xt_fire_shown;
        g = xt_spr_at(spr);
        if (!g) return;
        bank = xt_spr_seg;
        os88_seg_get(xt_fx_sh, bank, g, 4);
        xr_spr(bank, g, xt_hx + (xt_hw - xt_fx_sh[0] * 8) / 2,
                  xt_hy + xt_hh - (xt_fx_sh[2] | (xt_fx_sh[3] << 8)));
    }
}
