/*
 * vxc_audio.c - VoxelCopter procedural SFX mixer & OPL2/OPL3 FM music sequencer.
 *
 * Reuses the external DMA ring protocol from apps/doom/os88snd.c (SPEC.md 141.6):
 *   - Writes PCM through ring_sel using seg_put / seg_rd16 / seg_wr16
 *   - Shadow ring with GUARD_BLOCKS = 3 and 10 s gap hold
 *   - Synthesizes compact 11,025 Hz unsigned 8-bit PCM effects at startup
 *   - Drives a procedural 4-channel tactical FM synth score via vc_musq_t
 *
 * Pure 32-bit integer math, zero floating point, zero libc includes.
 */
#include "vxc_audio.h"
#include "vxc_host.h"
#include "vxc_libc.h"
#include "vxc_sim.h"

/* ------------------------------------------------------------------------- */
/* Ring access through selector (exact protocol from apps/doom/os88snd.c)    */
/* ------------------------------------------------------------------------- */

#if defined(__i386__)
static inline void seg_put(uint16_t sel, uint32_t off, const void *src,
                           uint32_t n)
{
    uint32_t d0, d1, d2;
    __asm__ volatile(
        "pushl %%es\n\t"
        "movw %w6, %%es\n\t"
        "cld\n\t"
        "movl %%ecx, %%eax\n\t"
        "shrl $2, %%ecx\n\t"
        "rep movsl\n\t"
        "movl %%eax, %%ecx\n\t"
        "andl $3, %%ecx\n\t"
        "rep movsb\n\t"
        "popl %%es"
        : "=&S"(d0), "=&D"(d1), "=&c"(d2)
        : "0"(src), "1"(off), "2"(n), "r"((uint32_t)sel)
        : "eax", "memory");
}

static inline uint16_t seg_rd16(uint16_t sel, uint32_t off)
{
    uint32_t v;
    __asm__ volatile(
        "pushl %%es\n\t"
        "movw %w1, %%es\n\t"
        "movzwl %%es:(%2), %0\n\t"
        "popl %%es"
        : "=&r"(v)
        : "r"((uint32_t)sel), "r"(off)
        : "memory");
    return (uint16_t)v;
}

static inline void seg_wr16(uint16_t sel, uint32_t off, uint16_t val)
{
    __asm__ volatile(
        "pushl %%es\n\t"
        "movw %w0, %%es\n\t"
        "movw %w2, %%es:(%1)\n\t"
        "popl %%es"
        :
        : "r"((uint32_t)sel), "r"(off), "r"((uint32_t)val)
        : "memory");
}
#else
static inline void seg_put(uint16_t sel, uint32_t off, const void *src, uint32_t n)
{
    (void)sel; (void)off; (void)src; (void)n;
}
static inline uint16_t seg_rd16(uint16_t sel, uint32_t off)
{
    (void)sel; (void)off;
    return 0;
}
static inline void seg_wr16(uint16_t sel, uint32_t off, uint16_t val)
{
    (void)sel; (void)off; (void)val;
}
#endif

/* ------------------------------------------------------------------------- */
/* Mixer constants & state                                                   */
/* ------------------------------------------------------------------------- */

#define SND_CTL_TOTAL   0u
#define SND_CTL_CONS    2u
#define MIX_CHANNELS    8
#define MIX_CHUNK       512u
#define FRAC_BITS       12
#define SH_N            8192u
#define GUARD_BLOCKS    3u
#define GAP_HOLD        (10u * VC_PIT_HZ)
#define BASE_SFX_RATE   11025u

enum {
    SFX_ROTOR = 0,
    SFX_GUN,
    SFX_ROCKET,
    SFX_HELLFIRE,
    SFX_EXPLODE,
    SFX_LOCK,
    SFX_WINCH,
    SFX_RESCUED,
    SFX_HIT,
    SFX_SAM,
    SFX_VICTORY,
    SFX_MENU,
    SFX_COUNT
};

typedef struct {
    const uint8_t *data;
    uint32_t       len;
    uint32_t       base_step;   /* 20.12 step at stream sample rate */
    uint8_t        loop;
} vxc_sfx_t;

typedef struct {
    const vxc_sfx_t *sd;
    uint32_t start_f;
    uint32_t pos;               /* 20.12 */
    uint32_t step;              /* 20.12 (allows rotor collective pitch mod) */
    uint8_t  vol;               /* 0..127 */
    uint8_t  active;
} vxc_mixch_t;

static vc_sndinfo_t g_si;
static vc_musq_t    g_q __attribute__((aligned(32768)));

static int      g_opened;
static int      g_pcm;
static int      g_in_poll;
static uint16_t g_total;
static uint16_t g_last_cons;
static uint32_t g_cons_time;
static uint32_t g_last_feed;
static uint32_t g_gap;
static uint32_t g_gap_t;
static uint32_t g_blk_counts;
static uint32_t g_rate_k;
static uint32_t g_head_f;

