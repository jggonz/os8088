#ifndef OS88DOOM_H
#define OS88DOOM_H

#include <stdint.h>

/* Fixed entry point of SEG_CALL32's host callback trampoline (SPEC.md 141.2) */
#define OS88_HOSTCALL_ADDR  0x00000900u

typedef uint32_t (*os88_hostcall_fn)(uint32_t fn, uint32_t a1, uint32_t a2, uint32_t a3);

static inline uint32_t os88_hostcall(uint32_t fn, uint32_t a1, uint32_t a2, uint32_t a3)
{
    return ((os88_hostcall_fn)OS88_HOSTCALL_ADDR)(fn, a1, a2, a3);
}

/* Hostcall function IDs (mirrored in apps/doom/doom.asm) */
#define HC_LOG          1u  /* a1 = str flat ptr, a2 = len */
#define HC_GET_TICKS_MS 2u  /* -> ms since launch */
#define HC_YIELD        3u  /* a1 = ms (0 = yield) */
#define HC_FILE_OPEN    4u  /* a1 = &os88_open_req_t -> handle (1..8) or 0 */
#define HC_FILE_READ    5u  /* a1 = &os88_io_req_t -> bytes read */
#define HC_FILE_WRITE   6u  /* a1 = &os88_io_req_t -> bytes written */
#define HC_FILE_CLOSE   7u  /* a1 = handle */
#define HC_POLL_INPUT   8u  /* a1 = &os88_input_t -> flags */
#define HC_PRESENT      9u  /* a1 = &os88_present_t -> 0 */
#define HC_GET_INFO     10u /* a1 = &os88_sysinfo_t -> 0 */
#define HC_SET_TITLE    11u /* a1 = str flat ptr */
#define HC_EXIT         12u /* a1 = exit code, a2 = err msg flat ptr (or 0) */
#define HC_FILE_EXISTS  13u /* a1 = name flat ptr -> 1 if exists, 0 if not */
#define HC_SND_OPEN     14u /* a1 = &os88_sndinfo_t (musq set) -> 0, filled (SPEC.md 141.6) */
#define HC_SND_CLOSE    15u /* -> 0: stream closed, ring freed, FM given back */
#define HC_AUDIO_POLL   16u /* -> pit_now (838ns counts), after pumping the music queue */
#define HC_SND_KICK     17u /* a1 = ring total -> verb-3 state (resumed when it was UNDER) */

/* Display pixel formats sent to HC_PRESENT */
#define OS88_FMT_VGA13  0u  /* 320x200x8bpp raw DOOM indices -> Mode 13h A000:0 + DAC */
#define OS88_FMT_VESA8  1u  /* 320x200x8bpp remapped 16..255 -> OSAPI_GFX_BLITD */
#define OS88_FMT_VGA4   2u  /* 320x200x4bpp packed nibbles   -> OSAPI_GFX_BLIT4 */
#define OS88_FMT_MONO1  3u  /* 320x200x1bpp MSB-first bits   -> OSAPI_GFX_BLIT1 */

/* Input flags returned by HC_POLL_INPUT */
#define OS88_IN_FOCUSED     0x01u
#define OS88_IN_FSX         0x02u
#define OS88_IN_QUIT        0x04u
#define OS88_IN_MODECHG     0x08u
#define OS88_IN_PAUSE_TOG   0x10u

/* Entry command codes passed in arg0 to os88_doom_main(uint32_t cmd) */
#define DOOM_CMD_INIT       0u
#define DOOM_CMD_STEP       1u  /* run one Doom tic (or render pending frame) */
#define DOOM_CMD_FSX_LOOP   2u  /* run fullscreen loop until Alt+Enter or quit */

typedef struct {
    uint32_t arena_bytes;   /* +0:  total flat arena bytes */
    uint32_t bss_end;       /* +4:  end of BSS (= heap start) */
    uint32_t stack_bottom;  /* +8:  lowest usable stack address (= heap limit) */
    uint8_t  vid_kind;      /* +12: VID_VGA(0)/HERC(1)/CGA(2)/EGA(3)/VESA(4) */
    uint8_t  vid_bpp;       /* +13: 1, 4, 8, or 16 */
    uint8_t  in_fsx;        /* +14: 1 if currently in FSXM_VGA13 bracket */
    uint8_t  has_x87;       /* +15: 1 if OSAPI_CPU_INFO reported CPU_F_X87 */
    char     wad_name[32];  /* +16: discovered IWAD 8.3 name (NUL-terminated) */
} os88_sysinfo_t;

typedef struct {
    uint32_t name_ptr;      /* +0:  flat ptr to NUL filename */
    uint32_t mode;          /* +4:  0 = read, 1 = write/create */
    uint32_t out_size;      /* +8:  filled by host with file size in bytes */
} os88_open_req_t;

