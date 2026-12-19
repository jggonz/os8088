#include "vxc_world.h"
#include "vxc_libc.h"

uint16_t g_terrain[VXC_MAP_SIZE * VXC_MAP_SIZE];
uint16_t g_mipmap[VXC_MIP_SIZE * VXC_MIP_SIZE];
uint8_t  g_sky[VXC_SKY_W * VXC_SKY_H];
uint8_t  g_pal6[256][3];
uint8_t  g_pal8[256][3];
uint8_t  g_fog[VXC_FOG_BANDS][256];

const vxc_mission_desc_t g_missions[VXC_NUM_MISSIONS] = {
    {
        "EMERALD SHIELD",
        "DESTROY 3 RADARS IN THE ARCHIPELAGO",
        "RESCUE 3 DOWNED PILOTS AND RTB",
        0x13579BDFu,
        52u, 67u,
        256u, 256u, 78u, 0u,
        3u, 3u, 2u, 2u, 3u
    },
    {
        "RED CANYON",
        "NEUTRALIZE 4 MESA RADAR SITES",
        "EXTRACT 3 SURVIVORS FROM THE GORGE",
        0x2468ACE1u,
        42u, 67u,
        256u, 152u, 94u, 0u,
        4u, 4u, 1u, 3u, 3u
    },
    {
        "FROST FJORD",
        "STRIKE 4 ARCTIC RADAR STATIONS",
        "RECOVER 4 STRANDED CREW AND RTB",
        0x7F4A7C15u,
        56u, 67u,
        256u, 356u, 86u, 0u,
        4u, 4u, 3u, 3u, 4u
    },
    {
        "VOLCANO STRIKE",
        "DESTROY 5 CALDERA RADAR ARRAYS",
        "EVACUATE 3 SCIENTISTS BEFORE ERUPTION",
        0xD1B54A35u,
        46u, 67u,
        256u, 384u, 88u, 0u,
        5u, 5u, 2u, 4u, 3u
    },
};

static int     s_active_mission = 0;
static int32_t s_pad_cx = 0;
static int32_t s_pad_cy = 0;
static int32_t s_pad_r  = 0;
static uint8_t s_pad_valid = 0u;

/* Compact RGB helper */
typedef struct {
    uint8_t r, g, b;
} rgb_t;

static void set_pal_rgb(uint32_t idx, uint8_t r, uint8_t g, uint8_t b)
{
    g_pal8[idx][0] = r;
    g_pal8[idx][1] = g;
    g_pal8[idx][2] = b;
    g_pal6[idx][0] = (uint8_t)(r >> 2);
    g_pal6[idx][1] = (uint8_t)(g >> 2);
    g_pal6[idx][2] = (uint8_t)(b >> 2);
}

static void fill_ramp(uint32_t start, uint32_t count, rgb_t c0, rgb_t c1)
{
    if (count == 0u) {
        return;
    }
    if (count == 1u) {
        set_pal_rgb(start, c0.r, c0.g, c0.b);
        return;
    }
    uint32_t denom = count - 1u;
    for (uint32_t i = 0u; i < count; i++) {
        uint32_t inv = denom - i;
        uint8_t r = (uint8_t)((c0.r * inv + c1.r * i + (denom >> 1)) / denom);
        uint8_t g = (uint8_t)((c0.g * inv + c1.g * i + (denom >> 1)) / denom);
        uint8_t b = (uint8_t)((c0.b * inv + c1.b * i + (denom >> 1)) / denom);
        set_pal_rgb(start + i, r, g, b);
    }
}

/* Fill a 16-shade biome lighting ramp from deep shadow to sunlit crest */
static void fill_biome_band(uint32_t band, rgb_t dark, rgb_t mid, rgb_t lit)
{
    uint32_t base = PAL_TERR_BASE + (band << 4);
    fill_ramp(base, 8u, dark, mid);
    fill_ramp(base + 7u, 9u, mid, lit);
}