static int32_t  g_shl[SH_N];
static int32_t  g_shr[SH_N];
static uint8_t  g_out[MIX_CHUNK * 4u];
static vxc_mixch_t g_ch[MIX_CHANNELS];
static vxc_sfx_t   g_sfx[SFX_COUNT];

/* Compact synthesized 11,025 Hz unsigned 8-bit PCM buffers */
#define LEN_ROTOR    2400u
#define LEN_GUN       900u
#define LEN_ROCKET   3200u
#define LEN_HELLFIRE 4200u
#define LEN_EXPLODE  7800u
#define LEN_LOCK     1400u
#define LEN_WINCH    1800u
#define LEN_RESCUED  5200u
#define LEN_HIT      2200u
#define LEN_SAM      3600u
#define LEN_VICTORY  8800u
#define LEN_MENU      350u

static uint8_t g_pcm_rotor[LEN_ROTOR];
static uint8_t g_pcm_gun[LEN_GUN];
static uint8_t g_pcm_rocket[LEN_ROCKET];
static uint8_t g_pcm_hellfire[LEN_HELLFIRE];
static uint8_t g_pcm_explode[LEN_EXPLODE];
static uint8_t g_pcm_lock[LEN_LOCK];
static uint8_t g_pcm_winch[LEN_WINCH];
static uint8_t g_pcm_rescued[LEN_RESCUED];
static uint8_t g_pcm_hit[LEN_HIT];
static uint8_t g_pcm_sam[LEN_SAM];
static uint8_t g_pcm_victory[LEN_VICTORY];
static uint8_t g_pcm_menu[LEN_MENU];

/* ------------------------------------------------------------------------- */
/* Procedural PCM synthesizer (pure integer + xorshift noise)                */
/* ------------------------------------------------------------------------- */

static inline uint8_t clamp_u8(int32_t v)
{
    if (v < 0) return 0u;
    if (v > 255) return 255u;
    return (uint8_t)v;
}

