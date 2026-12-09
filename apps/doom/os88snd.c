/*
 * os88snd.c - DOOM's sound effects through SOUND.DRV's stream (SPEC.md 141.6)
 *
 * DG_sound_module for i_sound.c (-DFEATURE_SOUND): an eight-channel mixer
 * writing an EXTERNAL ring (SPEC.md 34.5.3) that the host claimed and opened
 * in HC_SND_OPEN. The ring is written through its own selector, the total
 * last; nothing is copied by a hostcall. os88_audio_poll() is the one place
 * the ring is fed and the music queue filled, and it is called from
 * DG_SleepMs, from Update once a frame, and from inside the renderer
 * (141.6.4).
 */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>

#include "doomtype.h"
#include "i_sound.h"
#include "w_wad.h"
#include "z_zone.h"

#include "os88doom.h"

/* i_sound.c's FEATURE_SOUND half reads these (the SDL backend's knobs) */
int   use_libsamplerate = 0;
float libsamplerate_scale = 0.65f;

void I_InitTimidityConfig(void) {}

/* --- the ring, through its selector --------------------------------------- */

static inline void seg_put(uint16_t sel, uint32_t off, const void *src,
                           uint32_t n)
{
    uint32_t d0, d1, d2;
    __asm__ volatile(
        "pushl %%es\n\t"
        "movw %w6, %%es\n\t"
        "cld\n\t"
        "rep movsb\n\t"
        "popl %%es"
        : "=&S"(d0), "=&D"(d1), "=&c"(d2)
        : "0"(src), "1"(off), "2"(n), "r"((uint32_t)sel)
        : "memory");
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

/* --- state ------------------------------------------------------------------ */

#define SND_CTL_TOTAL   0u      /* SND_EXT_TOTAL, after the ring */
#define SND_CTL_CONS    2u      /* SND_EXT_CONS */
#define MIX_CHANNELS    16      /* s_sound asks for snd_channels (8) */
#define MIX_CHUNK       512     /* frames mixed at a time */
#define FRAC_BITS       12      /* sample position: 20.12 */

static os88_sndinfo_t g_si;
static int      g_opened;       /* HC_SND_OPEN has run */
static int      g_pcm;          /* the stream is live */
static uint16_t g_total;        /* bytes fed, free-running */
static uint16_t g_last_cons;
static uint32_t g_cons_time;    /* when the consumed count last moved */
static uint32_t g_last_feed;    /* when the ring was last fed */
static uint32_t g_gap;          /* longest recent gap between feeds, counts */
static uint32_t g_gap_t;        /* when g_gap was last raised or decayed */
static uint32_t g_blk_counts;   /* one block of sound, in pit counts */
static uint32_t g_rate_k;       /* frames = ((counts >> 6) * k) >> 14 */
static int      g_in_poll;

typedef struct {
    const uint8_t *data;        /* unsigned 8-bit samples */
    uint32_t len;               /* samples */
    uint32_t step;              /* 20.12 per output frame */
} sfxdata_t;

typedef struct {
    const sfxdata_t *sd;
    uint32_t start_f;           /* the frame its sample 0 is mixed at */
    uint32_t pos;               /* 20.12, at the ring's head */
    uint8_t  lv, rv, mv;        /* volume indices 0..127 */
    uint8_t  active;
} mixchan_t;

static mixchan_t g_ch[MIX_CHANNELS];

/* voltab[v][s] = (s - 128) * v * 2: a sample's share at volume v, so the
 * mixer adds and never multiplies (141.6.2). 64KB, built once */
static int16_t g_voltab[128][256];
static uint8_t g_out[MIX_CHUNK * 4];

/* THE SHADOW (141.6.2): every frame the ring holds, unclipped, at
 * frame & (SH_N - 1). 8,192 frames is the whole ring in all three formats,
 * so a sound started or stopped is added to or taken out of the part the
 * card has not played yet exactly, and that part written again */
#define SH_N 8192u
static int32_t g_shl[SH_N], g_shr[SH_N];
static uint32_t g_head_f;       /* frames written, free-running */
#define GUARD_BLOCKS 3u         /* a rewrite starts this far past consumed */
#define GAP_HOLD (10u * OS88_PIT_HZ)

static void build_voltab(void)
{
    for (int v = 0; v < 128; v++)
        for (int s = 0; s < 256; s++)
            g_voltab[v][s] = (int16_t)((s - 128) * v * 2);
}

static uint32_t counts_to_frames(uint32_t c)
{
    if (c > OS88_PIT_HZ) c = OS88_PIT_HZ;
    return ((c >> 6) * g_rate_k) >> 14;
}

/* --- the open, shared with the music module -------------------------------- */

int os88_snd_open(void)
{
    char line[96];
    if (g_opened) return 1;
    g_opened = 1;
    memset(&g_si, 0, sizeof(g_si));
    g_si.musq = (uint32_t)(uintptr_t)os88_mus_queue();
    os88_hostcall(HC_SND_OPEN, (uint32_t)(uintptr_t)&g_si, 0, 0);

    if (g_si.pcm) {
        g_pcm = 1;
        g_total = g_si.total0;
        g_last_cons = 0;
        g_rate_k = ((uint32_t)g_si.rate << 14) / (OS88_PIT_HZ >> 6);
        g_blk_counts = (uint32_t)(g_si.block >> g_si.frame_shift) * OS88_PIT_HZ
                       / g_si.rate;
        build_voltab();
        uint32_t now = os88_hostcall(HC_AUDIO_POLL, 0, 0, 0);
        g_cons_time = now;
        g_last_feed = now;
        g_gap = 0;
    }
    snprintf(line, sizeof(line), "os88snd: sfx %s%s %u blk %u / mus %s %u\n",
             !g_si.pcm ? "none" :
             (g_si.fmt & OS88_SND_FMT_16) ? "16-bit" : "8-bit",
             !g_si.pcm ? "" :
             (g_si.fmt & OS88_SND_FMT_STEREO) ? " stereo" : " mono",
             (unsigned)g_si.rate, (unsigned)g_si.block,
             g_si.fm == OS88_SND_OPL3 ? "OPL3" :
             g_si.fm == OS88_SND_OPL2 ? "OPL2" : "none",
             (unsigned)g_si.fm_chans);
    os88_log(line);
    return 1;
}

const os88_sndinfo_t *os88_snd_info(void)
{
    return &g_si;
}

void os88_snd_close(void)
{
    if (!g_opened) return;
    g_pcm = 0;
    g_si.pcm = 0;
    g_si.fm = 0;
    os88_hostcall(HC_SND_CLOSE, 0, 0, 0);
}

/* --- the mixer --------------------------------------------------------------- */

/* one channel's samples added (sign 1) to or taken (-1) out of the shadow
 * over frames [from, to); answers its position at `to` */
static uint32_t ch_overlay(const mixchan_t *ch, int sign, uint32_t from,
                           uint32_t to)
{
    int stereo = (g_si.fmt & OS88_SND_FMT_STEREO) != 0;
    if ((int32_t)(from - ch->start_f) < 0) from = ch->start_f;
    const uint8_t *d = ch->sd->data;
    uint32_t step = ch->sd->step, end = ch->sd->len << FRAC_BITS;
    uint32_t pos = (from - ch->start_f) * step;
    const int16_t *tl = g_voltab[stereo ? ch->lv : ch->mv];
    const int16_t *tr = g_voltab[ch->rv];
    for (uint32_t f = from; f != to && pos < end; f++, pos += step) {
        uint8_t smp = d[pos >> FRAC_BITS];
        uint32_t k = f & (SH_N - 1u);
        if (sign > 0) {
            g_shl[k] += tl[smp];
            if (stereo) g_shr[k] += tr[smp];
        } else {
            g_shl[k] -= tl[smp];
            if (stereo) g_shr[k] -= tr[smp];
        }
    }
    return pos;
}

/* shadow frames [f, f + n) clipped into g_out in the stream's format */
static void sh_out(uint32_t f, uint32_t n)
{
    int stereo = (g_si.fmt & OS88_SND_FMT_STEREO) != 0;
    if (g_si.fmt & OS88_SND_FMT_16) {
        int16_t *o = (int16_t *)g_out;
        for (uint32_t i = 0; i < n; i++) {
            uint32_t k = (f + i) & (SH_N - 1u);
            int32_t l = g_shl[k], r = stereo ? g_shr[k] : l;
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

/* frames [f, head) written to the ring again from the shadow. The ring byte
 * of frame f is g_total less (head - f) frames */
static void sh_rewrite(uint32_t f)
{
    uint16_t rl = g_si.ring_len;
    while (f != g_head_f) {
        uint32_t n = g_head_f - f;
        if (n > MIX_CHUNK) n = MIX_CHUNK;
        sh_out(f, n);
        uint32_t bytes = n << g_si.frame_shift;
        uint32_t at = (uint16_t)(g_total - ((g_head_f - f) << g_si.frame_shift))
                      & (rl - 1u);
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

/* the first frame the card has certainly not read yet: consumed, plus
 * GUARD_BLOCKS - the 8237 is somewhere in the block after consumed, and the
 * block IRQ that moves consumed may be pending. Never past the head */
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

/* frames [head, head + n) mixed into the shadow and g_out; head advanced */
static void mix_frames(uint32_t frames)
{
    int stereo = (g_si.fmt & OS88_SND_FMT_STEREO) != 0;
    uint32_t f0 = g_head_f;
    for (uint32_t i = 0; i < frames; i++) {
        uint32_t k = (f0 + i) & (SH_N - 1u);
        g_shl[k] = 0;
        if (stereo) g_shr[k] = 0;
    }
    for (int c = 0; c < MIX_CHANNELS; c++) {
        mixchan_t *ch = &g_ch[c];
        if (!ch->active) continue;
        ch->pos = ch_overlay(ch, 1, f0, f0 + frames);
        if (ch->pos >= ch->sd->len << FRAC_BITS) ch->active = 0;
    }
    sh_out(f0, frames);
    g_head_f = f0 + frames;
}

/* the ring topped up to the lead past what the card has consumed, the total
 * written after each piece; an underrun resumed (141.6.2) */
static void sfx_feed(uint32_t now)
{
    uint16_t rl = g_si.ring_len, blk = g_si.block;
    uint16_t cons = seg_rd16(g_si.ring_sel, rl + SND_CTL_CONS);
    uint16_t lead = (uint16_t)(g_total - cons);

    uint32_t dt = now - g_last_feed;
    g_last_feed = now;
    if (dt > OS88_PIT_HZ) dt = OS88_PIT_HZ;
    /* The lead covers half again the worst gap between two feeds, HELD for
     * 10 s and then decayed by a quarter every 250 ms. A per-feed decay
     * collapsed it: TryRunTics' wait feeds about every millisecond, so one
     * game tic of 150 ms later found two blocks queued and the card halted
     * (SPEC.md 141.6.2). A long lead costs no latency: a sound starts in the
     * shadow GUARD_BLOCKS past consumed, not at the head */
    if (dt >= g_gap) {
        g_gap = dt;
        g_gap_t = now;
    } else if (now - g_gap_t > GAP_HOLD) {
        g_gap -= g_gap >> 2;
        g_gap_t = now - GAP_HOLD + OS88_PIT_HZ / 4u;
    }

    if (cons != g_last_cons) {
        g_last_cons = cons;
        g_cons_time = now;
    } else if (lead >= blk && now - g_cons_time > 4u * g_blk_counts) {
        uint32_t st = os88_hostcall(HC_SND_KICK, g_total, 0, 0);
        g_cons_time = now;
        if (st != OS88_SND_ST_PLAYING && st != OS88_SND_ST_UNDER) {
            g_pcm = 0;                  /* ended or gone: effects off */
            return;
        }
    }
    if (lead > rl) return;              /* behind the count: mix nothing */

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

/* --- the poll (141.6.4) ------------------------------------------------------- */

void os88_audio_poll(void)
{
    if (!g_opened || g_in_poll) return;
    if (!g_pcm && !g_si.fm) return;
    g_in_poll = 1;
    uint32_t now = os88_hostcall(HC_AUDIO_POLL, 0, 0, 0);
    if (g_si.fm)
        os88_mus_produce(now);
    if (g_pcm)
        sfx_feed(now);
    g_in_poll = 0;
}

/* the renderer's polls: counting wrappers around colfunc and spanfunc */
extern void (*colfunc)(void);
extern void (*basecolfunc)(void);
extern void (*spanfunc)(void);
static void (*g_orig_col)(void);
static void (*g_orig_span)(void);
static unsigned g_draw_ctr;
#define POLL_EVERY 96

static void wrap_col(void)
{
    g_orig_col();
    if (++g_draw_ctr >= POLL_EVERY) {
        g_draw_ctr = 0;
        os88_audio_poll();
    }
}

static void wrap_span(void)
{
    g_orig_span();
    if (++g_draw_ctr >= POLL_EVERY) {
        g_draw_ctr = 0;
        os88_audio_poll();
    }
}

static void hook_renderer(void)
{
    if (basecolfunc && basecolfunc != wrap_col) {
        void (*o)(void) = basecolfunc;
        g_orig_col = o;
        basecolfunc = wrap_col;
        if (colfunc == o) colfunc = wrap_col;
    }
    if (spanfunc && spanfunc != wrap_span) {
        g_orig_span = spanfunc;
        spanfunc = wrap_span;
    }
}

/* --- DG_sound_module ---------------------------------------------------------- */

static boolean g_sfx_prefix;

static boolean snd_init(boolean use_sfx_prefix)
{
    g_sfx_prefix = use_sfx_prefix;
    os88_snd_open();
    return g_pcm ? true : false;
}

static void snd_shutdown(void)
{
    os88_snd_close();
}

static int snd_lumpnum(sfxinfo_t *sfx)
{
    char name[9];
    if (sfx->link) sfx = sfx->link;
    if (g_sfx_prefix)
        snprintf(name, sizeof(name), "ds%s", sfx->name);
    else
        snprintf(name, sizeof(name), "%s", sfx->name);
    return W_CheckNumForName(name);
}

static void snd_update(void)
{
    hook_renderer();
    os88_audio_poll();
}

static void set_params(mixchan_t *ch, int vol, int sep)
{
    if (vol < 0) vol = 0;
    if (vol > 127) vol = 127;
    if (sep < 0) sep = 0;
    if (sep > 254) sep = 254;
    int l = ((254 - sep) * vol) / 127;
    int r = (sep * vol) / 127;
    ch->lv = (uint8_t)(l > 127 ? 127 : l);
    ch->rv = (uint8_t)(r > 127 ? 127 : r);
    ch->mv = (uint8_t)vol;
}

static void snd_params(int channel, int vol, int sep)
{
    if (channel < 0 || channel >= MIX_CHANNELS) return;
    set_params(&g_ch[channel], vol, sep);
}

/* a DMX sound lump: format 3, rate, length, then the samples with 16 bytes
 * of padding at each end */
static const sfxdata_t *sfx_load(sfxinfo_t *sfx)
{
    if (sfx->driver_data) return (const sfxdata_t *)sfx->driver_data;
    int lump = sfx->lumpnum;
    if (lump < 0) return NULL;
    int lumplen = W_LumpLength(lump);
    if (lumplen < 8) return NULL;
    const uint8_t *p = W_CacheLumpNum(lump, PU_STATIC);
    unsigned fmtw = p[0] | (p[1] << 8);
    unsigned rate = p[2] | (p[3] << 8);
    uint32_t len = p[4] | (p[5] << 8) | ((uint32_t)p[6] << 16) |
                   ((uint32_t)p[7] << 24);
    if (fmtw != 3 || rate == 0 || len > (uint32_t)lumplen - 8) return NULL;
    const uint8_t *data = p + 8;
    if (len > 48) {
        data += 16;
        len -= 32;
    }
    sfxdata_t *sd = Z_Malloc(sizeof(*sd), PU_STATIC, 0);
    sd->data = data;
    sd->len = len;
    sd->step = ((uint32_t)rate << FRAC_BITS) / g_si.rate;
    sfx->driver_data = sd;
    return sd;
}

/* a channel's part of the frames the card has not read yet taken out of
 * the shadow, and those frames written again (141.6.2) */
static void ch_cut(mixchan_t *ch)
{
    if (!ch->active) return;
    ch->active = 0;
    uint32_t from = sh_safe();
    if (from == g_head_f) return;
    ch_overlay(ch, -1, from, g_head_f);
    if ((int32_t)(from - ch->start_f) < 0) from = ch->start_f;
    if ((int32_t)(g_head_f - from) > 0) sh_rewrite(from);
}

/* a sound starts GUARD_BLOCKS past consumed: added to the frames already
 * queued from there, which are written again, and mixed on from the head */
static int snd_start(sfxinfo_t *sfx, int channel, int vol, int sep)
{
    if (!g_pcm || channel < 0 || channel >= MIX_CHANNELS) return -1;
    const sfxdata_t *sd = sfx_load(sfx);
    if (!sd) return -1;
    mixchan_t *ch = &g_ch[channel];
    ch_cut(ch);
    ch->sd = sd;
    set_params(ch, vol, sep);
    ch->start_f = sh_safe();
    ch->pos = 0;
    if (ch->start_f != g_head_f) {
        ch->pos = ch_overlay(ch, 1, ch->start_f, g_head_f);
        sh_rewrite(ch->start_f);
    }
    ch->active = ch->pos < (sd->len << FRAC_BITS);
    return channel;
}

static void snd_stop(int channel)
{
    if (channel >= 0 && channel < MIX_CHANNELS)
        ch_cut(&g_ch[channel]);
}

static boolean snd_playing(int channel)
{
    if (channel < 0 || channel >= MIX_CHANNELS) return false;
    return g_ch[channel].active ? true : false;
}

static void snd_cache(sfxinfo_t *sounds, int num_sounds)
{
    (void)sounds;
    (void)num_sounds;               /* loaded at first play */
}

static snddevice_t g_sfx_devices[] = {
    SNDDEVICE_SB, SNDDEVICE_PAS, SNDDEVICE_GUS,
    SNDDEVICE_WAVEBLASTER, SNDDEVICE_SOUNDCANVAS, SNDDEVICE_AWE32,
};

sound_module_t DG_sound_module = {
    g_sfx_devices,
    (int)(sizeof(g_sfx_devices) / sizeof(g_sfx_devices[0])),
    snd_init,
    snd_shutdown,
    snd_lumpnum,
    snd_update,
    snd_params,
    snd_start,
    snd_stop,
    snd_playing,
    snd_cache,
};
