; =============================================================================
; os8088 - apps/regulus/rrnav.asm - REGULUS RUN's NAV module (slot M2)
;
; THE SYSTEM: Subspace Navigation, the jump, interception, the map and the
; interaction screens (docs/REGULUS-SPEC.md 17; docs/plans/REGULUS-NAV-PLAN.md).
;
; THIS IS WAVE N1's STUB. It is a whole module - header, the slot class's
; verbs, an INIT that reports - so that slot M2, the cache directory, the
; mode rows SYSTEM / JUMP / MAP / DOCK / PANEL and the keys can be exercised
; end to end before the navigation exists. What it does, all of it:
;
;   INIT    RRSV_TRACE 'NV' (564Eh); counts itself; notes RRDF_RESUME
;   TICK    counts; on a RISING EDGE of the input word's NAV bits:
;             RRIN_NAV   the overlay flag flips (nothing is drawn)
;             RRIN_JUMP  SYSTEM -> JUMP, JUMP -> SYSTEM (the abort)
;             RRIN_ACT   SYSTEM -> DOCK
;   FRAME   counts; drains ITS place in the key queue (RRSV_KEY):
;             M        SYSTEM -> MAP, MAP -> SYSTEM
;             S        SYSTEM -> PANEL, PANEL -> SYSTEM   (the scan key)
;             Esc      MAP, DOCK, PANEL -> SYSTEM   (SHL has Esc while flying)
;             Enter    DOCK -> SYSTEM
;
; None of those rules is the game's: Wave N4 replaces the bodies below with
; tools/rrnav.py's tick. What is the contract and stays: the header, the slot,
; the verbs, and THE REPORT BLOCK at the image's end (NVR_*), which a host
; reads at RRDB_SLOTSEG[RRS_M2] : RRH_IMAGE with no symbol map.
;
; The five rules (REGULUS-SPEC 3): no kernel call, no call to another module,
; nothing through CS, no banked segment, no boundary in a loop.
; =============================================================================
    cpu 8086
%include "rrabi.inc"

NV_VER      equ 0x0001          ; INFO's answer: the stub

    RR_MODULE RRM_NAV, RRS_M2
        RR_VERB nv_init         ; 0 INIT
        RR_VERB nv_exit         ; 1 EXIT
        RR_VERB nv_info         ; 2 INFO
        RR_VERB nv_exit         ; 3 SELFTEST (nothing to test: CF = 0)
        RR_VERB nv_tick         ; 4 RRV_M_TICK
        RR_VERB nv_frame        ; 5 RRV_M_FRAME
    RR_VERBS_END

nv_info:
    mov ax, NV_VER
nv_exit:
    clc
    retf

; INIT - AX.. as every verb's. The loader has zeroed the report block
nv_init:
    mov bx, 'NV'
    RR_SVC RRSV_TRACE
    mov es, [rr_ctx + RRC_SDS]
    mov al, [es:RR_DBG_OFF + RRDB_FLAGS]
    and al, RRDF_RESUME
    mov [nv_rep + NVR_RESUME], al
    mov byte [nv_rep + NVR_INIT], 1
    mov byte [nv_rep + NVR_PREV], (RRIN_NAV | RRIN_JUMP | RRIN_ACT) >> 8
    clc                         ; (a key held as we load is not a press)
    retf

; TICK - AX = the input word, DX = ticks
nv_tick:
    inc word [nv_rep + NVR_TICKS]
    mov al, ah
    and al, (RRIN_NAV | RRIN_JUMP | RRIN_ACT) >> 8
    mov ah, al
    xchg ah, [nv_rep + NVR_PREV]
    not ah
    and al, ah                  ; AL = the bits that ROSE this tick
    jz .x
    mov es, [rr_ctx + RRC_SDS]
    mov ah, [es:RR_DBG_OFF + RRDB_MODE]
    test al, RRIN_NAV >> 8
    jz .j
    xor byte [nv_rep + NVR_OVERLAY], 1
.j:
    test al, RRIN_JUMP >> 8
    jz .a
    mov al, RRMO_JUMP
    cmp ah, RRMO_SYSTEM
    je .go
    mov al, RRMO_SYSTEM
    cmp ah, RRMO_JUMP
    je .go
    jmp short .x
.a:
    test al, RRIN_ACT >> 8
    jz .x
    mov al, RRMO_DOCK
    cmp ah, RRMO_SYSTEM
    jne .x
.go:
    RR_SVC RRSV_MODEREQ
.x:
    clc
    retf

; FRAME - the keys that are not simulation (the map, the panel, a screen's
; way out), from this slot's own place in the key queue
nv_frame:
    inc word [nv_rep + NVR_FRAMES]
    mov es, [rr_ctx + RRC_SDS]
    mov bl, [es:RR_DBG_OFF + RRDB_MODE]
    mov [nv_rep + NVR_MODE], bl
.k:
    RR_SVC RRSV_KEY
    or ax, ax
    jz .x
    inc word [nv_rep + NVR_KEYS]
    mov [nv_rep + NVR_LAST], ax
    and al, 0DFh                ; (a letter: upper case)
    mov bl, [nv_rep + NVR_MODE]
    cmp bl, RRMO_SYSTEM
    jne .scr
    mov ah, RRMO_MAP
    cmp al, 'M'
    je .req
    mov ah, RRMO_PANEL
    cmp al, 'S'
    je .req
    jmp short .k
.scr:                           ; a screen of ours: its own key, or Esc, leaves
    cmp bl, RRMO_MAP
    jb .k
    mov ah, RRMO_SYSTEM
    cmp byte [nv_rep + NVR_LAST], 27
    je .req
    mov bh, 'M'
    cmp bl, RRMO_MAP
    je .own
    mov bh, 0Dh                 ; (Enter's 0Dh is 0Dh under the mask too)
    cmp bl, RRMO_DOCK
    je .own
    mov bh, 'S'
.own:
    cmp al, bh
    jne .k
.req:
    mov al, ah
    RR_SVC RRSV_MODEREQ
    jmp short .k
.x:
    clc
    retf

; THE REPORT BLOCK (REGULUS-SPEC 17.11): at the image's end, zeroed by the
; loader, for a host. Wave N4's NAV keeps it at the same place and grows it.
NVR_TICKS   equ 0               ; dw TICKs since the load
NVR_FRAMES  equ 2               ; dw FRAMEs since the load
NVR_KEYS    equ 4               ; dw keys it took from the queue
NVR_LAST    equ 6               ; dw the last of them (int 16h's AX)
NVR_INIT    equ 8               ; db 1: INIT ran
NVR_RESUME  equ 9               ; db RRDF_RESUME as INIT saw it
NVR_OVERLAY equ 10              ; db the overlay flag (RRIN_NAV flips it)
NVR_PREV    equ 11              ; db last tick's NAV bits (the word's high byte)
NVR_MODE    equ 12              ; db the mode at its last FRAME
NVR_SIZE    equ 16
nv_rep      equ rr_image_end
    RR_MODULE_END NVR_SIZE
