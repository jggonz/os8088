/*
 * os88snd.c - Duke Nukem 3D Apogee FX_* sound mixer for os8088 (SPEC.md 144.4)
 *
 * Implements the Build / Apogee MultiVoc API (fx_man.h) over SOUND.DRV's
 * external DMA ring (HC_SND_OPEN / HC_SND_CLOSE / HC_AUDIO_POLL / HC_SND_KICK),
 * matching DOOM's pure-integer shadow-mix ring architecture (SPEC.md 141.6.2).
 *
 * Zero floating point. Supports VOC (blocks 0,1,2,3,4,5,6,7,8,9), WAV
 * (8-bit unsigned / 16-bit signed mono), and raw PCM, pitch shifting via
 * PITCH_GetScale(), 3D angle/distance panning, voice priority stealing,
 * and FX_SetCallBack notifications for sounds.c cache locking.
 */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>

#include "fx_man.h"
#include "pitch.h"
#include "sndcards.h"

#include "os88duke.h"

extern short globalskillsound;
extern void os88_duke_yield(void);

/* --- external DMA ring access via its own LDT selector --------------------- */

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

/* --- mixer & stream state -------------------------------------------------- */

#define SND_CTL_TOTAL   0u
#define SND_CTL_CONS    2u
#define MIX_CHANNELS    16
#define MIX_CHUNK       512
#define FRAC_BITS       12
#define SH_N            8192u
#define GUARD_BLOCKS    3u
#define GAP_HOLD        (10u * OS88_PIT_HZ)

static os88_sndinfo_t g_si;
static int      g_opened;
static int      g_pcm;
static int      g_installed;
static uint16_t g_total;
static uint16_t g_last_cons;
static uint32_t g_cons_time;
static uint32_t g_last_feed;
static uint32_t g_gap;
static uint32_t g_gap_t;
static uint32_t g_blk_counts;
static uint32_t g_rate_k;
static int      g_in_poll;

static int      g_master_vol = 255;     /* 0..255 */
static int      g_rev_stereo = 0;
static int      g_reverb = 0;
static int      g_reverb_delay = 256;
static void   (*g_callback)(int32_t) = NULL;

typedef struct {
    int32_t        handle;              /* >= 1 when allocated, 0 when free */
    uint32_t       callbackval;
    int            priority;
    uint8_t        active;
    uint8_t        is_16;               /* 0 = 8-bit unsigned, 1 = 16-bit signed */
    uint8_t        loop_flag;           /* 1 = loop forever until EndLooping/Stop */
    uint8_t        finished_cb;         /* pending callback queued from mix_frames */
    uint16_t       voc_loop_count;      /* 0..0xFFFE remaining, 0xFFFF infinite */
    uint8_t        lv_raw, rv_raw, mv_raw; /* 0..255 unscaled by master_vol */
    uint8_t        lv, rv, mv;          /* 0..127 scaled by master_vol */
    uint32_t       src_rate;
    int            pitchoffset;
    uint32_t       step;                /* 20.12 fixed point */
    const uint8_t *file_ptr;            /* original VOC/WAV/raw pointer */
    const uint8_t *data;                /* current PCM block base */
    uint32_t       len;                 /* current PCM block length in samples */
    const uint8_t *next_blk;            /* next VOC block pointer (NULL if WAV/raw) */
    const uint8_t *loop_blk;            /* VOC block 6 loop target or loopstart */
    uint32_t       loop_off_smp;        /* WAV/raw loop start in samples */
    uint32_t       loop_end_smp;        /* WAV/raw loop end in samples */
    uint32_t       start_f;             /* frame at which pos == 0 */
    uint32_t       pos;                 /* 20.12 sample position at g_head_f */
    uint32_t       age;
} mixchan_t;

static mixchan_t g_ch[MIX_CHANNELS];
static int32_t   g_next_handle = 1;
static uint32_t  g_voice_age = 1;

static int16_t   g_voltab[128][256];
static uint8_t   g_out[MIX_CHUNK * 4];
static int32_t   g_shl[SH_N], g_shr[SH_N];
static uint32_t  g_head_f;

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

/* --- shared host audio open / close (used by both FX and MUSIC) ------------ */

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
    g_opened = 0;
    g_pcm = 0;
    g_si.pcm = 0;
    g_si.fm = 0;
    os88_hostcall(HC_SND_CLOSE, 0, 0, 0);
}

