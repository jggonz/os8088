; =============================================================================
; os8088 - apps/regulus/rrpod.inc - THE PODS, SCR's half (Wave H6, RR_ABI 73,
; REGULUS-SPEC 19.10; rrship.py's pod_take, here_sweep, pod_lines and
; kill_cargo are normative)
;
; Outside the tick, every SYSTEM frame of a RUN (nv_pods): HERE follows the
; pod - a LIVE | POD | HERE loot record whose group has no pod thing standing
; loses HERE (the area was left; the record outlives it); then THE PICK-UP -
; a TK_POD thing whose TF_IN is set, the ship under the docking speed and
; out of contact: its stacks into the hold by hold_put, one at a time and
; only WHOLE; a stack taken frees its record; RRSL_PSTAT 2 (FLT re-derives
; the cargo's load), RRSL_PICK the thing + 1 when all of it was taken, and
; the note CARGO TAKEN or HOLD FULL. One answer a pod a visit: the latch
; re-arms when the ship is inside no pod. Nothing waits while the link
; holds a request FLT's tick has not taken.
;
; And S's scan of a pod (19.10): with no POI selected, the nearest pod
; inside 2 km - the CARGO POD entry in the console form, its CARGO lines
; (one a stack, 4 ORE  8T) made here as the form's LIVE fields.
; =============================================================================
%include "rrloadt.inc"

SCP_LOOT    equ RRST_RUN + RRRN_LOOT
SCP_HOLD    equ RRST_RUN + RRRN_HOLD
SCP_SHIP    equ RRST_RUN + RRRN_SHIP
SCP_PODS    equ RRST_RUN + RRRN_PODS
SCP_PEND    equ SCP_PODS + RRPOD_N * RRPOD_ENT

; nv_pods - every SYSTEM frame (sc_frame). Clobbers everything but DS
nv_pods:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov al, [es:RRSL + RRSL_POD]
    or al, [es:RRSL + RRSL_PICK]
    or al, [es:RRSL + RRSL_PSTAT]
    or al, [es:RRSL + RRSL_SALV]
    or al, [es:RRSL + RRSL_PODB]
    pop es
    jnz .x                      ; (a request FLT's tick has not yet taken)
    call nv_plist               ; (RR_ABI 104) the system's pods
    jc .x                       ; (one put back: the rest a frame later)
    call nv_breach
    jc .x                       ; (a section lost: the rest a frame later)
    call nv_psweep
    jmp nv_ptake                ; (SALVAGE is the key's: nv_ksalv, 12.10.10)
.x:
    ret

; nv_plist - THE SYSTEM'S PODS (RR_ABI 104, REGULUS-SPEC 19.10.5; rrship.
; pods_sync is normative): the RUN block's list follows the area's pods -
; 1. an IN entry not of HERE goes OUT (the area was left); with HERE a POI,
; 2. an IN entry whose pod stands no more is dropped (the rest move up),
; 3. a standing pod's entry of HERE is IN - none, a new one at the end (the
; list full: the oldest dropped first), 4. a thing empty, the first OUT entry
; of HERE is IN and PUT BACK (the link's RRSL_PODB; an eject's group's loot
; records HERE again). ES = STATE. CF=1: one put back. Clobbers AX BX CX DX
; SI DI
nv_plist:
    mov dl, [es:NV + NVB_HERE]
    mov di, SCP_PODS
    mov cx, RRPOD_N
.o:
    mov al, [es:di + 1]
    test al, RRPODF_IN
    jz .on
    and al, RRPODF_POI
    cmp al, dl
    je .on
    and byte [es:di + 1], ~RRPODF_IN & 0FFh
.on:
    add di, RRPOD_ENT
    loop .o
    cmp dl, RRPODF_POI
    ja .no                      ; (open space: never listed)
    mov di, SCP_PODS            ; 2.
.d:
    cmp byte [es:di], 0
    je .d9
    test byte [es:di + 1], RRPODF_IN
    jz .dn
    mov si, FS_thing
.dt:
    cmp byte [es:si + FST_tkind], FTK_POD
    jne .dt1
    call nv_plsame
    je .dn                      ; (it stands)
.dt1:
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .dt
    call nv_pldel
    jmp short .d
.dn:
    add di, RRPOD_ENT
    cmp di, SCP_PEND
    jb .d
.d9:
    mov si, FS_thing            ; 3.
.t:
    cmp byte [es:si + FST_tkind], FTK_POD
    jne .tn
    mov di, SCP_PODS
.te:
    cmp byte [es:di], 0
    je .tnew
    mov al, [es:di + 1]
    and al, RRPODF_POI
    cmp al, dl
    jne .te1
    call nv_plsame
    je .tin
.te1:
    add di, RRPOD_ENT
    cmp di, SCP_PEND
    jb .te
    mov di, SCP_PODS            ; full: the oldest dropped
    call nv_pldel
    mov di, SCP_PEND - RRPOD_ENT
.tnew:
    mov al, [es:si + FST_tloot]
    mov ah, dl
    mov [es:di], ax
    mov al, [es:si + FST_tsrc]
    mov [es:di + 2], al
    mov ax, [es:si + FST_tseed]
    mov [es:di + 3], ax
.tin:
    or byte [es:di + 1], RRPODF_IN
.tn:
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .t
    mov si, FS_thing            ; 4.
.e:
    cmp byte [es:si + FST_tkind], 0
    je .re
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .e
.no:
    clc
    ret
.re:
    mov di, SCP_PODS
.r:
    cmp byte [es:di], 0
    je .no
    cmp [es:di + 1], dl         ; (of HERE and OUT)
    je .rq
    add di, RRPOD_ENT
    cmp di, SCP_PEND
    jb .r
    jmp short .no
.rq:
    or byte [es:di + 1], RRPODF_IN
    mov al, [es:di]
    mov ah, [es:di + 2]
    mov bx, [es:di + 3]
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_PODB], al
    mov [es:RRSL + RRSL_PODB + 1], bx
    mov [es:RRSL + RRSL_PODB + 3], ah
    pop es
    test al, RL_LOOTKILL
    jnz .rx
    xor bx, bx                  ; an eject's: its group's records HERE
