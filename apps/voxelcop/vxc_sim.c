#include "vxc_sim.h"
#include "vxc_world.h"
#include "vxc_libc.h"

/* XT set-1 keyboard scancodes */
#define SC_ESC     0x01u
#define SC_1       0x02u
#define SC_2       0x03u
#define SC_3       0x04u
#define SC_4       0x05u
#define SC_TAB     0x0Fu
#define SC_Q       0x10u
#define SC_W       0x11u
#define SC_E       0x12u
#define SC_R       0x13u
#define SC_P       0x19u
#define SC_ENTER   0x1Cu
#define SC_LCTRL   0x1Du
#define SC_A       0x1Eu
#define SC_S       0x1Fu
#define SC_D       0x20u
#define SC_H       0x23u
#define SC_LSHIFT  0x2Au
#define SC_Z       0x2Cu
#define SC_X       0x2Du
#define SC_B       0x30u
#define SC_M       0x32u
#define SC_COMMA   0x33u
#define SC_DOT     0x34u
#define SC_LALT    0x38u
#define SC_SPACE   0x39u
#define SC_F1      0x3Bu
#define SC_F2      0x3Cu
#define SC_F3      0x3Du
#define SC_F4      0x3Eu
#define SC_F8      0x42u
#define SC_F9      0x43u
#define SC_UP      0x48u
#define SC_PGUP    0x49u
#define SC_LEFT    0x4Bu
#define SC_RIGHT   0x4Du
#define SC_DOWN    0x50u
#define SC_PGDN    0x51u

#define MAP_WRAP_FP   ((int32_t)(512u << 16))
#define MAP_HALF_FP   ((int32_t)(256u << 16))
#define MAP_MASK_FP   0x01FFFFFFu
#define YAW_MASK_FP   0x0003FFFFu /* 1024 << 8 - 1 */

vxc_sim_t g_sim;

static vxc_rng_t s_rng;
/* Only the resident theater is cached. Terrain is immutable after the
 * survivor sites have been flattened. Never flatten those slopes twice. */
#define VISTA_EASE 0x80         /* 8.8 height given up a tick while flying off */

static int s_cached_mission = -1;
static vxc_ent_t s_initial_ents[VXC_MAX_ENTS];
static uint32_t s_initial_rng;
static uint8_t s_initial_survivors;
static vxc_sim_t s_saved_flight;
static uint32_t  s_saved_rng;
static uint8_t   s_launch_held;
static uint8_t   s_prev_keys[16];
static uint8_t   s_prev_joy_thr;
static uint8_t   s_joy_thr_valid;

/* Per-tick normalized control inputs populated by vxc_sim_handle_input */
static int32_t s_in_turn;
static int32_t s_in_pitch;
static int32_t s_in_coll_delta;
static int32_t s_in_strafe;
static uint8_t s_in_gun;
static uint8_t s_in_rkt;
static uint8_t s_in_hf;

static int32_t wrap_fp(int32_t v)
{
    return (int32_t)((uint32_t)v & MAP_MASK_FP);
}

static int32_t wrap_delta_fp(int32_t a, int32_t b)
{
    int32_t d = a - b;
    if (d > MAP_HALF_FP)  d -= MAP_WRAP_FP;
    if (d < -MAP_HALF_FP) d += MAP_WRAP_FP;
    return d;
}

static int32_t wrap_delta_ang(int32_t target, int32_t cur)
{
    int32_t d = (target - cur) & 1023;
    if (d > 512) d -= 1024;
    return d;
}

static uint32_t dist2d_map(int32_t x0_fp, int32_t y0_fp, int32_t x1_fp, int32_t y1_fp)
{
    int32_t dx = wrap_delta_fp(x1_fp, x0_fp) >> 16;
    int32_t dy = wrap_delta_fp(y1_fp, y0_fp) >> 16;
    return vxc_isqrt32((uint32_t)(dx * dx + dy * dy));
}

static int key_down(const uint8_t *km, uint8_t sc)
{
    return (int)((km[sc >> 3] >> (sc & 7u)) & 1u);
}

static int key_edge(const uint8_t *km, uint8_t sc)
{
    return key_down(km, sc) && !key_down(s_prev_keys, sc);
}

void vxc_sim_toast(const char *msg, uint16_t ticks)
{
    uint32_t i = 0u;
    if (!msg) {
        g_sim.toast[0] = '\0';
        g_sim.toast_timer = 0u;
        return;
    }
    while (msg[i] != '\0' && i + 1u < sizeof(g_sim.toast)) {
        g_sim.toast[i] = msg[i];
        i++;
    }
    g_sim.toast[i] = '\0';
    g_sim.toast_timer = ticks;
}

static void spawn_part(int32_t x, int32_t y, int32_t z,
                       int32_t vx, int32_t vy, int32_t vz,
                       uint8_t type, uint8_t color, uint8_t size, uint16_t life)
{
    for (int i = 0; i < VXC_MAX_PARTS; i++) {
        vxc_part_t *p = &g_sim.parts[i];
        if (p->type == PART_NONE) {
            p->x = wrap_fp(x);
            p->y = wrap_fp(y);
            p->z = z;
            p->vx = vx;
            p->vy = vy;
            p->vz = vz;
            p->life = life;
            p->max_life = life;
            p->type = type;
            p->color = color;
            p->size = size;
            p->pad = 0u;
            return;
        }
    }
}

static void spawn_explosion(int32_t x, int32_t y, int32_t z, int big)
{
    int count = big ? 16 : 8;
    for (int i = 0; i < count; i++) {
        int32_t vx = ((int32_t)(vxc_rng_next(&s_rng) & 511u) - 256) << 7;
        int32_t vy = ((int32_t)(vxc_rng_next(&s_rng) & 511u) - 256) << 7;
        int32_t vz = (int32_t)(vxc_rng_next(&s_rng) & 255u) + (big ? 96 : 48);
        uint8_t type = (i & 3) == 0 ? PART_SMOKE : ((i & 3) == 1 ? PART_SPARK : PART_FIRE);
        uint8_t color = (type == PART_SMOKE) ? (uint8_t)(PAL_FIRE_BASE + 1u + (i & 1u)) :
                        (type == PART_SPARK) ? (uint8_t)(PAL_FIRE_BASE + 12u + (i & 3u)) :
                                               (uint8_t)(PAL_FIRE_BASE + 6u + (i & 7u));
        uint8_t size = big ? (uint8_t)(3u + (i & 3u)) : (uint8_t)(2u + (i & 1u));
        uint16_t life = (uint16_t)((big ? 24u : 12u) + (vxc_rng_next(&s_rng) & 15u));
        spawn_part(x, y, z, vx, vy, vz, type, color, size, life);
    }
}

static void spawn_proj(int32_t x, int32_t y, int32_t z,
                       int32_t vx, int32_t vy, int32_t vz,
                       uint8_t type, uint8_t from_enemy, int16_t target_idx, uint16_t life)
{
    for (int i = 0; i < VXC_MAX_PROJS; i++) {
        vxc_proj_t *pr = &g_sim.projs[i];
        if (pr->type == PROJ_NONE) {
            pr->x = wrap_fp(x);
            pr->y = wrap_fp(y);
            pr->z = z;
            pr->vx = vx;
            pr->vy = vy;
            pr->vz = vz;
            pr->target_idx = target_idx;
            pr->life = life;
            pr->type = type;
            pr->from_enemy = from_enemy;
            pr->pad[0] = 0u;
            pr->pad[1] = 0u;
            return;
        }
    }
}

static int add_ent(uint8_t type, uint8_t flags, int32_t x, int32_t y, int32_t z,
                   int16_t hp, uint16_t radius, int16_t yaw)
{
    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE) {
            e->x = wrap_fp(x << 16);
            e->y = wrap_fp(y << 16);
            e->z = z << 8;
            e->vx = 0;
            e->vy = 0;
            e->vz = 0;
            e->hp = hp;
            e->max_hp = hp;
            e->yaw = yaw;
            e->timer = (uint16_t)(vxc_rng_next(&s_rng) & 63u);
            e->radius = radius;
            e->type = type;
            e->flags = flags;
            e->state = 0u;
            e->pad = 0u;
            return i;
        }
    }
    return -1;
}

static int is_spot_clear(int32_t x, int32_t y, uint32_t min_dist)
{
    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE) {
            continue;
        }
        uint32_t d = dist2d_map(x << 16, y << 16, e->x, e->y);
        if (d < min_dist) {
            return 0;
        }
    }
    return 1;
}

