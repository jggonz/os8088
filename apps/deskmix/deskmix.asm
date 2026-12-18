; =============================================================================
; os8088 - apps/deskmix/deskmix.asm
;
; MIXER - Sticky App (SPEC.md 110.17): a compact, single-card hardware mixer
; widget pinned directly to the desktop with no dock tile and zero idle
; redraws. Provides Master, Wave (PCM), and a selectable 3rd channel (FM / CD /
; Line / Aux B), Master Mute toggle, Compact single-row mode (and CGA-compact
; layout), and one-click launch of full MIXER.O88.
;
; Ships exclusively via The Wire (DESKMIX.O88 / DESKMIX.WPK with --home
; STIKAPPS, SPEC.md 92.17.3), omitted from system floppies, built on the
; shared Sticky App library (STIK_LIB in DESK.DRV, SPEC.md 110.15). State is
; saved to SYSTEM\APPDATA\DESKMIX.DAT.
;
;   deskmix.asm    header, icon, card, payload, bss, entry, menus, keys, drag
;   dmmix.inc      SOUND.DRV polling, stereo scaling, mute/unmute, zero-idle tick
;   dmdraw.inc     1- or 4-plane RAM composer (BLITP / BLIT1), layouts, hit-test
;   build/dmart.inc  host-generated 5x7 small-caps & arrow glyphs
; =============================================================================

%define STIK_LIB                ; shared Sticky App library in DESK.DRV (110.15)
%include "os88api.inc"
%include "sndpkg.inc"

; The program name is the singleton's and the Sticky Apps menu's key (SPEC.md
; 110.5.2): it must not be 'Mixer', which is MIXER.O88's. The face says Mixer.
    OS88_HEADER 'Desk Mixer', dm_entry, OS88_F_ICON | OS88_F_DESK | OS88_F_STIK, OS88_HIGH | OS88_HIGHMEM

; 16x16 desktop icon (also STIK_ICON for boot-failure fallback row, 110.4):
; compact hardware unit with three horizontal faders.
    OS88_ICON16
    dw 0x0000, 0x3FFC, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE
    dw 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x3FFC, 0x0000
    dw 0x0000, 0x3FFC, 0x4002, 0x4602, 0x5FFA, 0x4602, 0x4002, 0x40C2
    dw 0x5FFA, 0x40C2, 0x4002, 0x4302, 0x5FFA, 0x4302, 0x3FFC, 0x0000
    OS88_ICON16_END

; 32x32 Sticky App card (SPEC.md 110.12): three staggered horizontal faders
; and two buttons below.
    OS88_STIKCARD 'Mixer', 'Quick desktop volume & mute'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '..############################..'
    OS88_STIKROW '.##############################.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##..............###.........##.'
    OS88_STIKROW '.##.####..#######...#######..##.'
    OS88_STIKROW '.##..............###.........##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##...........###............##.'
    OS88_STIKROW '.##.####..####...##########..##.'
    OS88_STIKROW '.##...........###............##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##.................###......##.'
    OS88_STIKROW '.##.####..##########...####..##.'
    OS88_STIKROW '.##.................###......##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##..#########....#########..##.'
    OS88_STIKROW '.##..#########....#########..##.'
    OS88_STIKROW '.##..#########....#########..##.'
    OS88_STIKROW '.##..#########....#########..##.'
    OS88_STIKROW '.##..#########....#########..##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##############################.'
    OS88_STIKROW '..############################..'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKCARD_END

; --- Payload v1 (SPEC.md 110.17.5) -------------------------------------------
; Mirrored in tools/os88stik.py (DESKMIX_*); tests/unit/t_stik.py pins them.
DMP_FLAGS   equ 0               ; db DMF_*
DMF_COMPACT equ 1               ; single-row compact bar (TALL/MID)
DMF_MUTED   equ 2               ; Master muted
DMF_INIT    equ 80h             ; defaults initialized
DMP_CH3     equ 1               ; db 3rd slider channel: 2=FM, 3=CD, 4=Line, 9=AuxB
DMP_PRE_L   equ 2               ; db saved pre-mute Master L (0..100)
DMP_PRE_R   equ 3               ; db saved pre-mute Master R (0..100)
DMP_PRE_LVL equ 4               ; db saved pre-mute Master smooth level (0..100)
DMP_LEN     equ 16
DMP_VER     equ 1

