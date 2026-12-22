/*
 * Host unit tests for VoxelCopter core math, procedural worlds, simulation,
 * joystick mapping, and C reference voxel/sky renderer.
 */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include "vxc_host.h"
#include "vxc_libc.h"
#include "vxc_world.h"
#include "vxc_sim.h"
#include "vxc_render.h"

static uint32_t g_stub_calls = 0;
uint32_t os88_hostcall(uint32_t fn, uint32_t a1, uint32_t a2, uint32_t a3)
{
    (void)fn; (void)a1; (void)a2; (void)a3;
    g_stub_calls++;
    return 0;
}

static int g_fails = 0;
static void check(int cond, const char *msg)
{
    if (!cond) {
        fprintf(stderr, "FAIL: %s\n", msg);
        g_fails++;
    }
}

/* The opening view (SPEC.md 146.3): with no input the camera must stay at
 * the spawn height, above the ridge ahead, and nobody may shoot it there.
 * Before, the hover sank it against mission 1's rock face in one second. */
static void test_opening_view(void)
{
    vc_input_t in;
    for (int m = 0; m < VXC_NUM_MISSIONS; m++) {
        vxc_sim_init(m, VXC_ST_PLAY);
        memset(&in, 0, sizeof(in));
        in.flags = VC_IN_FOCUSED;
        int32_t z = g_sim.pz;
        for (int t = 0; t < 1800; t++) {        /* a minute */
            vxc_sim_handle_input(&in, 1);
            vxc_sim_step();
        }
        check(g_sim.pz == z, "an idle pilot keeps the opening view");
        check(g_sim.hull == 100 && g_sim.state == VXC_ST_PLAY,
              "an idle pilot is not shot at the opening view");
        in.keymap[2] = 1u << 2;     /* E */
        for (int t = 0; t < 120; t++) {
            vxc_sim_handle_input(&in, 1);
            vxc_sim_step();
        }
        check(!g_sim.staging && g_sim.pz < ((int32_t)g_missions[m].base_h + 12) << 8,
              "lowering the collective lands on the pad");
    }
}

static void test_math(void)
{
    check(vxc_isqrt32(0) == 0, "isqrt(0)");
    check(vxc_isqrt32(1) == 1, "isqrt(1)");
    check(vxc_isqrt32(65536u) == 256u, "isqrt(65536)");
    check(vxc_isqrt32(1000000u) == 1000u, "isqrt(1000000)");
    check(vxc_sin(0) == 0, "sin(0)");
    check(vxc_cos(0) == VXC_TRIG_ONE, "cos(0)");
    check(vxc_sin(256) == VXC_TRIG_ONE, "sin(90deg)");
    check(vxc_cos(512) == -VXC_TRIG_ONE, "cos(180deg)");
    int32_t a0 = vxc_atan2_1024(0, 100);
    int32_t a1 = vxc_atan2_1024(100, 0);
    check(a0 == 0, "atan2(0, +)");
    check(a1 >= 254 && a1 <= 258, "atan2(+, 0) ~ 256");
    char buf[32];
    vxc_snprintf(buf, sizeof(buf), "T %d %03u %s", -7, 42u, "OK");
    check(vxc_strcmp(buf, "T -7 042 OK") == 0, "snprintf formatting");
}

