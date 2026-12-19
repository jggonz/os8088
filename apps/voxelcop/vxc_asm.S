/*
 * vxc_asm.S - Pure i386 assembly hot loops for VoxelCopter (SPEC.md 41.1, 146).
 *
 * STRICT 386 INTEGER ISA:
 *   - No 486+ instructions (no bswap, cmpxchg, xadd, cmov, cpuid, rdtsc, nopl).
 *   - No x87 FPU instructions.
 *   - System V i386 cdecl ABI: preserves ebx, esi, edi, ebp, es, ds.
 *   - Register-kept inner slice loop: u(esi), v(edi), ybuf_ptr(ebx),
 *     map(ebp), hproj(edx) stay live across occluded columns with zero spills!
 *   - Native 386 `shldl` for zero-mask 9.23 unsigned-wrap texel indexing.
 *   - Zero-mul `y * 320` via `lea (r,r,4), r; shll $6, r`.
 *   - 16-bit word writes in 160-wide mode (matches 386SX 16-bit bus!).
 *   - Zero-mul sky column stepping + 4x unrolled vertical span & sky fills.
 */

.text

/* Struct offsets of vxc_slice_params_t */
#define P_FB        0
#define P_YBUF      4
#define P_MAP       8
#define P_HPROJ     12
#define P_FOG       16
#define P_U         20
#define P_V         24
#define P_DU        28
#define P_DV        32
#define P_BASE_Y    36
#define P_X_START   40
#define P_X_END     44
#define P_OPEN_COLS 48
#define P_MAX_YBUF  52

/* Stack locals for register-kept slice loop */
#define L_NEW_MAX   0
#define L_OPEN      4
#define L_YBUF_END  8
#define L_BASE_Y    12
#define L_DU        16
#define L_DV        20
#define L_PARAM     24
#define L_FB_DELTA  28
#define L_FOG       32
#define L_HPROJ     36
#define L_MAP       40
#define L_SY        44
#define L_FRAME     48

/*
 * Macro defining all four slice renderers:
 *   name, is_160 (0=320w byte fill, 1=160w word fill), is_mip (0=512x512, 1=256x256)
 */
.macro SLICE_FUNC_CLEAN name, is_160, is_mip
.globl \name
\name:
    pushl   %ebp
    pushl   %edi
    pushl   %esi
    pushl   %ebx
    subl    $L_FRAME, %esp

    movl    (L_FRAME + 20)(%esp), %eax  /* eax = p */
    movl    %eax, L_PARAM(%esp)

    movl    P_FB(%eax), %ecx
    movl    P_YBUF(%eax), %ebx
    subl    %ebx, %ecx                  /* ecx = fb - ybuf */
    movl    %ecx, L_FB_DELTA(%esp)

    movl    P_FOG(%eax), %ecx
    movl    %ecx, L_FOG(%esp)
    movl    P_DU(%eax), %ecx
    movl    %ecx, L_DU(%esp)
    movl    P_DV(%eax), %ecx
    movl    %ecx, L_DV(%esp)
    movl    P_BASE_Y(%eax), %ecx
    movl    %ecx, L_BASE_Y(%esp)
    movl    P_OPEN_COLS(%eax), %ecx
    movl    %ecx, L_OPEN(%esp)
    movl    $0, L_NEW_MAX(%esp)

    movl    P_MAP(%eax), %ebp           /* ebp = map (kept live) */
    movl    %ebp, L_MAP(%esp)
    movl    P_HPROJ(%eax), %edx         /* edx = hproj (kept live) */
    movl    %edx, L_HPROJ(%esp)
    movl    P_U(%eax), %esi             /* esi = u (9.23, kept live) */
    movl    P_V(%eax), %edi             /* edi = v (9.23, kept live) */

    movl    P_X_END(%eax), %ecx
    movl    P_X_START(%eax), %eax
.if \is_160
    addl    %eax, %eax
    addl    %ecx, %ecx
.endif
    addl    %ebx, %ecx                  /* ecx = ybuf_end */
    movl    %ecx, L_YBUF_END(%esp)
    addl    %eax, %ebx                  /* ebx = ybuf_ptr (kept live) */

    cmpl    %ecx, %ebx
    jae     .Ld_\name

