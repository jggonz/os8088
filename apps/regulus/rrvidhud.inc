; =============================================================================
; os8088 - apps/regulus/rrvidhud.inc - REGULUS RUN, VID's cockpit
;
; %included by rrvid.asm. docs/REGULUS-SPEC.md 13 is the contract; the art,
; the layout and every number here that is not code come from
; tools/rrpanel.py (build/rrgen/rrpanel.inc, generated, never committed).
;
;   AT THE MODE SET (vid_panel): the format's art stream expanded straight
;   onto the card (vid_art), the static labels drawn from the glyphs the spine
;   copied at INIT, the scanner's background saved, every cache reset to what
;   the art shows - empty bars on their tracks, blank fields, no dot.
;
;   THE FIRST PASS after that (vid_dfill): every instrument looked at and
;   drawn, on each page - a flight starts with its cockpit whole.
;
;   EVERY FRAME (vid_hud, RRV_V_HUD): SCENE's INSTRUMENT block compared with
;   the copy of it the last pass took. Unchanged, and every instrument checked
;   since it last changed: return (the IDLE pass). Otherwise the ROUND ROBIN
;   moves on by at most VID_CHECKS instruments: each compares its RAW key (the
;   values it reads); a changed raw key computes the DISPLAY key (pixels,
;   characters, a dot's place), and only a changed display key redraws - and
;   THE FIRST REDRAW ENDS THE PASS. So at most one instrument a frame, at most
;   three looked at, and each of N looked at within N / 3 frames. On an 8088
;   a look is ~1,000 cycles, which is why it is not all N every frame.
;
;   A redraw writes each pixel once: a bar only the pixels between its old
;   and new length (masked at the ends), a field only the cells whose
;   character changed, the scanner the background-plus-new-dot over the old
;   dot's box and then the new one's (bytes both boxes share get the same
;   value twice, which nothing can see).
;
; Assembled into VID (Hercules, CGA) and into VP (mode 0Dh, rrvp.asm, with
; VID_P16 defined): the instruments' LOGIC is this file's for both - the
; keys, the round robin, the formats - and the few routines that put bytes
; on the card are VID's below and VP's in rrvp.asm (%ifndef VID_P16). VP's
; HUD keeps a cache set a display page (REGULUS-SPEC 8.3): vid_icb is the
; live set's base, and a change of the block makes the parked set stale too.
; =============================================================================
%include "rrpanel.inc"
%if RP_ABUF + 2 > RR_ARTB_SIZE
 %error "rrvidhud: the largest ship's art passes MODELS' art buffer (RR_ARTB_SIZE)"
%endif

VID_FPSWIN  equ 73                  ; ticks a frame-rate window lasts: 2.005 s,
                                    ; so frames x 5 is frames a second x 10
VID_TFLEE   equ 5                   ; rrsim AI_FLEE
VID_CHECKS  equ 3                   ; instruments a frame looks at, at most
VID_THIT    equ 5                   ; ticks the HIT lamp stays lit after the last
                                    ; frame FLT flashes the cockpit (13.3)
RP_CACHE    equ 32                  ; bytes of cache an instrument (vid_ic)
RPC_KA      equ 0                   ;   dw raw key (a bar: its value)
RPC_KB      equ 2                   ;   dw raw key (a bar: its maximum)
RPC_D       equ 4                   ;   dw display key: a bar's length; a dot's x
RPC_D2      equ 6                   ;   dw a dot's y, bit 15 = from behind
RPC_ROW     equ 8                   ;   dw the card offset of its row y, column 0
RPC_KC      equ 10                  ;   dw (the scanner: z)
RPC_TEXT    equ 10                  ;   the characters on the card (a field)
RPC_KS      equ 12                  ;   db (the scanner: RRSIF_POD, RR_ABI 95)
RPC_E       equ 14                  ;   dw (the scanner's second dot, a pod in a
RPC_E2      equ 16                  ;   dw  fight: its display key, 17.12.4)
ND_Y        equ 0                   ; A DOT'S MASK DESCRIPTOR (vid_nd, vid_nd2):
ND_C        equ 2                   ;   dw its top row, dw its first card column,
ND_H        equ 4                   ;   dw its rows (0: no dot),
ND_K        equ 6                   ;   db its colour, db VP's on this plane,
ND_P        equ 7
ND_M        equ 8                   ;   5 x dw a row's two columns' masks
ND_SIZE     equ 18
VIV_X       equ RRSI_SIZE + RRSI_NOTESZ ; vid_iv: the block, the NOTE, then RRSX
VIV_N       equ VIV_X + RRSX_SIZE   ; ...what is compared and copied
VIV_DV      equ VIV_N               ; ...and what VID derives (dw the HIT lamp,
VIV_SIZE    equ VIV_DV + 4          ; dw 1)
%if VIV_DV != RP_DV || (VIV_N & 1)
 %error "rrvidhud: vid_iv's derived words are rrpanel.py's RP_DV"
%endif
%ifdef VIDB_CGA
 %define VID_SFONT                  ; the small font's builds (REGULUS-SPEC 13.4)
%endif
%ifdef VID_P16
 %define VID_SFONT
%endif
%ifdef VID_P16                     ; (15.5.1) an ALARM note's combo
RP_CFAIL    equ RP_CFP
%elifdef VIDB_HERC
RP_CFAIL    equ RP_CFH
%else
RP_CFAIL    equ RP_CFC
%endif
%if RPC_TEXT + RP_TEXTMAX > RP_CACHE
 %error "rrvidhud: a field's characters outgrow its cache"
%endif

%macro VMPUT 0                      ; [es:di] = ([es:di] & ~AH) | (AL & AH),
    mov cl, al                      ; DI + 1. Keeps AL
    and cl, ah
    not ah
    and ah, [es:di]
    or ah, cl
    mov [es:di], ah
    inc di
%endmacro

; A PANEL IS ONE INTERLEAVE'S (vid_panel: no panel unless vid_fast, and the
; art's stride the mode's), so in a build of one format the wrap and the way
; back are CONSTANTS - Hercules' four banks of 90 (an offset under 8000h: the
; wrap is the sign), the CGA's two of 80 - and no word of memory a row (the
; frame-rate pass, 2026-12-18: a row of text 215 -> 140 cycles on the CGA)
%macro VNEXT 0                      ; DI = a card offset -> the same column
    add di, 2000h                   ; one line down: the next bank, and from
 %ifdef VIDB_HERC                   ; the last bank the first bank's next row
    jns %%k
    sub di, 8000h - 90
 %elifdef VIDB_CGA
    cmp di, 4000h
    jb %%k
    sub di, 4000h - 80
 %else
    cmp di, [vid_wrap]
    jb %%k
    sub di, [vid_back]
 %endif
%%k:
%endmacro