static void test_worlds(void)
{
    uint32_t checksums[4] = {0, 0, 0, 0};
    for (int m = 0; m < VXC_NUM_MISSIONS; m++) {
        vxc_world_generate(m);
        const vxc_mission_desc_t *md = &g_missions[m];
        uint32_t min_h = 999, max_h = 0, sum = 0;
        for (uint32_t i = 0; i < VXC_MAP_SIZE * VXC_MAP_SIZE; i++) {
            uint32_t h = g_terrain[i] & 0xFFu;
            if (h < min_h) min_h = h;
            if (h > max_h) max_h = h;
            sum = sum * 31u + g_terrain[i];
        }
        checksums[m] = sum;
        check(min_h >= 1u && max_h <= 250u, "terrain heights in 1..250");
        check(max_h > min_h + 60u, "terrain has relief");
        /* Helipad flattened to base_h */
        check(vxc_terrain_h(md->base_x, md->base_y) == md->base_h, "base helipad height");
        /* Mipmap has valid non-zero entries */
        uint32_t mip_nz = 0;
        for (uint32_t i = 0; i < VXC_MIP_SIZE * VXC_MIP_SIZE; i++) {
            if ((g_mipmap[i] & 0xFFu) > 0u) mip_nz++;
        }
        check(mip_nz == VXC_MIP_SIZE * VXC_MIP_SIZE, "mipmap fully populated");
        /* Sky populated */
        uint32_t sky_min = 255, sky_max = 0;
        for (uint32_t i = 0; i < VXC_SKY_W * VXC_SKY_H; i++) {
            if (g_sky[i] < sky_min) sky_min = g_sky[i];
            if (g_sky[i] > sky_max) sky_max = g_sky[i];
        }
        check(sky_max > sky_min, "sky has gradient/clouds");

        /* With an open horizon the same yaw must show the same panorama
         * across detail levels, even when the source wraps through zero. */
        uint8_t open[VXC_FB_W];
        memset(open, VXC_SKY_H, sizeof(open));
        vxc_sky_fill_160_c(g_fb, open, g_sky, 250);
        vxc_sky_fill_320_c(g_stage_win, open, g_sky, 250);
        check(!memcmp(g_fb, g_stage_win, VXC_FB_W * VXC_SKY_H), "sky matches across tiers");
    }
    /* All 4 missions must be distinct */
    for (int a = 0; a < 4; a++) {
        for (int b = a + 1; b < 4; b++) {
            check(checksums[a] != checksums[b], "missions are distinct");
        }
    }
    /* Determinism check */
    vxc_world_generate(0);
    uint32_t sum0 = 0;
    for (uint32_t i = 0; i < VXC_MAP_SIZE * VXC_MAP_SIZE; i++) {
        sum0 = sum0 * 31u + g_terrain[i];
    }
    check(sum0 == checksums[0], "world generation deterministic");
}

static void test_joystick(void)
{
    vc_input_t in;
    vxc_memset(&in, 0, sizeof(in));
    int32_t turn = 0, pitch = 0, coll = 0, strafe = 0;
    uint8_t gun = 0, rkt = 0, hf = 0, hov = 0;

    /* Deadzone suppresses small jitter */
    in.joy_type = VC_JOYT_2B;
    in.joy_x1 = 4;
    in.joy_y1 = -5;
    vxc_sim_apply_joystick(&in, &turn, &pitch, &coll, &strafe, &gun, &rkt, &hf, &hov);
    check(turn == 0 && pitch == 0, "joystick deadzone");

    /* 2B active axes + buttons */
    in.joy_x1 = 80;
    in.joy_y1 = -60;
    in.joy_btn = 0x05;
    in.joy_press = 0x08;
    vxc_sim_apply_joystick(&in, &turn, &pitch, &coll, &strafe, &gun, &rkt, &hf, &hov);
    check(turn == 80 && pitch == 60 && gun == 1 && rkt == 0 && hf == 1 && hov == 1,
          "joystick 2B axes and buttons");

    /* Flight stick throttle + rudder + hat */
    vxc_memset(&in, 0, sizeof(in));
    in.joy_type = VC_JOYT_FLIGHT;
    in.joy_thr = 255;
    in.joy_rud = 200;
    in.joy_hat = VC_JOYD_LEFT;
    vxc_sim_apply_joystick(&in, &turn, &pitch, &coll, &strafe, &gun, &rkt, &hf, &hov);
    check(coll == 100 && strafe < 0, "joystick flight throttle/rudder/hat");
}