.Lc_\name:
    movzbl  (%ebx), %ecx                /* ecx = yold */
    testl   %ecx, %ecx
    jz      .Ln_\name

    /* Texel index via native 386 SHLD (zero masking!) */
    movl    %edi, %eax
.if \is_mip
    shrl    $24, %eax
    shldl   $8, %esi, %eax              /* ((v>>24)<<8) | (u>>24) */
.else
    shrl    $23, %eax
    shldl   $9, %esi, %eax              /* ((v>>23)<<9) | (u>>23) */
.endif
    movzbl  (%ebp, %eax, 2), %eax       /* height byte only */
    movswl  (%edx, %eax, 2), %eax       /* hproj[height] */

    /* Occlusion test: raw_sy >= yold  <=>  hproj + yold <= base_y */
    addl    %ecx, %eax
    cmpl    L_BASE_Y(%esp), %eax
    jle     .Lm_\name

    /* Visible! n = (hproj + yold) - base_y >= 1 */
    subl    L_BASE_Y(%esp), %eax
    cmpl    %ecx, %eax                  /* n >= yold => raw_sy <= 0 (clamp) */
    jae     .Lclamp_\name
    movl    %ecx, %edx
    subl    %eax, %edx                  /* edx = sy = yold - n (> 0) */
    jmp     .Lupd_\name

.Lclamp_\name:
    movl    %ecx, %eax                  /* n = yold */
    xorl    %edx, %edx                  /* sy = 0 */
    decl    L_OPEN(%esp)

.Lupd_\name:
    movl    %edx, L_SY(%esp)            /* save clamped sy */
    movl    %eax, %ecx                  /* ecx = n (>= 1) */

    /* Update ybuf (word write covers px and px+1 in 160w mode!) */
.if \is_160
    movb    %dl, %dh
    movw    %dx, (%ebx)
    movzbl  %dl, %edx
.else
    movb    %dl, (%ebx)
.endif

    /* dst = sy * 320 + ybuf_ptr + (fb - ybuf) (zero mul!) */
    lea     (%edx, %edx, 4), %edx
    shll    $6, %edx
    addl    %ebx, %edx
    addl    L_FB_DELTA(%esp), %edx      /* edx = dst */

    /* Color lookup + fog */
    movl    %edi, %eax
.if \is_mip
    shrl    $24, %eax
    shldl   $8, %esi, %eax
.else
    shrl    $23, %eax
    shldl   $9, %esi, %eax
.endif
    movzbl  1(%ebp, %eax, 2), %eax      /* color byte */
    movl    L_FOG(%esp), %ebp
    movzbl  (%ebp, %eax), %eax
.if \is_160
    movb    %al, %ah                    /* ax = cc (2 pixels packed!) */
.endif

    /* 4x unrolled vertical span fill */
    movl    %ecx, %ebp
    shrl    $2, %ecx
    jz      .Lt_\name
.Lu4_\name:
.if \is_160
    movw    %ax, (%edx)
    movw    %ax, 320(%edx)
    movw    %ax, 640(%edx)
    movw    %ax, 960(%edx)
.else
    movb    %al, (%edx)
    movb    %al, 320(%edx)
    movb    %al, 640(%edx)
    movb    %al, 960(%edx)
.endif
    addl    $1280, %edx
    decl    %ecx
    jnz     .Lu4_\name

.Lt_\name:
    andl    $3, %ebp
    jz      .Ldn_\name
.Lt1_\name:
.if \is_160
    movw    %ax, (%edx)
.else
    movb    %al, (%edx)
.endif
    addl    $320, %edx
    decl    %ebp
    jnz     .Lt1_\name

.Ldn_\name:
    movl    L_MAP(%esp), %ebp           /* restore map */
    movl    L_HPROJ(%esp), %edx         /* restore hproj */
    movl    L_SY(%esp), %ecx            /* ecx = new yold */

.Lm_\name:
    cmpl    L_NEW_MAX(%esp), %ecx
    jle     .Ln_\name
    movl    %ecx, L_NEW_MAX(%esp)
.Ln_\name:
    addl    L_DU(%esp), %esi
    addl    L_DV(%esp), %edi
    addl    $(1 + \is_160), %ebx
    cmpl    L_YBUF_END(%esp), %ebx
    jb      .Lc_\name