static void build_palette(int mission_id)
{
    /* 0..15: System / cockpit / metal grays */
    set_pal_rgb(0u,    0,   0,   0);
    set_pal_rgb(1u,   28,  32,  34);
    set_pal_rgb(2u,   54,  62,  66);
    set_pal_rgb(3u,   88,  96, 100);
    set_pal_rgb(4u,  136, 144, 148);
    set_pal_rgb(5u,   42,  48,  40);
    set_pal_rgb(6u,   64,  72,  60);
    set_pal_rgb(7u,   96, 104,  88);
    set_pal_rgb(8u,  124, 130, 118);
    set_pal_rgb(9u,  160, 166, 170);
    set_pal_rgb(10u, 188, 192, 196);
    set_pal_rgb(11u, 212, 216, 220);
    set_pal_rgb(12u,  36,  42,  52);
    set_pal_rgb(13u,  72,  56,  44);
    set_pal_rgb(14u, 118,  92,  68);
    set_pal_rgb(15u, 255, 255, 255);

    /* 16..31: Crisp HUD / MFD / weapon accents */
    set_pal_rgb(PAL_HUD_GREEN,    36, 228,  96);
    set_pal_rgb(PAL_HUD_DKGREEN,  16,  88,  40);
    set_pal_rgb(PAL_HUD_BRGREEN, 136, 255, 168);
    set_pal_rgb(PAL_HUD_AMBER,   248, 180,  40);
    set_pal_rgb(PAL_HUD_RED,     224,  48,  36);
    set_pal_rgb(PAL_HUD_BRRED,   255, 104,  84);
    set_pal_rgb(PAL_HUD_CYAN,     64, 228, 240);
    set_pal_rgb(PAL_HUD_BLUE,     56, 132, 236);
    set_pal_rgb(PAL_HUD_YELLOW,  252, 236,  68);
    set_pal_rgb(PAL_HUD_ORANGE,  248, 128,  28);
    set_pal_rgb(PAL_HUD_OLIVE,    92, 108,  72);
    set_pal_rgb(PAL_HUD_DARK,     18,  24,  20);
    set_pal_rgb(PAL_HUD_PANEL,    40,  46,  42);
    set_pal_rgb(PAL_HUD_BEVEL,    82,  92,  84);
    set_pal_rgb(PAL_HUD_GLASS,    22,  50,  40);
    set_pal_rgb(PAL_HUD_SHADE,    12,  16,  14);

    /* 32..47: Smoke -> Fire -> Explosion -> White-hot ramp */
    fill_ramp(32u, 4u, (rgb_t){ 28,  28,  30}, (rgb_t){108, 104, 100});
    fill_ramp(36u, 4u, (rgb_t){148,  28,  16}, (rgb_t){244,  92,  20});
    fill_ramp(40u, 4u, (rgb_t){252, 136,  24}, (rgb_t){255, 224,  64});
    fill_ramp(44u, 4u, (rgb_t){255, 232, 104}, (rgb_t){255, 255, 244});

    /* 48..79: Sky gradient (48..67), clouds (68..75), sun glow (76..79) */
    if (mission_id == 0) {
        /* EMERALD SHIELD: Tropical azure sky to misty aqua-gold horizon */
        fill_ramp(48u, 10u, (rgb_t){ 24,  76, 168}, (rgb_t){ 78, 152, 220});
        fill_ramp(57u, 11u, (rgb_t){ 78, 152, 220}, (rgb_t){182, 224, 228});
        fill_ramp(68u,  8u, (rgb_t){164, 198, 212}, (rgb_t){252, 250, 240});
        fill_ramp(76u,  4u, (rgb_t){216, 232, 200}, (rgb_t){255, 248, 208});

        /* 10 biome bands (80..239) */
        fill_biome_band(0u, (rgb_t){  8,  34,  96}, (rgb_t){ 14,  58, 136}, (rgb_t){ 28,  92, 168}); /* deep ocean */
        fill_biome_band(1u, (rgb_t){ 18,  84, 128}, (rgb_t){ 28, 144, 164}, (rgb_t){ 68, 196, 196}); /* turquoise reef */
        fill_biome_band(2u, (rgb_t){112, 184, 188}, (rgb_t){176, 224, 220}, (rgb_t){236, 248, 244}); /* surf foam */
        fill_biome_band(3u, (rgb_t){118, 104,  68}, (rgb_t){192, 174, 122}, (rgb_t){236, 218, 164}); /* warm sand */
        fill_biome_band(4u, (rgb_t){ 24,  68,  26}, (rgb_t){ 52, 124,  44}, (rgb_t){108, 176,  72}); /* lush lowland */
        fill_biome_band(5u, (rgb_t){ 18,  52,  24}, (rgb_t){ 38, 100,  40}, (rgb_t){ 78, 148,  60}); /* emerald jungle */
        fill_biome_band(6u, (rgb_t){ 36,  64,  34}, (rgb_t){ 72, 108,  52}, (rgb_t){124, 148,  76}); /* upland scrub */
        fill_biome_band(7u, (rgb_t){ 48,  46,  44}, (rgb_t){ 98,  92,  82}, (rgb_t){154, 144, 128}); /* volcanic cliff */
        fill_biome_band(8u, (rgb_t){ 60,  58,  50}, (rgb_t){112, 108,  92}, (rgb_t){172, 164, 138}); /* ridge rock */
        fill_biome_band(9u, (rgb_t){ 64,  88,  56}, (rgb_t){118, 138,  92}, (rgb_t){188, 198, 152}); /* sunlit crest */
    } else if (mission_id == 1) {
        /* RED CANYON: Desert cobalt zenith to glowing sunset ochre horizon */
        fill_ramp(48u, 10u, (rgb_t){ 40,  56, 128}, (rgb_t){148,  92, 112});
        fill_ramp(57u, 11u, (rgb_t){148,  92, 112}, (rgb_t){236, 168, 112});
        fill_ramp(68u,  8u, (rgb_t){196, 132, 104}, (rgb_t){255, 224, 172});
        fill_ramp(76u,  4u, (rgb_t){244, 176, 104}, (rgb_t){255, 236, 164});

        fill_biome_band(0u, (rgb_t){ 18,  42,  76}, (rgb_t){ 28,  74, 108}, (rgb_t){ 56, 116, 140}); /* deep river */
        fill_biome_band(1u, (rgb_t){ 38,  78,  92}, (rgb_t){ 64, 118, 124}, (rgb_t){116, 164, 152}); /* shallow river */
        fill_biome_band(2u, (rgb_t){148, 136, 108}, (rgb_t){204, 188, 152}, (rgb_t){244, 228, 196}); /* riverbank foam */
        fill_biome_band(3u, (rgb_t){108,  68,  36}, (rgb_t){172, 116,  64}, (rgb_t){220, 168, 108}); /* canyon sand */
        fill_biome_band(4u, (rgb_t){ 96,  48,  26}, (rgb_t){156,  84,  44}, (rgb_t){212, 132,  72}); /* dusty floor */
        fill_biome_band(5u, (rgb_t){ 84,  34,  22}, (rgb_t){144,  62,  36}, (rgb_t){204, 104,  58}); /* red clay */
        fill_biome_band(6u, (rgb_t){ 76,  32,  24}, (rgb_t){132,  58,  40}, (rgb_t){192,  96,  64}); /* terracotta wall */
        fill_biome_band(7u, (rgb_t){ 68,  38,  30}, (rgb_t){124,  74,  52}, (rgb_t){188, 124,  84}); /* banded cliff */
        fill_biome_band(8u, (rgb_t){ 92,  56,  34}, (rgb_t){156, 100,  58}, (rgb_t){220, 156,  96}); /* ochre mesa */
        fill_biome_band(9u, (rgb_t){112,  74,  42}, (rgb_t){184, 128,  72}, (rgb_t){240, 188, 120}); /* sunlit caprock */
    } else if (mission_id == 2) {
        /* FROST FJORD: Crisp arctic steel-blue sky to icy silver horizon */
        fill_ramp(48u, 10u, (rgb_t){ 28,  52,  96}, (rgb_t){ 88, 128, 172});
        fill_ramp(57u, 11u, (rgb_t){ 88, 128, 172}, (rgb_t){192, 212, 228});
        fill_ramp(68u,  8u, (rgb_t){172, 188, 208}, (rgb_t){244, 248, 255});
        fill_ramp(76u,  4u, (rgb_t){208, 224, 240}, (rgb_t){252, 252, 244});

        fill_biome_band(0u, (rgb_t){ 12,  28,  64}, (rgb_t){ 22,  52,  98}, (rgb_t){ 44,  88, 138}); /* glacial fjord */
        fill_biome_band(1u, (rgb_t){ 28,  68, 108}, (rgb_t){ 52, 112, 156}, (rgb_t){108, 168, 204}); /* cold bay */
        fill_biome_band(2u, (rgb_t){140, 176, 200}, (rgb_t){196, 220, 236}, (rgb_t){244, 250, 255}); /* sea ice */
        fill_biome_band(3u, (rgb_t){ 52,  58,  64}, (rgb_t){ 96, 106, 114}, (rgb_t){148, 158, 168}); /* shingle shore */
        fill_biome_band(4u, (rgb_t){ 32,  52,  44}, (rgb_t){ 56,  86,  68}, (rgb_t){ 96, 132, 108}); /* tundra moss */
        fill_biome_band(5u, (rgb_t){ 24,  44,  38}, (rgb_t){ 44,  74,  62}, (rgb_t){ 84, 118, 100}); /* alpine pine */
        fill_biome_band(6u, (rgb_t){ 48,  56,  68}, (rgb_t){ 88, 100, 116}, (rgb_t){144, 158, 174}); /* granite slope */
        fill_biome_band(7u, (rgb_t){ 68,  78,  92}, (rgb_t){116, 128, 146}, (rgb_t){176, 190, 206}); /* frost cliff */
        fill_biome_band(8u, (rgb_t){108, 124, 144}, (rgb_t){168, 184, 204}, (rgb_t){224, 234, 244}); /* snowfield */
        fill_biome_band(9u, (rgb_t){144, 162, 184}, (rgb_t){208, 220, 234}, (rgb_t){252, 254, 255}); /* glacial peak */
    } else {
        /* VOLCANO STRIKE: Crimson dusk caldera sky */
        fill_ramp(48u, 10u, (rgb_t){ 34,  22,  48}, (rgb_t){118,  44,  48});
        fill_ramp(57u, 11u, (rgb_t){118,  44,  48}, (rgb_t){220, 104,  52});
        fill_ramp(68u,  8u, (rgb_t){ 96,  48,  44}, (rgb_t){236, 140,  76});
        fill_ramp(76u,  4u, (rgb_t){228, 112,  44}, (rgb_t){255, 212, 108});

        fill_biome_band(0u, (rgb_t){ 14,  18,  34}, (rgb_t){ 28,  32,  52}, (rgb_t){ 56,  54,  76}); /* dark sea */
        fill_biome_band(1u, (rgb_t){ 32,  32,  48}, (rgb_t){ 58,  52,  66}, (rgb_t){ 98,  84,  92}); /* ash shallows */
        fill_biome_band(2u, (rgb_t){ 96,  80,  72}, (rgb_t){148, 124, 108}, (rgb_t){208, 178, 152}); /* warm steam surf */
        fill_biome_band(3u, (rgb_t){ 26,  24,  24}, (rgb_t){ 48,  44,  42}, (rgb_t){ 84,  76,  72}); /* black sand */
        fill_biome_band(4u, (rgb_t){ 32,  28,  26}, (rgb_t){ 60,  52,  46}, (rgb_t){104,  88,  76}); /* cooled lava */
        fill_biome_band(5u, (rgb_t){ 40,  32,  26}, (rgb_t){ 74,  58,  46}, (rgb_t){126,  94,  72}); /* cinder plain */
        fill_biome_band(6u, (rgb_t){ 46,  34,  28}, (rgb_t){ 86,  62,  48}, (rgb_t){148, 104,  74}); /* basalt ridge */
        fill_biome_band(7u, (rgb_t){ 56,  32,  26}, (rgb_t){106,  56,  42}, (rgb_t){172,  88,  58}); /* heat-lit cliff */
        fill_biome_band(8u, (rgb_t){ 68,  30,  20}, (rgb_t){132,  52,  32}, (rgb_t){204,  84,  42}); /* ember rim */
        fill_biome_band(9u, (rgb_t){ 88,  40,  24}, (rgb_t){158,  74,  38}, (rgb_t){232, 128,  56}); /* glowing caldera */
    }

    /* 240..255: Special accents (helipad, beacons, lava, sun, foliage highlight) */
    set_pal_rgb(240u,  76,  80,  84); /* dark concrete */
    set_pal_rgb(241u, 124, 128, 132); /* mid concrete */
    set_pal_rgb(242u, 174, 178, 180); /* light concrete */
    set_pal_rgb(243u, 244, 246, 244); /* helipad H white */
    set_pal_rgb(244u, 252, 224,  44); /* yellow beacon */
    set_pal_rgb(245u,  64, 255, 112); /* LZ green flare */
    set_pal_rgb(246u, 255,  48,  32); /* red warning beacon */
    set_pal_rgb(247u, 184, 240, 255); /* radar cyan-white */
    set_pal_rgb(248u,  72,  22,  14); /* lava crust */
    set_pal_rgb(249u, 208,  60,  16); /* molten orange-red */
    set_pal_rgb(250u, 252, 128,  24); /* bright molten orange */
    set_pal_rgb(251u, 255, 228,  88); /* molten yellow core */
    set_pal_rgb(252u, 255, 196, 112); /* sun outer glow */
    set_pal_rgb(253u, 255, 246, 208); /* sun inner core */
    set_pal_rgb(254u,  68, 176,  56); /* bright foliage */
    set_pal_rgb(255u, 255, 255, 255); /* pure beacon white */
}