static void synth_all_sfx(void)
{
    vxc_rng_t rng;
    vxc_rng_seed(&rng, 0x56434F50u);

    /* 0. Rotor blade-slap loop (2x main blade thump per cycle) */
    int32_t lp = 0;
    for (uint32_t i = 0; i < LEN_ROTOR; i++) {
        uint32_t ph = (i < LEN_ROTOR / 2u) ? i : (i - LEN_ROTOR / 2u);
        int32_t env = (ph < 180u) ? (int32_t)(ph * 120u / 180u)
                    : (ph < 900u) ? (int32_t)((900u - ph) * 120u / 720u) : 8;
        int32_t thump = (vxc_sin((int32_t)((ph * 16u) & 1023u)) * env) >> 14;
        int32_t noise = ((int32_t)(vxc_rng_next(&rng) & 255u) - 128);
        lp = (lp * 7 + noise) >> 3;
        int32_t s = thump + ((lp * env) >> 8);
        g_pcm_rotor[i] = clamp_u8(128 + s);
    }

    /* 1. Vulcan cannon burst (punchy crack + metallic low thump) */
    lp = 0;
    for (uint32_t i = 0; i < LEN_GUN; i++) {
        int32_t env = (int32_t)((LEN_GUN - i) * 120u / LEN_GUN);
        int32_t noise = ((int32_t)(vxc_rng_next(&rng) & 255u) - 128);
        int32_t body = (vxc_sin((int32_t)((i * 22u) & 1023u)) * env) >> 14;
        int32_t s = ((noise * env) >> 7) + (body >> 1);
        g_pcm_gun[i] = clamp_u8(128 + s);
    }

    /* 2. Hydra rocket whoosh (band-shaped decaying noise) */
    lp = 0;
    for (uint32_t i = 0; i < LEN_ROCKET; i++) {
        int32_t att = (i < 220u) ? (int32_t)(i * 128u / 220u) : 128;
        int32_t dec = (int32_t)((LEN_ROCKET - i) * 128u / LEN_ROCKET);
        int32_t env = (att * dec) >> 7;
        int32_t noise = ((int32_t)(vxc_rng_next(&rng) & 255u) - 128);
        lp = (lp * 3 + noise) >> 2;
        g_pcm_rocket[i] = clamp_u8(128 + ((lp * env) >> 7));
    }

    /* 3. Hellfire ignition (deep roar + hiss) */
    lp = 0;
    for (uint32_t i = 0; i < LEN_HELLFIRE; i++) {
        int32_t env = (i < 300u) ? (int32_t)(i * 127u / 300u)
                                 : (int32_t)((LEN_HELLFIRE - i) * 127u / (LEN_HELLFIRE - 300u));
        int32_t noise = ((int32_t)(vxc_rng_next(&rng) & 255u) - 128);
        lp = (lp * 5 + noise) >> 3;
        int32_t sub = (vxc_sin((int32_t)((i * 9u) & 1023u)) * env) >> 14;
        g_pcm_hellfire[i] = clamp_u8(128 + ((lp * env) >> 7) + (sub >> 1));
    }

    /* 4. Explosion boom (deep low-pass decaying rumble + sharp transient) */
    lp = 0;
    for (uint32_t i = 0; i < LEN_EXPLODE; i++) {
        uint32_t rem = LEN_EXPLODE - i;
        int32_t env = (int32_t)((rem * rem) / ((LEN_EXPLODE * LEN_EXPLODE) / 127u + 1u));
        int32_t noise = ((int32_t)(vxc_rng_next(&rng) & 255u) - 128);
        int32_t coef = (i < 600u) ? 2 : 7;
        lp = (lp * coef + noise) / (coef + 1);
        int32_t boom = (vxc_sin((int32_t)((i * 5u + (i >> 5)) & 1023u)) * env) >> 14;
        int32_t s = ((lp * env) >> 6) + boom;
        g_pcm_explode[i] = clamp_u8(128 + s);
    }

    /* 5. Radar lock double-chirp */
    for (uint32_t i = 0; i < LEN_LOCK; i++) {
        int32_t on = (i < 520u) || (i >= 700u && i < 1220u);
        int32_t s = 0;
        if (on) {
            uint32_t f = (i < 600u) ? 92u : 116u;
            s = (vxc_sin((int32_t)((i * f) & 1023u)) * 84) >> 14;
        }
        g_pcm_lock[i] = clamp_u8(128 + s);
    }

    /* 6. Survivor winch ascending chime */
    for (uint32_t i = 0; i < LEN_WINCH; i++) {
        int32_t env = (int32_t)((LEN_WINCH - i) * 90u / LEN_WINCH);
        uint32_t f = (i < 900u) ? 62u : 83u;
        int32_t s = (vxc_sin((int32_t)((i * f) & 1023u)) * env) >> 14;
        g_pcm_winch[i] = clamp_u8(128 + s);
    }

    /* 7. Rescued fanfare (C5-E5-G5-C6 arpeggio) */
    static const uint16_t arp[4] = { 49u, 61u, 73u, 97u };
    for (uint32_t i = 0; i < LEN_RESCUED; i++) {
        uint32_t idx = (i * 4u) / LEN_RESCUED;
        uint32_t local = i - (idx * LEN_RESCUED) / 4u;
        int32_t env = (local < 120u) ? (int32_t)(local * 96u / 120u)
                                     : (int32_t)(96 - (int32_t)(local * 64u / (LEN_RESCUED / 4u)));
        if (env < 0) env = 0;
        int32_t s = (vxc_sin((int32_t)((i * arp[idx]) & 1023u)) * env) >> 14;
        g_pcm_rescued[i] = clamp_u8(128 + s);
    }

    /* 8. Hull hit crunch */
    lp = 0;
    for (uint32_t i = 0; i < LEN_HIT; i++) {
        int32_t env = (int32_t)((LEN_HIT - i) * 124u / LEN_HIT);
        int32_t noise = ((int32_t)(vxc_rng_next(&rng) & 255u) - 128);
        int32_t clang = (vxc_sin((int32_t)((i * 37u) & 1023u)) * env) >> 14;
        int32_t s = ((noise * env) >> 7) + (clang >> 1);
        g_pcm_hit[i] = clamp_u8(128 + s);
    }

    /* 9. SAM launch alarm + hiss */
    lp = 0;
    for (uint32_t i = 0; i < LEN_SAM; i++) {
        int32_t env = (int32_t)((LEN_SAM - i) * 110u / LEN_SAM);
        int32_t noise = ((int32_t)(vxc_rng_next(&rng) & 255u) - 128);
        lp = (lp + noise) >> 1;
        uint32_t f = (i & 256u) ? 140u : 108u;
        int32_t beep = (i < 1200u) ? ((vxc_sin((int32_t)((i * f) & 1023u)) * 60) >> 14) : 0;
        g_pcm_sam[i] = clamp_u8(128 + ((lp * env) >> 8) + beep);
    }

    /* 10. Victory chord (warm D-F#-A-D triad sustain) */
    for (uint32_t i = 0; i < LEN_VICTORY; i++) {
        int32_t env = (i < 400u) ? (int32_t)(i * 96u / 400u)
                                 : (int32_t)((LEN_VICTORY - i) * 96u / (LEN_VICTORY - 400u));
        int32_t w = (vxc_sin((int32_t)((i * 27u) & 1023u)) +
                     vxc_sin((int32_t)((i * 34u) & 1023u)) +
                     vxc_sin((int32_t)((i * 41u) & 1023u)) +
                     vxc_sin((int32_t)((i * 54u) & 1023u))) >> 2;
        g_pcm_victory[i] = clamp_u8(128 + ((w * env) >> 14));
    }

    /* 11. Menu click */
    for (uint32_t i = 0; i < LEN_MENU; i++) {
        int32_t env = (int32_t)((LEN_MENU - i) * 90u / LEN_MENU);
        int32_t s = (vxc_sin((int32_t)((i * 90u) & 1023u)) * env) >> 14;
        g_pcm_menu[i] = clamp_u8(128 + s);
    }

    uint32_t rate = (g_si.rate != 0) ? (uint32_t)g_si.rate : BASE_SFX_RATE;
    uint32_t step = (BASE_SFX_RATE << FRAC_BITS) / rate;

    g_sfx[SFX_ROTOR]    = (vxc_sfx_t){ g_pcm_rotor,    LEN_ROTOR,    step, 1u };
    g_sfx[SFX_GUN]      = (vxc_sfx_t){ g_pcm_gun,      LEN_GUN,      step, 0u };
    g_sfx[SFX_ROCKET]   = (vxc_sfx_t){ g_pcm_rocket,   LEN_ROCKET,   step, 0u };
    g_sfx[SFX_HELLFIRE] = (vxc_sfx_t){ g_pcm_hellfire, LEN_HELLFIRE, step, 0u };
    g_sfx[SFX_EXPLODE]  = (vxc_sfx_t){ g_pcm_explode,  LEN_EXPLODE,  step, 0u };
    g_sfx[SFX_LOCK]     = (vxc_sfx_t){ g_pcm_lock,     LEN_LOCK,     step, 0u };
    g_sfx[SFX_WINCH]    = (vxc_sfx_t){ g_pcm_winch,    LEN_WINCH,    step, 0u };
    g_sfx[SFX_RESCUED]  = (vxc_sfx_t){ g_pcm_rescued,  LEN_RESCUED,  step, 0u };
    g_sfx[SFX_HIT]      = (vxc_sfx_t){ g_pcm_hit,      LEN_HIT,      step, 0u };
    g_sfx[SFX_SAM]      = (vxc_sfx_t){ g_pcm_sam,      LEN_SAM,      step, 0u };
    g_sfx[SFX_VICTORY]  = (vxc_sfx_t){ g_pcm_victory,  LEN_VICTORY,  step, 0u };
    g_sfx[SFX_MENU]     = (vxc_sfx_t){ g_pcm_menu,     LEN_MENU,     step, 0u };
}

