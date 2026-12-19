#ifndef VXC_HOST_H
#define VXC_HOST_H

#include <stdint.h>

/* Fixed entry point of SEG_CALL32's host callback trampoline (SPEC.md 141.2) */
#define OS88_HOSTCALL_ADDR  0x00000900u

typedef uint32_t (*os88_hostcall_fn)(uint32_t fn, uint32_t a1, uint32_t a2, uint32_t a3);

#ifdef VXC_HOST_TEST
extern uint32_t os88_hostcall(uint32_t fn, uint32_t a1, uint32_t a2, uint32_t a3);
#else
static inline uint32_t os88_hostcall(uint32_t fn, uint32_t a1, uint32_t a2, uint32_t a3)
{
    return ((os88_hostcall_fn)OS88_HOSTCALL_ADDR)(fn, a1, a2, a3);
}
#endif

/* Hostcall function IDs (mirrored in apps/voxelcop/voxelcop.asm) */
#define HC_LOG          1u  /* a1 = str flat ptr, a2 = len */
#define HC_GET_TICKS_MS 2u  /* -> ms since launch */
#define HC_YIELD        3u  /* a1 = ms (0 = yield) */
#define HC_POLL_INPUT   8u  /* a1 = &vc_input_t -> flags */
#define HC_PRESENT      9u  /* a1 = &vc_present_t -> 0 */
#define HC_GET_INFO     10u /* a1 = &vc_sysinfo_t -> 0 */
#define HC_SET_TITLE    11u /* a1 = str flat ptr */
#define HC_EXIT         12u /* a1 = exit code, a2 = err msg flat ptr (or 0) */
#define HC_SND_OPEN     14u /* a1 = &vc_sndinfo_t (musq set) -> 0, filled */
#define HC_SND_CLOSE    15u /* -> 0: stream closed, ring freed, FM given back */
#define HC_AUDIO_POLL   16u /* -> pit_now (1,193,182 Hz counts) after OPL pump */
#define HC_SND_KICK     17u /* a1 = ring total -> verb-3 stream state */
#define HC_SET_PAL      18u /* a1 = pal768_ptr (6-bit RGB) -> vsync + DAC out */

/* Display pixel formats sent to HC_PRESENT */
#define VC_FMT_VGA13    0u  /* 320x200x8bpp raw indices -> Mode 13h A000:0 + DAC */
#define VC_FMT_VESA8    1u  /* 320x200x8bpp remapped 16..255 -> OSAPI_GFX_BLITD */
#define VC_FMT_VGA4     2u  /* 320x200x4bpp packed nibbles   -> OSAPI_GFX_BLIT4 */
#define VC_FMT_MONO1    3u  /* 320x200x1bpp MSB-first bits   -> OSAPI_GFX_BLIT1 */

/* Input flags returned by HC_POLL_INPUT */
#define VC_IN_FOCUSED     0x01u
#define VC_IN_FSX         0x02u
#define VC_IN_QUIT        0x04u
#define VC_IN_MODECHG     0x08u
#define VC_IN_PAUSE_TOG   0x10u
#define VC_IN_BENCH_REQ   0x20u
#define VC_IN_MISSION_REQ 0x40u

/* Entry command codes passed in arg0 to vxc_main(uint32_t cmd) */
#define VXC_CMD_INIT      0u
#define VXC_CMD_STEP      1u
#define VXC_CMD_FSX_LOOP  2u

/* Sound constants (SPEC.md 141.6, 146) */
#define VC_SND_FMT_STEREO 1u
#define VC_SND_FMT_16     2u
#define VC_SND_OPL2       2u
#define VC_SND_OPL3       3u
#define VC_SND_ST_PLAYING 0u
#define VC_SND_ST_UNDER   1u
#define VC_SND_ST_ENDED   2u
#define VC_PIT_HZ         1193182u

/* Joystick controller types (mirrored from apps/os88api.inc) */
#define VC_JOYT_2B      0u
#define VC_JOYT_2X2B    1u
#define VC_JOYT_4B      2u
#define VC_JOYT_FLIGHT  3u
#define VC_JOYT_CHFS    4u
#define VC_JOYT_TMFCS   5u

#define VC_JOYD_LEFT    1u
#define VC_JOYD_RIGHT   2u
#define VC_JOYD_UP      4u
#define VC_JOYD_DOWN    8u

/* CPU tier codes (mirrored from apps/os88api.inc) */
#define VC_CPU_8086     0u
#define VC_CPU_286      1u
#define VC_CPU_386      2u