static int find_spot(int need_water, int min_rel_h, uint32_t min_ent_dist,
                     uint32_t min_base_dist, int32_t *ox, int32_t *oy, uint8_t wl,
                     const vxc_mission_desc_t *m)
{
    for (int tries = 0; tries < 600; tries++) {
        int32_t x = (int32_t)(vxc_rng_next(&s_rng) & 511u);
        int32_t y = (int32_t)(vxc_rng_next(&s_rng) & 511u);
        uint32_t bd = dist2d_map(x << 16, y << 16,
                                 (int32_t)m->base_x << 16, (int32_t)m->base_y << 16);
        if (bd < min_base_dist) {
            continue;
        }
        uint8_t h = vxc_terrain_h(x, y);
        if (need_water) {
            if (h > wl || (int32_t)wl - (int32_t)h < 2) {
                continue;
            }
        } else {
            if ((int32_t)h < (int32_t)wl + min_rel_h) {
                continue;
            }
        }
        if (!is_spot_clear(x, y, min_ent_dist)) {
            continue;
        }
        *ox = x;
        *oy = y;
        return 1;
    }
    return 0;
}

static void recount_objectives(void)
{
    uint8_t radars = 0u;
    uint8_t hostiles = 0u;
    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE)) {
            continue;
        }
        if (e->flags & ENTF_HOSTILE) {
            hostiles++;
        }
        if (e->type == ENT_RADAR) {
            radars++;
        }
    }
    g_sim.radars_left = radars;
    g_sim.hostiles_left = hostiles;
}

static void populate_mission_entities(int mission_id)
{
    const vxc_mission_desc_t *m = &g_missions[mission_id];
    uint8_t wl = m->water_level;
    int32_t sx = 0, sy = 0;

    vxc_memset(g_sim.ents, 0, sizeof(g_sim.ents));

    /* Base helipad at index 0 */
    add_ent(ENT_BASE_LZ, ENTF_ALIVE, (int32_t)m->base_x, (int32_t)m->base_y,
            (int32_t)m->base_h, 9999, 10u << 8, 0);

    /* Primary radar objectives */
    for (uint8_t i = 0u; i < m->target_radars; i++) {
        if (find_spot(0, 12, 58u, 80u, &sx, &sy, wl, m)) {
            int32_t h = (int32_t)vxc_terrain_h(sx, sy);
            add_ent(ENT_RADAR, ENTF_ALIVE | ENTF_HOSTILE | ENTF_OBJECTIVE,
                    sx, sy, h, 60, 6u << 8, (int16_t)(vxc_rng_next(&s_rng) & 1023u));
        }
    }

    /* Elevated SAM launchers */
    for (uint8_t i = 0u; i < m->target_sams; i++) {
        if (find_spot(0, 18, 42u, 72u, &sx, &sy, wl, m)) {
            int32_t h = (int32_t)vxc_terrain_h(sx, sy);
            add_ent(ENT_SAM, ENTF_ALIVE | ENTF_HOSTILE,
                    sx, sy, h, 45, 5u << 8, 0);
        }
    }

    /* Patrol boats strictly over water */
    for (uint8_t i = 0u; i < m->target_boats; i++) {
        if (find_spot(1, 0, 38u, 60u, &sx, &sy, wl, m)) {
            add_ent(ENT_BOAT, ENTF_ALIVE | ENTF_HOSTILE,
                    sx, sy, (int32_t)wl, 55, 6u << 8,
                    (int16_t)(vxc_rng_next(&s_rng) & 1023u));
        }
    }

    /* Enemy patrol helicopters */
    for (uint8_t i = 0u; i < m->target_choppers; i++) {
        if (find_spot(0, -10, 52u, 85u, &sx, &sy, wl, m)) {
            int32_t h = (int32_t)vxc_terrain_h(sx, sy);
            if (h < (int32_t)wl) h = (int32_t)wl;
            add_ent(ENT_CHOPPER, ENTF_ALIVE | ENTF_HOSTILE,
                    sx, sy, h + 32, 50, 6u << 8,
                    (int16_t)(vxc_rng_next(&s_rng) & 1023u));
        }
    }

    /* Stranded survivors on flat land LZs (keep paint_pad=0 so base pad tracking stays intact) */
    uint8_t placed_surv = 0u;
    for (uint8_t i = 0u; i < m->survivors; i++) {
        if (find_spot(0, 6, 40u, 58u, &sx, &sy, wl, m)) {
            uint8_t lh = vxc_terrain_h(sx, sy);
            vxc_world_flatten(sx, sy, 3, lh, 0u);
            add_ent(ENT_SURVIVOR, ENTF_ALIVE | ENTF_OBJECTIVE,
                    sx, sy, (int32_t)lh, 100, 6u << 8, 0);
            placed_surv++;
        }
    }
    g_sim.surv_total = placed_surv;

    /* Scenic vegetation / rocks for speed sensation and parallax */
    for (int i = 0; i < 36; i++) {
        if (find_spot(0, 4, 18u, 28u, &sx, &sy, wl, m)) {
            uint8_t h = vxc_terrain_h(sx, sy);
            uint8_t ptype = ENT_TREE;
            if (mission_id == 0) {
                ptype = (h <= wl + 14u) ? ENT_PALM : ENT_TREE;
            } else if (mission_id == 1) {
                ptype = ENT_ROCK;
            } else if (mission_id == 2) {
                ptype = (h > wl + 50u) ? ENT_ROCK : ENT_TREE;
            } else {
                ptype = ENT_ROCK;
            }
            add_ent(ptype, ENTF_ALIVE, sx, sy, (int32_t)h, 20, 3u << 8, 0);
        }
    }
}

static void reset_theater(int mission_id)
{
    if (s_cached_mission == mission_id) {
        vxc_memcpy(g_sim.ents, s_initial_ents, sizeof(s_initial_ents));
        g_sim.surv_total = s_initial_survivors;
        s_rng.s = s_initial_rng;
    } else {
        vxc_rng_seed(&s_rng, g_missions[mission_id].seed ^ 0xC0DEC0DEu);
        vxc_world_generate(mission_id);
        populate_mission_entities(mission_id);
        vxc_memcpy(s_initial_ents, g_sim.ents, sizeof(s_initial_ents));
        s_initial_rng = s_rng.s;
        s_initial_survivors = g_sim.surv_total;
        s_cached_mission = mission_id;
    }
    vxc_memset(g_sim.projs, 0, sizeof(g_sim.projs));
    vxc_memset(g_sim.parts, 0, sizeof(g_sim.parts));
    g_sim.surv_aboard = 0u;
    g_sim.surv_saved = 0u;
    recount_objectives();
}

void vxc_sim_start_mission(int mission_id)
{
    if (mission_id < 0 || mission_id >= VXC_NUM_MISSIONS) {
        mission_id = 0;
    }
    const vxc_mission_desc_t *m = &g_missions[mission_id];
    reset_theater(mission_id);
    s_joy_thr_valid = 0u;
    s_launch_held = 0u;

    g_sim.mission_id = (uint8_t)mission_id;
    g_sim.state = VXC_ST_PLAY;
    g_sim.paused = 0u;

    g_sim.px = wrap_fp((int32_t)m->base_x << 16);
    g_sim.py = wrap_fp((int32_t)m->base_y << 16);
    g_sim.pz = ((int32_t)m->base_h + 38) << 8;
    g_sim.vx = 0;
    g_sim.vy = 0;
    g_sim.vz = 0;

    /* Orient player toward the first radar objective */
    int32_t start_yaw = 768; /* north default */
    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        if (g_sim.ents[i].type == ENT_RADAR) {
            int32_t dx = wrap_delta_fp(g_sim.ents[i].x, g_sim.px) >> 16;
            int32_t dy = wrap_delta_fp(g_sim.ents[i].y, g_sim.py) >> 16;
            start_yaw = vxc_atan2_1024(dy, dx);
            break;
        }
    }
    /* Lift spawn altitude above nearby ridge tops for a clear opening vista */
    int32_t spawn_h = (int32_t)m->base_h + 44;
    int32_t look_dx = vxc_cos(start_yaw);
    int32_t look_dy = vxc_sin(start_yaw);
    for (int32_t d = 12; d <= 52; d += 8) {
        int32_t sx = (int32_t)m->base_x + ((look_dx * d) >> VXC_TRIG_SHIFT);
        int32_t sy = (int32_t)m->base_y + ((look_dy * d) >> VXC_TRIG_SHIFT);
        int32_t th = (int32_t)vxc_terrain_h(sx, sy) + 22;
        if (th > spawn_h) spawn_h = th;
    }
    if (spawn_h > 220) spawn_h = 220;
    g_sim.pz = spawn_h << 8;
    g_sim.vista_z = g_sim.pz;
    g_sim.staging = 1u;
    g_sim.yaw = (start_yaw << 8) & (int32_t)YAW_MASK_FP;
    g_sim.yaw_vel = 0;
    g_sim.pitch = 0;
    g_sim.roll = 0;
    g_sim.collective = 50;
    g_sim.hover_assist = 1u;

    g_sim.hull = 100;
    g_sim.fuel = 1000;
    g_sim.ammo_gun = 400;
    g_sim.ammo_rockets = 24;
    g_sim.ammo_hellfire = 8;
    g_sim.fire_cd = 0;
    g_sim.rocket_cd = 0;
    g_sim.hellfire_cd = 0;
    g_sim.locked_ent = -1;
    g_sim.sam_warning = 0u;
    g_sim.damage_flash = 0u;
    g_sim.muzzle_flash = 0u;
    g_sim.hit_marker = 0u;
    g_sim.winch_pct = 0u;
    g_sim.at_base = 1u;
    g_sim.score = 0u;
    g_sim.sim_tick = 0u;
    g_sim.sfx_events = 0u;
    g_sim.rotor_phase = 0u;

    s_in_turn = 0;
    s_in_pitch = 0;
    s_in_coll_delta = 0;
    s_in_strafe = 0;
    s_in_gun = 0u;
    s_in_rkt = 0u;
    s_in_hf = 0u;

    vxc_sim_toast(m->name, 90u);
}