/* --- helpers --------------------------------------------------------------- */

static uint32_t calc_step(uint32_t src_rate, int pitchoffset)
{
    if (!g_si.rate || !src_rate) return (1u << FRAC_BITS);
    uint32_t scale = PITCH_GetScale(pitchoffset);
    if (scale < 0x1000u) scale = 0x1000u;
    if (scale > 0x80000u) scale = 0x80000u;
    /* 16.16 scale -> 20.12 step without 64-bit div */
    uint32_t step = ((src_rate * (scale >> 6)) << 2) / g_si.rate;
    return step ? step : 1u;
}

static uint8_t scale_vol(uint8_t raw)
{
    uint32_t v = ((uint32_t)raw * (uint32_t)g_master_vol) / 510u;
    return (uint8_t)(v > 127u ? 127u : v);
}

static void apply_volumes(mixchan_t *ch)
{
    int l = ch->lv_raw;
    int r = ch->rv_raw;
    int m = ch->mv_raw;
    if ((g_si.fmt & OS88_SND_FMT_STEREO) == 0) {
        l = m;
        r = m;
    } else if (g_rev_stereo) {
        int t = l;
        l = r;
        r = t;
    }
    ch->lv = scale_vol((uint8_t)(l < 0 ? 0 : (l > 255 ? 255 : l)));
    ch->rv = scale_vol((uint8_t)(r < 0 ? 0 : (r > 255 ? 255 : r)));
    ch->mv = scale_vol((uint8_t)(m < 0 ? 0 : (m > 255 ? 255 : m)));
}

static void pan3d_calc(int angle, int distance, int *vol, int *left, int *right)
{
    if (distance < 0) {
        distance = -distance;
        angle += 16;
    }
    if (distance > 255) distance = 255;
    int level = 255 - distance;
    int a = angle & 31;
    int l, r;
    if (a < 8) {
        l = level - (level * a) / 8;
        r = level;
    } else if (a < 16) {
        l = level - (level * (16 - a)) / 8;
        r = level;
    } else if (a < 24) {
        l = level;
        r = level - (level * (a - 16)) / 8;
    } else {
        l = level;
        r = level - (level * (32 - a)) / 8;
    }
    *vol = level;
    *left = l;
    *right = r;
}

/* Parse next playable PCM block from ch->next_blk (VOC format).
 * Returns 1 if a block was loaded into ch->data/len/src_rate/is_16, 0 at end. */