; --- Sticky App configuration (apps/os88stik.inc, SPEC.md 110.11, 110.15) ----
%define STIK_DATNAME 'DESKMIX.DAT'
%define STIK_CAP     'Mixer'
%define STIK_ISOPEN  'Mixer is open'
%define STIK_DMGREPLACE
%define STIK_ONTICK  dm_tick
%define STIK_DESKONLY
%define STIK_WIDGET
%define STIK_VARFACE
%define STIK_SIZEUP  dm_sizeup
%define STIK_WAKE    dm_wake
%define STIK_TAG     'Mixer'
%define STIK_FACE_W  192
%define STIK_RIGHT   240
%define STIK_LAYOUTS dm_lays
%define STIK_PAINTCARD dm_pcard
%define STIK_ONCARD  dm_oncard
%define STIK_ONCARDUP dm_oncardup
%define GFXE_TEXT
%define GFXE_BITS
%define GFXE_BAND_W  192
%define GFXE_BAND_H  16
%define GFXE_BAND_BUF dm_band
%define GFXE_NOBUTIL

STIK_PAYLEN equ DMP_LEN
STIK_PAYVER equ DMP_VER
STIK_ICON   equ 32
STIK_BSS    equ DM_BSS
KAP         equ STIK_PAY

; --- BSS (ours first, ending on a paragraph before STIK_BSS) -----------------
DM_W        equ 192
DM_STRIDE   equ 24
DM_SLAB     equ 36
DM_MBMAX    equ 7