.g:
    mov ah, [es:SCP_LOOT + bx + 3]
    mov ch, ah
    and ch, RRLF_LIVE | RRLF_POD
    cmp ch, RRLF_LIVE | RRLF_POD
    jne .gn
    mov cl, 4
    shr ah, cl
    cmp ah, al
    jne .gn
    or byte [es:SCP_LOOT + bx + 3], RRLF_HERE
.gn:
    add bx, 4
    cmp bx, 16 * 4
    jb .g
.rx:
    stc
    ret

; nv_plsame - ES:SI -> a thing, ES:DI -> a list entry: ZF=1 when the entry
; names it (tloot, tsrc, tseed). Clobbers AX
nv_plsame:
    mov al, [es:si + FST_tloot]
    cmp al, [es:di]
    jne .x
    mov al, [es:si + FST_tsrc]
    cmp al, [es:di + 2]
    jne .x
    mov ax, [es:si + FST_tseed]
    cmp ax, [es:di + 3]
.x:
    ret

; nv_pldel - ES:DI -> a list entry: dropped, the rest moved up, the last
; zeroed. Keeps CX DX SI DI; clobbers AX
nv_pldel:
    push cx
    push si
    push di
    push ds
    push es
    pop ds
    mov si, di
    add si, RRPOD_ENT
    mov cx, SCP_PEND
    sub cx, si
    cld
    rep movsb
    mov cx, RRPOD_ENT
    xor al, al
    rep stosb
    pop ds
    pop di
    pop si
    pop cx
    ret

; nv_ksalv - R, THE SALVAGE KEY (RR_ABI 96, REGULUS-SPEC 12.10.10; the owner:
; "Salvage should be a key"), SYSTEM: in a run (else NOTHING - no note, no
; tone: 17.6.1, the owner retired NO HOLD), nothing while
; the link holds a request FLT's tick has not taken (the press is lost), then
; a debris FIELD's load (nv_fsalvq: inside its reach, under the docking
; speed, out of contact - nv_salv), else here's WRECK or BELT on offer and
; not worked this run (NVF_OFFER, IA_SALVAGE - nv_kwork), else why not
; (12.10.10.1: TOO FAST, TOO FAR, ENEMY NEAR - TO SALVAGE - or NOTHING TO
; SALVAGE; nothing while a load's animation runs)
nv_ksalv:
    mov es, [rr_ctx + RRC_STATE]
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_RUN
    jz .x
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov al, [es:RRSL + RRSL_POD]
    or al, [es:RRSL + RRSL_PICK]
    or al, [es:RRSL + RRSL_PSTAT]
    or al, [es:RRSL + RRSL_SALV]
    pop es
    jnz .x
    push ds
    push ds                     ; (rrnavm.inc: DS = STATE, ES = ours - NAV's
    push es                     ; exports' thunks read through ES, 17.21.1;
    pop ds                      ; ES = STATE again at each way out)
    pop es
    call nv_fsalvq              ; SI -> the field, DL = it + 1
    jnc .fd
    push ax                     ; (AL: why not, 12.10.10.1)
    test byte [NV + NVB_FLAGS], NVF_OFFER
    jz .no
    mov al, [NV + NVB_HERE]
    call nv_pworked             ; (SI -> here's record)
    jc .no
    cmp byte [si + 12], NV_IA_SALVAGE
    mov bx, nv_kwork
    je .go
    call nv_pskim               ; (27.12) a GAS GIANT not skimmed dry: a
    jnc .no                     ; PASS (nv_kskim)
    or ah, ah
    jz .no
    mov bx, nv_kskim
.go:
    push ds
    pop es
    pop cx
    pop ds
    jmp bx
.no:
    push ds
    pop es
    pop ax
    pop ds
    or al, al                   ; (0: a load's animation runs - nothing)
    jz .x
.rf:
    jmp nv_refuse2
.fd:
    push ds
    pop es
    pop ds
    jmp nv_salv
.x:
    ret

; nv_kwork - AL = here, SI -> its record (STATE): a WRECK salvaged or a BELT
; mined (rrship.work_take) - the place's KEY rrgal.mix(the system's seed, the
; POI): seed ^ POI x 40503, three LCG steps; WORK_BASE + key bits 8-9 units,
; SCRAP times the salvage bonus at a wreck (RL_WKWRECK), ROCK as it is at a
; belt (RL_WKBELT), into the hold WHOLE (HOLD FULL: nothing); the place
; WORKED (sr_make: its run record); RRSL_SALV SALV_LOCAL, | WORK_POD at a
; wreck whose key's bits 12-13 are 0 (a pod); RRSL_PSTAT 2; SCRAP SALVAGED
; or ROCK MINED. ES = STATE
nv_kwork:
    mov [nv_wpoi], al
    mov bl, al
    xor bh, bh
    mov al, [es:si + 5]
    mov [nv_wkind], al
    mov ax, 40503
    mul bx
    xor ax, [es:SY + 10]
    mov cx, 3
.l:
    mov dx, 25173
    mul dx
    add ax, 13849
    loop .l
    mov [nv_wkey], ax
    mov al, ah
    and ax, 3                   ; key bits 8-9
    cmp byte [nv_wkind], NVK_BELT
    jne .wr
    add al, RL_WKBELT
    mov ah, al
    mov al, RL_IROCK
    jmp short .put
.wr:
    add al, RL_WKWRECK
    push ax
    call nv_sbonus
    pop ax
    mul dx
    add ax, 128                 ; AH = (u x (256 + b) + 128) >> 8
    mov al, RL_ISCRAP
.put:
    push ax
    call nv_pmask
    pop ax
    call nv_hput
    jc nv_sfull
    mov bl, [nv_wpoi]           ; (RR_ABI 116, 22.16.2) A SITE TAKEN: SPENT,
    call nv_bx16             ; and no run record
    test byte [es:SYP + bx + 9], 15
    jz .wk
    mov bl, [nv_wpoi]
    call nv_sspend
    jmp short .wd
.wk:
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov ah, [nv_wpoi]
    call sr_make
    or byte [es:di], RRFS_WORKED
.wd:
    mov ax, (NVRF_MINED << 8) | RL_SLOCAL
    cmp byte [nv_wkind], NVK_BELT
    je nv_slink
    mov ah, NVRF_SALVAGED
    test byte [nv_wkey + 1], RL_WPODM
    jnz nv_slink
    or al, RL_WPOD
    jmp short nv_slink

; nv_salv - A FIELD's LOAD (RR_SIMVER 39, REGULUS-SPEC 12.10.9; rrship.
; salvage_take), R's: ES = STATE, SI -> the field nv_fsalvq found, DL = it +
; 1 - (trad >> SALV_SH) + tseed's bit SALV_BIT0 + k (k the loads taken)
; SCRAP, times (256 + the salvage bonus) / 256 rounded, into the hold WHOLE
; by nv_hput: RRSL_SALV the thing + 1 (FLT: EVT_SALVAGE, the animation),
; RRSL_PSTAT 2 and the note SCRAP SALVAGED; else HOLD FULL, nothing changes
nv_salv:
    push dx
    call nv_sbonus
    mov al, [es:si + FST_tflags]    ; the load: k the loads taken
    and al, FTF_LOADS
    mov cl, 3
    shr al, cl
    call nv_sload
    mov al, RL_ISCRAP
    push ax
    call nv_pmask
    pop ax
    call nv_hput
    pop ax
    jc nv_sfull
    mov ah, NVRF_SALVAGED
; nv_slink - AL = RRSL_SALV's byte, AH = the note: the link (FLT re-derives
; the cargo's load: RRSL_PSTAT 2) and the note
nv_slink:
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_SALV], al
    mov byte [es:RRSL + RRSL_PSTAT], 2
    pop es
    mov al, ah
    jmp nv_refuse2
