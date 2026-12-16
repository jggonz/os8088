/*
 * os88mus.c - Duke Nukem 3D SMF MIDI music on the OPL2/OPL3 FM chip (SPEC.md 144.4)
 *
 * Implements Apogee MUSIC_* (music.h) + PlayMusic() using D3DTIMBR.TMB /
 * ADLIB_TimbreBank[256] (gmtimbre.c) over the lock-free 4094-entry os88_musq_t
 * timed queue shared with the 16-bit host driver/worker (apps/duke3d/duke3d.asm).
 */
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>

#include "music.h"
#include "sndcards.h"
#include "filesystem.h"

#include "os88duke.h"

/* Timbre bank defined in audiolib/gmtimbre.c (256 x 13 bytes) */
typedef struct {
    unsigned char SAVEK[2];
    unsigned char Level[2];
    unsigned char Env1[2];
    unsigned char Env2[2];
    unsigned char Wave[2];
    unsigned char Feedback;
    signed   char Transpose;
    signed   char Velocity;
} TIMBRE;

extern TIMBRE ADLIB_TimbreBank[256];

int MUSIC_ErrorCode = MUSIC_Ok;

/* --- tables (SPEC.md 141.6.3) ---------------------------------------------- */

/* F-numbers across one octave in 1/32 semitones: round(512 * 2^(i/384)) */
static const uint16_t g_fnum[384] = {
    512, 513, 514, 515, 516, 517, 518, 519, 519, 520, 521, 522,
    523, 524, 525, 526, 527, 528, 529, 530, 531, 532, 533, 534,
    535, 536, 537, 538, 539, 540, 540, 541, 542, 543, 544, 545,
    546, 547, 548, 549, 550, 551, 552, 553, 554, 555, 556, 557,
    558, 559, 560, 561, 562, 563, 564, 565, 566, 567, 569, 570,
    571, 572, 573, 574, 575, 576, 577, 578, 579, 580, 581, 582,
    583, 584, 585, 586, 587, 588, 589, 590, 592, 593, 594, 595,
    596, 597, 598, 599, 600, 601, 602, 603, 604, 606, 607, 608,
    609, 610, 611, 612, 613, 614, 616, 617, 618, 619, 620, 621,
    622, 623, 624, 626, 627, 628, 629, 630, 631, 632, 634, 635,
    636, 637, 638, 639, 640, 642, 643, 644, 645, 646, 647, 649,
    650, 651, 652, 653, 654, 656, 657, 658, 659, 660, 662, 663,
    664, 665, 666, 668, 669, 670, 671, 672, 674, 675, 676, 677,
    679, 680, 681, 682, 683, 685, 686, 687, 688, 690, 691, 692,
    693, 695, 696, 697, 698, 700, 701, 702, 703, 705, 706, 707,
    709, 710, 711, 712, 714, 715, 716, 718, 719, 720, 721, 723,
    724, 725, 727, 728, 729, 731, 732, 733, 735, 736, 737, 739,
    740, 741, 743, 744, 745, 747, 748, 749, 751, 752, 753, 755,
    756, 758, 759, 760, 762, 763, 764, 766, 767, 769, 770, 771,
    773, 774, 775, 777, 778, 780, 781, 783, 784, 785, 787, 788,
    790, 791, 792, 794, 795, 797, 798, 800, 801, 803, 804, 805,
    807, 808, 810, 811, 813, 814, 816, 817, 819, 820, 822, 823,
    825, 826, 828, 829, 831, 832, 834, 835, 837, 838, 840, 841,
    843, 844, 846, 847, 849, 850, 852, 853, 855, 856, 858, 860,
    861, 863, 864, 866, 867, 869, 870, 872, 874, 875, 877, 878,
    880, 882, 883, 885, 886, 888, 890, 891, 893, 894, 896, 898,
    899, 901, 902, 904, 906, 907, 909, 911, 912, 914, 916, 917,
    919, 921, 922, 924, 926, 927, 929, 931, 932, 934, 936, 937,
    939, 941, 942, 944, 946, 948, 949, 951, 953, 954, 956, 958,
    960, 961, 963, 965, 967, 968, 970, 972, 974, 975, 977, 979,
    981, 982, 984, 986, 988, 989, 991, 993, 995, 997, 998, 1000,
    1002, 1004, 1006, 1007, 1009, 1011, 1013, 1015, 1017, 1018, 1020, 1022
};
#define PITCH_P0  603

/* --- queue ----------------------------------------------------------------- */

static os88_musq_t g_q __attribute__((aligned(32768)));

os88_musq_t *os88_mus_queue(void)
{
    g_q.n = OS88_MQ_N;
    return &g_q;
}

static uint32_t g_wtime;
static uint8_t  g_wflags;

static unsigned q_free(void)
{
    unsigned used = (unsigned)(g_q.head + OS88_MQ_N - g_q.tail) % OS88_MQ_N;
    return OS88_MQ_N - 1u - used;
}

static void opl_w(uint8_t bank, uint8_t reg, uint8_t val)
{
    uint16_t h = g_q.head;
    os88_mqent_t *e = &g_q.e[h];
    if (q_free() == 0) return;
    e->time = g_wtime;
    e->reg = reg;
    e->val = val;
    e->bank = bank;
    e->flags = g_wflags;
    if (++h == OS88_MQ_N) h = 0;
    g_q.head = h;
}

/* --- voices & MIDI channels ------------------------------------------------ */

static const uint8_t g_op1[9] = { 0x00, 0x01, 0x02, 0x08, 0x09, 0x0A,
                                  0x10, 0x11, 0x12 };

typedef struct {
    uint8_t  bank, ch, mod_op, car_op;
    int8_t   midi_ch;                   /* -1 = free */
    uint8_t  key, vel;
    int16_t  loaded_patch;              /* -1 = unknown / flushed */
    int16_t  patch;                     /* 0..255 index into ADLIB_TimbreBank */
    uint8_t  car_lvl, mod_lvl, c0;
    uint16_t freq;
    uint32_t age;
} voice_t;

typedef struct {
    uint8_t  instr;
    uint8_t  vol_base;                  /* CC 7, 0..127 */
    uint8_t  expr;                      /* CC 11, 0..127 */
    uint8_t  pan;                       /* CC 10, 0..127 (64 center) */
    uint8_t  eff_vol;                   /* scaled by master volume, 0..127 */
    uint16_t rpn;
    uint8_t  bend_semi;                 /* pitch bend range in semitones */
    int16_t  bend;                      /* 1/32 semitones */
} mchan_t;

#define MAX_VOICES 17
static voice_t  g_v[MAX_VOICES];
static int      g_nv;
static int      g_opl3;
static mchan_t  g_ch[16];
static uint32_t g_age;
static int      g_mvol_255 = 255;       /* Duke3D MusicVolume 0..255 */
static int      g_mvol = 127;           /* 0..127 */
static int      g_max_fm_ch = 15;
static int      g_context = 0;

/* --- SMF song state -------------------------------------------------------- */

#define MIDI_BUF_MAX (128u * 1024u)
#define MAX_TRACKS   32

typedef struct {
    const uint8_t *start;
    const uint8_t *end;
    const uint8_t *pos;
    uint32_t       next_tick;
    uint8_t        running_status;
    uint8_t        done;
} smf_trk_t;

static uint8_t   g_midibuf[MIDI_BUF_MAX];
static smf_trk_t g_trk[MAX_TRACKS];
static int       g_ntrks;
static uint32_t  g_ppqn = 120;
static uint32_t  g_tempo_us = 500000u;
static uint32_t  g_cpt_q, g_cpt_r;
static uint32_t  g_cur_tick;

static int       g_ready;
static int       g_installed;
static int       g_song_loaded;
static int       g_playing, g_paused, g_looping;
static uint32_t  g_song_time;
static uint32_t  g_frac;
static uint32_t  g_now;

#define LEAD_COUNTS   (OS88_PIT_HZ / 4 * 3) /* 750 ms ahead */
#define REBASE_COUNTS (OS88_PIT_HZ / 20)    /* 50 ms behind: rebase */
#define Q_SPARE       64u

static void update_tempo(uint32_t us_per_qn)
{
    if (us_per_qn < 10000u) us_per_qn = 10000u;
    if (us_per_qn > 4000000u) us_per_qn = 4000000u;
    g_tempo_us = us_per_qn;
    uint64_t counts_per_qn = ((uint64_t)us_per_qn * OS88_PIT_HZ) / 1000000ULL;
    g_cpt_q = (uint32_t)(counts_per_qn / g_ppqn);
    g_cpt_r = (uint32_t)(counts_per_qn % g_ppqn);
}

static void song_advance_ticks(uint32_t dt)
{
    if (dt > 0x100000u) dt = 0x100000u;
    uint32_t rem = g_frac + dt * g_cpt_r;
    g_song_time += dt * g_cpt_q + rem / g_ppqn;
    g_frac = rem % g_ppqn;
}

