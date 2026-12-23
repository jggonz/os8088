; =============================================================================
; os8088 - apps/flipper/ffk640.asm - 640K'S OWN CODE (FLIPPER-SPEC 84, 85): what
; its table file carries. Not in the package.
; =============================================================================
    cpu 8086
%define FF_TABINC "ffk640a.inc"
%include "fftbegin.inc"
FFT_NFL     equ 4
FFE_NFL     equ FFT_NFL
FFT_REGO    equ 0               ; (no second map: the regions grid is alone)
FFT_NTSZ    equ 8 * 832         ; the faces' normals: 163 + 163 + 269 + 191 places
%define FFT_Z0 ffx_z0
%define FFT_Z1 ffx_z1
%define FFT_HOOKS ffk_vinit, ffk_none, ffx_reset, ffp_step, ffk_patches, ffk_chipq, ffk_chipdn, \
    ffk_none, ffe_props, ffe_ride, ffk_where, ffk_event, ffe_ownfx, ffk_none, ffe_held, \
    0, 0, 0, 0, 0, 0, 0, 0, \
    ffk_none, 0, 0, 0, 0, 0
; (no words, no clips, no songs, no show: FLIPPER-SPEC 78 has what is to come)
%include "ffthead.inc"
ffk_none:
    ret

%include "ffk640.inc"           ; the model: its held states, its step
%include "ffk640r.inc"          ; ...its rules
%include "ffk640p.inc"          ; its half of the frame
%include "ffk640d.inc"          ; its words
%ifdef FF_TEST
ffk_tlist:                      ; a step's snapshot, in the order of KSim's fields
    dw ffs_x, 12, ffs_state, 2, ffs_timer, 2, ffs_fp, 8
    dw ffs_pch, 8, ffs_score, 4, ffs_drops, 4
    dw ffs_gate, ffk_tl1 - ffs_gate, ffs_t, 4, ffs_nev, 18
    dw 0, 0
%endif
%include "fftend.inc"