nv_sfull:
    mov al, NVRF_HOLDFULL
    jmp nv_refuse2

; nv_kskim - AL = here, a run's GAS GIANT not skimmed dry, AH its passes
; left, DL a pass's units (nv_pskim), ES = STATE: A PASS (REGULUS-SPEC 27.12;
; rrship.skim_take) - at or over the docking speed TOO FAST TO SALVAGE; no
; room in the SUB tank SUB TANK FULL and no pass spent; else min(the units,
; the room), the place's run record's passes + 1 (sr_make: byte 1's low
; nibble, a giant selling no jump fuel) and RRFS_WORKED with the last;
; RRSL_SALV SALV_LOCAL | WORK_SKIM | the units - FLT's tick puts them in the
; tank (rrsim.work) - and the note FUEL SKIMMED (RF_SKIM 6, with its tone:
; 17.6.1; FUEL RECOVERED, the fuel pod's words, until then). No RRSL_PSTAT:
; no cargo moved
nv_kskim:
    mov bx, ax                  ; BL = the POI, BH = the passes left
    mov ah, NVRF_SFAST
    mov cx, [es:FS_pspeed]
    or cx, cx
    jns .sp
    neg cx
.sp:
    cmp cx, NV_DOCK_SPEED
    jae .rf
    mov ah, NVRF_TFULL
    mov al, [es:NV + NVB_SCAP]
    sub al, [es:NV + NVB_SFUEL]
    jbe .rf                     ; AL = the room
    cmp dl, al
    jbe .u
    mov dl, al
.u:
    mov al, [es:RRST_RUN + RRRN_NODE]
    mov ah, bl
    call sr_make                ; ES:DI -> its record (keeps BX DX)
    inc byte [es:di + 1]        ; (at most 5 passes: no carry out)
    dec bh
    jnz .k
    or byte [es:di], RRFS_WORKED
.k:
    or dl, RL_SLOCAL | RL_WSKIM
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_SALV], dl
    pop es
    mov ah, NVRF_SKIM
.rf:
    mov al, ah
    jmp nv_refuse2

; nv_sload - a FIELD's load k (rrship.salvage_units): ES:SI -> the field,
; AL = k, DX = 256 + the bonus -> AH = (trad >> SALV_SH) + tseed's bit
; SALV_BIT0 + k, x (256 + b) / 256 rounded (under 256). Keeps DX, SI;
; clobbers AX BX CX. nv_salv's load, and the debris scan's (nv_flive)
nv_sload:
    add al, RL_SALVB0
    mov cl, al
    mov bx, [es:si + FST_tseed]
    shr bx, cl
    and bx, 1
    mov al, [es:si + FST_trad]
    mov cl, RL_SALVSH
    shr al, cl
    xor ah, ah
    add ax, bx
    push dx
    mul dx
    pop dx
    add ax, 128                 ; AH = (u x (256 + b) + 128) >> 8
    ret

; nv_sbonus - THE SALVAGE BONUS: DX = 256 + the class's and 64 a GLEANER (a
; slot's 0 is the class's stock utility, RL_UEMPTY none: util_ids), to 255.
; ES = STATE. Clobbers AX BX DI
nv_sbonus:
    mov bl, [es:SCP_SHIP + RRSH_CLASS]
    xor bh, bh
    xor dx, dx
    cmp bl, RL_NCLASS
    jae .b2
    mov dl, [rl_csalv + bx]
    shl bx, 1
    xor di, di
.b:
    mov al, [es:SCP_SHIP + RRSH_UTIL + di]
    or al, al
    jnz .b1
    mov al, [rl_cutil + bx + di]
.b1:
    cmp al, RL_GLEANER
    jne .b0
    add dx, RL_GLNB
.b0:
    inc di
    cmp di, 2
    jb .b
    cmp dx, 255
    jbe .b2
    mov dx, 255
.b2:
    inc dh                      ; DX = 256 + the bonus
    ret