static uint8_t find_nearest_fog(uint8_t tr, uint8_t tg, uint8_t tb, int allow_horizon)
{
    uint8_t best = PAL_TERR_BASE;
    uint32_t best_d = 0xFFFFFFFFu;

    for (uint32_t i = PAL_TERR_BASE; i < PAL_SPEC_BASE; i++) {
        int32_t dr = (int32_t)g_pal8[i][0] - (int32_t)tr;
        int32_t dg = (int32_t)g_pal8[i][1] - (int32_t)tg;
        int32_t db = (int32_t)g_pal8[i][2] - (int32_t)tb;
        uint32_t d = (uint32_t)(dr * dr * 2 + dg * dg * 4 + db * db);
        if (d < best_d) {
            best_d = d;
            best = (uint8_t)i;
        }
    }
    if (allow_horizon) {
        for (uint32_t i = 58u; i <= 67u; i++) {
            int32_t dr = (int32_t)g_pal8[i][0] - (int32_t)tr;
            int32_t dg = (int32_t)g_pal8[i][1] - (int32_t)tg;
            int32_t db = (int32_t)g_pal8[i][2] - (int32_t)tb;
            uint32_t d = (uint32_t)(dr * dr * 2 + dg * dg * 4 + db * db);
            if (d < best_d) {
                best_d = d;
                best = (uint8_t)i;
            }
        }
    }
    return best;
}

static void build_fog_lut(uint8_t fog_idx)
{
    uint8_t fr = g_pal8[fog_idx][0];
    uint8_t fg = g_pal8[fog_idx][1];
    uint8_t fb = g_pal8[fog_idx][2];

    for (uint32_t band = 0u; band < VXC_FOG_BANDS; band++) {
        if (band == 0u) {
            for (uint32_t c = 0u; c < 256u; c++) {
                g_fog[0][c] = (uint8_t)c;
            }
            continue;
        }
        uint32_t blend = (band * 200u + 7u) / 15u; /* 0..200 out of 256 (~78% haze) */
        uint32_t inv = 256u - blend;
        int allow_horizon = (band >= 9u) ? 1 : 0;

        for (uint32_t c = 0u; c < 256u; c++) {
            if (c < PAL_TERR_BASE || c >= PAL_SPEC_BASE) {
                /* Preserve UI, fire, sky, helipad, lava, beacons crisp */
                g_fog[band][c] = (uint8_t)c;
            } else {
                uint8_t tr = (uint8_t)((g_pal8[c][0] * inv + fr * blend + 128u) >> 8);
                uint8_t tg = (uint8_t)((g_pal8[c][1] * inv + fg * blend + 128u) >> 8);
                uint8_t tb = (uint8_t)((g_pal8[c][2] * inv + fb * blend + 128u) >> 8);
                g_fog[band][c] = find_nearest_fog(tr, tg, tb, allow_horizon);
            }
        }
    }
}

/* Deterministic seamless integer value noise */
static uint32_t hash2d(int32_t x, int32_t y, uint32_t seed)
{
    uint32_t h = (uint32_t)x * 374761393u + (uint32_t)y * 668265263u + seed * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return h ^ (h >> 16);
}

static uint8_t s_smooth8[256];
static uint8_t s_smooth_ready = 0u;

static uint8_t s_fbm_g4[4 * 4];
static uint8_t s_fbm_g8[8 * 8];
static uint8_t s_fbm_g16[16 * 16];
static uint8_t s_fbm_g32[32 * 32];
static uint8_t s_fbm_g64[64 * 64];

static uint8_t s_rid_g4[4 * 4];
static uint8_t s_rid_g8[8 * 8];
static uint8_t s_rid_g16[16 * 16];
static uint8_t s_rid_g32[32 * 32];

static uint8_t s_cld_g8[8 * 8];
static uint8_t s_cld_g16[16 * 16];
static uint8_t s_cld_g32[32 * 32];

static void ensure_smooth_table(void)
{
    if (s_smooth_ready) return;
    for (uint32_t t = 0u; t < 256u; t++) {
        s_smooth8[t] = (uint8_t)((t * t * (768u - 2u * t)) >> 16);
    }
    s_smooth_ready = 1u;
}

static void fill_noise_grid(uint8_t *grid, uint32_t g, uint32_t seed)
{
    for (uint32_t iy = 0u; iy < g; iy++) {
        uint32_t row = iy * g;
        for (uint32_t ix = 0u; ix < g; ix++) {
            grid[row + ix] = (uint8_t)(hash2d((int32_t)ix, (int32_t)iy, seed) & 255u);
        }
    }
}

static void accum_octave_row_fbm(uint16_t *dst, const uint8_t *grid,
                                 uint32_t g, int shift_s, uint32_t y, uint32_t weight)
{
    const uint32_t g_mask = g - 1u;
    const uint32_t s = 1u << shift_s;
    const uint32_t s_mask = s - 1u;
    const uint32_t fstep = 256u >> shift_s;
    const uint32_t iy = (y >> shift_s) & g_mask;
    const uint32_t iy1 = (iy + 1u) & g_mask;
    const uint8_t *r0 = grid + (iy * g);
    const uint8_t *r1 = grid + (iy1 * g);
    const int32_t sy = (int32_t)s_smooth8[(y & s_mask) << (8 - shift_s)];
    const int32_t isy = 256 - sy;

    uint32_t x = 0u;
    for (uint32_t ix = 0u; ix < g; ix++) {
        uint32_t ix1 = (ix + 1u) & g_mask;
        int32_t left = (int32_t)r0[ix] * isy + (int32_t)r1[ix] * sy;
        int32_t right = (int32_t)r0[ix1] * isy + (int32_t)r1[ix1] * sy;
        int32_t base = (left << 8) + 32768;
        int32_t diff = right - left;
        uint32_t fx = 0u;
        for (uint32_t k = 0u; k < s; k++) {
            int32_t n = (base + diff * (int32_t)s_smooth8[fx]) >> 16;
            dst[x + k] = (uint16_t)(dst[x + k] + (uint32_t)n * weight);
            fx += fstep;
        }
        x += s;
    }
}

