; =============================================================================
; os8088 - apps/regulus/rrnav.asm - REGULUS RUN's NAV module (slot M2)
;
; THE SYSTEM: Subspace Navigation, the jump and interception (docs/REGULUS-
; SPEC.md 17; docs/plans/REGULUS-NAV-PLAN.md). Wave N4 (and N5's
; interception): this module EQUALS tools/rrnav.py's nav_tick, tick for tick
; - the order of the steps is that function's docstring, and every number is
; rrnav.py's (`rrnav.py emit` -> build/rrgen/rrnav.inc, with the tables and
; the packed system data).
;
;   INIT    the system record (KESTREL, out of the pack in this image) to
;           RRST_SYS and the NAV block (rrnav.nav_init: the area built whole)
;           - unless RRDF_RESUME finds a valid record and block: they stand
;   TICK    nav_tick: keys, timers, a hit, contact, the first tick's turn,
;           the mode's step (AREA: N, J's engage or refusal, the offer;
;           SPOOL: the autopilot through RRSV_SETINP, the departure; JUMP:
;           the ease, an abort, the arrival, the decision points and their
;           draws; DROP: the area built a step a tick), then the selection
;   FRAME   SYSTEM: the area's backdrop into a packet FLT left without one,
;           the marker list (RRSNX, RRSF_NAVX); JUMP: the whole packet;
;           the message line (RRSI_NOTE); MAP, DOCK, PANEL: the stub's keys
;
; Register use inside: DS = STATE throughout the tick and the frame (the
; blocks, the record and NAV's derived scratch RRST_NPRIV all lie there), ES
; = this module's own segment for its tables (NP_OWN keeps it), or SCENE
; while a packet is written. The five rules (REGULUS-SPEC 3): no kernel
; call, no call to another module, nothing through CS, no banked segment.
; =============================================================================
    cpu 8086
%include "rrabi.inc"
%include "rrsimeq.inc"

NV_VER      equ 0x0400          ; INFO's answer: Wave N4

; NV_MKLINES 1: the markers ALSO as packet lines (R3D draws no marker
; primitive until Wave N3): PROVISIONAL, so the squares are on the glass now
%ifndef NV_MKLINES
%define NV_MKLINES 1
%endif

; --- STATE ------------------------------------------------------------------
NV          equ RRST_NAV        ; the NAV block (rrnav NAV_BLOCK)
SY          equ RRST_SYS        ; the system record (rrnav system_bytes)
SYP         equ SY + 16         ; its POIs, 16 bytes each
NP          equ RRST_NPRIV      ; NAV's DERIVED scratch: outside every CRC
NP_TAG      equ NP + 0          ; dw 'NP': the direction tables are for NP_P
NP_P        equ NP + 2          ; 3 dw
NP_BTAG     equ NP + 8          ; dw 'AB': an area build is running for NP_BP
NP_BP       equ NP_P            ; 3 dw (the tables' P: TAG and BTAG never both)
NP_PD       equ NP + 10         ; 3 dw: the candidate being placed, as nudged
NP_PN       equ NP + 21         ; db its passes left; 0: none being placed
NP_BSTG     equ NP + 16         ; db the next POI to sky; 0FEh placing; 0FFh done
NP_BPIN     equ NP + 17         ; db the pinned (and near) POI, 0FFh none
NP_NC       equ NP + 18         ; db candidates
NP_CI       equ NP + 19         ; db the next to place
NP_NK       equ NP + 20         ; db kept
NP_OWN      equ NP + 22         ; dw this module's segment (the verb's DS)
NP_CAND     equ NP + 24         ; 16 db: the candidates, sorted
NP_KEPT     equ NP + 40         ; 4 x 10: the items as they are placed
NP_TRUE     equ NP + 80         ; 16 x 10: each POI's TRUE sky: d, L, t
NP_DISP     equ NP + 240        ; 16 x 6: its DISPLAYED direction
NP_HAS      equ NP + 336        ; 16 db: 1 it has a direction (0: HERE)
NP_TD       equ NP + 352        ; 16 dw: a candidate's drawn tangent; the key
NP_V        equ NP + 384        ; scratch vectors, 3 dw each
NP_U        equ NP + 390
NP_D        equ NP + 396
NP_R        equ NP + 402
NP_JRR      equ NP + 408        ; db the jump sky's round robin
NP_PAR      equ NP + 409        ; db the tick's parity (the destination's turn)
NP_FPREV    equ NP + 410        ; dw the ease at the last jump packet (MOVE)
NP_RF       equ NP + 412        ; db a refusal for the frame to say (RF_*)
NP_EVT      equ NP + 413        ; db 1: INTERCEPTED for the frame to say
NP_NSER     equ NP + 414        ; db NAV's note serial (80h..FFh)
NP_NKEY     equ NP + 416        ; dw what the note shows (0: none)
NP_NT0      equ NP + 418        ; dw the tick a timed note began
NP_TXT      equ NP + 420        ; 20 bytes: the note being made
NP_W1       equ NP + 440        ; scratch words
NP_W2       equ NP + 442
NP_W3       equ NP + 444
NP_W4       equ NP + 446
NP_OUT      equ NP + 448        ; dw the word out
NP_ROSE     equ NP + 450        ; db the keys that rose
NP_EFF0     equ NP + 451        ; db the overlay in effect at the tick's start
NP_AP       equ NP + 452        ; dw the autopilot's bits, 0FFFFh none
NP_FX16     equ NP + 454        ; dw x 2: R3D's projection (rrgeom.inc)
NP_FY16     equ NP + 456
NP_VW       equ NP + 458        ; dw the view
NP_VH       equ NP + 460
NP_NM       equ NP + 462        ; db markers made
NP_MK       equ NP + 464        ; 6 x 8: the marker list (RRSNM_* layout)
%if NP_MK + 48 > NP + RRNP_MAX
 %error "rrnav: NAV's derived scratch outgrew RRST_NPRIV"
%endif

; the NAV block's flags (rrnav.py NVF_*; rrnav.inc checks each against it)
NVF_OVERLAY equ 1               ; the overlay
NVF_CONTACT equ 2               ; an enemy in contact
NVF_OFFER   equ 4               ; an interaction on offer
NVF_LONG    equ 8               ; the spool is the long one (an escape)
NVF_START   equ 16              ; the flight's first tick
NVF_TAB     equ 32              ; Tab's latch

NV_NOTET    equ 110             ; ticks a refusal's or an event's note stays: 3 s

%define G(x) (rr_ctx + RRC_GEOM + (x))
%macro OWNES 0                  ; ES = this module (its tables), DS = STATE
    mov es, [NP_OWN]
%endmacro

    RR_MODULE RRM_NAV, RRS_M2
        RR_VERB nv_init         ; 0 INIT
        RR_VERB nv_exit         ; 1 EXIT
        RR_VERB nv_info         ; 2 INFO
        RR_VERB nv_test         ; 3 SELFTEST (nothing to test: CF = 0)
        RR_VERB nv_tick         ; 4 RRV_M_TICK
        RR_VERB nv_frame        ; 5 RRV_M_FRAME
    RR_VERBS_END

nv_info:
    mov ax, NV_VER
    clc
    retf
nv_exit:                        ; (no panel stands past the bracket)
    mov es, [rr_ctx + RRC_SCENE]
    xor al, al
    mov [es:RRSI + RRSI_CONS], al
    mov [es:RRSP + RRSP_SERIAL], al
    clc
    retf

; nv_enter - at a verb's start (DS = ours): ES = ours, DS = STATE, NP_OWN set
nv_enter:
    push ds
    pop es
    mov ds, [es:rr_ctx + RRC_STATE]
    mov [NP_OWN], es
    ret

; =============================================================================
; INIT
; =============================================================================
nv_test:
    clc
    retf
nv_init:
    mov bx, 'NV'
    RR_SVC RRSV_TRACE
    push ds                     ; the 8x8 glyphs for the screens (N6)
    pop es
    mov di, nv_gly
    RR_SVC RRSV_GLYPHS
    mov es, [rr_ctx + RRC_SCENE]
    xor al, al
    mov [es:RRSI + RRSI_CONS], al
    mov [es:RRSP + RRSP_SERIAL], al
    mov [es:RRSP + RRSP_STING], al
    mov byte [nv_lhere], 0FEh   ; (where the flight starts: a hail too)
    mov byte [nv_pdis], 0FFh
    mov byte [nv_pdws], 0FFh
    mov byte [nv_lmode], 0FFh
    mov es, [rr_ctx + RRC_SDS]
    mov al, [es:RR_DBG_OFF + RRDB_FLAGS]
    and al, RRDF_RESUME
    mov [nv_rep + NVR_RESUME], al
    mov byte [nv_rep + NVR_INIT], 1
    call nv_enter
    or al, al
    jz .fresh
    cmp word [SY], 'RS'         ; A RETURN DOOR: a valid record and its
    jne .fresh                  ; block stand, and so does the derived
    jmp short .x                ; scratch (STATE outlives the bracket)
.fresh:
    call nv_reinit
.x:
    clc
    retf

; nv_reinit - the record out of the pack, and rrnav.nav_init's block (the
; area built whole at the first CL_LOCAL POI). DS = STATE, ES = ours
nv_reinit:
    push ds                     ; the pack's first record (KESTREL) -> RRST_SYS
    push es
    push es
    push ds
    pop es
    pop ds
    mov si, nv_pack + 16 + 16   ; (head, one directory entry)
    mov di, SY
    mov cx, RRSY_MAX / 2
    cld
    rep movsw
    pop es
    pop ds
    mov di, NV                  ; the block zeroed
    push es
    push ds
    pop es
    xor ax, ax
    mov cx, NVB_SIZE / 2
    rep stosw
    pop es
    mov word [NP_TAG], 0
    mov word [NP_BTAG], 0
    mov byte [NP_RF], 0
    mov byte [NP_EVT], 0
    mov byte [NV + NVB_FLAGS], NVF_START
    mov byte [NV + NVB_KEYS], NV_KEYS
    mov al, 0FFh
    mov [NV + NVB_SEL], al
    mov [NV + NVB_DEST], al
    mov [NV + NVB_TBEST], al
    mov cl, [SY + 3]            ; here = the first CL_LOCAL POI
    xor ch, ch
    xor bx, bx
.h:
    call nv_poi                 ; SI -> POI BX
    mov al, [si + 5]
    call nv_class
    jnz .hl
    inc bx
    loop .h
    xor bx, bx