void vxc_sim_init(int mission_id, uint8_t start_state)
{
    s_cached_mission = -1;
    vxc_memset(&g_sim, 0, sizeof(g_sim));
    vxc_memset(s_prev_keys, 0, sizeof(s_prev_keys));
    s_prev_joy_thr = 0u;
    s_joy_thr_valid = 0u;

    g_sim.detail = VXC_DET_HIGH;
    g_sim.cockpit_on = 1u;
    g_sim.show_perf = 0u;
    g_sim.use_asm = 1u;
    g_sim.music_on = 1u;
    g_sim.radar_zoom = 0u;
    g_sim.locked_ent = -1;

    vxc_sim_start_mission(mission_id);
    g_sim.state = start_state;

    if (start_state == VXC_ST_TITLE) {
        vxc_sim_toast("VOXELCOPTER READY", 120u);
    }
}

void vxc_sim_start_bench(void)
{
    if (g_sim.state == VXC_ST_BENCH) return;
    vxc_memcpy(&s_saved_flight, &g_sim, sizeof(g_sim));
    s_saved_rng = s_rng.s;
    vxc_sim_start_mission(0);
    g_sim.state = VXC_ST_BENCH;
    g_sim.bench_frame = 0u;
    g_sim.paused = 0u;
    g_sim.cockpit_on = 1u;
    vxc_sim_toast("BENCHMARK 120F", 120u);
}

/* Rebuild terrain and rescue sites on a theater change. The snapshot includes
 * damage, objectives and the position at which the player left off. */
void vxc_sim_finish_bench(void)
{
    if (g_sim.state != VXC_ST_BENCH) return;
    if (s_saved_flight.mission_id != g_sim.mission_id) {
        reset_theater(s_saved_flight.mission_id);
    }
    vxc_memcpy(&g_sim, &s_saved_flight, sizeof(g_sim));
    s_rng.s = s_saved_rng;
}

static int32_t axis_dz(int8_t v, int32_t dz)
{
    int32_t iv = (int32_t)v;
    if (iv > -dz && iv < dz) {
        return 0;
    }
    return iv;
}

void vxc_sim_apply_joystick(const vc_input_t *in,
                            int32_t *out_turn,
                            int32_t *out_pitch,
                            int32_t *out_coll,
                            int32_t *out_strafe,
                            uint8_t *out_fire_gun,
                            uint8_t *out_fire_rkt,
                            uint8_t *out_fire_hf,
                            uint8_t *out_hover_tog)
{
    if (out_turn)      *out_turn = 0;
    if (out_pitch)     *out_pitch = 0;
    if (out_coll)      *out_coll = 0;
    if (out_strafe)    *out_strafe = 0;
    if (out_fire_gun)  *out_fire_gun = 0u;
    if (out_fire_rkt)  *out_fire_rkt = 0u;
    if (out_fire_hf)   *out_fire_hf = 0u;
    if (out_hover_tog) *out_hover_tog = 0u;

    if (!in) {
        return;
    }

    int32_t turn   = axis_dz(in->joy_x1, 8);
    int32_t pitch  = -axis_dz(in->joy_y1, 8); /* stick forward (-Y) => +pitch */
    int32_t strafe = 0;
    int32_t coll   = 0;

    if (in->joy_type == VC_JOYT_2X2B) {
        strafe = axis_dz(in->joy_x2, 8);
        coll   = -axis_dz(in->joy_y2, 8);
    } else if (in->joy_type >= VC_JOYT_FLIGHT) {
        /* Throttle 0..255 maps to collective 0..100 */
        coll = ((int32_t)in->joy_thr * 100 + 127) / 255;
        int32_t rud = (int32_t)in->joy_rud - 128;
        if (rud < -8 || rud > 8) {
            strafe = vxc_clamp32(rud, -127, 127);
            turn = vxc_clamp32(turn + (rud >> 1), -127, 127);
        }
        if (in->joy_hat & VC_JOYD_UP) {
            coll = vxc_clamp32(coll + 20, 0, 100);
        }
        if (in->joy_hat & VC_JOYD_DOWN) {
            coll = vxc_clamp32(coll - 20, 0, 100);
        }
        if (in->joy_hat & VC_JOYD_LEFT) {
            strafe = vxc_clamp32(strafe - 96, -127, 127);
        }
        if (in->joy_hat & VC_JOYD_RIGHT) {
            strafe = vxc_clamp32(strafe + 96, -127, 127);
        }
    }

    if (out_turn)      *out_turn = turn;
    if (out_pitch)     *out_pitch = pitch;
    if (out_coll)      *out_coll = coll;
    if (out_strafe)    *out_strafe = strafe;
    if (out_fire_gun)  *out_fire_gun = (uint8_t)((in->joy_btn & 0x01u) ? 1u : 0u);
    if (out_fire_rkt)  *out_fire_rkt = (uint8_t)((in->joy_btn & 0x02u) ? 1u : 0u);
    if (out_fire_hf)   *out_fire_hf  = (uint8_t)((in->joy_btn & 0x04u) ? 1u : 0u);
    if (out_hover_tog) *out_hover_tog = (uint8_t)((in->joy_press & 0x08u) ? 1u : 0u);
}

static void cycle_detail(void)
{
    g_sim.detail = (uint8_t)((g_sim.detail + 1u) % 3u);
    if (g_sim.detail == VXC_DET_LOW)  vxc_sim_toast("DETAIL: LOW", 50u);
    if (g_sim.detail == VXC_DET_MED)  vxc_sim_toast("DETAIL: MED", 50u);
    if (g_sim.detail == VXC_DET_HIGH) vxc_sim_toast("DETAIL: HIGH", 50u);
    g_sim.sfx_events |= SFX_EV_MENU;
}