typedef struct {
    uint32_t arena_bytes;   /* +0:  total flat arena bytes */
    uint32_t bss_end;       /* +4:  end of BSS */
    uint32_t stack_bottom;  /* +8:  lowest usable host stack address */
    uint8_t  vid_kind;      /* +12: VID_VGA(0)/HERC(1)/CGA(2)/EGA(3)/VESA(4) */
    uint8_t  vid_bpp;       /* +13: 1, 4, 8, or 16 */
    uint8_t  in_fsx;        /* +14: 1 if currently in FSXM_VGA13 bracket */
    uint8_t  cpu_tier;      /* +15: CPU_386 (2+) */
    uint8_t  has_joy;       /* +16: 1 if JOYSTICK.DRV attached */
    uint8_t  joy_type;      /* +17: JOYT_* */
    uint8_t  joy_axes;      /* +18: JOYA_* answering mask at launch */
    uint8_t  window_h;      /* +19: window content rows, 136 or 200 */
    uint8_t  pad[12];       /* +20..31 */
} vc_sysinfo_t;             /* 32 bytes */

typedef struct {
    uint8_t  keymap[16];    /* +0:  OSAPI_KEY_MAP 128-bit scancode bitmap */
    int16_t  mouse_dx;      /* +16: relative mickeys X */
    int16_t  mouse_dy;      /* +18: relative mickeys Y */
    uint8_t  mouse_btn;     /* +20: bit 0 left, bit 1 right */
    uint8_t  flags;         /* +21: VC_IN_* */
    uint8_t  vid_kind;      /* +22: current window display VID_* */
    uint8_t  vid_bpp;       /* +23: current window display bpp */
    uint16_t fsi_seg;       /* +24: Mode 13h VRAM selector when in_fsx, else 0 */
    uint8_t  mission_req;   /* +26: requested mission 0..3 when VC_IN_MISSION_REQ */
    uint8_t  pad;           /* +27 */
    int8_t   joy_x1;        /* +28: stick A X (-127..+127) */
    int8_t   joy_y1;        /* +29: stick A Y (-127..+127) */
    int8_t   joy_x2;        /* +30: stick B X / rudder (-127..+127) */
    int8_t   joy_y2;        /* +31: stick B Y / throttle (-127..+127) */
    uint8_t  joy_btn;       /* +32: buttons held (bits 0..3) */
    uint8_t  joy_press;     /* +33: button presses since last read */
    uint8_t  joy_dira;      /* +34: stick A JOYD_* */
    uint8_t  joy_hat;       /* +35: hat JOYD_* */
    uint8_t  joy_thr;       /* +36: flight throttle 0..255 */
    uint8_t  joy_rud;       /* +37: flight rudder 0..255 */
    uint8_t  joy_axes;      /* +38: JOYA_* answering mask */
    uint8_t  joy_type;      /* +39: JOYT_* */
    uint32_t pad2;          /* +40..43 */
} vc_input_t;               /* 44 bytes */

typedef struct {
    uint32_t fb_ptr;        /* +0:  64KB-aligned flat ptr to formatted framebuffer */
    uint32_t pal_ptr;       /* +4:  flat ptr to palette bytes (768B 6-bit or 720B 8-bit) */
    uint8_t  fmt;           /* +8:  VC_FMT_* */
    uint8_t  pal_dirty;     /* +9:  1 if palette changed since last present */
    uint8_t  pad[2];        /* +10..11 */
} vc_present_t;             /* 12 bytes */

typedef struct {
    uint8_t  pcm;           /* +0:  1 = effects stream open */
    uint8_t  fmt;           /* +1:  VC_SND_FMT_* */
    uint8_t  frame_shift;   /* +2:  bytes/frame = 1 << this */
    uint8_t  fm;            /* +3:  0 / VC_SND_OPL2 / VC_SND_OPL3 */
    uint16_t rate;          /* +4:  Hz (11025) */
    uint16_t ring_sel;      /* +6:  external DMA ring selector */
    uint16_t ring_len;      /* +8:  RL (power of two) */
    uint16_t block;         /* +10: card block size in bytes */
    uint16_t total0;        /* +12: silence staged at open */
    uint8_t  fm_chans;      /* +14: FM channels claimed */
    uint8_t  pad;           /* +15 */
    uint32_t musq;          /* +16: in - flat address of vc_musq_t */
    uint32_t rsv[3];        /* +20..31 */
} vc_sndinfo_t;             /* 32 bytes */

#define VC_MQ_N       4094u
#define VC_MQF_NOW    1u

typedef struct {
    uint32_t time;          /* +0 */
    uint8_t  reg;           /* +4 */
    uint8_t  val;           /* +5 */
    uint8_t  bank;          /* +6: 0 or 1 */
    uint8_t  flags;         /* +7: VC_MQF_* */
} vc_mqent_t;

typedef struct {
    volatile uint16_t head;      /* +0 */
    volatile uint16_t tail;      /* +2 */
    uint16_t          n;         /* +4: VC_MQ_N */
    volatile uint16_t flush_to;  /* +6 */
    volatile uint16_t flush_seq; /* +8 */
    volatile uint16_t late;      /* +10 */
    volatile uint16_t late_n;    /* +12 */
    uint16_t          pad;       /* +14 */
    vc_mqent_t        e[VC_MQ_N]; /* +16 */
} vc_musq_t;

#endif /* VXC_HOST_H */