%assign DMB 0
%macro DMV 2
%1 equ os88_image_end + DMB
%assign DMB DMB + %2
%endmacro
    DMV dm_win, 2               ; window pointer
    DMV dm_mono, 1              ; 1 if primary display is 1bpp
    DMV dm_dbpp, 1              ; current display bpp (1, 4, 8, 16)
    DMV dm_np, 1                ; composer planes (1 or 4)
    DMV dm_gok, 1               ; desktop ground sample valid
    DMV dm_gpar, 1              ; desktop ground parity
    DMV dm_par, 1               ; active pattern parity
    DMV dm_gq, 1                ; ground sample parity scratch
    ; Mixer channels & cached hardware readbacks (3 slots)
    DMV dm_chan, 3              ; active channel IDs (0, 1, CH3)
    DMV dm_lvl, 3               ; smooth displayed percentage 0..100
    DMV dm_flags, 3             ; MIX_STEREO / MIX_TONE flags per slot
    DMV dm_dirty, 1             ; dm_fetch dirty bitmask
    DMV dm_hw, 6                ; last hardware readback L/R pairs (3 words)
    DMV dm_base, 6              ; drag baseline L/R pairs (3 words)
    DMV dm_mask, 2              ; SOUND.DRV SNDV_MIXINFO channel bitmap
    DMV dm_oldmask, 2           ; previous dm_mask for dm_tick
    DMV dm_chip, 1              ; mixer chip kind (1/2/3)
    ; Interaction & deferred launch state
    DMV dm_drag, 1              ; active dragged slider slot (0..2) or 0FFh
    DMV dm_press, 1             ; pressed button target (DM_H_MUTE/MIXER) or 0FFh
    DMV dm_sel, 1               ; keyboard-focused slider slot (0..2)
    DMV dm_openq, 1             ; 1 = pending MIXER.O88 launch on dm_wake
    DMV dm_sdir, 2              ; saved current directory during MIXER.O88 search
    DMV dm_sdrv, 1              ; saved current volume during MIXER.O88 search
    DMV dm_fbuf, OSAPI_FIND_SZ  ; 24: directory search buffer
    ; Layout & composer state
    DMV dm_lay, 16              ; live STIK_LAYOUT record (STIK_VARFACE)
    DMV dm_lp, 2                ; pointer to active dm_ltab entry
    DMV dm_ch, 2                ; total card height
    DMV dm_r0, 2                ; damaged card rows r0..r1
    DMV dm_r1, 2
    DMV dm_y0, 2                ; current slab top/bottom/height/plane-step
    DMV dm_y1, 2
    DMV dm_sh, 2
    DMV dm_ps, 2
    DMV dm_pp, 2                ; active pattern table pointer
    DMV dm_pat, 8               ; active logical-colour 4-plane pattern
    DMV dm_gnd, 8               ; sampled desktop ground 4-plane pattern
    DMV dm_gsv, 32              ; OSAPI_GFX_SAVE scratch (up to 16bpp packed)
    DMV dm_gsx, 2               ; ground sample coords
    DMV dm_gsy, 2
    DMV dm_sp_b0, 2             ; dm_rect scratch: row count
    DMV dm_sp_b1, 2             ; whole middle bytes
    DMV dm_sp_adv, 2            ; row advance from last byte
    DMV dm_sp_pl, 1             ; planes left
    DMV dm_sp_par, 1            ; first row pattern parity
    DMV dm_cx0, 2               ; paint's card-local whole-byte column clip
    DMV dm_cx1, 2
    DMV dm_sp_lm, 1
    DMV dm_sp_rm, 1
    DMV dm_mb_n, 2              ; dm_mblk scratch: rows
    DMV dm_mb_k, 2              ; 2 byte columns inside clip (0FFh)
    DMV dm_mb, DM_MBMAX * 2     ; 14: 7 rows x 2 byte columns
    DMV dm_sl_lvl, 1            ; slider composer scratch
    DMV dm_sl_x0, 2
    DMV dm_sl_x1, 2
    DMV dm_bid, 1               ; button composer scratch
    DMV dm_bprs, 1
    DMV dm_bf, 1
    DMV dm_bh, 1
    DMV dm_bs, 1
    DMV dm_bi, 1
    DMV dm_pbuf, 6              ; percentage string scratch ('100%',0)
%assign DMB (DMB + 15) & ~15
    DMV dm_band, DM_STRIDE * DM_SLAB * 4   ; 3,456: 4-plane 192x36 band
%assign DMB (DMB + 15) & ~15
DM_BSS      equ DMB
%if DM_BSS % 16
  %error "deskmix: DM_BSS must end on a paragraph"
%endif

; =============================================================================
; dm_entry - package entry proc (DS = CS = ours, ES = KERNEL_SEG, UI task)
; in:  SI = loader's name (passed through to stik_load)
; out: CF = 0 launched, BX = window; CF = 1 refused
; =============================================================================
dm_entry:
    push si
    push di
    mov byte [dm_drag], 0FFh
    mov byte [dm_press], 0FFh
    mov byte [dm_sel], 0
    mov byte [dm_openq], 0
    mov word [dm_mask], 0
    mov word [dm_hw + 0], 0xFFFF
    mov word [dm_hw + 2], 0xFFFF
    mov word [dm_hw + 4], 0xFFFF
    mov di, dm_tpl
    call stik_load
    jc .out
    call OSAPI_VIDEO            ; DH = primary bpp
    mov al, 0
    cmp dh, 1
    ja .col
    inc al
.col:
    mov [dm_mono], al
    mov si, dm_tpl
    call OSAPI_WM_CREATE
    jc .out
    mov [dm_win], bx
    OS88_REGION_MOVABLE dm_ret
    call dm_fetch
    call dm_menulive
    mov si, dm_menus
    call OSAPI_MENU_SET
    call stik_made
    clc
.out:
    pop di
    pop si
    ret