void vxc_sim_handle_input(const vc_input_t *in, uint32_t dt_ticks)
{
    (void)dt_ticks;
    if (!in) {
        return;
    }

    const uint8_t *km = in->keymap;

    /* Host-level flags */
    if (in->flags & VC_IN_MISSION_REQ) {
        vxc_sim_start_mission((int)(in->mission_req & 3u));
        vxc_memcpy(s_prev_keys, km, 16u);
        return;
    }
    if (g_sim.state == VXC_ST_BENCH) {
        if (key_edge(km, SC_ESC)) {
            vxc_sim_finish_bench();
            vxc_sim_toast("BENCH CANCELLED", 45u);
        }
        vxc_memcpy(s_prev_keys, km, 16u);
        return;
    }
    if (in->flags & VC_IN_BENCH_REQ) {
        vxc_sim_start_bench();
        vxc_memcpy(s_prev_keys, km, 16u);
        return;
    }
    if (in->flags & VC_IN_PAUSE_TOG) {
        if (g_sim.state == VXC_ST_PLAY) {
            g_sim.paused = (uint8_t)!g_sim.paused;
            vxc_sim_toast(g_sim.paused ? "PAUSED" : "RESUMED", 45u);
        }
    }

    /* Global function-key toggles */
    if (key_edge(km, SC_F1)) {
        cycle_detail();
    }
    if (key_edge(km, SC_F2)) {
        g_sim.cockpit_on = (uint8_t)!g_sim.cockpit_on;
        vxc_sim_toast(g_sim.cockpit_on ? "COCKPIT: ON" : "COCKPIT: FULL", 45u);
        g_sim.sfx_events |= SFX_EV_MENU;
    }
    if (key_edge(km, SC_F3)) {
        g_sim.show_perf = (uint8_t)!g_sim.show_perf;
        vxc_sim_toast(g_sim.show_perf ? "PERF: ON" : "PERF: OFF", 45u);
        g_sim.sfx_events |= SFX_EV_MENU;
    }
    if (key_edge(km, SC_F4)) {
        g_sim.music_on = (uint8_t)!g_sim.music_on;
        vxc_sim_toast(g_sim.music_on ? "MUSIC: ON" : "MUSIC: OFF", 45u);
        g_sim.sfx_events |= SFX_EV_MENU;
    }
    if (key_edge(km, SC_F8)) {
        g_sim.use_asm = (uint8_t)!g_sim.use_asm;
        vxc_sim_toast(g_sim.use_asm ? "RENDER: ASM" : "RENDER: C REF", 45u);
        g_sim.sfx_events |= SFX_EV_MENU;
    }
    if (key_edge(km, SC_F9)) {
        vxc_sim_start_bench();
        vxc_memcpy(s_prev_keys, km, 16u);
        return;
    }

    /* Reset per-tick flight inputs */
    s_in_turn = 0;
    s_in_pitch = 0;
    s_in_coll_delta = 0;
    s_in_strafe = 0;
    s_in_gun = 0u;
    s_in_rkt = 0u;
    s_in_hf = 0u;

    /* Update joystick metadata */
    g_sim.joy_connected = (uint8_t)((in->joy_axes != 0u) ? 1u : 0u);
    g_sim.joy_type = in->joy_type;
    g_sim.joy_x = in->joy_x1;
    g_sim.joy_y = in->joy_y1;
    g_sim.joy_thr = in->joy_thr;
    g_sim.prev_btn = in->joy_btn;

    if (g_sim.state == VXC_ST_TITLE || g_sim.state == VXC_ST_BRIEF ||
        g_sim.state == VXC_ST_WIN   || g_sim.state == VXC_ST_DEAD) {
        if (key_edge(km, SC_ESC)) {
            g_sim.state = VXC_ST_TITLE;
            g_sim.sfx_events |= SFX_EV_MENU;
            vxc_memcpy(s_prev_keys, km, 16u);
            return;
        }
        uint8_t key;
        for (key = SC_1; key <= SC_4 && !key_edge(km, key); ++key) {}
        if (key <= SC_4) {
            vxc_sim_start_mission(key - SC_1);
            g_sim.state = VXC_ST_BRIEF;
            g_sim.sfx_events |= SFX_EV_MENU;
        } else if (key_edge(km, SC_B)) {
            vxc_sim_start_bench();
        } else if ((!key_down(km, SC_LALT) && key_edge(km, SC_ENTER)) ||
                   key_edge(km, SC_SPACE) || (in->joy_press & 0x01u)) {
            if (g_sim.state == VXC_ST_BRIEF) {
                g_sim.state = VXC_ST_PLAY;
                g_sim.paused = 0u;
            } else {
                int mission = g_sim.mission_id;
                if (g_sim.state == VXC_ST_WIN) mission = (mission + 1) % VXC_NUM_MISSIONS;
                vxc_sim_start_mission(mission);
            }
            s_launch_held = 1u;
            g_sim.sfx_events |= SFX_EV_MENU;
        }
        vxc_memcpy(s_prev_keys, km, 16u);
        return;
    }

    /* VXC_ST_PLAY controls */
    if (key_edge(km, SC_ESC)) {
        g_sim.state = VXC_ST_TITLE;
        g_sim.paused = 0u;
        vxc_sim_toast("MAIN MENU", 45u);
        vxc_memcpy(s_prev_keys, km, 16u);
        return;
    }
    if (key_edge(km, SC_P)) {
        g_sim.paused = (uint8_t)!g_sim.paused;
        vxc_sim_toast(g_sim.paused ? "PAUSED" : "RESUMED", 45u);
        g_sim.sfx_events |= SFX_EV_MENU;
    }
    if (key_edge(km, SC_R)) {
        g_sim.radar_zoom = (uint8_t)!g_sim.radar_zoom;
        vxc_sim_toast(g_sim.radar_zoom ? "RADAR: CLOSE" : "RADAR: WIDE", 35u);
        g_sim.sfx_events |= SFX_EV_MENU;
    }
    if (key_edge(km, SC_H)) {
        g_sim.hover_assist = (uint8_t)!g_sim.hover_assist;
        vxc_sim_toast(g_sim.hover_assist ? "HOVER ASSIST: ON" : "HOVER ASSIST: OFF", 40u);
        g_sim.sfx_events |= SFX_EV_MENU;
    }

    /* Use each mouse delta once, independent of the number of physics
     * steps this frame. Up increases the collective. */
    if (!g_sim.paused && (in->flags & VC_IN_FSX)) {
        g_sim.yaw = (g_sim.yaw + in->mouse_dx * 128) & (int32_t)YAW_MASK_FP;
        g_sim.collective = (int16_t)vxc_clamp32(g_sim.collective - in->mouse_dy, 0, 100);
    }

    /* Keyboard axes */
    if (key_down(km, SC_A) || key_down(km, SC_LEFT))  s_in_turn -= 110;
    if (key_down(km, SC_D) || key_down(km, SC_RIGHT)) s_in_turn += 110;
    if (key_down(km, SC_W) || key_down(km, SC_UP))    s_in_pitch += 110;
    if (key_down(km, SC_S) || key_down(km, SC_DOWN))  s_in_pitch -= 110;
    if (key_down(km, SC_Z) || key_down(km, SC_COMMA)) s_in_strafe -= 110;
    if (key_down(km, SC_X) || key_down(km, SC_DOT))   s_in_strafe += 110;
    if (key_down(km, SC_Q) || key_down(km, SC_PGUP))  s_in_coll_delta += 3;
    if (key_down(km, SC_E) || key_down(km, SC_PGDN))  s_in_coll_delta -= 3;

    if (!key_down(km, SC_SPACE) && !key_down(km, SC_ENTER) && !(in->joy_btn & 1u)) {
        s_launch_held = 0u;
    }
    if ((!s_launch_held && key_down(km, SC_SPACE)) || key_down(km, SC_LCTRL) || (in->mouse_btn & 0x01u)) s_in_gun = 1u;
    if ((!s_launch_held && !key_down(km, SC_LALT) && key_down(km, SC_ENTER)) ||
        key_down(km, SC_TAB) || (in->mouse_btn & 0x02u)) s_in_rkt = 1u;
    if (key_down(km, SC_M) || key_down(km, SC_LSHIFT)) s_in_hf = 1u;

    /* Joystick overlay when connected */
    if (g_sim.joy_connected) {
        int32_t jt = 0, jp = 0, jc = 0, js = 0;
        uint8_t jgun = 0u, jrkt = 0u, jhf = 0u, jhov = 0u;
        vxc_sim_apply_joystick(in, &jt, &jp, &jc, &js, &jgun, &jrkt, &jhf, &jhov);

        s_in_turn   = vxc_clamp32(s_in_turn + jt, -127, 127);
        s_in_pitch  = vxc_clamp32(s_in_pitch + jp, -127, 127);
        s_in_strafe = vxc_clamp32(s_in_strafe + js, -127, 127);
        if (jgun && !s_launch_held) s_in_gun = 1u;
        if (jrkt) s_in_rkt = 1u;
        if (jhf)  s_in_hf = 1u;
        if (jhov) {
            g_sim.hover_assist = (uint8_t)!g_sim.hover_assist;
            vxc_sim_toast(g_sim.hover_assist ? "HOVER ASSIST: ON" : "HOVER ASSIST: OFF", 40u);
        }

        if (in->joy_type >= VC_JOYT_FLIGHT) {
            if (!s_joy_thr_valid || in->joy_thr != s_prev_joy_thr) {
                g_sim.collective = (int16_t)vxc_clamp32(jc, 0, 100);
                s_prev_joy_thr = in->joy_thr;
                s_joy_thr_valid = 1u;
            }
        } else if (jc != 0) {
            s_in_coll_delta += jc >> 5;
        }
    }

    vxc_memcpy(s_prev_keys, km, 16u);
}