; vid_abok - is THE ART BUFFER (MODELS at RR_ARTB_OFF, 13.2.1) this build's
; format's? ZF=1 yes: SI -> its stream, vid_mseg its segment. Keeps all else
vid_abok:
    push ax
    push es
    mov es, [rr_ctx + RRC_MODELS]
    mov [vid_mseg], es
    mov al, [es:RR_ARTB_OFF]
    and al, 0F8h                    ; (the ship's bits)
    cmp al, RR_ARTK_ON | (VID_ARTF << 3)
    mov si, RR_ARTB_OFF + 2
    pop es
    pop ax
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; -----------------------------------------------------------------------------
; vid_panel - the mode is set and the geometry filled: this format's cockpit.
; CF=1 = no panel here (the caller draws the plain frame).
; -----------------------------------------------------------------------------
vid_panel:
    mov word [vid_ph], 0
    jcxz .none                      ; CX 0: the mode's screen is the shell's -
                                    ; no cockpit and no frame (8.1)
%ifdef VIDB_HERC                     ; (a build carries its one format's art:
    mov si, rp_herc                 ; VIDH Hercules', VIDC the CGA's)
    cmp byte [G(RRG_FMT)], RRF_1BPP
%else
    mov si, rp_cga
    cmp byte [G(RRG_FMT)], RRF_2BPP
%endif
    jne .no
    mov al, [vid_fast]              ; an interleave we step in registers
    or al, al
    jz .no
    mov ax, [si + RPH_VX]           ; the art was drawn round THIS view
    cmp ax, [G(RRG_VX)]
    jne .no
    mov ax, [si + RPH_VY]
    cmp ax, [G(RRG_VY)]
    jne .no
    mov al, [si + RPH_STRIDE]
    xor ah, ah
    cmp ax, [vid_fsi + FSI_STRIDE]
    jne .no
    mov al, [vid_fast]              ; banks
    cbw
    mul word [vid_fsi + FSI_BSTEP]
    mov [vid_wrap], ax              ; banks x the bank step
    sub ax, [vid_fsi + FSI_STRIDE]
    mov [vid_back], ax
    mov [vid_ph], si
    mov al, [si + RPH_PPS]
    mov [vid_pps], al
    mov al, [si + RPH_BPP]
    mov [vid_bpp], al
    mov ax, [si + RPH_SBW]
    mov [vid_sbw], ax
    call vid_art
    call vid_labels
    call vid_scansave
    call vid_hreset
    call vid_pinit                  ; the portraits (13.5)
.none:
    clc
    ret
.no:
    stc
    ret

; vid_art - the art stream onto the card (tools/rrpanel.py: LIT, FILL, SKIP,
; UP, ROW, ROWS; no op crosses a row's end) - out of THE ART BUFFER, where the
; run-entry composer put the picked ship's cockpit (rrckp.asm, 13.2.1). None
; there (vid_abuf's key 0FFh): no art, the instruments on black
vid_art:
    call vid_abok
    je .go
    ret
.go:
    mov es, [G(RRG_VSEG)]
    xor di, di                      ; DI = the row's first byte
    mov [vid_y], di
    mov [vid_rrep], di              ; (no ROWS under way)
.row:
    mov word [vid_x], 0
    cmp byte [vid_rrep], 0          ; ROWS: this row too is the row r up
    je .op
    dec byte [vid_rrep]
    mov cx, [vid_fsi + FSI_STRIDE]
    mov [vid_cnt], cx
    push di
    mov al, [vid_rrep + 1]
    jmp short .upr
.op:
    VFETCH
    mov cl, al
    and cx, 63
    inc cx
    mov [vid_cnt], cx
    push di
    add di, [vid_x]
    test al, 80h
    jnz .su
    test al, 40h
    jnz .fill
    push ds                         ; LIT: out of the buffer
    mov ds, [vid_mseg]
    rep movsb
    pop ds
    jmp short .nx
.fill:
    VFETCH                           ; FILL
    rep stosb
    jmp short .nx
.su:
    test al, 40h
    jz .nx                          ; SKIP
    cmp al, 0FFh
    jne .up
    mov cx, [vid_fsi + FSI_STRIDE]  ; ROW: the whole row (x is 0)
    mov [vid_cnt], cx
    VFETCH
    test al, 80h
    jz .upr
    and al, 7Fh                     ; ROWS: r, then the rows it covers
    mov ah, al
    VFETCH
    dec ax
    mov [vid_rrep], ax              ; (the rows after this one; r)
    mov al, ah
    jmp short .upr
.up:
    VFETCH                           ; UP: AL = rows up
.upr:
    push si
    push di
    xor ah, ah
    mov dx, [vid_y]
    sub dx, ax
    xchg ax, dx
    call vid_lineoff
    pop di
    add ax, [vid_x]
    mov si, ax
    mov cx, [vid_cnt]
    push ds
    push es
    pop ds
    rep movsb
    pop ds
    pop si
.nx:
    pop di
    mov ax, [vid_cnt]
    add ax, [vid_x]
    mov [vid_x], ax
    cmp ax, [vid_fsi + FSI_STRIDE]
    jb .op
    VNEXT
    RR_SNDPOLL                      ; (a row: the sound keeps time, 14.2)
    inc word [vid_y]
    mov ax, [vid_y]
    cmp ax, [G(RRG_SH)]
    jb .row
    ret

%endif

vid_none:                           ; (a reserved verb: no answer)
    stc
    retf

; vid_labels - the static text: (dw x, dw y, db combo, db len, chars)...
vid_labels:
    mov si, [vid_ph]
    mov si, [si + RPH_LAB]
.l:
    lodsw
    cmp ax, 0FFFFh
    je .x
    mov [vid_lx], ax
    lodsw
    mov [vid_ly], ax
    lodsb
    call vid_combo
    lodsb
    xor ah, ah
    mov [vid_tn], ax
    push si
    push ds
    pop es
    mov di, vid_tz                  ; a cache of zeros: every cell is drawn
    mov cx, ax
    xor al, al
    rep stosb
    mov ax, [vid_ly]
    mov dx, [vid_lx]
    call vid_cardxy
    pop si
    push si
    mov bx, vid_tz
%ifdef VID_P16                      ; mode 0Dh: a label at any pixel (a cell
    mov al, [vid_lx]                ; is a byte there, the LO layout's labels
    and al, 7                       ; are on CGA's 4)
    mov [vp_tsh], al
    call vid_text
    mov byte [vp_tsh], 0
%else
    call vid_text
%endif
    pop si
    add si, [vid_tn]
    jmp short .l
.x:
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_fpsio - the FPS cells' card bytes (rrpanel's RP_FPS*): [vid_fpsw] 1
; saved to vid_fpss, 0 put back, on the page the HUD writes (13.2)
vid_fpsio:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov ax, RP_FPSY
    mov dx, RP_FPSX
    call vid_cardxy
    mov es, [vid_dseg]
    mov si, vid_fpss
    mov dx, RP_FPSR
.r:
    xor bx, bx
.b:
    cmp byte [vid_fpsw], 0
    je .p
    mov al, [es:di + bx]
    mov [si], al
    jmp short .n
.p:
    mov al, [si]
    mov [es:di + bx], al
.n:
    inc si
    inc bx
    cmp bx, RP_FPSB
    jb .b
    VNEXT
    dec dx
    jnz .r
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; vid_scansave - the scanner's box, card -> vid_scan, before any dot
vid_scansave:
    mov si, [vid_ph]
    mov ax, [si + RPH_SBY]
    mov dx, [si + RPH_SBX]
    mov cl, [vid_pps]
    shl dx, cl
    push si
    call vid_cardxy
    pop si
    mov bp, [si + RPH_SBH]
    mov bx, [si + RPH_SBW]
    mov dx, [vid_wrap]
    mov ax, [vid_back]
    mov cx, [G(RRG_VSEG)]
    push ds
    pop es
    mov si, di
    mov di, vid_scan
    push ds
    mov ds, cx
.row:
    push si
    mov cx, bx
    rep movsb                       ; card (DS) -> ours (ES)
    pop si
    add si, 2000h
    cmp si, dx
    jb .k
    sub si, ax
.k:
    dec bp
    jnz .row
    pop ds
    ret

%endif

; vid_hreset - every cache to what the art shows
vid_hreset:
    push ds
    pop es
    mov si, [vid_ph]
    mov cl, [si + RPH_NINST]
    xor ch, ch
    mov si, [si + RPH_INST]
    mov di, vid_ic
.l:
    push cx
    mov ax, 0FFFFh
    stosw                           ; KA
    stosw                           ; KB
    mov dx, 2020h                   ; a field's blanks
    cmp byte [si + RPI_TYPE], IT_SCAN
    je .d
    xor ax, ax                      ; a bar's length 0: the track
    jmp short .e
.d:
    mov dx, ax                      ; (the scanner: KC and KS no position
.e:                                 ; has, and no second dot: RPC_E 0FFFFh)
    stosw                           ; D
    mov ax, 0FFFFh
    stosw                           ; D2
    xchg ax, dx
    mov cx, (RP_CACHE - 8) / 2
    rep stosw
    mov ax, [si + RPI_Y]            ; ...and its row's card offset over the
    call vid_lineoff                ; fill (clobbers BX CX DX at most)
    mov [di - RP_CACHE + RPC_ROW], ax
    add si, RPI_SIZE
    pop cx
    loop .l
    xor ax, ax
    mov [vid_rr], al
    mov [vid_cown], al              ; (every instrument: vid_cons looks again)
    mov [vid_fon], al
    mov [vid_clean], al             ; nothing is known to be up to date
    mov [vid_fps], ax
    mov [vid_hown], al              ; (a page: the one; vid_pgcache: the hidden)
    mov [vid_fdue], al              ; (no page owes a replay)
    mov [vid_iv + VIV_DV], ax       ; the HIT lamp dark
    dec ax
    mov [vid_fpsd], ax
    mov [vid_ukey], ax              ; 0FFFFh: no key drawn yet
    mov [vid_gkey], ax
    mov [vid_ukey + 4], ax
    mov byte [vid_fill], 1          ; draws every instrument on its page
    mov word [..@vid_cdv + 1], vid_dfill - (..@vid_cdv + 3)
    mov si, [vid_ph]
    mov al, [si + RPH_NINST]
    mov [vid_ni], al
    mov ax, [si + RPH_INST]
    mov [vid_ib], ax
    mov [vid_isp], ax               ; the round robin starts at the first
    mov word [vid_icp], vid_ic
    mov word [vid_icb], vid_ic
    mov al, [si + RPH_NURG]         ; the URGENT ones, first (13.3)
    mov [vid_nurg], al
    mov word [vid_iv + VIV_DV + 2], 1   ; (the HIT lamp's maximum)
    ret

; -----------------------------------------------------------------------------
; RRV_V_HUD - DX = ticks, CX = frames (REGULUS-SPEC 4.2). At most one
; instrument redrawn - and none while slot X1 is home: the debugger's overlay
; owns the console then, and its unload sets the mode afresh (REGULUS-SPEC
; 13.3, 16)
; -----------------------------------------------------------------------------
vid_hud:
    cmp word [vid_ph], 0
    je .out
    mov es, [rr_ctx + RRC_SDS]
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_DBG
    jnz .out
    cmp byte [vid_fon], 0           ; the frame rate: frames in a window of
    jne .f1                         ; VID_FPSWIN ticks
    mov byte [vid_fon], 1
    jmp short .fset
.f1:
    mov ax, dx
    sub ax, [vid_ft0]
    cmp ax, VID_FPSWIN
    jb .nf
    mov ax, cx
    sub ax, [vid_ff0]
    mov bx, 5
    push dx
    mul bx
    pop dx
    mov [vid_fps], ax
.fset:
    mov [vid_ft0], dx
    mov [vid_ff0], cx
.nf:
    mov al, [es:RR_DBG_OFF + RRDB_FLAGS]    ; F7 TURNED (RRDF_FPS): the round
    and al, RRDF_FPS                ; robin goes round now - the readout up or
    cmp al, [vid_fpsf]              ; the metal back within a few passes, not
    je .ff                          ; at the frame-rate window's next new
    mov [vid_fpsf], al              ; value (up to two windows, 146 ticks:
    mov byte [vid_clean], 0         ; 13.2.1)
.ff:
    push ds                         ; SCENE's block against our copy
    pop es
    mov si, RRSI
    mov di, vid_iv
    mov cx, VIV_N / 2               ; the block, the NOTE and RRSX
    push ds
    mov ds, [rr_ctx + RRC_SCENE]
    repe cmpsw
    pop ds
    jne .copy
    mov ax, [vid_fps]
    cmp ax, [vid_fpsd]
    jne .new
    mov al, [vid_clean]
    cmp al, [vid_ni]
    jb .pass
.out:                               ; THE IDLE PASS: nothing new, and every
    clc                             ; instrument checked since it last moved
    retf
.copy:
    mov si, RRSI
    mov di, vid_iv
    mov cx, VIV_N / 2               ; the block, the NOTE and RRSX
    push ds
    mov ds, [rr_ctx + RRC_SCENE]
    rep movsw
    pop ds
.new:
    mov byte [vid_clean], 0
    mov ax, [vid_fps]
    mov [vid_fpsd], ax
..@vid_cdv:
    call vid_derive                 ; (vid_dfill while a FIRST PASS is owed)
    mov al, [vid_iv + RRSI_CONS]    ; the panel's console form took the
    cmp al, [vid_cown]              ; blocks, or gave them back (N6)
    jne vid_cons
.pass:
    call vid_own                    ; THE OWN WELL: SHD and HUL, out of turn
    mov ax, [vid_iv + VIV_X + RRSX_PFLASH]  ; THE URGENT instruments - the HIT
    mov dx, [vid_iv + VIV_X + RRSX_PLOCK]   ; lamp, the missile warning, the
    mov cl, [vid_iv + VIV_X + RRSX_ROUTE]   ; lock, the ROUTING, the UTILITY
    mov ch, [vid_iv + VIV_X + RRSX_UTIL]    ; LAMPS (RR_ABI 79): while what
    cmp ax, [vid_ukey]              ; they show (PFLASH, WARN, PLOCK, LOCKT,
    jne .uk                         ; ROUTE) has moved in the last few
    cmp dx, [vid_ukey + 2]          ; passes, looked at in every pass, and
    jne .uk                         ; a redraw ends it
    cmp cx, [vid_ukey + 4]          ; (ROUTE, UTIL)
    jne .uk
    cmp byte [vid_upend], 0
    je .rr
    dec byte [vid_upend]
    jmp short .ug
.uk:
    mov [vid_ukey], ax
    mov [vid_ukey + 2], dx
    mov [vid_ukey + 4], cx
    mov byte [vid_upend], 7         ; (each of three, on each of two pages)
.ug:
    mov cl, [vid_nurg]
    xor ch, ch
    jcxz .rr
    mov si, [vid_ib]
    mov bx, [vid_icb]
.u:
    push cx
    push si
    push bx
    call vid_k1
    pop bx
    pop si
    pop cx
    jc .ud
    add si, RPI_SIZE
    add bx, RP_CACHE
    loop .u
.rr:
    mov byte [vid_left], VID_CHECKS
    call vid_gwait                  ; THE SHARED GAUGE (13.3.1): its source
    jz .l                           ; and value moved - every tick through
    shr byte [vid_gturn], 1         ; a draw, a heat, a spool - so it is
    jc .l                           ; looked at now, not when the round robin
    call vid_gk                     ; comes round (50 frames on two pages:
    jnc .l                          ; bug 1, 2026-12-07). TURNS: a pass the
.gd:                                ; gauge redrew in ends, and the next is
    inc byte [vid_gturn]            ; the round robin's - one redraw a pass,
    clc                             ; as ever, and nothing starved
    retf
.l:
    mov si, [vid_isp]
    mov bx, [vid_icp]
    mov al, [vid_rr]
    mov [vid_ii], al
    cmp byte [vid_cown], 0          ; (the compact scan up: the urgent ones
    je .l1                          ; under it, WARN and LOCK - the urgent
    sub al, [vid_nurg]              ; pass's last RP_NUNDER, which it skips -
    cmp al, RP_NUNDER               ; are passed over by the round robin
    jae .l1                         ; too, now that a lock or a missile no
    clc                             ; longer closes it: 17.12.2)
    pushf
    jmp short .l2
.l1:
    call vid_k1
    pushf
.l2:
    mov si, [vid_isp]               ; the round robin moves on either way
    add si, RPI_SIZE
    mov bx, [vid_icp]
    add bx, RP_CACHE
    mov al, [vid_rr]
    inc ax
    cmp al, [vid_ni]
    jb .w
    xor al, al
    mov si, [vid_ib]
    mov bx, [vid_icb]               ; (this page's caches)
.w:
    mov [vid_rr], al
    mov [vid_isp], si
    mov [vid_icp], bx
    cmp byte [vid_clean], 250       ; one more instrument agrees with the copy
    jae .c
    inc byte [vid_clean]
.c:
    popf
    jc .drew
    dec byte [vid_left]
    jnz .l
    call vid_gwait                  ; the round robin's turn drew nothing:
    jz .nd                          ; the gauge, if it waits
    call vid_gk
    jc .gd
.nd:
    clc
    retf
.ud:
    mov al, [vid_nurg]              ; (an urgent one: which)
    sub al, cl
    mov [vid_ii], al
.drew:                              ; (a separate exit: a probe can tell them
    mov al, [vid_ii]                ; apart, and vid_ii says which it was) -
    mov [vid_fdo], al               ; the one the other page replays (vid_follow)
    clc
    retf

; vid_own - THE OWN WELL (13.3, 2026-12-18, the owner: "your own shields and
; hull can take a few seconds to update ... give just shields and hull a bit
; higher priority"): in every pass whose shield or hull value (RRSI) moved
; since the last look, OWN's SHD and HUL gauges - the layout's RP_OWN and
; RP_OWN + 2 (rrpanel.py asserts it) - are looked at on this page's caches,
; OUTSIDE the round robin and its one redraw: a bar redraws only when its
; length in pixels moved, and then only the rows between the old length and
; the new. The pass goes on as it would have. vid_fown: the follower owes
; the look (vid_follow). Clobbers AX BX CX DX SI DI, ES
vid_own:
    mov ax, [vid_iv + RRSI_SHIELD]
    mov dx, [vid_iv + RRSI_HULL]
    cmp ax, [vid_okey]
    jne .l
    cmp dx, [vid_okey + 2]
    je vid_kown.x
.l:
    mov [vid_okey], ax
    mov [vid_okey + 2], dx
%ifndef VIDB_CGA
    mov byte [vid_fown], 1          ; (two pages: the other one's look owed)
%endif
    ; (on into vid_kown)

; vid_kown - OWN's SHD and HUL looked at on this page's caches (vid_k1 each)
vid_kown:
    mov si, [vid_ib]
    add si, RP_OWN * RPI_SIZE
    mov bx, [vid_icb]
    add bx, RP_OWN * RP_CACHE
    push si
    push bx
    call vid_k1                     ; SHD
    pop bx
    pop si
    add si, 2 * RPI_SIZE
    add bx, 2 * RP_CACHE
    jmp vid_k1                      ; HUL (past ARM)
.x:
    ret

; vid_gwait - ZF=0: the shared gauge's word (RRSX_GAUGE / GVAL, AX) moved
; since its last look (DX the bits that did), and the blocks are the round
; robin's (not under the console form: the gauge is a block's)
vid_gwait:
    mov ax, [vid_iv + VIV_X + RRSX_GAUGE]
    mov dx, ax
    xor dx, [vid_gkey]
    jz .x
    cmp byte [vid_cown], 0
    je .y
    xor cx, cx                      ; (ZF)
.x:
    ret
.y:
    or dx, dx
    ret

; vid_gk - vid_gwait's AX, DX: looked at (vid_kgauge) - the label only when
; the source moved, or locked HOT's blink (the value's bit 3). CF=1 = redrawn
vid_gk:
    mov [vid_gkey], ax
    mov al, 1
    or dl, dl
    jnz .l
    cmp byte [vid_gkey], RRGA_HOTL
    jne .b
    test dh, 8
    jz .b
.l:
    mov al, 3
.b:
    mov [vid_fgd], al
    ; (on into vid_kgauge)

; vid_kgauge - THE SHARED GAUGE's two instruments, its bar and (vid_fgd
; bit 1) its label - the layout's LAST TWO (rrpanel.py asserts it) - looked
; at on this page's caches; vid_fgd is what the follower owes (vid_follow).
; CF=1 = one was redrawn. Only with the blocks the round robin's (vid_ni the
; whole count)
vid_kgauge:
    mov al, [vid_ni]
    sub al, 2
    push ax
    mov ah, RPI_SIZE
    mul ah
    add ax, [vid_ib]
    xchg ax, si
    pop ax
    mov ah, RP_CACHE
    mul ah
    add ax, [vid_icb]
    xchg ax, bx
    xor cx, cx
    test byte [vid_fgd], 2
    jz .b
    push si
    push bx
    call vid_k1                     ; the label (JMP DRW HOT CHG, the blink)
    pop bx
    pop si
    sbb cl, cl
.b:
    push cx
    add si, RPI_SIZE
    add bx, RP_CACHE
    call vid_k1                     ; the bar
    pop cx
    jc .x
    shl cl, 1                       ; (CF: the label was)
.x:
    ret

; vid_cons - RRSI_CONS moved (AL): while the panel's CONSOLE form - the
; COMPACT SCAN - owns the lower console's right block (REGULUS-SPEC 17.12)
; the round robin counts the last RP_NBLOCK instruments - the block's - out,
; and the urgent pass its last RP_NUNDER (WARN and LOCK lie under it too),
; and starts again on every page; NAV puts the block's pixels back as they
; were before it gives it back, so the caches stay true - and the urgent
; ones are looked at again at once (a lock that came meanwhile)
vid_cons:
    mov [vid_cown], al
    mov byte [vid_upend], 7
    mov si, [vid_ph]
    mov al, [si + RPH_NINST]
    mov ah, [si + RPH_NURG]
    cmp byte [vid_cown], 0
    je .s
    sub al, RP_NBLOCK
    sub ah, RP_NUNDER
.s:
    mov [vid_nurg], ah
    mov [vid_ni], al
    xor al, al
    mov [vid_rr], al
    mov [vid_clean], al
    mov ax, [vid_ib]
    mov [vid_isp], ax
    mov bx, [vid_icb]
    mov [vid_icp], bx
    jmp vid_hud.pass

; THE HIT LAMP's hold (13.3), off the frame's path: FLT flashes the cockpit
; for FL_FLASHN (2) frames (RRSX_PFLASH), which a lamp cannot be seen in - so
; it is lit from the first of them until VID_THIT ticks after the last, and
; while it is, vid_derive's JNE is a JMP: every pass that derives comes here
; (DX = the tick, ZF = PFLASH is 0), and the one that finds the time spent
; puts the lamp out and the JNE back - the frame runs what it always ran
vid_dhit:
    je .hh
    mov ax, dx
    add ax, VID_THIT
    mov [vid_hitu], ax
    mov ax, 1
    mov byte [..@vid_hj], 0EBh
    jmp short .hs
.hh:
    mov ax, dx
    sub ax, [vid_hitu]
    js vid_derive.hd                ; held
    xor ax, ax
    mov byte [..@vid_hj], 75h
.hs:
    mov [vid_iv + VIV_DV], ax
    mov byte [vid_upend], 7         ; (looked at now, on each page: the urgent gate)
    jmp short vid_derive.hd

; vid_derive - from the copy: is there a target, and the message's number;
; and the HIT lamp. DX = the tick
vid_derive:
    xor ax, ax                      ; the HIT lamp (13.3): the cockpit flashes...
    cmp al, [vid_iv + VIV_X + RRSX_PFLASH]
..@vid_hj:
    jne vid_dhit                    ; (...or the lamp is held lit: a JMP)
.hd:
    xor ax, ax                      ; AL = the message, AH = a target
    test byte [vid_iv + RRSI_FLAGS], RRSIF_LIVE
    jz .x
    mov al, [vid_iv + RRSI_RESULT]
    cmp al, 1                       ; won, or the enemy escaped: no target
    je .nt
    cmp al, 3
    jne .t3
    cmp byte [vid_iv + RRSI_AI], VID_TFLEE  ; (13.1.1, 2026-12-13) not a
    je .nt                          ; runner's (FLT names a PEACEFUL leave
    xor ax, ax                      ; AI_CIVIL): the ship LEFT - no JUMPED
    jmp short .nt                   ; OUT, no target
.t3:
    test byte [vid_iv + RRSI_FLAGS], RRSIF_NOTGT
    jnz .nt                         ; no enemy present (a SYSTEM flight): none
    inc ah
.nt:
..@vid_dpa:                         ; (a priority COMM line: a JMP to vid_dcm)
    or al, al
    jnz .x                          ; won, lost, escaped: 1..4
    mov bx, [vid_iv + RRSI_HULL + 2]
    shr bx, 1
    shr bx, 1
    mov al, 5
    cmp [vid_iv + RRSI_HULL], bx
    jb .x                           ; HULL CRITICAL below a quarter
    inc ax
    cmp word [vid_iv + RRSI_SHIELD], 0
    je .x                           ; SHIELDS DOWN
..@vid_dpb:                         ; (a COMM line: a JMP to vid_dcm over this
    inc ax                          ; and the first byte of the next)
    mov bx, [vid_iv + RRSI_ENERGY + 2]
    mov cl, 3
    shr bx, cl
    cmp [vid_iv + RRSI_ENERGY], bx
    jb .x                           ; ENERGY LOW below an eighth
    inc ax
    or ah, ah                       ; no target: none of the target's lines
    jz .z
    cmp word [vid_iv + RRSI_ESHIELD], 0
    je .x                           ; TARGET SHIELDS DOWN
    inc ax
    cmp byte [vid_iv + RRSI_AI], VID_TFLEE
    je .x                           ; TARGET RUNNING
    inc ax
    cmp word [vid_iv + RRSI_FAR], 0
    jne .x                          ; CONTACT FADING
.z:
    xor al, al
.x:
    call vid_dunote                 ; THE MISSILE WARNING, or a UTILITY NOTE
    jc .xm                          ; (13.3.5, 13.3.4): over every other line
.xn:
    cmp byte [vid_iv + RRSI_NOTE], 0    ; the mode module's NOTE, over all
    je .xm                          ; of them (REGULUS-SPEC 15.5)
    mov al, 0FFh
.xm:
    mov [vid_msg], al
    mov [vid_tgt], ah
    call vid_contact                ; (TARGET and RANGE first, 13.3)
    mov al, [vid_iv + VIV_X + RRSX_TPILOT]  ; WHO is in the TGT well (RR_ABI
    cmp al, [vid_ptg]               ; 43, 13.5.2): the target's pilot, or
    jne vid_ptgt                    ; nobody - the well dark (N6)
    ret
vid_dcm:                            ; a COMM line (13.5): message 0FEh, vid_ctxt
    mov al, 0FEh
    jmp short vid_derive.x
; vid_ptgt - the target's pilot changed (AL, RRSX_TPILOT): the target side's
; portrait is that pilot's, or with nobody the ART's BLANK PORTRAIT
; (RRA_BLANKP), both wells drawn again
vid_ptgt:
    mov [vid_ptg], al
    cmp byte [vid_aok], 0
    je .x
    call vid_ptsel
    jmp vid_pall
.x:
    ret
; vid_contact - AH = vid_tgt: THE CONTACT moved (who TARGET and RANGE name -
; a lane's start, an arrival's gate, an enemy come or gone): the round
; robin's next look is the TARGET field (TS_NAME), RANGE after it (the
; layouts list them so: rrpanel.py asserts it) - two passes, not up to N / 3
; a page (13.3). On this page's caches
vid_contact:
    mov al, [vid_iv + RRSI_FLAGS]
    and al, RRSIF_NOTGT | RRSIF_LOCAL | RRSIF_FIELD | RRSIF_POD
    or al, ah
    cmp al, [vid_ckey]
    je vid_aim.x
    mov [vid_ckey], al
    mov dl, TS_NAME
vid_aim:                            ; DL = a field's source: the round robin's
    mov si, [vid_ib]                ; next look (RR_ABI 79: the message line's
    mov bx, [vid_icb]               ; for a utility NOTE too)
    xor ax, ax
.l:
    cmp [si + RPI_SRC], dl
    jne .n
    mov cl, [si + RPI_TYPE]         ; (a bar's source is a block offset)
    cmp cl, IT_TEXT
    je .y
    cmp cl, IT_STEXT
    je .y
.n:
    add si, RPI_SIZE
    add bx, RP_CACHE
    inc ax
    cmp al, [vid_ni]
    jb .l
.x:
    ret
.y:
    mov [vid_rr], al
    mov [vid_isp], si
    mov [vid_icp], bx
    ret
; vid_dunote - vid_derive's MISSILE WARNING (13.3.5) and UTILITY NOTE
; (RR_ABI 79, 13.3.4), from a LIVE RRSX: CF and AL = the line when one of
; them stands - the warning (RRSX_WARN's RRSXW_MSL) over everything, then a
; note while FLT's FRAME holds it, over the rest, the NOTE's too - else NC
; and AL kept. A change of either aims the round robin at the message line
; (vid_aim), so a note held 24 frames is drawn in its first, and the
; warning - or the line it covered, once it is gone - in the frame it
; changed. Keeps AH
vid_dunote:
    mov cl, [vid_iv + VIV_X + RRSX_UNOTE]
    mov ch, [vid_iv + VIV_X + RRSX_WARN]
    and ch, RRSXW_MSL
    cmp cx, [vid_unk]
    je .x
    mov [vid_unk], cx
    push ax
    push cx
    mov dl, TS_MSG
    call vid_aim
    pop cx
    pop ax
.x:
    test byte [vid_iv + VIV_X + RRSX_FLAGS], RRSIF_LIVE
    jz .no
    or ch, ch
    jz .u
    mov al, VID_MWARN
    stc
    ret
.u:
    dec cl
    cmp cl, RRUN_COUNT
    jae .no
    mov al, cl
    add al, 11                      ; (vid_m11..)
    stc
    ret
.no:
    clc
    ret
; vid_ptsel - [vid_ptg], a pilot id: the target side's portrait and voice
; (vid_psel) - nobody the BLANK PORTRAIT and the empty voice
vid_ptsel:
    mov al, [vid_ptg]
    mov di, 2
; vid_psel - AL = a pilot id, DI = its side x 2: THE PILOT STORE's portrait
; of it into vid_ast, its VOICE into vid_vdir (REGULUS-SPEC 21.8: both by
; id, the store's id 0 the ART's blank portrait); an id past the table is
; KRAG's (13.5.2). Clobbers AX BX ES
vid_psel:
    call vid_pvoice
    mov [vid_vdir + di], ax
    mov ax, [es:RRF_OFF + RRF_DIR + bx]
    mov [vid_ast + di], ax
    ret
; vid_pvoice - AL = a pilot id: AX its VOICE, BX the id x 2 (KRAG's past the
; table), ES = TABLES. Clobbers nothing else
vid_pvoice:
    cmp al, RRPL_N
    jbe .s
    mov al, RRPL_KRAG
.s:
    mov es, [rr_ctx + RRC_TABLES]
    mov bl, al
    xor bh, bh
    shl bx, 1
    push bx
    add bx, [es:RRA_VOICE]
    mov ax, [es:bx]
    pop bx
    ret

; vid_dfill - vid_hud's CALL vid_derive while a FIRST PASS is owed (vid_hreset
; aims it here): the caches were reset - a mode set: a flight's start, a
; return door, a shell screen left - and the round robin would take a frame an
; instrument and a page to show the cockpit (14 frames on the CGA, 30 on two
; pages). So the first pass on each page looks at EVERY instrument and draws
; what it must; the last page's pass aims the CALL at vid_derive again, and a
; frame runs what it always ran. Until then vid_fpsd is kept stale, so the
; pass after this one comes this way whatever the block does.
vid_dfill:
    call vid_derive
vid_dfl:                            ; (vid_follow's door: no derive there)
    mov al, [vid_hown]              ; this page's bit
    inc ax
    test [vid_fill], al
    jz .k                           ; (it had its pass: the other's is owed)
    xor [vid_fill], al
    mov si, [vid_ib]
    mov bx, [vid_icb]
    mov cl, [vid_ni]
    xor ch, ch
    mov byte [vid_dfm], 0
    cmp [vid_cown], ch              ; THE FORM'S BLOCKS: a console form NAV
    jne .o1                         ; put up since the copy (the FOLLOWER's
    push es                         ; pass replays the leader's copy, from
    mov es, [rr_ctx + RRC_SCENE]    ; before NAV's frame) is read LIVE - a
    cmp [es:RRSI + RRSI_CONS], ch   ; mode set's second page drew SPD and
    pop es                          ; NRG over a scan (2026-12-06)
    je .o
    sub cl, RP_NBLOCK
    jmp short .o2
.o1:
    cmp byte [vid_cown], 0
    je .o
.o2:
    mov byte [vid_dfm], 1           ; (...and WARN and LOCK, the last urgent
.o:                                 ; ones, lie under it too: 13.3)
.l:
    cmp byte [vid_dfm], 0
    je .k1
    cmp byte [si + RPI_TYPE], IT_TEXT
    jb .k1
    cmp byte [si + RPI_SRC], TS_WARN
    je .kn
    cmp byte [si + RPI_SRC], TS_LOCK
    je .kn
.k1:
    push cx
    push si
    push bx
    call vid_k1
    pop bx
    pop si
    pop cx
    RR_SNDPOLL                      ; (an instrument: the sound keeps time, 14.2)
.kn:
    add si, RPI_SIZE
    add bx, RP_CACHE
    loop .l
.k:
    cmp byte [vid_fill], 0
    je .d
    dec word [vid_fpsd]
    ret
.d:
    mov word [..@vid_cdv + 1], vid_derive - (..@vid_cdv + 3)
    ret

; vid_k1 - SI -> an instrument's record, BX -> its cache: check it, and
; redraw it if its display moved. CF=1 = it was redrawn.
vid_k1:
    mov al, [si + RPI_TYPE]
    cmp al, IT_TEXT
    je .t
    cmp al, IT_STEXT
    jne .s
.t:
    jmp vid_ktext
.s:
    cmp al, IT_SCAN
    jne vid_kbar
    jmp vid_kscan

; --- a bar ------------------------------------------------------------------
vid_kbar:
    mov al, [si + RPI_SRC]
    xor ah, ah
    mov di, ax
    cmp di, VIV_DV + 12             ; THE SHARED GAUGE (RR_ABI 45, 13.3.1):
    jb .na                          ; RRSX_GVAL against 255, empty with no
    mov dx, 255                     ; source; past it THE SUBSPACE TANK
    xor ax, ax                      ; (RR_ABI 50, 13.3.2): RRSX_SFUEL
    mov al, [vid_iv + VIV_X + RRSX_SFUEL]   ; against 255
    cmp di, VIV_DV + 16
    jb .g0
    test byte [vid_iv + VIV_X + RRSX_FUELF], RRFU_SLOW  ; (F1) SHORT OF
    jz .p                           ; THE SELECTED JUMP: drawn as a reverse
    neg ax                          ; speed is, in the pattern after the
    jmp short .p                    ; fill (the sign in the key: a change
.g0:                                ; redraws it whole)
    xor al, al
    cmp [vid_iv + VIV_X + RRSX_GAUGE], al
    je .p
    mov al, [vid_iv + VIV_X + RRSX_GVAL]
    jmp short .p
.na:
    cmp di, VIV_DV + 4              ; THE ARMOUR GAUGES (RR_ABI 41): a rating
    jb .w                           ; byte of RRSX against ARMOUR_MAX - fixed
    mov dx, RP_ARMMAX               ; for now; an armour that degrades would
    mov al, [vid_iv + VIV_X + RRSX_PARM]    ; move the bar as hull does
    cmp di, VIV_DV + 8
    jb .ap
    mov al, [vid_iv + VIV_X + RRSX_EARM]
    xor ah, ah
    jmp short .tg                   ; (the target's: empty with no target)
.ap:
    xor ah, ah
    jmp short .p
.w:
    mov ax, [vid_iv + di]           ; the value...
    mov dx, [vid_iv + di + 2]       ; ...and its maximum
    cmp di, RRSI_ESHIELD
    jb .p
.tg:
    cmp byte [vid_tgt], 0
    jne .p
    xor ax, ax                      ; no target: its bars read empty
.p:
    cmp ax, [bx + RPC_KA]
    jne .ch
    cmp dx, [bx + RPC_KB]
    je .no
.ch:
    mov [bx + RPC_KA], ax
    mov [bx + RPC_KB], dx
    or dx, dx                       ; L = min(|v|, m) x len / m; a NEGATIVE
    jle .zero                       ; value (the speed in REVERSE, N6) keeps
    xor cx, cx                      ; its sign in bit 15 of the display key
    or ax, ax                       ; and is drawn in the pattern after the
    jg .p1                          ; bar's fill
    jz .zero
    neg ax
    mov ch, 80h
.p1:
    cmp ax, dx
    jbe .m
    mov ax, dx
.m:
    push cx
    mov cx, dx
    mul word [si + RPI_LEN]
    div cx
    pop cx
    or ax, cx
    jmp short .have
.zero:
    xor ax, ax
.have:
    mov dx, [bx + RPC_D]
    cmp ax, dx
    je .no                          ; the same pixels: nothing to draw
    mov [bx + RPC_D], ax
    mov cx, [bx + RPC_ROW]
    mov [vid_row0], cx
    mov di, [vid_ph]
    mov di, [di + RPH_PAT]
    mov cl, [si + RPI_FILL]
    or ah, ah
    jns .s0
    inc cx                          ; (reverse: the pattern after the fill)
.s0:
    mov ch, dh                      ; the sign flipped: [0, L) in the new
    xor ch, ah                      ; pattern, then the track over [L, old)
    js .flip
    and ah, 7Fh
    and dh, 7Fh
    cmp ax, dx
    ja .grow
    mov [vid_a], ax                 ; shrink: the track over [L, old)
    mov [vid_b], dx
    mov cl, [si + RPI_TRACK]
    jmp short .go
.grow:
    mov [vid_a], dx                 ; grow: the fill over [old, L)
    mov [vid_b], ax
.go:
    mov al, cl
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add di, ax
    mov bx, di                      ; BX -> the pattern
    cmp byte [si + RPI_TYPE], IT_VBAR
    je .v
    call vid_hbar
    stc
    ret
.flip:
    and ah, 7Fh
    and dh, 7Fh
    push dx
    push di
    mov [vid_b], ax
    mov word [vid_a], 0
    push ax
    or ax, ax
    jz .f1
    call .go
.f1:
    pop ax
    pop di
    pop dx
    cmp dx, ax
    jbe .fx
    mov [vid_a], ax
    mov [vid_b], dx
    mov cl, [si + RPI_TRACK]
    jmp short .go
.fx:
    stc
    ret
.v:
    mov ax, [si + RPI_LEN]          ; a gauge fills from the bottom: rows
    mov dx, ax                      ; [len - b, len - a) from its top
    sub ax, [vid_b]
    sub dx, [vid_a]
    mov [vid_a], ax
    mov [vid_b], dx
    call vid_vbar
    stc
    ret
.no:
    clc
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_hbar - SI -> the record, pixels [vid_a, vid_b) from the bar's start,
; BX -> the pattern (4 bytes by row & 3). Every row of the bar; the end bytes
; are masked, so the pixels either side are kept.
vid_hbar:
    mov [vid_pp], bx
    mov ax, [si + RPI_X]
    mov dx, ax
    add ax, [vid_a]
    add dx, [vid_b]
    dec dx                          ; AX = the first pixel, DX = the last
    mov [vid_p0], ax
    mov ch, 1
    mov cl, [vid_pps]
    shl ch, cl
    dec ch                          ; CH = pixels a byte - 1
    and al, ch
    cmp byte [vid_bpp], 1
    je .l1
    shl al, 1
.l1:
    mov cl, al
    mov al, 0FFh
    shr al, cl
    mov [vid_lm], al                ; the first byte's pixels
    mov al, dl
    and al, ch
    sub ch, al
    cmp byte [vid_bpp], 1
    je .r1
    shl ch, 1
.r1:
    mov cl, ch
    mov al, 0FFh
    shl al, cl
    mov [vid_rm], al                ; the last byte's
    mov cl, [vid_pps]
    mov ax, [vid_p0]
    shr ax, cl
    shr dx, cl
    sub dx, ax
    mov [vid_nb], dx                ; bytes after the first
    jnz .two
    mov al, [vid_lm]
    and [vid_rm], al                ; one byte: both ends in it
.two:
    mov ax, [si + RPI_Y]
    mov [vid_r], ax
    mov di, [vid_p0]
    mov cl, [vid_pps]
    shr di, cl
    add di, [vid_row0]
    mov es, [vid_dseg]
    mov al, [si + RPI_AUX]
    xor ah, ah
    mov [vid_h2], ax
.row:
    mov bx, [vid_r]
    and bx, 3
    add bx, [vid_pp]
    mov al, [bx]                    ; the pattern's byte for this row
    push di
    mov dx, [vid_nb]
    or dx, dx
    jz .last
    mov ah, [vid_lm]
    VMPUT
    mov cx, dx
    dec cx
    rep stosb
.last:
    mov ah, [vid_rm]
    VMPUT
    pop di
    VNEXT
    inc word [vid_r]
    dec word [vid_h2]
    jnz .row
    ret

; vid_vbar - SI -> the record, rows [vid_a, vid_b) from the gauge's top,
; BX -> the pattern. Whole bytes: a gauge is byte aligned.
vid_vbar:
    mov [vid_pp], bx
    mov ax, [si + RPI_Y]
    add ax, [vid_a]
    mov [vid_r], ax
    mov dx, [si + RPI_X]
    call vid_cardxy
    mov es, [vid_dseg]
    mov cx, [vid_b]
    sub cx, [vid_a]
    mov [vid_h2], cx
    mov dl, [si + RPI_AUX]
    xor dh, dh
.row:
    mov bx, [vid_r]
    and bx, 3
    add bx, [vid_pp]
    mov al, [bx]
    mov cx, dx
    push di
    rep stosb
    pop di
    VNEXT
    inc word [vid_r]
    dec word [vid_h2]
    jnz .row
    ret

%endif

; --- a field of text ---------------------------------------------------------
; Its key is the value in the units it shows, so a range that moves a metre
; costs a compare, and a redraw draws only the cells whose character changed.
vid_ktext:
    mov al, [si + RPI_SRC]
    cmp al, TS_RANGE
    jne .n1
    mov ax, 0FFFFh
    cmp byte [vid_tgt], 0
    jne .rg
    test byte [vid_iv + RRSI_FLAGS], RRSIF_LOCAL | RRSIF_FIELD ; no enemy:
    jnz .rg                         ; the local object's range (RR_ABI 19),
                                    ; else a field's (RR_ABI 22; 13.5.1)
    mov [bx + RPC_KB], ax           ; (no target: forget the raw range)
    jmp .key
.rg:
    mov ax, [vid_iv + RRSI_RANGE]   ; the raw range: no divide while it stands
    cmp ax, [bx + RPC_KB]
    je .no
    mov [bx + RPC_KB], ax
    xor dx, dx
    cmp ax, 20000
    jb .km2
    div word [vid_c200]
    or ah, 80h                      ; tenths of a km, from 10 km
    jmp .key
.km2:
    div word [vid_c20]              ; hundredths below 10 km
    jmp .key
.n1:
    cmp al, TS_NAME
    jne .n2
    mov al, [vid_iv + RRSI_MODEL]
    xor ah, ah
    cmp byte [vid_tgt], 0
    jne .key
    mov al, 0FFh                    ; no target: '-------', or the contact's
    test byte [vid_iv + RRSI_FLAGS], RRSIF_LOCAL | RRSIF_FIELD  ; name
    jz .key                         ; (13.5.1, RR_ABI 22): 'DEBRIS', a
    mov al, 0FCh                    ; ('POD', RR_ABI 95)
    test byte [vid_iv + RRSI_FLAGS], RRSIF_POD
    jnz .key
    mov al, 0FDh                    ; constant; a local object's from the
    test byte [vid_iv + RRSI_FLAGS], RRSIF_FIELD    ; block (RRSX_LNAME),
    jnz .key                        ; FORMATTED each look - vid_text draws
    mov al, 0FEh                    ; only the cells that changed - as no
    mov word [bx + RPC_KA], 0FFFFh  ; key of a word says which name it is
    jmp .key
.n2:
    cmp al, TS_MSG
    jne .n3
    cmp byte [vid_hld], 0          ; (a held view: the line is STN's foot
    jne .no                         ; strip - looked at again after it)
    mov al, [vid_msg]
    xor ah, ah
    cmp al, 0FEh                    ; the NOTE, a COMM line: its serial is the
    jb .key                         ; key's high byte, so a new one redraws
    mov ah, [vid_cser]
    ja .note
    jmp .key
.note:
    mov ah, [vid_iv + RRSI_NOTE]
    jmp .key
.n3:
    cmp al, TS_FPS
    jne .n4
    jmp vid_kfps
.n4:
    cmp al, TS_JUMP                 ; THE JUMP TANK's pips (RR_ABI 50,
    jne .n4g                        ; 13.3.2): its fuel and its capacity in
    mov ax, [vid_iv + VIV_X + RRSX_JFUEL]   ; lanes, the key (RRSX_JCAP
    test byte [vid_iv + VIV_X + RRSX_FUELF], RRFU_JLOW  ; the high byte;
    jz .n4w                         ; F1: RRFU_JLOW its bit 7 - a '!' after
    or ah, 80h                      ; the last pip, so a change redraws it)
.n4w:
    jmp .key
.n4g:
    cmp al, TS_GAUGE                ; THE SHARED GAUGE's label (13.3.1): its
    jne .n4s                        ; source, the key - HOT LOCKED blinks
    mov ax, [vid_iv + VIV_X + RRSX_GAUGE]   ; with its cooling value's bit 3
    cmp al, RRGA_HOTL               ; (blank while it is set: a toggle every
    jne .n4k                        ; 6 ticks, RR_ABI 67)
    test ah, 8
    jz .n4k
    xor al, al
.n4k:
    xor ah, ah
    jmp .key
.n4s:
    cmp al, TS_TIER                 ; THE TARGET'S TIER (13.3, 2026-12-13):
    jne .n4v                        ; FLT's FS_etier off STATE, as NAV's
    mov ax, 0FFFFh                  ; scan reads it, while a SHIP is the
    cmp byte [vid_tgt], 0           ; target - else blank (a place, a field,
    je .tk                          ; a pod: the name's 8 cells alone)
    push es
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:FS_etier]           ; (AH 0FFh: a key no tier makes blank)
    pop es
    jmp .key
.n4v:
    cmp al, TS_UTIL0                ; THE UTILITY LAMPS (RR_ABI 79, 13.3.4):
    jb .n4t                         ; the slot's nibble of RRSX_UTIL, the key
    mov ah, [vid_iv + VIV_X + RRSX_UTIL]    ; (dark with no producer)
    test byte [vid_iv + VIV_X + RRSX_FLAGS], RRSIF_LIVE
    jnz .n4l
    xor ah, ah
.n4l:
    cmp al, TS_UTIL0
    je .n4u
    mov cl, 4
    shr ah, cl
.n4u:
    and ah, 0Fh
    mov al, ah
    xor ah, ah
    jmp .key
.n4t:
    cmp al, TS_CRED                 ; THE STATUS STRIP (13.2): credits, the
    jb .n4r                         ; system and the place, cargo
    mov cl, al
    call vid_kstrip
    cmp dx, [bx + RPC_KB]
    je .key
    mov [bx + RPC_KB], dx
    mov [bx + RPC_KA], dx           ; (a new high word: draw)
    not word [bx + RPC_KA]
.tk:                                ; (the TIER's je: .key past a short's reach)
    jmp .key
.n4r:                               ; THE READOUT (13.5), off RRSX
    mov cl, al
    mov ax, 0FFFFh                  ; (no producer: blank)
    test byte [vid_iv + VIV_X + RRSX_FLAGS], RRSIF_LIVE
    jz .key
    cmp cl, TS_AMMO
    jne .n5
    mov ah, [vid_iv + VIV_X + RRSX_PAMMO + 1]   ; the ALT mount's rounds,
    mov al, [vid_iv + VIV_X + RRSX_PFLARE]      ; the flares - and the GUN's
    mov dl, [vid_iv + VIV_X + RRSX_PAMMO]       ; rounds (13.3, 2026-12-16)
    cmp dl, [bx + RPC_KB]           ; in KB: a new count makes KA differ
    je .key                         ; (two bytes and 0FFFFh, no producer,
    mov [bx + RPC_KB], dl           ; would not stay apart in one word)
    mov [bx + RPC_KA], ax
    not word [bx + RPC_KA]
    jmp .key
.n5:
    cmp cl, TS_LOCK
    jne .n6
    mov al, [vid_iv + VIV_X + RRSX_PLOCK]       ; the lock: its count, its
    mov ah, [vid_iv + VIV_X + RRSX_LOCK]        ; state
    jmp .key
.n6:
    cmp cl, TS_ROUTE                ; THE POWER ROUTING (RR_ABI 38, 19.2)
    jne .n7
    mov al, [vid_iv + VIV_X + RRSX_ROUTE]       ; (the next byte is
    xor ah, ah                                  ; RRSX_PARM: RR_ABI 41)
    jmp .key
.n7:
    xor ah, ah                      ; TS_WARN
    mov al, [vid_iv + VIV_X + RRSX_WARN]
.key:
    cmp ax, [bx + RPC_KA]
    je .no
    mov [bx + RPC_KA], ax
    push bx
    push si
    call vid_format
    pop si
    pop bx
    mov al, [si + RPI_AUX]
    cmp byte [si + RPI_SRC], TS_MSG ; (15.5.1, 2026-12-12) THE MESSAGE SLOT:
    jne .cb                         ; an ALARM note (RRSI_NALARM - SHL's save
    xor ah, ah                      ; failures) in the alarm combo, RED
    cmp byte [vid_msg], 0FFh        ; (reversed on Hercules); a change of
    jne .ma                         ; combo redraws every cell (the cache
    mov ah, [vid_iv + RRSI_NOTE]    ; 0FFh), not only those whose letter
    and ah, 0C0h                    ; moved. (SHL's serial 41h..7Fh:
    cmp ah, RRSI_NALARM             ; RRSI_NALARM)
    je .ma
    xor ah, ah
.ma:
    cmp ah, [vid_malm]
    je .mb
    mov [vid_malm], ah
    push ax
    push es
    push ds
    pop es
    lea di, [bx + RPC_TEXT]
    mov cx, [si + RPI_LEN]
    mov al, 0FFh
    cld
    rep stosb
    pop es
    pop ax
.mb:
    or ah, ah
    jz .cb
    mov al, RP_CFAIL
.cb:
    call vid_combo                  ; (keeps BX)
    mov ax, [si + RPI_LEN]
    mov [vid_tn], ax
    mov di, [si + RPI_X]
    mov cl, [vid_pps]
    shr di, cl
    add di, [bx + RPC_ROW]
    add bx, RPC_TEXT
%ifdef VID_SFONT
    cmp byte [si + RPI_TYPE], IT_STEXT
    mov si, vid_tb
    je vid_stext                    ; (the small font: 13.4)
%else
    mov si, vid_tb
%endif
    jmp vid_text                    ; (its CF: drew)
.no:
    clc
    ret

; vid_format - AX = a field's key, SI -> its record: the characters, vid_tb
vid_format:
    push ds
    pop es
    mov di, vid_tb
    mov cx, RP_TEXTMAX
    push ax
    mov al, ' '
    rep stosb
    pop ax
    mov di, vid_tb
    mov cl, [si + RPI_SRC]
    cmp cl, TS_RANGE
    jne .f1
    mov si, vid_s_none
    cmp ax, 0FFFFh
    je .c7
    mov word [di + 4], 'KM'
    test ah, 80h
    jnz .r2
    call vid_3dig                   ; "n.nnKM"
    mov al, [vid_dg]
    mov [di], al
    mov byte [di + 1], '.'
    mov ax, [vid_dg + 1]
    mov [di + 2], ax
    ret
.r2:
    and ah, 7Fh                     ; "nn.nKM"
.dd:
    call vid_3dig
    mov ax, [vid_dg]
    mov [di], ax
    mov byte [di + 2], '.'
    mov al, [vid_dg + 2]
    mov [di + 3], al
    cmp byte [di], '0'
    jne .x
    mov byte [di], ' '
.x:
    ret
.f1:
    cmp cl, TS_NAME
    jne .f2
    mov cx, 8
    mov si, vid_iv + VIV_X + RRSX_LNAME     ; 0FEh: the local object's name (8)
    cmp al, 0FEh
    je .c8
    mov si, vid_s_debris            ; 0FDh: a debris field
    cmp al, 0FDh
    je .c7
    mov si, vid_s_pod               ; 0FCh: a cargo pod (RR_ABI 95)
    cmp al, 0FCh
    je .c7
    cmp al, RRMDL_COUNT
    jb .nm7
    mov si, vid_s_none              ; (RR_ABI 58) a ship hull of the PROPS
    sub al, RRP_SHIP0 - RRMDL_COUNT ; (RRP_SHIP0 up) after R3D's own four;
    cmp al, RRMDL_COUNT             ; any other id '-------'
    jb .c7
    cmp al, RRMDL_COUNT + RRP_NSHIP
    jae .c7
.nm7:
    mov ah, 7
    mul ah
    add ax, vid_names
    mov si, ax
.c7:                                ; (TS_RANGE's '-------' comes here too,
    mov cx, 7                       ; CX not set: a count of its own)
.c8:
    rep movsb
    ret
.f2:
    cmp cl, TS_MSG
    jne .f3
    mov si, vid_iv + RRSI_NOTET     ; a message, centred in its 20 cells:
    cmp al, 0FFh                    ; the NOTE's text...
    je .nt
    mov si, vid_ctxt                ; ...a COMM line's (13.5)...
    cmp al, 0FEh
    je .nt
    xor ah, ah                      ; ...or the table's
    shl ax, 1
    mov bx, ax
    mov si, [vid_msgs + bx]
.nt:
    xor cx, cx
    push si
.ln:
    lodsb
    or al, al
    jz .lnd
    inc cx
    jmp short .ln
.lnd:
    pop si
    mov ax, 20
    sub ax, cx
    shr ax, 1
    add di, ax
    rep movsb
    ret
.f3:
    cmp cl, TS_GAUGE                ; the gauge's label: JMP DRW HOT HOT CHG
    jne .f3s                        ; (RRGA_*), blank with none
    dec ax
    cmp ax, RRGA_CHG
    jae .rx
    mov ah, 3
    mul ah
    add ax, vid_s_gauge
    mov si, ax
    movsw
    movsb
    ret
.f3s:
    cmp cl, TS_JUMP                 ; THE PIPS (13.3.2): RRSX_JCAP cells, to
    jne .f3c                        ; the field's length, the first
    mov cl, ah                      ; RRSX_JFUEL of them filled (RP_PIPF),
    and cl, 7Fh                     ; the rest empty (RP_PIPE); none past
    xor ch, ch                      ; the capacity
    cmp cx, [si + RPI_LEN]
    jbe .j0
    mov cx, [si + RPI_LEN]
.j0:
    jcxz .jx
.j1:
    mov byte [di], RP_PIPE
    or al, al
    jz .j2
    mov byte [di], RP_PIPF
    dec ax
.j2:
    inc di
    loop .j1
.jx:
    test ah, 80h                    ; JLOW (F1): '!' in the next cell, if
    jz .jr                          ; the field has one
    and ah, 7Fh
    cmp ah, [si + RPI_LEN]
    jae .jr
    mov byte [di], '!'
.jr:
    ret
.f3c:
    cmp cl, TS_TIER                 ; THE TIER (13.3, 2026-12-13): "Tn",
    jne .f3u                        ; blank for the key 0FFFFh; the END
    cmp al, 8                       ; tier (FS_etier 8, 26.18) "TS"
    ja .rx
    jb .f3t
    mov al, 'S' - '0'
.f3t:
    add al, '0'
    mov ah, al
    mov al, 'T'
    stosw
    ret
.f3u:
    cmp cl, TS_UTIL0                ; A UTILITY LAMP (13.3.4): its label by
    jb .f3d                         ; bits 0-2 (blank past the table), every
    and al, 0Fh                     ; cell INVERSE (bit 7) when LIT (bit 3)
    mov ah, al
    and al, 7
    jz .rx
    cmp al, RRUL_RPV
    ja .rx
    mov cl, al
    xor ch, ch
    mov si, cx
    shl si, 1
    add si, cx
    add si, vid_s_ulamp - 3
    movsw
    movsb
    test ah, RRUL_LIT
    jz .rx
    or word [di - 3], 8080h
    or byte [di - 1], 80h
    ret
.f3d:
    cmp cl, TS_CRED
    jb .f4
    jmp vid_fstrip
.f4:
    cmp cl, TS_AMMO
    jae .rd
    cmp ax, 999                     ; the frame rate: "nn.n"
    jbe .dd
    mov ax, 999
    jmp .dd
.rd:                                ; THE READOUT (13.5): blank with no producer
    cmp ax, 0FFFFh
    je .rx
    cmp cl, TS_AMMO                 ; (13.3, 2026-12-16; rrpanel.ammo_text)
    jne .r1                         ; "R240 M2 F5": the GUN's rounds when it
    mov dl, [si + RPI_LEN]          ; is fed (0..255), the ALT's ("-" on
    mov dh, ah                      ; energy: shown only with no fed gun),
    mov al, [vid_iv + VIV_X + RRSX_PAMMO]   ; the flares, a digit each (9 at
    cmp al, 0FFh                    ; most); the spaces dropped when that
    je .am                          ; passes the field (below)
    mov byte [di], 'R'
    inc di
    xor ah, ah
    call vid_3dig                   ; (clobbers BX)
    mov si, vid_dg
    mov cx, 2
.az:
    cmp byte [si], '0'              ; (no leading zero)
    jne .ad
    inc si
    loop .az
.ad:
    inc cx
    rep movsb
    cmp dh, 0FFh
    je .af
    mov al, ' '
    stosb
.am:
    mov al, 'M'
    stosb
    mov al, dh
    call vid_dig
    stosb
.af:
    mov ax, ' F'
    stosw
    mov al, [vid_iv + VIV_X + RRSX_PFLARE]
    call vid_dig
    stosb
    mov cx, di
    mov si, vid_tb
    sub cx, si
    mov al, cl
    sub al, dl
    jbe .rx
    mov di, si                      ; past the field: the spaces squeezed out,
    cmp al, 2                       ; and the R too past what they give back
    jbe .aq                         ; (320 pixels: "R37M2F5", "240M2F5")
    inc si
    dec cx
.aq:
    lodsb
    cmp al, ' '
    je .as
    stosb
.as:
    loop .aq
    mov cl, 3                       ; (three at most were dropped)
    mov al, ' '
    rep stosb
.rx:
    ret
.r1:
    cmp cl, TS_ROUTE                ; THE ROUTING: all three, the one routed
    jne .r3                         ; INVERSE (bit 7 of its cells, 13.4)
    push ax
    mov si, vid_s_route
    mov cx, VID_RTLEN
    rep movsb
    pop ax
    cmp al, 3
    jae .rx
    xor ah, ah
    shl ax, 1
    mov si, ax
    mov al, [vid_s_rseg + si]       ; the routed one's first cell...
    mov cl, [vid_s_rseg + si + 1]   ; ...and how many
    xor ch, ch
    mov di, vid_tb
    xor ah, ah
    add di, ax
.rv:
    or byte [di], 80h
    inc di
    loop .rv
    ret
.r3:
    cmp cl, TS_LOCK
    jne .w2
    or ah, ah                       ; the lock: none blank, locked "LOCK",
    jz .rx                          ; locking its letters lit as the count
    mov si, vid_s_lock              ; rises ("LO.."): count x 4 / LOCK_T
    mov cx, 4
    cmp ah, 2
    jae .lk
    mov ah, 4
    mul ah
    mov cl, [vid_iv + VIV_X + RRSX_LOCKT]
    or cl, cl
    jz .l0
    div cl
.l0:
    cmp al, 4
    jb .l1
    mov al, 3
.l1:
    mov cl, al
    rep movsb
    mov cl, 4
    sub cl, al
    mov al, '.'
    rep stosb
    ret
.lk:
    rep movsb
    ret
.w2:
    mov si, vid_s_wmsl              ; the warning: a missile on you, else the
    test al, RRSXW_MSL              ; enemy's lock on you
    jnz .w
    mov si, vid_s_wlck
    test al, RRSXW_LOCK
    jz .rx
.w:
    movsw
    movsw
    ret

; vid_kstrip - CL = TS_CRED, TS_SYS or TS_CARGO: AX, DX = its raw key (13.2)
; - the run's credits (a dword), the system record's seed and the local
; object's name, the hold's cells used and the class's. Keeps BX SI
vid_kstrip:
    push es
    mov es, [rr_ctx + RRC_STATE]
    cmp cl, TS_SYS
    je .sy
    jb .cr
    xor dx, dx                      ; CARGO: cells holding something, of the
    push si                         ; class's hold
    mov si, RRST_RUN + RRRN_HOLD + 1
    mov cx, 32
.h:
    cmp byte [es:si], 0
    je .h1
    inc dx
.h1:
    inc si
    inc si
    loop .h
    pop si
    mov al, dl
    xor dx, dx
    push bx
    mov bl, [es:RRST_SCEN + RRSN_PLAYER]
    and bx, 7
    mov ah, [vid_hcap + bx]
    mov cx, [es:RRST_RUN + RRRN_SHIP + RRSH_UTIL]
    cmp cl, RP_UPANNIER             ; a PANNIER in either slot: its two
    je .pn                          ; cells too (REGULUS-SPEC 19.4.1)
    cmp ch, RP_UPANNIER
    jne .pq
.pn:
    mov ah, [vid_pcap + bx]
.pq:
    pop bx
    pop es
    ret
.cr:
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    pop es
    ret
.sy:
    mov ax, 0FFFFh                  ; no system record (a SKIRMISH): blank
    mov dx, ax
    cmp word [es:RRST_SYS], 'RS'
    jne .s2
    mov ax, [es:RRST_SYS + 10]      ; the system's seed...
    xor dx, dx
    test byte [vid_iv + RRSI_FLAGS], RRSIF_LOCAL
    jz .s2
    mov dx, [vid_iv + VIV_X + RRSX_LNAME]   ; ...and the place's name
    add dx, [vid_iv + VIV_X + RRSX_LNAME + 2]
    add dx, [vid_iv + VIV_X + RRSX_LNAME + 4]
    add dx, [vid_iv + VIV_X + RRSX_LNAME + 6]
    or dl, 1
.s2:
    pop es
    ret

; vid_fstrip - vid_format's strip fields: CL = the source, SI -> the record
vid_fstrip:
    cmp ax, 0FFFFh
    jne .go
    ret
.go:
    push es
    mov es, [rr_ctx + RRC_STATE]
    cmp cl, TS_SYS
    je .sy
    ja .cg
    ; CREDITS: up to seven digits, then "nn.nM" (tenths of millions)
    cmp byte [si + RPI_LEN], 8      ; (the LO field's first cell is the
    jne .c0                         ; label's gap)
    inc di
.c0:
    mov ax, [es:RRST_RUN + RRRN_CREDITS]
    mov dx, [es:RRST_RUN + RRRN_CREDITS + 2]
    pop es
    cmp dx, 98h                     ; 9,999,999 = 98967Fh
    jb .c1
    ja .cm
    cmp ax, 967Fh
    jbe .c1
.cm:
    mov cx, 10000                   ; tenths of a million: / 100,000
    call vid_div32                  ; (in two: / 10,000, / 10)
    mov cx, 10
    call vid_div32
    push ax
    call vid_dec32                  ; the tenths' digits, then the point
    pop ax
    dec di                          ; (vid_dec32 left DI past them)
    mov al, [di]
    mov byte [di], '.'
    inc di
    mov [di], al
    inc di
    mov byte [di], 'M'
    ret
.c1:
    jmp vid_dec32
.cg:                                ; CARGO: "used/cells"
    pop es
    push ax
    xor ah, ah
    xor dx, dx
    call vid_dec32
    mov byte [di], '/'
    inc di
    pop ax
    mov al, ah
    xor ah, ah
    xor dx, dx
    jmp vid_dec32
.sy:                                ; THE SYSTEM - THE PLACE, centred
    push si
    mov si, RRST_SYS + 16           ; the names: past the POIs, zones and
    mov al, [es:RRST_SYS + 3]       ; encounter tables, 8 bytes each by POI
    mov ah, 16
    mul ah
    add si, ax
    mov al, [es:RRST_SYS + 4]
    mov ah, 8
    mul ah
    add si, ax
    mov al, [es:RRST_SYS + 5]
    mov ah, 16
    mul ah
    add si, ax
    mov al, [es:RRST_SYS + 12]      ; the system's own: its star's
    mov ah, 8
    mul ah
    add si, ax
    mov di, vid_tb + RP_TEXTMAX - 19    ; (built at the end, then centred)
    mov bx, di
    mov cx, 8
.n:
    mov al, [es:si]
    or al, al
    jz .nd
    mov [di], al
    inc si
    inc di
    loop .n
.nd:
    pop si
    pop es
    test byte [vid_iv + RRSI_FLAGS], RRSIF_LOCAL
    jz .ce
    push si
    mov si, vid_s_dash
    movsw
    movsb
    mov si, vid_iv + VIV_X + RRSX_LNAME
    mov cx, 8
.ln:
    lodsb
    cmp al, ' '
    jbe .ce1
    stosb
    loop .ln
.ce1:
    pop si
.ce:
    mov cx, di
    sub cx, bx                      ; CX = the characters, at BX
    mov ax, [si + RPI_LEN]
    sub ax, cx
    shr ax, 1                       ; AX = the blanks before them
    push si
    push ds
    pop es
    mov si, bx
    mov di, vid_tb
    add di, ax                      ; DI = their place, centred
    mov dx, cx
    cmp di, si
    jbe .fw
    add si, cx                      ; a SHORT text's place lies after where
    dec si                          ; it was built: copied BACKWARDS. Forwards
    add di, cx                      ; it read its own first bytes again - the
    dec di                          ; strip's KESTREL alone (no local object,
    std                             ; or an enemy beside a station) came out
.fw:                                ; KESKESKESK (2026-12-07)
    rep movsb
    cld
    mov di, vid_tb                  ; blanks before it...
    mov cx, ax
    mov al, ' '
    rep stosb
    add di, dx                      ; ...and after
    mov cx, vid_tb + RP_TEXTMAX
    sub cx, di
    rep stosb
    pop si
    ret

; vid_div32 - DX:AX / CX -> DX:AX, the remainder in BX
vid_div32:
    push ax
    mov ax, dx
    xor dx, dx
    div cx
    mov bx, ax
    pop ax
    div cx
    xchg dx, bx
    ret

; vid_dec32 - DX:AX in decimal at DI, no leading zeros -> DI past it (the
; digits built right to left in vid_d32, then copied)
vid_dec32:
    push si
    mov si, vid_d32 + 10
.d:
    mov cx, 10
    call vid_div32
    add bl, '0'
    dec si
    mov [si], bl
    mov cx, ax
    or cx, dx
    jnz .d
.p:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    cmp si, vid_d32 + 10
    jb .p
    pop si
    ret

; vid_kfps - TS_FPS: FRAMES A SECOND, on demand (F7, RRDF_FPS in the spine's
; debug block: 13.2): "nn.n" while on; turned off, the metal under its cells
; put back from the save taken before the first draw (vid_fpsio), on every
; page (each page's cache: RPC_D 1 = this page shows it)
vid_kfps:
    push es
    mov es, [rr_ctx + RRC_SDS]
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_FPS
    pop es
    jz .off
    cmp word [bx + RPC_D], 0
    jne .on
    mov byte [vid_fpsw], 1          ; (the save: the art there, every page alike)
    call vid_fpsio
    mov word [bx + RPC_D], 1
    mov word [bx + RPC_KA], 0FFFFh
    mov word [bx + RPC_TEXT], 0FFFFh    ; (every cell drawn)
    mov word [bx + RPC_TEXT + 2], 0FFFFh
.on:
    mov ax, [vid_fps]
    jmp vid_ktext.key
.off:
    cmp word [bx + RPC_D], 0
    je .no
    mov byte [vid_fpsw], 0
    call vid_fpsio                  ; the metal back
    mov word [bx + RPC_D], 0
    mov word [bx + RPC_KA], 0FFFFh
    stc
    ret
.no:
    clc
    ret

; vid_dig - AL = a count -> AL its digit (9 at most), "-" for 0FFh
vid_dig:
    cmp al, 0FFh
    je .n
    cmp al, 9
    jbe .d
    mov al, 9
.d:
    add al, '0'
    ret
.n:
    mov al, '-'
    ret

; vid_3dig - AX (0..999) -> three ASCII digits at vid_dg. Clobbers BX.
vid_3dig:
    mov bl, 100
    div bl                          ; AL = hundreds, AH = the rest
    add al, '0'
    mov [vid_dg], al
    mov al, ah
    aam                             ; AH = tens, AL = units
    add ax, '00'
    xchg al, ah
    mov [vid_dg + 1], ax
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_combo - AL = a colour combination of this panel: Hercules' XOR byte
; (vid_hx), or the CGA nibble -> byte table (vid_ct). Keeps SI.
vid_combo:
    push si
    mov si, [vid_ph]
    mov si, [si + RPH_CMB]
    xor ah, ah
%ifdef VIDB_HERC                    ; (a build is one format's, 13)
    add si, ax
    mov al, [si]
    mov [vid_hx], al
%else
    mov cl, 4
    shl ax, cl
    add si, ax
    mov [vid_ct], si
%endif
    pop si
    ret

%endif

; vid_cardxy - AX = a row, DX = a pixel x -> DI = the card offset of the byte
; holding it. Clobbers AX, BX, CX, DX.
vid_cardxy:
    push dx
    call vid_lineoff
    pop dx
    mov cl, [vid_pps]
    shr dx, cl
    add ax, dx
    mov di, ax
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_text - SI -> the new characters, BX -> the ones on the card (updated),
; DI = the card offset of the first cell's top row, [vid_tn] cells, the
; combination set (vid_combo). Draws ONLY the cells that changed, a cell at a
; time down its eight rows: the 8x8 glyphs copied at INIT, opaque (ground and
; ink in one write). CF=1 = something changed.
vid_text:
    ; STKBALANCE-LOOP: VIDC pushes a glyph's four words and the row loop pops one a pair; the count is in CH
    mov cx, [vid_tn]
    mov byte [vid_tch], 0
    mov es, [vid_dseg]
.c:
    lodsb
    cmp al, [bx]
    je .same
    mov [bx], al
    mov byte [vid_tch], 1
    cmp byte [vid_glf], 0
    je .same                        ; no glyphs: the cache moves, no ink
    push cx
    push si
    push bx
    push di
    cbw                             ; DH: 0FFh an INVERSE cell (its bit 7)
    mov dh, ah
    and al, 7Fh
%ifdef VIDB_HERC
    sub al, RP_PIPF                 ; THE PIPS (13.3.2): VIDH's own glyphs
    cmp al, 2                       ; (the kernel's stop at 95)
    jae .np
    mov cl, 3
    shl al, cl
    cbw
    add ax, vid_pipg
    xchg si, ax
    jmp short .gl
.np:
    add al, RP_PIPF
%endif
    cmp al, 'a'
    jb .u
    cmp al, 'z'
    ja .u
    sub al, 32
.u:
    sub al, RR_GLYPH_FIRST
    cmp al, RR_GLYPH_LAST - RR_GLYPH_FIRST
    jbe .g
    mov al, '?' - RR_GLYPH_FIRST
.g:
    xor ah, ah
    mov cl, 3
    shl ax, cl
%ifdef VIDB_HERC
    call rr_glyph8                  ; SI -> the glyph (TABLES': 13.4)
.gl:
    mov cx, 8
    mov ah, [vid_hx]
    xor ah, dh
.h:                                 ; Hercules: a byte a row
    lodsb
    xor al, ah
    mov [es:di], al
    VNEXT
    loop .h
%else
    ; CGA: the glyph's eight rows PUSHED out of TABLES (13.4), the last pair
    ; first, and popped a pair at a time - two rows are two banks, so the
    ; lower one is BP from the upper and a pair is a line of 80 on; a row is
    ; its two nibbles through the combination's table and ONE word written
    xchg ax, si
    mov es, [rr_ctx + RRC_TABLES]
    push word [es:si + RR_GLYPH_OFF + 6]
    push word [es:si + RR_GLYPH_OFF + 4]
    push word [es:si + RR_GLYPH_OFF + 2]
    push word [es:si + RR_GLYPH_OFF]
    mov es, [vid_dseg]
    mov dl, dh                      ; (the INVERSE cell's byte, both rows)
    mov bx, [vid_ct]
    mov bp, 2000h
    cmp di, bp
    jb .cb
    mov bp, 80 - 2000h              ; (from bank 1: bank 0's next line)
.cb:
    mov cx, 0404h                   ; CH = pairs, CL = a nibble's shift
.cg:
    pop ax                          ; AL = the upper row, AH = the lower
    xor ax, dx
    mov si, ax
    mov ah, al
    and al, 0Fh
    xlat
    xchg al, ah
    shr al, cl
    xlat
    mov [es:di], ax
    mov ax, si
    mov al, ah
    and al, 0Fh
    xlat
    xchg al, ah
    shr al, cl
    xlat
    mov [es:bp + di], ax
    add di, 80
    dec ch
    jnz .cg
%endif
.done:
    pop di
    pop bx
    pop si
    pop cx
.same:
    inc bx
    inc di
%ifndef VIDB_HERC
    inc di
%endif
    dec cx
    jz .end
    jmp .c
.end:
    cmp byte [vid_tch], 1           ; CF = something changed
    cmc
    ret

%endif

; --- the scanner -------------------------------------------------------------
; The enemy's direction from the nose, Elite's way: the dot sits at (x, y) of
; the unit vector toward it, scaled to the disc, and its SHAPE says whether
; it is ahead (solid) or behind (a ring). The raw key is the position; the
; display key is the dot's place and shape. IN A FIGHT a CARGO POD is a
; SECOND dot (REGULUS-SPEC 17.12.4), read off RRSA: its display key is
; RPC_E, RPC_E2, worked out at every look (no raw key of its own), and a box
; of either dot is the saved background with BOTH dots laid over it
; (vid_dbox, vid_dlay), so where they meet neither erases the other.
%if RRSI_POS != RRSI_RANGE + 2 || RRSAT_POS != RRSAT_RANGE + 2
 %error "rrvidhud: vid_dkey reads a contact's range and then its place"
%endif
%if RPC_E2 + 2 > RP_CACHE
 %error "rrvidhud: the scanner's two dots outgrow its cache"
%endif
vid_kscan:
    mov ax, 0FFFFh                  ; the pod's dot: none
    mov [vid_qk], ax
    mov [vid_qk2], ax
    cmp byte [vid_tgt], 0
    jne .t
    test byte [vid_iv + RRSI_FLAGS], RRSIF_NOTGT
    jz .nt                          ; no enemy: NAV's selection, when it wrote
    cmp word [vid_iv + RRSI_RANGE], 0   ; one (17.6, N6)
    jne .t1
.nt:
    mov [bx + RPC_KA], ax           ; no target: no dot (and forget the key)
    mov dx, ax
    jmp .have
.t:
    mov es, [rr_ctx + RRC_SCENE]    ; IN A FIGHT, A POD (17.12.4): RRSA's
    mov di, RRSA + RRSA_THING + RRSAT_RANGE ; thing 0, else thing 1 - FLT's
    cmp byte [es:di - RRSAT_RANGE + RRSAT_KIND], FTK_POD ; contact rule's
    je .q                           ; pick (13.5.1)
    add di, RRSAT_SIZE
    cmp byte [es:di - RRSAT_RANGE + RRSAT_KIND], FTK_POD
    jne .t1
.q:
    mov al, RRSIF_POD
    call vid_dkey
    mov [vid_qk], ax
    mov [vid_qk2], dx
.t1:
    mov al, [vid_iv + RRSI_FLAGS]   ; (RR_ABI 95) a POD's blip is its own: the
    and al, RRSIF_POD               ; style is in the raw key (a kill's pod
    cmp al, [bx + RPC_KS]           ; and its field share a place)
    jne .ch
    mov ax, [vid_iv + RRSI_POS]
    cmp ax, [bx + RPC_KA]
    jne .ch
    mov ax, [vid_iv + RRSI_POS + 2]
    cmp ax, [bx + RPC_KB]
    jne .ch
    mov ax, [vid_iv + RRSI_POS + 4]
    cmp ax, [bx + RPC_KC]
    jne .ch
    mov ax, [bx + RPC_D]            ; (the contact's dot where it is)
    mov dx, [bx + RPC_D2]
    jmp short .have
.ch:
    mov al, [vid_iv + RRSI_FLAGS]
    and al, RRSIF_POD
    mov [bx + RPC_KS], al
    mov dx, [vid_iv + RRSI_POS]
    mov [bx + RPC_KA], dx
    mov dx, [vid_iv + RRSI_POS + 2]
    mov [bx + RPC_KB], dx
    mov dx, [vid_iv + RRSI_POS + 4]
    mov [bx + RPC_KC], dx
    push ds
    pop es
    mov di, vid_iv + RRSI_RANGE
    call vid_dkey
.have:                              ; AX, DX: the contact's; vid_qk: the pod's
    xor cx, cx
    cmp ax, [bx + RPC_D]
    jne .ma
    cmp dx, [bx + RPC_D2]
    je .a1
.ma:
    inc cx                          ; (CL bit 0: the contact's moved)
.a1:
    xchg ax, [bx + RPC_D]
    xchg dx, [bx + RPC_D2]
    mov [vid_od], ax                ; the old dots
    mov [vid_od2], dx
    mov ax, [vid_qk]
    mov dx, [vid_qk2]
    cmp ax, [bx + RPC_E]
    jne .mb
    cmp dx, [bx + RPC_E2]
    je .b1
.mb:
    or cl, 2                        ; (bit 1: the pod's)
.b1:
    jcxz .same
    xchg ax, [bx + RPC_E]
    xchg dx, [bx + RPC_E2]
    mov [vid_qo], ax
    mov [vid_qo2], dx
    mov [vid_dmv], cl
    mov di, vid_nd                  ; THE NEW DOTS' masks, both
    mov ax, [bx + RPC_D]
    mov dx, [bx + RPC_D2]
    call vid_dset
    mov di, vid_nd2
    mov ax, [bx + RPC_E]
    mov dx, [bx + RPC_E2]
    call vid_dset
    shr byte [vid_dmv], 1           ; each dot that moved: its old box, then
    jnc .nb                         ; its new one
    mov ax, [vid_od]
    mov dx, [vid_od2]
    mov si, vid_nd
    call vid_dmove
.nb:
    shr byte [vid_dmv], 1
    jnc .x
    mov ax, [vid_qo]
    mov dx, [vid_qo2]
    mov si, vid_nd2
    call vid_dmove
.x:
    stc
    ret
.same:
    clc
    ret

; vid_dkey - ES:DI -> a contact's dw range, dw x, y, z; AL its RRSIF_POD
; (the style); SI -> the scanner's record -> AX = the dot's left pixel, DX =
; its top row | 8000h behind | 4000h a pod's, vid_spr its sprite. Keeps BX,
; SI, DI
vid_dkey:
    push bx
    mov bx, [vid_ph]
    mov bx, [bx + RPH_DOT]
    xor dx, dx
    cmp word [es:di + 6], 0         ; z < 0: behind
    jge .f
    add bx, 8
    mov dh, 80h
.f:
    test al, RRSIF_POD
    jz .f1                          ; a POD's: its own two, after the enemy's
    add bx, 16                      ; (bit 14 of the display key)
    or dh, 40h
.f1:
    mov [vid_spr], bx
    mov [vid_sty], dx
    xor ax, ax
    mov [vid_ddx], ax
    mov [vid_ddy], ax
    mov cx, [es:di]
    cmp cx, 16
    jb .ctr                         ; (no range: the centre)
    and ch, 7Fh
    mov ax, [es:di + 2]
    imul word [si + RPI_LEN]
    idiv cx
    mov dx, [si + RPI_LEN]
    call vid_clamp
    mov [vid_ddx], ax
    mov al, [si + RPI_AUX]
    xor ah, ah
    mov [vid_tmp], ax
    mov ax, [es:di + 4]
    neg ax                          ; (y is UP; the screen's is down)
    imul word [vid_tmp]
    idiv cx
    mov dx, [vid_tmp]
    call vid_clamp
    mov [vid_ddy], ax
.ctr:
    mov bx, [vid_spr]
    mov al, [bx + 1]                ; width
    xor ah, ah
    shr ax, 1
    mov dx, [si + RPI_X]
    add dx, [vid_ddx]
    sub dx, ax
    xchg ax, dx                     ; AX = the dot's left pixel
    mov dl, [bx]                    ; height
    xor dh, dh
    shr dx, 1
    mov cx, [si + RPI_Y]
    add cx, [vid_ddy]
    sub cx, dx
    mov dx, cx
    or dx, [vid_sty]                ; DX = its top row | behind | a pod's
    pop bx
    ret

; vid_clamp - AX into -DX..DX
vid_clamp:
    cmp ax, dx
    jle .a
    mov ax, dx
.a:
    neg dx
    cmp ax, dx
    jge .b
    mov ax, dx
.b:
    ret

; vid_dspr - DX = a dot's display row word -> SI its sprite, DX its row
vid_dspr:
    mov si, [vid_ph]
    mov si, [si + RPH_DOT]
    test dh, 80h
    jz .a
    add si, 8
.a:
    test dh, 40h
    jz .b
    add si, 16
.b:
    and dh, 3Fh
    ret

; vid_dset - DI -> a dot's mask descriptor (ND_*), AX, DX = its display key
; (AX 0FFFFh: no dot - ND_H 0, which vid_dlay lays nowhere)
vid_dset:
    mov word [di + ND_H], 0
    cmp ax, 0FFFFh
    je vid_clamp.b
    call vid_dspr
; vid_dmask - DI -> the descriptor, AX = the dot's left pixel, DX = its top
; row, SI -> its sprite: its first card column, its height and colour, and
; each row's mask over two columns (ND_M: low byte the first column)
vid_dmask:
    mov [di + ND_Y], dx
    mov cl, [vid_pps]
    mov dx, ax
    shr dx, cl
    mov [di + ND_C], dx
    mov ch, 1
    shl ch, cl
    dec ch
    and al, ch                      ; the pixel in its byte...
    cmp byte [vid_bpp], 1
    je .s
    shl al, 1
.s:
    mov cl, al                      ; ...as a shift
    lodsw                           ; height, width
    xor ah, ah
    mov [di + ND_H], ax
    mov dx, ax
    lodsb
    mov [di + ND_K], al
    add di, ND_M
.l:
    mov ah, [si]
    xor al, al
    shr ax, cl
    xchg al, ah
    mov [di], ax
    inc si
    inc di
    inc di
    dec dx
    jnz .l
    ret

; vid_dmove - AX, DX = a dot's OLD display key, SI -> its NEW descriptor: its
; old box (none at 0FFFFh), then its new one (none at ND_H 0)
vid_dmove:
    push si
    cmp ax, 0FFFFh
    je .n
    mov cl, [vid_pps]
    shr ax, cl
    push ax
    call vid_dspr
    mov cl, [si]
    xchg ax, dx
    pop dx
    call vid_dbox
.n:
    pop si
    mov cl, [si + ND_H]
    or cl, cl
    jz .x
    mov ax, [si + ND_Y]
    mov dx, [si + ND_C]
    call vid_dbox
.x:
    ret

; vid_dlay - SI -> a dot's descriptor, AX = a box row's two background bytes,
; BX = the row, [vid_bcol] = the box's first card column: the dot laid over
; them. Keeps BX, SI; clobbers CX, DX
%ifdef VID_P16
 %define ND_COL ND_P                ; (VP: the colour on this plane, vid_dbox's)
%else
 %define ND_COL ND_K
%endif
vid_dlay:
    mov dx, bx
    sub dx, [si + ND_Y]
    cmp dx, [si + ND_H]
    jae .x                          ; not a row of the dot (or no dot)
    push si
    add si, dx
    add si, dx
    mov dx, [si + ND_M]             ; DL = the dot's first column, DH second
    pop si
    mov cx, [vid_bcol]              ; how our columns meet the dot's
    sub cx, [si + ND_C]
    jz .b                           ; the same
    inc cx
    jz .sf                          ; our second is its first
    dec cx
    dec cx
    jnz .x                          ; apart
    mov dl, dh                      ; our first column is its second
    xor dh, dh
    jmp short .b
.sf:
    mov dh, dl
    xor dl, dl
.b:
    mov cl, [si + ND_COL]
    mov ch, cl
    and cx, dx
    not dx
    and ax, dx
    or ax, cx
.x:
    ret

%ifndef VID_P16                     ; (VP, rrvp.asm, draws its own)
; vid_dbox - AX = a box's top row, CL = its rows, DX = its first card column:
; two columns of the saved background with BOTH dots laid over them, one
; word write a row
vid_dbox:
    push cx
    mov [vid_bcol], dx
    mov bx, ax                      ; BX = the row (vid_dlay's)
    mov si, [vid_ph]
    push dx
    push ax
    sub ax, [si + RPH_SBY]
    mul word [vid_sbw]
    pop cx                          ; CX = the top row
    pop dx
    add ax, dx
    sub ax, [si + RPH_SBX]
    add ax, vid_scan
    push ax
    mov ax, cx
    mov cl, [vid_pps]
    shl dx, cl
    push bx
    call vid_cardxy
    pop bx
    pop si                          ; SI -> the saved background
    pop bp
    and bp, 0FFh                    ; BP = rows
    mov es, [vid_dseg]
.row:
    mov ax, [si]                    ; the background's two bytes
    push si
    mov si, vid_nd
    call vid_dlay
    mov si, vid_nd2
    call vid_dlay
    pop si
    mov [es:di], ax
    add si, [vid_sbw]
    VNEXT
    inc bx
    dec bp
    jnz .row
    ret

%endif

; -----------------------------------------------------------------------------
; THE TWO PAGES (VP's mode 0Dh, REGULUS-SPEC 8.3; VID's lone Hercules, 8.4):
; R3D draws the HIDDEN page ([vid_hseg], COMPOSE's RRD_HSEG) and PRESENT flips
; to it; the HUD draws there too, BEFORE the present (the mode table), with
; that page's own caches. [vid_pg1] is page 1's index (1, or 4 on a VGA - a
; page whose start address's low byte is page 0's, so a flip that does not
; wait cannot latch half of it, SPEC.md 53.10.1) and [vid_pnow] RRP_NOW or 0.
; -----------------------------------------------------------------------------

;-----------------------------------------------------------------------------
; RRV_V_HELD - THE HUD UNDER A HELD VIEW (RR_ABI 82; REGULUS-SPEC 19.13,
; 19.18.9): the HOLD and STATION rows, STN's screen in the view and the
; cockpit round it. Nothing flips there, so the pass draws EVERY page at
; once - on two pages the leader on the hidden page (after any replay the
; flight owed it) and its follower on the glass, from the same copy - and
; the MESSAGE LINE is left alone (STN's foot strip is on it: vid_held; its
; cache stays what the strip puts back). The round robin is kept going
; (vid_clean 0): what changes outside the block - the credits, the hold -
; is found within N / 3 passes. DX, CX: RRV_V_HUD's
;-----------------------------------------------------------------------------
vid_held:
    ; STKBALANCE-OK: PUSH CS + a near CALL is a far call to a verb, which RETFs both words
    cmp word [vid_ph], 0
    je .x0
    mov byte [vid_hld], 1
    mov byte [vid_clean], 0
%ifdef VIDB_CGA
    push cs                         ; (a far call: the verb RETFs)
    call vid_hud
%else
 %ifdef VIDB_HERC
    cmp byte [vid_flip], 0
    jne .two
    push cs                         ; (beside a colour card: one page)
    call vid_hud
    jmp short .x
.two:
 %endif
    cmp byte [vid_one], 0
    jne .fh
    mov al, [vid_hid]               ; THE HIDDEN PAGE: the flight's replay
    call vid_hpage                  ; it owed, then the leader
    shr byte [vid_fdue], 1
    jnc .ld
    push cs
    call vid_follow
.ld:
    mov word [vid_fdo], 0FFh        ; (and vid_fgd 0)
    push cs
    call vid_hud
    mov al, [vid_hid]               ; THE GLASS: its follower, now
    xor al, 1
    call vid_hpage
    push cs
    call vid_follow
    jmp short .x
.fh:
    push cs                         ; (one page: vid_fhud leads on the glass)
    call vid_fhud
%endif
.x:
    mov byte [vid_hld], 0
.x0:
    clc
    retf

%ifndef VIDB_CGA                     ; (VP's and VIDH's: the CGA has one page)
; vid_pgcache - after vid_hreset: the other page's caches the same, the live
; set page 1's (the hidden one first)
vid_pgcache:
    push ds
    pop es
    mov si, vid_ic                  ; the other page's caches: the same
    mov di, vid_ic2
    mov cx, RP_MAXINST * RP_CACHE / 2
    rep movsw
    mov word [vid_icb], vid_ic
    mov word [vid_kicb], vid_ic2
    mov byte [vid_hown], 1          ; the live set is page 1's (hidden first)
    mov byte [vid_fill], 3          ; (each page its first pass: vid_dfill)
    ret

; vid_pgstart - SETUP's last step on a flipping mode: page 0 on the glass,
; page 1 hidden, nothing drawn; a test flip to page 0 (which is on the glass:
; a kernel that refuses it does not flip this mode) - refused, ONE page
vid_pgstart:
    mov es, [rr_ctx + RRC_COMPOSE]
    mov ax, [vid_seg1]
    mov [es:RRD_HSEG], ax
    mov [vid_hseg], ax
    mov byte [es:RRD_DREW], 0
    mov byte [vid_hid], 1
    mov byte [vid_one], 0
    cmp byte [G(RRG_PAGES)], 2
    jb vid_single
%ifdef RR_FLIPTEST
    mov byte [vid_flips], RR_FLIPTEST
    ret
%else
    mov al, [vid_pnow]
    RR_SVC RRSV_PAGE
    jc vid_single
    ret
%endif

; vid_fpresent - RRV_V_PRESENT on a flipping mode: the hidden page R3D drew,
; onto the glass (RRSV_PAGE; with RRP_NOW a CRTC's latch is RRSV_LATCH's),
; and the other page hidden. A frame R3D did not draw is not flipped to, so
; the glass never goes back a frame
vid_fpresent:
    mov es, [rr_ctx + RRC_COMPOSE]
    cmp byte [es:RRD_DREW], 0
    je .x                           ; nothing new: the glass stays as it is
    cmp byte [vid_one], 0
    jne .x1                         ; one page: R3D drew on the glass
    mov al, [vid_hid]
    or al, al
    jz .i
    mov al, [vid_pg1]
.i:
    or al, [vid_pnow]
%ifdef RR_FLIPTEST                  ; (a test's build: the flip refused after
    sub byte [vid_flips], 1         ; RR_FLIPTEST of them)
    jc .no
%endif
    RR_SVC RRSV_PAGE
    jnc .ok
.no:
    call vid_single                 ; REFUSED: never draw a page nobody sees.
.x1:                                ; The frame just drawn is lost; the next
    mov byte [es:RRD_DREW], 0       ; is on the glass
    jmp short .x
.ok:
    mov byte [es:RRD_DREW], 0
    xor byte [vid_hid], 1
    mov ax, [vid_seg0]
    cmp byte [vid_hid], 0
    je .p
    mov ax, [vid_seg1]
.p:
    mov [es:RRD_HSEG], ax
    mov [vid_hseg], ax
.x:
    clc
    retf

; vid_fexit - RRV EXIT on a flipping mode: PAGE 0 back on the glass before
; the bracket ends (SPEC.md 53.10: the kernel restores the desktop's mode,
; not the page a package left selected - a lone Hercules that left on page 1
; came back to the desktop showing the game's last frame, one exit in two).
; Refused (no bracket, no mode, one page): nothing to put back
vid_fexit:
    call vid_rest                   ; (the image as assembled: 7.4)
    mov al, [vid_pnow]              ; (page 0; no wait where a flip takes none)
    RR_SVC RRSV_PAGE
    xor ax, ax                      ; (CF = 0)
    retf

; vid_single - ONE PAGE from here on (REGULUS-SPEC 8.3): the page on the glass
; is the one R3D and the HUD draw, every frame. Each keeps a page's history
; and swaps sets only when the page it is handed changes, so a page that
; never changes is one set, true of the last frame. Clobbers AX, ES.
vid_single:
    mov byte [vid_one], 1
    mov al, [vid_hid]               ; the page on the glass is the other one
    xor al, 1
    mov [vid_hid], al
    mov ax, [vid_seg0]
    jz .p                           ; (ZF: the XOR's)
    mov ax, [vid_seg1]
.p:
    mov [vid_hseg], ax
    mov es, [rr_ctx + RRC_COMPOSE]
    mov [es:RRD_HSEG], ax
    mov al, [vid_hid]               ; (a first pass owed, vid_dfill: this
    inc ax                          ; page's alone)
    and [vid_fill], al
    ret

; vid_fhud - RRV_V_HUD on a flipping mode: rrvidhud's pass on the hidden page
; with its own caches, the two pages IN STEP (REGULUS-SPEC 13.3): a LEADER
; pass - the block copied, the round robin moved, at most one instrument
; redrawn - and on the other page, the next frame, its FOLLOWER: the same
; instrument redrawn from the same copy (vid_follow), nothing newer. So the
; glass never goes from a newer reading back to an older one. A frame that
; did not flip (the same page again) while a follower is owed draws nothing.
vid_fhud:
    mov ax, [vid_hseg]
    mov [vid_dseg], ax
    mov al, [vid_hid]
    cmp al, [vid_hown]
    je .same
    mov [vid_hown], al
    call vid_hswap
    shr byte [vid_fdue], 1          ; CF: this page owes the leader's replay
    jc vid_follow
.lead:
    mov al, [vid_one]               ; two pages: the next page's follower owed
    xor al, 1
    mov [vid_fdue], al
    mov word [vid_fdo], 0FFh        ; (nothing redrawn yet; vid_fgd 0)
    jmp vid_hud
.same:
    cmp byte [vid_fdue], 0
    je .lead
    clc
    retf

; vid_follow - the FOLLOWER's pass: the leader's redraws on this page, from
; the copy, the derived words and the round robin the leader left - the
; FIRST PASS's every instrument while this page owes one (vid_dfl), and the
; one instrument the leader's pass redrew (vid_fdo) - and nothing else
vid_follow:
    mov es, [rr_ctx + RRC_SDS]      ; (the debugger's overlay: vid_hud's rule)
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_DBG
    jnz .x
    call vid_dfl
    shr byte [vid_fown], 1          ; THE OWN WELL the leader looked at
    jnc .o                          ; (vid_own), from the same copy
    call vid_kown
.o:
    push es                         ; THE COMPACT SCAN put up since the
    mov es, [rr_ctx + RRC_SCENE]    ; leader's pass (NAV's frame, between
    cmp byte [es:RRSI + RRSI_CONS], 0   ; the two): an instrument under it
    pop es                          ; is not replayed over it - the
    mov al, [vid_fdo]               ; Hercules' PWR over a scan (2026-12-07)
    jne .c
    cmp byte [vid_fgd], 0           ; THE SHARED GAUGE the leader looked at
    je .g                           ; (vid_kgauge), from the same copy
    call vid_kgauge
    mov al, [vid_fdo]
.g:
    cmp al, 0FFh
    jne .r
    jmp short .x
.c:
    cmp al, 0FFh
    je .x
    mov si, [vid_ph]
    mov ah, [si + RPH_NURG]
    cmp al, ah
    jae .b                          ; (an urgent one: WARN and LOCK are the
    sub ah, RP_NUNDER               ; last RP_NUNDER)
    cmp al, ah
    jae .x
    jmp short .r
.b:
    mov ah, [si + RPH_NINST]
    sub ah, RP_NBLOCK
    cmp al, ah
    jae .x
.r:
    mov ah, RPI_SIZE
    mul ah
    add ax, [vid_ib]
    xchg ax, si
    mov al, [vid_fdo]
    mov ah, RP_CACHE
    mul ah
    add ax, [vid_icb]
    xchg ax, bx
    call vid_k1
.x:
    clc
    retf

; vid_hpage - AL = a page: the HUD writes it, with its caches (RRV_V_HELD)
vid_hpage:
    mov bx, [vid_seg0]
    or al, al
    jz .p
    mov bx, [vid_seg1]
.p:
    mov [vid_dseg], bx
    cmp al, [vid_hown]
    je .x
    mov [vid_hown], al
    jmp vid_hswap
.x:
    ret

; vid_hswap - the live cache set and the parked page's trade places; the
; round robin's place moves to the same instrument in the new set
vid_hswap:
    mov ax, [vid_icb]
    xchg ax, [vid_kicb]
    mov [vid_icb], ax
    sub ax, [vid_kicb]
    add [vid_icp], ax
    ret
%endif


%ifndef VID_P16                     ; (VP, rrvp.asm, has its own)
; vid_pblit - a portrait's rectangle (13.5): SI -> its data in TABLES, AX =
; its first screen row, DX = its first card byte, CL = bytes a row, CH = rows,
; onto [vid_aseg]. Whole bytes, a row at a time down the banks.
vid_pblit:
    push cx
    push dx
    call vid_lineoff                ; (clobbers BX, CX, DX)
    pop dx
    pop cx
    add ax, dx
    mov di, ax
    mov bx, [vid_wrap]
    mov dx, [vid_back]
    mov es, [vid_aseg]
    mov ax, [rr_ctx + RRC_TABLES]
    push ds
    mov ds, ax
.r:
    push cx
    push di
    xor ch, ch
    rep movsb
    pop di
    pop cx
    add di, 2000h                   ; (VNEXT, its words in registers: DS is
    cmp di, bx                      ; TABLES)
    jb .k
    sub di, dx
.k:
    dec ch
    jnz .r
    pop ds
    ret

; vid_atgt - the page vid_anim draws: [vid_aseg], [vid_apg]; AL = 1 when the
; other page is live too (a lone Hercules flipping, 8.4)
vid_atgt:
 %ifdef VIDB_HERC
    cmp byte [vid_flip], 0
    je .one
    mov ax, [vid_hseg]
    mov [vid_aseg], ax
    mov al, [vid_hid]
    mov [vid_apg], al
    mov al, [vid_one]
    xor al, 1
    ret
.one:
 %endif
    mov ax, [G(RRG_VSEG)]
    mov [vid_aseg], ax
    mov byte [vid_apg], 0
    xor al, al
    ret

 %ifdef VIDB_CGA
; vid_stext - vid_text in the SMALL FONT (13.4): SI -> the new characters, BX
; -> the ones on the card (updated), DI = the first cell's top row, [vid_tn]
; cells, a CGA byte each, the combination's nibble table at [vid_ct]: only the
; cells that changed, six rows each. CF=1 = something changed.
vid_stext:
    mov cx, [vid_tn]
    mov byte [vid_tch], 0
    mov es, [vid_dseg]
.c:
    lodsb
    cmp al, [bx]
    je .same
    mov [bx], al
    mov byte [vid_tch], 1
    push cx
    push si
    push bx
    push di
    cbw                             ; DH: 0FFh an INVERSE cell (its bit 7)
    mov dh, ah
    call vid_sglyph                 ; SI -> its three bytes
    mov bx, [vid_ct]
    mov bp, 2000h                   ; (vid_text's pairs: the lower row BP
    cmp di, bp                      ; from the upper, a pair a line of 80)
    jb .gb
    mov bp, 80 - 2000h
.gb:
    mov cx, 0304h                   ; CH = pairs, CL = a nibble's shift
.g:
    lodsb                           ; two rows: the high nibble, the low
    xor al, dh
    mov ah, al
    shr al, cl
    xlat
    mov [es:di], al
    mov al, ah
    and al, 0Fh
    xlat
    mov [es:bp + di], al
    add di, 80
    dec ch
    jnz .g
    pop di
    pop bx
    pop si
    pop cx
.same:
    inc bx
    inc di
    loop .c
    cmp byte [vid_tch], 1           ; CF = something changed
    cmc
    ret
 %endif
%endif

%ifdef VID_SFONT
; vid_sglyph - AL = a character -> SI -> its small glyph (3 bytes, rows 0/1,
; 2/3, 4/5 as nibbles). Lower case as upper; anything else '?'.
vid_sglyph:
    and al, 7Fh                     ; (bit 7: the cell INVERSE, 13.4)
    cmp al, 'a'
    jb .u
    cmp al, 'z'
    ja .u
    sub al, 32
.u:
    sub al, RR_GLYPH_FIRST
    cmp al, RR_GLYPH_LAST - RR_GLYPH_FIRST
    jbe .g
    sub al, RP_PIPF - RR_GLYPH_FIRST    ; THE PIPS (13.3.2): RP_PIPF and
    cmp al, 2                           ; RP_PIPE, the font's entries 64
    jb .pp                              ; and 65 (rrpanel SFONT_PIPS)
    mov al, '?' - RR_GLYPH_FIRST - 64
.pp:
    add al, 64
.g:
    mov ah, 3
    mul ah
    mov si, [vid_ph]
    add ax, [si + RPH_SFONT]
    mov si, ax
    ret
%endif

; --- the words the fields are made of ---------------------------------------
%if RP_PIPE != RP_PIPF + 1
 %error "rrvidhud: the two pips are consecutive codes (vid_sglyph, vid_text)"
%endif
%ifdef VIDB_HERC
vid_pipg:   db RP_PIPG8             ; the pips' 8x8 glyphs: filled, empty
%endif
vid_c10:    dw 10
vid_c20:    dw 20
vid_c200:   dw 200
vid_s_none: db '-------'
vid_s_debris: db 'DEBRIS '         ; (7 cells, as vid_s_none: 13.5.1)
vid_s_pod:  db 'POD    '
vid_names:  db 'FIGHTER', 'GUNSHIP', 'RAIDER ', 'STATION'
            db 'WREN   ', 'PILGRIM', 'ATLAS  ', 'LANTERN', 'MAGPIE '
            db 'CUTTER ', 'PICKET ', 'FRIGATE'  ; (RRP_SHIP0 up, RR_ABI 58)
            db 'BIGBOX ', 'PROWLER', 'WARDEN ', 'JALOPY ', 'TALON  '
            db 'DROPVAN', 'MATTOCK', 'SKIP   ', 'JERRYCN', 'LINER  '
            db 'BULKER '                ; (11.6.2, RR_ABI 99)
%if ($ - vid_names) != (RRMDL_COUNT + RRP_NSHIP) * 7
 %error "vid_names: one 7-cell name per RRMDL_* and per ship hull"
%endif
vid_msgs:   dw vid_m0, vid_m1, vid_m2, vid_m3, vid_m4, vid_m5, vid_m6, vid_m7
            dw vid_m8, vid_m9, vid_m10
            dw vid_m11, vid_m12, vid_m13, vid_m14, vid_m15    ; (RRUN_*: 13.3.4)
            dw vid_m16
VID_MWARN   equ 16                  ; the MISSILE WARNING's line (13.3.5)
vid_m0:     db 0
vid_m1:     db 'TARGET DESTROYED', 0
vid_m2:     db 'SHIP DESTROYED', 0
vid_m3:     db 'TARGET JUMPED OUT', 0
vid_m4:     db 'CONTACT BROKEN', 0
vid_m5:     db 'HULL CRITICAL', 0
vid_m6:     db 'SHIELDS DOWN', 0
vid_m7:     db 'ENERGY LOW', 0
vid_m8:     db 'TARGET SHIELDS DOWN', 0
vid_m9:     db 'TARGET RUNNING', 0
vid_m10:    db 'CONTACT FADING', 0
vid_m11:    db 'MANTLE UP', 0       ; THE UTILITY NOTES (RR_ABI 79): RRUN_*,
vid_m12:    db 'JAMMER ON', 0       ; rrsim RRUN_TEXT
vid_m13:    db 'JAMMER OFF', 0
vid_m14:    db 'THEY TURN TO FIGHT', 0
vid_m15:    db 'THEY OUTRANGE YOU', 0
vid_m16:    db 'MSL! MISSILE ON YOU', 0     ; (13.3.5: the warning, B3)
vid_s_lock: db 'LOCK'
vid_s_gauge: db 'JMPDRWHOTHOTCHG'  ; RRGA_JMP .. RRGA_CHG (13.3.1)
vid_s_ulamp: db 'MNTJAMBRNTHSRPV'  ; RRUL_MNT .. RRUL_RPV (13.3.4)
vid_s_wmsl: db 'MSL!'
vid_s_wlck: db 'LKD!'
%ifdef VIDB_HERC                    ; THE ROUTING's cells (TS_ROUTE), and
vid_s_route: db 'SHIELD BALANCE WEAPON' ; by RRSX_ROUTE (0 BAL, 1 SHD, 2 WPN)
VID_RTLEN equ 21                    ; the routed one's first cell and count
vid_s_rseg: db 7, 7, 0, 6, 15, 6
%else
vid_s_route: db ' SHD   BAL   WPN  '
VID_RTLEN equ 18
vid_s_rseg: db 6, 6, 0, 6, 12, 6
%endif
vid_s_dash: db ' - '
vid_hcap:   db RP_HCAP               ; each class's hold, in cells (rrship)
vid_pcap:   db RP_PCAP               ; ...and with a PANNIER (19.4.1)

; =============================================================================
; THE PORTRAITS AND THE COMMS (REGULUS-SPEC 13.5). Assembled into VIDH, VIDC
; and VP; the one card-writing routine each needs, vid_pblit (whole bytes out
; of TABLES onto a page), is the build's own.
;
;   AT INIT (vid_artld): is the ART in TABLES (the door's read, rr_artld).
;   AT THE MODE SET (vid_pinit): both portraits' BASES onto the art's page
;     (page 1 is a copy of it) - with the option OFF the ART's BLANK, a dark
;     panel, in each well - the comms quiet, the clock at now.
;   WHEN THE OPTION CHANGES (vid_optap; vid_pfix, the next HUD verb): the
;     wells drawn again on every page, once: the bases, or OFF the blanks.
;   EVERY FRAME, with the option on (vid_acheck, reached through the HUD
;     verb's own table entry - vid_optap writes it, so with the option off or
;     no ART the frame runs the HUD verb there was before, 5.4): a look at the
;     packet's hull hits and deaths, the COMM serial, the fight count and the
;     clock; nothing new and nothing due - return. Otherwise vid_anim: the
;     events into each face's timers, a COMM into a line, each face's wanted
;     eyes and mouth (a frame of the eight), and the overlays that differ on
;     THIS page copied (vid_aov: one rectangle a box, at most four); the other
;     page, where there is one, next frame. The clock (vid_adue) is the next
;     moment anything changes: a blink's end, a glance, the mouth's toggle.
;
; A line is a COMM's: who answers which trigger and the lines are REGULUS.ART's
; table (tools/rrface.py COMM_MAP, apps/regulus/art/comms.txt); the pick is a
; hash of the fight's seed, the COMM serial and the code, so the same fight
; replayed with the same frames says the same lines. One speaker at a time,
; a line up VID_CLINE ticks; START, DEATH and KILL always speak and cut any
; line off; the rest not within VID_CGAP of the last line or VID_CCOOL of
; their own last, and only by their chance. The message line is vid_derive's:
; a line up patches one of its two doors (vid_dpa: over everything but a
; NOTE; vid_dpb: over the lower statuses - SHIELDS DOWN, HULL CRITICAL and
; the results keep it), so with none up it runs the bytes it always ran.
; =============================================================================
VID_TGRIM   equ 36                  ; ticks a grimace lasts (a hull hit, a missile)
VID_TTAUNT  equ 109                 ; ...the winner's pleased face
VID_TBLINK  equ 5                   ; ...a blink
VID_TGLANCE equ 22                  ; ...a glance aside
VID_TIDLE   equ 60                  ; ...between idle moves, + 0..127
VID_CLINE   equ 91                  ; a comm line is up 2.5 s
VID_CGAP    equ 146                 ; ...and the next not within 4 s of it
VID_CCOOL   equ 364                 ; ...nor a trigger's within 10 s of its last
VID_AMAX    equ 1000                ; the clock looks again at the latest
FR_NEUTRAL  equ 0                   ; the frames (tools/rrface.py FRAMES)
FR_LEFT     equ 1
FR_RIGHT    equ 2
FR_BLINK    equ 3
FR_GRIM     equ 4
FR_TALKA    equ 5
FR_TAUNT    equ 7
VID_FEVM    equ FEV_P_HULL | FEV_E_HULL | FEV_P_DEAD | FEV_E_DEAD
VID_FEV2M   equ FEV2_MSL_E | FEV2_MSL_P
%if VID_FEV2M > 0FFh
 %error "vid_acheck tests FEV2's low byte"
%endif

; vid_artld - INIT: is THE ART in TABLES (the spine's door read it there, a
; part of the package: rr_artld) - vid_artok its answer. None: no portraits
; and no comms, and nothing else different
vid_artld:
    mov byte [vid_artok], 0
    mov es, [rr_ctx + RRC_TABLES]
    cmp word [es:0], 'RR'
    jne .x
    cmp word [es:2], 'A' | (1 << 8)
    jne .x
    cmp word [es:RRF_OFF + 2], 'F' | (1 << 8)   ; ...and THE PILOT STORE (21.8,
    jne .x                          ; the door's: this adapter's)
.ok:
    mov byte [vid_artok], 1
.x:
    mov ax, [..@vid_dpa]            ; vid_derive's doors as assembled
    mov [vid_dpsv], ax
    mov ax, [..@vid_dpb]
    mov [vid_dpsv + 2], ax
    ret

; RRV_V_OPTS (5.4) - the options changed: apply them
vid_opts:
    call vid_optap
    clc
    retf

; vid_optap - RRO_NOFACE, and whether there are portraits at all: the HUD
; verb's entry in our own header is the plain verb or vid_ahud's - or, when
; the option is not what the wells show, vid_pfix: the NEXT HUD verb draws
; them and puts the frame's verb back. The HUD verb and not this one, because
; an option changes on the shell's OPTIONS page too, where there is no
; cockpit on the glass to draw a well in - a mode calls the HUD verb only
; with the cockpit up, and the mode set that puts it up draws the wells by
; the option itself (vid_pinit)
vid_optap:
    mov es, [rr_ctx + RRC_SDS]
    mov ax, VID_HUDPLAIN
    cmp byte [vid_aok], 0
    je .p
    mov bl, [es:RR_OPT_OFF + RRO_NOFACE]
    cmp bl, [vid_pfs]
    je .s
    mov ax, vid_pfix                ; IT CHANGED: the wells, at the next HUD verb
    jmp short .p
.s:
    or bl, bl
    jnz .off
    mov dx, [es:RR_DBG_OFF + RRDB_TICKS]
    mov [vid_adue], dx              ; (on: the faces looked at next frame)
    mov ax, VID_HUDANIM
    jmp short .p
.off:
    cmp byte [vid_cspk], 0          ; off with a line up: the line down
    je .p
    push ax
    mov dx, [es:RR_DBG_OFF + RRDB_TICKS]    ; (vid_derive's tick)
    call vid_cstop
    pop ax
.p:
    mov [RRH_VERBS + RRV_V_HUD * 2], ax
    ret

; vid_pfix - RRV_V_HUD, ONCE, after RRO_NOFACE changed (vid_optap): the wells
; on every page - the portraits, or OFF the blanks - then the verb the option
; asks for, in the table and run. CX, DX the verb's. Not under the debugger's
; overlay, which owns the console (its unload sets the mode afresh)
vid_pfix:
    mov es, [rr_ctx + RRC_SDS]
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_DBG
    jnz .h
    mov al, [es:RR_OPT_OFF + RRO_NOFACE]
    mov [vid_pfs], al
    push cx
    push dx
    call vid_pall
    call vid_optap
    pop dx
    pop cx
    jmp [RRH_VERBS + RRV_V_HUD * 2]
.h:
    jmp VID_HUDPLAIN

; vid_pinit - the mode set, the panel drawn on page 0: the portraits' bases
; there (and so on page 1, its copy), every face neutral on both pages
vid_pinit:
    mov byte [vid_aok], 0
    mov si, [vid_ph]
    mov ax, [si + RPH_PY0]
    mov [vid_apy], ax
    mov ax, [si + RPH_PY1]
    mov [vid_apy + 2], ax
    mov cl, [vid_pps]
    mov ax, [si + RPH_PX0]
    shr ax, cl
    mov [vid_apx], ax
    mov ax, [si + RPH_PX1]
    shr ax, cl
    mov [vid_apx + 2], ax
    cmp byte [vid_artok], 0
    je .x
    mov es, [rr_ctx + RRC_STATE]    ; THE OWN PILOT (RR_ABI 101, 21.8): a RUN's
    mov al, RRPL_VANCE              ; card (RRRN_BG; NEW RUN's, RRST_NPIL, while
    mov ah, [es:RRST_SCEN + RRSN_FLAGS] ; its NEW is pending and not a
    test ah, RRSNF_RUN              ; CONTINUE's), else VANCE
    jz .ow
    mov bl, [es:RRST_RUN + RRRN_BG]
    and ah, RRSNF_NEW | RRSNF_CONT
    cmp ah, RRSNF_NEW
    jne .bg
    mov bl, [es:RRST_NPIL]
.bg:
    cmp bl, RRPL_NCARD
    jae .ow
    add al, bl
.ow:
    xor di, di
    call vid_psel
    mov bx, [es:RRA_VOICE]          ; (ES = TABLES) the COMPUTER's voice
    mov ax, [es:bx + RRA_VCOMP]
    mov [vid_vdir + 4], ax
    mov es, [rr_ctx + RRC_STATE]    ; THE TARGET'S PILOT (RR_ABI 43, 13.5.2):
    xor ax, ax                      ; NOBODY while a flight is asked for and not
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_NEW | RRSNF_LOAD ; set up -
    jnz .tp                         ; SCENE is the last flight's (12.8.1)
    mov es, [rr_ctx + RRC_SCENE]
    mov al, [es:RRSX + RRSX_TPILOT]
.tp:
    mov [vid_ptg], al
    call vid_ptsel
    mov es, [rr_ctx + RRC_SDS]      ; the portraits, or with them OFF the
    mov al, [es:RR_OPT_OFF + RRO_NOFACE] ; blank wells
    mov [vid_pfs], al
    mov ax, [G(RRG_VSEG)]           ; page 0, the art's
    call vid_pall.pg
    mov byte [vid_aok], 1
    call vid_cinit
.x:
    jmp vid_optap

; vid_pall - the wells on EVERY page as [vid_pfs] says (RRO_NOFACE changed,
; vid_pfix): each side's BASE - or OFF the ART's BLANK, a dark panel
; (RRA_BLANK, a base's bytes) - and every page's shown overlays the bases'
; own, so the faces turned on again draw what differs. .pg: AX = one page's
; segment (vid_pinit: the art's page)
vid_pall:
    mov ax, [G(RRG_VSEG)]
%ifndef VIDB_CGA
    call .pg
    mov ax, [vid_seg1]
    cmp ax, [G(RRG_VSEG)]
    je vid_pall.r                   ; (one page)
%endif
.pg:
    mov [vid_aseg], ax
    xor di, di
.s:
    mov es, [rr_ctx + RRC_TABLES]
    mov bx, [vid_ast + di]
    mov ax, [es:bx + RRFA_FR]       ; the neutral frame's eyes and mouth:
    mov [vid_pw + di], ax           ; the base's own
    mov [vid_psh + di], ax
    mov [vid_psh + 4 + di], ax
    mov si, [es:bx + RRFA_BASE]
    cmp byte [vid_pfs], 0
    je .b
    mov si, [es:RRA_BLANK + VID_ADP * 2]
.b:
    mov cx, [es:bx + RRFA_NB]       ; CL = bytes a row, CH = rows
    mov ax, [vid_apy + di]
    mov dx, [vid_apx + di]
    push di
    call vid_pblit
    pop di
    inc di
    inc di
    cmp di, 4
    jb .s
.r:
    ret

; vid_cinit - the comms quiet and every timer spent, the clock at now
vid_cinit:
    cmp byte [vid_cspk], 0
    je .q
    mov byte [vid_cspk], 0
    call vid_dunpatch
.q:
    mov es, [rr_ctx + RRC_SDS]
    mov dx, [es:RR_DBG_OFF + RRDB_TICKS]
    mov [vid_adue], dx
    mov [vid_atk], dx
    mov ax, dx
    or al, 1
    mov [vid_arng], ax              ; (the cosmetic generator: never 0)
    mov [vid_agr], dx
    mov [vid_agr + 2], dx
    mov [vid_atn], dx
    mov [vid_atn + 2], dx
    mov [vid_ablk], dx
    mov [vid_ablk + 2], dx
    mov ax, dx
    add ax, 40
    mov [vid_anx], ax
    add ax, 37
    mov [vid_anx + 2], ax
    mov ax, dx
    sub ax, VID_CGAP
    mov [vid_clast], ax
    mov ax, dx
    sub ax, VID_CCOOL
    push ds
    pop es
    mov di, vid_ccd
    mov cx, RRA_NCOMM
    rep stosw
    mov es, [rr_ctx + RRC_SCENE]
    mov al, [es:RRSX + RRSX_COMMN]
    mov [vid_ccn], al
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_FIGHTS]
    mov [vid_cfn], ax
    ret

; vid_acheck - every frame, the option on: CX, DX (the verb's) kept
vid_acheck:
    push cx
    push dx
    mov es, [rr_ctx + RRC_SCENE]
    test word [es:RRSX + RRSX_FEV], VID_FEVM
    jnz .go
    test byte [es:RRSX + RRSX_FEV2], VID_FEV2M
    jnz .go
    mov al, [es:RRSX + RRSX_COMMN]
    cmp al, [vid_ccn]
    jne .go
    mov es, [rr_ctx + RRC_STATE]
    mov ax, [es:RRST_FIGHTS]
    cmp ax, [vid_cfn]
    jne .go
    cmp dx, [vid_adue]
    js .x
.go:
    call vid_anim
.x:
    pop dx
    pop cx
    ret

; vid_anim - DX = the tick counter: the events, the comms, the faces
vid_anim:
    mov [vid_atk], dx
    mov es, [rr_ctx + RRC_SCENE]
    mov ax, [es:RRSX + RRSX_FEV]
    mov bl, [es:RRSX + RRSX_FEV2]
    mov cx, dx
    add cx, VID_TGRIM
    test ax, FEV_P_HULL             ; hit hard: a grimace
    jnz .g0
    test bl, FEV2_MSL_P
    jz .g1
.g0:
    mov [vid_agr], cx
.g1:
    test ax, FEV_E_HULL
    jnz .g2
    test bl, FEV2_MSL_E
    jz .g3
.g2:
    mov [vid_agr + 2], cx
.g3:
    mov cx, dx                      ; a kill: the winner pleased
    add cx, VID_TTAUNT
    test ax, FEV_E_DEAD
    jz .k0
    mov [vid_atn], cx
.k0:
    test ax, FEV_P_DEAD
    jz .k1
    mov [vid_atn + 2], cx
.k1:
    cmp byte [vid_fdue], 0          ; (a follower's frame: the message line
    jne .nf                         ; moves before the next LEADER, 13.3)
    cmp byte [vid_cspk], 0          ; the line's end
    je .nl
    mov ax, dx
    sub ax, [vid_cend]
    js .nl
    call vid_cstop
.nl:
    mov es, [rr_ctx + RRC_SCENE]    ; a new COMM
    mov al, [es:RRSX + RRSX_COMMN]
    cmp al, [vid_ccn]
    je .nc
    mov [vid_ccn], al
    mov al, [es:RRSX + RRSX_COMM]   ; (0 is NONE YET - a setup's serial
    or al, al                       ; reset, never a COMM: it spoke a START
    jz .nc                          ; at a run after a Skirmish, 12.8.1)
    call vid_comm
.nc:
    mov es, [rr_ctx + RRC_STATE]    ; a new fight: its START. RRST_FIGHTS
    mov ax, [es:RRST_FIGHTS]        ; counts SPAWNS (RR_ABI 43, 12.8.1), so an
    cmp ax, [vid_cfn]               ; enemy is there whenever it moves
    je .nf
    mov [vid_cfn], ax
    xor al, al
    call vid_comm
.nf:
    mov ax, dx                      ; the clock: the latest it looks again,
    add ax, VID_AMAX                ; and each face brings it nearer
    mov [vid_adue], ax
    cmp byte [vid_cspk], 0
    je .nt
    mov ax, [vid_cend]
    call vid_amin
.nt:
    xor bx, bx
    call vid_aface
    mov bx, 1
    call vid_aface
    jmp vid_adraw

; vid_amin - AX = a tick: the clock is there when it is the nearest one to
; come. DX = now. Clobbers AX, CX.
vid_amin:
    sub ax, dx
    jle .x
    mov cx, [vid_adue]
    sub cx, dx
    cmp ax, cx
    jae .x
    add ax, dx
    mov [vid_adue], ax
.x:
    ret

; VACT word, frame, label - the timer (a tick) still running: AL = the frame,
; the clock at its end, to the label
%macro VACT 3
    mov ax, %1
    sub ax, dx
    jle %%no
    add ax, dx
    call vid_amin
    mov al, %2
    jmp %3
%%no:
%endmacro

; vid_aface - BX = a side (0 own, 1 the target's), DX = now: its idle moves,
; and the overlays it wants (vid_pw)
vid_aface:
    mov si, bx
    shl si, 1
    mov ax, dx                      ; an idle move due: a blink (one in two),
    sub ax, [vid_anx + si]          ; or a glance to a side
    js .ni
    call vid_rng
    mov cx, ax
    and al, 3
    mov ah, FR_BLINK
    mov di, VID_TBLINK
    cmp al, 2
    jb .e
    mov ah, FR_LEFT
    je .gl
    mov ah, FR_RIGHT
.gl:
    mov di, VID_TGLANCE
.e:
    mov [vid_aeye + bx], ah
    add di, dx
    mov [vid_ablk + si], di
    mov al, ch
    and ax, 127
    add ax, VID_TIDLE
    add ax, dx
    mov [vid_anx + si], ax
.ni:
    mov ax, [vid_anx + si]
    call vid_amin
    VACT [vid_agr + si], FR_GRIM, .eye      ; the eyes: a grimace, the pleased
    VACT [vid_atn + si], FR_TAUNT, .eye     ; face, an idle move, or neutral
    mov ax, [vid_ablk + si]
    sub ax, dx
    jle .en
    add ax, dx
    call vid_amin
    mov al, [vid_aeye + bx]
    jmp short .eye
.en:
    mov al, FR_NEUTRAL
.eye:
    mov [vid_tfe], al
    mov al, [vid_cspk]              ; the mouth: talking (1 own, 2 the target),
    dec al                          ; a grimace, the pleased face, or neutral
    cmp al, bl
    jne .nt
    mov ax, dx                      ; two frames, 8 ticks each (2.3 Hz)
    or ax, 7
    inc ax
    call vid_amin
    mov al, dl
    mov cl, 3
    shr al, cl
    and al, 1
    add al, FR_TALKA
    jmp short .mo
.nt:
    VACT [vid_agr + si], FR_GRIM, .mo
    VACT [vid_atn + si], FR_TAUNT, .mo
    mov al, FR_NEUTRAL
.mo:
    mov [vid_tfm], al
    mov es, [rr_ctx + RRC_TABLES]   ; the frames as overlays
    mov di, [vid_ast + si]
    mov al, [vid_tfe]
    xor ah, ah
    shl ax, 1
    add di, ax
    mov al, [es:di + RRFA_FR]
    mov [vid_pw + si], al
    mov di, [vid_ast + si]
    mov al, [vid_tfm]
    xor ah, ah
    shl ax, 1
    add di, ax
    mov al, [es:di + RRFA_FR + 1]
    mov [vid_pw + si + 1], al
    ret

; vid_adraw - the overlays this page lacks; the other page's next frame
vid_adraw:
    mov es, [rr_ctx + RRC_SDS]      ; (the debugger's overlay owns the
    test byte [es:RR_DBG_OFF + RRDB_FLAGS], RRDF_DBG ; console: its unload
    jnz .x                          ; sets the mode afresh)
    call vid_atgt                   ; AL = 1: two pages live
    mov [vid_a2], al
    mov bl, [vid_apg]
    xor bh, bh
    shl bx, 1
    shl bx, 1                       ; BX = the page's shown overlays
    xor si, si
.l:
    mov al, [vid_pw + si]
    cmp al, [vid_psh + bx + si]
    je .n
    mov [vid_psh + bx + si], al
    push bx
    push si
    call vid_aov
    pop si
    pop bx
.n:
    inc si
    cmp si, 4
    jb .l
    cmp byte [vid_a2], 0
    je .x
    xor bx, 4                       ; the other page: next frame
    mov ax, [vid_pw]
    cmp ax, [vid_psh + bx]
    jne .p
    mov ax, [vid_pw + 2]
    cmp ax, [vid_psh + bx + 2]
    je .x
.p:
    mov [vid_adue], dx
.x:
    ret

; vid_aov - AL = an overlay, SI = side x 2 + box: it onto [vid_aseg]
vid_aov:
    push dx
    mov di, si
    and di, 2
    mov es, [rr_ctx + RRC_TABLES]
    mov bx, [vid_ast + di]
    mov ah, RRFO_SIZE
    mul ah
    add bx, ax
    mov al, [es:bx + RRFA_OV + 1]   ; its row...
    xor ah, ah
    add ax, [vid_apy + di]
    mov dl, [es:bx + RRFA_OV]       ; ...its byte...
    xor dh, dh
    add dx, [vid_apx + di]
    mov cx, [es:bx + RRFA_OV + 2]   ; ...its bytes and rows, its data
    mov si, [es:bx + RRFA_OV + 4]
    call vid_pblit
    pop dx
    ret

; vid_rng - AX = the next COSMETIC word (xorshift16 7, 9, 8; never the
; simulation's). Keeps the rest.
vid_rng:
    push cx
    push dx
    mov ax, [vid_arng]
    mov dx, ax
    mov cl, 7
    shl dx, cl
    xor ax, dx
    mov dx, ax
    mov cl, 9
    shr dx, cl
    xor ax, dx
    mov dx, ax
    mov cl, 8
    shl dx, cl
    xor ax, dx
    mov [vid_arng], ax
    pop dx
    pop cx
    ret

; vid_comm - AL = a COMM (0 a fight's START, 1.. RRCM_*), DX = now: perhaps
; a line. Keeps DX.
vid_comm:
    cmp al, RRA_NCOMM
    jae .x
    mov [vid_ccode], al
    cmp al, RRCM_KILL + 1           ; START, DEATH, KILL: always, over anything
    jb .pri
    cmp byte [vid_cspk], 0          ; one speaker at a time
    jne .x
    mov ax, dx
    sub ax, [vid_clast]
    cmp ax, VID_CGAP
    jb .x
    mov bl, [vid_ccode]
    xor bh, bh
    shl bx, 1
    mov ax, dx
    sub ax, [vid_ccd + bx]
    cmp ax, VID_CCOOL
    jb .x
.pri:
    mov es, [rr_ctx + RRC_STATE]    ; the fight's hash: its seed, the serial,
    mov ax, [es:RRST_SCEN + RRSN_SEED]  ; the code
    mov bl, [vid_ccn]
    mov bh, [vid_ccode]
    add ax, bx
    push dx
    mov cx, 25173
    mul cx
    pop dx
    add ax, 13849
    xor al, ah
    mov [vid_ch], ax
    mov es, [rr_ctx + RRC_TABLES]   ; the code's candidates: one by the hash,
    mov bl, [vid_ccode]             ; then its chance
    xor bh, bh
    shl bx, 1
    mov si, [es:RRA_COMM]
    mov si, [es:si + bx]
    mov cl, [es:si]
    or cl, cl
    jz .x
    mov al, [vid_ch + 1]
    xor ah, ah
    div cl
    mov al, ah
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add si, ax
    inc si
    mov al, [es:si + 1]
    or al, al
    jz .go
    cmp [vid_ch], al
    jae .x
.go:
    mov al, [es:si]                 ; the speaker: 1 own, 2 the target's, 3 the
    inc ax                          ; ship's computer
    mov [vid_tspk], al
    mov bl, al                      ; its pool: the candidate's trigger CELL in
    xor bh, bh                      ; the speaker's VOICE - the pilot in that
    shl bx, 1                       ; well's (vid_psel; 21.8) - then a line by
    mov bx, [vid_vdir - 2 + bx]     ; the hash, not the pool's last one again
    cmp al, 2                       ; THE TARGET'S: the packet's pilot, live -
    jne .v                          ; the faces' check runs before the HUD pass
    mov es, [rr_ctx + RRC_SCENE]    ; that moves the well (vid_ptgt), and an
    mov al, [es:RRSX + RRSX_TPILOT] ; arrival's START is spoken in that frame
    call vid_pvoice
    xchg ax, bx
.v:
    add bx, [es:si + 2]
    mov bx, [es:bx]
    mov cl, [es:bx]
    or cl, cl
    jz .x
    mov al, [vid_ch]
    shr al, 1
    shr al, 1
    xor ah, ah
    div cl
    mov al, ah
    cmp bx, [vid_clp]
    jne .w
    cmp al, [vid_cli]
    jne .w
    inc ax
    cmp al, cl
    jb .w
    xor al, al
.w:
    mov [vid_clp], bx
    mov [vid_cli], al
    lea si, [bx + 1]
    mov cl, al
.wl:
    or cl, cl
    jz .cp
    mov al, [es:si]
    xor ah, ah
    inc ax
    add si, ax
    dec cl
    jmp short .wl
.cp:
    mov cl, [es:si]                 ; the line, ours
    xor ch, ch
    inc si
    mov di, vid_ctxt
    push ds
    push es
    pop ds
    pop es
    rep movsb
    xor al, al
    stosb
    push ds
    push es
    pop ds
    pop es
    mov al, [vid_tspk]              ; up
    mov [vid_cspk], al
    mov ax, dx
    add ax, VID_CLINE
    mov [vid_cend], ax
    mov [vid_clast], dx
    mov bl, [vid_ccode]
    xor bh, bh
    shl bx, 1
    mov [vid_ccd + bx], dx
    inc byte [vid_cser]
    call vid_dunpatch               ; the message line's door: a priority
    cmp byte [vid_ccode], RRCM_KILL + 1 ; line's over everything, the rest's
    jae .o                          ; over the lower statuses
    mov word [..@vid_dpa], 0EBh | ((vid_dcm - (..@vid_dpa + 2)) << 8)
.o:
    mov word [..@vid_dpb], 0EBh | ((vid_dcm - (..@vid_dpb + 2)) << 8)
    call vid_redo
.x:
    ret

; vid_cstop - the line down: the doors as assembled, the message derived again
vid_cstop:
    mov byte [vid_cspk], 0
    call vid_dunpatch
vid_redo:
    push dx
    call vid_derive
    pop dx
    mov byte [vid_clean], 0
    ret
; vid_rest - EXIT: every site this module patches in its own code, back as
; assembled. The video module is RESIDENT (REGULUS-SPEC 7.4, RR_ABI 34): its
; next INIT takes the image this EXIT leaves, and INIT saves the message
; line's doors (vid_artld) from it - a door left patched would be saved as
; the door. The hit lamp's JNE and the first pass's CALL are put back too.
%ifndef VIDB_CGA                    ; (VIDC's vid_text takes a glyph's rows
    RR_GLYPH8 vid_glyph             ; itself; rr_glyph8: one glyph out of TABLES)
%endif
vid_rest:
    cmp byte [vid_cspk], 0
    je .d
    call vid_dunpatch
.d:
    mov byte [..@vid_hj], 75h
    mov word [..@vid_cdv + 1], vid_derive - (..@vid_cdv + 3)
    ret
vid_dunpatch:
    mov ax, [vid_dpsv]
    mov [..@vid_dpa], ax
    mov ax, [vid_dpsv + 2]
    mov [..@vid_dpb], ax
    ret
%if (vid_dcm - (..@vid_dpa + 2)) > 127 || (vid_dcm - (..@vid_dpb + 2)) > 127 || vid_dcm < ..@vid_dpb
 %error "vid_derive's doors jump short to vid_dcm"
%endif

