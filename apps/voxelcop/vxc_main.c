/*
 * vxc_main.c - VoxelCopter entry point, fixed-step loop, profiler, and
 *              deterministic 120-frame benchmark logger.
 *
 * Pure 32-bit integer math, zero floating point, zero libc includes.
 */
#include "vxc_host.h"
#include "vxc_libc.h"
#include "vxc_world.h"
#include "vxc_sim.h"
#include "vxc_render.h"
#include "vxc_audio.h"

#define VXC_SIM_HZ        30u
#define VXC_TICK_COUNTS   (VC_PIT_HZ / VXC_SIM_HZ)   /* ~39,772 PIT counts */
#define VXC_MAX_CATCHUP   4u

static vc_sysinfo_t g_info;
static vc_input_t   g_in;

static uint8_t  g_in_fsx;
static uint8_t  g_want_quit;
static uint8_t  g_force_win_pal;
static uint8_t  g_last_mission_id = 0xFFu;
static uint8_t  g_last_state = 0xFFu;

static uint32_t g_last_pit;
static uint32_t g_pit_accum;

/* Benchmark accumulators */
static uint32_t g_bench_count;
static uint32_t g_bench_start_pit;
static uint32_t g_bench_terrain_us;
static uint32_t g_bench_sky_us;
static uint32_t g_bench_sprites_us;
static uint32_t g_bench_hud_us;
static uint32_t g_bench_blit_us;
static uint32_t g_bench_in_us;
static uint32_t g_bench_sim_us;
static uint32_t g_bench_aud_us;
static uint8_t  g_bench_active;
static uint8_t  g_bench_logged;

static uint32_t pit_now_fn(void)
{
    /* a1 = 1 requests fast pure clock read without OSAPI_KEY_MAP / vc_mpump */
    return os88_hostcall(HC_AUDIO_POLL, 1, 0, 0);
}

static uint32_t pit_dt_to_us(uint32_t dt)
{
    /* 1,000,000 / 1,193,182 = 0.838095; 858 / 1024 = 0.83789 */
    if (dt > 2000000u) dt = 2000000u;
    return (dt * 858u) >> 10;
}

static void bench_reset(uint32_t now_pit)
{
    g_bench_count = 0;
    g_bench_start_pit = now_pit;
    g_bench_terrain_us = 0;
    g_bench_sky_us = 0;
    g_bench_sprites_us = 0;
    g_bench_hud_us = 0;
    g_bench_blit_us = 0;
    g_bench_in_us = 0;
    g_bench_sim_us = 0;
    g_bench_aud_us = 0;
    g_bench_active = 1u;
    g_bench_logged = 0;
}

