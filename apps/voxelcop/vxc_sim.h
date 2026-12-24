#ifndef VXC_SIM_H
#define VXC_SIM_H

#include <stdint.h>
#include "vxc_host.h"

#define VXC_MAX_ENTS     64
#define VXC_MAX_PROJS    64
#define VXC_MAX_PARTS    96

#define VXC_BENCH_FRAMES 120u

/* Mission / game state */
#define VXC_ST_TITLE     0u
#define VXC_ST_BRIEF     1u
#define VXC_ST_PLAY      2u
#define VXC_ST_WIN       3u
#define VXC_ST_DEAD      4u
#define VXC_ST_BENCH     5u

/* Detail tiers */
#define VXC_DET_LOW      0u  /* 160w, 56 slices, z<=320 */
#define VXC_DET_MED      1u  /* 160w, 76 slices, z<=400 */
#define VXC_DET_HIGH     2u  /* 320w, 88 slices, z<=440 */

/* Entity types */
#define ENT_NONE         0u
#define ENT_BASE_LZ      1u
#define ENT_SURVIVOR     2u
#define ENT_SAM          3u
#define ENT_RADAR        4u
#define ENT_BOAT         5u
#define ENT_CHOPPER      6u
#define ENT_TREE         7u
#define ENT_PALM         8u
#define ENT_ROCK         9u

/* Entity flags */
#define ENTF_ALIVE       0x01u
#define ENTF_HOSTILE     0x02u
#define ENTF_RESCUED     0x04u
#define ENTF_OBJECTIVE   0x08u

/* Projectile types */
#define PROJ_NONE        0u
#define PROJ_VULCAN      1u
#define PROJ_ROCKET      2u
#define PROJ_HELLFIRE    3u
#define PROJ_SAM         4u
#define PROJ_ENEMY_AA    5u

/* Particle types */
#define PART_NONE        0u
#define PART_SMOKE       1u
#define PART_FIRE        2u
#define PART_SPARK       3u
#define PART_FLARE       4u

typedef struct {
    int32_t  x, y;          /* 16.16 wrapped world pos (0..511.999) */
    int32_t  z;             /* 8.8 altitude above sea level */
    int32_t  vx, vy, vz;    /* velocity */
    int16_t  hp, max_hp;
    int16_t  yaw;           /* 0..1023 */
    uint16_t timer;
    uint16_t radius;        /* collision/hit radius in 8.8 map units */
    uint8_t  type;
    uint8_t  flags;
    uint8_t  state;
    uint8_t  pad;
} vxc_ent_t;

typedef struct {
    int32_t  x, y;          /* 16.16 */
    int32_t  z;             /* 8.8 */
    int32_t  vx, vy, vz;
    int16_t  target_idx;    /* -1 if unguided */
    uint16_t life;
    uint8_t  type;
    uint8_t  from_enemy;
    uint8_t  pad[2];
} vxc_proj_t;

typedef struct {
    int32_t  x, y;          /* 16.16 */
    int32_t  z;             /* 8.8 */
    int32_t  vx, vy, vz;
    uint16_t life;
    uint16_t max_life;
    uint8_t  type;
    uint8_t  color;
    uint8_t  size;
    uint8_t  pad;
} vxc_part_t;