static void accum_octave_row_ridged(uint16_t *dst, const uint8_t *grid,
                                    uint32_t g, int shift_s, uint32_t y, uint32_t weight)
{
    const uint32_t g_mask = g - 1u;
    const uint32_t s = 1u << shift_s;
    const uint32_t s_mask = s - 1u;
    const uint32_t fstep = 256u >> shift_s;
    const uint32_t iy = (y >> shift_s) & g_mask;
    const uint32_t iy1 = (iy + 1u) & g_mask;
    const uint8_t *r0 = grid + (iy * g);
    const uint8_t *r1 = grid + (iy1 * g);
    const int32_t sy = (int32_t)s_smooth8[(y & s_mask) << (8 - shift_s)];
    const int32_t isy = 256 - sy;

    uint32_t x = 0u;
    for (uint32_t ix = 0u; ix < g; ix++) {
        uint32_t ix1 = (ix + 1u) & g_mask;
        int32_t left = (int32_t)r0[ix] * isy + (int32_t)r1[ix] * sy;
        int32_t right = (int32_t)r0[ix1] * isy + (int32_t)r1[ix1] * sy;
        int32_t base = (left << 8) + 32768;
        int32_t diff = right - left;
        uint32_t fx = 0u;
        for (uint32_t k = 0u; k < s; k++) {
            int32_t n = ((base + diff * (int32_t)s_smooth8[fx]) >> 16) - 128;
            if (n < 0) n = -n;
            dst[x + k] = (uint16_t)(dst[x + k] + (uint32_t)(128 - n) * weight);
            fx += fstep;
        }
        x += s;
    }
}

static uint32_t sample_grid_fast(const uint8_t *grid, uint32_t g_mask, uint32_t g,
                                 uint32_t x, uint32_t y, int shift_s)
{
    uint32_t s_mask = (1u << shift_s) - 1u;
    uint32_t ix = (x >> shift_s) & g_mask;
    uint32_t iy = (y >> shift_s) & g_mask;
    uint32_t ix1 = (ix + 1u) & g_mask;
    uint32_t iy1 = (iy + 1u) & g_mask;
    int32_t sx = (int32_t)s_smooth8[(x & s_mask) << (8 - shift_s)];
    int32_t sy = (int32_t)s_smooth8[(y & s_mask) << (8 - shift_s)];
    const uint8_t *r0 = grid + (iy * g);
    const uint8_t *r1 = grid + (iy1 * g);
    int32_t top = (int32_t)r0[ix] * (256 - sx) + (int32_t)r0[ix1] * sx;
    int32_t bot = (int32_t)r1[ix] * (256 - sx) + (int32_t)r1[ix1] * sx;
    return (uint32_t)(top * (256 - sy) + bot * sy + 32768) >> 16;
}

typedef struct {
    int32_t cx, cy, rad, r2, peak;
    uint32_t inv_r2;
} dome_t;

static int32_t dome_bump_row(const dome_t *dm, int32_t x, int32_t dy2)
{
    int32_t dx = x - dm->cx;
    if (dx > 256) dx -= 512;
    if (dx < -256) dx += 512;
    int32_t d2 = dx * dx + dy2;
    if (d2 >= dm->r2) return 0;
    int32_t norm = (int32_t)(((uint32_t)(dm->r2 - d2) * dm->inv_r2) >> 16);
    int32_t s = (norm * norm) >> 8;
    return (dm->peak * s) >> 8;
}

static uint32_t smoothstep8(uint32_t t)
{
    ensure_smooth_table();
    return s_smooth8[t & 255u];
}

static uint32_t vnoise_tile(int32_t x, int32_t y, int shift, uint32_t cell_mask, uint32_t seed)
{
    int32_t ix = (x >> shift) & (int32_t)cell_mask;
    int32_t iy = (y >> shift) & (int32_t)cell_mask;
    int32_t ix1 = (ix + 1) & (int32_t)cell_mask;
    int32_t iy1 = (iy + 1) & (int32_t)cell_mask;

    uint32_t frac_mask = (1u << shift) - 1u;
    uint32_t fx = ((uint32_t)x & frac_mask) << (8 - shift);
    uint32_t fy = ((uint32_t)y & frac_mask) << (8 - shift);
    if (shift > 8) {
        fx = ((uint32_t)x & frac_mask) >> (shift - 8);
        fy = ((uint32_t)y & frac_mask) >> (shift - 8);
    }
    uint32_t sx = smoothstep8(fx);
    uint32_t sy = smoothstep8(fy);

    uint32_t v00 = hash2d(ix,  iy,  seed) & 255u;
    uint32_t v10 = hash2d(ix1, iy,  seed) & 255u;
    uint32_t v01 = hash2d(ix,  iy1, seed) & 255u;
    uint32_t v11 = hash2d(ix1, iy1, seed) & 255u;

    uint32_t top = v00 * (256u - sx) + v10 * sx;
    uint32_t bot = v01 * (256u - sx) + v11 * sx;
    return (top * (256u - sy) + bot * sy + 32768u) >> 16;
}

static uint32_t fbm512(int32_t x, int32_t y, uint32_t seed)
{
    uint32_t n0 = vnoise_tile(x, y, 7,  3u, seed + 11u); /* cell 128 */
    uint32_t n1 = vnoise_tile(x, y, 6,  7u, seed + 23u); /* cell 64  */
    uint32_t n2 = vnoise_tile(x, y, 5, 15u, seed + 37u); /* cell 32  */
    uint32_t n3 = vnoise_tile(x, y, 4, 31u, seed + 53u); /* cell 16  */
    uint32_t n4 = vnoise_tile(x, y, 3, 63u, seed + 71u); /* cell 8   */
    return (n0 * 10u + n1 * 7u + n2 * 4u + n3 * 2u + n4) / 24u;
}

static int32_t wrap_diff512(int32_t a, int32_t b)
{
    int32_t d = a - b;
    if (d > 256) d -= 512;
    if (d < -256) d += 512;
    return d;
}

static uint8_t pad_color_at(int32_t dx, int32_t dy, int32_t r)
{
    uint32_t d2 = (uint32_t)(dx * dx + dy * dy);
    int32_t d = (int32_t)vxc_isqrt32(d2);

    if (d > r) {
        return 0u;
    }
    /* Yellow border beacons at cardinal edge positions */
    if ((vxc_abs32(dx) == r - 1 && dy == 0) ||
        (vxc_abs32(dy) == r - 1 && dx == 0) ||
        (vxc_abs32(vxc_abs32(dx) - (r * 2) / 3) <= 0 &&
         vxc_abs32(vxc_abs32(dy) - (r * 2) / 3) <= 0)) {
        return 244u;
    }
    /* Crisp white 'H' marking in center */
    if (vxc_abs32(dy) <= 3 && (vxc_abs32(dx) == 2 || (dy == 0 && vxc_abs32(dx) <= 2))) {
        return 243u;
    }
    if (d >= r - 1) {
        return 240u; /* dark border */
    }
    if (d >= r - 2) {
        return 242u; /* light ring */
    }
    return 241u; /* concrete pad */
}