static int voc_next_block(mixchan_t *ch)
{
    const uint8_t *p = ch->next_blk;
    uint8_t last_type = 0;
    uint16_t ext_tc = 0;
    uint8_t pack = 0;
    uint8_t voice_mode = 0;
    int wrapped = 0;            /* jumped back once with nothing playable */

    if (!p) return 0;

    for (;;) {
        uint8_t btype = *p++;
        if (btype == 0) {
            if (ch->loop_flag && ch->loop_blk) {
                if (wrapped) {
                    ch->next_blk = NULL;
                    return 0;
                }
                wrapped = 1;
                p = ch->loop_blk;
                last_type = 0;
                continue;
            }
            ch->next_blk = NULL;
            return 0;
        }
        uint32_t blen = (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16);
        p += 3;

        switch (btype) {
        case 1: {
            if (blen < 2) {
                p += blen;
                break;
            }
            if (last_type != 8) {
                ext_tc = (uint16_t)p[0] << 8;
                pack = p[1];
            }
            const uint8_t *d = p + 2;
            uint32_t dlen = blen - 2;
            p += blen;
            if (pack == 0 && voice_mode == 0 && dlen > 0) {
                uint32_t denom = 65536u - ext_tc;
                uint32_t rate = denom ? (256000000u / denom) : 11025u;
                ch->src_rate = rate;
                ch->step = calc_step(rate, ch->pitchoffset);
                ch->is_16 = 0;
                ch->data = d;
                ch->len = dlen;
                ch->next_blk = p;
                voice_mode = 0;
                return 1;
            }
            voice_mode = 0;
            break;
        }
        case 2: {
            const uint8_t *d = p;
            p += blen;
            if (blen > 0) {
                ch->is_16 = 0;
                ch->data = d;
                ch->len = blen;
                ch->next_blk = p;
                return 1;
            }
            break;
        }
        case 6: {
            if (blen >= 2) {
                ch->voc_loop_count = (uint16_t)(p[0] | (p[1] << 8));
                ch->loop_blk = p + blen;
            }
            p += blen;
            break;
        }
        case 7: {
            p += blen;
            if (last_type == 6) {
                ch->voc_loop_count = 0;
            } else if (ch->voc_loop_count > 0 && ch->loop_blk) {
                if (ch->voc_loop_count < 0xFFFFu) {
                    ch->voc_loop_count--;
                    if (ch->voc_loop_count == 0 && !ch->loop_flag)
                        ch->loop_blk = NULL;
                }
                if (ch->loop_blk) {
                    if (ch->voc_loop_count == 0xFFFFu) {
                        if (wrapped) {
                            ch->next_blk = NULL;
                            return 0;
                        }
                        wrapped = 1;
                    }
                    p = ch->loop_blk;
                    last_type = 0;
                    continue;
                }
            }
            break;
        }
        case 8: {
            if (blen >= 4) {
                ext_tc = (uint16_t)(p[0] | (p[1] << 8));
                pack = p[2];
                voice_mode = p[3];
            }
            p += blen;
            break;
        }
        case 9: {
            if (blen >= 12) {
                uint32_t rate = (uint32_t)p[0] | ((uint32_t)p[1] << 8) |
                                ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
                uint8_t bits = p[4];
                uint8_t chans = p[5];
                uint16_t fmt = (uint16_t)(p[6] | (p[7] << 8));
                const uint8_t *d = p + 12;
                uint32_t dlen = blen - 12;
                p += blen;
                if (chans == 1 && bits == 8 && fmt == 0 && dlen > 0) {
                    ch->src_rate = rate ? rate : 11025u;
                    ch->step = calc_step(ch->src_rate, ch->pitchoffset);
                    ch->is_16 = 0;
                    ch->data = d;
                    ch->len = dlen;
                    ch->next_blk = p;
                    return 1;
                }
                if (chans == 1 && bits == 16 && fmt == 4 && dlen >= 2) {
                    ch->src_rate = rate ? rate : 11025u;
                    ch->step = calc_step(ch->src_rate, ch->pitchoffset);
                    ch->is_16 = 1;
                    ch->data = d;
                    ch->len = dlen >> 1;
                    ch->next_blk = p;
                    return 1;
                }
            } else {
                p += blen;
            }
            break;
        }
        default:
            if (btype <= 5) {
                p += blen;
            } else {
                ch->next_blk = NULL;
                return 0;
            }
            break;
        }
        last_type = btype;
    }
}

/* --- shadow mixer ---------------------------------------------------------- */