.Ld_\name:
    movl    L_PARAM(%esp), %eax
    movl    L_OPEN(%esp), %ecx
    movl    %ecx, P_OPEN_COLS(%eax)
    movl    L_NEW_MAX(%esp), %ecx
    movl    %ecx, P_MAX_YBUF(%eax)

    addl    $L_FRAME, %esp
    popl    %ebx
    popl    %esi
    popl    %edi
    popl    %ebp
    ret
.endm

SLICE_FUNC_CLEAN vxc_render_slice_320_asm,     0, 0
SLICE_FUNC_CLEAN vxc_render_slice_320_mip_asm, 0, 1
SLICE_FUNC_CLEAN vxc_render_slice_160_asm,     1, 0
SLICE_FUNC_CLEAN vxc_render_slice_160_mip_asm, 1, 1

/*
 * void vxc_sky_fill_320_asm(uint8_t *fb, const uint8_t *ybuf,
 *                           const uint8_t *sky, uint32_t yaw_col)
 *
 * Zero-overdraw, zero-mul column-major panoramic sky fill (rows 0..ybuf[x]-1).
 * Clamps row index to VXC_SKY_H - 1 (147) when cockpit is off (view_h=200).
 */
#define SKY_H    148
#define SKY_SIZE 37888   /* 256 * 148 */

.globl vxc_sky_fill_320_asm
vxc_sky_fill_320_asm:
    pushl   %ebp
    pushl   %edi
    pushl   %esi
    pushl   %ebx
    subl    $8, %esp                    /* [0]=sky_end, [4]=col_ptr */

    movl    28(%esp), %edx              /* fb */
    movl    32(%esp), %ebp              /* ybuf */
    movl    36(%esp), %esi              /* sky */
    leal    SKY_SIZE(%esi), %eax
    movl    %eax, 0(%esp)               /* sky_end */

    movl    40(%esp), %eax              /* yaw_col */
    andl    $255, %eax
    imul    $SKY_H, %eax, %eax
    addl    %eax, %esi
    movl    %esi, 4(%esp)               /* col_ptr */

    xorl    %ecx, %ecx                  /* x = 0..319 */

.Lsk320_col:
    movzbl  (%ebp, %ecx), %eax          /* eax = yh = ybuf[x] */
    testl   %eax, %eax
    jz      .Lsk320_next

    movl    4(%esp), %esi               /* esi = sky column */
    leal    (%edx, %ecx), %edi          /* edi = fb + x */

    pushl   %ecx
    cmpl    $SKY_H, %eax
    jbe     .Lsk320_fast

    /* Split: 148 unclamped rows + (yh - 148) horizon repeat */
    movl    %eax, %ecx
    subl    $SKY_H, %ecx
    pushl   %ecx
    movl    $(SKY_H / 4), %ecx
.Lsk320_sp4:
    movb    (%esi), %al
    movb    %al, (%edi)
    movb    1(%esi), %al
    movb    %al, 320(%edi)
    movb    2(%esi), %al
    movb    %al, 640(%edi)
    movb    3(%esi), %al
    movb    %al, 960(%edi)
    addl    $4, %esi
    addl    $1280, %edi
    decl    %ecx
    jnz     .Lsk320_sp4
    movb    -1(%esi), %al
    popl    %ecx
.Lsk320_ex:
    movb    %al, (%edi)
    addl    $320, %edi
    decl    %ecx
    jnz     .Lsk320_ex
    jmp     .Lsk320_donec

.Lsk320_fast:
    movl    %eax, %ecx
    shrl    $2, %eax
    jz      .Lsk320_ft
.Lsk320_f4:
    movb    (%esi), %bl
    movb    %bl, (%edi)
    movb    1(%esi), %bl
    movb    %bl, 320(%edi)
    movb    2(%esi), %bl
    movb    %bl, 640(%edi)
    movb    3(%esi), %bl
    movb    %bl, 960(%edi)
    addl    $4, %esi
    addl    $1280, %edi
    decl    %eax
    jnz     .Lsk320_f4

.Lsk320_ft:
    andl    $3, %ecx
    jz      .Lsk320_donec
.Lsk320_f1:
    movb    (%esi), %bl
    movb    %bl, (%edi)
    incl    %esi
    addl    $320, %edi
    decl    %ecx
    jnz     .Lsk320_f1

.Lsk320_donec:
    popl    %ecx
