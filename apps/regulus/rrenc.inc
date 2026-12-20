; =============================================================================
; os8088 - apps/regulus/rrenc.inc - NAV's ENCOUNTERS (REGULUS-SPEC 23; waves
; E1 and E2 of docs/plans/completed/REGULUS-ENCOUNTERS-PLAN.md): the EVENT on a first
; ARRIVAL at a place, and the SHORT INTERCEPT that pulls a jump out short of
; one. tools/rrenc.py is the reference - `poi_entry` the roll and the pick,
; CORE the built-in records - and tests/unit/t_regulus_encmod.py holds this
; code to it. Included by rrnav.asm after rrsite.inc (si_civil, si_fight,
; SI_FAC: the ship an encounter places is a site's ship by another door,
; 22.15.5).
;
; THE LIVE STATE (23.9) is NE, 16 bytes past the NAV block's NVB_SIZE: inside
; RRNV_MAX, OUTSIDE the checkpoint CRC (rrsim.checksum covers NVB_SIZE bytes)
; and not saved - a CONTINUE forfeits an event in progress (23.5.6). What IS
; kept is the place's WHERE YOU HAVE BEEN bit (RRRN_VMAP, 17.12.1.4): the fire
; sets it, and a set bit rolls nothing again. The roll is rrgal.Stream(mix(mix(
; gseed, node), poi ^ ROLL_SALT)) - never the simulation's draw (23.5.2) - so
; leaving and coming back, a CONTINUE and the host all roll the same.
;
; NO TABLE OF ENTRIES: an entry is computed when it is asked (ne_entry; the
; arrival, the departure) - rrenc.poi_entry, which the selfcheck holds equal
; to the table's (PLACED records included). THE POOL is E3's (23.14): the
; records of the SETS the run's seed rolled out of REGULUS.ENC, read by the
; spine into THE RUN'S RAM (13.2.2, RRSV_RUNRAM) with a POOL TABLE NAV builds
; there (ne_pool: rrenc.ram_load byte for byte). NAV keeps the pack's
; DIRECTORY (rrencdir.inc, generated), so the roll reads nothing.
; =============================================================================

; (NE_*, NES_*: rrnavq.inc - SCR reads them too; rrnav.asm asserts NE lies
; past NVB_SIZE)