static void test_sim_and_render(void)
{
    vxc_render_init();
    vxc_sim_init(0, VXC_ST_PLAY);
    check(g_sim.radars_left == 3u, "mission 0 spawns 3 radars");
    check(g_sim.surv_total == 3u, "mission 0 spawns 3 survivors");

    /* Climb with collective (manual thrust) */
    int32_t pz0 = g_sim.pz;
    g_sim.hover_assist = 0u;
    g_sim.collective = 90;
    for (int i = 0; i < 20; i++) vxc_sim_step();
    check(g_sim.pz > pz0, "helicopter climbs with high collective");

    /* Render one frame in each detail tier */
    for (uint8_t det = 0; det < 3u; det++) {
        g_sim.detail = det;
        g_sim.use_asm = 0;
        g_sim.cockpit_on = 1;
        g_sim.show_perf = 1;
        vxc_render_frame(NULL, NULL, VXC_FB_H);
        uint32_t nz = 0;
        for (uint32_t i = 0; i < VXC_FB_W * VXC_FB_H; i++) {
            if (g_fb[i] != 0) nz++;
        }
        check(nz > 30000u, "rendered framebuffer populated");
        for (uint32_t x = 0; x < VXC_FB_W; x++) {
            check(g_ybuf[x] <= VXC_COCKPIT_Y, "ybuf bounded by viewport");
        }
    }

    /* A long briefing must not move the helicopter or advance enemies. */
    vc_input_t in = {0};
    in.keymap[0] = 2;             /* Esc leaves the previous flight */
    vxc_sim_handle_input(&in, 1);
    check(g_sim.state == VXC_ST_TITLE, "Escape returns to mission selection");
    in.keymap[0] = 1u << 3;   /* 2 */
    vxc_sim_handle_input(&in, 1);
    check(g_sim.state == VXC_ST_BRIEF && g_sim.mission_id == 1, "Red Canyon briefing");
    for (int i = 0; i < 180; i++) vxc_sim_step();
    check(g_sim.sim_tick == 0 && (g_sim.py >> 16) == g_missions[1].base_y,
          "briefing holds helipad position");
    in.keymap[0] = 0;
    in.keymap[3] = 1u << 4;   /* Enter */
    for (int i = 0; i < 5; ++i) {
        vxc_sim_handle_input(&in, 1);
        vxc_sim_step();
    }
    check(g_sim.state == VXC_ST_PLAY && g_sim.ammo_rockets == 24,
          "holding Enter to launch does not fire rockets");
    in.keymap[3] = 0;
    in.flags = VC_IN_FSX;
    in.mouse_dx = 8;
    in.mouse_dy = -5;
    int32_t yaw = g_sim.yaw;
    vxc_sim_handle_input(&in, 1);
    check(g_sim.yaw != yaw && g_sim.collective == 55, "mouse yaw and collective");
    in.flags = VC_IN_PAUSE_TOG;
    vxc_sim_handle_input(&in, 1);
    check(g_sim.paused, "menu pauses flight");
    g_sim.ammo_gun = 125;
    g_sim.cockpit_on = 0;
    static uint16_t original_terrain[VXC_MAP_SIZE * VXC_MAP_SIZE];
    memcpy(original_terrain, g_terrain, sizeof(g_terrain));
    static vxc_sim_t before;
    memcpy(&before, &g_sim, sizeof(before));
    vxc_sim_start_bench();
    for (uint32_t f = 0; f < VXC_BENCH_FRAMES; f++) vxc_sim_step_bench(f);
    check(g_sim.bench_frame == VXC_BENCH_FRAMES, "benchmark reached last frame");
    vxc_sim_finish_bench();
    check(!memcmp(&before, &g_sim, sizeof(before)), "benchmark restores entire flight");
    check(!memcmp(original_terrain, g_terrain, sizeof(g_terrain)),
          "benchmark restores the whole terrain including survivor sites");
    vxc_sim_start_bench();
    vxc_sim_step_bench(0);
    in.flags = 0;
    in.keymap[0] = 2;  /* Esc */
    vxc_sim_handle_input(&in, 1);
    check(g_sim.paused && g_sim.ammo_gun == 125 && g_sim.mission_id == 1,
          "Escape cancels flyover and resumes suspended mission");
    in.keymap[0] = 0;
    in.flags = VC_IN_PAUSE_TOG;
    vxc_sim_handle_input(&in, 1);
    check(!g_sim.paused, "menu resumes flight");

    /* Hiding the panel overwrites the lower 52 rows. Check the bezel
     * comes back even when no instrument reading has changed. */
    g_sim.cockpit_on = 1;
    vxc_render_frame(NULL, NULL, VXC_FB_H);
    uint8_t bezel[320];
    memcpy(bezel, g_fb + 320 * VXC_COCKPIT_Y, sizeof(bezel));
    g_sim.cockpit_on = 0;
    vxc_render_frame(NULL, NULL, VXC_FB_H);
    g_sim.cockpit_on = 1;
    vxc_render_frame(NULL, NULL, VXC_FB_H);
    check(!memcmp(bezel, g_fb + 320 * VXC_COCKPIT_Y, sizeof(bezel)), "cockpit restored");
    vxc_render_frame(NULL, NULL, 136);
    check(!memcmp(g_fb + 320 * (136 - VXC_COCKPIT_H), g_fb + 320 * VXC_COCKPIT_Y,
                  320 * VXC_COCKPIT_H), "compact window includes the whole cockpit");

    vxc_sim_start_mission(1);
    memcpy(&before, &g_sim, sizeof(before));
    g_sim.ents[1].flags = 0;
    g_sim.surv_saved = 2;
    g_sim.ammo_gun = 0;
    g_sim.projs[1].type = PROJ_ROCKET;
    g_sim.parts[1].type = PART_FLARE;
    vxc_sim_start_mission(1);
    check(!memcmp(&before, &g_sim, sizeof(g_sim)), "retry resets objectives and weapons");
    check(!memcmp(original_terrain, g_terrain, sizeof(g_terrain)), "retry preserves terrain");
}