/* --- OPL timbre & pitch helpers (ADLIB_TimbreBank) ------------------------- */

static uint16_t voice_freq(const voice_t *v)
{
    const mchan_t *c = &g_ch[v->midi_ch];
    const TIMBRE *t = &ADLIB_TimbreBank[v->patch];
    int note;
    if (v->midi_ch == 9) {
        note = (int)t->Transpose;
        if (note <= 0) note = (int)v->key;
    } else {
        note = (int)v->key + (int)t->Transpose;
    }
    while (note < 0) note += 12;
    while (note > 95) note -= 12;

    int p = 32 * note + c->bend;
    int rel = p - PITCH_P0;
    int block, fnum;
    if (rel >= 0) {
        block = rel / 384;
        fnum = g_fnum[rel % 384];
    } else {
        int k = (-rel + 383) / 384;
        block = 0;
        fnum = g_fnum[rel + 384 * k] >> k;
    }
    if (block > 7) {
        fnum <<= (block - 7);
        if (fnum > 1023) fnum = 1023;
        block = 7;
    }
    return (uint16_t)(fnum | (block << 10));
}

static void voice_level(voice_t *v)
{
    const TIMBRE *t = &ADLIB_TimbreBank[v->patch];
    const mchan_t *c = &g_ch[v->midi_ch];
    int vel = (int)v->vel + (int)t->Velocity;
    if (vel < 0) vel = 0;
    if (vel > 127) vel = 127;

    unsigned car_base = 63u - (unsigned)(t->Level[1] & 0x3Fu);
    unsigned t1 = (car_base * (unsigned)(vel + 128) * (unsigned)c->eff_vol) >> 15;
    if (t1 > 63u) t1 = 63u;
    uint8_t car_reg = (uint8_t)((t1 ^ 63u) | (t->Level[1] & 0xC0u));
    if (car_reg != v->car_lvl) {
        v->car_lvl = car_reg;
        opl_w(v->bank, (uint8_t)(0x40u + v->car_op), car_reg);
    }

    if (t->Feedback & 1u) {
        unsigned mod_base = 63u - (unsigned)(t->Level[0] & 0x3Fu);
        unsigned t2 = (mod_base * (unsigned)(vel + 128) * (unsigned)c->eff_vol) >> 15;
        if (t2 > 63u) t2 = 63u;
        uint8_t mod_reg = (uint8_t)((t2 ^ 63u) | (t->Level[0] & 0xC0u));
        if (mod_reg != v->mod_lvl) {
            v->mod_lvl = mod_reg;
            opl_w(v->bank, (uint8_t)(0x40u + v->mod_op), mod_reg);
        }
    }
}

static uint8_t pan_bits(int midi_ch)
{
    if (!g_opl3) return 0;
    unsigned pan = g_ch[midi_ch].pan;
    if (pan < 48u) return 0x10u;
    if (pan > 80u) return 0x20u;
    return 0x30u;
}

static void voice_c0(voice_t *v)
{
    const TIMBRE *t = &ADLIB_TimbreBank[v->patch];
    uint8_t c0 = (uint8_t)((t->Feedback & 0x0Fu) | pan_bits(v->midi_ch));
    if (c0 == v->c0) return;
    v->c0 = c0;
    opl_w(v->bank, (uint8_t)(0xC0u + v->ch), c0);
}

static void voice_patch(voice_t *v)
{
    if (v->loaded_patch == v->patch) return;
    v->loaded_patch = v->patch;
    const TIMBRE *t = &ADLIB_TimbreBank[v->patch];
    uint8_t m = v->mod_op, c = v->car_op, b = v->bank;

    opl_w(b, (uint8_t)(0x40u + c), (uint8_t)((t->Level[1] & 0xC0u) | 0x3Fu));
    opl_w(b, (uint8_t)(0x80u + m), 0xFFu);
    opl_w(b, (uint8_t)(0x60u + m), t->Env1[0]);
    opl_w(b, (uint8_t)(0x80u + m), t->Env2[0]);
    opl_w(b, (uint8_t)(0x20u + m), t->SAVEK[0]);
    opl_w(b, (uint8_t)(0xE0u + m), t->Wave[0]);
    opl_w(b, (uint8_t)(0x40u + m), t->Level[0]);

    opl_w(b, (uint8_t)(0x80u + c), 0xFFu);
    opl_w(b, (uint8_t)(0x60u + c), t->Env1[1]);
    opl_w(b, (uint8_t)(0x80u + c), t->Env2[1]);
    opl_w(b, (uint8_t)(0x20u + c), t->SAVEK[1]);
    opl_w(b, (uint8_t)(0xE0u + c), t->Wave[1]);

    v->car_lvl = 0xFFu;
    v->mod_lvl = t->Level[0];
    v->c0 = 0xFFu;
}

