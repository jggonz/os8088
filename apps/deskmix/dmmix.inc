; =============================================================================
; os8088 - apps/deskmix/dmmix.inc
;
; Hardware mixer polling, stereo-ratio scaling, Mute/unmute state, and
; zero-idle-redraw tick handler (SPEC.md 34.15, 110.17).
;
; Reads/writes SOUND.DRV exclusively through OSAPI_DRV_CALL (DRVC_SOUND).
; Label prefix: dm_.
; =============================================================================

; dm_fetch - query SOUND.DRV mixer info and refresh slots 0..2.
; out: CF = 0 mixer available, CF = 1 unavailable ([dm_mask] = 0)
;      AH = dirty bits (bit 0..2 = slot 0..2 level/channel changed,
;                       bit 3 = DMF_MUTED cleared by external unmute)
;      Preserves BX, CX, DX, SI, DI.
dm_fetch:
    push bx
    push cx
    push dx
    push si
    push di
    mov byte [dm_dirty], 0
    mov bx, DRVC_SOUND * 256 + SNDV_IDENT
    call OSAPI_DRV_CALL
    jc .none
    cmp ax, SND_SIG
    jne .none
    mov bx, DRVC_SOUND * 256 + SNDV_MIXINFO
    call OSAPI_DRV_CALL
    jc .none
    or cx, cx
    jz .none
    mov [dm_chip], al
    mov [dm_mask], cx
    ; Resolve active channel IDs for the 3 slots
    mov byte [dm_chan + 0], 0   ; slot 0: Master
    mov byte [dm_chan + 1], 1   ; slot 1: PCM (Wave)
    mov al, [KAP + DMP_CH3]     ; slot 2: user-selected 3rd channel (2/3/4/9)
    mov cl, al
    mov dx, 1
    shl dx, cl
    test dx, [dm_mask]
    jnz .ch3_ok
    mov al, 2                   ; fallback to FM if card lacks chosen channel
.ch3_ok:
    cmp al, [dm_chan + 2]
    je .poll
    mov [dm_chan + 2], al
    mov word [dm_hw + 4], 0xFFFF
    or byte [dm_dirty], 4
.poll:
    xor si, si                  ; slot index 0..2
.slot:
    mov al, [dm_chan + si]
    mov cl, al
    mov dx, 1
    shl dx, cl
    test dx, [dm_mask]
    jz .slot_absent
    mov bx, DRVC_SOUND * 256 + SNDV_MIXGET
    call OSAPI_DRV_CALL
    jc .slot_absent
    mov bx, si
    shl bx, 1
    cmp cx, [dm_hw + bx]
    je .next                    ; unchanged: preserve smooth dragged position
    mov [dm_hw + bx], cx
    mov [dm_flags + si], dl
    ; Peak = max(L, R)
    mov al, cl
    cmp al, ch
    jae .pk
    mov al, ch
.pk:
    mov [dm_lvl + si], al
    mov cx, si
    mov ah, 1
    shl ah, cl
    or [dm_dirty], ah
    ; If Master was muted and hardware is now non-zero, clear DMF_MUTED
    or si, si
    jnz .next
    or al, al
    jz .next
    test byte [KAP + DMP_FLAGS], DMF_MUTED
    jz .next
    and byte [KAP + DMP_FLAGS], ~DMF_MUTED & 0FFh
    call stik_touch
    or byte [dm_dirty], 8
    jmp short .next
.slot_absent:
    mov bx, si
    shl bx, 1
    cmp word [dm_hw + bx], 0
    je .next
    mov word [dm_hw + bx], 0
    mov byte [dm_lvl + si], 0
    mov byte [dm_flags + si], 0
    mov cx, si
    mov ah, 1
    shl ah, cl
    or [dm_dirty], ah
.next:
    inc si
    cmp si, 3
    jb .slot
    mov ah, [dm_dirty]
    clc
    jmp short .out