/* ------------------------------------------------------------------------- */
/* Procedural OPL2/OPL3 FM music sequencer (vc_musq_t, 750 ms lookahead)     */
/* ------------------------------------------------------------------------- */

#define MUS_LEAD_COUNTS   ((VC_PIT_HZ / 4u) * 3u)
#define MUS_REBASE_COUNTS (VC_PIT_HZ / 20u)
#define MUS_STEP_COUNTS   (VC_PIT_HZ / 8u)   /* 120 BPM 16th-ish pulse (125 ms) */
#define MUS_Q_SPARE       48u

static const uint8_t g_opl_op1[4] = { 0x00, 0x01, 0x02, 0x08 };

/* OPL F-number table for one chromatic octave (C..B, block 3-4) */
static const uint16_t g_opl_fnum[12] = {
    345, 365, 387, 410, 435, 460, 488, 517, 547, 580, 615, 651
};

/* Punchy 16-step tactical D-minor bass ostinato (MIDI note, 0 = rest) */
static const uint8_t g_pat_bass[16] = {
    38, 38, 41, 38,  45, 38, 43, 41,
    38, 38, 41, 38,  48, 45, 43, 40
};

/* Pulsing radar synth arp */
static const uint8_t g_pat_arp[16] = {
    62, 65, 69, 0,   62, 65, 70, 0,
    60, 64, 67, 0,   61, 64, 69, 0
};

/* Brass lead stabs (32 steps = 2 bars) */
static const uint8_t g_pat_lead[32] = {
    62, 0, 0, 62,   65, 0, 69, 0,
    67, 0, 65, 0,   64, 0, 0, 0,
    69, 0, 0, 69,   72, 0, 74, 0,
    70, 0, 69, 0,   65, 0, 64, 0
};

static uint32_t g_mus_wtime;
static uint8_t  g_mus_wflags;
static uint32_t g_mus_next_time;
static uint32_t g_mus_step;
static uint8_t  g_mus_ready;
static uint8_t  g_mus_enabled = 1u;
static uint8_t  g_mus_was_on;

vc_musq_t *vxc_mus_queue(void)
{
    g_q.n = VC_MQ_N;
    return &g_q;
}

static unsigned mq_free(void)
{
    unsigned used = (unsigned)(g_q.head + VC_MQ_N - g_q.tail) % VC_MQ_N;
    return VC_MQ_N - 1u - used;
}

static void opl_w(uint8_t bank, uint8_t reg, uint8_t val)
{
    uint16_t h = g_q.head;
    if (mq_free() == 0) return;
    vc_mqent_t *e = &g_q.e[h];
    e->time = g_mus_wtime;
    e->reg = reg;
    e->val = val;
    e->bank = bank;
    e->flags = g_mus_wflags;
    if (++h == VC_MQ_N) h = 0;
    g_q.head = h;
}