typedef struct {
    uint32_t handle;        /* +0:  1..8 */
    uint32_t offset;        /* +4:  file byte offset */
    uint32_t buf_ptr;       /* +8:  flat ptr (64KB-window safe chunk) */
    uint32_t len;           /* +12: bytes to transfer (<= 32768) */
} os88_io_req_t;

typedef struct {
    uint8_t  keymap[16];    /* +0:  OSAPI_KEY_MAP 128-bit scancode bitmap */
    int16_t  mouse_dx;      /* +16: relative mickeys X */
    int16_t  mouse_dy;      /* +18: relative mickeys Y */
    uint8_t  mouse_btn;     /* +20: bit 0 left, bit 1 right */
    uint8_t  flags;         /* +21: OS88_IN_* */
    uint8_t  vid_kind;      /* +22: current window display VID_* */
    uint8_t  vid_bpp;       /* +23: current window display bpp */
} os88_input_t;

typedef struct {
    uint32_t fb_ptr;        /* +0:  64KB-aligned flat ptr to formatted framebuffer */
    uint32_t pal_ptr;       /* +4:  flat ptr to palette bytes (768B RGB for VGA13/VESA8) */
    uint8_t  fmt;           /* +8:  OS88_FMT_* */
    uint8_t  pal_dirty;     /* +9:  1 if palette changed since last present */
    uint8_t  pad[2];        /* +10 */
} os88_present_t;

/* --- Sound (SPEC.md 141.6) ------------------------------------------------ */
#define OS88_SND_FMT_STEREO 1u  /* SND_FMT_STEREO */
#define OS88_SND_FMT_16     2u  /* SND_FMT_16 */
#define OS88_SND_OPL2       2u  /* SND_OPL2 */
#define OS88_SND_OPL3       3u  /* SND_OPL3 */
#define OS88_SND_ST_PLAYING 0u
#define OS88_SND_ST_UNDER   1u
#define OS88_SND_ST_ENDED   2u
#define OS88_PIT_HZ         1193182u

typedef struct {
    uint8_t  pcm;           /* +0:  1 = the effects stream is open */
    uint8_t  fmt;           /* +1:  OS88_SND_FMT_* bits */
    uint8_t  frame_shift;   /* +2:  bytes a frame = 1 << this */
    uint8_t  fm;            /* +3:  0 / OS88_SND_OPL2 / OS88_SND_OPL3 */
    uint16_t rate;          /* +4:  Hz */
    uint16_t ring_sel;      /* +6:  the ring's selector (ring at :0) */
    uint16_t ring_len;      /* +8:  RL, a power of two; the control words follow */
    uint16_t block;         /* +10: the card's block in bytes */
    uint16_t total0;        /* +12: bytes of silence the open staged */
    uint8_t  fm_chans;      /* +14: FM channels the claim granted */
    uint8_t  pad;           /* +15 */
    uint32_t musq;          /* +16: in - flat address of the os88_musq_t */
    uint32_t rsv[3];        /* +20 */
} os88_sndinfo_t;

/* The music queue (SPEC.md 141.6.3): 32KB, 32KB-aligned, so inside one arena
 * window. The producer (os88mus.c) moves head and the flush pair; the host's
 * pump (dm_mpump) moves tail. Times are pit_now counts. */
#define OS88_MQ_N       4094u
#define OS88_MQF_NOW    1u      /* play at once, whatever the time */
typedef struct {
    uint32_t time;          /* +0 */
    uint8_t  reg;           /* +4 */
    uint8_t  val;           /* +5 */
    uint8_t  bank;          /* +6: 0 or 1 */
    uint8_t  flags;         /* +7: OS88_MQF_* */
} os88_mqent_t;
typedef struct {
    volatile uint16_t head;      /* +0 */
    volatile uint16_t tail;      /* +2 */
    uint16_t          n;         /* +4: OS88_MQ_N */
    volatile uint16_t flush_to;  /* +6 */
    volatile uint16_t flush_seq; /* +8 */
    volatile uint16_t late;      /* +10: the pump's worst lateness since the
                                  * producer cleared it, in 64-count units */
    volatile uint16_t late_n;    /* +12: writes played over 50 ms late since */
    uint16_t          pad;       /* +14 */
    os88_mqent_t      e[OS88_MQ_N]; /* +16 */
} os88_musq_t;

/* os88snd.c */
int  os88_snd_open(void);           /* once; 1 = HC_SND_OPEN ran */
const os88_sndinfo_t *os88_snd_info(void);
void os88_snd_close(void);
void os88_audio_poll(void);         /* feed the ring, fill the music queue */
/* os88mus.c */
os88_musq_t *os88_mus_queue(void);
void os88_mus_produce(uint32_t now);

void os88_libc_init(uint32_t heap_start, uint32_t heap_end);

/* os88float.c (SPEC.md 141.3.1): pick the coprocessor or the integer path
 * once, before any float operation; and %f's formatter for printf. */
void os88_float_init(int have_x87);
int  os88_fmt_double(char *buf, double x, int prec);
void os88_log(const char *s);

#endif /* OS88DOOM_H */
