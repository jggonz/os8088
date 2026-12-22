; =============================================================================
; os8088 - apps/muswire/mwmidi.inc - Music Wire's MIDI songs (SPEC.md 147.12)
;
; The sequencer, the voices, the FM chip, MIDI out, the clock and the real-time
; pass are MIDIRACK'S, included and never copied. This file supplies the names
; they read and does what MIDIRack's face does around them: load, open an
; output, start, pause, resume, close.
;
; THEIR MEMORY IS TRACKER'S. One song is held at a time, so their state lies
; over mp_outbuf and their expanded tables over mp_voltab; mm_load clears and
; fills both. What outlives a song, because the WORKER tests it, is in
; muswire.asm's own bss: [mw_pkind], [mr_seqon], [mr_inpass], [mr_out].
;
; All of it is the UI task's but mm_pass.
; =============================================================================

MM_FILEMAX  equ 64512               ; 63 KB: one segment (SPEC.md 105.3)
MM_NETGAP   equ 746                 ; 40 ms in PIT / 64: a client step fits

; --- the bss, over Tracker's render buffer ----------------------------------
%assign MR_BSS 0
%macro MRB 1
%1 equ mp_outbuf + MR_BSS
%assign MR_BSS MR_BSS + 1
%endmacro
%macro MRW 1
%1 equ mp_outbuf + MR_BSS
%assign MR_BSS MR_BSS + 2
%endmacro
%macro MRBUF 2
%1 equ mp_outbuf + MR_BSS
%assign MR_BSS MR_BSS + (%2)
%endmacro
%macro MRX 2
    MRBUF %1, %2
%endmacro

; --- the names MIDIRack's files read ------------------------------------------
%include "mrdef.inc"
MR_OUT_OPL2 equ 2                   ; [mr_want] stays 0: whatever chip there is
mr_win      equ wr_win
mr_fseg     equ mw_bseg             ; re-read each pass, so the claim may move
mr_fsize    equ mp_bloblen_lo
mry_pp      equ mw_ret              ; (a polled Covox's; there is none here)
mr_s_notmidi equ mw_r_notmid
mr_s_fmt2   equ mw_r_midfmt
mr_s_smpte  equ mw_r_midfmt
mr_s_notrk  equ mw_r_notmid
mr_s_nompu  equ mw_r_nosnd          ; (mm_open asks first and falls through,
mr_s_mpubusy equ mw_r_nosnd         ; so neither is ever shown)
    MRB mr_want
    MRB mr_dry                      ; the dry run: no output
    MRB mr_ended                    ; played out: the UI's turn
    MRB mr_hasmpu
    MRW mr_mpubase
    MRW mr_msg
    MRW mr_pblo                     ; the PIT the song started at...
    MRW mr_pbhi
    MRW mr_pplo                     ; ...and a pause stood at
    MRW mr_pphi
    MRW mr_nowlo                    ; the pass's clock
    MRW mr_nowhi
    MRB mr_tail
    MRW mr_tailt
    MRB mr_ehint
    MRBUF mr_w, 8

%include "mrseq.inc"
%include "mrchan.inc"
%include "mrfm.inc"
%include "mrmid.inc"
%include "mrclk.inc"
%include "mrrt.inc"
%include "os88pit.inc"
%if MR_BSS > 2048
  %error "MIDIRack's state has outgrown mp_outbuf"
%endif

; --- ...and the tables, over the replayer's volume table --------------------
%unmacro MRBUF 2
%macro MRBUF 2
%1 equ mp_voltab + MR_BSS
%assign MR_BSS MR_BSS + (%2)
%endmacro
%assign MR_BSS 0
%define MRT_FMONLY
%include "mrtab.inc"
%if MR_BSS > MP_VROWS * 256
  %error "the FM tables have outgrown mp_voltab"
%endif
%include "mrunz.inc"
    MRT_ZTAIL

mm_nullvt:  times 7 dw mr_nop       ; the dry run's output

; --- mm_is - ZF = 1: [mw_bseg] holds a Standard MIDI File --------------------
mm_is:
    push es
    mov es, [mw_bseg]
    cmp word [es:0], 'MT'
    jne .r
    cmp word [es:2], 'hd'
.r:
    pop es
    ret

; -----------------------------------------------------------------------------
; mm_load - the file in [mw_bseg], [mp_bloblen]: checked, and priced by a dry
; run (SPEC.md 105.4) in the units it will play in, into [mw_ptot]
; out: CF = 1 refused, AX = the sentence. Clobbers AX, BX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
mm_load:
    mov ax, mw_r_toobig
    cmp word [mp_bloblen_hi], 0
    jne .bad
    cmp word [mp_bloblen_lo], MM_FILEMAX
    ja .bad
    push es
    push ds
    pop es
    cld
    xor ax, ax
    mov di, mp_outbuf
    mov cx, 1024
    rep stosw
    mov di, mp_voltab               ; ZERO: mrt_unz adds the columns to it
    mov cx, MP_VROWS * 128
    rep stosw
    pop es
    call mrt_unz
    call mrq_load
    jc .r
    mov byte [mr_dry], 1
    mov word [mrq_vt], mm_nullvt
    mov word [mrq_urate], MRW_URATE
    call mr_first_reset
    call mrq_rewind
    call mr_chan_reset
.s:
    call mrq_step
    jnc .s
    mov ax, [mrq_u1]
    mov [mw_ptot], ax
    mov ax, [mrq_u2]
    mov [mw_ptot+2], ax
    mov word [mw_crate], MRW_URATE
    mov byte [mw_pkind], 1
    clc
.r:
    ret
.bad:
    stc
    ret

; -----------------------------------------------------------------------------
; mm_go - AL = 0 from the top, 2 resume (mw_pgo's MIDI arm; the lock held)
; out: CF = 0 always: the speaker is there when nothing else is
; -----------------------------------------------------------------------------
mm_go:
    cmp al, 2
    je .resume
    call mm_close
    call mm_open
    mov byte [mr_dry], 0
    mov byte [mr_tail], 0
    mov byte [mr_ended], 0
    call mrq_rewind
    call mr_chan_reset
    xor ax, ax
    mov [mw_heard], ax
    mov [mw_heard+2], ax
    mov [mr_nowlo], ax
    mov [mr_nowhi], ax
    call mro_clock0
    jmp short .run
.resume:
    call pit_now                    ; the clock from where it stood
    sub ax, [mr_pplo]
    sbb dx, [mr_pphi]
    mov [mr_pblo], ax
    mov [mr_pbhi], dx
    cmp byte [mr_out], MRO_MIDI
    jne .run
    call mrm_resend
.run:
    mov word [mw_shsec], 0xFFFF
    mov byte [mw_pst], PS_PLAY
    mov byte [mr_seqon], 1          ; LAST: the worker plays from here
    clc
    ret

; --- mm_open - the first output that opens (147.12) into [mr_out]. ----------
mm_open:
    call mrf_open
    mov al, MRO_FM
    jnc .ok
    call mrm_info
    cmp byte [mr_hasmpu], 0
    je .tone
    call mrm_open
    mov al, MRO_MIDI
    jnc .ok
.tone:
    call mrn_open
    mov al, MRO_TONE
.ok:
    mov [mr_out], al
    ret

; --- mm_drain - the worker out of its pass, the run stopped -----------------
mm_drain:
    mov byte [mr_seqon], 0
.w:
    cmp byte [mr_inpass], 0         ; bounded: it re-reads mr_seqon first
    jne .w
    ret

; --- mm_hush - the open output silent, still ours. Clobbers AL --------------
mm_hush:
    mov al, [mr_out]
    cmp al, MRO_FM
    je mrf_hush
    cmp al, MRO_MIDI
    je mrm_hush
    cmp al, MRO_TONE
    jne .r
    call mrn_hush
    mov al, 0xFF
    jmp mrn_alloff
.r:
    ret

; --- mm_pause - mw_ppause's MIDI arm: silence, and the clock held -----------
mm_pause:
    call mm_drain
    call mm_hush
    call pit_now
    sub ax, [mr_pblo]
    sbb dx, [mr_pbhi]
    jns .p
    xor ax, ax
    xor dx, dx
.p:
    mov [mr_pplo], ax
    mov [mr_pphi], dx
    mov byte [mw_pst], PS_PAUSE
    ret

; --- mm_close - the run stopped and the output given back. Harmless when
; nothing is open. Every register kept but AL
mm_close:
    call mm_drain
    call mm_hush
    mov al, [mr_out]
    mov byte [mr_out], MRO_NONE
    cmp al, MRO_FM
    je mrf_close
    cmp al, MRO_MIDI
    je mrm_close
    ret

; -----------------------------------------------------------------------------
; mm_pass - THE WORKER's turn for a MIDI song: what is due, played
; out: CF = 1 an event is near: yield, and give the network nothing
; -----------------------------------------------------------------------------
mm_pass:
    mov byte [mr_inpass], 1         ; FIRST, then the guard
    cmp byte [mr_seqon], 0
    je .idle
    call mrw_rt                     ; AX = ticks to the next event, less one
    or ax, ax
    jnz .idle
    call mrq_due                    ; close: is there room for a client step?
    jc .idle
    sub ax, [mr_nowlo]
    sbb dx, [mr_nowhi]
    jnz .idle
    cmp ax, MM_NETGAP               ; CF = 1: no
    jmp short .out
.idle:
    clc
.out:
    mov byte [mr_inpass], 0
    ret