; dm_ret - no-op relocation proc (OS88_REGION_MOVABLE: no extra heap claims)
dm_ret:
    ret

; dm_check_pay - validate payload v1; initialise defaults if uninitialised/bad
dm_check_pay:
    push ax
    test byte [KAP + DMP_FLAGS], DMF_INIT
    jz .def
    test byte [KAP + DMP_FLAGS], ~(DMF_INIT | DMF_COMPACT | DMF_MUTED)
    jnz .def
    mov al, [KAP + DMP_CH3]
    cmp al, 2
    je .ch_ok
    cmp al, 3
    je .ch_ok
    cmp al, 4
    je .ch_ok
    cmp al, 9
    jne .def
.ch_ok:
    cmp byte [KAP + DMP_PRE_L], 100
    ja .def
    cmp byte [KAP + DMP_PRE_R], 100
    ja .def
    cmp byte [KAP + DMP_PRE_LVL], 100
    jbe .ok
.def:
    mov byte [KAP + DMP_FLAGS], DMF_INIT
    mov byte [KAP + DMP_CH3], 2
    mov byte [KAP + DMP_PRE_L], 80
    mov byte [KAP + DMP_PRE_R], 80
    mov byte [KAP + DMP_PRE_LVL], 80
    mov word [KAP + 5], 0
    mov word [KAP + 7], 0
    mov word [KAP + 9], 0
    mov word [KAP + 11], 0
    mov word [KAP + 13], 0
    mov byte [KAP + 15], 0
.ok:
    pop ax
    ret

; =============================================================================
; Mouse handlers (STIK_ONCARD / W_ONDRAG / STIK_ONCARDUP)
; =============================================================================

; dm_oncard - AL = card 0, CX, DX = card-relative coords, SI = window, ES = KERNEL_SEG
dm_oncard:
    push ax
    push bx
    cmp word [dm_mask], 0
    je .drag                    ; unavailable card: allow dragging anywhere
    call dm_hit                 ; AL = DM_H_*
    cmp al, DM_H_NONE
    je .drag
    cmp al, DM_H_MUTE
    jae .btn
    ; Slider hit (AL = 0..2): verify channel exists in dm_mask
    call dm_sync                ; the press acts on the level as it is now
    push cx
    mov bx, ax
    xor bh, bh
    mov cl, [dm_chan + bx]
    mov ax, 1
    shl ax, cl
    test ax, [dm_mask]
    pop cx
    jz .drag
    mov [dm_drag], bl
    mov al, bl
    call dm_focus               ; the wedge follows the pressed slider
    mov byte [dm_press], 0FFh
    shl bx, 1
    mov ax, [dm_hw + bx]
    mov [dm_base + bx], ax      ; bank stereo ratio baseline for this drag
    call dm_hit_x               ; AL = 0..100
    mov dl, al
    mov al, [dm_drag]
    call dm_set_slot            ; immediate snap + 1 narrow blit
    jmp short .out
.btn:
    mov [dm_press], al
    mov byte [dm_drag], 0FFh
    call dm_draw_btn            ; depress button (1 narrow blit)
    jmp short .out
.drag:
    mov byte [dm_drag], 0FFh
    mov byte [dm_press], 0FFh
    mov bx, si
    mov al, 2                   ; OSAPI_WM_DESK DRAG
    call OSAPI_WM_DESK
.out:
    pop bx
    pop ax
    ret

; dm_ondrag - W_ONDRAG (CX, DX = screen coords, SI = window, ES = KERNEL_SEG, lock held)
dm_ondrag:
    push ax
    push dx
    push si
    cmp byte [dm_drag], 0FFh
    je .out
    call stik_org               ; AX = fx, DX = fy (clobbers AX, DX)
    sub cx, ax                  ; CX = card-relative X
    call dm_hit_x               ; AL = 0..100
    mov dl, al
    mov al, [dm_drag]
    call dm_set_slot            ; no-op if percent unchanged!