static void voice_keyoff(voice_t *v)
{
    opl_w(v->bank, (uint8_t)(0xB0u + v->ch), (uint8_t)(v->freq >> 8));
}

static void voice_free(voice_t *v)
{
    v->midi_ch = -1;
    v->age = ++g_age;
}

static voice_t *voice_get(void)
{
    voice_t *best = NULL;
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        if (v->midi_ch < 0 && (!best || v->age < best->age)) best = v;
    }
    if (best) return best;
    /* Steal oldest active voice (prefer channel 9 percussion first like al_midi) */
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        if (v->midi_ch == 9 && (!best || v->age < best->age)) best = v;
    }
    if (!best) {
        for (int i = 0; i < g_nv; i++) {
            voice_t *v = &g_v[i];
            if (!best || v->age < best->age) best = v;
        }
    }
    voice_keyoff(best);
    voice_free(best);
    return best;
}

static void note_on(int c, int key, int vel)
{
    if (c > g_max_fm_ch) return;
    if (vel <= 0) {
        for (int i = 0; i < g_nv; i++) {
            if (g_v[i].midi_ch == c && g_v[i].key == key) {
                voice_keyoff(&g_v[i]);
                voice_free(&g_v[i]);
            }
        }
        return;
    }

    int patch = (c == 9) ? (128 + (key & 0x7F)) : (g_ch[c].instr & 0x7F);
    voice_t *v = voice_get();
    v->midi_ch = (int8_t)c;
    v->key = (uint8_t)key;
    v->vel = (uint8_t)(vel > 127 ? 127 : vel);
    v->patch = (int16_t)patch;
    v->age = ++g_age;

    voice_patch(v);
    voice_level(v);
    voice_c0(v);
    v->freq = voice_freq(v);
    opl_w(v->bank, (uint8_t)(0xA0u + v->ch), (uint8_t)(v->freq & 0xFFu));
    opl_w(v->bank, (uint8_t)(0xB0u + v->ch), (uint8_t)((v->freq >> 8) | 0x20u));
}

static void note_off(int c, int key)
{
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        if (v->midi_ch == c && v->key == key) {
            voice_keyoff(v);
            voice_free(v);
        }
    }
}

static void chan_off(int c)
{
    for (int i = 0; i < g_nv; i++) {
        if (g_v[i].midi_ch == c) {
            voice_keyoff(&g_v[i]);
            voice_free(&g_v[i]);
        }
    }
}

static void chan_volume(int c)
{
    unsigned v = ((unsigned)g_ch[c].vol_base * (unsigned)g_ch[c].expr *
                  (unsigned)g_mvol) / (127u * 127u);
    if (v > 127u) v = 127u;
    g_ch[c].eff_vol = (uint8_t)v;
    for (int i = 0; i < g_nv; i++) {
        if (g_v[i].midi_ch == c) voice_level(&g_v[i]);
    }
}

static void chan_bend(int c, int lsb, int msb)
{
    int val14 = (lsb & 0x7F) | ((msb & 0x7F) << 7);
    g_ch[c].bend = (int16_t)(((val14 - 8192) * (int32_t)g_ch[c].bend_semi * 32) / 8192);
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        if (v->midi_ch != c) continue;
        uint16_t f = voice_freq(v);
        if (f == v->freq) continue;
        v->freq = f;
        opl_w(v->bank, (uint8_t)(0xA0u + v->ch), (uint8_t)(f & 0xFFu));
        opl_w(v->bank, (uint8_t)(0xB0u + v->ch), (uint8_t)((f >> 8) | 0x20u));
    }
}

static void chans_reset(void)
{
    for (int c = 0; c < 16; c++) {
        g_ch[c].instr = 0;
        g_ch[c].vol_base = 90;
        g_ch[c].expr = 127;
        g_ch[c].pan = 64;
        g_ch[c].rpn = 0x3FFF;
        g_ch[c].bend_semi = 2;
        g_ch[c].bend = 0;
        g_ch[c].eff_vol = (uint8_t)((90u * (unsigned)g_mvol) / 127u);
    }
}

