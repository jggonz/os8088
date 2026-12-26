; =============================================================================
; os8088 - apps/flipper/ffvga.asm - Floppy Flipper's VGA video module (part 1)
;
; Unchained 320x200 in 256 colours: the whole table (320x600, or 640) is in VRAM from
; address 0 (80 addresses a line), so scrolling is the CRTC start address and
; nothing else (FLIPPER-SPEC 2, 7). An OP_SEG part at org 0, entered
; by far call with BX = its data segment. It calls no kernel slot, reads and
; writes nothing through CS and adds to no segment.
;
; EVERY FIGURE MEASURED FOR THIS MODULE IS A FLOOR: MartyPC's VGA charges no
; ISA wait states.
;
; PORTED, not written (docs/plans/completed/FLOPPY-FLIPPER-REUSE.md section 5):
;   the mode      apps/video/video.asm vp_scrset with vp_vt200m: FSXM_MODEX,
;                 then mode 13h's 400-line vertical timing written back.
;                 Through tests/ffprobe/ffp1.asm fp_mode200, unchanged.
;   the start     bzvideo.inc bz_flip's order, high byte then low, and
;                 Bonanza's VGA rule for WHEN (its VGA plan 2.4): written
;                 well before the display's end, so that a card that takes it
;                 as vertical blanking begins (a real PVGA1A) and one that
;                 takes it at the sync (MartyPC, an OTI-067) show it in the
;                 same frame as the ball. The card block's FFKF_PRE makes the
;                 engine call FFV_FLIP before its wait. The first build wrote
;                 it after the edge: one image in 240 showed the new ball
;                 over the old view. Skipped when the view did not move
;                 (Bonanza's still camera, about 500 clk).
;   ffv_lcopy     apps/1942/video.inc n_restore's VGA rows (:643): write
;                 mode 1 with the 256-colour shift bit kept (4105h), all four
;                 planes, REP MOVSB a row with the row advance inline, 4005h
;                 after. CHANGED: source and destination share one stride,
;                 so the advance is two ADDs and there is no ring to test.
;   ffv_planes    apps/1942/video.inc n_sprite.plane (:474): one sequencer
;                 write a plane, then opaque runs. CHANGED: the run lists and
;                 the pixel bytes are two streams (every roll frame shares
;                 one list, FLIPPER-SPEC 6.6), and the four planes' masks and
;                 bases are pushed before DS moves, where 1942 read them
;                 through CS - which kern_mega faults.
;   the compose   Lemmings' rule (PERFORMANCE.md Set 161): the union of the
;                 old and new boxes is rebuilt in spare VRAM and copied onto
;                 the glass ONCE.
;   ffv_step      tests/ffprobe/ffp1.asm fp_cycle's unrolled writer: 114 clk
;                 a colour there.
; NEW: the save areas (the table has one copy, so the pixels under the ball
; are kept beside the compose buffer), and the palette's due list.
; =============================================================================

    cpu 8086
    bits 16
    org 0

; WHAT RUNS ONCE LIES WHERE THE COVER'S MAP WILL BE (FLIPPER-SPEC 60.8): FFV_INIT and
; all that it alone calls are between FFV_ONCE and FFV_STAY, a section that is
; [ffv_cov]'s first bytes on the disk, and the last thing FFV_INIT does is to unpack the
; map over them (ffv_covered). A module is fetched for each launch, so nobody
; misses them
; ...AND ITS LAST BYTES ARE WHAT RUNS A PALETTE BY STATE (ffvpal.inc; between FFV_STATE
; and FFV_STAY), for a table that has one has no cover: FFV_INIT sees to it. Help's part
; of the room (FFCOV_HROOM) ends before them
section .once follows=.text align=1
ffv_cov:
section .state follows=.once align=1
ffv_state:
section .text
%macro FFV_ONCE 0
section .once
%endmacro
%macro FFV_STATE 0
section .state
%endmacro
%macro FFV_STAY 0
section .text
%endmacro
%include "ffabi.inc"
%include "ffcov.inc"

FFV_STRIDE  equ 80
FFV_CLINES  equ 56              ; the compose buffer's lines: it begins where the
                                ; table ends (FLIPPER-SPEC 110), so its place is
                                ; written into the code that has it (FFV_AT)
FFV_CW      equ 16                      ; ...and at most 16 addresses wide
FFV_S0      equ FFV_CLINES * FFV_STRIDE ; from there: two save areas of 16 lines
FFV_SLINES  equ 16
FFV_S1      equ FFV_S0 + 8      ; (a box is 6 addresses at most: side by
                                ; side, and the lines under them are the
                                ; pose store's - FLIPPER-SPEC 16)
; FFV_AT what - an instruction whose last operand is THE COMPOSE BUFFER'S PLACE,
; noted for ffv_v_init, which writes it: `FFV_AT mov di`. The number here is a
; table's of 600 lines
%assign ffv_nat_ 0
%macro FFV_AT 1+
    %1, strict word 600 * FFV_STRIDE
..@ffv_at_%[ffv_nat_] equ $ - 2
 %assign ffv_nat_ ffv_nat_ + 1
%endmacro
FFV_TOPG    equ 24              ; a box this near the view's top goes first
FFV_PALWIN  equ 49              ; colours a blanking window takes (probe P3)
FFCOV_ROOM  equ FFCV_FINEV      ; the cover's fine map (ffcov.inc)
FFCOV_HROOM equ (FFCOV_ROOM - FFV_STSIZE) / 16 * 16 ; ...and what of it is help's
FFV_HOLD    equ 6               ; reads the blank is told by, at the least...
FFV_HOLDN   equ 64              ; ...and the passes ffv_vrcal times
FFV_MAXCYC  equ 8
FFV_RH      equ 13              ; the frames this module was built for
FFV_BH      equ 16
FFV_R80N    equ 72              ; lines [ffv_r80] has: tools/ffk640.py checks
FFV_UCOPY   equ 32              ; rows of a wide latch copy in straight code (a
                                ; power of 2)

; --- the header and the card block (FLIPPER-SPEC 5.3, 5.6) --------------------
ffv_hdr:
    FFV_HEADER                  ; (ffabi.inc: the verbs, help's room)
    dw FFK_VGA
    dw 3DAh                     ; input status 1...
    dw 0001h                    ; ...bit 0 high: not displaying - held for
    dw 17025                    ; a refresh: 68,100 clk (probe P1)
    dw FFKF_PAL | FFKF_CLI | FFKF_PRE
    dw FFV_HOLD                 ; ...6 reads running, it is the vertical blank
                                ; (more on a fast machine: ffv_vrcal)
    dw 24                       ; the blank's start to the view's first line:
                                ; 49 scan lines of 449, in the view's lines
                                ; (a line of the view is two scan lines)
    dw (17025 * 32 + 224) / 449 ; a line of the view, 1/16 PIT counts
    dw 0                        ; (no half-steps: FLIPPER-SPEC 67)

; --- the displays' two tables (ffdmd.inc), which want a 256 line: the module's
; first, and what is before them is words that would be anywhere else
ffv_r80:                        ; a box's rows, a union's, a loose thing's cell's,
                                ; a flipper's: in addresses
%assign ffv_i 0
%rep FFV_R80N
            dw ffv_i * FFV_STRIDE
 %assign ffv_i ffv_i + 1
%endrep
ffv_w:      times 40 db 0       ; the copies FFV_BALLW makes: from, to, w, h
                                ; (five: the new box and the old one's four
                                ; strips, FLIPPER-SPEC 46)
    times 256 - ($ - ffv_hdr) db 0
ffv_dtabs:  times 1024 db 0

; -----------------------------------------------------------------------------
; FFV_INIT - ES:DI = the link block. The mode is FSXM_MODEX as the kernel
; left it: made 200 lines, the DAC blacked until FFV_SHOW (the table is
; uploaded in between), the palette and its cycles copied in. CF = 1: the
; ball chunk is not the shape this module was built for
; -----------------------------------------------------------------------------
    FFV_ONCE
ffv_v_init:
    FF_VERB_IN
    cld
    mov ax, [es:di + FFL_VSEG]
    mov [ffv_vseg], ax
    mov ax, [es:di + FFL_BALL0]
    mov [ffv_bseg], ax
    mov [ffv_dseg], ax
    mov ax, [es:di + FFL_BALL1]
    mov [ffv_b2seg], ax
    mov bx, [es:di + FFL_DESC]  ; the table's cover (FLIPPER-SPEC 60): its
    push es                     ; block rides the ball's chunk, FFP_COV says
    mov es, [es:di + FFL_EDS]   ; where; it is unpacked last (ffv_covered)
    mov ax, [es:bx + FFP_COV]
    mov [ffv_cvb], ax
    mov ax, [es:bx + FFP_TLINES] ; THE TABLE'S HEIGHT (FLIPPER-SPEC 110): the
    pop es                      ; compose buffer and the save areas under it
    mov [..@ffv_atl], ax
    call ffv_mul80
    mov si, ffv_att
    mov cx, FFV_NAT
.at:
    mov bx, [si]
    mov [bx], ax
    inc si
    inc si
    loop .at
    add ax, FFV_S0
    mov [ffv_sold], ax
    add ax, FFV_S1 - FFV_S0
    mov [ffv_snew], ax
    push es                     ; this card's FFC_FLIP, copied here
    push di
    mov si, [es:di + FFL_FLIP]
    mov ax, [es:di + FFL_EDS]
    push ds
    pop es
    push ds
    mov ds, ax
    mov di, ffv_fj
    mov cx, [FFM_SIZE]          ; (the engine's end: a chunk is copied by the most
    sub cx, si                  ; it may be, and a table's last one may stand
    cmp cx, FFV_FJSZ            ; nearer - past a selector's limit, on kern_mega)
    jbe .fj
    mov cx, FFV_FJSZ
.fj:
    shr cx, 1
    rep movsw
    pop ds
    pop di
    pop es
    call ffv_dinit              ; the display (FLIPPER-SPEC 15)
    mov si, [es:di + FFL_PAL]
    mov es, [es:di + FFL_EDS]   ; ES:SI = the table's FFC_PAL chunk
    push ds
    push es
    pop ds
    pop es                      ; DS = the head's segment, ES = ours
    mov di, ffv_pal
    mov cx, 768 / 2
    rep movsw
    lodsb                       ; the cycles: 6 bytes each
    cmp al, FFV_MAXCYC
    jbe .nc
    mov al, FFV_MAXCYC
.nc:
    xor ah, ah
    mov [es:ffv_ncyc], ax
    mov cx, ax
    shl cx, 1
    add cx, ax                  ; 3 words a cycle
    mov di, ffv_cyc
    rep movsw
    push es
    pop ds                      ; DS = ours again
    call ffv_cycinit
    call ffv_zseg               ; (what has two ends has no second ball)
    mov ax, [ffv_bseg]
    call ffv_shinit             ; (the shapes' code addresses)
    mov ax, [ffv_b2seg]
    call ffv_shinit
    mov es, [ffv_bseg]
    cmp byte [es:FFB_RH], FFV_RH
    jne .bad
    cmp byte [es:FFB_BH], FFV_BH
    jne .bad
    cmp word [ffv_fj + FFJ_NPOSE], FFV_MAXPOSE
    ja .bad
    call ffv_binit              ; (its flippers: FLIPPER-SPEC 80)
    jc .bad
    mov word [ffv_bput], ffv_vband
    call ffv_linit
    call ffv_pinit
    mov ax, [ffv_fj + FFJ_NSPR]
    cmp ax, FFJ_MAXSPR
    ja .bad
    mov [ffv_nspr], ax
    mov cx, FFJ_MAXSPR          ; where each one's record is
    mov ax, ffv_fj + FFJ_FLIP
    xor bx, bx
.rec:
    mov [ffv_recp + bx], ax
    add ax, FFJF_SIZE
    inc bx
    inc bx
    loop .rec
    call ffv_clinit             ; (the flippers' changes as lists)
    cmp word [ffv_pbk], 0       ; (a palette by state has no mood, and no room for one)
    jne .nmood
    call ffv_moodinit           ; (the mood's colours, dimmed once)
.nmood:
    mov byte [ffv_mood], 0
    mov word [ffv_mnext], 0     ; (and ffv_mend: none owed)
    call ffv_mode200
    mov dx, 3C8h                ; the DAC black
    xor al, al
    out dx, al
    inc dx
    mov cx, 768
.blk:
    out dx, al
    loop .blk
    mov byte [ffv_old], 0
    mov byte [ffv_nw], 0
    mov word [ffv_now], 0       ; (ffv_cycinit set each cycle's first step)
    mov word [ffv_tick], 0
    mov byte [ffv_lln], 0       ; (no lamp owed, none listed)
    mov bx, FFJ_MAXSPR - 1
.lq0:
    mov byte [ffv_lq + bx], 0
    dec bx
    jns .lq0
    call ffv_vrcal
    jmp ffv_covered
.bad:
    stc
    FF_VERB_OUT

; ffv_vrcal - HOW MANY READS RUNNING ARE THE VERTICAL BLANK, on this machine
; (FLIPPER-SPEC 5.6): the bit is set for 6.4 us of every line too, and six passes
; of ffe_vr's loop are less than that on a 486. A look-alike of it is timed, and
; the hold is the passes in 12 us, FFV_HOLD at the least - which is what every
; machine but a fast one gets. Written in the card block, before the engine
; copies it and where help reads it. Clobbers AX, BX, CX, DX, SI
ffv_vrcal:
    mov dx, [ffv_hdr + FFM_CARD + FFK_VRPORT]
    mov bx, 00FFh               ; (a mask that makes every read a set one)
    mov cx, FFV_HOLDN
    pushf                       ; (1.2 ms at 4.77 MHz)
    cli
    call .clk
    mov si, ax
    mov ah, bl
.l:
    in al, dx
    or al, 1
    test al, bl
    jnz .set
.set:
    dec ah
    jz .got
    loop .l
.got:
    call .clk
    popf
    sub si, ax                  ; SI = PIT counts (they run DOWN)
    mov ax, FFV_HOLDN * 143 / 10 ; ...of 838 ns: 12 us are 14.3
    xor dx, dx
    inc si                      ; (never 0)
    div si
    cmp ax, FFV_HOLD
    jae .min
    mov ax, FFV_HOLD
.min:
    cmp ax, 255                 ; (the loops count it in AH)
    jbe .max
    mov ax, 255
.max:
    mov [ffv_hdr + FFM_CARD + FFK_VRHOLD], ax
    ret
.clk:                           ; AX = PIT channel 0's count
    xor al, al
    out 43h, al
    in al, 40h
    mov ah, al
    in al, 40h
    xchg al, ah
    ret
    FFV_STAY
; ffv_covered - FFV_INIT's end: the cover's map, over all that is behind us
ffv_covered:
    call fhp_mend
    clc
    FF_VERB_OUT

; -----------------------------------------------------------------------------
; FFV_SHOW - AX = the top line: the start address, then the palette
; -----------------------------------------------------------------------------
ffv_v_show:
    FF_VERB_IN
    cld
    mov [ffv_line], ax
    mov word [ffv_cur], 0FFFFh
    call ffv_start
    xor bx, bx                  ; every sprite in its pose 0: a flipper's
.fl:                            ; whole box on the plate (which has none), a
    mov byte [ffv_pose + bx], 0 ; lamp's colours owed to the palette
    mov si, bx
    shl si, 1
    mov ax, FFJF_SIZE
    mul bl
    xchg ax, di
    mov byte [ffv_po + bx], 0
    mov byte [ffv_pq + bx], 0
    cmp word [ffv_fj + FFJ_FLIP + di + FFJF_W], 0
    jne .fbox
    cmp word [ffv_fj + FFJ_FLIP + di + FFJF_H], 0FFFFh
    je .fn                      ; (THE MOOD is no lamp: its record's X and Y
                                ; are a first colour and a count, and owed as
                                ; a lamp's it had DAC entries 0 and 64 written
                                ; from six bytes of the chunk's head - the
                                ; hole's centre and the displays' frames went
                                ; green until the first Lights Out put the
                                ; table's colours back: FLIPPER-SPEC 45)
    call ffv_lowe
    jmp short .fn
.fbox:
    cmp bx, [ffv_nfl]           ; (a prop's pose 0 IS the plate)
    jae .fn
    mov ah, [ffv_fj + FFJ_FLIP + di + FFJF_H]
    mov word [ffv_pp + si], 0
    mov [ffv_pp + si + 1], ah   ; (lines 0 to H, and owed)
    mov byte [ffv_po + bx], 1
    mov byte [ffv_pq + bx], 1
    mov byte [ffv_shown + bx], 0FFh ; (no pose of it is on the glass)
    mov byte [ffv_ptouch + bx], 0
    mov [ffv_ol + bx], bl
    mov byte [ffv_oin + bx], 1
.fn:
    inc bx
    cmp bx, [ffv_nspr]
    jb .fl
    mov ax, [ffv_nfl]
    mov [ffv_oln], ax
    call ffv_lmode
    call ffv_posew
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
    call ffv_psync              ; (a palette by state: as it stands)
    call ffv_dacall
    FF_VERB_OUT

; FFV_PEEK - AX = a top line: shown as VRAM has it, with the table's colours
; (FLIPPER-SPEC 20: the bands of the picture arrive in the bracket, and each
; is looked at as it lands)
ffv_v_peek:
    FF_VERB_IN
    cld
    mov [ffv_line], ax
    mov word [ffv_cur], 0FFFFh
    cmp word [ffv_zbk], 0
    je .p
    call ffv_zpeek
.p:
    call ffv_start
    cmp byte [ffv_peeked], 0
    jne .r
    mov byte [ffv_peeked], 1
    call ffv_dacall
.r:
    FF_VERB_OUT

; ffv_dacall - the whole DAC (n_palette's plain loop). Clobbers AX, CX, DX, SI
ffv_dacall:
    mov dx, 3C8h
    xor al, al
    out dx, al
    inc dx
    mov si, ffv_pal
    mov cx, 768
.l:
    lodsb
    out dx, al
    loop .l
    ret

; FFV_ROWS - AX = the next image's top line. Nothing enters: the table is
; all there
ffv_v_rows:
    FF_VERB_IN
    mov [ffv_line], ax
    FF_VERB_OUT

; FFV_FLIP - BEFORE the wait on this card (FFKF_PRE): the start address, if
; the view moved
ffv_v_flip:
    FF_VERB_IN
    cmp word [ffv_zbk], 0       ; (a table whose ends have the same entries: which
    jne .ends                   ; line may be shown is the palette's to say)
    call ffv_start
    FF_VERB_OUT
.ends:
    call ffv_sflip
    FF_VERB_OUT

; FFV_DONE - the start address home
ffv_v_done:
    FF_VERB_IN
    mov word [ffv_line], 0
    call ffv_start
    FF_VERB_OUT

; ffv_start - the CRTC start address for [ffv_line], high byte then low,
; unless it is the one showing. Clobbers AX, BX, DX
ffv_start:
    mov ax, [ffv_line]
    cmp ax, [ffv_cur]
    je .r
    mov [ffv_cur], ax
    call ffv_mul80
    mov bx, ax
    mov dx, 3D4h
    mov al, 0Ch
    mov ah, bh
    out dx, ax
    inc al
    mov ah, bl
    out dx, ax
.r:
    ret

; ffv_mul80 - AX = AX x 80, by shifts. Clobbers BX
ffv_mul80:
    mov bx, ax
    shl ax, 1
    shl ax, 1
    add ax, bx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    shl ax, 1
    ret

; ffv_mode200 - FSXM_MODEX made 320x200 (tests/ffprobe/ffp1.asm fp_mode200;
; apps/video/video.asm vp_scrset). CR09 keeps Mode X's 41h: a row is two
; scan lines
    FFV_ONCE
ffv_mode200:
    mov dx, 3D4h
    mov al, 11h                 ; CR0-7 unprotected (CR11 bit 7)
    out dx, al
    inc dx
    in al, dx
    and al, 7Fh
    out dx, al
    dec dx
    mov ax, 2813h               ; the Offset: 40 words, 80 bytes a row
    out dx, ax
    mov dx, 3C4h                ; the sync polarities, under a synchronous
    mov ax, 0100h               ; reset of the sequencer
    out dx, ax
    mov dx, 3C2h
    mov al, 63h
    out dx, al
    mov dx, 3C4h
    mov ax, 0300h
    out dx, ax
    mov dx, 3D4h
    mov si, ffv_vt200
.vt:
    lodsw                       ; AL = the register, AH = its value
    or al, al
    jz .r
    out dx, ax
    jmp short .vt
.r:
    ret
ffv_vt200:  db 0x06, 0xBF, 0x07, 0x1F, 0x10, 0x9C, 0x12, 0x8F
            db 0x15, 0x96, 0x16, 0xB9, 0x11, 0x8E, 0, 0
    FFV_STAY

; =============================================================================
; THE BALL (FLIPPER-SPEC 6.6, the plan 7.5)
; =============================================================================
; a box: its first address in a line, its first line, addresses, lines
%define B_A 0
%define B_Y 2
%define B_W 4
%define B_H 6
%define B_SIZE 8

; -----------------------------------------------------------------------------
; FFV_BALLC - AX = the centre's x, DX = its line, CX = the frame, SI = FFG_*.
; Composes the image's box in spare VRAM and lists the copies FFV_BALLW makes:
; the new box, and the old one's save area where the new one does not cover it
; -> AL = FFR_*
; -----------------------------------------------------------------------------
ffv_v_ballc:
    FF_VERB_IN
    cld
..@ffv_t_comp0:
    xor bx, bx
    mov [ffv_nw], bl
    mov [ffv_new], bl
    mov [ffv_under], bl
    mov [ffv_pdue], bl
    mov [ffv_nn], bx
    mov [ffv_nfr], cx
    test si, FFG_HIDE
    jnz .placed
    mov es, [ffv_bseg]
    cmp cx, FFB_BLUR0
    jae .blur
    mov bx, [es:FFB_RHX]        ; BL = hot x, BH = hot y
    mov word [ffv_n + B_W], 4
    mov word [ffv_n + B_H], FFV_RH
    jmp short .hot
.blur:
    push ax
    mov ax, cx
    sub al, FFB_BLUR0
    mov bl, 3
    div bl                      ; AL = the direction
    mov bl, al
    shl bx, 1
    mov bx, [es:FFB_BHOT + bx]
    pop ax
    mov word [ffv_n + B_W], 5
    mov word [ffv_n + B_H], FFV_BH
%if FFB_BLUR0 + FFB_NBLUR > 255
 %error "ffv_v_ballc: a frame's number is a byte here"
%endif
.hot:
    xor ch, ch                  ; the box's left pixel: its plane and address
    mov cl, bl
    sub ax, cx
    js .placed                  ; (off the table: no ball)
    mov cl, al
    and cl, 3
    mov [ffv_nsh], cl
    jz .w0
    inc word [ffv_n + B_W]      ; a shifted frame spills into one more address
.w0:
    shr ax, 1
    shr ax, 1
    mov [ffv_n + B_A], ax
    add ax, [ffv_n + B_W]
    cmp ax, FFV_STRIDE
    ja .placed
    mov cl, bh
    sub dx, cx
    js .placed
    mov [ffv_n + B_Y], dx
    add dx, [ffv_n + B_H]
    cmp dx, strict word 600     ; (the table's lines: ffv_v_init writes them)
..@ffv_atl equ $ - 2
    ja .placed
    inc byte [ffv_new]
    ; THE COVER'S LOOK (FLIPPER-SPEC 60): a ball on the floor whose box
    ; begins where the near map has a bit is composed UNDER what stands
    ; above the floor (ffv_cover). The usual image ends here
..@ffv_t_near0:
    mov ax, si                  ; (FFG_FLOOR is nothing to a table with no
    and al, [ffv_cvmask]        ; cover)
    test al, FFG_FLOOR
    jz .nearx
    FFCOV_NEAR [ffv_n + B_A], [ffv_n + B_Y], .nearx
    inc byte [ffv_under]
.nearx:
..@ffv_t_near1:
.placed:
    cmp byte [ffv_anyo], 0
    je .nodue
    call ffv_dues               ; (the sprites owed to the glass)
.nodue:
    mov al, [ffv_new]           ; THE IDLE TEST (bz_mkboxes): out at the first
    cmp al, [ffv_old]           ; difference
    jne .work
    or al, al
    jz .idle
    mov ax, [ffv_n + B_A]
    cmp ax, [ffv_o + B_A]
    jne .work
    mov ax, [ffv_n + B_Y]
    cmp ax, [ffv_o + B_Y]
    jne .work
    mov ax, [ffv_nfr]
    cmp ax, [ffv_ofr]
    jne .work
    mov al, [ffv_nsh]
    cmp al, [ffv_osh]
    jne .work
    mov al, [ffv_under]         ; (a ball that stands, and is under a rail
    cmp al, [ffv_ounder]        ; in one image and over it in the next: a
    jne .work                   ; long image withholds the cover)
.idle:
    mov al, FFR_NONE
    cmp byte [ffv_pdue], 0      ; a flipper due on the glass is something to
    je .idle1                   ; write - and a ball that has not moved is
    xor al, al                  ; composed again, over the flipper as it
                                ; will be
    cmp byte [ffv_new], 0
    jne .work
.idle1:
    jmp .out
.work:
    mov cx, [ffv_nfr]           ; the frame's shape and pixels
    mov es, [ffv_bseg]
    cmp cx, FFB_BLUR0
    jae .wb
    mov al, [es:FFBV_RLEN]      ; (tools/fftable.py: a roll frame is under 256
    mul cl                      ; bytes)
    add ax, [es:FFBV_ROLL]
    mov bx, [es:FFBV_RUNS]
    jmp short .wd
.wb:
    mov bx, cx
    shl bx, 1
    shl bx, 1
    mov ax, [es:FFBV_BLUR - 4 * FFB_BLUR0 + bx + 2]
    mov bx, [es:FFBV_BLUR - 4 * FFB_BLUR0 + bx]
.wd:
    mov [ffv_fdat], ax
    mov [ffv_frun], bx
    mov dx, 3CEh                ; write mode 1: a byte moved is four pixels
    mov ax, 4105h
    out dx, ax
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    cmp byte [ffv_new], 0
    jne .n1
    jmp .restore
.n1:
    cmp byte [ffv_old], 0
    jne .n2
    jmp .alone
.n2:
    ; --- both. THE GLASS UNDER THE OLD BALL IS NEVER READ: its save area has
    ; that. One that moved further than .union takes: the new box's save area is
    ; made of THE MEETING of the two, out of the old one's, and THE STRIPS of the
    ; new box beside it, off the glass; the ball goes over a copy of it; and what
    ; goes back is that and the old box's own strips (FLIPPER-SPEC 46, 89)
    mov si, ffv_o
    mov di, ffv_n
    mov ax, [si + B_A]          ; the meeting: [ffv_ix0] to [ffv_ix1] by
    mov cx, ax                  ; [ffv_iy0] to [ffv_iy1]
    add cx, [si + B_W]
    mov bx, [di + B_A]
    mov dx, bx
    add dx, [di + B_W]
    cmp ax, bx
    jae .i1
    mov ax, bx
.i1:
    cmp cx, dx
    jbe .i2
    mov cx, dx
.i2:
    cmp ax, cx                  ; (side by side: apart)
    jae .apart
    mov [ffv_ix0], ax
    mov [ffv_ix1], cx
    mov ax, [si + B_Y]
    mov [ffv_top], ax           ; (and the highest and the lowest line of both)
    mov cx, ax
    add cx, [si + B_H]
    mov [ffv_bot], cx
    mov bx, [di + B_Y]
    mov dx, bx
    add dx, [di + B_H]
    cmp ax, bx
    jae .i3
    mov ax, bx
    jmp short .i4
.i3:
    mov [ffv_top], bx
.i4:
    cmp cx, dx
    jbe .i5
    mov cx, dx
    jmp short .i6
.i5:
    mov [ffv_bot], dx
.i6:
    cmp ax, cx                  ; (one above the other: apart)
    jb .meet
.apart:
    jmp .both
.meet:
    mov [ffv_iy0], ax
    mov [ffv_iy1], cx
    mov ax, [si + B_A]          ; THE UNION: from [ffv_ux] and [ffv_top], BX by
    mov bx, [di + B_A]          ; BP
    mov cx, ax
    add cx, [si + B_W]
    mov dx, bx
    add dx, [di + B_W]
    cmp ax, bx
    jbe .u1
    mov ax, bx
.u1:
    cmp cx, dx
    jae .u2
    mov cx, dx
.u2:
    mov [ffv_ux], ax
    sub cx, ax
    mov bx, cx
    mov bp, [ffv_bot]
    sub bp, [ffv_top]
    sub cx, [di + B_W]          ; how much of it is not the new box: under five
    shl cx, 1                   ; rows, or an address and a row, and the union
    shl cx, 1                   ; is the cheaper (a call is a dozen addresses')
    add cx, bp
    sub cx, [di + B_H]
    jz .same0
    cmp cx, 5
    ja .far
    jmp .union
.far:
    mov bx, si                  ; (a flipper changing pose under the old box:
    mov di, [ffv_sold]          ; what goes back is the new pose)
    call ffv_ppatch
    mov ax, [ffv_n + B_Y]
    call ffv_mul80
    add ax, [ffv_n + B_A]
    mov [ffv_ng], ax
    jmp .moved
.same0:                         ; (nothing but the new box: the same box, or
    cmp bx, [si + B_W]          ; the old one is within it)
    jne .union
    cmp bp, [si + B_H]
    jne .union
    ; THE SAME BOX (a ball held, a flipper moving under it): the save area as it
    ; is, and it stays the one
    mov bx, si
    mov di, [ffv_sold]
    call ffv_ppatch
    mov ax, [ffv_og]
    mov [ffv_ng], ax
    mov [ffv_w + 2], ax
    mov ax, [ffv_sold]
    xchg ax, [ffv_snew]
    mov [ffv_sold], ax
    FFV_AT mov word [ffv_w]
    mov ax, [ffv_n + B_W]
    mov [ffv_w + 4], ax
    mov ax, [ffv_n + B_H]
    mov [ffv_w + 6], ax
    mov byte [ffv_nw], 1
    call .onto
    jmp .done
.union:
    ; A BALL THAT CRAWLS: the union in the compose buffer - the old box out of
    ; its save area, what is round it off the glass - and one copy back
    mov [ffv_w + 4], bx
    mov [ffv_w + 6], bp
    mov ax, [ffv_top]
    call ffv_mul80              ; (clobbers BX)
    add ax, [ffv_ux]
    mov [ffv_w + 2], ax
    FFV_AT mov word [ffv_w]
    mov byte [ffv_nw], 1
    mov si, [ffv_o + B_Y]
    sub si, [ffv_top]
    shl si, 1
    mov di, [ffv_r80 + si]
    add di, [ffv_o + B_A]
    sub di, [ffv_ux]
    FFV_AT add di
    mov si, [ffv_sold]
    mov bx, [ffv_o + B_W]
    mov bp, [ffv_o + B_H]
    call ffv_lcopy
    mov bp, [ffv_o + B_Y]       ; above the old box, the union wide...
    sub bp, [ffv_top]
    jz .v1
    xor si, si
    xor cx, cx
    mov bx, [ffv_w + 4]
    call .ustrip
.v1:
    mov si, [ffv_o + B_Y]       ; ...below it...
    add si, [ffv_o + B_H]
    mov bp, [ffv_bot]
    sub bp, si
    jz .v2
    sub si, [ffv_top]
    xor cx, cx
    mov bx, [ffv_w + 4]
    call .ustrip
.v2:
    mov bx, [ffv_o + B_A]       ; ...left of it...
    sub bx, [ffv_ux]
    jz .v3
    xor cx, cx
    call .uside
.v3:
    mov cx, [ffv_o + B_A]       ; ...and right of it
    add cx, [ffv_o + B_W]
    sub cx, [ffv_ux]
    mov bx, [ffv_w + 4]
    sub bx, cx
    jz .v4
    call .uside
.v4:
    cmp word [ffv_nn], 0        ; (a flipper changing pose under it: as it
    je .v5                      ; will be)
    mov ax, [ffv_ux]
    mov [ffv_u + B_A], ax
    mov ax, [ffv_top]
    mov [ffv_u + B_Y], ax
    mov ax, [ffv_w + 4]
    mov [ffv_u + B_W], ax
    mov ax, [ffv_w + 6]
    mov [ffv_u + B_H], ax
    mov bx, ffv_u
    FFV_AT mov di
    call ffv_ppatch
.v5:
    mov si, [ffv_n + B_Y]       ; the new box's pixels, kept for next time
    sub si, [ffv_top]
    shl si, 1
    mov si, [ffv_r80 + si]
    add si, [ffv_n + B_A]
    sub si, [ffv_ux]
    mov ax, si
    add ax, [ffv_w + 2]
    mov [ffv_ng], ax
    FFV_AT add si
    mov [ffv_cpos], si
    mov di, [ffv_snew]
    mov bx, [ffv_n + B_W]
    mov bp, [ffv_n + B_H]
    call ffv_lcopy
    call ffv_planes             ; ...and the ball
    call ffv_cover
    jmp .done
; a strip of the union, off the glass: SI = its first line and CX its first
; address in it, BX addresses by BP lines. .uside: the old box's lines
.uside:
    mov bp, [ffv_o + B_H]
    mov si, [ffv_o + B_Y]
    sub si, [ffv_top]
.ustrip:
    shl si, 1
    mov si, [ffv_r80 + si]
    add si, cx
    mov di, si
    add si, [ffv_w + 2]
    FFV_AT add di
    jmp ffv_lcopy
.moved:
    mov si, [ffv_iy0]           ; the meeting, from save area to save area
    mov di, si
    sub si, [ffv_o + B_Y]
    sub di, [ffv_n + B_Y]
    shl si, 1
    shl di, 1
    mov si, [ffv_r80 + si]
    mov di, [ffv_r80 + di]
    mov bx, [ffv_ix0]
    add si, bx
    add di, bx
    sub si, [ffv_o + B_A]
    sub di, [ffv_n + B_A]
    add si, [ffv_sold]
    add di, [ffv_snew]
    neg bx
    add bx, [ffv_ix1]
    mov bp, [ffv_iy1]
    sub bp, [ffv_iy0]
    call ffv_lcopy
    mov ax, [ffv_n + B_Y]       ; the strips: above it...
    mov cx, [ffv_iy0]
    sub cx, ax
    jz .g1
    mov bx, [ffv_n + B_A]
    mov dx, [ffv_n + B_W]
    call .gstrip
.g1:
    mov ax, [ffv_iy1]           ; ...below...
    mov cx, [ffv_n + B_Y]
    add cx, [ffv_n + B_H]
    sub cx, ax
    jz .g2
    mov bx, [ffv_n + B_A]
    mov dx, [ffv_n + B_W]
    call .gstrip
.g2:
    mov bx, [ffv_n + B_A]       ; ...left...
    mov dx, [ffv_ix0]
    sub dx, bx
    jz .g3
    call .gside
.g3:
    mov bx, [ffv_ix1]           ; ...and right of it
    mov dx, [ffv_n + B_A]
    add dx, [ffv_n + B_W]
    sub dx, bx
    jz .ball
    call .gside
.ball:
    call .onto                  ; the ball over a copy of it
    ; the copies, top one first: the strip above, the new box, the strips
    ; beside it, the strip below
    mov di, ffv_w
    mov byte [ffv_nw], 0
    mov ax, [ffv_o + B_Y]
    mov cx, [ffv_iy0]
    sub cx, ax
    jbe .s1
    mov bx, [ffv_o + B_A]
    mov dx, [ffv_o + B_W]
    call .strip
.s1:
    FFV_AT mov word [di]
    mov ax, [ffv_ng]
    mov [di + 2], ax
    mov ax, [ffv_n + B_W]
    mov [di + 4], ax
    mov ax, [ffv_n + B_H]
    mov [di + 6], ax
    add di, 8
    inc byte [ffv_nw]
    mov bx, [ffv_o + B_A]       ; left of the meeting
    mov dx, [ffv_ix0]
    sub dx, bx
    jbe .s2
    mov ax, [ffv_iy0]
    mov cx, [ffv_iy1]
    sub cx, ax
    call .strip
.s2:
    mov bx, [ffv_ix1]           ; right of it
    mov dx, [ffv_o + B_A]
    add dx, [ffv_o + B_W]
    sub dx, bx
    jbe .s3
    mov ax, [ffv_iy0]
    mov cx, [ffv_iy1]
    sub cx, ax
    call .strip
.s3:
    mov ax, [ffv_iy1]           ; below
    mov cx, [ffv_o + B_Y]
    add cx, [ffv_o + B_H]
    sub cx, ax
    jbe .s4
    mov bx, [ffv_o + B_A]
    mov dx, [ffv_o + B_W]
    call .strip
.s4:
    jmp .done
; a strip of the OLD box - AX = its first line, CX = lines, BX = its first
; address, DX = addresses - from the old box's save area to the glass, listed
; at DI. -> DI the next entry. Clobbers AX, BX, SI
.strip:
    mov [di + 4], dx
    mov [di + 6], cx
    sub ax, [ffv_o + B_Y]
    mov si, ax
    shl si, 1
    sub bx, [ffv_o + B_A]
    add bx, [ffv_r80 + si]      ; BX = where in the old box
    mov ax, bx
    add ax, [ffv_sold]
    mov [di], ax
    add bx, [ffv_og]
    mov [di + 2], bx
    add di, 8
    inc byte [ffv_nw]
    ret
; a strip of the NEW box, as above, from the glass to the new save area, a
; sprite's pose-to-be put in it. Clobbers everything but DS
.gside:
    mov ax, [ffv_iy0]
    mov cx, [ffv_iy1]
    sub cx, ax
.gstrip:
    mov [ffv_u + B_Y], ax
    mov [ffv_u + B_H], cx
    mov [ffv_u + B_A], bx
    mov [ffv_u + B_W], dx
    sub ax, [ffv_n + B_Y]
    mov si, ax
    shl si, 1
    sub bx, [ffv_n + B_A]
    add bx, [ffv_r80 + si]
    mov si, bx
    mov di, bx
    add si, [ffv_ng]
    add di, [ffv_snew]
    mov bx, dx
    mov bp, cx
    push di
    call ffv_lcopy
    pop di
    mov bx, ffv_u
    jmp ffv_ppatch
; the new box's save area into the compose buffer, and the ball on it
.onto:
    mov si, [ffv_snew]
    FFV_AT mov di
    mov bx, [ffv_n + B_W]
    mov bp, [ffv_n + B_H]
    call ffv_lcopy
    FFV_AT mov word [ffv_cpos]
    call ffv_planes
    jmp ffv_cover
.both:                          ; too far apart: restore the old, compose the
    mov ax, [ffv_n + B_Y]       ; new, the upper one first
    cmp ax, [ffv_o + B_Y]
    jb .newfirst
    mov di, ffv_w
    call ffv_wold
    mov di, ffv_w + 8
    call ffv_wnew
    mov ax, [ffv_o + B_Y]
    mov [ffv_top], ax
    mov ax, [ffv_n + B_Y]
    add ax, [ffv_n + B_H]
    mov [ffv_bot], ax
    jmp short .two
.newfirst:
    mov di, ffv_w
    call ffv_wnew
    call ffv_lmode              ; (the planes left write mode 0)
    mov di, ffv_w + 8
    call ffv_wold
    mov ax, [ffv_n + B_Y]
    mov [ffv_top], ax
    mov ax, [ffv_o + B_Y]
    add ax, [ffv_o + B_H]
    mov [ffv_bot], ax
.two:
    mov byte [ffv_nw], 2
    jmp short .done
.alone:                         ; no old box: the new one alone
    mov di, ffv_w
    call ffv_wnew
    mov ax, [ffv_n + B_Y]
    mov [ffv_top], ax
    add ax, [ffv_n + B_H]
    mov [ffv_bot], ax
    mov byte [ffv_nw], 1
    jmp short .done
.restore:                       ; no new box: the old one's pixels back
    mov di, ffv_w
    call ffv_wold
    mov ax, [ffv_o + B_Y]
    mov [ffv_top], ax
    add ax, [ffv_o + B_H]
    mov [ffv_bot], ax
    mov byte [ffv_nw], 1
.done:
    mov dx, 3CEh                ; write mode 0 again
    mov ax, 4005h
    out dx, ax
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    mov al, [ffv_new]           ; what was drawn is the next image's old box
    mov [ffv_old], al
    or al, al
    jz .ret
    push ds
    pop es
    mov si, ffv_n
    mov di, ffv_o
    mov cx, B_SIZE / 2
    rep movsw
    mov ax, [ffv_nfr]
    mov [ffv_ofr], ax
    mov al, [ffv_nsh]
    mov [ffv_osh], al
    mov al, [ffv_under]
    mov [ffv_ounder], al
    mov ax, [ffv_sold]
    xchg ax, [ffv_snew]
    mov [ffv_sold], ax
    mov ax, [ffv_ng]
    mov [ffv_og], ax
.ret:
    xor al, al                  ; near the view's top: this box goes first
    mov bx, [ffv_bot]
    sub bx, [ffv_line]
    jle .out
    mov bx, [ffv_top]
    sub bx, [ffv_line]
    cmp bx, FFV_TOPG
    jge .out
    mov al, FFR_ROW0
.out:
    cmp byte [ffv_pdue], 0      ; A SPRITE DUE WITHIN FFV_TOPG LINES OF THE
    je .o9                      ; VIEW'S TOP leads the beam as a box there
    mov bx, [ffv_pmin]          ; does: FFV_BALLW first, interrupts off, the
    cmp bx, 0FFFFh              ; palette at the next window. Written after
    je .o9                      ; the palette, the upper flipper at the top of
    sub bx, [ffv_line]          ; the view changed pose a refresh late in a
    cmp bx, FFV_TOPG            ; frame that ran long (FLIPPER-SPEC 26). (0FFFFh:
    jge .o9                     ; what is due is a loose thing out of the view)
    or al, FFR_ROW0
.o9:
    ; BUT NOT WHILE A WHOLE LOOK WAITS (a table with ends: FLIPPER-SPEC 111.3). After the box a
    ; window has room for ten colours, and a look is over two hundred: with the ball at the
    ; view's top its colours, and all that turns, stood for as long as it was there - half a
    ; second as ESCAPEMENT's music box throws it out. For the images a look takes, some ten, the
    ; box is behind the beam in the first of an image's two refreshes
    cmp word [ffv_zbk], 0
    je .o10
    mov bx, [ffv_pwt]
    sub bx, [ffv_pwh]
    and bx, 2 * FFV_PQ - 1
    cmp bx, 2 * FFV_ZMANY
    jae .many
    cmp byte [ffv_zgo], 0       ; (and till all but its last are in)
    je .o10
    cmp bx, 2 * FFV_ZFEW
    jb .few
.many:
    mov byte [ffv_zgo], 1
    and al, ~FFR_ROW0
    jmp short .o10
.few:
    mov byte [ffv_zgo], 0
.o10:
    mov [ffv_zrow0], al
..@ffv_t_comp1:
    FF_VERB_OUT

; ffv_dues - THE SPRITES OWED TO THE GLASS ([ffv_ol], a list), one look at each
; an image: is it DUE - in the view? One that is not waits: nobody can see it,
; and the time after the sync is the ball's. And does its box meet a box of the
; ball's, the old or the new, or lie between them: those few are [ffv_nl], and
; ffv_ppatch looks at no other. Clobbers everything but DS
ffv_dues:
    mov word [ffv_pmin], 0FFFFh
    xor ax, ax                  ; what holds both boxes: AX to BX, CX to DX
    xor bx, bx
    xor cx, cx
    xor dx, dx
    cmp byte [ffv_new], 0
    je .o
    mov ax, [ffv_n + B_A]
    mov bx, ax
    add bx, [ffv_n + B_W]
    mov cx, [ffv_n + B_Y]
    mov dx, cx
    add dx, [ffv_n + B_H]
    cmp byte [ffv_old], 0
    je .have
    mov si, [ffv_o + B_A]       ; (joined to the old one)
    cmp ax, si
    jbe .j1
    mov ax, si
.j1:
    add si, [ffv_o + B_W]
    cmp bx, si
    jae .j2
    mov bx, si
.j2:
    mov si, [ffv_o + B_Y]
    cmp cx, si
    jbe .j3
    mov cx, si
.j3:
    add si, [ffv_o + B_H]
    cmp dx, si
    jae .have
    mov dx, si
    jmp short .have
.o:
    cmp byte [ffv_old], 0
    je .have
    mov ax, [ffv_o + B_A]
    mov bx, ax
    add bx, [ffv_o + B_W]
    mov cx, [ffv_o + B_Y]
    mov dx, cx
    add dx, [ffv_o + B_H]
.have:
    mov [ffv_rx0], ax
    mov [ffv_rx1], bx
    mov [ffv_ry0], cx
    mov [ffv_ry1], dx
    mov ax, [ffv_line]
    add ax, 200 + FFV_PM
    mov [ffv_vend], ax
    mov si, ffv_ol
    mov di, si
    mov cx, [ffv_oln]
    or cx, cx
    jz .done
    push ds
    pop es
    xor bh, bh
.due:
    lodsb
    mov bl, al
    cmp [ffv_po + bx], bh
    jne .dk
    mov [ffv_oin + bx], bh      ; (written since: dropped)
    loop .due
    jmp short .done
.dk:
    stosb
    shl bx, 1
    mov bp, [ffv_recp + bx]
    shr bx, 1
    mov ax, [ds:bp + FFJF_Y]
    mov dx, ax
    add dx, [ds:bp + FFJF_H]    ; its lines: AX to DX
    cmp ax, [ffv_vend]
    jae .out
    cmp dx, [ffv_line]
    jbe .out
    mov byte [ffv_pq + bx], 1
    mov byte [ffv_pdue], 1
    cmp ax, [ffv_pmin]          ; (the highest of the due)
    jae .near
    mov [ffv_pmin], ax
    jmp short .near
.out:
    mov [ffv_pq + bx], bh
    cmp bx, [ffv_lfst]          ; (A LOOSE THING'S TWO GO TOGETHER, in view or
    jb .near                    ; not: they may be on the same lines, and the
    mov byte [ffv_pq + bx], 1   ; one that waited went down over the other)
    mov byte [ffv_pdue], 1
.near:
    cmp ax, [ffv_ry1]
    jae .nx
    cmp dx, [ffv_ry0]
    jbe .nx
    mov ax, [ds:bp + FFJF_X]
    cmp ax, [ffv_rx1]
    jae .nx
    add ax, [ds:bp + FFJF_W]
    cmp ax, [ffv_rx0]
    jbe .nx
    mov bp, [ffv_nn]
    mov [ds:bp + ffv_nl], bl
    inc word [ffv_nn]
.nx:
    dec cx
    jz .done
    jmp .due
.done:
    sub di, ffv_ol
    mov [ffv_oln], di
    mov ax, di
    or al, ah
    mov [ffv_anyo], al
    ret

; ffv_wnew - the new box composed alone: the glass to its save area, that to
; the compose buffer, the ball; and its copy back listed at DI
ffv_wnew:
    push di
    mov ax, [ffv_n + B_Y]
    call ffv_mul80
    add ax, [ffv_n + B_A]
    mov [di + 2], ax
    mov [ffv_ng], ax
    mov si, ax
    mov di, [ffv_snew]
    mov bx, [ffv_n + B_W]
    mov bp, [ffv_n + B_H]
    call ffv_lcopy
    mov bx, ffv_n               ; (a flipper changing pose under it)
    mov di, [ffv_snew]
    call ffv_ppatch
    call ffv_v_ballc.onto
    pop di
    FFV_AT mov word [di]
    mov ax, [ffv_n + B_W]
    mov [di + 4], ax
    mov ax, [ffv_n + B_H]
    mov [di + 6], ax
    ret

; ffv_wold - the old box's restore, listed at DI: its save area to the glass
ffv_wold:
    push di                     ; (a flipper changing pose under it: what
    mov bx, ffv_o               ; goes back is the new pose)
    mov di, [ffv_sold]
    call ffv_ppatch
    pop di
    mov ax, [ffv_sold]
    mov [di], ax
    mov ax, [ffv_og]
    mov [di + 2], ax
    mov ax, [ffv_o + B_W]
    mov [di + 4], ax
    mov ax, [ffv_o + B_H]
    mov [di + 6], ax
    ret

; -----------------------------------------------------------------------------
; ffv_lcopy - a rectangle inside VRAM through the latches (n_restore's rows):
; SI = from, DI = to, BX = addresses a line, BP = lines; write mode 1 and all
; four planes already set. Clobbers all but DS.
; CHANGED from the ancestor (FLIPPER-SPEC 36, 89): the rows are STRAIGHT CODE,
; entered as many rows from its end as are asked for. Up to FFV_CWMAX addresses
; a row is so many MOVSBs and two ADDs: 18 clocks an address and 8 a row, where
; REP MOVSB is 17 and 33 - under 25 addresses the MOVSBs win, and the ball's
; boxes are 4 to 6. (MOVSW would move the second address's latches twice.)
; -----------------------------------------------------------------------------
FFV_CWMAX   equ FFBC_MAXW
FFV_CROWS   equ FFBC_MAXH       ; rows a width's straight code has
ffv_lcopy:
    mov ax, FFV_STRIDE
; ffv_pcopy - the same from a place AX addresses to a line (a pose's store):
; SI = from, DI = to (80 to a line), BX = addresses a line, BP = lines.
; Clobbers all but DS
ffv_pcopy:
    mov dx, FFV_STRIDE
    sub ax, bx                  ; AX, DX = from a row's end to the next, from
    sub dx, bx                  ; and to
    cmp bx, FFV_CWMAX
    ja .rep
    shl bx, 1
    mov bx, [ffv_cpw + bx]      ; this width's entries, by rows
    mov cx, bp
    xor bp, bp                  ; BP = times its sixteen rows again
    cmp cx, FFV_CROWS
    ja .tall
.go:
    shl cx, 1
    add bx, cx
    mov cx, [bx]
    mov bx, [ffv_vseg]
    push ds
    mov es, bx
    mov ds, bx
    jmp cx                      ; STKBALANCE-OK: a jump into straight code
.tall:
    inc bp
    sub cx, FFV_CROWS
    cmp cx, FFV_CROWS
    ja .tall
    jmp short .go
.rep:
    push ds
    mov cx, [ffv_vseg]
    mov es, cx
    mov ds, cx
    mov cx, bp                  ; the rows over a whole number of blocks first,
    and cx, byte FFV_UCOPY - 1  ; then the blocks
    shl cx, 1
    shl cx, 1
    shl cx, 1                   ; (a row's block is 8 bytes)
    neg cx
    add cx, ..@ffv_ucopy1
    jmp cx                      ; STKBALANCE-OK: a jump into straight code
..@ffv_ucopy0:
%rep FFV_UCOPY
    mov cx, bx
    rep movsb
    add si, ax
    add di, dx
%endrep
..@ffv_ucopy1:
    sub bp, byte FFV_UCOPY
    jnc ..@ffv_ucopy0
    pop ds
    ret
    times (8 * FFV_UCOPY) - (..@ffv_ucopy1 - ..@ffv_ucopy0) db 0 ; (a block IS 8 bytes,
    times (..@ffv_ucopy1 - ..@ffv_ucopy0) - (8 * FFV_UCOPY) db 0 ; or the build stops)
%macro FFV_CBLOCK 1
ffv_cb%1:
 %rep FFV_CROWS
  %rep %1
    movsb
  %endrep
    add si, ax
    add di, dx
 %endrep
ffv_ce%1:
    dec bp
    js %%x
    jmp ffv_cb%1
%%x:
    pop ds                      ; STKBALANCE-OK: ffv_pcopy's
    ret
%endmacro
%assign ffv_i 1
%rep FFV_CWMAX
    FFV_CBLOCK ffv_i
 %assign ffv_i ffv_i + 1
%endrep
; ffv_clist - the copies listed at BX in the ball's chunk (FFBC_*, made ready by
; ffv_clinit), store to glass; write mode 1. A block's end takes its DS off the
; stack: the list's, so the next record is read at once. Clobbers all but DS
ffv_clist:
    push ds
    mov es, [ffv_vseg]
    mov ds, [ffv_dseg]
    xor ax, ax
    xor dx, dx
.n:
    mov cx, [bx + FFBC_W]
    jcxz .e
    mov si, [bx + FFBC_SRC]
    mov di, [bx + FFBC_DST]
    mov al, [bx + FFBC_SA]
    mov dl, [bx + FFBC_DA]
    add bx, FFBC_SIZE
    xor bp, bp
    call .go
    jmp short .n
.go:
    push ds
    push es
    pop ds
    jmp cx                      ; STKBALANCE-OK: the block's end pops DS, and returns
.e:
    pop ds
    ret

; ffv_clinit - [ffv_bcp]: the flippers' lists in the ball's chunk, or 0; each copy's
; size made the address of its code, its place in the store one in VRAM. Once a
; launch, the chunk being fresh off the disk. Clobbers all but DS
    FFV_ONCE
ffv_clinit:
    mov es, [ffv_dseg]
    mov si, [es:FFBV_PAIR]
    mov [ffv_bcp], si
    or si, si
    jz .r
    mov ax, [es:FFBV_PAIR + 2]
    shl ax, 1
    add si, ax
    mov cx, [es:FFBV_PAIR + 4]
.l:
    mov ax, [es:si + FFBC_W]
    or ax, ax
    jz .n
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov bx, [ffv_cpw + bx]
    mov al, ah
    xor ah, ah
    shl ax, 1
    add bx, ax
    mov ax, [bx]
    mov [es:si + FFBC_W], ax
    mov ax, [ffv_fj + FFJ_STORE]
    add [es:si + FFBC_SRC], ax
.n:
    add si, FFBC_SIZE
    loop .l
.r:
    ret
    FFV_STAY

    align 2, db 0
ffv_cpw:    dw 0                ; (by the width: its entries, less rows 0's)
%assign ffv_i 1
%rep FFV_CWMAX
    dw ffv_cpr + (ffv_i - 1) * 2 * FFV_CROWS - 2
 %assign ffv_i ffv_i + 1
%endrep
ffv_cpr:
%assign ffv_i 1
%rep FFV_CWMAX
 %assign ffv_j 1
 %rep FFV_CROWS
    dw ffv_ce %+ ffv_i - ffv_j * (ffv_i + 4)
  %assign ffv_j ffv_j + 1
 %endrep
 %assign ffv_i ffv_i + 1
%endrep

; -----------------------------------------------------------------------------
; ffv_cover - THE BALL UNDER WHAT STANDS ABOVE THE FLOOR (FLIPPER-SPEC 60),
; called after the ball is composed at each of FFV_BALLC's three sites. When
; the look said the new box may lie on cover ([ffv_under]), the plate's
; pixels are put back over the ball where the fine map has a bit: for each
; covered address of the box, the sequencer's map mask is that address's
; covered pixels - a pixel is a plane - and one latched byte goes from the
; box's save area (the plate under the box, with the props' poses-to-be
; ffv_ppatch wrote there: [ffv_snew]) to the composed box ([ffv_cpos]). The
; erase is the save area's as before; a blur frame is a box like any other.
; The study's prototype (docs/reports/FLIPPER-OCCLUSION-2026-12-22.md),
; CHANGED: the near map's one look where it had a rectangle and a coarse map
; of tiles, and the fine map padded so that no address is clipped.
; Leaves write mode 0, as ffv_planes does. Clobbers everything but DS
; -----------------------------------------------------------------------------
; THE SCAN IS BY WORDS AND BY THE BOX'S WIDTH (the optimisation pass,
; FLIPPER-SPEC 60.6): a line is two or three LODSW - a word with nothing in
; it is one test for two addresses - in straight code for each width a box
; can have (4, 5, 6), the puts reaching their address by a displacement so
; that nothing is counted along a line. The first build looked at an address
; at a time round a LOOP: 330 clocks a line of six where this is about 150
%macro FFV_COVPUT 1             ; AL = the address's covered pixels, not 0:
    out dx, al                  ; their planes (the sequencer is at its mask)...
    mov al, [es:bx + di + %1]   ; the latches: the plate's byte...
    mov [es:bp + di + %1], al   ; ...onto the ball, those planes only
%endmacro
%macro FFV_COVW 1               ; the map's next word: addresses %1, %1 + 1
    lodsw
    or ax, ax
    jz %%n
    mov cl, ah
    or al, al
    jz %%h
    FFV_COVPUT %1
%%h:
    or cl, cl
    jz %%n
    mov al, cl
    FFV_COVPUT %1 + 1
%%n:
%endmacro
%macro FFV_COVB 1               ; ...and a last odd address
    lodsb
    or al, al
    jz %%n
    FFV_COVPUT %1
%%n:
%endmacro
%macro FFV_COVLINE 0            ; a line's end: CH lines left
    add si, [ffv_cskip]
    add di, FFV_STRIDE
    dec ch
%endmacro
ffv_cover:
..@ffv_t_cov0:
    cmp byte [ffv_under], 0
    je .r
    mov es, [ffv_vseg]
    mov dx, 3CEh                ; write mode 1: a byte moved is the latches
    mov ax, 4105h
    out dx, ax
    mov dx, 3C4h                ; (the map mask's number, for every zone)
    mov al, 2
    out dx, al
    mov bx, ffv_cz - Z_SIZE     ; a zone at a time (FLIPPER-SPEC 60.7): the first that
    mov ax, [ffv_n + B_Y]       ; ends below the box's first line - there is always one
.s:
    add bx, byte Z_SIZE
    cmp ax, [bx + Z_Y1]
    jae .s
.z:
    mov ax, [ffv_n + B_Y]       ; (no more of its lines?)
    add ax, [ffv_n + B_H]
    cmp ax, [bx + Z_Y0]
    jbe .ze
    push bx
    call ffv_covzone
    pop bx
    add bx, byte Z_SIZE
    jmp short .z
.ze:
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
.r:
..@ffv_t_cov1:
    ret

; ffv_covzone - the new box's lines in the zone at BX, its covered addresses
; put back. ES = the card's, write mode 1. Clobbers everything but DS, ES
ffv_covzone:
    mov ax, [ffv_n + B_Y]       ; the box's lines inside the zone: AX, DX of them
    mov dx, ax
    add dx, [ffv_n + B_H]
    cmp ax, [bx + Z_Y0]
    jae .y0
    mov ax, [bx + Z_Y0]
.y0:
    cmp dx, [bx + Z_Y1]
    jbe .y1
    mov dx, [bx + Z_Y1]
.y1:
    sub dx, ax
    jbe .none
    mov cx, [ffv_n + B_A]       ; where its first address is in a line: the
    cmp cx, [bx + Z_MID]        ; left side's place, the right side's, or
    jb .left                    ; the middle, where the zone has nothing
    cmp cx, [bx + Z_SPLIT]
    jb .none
    sub cx, [bx + Z_XR]
    jmp short .at
.none:
    ret
.left:
    sub cx, [bx + Z_XL]
.at:
    mov di, cx                  ; (a box beside all that the zone holds: another
    add di, byte FFCV_PAD       ; zone's lines are what it has of cover)
    cmp di, [bx + Z_STRIDE]
    jae .none
..@ffv_t_cov2:
    mov [ffv_cvl], dx
    push ax
    sub ax, [bx + Z_Y0]         ; the map's byte: the zone's stride a line
    jz .top                     ; (a box that came in from the zone above)
    mul word [bx + Z_STRIDE]
.top:
    add ax, cx
    add ax, [bx + Z_BASE]
    mov si, ax
    mov ax, [bx + Z_STRIDE]
    sub ax, [ffv_n + B_W]
    mov [ffv_cskip], ax
    pop ax
    sub ax, [ffv_n + B_Y]       ; the box's: FFV_STRIDE a line
    jz .head
    call ffv_mul80
.head:
    mov di, ax
    mov dx, 3C5h
    mov ch, [ffv_cvl]
    cmp byte [ffv_n + B_W], 5
    mov bx, [ffv_snew]
    mov bp, [ffv_cpos]
    jb .l4
    je .j5
    jmp .l6
.j5:
    jmp .l5
.d4:
    ret
.l4:
    FFV_COVW 0
    FFV_COVW 2
    FFV_COVLINE
    jz .d4
    jmp .l4
.l5:
    FFV_COVW 0
    FFV_COVW 2
    FFV_COVB 4
    FFV_COVLINE
    jz .done
    jmp .l5
.l6:
    FFV_COVW 0
    FFV_COVW 2
    FFV_COVW 4
    FFV_COVLINE
    jz .done
    jmp .l6
.done:
    ret

    FFCOV_CODE


; -----------------------------------------------------------------------------
; ffv_planes - the ball's frame, or a loose picture, into VRAM at [ffv_cpos]
; (n_sprite.plane): for each plane of the frame, one sequencer write and its
; bytes. A frame shifted s pixels puts its plane p on the card's plane (p + s) &
; 3, one address on when p + s passes 3. Leaves write mode 0. Clobbers everything
; but DS.
; CHANGED from the ancestor (FLIPPER-SPEC 89). A run a row was 67 clocks beside
; its bytes: the 8088 pays for REP's start and for every byte of code. Now
;   A ROLL FRAME, whose outline is always the same disc ([ffv_frun] = 0), is
;       straight code: MOVSW and MOVSB along a row, one ADD to the next;
;   any other shape is RECTANGLES (tools/fftable.py vga_shape), one row of
;       straight code after another, entered at the row that leaves the rows
;       it has. Its records' second words are the entries themselves
;       (ffv_shinit), so from one to the next is a load and a jump.
; In both AL is the plane's mask and BP its address 0, and MOVS touches neither
; -----------------------------------------------------------------------------
%macro FFV_MOVS 1               ; a row's %1 bytes
 %rep (%1) / 2
    movsw
 %endrep
 %rep (%1) & 1
    movsb
 %endrep
%endmacro
%macro FFV_RNEXT 0              ; the next record: where, and what
    mov di, [bx]
    add di, bp
    add bx, byte 4
    jmp [bx - 2]                ; STKBALANCE-OK: a jump into straight code
%endmacro
%macro FFV_RNEXTP 0             ; the next plane of the card, AL and BP
    shl al, 1
    test al, 10h
    jz %%s
    mov al, 1
    inc bp
%%s:
    out dx, al
%endmacro
%macro FFV_DROW 3               ; the disc's plane %1: a row whose pixels begin
 %assign ffv_a0 (%2 - %1 + 3) / 4 ; at %2, row %3
 %assign ffv_a1 (16 - %2 - %1 + 3) / 4
 %if ffv_dat < 0
    lea di, [bp + %3 * FFV_STRIDE + ffv_a0]
 %else
    add di, byte %3 * FFV_STRIDE + ffv_a0 - ffv_dat
 %endif
    FFV_MOVS ffv_a1 - ffv_a0
 %assign ffv_dat %3 * FFV_STRIDE + ffv_a1
%endmacro
%macro FFV_DISC 0-*             ; the disc: each row's first pixel
 %assign ffv_dp 0
 %rep 4
  %assign ffv_dat -1
  %assign ffv_dr 0
  %rep %0
    FFV_DROW ffv_dp, %1, ffv_dr
   %assign ffv_dr ffv_dr + 1
   %rotate 1
  %endrep
  %assign ffv_dp ffv_dp + 1
  %if ffv_dp < 4
    FFV_RNEXTP
  %endif
 %endrep
%endmacro
ffv_planes:
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
    mov dx, 3C4h                ; (the sequencer stays at its map mask)
    mov al, 2
    out dx, al
    inc dx
    mov cl, [ffv_nsh]
    mov al, 1
    shl al, cl
    out dx, al
    mov bp, [ffv_cpos]
    mov si, [ffv_fdat]
    mov bx, [ffv_frun]
    mov es, [ffv_vseg]
    push ds
    mov ds, [ffv_bseg]          ; DS = the ball's frames from here
    or bx, bx
    jz .disc
    FFV_RNEXT
.disc:
    FFV_DISC 4, 3, 2, 1, 0, 0, 0, 0, 0, 1, 2, 3, 4 ; (tools/fftable.py DISC)
ffv_shend:                      ; a shape's end
    pop ds                      ; STKBALANCE-OK: ffv_planes's own, pushed there
    ret
ffv_shplane:                    ; a plane's
    FFV_RNEXTP
    FFV_RNEXT
%macro FFV_RBLOCK 1             ; rectangles %1 addresses wide: FFBV_SHH rows
 %rep FFBV_SHH
    FFV_MOVS %1
    add di, byte FFV_STRIDE - %1
 %endrep
ffv_rb%1:
    FFV_RNEXT
%endmacro
    FFV_RBLOCK 1
    FFV_RBLOCK 2
    FFV_RBLOCK 3
    FFV_RBLOCK 4
    FFV_RBLOCK 5
%if FFBV_SHW != 5
 %error "ffv_planes: a block for each width"
%endif

; ffv_shinit - the shapes of the ball chunk in segment AX (0: none) made what
; ffv_planes reads: each record's last word the address of its code. Once a
; launch, the chunk being fresh off the disk. Clobbers AX, BX, CX, DX, SI, DI, ES
    FFV_ONCE
ffv_shinit:
    or ax, ax
    jz .r
    mov es, ax
    xor bx, bx
.a:
    mov si, [es:bx + FFBV_AREA]
    mov cx, [es:bx + FFBV_AREA + 2]
    jcxz .n
.l:
    mov ax, [es:si + 2]         ; AL = addresses, AH = rows
    or al, al
    jnz .rect
    mov di, ffv_shplane
    or ah, ah
    jz .put
    mov di, ffv_shend
    jmp short .put
.rect:
    mov dl, ah
    xor ah, ah
    mov di, ax
    add di, di
    add di, ax                  ; three bytes a width: its end, a row's bytes
    mov al, [ffv_shw + di - 3 + 2]
    mul dl
    mov di, [ffv_shw + di - 3]
    sub di, ax
.put:
    mov [es:si + 2], di
    add si, 4
    loop .l
.n:
    add bx, 4
    cmp bx, 4 * FFBV_NAREA
    jb .a
.r:
    ret
ffv_shw:
%assign ffv_i 1
%rep FFBV_SHW
    dw ffv_rb %+ ffv_i
    db ffv_i / 2 + (ffv_i & 1) + 3
 %assign ffv_i ffv_i + 1
%endrep
    FFV_STAY

; -----------------------------------------------------------------------------
; FFV_BALLW - the listed copies, onto the glass (FLIPPER-SPEC 5.5)
; -----------------------------------------------------------------------------
ffv_v_ballw:
    FF_VERB_IN
    cld
..@ffv_t_boxw0:
    mov cl, [ffv_nw]
    xor ch, ch
    mov al, [ffv_pdue]
    or al, cl
    jz .out
    push cx
    call ffv_lmode
    cmp byte [ffv_pdue], 0      ; the flippers first: what the ball's copies
    je .box                     ; hold under it is their new pose already
    ; ...UNLESS THE BALL'S COPIES ARE WHOLLY ABOVE every due sprite's box:
    ; then they meet none of it, the order changes no pixel, and the beam -
    ; which is on the view's first line 7k clocks after the blank began and
    ; takes 300 a line - is met by the upper thing first. Two flippers'
    ; copies are 10k to 20k: a ball 30 to 70 lines down the view was written
    ; behind the beam and showed its old box for one refresh (FLIPPER-SPEC 26)
    pop cx
    push cx
    jcxz .pw
    mov ax, [ffv_bot]
    cmp ax, [ffv_pmin]
    ja .pw
    call .boxes
    pop cx
    xor cx, cx
    push cx
.pw:
    mov byte [ffv_pdue], 0
..@ffv_t_posew0:
    call ffv_posew
..@ffv_t_posew1:
.box:
    pop cx
    jcxz .mode
    call .boxes
.mode:
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
    mov byte [ffv_nw], 0
.out:
..@ffv_t_boxw1:
    FF_VERB_OUT
.boxes:                         ; the CX listed copies
    mov si, ffv_w
.l:
    push cx
    push si
    mov di, [si + 2]
    mov bx, [si + 4]
    mov bp, [si + 6]
    mov si, [si]
    call ffv_lcopy
    pop si
    pop cx
    add si, 8
    loop .l
    ret

; =============================================================================
; THE DISPLAY (FLIPPER-SPEC 15): apps/flipper/ffdmd.inc, included here with
; this card's writer. Two glass displays show the one canvas; the one the
; view shows is the one written, straight into VRAM, and when the view comes
; to the other it is pointed at and repainted by budget.
; =============================================================================
%define FD_VGA
%define FD_TABS ffv_dtabs
%define FV_DMODE fd_vga_mode
FV_DMODES   equ 2
FV_DLINES   equ 48              ; a display's lines on this card
FV_DVIEW    equ 200             ; ...and the view's
FV_DPITCH   equ 2 * FFV_STRIDE  ; from a dot row to the next
FV_DLPITCH  equ FFV_STRIDE      ; ...and from a line to the next
FV_DNEAR    equ 48              ; lines: two images of the camera's top speed
%macro FV_DHOOK 0               ; (the card's own writer is the row's)
%endmacro
%macro FV_DBEGIN 1              ; (its glass is written as its picture is: a page changes
%endmacro                       ; over a line at a time)
%macro FV_DPAGE 0
%endmacro
%macro FV_DVIS 0                ; (nothing more is kept of the display shown)
%endmacro
%include "ffvdisp.inc"

; ffv_daddr - BX = 4 x a display: AX = its first byte's address in VRAM, DX =
; VRAM's segment. BX is kept
ffv_daddr:
    mov ax, [ffv_dxy + bx + 2]
    push bx
    call ffv_mul80
    pop bx
    add ax, [ffv_dxy + bx]
    mov dx, [ffv_vseg]
    ret

; ffv_dball - ZF = 0 when THE BALL ON THE GLASS LIES OVER THE DISPLAY SHOWN:
; its pixels and the box kept under it must not be written through, so the
; display waits for it to pass (clips play while no ball is drawn).
; Clobbers BX, CX, DX, SI
ffv_dball:
    cmp byte [ffv_old], 0
    je .free
    mov bl, [ffv_dcur]
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov dx, [ffv_dxy + bx + 2]  ; lines: the display's against the box's
    mov cx, [ffv_o + B_Y]
    mov si, cx
    add si, [ffv_o + B_H]
    cmp dx, si
    jae .free
    add dx, FV_DLINES
    cmp dx, cx
    jbe .free
    mov dx, [ffv_dxy + bx]      ; addresses
    mov cx, [ffv_o + B_A]
    mov si, cx
    add si, [ffv_o + B_W]
    cmp dx, si
    jae .free
    add dx, 32
    cmp dx, cx
    jbe .free
    or bl, 1                    ; (it is over the display: not this frame)
    ret
.free:
    xor bx, bx
    ret

; FFV_DSHOW - AX = the budget, ffdmd's units. A clip's next frame when it is
; due; then, unless the ball on the glass lies over the display (ffv_dball),
; dirty rows
ffv_v_dshow:
    FF_VERB_IN
    cld
..@ffv_t_disp0:
    mov di, [ffv_line]          ; (the view's first line: ffv_dpick's)
    call ffv_dfront             ; (the display in view; a clip's frame)
    jne .out
    push ax
    call ffv_dball
    pop ax
    jnz .out
    call ffv_dbud
    call fd_write
.out:
    mov al, [fd_play]           ; (the clip's state, and the rows still
    mov ah, [fd_nd]             ; waiting on both displays: the engine's
    add ah, [fd_nd2]            ; director's)
..@ffv_t_disp1:
    FF_VERB_OUT

; FFV_DLATE - THE DISPLAYS IN THE TIME THE FRAME HAS LEFT (FLIPPER-SPEC 55):
; AX = the budget, DX = 1 when a ball's box is by a display in this image
; (the engine's ffe_dbox: the box this image composed was made from VRAM
; before this, and goes down after the sync). The display shown first -
; unless DX says so, or the ball on the glass lies over it - then the other. -> AL bit 1: rows were written, bit 2: rows of the display
; shown (bit 0 never: nothing is owed to the glass, it is there); AH = the
; rows that still wait, both displays
; FFV_HALF - the ring cards' (FLIPPER-SPEC 67): never called here
ffv_v_half:
    retf

ffv_v_dlate:
    FF_VERB_IN
    cld
    call ffv_dbud
..@ffv_t_dlate0:
    push ax
    cmp byte [ffv_dcur], 0FFh
    je .no
    or dx, dx
    jnz .no
    call ffv_dball
    jnz .no
    pop ax
    stc
    jmp short .go
.no:
    pop ax
    clc
.go:
    call ffv_dlate
    and al, 6                   ; (nothing is owed: the rows are on the glass)
..@ffv_t_dlate1:
    FF_VERB_OUT

; ffv_dbud - AX = a budget in the engine's units, 256 clocks each: in the VGA's, 146,
; while a dot row is one line. Such a unit is 67 to 120 clocks here (measured, a
; floor: FLIPPER-SPEC 87.1). Clobbers BX
ffv_dbud:
    cmp byte [fd_nl], 1
    jne .r
    mov bx, ax
    shr bx, 1
    add ax, bx
    shr bx, 1
    add ax, bx
.r:
    ret

; ffv_dblank - both displays black on the glass (a way of writing lines leaves
; the lines it does not write as they are). Clobbers everything but DS
ffv_dblank:
    xor bx, bx
.b:
    push bx
    mov ax, [ffv_dxy + bx + 2]
    call ffv_mul80              ; (clobbers BX)
    pop bx
    push bx
    add ax, [ffv_dxy + bx]
    mov di, ax
    mov es, [ffv_vseg]
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    mov dx, FFV_STRIDE - 32
    call ffv_dzero
    pop bx
    add bx, 4
    cmp bx, 8
    jb .b
    ret

; ffv_lmode - write mode 1, all four planes: a byte moved is four pixels.
; Clobbers AX, DX
ffv_lmode:
    mov dx, 3CEh
    mov ax, 4105h
    out dx, ax
    mov dx, 3C4h
    mov ax, 0F02h
    out dx, ax
    ret

; =============================================================================
; THE FLIPPERS (FLIPPER-SPEC 13). A pose is the plate with the flipper in it,
; over the flipper's box, and every pose is in VRAM under the buffers
; (FFJ_STORE; one more FFC_ART band put them there): a change of pose is ONE
; latch copy, VRAM to VRAM, of the lines either pose's flipper is on. It is
; OWED from FFV_POSE and paid by FFV_BALLW after the sync, before the ball's
; copies; and what the ball's box is composed over, and what its old box is
; restored from, is patched to the new pose where they meet (ffv_ppatch), so
; the flipper and the ball change in the same refresh and neither is drawn
; twice.
; =============================================================================
FFV_MAXPOSE equ 8
FFV_PM      equ 0               ; lines beyond the view a flipper is still due
FFV_FJSZ    equ FFJ_BYTESV

; FFV_POSE - AX = a flipper, DX = its pose: the lines of its box either
; pose's flipper is on are owed, joined to what is owed already
ffv_v_pose:
    FF_VERB_IN
    cld
..@ffv_t_pose0:
    or ah, ah
    jnz .loose
    call ffv_posereq
.out:
..@ffv_t_pose1:
    FF_VERB_OUT
.loose:
    cmp ah, FFV_SKIN
    je .skin
    call ffv_loose              ; (FFV_LOOSE: ffloose.inc)
    jmp short .out
.skin:                          ; ANOTHER BALL: its frames' segment, and what is
    mov bx, [ffv_b2seg]         ; there is made again whether or not it moves
    or bx, bx
    jz .out
    mov [ffv_skin], al
    or al, al
    jnz .sk0
    mov bx, [ffv_dseg]
.sk0:
    mov [ffv_bseg], bx
    mov word [ffv_ofr], 0FFFFh
    jmp short .out

; FFV_COMMIT - AX = a sprite, DX = its pose: on the glass NOW (the wheel's
; commit; the engine has judged the beam and the deadline and that it meets
; none of the ball's boxes). A lamp's colours still wait for the palette's
; window
ffv_v_commit:
    FF_VERB_IN
    cld
..@ffv_t_commit0:
    push ax
    call ffv_posereq
    pop bx
    cmp byte [ffv_po + bx], 0
    je .out
    push bx
    call ffv_lmode
    pop bx
    call ffv_pone
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
.out:
..@ffv_t_commit1:
    FF_VERB_OUT

; FFV_WCAL - AX = a line, CX = lines, BX = an address in a line, DX =
; addresses: that rectangle of the glass latch-copied onto itself - the
; commit's own copy, for the engine's calibration to time
ffv_v_wcal:
    FF_VERB_IN
    cld
    mov word [ffv_wcx], 0
    call ffv_mul80              ; (clobbers BX: the caller's address is DI's)
    mov si, ax
    add si, [ffv_wcx]
    mov di, si
    mov bx, dx                  ; BX = addresses a line
    mov bp, cx                  ; BP = lines
    push bx
    push bp
    call ffv_lmode
    pop bp
    pop bx
    call ffv_lcopy
    mov dx, 3CEh
    mov ax, 4005h
    out dx, ax
    FF_VERB_OUT

; ffv_posereq - AX = a sprite, DX = its pose: asked for. A lamp's colours are
; owed to the palette; a box's lines - either pose's own - to the glass.
; Clobbers everything but DS
ffv_posereq:
    mov bx, ax
    mov cl, [ffv_pose + bx]
    cmp cl, dl
    je .out
    mov [ffv_pose + bx], dl
    mov ax, FFJF_SIZE
    mul bl
    mov si, ax
    cmp word [ffv_fj + FFJ_FLIP + si + FFJF_W], 0
    jne .box
    cmp word [ffv_fj + FFJ_FLIP + si + FFJF_H], 0FFFFh
    jne .lamp
    mov ax, [ffv_fj + FFJ_FLIP + si + FFJF_X]
    mov [ffv_mnext], al         ; THE MOOD (FLIPPER-SPEC 32): its colours, from
    add ax, [ffv_fj + FFJ_FLIP + si + FFJF_Y] ; the first again, to the pose
    mov [ffv_mend], al          ; asked for - a few a palette window (FFV_PAL)
    mov [ffv_mood], dl
    jmp .out
.lamp:
    cmp word [ffv_pbk], 0       ; (a palette by state has them all: ffvpal.inc)
    jne .out
    call ffv_lowe               ; a LAMP: its two colours, at the next window
    jmp .out                    ; the palette has (FFV_PAL)
.box:
    cmp bx, [ffv_nfl]           ; A FLIPPER ASKED AGAIN BEFORE IT WAS PAID,
    jae .b1                     ; when a box of the ball's was PATCHED to the
    cmp byte [ffv_po + bx], 0   ; pose asked for then (ffv_ppatch): that pose
    je .b1                      ; is on the glass in part, the glass shows no
    cmp byte [ffv_ptouch + bx], 0 ; ONE pose, and the change is paid the wide
    je .b1                      ; way. One that nothing patched - a flipper
    cmp cl, [ffv_shown + bx]    ; worked out of the view - still shows the
    je .b1                      ; pose it showed
    mov byte [ffv_shown + bx], 0FFh
.b1:
    mov byte [ffv_anyo], 1
    mov si, [ffv_fj + FFJ_FLIP + si + FFJF_ROWS]
    add si, ffv_fj              ; SI = its poses' lines
    xor ch, ch
    shl cx, 1
    mov di, cx
    add di, si
    mov ax, [di]                ; AL, AH = the old pose's first line and past
    mov di, dx
    shl di, 1
    add di, si
    mov cx, [di]
    cmp cl, al
    jae .r1
    mov al, cl
.r1:
    cmp ch, ah
    jbe .r2
    mov ah, ch
.r2:
    mov si, bx
    shl si, 1
    cmp byte [ffv_po + bx], 0
    je .new
    mov cx, [ffv_pp + si]
    cmp cl, al
    jae .r3
    mov al, cl
.r3:
    cmp ch, ah
    jbe .owe
    mov ah, ch
    jmp short .owe
.new:
    cmp byte [ffv_oin + bx], 0  ; (onto the list of the owed, if it is not
    jne .owe                    ; there still)
    mov byte [ffv_oin + bx], 1
    mov di, [ffv_oln]
    mov [ffv_ol + di], bl
    inc word [ffv_oln]
.owe:
    mov [ffv_pp + si], ax
    mov byte [ffv_po + bx], 1
.out:
    ret

; ffv_prec - flipper BX (0..): SI = its record, AX = where its pose's first
; owed line is in the store, CX = the owed lines' first, DX = how many.
; Clobbers DI
ffv_prec:
    mov ax, FFJF_SIZE
    mul bl
    mov si, ax
    add si, ffv_fj + FFJ_FLIP
    mov di, bx
    shl di, 1
    mov al, [ffv_pose + bx]
    mul byte [si + FFJF_H]      ; pose x H ...
    xor ch, ch
    mov cl, [ffv_pp + di]
    add ax, cx                  ; ... + the first line ...
    mov dx, [si + FFJF_W]       ; ... x W - or x a whole line's addresses,
    test byte [si + FFJF_AT + 1], 80h ; for a sprite kept BESIDE the compose
    jz .lin                     ; buffer (FFJF_AT below 0: tools/fftable.py
    mov dx, FFV_STRIDE          ; flip_store - 64 of those 72 lines' 80
.lin:                           ; addresses are nobody else's)
    mov [ffv_pstr], dx
    mul dx
    add ax, [si + FFJF_AT]
    add ax, [ffv_fj + FFJ_STORE]
    xor dh, dh
    mov dl, [ffv_pp + di + 1]
    sub dx, cx
    ret

; ffv_posew - every owed flipper's lines, store to glass. Write mode 1.
; Clobbers everything but DS
ffv_posew:
    xor di, di                  ; POSE 0 FIRST - the plate, which is under
.f0:                            ; everything: two boxes may meet (the moon's
    cmp di, [ffv_oln]           ; places), and the one that is "away" must
    jae .p1                     ; not go down over the one that is "here"
    xor bh, bh
    mov bl, [ffv_ol + di]
    inc di
    cmp bx, [ffv_nfl]
    jb .f0
    cmp byte [ffv_pq + bx], 0
    je .f0
    cmp byte [ffv_pose + bx], 0
    jne .f0
    push di
    call ffv_pone
    pop di
    jmp short .f0
.p1:
    xor di, di
.f:
    cmp di, [ffv_oln]
    jae .r
    xor bh, bh
    mov bl, [ffv_ol + di]
    inc di
    cmp byte [ffv_pq + bx], 0
    je .f
    push di
    call ffv_pone
    pop di
    jmp short .f
.r:
    ret

; ffv_pone - sprite BX's owed lines, store to glass. Write mode 1. Preserves BX.
; A FLIPPER whose pose on the glass is known is paid BY A LIST (FLIPPER-SPEC 38,
; 89): tools/fftable.py has, for each pair of poses, the bands of rows, each as
; narrow as the addresses that differ in it, that hold every address the two
; poses' boxes differ in. A flipper is a slanted
; bar in a box of 14 addresses by 42 lines: the lines either pose is on, the
; box wide, were 420 to 590 addresses, and what differs is 170 to 220.
; Anything else - a prop, a flipper whose glass holds no one pose - is ONE
; latch copy of its owed lines, the box wide
ffv_pone:
    mov byte [ffv_pq + bx], 0
    mov byte [ffv_po + bx], 0
    cmp bx, [ffv_nfl]
    jae .wide
    mov dl, [ffv_pose + bx]     ; DL = the pose wanted, AL = the one showing
    mov al, [ffv_shown + bx]
    mov [ffv_shown + bx], dl
    mov byte [ffv_ptouch + bx], 0
    cmp al, dl                  ; (worked out of the view and back where it
    jne .chg                    ; was: the glass has it, and a whole box was
    ret                         ; 12k clocks the frame the view came back)
.chg:
    cmp al, 0FFh
    je .none
    mov si, [ffv_bcp]
    or si, si
    jz .wide
    push bx
    mov cl, al
    mov al, [ffv_fj + FFJ_NPOSE] ; ((the sprite x poses) + from) x poses + to
    mov ch, al
    mul bl
    add al, cl
    mul ch
    xor dh, dh
    add ax, dx
    shl ax, 1
    mov bx, si
    add bx, ax
    mov es, [ffv_dseg]
    add si, [es:bx]
    mov bx, si
    call ffv_clist
    pop bx
    ret
.none:                          ; (no one pose on the glass)
    cmp bx, [ffv_nbd]
    jae .wide
    push bx                     ; KEPT IN BANDS: worked out from the whole box
    mov cl, al                  ; (ffband.inc)
    mov ch, dl
    mov ax, FFJF_SIZE
    mul bl
    mov si, ax
    add si, ffv_fj + FFJ_FLIP
    mov byte [ffv_blo], 0       ; (ffv_bands: all of its box)
    mov al, [si + FFJF_H]
    mov [ffv_bhi], al
    call ffv_bands
    pop bx
    ret
.wide:
    push bx
    call ffv_prec
    push ax
    mov ax, [si + FFJF_Y]
    add ax, cx
    call ffv_mul80              ; (clobbers BX)
    add ax, [si + FFJF_X]
    mov di, ax                  ; DI = the glass
    mov bp, dx
    mov bx, [si + FFJF_W]
    pop si                      ; SI = the store
    mov ax, [ffv_pstr]          ; (the store's addresses a line)
    call ffv_pcopy
    pop bx
    cmp bx, [ffv_lfst]
    jae ffv_lstale              ; (a loose thing's cell: ffloose.inc)
    ret

; ffv_vband - a rectangle of a flipper kept in bands, store to glass
; (ffband.inc's [ffv_bput]). Write mode 1. Clobbers everything but DS
ffv_vband:
    mov si, [ffv_bsi]
    mov ax, [si + FFJF_Y]
    add ax, [ffv_by]
    call ffv_mul80              ; (clobbers BX)
    add ax, [si + FFJF_X]
    add ax, [ffv_bx]
    mov di, ax
    mov si, [ffv_bs]
    mov bx, [ffv_bw]
    mov bp, [ffv_bh]
    mov ax, [ffv_bst]
    jmp ffv_pcopy

; ffv_bpatch - ffv_ppatch's work for a flipper kept in bands: BX = the sprite,
; SI = its record, whose box meets the box at [ffv_pb]: the lines it is owed,
; in the buffer at [ffv_pd], as they will be - the clean copy, then the pose's
; own bytes over it (nobody sees the buffer: a byte may be written twice).
; Clobbers everything but DS
ffv_bpatch:
    mov [ffv_bsi], si
    mov di, bx
    shl di, 1
    mov ax, [ffv_pp + di]       ; its owed lines...
    mov cl, [ffv_pose + bx]     ; ...and the pose it is to have
    mov di, [ffv_pb]
    mov dx, [di + B_Y]          ; both boxes' lines in common, in the flipper's:
    sub dx, [si + FFJF_Y]       ; [ffv_blo] to [ffv_bhi]
    jle .y1
    cmp al, dl
    jae .y1
    mov al, dl
.y1:
    add dx, [di + B_H]
    or dh, dh
    jnz .y2
    cmp ah, dl
    jbe .y2
    mov ah, dl
.y2:
    cmp al, ah
    jb .some
    ret
.some:
    mov [ffv_blo], al
    mov [ffv_bhi], ah
    mov dx, [di + B_A]          ; ...and their addresses: [ffv_bl] to [ffv_br]
    sub dx, [si + FFJF_X]
    xor al, al
    or dx, dx
    jle .x1
    mov al, dl
.x1:
    add dx, [di + B_W]
    mov ah, [si + FFJF_W]
    cmp dl, ah
    jae .x2
    mov ah, dl
.x2:
    mov [ffv_bl], ax            ; (and [ffv_br])
    mov ax, [si + FFJF_Y]       ; where in the buffer the flipper's box begins
    sub ax, [di + B_Y]          ; (it may be outside: the sums wrap)
    call ffv_mul80              ; (clobbers BX)
    add ax, [si + FFJF_X]
    sub ax, [di + B_A]
    add ax, [ffv_pd]
    mov [ffv_pd2], ax
    push cx
    xor cl, cl                  ; the clean copy: a band as wide as the box
    mov ch, [si + FFJF_W]
    mov dh, [si + FFJF_H]
    xor dl, dl
    mov di, [si + FFJF_AT]
    call .cut
    pop cx
    mov si, [ffv_bsi]
    mov al, cl
    call ffv_bent
    mov al, [bx + FFBD_N]
    lea bx, [bx + FFBD_B]
.b:
    push ax
    push bx
    mov cx, [bx + FFBB_X]       ; CL = x, CH = y
    mov dx, [bx + FFBB_W]       ; DL = w, DH = h
    xchg ch, dl                 ; CH = w, DL = y
    mov di, [bx + FFBB_AT]
    call .cut
    pop bx
    pop ax
    add bx, FFBB_SIZE
    dec al
    jnz .b
    ret
.cut:                           ; a band - CL its x, CH its w, DL its y, DH its h,
    mov al, cl                  ; DI its bytes - cut to the common part and
    cmp al, [ffv_bl]            ; copied: AL its first address, AH how many...
    jae .c1
    mov al, [ffv_bl]
.c1:
    mov ah, cl
    add ah, ch
    cmp ah, [ffv_br]
    jbe .c2
    mov ah, [ffv_br]
.c2:
    sub ah, al
    jbe .cr
    mov bl, dl                  ; ...BL its first line, BH how many
    cmp bl, [ffv_blo]
    jae .c3
    mov bl, [ffv_blo]
.c3:
    mov bh, dl
    add bh, dh
    cmp bh, [ffv_bhi]
    jbe .c4
    mov bh, [ffv_bhi]
.c4:
    sub bh, bl
    jbe .cr
    mov bp, ax                  ; from: (line - y) x w + (x's) ...
    mov al, bl
    sub al, dl
    mul ch
    mov si, di
    add si, ax
    add si, [ffv_fj + FFJ_STORE]
    mov ax, bp
    xor dh, dh
    mov dl, al
    sub dl, cl
    add si, dx
    mov dl, bl                  ; ...to: the buffer's place of it
    shl dx, 1
    mov di, dx
    mov di, [ffv_r80 + di]
    add di, [ffv_pd2]
    xor dh, dh
    mov dl, al
    add di, dx
    mov dl, bh
    mov bp, dx
    mov bl, ah
    xor bh, bh
    mov al, ch
    xor ah, ah
    jmp ffv_pcopy
.cr:
    ret

%include "ffband.inc"
%define FFLO_VGA
%include "ffloose.inc"

; -----------------------------------------------------------------------------
; ffv_ppatch - BX = a box (B_*), DI = a buffer in VRAM that holds its pixels
; (80 to a line): where an owed sprite's lines meet the box, the buffer gets
; the new pose's. The sprites are ffv_dues's [ffv_nl], those near the ball. Write mode 1. Clobbers everything but DS
; -----------------------------------------------------------------------------
ffv_ppatch:
    cmp word [ffv_nn], 0
    jne .some
    ret
.some:
    mov [ffv_pb], bx
    mov [ffv_pd], di
    mov word [ffv_pli], 0
.next:
    mov bx, [ffv_pli]
    cmp bx, [ffv_nn]
    jb .f
    ret
.f:
    inc word [ffv_pli]
    mov bl, [ffv_nl + bx]
    xor bh, bh
    shl bx, 1
    mov si, [ffv_recp + bx]
    shr bx, 1
    mov di, [ffv_pb]            ; ITS WHOLE BOX AGAINST THIS ONE FIRST: near is
    mov ax, [si + FFJF_Y]       ; not on
    mov dx, [di + B_Y]
    add dx, [di + B_H]
    cmp ax, dx
    jae .next
    add ax, [si + FFJF_H]
    cmp ax, [di + B_Y]
    jbe .next
    mov ax, [si + FFJF_X]
    mov dx, [di + B_A]
    add dx, [di + B_W]
    cmp ax, dx
    jae .next
    add ax, [si + FFJF_W]
    cmp ax, [di + B_A]
    jbe .next
    mov byte [ffv_ptouch + bx], 1 ; (a box of the ball's holds this pose now)
    cmp bx, [ffv_nbd]
    jae .whole
    call ffv_bpatch
    jmp .next
.whole:
    push bx
    call ffv_prec               ; SI = record, AX = store, CX = first, DX = lines
    mov [ffv_ps], ax
    mov di, [ffv_pb]
    ; lines: the flipper's Y + CX for DX, the box's B_Y for B_H
    mov ax, [si + FFJF_Y]
    add ax, cx                  ; AX = the owed lines' first
    add dx, ax                  ; DX = the line past them
    mov bx, [di + B_Y]
    mov cx, bx
    add cx, [di + B_H]
    mov bp, ax                  ; BP = the owed first (the store's line 0)
    cmp ax, bx
    jae .y1
    mov ax, bx
.y1:
    cmp dx, cx
    jbe .y2
    mov dx, cx
.y2:
    sub dx, ax
    jbe .none
    mov [ffv_ph], dx            ; the lines in common, from line AX
    mov cx, ax
    sub cx, bp                  ; ... CX lines into the store's
    sub ax, bx                  ; ... AX lines into the buffer's
    push ax
    mov ax, cx
    mul word [ffv_pstr]         ; (the store's addresses a line: 80 for a pose
    add [ffv_ps], ax            ; kept beside the compose buffer. It was the
                                ; box's width, and a ball over such a prop,
                                ; its box beginning below the prop's first
                                ; line, was given another line's pixels)
    pop ax
    call ffv_mul80              ; (clobbers BX)
    mov [ffv_pd2], ax
    ; addresses: the flipper's X for W, the box's B_A for B_W
    mov ax, [si + FFJF_X]
    mov dx, ax
    add dx, [si + FFJF_W]
    mov bx, [di + B_A]
    mov cx, bx
    add cx, [di + B_W]
    mov bp, ax
    cmp ax, bx
    jae .x1
    mov ax, bx
.x1:
    cmp dx, cx
    jbe .x2
    mov dx, cx
.x2:
    sub dx, ax
    jbe .none
    mov cx, ax
    sub cx, bp                  ; CX addresses into the store's line
    sub ax, bx                  ; AX into the buffer's
    add ax, [ffv_pd2]
    add ax, [ffv_pd]
    mov di, ax
    mov bx, dx                  ; BX = addresses a line
    mov ax, [ffv_pstr]
    mov si, [ffv_ps]
    add si, cx
    mov bp, [ffv_ph]
    call ffv_pcopy
.none:
    pop bx
    jmp .next

; =============================================================================
; THE PALETTE (FLIPPER-SPEC 4, 54). A cycle's record is 6 bytes: base, length,
; turn, period, the frame of its period it steps on, and (ours) where it is.
;
; A CYCLE IS DRIVEN BY TIME, NOT BY IMAGES (FLIPPER-SPEC 54). [ffv_now] is a
; clock in REFRESHES, moved on by what FFV_PAL's tick is told has gone since
; the last one; each cycle has the time its next step is due ([ffv_cnext])
; and is stepped once for every period that time is behind the clock - a
; rotation by two places is the same DAC writes as a rotation by one, so a
; late frame costs the animation nothing: the next step catches up.
; A step may wait ONE window - the budget's, or a long image's - and no more:
; a cycle that was due at the tick before goes first, whatever the budget and
; whatever the engine asked to hold.
; =============================================================================
; ffv_cycinit - each cycle's colours TWICE over, back to back, so a rotation
; is a run of consecutive bytes from 3 x its position (fp_cycinit); and when
; each first steps: 2 x (its frame + 1) refreshes on, which is the spread
; tools/fftable.py gave them (pal_chunk: no window owes more than it takes)
    FFV_ONCE
ffv_cycinit:
    push ds
    pop es
    mov bx, ffv_cyc
    mov di, ffv_dbl
    mov bp, ffv_run
    mov cx, [ffv_ncyc]
    jcxz .r
.c:
    push cx
    mov [ds:bp], di             ; this cycle's doubled run
    mov byte [bx + 5], 0
    mov ah, 2
.twice:
    mov al, [bx]                ; base index
    push ax
    xor ah, ah
    mov si, ax
    shl si, 1
    add si, ax
    add si, ffv_pal
    mov al, [bx + 1]            ; length
    mov cx, ax
    shl cx, 1
    add cx, ax
    rep movsb
    pop ax
    dec ah
    jnz .twice
    cmp byte [bx + 3], 0        ; (a period of no frames is one of one)
    jne .per
    inc byte [bx + 3]
.per:
    mov al, [bx + 4]            ; due on frames phase, phase + period, ...
    xor ah, ah
    inc ax
    shl ax, 1
    mov [ds:bp + ffv_cnext - ffv_run], ax
    mov al, [bx + 3]            ; its period in refreshes...
    shl al, 1
    xor ah, ah
    mov [ds:bp + ffv_cper - ffv_run], ax
    mov al, [bx + 1]            ; ...and where in the straight code its colours
    mov ah, 6                   ; are written from
    mul ah
    cmp ax, 96
    jbe .cl
    mov ax, 96
.cl:
    neg ax
    add ax, ffv_unrolled + 96
    mov [ds:bp + ffv_cent - ffv_run], ax
    add bx, 6
    inc bp
    inc bp
    pop cx
    loop .c
.r:
    ret
    FFV_STAY

; -----------------------------------------------------------------------------
; FFV_PAL - AL = the field, AH = FFVP_*, CL = with field 0, the refreshes that
; have gone since the last field 0 (FLIPPER-SPEC 54). Field 0 is the frame's
; TICK: the cycles' clock moves on by CL. Then, in this window:
;   the cycles that were due at an EARLIER tick, whatever is asked or left;
;   the lamps' colours (FLIPPER-SPEC 16), while the window has room;
;   - unless AH = FFVP_LONG, a long image -
;   the mood's next colours (32), and the cycles due since this tick while
;   their colours fit. One that does not fit, or is held, is first next time.
; AH = FFVP_HOLD: the tick alone.
; -----------------------------------------------------------------------------
ffv_v_pal:
    FF_VERB_IN
    cld
..@ffv_t_pal0:
    cmp word [ffv_pbk], 0       ; (a palette by state: ffvpal.inc)
    je .old
    cmp al, FFVP_LOOK
    je .look
    call ffv_pwin
    jmp .out
.look:
    mov [ffv_peng], es
    cmp word [ffv_zbk], 0
    jne .ends
    call ffv_pset
    jmp .out
.ends:
    call ffv_zset
    jmp .out
.told:
    call ffv_cycset
    jmp .out
.old:
    or al, al
    jnz .nt0
    xor ch, ch
    add [ffv_now], cx
    mov [ffv_tick], cx
    jmp short .nt
.nt0:
    cmp al, FFVP_CYC
    je .told
.nt:
    cmp ah, FFVP_HOLD
    jne .go
    jmp .out
.go:
    mov byte [ffv_bud], FFV_PALWIN
    mov byte [ffv_due], 0
    mov dl, [ffv_mnext]         ; THIS TICK'S CYCLES GO IN THE ONE PASS below
    xor dl, [ffv_mend]          ; when nothing is to go before them: no lamp
    or dl, [ffv_lln]            ; owed, no mood, not a long image. (They are
    or dl, ah                   ; listed otherwise, [ffv_due], and follow)
    mov [ffv_defer], dl
    mov di, [ffv_ncyc]          ; the cycles, last to first: DI = 2 x one.
    shl di, 1                   ; (BP, BX and DI are not ffv_step's: nothing
    mov bp, [ffv_now]           ; is saved round it. A cycle that is not due
    jmp short .dn               ; is 12 bytes of code here, about 55 clocks)
.d:
    mov cx, bp
    sub cx, [ffv_cnext + di]    ; refreshes past its time (the clock wraps: a
    js .dn                      ; difference, and signed)
    mov bx, di
    shl bx, 1
    add bx, di
    add bx, ffv_cyc             ; BX = its record
    cmp cx, [ffv_tick]
    jae .st                     ; DUE AT AN EARLIER TICK: now, and it is not
    cmp byte [ffv_defer], 0     ; asked whether it fits
    jne .wait
    mov cl, [bx + 1]
    cmp cl, [ffv_bud]
    jbe .st
.wait:
    mov cx, di
    shr cx, 1
    mov ch, 1
    shl ch, cl
    or [ffv_due], ch
    jmp short .dn
.st:
    mov cl, [bx + 1]
    sub [ffv_bud], cl
    jnc .s1
    mov byte [ffv_bud], 0
.s1:
    push ax
    call ffv_step
    pop ax
.dn:
    dec di
    dec di
    jns .d
.lamps:
    cmp byte [ffv_defer], 0
    je .out
    cmp byte [ffv_lln], 0       ; THE LAMPS (FLIPPER-SPEC 16): what changed is
    je .cyc                     ; what the player is told by, and the cycles
    push ax                     ; of this tick take what the window has left
    call ffv_lamps
    pop ax
.cyc:
    cmp ah, FFVP_LONG           ; (a long image: this tick's cycles wait a
    je .out                     ; window - one, FLIPPER-SPEC 54)
    mov dl, [ffv_mnext]         ; THE MOOD, when one is owed: FFV_MOODN colours
    cmp dl, [ffv_mend]          ; a window, before the cycles (their colours
    je .nomood                  ; are not the table's 64: the two never meet)
    cmp byte [ffv_bud], FFV_MOODN
    jb .nomood
    call ffv_moodw
.nomood:
    mov dl, [ffv_due]
    or dl, dl
    jz .out
    call ffv_cycs
.out:
..@ffv_t_pal1:
    FF_VERB_OUT

; ffv_cycset - FFVP_CYC (FLIPPER-SPEC 94.3): ES:SI = FFCY_*. The cycle's turn and
; its period, and its doubled run made again from the colours asked for, at the light
; asked for. ITS CLOCK IS NOT TOUCHED: the step that is due is due when it was, and
; takes the new run to the DAC. Clobbers all but DS
ffv_cycset:
    mov bl, [es:si + FFCY_NO]
    xor bh, bh
    cmp bx, [ffv_ncyc]
    jae .r
    shl bx, 1
    mov al, [es:si + FFCY_PER]
    xor ah, ah
    mov [ffv_cper + bx], ax
    mov di, [ffv_run + bx]      ; DI = its run
    mov ax, bx
    shl bx, 1
    add bx, ax
    add bx, ffv_cyc             ; BX = its record
    mov al, [es:si + FFCY_TURN]
    mov [bx + 2], al
    mov al, 3
    mul byte [bx + 1]
    mov cx, ax                  ; CX = its colours' bytes
    mov dl, [es:si + FFCY_LEVEL]
    mov si, [es:si + FFCY_COL]
    or si, si
    jnz .c
    mov al, 3                   ; (the file's own)
    mul byte [bx]
    mov si, ax
    add si, ffv_pal
    push ds
    pop es
.c:
    mov bx, cx
.b:
    mov al, [es:si]
    inc si
    mul dl
    shr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov [di + bx], al           ; (twice over)
    mov [di], al
    inc di
    loop .b
.r:
    ret

; ffv_cycs - the cycles of the mask DL, those whose colours the window still
; has room for, each stepped to where the time has it. Clobbers AX, BX, CX,
; DX, SI, DI
ffv_cycs:
    mov bx, ffv_cyc
    xor di, di                  ; DI = 2 x the cycle
.c:
    shr dl, 1
    jnc .nx
    mov al, [bx + 1]
    cmp al, [ffv_bud]
    ja .nx
    sub [ffv_bud], al
    push dx
    call ffv_step
    pop dx
.nx:
    add bx, 6
    inc di
    inc di
    or dl, dl
    jnz .c
    ret

; ffv_moodw - THE MOOD's next FFV_MOODN colours (FLIPPER-SPEC 32): DAC entries
; [ffv_mnext] on, as the table has them ([ffv_pal]) or DIMMED ([ffv_dim], made
; once by FFV_INIT from the mood's record: sim/ffui.js buildPalette's x 5 >> 4)
; - the lamps' and the cycles' unrolled way, 114 clocks a colour (probe P3), so
; 1.8k clocks a window for four windows, twice a mode. Clobbers AX, BX, CX,
; DX, SI
FFV_MOODN   equ 16
ffv_moodw:
    sub byte [ffv_bud], FFV_MOODN
    mov al, [ffv_mnext]
    mov dx, 3C8h
    out dx, al
    inc dx
    xor ah, ah
    mov si, ax
    shl si, 1
    add si, ax                  ; three bytes a colour
    mov cl, [ffv_mend]
    sub cl, al
    cmp cl, FFV_MOODN
    jbe .n
    mov cl, FFV_MOODN
.n:
    add [ffv_mnext], cl
    mov bx, ffv_pal
    cmp byte [ffv_mood], 0
    je .src
    mov bx, ffv_dim
.src:
    add si, bx
    xor ch, ch
.c:
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    loop .c
    ret

; ffv_moodinit - [ffv_dim]: the mood's colours dimmed, from its record (the
; sprite whose FFJF_W is 0 and FFJF_H 0FFFFh: FFJF_AT >> FFJF_ROWS of each).
; A table with no mood leaves it unused. Clobbers AX, BX, CX, DX, SI, DI
    FFV_ONCE
ffv_moodinit:
    mov si, ffv_fj + FFJ_FLIP
    mov cx, [ffv_nspr]
    jcxz .r
.s:
    cmp word [si + FFJF_W], 0
    jne .n
    cmp word [si + FFJF_H], 0FFFFh
    je .got
.n:
    add si, FFJF_SIZE
    loop .s
.r:
    ret
.got:
    mov bl, [si + FFJF_AT]      ; BL = the multiplier, CL = the shift
    mov cl, [si + FFJF_ROWS]
    mov dx, [si + FFJF_Y]
    cmp dx, FFV_MOODMAX
    jbe .g1
    mov dx, FFV_MOODMAX
.g1:
    mov ax, dx
    shl dx, 1
    add dx, ax                  ; DX = bytes
    mov ax, [si + FFJF_X]
    mov si, ax
    shl si, 1
    add si, ax
    mov di, si
    add si, ffv_pal
    add di, ffv_dim
    or dx, dx
    jz .r
.c:
    mov al, [si]
    mul bl
    shr ax, cl
    mov [di], al
    inc si
    inc di
    dec dx
    jnz .c
    ret
    FFV_STAY

; ffv_lowe - lamp BX's colours are owed to the palette: flagged, and LISTED
; ([ffv_ll]: a walk of every sprite's flag was 6k clocks of each window a
; lamp changed in, and the window is 7k - FLIPPER-SPEC 54). Preserves all
ffv_lowe:
    cmp byte [ffv_lq + bx], 0
    jne .r
    mov byte [ffv_lq + bx], 1
    push si
    push ax
    mov al, [ffv_lln]
    xor ah, ah
    mov si, ax
    mov [ffv_ll + si], bl
    inc byte [ffv_lln]
    pop ax
    pop si
.r:
    ret

; ffv_lamps - every lamp whose colours are owed: its two DAC entries, core
; and halo, in the colours of its pose, two colours off the window's budget
; each; one the window has no room for stays listed for the next. Clobbers
; AX, BX, CX, DX, SI, DI
ffv_lamps:
    mov cl, [ffv_lln]
    xor ch, ch
    mov byte [ffv_lln], 0
    mov di, ffv_ll
.l:
    mov bl, [di]
    xor bh, bh
    cmp byte [ffv_bud], 2
    jae .go
    mov al, [ffv_lln]           ; (the next window: it keeps its place)
    xor ah, ah
    mov si, ax
    mov [ffv_ll + si], bl
    inc byte [ffv_lln]
    jmp short .n
.go:
    sub byte [ffv_bud], 2
    mov byte [ffv_lq + bx], 0
    push cx
    mov ax, FFJF_SIZE
    mul bl
    mov si, ax
    add si, ffv_fj + FFJ_FLIP
    mov al, [ffv_pose + bx]
    mov ah, 6
    mul ah
    add ax, [si + FFJF_AT]
    add ax, ffv_fj
    mov cx, ax                  ; CX = the pose's six bytes
    mov dx, 3C8h
    mov al, [si + FFJF_X]
    out dx, al
    mov ah, [si + FFJF_Y]
    mov si, cx
    inc dx
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    dec dx
    mov al, ah
    out dx, al
    inc dx
    lodsb
    out dx, al
    lodsb
    out dx, al
    lodsb
    out dx, al
    pop cx
.n:
    inc di
    loop .l
    ret

; ffv_step - the cycle at BX (DI = 2 x its number) stepped to where the TIME
; has it: once, and once more for every period its time is behind the clock
; (a late frame, a window it waited) - the position moved by the turn each,
; the DAC index, then the colours by an unrolled LODSB / OUT run entered CX
; pairs from its end (fp_cycle: 114 clk a colour), the same writes however
; many steps they stand for. Clobbers AX, CX, DX, SI
ffv_step:
    mov ax, [ffv_now]
    sub ax, [ffv_cnext + di]    ; AX = refreshes past its time
    mov cx, [bx + 1]            ; CL = its colours, CH = the turn
    mov dl, [bx + 5]
    mov si, [ffv_cper + di]     ; SI = its period, refreshes
.t:
    add dl, ch                  ; +1 winds down the indices, FFh up
    jns .p1
    add dl, cl
.p1:
    cmp dl, cl
    jb .p2
    sub dl, cl
.p2:
    sub ax, si
    jns .t
    neg ax
    add ax, [ffv_now]
    mov [ffv_cnext + di], ax
    mov [bx + 5], dl
    xor dh, dh
    mov si, dx
    shl si, 1
    add si, dx
    add si, [ffv_run + di]      ; SI = the run, from this position
    mov dx, 3C8h
    mov al, [bx]
    out dx, al                  ; the first index; the DAC counts on
    inc dx
    jmp [ffv_cent + di]         ; STKBALANCE-OK: a jump into straight code
%rep 24                         ; (up to 24 colours at once: ffvsplit.inc's runs)
    lodsb
    out dx, al
%endrep
ffv_unrolled:
%rep 48
    lodsb
    out dx, al
%endrep
    ret

%include "ffvpal.inc"
%include "ffvsplit.inc"         ; ...a table whose two ends share entries (111)
%include "ffhelp.inc"           ; THE HELP PAGES (FLIPPER-SPEC 66)

; --- data -----------------------------------------------------------------------
    align 2, db 0
; what the host reads back (tests/flipper/ffe1.py)
ffv_line:   dw 0                ; the top line asked for
ffv_cur:    dw 0FFFFh           ; ...and showing
ffv_o:      times B_SIZE db 0   ; the box on the glass
ffv_vseg:   dw 0
ffv_bseg:   dw 0                ; the ball's frames...
ffv_b2seg:  dw 0                ; ...the second ball's (0: there is none)...
ffv_dseg:   dw 0                ; ...and what else rides the first ball's chunk
ffv_n:      times B_SIZE db 0
ffv_u:      times B_SIZE db 0   ; a strip of the new box (.gstrip)
ffv_ux:     dw 0                ; the union's first address
ffv_ix0:    dw 0                ; where two boxes meet
ffv_ix1:    dw 0
ffv_iy0:    dw 0
ffv_iy1:    dw 0
ffv_ng:     dw 0                ; the new box's first address on the glass...
ffv_og:     dw 0                ; ...and the old one's
    FV_DDATA
ffv_pb:     dw 0                ; ffv_ppatch: the box, the buffer, ...
ffv_pd:     dw 0
ffv_pd2:    dw 0
ffv_ps:     dw 0
ffv_ph:     dw 0
ffv_pp:     times 2 * FFJ_MAXSPR db 0 ; a sprite's owed lines: first, past
ffv_po:     times FFJ_MAXSPR db 0 ; ...and whether any are
ffv_pq:     times FFJ_MAXSPR db 0 ; ...and whether they are due this image
ffv_lq:     times FFJ_MAXSPR db 0 ; a lamp's colours are owed to the palette
ffv_ll:     times FFJ_MAXSPR db 0 ; ...and which lamps those are, as asked
ffv_nspr:   dw 0                ; sprites this card has
ffv_wcx:    dw 0
ffv_peeked: db 0, 0
ffv_recp:   times FFJ_MAXSPR dw 0 ; each sprite's record, in [ffv_fj]
ffv_rx0:    dw 0                ; ffv_dues: what holds the ball's two boxes...
ffv_rx1:    dw 0
ffv_ry0:    dw 0
ffv_ry1:    dw 0
ffv_vend:   dw 0                ; ...and the line past the view
ffv_nn:     dw 0                ; the sprites owed that are near them: how many
ffv_nl:     times FFJ_MAXSPR db 0 ; ...and which
            align 2, db 0
ffv_oln:    dw 0                ; the sprites owed to the glass: how many...
ffv_pli:    dw 0
ffv_ol:     times FFJ_MAXSPR + 1 db 0 ; ...and which
ffv_oin:    times FFJ_MAXSPR db 0 ; (a sprite is on it)
            align 2
ffv_shown:  times FFJ_MAXFL db 0FFh ; the pose of each flipper that is on the
            align 2, db 0       ; glass WHOLE (0FFh: none is)
    FFBAND_VARS
    FFLO_VARS
    FFVSPLIT_VARS
    FFVPAL_VARS
; A TABLE'S COLOURS TURN BY CYCLES OR BY ITS STATE, never both, and a module sees one
; table: the cycles' words and the mood's are the others' (each made by FFV_INIT)
FFV_MOODMAX equ 64              ; colours a mood may dim (the table art's)
ffv_dbl     equ ffv_zgw         ; the cycles' doubled runs (64 colours)
ffv_dim     equ ffv_zw          ; the mood's colours dimmed (ffv_moodinit)
ffv_cyc     equ ffv_dim + 3 * FFV_MOODMAX ; 6 bytes a cycle
ffv_run     equ ffv_cyc + 6 * FFV_MAXCYC ; words a cycle: where its run is...
ffv_cnext   equ ffv_run + 2 * FFV_MAXCYC ; ...the time its next step is due...
ffv_cper    equ ffv_cnext + 2 * FFV_MAXCYC ; ...its period in refreshes...
ffv_cent    equ ffv_cper + 2 * FFV_MAXCYC ; ...and its place in ffv_unrolled
    times -((ffv_zw - ffv_zgw) < 6 * 64) db 0 ; (one holds the other, or the build stops)
    times -((ffv_p1 - ffv_zw) < 3 * FFV_MOODMAX + 14 * FFV_MAXCYC) db 0
ffv_bl:     db 0                ; ffv_bpatch: the common part's addresses
ffv_br:     db 0
ffv_ptouch: times FFJ_MAXSPR db 0 ; a box of the ball's was patched to the pose
                                ; a sprite is owed, since it was last paid
ffv_pstr:   dw 0                ; the store's addresses a line, for the sprite
                                ; ffv_prec was last asked about
ffv_anyo:   db 0                ; a sprite's lines are owed
ffv_lln:    db 0                ; lamps whose colours are owed ([ffv_ll])
ffv_pdue:   db 0
ffv_pmin:   dw 0FFFFh          ; the first line of the highest box that is due
ffv_pose:   times FFJ_MAXSPR db 0 ; the pose each is to show
    align 2, db 0
ffv_fj:     times FFV_FJSZ db 0 ; this card's FFC_FLIP
ffv_sold:   dw 0                ; (ffv_v_init)
ffv_snew:   dw 0
ffv_nfr:    dw 0
ffv_ofr:    dw 0
ffv_frun:   dw 0
ffv_fdat:   dw 0
ffv_cpos:   dw 0
ffv_top:    dw 0
ffv_bot:    dw 0
ffv_ncyc:   dw 0
ffv_now:    dw 0                ; the cycles' clock: refreshes (it wraps)
ffv_tick:   dw 0                ; ...and what the last tick moved it by
ffv_old:    db 0
ffv_new:    db 0
ffv_nsh:    db 0
ffv_osh:    db 0
ffv_nw:     db 0
ffv_due:    db 0                ; this tick's cycles that wait (a mask)
ffv_defer:  db 0                ; ...because something goes before them
ffv_bud:    db 0
ffv_mood:   db 0                ; the mood asked for (0: the table's colours)
ffv_mnext:  db 0                ; its next DAC entry to write...
ffv_mend:   db 0                ; ...and the one past its last (equal: none owed)
    align 2, db 0
ffv_pal:    times 768 db 0
    FFCOV_VARS
    align 16, db 0              ; (a segment is laid over it: ffhelp.inc)
; ...and last, the cover's fine map: FFV_INIT, 0, the palette by state
    FFV_ONCE
FFV_NAT     equ ffv_nat_
ffv_att:                        ; where FFV_AT's numbers are
%assign ffv_i_ 0
%rep FFV_NAT
    dw ..@ffv_at_%[ffv_i_]
%assign ffv_i_ ffv_i_ + 1
%endrep
    FFV_STATE
FFV_STSIZE  equ $ - ffv_state
    FFV_ONCE
    times FFCOV_ROOM - FFV_STSIZE - ($ - ffv_cov) db 0
    times -(FFCOV_HROOM < FFH_ROOMV) db 0 ; (less for help than the tools count on: the
                                ; build stops)
    FFV_STATE
ffv_end:
