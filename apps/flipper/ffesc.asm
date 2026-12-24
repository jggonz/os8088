; =============================================================================
; os8088 - apps/flipper/ffesc.asm - ESCAPEMENT'S OWN CODE (FLIPPER-SPEC 85, 112):
; what its table file carries. Not in the package.
; =============================================================================
    cpu 8086
%define FF_TABINC "ffesca.inc"
%include "fftbegin.inc"
%include "ffescb.inc"           ; its show by number
FFT_NFL     equ 4
FFE_NFL     equ FFT_NFL
FFT_REGO    equ 0               ; (no second map: the regions grid is alone)
FFT_NTSZ    equ 8 * 4 * 163     ; the faces' normals: four swings of 162
%define FFT_Z0 ffx_z0
%define FFT_Z1 ffx_z1
%define FFT_HOOKS ffz_init, ffz_none, ffz_reset, ffp_step, ffz_cell, ffz_dropq, ffz_dropdn, \
    ffz_newgame, ffe_props, ffe_ride, ffz_where, ffz_ev, ffzs_flip, ffzs_sfx, ffe_held, \
    ffz_zero, ffz_zero, ffz_zero, ffzw_pageq, ffzw_draw, ffzw_clipq, ffz_zero, ffz_clippl, \
    ffzs_sound, ffzq_begin, ffzq_lamp, ffzq_target, ffzw_clips, 0, ffzw_ask
%include "ffthead.inc"
ffz_zero:                       ; (its displays are its own: ffescw.inc)
    xor ax, ax
    xor dx, dx
ffz_none:
    ret

ffz_init:
%ifdef FF_TEST
    mov word [ffe_tlist], ffz_tlist
%endif
    mov byte [ffz_look], 0FFh
    mov word [ffe_camh], ffz_view
    call ffz_vinit
    jmp ffzw_new

ffz_newgame:                        ; a new game: the props', the displays'
    call ffz_vnew
    jmp ffzw_new

ffz_ev:                         ; AN EVENT: what the displays say, what the music does, what
    call ffzw_event             ; the props do
    call ffzs_event
    jmp ffz_event

%include "ffesc.inc"            ; the model: its held states, the rail, its step
%include "ffescr.inc"           ; ...its rules
%include "ffescp.inc"           ; its half of the frame
%include "ffescw.inc"           ; ...what its displays show
%include "ffescs.inc"           ; ...what is heard
%include "ffescq.inc"           ; ...its attract
%include "ffescd.inc"           ; its words
%ifdef FF_TEST
ffz_tlist:                      ; a step's snapshot: places and bytes
    dw ffs_x, 16, ffs_fp, 40, ffs_reg, 4, ffs_score, 4, ffx_z0, ffz_tl1 - ffx_z0
    dw ffs_t, 4, ffs_nev, 18
    dw 0, 0
%endif
%include "fftend.inc"