; --- THE RECORD (23.3, rrenc.record_bytes) ----------------------------------
ER_TRIG     equ 0
ER_STAND    equ 1
ER_PLACES   equ 2
ER_FACS     equ 4
ER_TIERS    equ 5
ER_WEIGHT   equ 6
ER_SPAWN    equ 7
ER_SHIP     equ 8
ER_SFAC     equ 9
ER_CHUNK    equ 10
ER_NODE     equ 11
ER_V0       equ 12
ER_V1       equ 14
ER_SIZE     equ 16
TRIG_SHORT  equ 1
TRIG_ARRIVE equ 2
TRIG_STEP   equ 4                   ; (24.2) a mission STEP: no pool row (23.20)
TRIG_MISSION equ 5                  ; (24.2) a mission HEADER
EF_PLACED   equ 08h
EF_ATONCE   equ 10h
EF_CORE     equ 20h
%if NET_ATONCE != EF_ATONCE           ; (SCR reads NE_TRIG's copy: rrnavq.inc)
%error "NET_ATONCE is not EF_ATONCE"
%endif
SP_NONE     equ 0
SP_FIGHT    equ 1
SP_HOLD     equ 2
SP_CIVIL    equ 3
SP_CIVFIGHT equ 4
ERS_REW0    equ 20h                 ; (ER_SPAWN, 23.16.2) V0 is a REWARD from the
ERS_REW1    equ 40h                 ; record's faction, nudged by STANDING; V1 too
ERS_PILOT   equ 80h                 ; (23.18) the ship's pilot the MEETING set's
HOST_MILD   equ -4                  ; (23.16.2.1, rrenc.HOST_MILD) a standing at
HOST_SALT   equ 0C5h                ; or above it never turns a HOLD hostile;
                                    ; the dice's key's salt (rrenc.HOST_SALT)
%if NE_HOST != NE_HOLD + 1
%error "ne_arm clears NE_HOLD and NE_HOST as one word"
%endif
PC_SITE     equ 9
PCM_NOTHING equ (1 << (NVK_SUN - 1)) | (1 << (NVK_PLANET - 1)) | (1 << (NVK_NEBULA - 1)) | (1 << (NVK_BEACON - 1)) | (1 << (NVK_COMET - 1))
                                    ; (23.5.1.1: a BEACON is NOTHING TO DO)
PCM_SHORT   equ ((1 << 10) - 1) & ~(1 << (NVK_STATION - 1))
ODDS_NOTHING equ 205                ; (23.5.1: the owner's numbers, 256ths)
ODDS_SOME   equ 26
ODDS_GATE   equ 26
ROLL_SALT   equ 3A5Dh
BCN_SALT    equ 6B1Eh               ; (23.4.3.1, 2026-12-16) A BEACON'S SHORT:
ODDS_BSHORT equ 77                  ; its own stream's first draw < 77 keeps the
                                    ; interception (30%); else it fires on the
                                    ; ARRIVAL, the beacon HELD (rrenc.short_kept)
CHUNK_STORE equ 0FFh                ; (E1-E2: the topic store - no record since E3)
STAND_SHORT equ 24                  ; x 64 su (STAND_UNIT)

; THE RUN'S RAM (23.14.3, rrenc.ram_load): the HEAD at RRSV_RUNRAM's DI, the
; READ LIST behind it (a row a set: dw where, dw bytes, dd the set's offset
; in the pack), the SETS, THE BASE unpacked (23.15.2: ENC_BASE bytes, its
; place the head's RRE_HBASE), the POOL TABLE (a row a record: dw the record,
; dw its set, db the node it is PLACED at - 0FFh none - db its ordinal)
EH          equ RRCK_LHEAD          ; 'EN', db 1, db the sets, dw the seed,
EH_NSETS    equ EH + 3              ; db the state (RRES_*), 0, dw the pool's
EH_SEED     equ EH + 4              ; records, dw the table's offset, 0, dw
EH_STATE    equ EH + RRE_HSTATE     ; the end
EH_NPOOL    equ EH + 8
EH_PTAB     equ EH + 10
EH_END      equ EH + 14
EH_KNOWN    equ EH + 7              ; (23.18) db RRRN_PKNOWN: the roll's other input
EL          equ EH + RRE_HLIST
ENC_SALT    equ 0E7C3h              ; the run-start roll's stream (rrenc)
SF_CORE     equ 1                   ; a set's flags: ALWAYS LOADED, first (23.19)
MEET_SHIFT  equ 5                   ; (23.18) its bits 5-7: a MEETING's card
SF_PILOT    equ 8                   ; (25.4) an END MISSION: bits 5-7 its CARD
SF_MEET     equ 0E0h                ; (the card field, SF_PILOT or a meeting)
MAX_LOAD    equ 64                  ; sets a run loads at most (23.19.5)
ES_LEFT     equ 0                   ; THE ROLL'S SCRATCH, in the staging room
ES_FACS     equ 2                   ; (the read overwrites it after): dw the
ES_NMEET    equ 3                   ; (23.18.3: db the MEETINGS left to PICK; <= 0 the draw)
ES_TIERS    equ 4                   ; RAM left, db the galaxy's factions, dw
ES_NCAND    equ 6                   ; its tiers, db the candidates, db the
ES_NORD     equ 7                   ; sets taken, dw THE POOL's room left, the
ES_PLEFT    equ 8                   ; taken's and the candidates' directory
ES_ORD      equ 10                  ; rows (the taken first: both bytes'
ES_CAND     equ ES_ORD + MAX_LOAD   ; disp8, 23.19.5)
; (23.19.5) THE POOL's room is kept in POOL TABLE BYTES, 6 a record: a set's
; are its CHARGE less its even bytes and its read list row (rrenc.charge), so
; the directory needs no record count - and THE BASE's unpacked bytes, in its
; charge, are on top of the cap (ENC_BASE: the base set is row 0, taken first)
; (23.20) THE MISSION REGION's rows are every run's: off the room before the roll
ES_PROOM    equ 6 * ENC_PCAP + ENC_BASE - 6 * ENC_MROWS
%if ENC_PCAP > 255 || ENC_POOLE + ENC_MROWS > ENC_PCAP || ES_PROOM > 7FFFh
 %error "rrenc: THE POOL's cap past a byte's index, the essentials' and the mission region's records past it, or the room past .take's sign test"
%endif
%if ENC_NSETS > 128 || ES_CAND + ENC_NSETS > ENC_SCR || ENC_SCR > ENC_STAGE
 %error "rrenc: the directory passes 128 rows (23.18's mark, bit 7) or the roll's scratch the home's reserve"
%endif
%if RRE_MPLACE + ENC_MBYTES + 511 > RRE_MSEG || ENC_MCHG + ENC_SCR != ENC_STAGE || ENC_MZPLACE < RRE_MPLACE
 %error "rrenc: THE MISSION REGION past THE MISSION SEGMENT (RRE_MSEG, REGULUS-SPEC 23.20)"
%endif
%if ES_CAND + 1 > 127
 %error "rrenc: the scratch's rows past a byte's displacement (ne_pool's .dm)"
%endif
; THE BASE (23.15.2): the pack's first set, SF_CORE, so the roll takes it
; first - and the spine's build holds it inside the least machine (regulus.
; asm), so every run has it and the spine's read finds it at the first row
%if ENC_BASE && ENC_BASE != RRE_BASE
 %error "rrenc: the base is not RRE_BASE bytes"
%endif
ND_BYTES    equ 0                   ; NAV's DIRECTORY (rrencdir.inc): dw bytes,
ND_CHARGE   equ 2                   ; dw its CHARGE, db tiers, db factions, db
ND_TIERS    equ 4                   ; weight, db flags. A set's offset in the
ND_FACS     equ 5                   ; pack is ENC_DOFF and the bytes of the rows
ND_W        equ 6                   ; before it (rrenc.NDIR_ROW: the sets lie in
ND_FL       equ 7                   ; row order - .lr sums them)
ND_SIZE     equ 8
ne_dir:
    ENC_DIR
ne_mdir:                            ; (23.20) THE MISSION REGION: dw a set's bytes,
    ENC_MDIR                        ; its offset the even bytes before it - every
                                    ; run reads it all

; ne_reset - (nv_reinit: NEW RUN, CONTINUE, a fresh flight) no encounter
; live, and HERE is not an ARRIVAL (23.5.4's entry place: the player did not
; arrive there). Clobbers AX CX DI
ne_reset:
    push es
    push ds
    pop es
    mov di, NE
    mov cx, NE_SIZE / 2
    xor ax, ax
    cld
    rep stosw
    pop es
    mov al, [NV + NVB_HERE]
    mov [NE_LAST], al
    ret

; ne_vbit - BL = a POI -> ZF=0: its WHERE YOU HAVE BEEN bit is set (the run's
; node's word, RRRN_VMAP). AX = the bit, SI = the word's offset. Keeps BX
ne_vbit:
    push cx
    mov cl, bl
    mov ax, 1
    shl ax, cl                      ; (a POI past 15: shifted out, no bit -
    mov si, RN + RRRN_VMAP          ; as si_tick's)
    mov cl, [RN + RRRN_NODE]
    xor ch, ch
    add si, cx
    add si, cx
    pop cx
    test [si], ax
    ret

; ne_draw - AL = the roll stream's next draw (rrgal.Stream: the LCG's high
; byte). Clobbers DX
ne_draw:
    mov ax, [NE_SEED]              ; (25173 x + 13849: sf_lcg's)
    call sf_lcg
    mov [NE_SEED], ax
    mov al, ah
    ret

; ne_strm - BX = a salt: THE STREAM mix(mix(gseed, node), [NE_I] ^ salt)
; (rrgal.Stream, mix; 23.5.2) into NE_SEED -> AL its first draw. Clobbers
; AX BX DX
ne_strm:
    push bx
    mov ax, [RN + RRRN_GSEED]
    mov bl, [RN + RRRN_NODE]
    xor bh, bh
    call g_mix
    pop bx
    xor bl, [NE_I]                  ; (a POI < 16: the salt's low byte)
    call g_mix
    mov [NE_SEED], ax
    jmp short ne_draw

; ne_entry - BL = a POI of RRST_SYS, AL = 1 when it is arrived THROUGH (a
; lane's gate) -> CF=0 AL = the record waiting there (the pool's index); CF=1
; none (rrenc.poi_entry: the bit, the roll, the pick - 23.5.2, 23.5.3; a
; mission STEP's place answers whatever the bit, 24.4.4, and pre-empts the
; record: the record's place + 1 in NE_KEEP when one waits, 23.5.5.1).
; DS = STATE, ES = ours. Clobbers AX BX CX DX SI DI
ne_entry:
    mov [NE_THRU], al
    mov [NE_I], bl
    call ne_vbit
    jnz .vis
.nv:
    call ne_pool                    ; THE POOL (23.14.3): none yet, no entry
    jc .no0
    push es
    mov es, [NE_ESEG]
    mov bl, [NE_I]
    call ne_cls                     ; THE CLASS
    mov [NE_CLS], al
    call ne_pgat                    ; (23.18.7) THE GUARANTEED encounter here
    jnc .hit
    call ne_placed                  ; A PLACED record here (23.14.5): first
    jnc .hit                        ; in pool order, before the roll
    mov al, [NE_CLS]
    mov ah, ODDS_GATE               ; THE ODDS: a gate, or arrived through
    cmp byte [NE_THRU], 0
    jne .o
    cmp al, NVK_GATE - 1
    je .o
    mov ah, ODDS_SOME
    mov cl, al
    mov dx, 1
    shl dx, cl
    test dx, PCM_NOTHING
    jz .o
    cmp al, NVK_PLANET - 1          ; (28.12.7, C1) a planet with a verb - a
    jne .on                         ; GAS GIANT (27.12) or a SETTLED planet
    mov bl, [NE_I]                  ; (28.12.2) - is SOMETHING TO DO
    xor bh, bh
    mov cl, 4
    shl bx, cl
    cmp word [RRST_SYS + 16 + bx + 6], SF_RGIANT
    jae .o
    mov bl, [NE_I]
    xor bh, bh
    push es
    push ds
    pop es
    call sf_settled
    pop es
    jc .o
.on:
    mov ah, ODDS_NOTHING
.o:
    mov [NE_ODDS], ah
    mov bx, ROLL_SALT               ; THE STREAM, and its first draw THE ROLL
    call ne_strm
    cmp al, [NE_ODDS]
    jae .no
    xor di, di                      ; THE PICK: the eligible weights' sum...
    call .walk
    or di, di
    jz .no
    call ne_draw                    ; ...x = ((d << 8) | d) x sum >> 16...
    mov ch, al
    call ne_draw
    mov ah, ch
    mul di
    mov di, dx
    inc di                          ; ...and the walk to it (x < w: x + 1 <= w)
    call .walk
    mov al, cl
.hit:                               ; A RECORD WAITS HERE (AL): a step that
    push ax                         ; fires here pre-empts it, so NE_KEEP
    mov al, [NE_I]                  ; withholds the place's bit (23.5.5.1,
    inc ax                          ; 2026-12-14/15: si_tick; a record's own
    mov [NE_KEEP], al               ; fire sets the bit itself, ne_fire)
    call ne_mfind                   ; A MISSION'S STEP here (24.6): first of all
    pop dx
    jnc .h                          ; (AL the step's)
    xchg ax, dx                     ; (the record's)
.h:
    pop es
    clc
    ret
.vis:                               ; BEEN HERE: no roll, no PLACED record -
    call ne_pool                    ; but the LOG is asked (24.4.4, 2026-12-11:
    jc .no0                         ; a step resolves to a visited POI when its
    push es                         ; classes have no other, and a MISSION
    mov es, [NE_ESEG]               ; SITE's index may have been another
.no:                                ; site's on another visit, 24.4.5).
    call ne_mfind                   ; NOTHING WAITS HERE: a step's fire leaves
    jnc .h                          ; the bit to si_tick, as any arrival
    pop es                          ; (23.5.5.1: nothing to come back to)
.no0:
    stc
    ret
; .walk - DI = 0: the sum of the eligible weights -> DI; DI = x + 1 > 0: the
; record where the running weight first reaches DI -> CL its index (the
; last eligible when none: rrenc.pick's). Clobbers AX BX CX DX SI
.walk:
    mov si, [es:EH_PTAB]
    mov [NE_PP], si
    xor cx, cx
    mov dx, di                      ; DX: the walk's target (0: summing)
.wl:
    mov si, [NE_PP]
    cmp si, [es:EH_END]
    jae .we
    mov ax, [es:si]                 ; ES:SI the pool's next record (23.20:
    push es                         ; out of its segment)
    call ne_aseg
    xchg ax, si
    mov al, [es:si + ER_TRIG]
    test al, EF_PLACED
    jnz .wn
    and al, 7
    cmp al, TRIG_SHORT
    je .wp
    cmp al, TRIG_ARRIVE
    jne .wn
.wp:
    mov ax, [es:si + ER_PLACES]     ; its classes hold the place's
    mov bl, cl
    mov cl, [NE_CLS]
    shr ax, cl
    mov cl, bl
    test al, 1
    jz .wn
    mov al, [es:si + ER_FACS]       ; its factions the holder's (0: any)
    or al, al
    jz .wt
    mov bl, [SY + 14]
    or bl, bl
    jz .wn
    push cx
    mov cl, bl
    dec cl
    shr al, cl
    pop cx
    test al, 1
    jz .wn
.wt:
    mov al, [es:si + ER_TIERS]      ; its tiers the node's
    mov ah, al
    and al, 15
    cmp [SY + 13], al
    jb .wn
    shr ah, 1
    shr ah, 1
    shr ah, 1
    shr ah, 1
    cmp [SY + 13], ah
    ja .wn
    mov al, [es:si + ER_WEIGHT]
    xor ah, ah
    or dx, dx
    jnz .wg
    add di, ax                      ; summing
    jmp short .wn
.wg:
    mov ch, cl                      ; (the last eligible: CH)
    cmp dx, ax
    ja .wg2
    pop es
    ret
.wg2:
    sub dx, ax
.wn:
    pop es
    add word [NE_PP], 6
    inc cl
    jmp .wl
.we:
    mov cl, ch
.wf:
    ret

; ne_cls - BL = a POI -> AL = its PLACE CLASS (23.3: the kind - 1, or a
; SITE). Clobbers BX SI
ne_cls:
    call nv_poibk
    dec ax
    cmp byte [si + 5], NVK_NEBULA
    jbe .c
    test byte [si + 9], 15
    jz .c
    mov al, PC_SITE
.c:
    ret

; ne_placed - ES = THE RUN'S RAM: a PLACED record of the pool on this node
; whose ordinal lands on POI [NE_I] (its ordinal mod the node's POIs of its
; classes; rrenc.poi_entry) -> CF=0 AL = its pool index; CF=1 none.
; Clobbers AX BX CX DX SI DI
ne_placed:
    mov si, [es:EH_PTAB]
    xor ax, ax
.l:
    cmp si, [es:EH_END]
    jae .no
    push ax
    push es
    mov ax, [es:si]
    mov dx, [es:si + 4]             ; (DL its node, DH its ordinal)
    call ne_aseg                    ; (23.20: ES:DI the record, its segment's)
    xchg ax, di
    test byte [es:di + ER_TRIG], EF_PLACED
    jz .n
    cmp dl, [RN + RRRN_NODE]
    jne .n
    push si
    push dx
    mov ah, 0FFh
    call .find                      ; DL = its classes' POIs here
    pop ax                          ; (AH its ordinal)
    pop si
    or dl, dl
    jz .n
    mov al, ah
    xor ah, ah
    div dl                          ; AH = the ordinal mod them
    push si
    call .find                      ; BL = that POI
    pop si
    cmp bl, [NE_I]
    jne .n
    pop es
    pop ax
    clc
    ret
.n:
    pop es
    pop ax
    inc ax
    add si, 6
    jmp short .l
.no:
    stc
    ret
; .find - ES:DI a record, AH = the k-th POI of its classes wanted (0FFh: count
; them) -> CF=0 BL = that POI; CF=1 DL = the count. Clobbers AX BX CX SI
.find:
    xor dl, dl
    xor bl, bl
.fl:
    cmp bl, [SY + 3]
    jae .fx
    push bx
    push ax
    call ne_cls
    mov cl, al
    mov ax, [es:di + ER_PLACES]
    shr ax, cl
    test al, 1
    pop ax
    pop bx
    jz .fn
    cmp dl, ah
    je .ff                          ; (CF = 0)
    inc dl
.fn:
    inc bl
    jmp short .fl
.fx:
    stc
.ff:
    ret

; ne_rec - AL = a pool index -> ES its record's segment (23.20: THE RUN'S
; RAM's home or THE MISSION SEGMENT, the row's bit), SI its record, BX its
; set. Clobbers AX (ne_recs: AH = a STEP k of the header AL - its record
; the header's + 16 x k; a step has no pool row)
ne_rec:
    xor ah, ah
ne_recs:
    mov es, [NE_ESEG]
    push ax
    mov ah, 6
    mul ah
    add ax, [es:EH_PTAB]
    xchg ax, bx
    mov ax, [es:bx]
    mov bx, [es:bx + 2]
    and bl, ~RRE_MSEGB & 0FFh
    call ne_aseg
    xchg ax, si
    pop ax
    mov al, ER_SIZE
    mul ah
    add si, ax
    ret

; ne_rece - AL = NE_REC's pool index: ne_recs at the step of the log slot
; NE_MPEND names (23.20: a step's fire - ne_mfind gives its header's
; index), else the record. Clobbers AX
ne_rece:
    xor ah, ah
    push bx
    mov bl, [NE_MPEND]
    cmp bl, ML_N
    jae .r
    push ax
    mov al, ML_SIZE
    mul bl
    xchg ax, bx
    pop ax
    mov ah, [RN + RRRN_MLOG + bx + ML_STATE]
    and ah, MLS_STEP
.r:
    pop bx
    jmp short ne_recs

; ne_aseg - (23.20) AX = a pool row's or a read list row's word -> ES THE
; MISSION SEGMENT and AX less bit 0 when the bit names it, else ES kept.
; DS = STATE. Keeps all else
ne_aseg:
    test al, RRE_MSEGB
    jz .x
    dec ax
    mov es, [NE_MSEG]
.x:
    ret

; ne_pkey - (23.19.10) THE CONTENT VERSION, rrmsn.content_fence: a log
; written against another pack (RRRN_PKEY not ENC_PKEY; 0 a save from
; before RR_ABI 159) - every slot in use ended ABANDONED (ms_end: freed,
; crates swept, its site released), RRMG_EGIVEN cleared (SHL writes slot 6
; again from this pack), the key written, and MISSION LOG RESET said when a
; player's slot (0-5) was in use. DS = STATE. Keeps BX ES; clobbers AX CX
; SI DI
ne_pkey:
    cmp word [RN + RRRN_PKEY], ENC_PKEY
    je .x
    mov word [RN + RRRN_PKEY], ENC_PKEY
    and byte [RN + RRRN_MFLAGS], ~RRMG_EGIVEN
    push bx
    push es
    xor bx, bx                      ; BL the slot, BH the player's ended
    xor di, di
.l:
    cmp byte [RN + RRRN_MLOG + di + ML_SET], 0
    je .n
    cmp bl, ML_N - 1                ; (CF: a player's slot, 0-5)
    adc bh, 0
    mov al, bl
    mov ah, MSX_ABANDON
    call ne_msend
.n:
    add di, ML_SIZE
    inc bx
    cmp bl, ML_N
    jb .l
    or bh, bh
    jz .q
    push ds                         ; MISSION LOG RESET on NAV's line, the
    mov ds, [NP_OWN]                ; link's RRSL_LOSS (24.7's FAILED is said
    mov es, [rr_ctx + RRC_SCENE]    ; there too)
    mov si, ne_s_pkey
    mov di, RRSL + RRSL_LOSS
    mov cx, NE_S_PKEYN
    cld
    rep movsb
    pop ds
.q:
    pop es
    pop bx
.x:
    ret

ne_s_pkey: db 'MISSION LOG RESET', 0
NE_S_PKEYN equ $ - ne_s_pkey

; ne_pool - THE POOL (23.14.3, rrenc.ram_load): RRSV_RUNRAM's segment in
; NE_ESEG and the sets the galaxy seed rolls there with their pool table ->
; CF=0; CF=1 none (no run's RAM - a recording playing, the cockpit not
; composed - a read refused, or a real-mode bracket's read waiting on the
; return door). A head of this seed is the run's already - CONTINUE, a door,
; a fresh bracket: no read again. DS = STATE. Clobbers AX BX CX DX SI DI
ne_pool:
    push es
    push ds
    mov ds, [NP_OWN]
    mov ah, RRSV_RUNRAM              ; ES:DI = the head, BX the least's bytes
    call nv_svc
    pop ds
    jc .no
    mov [NE_ESEG], es
    mov [NE_MSEG], dx               ; (23.20) THE MISSION SEGMENT
    lea ax, [bx + EH - ENC_STAGE]   ; THE ROLL'S SCRATCH: at the least's end
    mov [NE_PP], ax
    call ne_pkey                    ; (23.19.10) a log of another pack
    mov ax, [RN + RRRN_GSEED]
    cmp word [es:EH], 'EN'
    jne .new
    cmp [es:EH_SEED], ax
    jne .new
    mov cl, [RN + RRRN_PKNOWN]      ; (23.18) and the pilots known
    cmp cl, [es:EH_KNOWN]
    jne .new
    mov al, [es:EH_STATE]
    cmp al, RRES_READY
    je .ok
    cmp al, RRES_READ
    je .tab
    cmp al, RRES_ASKED
    je .ask
.no:
    pop es
    stc
    ret
.ok:
    pop es
    clc
    ret
.new:                               ; --- THE ROLL (rrenc.roll_sets) ---
    cmp byte [RN + RRRN_GAL], 0     ; (no galaxy made yet: CONTINUE's, until
    je .no                          ; NAV makes it - the roll is the galaxy's)
    mov di, [NE_PP]
    sub bx, RRE_HLIST + ENC_STAGE
    jb .no
    mov [es:di + ES_LEFT], bx
    mov word [es:di + ES_PLEFT], ES_PROOM
    mov word [es:EH], 'EN'
    mov word [es:EH + 2], 1
    mov [es:EH_SEED], ax
    mov cl, RRES_BAD                ; (and EH_KNOWN: 23.18)
    mov ch, [RN + RRRN_PKNOWN]
    mov [es:EH_STATE], cx
    mov bx, ENC_SALT
    call g_mix
    mov [NE_SEED], ax
    xor dx, dx                      ; THE GALAXY'S FACTS: its holders, its
    xor bx, bx                      ; tiers
    mov si, RN + RRRN_NODES
    mov ch, [RN + RRRN_GAL]
.gf:
    or ch, ch
    jz .gd
    mov cl, [si + 2]
    and cl, 7                       ; (GALVER 4: bits 3, 7 the fuel flags)
    mov ax, 1
    shl ax, cl
    or dx, ax
    mov cl, [si + 3]                ; (the holder: byte 3's low three bits -
    and cl, 7                       ; secondaries and the fuel roll above,
    jz .g0                          ; rrgal.galaxy_bytes)
    dec cl
    mov al, 1
    shl al, cl
    or bl, al
.g0:
    add si, 8
    dec ch
    jmp short .gf
.gd:
    mov bh, ENC_MEETS               ; (23.18: ES_NMEET the MEETINGS left)
    mov [es:di + ES_FACS], bx
    mov [es:di + ES_TIERS], dx
    mov word [es:di + ES_NCAND], 0  ; (and ES_NORD)
    xor ax, ax                      ; THE CORE SETS, in order; the others
.cs:                                ; the galaxy can use, the candidates
    push ax
    call ne_dirp
    mov ah, [cs:si + ND_FL]
    test ah, SF_CORE
    jz .cc
    test ah, SF_PILOT               ; (25.4) an END MISSION: only the run's
    jz .pt                          ; card's - RRRN_PKNOWN holds it rotated
    mov al, [RN + RRRN_PKNOWN]      ; so one ror lines it up with the set's
    ror al, 1                       ; bits 5-7 (rrship.run_known)
    xor al, ah
    and al, SF_MEET
    jnz .cn
.pt:
    pop ax
    push ax
    call .take
    jmp short .cn
.cc:
    mov cl, MEET_SHIFT              ; (23.18) a MEETING set: none of a pilot
    shr ah, cl                      ; known (RRRN_PKNOWN), the candidate
    mov ch, ah                      ; marked 80h (.take's cap)
    jz .cf
    mov cl, ah
    mov al, 1
    shl al, cl
    test al, [RN + RRRN_PKNOWN]
    jnz .cn
    mov ch, 80h
.cf:
    mov al, [cs:si + ND_FACS]
    or al, al
    jz .ct
    test al, [es:di + ES_FACS]
    jz .cn
.ct:
    mov al, [cs:si + ND_TIERS]      ; a tier of its window present
    mov dx, [es:di + ES_TIERS]
    mov cl, 4
    mov ah, al
    shr ah, cl                      ; (AH the window's top, AL its foot)
    and al, 15
    mov cl, al
    shr dx, cl
    sub ah, al
    mov cl, ah
    mov ax, 2
    shl ax, cl
    dec ax
    test dx, ax
    jz .cn
    pop ax
    push ax
    or al, ch
    mov bl, [es:di + ES_NCAND]
    xor bh, bh
    mov [es:di + ES_CAND + bx], al
    inc byte [es:di + ES_NCAND]
.cn:
    pop ax
    inc ax
    cmp al, ENC_NSETS
    jb .cs
.dr:                                ; THE DRAW: weighted, without replacement -
    xor bx, bx                      ; (23.18.3) the MEETINGS' PICKS while
    xor dx, dx                      ; ES_NMEET, then the rest (.wt)
.ds:                                ; DX = the candidates' weights' sum
    cmp bl, [es:di + ES_NCAND]
    jae .dt
    mov al, [es:di + ES_CAND + bx]
    call .wt
    add dx, ax
    inc bx
    jmp short .ds
.dt:
    or dx, dx
    jz .dz
    push dx
    call ne_draw                    ; x = ((d << 8) | d) x sum >> 16
    mov ch, al
    call ne_draw
    mov ah, ch
    pop cx
    mul cx                          ; DX = x
    xor bx, bx
.dw:
    mov al, [es:di + ES_CAND + bx]
    call .wt
    inc bx
    cmp bl, [es:di + ES_NCAND]
    jae .dg                         ; (the last: none reached)
    cmp dx, ax
    jb .dg
    sub dx, ax
    jmp short .dw
.dg:
    dec bx                          ; BX = the drawn candidate: out of the
    mov al, [es:di + ES_CAND + bx]  ; list, the rest moved down
    push ax
.dm:
    mov ah, [es:di + ES_CAND + bx + 1]
    mov [es:di + ES_CAND + bx], ah
    inc bx
    cmp bl, [es:di + ES_NCAND]
    jb .dm
    dec byte [es:di + ES_NCAND]
    pop ax
    call .take
    jmp short .dr
.dz:                                ; none left to draw: the picks end (the
    dec byte [es:di + ES_NMEET]     ; draw begins at ES_NMEET 0), or - below
    jns .dr                         ; 0 - the draw does
.list:                              ; --- THE HEAD AND THE READ LIST ---
    mov cl, [es:di + ES_NORD]       ; (the roll's order, 23.19.9; then THE
    mov al, cl                      ; MISSION REGION's sets, 23.20)
    add al, ENC_NMSETS
    mov [es:EH_NSETS], al
    xor ch, ch
    mov dx, cx
    add dx, ENC_NMSETS
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, EL                      ; DX = the first set's place
    mov bx, EL
    xor ax, ax
.lr:
    cmp al, cl
    jae .le
    push ax
    push bx
    mov bl, al
    xor bh, bh
    mov al, [es:di + ES_ORD + bx]
    pop bx
    call ne_dirp
    mov [es:bx], dx
    mov ax, [cs:si + ND_BYTES]
    mov [es:bx + 2], ax
    inc ax
    and al, 0FEh
    add dx, ax
    push dx                         ; its offset in the pack: ENC_DOFF and
    push di                         ; the bytes of the rows before it
    xor dx, dx
    mov ax, ENC_DOFF
    mov di, ne_dir
.lo:
    cmp di, si
    jae .lf
    add ax, [cs:di + ND_BYTES]
    adc dx, 0
    add di, ND_SIZE
    jmp short .lo
.lf:
    mov [es:bx + 4], ax
    mov [es:bx + 6], dx
    pop di
    pop dx
    add bx, 8
    pop ax
    inc ax
    jmp short .lr
.le:
    push dx                         ; (23.20) THE MISSION REGION's rows: each
    mov si, ne_mdir                 ; set at RRE_MPLACE + its offset in the
    xor dx, dx                      ; region (DX), in THE MISSION SEGMENT (bit 0)
.lm:
    cmp si, ne_mdir + 2 * ENC_NMSETS
    jae .lme
    mov ax, dx
    add ax, RRE_MPLACE | RRE_MSEGB
    mov [es:bx], ax
    mov ax, dx                      ; (its offset in the pack: ENC_MOFF + it)
    add ax, ENC_MOFF & 0FFFFh
    mov [es:bx + 4], ax
    mov ax, 0
    adc ax, ENC_MOFF >> 16
    mov [es:bx + 6], ax
    mov ax, [cs:si]                 ; (NAV's own)
    inc si
    inc si
    mov [es:bx + 2], ax
    inc ax
    and al, 0FEh
    add dx, ax
    add bx, 8
    jmp short .lm
.lme:
    pop dx
%if ENC_BASE
    mov [es:EH + RRE_HBASE], dx     ; THE BASE (23.15.2): its room behind the
    add dx, ENC_BASE                ; sets, the spine's read unpacks it there
%else
    mov word [es:EH + RRE_HBASE], 0
%endif
    mov [es:EH_PTAB], dx
    mov [es:EH_END], dx             ; (EH_NPOOL: the pool table's, .tab)
    mov byte [es:EH_STATE], RRES_ASKED
.ask:                               ; --- THE READ (the spine's) ---
    mov cl, [es:EH_NSETS]
    xor ch, ch
    mov di, EH
    mov bx, [NE_PP]
    push ds
    mov ds, [NP_OWN]
    mov ah, RRSV_ENCRD               ; (a real-mode bracket: the return door's)
    call nv_svc
    pop ds
    cmp byte [es:EH_STATE], RRES_READ
    jne .no
.tab:                               ; --- THE POOL TABLE ---
    mov di, [es:EH_PTAB]            ; (23.19.9, 23.20: TWO PASSES over the
    mov word [es:EH_NPOOL], 0       ; read list, AH - every set's mission
    mov byte [es:EH_STATE], RRES_BAD    ; HEADERS first, then every record
    mov ah, TRIG_MISSION            ; but the STEPS (none has a row: its
.tp:                                ; header's record + 16 x k) - so every
    mov bx, EL                      ; header's pool index at the pool's
    mov cl, [es:EH_NSETS]           ; front; rrenc.ram_load's)
.ts:
    or cl, cl
    jz .tq
    push ds
    push ax                         ; (AH the pass)
    push es
    mov ax, [es:bx]                 ; (its place: bit 0 THE MISSION SEGMENT)
    mov dx, ax                      ; DX the set word, SI its record
    call ne_aseg
    xchg ax, si
    push es
    pop ds                          ; DS the set's segment
    pop es
    pop ax
    cmp byte [si], 'E'
    jne .tbad
    mov ch, [si + 2]
    add si, 8
.tr:
    or ch, ch
    jz .tn
    mov al, [si + ER_TRIG]
    and al, 7
    cmp al, TRIG_STEP
    je .tt
    cmp al, TRIG_MISSION            ; (a HEADER in the first pass, the rest
    je .th                          ; in the second)
    or ah, ah
    jnz .tt
    jmp short .tw
.th:
    or ah, ah
    jz .tt
.tw:
    mov [es:di], si
    test dl, RRE_MSEGB
    jz .tw2
    inc word [es:di]                ; (the record's word: the segment's bit)
.tw2:
    mov [es:di + 2], dx
    mov word [es:di + 4], 0FFFFh
    add di, 6
    inc word [es:EH_NPOOL]
.tt:
    add si, ER_SIZE
    dec ch
    jmp short .tr
.tbad:
    pop ds
    jmp .no
.tn:
    pop ds
    add bx, 8
    dec cl
    jmp short .ts
.tq:
    sub ah, TRIG_MISSION
    jz .tp
.pl0:
    mov [es:EH_END], di
    mov ax, [RN + RRRN_GSEED]       ; THE PLACEMENT (rrenc.place_records):
    mov bx, ENC_SALT ^ 5A5Ah        ; two draws a PLACED record, a node of
    call g_mix                      ; its window and an ordinal
    mov [NE_SEED], ax
    mov si, [es:EH_PTAB]
.pl:
    cmp si, [es:EH_END]
    jae .pd
    push es
    mov ax, [es:si]                 ; ES:BX the record (23.20: its segment)
    call ne_aseg
    xchg ax, bx
    test byte [es:bx + ER_TRIG], EF_PLACED
    pop es
    jz .pn
    call ne_draw
    mov ch, al
    call ne_draw
    mov [es:si + 5], al
    push si
    push es
    mov ax, [es:si]
    call ne_aseg
    xchg ax, bx
    mov ah, 0FFh
    push cx
    call ne_node                    ; DL = the nodes it suits
    pop cx
    mov al, ch
    mul dl
    or dl, dl
    jz .pz
    call ne_node                    ; AL = the AH-th of them
    pop es
    pop si
    mov [es:si + 4], al
    jmp short .pn
.pz:
    pop es
    pop si
.pn:
    add si, 6
    jmp short .pl
.pd:
    mov byte [es:EH_STATE], RRES_READY
    jmp .ok
; .wt - AL = a candidate -> AX its weight in this pass (23.18.3): a
; MEETING's (80h) while the picks run (ES_NMEET), the others' after, else 0.
; ES:DI the scratch. Clobbers SI
.wt:
    call ne_dirp
    mov ah, [es:di + ES_NMEET]      ; (the picks run while ES_NMEET > 0:
    dec ah                          ; SF the draw's pass)
    xor ah, al                      ; (SF: the pass's own)
    mov al, [cs:si + ND_W]
    js .wk
    xor al, al
.wk:
    xor ah, ah
    ret

; .take - AL = a directory row: taken when its CHARGE fits what is left,
; its records THE POOL's room (23.19.5: a set loads whole or not at all - a
; pool index is a byte) and the list has room - and (23.18.3) a MEETING's
; (80h) counts down the picks. ES:DI the scratch. Clobbers BX DX SI
.take:
    call ne_dirp
    mov dx, [cs:si + ND_CHARGE]
    cmp dx, [es:di + ES_LEFT]
    ja .tx
    mov bx, [cs:si + ND_BYTES]      ; BX = its even bytes and its list row,
    add bx, 8 + 1                   ; less the charge: - its pool rows
    and bl, 0FEh                    ; (and the base's bytes)
    sub bx, dx
    add bx, [es:di + ES_PLEFT]
    js .tx                          ; (past the room: the draw spent)
    cmp byte [es:di + ES_NORD], MAX_LOAD
    jae .tx
    mov [es:di + ES_PLEFT], bx
    sub [es:di + ES_LEFT], dx
    test al, al                     ; (the mark stays: ne_dirp masks it)
    jns .tk
    dec byte [es:di + ES_NMEET]
.tk:
    mov bl, [es:di + ES_NORD]
    xor bh, bh
    mov [es:di + ES_ORD + bx], al
    inc byte [es:di + ES_NORD]
.tx:
    ret

; ne_dirp - AL = a directory row (bit 7, the roll's MEETING mark, not
; read) -> SI its offset (cs:, NAV's own). Keeps all but SI and flags
ne_dirp:
    push ax
    and al, 7Fh
    mov ah, ND_SIZE
    mul ah
    add ax, ne_dir
    xchg ax, si
    pop ax
    ret

; ne_node - ES:BX a PLACED record, AH = the k-th node of its window wanted
; (0FFh: count them; not home, not REGULUS) -> AL = that node; DL = the
; count. Clobbers CX DX SI
ne_node:
    xor al, al                      ; (AL the node, AH the wanted)
    xor dl, dl
    mov si, RN + RRRN_NODES
.l:
    cmp al, [RN + RRRN_GAL]
    jae .x
    cmp al, [RN + RRRN_GAL + 1]
    je .n
    cmp al, [RN + RRRN_GAL + 2]
    je .n
    mov ch, [es:bx + ER_FACS]
    or ch, ch
    jz .t
    mov cl, [si + 3]
    and cl, 7                       ; (the holder's three bits, as at .gf)
    jz .n
    dec cl
    shr ch, cl
    test ch, 1
    jz .n
.t:
    mov cl, [si + 2]
    and cl, 7                       ; (GALVER 4: bits 3, 7 the fuel flags)
    mov ch, [es:bx + ER_TIERS]
    mov dh, ch
    and dh, 15
    cmp cl, dh
    jb .n
    shr ch, 1
    shr ch, 1
    shr ch, 1
    shr ch, 1
    cmp cl, ch
    ja .n
    cmp dl, ah
    je .x
    inc dl
.n:
    inc ax
    add si, 8
    jmp short .l
.x:
    ret

; ne_check - EVERY RUN TICK, before si_tick sets HERE's bit: a ship's
; encounter over when its ship is gone; HERE changed - an ARRIVAL - and its
; bit clear: its entry, and a record there fires (23.5.5). DS = STATE, ES =
; ours. Clobbers all but DS ES BP
ne_check:
    cmp word [RN + RRRN_MAGIC], 'RN'
    jne .x
    test byte [RN + RRRN_FLAGS], RRRNF_ALIVE
    jz .x
    cmp word [NE_ESEG], 0           ; THE POOL asked at a run's first tick
    jne .s                          ; (and a bracket's: a real-mode bracket's
    call ne_pool                    ; read is the door's, before an arrival)
.s:
    test word [FS_events], FEV_E_DEAD   ; (24.6) A KILL SEEN HERE, the tick
    jz .s1                          ; it happened: SHL counts RRRN_KILLS once
    dec word [NE_KILLS]             ; a FRAME, and a frame of several ticks
.s1:                                ; despawns the wreck before it does
    cmp byte [NE_STATE], NES_SHIP   ; THE SHIP GONE (killed, fled, left): the
    jne .a                          ; encounter over
    test byte [FS_flags], FSF_ENEMY
    jnz .a
    cmp byte [NV + NVB_SPAWN], 0
    jne .a
    call ne_mgone                   ; (24.6) a KILL or GONE step's ship gone
    mov bl, [NE_HOLD]               ; (23.4.3) a HELD place released: its
    dec bl                          ; local object placed as an arrival
    js .a                           ; with no line places it - ARRIVE_HU dead
    mov byte [NE_HOLD], 0           ; ahead - and the guest slot loads it
    call nv_poib
    mov ax, NV_ARRIVE_HU
    call nv_lobjz
    mov word [FS_lrange], NV_LRANGE0
.a:
    call ne_mhere                   ; (24.4.4) a step HERE resolved at once
    mov bl, [NV + NVB_HERE]
    cmp bl, [NE_LAST]
    je .x
    mov [NE_LAST], bl
    xor al, al
    mov [NE_KEEP], al               ; (23.5.5.1) an arrival: no bit withheld
    cmp bl, 0FFh
    je .x
    call ne_entry
    jc .x
    mov bl, [NE_I]
    jmp short ne_fire
.x:
    ret

; ne_lane - a lane's ARRIVAL (rrlane.inc, the node already the run's): the
; gate arrived THROUGH rolls with the gate's odds and fires at once if hit
; (23.5.4 3). Clobbers all but DS ES BP
ne_lane:
    mov byte [NE_KEEP], 0           ; (23.5.5.1: another node's POI)
    call ne_mgone                   ; (24.6: its ship left behind)
    call ne_mlane                   ; (24.7) the log's lanes
    call ne_pg                      ; (23.18.7) THE GUARANTEED MEETING placed
    mov bl, [NV + NVB_HERE]
    mov [NE_LAST], bl
    mov al, 1
    call ne_entry
    jc ne_check.x
    mov bl, [NE_I]
;   (falls into ne_fire)

; ne_fire - AL = a record, BL = its place: THE FIRE (23.5.5) - the place's
; bit set (resolved: nothing brings it back) - a record's: a mission STEP's
; fire sets none (23.5.5, 2026-12-11: the log's FIRED resolves it, and a SHORT
; step's stand-off is not BEEN AT, 17.12.1.4), the segment's recording LOST
; (22.11), the talk's node and values for SCR, and the ship placed as a
; site's is (si_civil, si_fight: the record's faction, 0 the holder's; HOLD
; the parley's profile, so it holds and hails). Clobbers all but DS ES BP
ne_fire:
    mov [NE_REC], al
    mov [NE_POI], bl
    push ax
    mov al, [NE_MPEND]              ; (24.6) A STEP'S FIRE: the log slot, its
    mov [NE_MSN], al                ; FIRED, the kills now
    cmp al, ML_N
    jae .m
    mov ah, ML_SIZE
    mul ah
    xchg ax, di
    or byte [RN + RRRN_MLOG + di + ML_STATE], MLS_FIRED
    mov ax, [RN + RRRN_KILLS]
    mov [NE_KILLS], ax
    jmp short .l                    ; (23.5.5.1: nor the arrival's when a record
                                    ; waits there - ne_entry's NE_KEEP)
.m:
    pop ax
    push ax
    call ne_vbit
    or [si], ax
.l:
    or byte [RRST_REC + RRSR_FLAGS], RRSRF_FULL | RRSRF_LOST
    pop ax
    push es
    call ne_rece                    ; ES:SI the record, BX its set
    mov al, [es:si + ER_SPAWN]      ; (23.18) THE MEETING'S PILOT: ERS_PILOT,
    and al, ERS_PILOT               ; the set's card's (ENC_PILOTK
    jz .np                          ; + the card); a pool record's of a pilot
    mov al, [es:bx + 7]             ; MET this run already fires as nothing
    mov cl, MEET_SHIFT              ; (rrenc.fire_quiet): the place resolved,
    shr al, cl                      ; no ship, no talk
    mov cl, al
    mov ah, 1
    shl ah, cl
    test ah, [RN + RRRN_PMEET]
    jz .pk
    cmp byte [NE_MSN], ML_N
    jb .pk
    pop es
    mov byte [NE_STATE], NES_NONE
    ret
.pk:
    add al, ENC_PILOTK              ; (25.1: the id is 13 + the card)
.np:
    mov [NE_I], al                  ; (0: none)
    mov al, [es:si + ER_TRIG]
    mov [NE_TRIG], al
    mov al, [es:si + ER_NODE]
    mov [NE_NODE], al
    mov al, [es:si + ER_SFAC]       ; (23.16.2) THE FACTION a reward is from:
    or al, al                       ; the record's, else the node's holder -
    jnz .rf                         ; its STANDING (ne_rep)
    mov al, [SY + 14]
.rf:
    call ne_rep
    mov [NE_HOST], al               ; (23.16.2.1: the standing, for the spawn)
    mov ch, al
    mov cl, [es:si + ER_SPAWN]      ; (ERS_REW0, ERS_REW1)
    mov ax, [es:si + ER_V0]         ; V0 and V1 SCALED by the place's tier
    call ne_scale                   ; (23.16.1), a reward's nudged
    mov [NE_V0], ax
    shr cl, 1                       ; (ERS_REW1 -> ERS_REW0)
    mov ax, [es:si + ER_V1]
    call ne_scale
    mov [NE_V1], ax
    mov al, [es:bx + 2]             ; THE CHUNK (23.14.4): the set's chunk
    mov ah, ER_SIZE                 ; table past its records, the packed
    mul ah                          ; streams past that
    add ax, bx
    add ax, 8
    mov di, ax
    mov al, [es:bx + 3]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add ax, di
    mov cl, [es:si + ER_CHUNK]
    xor ch, ch
    jcxz .cd
.ck:
    add ax, [es:di]
    add di, 4
    loop .ck
.cd:
    mov [NE_CHK], ax                ; dw where, dw packed, dw unpacked
    mov ax, [es:di]
    mov dx, es                      ; (23.20: packed's bit 15 THE MISSION
    cmp dx, [NE_ESEG]               ; SEGMENT's)
    je .ch
    or ah, RRE_ECHKM >> 8
.ch:
    mov [NE_CHK + 2], ax
    mov ax, [es:di + 2]
    mov [NE_CHK + 4], ax
    mov byte [NE_STATE], NES_TALK
    mov al, [es:si + ER_SPAWN]
    mov ah, [es:si + ER_SFAC]
    mov dh, [es:si + ER_SHIP]
    pop es
    cmp ah, MS_SFGIVER              ; (24.6) 0FEh the giver's, 0FFh the rival
    jb .sf
    call ne_msfac
.sf:
    and al, 7
    mov dl, [NE_HOST]               ; (23.16.2.1) NEGATIVE STANDING: a HOLD of
    mov byte [NE_HOST], 0           ; a faction at -5..-7 SHOOTS when the dice
    jz .x                           ; say, at <= REP_BAR always (rrenc.hostile)
    cmp al, SP_HOLD
    jne .nh
    cmp byte [NE_MSN], ML_N         ; (a mission step's: never turned)
    jb .nh
    add dl, -HOST_MILD              ; t = -4 - s: none while s >= -4
    jns .nh
    neg dl
    push ax
    mov ah, [RN + RRRN_NODE]        ; K = (node << 8 | the place) XOR jumps
    mov al, [NE_POI]                ; << 3 XOR HOST_SALT << 8: the talk
    mov cx, [RN + RRRN_JUMPS]       ; rolls' dice (20.14)
    shl cx, 1
    shl cx, 1
    shl cx, 1
    xor ax, cx
    xor ah, HOST_SALT
    push dx
    push es
    push ds
    pop es
    call in_hash                    ; (ES the state's: its RRRN_GSEED)
    pop es
    pop dx
    mov cl, 6
    shr ah, cl                      ; hi >> 6 < t: HOSTILE (t >= 4: always)
    cmp ah, dl
    pop ax
    jae .nh
    mov al, SP_FIGHT                ; placed as a FIGHT's, and no hail
    inc byte [NE_HOST]              ; (1 - nv_ntext: HOSTILE, not INTERCEPTED)
    or byte [NE_TRIG], NET_HAILED
.nh:
    mov byte [NE_STATE], NES_SHIP
    mov [SI_FAC], ah
    mov ah, dh
    push ax
    cmp al, SP_CIVIL
    jae .c
    call si_fight                   ; FIGHT, HOLD: a fighter of the faction's
    pop ax                          ; ladder, ENEMY_HU ahead, INTERCEPTED
    cmp al, SP_HOLD
    jne .h
    mov byte [NV + NVB_SPAWN + 2], FSPAWN_PARLEY
    jmp short .h
.c:
    call si_civil                   ; CIVIL: the faction's civil hull abeam
    pop ax
    mov dl, FSPAWN_CIVIL | 2        ; (its own FIGHTS BACK bit the record's)
    cmp al, SP_CIVFIGHT
    jne .cp
    mov dl, FSPAWN_CIVIL | FSPAWN_FIGHTS
.cp:
    mov [NV + NVB_SPAWN + 2], dl
.h:
    or ah, ah                       ; (a record's own hull)
    jz .hp
    mov [NV + NVB_SPAWN + 1], ah
.hp:
    mov al, [NE_I]                  ; (23.18) the MEETING's pilot, not the
    or al, al                       ; faction's (si_pilot's)
    jz .hd
    mov [NV + NVB_SPAWN + FSPAWN_PILOT], al
.hd:
    mov al, [NE_POI]                ; (23.4.3) THE HELD PLACE: a ship at the
    cmp al, [NV + NVB_HERE]         ; place arrived at, whose local object is
    jne .x                          ; a PROP (the guest slot's) - the place
    cmp byte [FS_lkind], 0          ; has NO local object while the ship is
    je .x                           ; here (no dock, no salvage key, no
    cmp byte [FS_lmodel], RRMDL_OWN ; collision) and is drawn as its FORM
    jb .x                           ; along the nose (nv_fsys); R3D's own
    inc ax                          ; (the station, the pod): both drawn
    mov [NE_HOLD], al
    mov ax, [FS_WX + 4]
    mov [NE_HDIR], ax
    mov ax, [FS_WX + 10]
    mov [NE_HDIR + 2], ax
    mov ax, [FS_WX + 16]
    mov [NE_HDIR + 4], ax
    jmp nv_lnone
.x:
    ret

; ne_pg - (REGULUS-SPEC 23.18.7 AMENDED 2026-12-18, rrenc.pg_lane) THE
; GUARANTEED MEETING at a lane's arrival, PLACED to be found: RRRN_PGUAR
; PENDING (1..31, D) and RRRN_NODE D lanes from REGULUS -> WHICH pilot: a
; uniform draw among THE POOL's meetings left (a meeting set's ARRIVE or
; MISSION header, its card not in RRRN_PMEET: .cw), hi(in_hash(node << 8 |
; PG_WPILOT)) x n >> 8; WHERE: an encounter on a POI of its classes (not
; the gate arrived through, no station, under 16; none of them: any such
; POI: .pw), a mission on a station the cap gives a row (the rotation's
; first min(n, 4) from s: .sw), hi(in_hash(node << 8 | PG_WPLACE)) x m >> 8.
; RRRN_PGUAR RRPG_USED (| RRPG_BOARD: a mission) | the node, RRRN_PGSEL the
; card | the POI << 3. Nothing left to meet: spent (RRPG_USED | the node,
; RRRN_PGSEL 0); no place: D - 1, spent at 1. Nothing is fired here: the
; encounter waits for its place's arrival (ne_pgat), the mission for its
; board (STN's st_bget). DS = STATE, ES = ours. Clobbers AX BX CX DX SI DI
PG_WPILOT   equ 0E1h                ; (rrenc.PG_WPILOT, PG_WPLACE: the draws'
PG_WPLACE   equ 0E2h                ; words' low bytes)
ne_pg:
    mov al, [RN + RRRN_PGUAR]
    dec ax                          ; (1..31 PENDING: 0..30)
    cmp al, RRPG_NODE
    jae .x
    mov al, [RN + RRRN_GAL + 2]
    MSCALL in_hops                  ; in_dist: the lanes from REGULUS
    mov bl, [RN + RRRN_NODE]
    xor bh, bh
    mov al, [es:in_dist + bx]
    cmp al, [RN + RRRN_PGUAR]
    jne .x
    call ne_pool
    jc .x
    mov dx, 0FFFFh                  ; THE PILOT
    call .cw
    or cx, cx
    jnz .pi
    jmp .sp
.pi:
    mov al, PG_WPILOT
    call .draw
    call .cw                        ; AL its pool index, AH its card
    push ax
    push es
    call ne_rec
    mov al, [es:si + ER_TRIG]
    mov dx, [es:si + ER_PLACES]
    pop es
    mov [NE_SEED], dx               ; (the classes: .pw's)
    and al, 7
    cmp al, TRIG_MISSION
    je .ms
    mov dx, 0FFFFh                  ; AN ENCOUNTER: a POI of its classes...
    call .pw
    jcxz .pa
    jmp short .pk
.pa:
    mov [NE_SEED], dx               ; ...else any
    call .pw
    jcxz .np
.pk:
    mov al, PG_WPLACE
    call .draw
    call .pw
    mov al, RRPG_USED
    jmp short .w
.ms:
    mov dx, 0FFFFh                  ; A MISSION: a station the cap gives a row
    call .sw
    jcxz .np
    push cx
    mov al, MS_CAPSALT
    call .draw                      ; DX = s
    pop cx
    push cx
    push dx
    cmp cx, MS_BCAP
    jbe .m4
    mov cx, MS_BCAP
.m4:
    mov al, PG_WPLACE
    call .draw
    pop ax
    add ax, dx
    pop cx
    div cl
    mov dl, ah                      ; (s + r) mod n
    call .sw
    mov al, RRPG_USED | RRPG_BOARD
.w:
    pop dx                          ; (DH the card)
    or al, [RN + RRRN_NODE]
    mov [RN + RRRN_PGUAR], al
    mov cl, 3
    shl bl, cl
    or bl, dh
    mov [RN + RRRN_PGSEL], bl
.x:
    ret
.np:
    pop dx
    dec byte [RN + RRRN_PGUAR]      ; no place: a lane nearer, spent at 1
    jnz .x
.sp:
    mov al, RRPG_USED
    or al, [RN + RRRN_NODE]
    mov [RN + RRRN_PGUAR], al
    mov byte [RN + RRRN_PGSEL], 0
    ret
; .draw - AL = a word's low byte, CL = n -> DX = hi(in_hash(node << 8 | AL))
; x n >> 8. Clobbers AX
.draw:
    mov ah, [RN + RRRN_NODE]
    push es
    push ds
    pop es
    call in_hash
    pop es
    mov al, ah
    mul cl
    mov dl, ah
    xor dh, dh
    ret
; .cw - DX = k (0FFFFh: count them) -> the pool's meetings left: CX the
; count, CF=1; or CF=0 at the k-th, AL its pool index, AH its card.
; Clobbers BX SI DI
.cw:
    xor cx, cx
    xor di, di
.wl:
    push es
    mov es, [NE_ESEG]
    cmp di, [es:EH_NPOOL]
    jae .we
    mov ax, di
    call ne_rec
    mov al, [es:si + ER_TRIG]
    and al, 7 | EF_PLACED
    cmp al, TRIG_ARRIVE
    je .wc
    and al, 7
    cmp al, TRIG_MISSION
    jne .wn
.wc:
    mov al, [es:bx + 7]
    test al, SF_PILOT
    jnz .wn
    push cx
    mov cl, MEET_SHIFT
    shr al, cl
    mov ah, al
    mov cl, al
    mov al, 1
    shl al, cl
    pop cx
    or ah, ah
    jz .wn
    test al, [RN + RRRN_PMEET]
    jnz .wn
    cmp cx, dx
    je .wf
    inc cx
.wn:
    pop es
    inc di
    jmp short .wl
.wf:
    pop es
    mov bx, di
    mov al, bl
    ret                             ; (CF=0: the CMP's equal)
.we:
    pop es
    stc
    ret
; .pw - DX = k (0FFFFh: count) -> the POIs an encounter may wait at (under
; 16, not HERE, no station, [NE_SEED]'s classes): CX the count, CF=1; or
; CF=0 BL the k-th. Clobbers AX BX SI DI
.pw:
    xor cx, cx
    xor di, di
.pl:
    mov ax, di
    cmp al, [SY + 3]
    jae .pe
    cmp al, 16
    jae .pe
    cmp al, [NV + NVB_HERE]
    je .pn
    mov bl, al
    call ne_cls
    cmp byte [si + 5], NVK_STATION
    je .pn
    push cx
    mov cl, al
    mov ax, [NE_SEED]
    shr ax, cl
    pop cx
    test al, 1
    jz .pn
    cmp cx, dx
    je .pf
    inc cx
.pn:
    inc di
    jmp short .pl
.pf:
    mov bx, di
    ret
.pe:
    stc
    ret
; .sw - DX = k (0FFFFh: count) -> the system's stations: CX the count,
; CF=1; or CF=0 BL the k-th's POI. Clobbers SI
.sw:
    xor cx, cx
    xor bx, bx
    mov si, SY + 16 + 5
.sl:
    cmp bl, [SY + 3]
    jae .pe
    cmp byte [si], NVK_STATION
    jne .sn
    cmp cx, dx
    je .sf
    inc cx
.sn:
    add si, 16
    inc bx
    jmp short .sl
.sf:
    ret

; ne_pgat - (23.18.7 AMENDED, rrenc.pg_entry) ES = THE RUN'S RAM: THE
; GUARANTEED encounter at POI [NE_I] - RRRN_PGUAR RRPG_USED | this node,
; RRRN_PGSEL's POI this one, its card not met (RRRN_PMEET) -> CF=0 AL = the
; pool's first meeting ARRIVE (not PLACED) of that card; CF=1 none.
; Clobbers AX BX CX DX SI
ne_pgat:
    mov al, [RN + RRRN_PGUAR]
    xor al, RRPG_USED               ; (80h | node -> node: nothing else is)
    cmp al, [RN + RRRN_NODE]
    jne .no
    mov al, [RN + RRRN_PGSEL]
    mov ah, al
    mov cl, 3
    shr al, cl
    cmp al, [NE_I]
    jne .no
    and ah, 7
    jz .no
    mov cl, ah
    mov al, 1
    shl al, cl
    test al, [RN + RRRN_PMEET]
    jnz .no
    xor cx, cx
.l:
    cmp cx, [es:EH_NPOOL]
    jae .no
    push es
    mov al, cl
    push ax
    call ne_rec
    pop ax
    mov dl, [es:si + ER_TRIG]
    and dl, 7 | EF_PLACED
    cmp dl, TRIG_ARRIVE
    jne .n
    mov dl, [es:bx + 7]
    test dl, SF_PILOT
    jnz .n
    push cx
    mov cl, MEET_SHIFT
    shr dl, cl
    pop cx
    cmp dl, ah
    je .f
.n:
    pop es
    inc cx
    jmp short .l
.f:
    pop es
    ret                             ; (CF=0, AL the index)
.no:
    stc
    ret

; ne_scale - (REGULUS-SPEC 23.16.1-2; rrenc.scale_value) AX = a record's
; value, CL bit 5 (ERS_REW0) set when it is a REWARD from the faction whose
; STANDING is CH (signed) -> AX = v x (4 + the node's tier) / 4 - the ONE
; scaling rule, the missions' pay's (REGULUS-MISSIONS-PLAN 10) - then, a
; reward, + v x standing / 64 both ways (+23% at +15, -25% at -16: the
; floor 3v/4); at most 0FFFDh (never $0 / $1's codes). Clobbers DX
ne_scale:
    push bx
    mov bl, [SY + 13]
    and bx, 15
    add bx, 4
    mul bx
    shr dx, 1
    rcr ax, 1
    shr dx, 1
    rcr ax, 1
    or dx, dx
    jnz .cap
    test cl, ERS_REW0
    jz .ok
    mov bl, ch
    or bl, bl
    jz .ok                          ; (standing 0: no nudge)
    jns .p
    neg bl                          ; (23.16.2: |s|, the cut subtracted)
.p:
    push ax
    xor bh, bh
    mul bx                          ; DX:AX = v x |standing|
    mov bl, 6
.sh:
    shr dx, 1
    rcr ax, 1
    dec bl
    jnz .sh
    pop dx
    or ch, ch
    js .dn
    add ax, dx
    jc .cap
    jmp short .ok
.dn:
    sub dx, ax                      ; (at most v / 4 at -16: never a borrow,
    xchg ax, dx                     ; never 0 from 1 - THE FLOOR)
.ok:
    cmp ax, 0FFFDh
    jbe .x
.cap:
    mov ax, 0FFFDh
.x:
    pop bx
    ret

; ne_rep - AL = a faction (1..6; 0 none, past 6 - a step's 0FEh / 0FFh -
; none) -> AL = the run's STANDING with it, signed (24.10's RRRN_STAND,
; -16..+15; none: 0), the fire's ONE read (23.16.2). DS the state's: ES is
; the record's at the fire, so this is not ms_stand (which reads through
; ES). Keeps all but AL and the flags
ne_rep:
    push bx
    mov bx, RN + RRRN_STAND
    dec al                          ; (0 -> 0FFh: none)
    cmp al, 6
    xlat                            ; (flags kept)
    jb .x
    mov al, 0
.x:
    pop bx
    ret

; ne_arm - a jump DEPARTS (SPOOL -> JUMP): any live encounter is left behind;
; the destination's entry a SHORT record: armed, to fire at its stand-off.
; Clobbers all but DS ES BP
ne_arm:
    call ne_mgone                   ; (24.6: its ship left behind)
    mov word [NE_HOLD], 0           ; (a held place left: nothing to give back;
                                    ; NE_HOST with it, 23.16.2.1)
    mov byte [NE_LAST], 0FFh
    cmp word [RN + RRRN_MAGIC], 'RN'
    jne .x
    test byte [RN + RRRN_FLAGS], RRRNF_ALIVE
    jz .x
    mov bl, [NV + NVB_DEST]
    cmp bl, 0FFh
    je .x
    xor al, al
    call ne_entry
    jc .x
    mov [NE_REC], al
    push es
    call ne_rece
    mov al, [es:si + ER_TRIG]
    mov ah, [es:si + ER_STAND]
    pop es
    and al, 7
    cmp al, MS_TRIGS                ; (24.6) a STEP: MS_KIND 1..127 a SHORT
    jne .t
    or ah, ah
    jnz .s
.t:
    cmp al, TRIG_SHORT
    jne .x                          ; (an ARRIVE waits for the arrival)
    cmp byte [NE_CLS], NVK_BEACON - 1   ; (23.4.3.1) A BEACON'S: kept an
    jne .s                          ; interception when its own stream says,
    push ax                         ; else NOT ARMED - the arrival fires it,
    mov bx, BCN_SALT                ; the beacon HELD (rrenc.short_kept; a
    call ne_strm                    ; step, a beacon SITE: as before)
    cmp al, ODDS_BSHORT
    pop ax
    jae .x
.s:
    mov [NE_STAND], ah              ; (the jump's ticks read it here)
    mov al, [NE_I]
    mov [NE_POI], al
    mov byte [NE_STATE], NES_ARMED
.x:
    ret

; ---------------------------------------------------------------- MISSIONS (24)
; ne_mfind - ES = THE RUN'S RAM: A MISSION'S STEP at POI [NE_I] (24.4.4,
; 24.6) - an entry of the log on this node, not FIRED, not a DOCK, whose
; place is that POI (RESOLVED, resolved here at the system's first ask:
; ne_mres) or ANY of its classes -> CF=0 AL = the step's pool index,
; [NE_MPEND] the slot; CF=1 none, [NE_MPEND] 0FFh (the entry is no step's).
; Clobbers AX BX CX DX SI DI
ne_mfind:
    mov byte [NE_MPEND], 0FFh
    xor cx, cx
.l:
    mov al, ML_SIZE
    mul cl
    add ax, RN + RRRN_MLOG
    xchg ax, di
    cmp byte [di + ML_SET], 0
    je .n
    mov al, [di + ML_TNODE]
    cmp al, [RN + RRRN_NODE]
    jne .n
    mov al, [di + ML_STATE]
    test al, MLS_FIRED
    jnz .n
    and al, MLS_STEP
    mov ah, al                      ; (23.20: the header's record + 16 x the
    mov al, [di + ML_HDR]           ; step - a step has no pool row; NE_MPI
    mov [NE_MPI], al                ; the header's index, ne_rece the step)
    call ne_recs                    ; ES:SI the step
    cmp byte [es:si + MS_KIND], MS_DOCK
    je .n
    test byte [di + ML_STATE], MLS_RES
    jnz .r
    test byte [di + ML_STATE], MLS_ANY  ; (2026-12-11) an ANY is resolved too - a
    jz .rs                          ; save's MF_ANY step, which stranded - but
    cmp cl, ML_PLAYER               ; slot 6's: THROUGH ANY GATE (25.4)
    je .r
.rs:
    push cx
    call ne_mres
    pop cx
.r:
    mov bl, [NE_I]
    cmp bl, 0FFh                    ; (ne_mhere: resolving only, no POI asked)
    je .n
    test byte [di + ML_STATE], MLS_ANY
    jnz .any
    test byte [di + ML_STATE], MLS_SITE
    jz .rp
    call ne_msp                     ; (24.4.5) A MISSION SITE: the POI is its
    jne .n                          ; record's (SK_MSN, the id 80h | ML_TPOI)
    xor al, SI_RT
    cmp al, [di + ML_TPOI]
    je .hit
    jmp short .n
.rp:
    cmp bl, [di + ML_TPOI]
    je .hit
    jmp short .n
.any:
    push cx
    push si
    call ne_cls
    pop si
    mov cl, al
    mov ax, [es:si + ER_PLACES]
    shr ax, cl
    pop cx
    test al, 1
    jz .n
.hit:
    mov [NE_MPEND], cl
    mov al, [NE_MPI]
    mov es, [NE_ESEG]               ; (23.20: the home again for the caller)
    clc
    ret
.n:
    inc cx
    cmp cl, ML_N
    jb .l
    mov es, [NE_ESEG]
    stc
    ret

; ne_mhere - EVERY RUN TICK (ne_check, before si_tick sets HERE's bit): a
; log entry whose step is on THIS node and not yet RESOLVED - an ANY too but
; slot 6's (24.4.4,
; 2026-12-11) - an in-system mission taken here, the step after one done here
; - resolved NOW by ne_mfind's own rule (ne_mres: the WHERE YOU HAVE BEEN bits
; of this moment), so the log page and the system map know its POI while the
; player is still in the system. A lane's arrival has asked already (ne_lane,
; the node set and asked in one routine), so the gate arrived through is still
; a candidate as before. NE_MPEND (an armed step's slot) kept. Clobbers AX BX
; CX DX SI DI
ne_mhere:
    mov di, RN + RRRN_MLOG
    mov cx, ML_N
.l:
    cmp byte [di + ML_SET], 0
    je .n
    mov al, [di + ML_TNODE]
    cmp al, [RN + RRRN_NODE]
    jne .n
    test byte [di + ML_STATE], MLS_FIRED | MLS_RES
    jnz .n
    test byte [di + ML_STATE], MLS_ANY  ; (slot 6's ANY kept: ne_mfind's rule)
    jz .r
    cmp cx, ML_N - ML_PLAYER
    jne .r
.n:
    add di, ML_SIZE
    loop .l
    ret
.r:
    call ne_pool                    ; (none yet: the next tick asks again)
    jc .x
    push word [NE_MPEND]            ; (and NE_MPI)
    mov byte [NE_I], 0FFh           ; (no POI: ne_mfind resolves, matches none)
    push es
    mov es, [NE_ESEG]
    call ne_mfind
    pop es
    pop word [NE_MPEND]
.x:
    ret

; ne_msp - BL = a POI of RRST_SYS -> ZF=1 a live MISSION SITE (24.4.5: a
; local POI whose site byte is SK_MSN, SPENT clear), AL its id (80h | its
; record). Keeps all but AX
ne_msp:
    push bx
    mov al, 16
    mul bl
    xchg ax, bx
    mov al, [SYP + bx + 11]
    cmp byte [SYP + bx + 5], NVK_NEBULA + 1
    jb .x                           ; (a body: ZF=0)
    cmp byte [SYP + bx + 9], SI_MSN
.x:
    pop bx
    ret

; ne_mres - DS:DI an entry, ES:SI its step: ITS PLACE RESOLVED (24.4.4) -
; the ordinal mod the system's POIs of the first tier that has any: of its
; classes and unvisited (WHERE YOU HAVE BEEN clear), of its classes, any
; unvisited, any (2026-12-11: a step never strands; rrmsn.resolve) - that
; POI and RESOLVED. Clobbers AX BX CX DX
ne_mres:
    push bp
    call ne_tkn                     ; (24.4.4.1) BP the targets others hold
    call .m
    pop bp
    ret
.m:
    mov dh, 7                       ; THE TIERS (2026-12-11): DH bit 0 unvisited,
.t:                                 ; bit 1 of the step's classes, bit 2 no
    ;                                 target taken (24.4.4.1) - 7..4, 3..0
    push si
    mov ah, 0FFh
    call .c                         ; DL the count
    pop si
    or dl, dl
    jnz .h
    dec dh
    jns .t
    or byte [di + ML_STATE], MLS_ANY    ; (a system of no POI: none ships)
    ret
.h:
    mov al, [di + ML_TPOI]
    xor ah, ah
    div dl
    push si
    call .c                         ; BL that POI
    pop si
    mov [di + ML_TPOI], bl
    and byte [di + ML_STATE], ~(MLS_ANY | MLS_SITE) & 0FFh  ; (a save's ANY, its
    or byte [di + ML_STATE], MLS_RES    ; full table's SITE: TPOI the ordinal)
    ret
; .c - ES:SI a step, DH the tier, AH = the k-th wanted (0FFh: count) -> CF=0
; BL that POI; CF=1 DL the count. Clobbers AX BX CX DL SI
.c:
    mov dl, 0
    xor bx, bx
.cl:
    cmp bl, [SY + 3]
    jae .cx
    push ax
    push bx
    push si
    test dh, 4                      ; (24.4.4.1) another entry's target: not
    jz .c4                          ; a candidate in tiers 7..4
    mov cl, bl
    mov ax, 1
    shl ax, cl
    test bp, ax
    jnz .cv
.c4:
    test dh, 1
    jz .cc
    call ne_vbit                    ; (visited: not a candidate)
    jnz .cv
.cc:
    test dh, 2
    jz .cy
    call ne_cls
    pop si
    push si
    mov cl, al
    mov ax, [es:si + ER_PLACES]
    shr ax, cl
    and al, 1
    jmp short .ct
.cy:
    or sp, sp                       ; (ZF=0: any class a candidate)
    jmp short .ct
.cv:
    xor al, al
.ct:
    pop si
    pop bx
    pop ax
    jz .cn
    cmp dl, ah
    je .cf                          ; (CF = 0)
    inc dl
.cn:
    inc bl
    jmp short .cl
.cx:
    stc
.cf:
    ret

; ne_tkn - (24.4.4.1, 2026-12-12) DS:DI an entry -> BP a bit a POI 0-15
; another live entry holds as its RESOLVED step's place on DI's node (not a
; SITE's record; a DOCK's 0FFh none: rrmsn.taken, STN's ms_tkn) - and
; (24.4.4.2, 2026-12-20) the POI the player is AT, NAV's HERE (DI's node is
; RRRN_NODE: ne_mfind's), so a step placed where they stand goes elsewhere
; when anywhere else qualifies. Clobbers AX BX CX
ne_tkn:
    xor bp, bp
    mov cl, [NV + NVB_HERE]         ; (24.4.4.2) HERE: 0FFh open space, no bit
    cmp cl, 16
    jae .h
    inc bp
    shl bp, cl
.h:
    mov bx, RN + RRRN_MLOG
    mov ah, [di + ML_TNODE]
.l:
    cmp bx, di
    je .n
    cmp byte [bx + ML_SET], 0
    je .n
    cmp [bx + ML_TNODE], ah
    jne .n
    mov al, [bx + ML_STATE]
    and al, MLS_RES | MLS_SITE
    cmp al, MLS_RES
    jne .n
    mov cl, [bx + ML_TPOI]
    mov al, 1
    push ax
    xor ah, ah
    shl ax, cl
    or bp, ax
    pop ax
.n:
    add bx, ML_SIZE
    cmp bx, RN + RRRN_MLOG + ML_N * ML_SIZE
    jb .l
    ret

; ne_msfac - AH = a step's sfac 0FEh (the GIVER's faction) or 0FFh (the
; mission's RIVAL, 24.4.2), [NE_MSN] the slot -> AH the faction (no slot:
; 0, the holder's). Keeps all else
ne_msfac:
    push bx
    push cx
    push si
    push di
    mov cx, ax
    xor ah, ah
    mov al, [NE_MSN]
    cmp al, ML_N
    jae .x
    mov bl, ML_SIZE
    mul bl
    xchg ax, di
    mov bl, [RN + RRRN_MLOG + di + ML_GNODE]
    call rg_bx4
    shl bx, 1
    mov bl, [RN + RRRN_NODES + 3 + bx]
    and bx, 7                       ; BX the giver's holder
    mov ah, bl
    cmp ch, MS_SFGIVER
    je .x
    mov al, [RN + RRRN_MLOG + di + ML_HDR]
    push es
    push bx
    call ne_rec
    mov ah, [es:si + MD_RIVAL]
    pop bx
    pop es
    or ah, ah
    jnz .x
    mov ah, [cs:ms_rivalt + bx]
.x:
    mov al, cl
    pop di
    pop si
    pop cx
    pop bx
    ret

; ne_mgone - THE ENCOUNTER OVER (its ship killed, fled or left: ne_check, a
; jump's departure, a lane's): NES_NONE, and a FIRED step's ship gone
; (24.6) - KILL: RRRN_KILLS moved since the fire, the next step, else
; FAILED - but in SLOT 6, the END MISSION's fight NOT WON (25.8), the same
; step placed again (open, its body's visited bit clear: fought again
; there); GONE: the next step; past the last, DONE. Clobbers all but DS ES
; BP
ne_mgone:
    mov al, NES_NONE
    xchg al, [NE_STATE]
    cmp al, NES_SHIP
    jne .x
    mov al, 0FFh
    xchg al, [NE_MSN]
    cmp al, ML_N
    jae .x
    mov bl, al                      ; BL the slot
    mov ah, ML_SIZE
    mul ah
    xchg ax, di
    add di, RN + RRRN_MLOG
    test byte [di + ML_STATE], MLS_FIRED
    jz .x                           ; (its talk moved it on)
    mov al, [di + ML_STATE]
    and al, MLS_STEP
    mov cl, al                      ; CL the step
    mov ah, al                      ; (23.20: its header's record + 16 x it)
    mov al, [di + ML_HDR]
    push bx
    push es
    call ne_recs
    mov dl, [es:si + MS_FLAGS]
    mov al, [di + ML_HDR]
    call ne_rec
    mov ch, [es:si + MD_STEPS]
    pop es
    pop bx
    test dl, MF_KILL | MF_GONE
    jz .x
    mov ah, MSX_FAIL
    test dl, MF_KILL
    jz .nx
    mov dx, [RN + RRRN_KILLS]
    cmp dx, [NE_KILLS]
    je .nk
.nx:
    mov ah, MSX_DONE
    and ch, 7
    cmp cl, ch
    jae .e
    inc cx
.ad:
    mov al, bl
    MSCALL ms_adv
.x:
    ret
.nk:
    cmp bl, ML_PLAYER               ; (25.8) not won in the END MISSION:
    je .ad                          ; step CL again, never FAILED
.e:
    mov al, bl
    call ne_msend
    ret

; ne_msend - (size pass) MSCALL ms_end, once for its three callers: AL = a
; slot, AH = an ending. Keeps what the macro kept (the flags too)
ne_msend:
    MSCALL ms_end
    ret

; ne_mlane - (24.7) A LANE CROSSED: every IN-SYSTEM mission FAILED; a
; counted one a lane less, LAPSED at 0. Clobbers all but DS ES BP
ne_mlane:
    xor bx, bx
.l:
    mov al, ML_SIZE
    mul bl
    xchg ax, di
    cmp byte [RN + RRRN_MLOG + di + ML_SET], 0
    je .n
    mov al, [RN + RRRN_MLOG + di + ML_LANES]
    mov ah, MSX_FAIL
    cmp al, ML_INSYS
    je .e
    dec ax
    cmp al, 253
    jae .n                          ; (no limit)
    mov [RN + RRRN_MLOG + di + ML_LANES], al
    or al, al
    jnz .n
    mov ah, MSX_LAPSE
.e:
    mov al, bl
    push bx
    call ne_msend
    pop bx
.n:
    inc bx
    cmp bl, ML_N
    jb .l
    ret

; ne_stand - a JUMP tick (after its fuel): a SHORT armed for the jump's
; destination and the ship inside its stand-off of the stop point -> CF=1
; FIRED (the caller drops out where it is, the destination pinned: 23.4.3),
; never before the jump's first decision tick (RR_SIMVER 83, 17.8.5: reached
; earlier, it fires there - rrenc.stand_fires). Clobbers AX BX CX DX SI
ne_stand:
    cmp byte [NE_STATE], NES_ARMED
    jne .no
    call nv_jmin
    cmp ax, [NV + NVB_JT]
    ja .no
    xor si, si
.v:
    mov ax, [NV + NVB_PS + si]
    sub ax, [NV + NVB_P + si]
    mov [NP_V + si], ax
    inc si
    inc si
    cmp si, 6
    jb .v
    mov si, NP_V
    call nv_sq3                     ; DX:AX = |Ps - P|^2
    push dx
    push ax
    mov al, [NE_STAND]
    mov ah, 64                      ; (STAND_UNIT)
    mul ah
    mul ax                          ; DX:AX = stand^2
    pop bx
    pop cx
    cmp cx, dx
    ja .no
    jb .f
    cmp bx, ax
    ja .no
.f:
    mov al, [NE_REC]
    mov bl, [NE_POI]
    call ne_fire
    stc
    ret
.no:
    clc
    ret