static uint8_t shade_cell_color(int32_t x, int32_t y, int mission_id)
{
    const vxc_mission_desc_t *m = &g_missions[mission_id];
    uint8_t wl = m->water_level;
    uint8_t h = vxc_terrain_h(x, y);

    /* Preserve painted helipad markings */
    if (s_pad_valid) {
        int32_t pdx = wrap_diff512(x, s_pad_cx);
        int32_t pdy = wrap_diff512(y, s_pad_cy);
        if (pdx * pdx + pdy * pdy <= s_pad_r * s_pad_r) {
            uint8_t pc = pad_color_at(pdx, pdy, s_pad_r);
            if (pc != 0u) {
                return pc;
            }
        }
    }

    /* Directional hill-shading from NW sun + subtle hash jitter */
    int32_t h_e = (int32_t)vxc_terrain_h(x + 1, y);
    int32_t h_w = (int32_t)vxc_terrain_h(x - 1, y);
    int32_t h_s = (int32_t)vxc_terrain_h(x, y + 1);
    int32_t h_n = (int32_t)vxc_terrain_h(x, y - 1);

    int32_t slope = (h_e - h_w) * 2 + (h_s - h_n);
    int32_t steep = vxc_abs32(h_e - h_w) + vxc_abs32(h_s - h_n);
    int32_t jitter = (int32_t)(hash2d(x, y, m->seed ^ 0x5A5Au) & 3u) - 1;

    /* Special glowing lava vents inside Mission 3 caldera */
    if (mission_id == 3) {
        int32_t cdx = wrap_diff512(x, 256);
        int32_t cdy = wrap_diff512(y, 256);
        int32_t cd2 = cdx * cdx + cdy * cdy;
        if (cd2 < 52 * 52 && h <= 86u) {
            uint32_t v = fbm512(x * 3, y * 3, m->seed + 777u);
            if (cd2 < 18 * 18 || v > 158u) {
                if (v > 186u || cd2 < 10 * 10) return 251u;
                if (v > 162u) return 250u;
                return 249u;
            }
            if (v > 132u) {
                return 248u;
            }
        }
    }

    uint32_t band;
    int32_t shade;

    if (h <= wl) {
        int32_t wave = (vxc_sin(x * 13 + y * 9) + vxc_cos(x * 7 - y * 15)) >> 12; /* -8..+8 */
        int32_t depth = (int32_t)wl - (int32_t)h;
        if (depth <= 1) {
            band = 2u; /* foam / surf */
            shade = 9 + (wave >> 1) + jitter;
        } else if (depth <= 8) {
            band = 1u; /* shallow reef */
            shade = 10 - (depth >> 1) + (wave >> 2) + jitter;
        } else {
            band = 0u; /* deep ocean */
            shade = 7 + (wave >> 2) + (jitter >> 1);
        }
    } else {
        int32_t rel = (int32_t)h - (int32_t)wl;
        if (mission_id == 0) {
            if (rel <= 6) {
                band = 3u; /* sand */
            } else if (rel <= 32) {
                band = (steep > 16) ? 7u : 4u; /* lowland */
            } else if (rel <= 68) {
                band = (steep > 14) ? 7u : 5u; /* jungle */
            } else if (rel <= 104) {
                band = (steep > 11) ? 7u : 6u; /* upland */
            } else if (rel <= 138) {
                band = 8u; /* ridge rock */
            } else {
                band = 9u; /* peak crest */
            }
        } else if (mission_id == 1) {
            /* Horizontal sedimentary canyon strata */
            int32_t strata = ((int32_t)h >> 3) & 3;
            if (rel <= 8) {
                band = 3u;
            } else if (rel <= 34) {
                band = (strata == 0) ? 4u : 5u;
            } else if (steep > 12) {
                band = (strata & 1) ? 7u : 6u;
            } else if (rel <= 92) {
                band = 6u + (uint32_t)(strata & 1);
            } else if (rel <= 132) {
                band = 8u;
            } else {
                band = 9u;
            }
        } else if (mission_id == 2) {
            if (rel <= 5) {
                band = 3u;
            } else if (rel <= 26) {
                band = (steep > 12) ? 6u : 4u;
            } else if (rel <= 52) {
                band = (steep > 11) ? 6u : 5u;
            } else if (rel <= 88) {
                band = (steep > 14) ? 7u : 8u;
            } else if (rel <= 122) {
                band = (steep > 18) ? 7u : 8u;
            } else {
                band = 9u; /* snow peaks */
            }
        } else {
            if (rel <= 5) {
                band = 3u;
            } else if (rel <= 32) {
                band = 4u;
            } else if (rel <= 64) {
                band = 5u;
            } else if (rel <= 96) {
                band = (steep > 12) ? 7u : 6u;
            } else if (rel <= 132) {
                band = 8u;
            } else {
                band = 9u;
            }
        }
        /* Rich directional lighting: negative slope = NW-facing sunlit slope */
        shade = 8 - (slope >> 1) + jitter;
        if (band >= 8u && rel > 130) {
            shade += 2;
        }
    }

    shade = vxc_clamp32(shade, 0, 15);
    return (uint8_t)(PAL_TERR_BASE + (band << 4) + (uint32_t)shade);
}

static void update_mipmap_cell(uint32_t mx, uint32_t my, uint8_t wl)
{
    uint32_t x0 = (mx & VXC_MIP_MASK) << 1;
    uint32_t y0 = (my & VXC_MIP_MASK) << 1;

    uint16_t c00 = g_terrain[(y0 << 9) | x0];
    uint16_t c10 = g_terrain[(y0 << 9) | ((x0 + 1u) & VXC_MAP_MASK)];
    uint16_t c01 = g_terrain[(((y0 + 1u) & VXC_MAP_MASK) << 9) | x0];
    uint16_t c11 = g_terrain[(((y0 + 1u) & VXC_MAP_MASK) << 9) | ((x0 + 1u) & VXC_MAP_MASK)];

    uint32_t h00 = c00 & 0xFFu;
    uint32_t h10 = c10 & 0xFFu;
    uint32_t h01 = c01 & 0xFFu;
    uint32_t h11 = c11 & 0xFFu;
    uint32_t avg_h = (h00 + h10 + h01 + h11 + 2u) >> 2;

    uint8_t k00 = (uint8_t)(c00 >> 8);
    uint8_t k10 = (uint8_t)(c10 >> 8);
    uint8_t k01 = (uint8_t)(c01 >> 8);
    uint8_t k11 = (uint8_t)(c11 >> 8);

    uint8_t rep_c;
    if (k00 >= PAL_SPEC_BASE) {
        rep_c = k00;
    } else if (k10 >= PAL_SPEC_BASE) {
        rep_c = k10;
    } else if (k01 >= PAL_SPEC_BASE) {
        rep_c = k01;
    } else if (k11 >= PAL_SPEC_BASE) {
        rep_c = k11;
    } else if (avg_h <= (uint32_t)wl) {
        uint32_t mh = h00;
        rep_c = k00;
        if (h10 < mh) { mh = h10; rep_c = k10; }
        if (h01 < mh) { mh = h01; rep_c = k01; }
        if (h11 < mh) { rep_c = k11; }
    } else {
        uint32_t mh = h00;
        rep_c = k00;
        if (h10 > mh) { mh = h10; rep_c = k10; }
        if (h01 > mh) { mh = h01; rep_c = k01; }
        if (h11 > mh) { rep_c = k11; }
    }

    g_mipmap[((my & VXC_MIP_MASK) << 8) | (mx & VXC_MIP_MASK)] =
        (uint16_t)(avg_h | ((uint32_t)rep_c << 8));
}

static void build_mipmap_full(uint8_t wl)
{
    for (uint32_t my = 0u; my < VXC_MIP_SIZE; my++) {
        for (uint32_t mx = 0u; mx < VXC_MIP_SIZE; mx++) {
            update_mipmap_cell(mx, my, wl);
        }
    }
}

