; =============================================================================
; os8088 - apps/flipper/ffeh.asm - EVENT HORIZON'S OWN CODE (FLIPPER-SPEC 84, 85):
; what its table file carries. Not in the package.
; =============================================================================
    cpu 8086
%define FF_TABINC "ffeha.inc"
%include "fftbegin.inc"
FFT_NFL     equ 3
FFE_NFL     equ FFT_NFL
FFT_REGO    equ FFT_MAPB        ; (its second map, the ramp's, is first)
FFT_NTSZ    equ 8 * 544         ; the faces' normals: 163 + 163 + 206 places
%define FFT_Z0 ffx_z0
%define FFT_Z1 ffx_z1
%define FFT_HOOKS ffx_init, ffx_setup, ffx_reset, ffp_step, ffx_cell, ffx_dropq, ffx_dropdn, \
    ffx_newgame, ffe_props, ffe_ride, ffx_where, ffx_event, ffx_flipdn, ffx_sfx, ffe_held, \
    ffe_objective, ffx_figs, ffx_fig, ffx_pageq, ffe_skillpic, ffx_clipq, ffe_msecs, ffx_clippl, \
    ffe_muswant, ffx_abegin, ffx_alamp, ffx_atarget, ffx_clips, FFOB_STAT, 0
%include "ffthead.inc"

%include "ffehp.inc"            ; the model: its held states, its step
%include "ffrules.inc"          ; ...its rules
%include "ffehf.inc"            ; its half of the frame
%include "ffehd.inc"            ; its words
%ifdef FF_TEST
ffx_tlist:                      ; a step's snapshot, in the model's order (sim/)
    dw ffs_x, 16                ; x, y, vx, vy, level, state
    dw ffs_fp, 6, ffs_score, 4, ffs_drops, 12 ; ...drops, gate, ball, mode, locks,
    dw ffs_fin, 6               ; mult; the Singularity: which probe, what for;
    dw ffs_t, 2, 0, 0           ; the count's low word
%endif
%include "fftend.inc"