static void bench_record_frame(uint32_t now_pit, int is_fsx)
{
    g_bench_terrain_us += g_perf.terrain_us;
    g_bench_sky_us     += g_perf.sky_us;
    g_bench_sprites_us += g_perf.sprites_us;
    g_bench_hud_us     += g_perf.hud_us;
    g_bench_blit_us    += g_perf.blit_us;

    if (g_bench_count >= VXC_BENCH_FRAMES && !g_bench_logged) {
        g_bench_logged = 1u;
        g_bench_active = 0;

        uint32_t dt_pit = now_pit - g_bench_start_pit;
        /* Avoid 64-bit div: split seconds and remainder, then combine to ms */
        uint32_t secs = dt_pit / VC_PIT_HZ;
        uint32_t rem  = dt_pit - secs * VC_PIT_HZ;
        uint32_t total_ms = secs * 1000u + (rem * 858u >> 10) / 1000u;
        if (total_ms == 0) total_ms = 1u;

        /* fps_x10 = (120 * 10000) / total_ms */
        uint32_t fps_x10 = (VXC_BENCH_FRAMES * 10000u) / total_ms;
        uint32_t avg_t = g_bench_terrain_us / VXC_BENCH_FRAMES;
        uint32_t avg_s = g_bench_sky_us     / VXC_BENCH_FRAMES;
        uint32_t avg_o = g_bench_sprites_us / VXC_BENCH_FRAMES;
        uint32_t avg_h = g_bench_hud_us     / VXC_BENCH_FRAMES;
        uint32_t avg_b = g_bench_blit_us    / VXC_BENCH_FRAMES;
        uint32_t avg_in  = g_bench_in_us    / VXC_BENCH_FRAMES;
        uint32_t avg_sim = g_bench_sim_us   / VXC_BENCH_FRAMES;
        uint32_t avg_aud = g_bench_aud_us   / VXC_BENCH_FRAMES;

        const char *det = (g_sim.detail == VXC_DET_HIGH) ? "HI" :
                          (g_sim.detail == VXC_DET_MED)  ? "MD" : "LO";
        const char *mode = g_sim.use_asm ? "ASM" : "C";

        char line[192];
        vxc_snprintf(line, sizeof(line),
                     "vxc: bench %s %s %s ms=%u fps=%u.%u "
                     "t=%u s=%u o=%u h=%u b=%u in=%u sim=%u aud=%u\n",
                     is_fsx ? "fsx" : "win",
                     det, mode,
                     (unsigned)total_ms,
                     (unsigned)(fps_x10 / 10u),
                     (unsigned)(fps_x10 % 10u),
                     (unsigned)avg_t,
                     (unsigned)avg_s,
                     (unsigned)avg_o,
                     (unsigned)avg_h,
                     (unsigned)avg_b,
                     (unsigned)avg_in,
                     (unsigned)avg_sim,
                     (unsigned)avg_aud);
        vxc_log(line);

        char toast[40];
        vxc_snprintf(toast, sizeof(toast), "B %u.%u %s/%s T%u S%u O%u H%u B%u",
                     (unsigned)(fps_x10 / 10u),
                     (unsigned)(fps_x10 % 10u),
                     det, mode,
                     (unsigned)(avg_t / 1000u),
                     (unsigned)(avg_s / 1000u),
                     (unsigned)(avg_o / 1000u),
                     (unsigned)(avg_h / 1000u),
                     (unsigned)(avg_b / 1000u));
        vxc_sim_toast(toast, 300u);
    }
}

static uint32_t compute_sim_ticks(uint32_t now_pit)
{
    uint32_t dt = now_pit - g_last_pit;
    g_last_pit = now_pit;
    if (dt > VC_PIT_HZ / 2u) dt = VC_PIT_HZ / 2u;
    g_pit_accum += dt;
    uint32_t ticks = 0;
    while (g_pit_accum >= VXC_TICK_COUNTS && ticks < VXC_MAX_CATCHUP) {
        g_pit_accum -= VXC_TICK_COUNTS;
        ticks++;
    }
    if (g_pit_accum >= VXC_TICK_COUNTS * 2u) {
        g_pit_accum = 0;
    }
    return ticks;
}

static void handle_common_input(uint32_t now_pit, uint8_t *force_pal_out,
                                uint8_t *bench_started_out)
{
    (void)now_pit;
    os88_hostcall(HC_POLL_INPUT, (uint32_t)(uintptr_t)&g_in, 0, 0);

    if (g_in.flags & VC_IN_QUIT) {
        g_want_quit = 1u;
        return;
    }

    uint8_t now_fsx = (g_in.flags & VC_IN_FSX) ? 1u : 0u;
    if (now_fsx != g_in_fsx || (g_in.flags & VC_IN_MODECHG)) {
        g_in_fsx = now_fsx;
        vxc_render_palette_changed();
        vxc_render_invalidate_cockpit();
        *force_pal_out = 1u;
    }

    if (g_in.flags & VC_IN_MISSION_REQ) {
        vxc_sim_start_mission((int)(g_in.mission_req & 3u));
        vxc_render_palette_changed();
        vxc_render_invalidate_cockpit();
        g_last_mission_id = g_sim.mission_id;
        *force_pal_out = 1u;
    }

    if (g_in.flags & VC_IN_BENCH_REQ) {
        vxc_sim_start_bench();
        vxc_render_palette_changed();
        vxc_render_invalidate_cockpit();
        g_last_mission_id = g_sim.mission_id;
        *force_pal_out = 1u;
        *bench_started_out = 1u;
    }

    if (g_in.flags & VC_IN_PAUSE_TOG) {
        g_sim.paused ^= 1u;
    }
}