; nv_breach - THE BREACH APPLIED (H-S21, REGULUS-SPEC 19.5; rrship.breach_run,
; RR_ABI 75): while the ship record's breach count is short of the
; thresholds the flight's hull is below (BREACH_AT /256 of hull_max), ONE
; SECTION is lost - the (key mod n)th of the n usable unbreached cells, key =
; gseed ^ ((jumps & 0FFFh) << 4) ^ (k x 9E37h), k the count - its contents
; gone, its bit in hdmg, the count up. Any lost: RRSL_PSTAT 2 (FLT re-derives
; the load), the note HULL BREACH and the link's RRSL_LOSS what was lost
; (19.5.2), CF=1. ES = STATE. Clobbers AX BX CX DX SI DI
nv_breach:
    mov byte [nv_brlost], 0
    mov bx, [es:FS_pstat + FSS_hull_max]
    xor dl, dl                  ; DL = the thresholds the hull is below
    mov al, RL_BRK0
    call .below
    mov al, RL_BRK1
    call .below
.l:
    cmp [es:SCP_SHIP + RRSH_BRK], dl
    jae .done
    push dx
    mov al, [es:SCP_SHIP + RRSH_BRK]
    xor ah, ah
    mov cx, 9E37h
    mul cx                      ; AX = k x 9E37h (its low word)
    mov bx, [es:RRST_RUN + RRRN_JUMPS]
    mov cl, 4                   ; ((jumps & 0FFFh) << 4: the shift drops
    shl bx, cl                  ; the top nibble itself - RR_SIMVER 85's bytes)
    xor ax, bx
    xor ax, [es:RRST_RUN + RRRN_GSEED]
    push ax
    call nv_pmask               ; the usable unbreached cells: nv_pmsk
    call tr_hcell               ; (28.11.9) less the PRIESTHOLE's hidden
    cmp al, 0FFh                ; cell: never breached
    je .hn
    mov cl, al
    mov ax, 0FFFEh
    mov dx, 0FFFFh
    jcxz .hm
.hr:
    stc
    rcl ax, 1
    rcl dx, 1
    loop .hr
.hm:
    and [nv_pmsk], ax
    and [nv_pmsk + 2], dx
.hn:
    mov ax, [nv_pmsk]
    mov dx, [nv_pmsk + 2]
    xor cx, cx                  ; CX = n
.c:
    shr dx, 1
    rcr ax, 1
    adc cx, 0
    mov bx, ax
    or bx, dx
    jnz .c
    pop ax
    inc byte [es:SCP_SHIP + RRSH_BRK]
    jcxz .nx                    ; (no section left: the count only)
    xor dx, dx
    div cx                      ; DX = key mod n
    mov ax, [nv_pmsk]
    mov bx, [nv_pmsk + 2]
    xor si, si                  ; SI = the cell
.f:
    shr bx, 1
    rcr ax, 1
    jnc .fn
    or dx, dx
    jz .hit
    dec dx
.fn:
    inc si
    jmp short .f
.hit:
    shl si, 1
    xor ax, ax
    xchg ax, [es:SCP_HOLD + si] ; the section's contents LOST (and kept
    mov [nv_brloss], ax         ; for the line: 19.5.2)
    shr si, 1
    mov cx, si                  ; its bit into hdmg
    mov ax, 1
    xor dx, dx
    jcxz .b1
.b0:
    shl ax, 1
    rcl dx, 1
    loop .b0
.b1:
    or [es:SCP_SHIP + RRSH_HDMG], ax
    or [es:SCP_SHIP + RRSH_HDMG + 2], dx
    inc byte [nv_brlost]
.nx:
    pop dx
    jmp .l
.done:
    cmp byte [nv_brlost], 0
    je .no
    call nv_brnote
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_PSTAT], 2
    pop es
    mov al, NVRF_BREACH
    call nv_refuse2
    stc
    ret
.no:
    clc
    ret
.below:                         ; AL = a threshold /256, BX = hull_max:
    push dx                     ; DL + 1 when phull < (hull_max x AL) >> 8
    xor ah, ah
    mul bx
    mov al, ah
    mov ah, dl
    pop dx
    cmp [es:FS_phull], ax
    jae .bx
    inc dl
.bx:
    ret

