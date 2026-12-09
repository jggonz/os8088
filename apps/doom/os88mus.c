/*
 * os88mus.c - DOOM's MUS music on the FM chip (SPEC.md 141.6.3)
 *
 * DG_music_module for i_sound.c. A MUS sequencer written for os8088 that
 * follows DMX's model: the IWAD's GENMIDI lump as the patches, double-voice
 * instruments on two voices in OPL3 mode, percussion on MUS channel 15 as
 * instruments 128 + note - 35, pitch bend of +-2 semitones, and the
 * instrument, volume and pan controllers.
 *
 * It does not write the chip. Each event's register writes go into the
 * music queue (os88_musq_t), stamped with the pit_now time they are due,
 * up to 750 ms ahead of the clock, and the host plays them on time - from
 * HC_AUDIO_POLL inside the 32-bit run and from its music worker on the
 * desktop. A flush (pause, stop, a new song) drops what is queued and puts
 * key-offs first.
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

/* --- tables, generated (SPEC.md 141.6.3) ----------------------------------- */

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
#define PITCH_P0  603   /* 1/32 semitones above MIDI 0 where fnum 512, block 0 */

/* the volume curve: round(127 * (1 - (1 - i/127)^1.8)) */
static const uint8_t g_vmap[128] = {
    0, 2, 4, 5, 7, 9, 11, 12, 14, 16, 17, 19, 21, 22, 24, 26,
    27, 29, 31, 32, 34, 35, 37, 38, 40, 41, 43, 44, 46, 47, 49, 50,
    52, 53, 55, 56, 57, 59, 60, 61, 63, 64, 65, 67, 68, 69, 70, 72,
    73, 74, 75, 77, 78, 79, 80, 81, 82, 84, 85, 86, 87, 88, 89, 90,
    91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 102, 103, 104, 105,
    106, 107, 107, 108, 109, 110, 110, 111, 112, 113, 113, 114, 115, 115, 116, 116,
    117, 118, 118, 119, 119, 120, 120, 121, 121, 122, 122, 122, 123, 123, 124, 124,
    124, 125, 125, 125, 125, 126, 126, 126, 126, 126, 127, 127, 127, 127, 127, 127
};

/* --- GENMIDI ----------------------------------------------------------------- */

typedef struct __attribute__((packed)) {
    uint8_t tremolo, attack, sustain, waveform, scale, level;
} gm_op_t;

typedef struct __attribute__((packed)) {
    gm_op_t mod;
    uint8_t feedback;
    gm_op_t car;
    uint8_t unused;
    int16_t base_note_offset;
} gm_voice_t;

typedef struct __attribute__((packed)) {
    uint16_t   flags;
    uint8_t    fine_tuning;
    uint8_t    fixed_note;
    gm_voice_t v[2];
} gm_instr_t;

#define GM_FIXED   0x0001u
#define GM_2VOICE  0x0004u
#define GM_INSTRS  175

static const gm_instr_t *g_gm;

/* --- the queue --------------------------------------------------------------- */

static os88_musq_t g_q __attribute__((aligned(32768)));

os88_musq_t *os88_mus_queue(void)
{
    g_q.n = OS88_MQ_N;                  /* before HC_SND_OPEN hands it over */
    return &g_q;
}

static uint32_t g_wtime;        /* the stamp the next write carries */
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
    if (q_free() == 0) return;          /* the caller keeps 64 spare */
    e->time = g_wtime;
    e->reg = reg;
    e->val = val;
    e->bank = bank;
    e->flags = g_wflags;
    if (++h == OS88_MQ_N) h = 0;
    g_q.head = h;                       /* published last */
}

/* --- voices and channels ------------------------------------------------------ */

static const uint8_t g_op1[9] = { 0x00, 0x01, 0x02, 0x08, 0x09, 0x0A,
                                  0x10, 0x11, 0x12 };

typedef struct {
    uint8_t bank, ch, mod_op, car_op;
    int8_t  mus_ch;                     /* -1 free */
    uint8_t key, note, vel, which;
    const gm_instr_t *instr;
    const gm_instr_t *loaded;
    uint8_t  loaded_which;
    uint8_t  car_lvl, mod_lvl, c0;      /* 0xFF = unknown */
    uint16_t freq;                      /* fnum | block << 10 */
    uint32_t age;
} voice_t;

typedef struct {
    uint8_t instr, vol_base, vol, pan, last_vel;
    int8_t  bend;                       /* 1/32 semitones, -64..63 */
} mchan_t;