static void mus_setup_voice(uint8_t ch, uint8_t mod_mul, uint8_t car_mul,
                            uint8_t mod_lvl, uint8_t car_lvl,
                            uint8_t mod_ar, uint8_t car_ar,
                            uint8_t mod_sr, uint8_t car_sr,
                            uint8_t fb)
{
    uint8_t m = g_opl_op1[ch];
    uint8_t c = (uint8_t)(m + 3u);
    opl_w(0, (uint8_t)(0x20 + m), mod_mul);
    opl_w(0, (uint8_t)(0x40 + m), mod_lvl);
    opl_w(0, (uint8_t)(0x60 + m), mod_ar);
    opl_w(0, (uint8_t)(0x80 + m), mod_sr);
    opl_w(0, (uint8_t)(0xE0 + m), 0x00);
    opl_w(0, (uint8_t)(0x20 + c), car_mul);
    opl_w(0, (uint8_t)(0x40 + c), car_lvl);
    opl_w(0, (uint8_t)(0x60 + c), car_ar);
    opl_w(0, (uint8_t)(0x80 + c), car_sr);
    opl_w(0, (uint8_t)(0xE0 + c), 0x00);
    opl_w(0, (uint8_t)(0xC0 + ch), fb);
}

static void mus_keyoff(uint8_t ch)
{
    opl_w(0, (uint8_t)(0xB0 + ch), 0x00);
}

static void mus_note_on(uint8_t ch, uint8_t midi_note)
{
    int32_t oct = ((int32_t)midi_note / 12) - 1;
    int32_t semi = (int32_t)midi_note % 12;
    if (oct < 0) oct = 0;
    if (oct > 7) oct = 7;
    uint16_t fnum = g_opl_fnum[semi];
    opl_w(0, (uint8_t)(0xA0 + ch), (uint8_t)(fnum & 0xFFu));
    opl_w(0, (uint8_t)(0xB0 + ch), (uint8_t)(((fnum >> 8) & 0x03u) | ((oct & 7) << 2) | 0x20u));
}

static void mus_silence_all(uint32_t now)
{
    g_q.flush_to = g_q.head;
    g_q.flush_seq = (uint16_t)(g_q.flush_seq + 1u);
    g_mus_wtime = now;
    g_mus_wflags = VC_MQF_NOW;
    for (uint8_t ch = 0; ch < 4u; ch++) mus_keyoff(ch);
    g_mus_wflags = 0;
}

static void mus_init_patches(uint32_t now)
{
    if (!g_si.fm || g_si.fm_chans < 4u) return;
    g_mus_wtime = now;
    g_mus_wflags = VC_MQF_NOW;
    /* Ch 0: Punchy FM bass */
    mus_setup_voice(0, 0x21, 0x01, 0x16, 0x0C, 0xF4, 0xF3, 0x67, 0x56, 0x0A);
    /* Ch 1: Crisp tactical arp */
    mus_setup_voice(1, 0x02, 0x01, 0x24, 0x14, 0xE5, 0xE4, 0x76, 0x66, 0x04);
    /* Ch 2: Brass lead stabs */
    mus_setup_voice(2, 0x21, 0x01, 0x1C, 0x10, 0xD3, 0xC2, 0x45, 0x45, 0x08);
    /* Ch 3: Tight FM percussion pulse */
    mus_setup_voice(3, 0x0F, 0x01, 0x00, 0x18, 0xFF, 0xFA, 0xF8, 0xF8, 0x0E);
    g_mus_wflags = 0;
    g_mus_next_time = now + (VC_PIT_HZ / 100u);
    g_mus_step = 0;
    g_mus_ready = 1u;
    g_mus_was_on = 1u;
}

static void mus_produce(uint32_t now)
{
    if (!g_mus_ready || !g_si.fm) return;
    if (!g_mus_enabled) {
        if (g_mus_was_on) {
            mus_silence_all(now);
            g_mus_was_on = 0;
        }
        return;
    }
    if (!g_mus_was_on) {
        mus_init_patches(now);
    }

    if ((int32_t)(g_mus_next_time - now) < -(int32_t)MUS_REBASE_COUNTS) {
        g_mus_next_time = now;
    }

    while ((int32_t)(g_mus_next_time - (now + MUS_LEAD_COUNTS)) <= 0) {
        if (mq_free() < MUS_Q_SPARE) break;
        g_mus_wtime = g_mus_next_time;
        g_mus_wflags = 0;

        uint32_t s16 = g_mus_step & 15u;
        uint32_t s32 = g_mus_step & 31u;

        /* Bass */
        uint8_t nb = g_pat_bass[s16];
        mus_keyoff(0);
        if (nb) mus_note_on(0, nb);

        /* Arp */
        uint8_t na = g_pat_arp[s16];
        mus_keyoff(1);
        if (na) mus_note_on(1, na);

        /* Lead */
        uint8_t nl = g_pat_lead[s32];
        if (nl) {
            mus_keyoff(2);
            mus_note_on(2, nl);
        } else if ((s32 & 3u) == 2u) {
            mus_keyoff(2);
        }

        /* Percussion tick on beats */
        mus_keyoff(3);
        if ((s16 & 3u) == 0u) mus_note_on(3, 36);      /* kick */
        else if ((s16 & 3u) == 2u) mus_note_on(3, 55); /* hi-hat/snare */

        g_mus_step++;
        g_mus_next_time += MUS_STEP_COUNTS;
    }
}