static uint32_t ch_overlay(const mixchan_t *ch, int sign, uint32_t from,
                           uint32_t to)
{
    int stereo = (g_si.fmt & OS88_SND_FMT_STEREO) != 0;
    if ((int32_t)(from - ch->start_f) < 0) from = ch->start_f;
    if (!ch->data || !ch->len) return ch->len << FRAC_BITS;

    uint32_t step = ch->step;
    uint32_t end = ch->len << FRAC_BITS;
    uint32_t pos = (from - ch->start_f) * step;
    if (ch->loop_flag && ch->next_blk == NULL && pos >= end && end > 0)
        pos %= end;

    int lvol = stereo ? ch->lv : ch->mv;
    int rvol = ch->rv;

    if (!ch->is_16) {
        const uint8_t *d = ch->data;
        const int16_t *tl = g_voltab[lvol];
        const int16_t *tr = g_voltab[rvol];
        for (uint32_t f = from; f != to; f++) {
            if (pos >= end) {
                if (ch->loop_flag && ch->next_blk == NULL && end > 0)
                    pos %= end;
                else
                    break;
            }
            uint8_t smp = d[pos >> FRAC_BITS];
            uint32_t k = f & (SH_N - 1u);
            if (sign > 0) {
                g_shl[k] += tl[smp];
                if (stereo) g_shr[k] += tr[smp];
            } else {
                g_shl[k] -= tl[smp];
                if (stereo) g_shr[k] -= tr[smp];
            }
            pos += step;
        }
    } else {
        const int16_t *d16 = (const int16_t *)ch->data;
        for (uint32_t f = from; f != to; f++) {
            if (pos >= end) {
                if (ch->loop_flag && ch->next_blk == NULL && end > 0)
                    pos %= end;
                else
                    break;
            }
            int32_t s = d16[pos >> FRAC_BITS];
            int32_t ls = (s * lvol) >> 7;
            int32_t rs = stereo ? ((s * rvol) >> 7) : 0;
            uint32_t k = f & (SH_N - 1u);
            if (sign > 0) {
                g_shl[k] += ls;
                if (stereo) g_shr[k] += rs;
            } else {
                g_shl[k] -= ls;
                if (stereo) g_shr[k] -= rs;
            }
            pos += step;
        }
    }
    return pos;
}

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
        uint32_t f = f0;
        while (f != f0 + frames && ch->active) {
            ch->pos = ch_overlay(ch, 1, f, f0 + frames);
            uint32_t end = ch->len << FRAC_BITS;
            if (ch->pos < end) break;
            if (ch->loop_flag && ch->next_blk == NULL) {
                /* single-block loop wrapped */
                ch->pos = end ? (ch->pos % end) : 0;
                break;
            }
            /* advance frame to where current block exhausted (0 if already
             * spent before f, as after a late start or a pitch change) */
            uint32_t done = (f - ch->start_f) * ch->step;
            uint32_t used_f = done >= end ? 0u : (end - done + ch->step - 1u) / ch->step;
            if (used_f == 0 && done < end) used_f = 1;
            if (f + used_f > f0 + frames) break;
            f += used_f;
            if (ch->next_blk && voc_next_block(ch)) {
                ch->start_f = f;
                ch->pos = 0;
            } else {
                ch->active = 0;
                ch->finished_cb = 1;
            }
        }
    }
    sh_out(f0, frames);
    g_head_f = f0 + frames;
}

static void sfx_feed(uint32_t now)
{
    uint16_t rl = g_si.ring_len, blk = g_si.block;
    uint16_t cons = seg_rd16(g_si.ring_sel, rl + SND_CTL_CONS);
    uint16_t lead = (uint16_t)(g_total - cons);

    uint32_t dt = now - g_last_feed;
    g_last_feed = now;
    if (dt > OS88_PIT_HZ) dt = OS88_PIT_HZ;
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

    /* Fire completed-voice callbacks outside the mixer lock */
    for (int c = 0; c < MIX_CHANNELS; c++) {
        mixchan_t *ch = &g_ch[c];
        if (ch->finished_cb) {
            uint32_t cb = ch->callbackval;
            ch->finished_cb = 0;
            ch->handle = 0;
            if (g_callback) g_callback((int32_t)cb);
        }
    }
}

/* --- voice management ------------------------------------------------------ */

static void ch_cut(mixchan_t *ch)
{
    if (ch->active) {
        ch->active = 0;
        uint32_t from = sh_safe();
        if (from != g_head_f) {
            ch_overlay(ch, -1, from, g_head_f);
            if ((int32_t)(from - ch->start_f) < 0) from = ch->start_f;
            if ((int32_t)(g_head_f - from) > 0) sh_rewrite(from);
        }
    }
}

static mixchan_t *find_voice(int handle)
{
    if (handle <= 0) return NULL;
    for (int i = 0; i < MIX_CHANNELS; i++) {
        if (g_ch[i].handle == handle) return &g_ch[i];
    }
    return NULL;
}

static mixchan_t *alloc_voice(int priority)
{
    int best = -1;
    for (int i = 0; i < MIX_CHANNELS; i++) {
        if (!g_ch[i].active && !g_ch[i].finished_cb) {
            best = i;
            break;
        }
    }
    if (best < 0) {
        /* Steal lowest priority, breaking ties by oldest age */
        for (int i = 0; i < MIX_CHANNELS; i++) {
            if (g_ch[i].priority <= priority) {
                if (best < 0 ||
                    g_ch[i].priority < g_ch[best].priority ||
                    (g_ch[i].priority == g_ch[best].priority &&
                     g_ch[i].age < g_ch[best].age)) {
                    best = i;
                }
            }
        }
    }
    if (best < 0) return NULL;

    mixchan_t *ch = &g_ch[best];
    if (ch->active || ch->finished_cb) {
        uint32_t cb = ch->callbackval;
        int had_handle = (ch->handle > 0);
        ch->finished_cb = 0;
        ch_cut(ch);
        ch->handle = 0;
        if (had_handle && g_callback) g_callback((int32_t)cb);
    }

    memset(ch, 0, sizeof(*ch));
    int32_t h = g_next_handle++;
    if (g_next_handle <= 0) g_next_handle = 1;
    ch->handle = h;
    ch->priority = priority;
    ch->age = g_voice_age++;
    return ch;
}