static void sync_mission_palette(uint8_t *force_pal_out)
{
    if (g_sim.mission_id != g_last_mission_id) {
        g_last_mission_id = g_sim.mission_id;
        vxc_render_palette_changed();
        vxc_render_invalidate_cockpit();
        *force_pal_out = 1u;
    }
}

static void run_one_frame_sim(uint32_t now_pit, uint8_t *force_pal_out,
                              uint8_t *bench_started_out)
{
    uint32_t ticks = compute_sim_ticks(now_pit);
    vxc_sim_handle_input(&g_in, ticks ? ticks : 1u);
    sync_mission_palette(force_pal_out);

    /* Detect benchmark start triggered from keyboard inside vxc_sim_handle_input */
    if (g_sim.state == VXC_ST_BENCH && g_last_state != VXC_ST_BENCH) {
        *bench_started_out = 1u;
    }
    g_last_state = g_sim.state;

    if (g_sim.state == VXC_ST_BENCH) {
        /* Actual bench step runs after bench_reset() timestamp is anchored */
        return;
    } else if (!g_sim.paused) {
        for (uint32_t i = 0; i < ticks; i++) {
            vxc_sim_step();
        }
    }

    sync_mission_palette(force_pal_out);
}

static void update_total_perf(uint32_t t_frame_start, uint32_t t_blit_start,
                              uint32_t t_blit_end)
{
    g_perf.blit_us = pit_dt_to_us(t_blit_end - t_blit_start);
    g_perf.total_us = pit_dt_to_us(t_blit_end - t_frame_start);
    if (g_perf.total_us < 100u) g_perf.total_us = 100u;
    g_perf.fps_x10 = 10000000u / g_perf.total_us;
}