.out:
    pop si
    pop dx
    pop ax
    ret

; dm_oncardup - AL = card 0, CX, DX = card-relative coords, SI = window, ES = KERNEL_SEG
dm_oncardup:
    push ax
    push bx
    mov byte [dm_drag], 0FFh
    mov bl, [dm_press]
    cmp bl, 0FFh
    je .out
    mov byte [dm_press], 0FFh
    mov al, bl
    call dm_draw_btn            ; release button visually first
    call dm_hit
    cmp al, bl
    jne .out                    ; slid off -> cancel (SPEC.md 13.5)
    cmp bl, DM_H_MUTE
    je .mute
    call dm_open_mixer
    jmp short .out
.mute:
    call dm_mute_toggle
.out:
    pop bx
    pop ax
    ret

; =============================================================================
; Full MIXER.O88 launch via W_ONWAKE (OSAPI_PKG_START requires gfx lock FREE)
; =============================================================================
dm_open_mixer:
    cmp word [dm_mask], 0
    je .x                       ; no mixer: the button is greyed, so is this
    push bx
    mov byte [dm_openq], 1
    mov bx, [dm_win]
    call OSAPI_WM_WAKE
    pop bx
.x:
    ret

dm_wake:
    xor al, al
    xchg al, [dm_openq]
    or al, al
    jz .h
    test byte [stik_fl], STIK_F_QUIT
    jnz .h
    call dm_launch_mixer
.h:
    jmp stik_wake

; dm_launch_mixer - scan fixed disks then removable volumes for APPS\MIXER.O88
; (or root MIXER.O88) and start it via OSAPI_PKG_START. Lock is FREE.
dm_launch_mixer:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call OSAPI_FILE_HERE        ; DX = dir cluster, BL = vol
    mov [dm_sdir], dx
    mov [dm_sdrv], bl
    mov dh, VK_FIXED            ; pass 0: fixed disks first (skip floppy spin)
.pass:
    xor bl, bl                  ; volume 0..7
.vol:
    mov al, bl
    call OSAPI_VOL_KIND
    jc .next_vol
    cmp al, dh
    jne .next_vol
    push bx
    push dx
    xor dx, dx                  ; root of volume BL
    call OSAPI_FILE_GOTO_QM
    pop dx
    pop bx
    jc .next_vol
    ; Check APPS\MIXER.O88 first
    mov si, dm_s_apps
    mov cx, OSAPI_FT_DIR
    call dm_find_name
    jc .try_root
    push bx
    push dx
    mov dx, ax                  ; APPS cluster
    call OSAPI_FILE_GOTO_QM
    pop dx
    pop bx
    jc .try_root
    mov si, dm_s_mixo88
    mov cx, OSAPI_FT_PKG
    call dm_find_name
    jnc .found
    push bx
    push dx
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    pop dx
    pop bx
    jc .next_vol
.try_root:
    mov si, dm_s_mixo88
    mov cx, OSAPI_FT_PKG
    call dm_find_name
    jnc .found
.next_vol:
    inc bl
    cmp bl, 8
    jb .vol
    cmp dh, VK_FIXED
    jne .missing
    mov dh, VK_REMOVABLE        ; pass 1: removable floppies
    jmp short .pass
.found:
    mov si, dm_s_mixo88
    xor cx, cx
    xor dx, dx
    xor ax, ax
    mov es, ax
    call OSAPI_PKG_START
    jmp short .restore
.missing:
    push ds
    pop es
    mov si, dm_s_nomixer
    xor cx, cx
    call OSAPI_TOAST
.restore:
    mov dx, [dm_sdir]
    mov bl, [dm_sdrv]
    call OSAPI_FILE_GOTO_QM
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_find_name - search current directory for exact uppercase name DS:SI with
; type == CX (OSAPI_FT_DIR or OSAPI_FT_PKG).
; out: CF = 0, AX = first cluster (+16); CF = 1 not found.
dm_find_name:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    mov dx, cx                  ; DX = expected type
    xor cx, cx                  ; ordinal 0