static int start_voice_now(mixchan_t *ch, int pitchoffset,
                           int vol, int left, int right,
                           uint32_t callbackval)
{
    ch->pitchoffset = pitchoffset;
    ch->step = calc_step(ch->src_rate, pitchoffset);
    ch->lv_raw = (uint8_t)(left < 0 ? 0 : (left > 255 ? 255 : left));
    ch->rv_raw = (uint8_t)(right < 0 ? 0 : (right > 255 ? 255 : right));
    ch->mv_raw = (uint8_t)(vol < 0 ? 0 : (vol > 255 ? 255 : vol));
    ch->callbackval = callbackval;
    apply_volumes(ch);

    ch->start_f = sh_safe();
    ch->pos = 0;
    if (ch->start_f != g_head_f) {
        ch->pos = ch_overlay(ch, 1, ch->start_f, g_head_f);
        sh_rewrite(ch->start_f);
    }
    int32_t h = ch->handle;
    ch->active = (ch->loop_flag || ch->next_blk != NULL ||
                  ch->pos < (ch->len << FRAC_BITS)) ? 1 : 0;
    if (!ch->active) {
        ch->handle = 0;
        if (g_callback) g_callback((int32_t)callbackval);
        return h;
    }
    if (globalskillsound >= 0 && (int32_t)callbackval == (int32_t)globalskillsound) {
        uint32_t t0 = os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0);
        while (ch->handle == h && ch->active) {
            os88_audio_poll();
            if (ch->handle != h || !ch->active) break;
            if (os88_hostcall(HC_GET_TICKS_MS, 0, 0, 0) - t0 >= 2500u) {
                FX_StopSound(h);
                break;
            }
            os88_duke_yield();
        }
    }
    return h;
}

/* --- Apogee FX_* API ------------------------------------------------------- */

char *FX_ErrorString(int ErrorNumber)
{
    switch (ErrorNumber) {
    case FX_Warning:        return "Warning";
    case FX_Error:          return "FX Error";
    case FX_Ok:             return "No error";
    case FX_ASSVersion:     return "ASS version mismatch";
    case FX_BlasterError:   return "Sound Blaster error";
    case FX_SoundCardError: return "Sound card error";
    case FX_InvalidCard:    return "Invalid sound card";
    case FX_MultiVocError:  return "MultiVoc error";
    case FX_DPMI_Error:     return "DPMI error";
    default:                return "Unknown FX error";
    }
}

int FX_SetupCard(int SoundCard, fx_device *device)
{
    (void)SoundCard;
    if (device) {
        device->MaxVoices = MIX_CHANNELS;
        device->MaxSampleBits = 16;
        device->MaxChannels = 2;
    }
    return FX_Ok;
}

int FX_GetBlasterSettings(fx_blaster_config *blaster)
{
    if (blaster) {
        memset(blaster, 0, sizeof(*blaster));
        blaster->Address = 0x220;
        blaster->Type = fx_SB16;
        blaster->Interrupt = 5;
        blaster->Dma8 = 1;
        blaster->Dma16 = 5;
    }
    return FX_Ok;
}

int FX_SetupSoundBlaster(fx_blaster_config blaster, int *MaxVoices,
                         int *MaxSampleBits, int *MaxChannels)
{
    (void)blaster;
    if (MaxVoices) *MaxVoices = MIX_CHANNELS;
    if (MaxSampleBits) *MaxSampleBits = 16;
    if (MaxChannels) *MaxChannels = 2;
    return FX_Ok;
}

int FX_Init(int SoundCard, int numvoices, int numchannels, int samplebits,
            unsigned mixrate)
{
    (void)SoundCard;
    (void)numvoices;
    (void)numchannels;
    (void)samplebits;
    (void)mixrate;
    os88_snd_open();
    memset(g_ch, 0, sizeof(g_ch));
    g_installed = 1;
    /* Never fail SoundStartup even when !g_pcm (silent fallback) */
    return FX_Ok;
}