uint32_t vxc_main(uint32_t cmd)
{
    if (cmd == VXC_CMD_INIT) {
        vxc_memset(&g_info, 0, sizeof(g_info));
        vxc_memset(&g_in, 0, sizeof(g_in));
        os88_hostcall(HC_GET_INFO, (uint32_t)(uintptr_t)&g_info, 0, 0);
        os88_hostcall(HC_SET_TITLE, (uint32_t)(uintptr_t)"VoxelCopter", 0, 0);

        g_in_fsx = g_info.in_fsx;
        g_want_quit = 0;
        g_force_win_pal = 0;
        g_bench_active = 0;
        g_bench_logged = 0;

        vxc_audio_open();
        vxc_render_init();
        vxc_sim_init(0, VXC_ST_TITLE);

#ifdef VXC_HAVE_ASM
        g_sim.use_asm = 1u;
#else
        g_sim.use_asm = 0u;
#endif
        g_last_mission_id = g_sim.mission_id;
        g_last_state = g_sim.state;
        g_last_pit = pit_now_fn();
        g_pit_accum = 0;

        vxc_render_palette_changed();
        uint32_t t0 = pit_now_fn();
        vxc_render_frame(pit_now_fn, vxc_audio_poll);
        uint32_t t1 = pit_now_fn();
        vxc_render_present_windowed(g_info.vid_kind, g_info.vid_bpp, 1u);
        uint32_t t2 = pit_now_fn();
        update_total_perf(t0, t1, t2);

        vxc_log("vxc: first frame\n");
        return 0u;
    }

    if (cmd == VXC_CMD_STEP) {
        uint8_t force_pal = g_force_win_pal;
        uint8_t bench_started = 0;
        g_force_win_pal = 0;
        uint32_t now_pit = pit_now_fn();

        handle_common_input(now_pit, &force_pal, &bench_started);
        if (g_want_quit) {
            vxc_audio_close();
            return 2u;
        }

        run_one_frame_sim(now_pit, &force_pal, &bench_started);
        if (bench_started) {
            bench_reset(pit_now_fn());
        }
        if (g_sim.state == VXC_ST_BENCH) {
            uint32_t bf_before = g_sim.bench_frame;
            vxc_sim_step_bench(g_bench_count);
            if (g_sim.bench_frame == bf_before) {
                g_sim.bench_frame = g_bench_count + 1u;
            }
            g_bench_count++;
        }

        uint32_t (*clk_fn)(void) = (g_bench_active || g_sim.show_perf) ? pit_now_fn : NULL;
        uint32_t t0 = clk_fn ? clk_fn() : 0u;
        vxc_render_frame(clk_fn, vxc_audio_poll);
        uint32_t t1 = clk_fn ? clk_fn() : 0u;
        vxc_render_present_windowed(g_in.vid_kind, g_in.vid_bpp, force_pal);
        uint32_t t2 = clk_fn ? clk_fn() : 0u;
        if (clk_fn) {
            update_total_perf(t0, t1, t2);
        }

        if (g_bench_active) {
            bench_record_frame(t2, 0);
        }

        vxc_audio_trigger_events(g_sim.sfx_events, (uint8_t)g_sim.collective,
                                 g_sim.music_on);
        g_sim.sfx_events = 0;
        vxc_audio_poll();
        os88_hostcall(HC_YIELD, 0, 0, 0);
        return g_want_quit ? 2u : 0u;
    }

    if (cmd == VXC_CMD_FSX_LOOP) {
        uint8_t force_pal = 1u;
        g_in_fsx = 1u;
        vxc_render_palette_changed();
        vxc_render_invalidate_cockpit();
        g_last_pit = pit_now_fn();
        g_pit_accum = 0;

        while (g_in_fsx && !g_want_quit) {
            uint8_t bench_started = 0;
            uint32_t now_pit = pit_now_fn();
            handle_common_input(now_pit, &force_pal, &bench_started);
            if (!g_in_fsx || g_want_quit) break;
            uint32_t t_in_end = pit_now_fn();

            run_one_frame_sim(now_pit, &force_pal, &bench_started);

            if (bench_started) {
                /* Push any pending palette change (and vsync) BEFORE timing frame 0 */
                if (force_pal) {
                    os88_hostcall(HC_SET_PAL, (uint32_t)(uintptr_t)&g_pal6[0][0], 0, 0);
                    force_pal = 0;
                }
                uint32_t t_start = pit_now_fn();
                bench_reset(t_start);
                now_pit = t_start;
                t_in_end = t_start;
            }

            if (g_sim.state == VXC_ST_BENCH) {
                uint32_t bf_before = g_sim.bench_frame;
                vxc_sim_step_bench(g_bench_count);
                if (g_sim.bench_frame == bf_before) {
                    g_sim.bench_frame = g_bench_count + 1u;
                }
                g_bench_count++;
            }

            uint32_t (*clk_fn)(void) = (g_bench_active || g_sim.show_perf) ? pit_now_fn : NULL;
            uint32_t t0 = clk_fn ? clk_fn() : t_in_end;
            vxc_render_frame(clk_fn, vxc_audio_poll);
            uint32_t t1 = clk_fn ? clk_fn() : 0u;
            vxc_render_present_fsx(g_in.fsi_seg, force_pal, 1);
            uint32_t t2 = clk_fn ? clk_fn() : 0u;
            force_pal = 0;
            if (clk_fn) {
                update_total_perf(t0, t1, t2);
            }

            vxc_audio_trigger_events(g_sim.sfx_events, (uint8_t)g_sim.collective,
                                     g_sim.music_on);
            g_sim.sfx_events = 0;
            vxc_audio_poll();
            uint32_t t3 = clk_fn ? clk_fn() : 0u;

            if (g_bench_active) {
                g_bench_in_us  += pit_dt_to_us(t_in_end - now_pit);
                g_bench_sim_us += pit_dt_to_us(t0 - t_in_end);
                g_bench_aud_us += pit_dt_to_us(t3 - t2);
                bench_record_frame(t3, 1);
            }
        }

        if (g_want_quit) {
            vxc_audio_close();
            return 2u;
        }
        g_force_win_pal = 1u;
        return 0u;
    }

    return 0u;
}