typedef struct {
    /* Player helicopter state */
    int32_t  px, py;        /* 16.16 wrapped world position */
    int32_t  pz;            /* 8.8 altitude above sea level */
    int32_t  vx, vy, vz;    /* 16.16 horizontal vel, 8.8 vertical vel */
    int32_t  yaw;           /* 0..1023 << 8 (sub-angle fixed point) */
    int32_t  yaw_vel;
    int16_t  pitch;         /* -32..+32 visual pitch */
    int16_t  roll;          /* -32..+32 visual bank */
    int16_t  collective;    /* 0..100 */
    uint8_t  hover_assist;
    uint8_t  radar_zoom;    /* 0 = wide, 1 = close */
    int32_t  vista_z;       /* 8.8 floor under the hover's target, 0 = none:
                             * the spawn height, kept until the pilot flies */
    uint8_t  staging;       /* 1 = the pilot has not flown or fired yet: the
                             * vista stands above cover, so nobody shoots */
    uint8_t  staging_pad[3];

    int16_t  hull;          /* 0..100 */
    int16_t  fuel;          /* 0..100 (scaled in tenths: 0..1000) */
    int16_t  ammo_gun;
    int16_t  ammo_rockets;
    int16_t  ammo_hellfire;
    int16_t  fire_cd;
    int16_t  rocket_cd;
    int16_t  hellfire_cd;
    int16_t  locked_ent;    /* -1 or entity index */
    uint8_t  sam_warning;   /* 0..255 flash timer when enemy SAM locked/in flight */
    uint8_t  damage_flash;  /* 0..255 screen flash timer */
    uint8_t  muzzle_flash;  /* 0..255 */
    uint8_t  hit_marker;    /* 0..255 */

    /* Mission progress */
    uint8_t  mission_id;    /* 0..3 */
    uint8_t  state;         /* VXC_ST_* */
    uint8_t  paused;
    uint8_t  detail;        /* VXC_DET_* */
    uint8_t  cockpit_on;    /* 1 = cockpit visible (view_h=148), 0 = full (200) */
    uint8_t  show_perf;     /* 1 = FPS/ms telemetry visible */
    uint8_t  use_asm;       /* 1 = i386 ASM renderer, 0 = C reference */
    uint8_t  music_on;      /* 1 = FM music enabled */

    uint8_t  radars_left;
    uint8_t  hostiles_left;
    uint8_t  surv_total;
    uint8_t  surv_aboard;
    uint8_t  surv_saved;
    uint8_t  winch_pct;     /* 0..100 while hovering over survivor */
    uint8_t  at_base;       /* 1 when hovering low over friendly helipad */
    uint8_t  winch_pad;

    uint32_t score;
    uint32_t sim_tick;
    uint32_t bench_frame;

    /* Status toast inside cockpit/HUD */
    char     toast[40];
    uint16_t toast_timer;
    uint16_t rotor_phase;

    /* Pending sound event flags (consumed by audio mixer) */
    uint16_t sfx_events;
    uint8_t  joy_connected;
    uint8_t  joy_type;
    int8_t   joy_x, joy_y;
    uint8_t  joy_thr;
    uint8_t  joy_pad;
    uint8_t  prev_btn;

    /* World entities, projectiles, particles */
    vxc_ent_t  ents[VXC_MAX_ENTS];
    vxc_proj_t projs[VXC_MAX_PROJS];
    vxc_part_t parts[VXC_MAX_PARTS];
} vxc_sim_t;

/* Sound event bits in g_sim.sfx_events */
#define SFX_EV_GUN      0x0001u
#define SFX_EV_ROCKET   0x0002u
#define SFX_EV_HELLFIRE 0x0004u
#define SFX_EV_EXPLODE  0x0008u
#define SFX_EV_LOCK     0x0010u
#define SFX_EV_WINCH    0x0020u
#define SFX_EV_RESCUED  0x0040u
#define SFX_EV_HIT      0x0080u
#define SFX_EV_SAM      0x0100u
#define SFX_EV_VICTORY  0x0200u
#define SFX_EV_MENU     0x0400u

extern vxc_sim_t g_sim;

void vxc_sim_init(int mission_id, uint8_t start_state);
void vxc_sim_start_mission(int mission_id);
void vxc_sim_start_bench(void);
void vxc_sim_finish_bench(void);
void vxc_sim_toast(const char *msg, uint16_t ticks);
void vxc_sim_handle_input(const vc_input_t *in, uint32_t dt_ticks);
void vxc_sim_step(void);
void vxc_sim_step_bench(uint32_t frame_idx);

/* Helper for joystick-to-axis normalization (also tested by host unit test) */
void vxc_sim_apply_joystick(const vc_input_t *in,
                            int32_t *out_turn,
                            int32_t *out_pitch,
                            int32_t *out_coll,
                            int32_t *out_strafe,
                            uint8_t *out_fire_gun,
                            uint8_t *out_fire_rkt,
                            uint8_t *out_fire_hf,
                            uint8_t *out_hover_tog);

#endif /* VXC_SIM_H */
