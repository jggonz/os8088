; =============================================================================
; os8088 - apps/flipper/ffesc.asm - ESCAPEMENT'S OWN CODE (FLIPPER-SPEC 85, 112):
; what its table file carries. Not in the package.
; =============================================================================
    cpu 8086
%define FF_TABINC "ffesca.inc"
%include "fftbegin.inc"
FFT_NFL     equ 4
FFE_NFL     equ FFT_NFL
FFT_REGO    equ 0               ; (no second map: the regions grid is alone)
FFT_NTSZ    equ 8 * 4 * 163     ; the faces' normals: four swings of 162
%define FFT_Z0 ffx_z0
%define FFT_Z1 ffx_z1
%define FFT_HOOKS ffz_init, ffz_none, ffz_reset, ffp_step, ffz_cell, ffz_dropq, ffz_dropdn, \
    ffz_vnew, ffe_props, ffe_ride, ffz_where, ffz_event, ffe_ownfx, ffz_none, ffe_held, \
    0, ffz_zero, ffz_zero, ffz_zero, ffz_zero, ffz_zero, ffz_zero, ffz_clippl, \
    ffz_none, ffz_none, ffz_none, ffz_target, ffz_clips, 0, 0
%include "ffthead.inc"
ffz_zero:                       ; (no words, no clips, no page: FFTH_WORDS is 0)
    xor ax, ax
    xor dx, dx
ffz_none:
    ret
ffz_clippl:
    stc                         ; (the ordinary camera)
    ret
ffz_target:                     ; (no show yet)
    xor ax, ax
    ret
ffz_clips:  db 0, 0FFh

ffz_init:
%ifdef FF_TEST
    mov word [ffe_tlist], ffz_tlist
%endif
    mov byte [ffz_look], 0FFh
    jmp ffz_vinit

%include "ffesc.inc"            ; the model: its held states, the rail, its step
%include "ffescr.inc"           ; ...its rules
%include "ffescp.inc"           ; its half of the frame
%include "ffescd.inc"           ; its words
%ifdef FF_TEST
ffz_tlist:                      ; a step's snapshot: places and bytes
    dw ffs_x, 16, ffs_fp, 40, ffs_reg, 4, ffs_score, 4, ffx_z0, ffz_tl1 - ffx_z0
    dw ffs_t, 4, ffs_nev, 18
    dw 0, 0
%endif
%include "fftend.inc"