static void build_sky(int mission_id)
{
    ensure_smooth_table();
    const vxc_mission_desc_t *m = &g_missions[mission_id];
    fill_noise_grid(s_cld_g8,   8u, m->seed + 301u);
    fill_noise_grid(s_cld_g16, 16u, m->seed + 353u);
    fill_noise_grid(s_cld_g32, 32u, m->seed + 401u);

    int32_t sun_x = (mission_id == 0) ? 72 :
                    (mission_id == 1) ? 180 :
                    (mission_id == 2) ? 112 : 64;
    int32_t sun_y = (mission_id == 0) ? 48 :
                    (mission_id == 1) ? 86 :
                    (mission_id == 2) ? 62 : 94;

    uint8_t grad_even[VXC_SKY_H];
    uint8_t grad_odd[VXC_SKY_H];
    for (uint32_t row = 0u; row < VXC_SKY_H; row++) {
        uint32_t g0 = (row * 19u) / (VXC_SKY_H - 1u);
        uint32_t g1 = (row * 19u + 32u) / (VXC_SKY_H - 1u);
        if (g0 > 19u) g0 = 19u;
        if (g1 > 19u) g1 = 19u;
        grad_even[row] = (uint8_t)(PAL_SKY_BASE + g0);
        grad_odd[row]  = (uint8_t)(PAL_SKY_BASE + g1);
    }

    for (uint32_t col = 0u; col < VXC_SKY_W; col++) {
        /* Seamless horizontal distance to sun azimuth mod 256 */
        int32_t sdx = (int32_t)col - sun_x;
        if (sdx > 128) sdx -= 256;
        if (sdx < -128) sdx += 256;
        /* Each sky column spans two pixels at all three detail levels. */
        int32_t sdx2 = 4 * sdx * sdx;
        int32_t sun_lit = (128 - vxc_abs32(sdx)) >> 5;
        uint8_t *dst = g_sky + col * VXC_SKY_H;

        for (uint32_t row = 0u; row < VXC_SKY_H; row++) {
            /* Zenith-to-horizon gradient with subtle ordered dithering */
            uint8_t c = ((col ^ row) & 1u) ? grad_odd[row] : grad_even[row];

            /* Soft wispy cloud layers wrapping seamlessly mod 256 */
            if (row < 118u) {
                uint32_t cy = row << 1;
                uint32_t n1 = sample_grid_fast(s_cld_g8,   7u,  8u, col,      cy,      5);
                uint32_t n2 = sample_grid_fast(s_cld_g16, 15u, 16u, col << 1, cy << 1, 5);
                uint32_t n3 = sample_grid_fast(s_cld_g32, 31u, 32u, col << 2, cy << 1, 5);
                uint32_t cloud = ((n1 * 5u + n2 * 3u + n3 * 2u) * 205u) >> 11;

                /* Fade clouds near zenith and just at the horizon */
                int32_t alt_fade = 0;
                if (row < 20u) alt_fade = (int32_t)(20u - row) * 3;
                if (row > 92u) alt_fade = (int32_t)(row - 92u) * 3;
                int32_t density = (int32_t)cloud - 134 - alt_fade;

                if (density > 0) {
                    int32_t lit = (density >> 3) + sun_lit;
                    if (row > 68u) lit -= 1;
                    lit = vxc_clamp32(lit, 0, 7);
                    c = (uint8_t)(68 + lit);
                }
            }

            /* Glowing sun disc & soft atmospheric halo */
            int32_t sdy = (int32_t)row - sun_y;
            int32_t d2 = sdx2 + sdy * sdy;
            if (d2 < 34 * 34) {
                if (d2 < 5 * 5) {
                    c = 253u; /* bright sun core */
                } else if (d2 < 8 * 8) {
                    c = 252u; /* outer sun disc */
                } else if (d2 < 14 * 14) {
                    c = 79u;
                } else if (d2 < 22 * 22) {
                    c = (d2 < 18 * 18 || ((col + row) & 1u)) ? 78u : 77u;
                } else if (d2 < 28 * 28 && ((col + row) & 1u) == 0u) {
                    c = 76u;
                }
            }

            dst[row] = c;
        }
    }
}

void vxc_world_flatten(int32_t cx, int32_t cy, int32_t radius, uint8_t height,
                       uint8_t paint_pad)
{
    uint8_t wl = g_missions[s_active_mission].water_level;
    int32_t outer = radius + 6;

    if (paint_pad) {
        s_pad_cx = cx;
        s_pad_cy = cy;
        s_pad_r = radius;
        s_pad_valid = 1u;
    }

    for (int32_t dy = -outer; dy <= outer; dy++) {
        for (int32_t dx = -outer; dx <= outer; dx++) {
            uint32_t d2 = (uint32_t)(dx * dx + dy * dy);
            int32_t d = (int32_t)vxc_isqrt32(d2);
            if (d > outer) {
                continue;
            }
            uint32_t ux = (uint32_t)(cx + dx) & VXC_MAP_MASK;
            uint32_t uy = (uint32_t)(cy + dy) & VXC_MAP_MASK;
            uint32_t idx = (uy << 9) | ux;
            uint8_t nh = height;

            if (d > radius) {
                uint8_t old_h = (uint8_t)(g_terrain[idx] & 0xFFu);
                int32_t t = ((d - radius) * 256) / (outer - radius);
                nh = (uint8_t)(((int32_t)height * (256 - t) + (int32_t)old_h * t + 128) >> 8);
            }
            g_terrain[idx] = (g_terrain[idx] & 0xFF00u) | nh;
        }
    }

    int32_t shade_r = outer + 2;
    for (int32_t dy = -shade_r; dy <= shade_r; dy++) {
        for (int32_t dx = -shade_r; dx <= shade_r; dx++) {
            uint32_t ux = (uint32_t)(cx + dx) & VXC_MAP_MASK;
            uint32_t uy = (uint32_t)(cy + dy) & VXC_MAP_MASK;
            uint32_t idx = (uy << 9) | ux;
            uint8_t c = shade_cell_color((int32_t)ux, (int32_t)uy, s_active_mission);
            g_terrain[idx] = (uint16_t)((g_terrain[idx] & 0x00FFu) | ((uint32_t)c << 8));
        }
    }

    /* Update affected 2x2 mipmap cells */
    int32_t mrad = (shade_r >> 1) + 2;
    int32_t mcx = (cx & (int32_t)VXC_MAP_MASK) >> 1;
    int32_t mcy = (cy & (int32_t)VXC_MAP_MASK) >> 1;
    for (int32_t dy = -mrad; dy <= mrad; dy++) {
        for (int32_t dx = -mrad; dx <= mrad; dx++) {
            update_mipmap_cell((uint32_t)(mcx + dx) & VXC_MIP_MASK,
                               (uint32_t)(mcy + dy) & VXC_MIP_MASK, wl);
        }
    }
}

static dome_t make_dome(int32_t cx, int32_t cy, int32_t rad, int32_t peak)
{
    dome_t dm;
    dm.cx = cx;
    dm.cy = cy;
    dm.rad = rad;
    dm.r2 = rad * rad;
    dm.peak = peak;
    dm.inv_r2 = (1u << 24) / (uint32_t)dm.r2;
    return dm;
}