int FX_Shutdown(void)
{
    if (!g_installed) return FX_Ok;
    FX_StopAllSounds();
    g_installed = 0;
    os88_snd_close();
    return FX_Ok;
}

int FX_SetCallBack(void (*function)(int32_t))
{
    g_callback = function;
    return FX_Ok;
}

void FX_SetVolume(int volume)
{
    if (volume < 0) volume = 0;
    if (volume > 255) volume = 255;
    g_master_vol = volume;
    for (int i = 0; i < MIX_CHANNELS; i++) {
        if (g_ch[i].active) apply_volumes(&g_ch[i]);
    }
}

int FX_GetVolume(void)
{
    return g_master_vol;
}

void FX_SetReverseStereo(int setting)
{
    g_rev_stereo = setting ? 1 : 0;
    for (int i = 0; i < MIX_CHANNELS; i++) {
        if (g_ch[i].active) apply_volumes(&g_ch[i]);
    }
}

int FX_GetReverseStereo(void)
{
    return g_rev_stereo;
}

void FX_SetReverb(int reverb) { g_reverb = reverb; }
void FX_SetFastReverb(int reverb) { g_reverb = reverb; }
int FX_GetMaxReverbDelay(void) { return 65536; }
int FX_GetReverbDelay(void) { return g_reverb_delay; }
void FX_SetReverbDelay(int delay) { (void)g_reverb; g_reverb_delay = delay; }

int FX_VoiceAvailable(int priority)
{
    for (int i = 0; i < MIX_CHANNELS; i++) {
        if (!g_ch[i].active && !g_ch[i].finished_cb) return 1;
    }
    for (int i = 0; i < MIX_CHANNELS; i++) {
        if (g_ch[i].priority <= priority) return 1;
    }
    return 0;
}

int FX_EndLooping(int handle)
{
    mixchan_t *ch = find_voice(handle);
    if (!ch || !ch->active) return FX_Error;
    ch->loop_flag = 0;
    ch->voc_loop_count = 0;
    return FX_Ok;
}

int FX_SetPan(int handle, int vol, int left, int right)
{
    mixchan_t *ch = find_voice(handle);
    if (!ch || !ch->active) return FX_Error;
    ch->mv_raw = (uint8_t)(vol < 0 ? 0 : (vol > 255 ? 255 : vol));
    ch->lv_raw = (uint8_t)(left < 0 ? 0 : (left > 255 ? 255 : left));
    ch->rv_raw = (uint8_t)(right < 0 ? 0 : (right > 255 ? 255 : right));
    apply_volumes(ch);
    return FX_Ok;
}

int FX_SetPitch(int handle, int pitchoffset)
{
    mixchan_t *ch = find_voice(handle);
    if (!ch || !ch->active) return FX_Error;
    ch->pitchoffset = pitchoffset;
    ch->step = calc_step(ch->src_rate, pitchoffset);
    return FX_Ok;
}

int FX_SetFrequency(int handle, int frequency)
{
    mixchan_t *ch = find_voice(handle);
    if (!ch || !ch->active || frequency <= 0) return FX_Error;
    ch->src_rate = (uint32_t)frequency;
    ch->step = calc_step(ch->src_rate, ch->pitchoffset);
    return FX_Ok;
}

int FX_PlayLoopedVOC(uint8_t *ptr, int32_t loopstart, int32_t loopend,
                     int32_t pitchoffset, int32_t vol, int32_t left,
                     int32_t right, int32_t priority, uint32_t callbackval)
{
    (void)loopend;
    if (!g_installed || !ptr) return FX_Error;
    if (memcmp(ptr, "Creative Voice File", 19) != 0) return FX_Error;

    uint16_t hdr_size = (uint16_t)(ptr[0x14] | (ptr[0x15] << 8));
    if (hdr_size < 26) hdr_size = 26;

    if (!g_pcm)
        return FX_Error;

    os88_audio_poll();
    mixchan_t *ch = alloc_voice(priority);
    if (!ch) return FX_Error;

    ch->file_ptr = ptr;
    ch->next_blk = ptr + hdr_size;
    ch->loop_flag = (loopstart >= 0) ? 1 : 0;
    ch->loop_blk = ch->loop_flag ? (ptr + hdr_size) : NULL;
    ch->pitchoffset = pitchoffset;

    if (!voc_next_block(ch)) {
        ch->handle = 0;
        return FX_Error;
    }
    /* If single-block VOC terminates immediately at loop, clear next_blk when looping on block 0 */
    return start_voice_now(ch, pitchoffset, vol, left, right, callbackval);
}

