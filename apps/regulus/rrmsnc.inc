; =============================================================================
; os8088 - apps/regulus/rrmsnc.inc - THE MISSIONS' SHARED CODE (REGULUS-SPEC
; 24): the LOG (RRRN_MSN, 24.3), the one TIER RULE (ms_scale, 24.8), STANDING
; (ms_stand, ms_rep, 24.10), the endings (ms_end, 24.7) and - MS_PLACE - the
; pool's records, PLACEMENT (24.4) and acceptance. SHARED SOURCE, %included by
; every module that reads or writes the log (STN's talk ops, eject and board, NAV's steps, SCR's page); what that holds twice is counted (3.1).
; tools/rrmsn.py is NORMATIVE; t_regulus_msn and regulus-msn-exact hold this
; code to it.
; DS = the including module (its scratch below), ES = STATE throughout. NAV
; (DS = STATE) calls through MSCALL, which swaps them.
; MS_PLACE: placement (in_hops, in_hash: rrhops.inc). MS_OWNDIST: in_dist is
; ours (a module without rrintel.inc). MS_RAM alone: THE RUN'S RAM read
; (ms_ram, ms_load) and nothing that advances the log (SCR's page).
; MS_NOEND: no ms_end, no ms_sfree (SCR, which only abandons: NAV's, through
; rrnavx.inc's nvx_mend, 17.21.1 - RR_ABI 152). MS_ENDNAV: no ms_end,
; ms_sfree or ms_sfind (STN, which far-calls NAV's through rrnavx.inc's peer
; rows - NAV LOADED in the hold's row, the one STN runs in).
; =============================================================================

%include "rrmsngen.inc"         ; (rrmsn.py --emit: the constants, the rivals)
%ifdef MS_PLACE
%define MS_ADV                  ; (placement needs the log's advance)
%endif
%ifdef MS_ADV
%define MS_RAM                  ; (the advance reads the pool: ms_ram, ms_load)
%endif

; the HEADER and the STEP (24.2: 23.3's 16-byte frame)
MD_STEPS    equ 1
MD_FACS     equ 4
MD_TIERS    equ 5
MD_WEIGHT   equ 6
MD_LIMIT    equ 7
MD_SCOPE    equ 8
MD_RIVAL    equ 9
MS_KIND     equ 1
MS_PLACES   equ 2
MS_WHERE    equ 4
MS_FLAGS    equ 5
MS_MODEL    equ 6
MS_SFAC     equ 9
MS_V0       equ 12
MS_V1       equ 14
; the endings (ms_end's AH)
MSX_DONE    equ 0
MSX_FAIL    equ 1
MSX_LAPSE   equ 2
MSX_CANCEL  equ 3
MSX_ABANDON equ 4
%if MS_CONPAY != 125 || MS_CONAB != -1
 %error "rrmsnc: CONTRACTOR's x 5 / 4 and its one point (rrmsn CON_PAY, CON_ABANDON)"
%endif
; THE RUN'S RAM's head (23.14.3; rrenc.inc's EH_*)
MSE_HEAD    equ RRCK_LHEAD
MSE_STATE   equ RRCK_LHEAD + RRE_HSTATE
MSE_NPOOL   equ RRCK_LHEAD + 8
MSE_PTAB    equ RRCK_LHEAD + 10
MSE_END     equ RRCK_LHEAD + 14
MS_NEREC    equ RRST_NAV + 134 + 1  ; (NE_REC: rrnavq.inc, asserted there)
MS_RT       equ RRST_RUN + RRRN_SITES + SI_GENB ; the run-time site records (22.4)

%macro MSCALL 1                 ; NAV: DS = STATE, ES = ours -> the shared
    push ds                     ; code's DS = ours, ES = STATE, and back
    pop es                      ; (flags kept: CF is an answer)
    mov ds, [es:NP_OWN]
    call %1
    push es
    push ds
    pop es
    pop ds
%endmacro

; ms_ent - AL = a log slot -> BX its entry (ES:BX, STATE). Keeps all else
ms_ent:
    push ax
    mov ah, ML_SIZE
    mul ah
    add ax, RRST_RUN + RRRN_MLOG
    xchg ax, bx
    pop ax
    ret

; ms_node - AL = a node -> SI its galaxy record (ES:SI, RRRN_NODES). Keeps
; all else
ms_node:
    push ax
    xor ah, ah
    and al, 1Fh
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, RRST_RUN + RRRN_NODES
    xchg ax, si
    pop ax
    ret

; ms_tier - AL = a node -> CL its tier. Keeps all else
ms_tier:
    push si
    call ms_node
    mov cl, [es:si + 2]
    and cl, 7                   ; (GALVER 4: bits 3, 7 the fuel flags)
    pop si
    ret

; ms_nfac - AL = a node -> AL its holder (a faction 1..6, 0 none). Keeps all
; else
ms_nfac:
    push si
    call ms_node
    mov al, [es:si + 3]
    and al, 7
    pop si
    ret

; ms_end - AL = a slot, AH = an ending (MSX_*): THE ENDING (24.7) - the slot
; freed, every I_MSN<slot> crate taken out of the hold (the SWEEP: RRSL_PSTAT,
; FLT re-derives the load), DONE counted, FAILED and LAPSED said on NAV's
; line (the link's RRSL_LOSS, as a breach's loss is). Keeps all
%ifndef MS_NOEND
%ifndef MS_ENDNAV
ms_end:
    push ax
    push bx
    push si
    push di
    call ms_ent
    call ms_sfree               ; (24.4.5) its MISSION SITE released
    mov word [es:bx], 0
    mov word [es:bx + 2], 0
    mov word [es:bx + 4], 0
    mov word [es:bx + 6], 0
    mov word [es:bx + 8], 0
    add al, MS_IMSN0            ; THE SWEEP
    xor bx, bx
    xor di, di
.s:
    cmp [es:RRST_RUN + RRRN_HOLD + bx], al
    jne .sn
    mov word [es:RRST_RUN + RRRN_HOLD + bx], 0
    inc di
.sn:
    add bx, 2
    cmp bx, 64
    jb .s
    push es
    mov es, [rr_ctx + RRC_SCENE]
    or di, di
    jz .ld
    mov byte [es:RRSL + RRSL_PSTAT], 2
.ld:
    mov si, ms_s_fail
    cmp ah, MSX_FAIL
    je .say
    mov si, ms_s_lapse
    cmp ah, MSX_LAPSE
    jne .ns
.say:
    mov di, RRSL + RRSL_LOSS
    cld
.c:
    lodsb
    stosb
    or al, al
    jnz .c
.ns:
    pop es
    cmp ah, MSX_DONE
    jne .x
    inc byte [es:RRST_RUN + RRRN_MDONE]
    jnz .x
    dec byte [es:RRST_RUN + RRRN_MDONE]
.x:
    pop di
    pop si
    pop bx
    pop ax
    ret

; ms_sfree - ES:BX a log entry: (24.4.5) its step's MISSION SITE RELEASED -
; a SITE step's (RESOLVED, not ANY) run-time site record ML_TPOI & 7, which
; ms_snew made: FREE (22.4: its kind byte 0) - unless its POI is in HERE's
; record: that POI SPENT (the map's diamond in LAB, no arrival; the
; recording LOST, 22.11) and the record HELD, SPENT (SK_MSN | SPENT << 6),
; till the next entry frees it (si_enter), so a remake of HERE (in_resolve's
; si_keep, si_back) puts back the POI the player may still be at - the
; owner's "+NPW[???", 2026-12-12. rrmsn.Run.site_release. Keeps all
ms_sfree:
    push ax
    push cx
    push si
    push di
    mov al, [es:bx + ML_STATE]
    and al, MLS_SITE | MLS_ANY
    cmp al, MLS_SITE
    jne .x
    mov al, [es:bx + ML_TPOI]
    and al, 7
    mov cl, al
    mov ah, SI_RTB
    mul ah
    xchg ax, di
    mov byte [es:MS_RT + 1 + di], 0
    or cl, SI_RT                ; HERE's live SK_MSN POI with the id 80h | r
    mov si, RRST_SYS + 16 + 9   ; (none when the site lies elsewhere): SPENT
    mov ch, [es:RRST_SYS + 3]
.p:
    dec ch
    js .x
    cmp byte [es:si], SI_MSN
    jne .pn
    cmp [es:si + 2], cl
    jne .pn
    or byte [es:si], SIF_SPENT
    or byte [es:RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    mov byte [es:MS_RT + 1 + di], SI_MSN | SI_SPENT << 6    ; (HELD)
.pn:
    add si, 16
    jmp short .p
.x:
    pop di
    pop si
    pop cx
    pop ax
    ret
%endif
%endif

%ifdef MS_ADV
%include "rrhops.inc"
%endif

%ifdef MS_RAM                   ; (SCR's log page: the names, 24.13)
; ms_ram - THE RUN'S RAM (RRSV_RUNRAM; the pool READY, 23.14.3) -> CF=0
; [ms_rs] its segment; CF=1 none. Keeps all
ms_ram:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    RR_SVC RRSV_RUNRAM
    jc .x
    cmp word [es:MSE_HEAD], 'EN'
    jne .no
    cmp byte [es:MSE_STATE], RRES_READY
    jne .no
    mov [ms_rs], es
    mov [ms_ms], dx             ; (23.20) THE MISSION SEGMENT
    clc
    jmp short .x
.no:
    stc
.x:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; ms_load - AL = a pool index, AH = a STEP k of that header (0: the row's
; own record - 23.20: a step has no pool row, it is its header's record +
; 16 x k), DI = 16 bytes of ours -> the record copied there, AX its set's
; word (its offset, bit 0 THE MISSION SEGMENT - ms_seg); CF=1 past the
; pool. Keeps all else (ms_loadh: DI = ms_hdr, AH = 0 - STN's, size pass 3;
; ms_loads: DI = ms_stp, the caller's AH)
%ifdef MS_PLACE
ms_loads:                       ; (DI = ms_stp)
    mov di, ms_stp
    jmp short ms_load
ms_loadh:
    mov di, ms_hdr
    mov ah, 0
%endif
ms_load:
    push bx
    push cx
    push si
    push di
    push es
    mov es, [ms_rs]
    mov cl, ah
    xor ah, ah
    cmp ax, [es:MSE_NPOOL]
    jae .no
    mov bl, 6
    mul bl
    add ax, [es:MSE_PTAB]
    xchg ax, bx
    mov ax, [es:bx]
    mov bx, [es:bx + 2]
    call ms_seg                 ; (ES the record's segment)
    xchg ax, si
    mov al, 16
    mul cl
    add si, ax
    xchg ax, bx                 ; (AX the set's word, its bit kept)
    push ds
    push es
    pop ds
    pop es
    mov cx, 8
    cld
    rep movsw
    push ds
    push es
    pop ds
    pop es
    clc
    jmp short .x
.no:
    stc
.x:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    ret

%endif

; ms_seg - (23.20) AX = a pool row's word or a read list row's place ->
; ES its segment (THE MISSION SEGMENT when bit 0 is set, [ms_ms]; else THE
; RUN'S RAM's home, [ms_rs]), AX less the bit. Keeps all else
ms_seg:
    mov es, [ms_rs]
    test al, RRE_MSEGB
    jz .x
    dec ax
    mov es, [ms_ms]
.x:
    ret

%ifdef MS_NAME
; ms_name - AL = a header's pool index, DI -> 16 bytes of ours: its NAME
; (24.2.2: the set's end less 16 x (k + 1), k the headers before it in its
; set; the set's bytes its READ LIST row's), DI past it; AL the header's
; byte 1 (its steps, its type << 4). CF=1 none ([ms_rs] 0, past the pool,
; no row). SCR's log page and STN's board (24.13, 24.9). Clobbers AX BX CX
; DX SI
ms_name:
    push es
    mov es, [ms_rs]
    xor ah, ah
    cmp word [ms_rs], 0
    je .no
    cmp ax, [es:MSE_NPOOL]
    jae .no
    mov bl, 6
    mul bl
    add ax, [es:MSE_PTAB]
    xchg ax, bx
    mov dx, [es:bx]             ; the header
    mov si, [es:bx + 2]         ; its set (23.20: both words with the bit)
    mov bx, MSE_HEAD + RRE_HLIST    ; the set's READ LIST row (the home's):
    mov al, [es:MSE_HEAD + 3]   ; its bytes
.r:
    or al, al
    jz .no
    cmp [es:bx], si
    je .e
    add bx, 8
    dec al
    jmp short .r
.e:
    mov cx, [es:bx + 2]
    mov ax, dx
    call ms_seg                 ; (ES the set's segment)
    xchg ax, dx
    and si, ~RRE_MSEGB
    add cx, si                  ; CX the set's end
    mov bx, dx
    mov al, [es:bx + 1]
    push ax
    push cx
    lea bx, [si + 8]            ; the headers before it
    xor cx, cx
.c:
    cmp bx, dx
    jae .cd
    mov al, [es:bx]
    and al, 7
    cmp al, MS_TRIGM
    jne .cn
    inc cx
.cn:
    add bx, 16
    jmp short .c
.cd:
    pop si
    inc cx
    mov ax, cx
    mov cl, 4
    shl ax, cl
    sub si, ax
    mov cx, MS_NAMEB
.cp:
    mov al, [es:si]
    inc si
    mov [di], al
    inc di
    loop .cp
    pop ax
    pop es
    ret                         ; (CF=0: the SUB above)
.no:
    stc
    pop es
    ret
%endif

%ifdef MS_ADV
%ifdef MS_PLACE
; ms_chunk - AX = a set's offset in THE RUN'S RAM, CL = a chunk of it, ES =
; STATE: NAV's chunk descriptor (RRNV_ECHK: where in THE RUN'S RAM, packed,
; unpacked - ne_fire's reckoning, 23.14.4) that chunk's, for a station's
; mission talk (24.6 DOCK, 24.9 the board); what it held saved first, once
; (ms_eback puts it back as the talk ends). Keeps BX
ms_chunk:
    push bx
    push cx
    push ax
    mov si, RRST_NAV + RRNV_ECHK
    cmp byte [ms_esv], 0
    jne .s
    mov byte [ms_esv], 1
    mov di, ms_echk
    mov cx, 3
.sv:
    mov ax, [es:si]
    mov [di], ax
    inc si
    inc si
    inc di
    inc di
    loop .sv
.s:
    pop ax
    pop cx
    push es
    push ax                     ; (23.20: the set's word, its bit)
    call ms_seg
    xchg ax, bx
    mov al, [es:bx + 2]         ; the set's chunk table past its records,
    mov ah, 16                  ; the packed streams past that
    mul ah
    add ax, bx
    add ax, 8
    mov di, ax
    mov al, [es:bx + 3]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add ax, di
    xor ch, ch
    jcxz .cd
.ck:
    add ax, [es:di]
    add di, 4
    loop .ck
.cd:
    mov dx, [es:di]
    mov si, [es:di + 2]
    pop cx
    test cl, RRE_MSEGB          ; (23.20: packed's bit 15 THE MISSION SEGMENT's)
    jz .ch
    or dh, RRE_ECHKM >> 8
.ch:
    pop es
    mov [es:RRST_NAV + RRNV_ECHK], ax
    mov [es:RRST_NAV + RRNV_ECHK + 2], dx
    mov [es:RRST_NAV + RRNV_ECHK + 4], si
    pop bx
    ret

; ms_eback - NAV's chunk descriptor put back, if ms_chunk saved it (a talk's
; end). ES = STATE after. Clobbers AX CX SI DI
ms_eback:
    mov es, [rr_ctx + RRC_STATE]
    xor al, al
    xchg al, [ms_esv]
    or al, al
    jz .x
    mov si, ms_echk
    mov di, RRST_NAV + RRNV_ECHK
    mov cx, 3
    cld
    rep movsw
.x:
    ret

; ms_free - -> CF=0 AL = the lowest FREE slot of the player's six (24.5: the
; seventh is the endgame's); CF=1 the log is full. Clobbers BX
ms_free:
    xor al, al
.l:
    call ms_ent
    cmp byte [es:bx + ML_SET], 0
    je .y                       ; (CF=0)
    inc ax
    cmp al, ML_PLAYER
    jb .l
    stc
.y:
    ret

; ms_scale - THE ONE TIER RULE (24.8, rrmsn.scale; the encounters' tier
; scaling calls it too): AX = v, CL = a tier -> AX = v x (4 + tier) / 4, at
; most 65,535. Clobbers DX
ms_scale:
    push bx
    mov bl, cl
    xor bh, bh
    add bx, 4
    mul bx
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    or dx, dx
    jz .x
    mov ax, 0FFFFh
.x:
    pop bx
    ret

; ms_stand - STANDING's one reader (24.10, rrmsn.stand): AL = a faction 1..6
; -> AL its standing, signed (-16..15). Keeps all else
ms_stand:
    push bx
    mov bl, al
    xor bh, bh
    mov al, [es:RRST_RUN + RRRN_STAND - 1 + bx]
    pop bx
    ret

; ms_rep - `rep F D` (24.10, rrmsn.rep): AL = a faction 1..6, AH = a signed
; delta -> its standing moved, clamped to MS_REPMIN..MS_REPMAX. Clobbers AX
ms_rep:
    push bx
    push dx
    mov bl, al
    xor bh, bh
    dec bx
    cmp bl, 6
    jae .x
    mov al, ah
    cbw
    xchg ax, dx
    mov al, [es:RRST_RUN + RRRN_STAND + bx]
    cbw
    add ax, dx
    cmp ax, MS_REPMIN
    jge .a
    mov ax, MS_REPMIN
.a:
    cmp ax, MS_REPMAX
    jle .b
    mov ax, MS_REPMAX
.b:
    mov [es:RRST_RUN + RRRN_STAND + bx], al
.x:
    pop dx
    pop bx
    ret

; ms_inlog - AL = a header's pool index -> CF=1 a slot holds it. Keeps all
ms_inlog:
    push ax
    push bx
    mov ah, al
    xor al, al
.l:
    call ms_ent
    cmp byte [es:bx + ML_SET], 0
    je .n
    cmp [es:bx + ML_HDR], ah
    je .y
.n:
    inc ax
    cmp al, ML_N
    jb .l
    clc
    jmp short .x
.y:
    stc
.x:
    pop bx
    pop ax
    ret

; ms_cand - BX = a node -> CF=1 a candidate of [ms_rel] (NEAR: 1..[ms_arg]
; lanes from the origin; FACTION and RIVAL: held by [ms_arg], not the
; origin) and never the giver's node [ms_giv] (24.4.1 FORWARD ONLY: a
; mission's systems are a path, so a draw is never one it has been in -
; the origin and the giver's are the two it can have), never REGULUS
; (depth 0) and never past MS_MOVEMAX lanes (24.4.1.2: 0FFh, no way, is
; past it too), AH = 1 BACKWARD (deeper than the origin: 24.4.1) - and
; never more than MS_BACKMAX deeper (24.4.1.3: one lane back). Keeps all
; but AX
ms_cand:
    cmp bl, [ms_giv]
    je .no
    mov al, [in_dist + bx]
    cmp al, MS_MOVEMAX
    ja .no
    cmp byte [ms_rel], MW_NEAR
    jne .f
    or al, al
    jz .no
    cmp al, [ms_arg]
    ja .no
    jmp short .y
.f:
    cmp bl, [ms_org]
    je .no
    push si
    mov al, bl
    call ms_nfac
    pop si
    cmp al, [ms_arg]
    jne .no
.y:
    mov al, [ms_dep + bx]
    or al, al                   ; REGULUS: the END MISSION's (25.4), no move's
    jz .no
    push bx
    mov bl, [ms_org]
    sub al, [ms_dep + bx]       ; (the depths' difference)
    pop bx
    mov ah, 0
    jbe .w
    cmp al, MS_BACKMAX          ; (2026-12-12) BACKWARD at most MS_BACKMAX
    ja .no                      ; lanes deeper than the origin (24.4.1.3)
    inc ah
.w:
    stc
    ret
.no:
    clc
    ret

; ms_place - THE NODE (24.4.1, rrmsn.place): [ms_stp] a step, [ms_hdr] its
; header, [ms_org] the origin, [ms_giv] the giver's node, [ms_gfac] its
; holder, DX the draw (DH d, DL d2) -> CF=0 AL = the node, AH = 1 BACKWARD;
; CF=1 no candidate. in_dist the lanes from the origin, after. Clobbers BX
; CX DX SI
ms_place:
    mov [ms_h], dx
    mov al, [es:RRST_RUN + RRRN_GAL + 2]
    call in_hops                ; THE DEPTHS: lanes to REGULUS
    push es
    push ds
    pop es
    mov si, in_dist
    mov di, ms_dep
    mov cx, 16
    cld
    rep movsw
    pop es
    mov al, [ms_org]
    call in_hops
    mov al, [ms_stp + MS_WHERE]
    mov ah, al
    and ah, 1Fh
    mov cl, 5
    shr al, cl
    mov bl, [ms_org]
    cmp al, MW_HERE
    je .one
    mov bl, [ms_giv]
    cmp al, MW_GIVER
    je .one
    mov bl, [es:RRST_RUN + RRRN_GAL + 2]
    cmp al, MW_GOAL
    je .one
    mov [ms_rel], al
    cmp al, MW_RIVAL            ; THE RIVAL (24.4.2): the header's, or the
    jne .f                      ; giver's holder's
    mov ah, [ms_hdr + MD_RIVAL]
    or ah, ah
    jnz .f
    mov bl, [ms_gfac]
    xor bh, bh
    mov ah, [ms_rivalt + bx]
.f:
    mov [ms_arg], ah
    xor cx, cx                  ; CL forward, CH backward
    xor bx, bx
.c:
    cmp bl, [es:RRST_RUN + RRRN_GAL]
    jae .cd
    call ms_cand
    jnc .cn
    inc cl
    or ah, ah
    jz .cn
    dec cl
    inc ch
.cn:
    inc bx
    jmp short .c
.cd:
    or cx, cx
    jz .none
    xor al, al                  ; FORWARD, unless the draw is under BACK_P
    or ch, ch                   ; and one is backward - or none is forward
    jz .fw
    cmp byte [ms_h + 1], MS_BACKP
    jb .bk
    or cl, cl
    jnz .fw
.bk:
    inc ax
    mov cl, ch
.fw:
    mov [ms_back], al
    cmp byte [ms_rel], MW_NEAR
    jne .nr
    mov al, [ms_h]              ; NEAR: the (d2 x n) >> 8'th of the group
    mul cl
    mov cl, ah
    xor bx, bx
.k:
    call ms_cand
    jnc .kn
    cmp ah, [ms_back]
    jne .kn
    or cl, cl
    jz .got
    dec cl
.kn:
    inc bx
    jmp short .k
.nr:
    mov dx, 0FFFFh              ; FACTION, RIVAL: the nearest of the group,
    xor bx, bx                  ; the lowest-numbered of a tie
.m:
    cmp bl, [es:RRST_RUN + RRRN_GAL]
    jae .md
    call ms_cand
    jnc .mn
    cmp ah, [ms_back]
    jne .mn
    mov al, [in_dist + bx]
    cmp al, dl
    jae .mn
    mov dl, al
    mov dh, bl
.mn:
    inc bx
    jmp short .m
.md:
    mov bl, dh
.got:
    mov al, bl
    mov ah, [ms_back]
    clc
    ret
.one:
    mov al, bl
    xor ah, ah
    clc
    ret
.none:
    stc
    ret

%endif

; ms_lanes - AL = the step's node (in_dist from its origin) -> AL its lanes
; (24.7): IN-SYSTEM 0FEh; no limit 0FFh; else lanes + MD_LIMIT, 253 at most.
; Clobbers BX
ms_lanes:
    mov ah, ML_INSYS
    test byte [ms_hdr + MD_SCOPE], MSC_CROSS
    jz .r
    mov ah, ML_NOLIM
    cmp byte [ms_hdr + MD_LIMIT], 0
    je .r
    mov bl, al
    xor bh, bh
    mov ah, [in_dist + bx]
    add ah, [ms_hdr + MD_LIMIT]
    jc .cap
    cmp ah, 253
    jbe .r
.cap:
    mov ah, 253
.r:
    mov al, ah
.r0:
    ret

%ifndef MS_ENDNAV                ; (STN: NAV's, through its peer row)
; ms_sfind - -> CF=0 DI the run-time site table's first FREE record (22.4:
; its kind 0), SI its index; CF=1 the table is full. Keeps all else
ms_sfind:
    mov di, MS_RT
    xor si, si
.l:
    test byte [es:di + 1], 3Fh
    jz .y                       ; (CF=0)
    add di, SI_RTB
    inc si
    cmp si, SI_RTN
    jb .l
    stc
.y:
    ret
%endif

; ms_snew - (24.4.5) A MISSION SITE for the step being put: AH = its node, CH
; its number, [ms_slot], [ms_gfac] the giver's holder, [ms_stp] the step ->
; CF=0 AL = the run-time site record made (22.4: the node; SK_MSN, KNOWN;
; the giver's holder; the slot; the seed in_hash((node << 8 | step << 3 |
; slot) ^ MS_SSALT)'s high byte, MS_MODEL the low - rrmsn.msite_seed), NAV
; asked to show HERE's sites (RRSL_SITE: it appends this one when the node is
; HERE's, nothing otherwise); CF=1 none free.
; Clobbers AX DX
ms_snew:
    push si
    push di
    call ms_sfind
    jc .x
    mov [es:di], ah
    mov byte [es:di + 1], SI_MSN | SI_KNOWN << 6
    mov al, [ms_gfac]
    mov [es:di + 2], al
    mov al, [ms_slot]
    mov [es:di + 3], al
    mov al, ch
    shl al, 1
    shl al, 1
    shl al, 1
    or al, [ms_slot]
    xor ah, MS_SSALT >> 8
    call in_hash
    mov al, [ms_stp + MS_MODEL]
    mov [es:di + 4], ax
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_SITE], RRSIQ_SHOW
    pop es
    xchg ax, si                 ; (AL the record)
    clc
.x:
    pop di
    pop si
    ret

; ms_put - ES:BX an entry, AL = a step number, AH = its node, CL = the
; ordinal; [ms_stp] the step: the step before's MISSION SITE released, the
; step PLACED (24.4.4) - a SITE step's MISSION SITE made, its record the
; place (24.4.5; no record free: the ordinal, as any step), a DOCK resolved
; at once (`giver dock` the giver's station; else 0FFh: a station of its
; node whose holder is the step's faction, or any); its lanes. (MF_ANY marks
; nothing since 2026-12-11: NAV resolves every step to a place, 24.4.4.)
; Clobbers AX CX DX
ms_put:
    call ms_sfree
    mov [es:bx + ML_TNODE], ah
    mov [es:bx + ML_TPOI], cl
    mov ch, al
    test byte [ms_stp + MS_FLAGS], MF_SITE
    jz .d                       ; (2026-12-11: MF_ANY, and a SITE with no
    cmp ah, [es:RRST_RUN + RRRN_NODE]   ; record free - or (2026-12-12, THE
    jne .s                      ; AUDIT TRAIL) on HERE's node with HERE's
    cmp byte [es:RRST_SYS + 3], MS_POIMAX   ; record full, no room for its
    jae .d                      ; POI - are an ORDINAL like any other
.s:
    call ms_snew
    mov ah, [es:bx + ML_TNODE]  ; step, resolved by NAV to a real place, 24.4.4)
    jc .d
    mov [es:bx + ML_TPOI], al
    or ch, MLS_SITE | MLS_RES
.d:
    mov al, [ms_stp + MS_FLAGS] ; (25.4) an END MISSION: the BODY
    test al, MF_FIXED
    jz .df                      ; MS_MODEL of the node, RESOLVED, and its
    or ch, MLS_RES              ; WHERE YOU HAVE BEEN bit cleared so a
    mov cl, [ms_stp + MS_MODEL] ; body visited already fires (ne_entry)
    mov [es:bx + ML_TPOI], cl
    push bx
    mov bl, ah
    xor bh, bh
    shl bx, 1
    mov dx, 0FFFEh
    rol dx, cl
    and [es:RRST_RUN + RRRN_VMAP + bx], dx
    pop bx
.df:                            ; (25.8: NAV's too - a won fight's ms_adv
                                ; places the next body, a lost one again)
    cmp byte [ms_stp + MS_KIND], MS_DOCK
    jne .p
    or ch, MLS_RES
    mov byte [es:bx + ML_TPOI], 0FFh
    cmp byte [ms_stp + MS_WHERE], MW_GIVER << 5 | 1
    jne .p
    mov al, [es:bx + ML_GPOI]
    mov [es:bx + ML_TPOI], al
.p:
%ifdef MS_PLACE
    test ch, MLS_RES            ; (24.4.4, 2026-12-11) A STEP ON HERE'S NODE
    jnz .p1                     ; RESOLVED NOW (STN's placement - NAV's own,
    push ax                     ; a KILL's next step, is ne_mhere's): the
    mov cl, [es:bx + ML_TPOI]   ; offer said that POI (24.9), and the log,
    call ms_res                 ; the map's `!` and {PLACE} agree with it
    jc .p0
    mov [es:bx + ML_TPOI], al
    or ch, MLS_RES
.p0:
    pop ax
.p1:
%endif
    mov [es:bx + ML_STATE], ch
    mov al, ah
    push bx
    call ms_lanes
    pop bx
    mov [es:bx + ML_LANES], al
    ret

%ifdef MS_PLACE
; ms_res - (24.4.4, 2026-12-11) AH = a step's node, CL = its ordinal,
; [ms_stp] the step, ES = STATE -> CF=0 AL = ITS PLACE NOW: AH HERE's node
; (RRRN_NODE), the ordinal mod HERE's system's POIs (RRST_SYS) of the first
; tier that has any - of the step's classes and unvisited (HERE's RRRN_VMAP
; word; a POI past 15 has no bit), of its classes, any unvisited, any
; (rrmsn.resolve; NAV's ne_mres, ne_cls's class) - CF=1 another node, or a
; system of no POI. Keeps all but AX
ms_res:
    cmp ah, [es:RRST_RUN + RRRN_NODE]
    stc
    jne .r
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    call ms_tkn                 ; (24.4.4.1) the targets the OTHER entries hold
    mov bl, ah
    xor bh, bh
    shl bx, 1
    mov di, [es:RRST_RUN + RRRN_VMAP + bx]
    mov dh, 7                   ; THE TIERS: DH bit 0 unvisited, bit 1 of the
.t:                             ; step's classes, bit 2 (24.4.4.1) no target
    ;                             taken - 7..4, then 3..0
    mov ch, 0FFh
    call .c                     ; DL the count
    or dl, dl
    jnz .h
    dec dh
    jns .t
    stc
    jmp short .x
.h:
    mov al, cl
    xor ah, ah
    div dl
    mov ch, ah
    call .c                     ; BL that POI (CF=0)
    xchg ax, bx
.x:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
.r:
    ret
; .c - DH the tier, CH = the k-th wanted (0FFh: count), DI the bits -> CF=0
; BL that POI; CF=1 DL the count. Clobbers AX BX SI
.c:
    push cx
    push bp
    mov bp, di
    xor dl, dl
    xor bx, bx
    mov si, RRST_SYS + 16
.l:
    cmp bl, [es:RRST_SYS + 3]
    jae .cx
    shr bp, 1                   ; (CF its WHERE YOU HAVE BEEN bit)
    jnc .u
    test dh, 1
    jnz .n
.u:
    test dh, 2
    jz .y
    mov al, [es:si + 5]         ; ITS CLASS (ne_cls): the kind - 1, a site's
    dec ax                      ; PC_SITE
    cmp byte [es:si + 5], MS_KNEB
    jbe .k
    test byte [es:si + 9], 15
    jz .k
    mov al, MS_PCSITE
.k:
    mov cl, al
    mov ax, [ms_stp + MS_PLACES]
    shr ax, cl
    test al, 1
    jz .n
.y:
    test dh, 4                  ; (24.4.4.1) no other entry's target
    jz .y1
    mov ax, 1
    mov cl, bl
    shl ax, cl
    test [ms_tkm], ax
    jnz .n
.y1:
    cmp dl, ch
    je .f                       ; (CF=0)
    inc dl
.n:
    inc bx
    add si, 16
    jmp short .l
.cx:
    stc
.f:
    pop bp
    pop cx
    ret

; ms_tkn - (24.4.4.1, 2026-12-12: "two in-system missions ... both
; targeting the same POI") AH = a node, BX = the entry being placed (0: none)
; -> [ms_tkm] a bit a POI 0-15 another live entry holds as its RESOLVED
; step's place on that node (not a SITE's record, a DOCK's 0FFh none:
; rrmsn.taken) - and (24.4.4.2, 2026-12-20) the POI the player is AT, NAV's
; HERE (FNV_HERE; ms_res's node is RRRN_NODE). Clobbers AL DX
ms_tkn:
    push bx
    push cx
    push si
    mov si, bx
    xor dx, dx
    mov cl, [es:RRST_NAV + FNV_HERE]    ; (24.4.4.2) HERE: 0FFh none, no bit
    cmp cl, 16
    jae .h
    inc dx
    shl dx, cl
.h:
    xor al, al
.l:
    call ms_ent
    cmp bx, si
    je .n
    cmp byte [es:bx + ML_SET], 0
    je .n
    cmp ah, [es:bx + ML_TNODE]
    jne .n
    mov cl, [es:bx + ML_STATE]
    and cl, MLS_RES | MLS_SITE
    cmp cl, MLS_RES
    jne .n
    mov cl, [es:bx + ML_TPOI]
    mov bx, 1
    shl bx, cl
    or dx, bx
.n:
    inc ax
    cmp al, ML_N
    jb .l
    mov [ms_tkm], dx
    pop si
    pop cx
    pop bx
    ret

; ms_sanc - (24.9, 24.11; the owner, 2026-12-12) DX = a MISSION SITE's
; seed, ES = STATE -> AL its ANCHOR in HERE's record (22.6, rrsite.anchor_of
; for SK_MSN): the ((seed >> 4) & 0FFh) mod n'th of its n PLANETS and BELTS
; that are no site - ms_res's .c over those classes (MS_PCANCH, in [ms_stp]'s
; places for the call) - none, the sun (0). Keeps all but AX DX
ms_sanc:
    push bx
    push cx
    push si
    push word [ms_stp + MS_PLACES]
    mov word [ms_stp + MS_PLACES], MS_PCANCH
    mov cl, 4
    shr dx, cl
    push dx
    mov dh, 2                   ; (the classes' tier: visited or not)
    mov ch, 0FFh
    call ms_res.c               ; DL the count
    pop ax
    xor ah, ah
    or dl, dl
    jz .z
    div dl
    mov ch, ah
    call ms_res.c               ; BL that POI
    xchg ax, bx
    jmp short .x
.z:
    xor al, al
.x:
    pop word [ms_stp + MS_PLACES]
    pop si
    pop cx
    pop bx
    ret

; ms_offer - AL = a header's pool index, [ms_org] the giver's node, DX the
; draw -> THE OFFER (rrmsn.Run.offer): [ms_hdr], [ms_stp] its step 1, step
; 1's node [ms_otn], its ordinal, BACKWARD, the PAY (24.8: scaled by the
; giver's tier, x (28 + r) / 32, x BACK_MULT backward) and V1 scaled -> CF=1
; step 1 has no place. Clobbers all but DS ES
ms_offer:
    mov [ms_pi], al
    push dx
    call ms_loadh
    mov [ms_soff], ax
    mov al, [ms_pi]
    mov ah, 1                   ; (23.20: step 1, its header's record + 16)
    call ms_loads
    pop dx
    jc .x
    mov al, [ms_org]
    mov [ms_giv], al
    call ms_nfac
    mov [ms_gfac], al
    call ms_place
    jc .x
    test byte [ms_stp + MS_FLAGS], MF_SITE
    jz .ns                      ; (24.4.5) a MISSION SITE: a record free,
    call ms_sfind               ; or NO PLACE FOR IT
    jc .x
.ns:
    mov [ms_otn], ax            ; (and ms_obk)
    mov al, [ms_h]
    and al, 15
    mov [ms_oord], al
    mov al, [ms_org]
    call ms_tier
    mov ax, [ms_hdr + 12]
    call ms_scale
    mov dl, [ms_h]              ; x (28 + r) / 32, r = d2 >> 5
    mov dh, cl
    mov cl, 5
    shr dl, cl
    mov cl, dh
    add dl, MS_PAYR
    xor dh, dh
    mul dx
    mov bx, 5
.s:
    shr dx, 1
    rcr ax, 1
    dec bx
    jnz .s
    or dx, dx
    jnz .cap
    test byte [es:RRST_RUN + RRRN_PERKS + RRPB_CON], RRPM_CON
    jz .bk                      ; (15.10.3) CONTRACTOR: x 5 / 4 (rrmsn
    mov bx, 5                   ; CON_PAY 125)
    mul bx
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    or dx, dx
    jnz .cap
.bk:
%if MS_BACKM != 3
%error "ms_offer's multiplier is 1 + 2 x BACKWARD: MS_BACKM 3 (24.4.1.4)"
%endif
    mov bl, [ms_obk]            ; (24.4.1.4) x 1, or x MS_BACKM 3 BACKWARD
    shl bl, 1                   ; (BH 0: the shift loop's count, or CON's 5;
    inc bx                      ; ms_obk 0 or 1), at most 65,535
    mul bx
    or dx, dx
    jz .p
.cap:
    mov ax, 0FFFFh
.p:
    mov [ms_opay], ax
    mov ax, [ms_hdr + 14]
    call ms_scale
    mov [ms_ov1], ax
    clc
.x:
    ret

; ms_accept - AL = a free slot: the offer [ms_pi] / [ms_o*] TAKEN (24.3) -
; the entry written (the set's id the check), step 1 placed. [ms_gpoi] the
; giver's station (0FFh an encounter's). Clobbers all but DS ES
ms_accept:
    mov [ms_slot], al
    call ms_ent
    push es
    mov ax, [ms_soff]
    call ms_seg                 ; (23.20: the set's segment)
    xchg ax, si
    mov al, [es:si + 1]
    pop es
    mov [es:bx + ML_SET], al
    mov al, [ms_pi]
    mov [es:bx + ML_HDR], al
    mov al, [ms_org]
    mov [es:bx + ML_GNODE], al
    mov al, [ms_gpoi]
    mov [es:bx + ML_GPOI], al
    mov ax, [ms_opay]
    mov [es:bx + ML_PAY], ax
    mov al, [ms_org]
    call in_hops
    mov al, 1
    mov ah, [ms_otn]
    mov cl, [ms_oord]
    jmp ms_put

%endif

; ms_adv - AL = a slot, CL = a step: that step PLACED (`mstep S`; NAV after
; a KILL or GONE step, 24.6) from the last step's node on its own draw
; (24.4.3); no candidate: HERE. NAV (MS_ADV alone) places no draw: a step
; after a KILL or GONE step is `here` or `giver` (the pack's rule, 24.2) -
; the ordinal still the draw's. Clobbers all but DS ES
ms_adv:
    call ms_ram                 ; (NAV asks with no RAM of its own yet)
    jc ms_lanes.r0
    mov [ms_slot], al
    mov [ms_s], cl
    call ms_ent
    mov al, [es:bx + ML_HDR]
    mov ah, 0                   ; (23.20: the header's own record, step 0)
    mov [ms_pi], al
    mov di, ms_hdr
    call ms_load
    mov al, [ms_pi]
    mov ah, [ms_s]              ; (23.20: the header's record + 16 x the step)
    mov di, ms_stp
    call ms_load
    mov al, [es:bx + ML_TNODE]
    mov [ms_org], al
    mov al, [es:bx + ML_GNODE]
    mov [ms_giv], al
    call ms_nfac
    mov [ms_gfac], al
    mov ah, [ms_org]            ; w = origin << 8 | S << 3 | k, XOR 8000h
    mov al, [ms_s]
    mov cl, 3
    shl al, cl
    or al, [ms_slot]
    xor ah, 80h
    call in_hash
    xchg ax, dx
%ifdef MS_PLACE
    push bx
    call ms_place
    pop bx
    jnc .p
    mov al, [ms_org]
%else
    mov [ms_h], dx
    mov al, [ms_org]
    call in_hops                ; (the lanes, from the origin)
    mov al, [ms_org]
    cmp byte [ms_stp + MS_WHERE], MW_GIVER << 5
    jb .p
    mov al, [ms_giv]
%endif
.p:
    mov ah, al
    mov al, [ms_s]
    mov cl, [ms_h]
    and cl, 15
    jmp ms_put
%endif

%ifndef MS_NOEND
%ifndef MS_ENDNAV
ms_s_fail:  db 'MISSION FAILED', 0
ms_s_lapse: db 'MISSION LAPSED', 0
%endif
%endif
%ifdef MS_RAM
ms_rs:      dw 0                ; THE RUN'S RAM's segment (the home)
ms_ms:      dw 0                ; (23.20) THE MISSION SEGMENT
ms_hdr:     times 16 db 0       ; a header, a step: copies (ms_load)
%endif
%ifdef MS_ADV
MS_RIVALS                       ; ms_rivalt (rrmsngen.inc)
ms_stp:     times 16 db 0
ms_h:       dw 0                ; the draw (d2, d)
ms_pi:      db 0                ; the header's pool index
ms_slot:    db 0
ms_s:       db 0
ms_org:     db 0                ; the origin, the giver's node and holder
ms_giv:     db 0
ms_gfac:    db 0
%ifdef MS_OWNDIST
in_dist:    times 32 db 0
%endif
%endif
%ifdef MS_PLACE
ms_dep:     times 32 db 0       ; the nodes' depths (lanes to REGULUS)
ms_tkm:     dw 0                ; (24.4.4.1) the targets taken (ms_tkn)
ms_soff:    dw 0                ; the header's set (its offset in THE RUN'S RAM)
ms_opay:    dw 0                ; THE OFFER: the pay, V1 scaled,
ms_ov1:     dw 0
ms_otn:     db 0                ;   step 1's node, BACKWARD, the ordinal
ms_obk:     db 0
ms_oord:    db 0
ms_gpoi:    db 0FFh               ; the giver's station
ms_rel:     db 0                ; ms_cand's relation and argument
ms_arg:     db 0
ms_back:    db 0
ms_esv:     db 0                ; (ms_chunk) NAV's chunk descriptor saved,
ms_echk:    times 3 dw 0        ;   and what it held
%endif