static void damage_entity(int idx, int16_t dmg)
{
    vxc_ent_t *e = &g_sim.ents[idx];
    if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE) || !(e->flags & ENTF_HOSTILE)) {
        return;
    }
    e->hp = (int16_t)(e->hp - dmg);
    g_sim.hit_marker = 255u;

    if (e->hp <= 0) {
        e->hp = 0;
        e->flags &= (uint8_t)~ENTF_ALIVE;
        spawn_explosion(e->x, e->y, e->z + (4 << 8), 1);
        g_sim.sfx_events |= SFX_EV_EXPLODE;

        uint32_t pts = 250u;
        if (e->type == ENT_RADAR) {
            pts = 1000u;
            vxc_sim_toast("RADAR DESTROYED +1000", 60u);
        } else if (e->type == ENT_SAM) {
            pts = 600u;
            vxc_sim_toast("SAM SITE DESTROYED +600", 55u);
        } else if (e->type == ENT_BOAT) {
            pts = 500u;
            vxc_sim_toast("PATROL BOAT SUNK +500", 55u);
        } else if (e->type == ENT_CHOPPER) {
            pts = 750u;
            vxc_sim_toast("ENEMY CHOPPER DOWN +750", 55u);
        }
        g_sim.score += pts;
        if (g_sim.locked_ent == idx) {
            g_sim.locked_ent = -1;
        }
        recount_objectives();
    } else {
        g_sim.sfx_events |= SFX_EV_HIT;
        spawn_explosion(e->x, e->y, e->z + (3 << 8), 0);
    }
}

static void apply_splash_damage(int32_t x, int32_t y, int32_t z, uint32_t radius, int16_t max_dmg)
{
    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE) || !(e->flags & ENTF_HOSTILE)) {
            continue;
        }
        uint32_t d = dist2d_map(x, y, e->x, e->y);
        int32_t dz = vxc_abs32((z - e->z) >> 8);
        if (d <= radius && dz <= 24) {
            int16_t dmg = (int16_t)((max_dmg * (int32_t)(radius + 4u - d)) / (int32_t)(radius + 4u));
            if (dmg > 0) {
                damage_entity(i, dmg);
            }
        }
    }
}

static void update_target_lock(void)
{
    int32_t pyaw = (g_sim.yaw >> 8) & 1023;
    int32_t pxm = g_sim.px >> 16;
    int32_t pym = g_sim.py >> 16;
    int32_t pzm = g_sim.pz >> 8;

    int16_t best_idx = -1;
    uint32_t best_score = 0xFFFFFFFFu;

    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE) || !(e->flags & ENTF_HOSTILE)) {
            continue;
        }
        uint32_t d = dist2d_map(g_sim.px, g_sim.py, e->x, e->y);
        if (d < 8u || d > 210u) {
            continue;
        }
        int32_t dx = wrap_delta_fp(e->x, g_sim.px) >> 16;
        int32_t dy = wrap_delta_fp(e->y, g_sim.py) >> 16;
        int32_t ang = vxc_atan2_1024(dy, dx);
        int32_t da = vxc_abs32(wrap_delta_ang(ang, pyaw));
        if (da > 84) {
            continue;
        }
        if (!vxc_world_los(pxm, pym, pzm, e->x >> 16, e->y >> 16, (e->z >> 8) + 4)) {
            continue;
        }
        uint32_t score = d + (uint32_t)(da * 2);
        if (score < best_score) {
            best_score = score;
            best_idx = (int16_t)i;
        }
    }

    if (best_idx >= 0 && best_idx != g_sim.locked_ent) {
        g_sim.sfx_events |= SFX_EV_LOCK;
    }
    g_sim.locked_ent = best_idx;
}

static void fire_player_weapons(void)
{
    int32_t ya = (g_sim.yaw >> 8) & 1023;
    int32_t fx = vxc_cos(ya);
    int32_t fy = vxc_sin(ya);
    int32_t rx = vxc_cos(ya + 256);
    int32_t ry = vxc_sin(ya + 256);

    if (s_in_gun && g_sim.fire_cd <= 0 && g_sim.ammo_gun > 0) {
        int32_t spread = ((int32_t)(vxc_rng_next(&s_rng) & 127u) - 64) << 7;
        int32_t pvx = g_sim.vx + (fx * 9) + ((rx * spread) >> 14);
        int32_t pvy = g_sim.vy + (fy * 9) + ((ry * spread) >> 14);
        int32_t pvz = -24;
        if (g_sim.locked_ent >= 0) {
            vxc_ent_t *te = &g_sim.ents[g_sim.locked_ent];
            uint32_t d = dist2d_map(g_sim.px, g_sim.py, te->x, te->y);
            if (d > 4u) {
                int32_t ticks = (int32_t)(d / 3u);
                if (ticks < 1) ticks = 1;
                pvz = (te->z + (3 << 8) - g_sim.pz) / ticks;
                pvz = vxc_clamp32(pvz, -160, 120);
            }
        }
        spawn_proj(g_sim.px + fx * 12, g_sim.py + fy * 12, g_sim.pz - (2 << 8),
                   pvx, pvy, pvz, PROJ_VULCAN, 0u, -1, 36u);
        g_sim.ammo_gun--;
        g_sim.fire_cd = 2;
        g_sim.muzzle_flash = 180u;
        g_sim.sfx_events |= SFX_EV_GUN;
    }

    if (s_in_rkt && g_sim.rocket_cd <= 0 && g_sim.ammo_rockets > 0) {
        int32_t side = (g_sim.ammo_rockets & 1) ? 1 : -1;
        spawn_proj(g_sim.px + fx * 10 + rx * (side * 6),
                   g_sim.py + fy * 10 + ry * (side * 6),
                   g_sim.pz - (3 << 8),
                   g_sim.vx + fx * 7, g_sim.vy + fy * 7, -36,
                   PROJ_ROCKET, 0u, -1, 64u);
        g_sim.ammo_rockets--;
        g_sim.rocket_cd = 8;
        g_sim.muzzle_flash = 220u;
        g_sim.sfx_events |= SFX_EV_ROCKET;
    }

    if (s_in_hf && g_sim.hellfire_cd <= 0 && g_sim.ammo_hellfire > 0) {
        spawn_proj(g_sim.px + fx * 10, g_sim.py + fy * 10, g_sim.pz - (4 << 8),
                   g_sim.vx + fx * 6, g_sim.vy + fy * 6, -12,
                   PROJ_HELLFIRE, 0u, g_sim.locked_ent, 110u);
        g_sim.ammo_hellfire--;
        g_sim.hellfire_cd = 16;
        g_sim.muzzle_flash = 255u;
        g_sim.sfx_events |= SFX_EV_HELLFIRE;
        if (g_sim.locked_ent >= 0) {
            vxc_sim_toast("FOX-2 HELLFIRE AWAY", 35u);
        }
    }
}

static void update_particles(void)
{
    for (int i = 0; i < VXC_MAX_PARTS; i++) {
        vxc_part_t *p = &g_sim.parts[i];
        if (p->type == PART_NONE) {
            continue;
        }
        p->x = wrap_fp(p->x + p->vx);
        p->y = wrap_fp(p->y + p->vy);
        p->z += p->vz;
        if (p->type == PART_SMOKE || p->type == PART_FLARE) {
            p->vx = (p->vx * 7) >> 3;
            p->vy = (p->vy * 7) >> 3;
        } else if (p->type == PART_SPARK) {
            p->vz -= 16;
        }
        if (p->life <= 1u) {
            p->type = PART_NONE;
        } else {
            p->life--;
        }
    }
}

