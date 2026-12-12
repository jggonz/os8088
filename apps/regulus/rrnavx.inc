; =============================================================================
; os8088 - apps/regulus/rrnavx.inc - NAV'S EXPORTS (REGULUS-SPEC 17.21.1, the
; shared-RAM plan's N1, RR_ABI 145): the arithmetic NAV and its screens
; share, held ONCE - in NAV - and far-called by SCR (rule 2: NAV is resident
; whenever SCR runs, in THE MODULE BLOCK; NOT loaded in a Skirmish's scan, so
; every export reads only NAV's image and the shared segments and writes
; nothing of NAV's - 17.21.1 lists each one's verdict).
;
; %included by NAV (NVX_NAV: the jump table, verb 6's word) and by SCR (the
; thunks under the routines' own names, their far pointers and nvx_bind).
; The contract is rrnavm.inc's: DS = STATE, ES = the CALLING module. SCR's
; thunk reads its far pointer through ES (`call far [es:nvx_fp + 4n]`);
; NAV's row sets ES = NAV's data segment out of the caller's link, read
; through the caller's ES at NVX_CTX - both modules lay rr_ctx there (seven
; verbs each) - so the routine reads NAV's tables `[es:...]` as it does
; inside NAV, and puts the caller's ES back:
;
;   SCR   nv_stop:  call far [es:nvx_fp + 4 * n]      ; 6 bytes
;                   ret
;   NAV   row n:    push es                           ; 11 bytes, at
;                   mov es, [es:NVX_CTX + RRC_LNAV + 4]  ; jt + 11n
;                   call nv_stop
;                   pop es
;                   retf
;
; NAV's own calls stay NEAR: its tick runs no row. A row is ~36 us + ~10 us
; a call on the 5150 (19.13.3's crossing, and the ES load); SCR makes them on
; its screens alone (17.21.1 counts them), never in a frame of flight.
;
; One export keeps the MISSIONS' contract rather than rrnavm.inc's: nvx_mend
; (RR_ABI 152) is NAV's ms_end (rrmsnc.inc, 24.7) for SCR's log page's one
; ABANDON - DS = the caller (its context block's STATE and SCENE are read at
; rr_ctx, NVX_CTX in both), ES = the caller at the row as every row's; it
; ends CANCELLED or ABANDONED only (FAILED's and LAPSED's words are NAV's
; image read through DS) and writes only STATE and SCENE.
; =============================================================================

; the exports, in the jump table's order (append only: an index is the ABI)
%define NVX_LIST nv_stop, nv_jpos, nv_zodds, nv_zone, nv_cos, nv_fsalvq, nv_pworked, fu_stock, fu_sold, nvx_mend, nv_pskim
NVX_ROW     equ 11
; (size pass) THE STATE ROWS, after them: routines that read and write
; STATE alone, through ES, and nothing of NAV's image - so the row keeps
; the caller's ES (STATE) and DS (the caller: its thunk reads the far
; pointer DS-relative), and is `call / retf`, 4 bytes; SCR's thunk 5
;   SCR   sf_settled: call far [nvx_fp + 4 * n]       ; DS = SCR, ES = STATE
;                     ret
;   NAV   row:        call sf_settled / retf
%define NVX_SLIST sf_settled, sr_find, sr_make
NVX_SROW    equ 4

    times (rr_ctx - $$) - NVX_CTX db 0 ; (rr_ctx at NVX_CTX, seven verbs, in NAV and
    times NVX_CTX - (rr_ctx - $$) db 0 ; SCR alike - NAV's rows read the caller's
                                ; link there: either TIMES is negative, and
                                ; the build fails, if not)

%ifdef NVX_NAV
; NAV: verb 6's word. ES = the caller on entry, NAV's own in the routine
%macro NVX_ROWS 1-*
 %rep %0
    push es
    mov es, [es:NVX_CTX + RRC_LNAV + 4]
    call %1
    pop es
    retf
  %rotate 1
 %endrep
%endmacro
%macro NVX_SROWS 1-*
 %rep %0
    call %1
    retf
  %rotate 1
 %endrep
%endmacro
nvx_jt:
    NVX_ROWS NVX_LIST
NVX_N       equ ($ - nvx_jt) / NVX_ROW
%if ($ - nvx_jt) != NVX_N * NVX_ROW
 %error "rrnavx: a row is not NVX_ROW bytes"
%endif
nvx_jts:
    NVX_SROWS NVX_SLIST
NVX_NS      equ ($ - nvx_jts) / NVX_SROW
%if ($ - nvx_jts) != NVX_NS * NVX_SROW
 %error "rrnavx: a state row is not NVX_SROW bytes"
%endif

; nvx_mend - the tenth row's (RR_ABI 152): AL = a slot, AH = MSX_CANCEL or
; MSX_ABANDON, DS = the caller -> ms_end on STATE (the row puts ES back)
nvx_mend:
    mov es, [rr_ctx + RRC_STATE]
    jmp ms_end

%else
; SCR: the thunks, under the routines' names - so no call site changed
%macro NVX_THUNKS 1-*
 %assign nvx_i 0
 %rep %0
%1:
    call far [es:nvx_fp + 4 * nvx_i]
    ret
  %assign nvx_i nvx_i + 1
  %rotate 1
 %endrep
%endmacro
    NVX_THUNKS NVX_LIST
NVX_N       equ nvx_i
%macro NVX_STHUNKS 1-*
 %assign nvx_i NVX_N
 %rep %0
%1:
    call far [nvx_fp + 4 * nvx_i]
    ret
  %assign nvx_i nvx_i + 1
  %rotate 1
 %endrep
%endmacro
    NVX_STHUNKS NVX_SLIST
NVX_NS      equ nvx_i - NVX_N
NVX_NT      equ nvx_i           ; nvx_fp's dds

; nvx_bind - nvx_fp made afresh if RRC_LNAV's code segment is not the one it
; holds (a door, a mode set, a real-mode bracket on kern_mega: rule 4); the
; first instruction of SCR's FRAME and its host door. DS = ours. Keeps every
; register (a frame verb's DX and CX are the counters)
nvx_bind:
    push ax
    mov ax, [rr_ctx + RRC_LNAV + 2]
    cmp ax, [nvx_fp + 2]
    je .r
    push bx
    push cx
    push dx
    mov dx, [rr_ctx + RRC_LNAV] ; (the jump table: a row NVX_ROW bytes,
    mov bx, nvx_fp              ; then the state rows NVX_SROW)
    mov cx, NVX_NT
.l:
    mov [bx], dx
    mov [bx + 2], ax
    add dx, NVX_ROW
    cmp bx, nvx_fp + 4 * NVX_N
    jb .n
    sub dx, NVX_ROW - NVX_SROW
.n:
    add bx, 4
    loop .l
    pop dx
    pop cx
    pop bx
.r:
    pop ax
    ret
%endif
