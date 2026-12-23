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
%define FFT_HOOKS ffz_none, ffz_none, ffz_reset, ffp_step, ffz_zero, ffz_zero, ffz_none, \
    ffz_none, ffe_props, ffe_ride, ffz_where, ffz_none, ffe_ownfx, ffz_none, ffe_held, \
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

%include "ffesc.inc"            ; the model: its step
%include "ffescp.inc"           ; its half of the frame
%include "ffescd.inc"           ; its words
%include "fftend.inc"