void vxc_world_generate(int mission_id)
{
    if (mission_id < 0 || mission_id >= VXC_NUM_MISSIONS) {
        mission_id = 0;
    }
    s_active_mission = mission_id;
    s_pad_valid = 0u;
    ensure_smooth_table();

    const vxc_mission_desc_t *m = &g_missions[mission_id];

    build_palette(mission_id);
    build_fog_lut(m->fog_color_idx);
    build_sky(mission_id);

    /* Precompute octave grids ONCE instead of hashing per cell (50x+ faster!) */
    fill_noise_grid(s_fbm_g4,   4u, m->seed + 11u);
    fill_noise_grid(s_fbm_g8,   8u, m->seed + 23u);
    fill_noise_grid(s_fbm_g16, 16u, m->seed + 37u);
    fill_noise_grid(s_fbm_g32, 32u, m->seed + 53u);
    fill_noise_grid(s_fbm_g64, 64u, m->seed + 71u);

    uint32_t rseed = m->seed + 911u;
    fill_noise_grid(s_rid_g4,   4u, rseed + 101u);
    fill_noise_grid(s_rid_g8,   8u, rseed + 131u);
    fill_noise_grid(s_rid_g16, 16u, rseed + 157u);
    fill_noise_grid(s_rid_g32, 32u, rseed + 191u);

    dome_t domes[6];
    int n_domes = 0;
    if (mission_id == 0) {
        domes[0] = make_dome(256, 256, 118, 128);
        domes[1] = make_dome(124, 148,  96, 148);
        domes[2] = make_dome(388, 140, 102, 162);
        domes[3] = make_dome(132, 382,  92, 136);
        domes[4] = make_dome(396, 376, 106, 152);
        domes[5] = make_dome(256,  86,  68, 108);
        n_domes = 6;
    } else if (mission_id == 3) {
        domes[0] = make_dome(256, 392, 92, 108);
        domes[1] = make_dome( 88, 128, 86, 134);
        domes[2] = make_dome(424, 148, 88, 144);
        domes[3] = make_dome( 92, 384, 78, 122);
        domes[4] = make_dome(428, 392, 82, 128);
        n_domes = 5;
    }

    static uint16_t row_fbm[VXC_MAP_SIZE];
    static uint16_t row_rid[VXC_MAP_SIZE];

    /* Generate procedural heightfield row by row */
    for (uint32_t y = 0u; y < VXC_MAP_SIZE; y++) {
        int32_t iy = (int32_t)y;
        vxc_memset(row_fbm, 0, sizeof(row_fbm));
        vxc_memset(row_rid, 0, sizeof(row_rid));

        accum_octave_row_fbm(row_fbm, s_fbm_g4,   4u, 7, y, 10u);
        accum_octave_row_fbm(row_fbm, s_fbm_g8,   8u, 6, y,  7u);
        accum_octave_row_fbm(row_fbm, s_fbm_g16, 16u, 5, y,  4u);
        accum_octave_row_fbm(row_fbm, s_fbm_g32, 32u, 4, y,  2u);
        accum_octave_row_fbm(row_fbm, s_fbm_g64, 64u, 3, y,  1u);

        accum_octave_row_ridged(row_rid, s_rid_g4,   4u, 7, y, 10u);
        accum_octave_row_ridged(row_rid, s_rid_g8,   8u, 6, y,  6u);
        accum_octave_row_ridged(row_rid, s_rid_g16, 16u, 5, y,  3u);
        accum_octave_row_ridged(row_rid, s_rid_g32, 32u, 4, y,  1u);

        uint16_t *trow = g_terrain + (y << 9);

        /* Precompute per-row dome dy2 and skip inactive domes */
        int32_t dome_dy2[6];
        int32_t dome_act[6];
        for (int k = 0; k < n_domes; k++) {
            int32_t dy = wrap_diff512(iy, domes[k].cy);
            if (vxc_abs32(dy) < domes[k].rad) {
                dome_act[k] = 1;
                dome_dy2[k] = dy * dy;
            } else {
                dome_act[k] = 0;
                dome_dy2[k] = 0;
            }
        }

        if (mission_id == 0) {
            for (uint32_t x = 0u; x < VXC_MAP_SIZE; x++) {
                int32_t ix = (int32_t)x;
                int32_t n = (int32_t)((row_fbm[x] * 171u) >> 12);
                int32_t r = (int32_t)((row_rid[x] * 205u) >> 11);
                int32_t arch = 0;
                for (int k = 0; k < 6; k++) {
                    if (dome_act[k]) arch += dome_bump_row(&domes[k], ix, dome_dy2[k]);
                }
                int32_t h = 18 + (n >> 2) + ((arch * (140 + n)) >> 8);
                if (arch > 60) h += (r - 96) >> 2;
                if (h < 1) h = 1;
                if (h > 250) h = 250;
                trow[x] = (uint16_t)h;
            }
        } else if (mission_id == 1) {
            int32_t trib_x = 168 + ((vxc_sin(iy * 2) * 54) >> 14);
            for (uint32_t x = 0u; x < VXC_MAP_SIZE; x++) {
                int32_t ix = (int32_t)x;
                int32_t n = (int32_t)((row_fbm[x] * 171u) >> 12);
                int32_t r = (int32_t)((row_rid[x] * 205u) >> 11);
                int32_t river_y = 264 + ((vxc_sin(ix * 2) * 86) >> 14) + ((vxc_cos(ix * 4) * 28) >> 14);
                int32_t rdist = vxc_abs32(wrap_diff512(iy, river_y));
                int32_t base = 58 + ((n * 170) >> 8) + ((r - 128) >> 3);

                if (base > 108) {
                    int32_t rel100 = base - 100;
                    int32_t ti = rel100 / 34;
                    int32_t frac = rel100 - ti * 34;
                    int32_t tier = ti * 34 + 100;
                    base = (frac < 10) ? (tier + frac * 3) : (tier + 30);
                }
                if (rdist < 22) {
                    base = 24;
                } else if (rdist < 56) {
                    int32_t t = ((rdist - 22) * 256) / 34;
                    base = (24 * (256 - t) + base * t) >> 8;
                }
                int32_t tdist = vxc_abs32(wrap_diff512(ix, trib_x));
                if (tdist < 14) {
                    if (base > 28) base = 28;
                } else if (tdist < 36) {
                    int32_t t = ((tdist - 14) * 256) / 22;
                    int32_t carved = (28 * (256 - t) + base * t) >> 8;
                    if (carved < base) base = carved;
                }
                if (base < 1) base = 1;
                if (base > 250) base = 250;
                trow[x] = (uint16_t)base;
            }
        } else if (mission_id == 2) {
            int32_t f1_x = 256 + ((vxc_sin(iy * 2) * 68) >> 14);
            for (uint32_t x = 0u; x < VXC_MAP_SIZE; x++) {
                int32_t ix = (int32_t)x;
                int32_t n = (int32_t)((row_fbm[x] * 171u) >> 12);
                int32_t r = (int32_t)((row_rid[x] * 205u) >> 11);
                int32_t d1 = vxc_abs32(wrap_diff512(ix, f1_x));
                int32_t f2_y = 224 + ((vxc_cos(ix * 2) * 72) >> 14);
                int32_t d2 = vxc_abs32(wrap_diff512(iy, f2_y));
                int32_t min_d = (d1 < d2) ? d1 : d2;

                int32_t h = 54 + ((r * 190) >> 8) + ((n - 110) >> 1);
                if (min_d < 26) {
                    h = 26 + (n >> 4);
                } else if (min_d < 64) {
                    int32_t t = ((min_d - 26) * 256) / 38;
                    int32_t s = (t * t) >> 8;
                    h = (28 * (256 - s) + h * s) >> 8;
                }
                if (h < 1) h = 1;
                if (h > 250) h = 250;
                trow[x] = (uint16_t)h;
            }
        } else {
            int32_t cdy = wrap_diff512(iy, 256);
            int32_t cdy2 = cdy * cdy;
            for (uint32_t x = 0u; x < VXC_MAP_SIZE; x++) {
                int32_t ix = (int32_t)x;
                int32_t n = (int32_t)((row_fbm[x] * 171u) >> 12);
                int32_t r = (int32_t)((row_rid[x] * 205u) >> 11);
                int32_t cdx = wrap_diff512(ix, 256);
                int32_t cd2 = cdx * cdx + cdy2;
                int32_t h;

                if (cd2 < 168 * 168) {
                    int32_t dist = (int32_t)vxc_isqrt32((uint32_t)cd2);
                    int32_t ring = 0;
                    int32_t delta = vxc_abs32(dist - 88);
                    if (delta < 76) {
                        int32_t t = 76 - delta;
                        ring = (t * t * 184) / (76 * 76);
                    }
                    if (dist < 52) {
                        h = 68 + (n >> 4);
                    } else {
                        h = 36 + ring + ((n * 76) >> 8) + ((r - 128) >> 3);
                    }
                } else {
                    int32_t outer = 0;
                    for (int k = 0; k < 5; k++) {
                        if (dome_act[k]) outer += dome_bump_row(&domes[k], ix, dome_dy2[k]);
                    }
                    h = 20 + (n >> 2) + ((outer * (150 + n)) >> 8);
                }
                if (h < 1) h = 1;
                if (h > 250) h = 250;
                trow[x] = (uint16_t)h;
            }
        }
    }

    /* Fast full-terrain shading pass (row pointers, zero hash2d calls) */
    const uint8_t wl = m->water_level;
    for (uint32_t y = 0u; y < VXC_MAP_SIZE; y++) {
        const uint16_t *r_prev = g_terrain + (((y - 1u) & VXC_MAP_MASK) << 9);
        uint16_t *r_cur        = g_terrain + (y << 9);
        const uint16_t *r_next = g_terrain + (((y + 1u) & VXC_MAP_MASK) << 9);
        int32_t cdy = wrap_diff512((int32_t)y, 256);
        int32_t cdy2 = cdy * cdy;
        uint32_t jy = (y * 151u) ^ (y >> 3);

        for (uint32_t x = 0u; x < VXC_MAP_SIZE; x++) {
            uint8_t h = (uint8_t)(r_cur[x] & 0xFFu);

            if (mission_id == 3 && h <= 86u) {
                int32_t cdx = wrap_diff512((int32_t)x, 256);
                int32_t cd2 = cdx * cdx + cdy2;
                if (cd2 < 52 * 52) {
                    uint32_t v = fbm512((int32_t)x * 3, (int32_t)y * 3, m->seed + 777u);
                    if (cd2 < 18 * 18 || v > 158u) {
                        uint8_t lc = (v > 186u || cd2 < 10 * 10) ? 251u :
                                     (v > 162u) ? 250u : 249u;
                        r_cur[x] = (uint16_t)(h | ((uint32_t)lc << 8));
                        continue;
                    }
                    if (v > 132u) {
                        r_cur[x] = (uint16_t)(h | (248u << 8));
                        continue;
                    }
                }
            }

            int32_t jitter = (int32_t)(((x * 73u) ^ jy ^ (x >> 2)) & 3u) - 1;
            uint32_t band;
            int32_t shade;

            if (h <= wl) {
                int32_t wave = (vxc_sin((int32_t)x * 13 + (int32_t)y * 9) +
                                vxc_cos((int32_t)x * 7 - (int32_t)y * 15)) >> 12;
                int32_t depth = (int32_t)wl - (int32_t)h;
                if (depth <= 1) {
                    band = 2u;
                    shade = 9 + (wave >> 1) + jitter;
                } else if (depth <= 8) {
                    band = 1u;
                    shade = 10 - (depth >> 1) + (wave >> 2) + jitter;
                } else {
                    band = 0u;
                    shade = 7 + (wave >> 2) + (jitter >> 1);
                }
            } else {
                int32_t h_e = (int32_t)(r_cur[(x + 1u) & VXC_MAP_MASK] & 0xFFu);
                int32_t h_w = (int32_t)(r_cur[(x - 1u) & VXC_MAP_MASK] & 0xFFu);
                int32_t h_s = (int32_t)(r_next[x] & 0xFFu);
                int32_t h_n = (int32_t)(r_prev[x] & 0xFFu);
                int32_t dx_h = h_e - h_w;
                int32_t dy_h = h_s - h_n;
                int32_t slope = dx_h * 2 + dy_h;
                int32_t steep = vxc_abs32(dx_h) + vxc_abs32(dy_h);
                int32_t rel = (int32_t)h - (int32_t)wl;

                if (mission_id == 0) {
                    if (rel <= 6)        band = 3u;
                    else if (rel <= 32)  band = (steep > 16) ? 7u : 4u;
                    else if (rel <= 68)  band = (steep > 14) ? 7u : 5u;
                    else if (rel <= 104) band = (steep > 11) ? 7u : 6u;
                    else if (rel <= 138) band = 8u;
                    else                 band = 9u;
                } else if (mission_id == 1) {
                    int32_t strata = ((int32_t)h >> 3) & 3;
                    if (rel <= 8)        band = 3u;
                    else if (rel <= 34)  band = (strata == 0) ? 4u : 5u;
                    else if (steep > 12) band = (strata & 1) ? 7u : 6u;
                    else if (rel <= 92)  band = 6u + (uint32_t)(strata & 1);
                    else if (rel <= 132) band = 8u;
                    else                 band = 9u;
                } else if (mission_id == 2) {
                    if (rel <= 5)        band = 3u;
                    else if (rel <= 26)  band = (steep > 12) ? 6u : 4u;
                    else if (rel <= 52)  band = (steep > 11) ? 6u : 5u;
                    else if (rel <= 88)  band = (steep > 14) ? 7u : 8u;
                    else if (rel <= 122) band = (steep > 18) ? 7u : 8u;
                    else                 band = 9u;
                } else {
                    if (rel <= 5)        band = 3u;
                    else if (rel <= 32)  band = 4u;
                    else if (rel <= 64)  band = 5u;
                    else if (rel <= 96)  band = (steep > 12) ? 7u : 6u;
                    else if (rel <= 132) band = 8u;
                    else                 band = 9u;
                }
                shade = 8 - (slope >> 1) + jitter;
                if (band >= 8u && rel > 130) shade += 2;
            }

            if (shade < 0) shade = 0;
            else if (shade > 15) shade = 15;
            uint8_t c = (uint8_t)(PAL_TERR_BASE + (band << 4) + (uint32_t)shade);
            r_cur[x] = (uint16_t)(h | ((uint32_t)c << 8));
        }
    }

    /* Flatten and paint friendly base helipad */
    vxc_world_flatten((int32_t)m->base_x, (int32_t)m->base_y, 10, m->base_h, 1u);

    /* Build full 256x256 mipmap */
    build_mipmap_full(m->water_level);
}