.none:
    mov word [dm_mask], 0
    mov byte [dm_chip], 0
    mov word [dm_hw + 0], 0xFFFF
    mov word [dm_hw + 2], 0xFFFF
    mov word [dm_hw + 4], 0xFFFF
    mov ah, [dm_dirty]
    stc
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; dm_set_slot - set slot AL (0..2) to smooth percentage DL (0..100), preserving
; stereo ratio from [dm_base + slot*2]. Writes SOUND.DRV, reads back quantized
; hardware into dm_hw, keeps smooth dm_lvl = DL, and redraws ONLY that slot
; (plus Mute button if dragging Master up from muted).
; out: CF = 0 updated, CF = 1 no-op / unavailable
dm_set_slot:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp word [dm_mask], 0
    je .noop
    cmp al, 2
    ja .noop
    cmp dl, 100
    jbe .dl_ok
    mov dl, 100
.dl_ok:
    xor ah, ah
    mov si, ax                  ; SI = slot 0..2
    cmp dl, [dm_lvl + si]
    jne .go
    ; Same percent: if Master is muted and DL > 0, still unmute; else no-op
    or si, si
    jnz .noop
    or dl, dl
    jz .noop
    test byte [KAP + DMP_FLAGS], DMF_MUTED
    jz .noop
.go:
    mov bl, [dm_chan + si]
    mov cl, bl
    mov ax, 1
    shl ax, cl
    test ax, [dm_mask]
    jz .noop
    mov bx, si
    shl bx, 1
    mov cx, [dm_base + bx]      ; CX = baseline L/R pair
    mov al, dl                  ; AL = desired peak 0..100
    push dx
    call dm_scale               ; CL/CH = scaled L/R pair
    mov al, [dm_chan + si]
    mov bx, DRVC_SOUND * 256 + SNDV_MIXSET
    call OSAPI_DRV_CALL
    pop dx
    jc .noop
    mov [dm_lvl + si], dl       ; keep smooth dragged position (34.15)
    ; Read back quantized hardware pair so next tick sees no false diff
    mov al, [dm_chan + si]
    mov bx, DRVC_SOUND * 256 + SNDV_MIXGET
    call OSAPI_DRV_CALL
    jc .draw
    mov bx, si
    shl bx, 1
    mov [dm_hw + bx], cx
    mov [dm_flags + si], dl
.draw:
    ; If Master raised > 0 while muted, unmute cleanly
    or si, si
    jnz .draw_only
    cmp byte [dm_lvl + 0], 0
    je .draw_only
    test byte [KAP + DMP_FLAGS], DMF_MUTED
    jz .draw_only
    and byte [KAP + DMP_FLAGS], ~DMF_MUTED & 0FFh
    call stik_touch
    call dm_menulive
    call dm_draw_mute_and_master
    clc
    jmp short .out
.draw_only:
    mov ax, si
    call dm_draw_row            ; 1 narrow blit for this slider + pct!
    clc
    jmp short .out
.noop:
    stc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_mute_toggle - toggle Master mute, saving/restoring DMP_PRE_L/R/LVL.
dm_mute_toggle:
    push ax
    push bx
    push cx
    push dx
    call dm_sync                ; bank the level as it is now, not 2 s ago
    cmp word [dm_mask], 0
    je .out
    test word [dm_mask], 1
    jz .out
    test byte [KAP + DMP_FLAGS], DMF_MUTED
    jnz .unmute
    ; --- Mute: bank pre-mute Master levels if non-zero (hw or smooth lvl) ---
    mov cx, [dm_hw + 0]
    or cx, cx
    jnz .sv_hw
    mov al, [dm_lvl + 0]
    or al, al
    jz .chk_lvl
    mov cl, al
    mov ch, al
.sv_hw:
    mov [KAP + DMP_PRE_L], cl
    mov [KAP + DMP_PRE_R], ch
    mov al, [dm_lvl + 0]
    or al, al
    jnz .sv_lvl
    mov al, cl
    cmp al, ch
    jae .sv_lvl
    mov al, ch
.sv_lvl:
    mov [KAP + DMP_PRE_LVL], al
    jmp short .do_mute
.chk_lvl:
    cmp byte [KAP + DMP_PRE_L], 0
    jne .do_mute
    cmp byte [KAP + DMP_PRE_R], 0
    jne .do_mute
    mov byte [KAP + DMP_PRE_L], 80
    mov byte [KAP + DMP_PRE_R], 80
    mov byte [KAP + DMP_PRE_LVL], 80
