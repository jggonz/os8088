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
        vxc_render_frame(NULL, NULL);
        uint32_t nz = 0;
        for (uint32_t i = 0; i < VXC_FB_W * VXC_FB_H; i++) {
            if (g_fb[i] != 0) nz++;
        }
        check(nz > 30000u, "rendered framebuffer populated");
        for (uint32_t x = 0; x < VXC_FB_W; x++) {
            check(g_ybuf[x] <= VXC_COCKPIT_Y, "ybuf bounded by viewport");
        }
    }

    /* Bench determinism */
    vxc_sim_start_bench();
    for (uint32_t f = 0; f < VXC_BENCH_FRAMES; f++) {
        vxc_sim_step_bench(f);
    }
    check(g_sim.state == VXC_ST_PLAY, "bench restores previous state");
}

int main(void)
{
    test_math();
    test_worlds();
    test_joystick();
    test_sim_and_render();
    if (g_fails) {
        fprintf(stderr, "t_voxelcop_host: %d failure(s)\n", g_fails);
        return 1;
    }
    printf("t_voxelcop_host: PASS\n");
    return 0;
}