.Lsk320_next:
    /* Two screen pixels per sky column, with independent terrain clips. */
    testb   $1, %cl
    jz      .Lsk320_advance
    movl    4(%esp), %eax
    addl    $SKY_H, %eax
    cmpl    0(%esp), %eax
    jb      .Lsk320_nw
    subl    $SKY_SIZE, %eax
.Lsk320_nw:
    movl    %eax, 4(%esp)
.Lsk320_advance:
    incl    %ecx
    cmpl    $320, %ecx
    jl      .Lsk320_col

    addl    $8, %esp
    popl    %ebx
    popl    %esi
    popl    %edi
    popl    %ebp
    ret

/*
 * void vxc_sky_fill_160_asm(uint8_t *fb, const uint8_t *ybuf,
 *                           const uint8_t *sky, uint32_t yaw_col)
 */
.globl vxc_sky_fill_160_asm
vxc_sky_fill_160_asm:
    pushl   %ebp
    pushl   %edi
    pushl   %esi
    pushl   %ebx
    subl    $8, %esp                    /* [0]=sky_end, [4]=col_ptr */

    movl    36(%esp), %esi              /* sky */
    leal    SKY_SIZE(%esi), %eax
    movl    %eax, 0(%esp)               /* sky_end */

    movl    40(%esp), %eax              /* yaw_col */
    andl    $255, %eax
    imul    $SKY_H, %eax, %eax
    addl    %eax, %esi
    movl    %esi, 4(%esp)               /* col_ptr */

    xorl    %ecx, %ecx                  /* x = 0..159 */
.Lsk160_col:
    movl    32(%esp), %ebp              /* ybuf */
    leal    (%ecx, %ecx), %edi          /* px = x * 2 */
    movzbl  (%ebp, %edi), %eax          /* yh */
    testl   %eax, %eax
    jz      .Lsk160_next

    movl    4(%esp), %esi               /* src col */
    addl    28(%esp), %edi              /* dst = fb + px */

    cmpl    $SKY_H, %eax
    jbe     .Lsk160_fast
    movl    %eax, %ebp
    subl    $SKY_H, %ebp
    movl    $SKY_H, %edx
.Lsk160_c1:
    movb    (%esi), %al
    movb    %al, %ah
    movw    %ax, (%edi)
    incl    %esi
    addl    $320, %edi
    decl    %edx
    jnz     .Lsk160_c1
    movb    -1(%esi), %al
    movb    %al, %ah
.Lsk160_c2:
    movw    %ax, (%edi)
    addl    $320, %edi
    decl    %ebp
    jnz     .Lsk160_c2
    jmp     .Lsk160_next

.Lsk160_fast:
    movl    %eax, %ebp
    shrl    $2, %ebp
    jz      .Lsk160_ft
.Lsk160_f4:
    movb    (%esi), %bl
    movb    %bl, %bh
    movw    %bx, (%edi)
    movb    1(%esi), %bl
    movb    %bl, %bh
    movw    %bx, 320(%edi)
    movb    2(%esi), %bl
    movb    %bl, %bh
    movw    %bx, 640(%edi)
    movb    3(%esi), %bl
    movb    %bl, %bh
    movw    %bx, 960(%edi)
    addl    $4, %esi
    addl    $1280, %edi
    decl    %ebp
    jnz     .Lsk160_f4
.Lsk160_ft:
    andl    $3, %eax
    jz      .Lsk160_next
.Lsk160_f1:
    movb    (%esi), %bl
    movb    %bl, %bh
    movw    %bx, (%edi)
    incl    %esi
    addl    $320, %edi
    decl    %eax
    jnz     .Lsk160_f1

.Lsk160_next:
    movl    4(%esp), %eax
    addl    $SKY_H, %eax
    cmpl    0(%esp), %eax
    jb      .Lsk160_nw
    subl    $SKY_SIZE, %eax
.Lsk160_nw:
    movl    %eax, 4(%esp)
    incl    %ecx
    cmpl    $160, %ecx
    jl      .Lsk160_col

    addl    $8, %esp
    popl    %ebx
    popl    %esi
    popl    %edi
    popl    %ebp
    ret