.next:
    mov di, dm_fbuf
    call OSAPI_FILE_FIND
    jc .no
    cmp [dm_fbuf + 14], dx
    jne .next
    push cx
    push si
    mov di, dm_fbuf
.cmp:
    mov al, [si]
    cmp al, [di]
    jne .diff
    or al, al
    jz .match
    inc si
    inc di
    jmp short .cmp
.diff:
    pop si
    pop cx
    jmp short .next
.match:
    pop si
    pop cx
    mov ax, [dm_fbuf + 16]
    clc
    jmp short .out
.no:
    stc
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; =============================================================================
; Keyboard handler (W_ONKEY: AX = AL ASCII, AH scancode; SI = window, lock held)
; =============================================================================
dm_onkey:
    push ax
    push bx
    push cx
    push dx
    push si
    ; Esc: hand menu bar back to Locator
    cmp al, 0x1B
    jne .not_esc
    mov bx, [dm_win]
    mov al, 3                   ; OSAPI_WM_DESK RELEASE
    call OSAPI_WM_DESK
    jmp .out
.not_esc:
    ; Up / Down / Tab: cycle focused slider (0..2) in Full mode
    cmp ah, 48h                 ; Up
    je .k_prev
    cmp ah, 50h                 ; Down
    je .k_next
    cmp al, 9                   ; Tab
    je .k_next
    cmp ah, 4Bh                 ; Left: -5%
    je .k_m5
    cmp ah, 4Dh                 ; Right: +5%
    je .k_p5
    cmp al, '-'
    je .k_m1
    cmp al, '+'
    je .k_p1
    cmp al, '='
    je .k_p1
    cmp ah, 47h                 ; Home: 0%
    je .k_home
    cmp ah, 4Fh                 ; End: 100%
    je .k_end
    cmp al, 0x0D                ; Enter -> Open Full Mixer
    je .k_open
    mov bl, al
    or bl, 0x20
    cmp bl, 'm'
    je .k_mute
    cmp bl, 'c'
    je .k_comp
    cmp bl, 'o'
    je .k_open
    jmp .out
.k_prev:
    call dm_is_compact
    jnz .out
    mov al, [dm_sel]
    dec al
    jns .sel_ok
    mov al, 2
    jmp short .sel_ok
.k_next:
    call dm_is_compact
    jnz .out
    mov al, [dm_sel]
    inc al
    cmp al, 3
    jb .sel_ok
    xor al, al
.sel_ok:
    call dm_focus               ; move the wedge: 2 narrow blits
    jmp short .out
.k_m5:
    mov cl, -5
    jmp short .step
.k_p5:
    mov cl, 5
    jmp short .step
.k_m1:
    mov cl, -1
    jmp short .step
.k_p1:
    mov cl, 1
.step:
    call dm_sync                ; step from the level as it is now
    call dm_cur_slot            ; BL = active slot 0..2
    mov al, [dm_lvl + bx]
    cbw
    xchg ax, dx
    mov al, cl
    cbw
    add ax, dx
    jns .st_hi
    xor ax, ax
.st_hi:
    cmp ax, 100
    jbe .st_go
    mov ax, 100
.st_go:
    mov dl, al
    call dm_key_apply
    jmp short .out
.k_home:
    call dm_sync
    xor dl, dl
    call dm_key_apply
    jmp short .out
.k_end:
    call dm_sync
    mov dl, 100
    call dm_key_apply
    jmp short .out
.k_mute:
    call dm_mute_toggle
    jmp short .out
.k_comp:
    call dm_toggle_compact
    jmp short .out
.k_open:
    call dm_open_mixer
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dm_cur_slot:
    xor bh, bh
    mov bl, [dm_sel]
    call dm_is_compact
    jz .ok
    xor bl, bl
.ok:
    ret