static void flush_all_off(void)
{
    g_q.flush_to = g_q.head;
    g_q.flush_seq = (uint16_t)(g_q.flush_seq + 1);
    g_wflags = OS88_MQF_NOW;
    g_wtime = g_now;
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        voice_keyoff(v);
        if (v->midi_ch >= 0) voice_free(v);
        v->loaded_patch = -1;
        v->car_lvl = v->mod_lvl = v->c0 = 0xFFu;
    }
    g_wflags = 0;
}

/* --- SMF parser ------------------------------------------------------------ */

static uint16_t rd_be16(const uint8_t *p)
{
    return (uint16_t)(((uint16_t)p[0] << 8) | p[1]);
}

static uint32_t rd_be32(const uint8_t *p)
{
    return ((uint32_t)p[0] << 24) | ((uint32_t)p[1] << 16) |
           ((uint32_t)p[2] << 8) | p[3];
}

static uint32_t trk_vlq(smf_trk_t *t)
{
    uint32_t v = 0;
    for (int i = 0; i < 4 && t->pos < t->end; i++) {
        uint8_t b = *t->pos++;
        v = (v << 7) | (b & 0x7Fu);
        if ((b & 0x80u) == 0) break;
    }
    return v;
}

static void rewind_tracks(void)
{
    g_cur_tick = 0;
    update_tempo(500000u);
    for (int i = 0; i < g_ntrks; i++) {
        g_trk[i].pos = g_trk[i].start;
        g_trk[i].running_status = 0;
        g_trk[i].done = (g_trk[i].pos >= g_trk[i].end) ? 1 : 0;
        if (!g_trk[i].done) {
            g_trk[i].next_tick = trk_vlq(&g_trk[i]);
            if (g_trk[i].pos >= g_trk[i].end) g_trk[i].done = 1;
        }
    }
}

static int parse_smf(const uint8_t *buf, uint32_t len)
{
    if (len < 14 || memcmp(buf, "MThd", 4) != 0) return 0;
    uint32_t hdr_len = rd_be32(buf + 4);
    if (hdr_len < 6 || 8u + hdr_len > len) return 0;

    uint16_t ntrks = rd_be16(buf + 10);
    uint16_t div = rd_be16(buf + 12);
    g_ppqn = (div & 0x8000u) || div == 0 ? 120u : div;
    if (ntrks > MAX_TRACKS) ntrks = MAX_TRACKS;

    const uint8_t *p = buf + 8u + hdr_len;
    const uint8_t *end = buf + len;
    g_ntrks = 0;

    for (uint16_t i = 0; i < ntrks && p + 8 <= end; i++) {
        if (memcmp(p, "MTrk", 4) != 0) {
            uint32_t clen = rd_be32(p + 4);
            if (p + 8u + clen > end) break;
            p += 8u + clen;
            continue;
        }
        uint32_t clen = rd_be32(p + 4);
        const uint8_t *tstart = p + 8;
        const uint8_t *tend = (tstart + clen <= end) ? (tstart + clen) : end;
        g_trk[g_ntrks].start = tstart;
        g_trk[g_ntrks].end = tend;
        g_ntrks++;
        p = tend;
    }

    if (g_ntrks == 0) return 0;
    rewind_tracks();
    return 1;
}

