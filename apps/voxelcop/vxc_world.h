#ifndef VXC_WORLD_H
#define VXC_WORLD_H

#include <stdint.h>

#define VXC_MAP_SIZE    512u
#define VXC_MAP_MASK    511u
#define VXC_MIP_SIZE    256u
#define VXC_MIP_MASK    255u

#define VXC_SKY_W       256u
#define VXC_SKY_H       148u   /* viewport height with cockpit */

#define VXC_NUM_MISSIONS 4
#define VXC_FOG_BANDS    16

/*
 * Packed terrain cell (16 bits):
 *   bits  0..7: height (0 = sea level, 1..255 = elevation)
 *   bits 8..15: shaded biome color index (80..239)
 */
extern uint16_t g_terrain[VXC_MAP_SIZE * VXC_MAP_SIZE]; /* 512 KB */
extern uint16_t g_mipmap[VXC_MIP_SIZE * VXC_MIP_SIZE];  /* 128 KB */

/* Column-major panoramic sky: g_sky[col * VXC_SKY_H + row] */
extern uint8_t  g_sky[VXC_SKY_W * VXC_SKY_H];

/* Active palette: 6-bit VGA DAC (0..63) and 8-bit RGB (0..255) */
extern uint8_t  g_pal6[256][3];
extern uint8_t  g_pal8[256][3];

/* 16-band distance fog LUT: g_fog[band][color_idx] -> fogged color index */
extern uint8_t  g_fog[VXC_FOG_BANDS][256];

/*
 * Palette layout (shared across all 4 missions):
 *   0..15:    System / cockpit / metal grays / pure black/white
 *   16..31:   HUD / MFD / weapon accents (phosphor green, amber, red, cyan, yellow)
 *   32..47:   Explosion / fire / smoke / flare ramp
 *   48..79:   Sky gradient & clouds (32 shades)
 *   80..239:  Terrain biomes (160 shades: water, foam, beach, low, mid, rock, peak)
 *   240..255: Special accents (helipad markings, lava glow, sun, beacons)
 */
#define PAL_BLACK       0u
#define PAL_DKGRAY      1u
#define PAL_STEEL       2u
#define PAL_GRAY        3u
#define PAL_LTGRAY      4u
#define PAL_WHITE       15u

#define PAL_HUD_GREEN   16u
#define PAL_HUD_DKGREEN 17u
#define PAL_HUD_BRGREEN 18u
#define PAL_HUD_AMBER   19u
#define PAL_HUD_RED     20u
#define PAL_HUD_BRRED   21u
#define PAL_HUD_CYAN    22u
#define PAL_HUD_BLUE    23u
#define PAL_HUD_YELLOW  24u
#define PAL_HUD_ORANGE  25u
#define PAL_HUD_OLIVE   26u
#define PAL_HUD_DARK    27u
#define PAL_HUD_PANEL   28u
#define PAL_HUD_BEVEL   29u
#define PAL_HUD_GLASS   30u
#define PAL_HUD_SHADE   31u

#define PAL_FIRE_BASE   32u /* 32..47: dark smoke -> red -> orange -> yellow -> white */
#define PAL_SKY_BASE    48u /* 48..79 */
#define PAL_TERR_BASE   80u /* 80..239 */
#define PAL_SPEC_BASE   240u

typedef struct {
    const char *name;
    const char *brief1;
    const char *brief2;
    uint32_t    seed;
    uint8_t     water_level;
    uint8_t     fog_color_idx;
    uint16_t    base_x;
    uint16_t    base_y;
    uint8_t     base_h;
    uint8_t     pad;
    uint8_t     target_radars;
    uint8_t     target_sams;
    uint8_t     target_boats;
    uint8_t     target_choppers;
    uint8_t     survivors;
} vxc_mission_desc_t;

extern const vxc_mission_desc_t g_missions[VXC_NUM_MISSIONS];

/* Generate terrain, mipmap, palette, fog LUT, and panoramic sky for mission 0..3 */
void vxc_world_generate(int mission_id);

/* Sample terrain height (0..255) wrapped mod 512 */
static inline uint8_t vxc_terrain_h(int32_t x, int32_t y)
{
    uint32_t ux = (uint32_t)x & VXC_MAP_MASK;
    uint32_t uy = (uint32_t)y & VXC_MAP_MASK;
    return (uint8_t)(g_terrain[(uy << 9) | ux] & 0xFFu);
}

/* Sample terrain color (0..255) wrapped mod 512 */
static inline uint8_t vxc_terrain_c(int32_t x, int32_t y)
{
    uint32_t ux = (uint32_t)x & VXC_MAP_MASK;
    uint32_t uy = (uint32_t)y & VXC_MAP_MASK;
    return (uint8_t)(g_terrain[(uy << 9) | ux] >> 8);
}

/* Bilinear-ish smoothed height for helicopter ground clearance (x, y in 16.16) */
uint8_t vxc_terrain_h_fp(int32_t x_fp, int32_t y_fp);

/* Fast terrain line-of-sight check between two map points + heights */
int vxc_world_los(int32_t x0, int32_t y0, int32_t z0,
                  int32_t x1, int32_t y1, int32_t z1);

/* Flatten a circular plateau (for helipad & LZs) and re-shade nearby cells */
void vxc_world_flatten(int32_t cx, int32_t cy, int32_t radius, uint8_t height,
                       uint8_t paint_pad);

#endif /* VXC_WORLD_H */