/*
 * void vxc_vga13_blit_rect_asm(uint16_t fsi_seg, const uint8_t *src,
 *                              uint32_t y_start, uint32_t x_start_dwords,
 *                              uint32_t dwords_per_row, uint32_t rows)
 *
 * Direct 32-bit rep movsl into Mode 13h A000:0000 via ES = fsi_seg.
 */
.globl vxc_vga13_blit_rect_asm
vxc_vga13_blit_rect_asm:
    pushl   %ebp
    pushl   %edi
    pushl   %esi
    pushl   %ebx

    movl    20(%esp), %eax              /* fsi_seg */
    movl    24(%esp), %esi              /* src = g_fb */
    movl    28(%esp), %edi              /* y_start */
    movl    32(%esp), %ebx              /* x_start_dwords */
    movl    36(%esp), %edx              /* dwords_per_row */
    movl    40(%esp), %ebp              /* rows */

    testl   %ebp, %ebp
    jz      .Lbr_done
    testl   %edx, %edx
    jz      .Lbr_done

    lea     (%edi, %edi, 4), %edi
    shll    $6, %edi
    leal    (%edi, %ebx, 4), %edi
    addl    %edi, %esi

    pushl   %es
    movw    %ax, %es
    cld

    cmpl    $80, %edx
    jne     .Lbr_rect

    lea     (%ebp, %ebp, 4), %ecx       /* rows * 5 */
    shll    $4, %ecx                    /* rows * 80 dwords */
    rep movsl
    popl    %es
    jmp     .Lbr_done

.Lbr_rect:
    movl    %edx, %ebx
    shll    $2, %ebx
    movl    $320, %eax
    subl    %ebx, %eax
.Lbr_row:
    movl    %edx, %ecx
    rep movsl
    addl    %eax, %esi
    addl    %eax, %edi
    decl    %ebp
    jnz     .Lbr_row
    popl    %es

.Lbr_done:
    popl    %ebx
    popl    %esi
    popl    %edi
    popl    %ebp
    ret

/*
 * void vxc_dither_vga4_asm(uint8_t *dst, const uint8_t *src,
 *                          const uint8_t *lut_hi, const uint8_t *lut_lo)
 *
 * Fast 32-bit dword-packed 4x4 Bayer ordered dither for 320x200 -> 160x200 4bpp.
 */
.globl vxc_dither_vga4_asm
vxc_dither_vga4_asm:
    pushl   %ebp
    pushl   %edi
    pushl   %esi
    pushl   %ebx
    subl    $16, %esp

    movl    36(%esp), %edi              /* dst (32000 bytes) */
    movl    40(%esp), %esi              /* src (64000 bytes) */
    movl    44(%esp), %eax              /* lut_hi base */
    movl    %eax, 0(%esp)
    movl    48(%esp), %eax              /* lut_lo base */
    movl    %eax, 4(%esp)
    movl    $0, 8(%esp)                 /* y = 0..199 */

.Ld4_row:
    movl    8(%esp), %eax
    andl    $3, %eax
    shll    $10, %eax
    movl    0(%esp), %ebx
    addl    %eax, %ebx
    movl    4(%esp), %ebp
    addl    %eax, %ebp

    movl    $40, 12(%esp)
.Ld4_grp:
    movzbl  6(%esi), %eax
    movzbl  512(%ebx, %eax), %ecx
    movzbl  7(%esi), %eax
    orb     768(%ebp, %eax), %cl
    shll    $8, %ecx

    movzbl  4(%esi), %eax
    movb    0(%ebx, %eax), %cl
    movzbl  5(%esi), %eax
    orb     256(%ebp, %eax), %cl
    shll    $8, %ecx

    movzbl  2(%esi), %eax
    movb    512(%ebx, %eax), %cl
    movzbl  3(%esi), %eax
    orb     768(%ebp, %eax), %cl
    shll    $8, %ecx

    movzbl  0(%esi), %eax
    movb    0(%ebx, %eax), %cl
    movzbl  1(%esi), %eax
    orb     256(%ebp, %eax), %cl

    movl    %ecx, (%edi)
    addl    $8, %esi
    addl    $4, %edi
    decl    12(%esp)
    jnz     .Ld4_grp

    incl    8(%esp)
    cmpl    $200, 8(%esp)
    jl      .Ld4_row

    addl    $16, %esp
    popl    %ebx
    popl    %esi
    popl    %edi
    popl    %ebp
    ret