.do_mute:
    or byte [KAP + DMP_FLAGS], DMF_MUTED
    xor cx, cx
    xor al, al
    mov bx, DRVC_SOUND * 256 + SNDV_MIXSET
    call OSAPI_DRV_CALL
    mov byte [dm_lvl + 0], 0
    mov al, 0
    mov bx, DRVC_SOUND * 256 + SNDV_MIXGET
    call OSAPI_DRV_CALL
    jc .redraw
    mov [dm_hw + 0], cx
    jmp short .redraw
.unmute:
    and byte [KAP + DMP_FLAGS], ~DMF_MUTED & 0FFh
    mov cl, [KAP + DMP_PRE_L]
    mov ch, [KAP + DMP_PRE_R]
    mov al, cl
    or al, ch
    jnz .set_pre
    mov cl, 80
    mov ch, 80
    mov byte [KAP + DMP_PRE_L], cl
    mov byte [KAP + DMP_PRE_R], ch
    mov byte [KAP + DMP_PRE_LVL], 80
.set_pre:
    xor al, al
    mov bx, DRVC_SOUND * 256 + SNDV_MIXSET
    call OSAPI_DRV_CALL
    mov al, [KAP + DMP_PRE_LVL]
    mov [dm_lvl + 0], al
    mov al, 0
    mov bx, DRVC_SOUND * 256 + SNDV_MIXGET
    call OSAPI_DRV_CALL
    jc .redraw
    mov [dm_hw + 0], cx
    mov [dm_base + 0], cx
.redraw:
    call stik_touch
    call dm_menulive
    call dm_draw_mute_and_master
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_scale - scale stereo baseline CX (CL=L, CH=R) to peak AL (0..100).
; Identical math to apps/os88mixui.inc's mixui_scale: a silent baseline
; restarts centered (CL = CH = AL). Clobbers DX, AX.
dm_scale:
    mov dl, cl
    cmp dl, ch
    jae .max
    mov dl, ch
.max:
    or dl, dl
    jnz .scale
    mov cl, al
    mov ch, al
    ret
.scale:
    mov dh, al
    mul cl
    div dl
    mov cl, al
    mov al, dh
    mul ch
    div dl
    mov ch, al
    ret

; =============================================================================
; dm_tick - STIK_ONTICK (UI task, gfx lock held): ZERO idle redraws!
; Polls SOUND.DRV every beat (~2s) so external changes (e.g. MIXER.O88 or the
; menu-bar popup) stay in sync; draws nothing when nothing changed.
; =============================================================================
dm_tick:
    cmp byte [dm_drag], 0FFh
    jne dm_poll_ah.busy         ; active slider drag: do not touch
; dm_poll - re-read SOUND.DRV and repaint only what changed. Clobbers AX, BX.
; out: CF = 0
dm_poll:
    mov ax, [dm_mask]
    mov [dm_oldmask], ax
    call dm_fetch               ; AH = dirty bits
; dm_poll_ah - in: AH = dm_fetch's dirty bits, [dm_oldmask] = the mask before
; it. Repaints the rows in AH, or the whole card for a new mask. Clobbers AX, BX.
dm_poll_ah:
    mov bx, [dm_mask]
    cmp bx, [dm_oldmask]
    jne .full                   ; driver loaded/unloaded/changed
    or ah, ah
    jz .idle                    ; nothing changed -> zero drawing calls!
    test ah, 8
    jz .rows
    call dm_menulive
    call dm_draw_mute_and_master
    and ah, ~9 & 0FFh
.rows:
    test ah, 1
    jz .r1
    push ax
    xor al, al
    call dm_draw_row
    pop ax
.r1:
    test ah, 2
    jz .r2
    push ax
    mov al, 1
    call dm_draw_row
    pop ax
.r2:
    test ah, 4
    jz .idle
    mov al, 2
    call dm_draw_row
.idle:
    clc
    ret
.full:
    call dm_menulive
    call dm_rall
    clc
    ret
.busy:
    stc                         ; a drag is an edit: a save owed waits (110.6)
    ret

; dm_sync - dm_poll for a gesture: it acts on the hardware as it is NOW, not
; as the last beat saw it (110.17.3). 5 driver calls, ~3.6 ms on the XT.
; Preserves all registers.
dm_sync:
    push ax
    push bx
    call dm_poll
    pop bx
    pop ax
    ret