/* Exercise the real hit, winch, delivery and victory rules while removing
 * navigation and incoming fire from the fixture. */
static void test_objectives(void)
{
    vc_input_t in = {0};
    vxc_sim_init(0, VXC_ST_PLAY);
    for (int m = 0; m < VXC_NUM_MISSIONS; ++m) {
        check(g_sim.mission_id == m && g_sim.state == VXC_ST_PLAY, "mission advanced");
        check(g_sim.radars_left == g_missions[m].target_radars &&
              g_sim.surv_total == g_missions[m].survivors, "all objectives placed");
        int shots = 0;
        for (int i = 0; i < VXC_MAX_ENTS; ++i) {
            vxc_ent_t *e = &g_sim.ents[i];
            if (e->type != ENT_RADAR) {
                if (e->flags & ENTF_HOSTILE) e->flags = 0;
                continue;
            }
            vxc_proj_t *p = &g_sim.projs[shots++];
            p->type = PROJ_HELLFIRE;
            p->life = 2;
            p->target_idx = -1;
            p->x = e->x;
            p->y = e->y;
            p->z = e->z + (3 << 8);
        }
        vxc_sim_step();
        check(!g_sim.radars_left && g_sim.state == VXC_ST_PLAY, "rescue still required");
        g_sim.collective = 10;
        for (int i = 0; i < VXC_MAX_ENTS; ++i) {
            vxc_ent_t *e = &g_sim.ents[i];
            if (e->type != ENT_SURVIVOR) continue;
            g_sim.px = e->x;
            g_sim.py = e->y;
            g_sim.pz = e->z + (16 << 8);
            g_sim.vz = 0;
            for (int t = 0; t < 50; ++t) vxc_sim_step();
            check(e->flags & ENTF_RESCUED, "winched survivor");
        }
        check(g_sim.surv_aboard == g_sim.surv_total && g_sim.state == VXC_ST_PLAY,
              "winching alone does not finish the mission");
        g_sim.px = g_sim.ents[0].x;
        g_sim.py = g_sim.ents[0].y;
        g_sim.pz = g_sim.ents[0].z + (16 << 8);
        vxc_sim_step();
        check(g_sim.surv_saved == g_sim.surv_total && !g_sim.surv_aboard &&
              g_sim.state == VXC_ST_WIN, "delivering the survivors completes the mission");
        in.keymap[3] = 1u << 4;  /* Enter */
        vxc_sim_handle_input(&in, 1);
        in.keymap[3] = 0;
        vxc_sim_handle_input(&in, 1);
    }
    check(g_sim.mission_id == 0, "final mission wraps to Emerald Shield");
}

int main(void)
{
    test_math();
    test_opening_view();
    test_worlds();
    test_joystick();
    test_sim_and_render();
    test_objectives();
    if (g_fails) {
        fprintf(stderr, "t_voxelcop_host: %d failure(s)\n", g_fails);
        return 1;
    }
    printf("t_voxelcop_host: PASS\n");
    return 0;
}