.hl:
    call nv_poi
    mov [NV + NVB_HERE], bl
    mov ax, [si]                ; P = P0 = Ps = its place
    mov [NV + NVB_P], ax
    mov [NV + NVB_P0], ax
    mov [NV + NVB_PS], ax
    mov ax, [si + 2]
    mov [NV + NVB_P + 2], ax
    mov [NV + NVB_P0 + 2], ax
    mov [NV + NVB_PS + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    mov [NV + NVB_P + 4], ax
    mov [NV + NVB_P0 + 4], ax
    mov [NV + NVB_PS + 4], ax
    mov al, 0FFh                ; (a local POI: nothing pinned)
    call nv_bstart
    call nv_bfinish
    ret

; nv_poi - BX = a POI index -> SI -> its record (STATE). Keeps all but SI
nv_poi:
    push cx
    mov si, bx
    mov cl, 4
    shl si, cl
    add si, SYP
    pop cx
    ret

; nv_class - AL = a kind -> ZF=1 when it is a BODY (CL_BODY). ES = ours.
; Keeps all but the flags
nv_class:
    push bx
    mov bl, al
    xor bh, bh
    cmp byte [es:nv_kclass + bx], NV_CL_BODY
    pop bx
    ret

; =============================================================================
; THE ARITHMETIC (rrnav.py's integer helpers). DS = STATE
; =============================================================================

; nv_isqrt - DX:AX = n (u32) -> AX = floor(sqrt(n)). Clobbers BX CX DX SI DI
nv_isqrt:
    xor bx, bx                  ; the root
    xor si, si                  ; the remainder, SI:DI
    xor di, di
    mov cx, 16
.l:
    shl ax, 1                   ; two bits of n into the remainder
    rcl dx, 1
    rcl di, 1
    rcl si, 1
    shl ax, 1
    rcl dx, 1
    rcl di, 1
    rcl si, 1
    push cx
    push ax
    mov ax, bx                  ; t = 4 root + 1: CX:AX
    mov cx, bx
    shl ax, 1
    shl ax, 1
    or al, 1
    rol cx, 1
    rol cx, 1
    and cx, 3
    shl bx, 1
    cmp si, cx
    jb .no
    ja .yes
    cmp di, ax
    jb .no
.yes:
    sub di, ax
    sbb si, cx
    or bl, 1
.no:
    pop ax
    pop cx
    loop .l
    mov ax, bx
    ret

; nv_sdiv - DX:AX (s32) / BX (u16, not 0) -> AX, truncated toward zero (the
; caller knows the quotient fits). Clobbers DX
nv_sdiv:
    or dx, dx
    jns .p
    neg dx
    neg ax
    sbb dx, 0
    div bx
    neg ax
    ret
.p:
    div bx
    ret

; nv_sq3 - SI -> 3 dw -> DX:AX = the sum of their squares (u32). Clobbers
; BX CX
nv_sq3:
    mov ax, [si]
    imul ax
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul ax
    add bx, ax
    adc cx, dx
    mov ax, [si + 4]
    imul ax
    add ax, bx
    adc dx, cx
    ret

; nv_dot - SI, DI -> 3 dw each -> AX = (a . b) >> 14 (dot14). Clobbers BX
; CX DX
nv_dot:
    mov ax, [si]
    imul word [di]
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [di + 2]
    add bx, ax
    adc cx, dx
    mov ax, [si + 4]
    imul word [di + 4]
    add ax, bx
    adc dx, cx
nv_sar14:                       ; DX:AX >> 14 (floor) -> AX
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov ax, dx
    ret

; nv_wcol - SI -> a world direction, BX = FS_WX + 2 c -> AX = its component c
; in the player's frame, (sum d[a] W[a][c]) >> 14 (to_player; c = 2 is
; view_z). Clobbers CX DX DI
nv_wcol:
    mov ax, [si]
    imul word [bx]
    mov di, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [bx + 6]
    add di, ax
    adc cx, dx
    mov ax, [si + 4]
    imul word [bx + 12]
    add ax, di
    adc dx, cx
    jmp short nv_sar14

; nv_unit - SI -> 3 dw, made a unit vector s2.14 in place (unit14). CF=1:
; zero (left as it is). Clobbers AX BX CX DX DI
nv_unit:
    push si
    call nv_sq3
    call nv_isqrt               ; (SI and DI are its scratch)
    pop si
    or ax, ax
    jnz .go
    stc
    ret
.go:
    mov bx, ax
    mov di, si
    call .one
    inc di
    inc di
    call .one
    inc di
    inc di
    call .one
    clc
    ret
.one:
    mov ax, [di]
    mov cx, 16384
    imul cx
    call nv_sdiv
    mov [di], ax
    ret

; nv_cross - SI = a, DI = b, BX -> out: (a x b) >> 14 (cross14). The out
; may not be a or b. Clobbers AX CX DX
%macro NV_CR 3                  ; out[%1] = (a[%2] b[%3] - a[%3] b[%2]) >> 14
    mov ax, [si + 2 * %2]
    imul word [di + 2 * %3]
    push dx
    push ax
    mov ax, [si + 2 * %3]
    imul word [di + 2 * %2]
    pop cx
    sub cx, ax
    mov ax, cx
    pop cx
    sbb cx, dx
    mov dx, cx
    shl ax, 1
    rcl dx, 1
    shl ax, 1
    rcl dx, 1
    mov [bx + 2 * %1], dx
%endmacro
nv_cross:
    NV_CR 0, 1, 2
    NV_CR 1, 2, 0
    NV_CR 2, 0, 1
    ret

; nv_cos - AX = an angle 0..512 in 1/1024 turn -> AX = cos10, s2.14. ES =
; ours. Clobbers BX
nv_cos:
    cmp ax, 256
    ja .h
    mov bx, ax
    shl bx, 1
    mov ax, [es:nv_cosq + bx]
    ret
.h:
    mov bx, 512
    sub bx, ax
    shl bx, 1
    mov ax, [es:nv_cosq + bx]
    neg ax
    ret
; nv_sin - sin10 of AX (0..512). Clobbers BX
nv_sin:
    cmp ax, 256
    ja .h
    neg ax
    add ax, 256
    jmp short nv_cos
.h:
    sub ax, 256
    jmp short nv_cos

; nv_atn - AX = a tangent 4.12 -> AX = atan10, rounded up. ES = ours.
; Clobbers BX, CX
nv_atn:
    cmp ax, 4095
    jbe .t
    mov ax, 4095
.t:
    mov cl, 6
    shr ax, cl
    mov bx, ax
    mov al, [es:nv_atan + bx]
    xor ah, ah
    ret

; =============================================================================
; THE SKY (17.3): body_sky, disp_tan
; =============================================================================

; nv_sky - BX = a POI: its TRUE sky from the block's P into NP_TRUE + 10 BX
; (d, L, t) and NP_HAS + BX (0: it is HERE, L = 0). Clobbers all but BX, BP
nv_sky:
    push bx
    call nv_poi
    mov ax, [si]
    sub ax, [NV + NVB_P]
    mov [NP_V], ax
    mov ax, [si + 2]
    sub ax, [NV + NVB_P + 2]
    mov [NP_V + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    sub ax, [NV + NVB_P + 4]
    mov [NP_V + 4], ax
    mov ax, [si + 6]            ; the radius, for t
    mov [NP_W1], ax
    mov si, NP_V
    call nv_sq3
    call nv_isqrt
    pop bx
    push bx
    mov di, bx                  ; DI -> the entry: 10 BX
    shl di, 1
    mov cx, di
    shl di, 1
    shl di, 1
    add di, cx
    add di, NP_TRUE
    cmp ax, NV_L_HERE
    jae .on
    mov byte [NP_HAS + bx], 0
    mov word [di + 6], 0
    pop bx
    stc
    ret
.on:
    mov byte [NP_HAS + bx], 1
    mov [di + 6], ax
    mov bx, ax                  ; d = trunc((v << 14) / L)
%assign nv_k 0
%rep 3
    mov ax, [NP_V + nv_k]
    mov cx, 16384
    imul cx
    call nv_sdiv
    mov [di + nv_k], ax
%assign nv_k nv_k + 2
%endrep
    mov ax, [NP_W1]             ; t = 0FFFFh when (r << 12) >> 16 >= L, else
    mov cx, 4096                ; trunc((r << 12) / L)
    mul cx
    cmp dx, bx
    mov ax, 0FFFFh
    jae .t
    mov ax, [NP_W1]
    mul cx
    div bx
.t:
    mov [di + 8], ax
    pop bx
    clc
    ret

; nv_dtan - AL = a kind, BX = t_true, AH = 1 near -> AX = the tangent it is
; DRAWN at (disp_tan)
nv_dtan:
    cmp al, NVK_SUN
    jne .p
    mov cx, NV_T_SUN_AREA
    or ah, ah
    jz .s
    mov cx, NV_T_SUN_NEAR
.s:
    mov ax, bx
    cmp ax, cx
    jbe .s1
    mov ax, cx
.s1:
    cmp ax, NV_T_SUN_MIN
    jae .x
    mov ax, NV_T_SUN_MIN
.x:
    ret
.p:
    cmp al, NVK_PLANET
    jne .n
    mov cx, NV_T_PLANET_AREA
    or ah, ah
    jz .p1
    mov cx, NV_T_PLANET_NEAR
.p1:
    mov ax, bx
    cmp ax, cx
    jbe .x
    mov ax, cx
    ret
.n:
    mov ax, NV_T_NEB
    ret

; nv_rule - AL = a kind, BX = its drawn tangent -> AX = its angular radius
; for the rule (rule_angle: a sun's is its flare, atan10(2 t)). ES = ours.
; Clobbers BX CX
nv_rule:
    mov cl, al
    mov ax, bx
    cmp cl, NVK_SUN
    jne .a
    shl ax, 1
.a:
    jmp nv_atn

; nv_dirs - the direction tables for the block's P: valid already (NP_TAG
; and NP_P), or built - every POI's true sky, then the area's items over
; them (displayed_dirs). DS = STATE, ES = ours. Clobbers all but BP
nv_dirs:
    cmp word [NP_TAG], 'NP'
    jne .b
    mov ax, [NV + NVB_P]
    cmp ax, [NP_P]
    jne .b
    mov ax, [NV + NVB_P + 2]
    cmp ax, [NP_P + 2]
    jne .b
    mov ax, [NV + NVB_P + 4]
    cmp ax, [NP_P + 4]
    jne .b
    ret
.b:
    xor bx, bx
.s:
    cmp bl, [SY + 3]
    jae .i
    call nv_sky
    inc bx
    jmp short .s
.i:
    call nv_disp
    ret

; nv_disp - NP_DISP from NP_TRUE and the block's items; the tables marked
; valid for P. Clobbers AX BX CX SI DI
nv_disp:
    push es
    push ds
    pop es
    cld
    xor bx, bx
.t:
    cmp bl, [SY + 3]
    jae .it
    mov si, bx                  ; NP_TRUE + 10 BX -> NP_DISP + 6 BX
    shl si, 1
    mov ax, si
    shl si, 1
    mov di, si
    shl si, 1
    add si, ax
    add si, NP_TRUE
    add di, ax
    add di, NP_DISP
    movsw
    movsw
    movsw
    inc bx
    jmp short .t
.it:
    mov cl, [NV + NVB_NITEM]
    xor ch, ch
    jcxz .v
    mov si, NV + NVB_ITEM
.k:
    mov bl, [si]
    xor bh, bh
    shl bx, 1
    mov di, bx
    shl bx, 1
    add di, bx
    add di, NP_DISP
    push si
    add si, 4
    movsw
    movsw
    movsw
    pop si
    add si, NV_ITEMSZ
    loop .k
.v:
    pop es
    mov word [NP_TAG], 'NP'
    mov ax, [NV + NVB_P]
    mov [NP_P], ax
    mov ax, [NV + NVB_P + 2]
    mov [NP_P + 2], ax
    mov ax, [NV + NVB_P + 4]
    mov [NP_P + 4], ax
    ret

; nv_dptr - BX = a POI -> SI -> NP_DISP + 6 BX. Keeps all but SI
nv_dptr:
    mov si, bx
    shl si, 1
    add si, bx
    shl si, 1
    add si, NP_DISP
    ret
; nv_tptr - BX = a POI -> SI -> NP_TRUE + 10 BX. Keeps all but SI
nv_tptr:
    push bx
    shl bx, 1
    mov si, bx
    shl bx, 1
    shl bx, 1
    add si, bx
    add si, NP_TRUE
    pop bx
    ret

; =============================================================================
; THE AREA (17.4): make_area, a step at a time (the drop-out's ticks) or
; whole (INIT). The block changes only at nv_bpub: a build spread over any
; number of ticks publishes rrnav.make_area's items exactly. DS = STATE, ES =
; ours
; =============================================================================

; nv_bstart - AL = the pinned (and near) POI, 0FFh none: a build for P
nv_bstart:
    mov [NP_BPIN], al
    mov word [NP_BTAG], 'AB'
    mov ax, [NV + NVB_P]
    mov [NP_BP], ax
    mov ax, [NV + NVB_P + 2]
    mov [NP_BP + 2], ax
    mov ax, [NV + NVB_P + 4]
    mov [NP_BP + 4], ax
    xor ax, ax
    mov [NP_BSTG], al
    mov [NP_NC], ax             ; (and NP_CI)
    mov [NP_NK], al
    mov [NP_PN], al
    mov word [NP_TAG], 0        ; the tables are this build's from now
    push es
    push ds
    pop es
    mov di, NP_KEPT             ; (the items' unused rows are zeros)
    mov cx, NV_AREA_ITEMS * NV_ITEMSZ / 2
    cld
    rep stosw
    pop es
    mov al, [NP_BPIN]           ; THE PIN'S DIRECTION (N6): the one the jump
    mov cl, [NV + NVB_NITEM]    ; showed it at - its item's in the area the
    xor ch, ch                  ; jump left (still the block's), else its true
    jcxz .x                     ; one (NP_KEPT's first row's direction, 0)
    mov si, NV + NVB_ITEM
.f:
    cmp [si], al
    je .got
    add si, NV_ITEMSZ
    loop .f
.x:
    ret
.got:
    add si, 4
    mov di, NP_KEPT + 4
    jmp nv_cp3

; nv_bvalid - CF=0 when the running build is for the block's P
nv_bvalid:
    cmp word [NP_BTAG], 'AB'
    jne .n
    mov ax, [NV + NVB_P]
    cmp ax, [NP_BP]
    jne .n
    mov ax, [NV + NVB_P + 2]
    cmp ax, [NP_BP + 2]
    jne .n
    mov ax, [NV + NVB_P + 4]
    cmp ax, [NP_BP + 4]
    jne .n
    clc
    ret
.n:
    stc
    ret

; nv_bfinish - every step left, then nv_bpub
nv_bfinish:
    call nv_bstep
    jnc nv_bfinish
    ; fall through
; nv_bpub - the build's items into the block; the tables valid for P
nv_bpub:
    push es
    push ds
    pop es
    mov si, NP_KEPT
    mov di, NV + NVB_ITEM
    mov cx, NV_AREA_ITEMS * NV_ITEMSZ / 2
    cld
    rep movsw
    pop es
    mov al, [NP_NK]
    mov [NV + NVB_NITEM], al
    mov word [NP_BTAG], 0
    jmp nv_disp

; nv_bstep - one step of the build -> CF=1 when it is done (nothing done)
nv_bstep:
    mov bl, [NP_BSTG]
    cmp bl, 0FFh
    je .done
    cmp bl, 0FEh
    je .place
    cmp bl, 0FDh
    je .cand
    xor bh, bh                  ; THE SKY: two POIs a step
    call .sk
    inc bx
    call .sk
    inc bx
    cmp bl, [SY + 3]
    jb .ns
    mov bl, 0FDh
.ns:
    mov [NP_BSTG], bl
    clc
    ret
.sk:
    cmp bl, [SY + 3]
    jae .skx
    push bx
    call nv_sky
    pop bx
.skx:
    ret
.done:
    stc
    ret
.place:                         ; THE PLACING: a pass a step (a check and
    cmp byte [NP_PN], 0         ; a push), so no tick carries a candidate's
    jne .pp                     ; seven
    mov bl, [NP_CI]
    cmp bl, [NP_NC]
    jb .pl
    mov byte [NP_BSTG], 0FFh
    stc
    ret
.pl:
    inc byte [NP_CI]
    xor bh, bh
    mov bl, [NP_CAND + bx]
    cmp byte [NP_NK], NV_AREA_ITEMS
    jae .pd                     ; four kept: the rest are glare
    call nv_tptr                ; its true direction, seven passes - the
    cmp bl, [NP_BPIN]           ; pinned's as the jump showed it (nv_bstart)
    jne .tr
    cmp word [NP_KEPT + 4], 0
    jne .pi
    cmp word [NP_KEPT + 6], 0
    jne .pi
    cmp word [NP_KEPT + 8], 0
    je .tr
.pi:
    mov si, NP_KEPT + 4
.tr:
    mov di, NP_PD
    call nv_cp3
    mov byte [NP_PN], NV_NUDGE_PASSES + 1
.pp:
    call nv_place
.pd:
    clc
    ret
.cand:                          ; THE CANDIDATES: bodies with a disc, sorted
    xor bx, bx                  ; NP_W3 = their mask
    mov [NP_W3], bx
.c1:
    cmp bl, [SY + 3]
    jae .c2
    cmp byte [NP_HAS + bx], 0
    je .cn
    call nv_poi
    mov al, [si + 5]
    call nv_class
    jnz .cn
    push ax
    call nv_tptr
    push bx
    mov bx, [si + 8]            ; t_true
    mov ah, 0                   ; near: the pinned POI
    pop cx
    push cx
    cmp cl, [NP_BPIN]
    jne .nr
    inc ah
.nr:
    call nv_dtan
    pop bx
    mov si, bx
    shl si, 1
    mov [NP_TD + si], ax
    pop cx                      ; CL = the kind
    cmp cl, NVK_PLANET
    jne .disc
    cmp ax, NV_T_GLARE
    jb .cn
.disc:
    mov ax, 1
    mov cl, bl
    shl ax, cl
    or [NP_W3], ax
.cn:
    inc bx
    jmp short .c1
.c2:                            ; selection sort by nv_key, ties the lower
    mov byte [NP_NC], 0         ; index (scanned upward, strictly less)
.s1:
    cmp word [NP_W3], 0
    je .s9
    mov word [NP_W1], 0FFFFh    ; the least key...
    mov byte [NP_W2], 0FFh      ; ...and its POI
    xor bx, bx
.s2:
    cmp bl, [SY + 3]
    jae .s3
    mov ax, 1
    mov cl, bl
    shl ax, cl
    test [NP_W3], ax
    jz .s4
    call nv_key
    cmp byte [NP_W2], 0FFh
    je .s5
    cmp ax, [NP_W1]
    jae .s4
.s5:
    mov [NP_W1], ax
    mov [NP_W2], bl
.s4:
    inc bx
    jmp short .s2
.s3:
    mov bl, [NP_W2]
    xor bh, bh
    mov ax, 1
    mov cl, bl
    shl ax, cl
    not ax
    and [NP_W3], ax
    mov al, [NP_NC]
    mov si, ax
    and si, 0FFh
    mov [NP_CAND + si], bl
    inc byte [NP_NC]
    jmp short .s1
.s9:
    mov byte [NP_BSTG], 0FEh
    mov al, [NP_CAND]           ; the pinned is no candidate: its direction
    cmp byte [NP_NC], 0         ; (nv_bstart's) is not left in a row
    je .s10
    cmp al, [NP_BPIN]
    je .s11
.s10:
    xor ax, ax
    mov [NP_KEPT + 4], ax
    mov [NP_KEPT + 6], ax
    mov [NP_KEPT + 8], ax
.s11:
    clc
    ret

; nv_key - BX = a candidate -> AX = its sort key: (i != pin, kind != SUN,
; kind == NEBULA, -t) as bits 15, 14, 13 and 2047 - t. Keeps BX
nv_key:
    call nv_poi
    mov dl, [si + 5]
    mov si, bx
    shl si, 1
    mov ax, 2047
    sub ax, [NP_TD + si]
    cmp dl, NVK_NEBULA
    jne .k1
    or ax, 2000h
.k1:
    cmp dl, NVK_SUN
    je .k2
    or ax, 4000h
.k2:
    cmp bl, [NP_BPIN]
    je .k3
    or ax, 8000h
.k3:
    ret

; nv_place - ONE PASS of make_area's placing for the candidate being
; placed (NP_CAND[NP_CI - 1], NP_PD as nudged so far, NP_PN passes left): a
; check against every kept body - settled: kept; one it cannot be placed
; beside: not kept - else a push from the one it violates most, and, the
; passes spent, not kept. NP_PN is 0 when the candidate is done
nv_place:
    mov bl, [NP_CI]
    xor bh, bh
    mov bl, [NP_CAND - 1 + bx]
    mov [NP_W4], bx             ; NP_W4 = the candidate
    mov ax, [NP_PD]             ; NP_D = it as nudged so far
    mov [NP_D], ax
    mov ax, [NP_PD + 2]
    mov [NP_D + 2], ax
    mov ax, [NP_PD + 4]
    mov [NP_D + 4], ax
    call nv_poi
    mov al, [si + 5]
    mov [NP_JRR + 0], al        ; (borrowed: the candidate's kind)
    mov si, bx
    shl si, 1
    mov bx, [NP_TD + si]
    call nv_rule
    mov [NP_R], ax              ; its angle for the rule
    mov byte [NP_R + 3], 0FFh   ; the worst: none
    xor bp, bp                  ; BP = the kept item k (its offset)
.k:
    mov al, [NP_NK]
    mov ah, NV_ITEMSZ
    mul ah
    cmp bp, ax
    jae .kd
    mov al, [ds:NP_KEPT + bp + 1]   ; need = 2 CONE10 + a_e + a_k
    mov bx, [ds:NP_KEPT + bp + 2]
    call nv_rule
    add ax, [NP_R]
    add ax, 2 * NV_CONE10
    mov [NP_R + 4], ax
    add ax, NV_NUDGE_MARGIN
    cmp ax, 512
    ja .x                       ; it cannot be placed
    mov ax, [NP_R + 4]
    call nv_cos
    push ax
    mov si, NP_D
    lea di, [NP_KEPT + bp + 4]
    call nv_dot
    pop bx
    call nv_over                ; DX:AX = dot - cos
    or dx, dx
    js .kn
    jnz .kp
    or ax, ax
    jz .kn
.kp:
    cmp byte [NP_R + 3], 0FFh
    je .kw
    cmp dx, [NP_W2]
    jg .kw
    jl .kn
    cmp ax, [NP_W1]
    jbe .kn
.kw:
    mov [NP_W1], ax
    mov [NP_W2], dx
    mov ax, bp
    mov [NP_R + 3], al
    mov ax, [NP_R + 4]
    mov [NP_V], ax              ; (the worst one's need)
.kn:
    add bp, NV_ITEMSZ
    jmp short .k
.kd:
    cmp byte [NP_R + 3], 0FFh
    je .keep                    ; settled
    dec byte [NP_PN]
    jz .x                       ; it did not settle
    mov bl, [NP_R + 3]
    xor bh, bh
    lea di, [NP_KEPT + bx + 4]
    mov ax, [NP_V]
    add ax, NV_NUDGE_MARGIN
    call nv_push
    mov ax, [NP_D]              ; (the next pass, the next step)
    mov [NP_PD], ax
    mov ax, [NP_D + 2]
    mov [NP_PD + 2], ax
    mov ax, [NP_D + 4]
    mov [NP_PD + 4], ax
    ret
.keep:
    mov al, [NP_NK]
    mov ah, NV_ITEMSZ
    mul ah
    mov di, ax
    add di, NP_KEPT
    mov ax, [NP_W4]
    mov [di], al
    mov al, [NP_JRR + 0]
    mov [di + 1], al
    mov bx, [NP_W4]
    shl bx, 1
    mov ax, [NP_TD + bx]
    mov [di + 2], ax
    mov ax, [NP_D]
    mov [di + 4], ax
    mov ax, [NP_D + 2]
    mov [di + 6], ax
    mov ax, [NP_D + 4]
    mov [di + 8], ax
    inc byte [NP_NK]
.x:
    mov byte [NP_PN], 0         ; the candidate done
    ret

; nv_over - AX = a dot, BX = a cosine -> DX:AX = their difference (s32).
; Clobbers BX CX
nv_over:
    cwd
    mov cx, dx
    xchg ax, bx
    cwd
    sub bx, ax
    sbb cx, dx
    mov ax, bx
    mov dx, cx
    ret

; nv_push - NP_D turned in the plane of (DI, NP_D) until it is AX (1/1024
; turn) from DI (rrnav.push). DI -> dj (3 dw, STATE). Clobbers all but BP
nv_push:
    push bp
    mov [NP_W3], ax             ; the angle
    mov bp, di                  ; BP -> dj
    mov si, NP_D
    call nv_dot                 ; c = dot14(dk, dj)
    mov [NP_W1], ax
    xor si, si
.u:
    mov ax, [NP_W1]             ; u = dk - (c dj >> 14)
    imul word [ds:bp + si]
    call nv_sar14
    mov bx, [NP_D + si]
    sub bx, ax
    mov [NP_U + si], bx
    inc si
    inc si
    cmp si, 6
    jb .u
    xor cx, cx                  ; |u|, one-norm, under 512?
    xor si, si
.n:
    mov ax, [NP_U + si]
    or ax, ax
    jns .n1
    neg ax
.n1:
    cmp ax, 512
    jae .big
    add cx, ax
    inc si
    inc si
    cmp si, 6
    jb .n
    cmp cx, 512
    jae .big
    xor si, si                  ; (anti)parallel: the axis dj is least
    mov ax, [ds:bp]             ; along, less its part on dj
    or ax, ax
    jns .m0
    neg ax
.m0:
    mov dx, ax                  ; DX = the least |dj| so far, BX its offset
    xor bx, bx
    mov si, 2
.m:
    mov ax, [ds:bp + si]
    or ax, ax
    jns .m1
    neg ax
.m1:
    cmp ax, dx
    jae .m2
    mov dx, ax
    mov bx, si
.m2:
    inc si
    inc si
    cmp si, 6
    jb .m
    mov [NP_W2], bx             ; a (its offset)
    mov di, bp
    mov ax, [di + bx]
    mov [NP_W1], ax             ; dj[a]
    xor si, si
.e:
    mov ax, [NP_W1]             ; u[i] = e[i] - (dj[a] dj[i] >> 14)
    imul word [ds:bp + si]
    call nv_sar14
    neg ax
    cmp si, [NP_W2]
    jne .e1
    add ax, 16384
.e1:
    mov [NP_U + si], ax
    mov bx, [NP_W2]
    inc si
    inc si
    cmp si, 6
    jb .e
.big:
    mov si, NP_U
    call nv_unit
    mov ax, [NP_W3]
    call nv_cos
    mov [NP_W1], ax             ; cs
    mov ax, [NP_W3]
    call nv_sin
    mov [NP_W2], ax             ; sn
    xor si, si
.r:
    mov ax, [NP_W1]             ; dk = (cs dj + sn u) >> 14
    imul word [ds:bp + si]
    mov bx, ax
    mov cx, dx
    mov ax, [NP_W2]
    imul word [NP_U + si]
    add ax, bx
    adc dx, cx
    call nv_sar14
    mov [NP_D + si], ax
    inc si
    inc si
    cmp si, 6
    jb .r
    pop bp
    ret

; =============================================================================
; TICK - AX = the input word: rrnav.nav_tick, its steps in its order
; =============================================================================
nv_tick:
    inc word [nv_rep + NVR_TICKS]
    cmp byte [nv_mjump], 0      ; THE MAP's J (N6): this tick's word has it,
    je .nj                      ; and so does every later stage's (FLT
    mov byte [nv_mjump], 0      ; records it) - and the choice is the
    mov es, [rr_ctx + RRC_STATE] ; selection BEFORE the tick, an EVENT in
    mov dl, [nv_mcho]           ; FLT's ring (EVT_SELECT, 17.14: a record
    mov [es:NV + NVB_SEL], dl   ; of hold 0, the word id | POI << 8; SHL's
    test byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL  ; F9 writes it as
    jnz .nr                     ; (0, id, 1, POI)). A full ring takes none:
    mov bx, [es:RRST_REC + RRSR_N]  ; it records nothing until a fresh
    cmp bx, RRSR_MAX            ; segment, whose start state has the choice
    jae .nr
    inc word [es:RRST_REC + RRSR_N]
    mov si, bx
    shl si, 1
    add si, bx
    mov byte [es:si + RRST_REC + RRSR_DATA], 0
    mov dh, dl
    mov dl, FEVT_SELECT
    mov [es:si + RRST_REC + RRSR_DATA + 1], dx
.nr:
    or ax, 2000h
    push ax
    mov bx, ax
    RR_SVC RRSV_SETINP
    pop ax
.nj:
    mov [nv_inp], ax
    mov byte [nv_req], 0FFh     ; no mode asked for
    call nv_enter
    mov [NP_OUT], ax
    mov word [NP_AP], 0FFFFh
    ; 0 a flight not set up yet: a SYSTEM's NEW re-inits the block (FLT's
    ;   setup, this same tick, then takes it into the start state)
    mov al, [RRST_SCEN + RRSN_FLAGS]
    test al, RRSNF_NEW | RRSNF_LOAD
    jz .go
    and al, RRSNF_NEW | RRSNF_SYS
    cmp al, RRSNF_NEW | RRSNF_SYS
    jne .x0
    call nv_reinit
.x0:
    jmp nv_tick_x
.go:
    ; 1 the keys
    mov al, [es:nv_inp + 1]
    and al, NV_KEYS
    mov ah, [NV + NVB_KEYS]
    not ah
    and ah, al
    mov [NV + NVB_KEYS], al
    mov [NP_ROSE], ah
    ; 2 the overlay in effect at the start
    call nv_eff
    mov [NP_EFF0], al
    ; 3 the timers
    cmp byte [NV + NVB_CHARGE], 0
    je .t1
    dec byte [NV + NVB_CHARGE]
.t1:
    cmp byte [NV + NVB_JAM], 0
    je .t2
    dec byte [NV + NVB_JAM]
.t2:
    ; 4 a hit on the player in FLT's last tick
    test word [FS_events], FEV_P_SHIELD | FEV_P_HULL
    jnz .hit
    test word [FS_events2], FEV2_MSL_P
    jz .h1
.hit:
    mov byte [NV + NVB_JAM], NV_JAM_T
    cmp byte [NV + NVB_MODE], NM_SPOOL
    jne .h1
    test byte [NV + NVB_FLAGS], NVF_LONG
    jz .h1
    mov word [NV + NVB_TIMER], NV_ESCAPE_SPOOL
.h1:
    ; 5 contact
    and byte [NV + NVB_FLAGS], ~NVF_CONTACT & 0FFh
    test byte [FS_flags], FSF_ENEMY
    jz .c1
    or byte [NV + NVB_FLAGS], NVF_CONTACT
.c1:
    ; 6 the flight's first tick: the nose on here's parent, else the light
    test byte [NV + NVB_FLAGS], NVF_START
    jz .m
    and byte [NV + NVB_FLAGS], ~NVF_START & 0FFh
    call nv_dirs
    mov bl, [SY + 6]            ; the light
    mov al, [NV + NVB_HERE]
    cmp al, 0FFh
    je .st
    mov bl, al
    xor bh, bh
    call nv_poi
    mov bl, [si + 13]           ; its parent
    cmp bl, 0FFh
    jne .st
    mov bl, [SY + 6]
.st:
    xor bh, bh
    cmp byte [NP_HAS + bx], 0
    je .m
    call nv_dptr
    mov di, NP_U
    push es
    push ds
    pop es
    cld
    movsw
    movsw
    movsw
    pop es
    call nv_rebase
.m:
    ; 7 by mode
    mov al, [NV + NVB_MODE]
    cmp al, NM_AREA
    jne .m1
    jmp nv_t_area
.m1:
    cmp al, NM_SPOOL
    jne .m2
    jmp nv_t_spool
.m2:
    cmp al, NM_JUMP
    jne .m3
    jmp nv_t_jump
.m3:
    jmp nv_t_drop

; the tick's end: 8 the selection, 9 the word out, the requests
nv_t_sel:
    call nv_eff
    or al, al
    jz .w
    call nv_dirs
    mov cl, [SY + 3]
    xor ch, ch
    cmp byte [NP_EFF0], 0
    jne .rr
    xor bx, bx                  ; the overlay just came on: every POI
.all:
    call nv_zs
    inc bx
    loop .all
    jmp short .best
.rr:
    mov bl, [NV + NVB_SWEEP]    ; else three, round robin
    xor bh, bh
    mov cx, 3
.r3:
    cmp bl, [SY + 3]
    jb .r4
    xor bx, bx
.r4:
    call nv_zs
    inc bx
    loop .r3
    cmp bl, [SY + 3]
    jb .r5
    xor bx, bx
.r5:
    mov [NV + NVB_SWEEP], bl
.best:
    call nv_best                ; BL = the POI nearest the nose, 0FFh none
    mov [NP_W1], bl
    test byte [NV + NVB_FLAGS], NVF_TAB
    jz .rule
    cmp bl, 0FFh                ; Tab's latch holds while the nearest is
    je .keep                    ; the one it was, or none is in the pick
    cmp bl, [NV + NVB_TBEST]
    je .keep
    call nv_z
    cmp ax, NV_COS_PICK
    jl .keep
.rule:
    and byte [NV + NVB_FLAGS], ~NVF_TAB & 0FFh
    call nv_select              ; BL = the rule's choice
    jmp short .tab
.keep:
    mov bl, [NV + NVB_SEL]
.tab:
    test byte [NP_ROSE], NVKY_TAB
    jz .put
    call nv_tabskip
    or byte [NV + NVB_FLAGS], NVF_TAB
    mov al, [NP_W1]
    mov [NV + NVB_TBEST], al
.put:
    mov [NV + NVB_SEL], bl
.w:
    ; 9 the word out
    mov ax, [es:nv_inp]
    mov bl, [NV + NVB_MODE]
    cmp bl, NM_SPOOL
    jne .w1
    cmp word [NP_AP], 0FFFFh
    je .w3
    and ax, ~NV_INTURN & 0FFFFh
    or ax, [NP_AP]
    jmp short .w3
.w1:
    cmp bl, NM_JUMP
    jb .w3
    and ax, NV_INKEEP
.w3:
    mov [NP_OUT], ax
    ; the jump's sky, a body a tick (cosmetic: the frame's glares and the
    ; destination's disc): the destination on alternate ticks
    cmp byte [NV + NVB_MODE], NM_JUMP
    jne nv_tick_x
    xor byte [NP_PAR], 1
    mov bl, [NV + NVB_DEST]
    jnz .js
    mov bl, [NP_JRR]
    inc byte [NP_JRR]
    mov al, [NP_JRR]
    cmp al, [SY + 3]
    jb .js
    mov byte [NP_JRR], 0
.js:
    xor bh, bh
    call nv_sky
nv_tick_x:
    mov al, [NV + NVB_FLAGS]
    and al, NVF_OVERLAY
    mov ah, [NV + NVB_KEYS]
    mov bx, [NP_OUT]
    push es
    pop ds                      ; DS = ours: the report, the services
    mov [nv_rep + NVR_OVERLAY], al
    mov [nv_rep + NVR_PREV], ah
    cmp bx, [nv_inp]
    je .r
    RR_SVC RRSV_SETINP          ; FLT flies by the word out
.r:
    mov al, [nv_req]
    cmp al, 0FFh
    je .rx
    RR_SVC RRSV_MODEREQ
.rx:
    clc
    retf

; nv_eff - AL = 1 when the overlay is in effect: on, no contact, an AREA
nv_eff:
    xor al, al
    test byte [NV + NVB_FLAGS], NVF_OVERLAY
    jz .x
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .x
    cmp byte [NV + NVB_MODE], NM_AREA
    jne .x
    inc ax
.x:
    ret

; nv_zs - BX = a POI: its cosine off the nose into the block's zs (HERE_Z
; when it has no direction). Keeps BX, CX
nv_zs:
    push cx
    push bx
    mov ax, NV_HERE_Z
    cmp byte [NP_HAS + bx], 0
    je .p
    call nv_dptr
    mov bx, FS_WX + 4
    call nv_wcol
.p:
    pop bx
    mov si, bx
    shl si, 1
    mov [NV + NVB_ZS + si], ax
    pop cx
    ret

; nv_z - BL = a POI -> AX = its zs. Keeps BX
nv_z:
    push bx
    xor bh, bh
    shl bx, 1
    mov ax, [NV + NVB_ZS + bx]
    pop bx
    ret

; nv_best - BL = the POI with the largest zs (the lower index of equals) of
; those that have one, 0FFh none
nv_best:
    mov bl, 0FFh
    mov dx, 8000h
    xor si, si
    xor cx, cx
.l:
    cmp cl, [SY + 3]
    jae .x
    mov ax, [NV + NVB_ZS + si]
    cmp ax, NV_HERE_Z
    je .n
    cmp bl, 0FFh
    je .t
    cmp ax, dx
    jle .n
.t:
    mov dx, ax
    mov bl, cl
.n:
    inc si
    inc si
    inc cx
    jmp short .l
.x:
    ret

; nv_select - select_z: BL = the best (nv_best) -> BL = the selection
nv_select:
    mov bh, [NV + NVB_SEL]      ; BH = cur, 0FFh when none or HERE
    cmp bh, 0FFh
    je .nc
    xchg bl, bh
    call nv_z
    xchg bl, bh
    cmp ax, NV_HERE_Z
    jne .cur
    mov bh, 0FFh
.nc:
    cmp bl, 0FFh                ; no current: the best inside the pick
    je .x
    call nv_z
    cmp ax, NV_COS_PICK
    jge .x
    mov bl, 0FFh
.x:
    ret
.cur:
    mov dx, ax                  ; DX = zs[cur]
    cmp bl, bh
    je .k
    call nv_z                   ; another inside the steal cone and nearer
    cmp ax, NV_COS_STEAL
    jl .k
    cmp ax, dx
    jg .x
.k:
    cmp dx, NV_COS_KEEP         ; kept inside the keep cone
    jl .p
    mov bl, bh
    ret
.p:
    call nv_z                   ; outside it, the best in the pick takes it
    cmp ax, NV_COS_PICK
    jge .x
    mov bl, bh                  ; else LATCHED
    ret

; nv_tabskip - BL = the selection -> BL = the next POI in the record's order
; that has a direction (tab_skip); BL as it was when there is none
nv_tabskip:
    mov bh, bl
    mov cl, [SY + 3]
    xor ch, ch
.l:
    cmp bl, 0FFh
    je .z
    inc bl
    cmp bl, [SY + 3]
    jb .c
.z:
    xor bl, bl
.c:
    call nv_z
    cmp ax, NV_HERE_Z
    jne .x
    loop .l
    mov bl, bh
.x:
    ret

; nv_rebase - W turned so the nose is NP_U, the up kept as near as it can
; (rrnav.rebase): r = unit14(d x up), else the right as it is; u = r x d
nv_rebase:
    mov ax, [FS_WX + 2]         ; up: the world's axes' y components
    mov [NP_V], ax
    mov ax, [FS_WY + 2]
    mov [NP_V + 2], ax
    mov ax, [FS_WZ + 2]
    mov [NP_V + 4], ax
    mov si, NP_V                ; r = unit14(up x d), u = d x r: a RIGHT-
    mov di, NP_U                ; handed basis, the simulation's (N6: d x up
    mov bx, NP_R                ; was left-handed - a mirrored view until
    call nv_cross               ; FLT's re-square flipped the nose)
    mov si, NP_R
    call nv_unit
    jnc .u
    mov ax, [FS_WX]
    mov [NP_R], ax
    mov ax, [FS_WY]
    mov [NP_R + 2], ax
    mov ax, [FS_WZ]
    mov [NP_R + 4], ax
.u:
    mov si, NP_U
    mov di, NP_R
    mov bx, NP_V
    call nv_cross
    xor si, si                  ; W[a] = (r[a], u[a], d[a])
    xor di, di
.w:
    mov ax, [NP_R + si]
    mov [FS_WX + di], ax
    mov ax, [NP_V + si]
    mov [FS_WX + di + 2], ax
    mov ax, [NP_U + si]
    mov [FS_WX + di + 4], ax
    add di, 6
    inc si
    inc si
    cmp si, 6
    jb .w
    ret

; --- AREA -----------------------------------------------------------------
nv_t_area:
    test byte [NP_ROSE], NVKY_NAV
    jz .a1
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jz .a0
    mov byte [NP_RF], NVRF_OFFLINE
    jmp short .a1
.a0:
    xor byte [NV + NVB_FLAGS], NVF_OVERLAY
.a1:
    test byte [NP_ROSE], NVKY_JUMP
    jz .of
    mov bl, [NV + NVB_SEL]
    mov al, NVRF_NODEST
    cmp bl, 0FFh
    je .rf
    mov al, NVRF_JAMMED
    cmp byte [NV + NVB_JAM], 0
    jne .rf
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jz .a3
    cmp word [FS_range], NV_ESCAPE_HU
    jb .rf
.a3:
    mov al, NVRF_CHARGING
    cmp byte [NV + NVB_CHARGE], 0
    jne .rf
    mov al, NVRF_THERE
    cmp bl, [NV + NVB_HERE]
    je .rf
    call nv_engage
    and byte [NV + NVB_FLAGS], ~NVF_OFFER & 0FFh
    jmp nv_t_sel
.rf:
    mov [NP_RF], al
.of:                            ; the OFFER of here's action (17.10)
    and byte [NV + NVB_FLAGS], ~NVF_OFFER & 0FFh
    mov bl, [NV + NVB_HERE]
    cmp bl, 0FFh
    je .ox
    test byte [NV + NVB_FLAGS], NVF_CONTACT | NVF_OVERLAY
    jnz .ox                     ; (the overlay on: the selection has the line)
    xor bh, bh
    call nv_poi
    mov al, [si + 12]
    mov ah, 6
    mul ah
    mov di, ax                  ; DI -> its row of nv_ia
    mov al, [es:nv_ia + di]
    cmp al, NV_IC_ALWAYS
    je .on
    cmp al, NV_IC_AT_BODY
    jne .o1
    mov al, [si + 5]
    call nv_class
    je .on
    jmp short .ox
.o1:
    cmp al, NV_IC_NEAR_OBJ
    jne .ox
    cmp byte [FS_lkind], 0
    je .ox
    mov al, [es:nv_ia + di + 1]
    mov ah, 16
    mul ah
    cmp [FS_lrange], ax
    jae .ox
    mov al, [es:nv_ia + di + 2]
    mov ah, 16
    mul ah
    mov cx, [FS_pspeed]
    or cx, cx
    jns .o2
    neg cx
.o2:
    cmp cx, ax
    jae .ox
.on:
    or byte [NV + NVB_FLAGS], NVF_OFFER
    test byte [NP_ROSE], NVKY_ACT
    jz .ox
    cmp byte [es:nv_ia + di + 5], NV_IH_DOCK
    jne .ox
    mov byte [es:nv_req], RRMO_DOCK
.ox:
    jmp nv_t_sel

; nv_engage - BL = the selection: the SPOOL toward it (P0 = P, the stop
; point, its ticks)
nv_engage:
    mov [NV + NVB_DEST], bl
    mov ax, [NV + NVB_P]
    mov [NV + NVB_P0], ax
    mov ax, [NV + NVB_P + 2]
    mov [NV + NVB_P0 + 2], ax
    mov ax, [NV + NVB_P + 4]
    mov [NV + NVB_P0 + 4], ax
    xor bh, bh
    call nv_stop
    mov word [NV + NVB_JT], 0
    mov byte [NV + NVB_MODE], NM_SPOOL
    and byte [NV + NVB_FLAGS], ~NVF_LONG & 0FFh
    mov word [NV + NVB_TIMER], NV_JT_SPOOL
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jz .x
    or byte [NV + NVB_FLAGS], NVF_LONG
    mov word [NV + NVB_TIMER], NV_ESCAPE_SPOOL
.x:
    ret

; nv_stop - BX = the destination: the block's Ps and jn from P0 (stop_point)
nv_stop:
    call nv_poi
    push si
    mov ax, [si]                ; v = B - P0
    sub ax, [NV + NVB_P0]
    mov [NP_V], ax
    mov ax, [si + 2]
    sub ax, [NV + NVB_P0 + 2]
    mov [NP_V + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    sub ax, [NV + NVB_P0 + 4]
    mov [NP_V + 4], ax
    mov si, NP_V
    call nv_sq3
    call nv_isqrt
    mov [NP_W1], ax             ; L
    mov [NP_W2], ax             ; run
    pop si
    mov al, [si + 5]
    call nv_class
    jnz .loc
    mov cx, NV_T_SUN_NEAR       ; short of a body, where its disc is at the
    cmp al, NVK_SUN             ; close-up ceiling
    je .c
    mov cx, NV_T_PLANET_NEAR
    cmp al, NVK_PLANET
    je .c
    mov cx, 4096
.c:
    mov ax, [si + 6]
    mov bx, 4096
    mul bx
    div cx
    inc ax                      ; stand
    mov bx, [NP_W1]
    sub bx, ax
    jae .r
    xor bx, bx
.r:
    mov [NP_W2], bx
.loc:
    mov bx, [NP_W1]             ; max(L, 1)
    or bx, bx
    jnz .l1
    inc bx
.l1:
    xor si, si
.p:
    mov ax, [NP_V + si]         ; Ps = P0 + trunc(v run / L)
    mov cx, ax
    or ax, ax
    jns .p1
    neg ax
.p1:
    mul word [NP_W2]
    div bx
    or cx, cx
    jns .p2
    neg ax
.p2:
    add ax, [NV + NVB_P0 + si]
    mov [NV + NVB_PS + si], ax
    inc si
    inc si
    cmp si, 6
    jb .p
    mov ax, [NP_W2]             ; n = clamp(JT_MIN + (run >> JT_SH))
    mov cl, NV_JT_SH
    shr ax, cl
    add ax, NV_JT_MIN
    cmp ax, NV_JT_MAX
    jbe .n
    mov ax, NV_JT_MAX
.n:
    mov [NV + NVB_JN], ax
    ret

; --- SPOOL ----------------------------------------------------------------
nv_t_spool:
    test byte [NP_ROSE], NVKY_JUMP
    jnz .off                    ; J again: the spool given up
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jz .go
    cmp word [FS_range], NV_ESCAPE_HU
    jae .go
    mov byte [NP_RF], NVRF_JAMMED
.off:
    mov byte [NV + NVB_MODE], NM_AREA
    and byte [NV + NVB_FLAGS], ~NVF_LONG & 0FFh
    jmp nv_t_sel
.go:
    cmp word [NV + NVB_TIMER], 0
    je .t
    dec word [NV + NVB_TIMER]
.t:
    call nv_line                ; the line: unit14(Ps - P0)
    jnc .ap
    mov ax, [FS_WX + 4]         ; (no line: the nose)
    mov [NP_U], ax
    mov ax, [FS_WY + 4]
    mov [NP_U + 2], ax
    mov ax, [FS_WZ + 4]
    mov [NP_U + 4], ax
.ap:
    call nv_ap                  ; AX = the bits, ZF = 1 on the line
    mov [NP_AP], ax
    jnz .x
    cmp word [NV + NVB_TIMER], 0
    jne .x
    call nv_depart              ; DEPART - and NO re-base (N6, the owner: nothing
                                ; on the glass jumps; the nose stays where the
                                ; autopilot left it, within a step of the line)
    mov byte [NV + NVB_HERE], 0FFh
    and byte [NV + NVB_FLAGS], ~(NVF_LONG | NVF_CONTACT) & 0FFh
    mov byte [NV + NVB_MODE], NM_JUMP
    mov word [NP_TAG], 0
    mov word [NP_JRR], 0        ; (and NP_PAR)
    mov word [NP_FPREV], 0
    mov byte [es:nv_req], RRMO_JUMP
.x:
    jmp nv_t_sel

; nv_line - NP_U = the jump's line, unit14(Ps - P0). CF=1: none (P0 = Ps)
nv_line:
    xor si, si
.l:
    mov ax, [NV + NVB_PS + si]
    sub ax, [NV + NVB_P0 + si]
    mov [NP_U + si], ax
    inc si
    inc si
    cmp si, 6
    jb .l
    mov si, NP_U
    jmp nv_unit

; nv_ap - the autopilot toward NP_U (ap_bits) -> AX = the input bits, ZF=1
; when there are none (the nose on the line)
nv_ap:
    mov si, NP_U
    mov bx, FS_WX + 4
    call nv_wcol
    mov [NP_W3], ax             ; v.z
    mov si, NP_U
    mov bx, FS_WX
    call nv_wcol
    mov [NP_W1], ax             ; v.x
    mov si, NP_U
    mov bx, FS_WX + 2
    call nv_wcol
    mov [NP_W2], ax             ; v.y
    xor bx, bx                  ; lim = v.z >> turn_k when v.z > 0, else 0
    mov dx, [NP_W3]
    or dx, dx
    jle .lz
    mov bx, dx
    mov cl, [FS_pstat + FSS_turn_k]
    shr bx, cl
.lz:
    xor di, di
    mov ax, [NP_W1]             ; yaw: right when v.x > 0, else left
    call .need
    jnc .y
    mov di, RRIN_YAW_R
    cmp word [NP_W1], 0
    jg .y
    mov di, RRIN_YAW_L
.y:
    mov ax, [NP_W2]             ; pitch: up when v.y > 0, else down
    call .need
    jnc .p
    or di, RRIN_PITCH_UP
    cmp word [NP_W2], 0
    jg .p
    xor di, RRIN_PITCH_UP | RRIN_PITCH_DN
.p:
    mov ax, di
    or ax, ax
    ret
; .need - AX = a component -> CF=1 when it needs a turn: not ahead, or
; |c| > lim
.need:
    cmp word [NP_W3], 0
    jle .yes
    or ax, ax
    jns .a
    neg ax
.a:
    cmp bx, ax
    ret
.yes:
    stc
    ret

; nv_depart - the encounter (rrsim.despawn) and the local object left behind
nv_depart:
    and byte [FS_flags], ~FSF_ENEMY & 0FFh
    xor ax, ax
    mov [FS_plock], al
    mov [FS_elock], al
    mov [FS_far_timer], ax
    mov [FS_range], ax
    mov bx, FS_bolt
.b:
    test byte [bx + FSB_flags], FFK_ENEMY
    jz .n
    mov [bx + FSB_life], al
.n:
    add bx, FSB_SIZE
    cmp bx, FS_bolt + FSIM_NBOLT * FSB_SIZE
    jb .b
    mov di, FS_lkind            ; lkind, lmodel, L, lbump, lrange: 15 bytes
    mov cx, FS_lrange + 2 - FS_lkind
    push es
    push ds
    pop es
    cld
    rep stosb
    pop es
    ret

; --- JUMP -----------------------------------------------------------------
nv_t_jump:
    test byte [NP_ROSE], NVKY_JUMP
    jz .st
    jmp nv_dropout              ; ABORT: a drop-out where it is
.st:
    inc word [NV + NVB_JT]      ; jump_step: t += 1, P along the ease
    call nv_jpos
    mov ax, [NV + NVB_JT]
    cmp ax, [NV + NVB_JN]
    jb .dp
    mov ax, [NV + NVB_PS]       ; ARRIVAL: exactly the stop point
    mov [NV + NVB_P], ax
    mov ax, [NV + NVB_PS + 2]
    mov [NV + NVB_P + 2], ax
    mov ax, [NV + NVB_PS + 4]
    mov [NV + NVB_P + 4], ax
    mov bl, [NV + NVB_DEST]
    mov [NV + NVB_HERE], bl
    xor bh, bh
    call nv_poi
    mov al, [si + 5]
    call nv_class
    jz nv_dropout
    mov [FS_lkind], al          ; a CL_LOCAL destination: the local object
    mov bl, al                  ; ARRIVE_HU dead ahead (local_object)
    mov al, [si + 8]
    cmp al, NV_MDLMAX
    jbe .md
    mov al, FMDL_STATION
.md:
    mov [FS_lmodel], al
    shl bx, 1
    mov ax, [es:nv_lbump + bx]
    mov [FS_lbump], ax
    xor ax, ax                  ; ARRIVE_HU along the LINE, in the player's
    mov [FS_L], ax              ; frame (N6: where the jump showed it - the
    mov [FS_L + 2], ax          ; nose is within a step of the line); no
    mov [FS_L + 4], ax          ; line: dead ahead
    mov [FS_L + 6], al
    mov word [FS_L + 7], NV_ARRIVE_HU
    call nv_line
    jc .la
    mov bx, FS_WX
    mov di, FS_L + 1
.lc:
    push bx
    push di
    mov si, NP_U
    call nv_wcol
    mov cx, NV_ARRIVE_HU
    imul cx
    call nv_sar14
    pop di
    pop bx
    mov [di], ax
    add di, 3
    inc bx
    inc bx
    cmp bx, FS_WX + 6
    jb .lc
.la:
    mov word [FS_lrange], NV_LRANGE0
    jmp nv_dropout
.dp:                            ; a DECISION POINT: every SEG_TICKS, never
    test al, NV_SEG_TICKS - 1   ; in the last DROP_LOCK
    jnz .x
    add ax, NV_DROP_LOCK
    cmp ax, [NV + NVB_JN]
    ja .x
    cmp byte [NV + NVB_GRACE], 0
    je .roll
    dec byte [NV + NVB_GRACE]
.x:
    jmp nv_t_sel
.roll:
    mov ax, [NV + NVB_P]        ; the zone at P
    mov [NP_R], ax
    mov ax, [NV + NVB_P + 2]
    mov [NP_R + 2], ax
    call nv_zone                ; AL = its danger, AH = its table
    mov [NP_W3], ax
    call nv_draw                ; decision 1: is there one
    cmp al, [NP_W3]
    jae .x
    call nv_draw                ; decision 2: who - the table's row by its
    mov dl, al                  ; cumulative weight
    mov al, [NP_W3 + 1]
    mov ah, 16
    mul ah
    mov si, ax
    mov al, [SY + 3]            ; the tables: after the POIs and the zones
    mov ah, 16
    mul ah
    add si, ax
    mov al, [SY + 4]
    mov ah, 8
    mul ah
    add si, ax
    add si, SYP
    xor ax, ax
    mov cx, 4
.w:
    mov bl, [si]
    xor bh, bh
    add ax, bx
    mov dh, 0
    cmp dx, ax
    jb .wr
    add si, 4
    loop .w
    sub si, 4                   ; (none: the last row)
.wr:
    mov [NP_W1], si
    call nv_draw                ; decision 3: where (intercept_spawn)
    mov [NP_W2], al
    mov si, [NP_W1]
    mov byte [NV + NVB_SPAWN], 1    ; THE SPAWN RECORD: ship, profile, faction
    mov al, [si + 2]
    mov [NV + NVB_SPAWN + 1], al
    mov al, [si + 3]
    mov [NV + NVB_SPAWN + 2], al
    mov al, [si + 1]
    mov [NV + NVB_SPAWN + 3], al
    mov al, [NP_W2]             ; x = (((r3 >> 4) & 15) - 8) * 800
    mov cl, 4
    shr al, cl
    xor ah, ah
    sub ax, 8
    mov cx, 800
    imul cx
    mov [NV + NVB_SPAWN + 4], ax
    mov bx, ax
    mov al, [NP_W2]             ; y = ((r3 & 15) - 8) * 500
    and ax, 15
    sub ax, 8
    mov cx, 500
    imul cx
    mov [NV + NVB_SPAWN + 6], ax
    or bx, bx                   ; z = ENEMY_HU - |x| >> 2 - |y| >> 2
    jns .z1
    neg bx
.z1:
    or ax, ax
    jns .z2
    neg ax
.z2:
    shr bx, 1
    shr bx, 1
    shr ax, 1
    shr ax, 1
    mov cx, NV_ENEMY_HU
    sub cx, bx
    sub cx, ax
    mov [NV + NVB_SPAWN + 8], cx
    mov byte [NP_EVT], 1        ; (the frame says INTERCEPTED)
    ; fall through: the drop-out (here stays 0FFh: open space)
nv_dropout:
    mov byte [NV + NVB_MODE], NM_DROP
    mov word [NV + NVB_TIMER], NV_JT_DROP
    mov byte [NV + NVB_CHARGE], NV_CHARGE_T
    mov byte [NV + NVB_GRACE], NV_SEG_GRACE
    mov byte [es:nv_req], RRMO_SYSTEM
    jmp nv_t_sel

; nv_jpos - the block's P at jt of jn along the ease (jump_pos)
nv_jpos:
    mov ax, [NV + NVB_JT]       ; f = EASE[min((t << 8) / n, 256)]
    mov dl, ah
    xor dh, dh
    mov ah, al
    xor al, al
    div word [NV + NVB_JN]
    cmp ax, 256
    jbe .q
    mov ax, 256
.q:
    mov bx, ax
    shl bx, 1
    mov ax, [es:nv_ease + bx]
    shr ax, 1
    mov [NP_W1], ax             ; f >> 1
    xor si, si
.c:
    mov ax, [NV + NVB_PS + si]  ; P = P0 + (((Ps - P0) (f >> 1)) >> 15)
    sub ax, [NV + NVB_P0 + si]
    imul word [NP_W1]
    shl ax, 1
    rcl dx, 1
    add dx, [NV + NVB_P0 + si]
    mov [NV + NVB_P + si], dx
    inc si
    inc si
    cmp si, 6
    jb .c
    ret

; nv_draw - the simulation's generator (rrsim draw): AL = the draw. Keeps
; all but AX, DX
nv_draw:
    mov ax, 25173
    mul word [FS_seed]
    add ax, 13849
    mov [FS_seed], ax
    mov al, ah
    xor ah, ah
    ret

; nv_zone - the zone at the point NP_R (x, y: zone_of on x and y only, the
; first that holds it) -> AL = its danger, AH = its table; the system's own when none
nv_zone:
    mov al, [SY + 3]
    mov ah, 16
    mul ah
    add ax, SYP
    mov si, ax                  ; SI -> the first zone
    mov cl, [SY + 4]
    xor ch, ch
    jcxz .none
.z:
    push cx
    push si
    mov al, [si]
    and al, 15
    cmp al, 1
    jb .disc
    je .ring
    call nv_zlane
    jmp short .t
.disc:
    call nv_zdisc
    jmp short .t
.ring:
    call nv_zring
.t:
    pop si
    pop cx
    jnc .hit
    add si, 8
    loop .z
.none:
    mov al, [SY + 7]
    mov ah, [SY + 8]
    ret
.hit:
    mov ah, [si]
    mov cl, 4
    shr ah, cl
    ret
; each: SI -> the zone -> CF=0 and AL = its danger when it holds P
nv_zdisc:
    mov ax, [NP_R]        ; dx = P.x - cx: |dx| <= r, |dy| <= r
    sub ax, [si + 1]
    jns .a
    neg ax
.a:
    cmp ax, [si + 5]
    ja .no
    mov bx, ax
    mov ax, [NP_R + 2]
    sub ax, [si + 3]
    jns .b
    neg ax
.b:
    cmp ax, [si + 5]
    ja .no
    mul ax                      ; dx^2 + dy^2 <= r^2
    mov cx, ax
    mov di, dx
    mov ax, bx
    mul ax
    add cx, ax
    adc di, dx
    mov ax, [si + 5]
    mul ax
    cmp di, dx
    ja .no
    jb .y
    cmp cx, ax
    ja .no
.y:
    mov al, [si + 7]
    clc
    ret
.no:
    stc
    ret
nv_zring:
    mov bl, [si + 1]            ; r0 <= isqrt(dx^2 + dy^2) <= r1, round a POI
    xor bh, bh
    push si
    call nv_poi
    mov ax, [NP_R]
    sub ax, [si]
    mov [NP_V], ax
    mov ax, [NP_R + 2]
    sub ax, [si + 2]
    mov [NP_V + 2], ax
    mov word [NP_V + 4], 0
    mov si, NP_V
    call nv_sq3
    call nv_isqrt
    pop si
    cmp ax, [si + 2]
    jb nv_zdisc.no
    cmp ax, [si + 4]
    ja nv_zdisc.no
    mov al, [si + 6]
    clc
    ret
nv_zlane:
    push si                     ; between POIs a and b: 0 <= along <= ll and
    mov bl, [si + 1]            ; across <= half width, as products (no
    xor bh, bh                  ; divide: floor(S / ll) <= ll is S < ll (ll
    call nv_poi                 ; + 1))
    mov ax, [NP_R]
    sub ax, [si]
    mov [NP_V], ax              ; px
    mov ax, [NP_R + 2]
    sub ax, [si + 2]
    mov [NP_V + 2], ax          ; py
    mov ax, [si]
    mov dx, [si + 2]
    pop si
    push si
    mov bl, [si + 2]
    push ax
    push dx
    call nv_poi
    pop dx
    pop ax
    neg ax
    add ax, [si]
    mov [NP_U], ax              ; ax = b.x - a.x
    neg dx
    add dx, [si + 2]
    mov [NP_U + 2], dx          ; ay
    mov word [NP_U + 4], 0
    mov si, NP_U
    call nv_sq3
    call nv_isqrt
    or ax, ax
    jnz .l
    inc ax
.l:
    mov [NP_W4], ax             ; ll
    mov si, NP_V                ; S = px ax + py ay
    mov di, NP_U
    mov ax, [si]
    imul word [di]
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [di + 2]
    add ax, bx
    adc dx, cx
    or dx, dx
    js .no                      ; S < 0
    mov bx, ax
    mov cx, dx
    mov ax, [NP_W4]
    mov dx, ax
    inc dx
    mul dx                      ; ll (ll + 1)
    cmp cx, dx
    ja .no
    jb .c
    cmp bx, ax
    jae .no
.c:
    mov ax, [si]                ; X = px ay - py ax
    imul word [di + 2]
    mov bx, ax
    mov cx, dx
    mov ax, [si + 2]
    imul word [di]
    sub bx, ax
    sbb cx, dx
    jns .p
    neg cx
    neg bx
    sbb cx, 0
.p:
    pop si
    push si
    mov ax, [si + 4]
    inc ax
    mul word [NP_W4]            ; ll (hw + 1)
    cmp cx, dx
    ja .no
    jb .y
    cmp bx, ax
    jae .no
.y:
    pop si
    mov al, [si + 6]
    clc
    ret
.no:
    pop si
    stc
    ret

; --- DROP -----------------------------------------------------------------
nv_t_drop:
    call nv_bvalid              ; the build for this P (a load mid-way: anew)
    jnc .b
    call nv_dpin                ; pinned and near (nv_dpin)
    call nv_bstart
.b:
    cmp word [NV + NVB_TIMER], 0
    je .t
    dec word [NV + NVB_TIMER]
.t:
    cmp word [NV + NVB_TIMER], 0
    je .end
    call nv_bstep               ; a step a tick
    jmp nv_t_sel
.end:
    call nv_bfinish             ; the rest, and the items into the block
    mov byte [NV + NVB_MODE], NM_AREA
    jmp nv_t_sel

; =============================================================================
; FRAME - SYSTEM: the area's backdrop (a packet FLT left without one) and the
; marker list; JUMP: the whole packet; both: the message line. MAP, DOCK,
; PANEL: the stub's keys (Wave N6's screens). COSMETIC: nothing here is in
; a block, but it is exact - rrnav.nav_packet is its reference
; =============================================================================
nv_frame:
    inc word [nv_rep + NVR_FRAMES]
    mov [nv_now], dx            ; the tick counter (the notes' clock)
    mov es, [rr_ctx + RRC_SDS]
    mov bl, [es:RR_DBG_OFF + RRDB_MODE]
    mov [nv_rep + NVR_MODE], bl
    call nv_pgeo
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSP + RRSP_HOLD], 0
    mov bl, [nv_rep + NVR_MODE] ; a mode entered: its screen afresh
    cmp bl, [nv_lmode]
    je .k0
    mov [nv_lmode], bl
    xor al, al
    mov [nv_mst], al
    mov [nv_dst], al
    mov [nv_darm], al
.k0:
    mov byte [nv_kany], 0
.k:
    RR_SVC RRSV_KEY             ; the keys that are not simulation (17.5)
    or ax, ax
    jz .kx
    mov byte [nv_kany], 1
    inc word [nv_rep + NVR_KEYS]
    mov [nv_rep + NVR_LAST], ax
    mov bl, [nv_rep + NVR_MODE]
    cmp bl, RRMO_SYSTEM
    jne .k1
    call nv_ksys
    jmp short .k
.k1:
    cmp bl, RRMO_MAP
    jne .k2
    call nv_kmap
    jmp short .k
.k2:
    cmp bl, RRMO_DOCK
    jne .k3
    call nv_kdock
    jmp short .k
.k3:
    cmp bl, RRMO_PANEL
    jne .k
    call nv_kpanel
    jmp short .k
.kx:
    cmp byte [nv_kany], 0       ; (a frame with no key arms a screen's keys)
    jne .ka
    mov byte [nv_darm], 1
.ka:
    cmp byte [G(RRG_MODE)], RRG_NOMODE
    je .x
    mov bl, [nv_rep + NVR_MODE]
    cmp bl, RRMO_MAP
    jne .f1
    call nv_fmap
    jmp short .x
.f1:
    cmp bl, RRMO_DOCK
    jne .f2
    call nv_fdock
    jmp short .x
.f2:
    cmp bl, RRMO_PANEL
    jne .f3
    call nv_fpanel
    jmp short .x
.f3:
    cmp bl, RRMO_SYSTEM
    je .go
    cmp bl, RRMO_JUMP
    jne .x
.go:
    call nv_hupd                ; the hails, the console form (N6)
    call nv_cupd
    call nv_enter
    call nv_fgeom
    cmp byte [es:nv_rep + NVR_MODE], RRMO_JUMP
    je .j
    call nv_fsys
    call nv_vend
    jmp short .n
.j:
    call nv_fjump
.n:
    call nv_note
    call nv_scanpos
    mov ds, [NP_OWN]
.x:
    clc
    retf

; nv_vend - the first SYSTEM frame after a viewfinder (nv_vback): the
; packet ends R3D's window - RRSF_NAVX with w 0, no markers unless NAV's
; frame wrote some - so R3D makes the whole view afresh. DS = STATE
nv_vend:
    mov es, [NP_OWN]
    cmp byte [es:nv_vback], 0
    je .x
    mov byte [es:nv_vback], 0
    mov es, [es:rr_ctx + RRC_SCENE]
    test byte [es:RRSC_FLAGS], RRSF_NAVX
    jnz .x                      ; (NAV's frame wrote the extension: w 0)
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    xor ax, ax
    mov [es:RRSNX + RRSNX_NMARK], ax
    mov [es:RRSNX + RRSNX_SUBX], ax
    mov [es:RRSNX + RRSNX_SUBW], ax
.x:
    mov es, [NP_OWN]
    ret

; nv_scanpos - WITH NO ENEMY the scanner's dot is the selection (17.6, N6):
; its direction in the player's frame into the instrument block's POS, the
; RANGE 16384 (VID scales POS by it). DS = STATE, ES = ours
nv_scanpos:
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .x
    mov bl, [NV + NVB_SEL]
    cmp byte [NV + NVB_MODE], NM_SPOOL
    jb .s
    mov bl, [NV + NVB_DEST]
.s:
    cmp bl, 0FFh
    je .x
    xor bh, bh
    cmp byte [NV + NVB_MODE], NM_JUMP
    je .j
    push bx
    call nv_dirs0
    pop bx
    jc .x
    call nv_dptr
    jmp short .d
.j:
    cmp byte [NP_HAS + bx], 0
    je .x
    call nv_jdir
.d:
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov bx, FS_WX
    mov di, RRSI + RRSI_POS
.c:
    push si
    push di
    push bx
    call nv_wcol
    pop bx
    pop di
    pop si
    mov [es:di], ax
    inc di
    inc di
    inc bx
    inc bx
    cmp bx, FS_WX + 6
    jb .c
    mov word [es:RRSI + RRSI_RANGE], 16384
.x:
    mov es, [NP_OWN]
    ret

; nv_fgeom - R3D's projection for this adapter (rrgeom.inc by RRG_FMT) and
; the view into NP_FX16.. NP_VH. ES = ours
nv_fgeom:
    mov si, rr_geom_herc
    mov al, [es:G(RRG_FMT)]
    cmp al, RRF_1BPP
    je .g
    mov si, rr_geom_cga
    cmp al, RRF_2BPP
    je .g
    mov si, rr_geom_planar16
.g:
    mov ax, [es:si + 10]
    mov [NP_FX16], ax
    mov ax, [es:si + 12]
    mov [NP_FY16], ax
    mov ax, [es:G(RRG_VW)]
    mov [NP_VW], ax
    mov ax, [es:G(RRG_VH)]
    mov [NP_VH], ax
    ret

; --- SYSTEM -------------------------------------------------------------------
nv_fsys:
    mov es, [es:rr_ctx + RRC_SCENE]
    cmp byte [es:RRSC_BD + RRSB_KIND], RRBD_NONE
    jne .mk                     ; FLT's area has the sky: it stands
    cmp byte [NV + NVB_MODE], NM_DROP
    jne .ar
    push es                     ; A DROP-OUT (N6): its pinned body's disc as
    mov es, [NP_OWN]            ; the jump drew it, so no frame is without it
    call nv_dpin
    pop es
    mov bl, al
    cmp bl, 0FFh
    je .mk
    xor bh, bh
    call nv_ddisc
    jmp short .mk
.ar:
    call nv_dirs0
    jc .mk
    mov dx, 8000h               ; the pick: the item furthest ahead (the
    mov di, 0FFFFh              ; first of equals), inside FA_ZMIN
    mov cl, [NV + NVB_NITEM]
    xor ch, ch
    jcxz .pk
    mov si, NV + NVB_ITEM + 4
.pi:
    push cx
    push si
    push dx
    push di
    mov bx, FS_WX + 4
    call nv_wcol
    pop di
    pop dx
    pop si
    pop cx
    cmp di, 0FFFFh
    je .pt
    cmp ax, dx
    jle .pn
.pt:
    mov dx, ax
    mov di, si
.pn:
    add si, NV_ITEMSZ
    loop .pi
.pk:
    cmp di, 0FFFFh
    je .mk
    cmp dx, NV_FA_ZMIN
    jl .mk
    mov si, di                  ; NP_D = its direction, AX = t, BL = POI
    mov ax, [si]
    mov [NP_D], ax
    mov ax, [si + 2]
    mov [NP_D + 2], ax
    mov ax, [si + 4]
    mov [NP_D + 4], ax
    mov ax, [si - 2]
    mov bl, [si - 4]
    mov di, 6                   ; the light as displayed (NP_DISP)
    call nv_bdw
.mk:
    call nv_eff
    or al, al
    jnz .on
    cmp byte [NV + NVB_MODE], NM_SPOOL
    jne .x
    test byte [NV + NVB_FLAGS], NVF_OVERLAY
    jz .x
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .x
.on:
    call nv_dirs0
    jc .x
    mov byte [NP_W4 + 1], 1     ; the area's items size the squares
    mov es, [NP_OWN]
    mov byte [es:nv_mskip], 0FFh
    mov al, [NV + NVB_SEL]
    mov ah, NV_MKSQUARE
    mov si, NP_DISP
    mov di, 6
    call nv_marks
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    xor al, al
    call nv_navx
    jmp short nv_big
.x:
    mov byte [NP_NM], 0
    call nv_big                 ; no overlay: a large station still says NAVX,
    mov es, [NP_OWN]            ; and so does a PLANET's backdrop - its phase is
    mov es, [es:rr_ctx + RRC_SCENE] ; read under the flag alone (a drop-out drew
    jc .nx                      ; the half disc, 17.9)
    cmp byte [es:RRSC_BD + RRSB_KIND], RRBD_PLANET
    jne .xx
.nx:
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    xor al, al
    jmp nv_navx
.xx:
    ret

; nv_big - THE LOCAL OBJECT CLOSE UP (17.4, 17.9): no enemy, and inside
; DOCK_HU: object 1 LARGE, grown by g = gmax (DOCK_HU - lrange) / DOCK_HU
; (RRSOL_BIG | g << RRSOL_GSH; gmax NV_BIGG_MONO on CGA and Hercules,
; NV_BIGG_PLANAR on the planar card: N3's measured fit, 17.9.1). -> CF=1 when
; it grew one (the packet then needs RRSF_NAVX)
nv_big:
    test byte [FS_flags], FSF_ENEMY
    jnz .n
    cmp byte [FS_lkind], 0
    je .n
    mov ax, NV_DOCK_HU
    sub ax, [FS_lrange]
    jbe .n
    mov es, [NP_OWN]
    mov cx, NV_BIGG_MONO
    cmp byte [es:G(RRG_FMT)], RRF_PLANAR16
    jne .g
    mov cx, NV_BIGG_PLANAR
.g:
    mul cx
    mov cx, NV_DOCK_HU
    div cx
    or al, al
    jz .n
    shl al, 1
    shl al, 1
    or al, RRSOL_BIG
    mov es, [es:rr_ctx + RRC_SCENE]
    cmp byte [es:RRSC_NOBJ], 2
    jb .n
    or [es:RRSC_OBJ + RRSO_SIZE + RRSO_LEVEL], al
    or byte [es:RRSC_FLAGS], RRSF_NAVX
    stc
    ret
.n:
    clc
    ret

; nv_dirs0 - the direction tables for P, unless an area is being built
; (they are its scratch then): CF=1, none
nv_dirs0:
    cmp word [NP_TAG], 'NP'
    je .v
    cmp word [NP_BTAG], 'AB'
    jne .b
    stc
    ret
.b:
    push es
    mov es, [NP_OWN]
    call nv_dirs
    pop es
.v:
    mov ax, [NV + NVB_P]        ; (valid for this P: else the next tick
    cmp ax, [NP_P]              ; builds them)
    jne .n
    mov ax, [NV + NVB_P + 2]
    cmp ax, [NP_P + 2]
    jne .n
    mov ax, [NV + NVB_P + 4]
    cmp ax, [NP_P + 4]
    jne .n
    clc
    ret
.n:
    stc
    ret

; nv_navx - AL = RRSNX_FLAGS: the marker list NP_MK (NP_NM of them) into
; the packet's NAV extension. ES = SCENE
nv_navx:
    mov [es:RRSNX + RRSNX_FLAGS], al
    mov al, [NP_NM]
    mov [es:RRSNX + RRSNX_NMARK], al
    xor ax, ax
    mov [es:RRSNX + RRSNX_SUBX], ax
    mov [es:RRSNX + RRSNX_SUBW], ax
    mov si, NP_MK
    mov di, RRSNX + RRSNX_MARK
    mov cx, NV_MAX_MARK * RRSNM_SIZE / 2
    cld
    rep movsw
    ret

; --- JUMP ---------------------------------------------------------------------
nv_fjump:
    push es
    mov es, [es:rr_ctx + RRC_SDS]
    mov al, [es:RR_OPT_OFF + RRO_ILACE]
    pop es
    mov es, [es:rr_ctx + RRC_SCENE]
    mov ah, RRSF_EXT | RRSF_NAVX
    or al, al
    jz .f
    or ah, RRSF_ILACE
.f:
    mov [es:RRSC_FLAGS], ah
    inc word [es:RRSC_SEQ]
    mov word [es:RRSC_LIGHT], NV_LIGHT0
    mov word [es:RRSC_LIGHT + 2], NV_LIGHT1
    mov word [es:RRSC_LIGHT + 4], NV_LIGHT2
    xor ax, ax
    mov [es:RRSC_NOBJ], al
    mov [es:RRSC_BD + RRSB_KIND], ax    ; (and NBLOB)
    mov byte [es:RRSC_NDUST], NV_JDUST
    mov [es:RRSC_NLINE], al
    mov [es:RRSC_YAW], ax
    mov [es:RRSC_PITCH], ax
    mov [es:RRSC_ROLL], ax
    mov [es:RRSC_FLASH], ax
    mov [es:RRSC_NMARK], al
    mov ax, [NV + NVB_JT]       ; MOVE: the ease since the last packet,
    or ax, ax                   ; rrnav.jump_move(min(63, df >> 3))
    jz .mv
    cmp ax, [NV + NVB_JN]
    jbe .m0
    mov ax, [NV + NVB_JN]
.m0:
    mov dl, ah
    xor dh, dh
    mov ah, al
    xor al, al
    div word [NV + NVB_JN]
    cmp ax, 256
    jbe .m1
    mov ax, 256
.m1:
    mov bx, ax
    shl bx, 1
    push es
    mov es, [NP_OWN]
    mov ax, [es:nv_ease + bx]
    pop es
.mv:
    mov bx, ax
    sub ax, [NP_FPREV]
    jae .m2
    xor ax, ax
.m2:
    mov [NP_FPREV], bx
    mov cl, 3
    shr ax, cl
    cmp ax, 63
    jbe .m3
    mov ax, 63
.m3:
    shl ax, 1
    shl ax, 1
    mov [es:RRSC_MOVE], ax
    ; the destination: a disc once it is one (its true sky, near), else the
    ; selection's mark; the dust STREAKS while its tangent is under
    ; NV_STREAK_T (then dots: N3's measured costs, 17.9.1)
    mov byte [NP_W4], RRSNXF_STREAK
    mov bl, [NV + NVB_DEST]
    xor bh, bh
    mov [NP_AP], bx             ; the mark's selection: the destination
    call nv_ddisc
    jc .mk
    push es
    mov es, [NP_OWN]
    cmp dx, [es:nv_strk]        ; (by adapter: nv_pgeo)
    pop es
    jb .ds
    mov byte [NP_W4], 0
.ds:
    mov byte [NP_AP], 0FFh      ; a disc: no mark for it
.mk:
    mov byte [NP_W4 + 1], 0     ; no item sizes a mark
    mov al, [NV + NVB_DEST]     ; a destination drawn as a disc is no mark
    cmp byte [NP_AP], 0FFh
    je .sk
    mov al, 0FFh
.sk:
    mov es, [NP_OWN]
    mov [es:nv_mskip], al
    mov bl, [NV + NVB_DEST]     ; the destination's entry at the direction the
    xor bh, bh                  ; jump shows it (N6; the table is the tick's
    call nv_jdir                ; cosmetic round robin, rewritten every tick)
    mov di, bx
    shl di, 1
    mov ax, di
    shl di, 1
    shl di, 1
    add di, ax
    add di, NP_TRUE
    call nv_cp3
    mov al, [NP_AP]
    mov ah, NV_MKGLARE
    mov si, NP_TRUE
    mov di, 10
    call nv_marks
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov al, [NP_W4]
    jmp nv_navx

; nv_dpin - AL = the drop-out's PINNED body (rrnav.drop_pin): here when it
; is a body, else - an abort, an interception - the destination when it is
; one (N6: the jump drew it, so it stays where it was drawn), else 0FFh.
; DS = STATE, ES = ours. Clobbers BX SI
nv_dpin:
    mov al, [NV + NVB_HERE]
    call .b
    jnc .x
    mov al, [NV + NVB_DEST]
    call .b
    jnc .x
    mov al, 0FFh
.x:
    ret
.b:
    cmp al, 0FFh
    je .n
    mov bl, al
    xor bh, bh
    call nv_poi
    mov al, [si + 5]
    call nv_class
    mov al, bl
    jne .n
    clc
    ret
.n:
    stc
    ret

; nv_cp3 - SI -> 3 dw -> DI (both STATE). Keeps BX DX SI
nv_cp3:
    mov ax, [si]
    mov [di], ax
    mov ax, [si + 2]
    mov [di + 2], ax
    mov ax, [si + 4]
    mov [di + 4], ax
    ret

; nv_jdir - BX = the destination: SI -> the direction the jump SHOWS it at
; (rrnav.jump_dir, N6): its item's in the area the jump left, when it was
; one (that area is the block's until the drop-out publishes the next), else
; its true one (NP_TRUE). Keeps BX
nv_jdir:
    call nv_tptr
    mov cl, [NV + NVB_NITEM]
    xor ch, ch
    jcxz .x
    push si
    mov si, NV + NVB_ITEM
.f:
    cmp [si], bl
    je .got
    add si, NV_ITEMSZ
    loop .f
    pop si
.x:
    ret
.got:
    add si, 4
    add sp, 2
    ret

; nv_ddisc - BX = a POI: the backdrop at the near ceiling when it is a disc,
; its TRUE tangent and the direction the jump shows it at (nv_jdir) - the
; jump's destination, and the body arrived at through the drop-out (N6). ES
; = SCENE. CF=0: drawn, DX = its tangent
nv_ddisc:
    cmp byte [NP_HAS + bx], 0
    je .no
    call nv_poi
    mov al, [si + 5]
    push es
    mov es, [NP_OWN]
    call nv_class
    pop es
    jne .no
    call nv_tptr
    push bx
    push ax
    mov bx, [si + 8]
    mov ah, 1
    call nv_dtan
    mov dx, ax                  ; DX = t, drawn
    pop ax
    pop bx
    cmp al, NVK_PLANET
    jne .dk
    cmp dx, NV_T_GLARE
    jb .no
.dk:
    push dx
    call nv_jdir
    mov di, NP_D
    call nv_cp3
    pop ax
    push ax
    mov di, 10                  ; the light as it truly is (NP_TRUE)
    call nv_bdw
    pop dx
    clc
    ret
.no:
    stc
    ret

; nv_bdw - THE BACKDROP: POI BL seen along NP_D (world) at tangent AX; DI =
; the light's table: 6 NP_DISP, 10 NP_TRUE (its bytes a POI). ES = SCENE
nv_bdw:
    mov [NP_W1], ax             ; t
    mov [NP_W2], di
    xor bh, bh
    call nv_poi
    mov al, [si + 8]            ; the ink
    mov [NP_W3 + 1], al
    mov al, [si + 5]
    mov [NP_W3], al             ; the kind
    mov si, NP_D                ; NP_V = it in view space
    call nv_view
    mov al, [NP_W3]
    cmp al, NVK_NEBULA
    jne .sp
    jmp nv_bneb
.sp:
    mov ah, RRBD_SUN
    cmp al, NVK_SUN
    je .k
    mov ah, RRBD_PLANET
.k:
    mov [es:RRSC_BD + RRSB_KIND], ah
    mov byte [es:RRSC_BD + RRSB_NBLOB], 1
    mov di, RRSC_BD + RRSB_BLOB
    mov ax, [NP_V]
    mov [es:di + RRSD_DIR], ax
    mov ax, [NP_V + 2]
    mov [es:di + RRSD_DIR + 2], ax
    mov ax, [NP_V + 4]
    mov [es:di + RRSD_DIR + 4], ax
    mov ax, [NP_W1]
    mov [es:di + RRSD_RADIUS], ax
    mov al, [NP_W3 + 1]
    mov [es:di + RRSD_INK], al
    cmp byte [NP_W3], NVK_PLANET
    jne .x
    mov byte [es:RRSC_BD + RRSB_NIGHTINK], NV_INKNIGHT
    mov word [es:RRSC_BD + RRSB_NIGHTX], 95 << 8 | 57   ; (no light)
    mov byte [es:RRSC_BD + RRSB_PHASE], 0
    mov bl, [SY + 6]            ; the light, as the table has it
    xor bh, bh
    cmp byte [NP_HAS + bx], 0
    je .x
    mov ax, bx
    mul word [NP_W2 + 0]        ; (the table's stride: 6 or 10)
    jmp short .lt
.x:
    ret
.lt:
    mov si, NP_DISP
    cmp word [NP_W2], 6
    je .l6
    mov si, NP_TRUE
.l6:
    add si, ax
    push si
    mov bx, FS_WX               ; night = ((-L.x) >> 7, L.y >> 7), L the
    call nv_wcol                ; light in the player's frame
    neg ax
    mov cl, 7
    sar ax, cl
    mov [NP_U], ax
    pop si
    push si
    mov bx, FS_WX + 2
    call nv_wcol
    mov cl, 7
    sar ax, cl
    mov [NP_U + 2], ax
    mov bx, [NP_U]              ; |nx| + |ny| < 8: (57, 95)
    or bx, bx
    jns .a1
    neg bx
.a1:
    mov dx, ax
    or dx, dx
    jns .a2
    neg dx
.a2:
    add bx, dx
    cmp bx, 8
    jb .ph
    mov ax, [NP_U]
    call nv_c127
    mov [es:RRSC_BD + RRSB_NIGHTX], al
    mov ax, [NP_U + 2]
    call nv_c127
    mov [es:RRSC_BD + RRSB_NIGHTY], al
.ph:
    pop si                      ; PHASE = -((dot14(light, d) 127) >> 14)
    mov di, NP_D
    call nv_dot
    mov cx, 127
    imul cx
    call nv_sar14
    neg ax
    call nv_c127
    mov [es:RRSC_BD + RRSB_PHASE], al
    ret

; nv_c127 - AX clamped to -127..127
nv_c127:
    cmp ax, 127
    jle .a
    mov ax, 127
.a:
    cmp ax, -127
    jge .b
    mov ax, -127
.b:
    ret

; nv_view2 - nv_view's x and y alone (the caller has z). Keeps SI
nv_view2:
    mov bx, FS_WX
    call nv_wcol
    mov [NP_V], ax
    mov bx, FS_WX + 2
    call nv_wcol
    neg ax
    mov [NP_V + 2], ax
    ret

; nv_view - SI -> a world direction -> NP_V = it in view space (to_view:
; the player's frame, y down). Clobbers AX BX CX DX DI
nv_view:
    mov bx, FS_WX
    call nv_wcol
    mov [NP_V], ax
    mov bx, FS_WX + 2
    call nv_wcol
    neg ax
    mov [NP_V + 2], ax
    mov bx, FS_WX + 4
    call nv_wcol
    mov [NP_V + 4], ax
    ret

; nv_bneb - a NEBULA (backdrop_of): U = unit14(e x d), e the axis d is least
; along, V = d x U; its blobs d + (U >> ush) +- (V >> vsh), in view space
nv_bneb:
    mov byte [es:RRSC_BD + RRSB_KIND], RRBD_NEBULA
    mov byte [es:RRSC_BD + RRSB_NBLOB], NV_NBLOB
    push word [NP_V]            ; (the view direction, kept)
    push word [NP_V + 2]
    push word [NP_V + 4]
    xor bx, bx                  ; a = the least |d| (the first)
    mov dx, 7FFFh
    xor si, si
.a:
    mov ax, [NP_D + si]
    or ax, ax
    jns .a1
    neg ax
.a1:
    cmp ax, dx
    jae .a2
    mov dx, ax
    mov bx, si
.a2:
    inc si
    inc si
    cmp si, 6
    jb .a
    xor ax, ax
    mov [NP_R], ax
    mov [NP_R + 2], ax
    mov [NP_R + 4], ax
    mov word [NP_R + bx], 16384
    mov si, NP_R
    mov di, NP_D
    mov bx, NP_U
    call nv_cross
    mov si, NP_U
    call nv_unit
    mov si, NP_D
    mov di, NP_U
    mov bx, NP_R                ; NP_R = V (world)
    call nv_cross
    mov si, NP_U
    call nv_view
    mov ax, [NP_V]              ; NP_U = U in view space
    mov [NP_U], ax
    mov ax, [NP_V + 2]
    mov [NP_U + 2], ax
    mov ax, [NP_V + 4]
    mov [NP_U + 4], ax
    mov si, NP_R
    call nv_view
    mov ax, [NP_V]              ; NP_R = V in view space
    mov [NP_R], ax
    mov ax, [NP_V + 2]
    mov [NP_R + 2], ax
    mov ax, [NP_V + 4]
    mov [NP_R + 4], ax
    pop word [NP_V + 4]
    pop word [NP_V + 2]
    pop word [NP_V]
    mov di, RRSC_BD + RRSB_BLOB
    xor bp, bp                  ; BP = the template's row offset
.b:
    xor si, si
.bc:
    mov ax, [NP_V + si]
    push es
    mov es, [NP_OWN]
    mov cl, [es:nv_nebt + bp]   ; ush: U
    pop es
    mov bx, NP_U
    call .term
    push es
    mov es, [NP_OWN]
    mov cl, [es:nv_nebt + bp + 1]   ; vsh: V
    pop es
    mov bx, NP_R
    call .term
    push di
    add di, si
    mov [es:di + RRSD_DIR], ax
    pop di
    inc si
    inc si
    cmp si, 6
    jb .bc
    push es
    mov es, [NP_OWN]
    mov ax, [es:nv_nebt + bp + 2]
    mov cl, [es:nv_nebt + bp + 4]
    pop es
    mov [es:di + RRSD_RADIUS], ax
    mov [es:di + RRSD_INK], cl
    add di, RRSD_SIZE
    add bp, 5
    cmp bp, NV_NBLOB * 5
    jb .b
    ret
; .term - AX +- ([BX + SI] SAR (CL & 7Fh)) by CL's bit 7; CL & 7Fh = 0: none
.term:
    mov ch, cl
    and cl, 7Fh
    jz .tx
    mov dx, [bx + si]
    sar dx, cl
    test ch, 80h
    jz .tp
    sub ax, dx
    ret
.tp:
    add ax, dx
.tx:
    ret

; nv_marks - THE MARKER LIST (markers()): AL = the selection (0FFh none), AH
; = the style of the rest, SI -> the direction table (DI bytes a POI; a POI
; with NP_HAS 0 has none), NP_W4 + 1 = 1: the area's items size theirs ->
; NP_MK, NP_NM. Candidates: the selection, then by cosine off the nose (the
; lower index of equals), ahead only; MAX_MARK made at most
nv_marks:
    mov es, [NP_OWN]            ; (its scratch: ours)
    mov [es:nv_msel], al
    mov [es:nv_msty], ah
    mov [es:nv_mtab], si
    mov [es:nv_mstr], di
    mov byte [NP_NM], 0
    xor bx, bx                  ; each POI's cosine, and the candidates' mask
    mov word [es:nv_mmask], 0
.z:
    cmp bl, [SY + 3]
    jae .zx
    cmp byte [NP_HAS + bx], 0
    je .zn
    cmp bl, [es:nv_mskip]
    je .zn
    call .dir
    push bx
    mov bx, FS_WX + 4
    call nv_wcol
    pop bx
    mov si, bx
    shl si, 1
    mov [es:nv_fz + si], ax
    cmp ax, NV_FA_ZMIN          ; (51 degrees off the nose: never in a view)
    jge .zc
    cmp bl, [es:nv_msel]
    jne .zn
.zc:
    mov ax, 1
    mov cl, bl
    shl ax, cl
    or [es:nv_mmask], ax
.zn:
    inc bx
    jmp short .z
.zx:
.next:                          ; the next candidate: the selection first
    cmp byte [NP_NM], NV_MAX_MARK
    jae .done
    mov ax, [es:nv_mmask]
    or ax, ax
    jz .done
    mov bl, [es:nv_msel]
    cmp bl, 0FFh
    je .mx
    xor bh, bh
    mov ax, 1
    mov cl, bl
    shl ax, cl
    test [es:nv_mmask], ax
    jnz .got
.mx:
    mov dx, 8000h               ; the largest cosine
    mov bl, 0FFh
    xor cx, cx
.ml:
    cmp cl, [SY + 3]
    jae .mg
    mov ax, 1
    shl ax, cl
    test [es:nv_mmask], ax
    jz .mn
    mov si, cx
    shl si, 1
    mov ax, [es:nv_fz + si]
    cmp bl, 0FFh
    je .mt
    cmp ax, dx
    jle .mn
.mt:
    mov dx, ax
    mov bl, cl
.mn:
    inc cx
    jmp short .ml
.mg:
    xor bh, bh
.got:
    mov ax, 1
    mov cl, bl
    shl ax, cl
    not ax
    and [es:nv_mmask], ax
    call .one
    jmp short .next
.done:
    ret
; .dir - BX = a POI -> SI -> its direction in the table
.dir:
    mov ax, bx
    mul word [es:nv_mstr]
    add ax, [es:nv_mtab]
    mov si, ax
    ret
; .one - BX = a candidate: its mark, if it makes one
.one:
    mov [NP_W1], bx
    call .dir
    call nv_view2               ; NP_V: x, y (down); z the frame's cosine
    mov si, [NP_W1]
    shl si, 1
    mov ax, [es:nv_fz + si]
    mov [NP_V + 4], ax
    mov ax, [NP_V + 4]          ; project_centre: z >= ZMIN, |x| >> 2 < z,
    cmp ax, NV_ZMIN             ; |y| >> 2 < z
    jl .off
    mov cx, ax
    mov ax, [NP_V]
    call .q
    jae .off
    mov ax, [NP_V + 2]
    call .q
    jae .off
    mov ax, [NP_V]              ; x = ((cx16 + 8) >> 4) + w / 2
    mov bx, [NP_FX16]
    call .proj
    mov dx, [NP_VW]
    shr dx, 1
    add ax, dx
    mov [NP_W2], ax
    mov ax, [NP_V + 2]
    mov bx, [NP_FY16]
    call .proj
    mov dx, [NP_VH]
    shr dx, 1
    add ax, dx
    mov [NP_W3], ax
    mov al, NV_MARK_HALF        ; half: the selection's, or round a kept
    mov bx, [NP_W1]             ; body's disc
    cmp bl, [es:nv_msel]
    jne .h1
    mov al, NV_SEL_HALF
.h1:
    xor ah, ah
    mov [NP_U], ax
    cmp byte [NP_W4 + 1], 0
    je .h3
    mov cl, [NV + NVB_NITEM]
    xor ch, ch
    jcxz .h3
    mov si, NV + NVB_ITEM
.h2:
    cmp [si], bl
    je .ht
    add si, NV_ITEMSZ
    loop .h2
    jmp short .h3
.ht:
    mov ax, [si + 2]            ; min(((t fy16) >> 16) + 3, 40)
    mul word [NP_FY16]
    add dx, 3
    cmp dx, NV_MARK_DISC_MAX
    jbe .h4
    mov dx, NV_MARK_DISC_MAX
.h4:
    cmp dx, [NP_U]
    jbe .h3
    mov [NP_U], dx
.h3:
    mov ax, [NP_U]              ; hx = half fx16 / fy16
    mul word [NP_FX16]
    div word [NP_FY16]
    mov [NP_U + 2], ax
    mov ax, [NP_W2]             ; in view: -hx <= x < w + hx, -half <= y <
    mov dx, [NP_U + 2]          ; h + half
    neg dx
    cmp ax, dx
    jl .ov
    neg dx
    add dx, [NP_VW]
    cmp ax, dx
    jge .ov
    mov ax, [NP_W3]
    mov dx, [NP_U]
    neg dx
    cmp ax, dx
    jl .ov
    neg dx
    add dx, [NP_VH]
    cmp ax, dx
    jge .ov
    mov al, [es:nv_msty]
    mov bx, [NP_W1]
    cmp bl, [es:nv_msel]
    jne .st
    mov al, NV_MKSELECT
.st:
    mov ah, byte [NP_U]
    jmp short .put
.ov:                            ; a selection just off the view: on its edge
    mov bx, [NP_W1]
    cmp bl, [es:nv_msel]
    jne .ox
    mov ax, [NP_W2]
    mov dx, [NP_VW]
    sub dx, 5
    call .clamp
    mov [NP_W2], ax
    mov ax, [NP_W3]
    mov dx, [NP_VH]
    sub dx, 5
    call .clamp
    mov [NP_W3], ax
.edge:
    mov al, NV_MKEDGE
    mov ah, 3
.put:                           ; (x, y, half, style, ink, tag)
    mov bl, [NP_NM]
    xor bh, bh
    mov cl, 3
    shl bx, cl
    add bx, NP_MK
    mov cx, [NP_W2]
    mov [bx + RRSNM_X], cx
    mov cx, [NP_W3]
    mov [bx + RRSNM_Y], cx
    mov [bx + RRSNM_HALF], ah
    mov [bx + RRSNM_STYLE], al
    mov cl, NV_INKMARK
    cmp al, NV_MKSQUARE
    je .i
    mov cl, NV_INKGLARE
    cmp al, NV_MKGLARE
    je .i
    mov cl, NV_INKSEL
.i:
    mov [bx + RRSNM_INK], cl
    mov cl, [NP_W1]
    inc cl
    mov [bx + RRSNM_TAG], cl
    inc byte [NP_NM]
.ox:
    ret
.off:                           ; no projection: the selection on the edge
    mov bx, [NP_W1]             ; of the view, by the larger of x and y
    cmp bl, [es:nv_msel]
    jne .ox
    mov ax, [NP_V]
    or ax, ax
    jns .e1
    neg ax
.e1:
    mov cx, [NP_V + 2]
    or cx, cx
    jns .e2
    neg cx
.e2:
    cmp ax, cx
    jae .e3
    mov ax, cx
.e3:
    or ax, ax
    jnz .e4
    inc ax
.e4:
    mov [NP_U], ax              ; m
    mov ax, [NP_VW]
    mov bx, [NP_V]
    call .em
    mov [NP_W2], ax
    mov ax, [NP_VH]
    mov bx, [NP_V + 2]
    call .em
    mov [NP_W3], ax
    jmp .edge
; .em - AX = the view's size, BX = the component -> AX = size / 2 +
; trunc(c (size / 2 - 4) / m)
.em:
    shr ax, 1
    push ax
    sub ax, 4
    imul bx
    idiv word [NP_U]
    pop dx
    add ax, dx
    ret
; .q - AX = x, CX = z -> CF=0 (jae: off) when |x| >> 2 >= z
.q:
    or ax, ax
    jns .q1
    neg ax
.q1:
    shr ax, 1
    shr ax, 1
    cmp ax, cx
    ret
; .proj - AX = a component, CX = z, BX = f16 -> AX = ((trunc(x 4096 / z)
; f16) >> 12 + 8) >> 4. Keeps CX
.proj:
    push cx
    mov dx, 4096
    imul dx
    idiv cx
    imul bx
    mov cl, 4
.p1:
    shl ax, 1
    rcl dx, 1
    dec cl
    jnz .p1
    add dx, 8
    mov cl, 4
    sar dx, cl
    mov ax, dx
    pop cx
    ret
; .clamp - AX into 4 .. DX
.clamp:
    cmp ax, 4
    jge .c1
    mov ax, 4
.c1:
    cmp ax, dx
    jle .c2
    mov ax, dx
.c2:
    ret

; --- THE MESSAGE LINE (17.6) ------------------------------------------------
; RRSI_NOTE with NAV's own serials (80h..FFh; SHL's are under 80h and it
; expires only its own): a refusal or INTERCEPTED for NV_NOTET ticks, else
; the offer, else the selection's line (sel_text), else none. Written only
; when what it shows changes (NP_NKEY): a note is a cockpit redraw
nv_note:
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    cmp byte [es:RRSI + RRSI_NOTE], 0
    jne .own                    ; a note stands (ours, or SHL's: it wins)
    cmp word [NP_NKEY], 0       ; ours was cleared (SHL clears the line as a
    je .own                     ; flying mode begins): said again below
    mov word [NP_NKEY], 0FFFFh
.own:
    mov es, [NP_OWN]
    mov al, [NP_RF]
    or al, al
    jz .e
    mov byte [NP_RF], 0
    xor ah, ah
    mov [NP_NKEY + 2 - 2], ax   ; (a key of its own: 0001..0005)
    jmp short .timed
.e:
    cmp byte [NP_EVT], 0
    je .t
    mov byte [NP_EVT], 0
    mov word [NP_NKEY], 0010h
.timed:
    mov ax, [es:nv_now]
    mov [NP_NT0], ax
    call nv_ntext
    jmp nv_nput
.t:
    mov ax, [NP_NKEY]           ; a timed note still up?
    cmp ax, 0010h
    ja .k
    or ax, ax
    jz .k
    mov ax, [es:nv_now]
    sub ax, [NP_NT0]
    cmp ax, NV_NOTET
    jae .k
    ret
.k:
    xor ax, ax                  ; what it should show now: a HAIL (N6)...
    cmp byte [es:nv_hsaid], 0
    je .k1
    mov ax, 0020h
    jmp short .c
.k1:
    test byte [NV + NVB_FLAGS], NVF_OFFER
    jz .s
    mov al, [NV + NVB_HERE]
    mov ah, 2
    jmp short .c
.s:
    mov bl, [NV + NVB_SEL]
    cmp bl, 0FFh
    je .c
    test byte [NV + NVB_FLAGS], NVF_OVERLAY
    jnz .s1
    cmp byte [NV + NVB_MODE], NM_AREA
    je .c
.s1:
    test byte [NV + NVB_FLAGS], NVF_CONTACT
    jnz .c
    mov al, bl
    mov ah, 1
.c:
    cmp ax, [NP_NKEY]
    je .same
    mov [NP_NKEY], ax
    or ax, ax
    jz nv_nclr
    call nv_ntext
    jmp nv_nput
.x:
    ret

.same:                          ; IN A JUMP the selection's range counts
    cmp ah, 1                   ; down: its line made again every 9 ticks
    jne .x2                     ; and written when it reads otherwise (N6)
    cmp byte [NV + NVB_MODE], NM_JUMP
    jne .x2
    mov ax, [es:nv_now]
    sub ax, [NP_NT0]
    cmp ax, 9
    jb .x2
    mov ax, [es:nv_now]
    mov [NP_NT0], ax
    call nv_ntext
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov si, NP_TXT
    mov di, RRSI + RRSI_NOTET
    mov cx, RRSI_NOTEN / 2
    cld
    repe cmpsw
    je .x2
    jmp nv_nput
.x2:
    ret

; nv_ntext - NP_TXT, NUL-padded, for the key NP_NKEY. ES = ours
nv_ntext:
    push ds
    pop es                      ; (STATE: the text and the record)
    mov di, NP_TXT
    mov cx, RRSI_NOTEN / 2
    xor ax, ax
    cld
    rep stosw
    mov di, NP_TXT
    mov es, [NP_OWN]
    mov ax, [NP_NKEY]
    cmp ax, 0020h               ; a HAIL: <NAME> C:ANSWER (N6)
    jne .ri
    cmp byte [es:nv_hk], RRT_TK_PIRATE
    jne .hs
    mov si, nv_s_krag
    call nv_scopy
    jmp short .ha
.hs:
    mov al, [es:nv_hk + 1]
    call nv_sname
.ha:
    mov si, nv_s_answ
    call nv_scopy
    mov byte [NP_TXT + RRSI_NOTEN - 1], 0
    ret
.ri:
    cmp ax, 0010h
    jne .r
    mov si, nv_s_icpt
    jmp nv_scopy
.r:
    or ah, ah
    jnz .o
    mov si, nv_rftext           ; RF_* n: the n'th of the list
    call nv_snth
    jmp nv_scopy
.o:
    cmp ah, 2
    jne .sel
    mov si, nv_s_enter          ; ENTER:<prompt> <name>
    call nv_scopy
    push ax
    xor bh, bh
    mov bl, al
    call nv_poi
    mov al, [si + 12]
    mov si, nv_prompt
    call nv_snth
    call nv_scopy
    mov byte [di], ' '
    inc di
    pop ax
    jmp nv_sname
.sel:                           ; sel_text: NAME KND 1234K!!
    push ax
    call nv_sname
    mov byte [di], ' '
    inc di
    pop ax
    push ax
    xor bh, bh
    mov bl, al
    call nv_poi
    mov al, [si + 5]
    mov ah, 3
    mul ah
    mov si, ax
    add si, nv_kind3
    mov cx, 3
.k3:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    loop .k3
    mov byte [di], ' '
    inc di
    pop ax
    push ax
    xor bh, bh
    mov bl, al
    call nv_poi                 ; the range: isqrt(|POI - P|^2) / 10
    push si
    mov ax, [si]
    sub ax, [NV + NVB_P]
    mov [NP_V], ax
    mov ax, [si + 2]
    sub ax, [NV + NVB_P + 2]
    mov [NP_V + 2], ax
    mov al, [si + 4]
    cbw
    mov cl, NV_ZSH
    shl ax, cl
    sub ax, [NV + NVB_P + 4]
    mov [NP_V + 4], ax
    mov si, NP_V
    push di
    call nv_sq3
    call nv_isqrt
    pop di
    xor dx, dx
    mov bx, 10
    div bx
    cmp ax, 9999
    jbe .r1
    mov ax, 9999
.r1:
    call nv_sdec
    mov byte [di], 'K'
    inc di
    pop si                      ; the danger of the zone it lies in
    mov ax, [si]                ; the zone at the POI
    mov [NP_R], ax
    mov ax, [si + 2]
    mov [NP_R + 2], ax
    push di
    call nv_zone
    pop di
    cmp al, 24
    jbe .z
    mov byte [di], '!'
    inc di
    cmp al, 64
    jbe .z
    mov byte [di], '!'
    inc di
.z:
    pop ax
    mov byte [NP_TXT + RRSI_NOTEN - 1], 0
    ret

; nv_sname - AL = a POI: its name (the record's, 8 cells, its trailing NULs
; and spaces not) at DS:DI
nv_sname:
    mov bl, [SY + 3]            ; names: after the POIs, zones and tables
    mov bh, 16
    mov al, al
    push ax
    mov al, bl
    mul bh
    mov si, ax
    mov al, [SY + 4]
    mov ah, 8
    mul ah
    add si, ax
    mov al, [SY + 5]
    mov ah, 16
    mul ah
    add si, ax
    pop ax
    xor ah, ah
    mov cl, 3
    shl ax, cl
    add si, ax
    add si, SYP
    mov cx, 8
.l:
    mov al, [si]
    or al, al
    jz .x
    mov [di], al
    inc si
    inc di
    loop .l
.x:
    cmp byte [di - 1], ' '
    jne .y
    dec di
    jmp short .x
.y:
    ret

; nv_snth - AL = n: SI -> the n'th of a list of NUL-ended strings (ES)
nv_snth:
    or al, al
    jz .x
.l:
    cmp byte [es:si], 0
    je .n
    inc si
    jmp short .l
.n:
    inc si
    dec al
    jnz .l
.x:
    ret
; nv_scopy - ES:SI, NUL-ended -> DS:DI. Keeps AX
nv_scopy:
    push ax
.l:
    mov al, [es:si]
    or al, al
    jz .x
    mov [di], al
    inc si
    inc di
    jmp short .l
.x:
    pop ax
    ret
; nv_sdec - AX (< 10000) in decimal at DS:DI, no leading zeros
nv_sdec:
    xor cx, cx
    mov bx, 10
.d:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in CX
    xor dx, dx
    div bx
    push dx
    inc cx
    or ax, ax
    jnz .d
.o:
    pop ax
    add al, '0'
    mov [di], al
    inc di
    loop .o
    ret

; nv_nput - NP_TXT to the note, a fresh NAV serial (and a tone for a
; refusal); nv_nclr - NAV's note off (only NAV's)
nv_nput:
    mov byte [NP_TXT + RRSI_NOTEN - 1], 0
    inc byte [NP_NSER]
    or byte [NP_NSER], 80h
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov si, NP_TXT
    mov di, RRSI + RRSI_NOTET
    mov cx, RRSI_NOTEN / 2
    cld
    rep movsw
    mov al, [NP_NSER]
    mov [es:RRSI + RRSI_NOTE], al
    cmp word [NP_NKEY], 0010h
    jae .x
    push ds                     ; a refusal: its tone
    mov ds, [NP_OWN]
    mov bx, NV_TONEHZ
    mov cx, NV_TONET
    RR_SVC RRSV_TONE
    pop ds
.x:
    ret
nv_nclr:
    mov es, [NP_OWN]
    mov es, [es:rr_ctx + RRC_SCENE]
    mov al, [es:RRSI + RRSI_NOTE]
    test al, 80h
    jz .x
    mov byte [es:RRSI + RRSI_NOTE], 0
.x:
    ret

nv_s_icpt:  db 'INTERCEPTED', 0
nv_s_enter: db 'ENTER:', 0
NV_TONEHZ   equ 220
NV_TONET    equ 6
NV_JDUST    equ 12              ; a jump's dust
NV_BIGG_MONO    equ 4           ; the station's growth at the dock: x1.125 on
NV_BIGG_PLANAR  equ 8           ; CGA and Hercules, x1.25 on the planar card
NV_STREAK_T_CGA  equ 600        ; streaks while the destination's disc is
NV_STREAK_T_HERC equ 840        ; under this tangent (14 degrees is 1024),
NV_STREAK_T_P16  equ 950        ; by adapter (rrnav.NV_STREAK_T)

; --- data: the tables, the pack (rrnav.py emit), R3D's geometry ----------------
%include "rrnav.inc"
%include "rrgeom.inc"
%include "rrtext.inc"
%include "rrnavp.inc"
%include "rrnavp2.inc"
%include "rrnavp3.inc"

; THE REPORT BLOCK (REGULUS-SPEC 17.11): at the image's end, zeroed by the
; loader, for a host; then NAV's own bss
NVR_TICKS   equ 0               ; dw TICKs since the load
NVR_FRAMES  equ 2               ; dw FRAMEs since the load
NVR_KEYS    equ 4               ; dw keys it took from the queue
NVR_LAST    equ 6               ; dw the last of them (int 16h's AX)
NVR_INIT    equ 8               ; db 1: INIT ran
NVR_RESUME  equ 9               ; db RRDF_RESUME as INIT saw it
NVR_OVERLAY equ 10              ; db the overlay flag
NVR_PREV    equ 11              ; db last tick's key bits (the block's keys)
NVR_MODE    equ 12              ; db the mode at its last FRAME
NVR_SIZE    equ 16
nv_rep      equ rr_image_end
nv_inp      equ nv_rep + NVR_SIZE   ; dw the tick's input word
nv_req      equ nv_inp + 2          ; db a mode row asked for, 0FFh none
nv_msel     equ nv_req + 1          ; db nv_marks' selection
nv_msty     equ nv_msel + 1         ; db ...its style
nv_mtab     equ nv_msty + 1         ; dw ...the table
nv_mstr     equ nv_mtab + 2         ; dw ...its stride
nv_mmask    equ nv_mstr + 2         ; dw ...the candidates left
nv_now      equ nv_mmask + 2        ; dw the frame's tick counter
nv_mskip    equ nv_now + 2          ; db a POI nv_marks passes over
nv_fz       equ nv_mskip + 2        ; 16 dw: the frame's cosines
; THE SCREENS' bss (N6: rrnavp*.inc)
nv_fmt      equ nv_fz + 32
nv_cpb      equ nv_fmt + 1
nv_bsh      equ nv_cpb + 1
nv_pink     equ nv_bsh + 1
nv_ppap     equ nv_pink + 1
nv_ik       equ nv_ppap + 1
nv_pp       equ nv_ik + 1
nv_lfont    equ nv_pp + 1
nv_link1    equ nv_lfont + 1
nv_link2    equ nv_link1 + 1
nv_lpap     equ nv_link2 + 1
nv_lskip    equ nv_lpap + 1
nv_fstg     equ nv_lskip + 1
nv_fpara    equ nv_fstg + 1
nv_fany     equ nv_fpara + 1
nv_fdraw    equ nv_fany + 1
nv_fstop    equ nv_fdraw + 1
nv_fopt     equ nv_fstop + 1
nv_tdm      equ nv_fopt + 1
nv_pnpg     equ nv_tdm + 1
nv_ppage    equ nv_pnpg + 1
nv_pchoice  equ nv_ppage + 1
nv_pnopt    equ nv_pchoice + 1
nv_pform    equ nv_pnopt + 1
nv_psit     equ nv_pform + 1
nv_ppoi     equ nv_psit + 1
nv_pkind    equ nv_ppoi + 1
nv_pkid     equ nv_pkind + 1
nv_pser     equ nv_pkid + 1
nv_vst      equ nv_pser + 1
nv_fbase    equ nv_vst + 1
nv_cdir     equ nv_fbase + 1
nv_pgen     equ nv_cdir + 1
nv_pdis     equ nv_pgen + 1
nv_lhere    equ nv_pdis + 1
nv_lcon     equ nv_lhere + 1
nv_hsaid    equ nv_lcon + 1
nv_tfr      equ nv_hsaid + 1
nv_ffr      equ nv_tfr + 1
nv_dsc      equ nv_ffr + 1
nv_dnb      equ nv_dsc + 1
nv_dnr      equ nv_dnb + 1
nv_dnp      equ nv_dnr + 1
nv_dpb      equ nv_dnp + 1
nv_drr      equ nv_dpb + 1
nv_dst      equ nv_drr + 1
nv_darm     equ nv_dst + 1
nv_mst      equ nv_darm + 1
nv_mcho     equ nv_mst + 1
nv_mold     equ nv_mcho + 1
nv_mrw      equ nv_mold + 1
nv_mpt      equ nv_mrw + 1
nv_mil      equ nv_mpt + 1
nv_mjump    equ nv_mil + 1
nv_pc       equ nv_mjump + 1
nv_pxor     equ nv_pc + 1
nv_lmode    equ nv_pxor + 1
nv_kany     equ nv_lmode + 1
nv_pad      equ nv_kany + 1
nv_bmask    equ nv_pad + 1
nv_stride   equ nv_bmask + 2
nv_pg0      equ nv_stride + 2
nv_pg1      equ nv_pg0 + 2
nv_ly       equ nv_pg1 + 2
nv_cols     equ nv_ly + 2
nv_px       equ nv_cols + 2
nv_py       equ nv_px + 2
nv_pw       equ nv_py + 2
nv_ph       equ nv_pw + 2
nv_psrc     equ nv_ph + 2
nv_psst     equ nv_psrc + 2
nv_r        equ nv_psst + 2
nv_s        equ nv_r + 2
nv_rows     equ nv_s + 2
nv_lw       equ nv_rows + 2
nv_lr0      equ nv_lw + 2
nv_lpt      equ nv_lr0 + 2
nv_lsplit   equ nv_lpt + 2
nv_fsi      equ nv_lsplit + 2
nv_fval     equ nv_fsi + 2
nv_fcw      equ nv_fval + 2
nv_flab     equ nv_fcw + 2
nv_ttl      equ nv_flab + 2
nv_tlo      equ nv_ttl + 2
nv_fskip    equ nv_tlo + 2
nv_bx       equ nv_fskip + 2
nv_by       equ nv_bx + 2
nv_bw       equ nv_by + 2
nv_bn       equ nv_bw + 2
nv_ppic     equ nv_bn + 2
nv_lvn      equ nv_ppic + 2
nv_sv       equ nv_lvn + 2
nv_cseg     equ nv_sv + 2
nv_cbk      equ nv_cseg + 2
nv_cofs     equ nv_cbk + 2
nv_crem     equ nv_cofs + 2
nv_pt0      equ nv_crem + 2
nv_hk       equ nv_pt0 + 2
nv_hdue     equ nv_hk + 2
nv_qsi      equ nv_hdue + 2
nv_mt       equ nv_qsi + 2
nv_mc       equ nv_mt + 2
nv_ms       equ nv_mc + 2
nv_fa       equ nv_ms + 2
nv_fcx      equ nv_fa + 2
nv_fcy      equ nv_fcx + 2
nv_dcx      equ nv_fcy + 2
nv_dy       equ nv_dcx + 2
nv_dsrc     equ nv_dy + 2
nv_dyy      equ nv_dsrc + 2
nv_dlen     equ nv_dyy + 2
nv_ml0      equ nv_dlen + 2
nv_mcy      equ nv_ml0 + 2
nv_mz       equ nv_mcy + 2
nv_mrisk    equ nv_mz + 2
nv_mjt      equ nv_mrisk + 2
nv_mrng     equ nv_mjt + 2
nv_mq       equ nv_mrng + 2
nv_qx       equ nv_mq + 2
nv_qy       equ nv_qx + 2
nv_qx2      equ nv_qy + 2
nv_cx0      equ nv_qx2 + 2
nv_cy0      equ nv_cx0 + 2
nv_cr       equ nv_cy0 + 2
nv_lx0      equ nv_cr + 2
nv_ly0      equ nv_lx0 + 2
nv_ldx      equ nv_ly0 + 2
nv_ldy      equ nv_ldx + 2
nv_cgat     equ nv_ldy + 2
nv_tb       equ nv_cgat + 16
nv_nbuf     equ nv_tb + 34
nv_dbuf     equ nv_nbuf + 10
nv_lvb      equ nv_dbuf + 32
nv_mblk     equ nv_lvb + 64
nv_zero     equ nv_mblk + 128
nv_lmask    equ nv_zero + 90
nv_gly      equ nv_lmask + 768
nv_ppid     equ nv_ppic + 1
nv_strk     equ nv_gly + 512        ; dw NV_STREAK_T for this adapter
nv_cgak     equ nv_strk + 2         ; dw nv_cgat's colours (nv_ik, nv_pp)
nv_mrect    equ nv_cgak + 2         ; 4 dw: the message slot's box
nv_vback    equ nv_mrect + 8        ; db 1: a viewfinder just closed
nv_pdws     equ nv_vback + 1        ; db the POI the crosshair dwells on
nv_pdw0     equ nv_pdws + 1         ; dw ...since this tick
NV_BSS      equ nv_pdw0 + 2 - rr_image_end
    RR_MODULE_END NV_BSS