dm_key_apply:
    cmp word [dm_mask], 0
    je .x
    call dm_cur_slot            ; BX = slot 0..2
    mov si, bx
    shl si, 1
    mov ax, [dm_hw + si]
    mov [dm_base + si], ax      ; fresh stereo baseline
    mov al, bl
    call dm_set_slot
.x:
    ret

; =============================================================================
; Mode & Channel toggles + Menus (SPEC.md 110.17.4)
; =============================================================================
dm_toggle_compact:
    cmp byte [stik_li], 2       ; CGA is always compact
    je .x
    xor byte [KAP + DMP_FLAGS], DMF_COMPACT
    call stik_touch
    call dm_menulive
    mov si, [dm_win]
    call dm_sizeup
    call stik_resize
.x:
    ret

dm_set_ch3:                     ; AL = channel ID (2, 3, 4, 9)
    cmp al, [KAP + DMP_CH3]
    je .x
    mov cl, al
    mov bx, 1
    shl bx, cl
    test bx, [dm_mask]
    jz .x
    mov [KAP + DMP_CH3], al
    call stik_touch
    mov word [dm_hw + 4], 0xFFFF
    mov ax, [dm_mask]
    mov [dm_oldmask], ax
    call dm_fetch               ; AH = dirty bits, as dm_tick's poll
    and ah, ~4 & 0FFh           ; slot 2's whole row is redrawn below
    call dm_poll_ah             ; the other rows, Mute, or a new mask
    mov ax, [dm_mask]
    cmp ax, [dm_oldmask]
    jne .x                      ; the whole card was repainted
    call dm_menulive
    ; Redraw slot 2 row (label + slider + pct)
    mov si, [dm_lp]
    mov bl, [si + DL_RPITCH]
    shl bl, 1
    add bl, [si + DL_ROW0Y]
    xor bh, bh
    mov dl, [si + DL_ROWH]
    xor dh, dh
    add dx, bx
    dec dx
    mov ax, 8
    mov cx, 183
    call dm_rrowsx
.x:
    ret

dm_about:
    push cx
    push si
    push es
    push ds
    pop es
    mov si, dm_s_about
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop si
    pop cx
    ret

; dm_menulive - refresh ticks and greying across Mixer, Channel, View menus
dm_menulive:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    ; --- Menu 0: Mixer -> Mute M ---
    mov al, ' '
    test byte [KAP + DMP_FLAGS], DMF_MUTED
    jz .m_set
    mov al, '*'
.m_set:
    mov [dm_mi_mute], al
    mov ax, dm_mi_mute
    mov bx, dm_mi_open
    cmp word [dm_mask], 0
    jne .m_ok
    dec ax                      ; MENU_DIS bytes: no mixer, nothing to mute
    dec bx                      ; or open (110.17.4)
.m_ok:
    mov [dm_i_mixer + 0], ax
    mov [dm_i_mixer + 2], bx
    ; --- Menu 1: Channel (FM/CD/Line/Aux B) ---
    mov bx, 0
    mov si, dm_ch_items
.chlp:
    mov al, [dm_ch_ids + bx]
    mov cl, al
    mov dx, 1
    shl dx, cl
    test dx, [dm_mask]
    jz .ch_dis
    call dm_is_compact
    jnz .ch_dis
    mov ax, [si]
    mov di, ax
    mov cl, ' '
    mov dl, [dm_chan + 2]
    cmp dl, [dm_ch_ids + bx]
    jne .ch_t
    mov cl, '*'
.ch_t:
    mov [di], cl
    jmp short .ch_put
.ch_dis:
    mov ax, [si]
    mov di, ax
    mov byte [di], ' '
    dec ax                      ; MENU_DIS byte
.ch_put:
    push bx
    shl bx, 1
    mov [dm_i_chan + bx], ax
    pop bx
    add si, 2
    inc bx
    cmp bx, 4
    jb .chlp
    ; --- Menu 2: View -> Compact C ---
    mov al, ' '
    call dm_is_compact
    jz .vc_t
    mov al, '*'