/* ------------------------------------------------------------------------- */
/* Shadow-ring mixer (protocol matched to apps/doom/os88snd.c)               */
/* ------------------------------------------------------------------------- */

static uint32_t counts_to_frames(uint32_t c)
{
    if (c > VC_PIT_HZ) c = VC_PIT_HZ;
    return ((c >> 6) * g_rate_k) >> 14;
}

static uint32_t ch_overlay(vxc_mixch_t *ch, int sign, uint32_t from, uint32_t to)
{
    int stereo = (g_si.fmt & VC_SND_FMT_STEREO) != 0;
    if ((int32_t)(from - ch->start_f) < 0) from = ch->start_f;
    if ((int32_t)(to - from) <= 0) return ch->pos;
    if ((uint32_t)(to - from) > SH_N) from = to - SH_N;
    const uint8_t *d = ch->sd->data;
    uint32_t step = ch->step;
    uint32_t end = ch->sd->len << FRAC_BITS;
    uint32_t pos = ch->pos;
    int32_t vol = (int32_t)ch->vol * 2;

    for (uint32_t f = from; f != to; f++) {
        if (pos >= end) {
            if (ch->sd->loop && end > 0) {
                while (pos >= end) pos -= end;
            } else {
                break;
            }
        }
        int32_t s = ((int32_t)d[pos >> FRAC_BITS] - 128) * vol;
        uint32_t k = f & (SH_N - 1u);
        if (sign > 0) {
            g_shl[k] += s;
            if (stereo) g_shr[k] += s;
        } else {
            g_shl[k] -= s;
            if (stereo) g_shr[k] -= s;
        }
        pos += step;
    }
    return pos;
}

static void sh_out(uint32_t f, uint32_t n)
{
    int stereo = (g_si.fmt & VC_SND_FMT_STEREO) != 0;
    if (g_si.fmt & VC_SND_FMT_16) {
        int16_t *o = (int16_t *)g_out;
        for (uint32_t i = 0; i < n; i++) {
            uint32_t k = (f + i) & (SH_N - 1u);
            int32_t l = g_shl[k];
            int32_t r = stereo ? g_shr[k] : l;
            if (l > 32767) l = 32767; else if (l < -32768) l = -32768;
            if (r > 32767) r = 32767; else if (r < -32768) r = -32768;
            *o++ = (int16_t)l;
            if (stereo) *o++ = (int16_t)r;
        }
    } else {
        uint8_t *o = g_out;
        for (uint32_t i = 0; i < n; i++) {
            uint32_t k = (f + i) & (SH_N - 1u);
            int32_t l = (g_shl[k] >> 8) + 128;
            if (l > 255) l = 255; else if (l < 0) l = 0;
            *o++ = (uint8_t)l;
            if (stereo) {
                int32_t r = (g_shr[k] >> 8) + 128;
                if (r > 255) r = 255; else if (r < 0) r = 0;
                *o++ = (uint8_t)r;
            }
        }
    }
}

static void sh_rewrite(uint32_t f)
{
    uint16_t rl = g_si.ring_len;
    if ((int32_t)(g_head_f - f) <= 0) return;
    if ((uint32_t)(g_head_f - f) > SH_N) f = g_head_f - SH_N;
    while ((int32_t)(g_head_f - f) > 0) {
        uint32_t n = g_head_f - f;
        if (n > MIX_CHUNK) n = MIX_CHUNK;
        sh_out(f, n);
        uint32_t bytes = n << g_si.frame_shift;
        uint32_t at = (uint16_t)(g_total - ((g_head_f - f) << g_si.frame_shift)) & (rl - 1u);
        uint32_t room = rl - at;
        if (bytes <= room) {
            seg_put(g_si.ring_sel, at, g_out, bytes);
        } else {
            seg_put(g_si.ring_sel, at, g_out, room);
            seg_put(g_si.ring_sel, 0, g_out + room, bytes - room);
        }
        f += n;
    }
}

static uint32_t sh_safe(void)
{
    uint16_t rl = g_si.ring_len;
    uint16_t cons = seg_rd16(g_si.ring_sel, rl + SND_CTL_CONS);
    uint32_t lead_f = (uint16_t)(g_total - cons) >> g_si.frame_shift;
    uint32_t guard = ((uint32_t)g_si.block * GUARD_BLOCKS) >> g_si.frame_shift;
    if (lead_f > SH_N) lead_f = SH_N;
    if (lead_f <= guard) return g_head_f;
    return g_head_f - lead_f + guard;
}