#define MAX_VOICES 17
static voice_t  g_v[MAX_VOICES];
static int      g_nv;
static int      g_opl3;
static mchan_t  g_ch[16];
static uint32_t g_age;
static int      g_mvol = 127;           /* the menu's music volume, 0..127 */

/* --- the song ----------------------------------------------------------------- */

typedef struct {
    const uint8_t *data;
    uint32_t len, start, slen;
} song_t;

static int      g_ready;                /* FM claimed and GENMIDI found */
static song_t  *g_song;
static uint32_t g_pos;
static int      g_playing, g_paused, g_looping;
static uint32_t g_song_time;            /* pit counts: when the next event is due */
static uint32_t g_frac;                 /* /140 remainder of the tick sum */
static uint32_t g_now;

#define LEAD_COUNTS   (OS88_PIT_HZ / 4 * 3) /* 750 ms ahead */
#define REBASE_COUNTS (OS88_PIT_HZ / 20)    /* 50 ms behind: start again from now */
#define Q_SPARE       64u                   /* writes one event can make */

/* --- frequencies, levels, patches --------------------------------------------- */

static uint16_t voice_freq(const voice_t *v)
{
    const mchan_t *c = &g_ch[v->mus_ch];
    int note = v->note;
    if (!(v->instr->flags & GM_FIXED))
        note += v->instr->v[v->which].base_note_offset;
    while (note < 0) note += 12;
    while (note > 95) note -= 12;
    /* DMX's pitch: one octave above the MIDI number */
    int p = 32 * note + 384 + c->bend;
    if (v->which)
        p += (v->instr->fine_tuning / 2) - 64;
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
    const gm_voice_t *gv = &v->instr->v[v->which];
    unsigned mv = 2u * (g_vmap[g_ch[v->mus_ch].vol] + 1u);
    unsigned full = (g_vmap[v->vel] * mv) >> 9;
    unsigned car = 0x3Fu - (full > 0x3Fu ? 0x3Fu : full);
    uint8_t reg = (uint8_t)(car | (gv->car.scale & 0xC0u));
    if (reg == v->car_lvl) return;
    v->car_lvl = reg;
    opl_w(v->bank, (uint8_t)(0x40 + v->car_op), reg);
    if ((gv->feedback & 1u) && gv->mod.level != 0x3F) {
        unsigned mod = gv->mod.level;
        if (mod < car) mod = car;
        uint8_t mreg = (uint8_t)(mod | (gv->mod.scale & 0xC0u));
        if (mreg != v->mod_lvl) {
            v->mod_lvl = mreg;
            opl_w(v->bank, (uint8_t)(0x40 + v->mod_op), mreg);
        }
    }
}

static uint8_t pan_bits(int mus_ch)
{
    if (!g_opl3) return 0;
    unsigned pan = g_ch[mus_ch].pan;
    if (pan < 48) return 0x10;          /* left */
    if (pan > 80) return 0x20;          /* right */
    return 0x30;
}

static void voice_c0(voice_t *v)
{
    const gm_voice_t *gv = &v->instr->v[v->which];
    uint8_t c0 = (uint8_t)((gv->feedback & 0x0Fu) | pan_bits(v->mus_ch));
    if (c0 == v->c0) return;
    v->c0 = c0;
    opl_w(v->bank, (uint8_t)(0xC0 + v->ch), c0);
}

static void voice_patch(voice_t *v)
{
    const gm_voice_t *gv = &v->instr->v[v->which];
    if (v->loaded == v->instr && v->loaded_which == v->which) return;
    v->loaded = v->instr;
    v->loaded_which = v->which;
    uint8_t m = v->mod_op, c = v->car_op, b = v->bank;
    /* the carrier silent first, so the new patch never sounds at the old level */
    opl_w(b, (uint8_t)(0x40 + c), (uint8_t)((gv->car.scale & 0xC0u) | 0x3Fu));
    opl_w(b, (uint8_t)(0x20 + m), gv->mod.tremolo);
    opl_w(b, (uint8_t)(0x40 + m), (uint8_t)(gv->mod.scale | gv->mod.level));
    opl_w(b, (uint8_t)(0x60 + m), gv->mod.attack);
    opl_w(b, (uint8_t)(0x80 + m), gv->mod.sustain);
    opl_w(b, (uint8_t)(0xE0 + m), gv->mod.waveform);
    opl_w(b, (uint8_t)(0x20 + c), gv->car.tremolo);
    opl_w(b, (uint8_t)(0x60 + c), gv->car.attack);
    opl_w(b, (uint8_t)(0x80 + c), gv->car.sustain);
    opl_w(b, (uint8_t)(0xE0 + c), gv->car.waveform);
    v->car_lvl = 0xFF;
    v->mod_lvl = (uint8_t)(gv->mod.scale | gv->mod.level);
    v->c0 = 0xFF;
}