static int smf_step(void)
{
    int best = -1;
    uint32_t best_tick = 0xFFFFFFFFu;
    for (int i = 0; i < g_ntrks; i++) {
        if (!g_trk[i].done && g_trk[i].next_tick < best_tick) {
            best_tick = g_trk[i].next_tick;
            best = i;
        }
    }

    if (best < 0) {
        if (g_looping && g_cur_tick != 0) {     /* a tickless song stops */
            for (int c = 0; c < 16; c++) chan_off(c);
            chans_reset();
            rewind_tracks();
            return 1;
        }
        for (int c = 0; c < 16; c++) chan_off(c);
        g_playing = 0;
        return 0;
    }

    if (best_tick > g_cur_tick) {
        song_advance_ticks(best_tick - g_cur_tick);
        g_cur_tick = best_tick;
    }

    g_wtime = g_song_time;
    g_wflags = 0;

    smf_trk_t *t = &g_trk[best];
    if (t->pos >= t->end) {
        t->done = 1;
        return 1;
    }

    uint8_t status = *t->pos;
    if (status & 0x80u) {
        t->pos++;
        if (status < 0xF0u) t->running_status = status;
    } else {
        status = t->running_status;
        if ((status & 0x80u) == 0) {
            t->done = 1;
            return 1;
        }
    }

    if (status == 0xFFu) {
        if (t->pos >= t->end) { t->done = 1; return 1; }
        uint8_t meta = *t->pos++;
        uint32_t mlen = trk_vlq(t);
        if (t->pos + mlen > t->end) { t->done = 1; return 1; }
        if (meta == 0x2Fu) {
            t->done = 1;
            return 1;
        } else if (meta == 0x51u && mlen == 3) {
            uint32_t us = ((uint32_t)t->pos[0] << 16) |
                          ((uint32_t)t->pos[1] << 8) | t->pos[2];
            update_tempo(us);
        }
        t->pos += mlen;
    } else if (status == 0xF0u || status == 0xF7u) {
        uint32_t slen = trk_vlq(t);
        if (t->pos + slen > t->end) { t->done = 1; return 1; }
        t->pos += slen;
    } else {
        int c = status & 0x0F;
        uint8_t d1 = (t->pos < t->end) ? *t->pos++ : 0;
        uint8_t d2 = 0;
        uint8_t kind = status & 0xF0u;
        if (kind != 0xC0u && kind != 0xD0u)
            d2 = (t->pos < t->end) ? *t->pos++ : 0;

        switch (kind) {
        case 0x80u:
            note_off(c, d1 & 0x7Fu);
            break;
        case 0x90u:
            note_on(c, d1 & 0x7Fu, d2 & 0x7Fu);
            break;
        case 0xB0u: {
            uint8_t val = d2 & 0x7Fu;
            if (d1 == 7) {
                g_ch[c].vol_base = val;
                chan_volume(c);
            } else if (d1 == 11) {
                g_ch[c].expr = val;
                chan_volume(c);
            } else if (d1 == 10) {
                g_ch[c].pan = val;
                for (int i = 0; i < g_nv; i++)
                    if (g_v[i].midi_ch == c) voice_c0(&g_v[i]);
            } else if (d1 == 100) {
                g_ch[c].rpn = (uint16_t)((g_ch[c].rpn & 0xFF00u) | val);
            } else if (d1 == 101) {
                g_ch[c].rpn = (uint16_t)((g_ch[c].rpn & 0x00FFu) | ((uint16_t)val << 8));
            } else if (d1 == 6 && g_ch[c].rpn == 0) {
                g_ch[c].bend_semi = val ? val : 1;
            } else if (d1 == 120 || d1 == 123) {
                chan_off(c);
            } else if (d1 == 121) {
                g_ch[c].vol_base = 90;
                g_ch[c].expr = 127;
                g_ch[c].pan = 64;
                g_ch[c].bend = 0;
                chan_volume(c);
            }
            break;
        }
        case 0xC0u:
            g_ch[c].instr = d1 & 0x7Fu;
            break;
        case 0xE0u:
            chan_bend(c, d1, d2);
            break;
        default:
            break;
        }
    }

    if (t->pos >= t->end) {
        t->done = 1;
    } else {
        uint32_t dt = trk_vlq(t);
        t->next_tick = g_cur_tick + dt;
    }
    return 1;
}

/* --- timing telemetry & producer (SPEC.md 141.6.3) ------------------------- */

static uint32_t g_rep_t, g_last_prod, g_max_gap;

static void mus_report(uint32_t now)
{
    char l[80];
    if (now - g_rep_t < OS88_PIT_HZ * 10u) return;
    g_rep_t = now;
    unsigned late_ms = (unsigned)(((uint32_t)g_q.late * 64u) / (OS88_PIT_HZ / 1000u));
    g_q.late = 0;
    unsigned late_n = g_q.late_n;
    g_q.late_n = 0;
    snprintf(l, sizeof l, "os88mus: %s late %u ms n50 %u q %u gap %u ms\n",
             g_playing ? (g_paused ? "paused" : "playing") : "idle", late_ms, late_n,
             (unsigned)(OS88_MQ_N - 1u - q_free()),
             (unsigned)(g_max_gap / (OS88_PIT_HZ / 1000u)));
    g_max_gap = 0;
    os88_log(l);
}