static void mix_frames(uint32_t frames)
{
    int stereo = (g_si.fmt & VC_SND_FMT_STEREO) != 0;
    uint32_t f0 = g_head_f;
    for (uint32_t i = 0; i < frames; i++) {
        uint32_t k = (f0 + i) & (SH_N - 1u);
        g_shl[k] = 0;
        if (stereo) g_shr[k] = 0;
    }
    for (int c = 0; c < MIX_CHANNELS; c++) {
        vxc_mixch_t *ch = &g_ch[c];
        if (!ch->active) continue;
        ch->pos = ch_overlay(ch, 1, f0, f0 + frames);
        if (!ch->sd->loop && ch->pos >= (ch->sd->len << FRAC_BITS))
            ch->active = 0;
    }
    sh_out(f0, frames);
    g_head_f = f0 + frames;
}

static void sfx_feed(uint32_t now)
{
    uint16_t rl = g_si.ring_len;
    uint16_t blk = g_si.block;
    uint16_t cons = seg_rd16(g_si.ring_sel, rl + SND_CTL_CONS);
    uint16_t lead = (uint16_t)(g_total - cons);

    uint32_t dt = now - g_last_feed;
    g_last_feed = now;
    if (dt > VC_PIT_HZ) dt = VC_PIT_HZ;
    if (dt >= g_gap) {
        g_gap = dt;
        g_gap_t = now;
    } else if (now - g_gap_t > GAP_HOLD) {
        g_gap -= g_gap >> 2;
        g_gap_t = now - GAP_HOLD + VC_PIT_HZ / 4u;
    }

    if (cons != g_last_cons) {
        g_last_cons = cons;
        g_cons_time = now;
    } else if (lead >= blk && now - g_cons_time > 4u * g_blk_counts) {
        uint32_t st = os88_hostcall(HC_SND_KICK, g_total, 0, 0);
        g_cons_time = now;
        if (st != VC_SND_ST_PLAYING && st != VC_SND_ST_UNDER) {
            g_pcm = 0;
            return;
        }
    }
    if (lead > rl) return;

    uint32_t target = (counts_to_frames(g_gap + (g_gap >> 1)) << g_si.frame_shift)
                    + (GUARD_BLOCKS + 1u) * blk;
    if (target > (uint32_t)rl - blk) target = (uint32_t)rl - blk;
    if (lead >= target) return;

    uint32_t need = (target - lead) >> g_si.frame_shift;
    while (need) {
        uint32_t frames = need > MIX_CHUNK ? MIX_CHUNK : need;
        uint32_t bytes = frames << g_si.frame_shift;
        mix_frames(frames);
        uint32_t at = g_total & (rl - 1u);
        uint32_t room = rl - at;
        if (bytes <= room) {
            seg_put(g_si.ring_sel, at, g_out, bytes);
        } else {
            seg_put(g_si.ring_sel, at, g_out, room);
            seg_put(g_si.ring_sel, 0, g_out + room, bytes - room);
        }
        g_total = (uint16_t)(g_total + bytes);
        seg_wr16(g_si.ring_sel, rl + SND_CTL_TOTAL, g_total);
        need -= frames;
    }
}

static void start_sfx_on_ch(int ch_idx, int sfx_id, uint8_t vol, uint32_t pitch_mod_pct)
{
    if (!g_pcm || ch_idx < 0 || ch_idx >= MIX_CHANNELS) return;
    if (sfx_id < 0 || sfx_id >= SFX_COUNT) return;
    vxc_mixch_t *ch = &g_ch[ch_idx];
    const vxc_sfx_t *sd = &g_sfx[sfx_id];
    uint32_t safe = sh_safe();

    if (ch->active && !ch->sd->loop && (int32_t)(g_head_f - safe) > 0) {
        uint32_t saved_pos = ch->pos;
        ch->pos = 0;
        if ((int32_t)(safe - ch->start_f) > 0)
            ch->pos = ((safe - ch->start_f) * ch->step);
        ch_overlay(ch, -1, safe, g_head_f);
        ch->pos = saved_pos;
    }

    ch->sd = sd;
    ch->vol = vol;
    ch->step = (sd->base_step * pitch_mod_pct) / 100u;
    ch->start_f = safe;
    ch->pos = 0;
    ch->active = 1u;

    if ((int32_t)(g_head_f - safe) > 0) {
        ch->pos = ch_overlay(ch, 1, safe, g_head_f);
        sh_rewrite(safe);
    }
}

static void trigger_oneshot(int sfx_id, uint8_t vol)
{
    static uint8_t rr = 1u; /* channel 0 reserved for continuous rotor */
    int ch = (int)rr;
    rr++;
    if (rr >= MIX_CHANNELS) rr = 1u;
    start_sfx_on_ch(ch, sfx_id, vol, 100u);
}

/* ------------------------------------------------------------------------- */
/* Public audio API                                                          */
/* ------------------------------------------------------------------------- */