static void voice_keyoff(voice_t *v)
{
    opl_w(v->bank, (uint8_t)(0xB0 + v->ch), (uint8_t)(v->freq >> 8));
}

static void voice_free(voice_t *v)
{
    v->mus_ch = -1;
    v->age = ++g_age;                   /* free voices are reused oldest first */
}

static voice_t *voice_get(void)
{
    voice_t *best = NULL;
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        if (v->mus_ch < 0 && (!best || v->age < best->age)) best = v;
    }
    if (best) return best;
    for (int i = 0; i < g_nv; i++) {    /* none free: steal the oldest */
        voice_t *v = &g_v[i];
        if (!best || v->age < best->age) best = v;
    }
    voice_keyoff(best);
    voice_free(best);
    return best;
}

static void voice_on(int c, int key, int note, int vel,
                     const gm_instr_t *in, int which)
{
    voice_t *v = voice_get();
    v->mus_ch = (int8_t)c;
    v->key = (uint8_t)key;
    v->note = (uint8_t)note;
    v->vel = (uint8_t)(vel > 127 ? 127 : vel);
    v->instr = in;
    v->which = (uint8_t)which;
    v->age = ++g_age;
    voice_patch(v);
    voice_level(v);
    voice_c0(v);
    v->freq = voice_freq(v);
    opl_w(v->bank, (uint8_t)(0xA0 + v->ch), (uint8_t)(v->freq & 0xFF));
    opl_w(v->bank, (uint8_t)(0xB0 + v->ch), (uint8_t)((v->freq >> 8) | 0x20));
}

static void note_on(int c, int key, int vel)
{
    const gm_instr_t *in;
    if (c == 15) {
        if (key < 35 || key > 81) return;
        in = &g_gm[128 + key - 35];
    } else {
        in = &g_gm[g_ch[c].instr];
    }
    int note = (in->flags & GM_FIXED) ? in->fixed_note : key;
    voice_on(c, key, note, vel, in, 0);
    if ((in->flags & GM_2VOICE) && g_opl3)
        voice_on(c, key, note, vel, in, 1);
}

static void note_off(int c, int key)
{
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        if (v->mus_ch == c && v->key == key) {
            voice_keyoff(v);
            voice_free(v);
        }
    }
}

static void chan_off(int c)
{
    for (int i = 0; i < g_nv; i++)
        if (g_v[i].mus_ch == c) {
            voice_keyoff(&g_v[i]);
            voice_free(&g_v[i]);
        }
}

static void chan_volume(int c)
{
    g_ch[c].vol = (uint8_t)((g_ch[c].vol_base * g_mvol) / 127);
    for (int i = 0; i < g_nv; i++)
        if (g_v[i].mus_ch == c) voice_level(&g_v[i]);
}

static void chan_bend(int c, int val)
{
    g_ch[c].bend = (int8_t)((val / 2) - 64);
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        if (v->mus_ch != c) continue;
        uint16_t f = voice_freq(v);
        if (f == v->freq) continue;
        v->freq = f;
        opl_w(v->bank, (uint8_t)(0xA0 + v->ch), (uint8_t)(f & 0xFF));
        opl_w(v->bank, (uint8_t)(0xB0 + v->ch), (uint8_t)((f >> 8) | 0x20));
    }
}

static void chans_reset(void)
{
    for (int c = 0; c < 16; c++) {
        g_ch[c].instr = 0;
        g_ch[c].vol_base = 100;
        g_ch[c].pan = 64;
        g_ch[c].bend = 0;
        g_ch[c].last_vel = 127;
        g_ch[c].vol = (uint8_t)((100 * g_mvol) / 127);
    }
}