static void update_projectiles(void)
{
    for (int i = 0; i < VXC_MAX_PROJS; i++) {
        vxc_proj_t *pr = &g_sim.projs[i];
        if (pr->type == PROJ_NONE) {
            continue;
        }

        /* Homing steering */
        if (pr->type == PROJ_HELLFIRE && pr->target_idx >= 0 && pr->target_idx < VXC_MAX_ENTS) {
            vxc_ent_t *te = &g_sim.ents[pr->target_idx];
            if (te->flags & ENTF_ALIVE) {
                int32_t dx = wrap_delta_fp(te->x, pr->x);
                int32_t dy = wrap_delta_fp(te->y, pr->y);
                int32_t ang = vxc_atan2_1024(dy >> 12, dx >> 12);
                int32_t tvx = vxc_cos(ang) * 9;
                int32_t tvy = vxc_sin(ang) * 9;
                int32_t tvz = vxc_clamp32((te->z + (3 << 8) - pr->z) >> 3, -180, 180);
                pr->vx = (pr->vx * 3 + tvx) >> 2;
                pr->vy = (pr->vy * 3 + tvy) >> 2;
                pr->vz = (pr->vz * 3 + tvz) >> 2;
            }
            if ((pr->life & 1u) == 0u) {
                spawn_part(pr->x, pr->y, pr->z, 0, 0, 24, PART_SMOKE,
                           (uint8_t)(PAL_FIRE_BASE + 2u), 2u, 14u);
            }
        } else if (pr->type == PROJ_ROCKET) {
            if ((pr->life & 1u) == 0u) {
                spawn_part(pr->x, pr->y, pr->z, 0, 0, 16, PART_SMOKE,
                           (uint8_t)(PAL_FIRE_BASE + 1u), 2u, 10u);
            }
        } else if (pr->type == PROJ_SAM) {
            int32_t dx = wrap_delta_fp(g_sim.px, pr->x);
            int32_t dy = wrap_delta_fp(g_sim.py, pr->y);
            int32_t ang = vxc_atan2_1024(dy >> 12, dx >> 12);
            int32_t tvx = vxc_cos(ang) * 6;
            int32_t tvy = vxc_sin(ang) * 6;
            int32_t tvz = vxc_clamp32((g_sim.pz - pr->z) >> 3, -140, 140);
            pr->vx = (pr->vx * 5 + tvx) / 6;
            pr->vy = (pr->vy * 5 + tvy) / 6;
            pr->vz = (pr->vz * 5 + tvz) / 6;
            g_sim.sam_warning = 60u;
            if ((pr->life & 1u) == 0u) {
                spawn_part(pr->x, pr->y, pr->z, 0, 0, 20, PART_SMOKE,
                           (uint8_t)(PAL_FIRE_BASE + 3u), 2u, 16u);
            }
        }

        pr->x = wrap_fp(pr->x + pr->vx);
        pr->y = wrap_fp(pr->y + pr->vy);
        pr->z += pr->vz;

        int hit = 0;

        /* Ground impact */
        int32_t gh = (int32_t)vxc_terrain_h(pr->x >> 16, pr->y >> 16) << 8;
        if (pr->z <= gh) {
            if (pr->type == PROJ_ROCKET) {
                apply_splash_damage(pr->x, pr->y, pr->z, 14u, 36);
                spawn_explosion(pr->x, pr->y, gh + (2 << 8), 0);
            } else if (pr->type == PROJ_HELLFIRE) {
                apply_splash_damage(pr->x, pr->y, pr->z, 20u, 70);
                spawn_explosion(pr->x, pr->y, gh + (3 << 8), 1);
            } else {
                spawn_part(pr->x, pr->y, gh + (1 << 8), 0, 0, 48,
                           PART_SPARK, (uint8_t)(PAL_FIRE_BASE + 10u), 1u, 8u);
            }
            hit = 1;
        }

        /* Hit checks */
        if (!hit && !pr->from_enemy) {
            for (int j = 0; j < VXC_MAX_ENTS; j++) {
                vxc_ent_t *e = &g_sim.ents[j];
                if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE) || !(e->flags & ENTF_HOSTILE)) {
                    continue;
                }
                uint32_t d = dist2d_map(pr->x, pr->y, e->x, e->y);
                uint32_t hr = (uint32_t)(e->radius >> 8) + 3u;
                int32_t dz = vxc_abs32((pr->z - e->z) >> 8);
                if (d <= hr && dz <= 14) {
                    if (pr->type == PROJ_VULCAN) {
                        damage_entity(j, 12);
                    } else if (pr->type == PROJ_ROCKET) {
                        damage_entity(j, 42);
                        apply_splash_damage(pr->x, pr->y, pr->z, 14u, 20);
                    } else if (pr->type == PROJ_HELLFIRE) {
                        damage_entity(j, 90);
                        apply_splash_damage(pr->x, pr->y, pr->z, 18u, 32);
                    }
                    hit = 1;
                    break;
                }
            }
        } else if (!hit && pr->from_enemy && g_sim.state == VXC_ST_PLAY) {
            uint32_t d = dist2d_map(pr->x, pr->y, g_sim.px, g_sim.py);
            int32_t dz = vxc_abs32((pr->z - g_sim.pz) >> 8);
            if (d <= 6u && dz <= 10) {
                int16_t dmg = (pr->type == PROJ_SAM) ? 18 : 7;
                g_sim.hull = (int16_t)(g_sim.hull - dmg);
                g_sim.damage_flash = 220u;
                g_sim.sfx_events |= SFX_EV_HIT;
                spawn_explosion(pr->x, pr->y, pr->z, 0);
                if (g_sim.hull <= 0) {
                    g_sim.hull = 0;
                    g_sim.state = VXC_ST_DEAD;
                    spawn_explosion(g_sim.px, g_sim.py, g_sim.pz, 1);
                    g_sim.sfx_events |= SFX_EV_EXPLODE;
                    vxc_sim_toast("AIRCRAFT DESTROYED - ENTER RETRY", 255u);
                }
                hit = 1;
            }
        }

        if (hit || pr->life <= 1u) {
            pr->type = PROJ_NONE;
        } else {
            pr->life--;
        }
    }
}

static void update_entities(void)
{
    const vxc_mission_desc_t *m = &g_missions[g_sim.mission_id];
    uint8_t wl = m->water_level;
    int32_t pxm = g_sim.px >> 16;
    int32_t pym = g_sim.py >> 16;
    int32_t pzm = g_sim.pz >> 8;

    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        vxc_ent_t *e = &g_sim.ents[i];
        if (e->type == ENT_NONE || !(e->flags & ENTF_ALIVE)) {
            continue;
        }

        if (e->type == ENT_RADAR) {
            e->yaw = (int16_t)((e->yaw + 7) & 1023);
        } else if (e->type == ENT_SURVIVOR) {
            e->timer++;
            if ((e->timer & 7u) == 0u) {
                spawn_part(e->x, e->y, e->z + (3 << 8),
                           ((int32_t)(vxc_rng_next(&s_rng) & 31u) - 16) << 7,
                           ((int32_t)(vxc_rng_next(&s_rng) & 31u) - 16) << 7,
                           96, PART_FLARE, 245u, 2u, 28u);
            }
        } else if (e->type == ENT_SAM) {
            if (e->timer > 0u) e->timer--;
            uint32_t d = dist2d_map(e->x, e->y, g_sim.px, g_sim.py);
            if (d < 195u && !g_sim.staging && g_sim.state == VXC_ST_PLAY) {
                if (vxc_world_los(e->x >> 16, e->y >> 16, (e->z >> 8) + 6, pxm, pym, pzm)) {
                    int32_t dx = wrap_delta_fp(g_sim.px, e->x) >> 16;
                    int32_t dy = wrap_delta_fp(g_sim.py, e->y) >> 16;
                    e->yaw = (int16_t)vxc_atan2_1024(dy, dx);
                    if (g_sim.sam_warning < 20u) g_sim.sam_warning = 20u;
                    if (e->timer == 0u) {
                        spawn_proj(e->x, e->y, e->z + (7 << 8),
                                   vxc_cos(e->yaw) * 4, vxc_sin(e->yaw) * 4, 140,
                                   PROJ_SAM, 1u, -1, 130u);
                        e->timer = 115u;
                        g_sim.sam_warning = 90u;
                        g_sim.sfx_events |= SFX_EV_SAM;
                        vxc_sim_toast("SAM LAUNCH DETECTED!", 45u);
                    }
                }
            }
        } else if (e->type == ENT_BOAT) {
            /* Gentle patrol over water */
            int32_t nx = wrap_fp(e->x + vxc_cos(e->yaw) * 2);
            int32_t ny = wrap_fp(e->y + vxc_sin(e->yaw) * 2);
            if (vxc_terrain_h(nx >> 16, ny >> 16) > wl - 1u) {
                e->yaw = (int16_t)((e->yaw + 512) & 1023);
            } else {
                e->x = nx;
                e->y = ny;
            }
            if (e->timer > 0u) e->timer--;
            uint32_t d = dist2d_map(e->x, e->y, g_sim.px, g_sim.py);
            if (d < 155u && !g_sim.staging && e->timer == 0u && g_sim.state == VXC_ST_PLAY) {
                if (vxc_world_los(e->x >> 16, e->y >> 16, (e->z >> 8) + 6, pxm, pym, pzm)) {
                    int32_t dx = wrap_delta_fp(g_sim.px, e->x) >> 16;
                    int32_t dy = wrap_delta_fp(g_sim.py, e->y) >> 16;
                    int32_t ang = vxc_atan2_1024(dy, dx);
                    int32_t ticks = (int32_t)(d / 2u);
                    if (ticks < 1) ticks = 1;
                    int32_t vz = vxc_clamp32((g_sim.pz - e->z) / ticks, -96, 120);
                    spawn_proj(e->x, e->y, e->z + (6 << 8),
                               vxc_cos(ang) * 5, vxc_sin(ang) * 5, vz,
                               PROJ_ENEMY_AA, 1u, -1, 60u);
                    e->timer = 55u;
                }
            }
        } else if (e->type == ENT_CHOPPER) {
            uint32_t d = dist2d_map(e->x, e->y, g_sim.px, g_sim.py);
            if (d < 175u && !g_sim.staging && g_sim.state == VXC_ST_PLAY) {
                int32_t dx = wrap_delta_fp(g_sim.px, e->x) >> 16;
                int32_t dy = wrap_delta_fp(g_sim.py, e->y) >> 16;
                int32_t target_yaw = vxc_atan2_1024(dy, dx);
                e->yaw = (int16_t)((e->yaw + (wrap_delta_ang(target_yaw, e->yaw) >> 3)) & 1023);
                if (e->timer == 0u && vxc_world_los(e->x >> 16, e->y >> 16, e->z >> 8, pxm, pym, pzm)) {
                    int32_t ticks = (int32_t)(d / 2u);
                    if (ticks < 1) ticks = 1;
                    int32_t vz = vxc_clamp32((g_sim.pz - e->z) / ticks, -100, 100);
                    spawn_proj(e->x, e->y, e->z - (2 << 8),
                               vxc_cos(target_yaw) * 6, vxc_sin(target_yaw) * 6, vz,
                               PROJ_ENEMY_AA, 1u, -1, 56u);
                    e->timer = 46u;
                }
            } else {
                e->yaw = (int16_t)((e->yaw + 4) & 1023);
            }
            if (e->timer > 0u) e->timer--;

            e->x = wrap_fp(e->x + vxc_cos(e->yaw) * 3);
            e->y = wrap_fp(e->y + vxc_sin(e->yaw) * 3);
            int32_t gh = (int32_t)vxc_terrain_h(e->x >> 16, e->y >> 16);
            if (gh < (int32_t)wl) gh = (int32_t)wl;
            int32_t target_z = (gh + 30) << 8;
            e->z += (target_z - e->z) >> 4;
        }
    }
}