.vc_t:
    mov [dm_vi_comp], al
    mov ax, dm_vi_comp
    cmp byte [stik_li], 2       ; CGA always compact -> greyed
    jne .vc_ok
    mov ax, dm_vi_comp - 1
.vc_ok:
    mov [dm_i_view + 0], ax
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dm_ch_ids:   db 2, 3, 4, 9
dm_ch_items: dw dm_ci_fm, dm_ci_cd, dm_ci_line, dm_ci_aux

; dm_oncmd - menu handler: AH = menu index (0..2), AL = item index
dm_oncmd:
    push ax
    push bx
    push si
    or ah, ah
    jz .m_mixer
    cmp ah, 1
    je .m_chan
    ; Menu 2: View (item 0 = Compact)
    call dm_toggle_compact
    jmp short .out
.m_mixer:
    or al, al
    jz .mx_mute
    cmp al, 1
    je .mx_open
    call stik_quit
    jmp short .out
.mx_mute:
    call dm_mute_toggle
    jmp short .out
.mx_open:
    call dm_open_mixer
    jmp short .out
.m_chan:
    cmp al, 4
    jae .out
    xor ah, ah
    mov bx, ax
    mov al, [dm_ch_ids + bx]
    call dm_set_ch3
.out:
    pop si
    pop bx
    pop ax
    ret

; =============================================================================
; Window template, class, menus and static strings
; =============================================================================
dm_tpl:
    dw 400, 56, DM_W + 2, 120   ; stik_load sizes and places it (STIK_RIGHT)
    dw dm_title, dm_cls
    OS88_CLASS dm_cls, WF_KEEPH, PAINT, stik_paint, ONKEY, dm_onkey, \
               ONCLICK, stik_click, ABOUT, dm_about, ONWAKE, dm_wake, \
               ONCLOSE, stik_close, ONMOUSEUP, stik_mup, ONTIMER, stik_tick, \
               ONDRAG, dm_ondrag

dm_title:   db 'Mixer', 0

    OS88_MENUSET dm_menus, dm_title, dm_oncmd
        OS88_MENU dm_m_mixer, dm_i_mixer, 3
        OS88_MENU dm_m_chan,  dm_i_chan,  4
        OS88_MENU dm_m_view,  dm_i_view,  1
    OS88_MENUSET_END dm_menus

dm_m_mixer: db 'Mixer', 0
dm_m_chan:  db 'Channel', 0
dm_m_view:  db 'View', 0

dm_i_mixer: dw 0, dm_mi_open, dm_mi_close
            db MENU_DIS
dm_mi_mute: db '  Mute  M', 0
            db MENU_DIS
dm_mi_open: db 'Open Full Mixer...  O', 0
dm_mi_close: db 'Close', 0

dm_i_chan:  dw 0, 0, 0, 0
            db MENU_DIS
dm_ci_fm:   db '* FM / MIDI', 0
            db MENU_DIS
dm_ci_cd:   db '  CD', 0
            db MENU_DIS
dm_ci_line: db '  Line', 0
            db MENU_DIS
dm_ci_aux:  db '  Aux B', 0

dm_i_view:  dw 0
            db MENU_DIS
dm_vi_comp: db '  Compact  C', 0

dm_s_apps:   db 'APPS', 0
dm_s_mixo88: db 'MIXER.O88', 0
TOASTSTR dm_s_about,   'Mixer Sticky App (v1.0)'
TOASTSTR dm_s_nomixer, 'MIXER.O88 not found'

; --- Included modules (os88stik.inc BEFORE dmdraw.inc for STIK_LAYOUT!) ------
%include "dmmix.inc"
%include "os88gfx.inc"
%include "os88stik.inc"
%include "dmdraw.inc"
%include "dmart.inc"

    align 16, db 0              ; os88stik.inc's read lands on a paragraph
    OS88_BSS STIK_BSS_END
    OS88_IMAGE_END