/* everything queued dropped, every voice keyed off at once (141.6.3) */
static void flush_all_off(void)
{
    g_q.flush_to = g_q.head;
    g_q.flush_seq = (uint16_t)(g_q.flush_seq + 1);
    g_wflags = OS88_MQF_NOW;
    g_wtime = g_now;
    for (int i = 0; i < g_nv; i++) {
        voice_t *v = &g_v[i];
        voice_keyoff(v);
        if (v->mus_ch >= 0) voice_free(v);
        v->loaded = NULL;               /* the dropped writes may have held it */
        v->car_lvl = v->mod_lvl = v->c0 = 0xFF;
    }
    g_wflags = 0;
}

/* --- the sequencer -------------------------------------------------------------- */

static int mus_byte(uint8_t *b)
{
    if (g_pos >= g_song->start + g_song->slen || g_pos >= g_song->len) return 0;
    *b = g_song->data[g_pos++];
    return 1;
}

static void song_advance(uint32_t ticks)
{
    if (ticks > 0x100000u) ticks = 0x100000u;
    uint32_t f = g_frac + ticks * (OS88_PIT_HZ % 140u);
    g_song_time += ticks * (OS88_PIT_HZ / 140u) + f / 140u;
    g_frac = f % 140u;
}

/* one group of events (up to and including the one carrying a delay).
 * 0 = the song ended */
static int mus_step(void)
{
    uint8_t ev, b1, b2;
    g_wtime = g_song_time;
    g_wflags = 0;
    for (;;) {
        if (!mus_byte(&ev)) goto end;
        int c = ev & 0x0F, type = (ev >> 4) & 7;
        switch (type) {
        case 0:                         /* release note */
            if (!mus_byte(&b1)) goto end;
            note_off(c, b1 & 0x7F);
            break;
        case 1:                         /* play note */
            if (!mus_byte(&b1)) goto end;
            if (b1 & 0x80) {
                if (!mus_byte(&b2)) goto end;
                g_ch[c].last_vel = b2 & 0x7F;
            }
            note_on(c, b1 & 0x7F, g_ch[c].last_vel);
            break;
        case 2:                         /* pitch bend */
            if (!mus_byte(&b1)) goto end;
            chan_bend(c, b1);
            break;
        case 3:                         /* system event */
            if (!mus_byte(&b1)) goto end;
            if (b1 == 10 || b1 == 11) chan_off(c);
            else if (b1 == 14) {
                g_ch[c].bend = 0;
                g_ch[c].vol_base = 100;
                g_ch[c].pan = 64;
                chan_volume(c);
            }
            break;
        case 4:                         /* controller */
            if (!mus_byte(&b1) || !mus_byte(&b2)) goto end;
            b2 &= 0x7F;
            if (b1 == 0) g_ch[c].instr = b2;
            else if (b1 == 3) { g_ch[c].vol_base = b2; chan_volume(c); }
            else if (b1 == 4) {
                g_ch[c].pan = b2;
                for (int i = 0; i < g_nv; i++)
                    if (g_v[i].mus_ch == c) voice_c0(&g_v[i]);
            }
            break;
        case 5:                         /* end of measure */
            break;
        case 6:                         /* score end */
            goto end;
        default:                        /* unused: one byte */
            if (!mus_byte(&b1)) goto end;
            break;
        }
        if (ev & 0x80) {                /* the delay that ends the group */
            uint32_t d = 0;
            do {
                if (!mus_byte(&b1)) goto end;
                d = (d << 7) | (b1 & 0x7Fu);
            } while (b1 & 0x80);
            song_advance(d);
            return 1;
        }
    }
end:
    if (g_looping) {
        g_pos = g_song->start;
        return 1;
    }
    for (int c = 0; c < 16; c++) chan_off(c);
    g_playing = 0;
    return 0;
}

/* the timing report (SPEC.md 141.6.3): every 10 s, the pump's worst
 * lateness, on port E9h - what row doomsound reads */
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
    if (!g_ready || !g_playing || g_paused || !g_song) return;
    if ((int32_t)(g_song_time - now) < -(int32_t)REBASE_COUNTS) {
        g_song_time = now;              /* a stall: late, never a burst */
        g_frac = 0;
    }
    unsigned guard = 0;
    while ((int32_t)(g_song_time - (now + LEAD_COUNTS)) <= 0) {
        if (q_free() < Q_SPARE) break;
        uint32_t before = g_song_time;
        if (!mus_step()) break;
        /* a looped empty song (no delay at all) must not spin */
        if (g_song_time == before && ++guard > 4096) break;
    }
}

/* --- DG_music_module -------------------------------------------------------------- */