static void update_rescue_and_base(void)
{
    int32_t gh = (int32_t)vxc_terrain_h_fp(g_sim.px, g_sim.py);
    int32_t wl = (int32_t)g_missions[g_sim.mission_id].water_level;
    int32_t floor_h = (gh > wl) ? gh : wl;
    int32_t agl = (g_sim.pz >> 8) - floor_h;
    int32_t spd = vxc_abs32(g_sim.vx >> 12) + vxc_abs32(g_sim.vy >> 12);

    /* Base LZ check (index 0) */
    g_sim.at_base = 0u;
    if (g_sim.ents[0].type == ENT_BASE_LZ) {
        uint32_t bd = dist2d_map(g_sim.px, g_sim.py, g_sim.ents[0].x, g_sim.ents[0].y);
        if (bd <= 20u && agl <= 28) {
            g_sim.at_base = 1u;
            if ((g_sim.sim_tick & 3u) == 0u) {
                if (g_sim.hull < 100) g_sim.hull++;
                if (g_sim.fuel < 1000) g_sim.fuel = (int16_t)vxc_clamp32(g_sim.fuel + 15, 0, 1000);
                if (g_sim.ammo_gun < 400) g_sim.ammo_gun = (int16_t)vxc_clamp32(g_sim.ammo_gun + 10, 0, 400);
                if (g_sim.ammo_rockets < 24 && (g_sim.sim_tick & 7u) == 0u) g_sim.ammo_rockets++;
                if (g_sim.ammo_hellfire < 8 && (g_sim.sim_tick & 15u) == 0u) g_sim.ammo_hellfire++;
            }
            if (g_sim.surv_aboard > 0u) {
                g_sim.surv_saved = (uint8_t)(g_sim.surv_saved + g_sim.surv_aboard);
                g_sim.score += (uint32_t)g_sim.surv_aboard * 1000u;
                g_sim.surv_aboard = 0u;
                g_sim.sfx_events |= SFX_EV_RESCUED;
                vxc_sim_toast("SURVIVORS SAFE! +1000", 75u);
            }
        }
    }

    /* Survivor winch check */
    int winching = 0;
    for (int i = 0; i < VXC_MAX_ENTS; i++) {
        vxc_ent_t *e = &g_sim.ents[i];
        if (e->type != ENT_SURVIVOR || !(e->flags & ENTF_ALIVE) || (e->flags & ENTF_RESCUED)) {
            continue;
        }
        uint32_t d = dist2d_map(g_sim.px, g_sim.py, e->x, e->y);
        if (d <= 18u && agl <= 34 && spd <= 36) {
            winching = 1;
            g_sim.winch_pct = (uint8_t)(g_sim.winch_pct + 2u);
            if ((g_sim.sim_tick & 7u) == 0u) {
                g_sim.sfx_events |= SFX_EV_WINCH;
            }
            if (g_sim.winch_pct >= 100u) {
                g_sim.winch_pct = 0u;
                e->flags |= ENTF_RESCUED;
                e->flags &= (uint8_t)~ENTF_ALIVE;
                g_sim.surv_aboard++;
                g_sim.score += 500u;
                g_sim.sfx_events |= SFX_EV_RESCUED;
                vxc_sim_toast("SURVIVOR ABOARD! RTB", 80u);
            }
            break;
        }
    }
    if (!winching && g_sim.winch_pct > 0u) {
        g_sim.winch_pct = (g_sim.winch_pct > 3u) ? (uint8_t)(g_sim.winch_pct - 3u) : 0u;
    }

    /* Victory check: all radars destroyed and all survivors returned to base */
    if (g_sim.radars_left == 0u && g_sim.surv_saved >= g_sim.surv_total &&
        g_sim.state == VXC_ST_PLAY) {
        g_sim.state = VXC_ST_WIN;
        g_sim.score += 2000u;
        g_sim.sfx_events |= SFX_EV_VICTORY;
        vxc_sim_toast("MISSION COMPLETE! +2000", 255u);
    }
}

void vxc_sim_step_bench(uint32_t frame_idx)
{
    uint32_t f = frame_idx % VXC_BENCH_FRAMES;
    int32_t ang = (int32_t)((f * 1024u) / VXC_BENCH_FRAMES);

    /* Deterministic sweeping flyover over Mission 0's archipelago */
    int32_t r = 118 + (vxc_sin(ang * 2) >> 10);
    g_sim.px = wrap_fp((256 << 16) + vxc_cos(ang) * r * 4);
    g_sim.py = wrap_fp((256 << 16) + vxc_sin(ang) * r * 4);

    int32_t gh = (int32_t)vxc_terrain_h_fp(g_sim.px, g_sim.py);
    int32_t wl = (int32_t)g_missions[0].water_level;
    int32_t fl = (gh > wl) ? gh : wl;
    g_sim.pz = (fl + 34 + (vxc_cos(ang * 3) >> 11)) << 8;

    /* Look inward across the central island and radar bay */
    int32_t look_yaw = (ang + 384) & 1023;
    g_sim.yaw = (look_yaw << 8) & (int32_t)YAW_MASK_FP;
    g_sim.pitch = (int16_t)(8 + (vxc_sin(ang * 2) >> 12));
    g_sim.roll = (int16_t)(vxc_sin(ang) >> 10);
    g_sim.rotor_phase = (uint16_t)((f * 37u) & 1023u);
    g_sim.sim_tick = f;
    g_sim.bench_frame = f + 1u;
    g_sim.sam_warning = (uint8_t)(((f / 20u) & 1u) ? 60u : 0u);
    g_sim.muzzle_flash = (uint8_t)((f % 8u == 0u) ? 180u : 0u);

    /* Deterministic scripted tracers and explosion bursts */
    if ((f % 8u) == 0u) {
        int32_t fx = vxc_cos(look_yaw);
        int32_t fy = vxc_sin(look_yaw);
        spawn_proj(g_sim.px + fx * 12, g_sim.py + fy * 12, g_sim.pz - (2 << 8),
                   fx * 10, fy * 10, -28, PROJ_VULCAN, 0u, -1, 24u);
    }
    if ((f % 16u) == 0u) {
        int32_t fx = vxc_cos(look_yaw);
        int32_t fy = vxc_sin(look_yaw);
        int32_t ex = wrap_fp(g_sim.px + fx * 220);
        int32_t ey = wrap_fp(g_sim.py + fy * 220);
        int32_t ez = ((int32_t)vxc_terrain_h(ex >> 16, ey >> 16) + 4) << 8;
        spawn_explosion(ex, ey, ez, 1);
    }

    update_projectiles();
    update_particles();
}