void vxc_audio_open(void)
{
    char line[96];
    if (g_opened) return;
    g_opened = 1;

    vxc_memset(&g_si, 0, sizeof(g_si));
    vxc_memset(g_ch, 0, sizeof(g_ch));
    vxc_memset(g_shl, 0, sizeof(g_shl));
    vxc_memset(g_shr, 0, sizeof(g_shr));

    g_si.musq = (uint32_t)(uintptr_t)vxc_mus_queue();
    os88_hostcall(HC_SND_OPEN, (uint32_t)(uintptr_t)&g_si, 0, 0);

    synth_all_sfx();

    uint32_t now = os88_hostcall(HC_AUDIO_POLL, 0, 0, 0);
    if (g_si.pcm && g_si.rate != 0) {
        g_pcm = 1;
        g_total = g_si.total0;
        g_last_cons = 0;
        g_rate_k = ((uint32_t)g_si.rate << 14) / (VC_PIT_HZ >> 6);
        g_blk_counts = ((uint32_t)(g_si.block >> g_si.frame_shift) * VC_PIT_HZ) / g_si.rate;
        g_cons_time = now;
        g_last_feed = now;
        g_gap = 0;
        g_gap_t = now;
        g_head_f = 0;

        /* Start quiet rotor loop on channel 0 */
        start_sfx_on_ch(0, SFX_ROTOR, 34u, 96u);
    }

    if (g_si.fm) {
        mus_init_patches(now);
    }

    vxc_snprintf(line, sizeof(line), "vxc: sfx %s%s %u blk %u / mus %s %u\n",
                 !g_si.pcm ? "none" : ((g_si.fmt & VC_SND_FMT_16) ? "16-bit" : "8-bit"),
                 !g_si.pcm ? "" : ((g_si.fmt & VC_SND_FMT_STEREO) ? " stereo" : " mono"),
                 (unsigned)g_si.rate, (unsigned)g_si.block,
                 g_si.fm == VC_SND_OPL3 ? "OPL3" : (g_si.fm == VC_SND_OPL2 ? "OPL2" : "none"),
                 (unsigned)g_si.fm_chans);
    vxc_log(line);
}

void vxc_audio_close(void)
{
    if (!g_opened) return;
    if (g_si.fm) {
        uint32_t now = os88_hostcall(HC_AUDIO_POLL, 0, 0, 0);
        mus_silence_all(now);
    }
    g_pcm = 0;
    g_si.pcm = 0;
    g_si.fm = 0;
    g_mus_ready = 0;
    g_opened = 0;
    os88_hostcall(HC_SND_CLOSE, 0, 0, 0);
}

void vxc_audio_poll(void)
{
    if (!g_opened || g_in_poll) return;
    if (!g_pcm && !g_si.fm) return;
    g_in_poll = 1;
    uint32_t now = os88_hostcall(HC_AUDIO_POLL, 0, 0, 0);
    if (g_si.fm) mus_produce(now);
    if (g_pcm) sfx_feed(now);
    g_in_poll = 0;
}

void vxc_audio_trigger_events(uint16_t ev_mask, uint8_t collective,
                              uint8_t music_on)
{
    g_mus_enabled = music_on ? 1u : 0u;

    /* Modulate continuous rotor pitch/volume subtly with collective */
        if (g_pcm && g_ch[0].active) {
            uint32_t pct = 88u + (((uint32_t)collective * 28u) / 100u);
            g_ch[0].step = (g_sfx[SFX_ROTOR].base_step * pct) / 100u;
            g_ch[0].vol = (uint8_t)(24u + (((uint32_t)collective * 22u) / 100u));
        }

    if (ev_mask & SFX_EV_GUN)      trigger_oneshot(SFX_GUN,      72u);
    if (ev_mask & SFX_EV_ROCKET)   trigger_oneshot(SFX_ROCKET,   88u);
    if (ev_mask & SFX_EV_HELLFIRE) trigger_oneshot(SFX_HELLFIRE, 96u);
    if (ev_mask & SFX_EV_EXPLODE)  trigger_oneshot(SFX_EXPLODE,  112u);
    if (ev_mask & SFX_EV_LOCK)     trigger_oneshot(SFX_LOCK,     58u);
    if (ev_mask & SFX_EV_WINCH)    trigger_oneshot(SFX_WINCH,    66u);
    if (ev_mask & SFX_EV_RESCUED)  trigger_oneshot(SFX_RESCUED,  86u);
    if (ev_mask & SFX_EV_HIT)      trigger_oneshot(SFX_HIT,      92u);
    if (ev_mask & SFX_EV_SAM)      trigger_oneshot(SFX_SAM,      84u);
    if (ev_mask & SFX_EV_VICTORY)  trigger_oneshot(SFX_VICTORY,  94u);
    if (ev_mask & SFX_EV_MENU)     trigger_oneshot(SFX_MENU,     52u);
}

const vc_sndinfo_t *vxc_snd_info(void)
{
    return &g_si;
}