static boolean mus_init(void)
{
    const os88_sndinfo_t *si;
    os88_snd_open();
    si = os88_snd_info();
    if (!si->fm) return false;
    int lump = W_CheckNumForName("GENMIDI");
    if (lump < 0 || W_LumpLength(lump) < 8 + GM_INSTRS * (int)sizeof(gm_instr_t))
        return false;
    const uint8_t *p = W_CacheLumpNum(lump, PU_STATIC);
    if (memcmp(p, "#OPL_II#", 8) != 0) return false;
    g_gm = (const gm_instr_t *)(p + 8);

    g_opl3 = si->fm == OS88_SND_OPL3 && si->fm_chans >= 17;
    g_nv = 0;
    for (int bank = 0; bank < (g_opl3 ? 2 : 1); bank++)
        for (int ch = 0; ch < 9; ch++) {
            if (bank == 0 && ch == 8) continue;   /* the system beep's */
            if (g_nv >= MAX_VOICES || g_nv >= si->fm_chans) break;
            voice_t *v = &g_v[g_nv++];
            memset(v, 0, sizeof(*v));
            v->bank = (uint8_t)bank;
            v->ch = (uint8_t)ch;
            v->mod_op = g_op1[ch];
            v->car_op = (uint8_t)(g_op1[ch] + 3);
            v->mus_ch = -1;
            v->car_lvl = v->mod_lvl = v->c0 = 0xFF;
        }
    chans_reset();
    g_ready = 1;
    return true;
}

static void mus_stop(void)
{
    if (!g_ready) return;
    g_playing = 0;
    flush_all_off();
}

static void mus_shutdown(void)
{
    mus_stop();
    g_ready = 0;
    os88_snd_close();
}

static void mus_volume(int volume)
{
    if (volume < 0) volume = 0;
    if (volume > 127) volume = 127;
    g_mvol = volume;
    if (!g_ready) return;
    g_wtime = g_playing ? g_song_time : g_now;
    g_wflags = g_playing ? 0 : OS88_MQF_NOW;
    for (int c = 0; c < 16; c++) chan_volume(c);
    g_wflags = 0;
}

static void mus_pause(void)
{
    if (!g_ready || g_paused) return;
    g_paused = 1;
    flush_all_off();
}

static void mus_resume(void)
{
    if (!g_ready || !g_paused) return;
    g_paused = 0;
    g_song_time = g_now;
    g_frac = 0;
}

static void *mus_register(void *data, int len)
{
    const uint8_t *p = data;
    if (len < 16 || memcmp(p, "MUS\x1a", 4) != 0) return NULL;
    uint32_t slen = p[4] | (p[5] << 8), start = p[6] | (p[7] << 8);
    if (start >= (uint32_t)len) return NULL;
    song_t *s = Z_Malloc(sizeof(*s), PU_STATIC, 0);
    s->data = p;
    s->len = (uint32_t)len;
    s->start = start;
    s->slen = slen;
    return s;
}

static void mus_unregister(void *handle)
{
    if (!handle) return;
    if (handle == g_song) {
        mus_stop();
        g_song = NULL;
    }
    Z_Free(handle);
}

static void mus_play(void *handle, boolean looping)
{
    if (!g_ready || !handle) return;
    mus_stop();
    g_song = handle;
    g_pos = g_song->start;
    g_looping = looping ? 1 : 0;
    g_paused = 0;
    chans_reset();
    g_song_time = g_now + OS88_PIT_HZ / 100;
    g_frac = 0;
    g_playing = 1;
}

static boolean mus_playing(void)
{
    return g_playing ? true : false;
}

static void mus_poll(void)
{
    os88_audio_poll();
}

static snddevice_t g_mus_devices[] = {
    SNDDEVICE_ADLIB, SNDDEVICE_SB, SNDDEVICE_PAS, SNDDEVICE_GUS,
    SNDDEVICE_WAVEBLASTER, SNDDEVICE_SOUNDCANVAS, SNDDEVICE_GENMIDI,
    SNDDEVICE_AWE32,
};

music_module_t DG_music_module = {
    g_mus_devices,
    (int)(sizeof(g_mus_devices) / sizeof(g_mus_devices[0])),
    mus_init,
    mus_shutdown,
    mus_volume,
    mus_pause,
    mus_resume,
    mus_register,
    mus_unregister,
    mus_play,
    mus_stop,
    mus_playing,
    mus_poll,
};