uint8_t vxc_terrain_h_fp(int32_t x_fp, int32_t y_fp)
{
    int32_t x0 = (x_fp >> 16) & (int32_t)VXC_MAP_MASK;
    int32_t y0 = (y_fp >> 16) & (int32_t)VXC_MAP_MASK;
    int32_t x1 = (x0 + 1) & (int32_t)VXC_MAP_MASK;
    int32_t y1 = (y0 + 1) & (int32_t)VXC_MAP_MASK;
    uint32_t fx = ((uint32_t)x_fp >> 8) & 255u;
    uint32_t fy = ((uint32_t)y_fp >> 8) & 255u;

    uint32_t h00 = (uint32_t)(g_terrain[((uint32_t)y0 << 9) | (uint32_t)x0] & 0xFFu);
    uint32_t h10 = (uint32_t)(g_terrain[((uint32_t)y0 << 9) | (uint32_t)x1] & 0xFFu);
    uint32_t h01 = (uint32_t)(g_terrain[((uint32_t)y1 << 9) | (uint32_t)x0] & 0xFFu);
    uint32_t h11 = (uint32_t)(g_terrain[((uint32_t)y1 << 9) | (uint32_t)x1] & 0xFFu);

    uint32_t top = h00 * (256u - fx) + h10 * fx;
    uint32_t bot = h01 * (256u - fx) + h11 * fx;
    return (uint8_t)((top * (256u - fy) + bot * fy + 32768u) >> 16);
}

int vxc_world_los(int32_t x0, int32_t y0, int32_t z0,
                  int32_t x1, int32_t y1, int32_t z1)
{
    int32_t dx = wrap_diff512(x1 & (int32_t)VXC_MAP_MASK, x0 & (int32_t)VXC_MAP_MASK);
    int32_t dy = wrap_diff512(y1 & (int32_t)VXC_MAP_MASK, y0 & (int32_t)VXC_MAP_MASK);
    int32_t adx = vxc_abs32(dx);
    int32_t ady = vxc_abs32(dy);
    int32_t maxd = (adx > ady) ? adx : ady;

    if (maxd <= 1) {
        return 1;
    }

    int32_t steps = maxd >> 1;
    if (steps < 4) steps = maxd;
    if (steps > 64) steps = 64;

    int32_t sx = (dx << 16) / steps;
    int32_t sy = (dy << 16) / steps;
    int32_t sz = ((z1 - z0) << 16) / steps;

    int32_t cx = (x0 << 16) + sx;
    int32_t cy = (y0 << 16) + sy;
    int32_t cz = (z0 << 16) + sz;

    for (int32_t i = 1; i < steps; i++) {
        int32_t th = (int32_t)vxc_terrain_h(cx >> 16, cy >> 16);
        if (th > (cz >> 16)) {
            return 0;
        }
        cx += sx;
        cy += sy;
        cz += sz;
    }
    return 1;
}