int FX_PlayVOC(uint8_t *ptr, int pitchoffset, int vol, int left, int right,
               int priority, uint32_t callbackval)
{
    return FX_PlayLoopedVOC(ptr, -1, -1, pitchoffset, vol, left, right,
                            priority, callbackval);
}

int FX_PlayVOC3D(uint8_t *ptr, int32_t pitchoffset, int32_t angle,
                 int32_t distance, int32_t priority, uint32_t callbackval)
{
    int vol, left, right;
    pan3d_calc(angle, distance, &vol, &left, &right);
    return FX_PlayVOC(ptr, pitchoffset, vol, left, right, priority, callbackval);
}

static int parse_wav(const uint8_t *ptr, uint32_t *rate_out, uint8_t *is16_out,
                     const uint8_t **data_out, uint32_t *len_out)
{
    if (!ptr || memcmp(ptr, "RIFF", 4) != 0 || memcmp(ptr + 8, "WAVE", 4) != 0)
        return 0;
    uint32_t riff_sz = (uint32_t)ptr[4] | ((uint32_t)ptr[5] << 8) |
                       ((uint32_t)ptr[6] << 16) | ((uint32_t)ptr[7] << 24);
    const uint8_t *p = ptr + 12;
    const uint8_t *end = ptr + 8 + riff_sz;
    uint32_t rate = 11025;
    uint16_t bits = 8, chans = 1, fmt_tag = 0;
    const uint8_t *pcm = NULL;
    uint32_t pcm_bytes = 0;

    while (p + 8 <= end) {
        uint32_t csz = (uint32_t)p[4] | ((uint32_t)p[5] << 8) |
                       ((uint32_t)p[6] << 16) | ((uint32_t)p[7] << 24);
        uint32_t room = (uint32_t)(end - p) - 8u;
        if (csz > room) csz = room;     /* a chunk may not claim past the RIFF */
        if (memcmp(p, "fmt ", 4) == 0 && csz >= 16) {
            fmt_tag = (uint16_t)(p[8] | (p[9] << 8));
            chans = (uint16_t)(p[10] | (p[11] << 8));
            rate = (uint32_t)p[12] | ((uint32_t)p[13] << 8) |
                   ((uint32_t)p[14] << 16) | ((uint32_t)p[15] << 24);
            bits = (uint16_t)(p[22] | (p[23] << 8));
        } else if (memcmp(p, "data", 4) == 0) {
            pcm = p + 8;
            pcm_bytes = csz;
            break;
        }
        p += 8 + ((csz + 1u) & ~1u);
    }
    if (!pcm || fmt_tag != 1 || chans != 1 || (bits != 8 && bits != 16))
        return 0;
    *rate_out = rate ? rate : 11025u;
    *is16_out = (bits == 16) ? 1 : 0;
    *data_out = pcm;
    *len_out = (bits == 16) ? (pcm_bytes >> 1) : pcm_bytes;
    return *len_out > 0;
}

int FX_PlayLoopedWAV(uint8_t *ptr, int32_t loopstart, int32_t loopend,
                     int32_t pitchoffset, int32_t vol, int32_t left,
                     int32_t right, int32_t priority, uint32_t callbackval)
{
    uint32_t rate, len;
    uint8_t is16;
    const uint8_t *data;

    if (!g_installed || !g_pcm) return FX_Error;
    if (!parse_wav(ptr, &rate, &is16, &data, &len)) return FX_Error;

    os88_audio_poll();
    mixchan_t *ch = alloc_voice(priority);
    if (!ch) return FX_Error;

    ch->file_ptr = ptr;
    ch->src_rate = rate;
    ch->is_16 = is16;
    ch->data = data;
    ch->len = len;
    ch->next_blk = NULL;
    ch->loop_flag = (loopstart >= 0 && (uint32_t)loopstart < len) ? 1 : 0;
    if (ch->loop_flag && loopend > loopstart && (uint32_t)loopend < len)
        ch->len = (uint32_t)loopend;

    return start_voice_now(ch, pitchoffset, vol, left, right, callbackval);
}