; nv_brnote - WHAT THE BREACH LOST (19.5.2, Q65; rrship.breach_note) into the
; link's RRSL_LOSS for NAV's line: '4 ORE LOST' (nv_brloss: the count, the
; bare item's label), 'EMPTY SECTION LOST', or '2 SECTIONS LOST' (nv_brlost
; past 1). Made in nv_dbuf (a draw's row scratch). ES = STATE, kept.
; Clobbers AX BX CX DX SI DI
nv_brnote:
    mov di, nv_dbuf
    mov al, [nv_brlost]
    cmp al, 1
    je .one
    xor ah, ah
    call nv_sdec
    mov si, nv_s_bsecs
    jmp short .t
.one:
    mov ax, [nv_brloss]
    mov si, nv_s_bempty
    or al, al
    jz .t
    call nv_ibare               ; AL = the bare item, AH the count
    push ax
    mov al, ah
    xor ah, ah
    call nv_sdec
    mov byte [di], ' '
    inc di
    pop ax
    xor ah, ah
    mov si, ax
    shl si, 1
    add si, ax
    add si, rl_ilab
    mov cx, 3
    call .c
    jmp short .l
.t:
    call .s                     ; the words, then ' LOST' and its NUL
.l:
    mov si, nv_s_blost
    call .s
    mov [di], al
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov si, nv_dbuf
    mov di, RRSL + RRSL_LOSS
    mov cx, RRSI_NOTEN / 2
    cld
    rep movsw
    pop es
    ret
.s:
    mov cx, RRSI_NOTEN          ; DS:SI NUL-ended -> DS:DI (AL 0 after)
.c:
    lodsb
    or al, al
    jz .r
    mov [di], al
    inc di
    loop .c
.r:
    ret
nv_s_bempty: db 'EMPTY SECTION', 0
nv_s_bsecs:  db ' SECTIONS', 0
nv_s_blost:  db ' LOST', 0
    db RRT_F_CARGO              ; (19.10.7) a fuel pod's scan line, its units after
nv_s_sfuel:  db 'SUB FUEL '
; nv_pthing - AL = a loot group (or LOOT_KILL): CF=0 when a TK_POD thing
; with that tloot stands. ES = STATE. Clobbers SI
nv_pthing:
    mov si, FS_thing
.t:
    cmp byte [es:si + FST_tkind], FTK_POD
    jne .n
    cmp [es:si + FST_tloot], al
    je .y
.n:
    add si, FST_SIZE
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .t
    stc
    ret
.y:
    ret

; nv_psweep - rrship.here_sweep: a LIVE | POD record whose pod stands not
; loses HERE while the list names its group, and is FREED when it does not
; (Q111: the entry dropped, a lane, open space). ES = STATE. Clobbers AX BX
; CX SI DI
nv_psweep:
    xor bx, bx
.l:
    mov al, [es:SCP_LOOT + bx + 3]
    mov ah, al
    and ah, RRLF_LIVE | RRLF_POD
    cmp ah, RRLF_LIVE | RRLF_POD
    jne .n
    mov cl, 4
    shr al, cl
    call nv_pthing
    jnc .n
    mov di, SCP_PODS
.e:
    cmp [es:di], al
    je .h                       ; (listed: it waits for the ship)
    add di, RRPOD_ENT
    cmp di, SCP_PEND
    jb .e
    xor ax, ax                  ; (listed nowhere: no pod to see, freed)
    mov [es:SCP_LOOT + bx], ax
    mov [es:SCP_LOOT + bx + 2], ax
    jmp short .n
.h:
    and byte [es:SCP_LOOT + bx + 3], ~RRLF_HERE & 0FFh
.n:
    add bx, 4
    cmp bx, 16 * 4
    jb .l
    ret

; nv_ptake - THE PICK-UP (rrship.pod_due, pod_take). ES = STATE
nv_ptake:
    mov si, FS_thing
    mov dl, 1                   ; DL = the thing + 1
.f:
    cmp byte [es:si + FST_tkind], FTK_POD
    jne .f1
    test byte [es:si + FST_tflags], FTF_IN
    jnz .in
.f1:
    add si, FST_SIZE
    inc dl
    cmp si, FS_thing + FTH_N * FST_SIZE
    jb .f
    mov byte [nv_podl], 0       ; inside no pod: the latch re-arms
    ret
.in:
    cmp dl, [nv_podl]
    je .x                       ; (this pod has had its answer)
    test byte [es:NV + NVB_FLAGS], NVF_CONTACT
    jnz .x
    mov ax, [es:FS_pspeed]
    or ax, ax                   ; |speed|
    jns .sp
    neg ax
.sp:
    cmp ax, NV_DOCK_SPEED
    jae .x
    mov [nv_podl], dl
    mov al, [es:si + FST_tloot]
    cmp al, FLOOT_FUEL          ; (19.10.7) A FUEL POD: by the TANK
    je .fuel                    ; (rrship.fuel_take)
    call nv_pmask
    mov word [nv_ptook], 0      ; (and nv_pleft)
    mov al, [es:si + FST_tloot]
    test al, RL_LOOTKILL        ; (A5: LOOT_KILL | the tier)
    jz .g
    mov bl, al
    mov bh, [es:si + FST_tsrc]
    mov ax, [es:si + FST_tseed]
    call nv_kcargo              ; A KILL'S POD: one stack
    call nv_hput
    jc .kf
    inc byte [nv_ptook]
    jmp short .done
.kf:
    inc byte [nv_pleft]
    jmp short .done
.g:
    mov dh, al                  ; AN EJECT'S POD: its group's records, one
    xor bx, bx                  ; stack at a time, WHOLE
.r:
    mov al, [es:SCP_LOOT + bx + 3]
    test al, RRLF_LIVE
    jz .rn
    test al, RRLF_POD
    jz .rn
    mov cl, 4
    shr al, cl
    cmp al, dh
    jne .rn
    mov ax, [es:SCP_LOOT + bx + 1]
    or al, al
    jz .rn
    push bx
    push dx
    call nv_hput
    pop dx
    pop bx
    jc .rf
    xor ax, ax                  ; taken: the record freed
    mov [es:SCP_LOOT + bx], ax
    mov [es:SCP_LOOT + bx + 2], ax
    inc byte [nv_ptook]
    jmp short .rn
.rf:
    inc byte [nv_pleft]
.rn:
    add bx, 4
    cmp bx, 16 * 4
    jb .r
.done:
    mov al, NVRF_HOLDFULL
    cmp byte [nv_ptook], 0
    je .note
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov byte [es:RRSL + RRSL_PSTAT], 2  ; FLT re-derives the load
    cmp byte [nv_pleft], 0
    jne .part
    mov al, [nv_podl]
    mov [es:RRSL + RRSL_PICK], al       ; all of it: the pod is gone
    pop es
    mov al, NVRF_TAKEN
    jmp short .note
.part:
    pop es
    mov al, NVRF_HOLDFULL
.note:
    jmp nv_refuse2
.fuel:
    mov ah, [es:NV + NVB_SCAP]  ; the room: none - SUB TANK FULL, the pod
    sub ah, [es:NV + NVB_SFUEL] ; stays; all of it - FUEL RECOVERED; part -
    mov al, NVRF_TFULL          ; SUB TANK FULL (FLT's pod_pick leaves the
    jbe .note                   ; rest in the pod). The pick: no PSTAT
    cmp ah, [es:si + FST_tseed]
    jb .fp
    mov al, NVRF_PFUEL
.fp:
    push es
    mov es, [rr_ctx + RRC_SCENE]
    mov [es:RRSL + RRSL_PICK], dl
    pop es
    jmp short .note
.x:
    ret

; nv_kcargo - rrship.kill_cargo: AX = a kill pod's tseed, BL its tloot
; (LOOT_KILL | the tier), BH its tsrc (the hull's model) -> AL = the item, AH
; = the count. A5's DROP first (rrship.kill_drop: d = (tseed >> 5) & 31 -
; SCEPTRE at tier 5 up when d is 31, CORONA or LODESTONE (bit 10) when d
; is 30 and (tseed >> 11) & RL_RAREM is 0 (19.10.3.3), else, when d < the tier's chance
; (rl_kdch's bits 2-7, 19.10.3.2), one thing the dead row carries at its
; tier - its two weapons and, from its tier, its utility (rl_kutil,
; 19.10.3.1) - candidate (tseed >> 10) mod their number), else
; KILL_ITEMS[tseed & 7], 1 + ((tseed >> 3) & the tier's mask) (rl_kdch's
; bits 0-1; a stack at most) - a CIVIL kill's (BL's LOOT_CIVIL, 22.15.8) out of
; rl_kitem's second row, RL_CIVMORE more. Clobbers BX CX
nv_kcargo:
    push ax
    push dx
    push bx                     ; (22.15.8) the tloot, for .c
    mov dx, ax                  ; DX = tseed
    mov cl, 5
    shr ax, cl
    and al, 31                  ; AL = d
    mov ah, bl
    and ah, 7                   ; AH = the tier
%if RL_RARETIER != RL_SCPTIER || RL_RARED != 30 || RL_RARE1 != RL_RARE0 + 2
 %error "nv_kcargo: the rares are SCEPTRE's tier, the d below its 31, two ids apart"
%endif
    cmp ah, RL_SCPTIER
    jb .r
    cmp al, RL_RARED            ; (19.10.3.3, RR_SIMVER 85) d 30 or 31 at
    jb .r                       ; tier 5 up: 31 SCEPTRE, 30 THE RARES -
    mov al, RL_SCEPTRE          ; (tseed >> 11) & RL_RAREM 0, else the
    ja .w                       ; cargo (.c: d is under no tier's chance),
    mov al, dh                  ; and CORONA, or LODESTONE by bit 10 (AL
    and al, (RL_RAREM << 3) | 4 ; 0 or 4 when no mask bit: one compare)
    cmp al, 4
    ja .c
    shr al, 1
    add al, RL_RARE0
    jmp short .w
.r:
    push bx                     ; (19.10.3.2) CL = the tier's chance: rl_kdch's
    mov bl, ah                  ; bits 2-7
    xor bh, bh
    mov cl, [rl_kdch + bx]
    pop bx
    shr cl, 1
    shr cl, 1
    cmp al, cl
    jae .c
    cmp bh, RL_NMODEL
    jae .c
    mov bl, bh
    xor bh, bh
    mov bl, [rl_kmodel + bx]    ; the hull's row
    cmp bl, 0FFh
    je .c
    shl bx, 1                   ; (19.10.3.1) the things it carries: two
    mov cx, [rl_kutil + bx]     ; weapons and, from CL's tier, CH's utility
    shr bx, 1
    mov dl, ah                  ; (DL: the tier)
    mov al, dh                  ; candidate (tseed >> 10) mod their number
    shr al, 1
    shr al, 1
    cmp ah, cl
    mov cl, 2
    jb .k
    inc cx
.k:
    xor ah, ah
    div cl
    mov al, ch                  ; the utility's item
    cmp ah, 2
    je .i
    mov cl, 3                   ; rl_kdrop[row x 8 + tier]: mount 0's in
    shl bx, cl                  ; the low nibble, mount 1's the high
    add bl, dl
    mov al, [rl_kdrop + bx]
    inc cx                      ; (CL = 4)
    test ah, ah
    jz .m0
    shr al, cl
.m0:
    and al, 15
    jz .c
.w:
    add al, RL_IW0              ; its item: one
.i:
    mov ah, 1
    pop dx
    pop dx
    pop cx
    ret
.c:
    pop bx                      ; BL = the tloot
    pop dx
    pop ax
    mov cl, 3
    mov ah, al
    shr ah, cl
    and ah, 3
    push bx                     ; (19.10.3.2) and the tier's mask: rl_kdch's
    and bx, 7                   ; bits 0-1 (BL's tier)
    and ah, [rl_kdch + bx]
    pop bx
    inc ah                      ; AH = the count
    and al, 7                   ; AL = KILL_ITEMS' index
    test bl, RL_LOOTCIV         ; (22.15.8) a CIVIL kill: the second row,
    jz .c1                      ; RL_CIVMORE units more
    add ax, (RL_CIVMORE << 8) | 8
.c1:
    mov bx, rl_kitem            ; (RR_SIMVER 85's bytes: xlat, -4)
    xlatb
    push ax
    call nv_istack
    pop ax
    cmp ah, cl
    jbe .x
    mov ah, cl
.x:
    ret

; nv_istack - AL = an item -> CL its stack (an instance: 1). Clobbers BX
nv_istack:
    mov cl, 1
    cmp al, RL_NITEM
    jae .x
    mov bl, al
    xor bh, bh
    mov cl, [rl_istack + bx]
.x:
    ret

; nv_pmask - the hold's USABLE cells: the class's mask - and a fitted
; PANNIER's two (19.4.1, rrship.hold_mask) - less the breached (the ship
; record's hdmg) -> nv_pmsk (dd). ES = STATE. Clobbers AX BX
nv_pmask:
    xor ax, ax
    mov [nv_pmsk], ax
    mov [nv_pmsk + 2], ax
    mov bl, [es:SCP_SHIP + RRSH_CLASS]
    cmp bl, RL_NCLASS
    jae .x
    xor bh, bh
    shl bx, 1
    shl bx, 1
    mov ax, [rl_cmask + bx]
    mov [nv_pmsk], ax
    mov ax, [rl_cmask + bx + 2]
    mov [nv_pmsk + 2], ax
    cmp byte [es:SCP_SHIP + RRSH_UTIL], RL_PANNIER
    je .p
    cmp byte [es:SCP_SHIP + RRSH_UTIL + 1], RL_PANNIER
    jne .d
.p:
    mov ax, [rl_cpmask + bx]
    or [nv_pmsk], ax
    mov ax, [rl_cpmask + bx + 2]
    or [nv_pmsk + 2], ax
.d:
    mov ax, [es:SCP_SHIP + RRSH_HDMG]
    not ax
    and [nv_pmsk], ax
    mov ax, [es:SCP_SHIP + RRSH_HDMG + 2]
    not ax
    and [nv_pmsk + 2], ax
.x:
    ret

; nv_hput - rrship.hold_put, WHOLE or not at all: AL = the item, AH = the
; count. CF=0: put - the usable cells of the item topped up to its stack in
; index order, then the first usable empty ones; CF=1: it does not all fit,
; nothing changes. ES = STATE, nv_pmsk the usable cells. Clobbers AX BX CX
; DX DI
nv_hput:
    mov [nv_hit], ax
    call nv_istack
    mov [nv_hstk], cl
    xor dx, dx                  ; THE ROOM
    xor di, di
    mov ax, [nv_pmsk]
    mov bx, [nv_pmsk + 2]
.r:
    shr bx, 1
    rcr ax, 1
    jnc .rn
    mov cl, [es:SCP_HOLD + di]
    or cl, cl
    jz .re
    cmp cl, [nv_hit]
    jne .rn
    mov cl, [nv_hstk]
    sub cl, [es:SCP_HOLD + di + 1]
    jbe .rn
    jmp short .ra
.re:
    mov cl, [nv_hstk]
.ra:
    xor ch, ch
    add dx, cx
.rn:
    inc di
    inc di
    cmp di, 64
    jb .r
    mov al, [nv_hit + 1]
    xor ah, ah
    cmp dx, ax
    jae .put
    stc
    ret
.put:
    mov byte [nv_hpass], 0      ; pass 0 tops up, pass 1 fills empties
.p:
    xor di, di
    mov ax, [nv_pmsk]
    mov bx, [nv_pmsk + 2]
.pl:
    shr bx, 1
    rcr ax, 1
    jnc .pn
    cmp byte [nv_hit + 1], 0
    je .ok
    mov cl, [es:SCP_HOLD + di]
    cmp byte [nv_hpass], 0
    jne .pe
    cmp cl, [nv_hit]
    jne .pn
    mov cl, [nv_hstk]
    sub cl, [es:SCP_HOLD + di + 1]
    jbe .pn
    jmp short .pt
.pe:
    or cl, cl
    jnz .pn
    mov cl, [nv_hit]
    mov [es:SCP_HOLD + di], cl
    mov cl, [nv_hstk]
.pt:
    cmp cl, [nv_hit + 1]
    jbe .pk
    mov cl, [nv_hit + 1]
.pk:
    add [es:SCP_HOLD + di + 1], cl
    sub [nv_hit + 1], cl
.pn:
    inc di
    inc di
    cmp di, 64
    jb .pl
    inc byte [nv_hpass]
    cmp byte [nv_hpass], 2
    jb .p
.ok:
    clc
    ret

; nv_podnear - S out of contact: THE POD THE SCANNER SHOWS (17.12.3) - thing
; 0, else thing 1, a TK_POD: FLT's contact rule's pick (13.5.1), at any range.
; nv_fldnear - a DEBRIS FIELD the same way (17.12.5). Each -> CF=0, nv_podi
; its index, nv_podk its kind, and nv_popen's arguments (BL = RRT_TK_POD or
; RRT_TK_FIELD, BH 0, DL 0FFh, AH = RRPS_SCAN_FIGHT: the console form); CF=1
; none. ES = STATE. Clobbers AX BX CX
%if FTH_N != 2
 %error "nv_thnear looks at things 0 and 1: FLT's contact rule's two"
%endif
nv_podnear:
    mov al, FTK_POD
    mov bl, RRT_TK_POD
    jmp short nv_thnear
nv_fldnear:
    mov al, FTK_FIELD
    mov bl, RRT_TK_FIELD
nv_thnear:
    xor cx, cx
    cmp [es:FS_thing + FST_tkind], al
    je .y
    inc cx
    cmp [es:FS_thing + FST_SIZE + FST_tkind], al
    jne .no
.y:
    mov [nv_podi], cl
    mov [nv_podk], al
    xor bh, bh                  ; (BH 0: the one entry of its kind)
    mov dl, 0FFh
    mov ah, RRPS_SCAN_FIGHT
    clc
    ret
.no:
    stc
    ret

; nv_hrng - THE POI THAT IS HERE at its REAL distance (17.12.5,
; rrnav.here_range), at DI (ours), NUL-ended: a local object's true range in
; metres under 1 km ('120M'), from 1 km in km with one decimal ('2.3KM'); a
; body's NAV distance, su x 100 km ('300KM'). Clobbers AX BX CX DX ES
nv_hrng:
    mov es, [rr_ctx + RRC_STATE]
    cmp byte [es:FS_lkind], 0
    je .body
    mov ax, [es:FS_lrange]
    shr ax, 1                   ; metres
    cmp ax, 1000
    jb .m
    xor dx, dx
    mov bx, 1000
    div bx                      ; AX = km, DX = the metres over
    push dx
    call nv_sdec
    mov byte [di], '.'
    inc di
    pop ax
    mov bl, 100
    div bl                      ; AL = the tenths
    add al, '0'
    mov [di], al
    inc di
.k:
    mov word [di], 'KM'
    mov byte [di + 2], 0
    add di, 3
    ret
.m:
    call nv_sdec
    mov word [di], 'M'          ; 'M', 0
    inc di
    inc di
    ret
.body:
    mov ax, [nv_rsu]
    mov bx, 100
    mul bx
    call nv_sdec
    jmp short .k

; nv_flive - a DEBRIS FIELD's LIVE fields (17.12.5, rrship.field_scan) at DI
; (ours), DS = ours: LOADS - rrsim.salv_loads less the loads taken (0 with
; no salvage left) - and SCRAP, the sum of those loads' rrship.salvage_units
; with the ship's bonus - R's own arithmetic (nv_sbonus, nv_sload), so the
; scan says what R gives. A READING: nothing is taken.
; Clobbers AX BX CX DX SI ES; DI advanced
nv_flive:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_podi]
    mov ah, FST_SIZE
    mul ah
    mov si, ax
    add si, FS_thing
    xor ax, ax
    mov [nv_fsc], ax
    test byte [es:si + FST_tflags], FTF_SALV
    jz .w
    mov dl, 1                   ; DL = the field's loads (rrsim.salv_loads)
    cmp byte [es:si + FST_trad], 10
    jb .a
    inc dx
.a:
    test byte [es:si + FST_tseed + 1], 40h
    jz .b
    inc dx
.b:
    mov dh, [es:si + FST_tflags]
    and dh, FTF_LOADS
    mov cl, 3
    shr dh, cl                  ; DH = the loads taken
    mov al, dl
    sub al, dh
    jae .p
    xor al, al
.p:
    push ax                     ; (the loads left)
    push di
    push dx
    call nv_sbonus              ; (R's own: DX = 256 + the bonus)
    mov [nv_fbm], dx
    pop dx
    pop di
.l:
    cmp dh, dl
    jae .e
    push dx
    mov al, dh                  ; load k, as R takes it (nv_sload)
    mov dx, [nv_fbm]
    call nv_sload
    mov al, ah
    xor ah, ah
    add [nv_fsc], ax
    pop dx
    inc dh
    jmp short .l
.e:
    pop ax
.w:
    mov byte [di], RRT_F_LOADS
    inc di
    xor ah, ah
    call nv_sdec
    mov word [di], RRT_F_SCRAP << 8 ; NUL, SCRAP's key
    inc di
    inc di
    mov ax, [nv_fsc]
    call nv_sdec
    mov byte [di], 0
    inc di
    ret

; nv_plive - the pod's CARGO lines (rrship.pod_lines) as LIVE fields at DI
; (ours), DS = ours: db RRT_F_CARGO, '4 ORE  8T', 0 a stack. Clobbers AX BX
; CX DX SI; DI advanced
nv_plive:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [nv_podi]
    mov ah, FST_SIZE
    mul ah
    mov si, ax
    add si, FS_thing
    cmp byte [es:si + FST_tkind], FTK_POD
    jne .x
    mov al, [es:si + FST_tloot]
    cmp al, FLOOT_FUEL          ; (19.10.7) A FUEL POD: 'SUB FUEL 14'
    je .f
    test al, RL_LOOTKILL        ; (A5: LOOT_KILL | the tier)
    jz .g
    mov bl, al
    mov bh, [es:si + FST_tsrc]
    mov ax, [es:si + FST_tseed]
    call nv_kcargo
    jmp short nv_pline
.f:
    mov al, [es:si + FST_tseed]
    mov si, nv_s_sfuel - 1      ; (its first byte RRT_F_CARGO)
.fc:
    mov ah, [si]
    mov [di], ah
    inc si
    inc di
    cmp si, nv_s_sfuel + 9
    jb .fc
    xor ah, ah
    call nv_sdec
    mov byte [di], 0
    inc di
    ret
.g:
    mov dh, al
    xor bx, bx
.r:
    mov es, [rr_ctx + RRC_STATE]
    mov al, [es:SCP_LOOT + bx + 3]
    test al, RRLF_LIVE
    jz .rn
    test al, RRLF_POD
    jz .rn
    mov cl, 4
    shr al, cl
    cmp al, dh
    jne .rn
    mov ax, [es:SCP_LOOT + bx + 1]
    or al, al
    jz .rn
    push bx
    push dx
    call nv_pline
    pop dx
    pop bx
.rn:
    add bx, 4
    cmp bx, 16 * 4
    jb .r
.x:
    ret

; nv_pline - one CARGO line: AL = the item, AH = the count, at DI (ours):
; '4 FOD  4T  100CR' (rrship.pod_lines).
; Clobbers AX BX CX DX SI ES
nv_pline:
    mov es, [rr_ctx + RRC_STATE]
    call nv_ibare               ; AL = the bare item
    mov byte [di], RRT_F_CARGO
    inc di
    push ax
    mov al, ah
    xor ah, ah
    call nv_sdec
    mov byte [di], ' '
    inc di
    pop ax
    push ax
    xor ah, ah
    mov si, ax
    shl si, 1
    add si, ax
    add si, rl_ilab
    mov cx, 3
.c:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .c
    mov word [di], '  '
    inc di
    inc di
    pop ax
    push ax
    mov bx, rl_imass            ; (RR_SIMVER 85's bytes: xlat, -4)
    xlatb
    mul ah
    call nv_sdec
    mov word [di], 'T '         ; (17.12.3) its VALUE: count x the bare
    mov byte [di + 2], ' '      ; item's listed value (rrship.pod_value)
    add di, 3
    pop ax
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov al, ah
    xor ah, ah
    mul word [rl_ival + bx]
    call nv_sdec
    mov word [di], 'CR'
    mov byte [di + 2], 0
    add di, 3
    ret

; nv_ibare - AL = an item -> AL its BARE item (an UPGRADED INSTANCE, 240 +
; n: its ARMOURY entry's weapon or part; a MISSION CRATE, I_MSN0 + slot:
; CRATE, rrship's _Items - a breach's note names it; unknown: 0). AH kept.
; ES = STATE. Clobbers BX
nv_ibare:
    cmp al, RL_NITEM
    jb .x
    sub al, RL_IARM
    jae .a
    add al, RL_IARM - RL_IMSN0  ; (2026-12-14, REGULUS-SPEC 19.5.2)
    cmp al, RL_MSNN
    jae .z
    mov al, RL_ICRATE
    ret
.a:
    cmp al, RL_ARMN
    jae .z
    mov bl, al                  ; (an entry: RRARM_SIZE bytes)
    xor bh, bh
    shl bl, 1
    shl bl, 1
    add bl, al
    mov al, [es:SCP_LOOT - RRRN_LOOT + RRRN_ARMOURY + bx]
    test al, RL_ARMPART
    jz .w
    and al, 7Fh
    jz .z
    cmp al, RL_NPART
    jae .z
    add al, RL_IP0
    ret
.w:
    or al, al
    jz .z
    cmp al, RL_NW
    jae .z
    add al, RL_IW0
    cmp al, RL_NITEM
    jb .x
.z:
    xor al, al
.x:
    ret