void vxc_sim_step(void)
{
    if (g_sim.state == VXC_ST_BRIEF || g_sim.paused) return;
    g_sim.sim_tick++;
    g_sim.rotor_phase = (uint16_t)((g_sim.rotor_phase + 11u) & 1023u);

    if (g_sim.toast_timer > 0u) g_sim.toast_timer--;
    if (g_sim.sam_warning > 0u) g_sim.sam_warning = (uint8_t)(g_sim.sam_warning > 2u ? g_sim.sam_warning - 2u : 0u);
    if (g_sim.damage_flash > 0u) g_sim.damage_flash = (uint8_t)(g_sim.damage_flash > 14u ? g_sim.damage_flash - 14u : 0u);
    if (g_sim.muzzle_flash > 0u) g_sim.muzzle_flash = (uint8_t)(g_sim.muzzle_flash > 48u ? g_sim.muzzle_flash - 48u : 0u);
    if (g_sim.hit_marker > 0u) g_sim.hit_marker = (uint8_t)(g_sim.hit_marker > 28u ? g_sim.hit_marker - 28u : 0u);

    if (g_sim.fire_cd > 0) g_sim.fire_cd--;
    if (g_sim.rocket_cd > 0) g_sim.rocket_cd--;
    if (g_sim.hellfire_cd > 0) g_sim.hellfire_cd--;

    if (g_sim.state == VXC_ST_TITLE) {
        int32_t ang = (int32_t)((g_sim.sim_tick >> 1) & 1023u);
        int32_t rad = 112 + (vxc_sin(ang * 2) >> 10);
        g_sim.px = wrap_fp((256 << 16) + vxc_cos(ang) * rad * 4);
        g_sim.py = wrap_fp((256 << 16) + vxc_sin(ang) * rad * 4);
        int32_t gh = (int32_t)vxc_terrain_h_fp(g_sim.px, g_sim.py);
        int32_t wl = (int32_t)g_missions[g_sim.mission_id].water_level;
        int32_t fl = (gh > wl) ? gh : wl;
        g_sim.pz = (fl + 38 + (vxc_cos(ang * 3) >> 11)) << 8;
        int32_t look = (ang + 360) & 1023;
        g_sim.yaw = (look << 8) & (int32_t)YAW_MASK_FP;
        g_sim.pitch = 6;
        g_sim.roll = (int16_t)(vxc_sin(ang) >> 10);
        update_entities();
        update_particles();
        return;
    }

    if (g_sim.state == VXC_ST_BENCH) {
        vxc_sim_step_bench(g_sim.bench_frame);
        return;
    }

    if (g_sim.state != VXC_ST_PLAY || g_sim.paused) {
        update_particles();
        return;
    }

    /* Yaw dynamics with auto-damping */
    g_sim.yaw_vel += s_in_turn * 3;
    g_sim.yaw_vel = (g_sim.yaw_vel * 3) >> 2;
    g_sim.yaw_vel = vxc_clamp32(g_sim.yaw_vel, -1800, 1800);
    g_sim.yaw = (g_sim.yaw + g_sim.yaw_vel) & (int32_t)YAW_MASK_FP;

    /* Visual pitch and bank */
    int16_t tgt_pitch = (int16_t)vxc_clamp32(s_in_pitch >> 2, -28, 28);
    int16_t tgt_roll = (int16_t)vxc_clamp32((s_in_strafe >> 2) + (s_in_turn >> 3), -30, 30);
    g_sim.pitch = (int16_t)(g_sim.pitch + ((tgt_pitch - g_sim.pitch) >> 2));
    g_sim.roll = (int16_t)(g_sim.roll + ((tgt_roll - g_sim.roll) >> 2));

    /* Horizontal cyclic + strafe thrust */
    int32_t ya = (g_sim.yaw >> 8) & 1023;
    int32_t fx = vxc_cos(ya);
    int32_t fy = vxc_sin(ya);
    int32_t rx = vxc_cos(ya + 256);
    int32_t ry = vxc_sin(ya + 256);

    int32_t ax = (fx * s_in_pitch + rx * s_in_strafe) >> 7;
    int32_t ay = (fy * s_in_pitch + ry * s_in_strafe) >> 7;
    g_sim.vx += ax;
    g_sim.vy += ay;

    /* Smooth aerodynamic drag */
    g_sim.vx -= g_sim.vx >> 3;
    g_sim.vy -= g_sim.vy >> 3;
    g_sim.vx = vxc_clamp32(g_sim.vx, -(2 << 16), (2 << 16));
    g_sim.vy = vxc_clamp32(g_sim.vy, -(2 << 16), (2 << 16));

    g_sim.px = wrap_fp(g_sim.px + g_sim.vx);
    g_sim.py = wrap_fp(g_sim.py + g_sim.vy);

    /* Collective & ground clearance */
    g_sim.collective = (int16_t)vxc_clamp32(g_sim.collective + s_in_coll_delta, 0, 100);

    int32_t gh = (int32_t)vxc_terrain_h_fp(g_sim.px, g_sim.py);
    int32_t wl = (int32_t)g_missions[g_sim.mission_id].water_level;
    int32_t floor_z = ((gh > wl) ? gh : wl) << 8;

    int32_t lift_ok = (g_sim.fuel > 0) ? 1 : 0;
    /* The spawn height clears the ridge ahead; the collective's own hover
     * height does not, and sinking to it would put the camera against the
     * rock face (SPEC.md 146.3). So the hover holds the spawn height until
     * the pilot asks for another one. Flying off lets it down slowly, over
     * the ridge. */
    if (!g_sim.hover_assist || !lift_ok || s_in_coll_delta != 0 ||
        g_sim.collective != 50) {
        g_sim.vista_z = 0;
    } else if (g_sim.vista_z > 0 && (s_in_pitch != 0 || s_in_strafe != 0)) {
        g_sim.vista_z -= VISTA_EASE;
    }
    if (g_sim.vista_z == 0 || s_in_pitch != 0 || s_in_strafe != 0 ||
        s_in_gun || s_in_rkt || s_in_hf) {
        g_sim.staging = 0u;
    }
    if (g_sim.hover_assist && lift_ok) {
        int32_t tgt_agl = 8 + ((int32_t)g_sim.collective * 64) / 100;
        int32_t tgt_z = floor_z + (tgt_agl << 8);
        if (tgt_z < g_sim.vista_z) tgt_z = g_sim.vista_z;
        int32_t dz = tgt_z - g_sim.pz;
        g_sim.vz += dz >> 5;
        g_sim.vz -= g_sim.vz >> 2;
    } else {
        int32_t thrust = lift_ok ? (((int32_t)g_sim.collective - 50) * 6) : -120;
        g_sim.vz += thrust;
        g_sim.vz -= g_sim.vz >> 3;
    }
    g_sim.vz = vxc_clamp32(g_sim.vz, -(6 << 8), (6 << 8));
    g_sim.pz += g_sim.vz;

    /* Ceiling cap */
    if (g_sim.pz > (248 << 8)) {
        g_sim.pz = 248 << 8;
        if (g_sim.vz > 0) g_sim.vz = 0;
    }

    /* Ground collision with impact damage on hard slams */
    int32_t min_z = floor_z + (6 << 8);
    if (g_sim.pz < min_z) {
        if (g_sim.vz < -(3 << 8)) {
            int16_t dmg = (int16_t)((-g_sim.vz) >> 7);
            if (dmg < 4) dmg = 4;
            g_sim.hull = (int16_t)(g_sim.hull - dmg);
            g_sim.damage_flash = 200u;
            g_sim.sfx_events |= SFX_EV_HIT;
            vxc_sim_toast("GROUND IMPACT!", 40u);
            if (g_sim.hull <= 0) {
                g_sim.hull = 0;
                g_sim.state = VXC_ST_DEAD;
                spawn_explosion(g_sim.px, g_sim.py, min_z, 1);
                g_sim.sfx_events |= SFX_EV_EXPLODE;
                vxc_sim_toast("CRASHED - ENTER RETRY", 255u);
            }
        }
        g_sim.pz = min_z;
        if (g_sim.vz < 0) g_sim.vz = 0;
    }

    /* Slow fuel consumption */
    if ((g_sim.sim_tick & 15u) == 0u && g_sim.fuel > 0) {
        g_sim.fuel--;
        if (g_sim.fuel == 150) {
            vxc_sim_toast("LOW FUEL - RTB!", 70u);
        }
    }

    update_target_lock();
    fire_player_weapons();
    update_projectiles();
    update_entities();
    update_rescue_and_base();
    update_particles();
}