int FX_PlayWAV(uint8_t *ptr, int pitchoffset, int vol, int left, int right,
               int priority, uint32_t callbackval)
{
    return FX_PlayLoopedWAV(ptr, -1, -1, pitchoffset, vol, left, right,
                            priority, callbackval);
}

int FX_PlayWAV3D(uint8_t *ptr, int pitchoffset, int angle, int distance,
                 int priority, uint32_t callbackval)
{
    int vol, left, right;
    pan3d_calc(angle, distance, &vol, &left, &right);
    return FX_PlayWAV(ptr, pitchoffset, vol, left, right, priority, callbackval);
}

int FX_PlayRaw(uint8_t *ptr, uint32_t length, uint32_t rate,
               int32_t pitchoffset, int32_t vol, int32_t left, int32_t right,
               int32_t priority, uint32_t callbackval)
{
    if (!g_installed || !g_pcm || !ptr || !length) return FX_Error;
    os88_audio_poll();
    mixchan_t *ch = alloc_voice(priority);
    if (!ch) return FX_Error;
    ch->file_ptr = ptr;
    ch->src_rate = rate ? rate : 11025u;
    ch->is_16 = 0;
    ch->data = ptr;
    ch->len = length;
    ch->next_blk = NULL;
    ch->loop_flag = 0;
    return start_voice_now(ch, pitchoffset, vol, left, right, callbackval);
}

int FX_PlayLoopedRaw(uint8_t *ptr, uint32_t length, char *loopstart,
                     char *loopend, uint32_t rate, int32_t pitchoffset,
                     int32_t vol, int32_t left, int32_t right,
                     int32_t priority, uint32_t callbackval)
{
    (void)loopend;
    if (!g_installed || !g_pcm || !ptr || !length) return FX_Error;
    os88_audio_poll();
    mixchan_t *ch = alloc_voice(priority);
    if (!ch) return FX_Error;
    ch->file_ptr = ptr;
    ch->src_rate = rate ? rate : 11025u;
    ch->is_16 = 0;
    ch->data = ptr;
    ch->len = length;
    ch->next_blk = NULL;
    ch->loop_flag = (loopstart != NULL) ? 1 : 0;
    return start_voice_now(ch, pitchoffset, vol, left, right, callbackval);
}

int32_t FX_Pan3D(int handle, int angle, int distance)
{
    int vol, left, right;
    pan3d_calc(angle, distance, &vol, &left, &right);
    return FX_SetPan(handle, vol, left, right);
}

int32_t FX_SoundActive(int32_t handle)
{
    os88_audio_poll();
    mixchan_t *ch = find_voice(handle);
    return (ch && ch->active) ? 1 : 0;
}

int32_t FX_SoundsPlaying(void)
{
    int n = 0;
    for (int i = 0; i < MIX_CHANNELS; i++) {
        if (g_ch[i].active) n++;
    }
    return n;
}

int32_t FX_StopSound(int handle)
{
    mixchan_t *ch = find_voice(handle);
    if (!ch) return FX_Error;
    uint32_t cb = ch->callbackval;
    int was_active = (ch->handle > 0);
    ch->finished_cb = 0;
    ch_cut(ch);
    ch->handle = 0;
    if (was_active && g_callback) g_callback((int32_t)cb);
    return FX_Ok;
}

int32_t FX_StopAllSounds(void)
{
    for (int i = 0; i < MIX_CHANNELS; i++) {
        mixchan_t *ch = &g_ch[i];
        if (ch->handle > 0) {
            uint32_t cb = ch->callbackval;
            ch->finished_cb = 0;
            ch_cut(ch);
            ch->handle = 0;
            if (g_callback) g_callback((int32_t)cb);
        }
    }
    return FX_Ok;
}

int32_t FX_StartDemandFeedPlayback(void (*function)(char **ptr, uint32_t *length),
                                   int32_t rate, int32_t pitchoffset,
                                   int32_t vol, int32_t left, int32_t right,
                                   int32_t priority, uint32_t callbackval)
{
    (void)function; (void)rate; (void)pitchoffset;
    (void)vol; (void)left; (void)right; (void)priority; (void)callbackval;
    return FX_Error;
}

int FX_StartRecording(int MixRate, void (*function)(char *ptr, int length))
{
    (void)MixRate; (void)function;
    return FX_Error;
}

void FX_StopRecord(void) {}
