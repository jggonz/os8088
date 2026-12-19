#ifndef VXC_RENDER_H
#define VXC_RENDER_H

#include <stdint.h>

#define VXC_FB_W        320u
#define VXC_FB_H        200u
#define VXC_COCKPIT_Y   148u
#define VXC_COCKPIT_H   52u
#define VXC_MAX_SLICES  96u
#define VXC_YCLIP_BUCKETS 16u

/* 64KB-aligned primary 320x200x8bpp framebuffer (directly blitted to Mode 13h) */
extern uint8_t g_fb[65536];
/* 64KB-aligned staging buffer for windowed formats (VESA8 / VGA4 / MONO1) */
extern uint8_t g_stage_win[65536];

/* Shared slice parameter block passed to C or i386 ASM slice loops */
typedef struct {
    uint8_t       *fb;          /* +0:  g_fb */
    uint8_t       *ybuf;        /* +4:  ybuf[320] */
    const uint16_t *map;        /* +8:  g_terrain or g_mipmap */
    const int16_t *hproj;       /* +12: h_proj[slice][0..255] */
    const uint8_t *fog;         /* +16: g_fog[band][0..255] */
    uint32_t       u;           /* +20: 9.23 fixed-point start U */
    uint32_t       v;           /* +24: 9.23 fixed-point start V */
    uint32_t       du;          /* +28: 9.23 fixed-point step dU */
    uint32_t       dv;          /* +32: 9.23 fixed-point step dV */
    int32_t        base_y;      /* +36: horizon + camera altitude term */
    int32_t        x_start;     /* +40: active start column (in slice cols) */
    int32_t        x_end;       /* +44: active end column (exclusive) */
    int32_t        open_cols;   /* +48: in/out count of columns with ybuf > 0 */
    int32_t        max_ybuf;    /* +52: in/out max(ybuf[x]) across active span */
} vxc_slice_params_t;

/* Per-frame timing breakdown (microseconds) */
typedef struct {
    uint32_t terrain_us;
    uint32_t sky_us;
    uint32_t sprites_us;
    uint32_t hud_us;
    uint32_t blit_us;
    uint32_t total_us;
    uint32_t fps_x10;           /* e.g. 142 = 14.2 fps */
} vxc_perf_t;

extern vxc_perf_t g_perf;

void vxc_render_init(void);
void vxc_render_palette_changed(void);
void vxc_render_invalidate_cockpit(void);
void vxc_render_frame(uint32_t (*clock_fn)(void), void (*poll_fn)(void), uint8_t height);

/* Present g_fb to windowed buffer (VESA8/VGA4/MONO1) or Mode 13h */
void vxc_render_present_windowed(uint8_t vid_kind, uint8_t vid_bpp,
                                 uint8_t force_pal);
void vxc_render_present_fsx(uint16_t fsi_seg, uint8_t force_pal,
                            int use_direct_vram);

/* Pixel-testable slice/sky C reference entry points */
void vxc_render_slice_320_c(vxc_slice_params_t *p);
void vxc_render_slice_320_mip_c(vxc_slice_params_t *p);
void vxc_render_slice_160_c(vxc_slice_params_t *p);
void vxc_render_slice_160_mip_c(vxc_slice_params_t *p);
void vxc_sky_fill_320_c(uint8_t *fb, const uint8_t *ybuf,
                        const uint8_t *sky, uint32_t yaw_col);
void vxc_sky_fill_160_c(uint8_t *fb, const uint8_t *ybuf,
                        const uint8_t *sky, uint32_t yaw_col);

/* Pure-386 ASM optimized routines (vxc_asm.S) */
#ifdef VXC_HAVE_ASM
void vxc_render_slice_320_asm(vxc_slice_params_t *p);
void vxc_render_slice_320_mip_asm(vxc_slice_params_t *p);
void vxc_render_slice_160_asm(vxc_slice_params_t *p);
void vxc_render_slice_160_mip_asm(vxc_slice_params_t *p);
void vxc_sky_fill_320_asm(uint8_t *fb, const uint8_t *ybuf,
                          const uint8_t *sky, uint32_t yaw_col);
void vxc_sky_fill_160_asm(uint8_t *fb, const uint8_t *ybuf,
                          const uint8_t *sky, uint32_t yaw_col);
void vxc_vga13_blit_rect_asm(uint16_t fsi_seg, const uint8_t *src,
                             uint32_t y_start, uint32_t x_start_dwords,
                             uint32_t dwords_per_row, uint32_t rows);
void vxc_dither_vga4_asm(uint8_t *dst, const uint8_t *src,
                         const uint8_t *lut_hi, const uint8_t *lut_lo);
#endif

/* Direct access to ybuf for host unit testing */
extern uint8_t g_ybuf[VXC_FB_W];

#endif /* VXC_RENDER_H */