void os88_mus_produce(uint32_t now)
{
    g_now = now;
    if (now - g_last_prod > g_max_gap && g_last_prod) g_max_gap = now - g_last_prod;
    g_last_prod = now;
    if (g_ready) mus_report(now);
    if (!g_ready || !g_playing || g_paused || !g_song_loaded) return;
    if ((int32_t)(g_song_time - now) < -(int32_t)REBASE_COUNTS) {
        g_song_time = now;
        g_frac = 0;
    }
    unsigned guard = 0;
    while ((int32_t)(g_song_time - (now + LEAD_COUNTS)) <= 0) {
        if (q_free() < Q_SPARE) break;
        uint32_t before = g_song_time;
        if (!smf_step()) break;
        if (g_song_time == before) {
            if (++guard > 16384u) break;
        } else {
            guard = 0;
        }
    }
}

/* --- Apogee MUSIC_* API ---------------------------------------------------- */

char *MUSIC_ErrorString(int ErrorNumber)
{
    switch (ErrorNumber) {
    case MUSIC_Warning:      return "Music warning";
    case MUSIC_Error:        return "Music error";
    case MUSIC_Ok:           return "No error";
    case MUSIC_ASSVersion:   return "ASS version mismatch";
    case MUSIC_SoundCardError: return "Music card error";
    case MUSIC_MPU401Error:  return "MPU-401 error";
    case MUSIC_InvalidCard:  return "Invalid music card";
    case MUSIC_MidiError:    return "MIDI error";
    case MUSIC_TaskManError: return "TaskMan error";
    case MUSIC_FMNotDetected: return "FM chip not detected";
    case MUSIC_DPMI_Error:   return "DPMI error";
    default:                 return "Unknown music error";
    }
}

int MUSIC_Init(int SoundCard, int Address)
{
    (void)SoundCard;
    (void)Address;
    os88_snd_open();
    const os88_sndinfo_t *si = os88_snd_info();
    g_installed = 1;
    g_nv = 0;
    g_ready = 0;

    if (si && si->fm) {
        g_opl3 = (si->fm == OS88_SND_OPL3 && si->fm_chans >= 17) ? 1 : 0;
        for (int bank = 0; bank < (g_opl3 ? 2 : 1); bank++) {
            for (int ch = 0; ch < 9; ch++) {
                if (bank == 0 && ch == 8) continue;     /* reserved for system beep */
                if (g_nv >= MAX_VOICES || g_nv >= si->fm_chans) break;
                voice_t *v = &g_v[g_nv++];
                memset(v, 0, sizeof(*v));
                v->bank = (uint8_t)bank;
                v->ch = (uint8_t)ch;
                v->mod_op = g_op1[ch];
                v->car_op = (uint8_t)(g_op1[ch] + 3);
                v->midi_ch = -1;
                v->loaded_patch = -1;
                v->car_lvl = v->mod_lvl = v->c0 = 0xFFu;
            }
        }
        chans_reset();
        g_ready = 1;
    }

    MUSIC_ErrorCode = MUSIC_Ok;
    /* Graceful fallback if !si->fm so MusicStartup() does not abort */
    return MUSIC_Ok;
}

int MUSIC_Shutdown(void)
{
    MUSIC_StopSong();
    g_ready = 0;
    g_installed = 0;
    os88_snd_close();
    return MUSIC_Ok;
}

void MUSIC_SetMaxFMMidiChannel(int channel)
{
    if (channel < 1) channel = 1;
    if (channel > 16) channel = 16;
    g_max_fm_ch = channel - 1;
}

void MUSIC_SetVolume(int volume)
{
    if (volume < 0) volume = 0;
    if (volume > 255) volume = 255;
    g_mvol_255 = volume;
    g_mvol = volume >> 1;
    if (!g_ready) return;
    g_wtime = g_playing ? g_song_time : g_now;
    g_wflags = g_playing ? 0 : OS88_MQF_NOW;
    for (int c = 0; c < 16; c++) chan_volume(c);
    g_wflags = 0;
}

void MUSIC_SetMidiChannelVolume(int channel, int volume)
{
    if (channel < 0 || channel > 15) return;
    if (volume < 0) volume = 0;
    if (volume > 255) volume = 255;
    g_ch[channel].vol_base = (uint8_t)(volume >> 1);
    if (g_ready) chan_volume(channel);
}

void MUSIC_ResetMidiChannelVolumes(void)
{
    for (int c = 0; c < 16; c++) {
        g_ch[c].vol_base = 90;
        if (g_ready) chan_volume(c);
    }
}

int MUSIC_GetVolume(void)
{
    return g_mvol_255;
}

void MUSIC_SetLoopFlag(int loopflag)
{
    g_looping = (loopflag != MUSIC_PlayOnce) ? 1 : 0;
}

