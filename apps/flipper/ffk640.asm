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
%define FFT_HOOKS ffk_init, ffk_none, ffx_reset, ffp_step, ffk_patches, ffk_chipq, ffk_chipdn, \
    ffkw_new, ffe_props, ffe_ride, ffk_where, ffk_ev, ffe_ownfx, ffk_sfx, ffe_held, \
    ffk_zero, ffk_zero, ffk_zero, ffkw_pageq, ffkw_draw, ffkw_clipq, ffk_zero, ffkw_clippl, \
    ffk_sound, ffka_begin, ffka_lamp, ffka_target, ffkw_clips, 0, ffkw_ask
%include "ffthead.inc"
ffk_zero:                       ; (its displays are its own: ffk640w.inc)
    xor ax, ax
    xor dx, dx
ffk_none:
    ret
ffk_init:
    call ffk_vinit
    jmp ffkw_new
ffk_ev:                         ; an event: what the displays say, what the props do
    call ffkw_event
    jmp ffk_event

%include "ffk640.inc"           ; the model: its held states, its step
%include "ffk640r.inc"          ; ...its rules
%include "ffk640p.inc"          ; its half of the frame
%include "ffk640w.inc"          ; ...what its displays show
%include "ffk640s.inc"          ; ...what is heard
%include "ffk640t.inc"          ; ...its attract
%include "ffk640d.inc"          ; its words
%ifdef FF_TEST
ffk_tlist:                      ; a step's snapshot, in the order of KSim's fields
    dw ffs_x, 12, ffs_state, 2, ffs_timer, 2, ffs_fp, 8
    dw ffs_pch, 8, ffs_score, 4, ffs_drops, 4
    dw ffs_gate, ffk_tl1 - ffs_gate, ffs_t, 4, ffs_nev, 18
    dw 0, 0
%endif
%include "fftend.inc"