int MUSIC_SongPlaying(void)
{
    return g_playing ? 1 : 0;
}

void MUSIC_Continue(void)
{
    if (!g_ready || !g_paused) return;
    g_paused = 0;
    g_song_time = g_now;
    g_frac = 0;
}

void MUSIC_Pause(void)
{
    if (!g_ready || g_paused) return;
    g_paused = 1;
    flush_all_off();
}

int MUSIC_StopSong(void)
{
    if (!g_ready) return MUSIC_Ok;
    g_playing = 0;
    g_song_loaded = 0;
    flush_all_off();
    return MUSIC_Ok;
}

int MUSIC_PlaySong(char *songData, int loopflag)
{
    if (!g_installed || !songData) return MUSIC_Error;
    MUSIC_StopSong();
    if (!g_ready) return MUSIC_Ok;

    int32_t fd = kopen4load(songData, 0);
    if (fd < 0) return MUSIC_Error;
    int32_t fsz = kfilelength(fd);
    if (fsz <= 0 || (uint32_t)fsz > MIDI_BUF_MAX) {
        kclose(fd);
        return MUSIC_Error;
    }
    int32_t got = kread(fd, g_midibuf, fsz);
    kclose(fd);
    if (got != fsz || !parse_smf(g_midibuf, (uint32_t)got))
        return MUSIC_Error;

    g_looping = (loopflag != MUSIC_PlayOnce) ? 1 : 0;
    g_paused = 0;
    g_song_loaded = 1;
    chans_reset();
    g_song_time = g_now + OS88_PIT_HZ / 100u;
    g_frac = 0;
    g_playing = 1;
    {
        char l[64];
        snprintf(l, sizeof l, "os88mus: song %s\n", songData);
        os88_log(l);
    }
    os88_audio_poll();
    return MUSIC_Ok;
}

void MUSIC_SetContext(int context) { g_context = context; }
int  MUSIC_GetContext(void) { return g_context; }
void MUSIC_SetSongTick(uint32_t PositionInTicks) { (void)PositionInTicks; }
void MUSIC_SetSongTime(uint32_t milliseconds) { (void)milliseconds; }
void MUSIC_SetSongPosition(int measure, int beat, int tick)
{
    (void)measure; (void)beat; (void)tick;
}

void MUSIC_GetSongPosition(songposition *pos)
{
    if (pos) memset(pos, 0, sizeof(*pos));
}

void MUSIC_GetSongLength(songposition *pos)
{
    if (pos) memset(pos, 0, sizeof(*pos));
}

int MUSIC_FadeVolume(int tovolume, int milliseconds)
{
    (void)milliseconds;
    MUSIC_SetVolume(tovolume);
    return MUSIC_Ok;
}

int MUSIC_FadeActive(void) { return 0; }
void MUSIC_StopFade(void) {}

void MUSIC_RerouteMidiChannel(int channel, int (*function)(int event, int c1, int c2))
{
    (void)channel; (void)function;
}

void MUSIC_RegisterTimbreBank(unsigned char *timbres)
{
    if (!timbres) return;
    for (int i = 0; i < 256; i++) {
        ADLIB_TimbreBank[i].SAVEK[0]  = timbres[0];
        ADLIB_TimbreBank[i].SAVEK[1]  = timbres[1];
        ADLIB_TimbreBank[i].Level[0]  = timbres[2];
        ADLIB_TimbreBank[i].Level[1]  = timbres[3];
        ADLIB_TimbreBank[i].Env1[0]   = timbres[4];
        ADLIB_TimbreBank[i].Env1[1]   = timbres[5];
        ADLIB_TimbreBank[i].Env2[0]   = timbres[6];
        ADLIB_TimbreBank[i].Env2[1]   = timbres[7];
        ADLIB_TimbreBank[i].Wave[0]   = timbres[8];
        ADLIB_TimbreBank[i].Wave[1]   = timbres[9];
        ADLIB_TimbreBank[i].Feedback  = timbres[10];
        ADLIB_TimbreBank[i].Transpose = (signed char)timbres[11];
        ADLIB_TimbreBank[i].Velocity  = (signed char)timbres[12];
        timbres += 13;
    }
    for (int i = 0; i < g_nv; i++)
        g_v[i].loaded_patch = -1;
}

void PlayMusic(char *filename)
{
    MUSIC_PlaySong(filename, MUSIC_LoopSong);
}
