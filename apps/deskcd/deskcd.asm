; =============================================================================
; os8088 - apps/deskcd/deskcd.asm
;
; DESK CD - Sticky App (SPEC.md 110.18): a compact, single-card audio CD remote
; widget pinned directly to the desktop with no dock tile and zero idle
; redraws. Displays TRK XX/YY, MM:SS, play state, repeat indicator, and seek
; bar over 5 transport buttons and a VOL slider (Full/MID TALL & MID layouts),
; collapsing cleanly to a readout + [R]/[↗] + 5-button bar on CGA / Compact.
;
; Ships exclusively via The Wire (DESKCD.O88 / DESKCD.WPK with --home
; STIKAPPS, SPEC.md 92.17.3), omitted from system floppies, built on the
; shared Sticky App library (STIK_LIB in DESK.DRV, SPEC.md 110.15). State is
; saved to SYSTEM\APPDATA\DESKCD.DAT.
;
;   deskcd.asm     header, icon, card, payload, bss, entry, menus, keys, wake
;   dkcd.inc       CDROM.DRV control & polling (DRVC_CD), seek/vol/tick
;   dkdraw.inc     1- or 4-plane RAM composer (BLITP / BLIT1), layouts, hit-test
;   build/dkart.inc  host-generated 5x7 glyphs, 11x11/9x9 transport & 7x7 status icons
; =============================================================================

%define STIK_LIB                ; shared Sticky App library in DESK.DRV (110.15)
%include "os88api.inc"
%include "cdpkg.inc"

    OS88_HEADER 'Desk CD', dk_entry, OS88_F_ICON | OS88_F_DESK | OS88_F_STIK, OS88_HIGH | OS88_HIGHMEM

; 16x16 desktop icon (also STIK_ICON fallback): compact disc with glint.
    OS88_ICON16
    dw 0x07E0, 0x1FF8, 0x3FFC, 0x7FFE, 0x7FFE, 0xFFFF, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0x7FFE, 0x7FFE, 0x3FFC, 0x1FF8, 0x07E0
    dw 0x07E0, 0x1818, 0x2004, 0x4602, 0x4802, 0x9001, 0x8181, 0x8241
    dw 0x8241, 0x8181, 0x8009, 0x4012, 0x4062, 0x2004, 0x1818, 0x07E0
    OS88_ICON16_END

; 32x32 Sticky App menu card (SPEC.md 110.12): mini CD remote with dark LCD,
; 5 transport keys and VOL rail below.
    OS88_STIKCARD 'Desk CD', 'Mini CD audio remote'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '..############################..'
    OS88_STIKROW '.##############################.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##..######################..##.'
    OS88_STIKROW '.##..###.#####..####..#..##..##.'
    OS88_STIKROW '.##..######################..##.'
    OS88_STIKROW '.##..##.............#######..##.'
    OS88_STIKROW '.##..######################..##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##..####..####..####..####..##.'
    OS88_STIKROW '.##..####..####..####..####..##.'
    OS88_STIKROW '.##..####..####..####..####..##.'
    OS88_STIKROW '.##..####..####..####..####..##.'
    OS88_STIKROW '.##..####..####..####..####..##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##...........###............##.'
    OS88_STIKROW '.##.####..####...##########..##.'
    OS88_STIKROW '.##...........###............##.'
    OS88_STIKROW '.##..........................##.'
    OS88_STIKROW '.##############################.'
    OS88_STIKROW '..############################..'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKROW '................................'
    OS88_STIKCARD_END

; --- Payload v1 (SPEC.md 110.18.3) -------------------------------------------
; Mirrored in tools/os88stik.py (DESKCD_*); tests/unit/t_stik.py pins them.
DKP_FLAGS   equ 0               ; db DKF_*
DKF_COMPACT equ 1               ; single-row compact bar (TALL/MID)
DKF_REPEAT  equ 2               ; wrap repeat at disc end
DKF_AMBER   equ 4               ; amber LCD on colour displays
DKF_INIT    equ 80h             ; defaults initialized
DKP_VOL     equ 1               ; db saved VOL percentage (0..100, default 78)
DKP_LEN     equ 16
DKP_VER     equ 1

; --- Sticky App configuration (apps/os88stik.inc, SPEC.md 110.11, 110.15) ----
%define STIK_DATNAME 'DESKCD.DAT'
%define STIK_CAP     'Desk CD'
%define STIK_ISOPEN  'Desk CD is open'
%define STIK_DMGREPLACE
%define STIK_ONTICK  dk_tick
%define STIK_DESKONLY
%define STIK_WIDGET
%define STIK_VARFACE
%define STIK_SIZEUP  dk_sizeup
%define STIK_WAKE    dk_wake
%define STIK_TAG     'Desk CD'
%define STIK_FACE_W  176
%define STIK_RIGHT   230
%define STIK_LAYOUTS dk_lays
%define STIK_PAINTCARD dk_pcard
%define STIK_ONCARD  dk_oncard
%define STIK_ONCARDUP dk_oncardup
%define GFXE_TEXT
%define GFXE_BITS
%define GFXE_BAND_W  176
%define GFXE_BAND_H  16
%define GFXE_BAND_BUF dk_band
%define GFXE_NOBUTIL

STIK_PAYLEN equ DKP_LEN
STIK_PAYVER equ DKP_VER
STIK_ICON   equ 32
STIK_BSS    equ DK_BSS
KAP         equ STIK_PAY

; --- BSS (ours first, ending on a paragraph before STIK_BSS) -----------------
DK_W        equ 176
DK_STRIDE   equ 22
DK_SLAB     equ 38
DK_MBMAX    equ 11

%assign DKB 0
%macro DKV 2
%1 equ os88_image_end + DKB
%assign DKB DKB + %2
%endmacro
    DKV dk_win, 2               ; window pointer
    DKV dk_mono, 1              ; 1 if primary display is 1bpp
    DKV dk_dbpp, 1              ; current display bpp
    DKV dk_np, 1                ; composer planes (1 or 4)
    DKV dk_gok, 1               ; ground sample valid
    DKV dk_gpar, 1              ; ground parity
    DKV dk_par, 1               ; active parity
    DKV dk_gq, 1                ; parity scratch
    ; CD state & TOC cache
    DKV dk_state, 1             ; CPS_* (0..5)
    DKV dk_play, 1              ; CDS_* (0..4)
    DKV dk_first, 1             ; first track number on disc
    DKV dk_last, 1              ; last track number on disc
    DKV dk_sel, 1               ; current / selected track
    DKV dk_gen, 1               ; CDV_DISC media generation
    DKV dk_ours, 1              ; 1 if active play was started by us
    DKV dk_errn, 1              ; CPS_ERR: beats until the next probe
    DKV dk_vol, 1               ; 0..100 CD audio volume
    DKV dk_volok, 1             ; 1 if drive supports CDV_VOLUME
    DKV dk_secs, 2              ; elapsed seconds in track
    DKV dk_tlen, 2              ; selected track length in seconds
    DKV dk_ost, 1               ; dk_snap snapshot fields
    DKV dk_oplay, 1
    DKV dk_osel, 1
    DKV dk_olast, 1
    DKV dk_ovol, 1
    DKV dk_ovolok, 1
    DKV dk_osecs, 2
    DKV dk_ofw, 1               ; progress fill width (px) at the snapshot
    DKV dk_isaud, 13            ; DK_SETSZ: audio-track bitmap (1..99)
    DKV dk_tlens, 200           ; 100 words: track length by track index
    ; Interaction & CDRACK.O88 launch state
    DKV dk_drag, 1              ; 1 while dragging VOL slider
    DKV dk_press, 1             ; pressed button ID or 0FFh
    DKV dk_openq, 1             ; 1 = pending CDRACK.O88 launch on dk_wake
    DKV dk_sdir, 2
    DKV dk_sdrv, 1
    DKV dk_fbuf, OSAPI_FIND_SZ  ; 24 bytes directory search buffer
    ; Layout & composer state
    DKV dk_lay, 16
    DKV dk_lp, 2
    DKV dk_ch, 2
    DKV dk_r0, 2
    DKV dk_r1, 2
    DKV dk_y0, 2
    DKV dk_y1, 2
    DKV dk_sh, 2
    DKV dk_ps, 2
    DKV dk_pp, 2
    DKV dk_pat, 8
    DKV dk_gnd, 8
    DKV dk_gsv, 32
    DKV dk_gsx, 2
    DKV dk_gsy, 2
    DKV dk_sp_b0, 2
    DKV dk_sp_b1, 2
    DKV dk_sp_adv, 2
    DKV dk_sp_pl, 1
    DKV dk_sp_par, 1
    DKV dk_cx0, 2
    DKV dk_cx1, 2
    DKV dk_sp_lm, 1
    DKV dk_sp_rm, 1
    DKV dk_mb_n, 2
    DKV dk_mb_step, 1
    DKV dk_mb_k, 2
    DKV dk_mb, DK_MBMAX * 2     ; 22: up to 11 rows x 2 byte columns
    DKV dk_sl_lvl, 1
    DKV dk_sl_x0, 2
    DKV dk_sl_x1, 2
    DKV dk_bid, 1
    DKV dk_bprs, 1
    DKV dk_bf, 1
    DKV dk_bh, 1
    DKV dk_bs, 1
    DKV dk_bi, 1
    DKV dk_lbuf, 16             ; 'TRK 04/12' or 'NO CD DRIVER'
    DKV dk_tbuf, 8              ; '02:18'
    DKV dk_pbuf, 6              ; '100%'
%assign DKB (DKB + 15) & ~15
    DKV dk_band, DK_STRIDE * DK_SLAB * 4   ; 3,344: 4-plane 176x38 band
%assign DKB (DKB + 15) & ~15
DK_BSS      equ DKB
%if DK_BSS % 16
  %error "deskcd: DK_BSS must end on a paragraph"
%endif

; =============================================================================
; dk_entry - package entry proc (DS = CS = ours, ES = KERNEL_SEG, UI task)
; in:  SI = loader's name
; out: CF = 0 launched, BX = window; CF = 1 refused
; =============================================================================
dk_entry:
    push si
    push di
    mov byte [dk_drag], 0
    mov byte [dk_press], 0FFh
    mov byte [dk_openq], 0
    mov byte [dk_state], CPS_NODRV
    mov byte [dk_play], CDS_IDLE
    mov byte [dk_volok], 0
    mov byte [dk_vol], 78
    mov word [dk_secs], 0
    mov word [dk_tlen], 0
    mov byte [dk_first], 1
    mov byte [dk_last], 1
    mov byte [dk_sel], 1
    mov di, dk_tpl
    call stik_load
    jc .out
    call OSAPI_VIDEO
    mov al, 0
    cmp dh, 1
    ja .col
    inc al
.col:
    mov [dk_mono], al
    mov si, dk_tpl
    call OSAPI_WM_CREATE
    jc .out
    mov [dk_win], bx
    OS88_REGION_MOVABLE dk_ret
    call dk_disc
    call dk_menulive
    mov bx, [dk_win]
    mov si, dk_menus
    call OSAPI_MENU_SET
    call stik_made
    mov bx, [dk_win]
    clc
.out:
    pop di
    pop si
    ret

dk_ret:
    ret

; dk_check_pay - validate payload v1; initialize defaults if bad/uninitialized.
dk_check_pay:
    push ax
    test byte [KAP + DKP_FLAGS], DKF_INIT
    jz .def
    test byte [KAP + DKP_FLAGS], ~(DKF_INIT | DKF_COMPACT | DKF_REPEAT | DKF_AMBER)
    jnz .def
    cmp byte [KAP + DKP_VOL], 100
    jbe .ok
.def:
    mov byte [KAP + DKP_FLAGS], DKF_INIT
    mov byte [KAP + DKP_VOL], 78
    mov word [KAP + 2], 0
    mov word [KAP + 4], 0
    mov word [KAP + 6], 0
    mov word [KAP + 8], 0
    mov word [KAP + 10], 0
    mov word [KAP + 12], 0
    mov word [KAP + 14], 0
.ok:
    pop ax
    ret

; =============================================================================
; Mouse handlers (STIK_ONCARD / W_ONDRAG / STIK_ONCARDUP)
; =============================================================================
dk_oncard:
    push ax
    push bx
    call dk_hit                 ; AL = target ID
    cmp al, DK_H_NONE
    je .drag
    cmp al, DK_H_VOL
    je .vol
    cmp al, DK_H_PROG
    je .prog
    ; Button 0..6: only press if dk_bok says live
    call dk_bok
    jc .drag
    mov [dk_press], al
    mov byte [dk_drag], 0
    call dk_draw_btn            ; depress button (1 narrow blit)
    jmp short .out
.prog:
    cmp byte [dk_state], CPS_AUDIO
    jne .drag
    cmp word [dk_tlen], 0
    je .drag
    call dk_seek_x              ; CX = target secs
    call dk_seek
    jmp short .out
.vol:
    cmp byte [dk_volok], 0
    je .drag
    mov byte [dk_drag], 1
    mov byte [dk_press], 0FFh
    call dk_vol_x               ; AL = 0..100
    mov dl, al
    call dk_set_vol
    jmp short .out
.drag:
    mov byte [dk_drag], 0
    mov byte [dk_press], 0FFh
    mov bx, si
    mov al, 2                   ; OSAPI_WM_DESK DRAG
    call OSAPI_WM_DESK
.out:
    pop bx
    pop ax
    ret

dk_ondrag:
    push ax
    push dx
    push si
    cmp byte [dk_drag], 0
    je .out
    call stik_org               ; AX = fx, DX = fy
    sub cx, ax                  ; card-relative X
    call dk_vol_x
    mov dl, al
    call dk_set_vol             ; no-op if percentage unchanged
.out:
    pop si
    pop dx
    pop ax
    ret

dk_oncardup:
    push ax
    push bx
    mov byte [dk_drag], 0
    mov bl, [dk_press]
    cmp bl, 0FFh
    je .out
    mov byte [dk_press], 0FFh
    mov al, bl
    call dk_draw_btn
    call dk_hit
    cmp al, bl
    jne .out
    call dk_act
.out:
    pop bx
    pop ax
    ret

; =============================================================================
; Full CDRACK.O88 launch via W_ONWAKE (OSAPI_PKG_START requires gfx lock FREE)
; =============================================================================
dk_open_cdrack:
    push bx
    mov byte [dk_openq], 1
    mov bx, [dk_win]
    call OSAPI_WM_WAKE
    pop bx
    ret

dk_wake:
    xor al, al
    xchg al, [dk_openq]
    or al, al
    jz .h
    test byte [stik_fl], STIK_F_QUIT
    jnz .h
    call dk_launch_cdrack
.h:
    jmp stik_wake

; dk_launch_cdrack - scan fixed then removable volumes for SYSTEM\CDRACK.O88,
; APPS\CDRACK.O88, or root CDRACK.O88, and start it via OSAPI_PKG_START.
dk_launch_cdrack:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call OSAPI_FILE_HERE
    mov [dk_sdir], dx
    mov [dk_sdrv], bl
    mov dh, VK_FIXED
.pass:
    xor bl, bl
.vol:
    mov al, bl
    call OSAPI_VOL_KIND
    jc .next_vol
    cmp al, dh
    jne .next_vol
    ; 1. Try SYSTEM\CDRACK.O88
    mov si, dk_s_system
    call .try_dir
    jnc .found
    ; 2. Try APPS\CDRACK.O88
    mov si, dk_s_apps
    call .try_dir
    jnc .found
    ; 3. Try root CDRACK.O88
    push bx
    push dx
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    pop dx
    pop bx
    jc .next_vol
    mov si, dk_s_cdrako88
    mov cx, OSAPI_FT_PKG
    call dk_find_name
    jnc .found
.next_vol:
    inc bl
    cmp bl, 8
    jb .vol
    cmp dh, VK_FIXED
    jne .missing
    mov dh, VK_REMOVABLE
    jmp short .pass
.found:
    mov si, dk_s_cdrako88
    xor cx, cx
    xor dx, dx
    xor ax, ax
    mov es, ax
    call OSAPI_PKG_START
    jmp short .restore
.missing:
    push ds
    pop es
    mov si, dk_s_nocdrack
    xor cx, cx
    call OSAPI_TOAST
.restore:
    mov dx, [dk_sdir]
    mov bl, [dk_sdrv]
    call OSAPI_FILE_GOTO_QM
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; .try_dir - goto root of vol BL, enter folder DS:SI, find dk_s_cdrako88.
; out: CF = 0 found (and positioned in folder), CF = 1 not found.
.try_dir:
    push bx
    push dx
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    pop dx
    pop bx
    jc .td_no
    mov cx, OSAPI_FT_DIR
    call dk_find_name
    jc .td_no
    push bx
    push dx
    mov dx, ax
    call OSAPI_FILE_GOTO_QM
    pop dx
    pop bx
    jc .td_no
    push si
    mov si, dk_s_cdrako88
    mov cx, OSAPI_FT_PKG
    call dk_find_name
    pop si
    ret
.td_no:
    stc
    ret

dk_find_name:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    mov dx, cx
    xor cx, cx
.next:
    mov di, dk_fbuf
    call OSAPI_FILE_FIND
    jc .no
    cmp [dk_fbuf + 14], dx
    jne .next
    push cx
    push si
    mov di, dk_fbuf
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
    mov ax, [dk_fbuf + 16]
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
dk_onkey:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp al, 0x1B                ; Esc: hand menu bar back to Locator
    jne .not_esc
    mov bx, [dk_win]
    mov al, 3
    call OSAPI_WM_DESK
    jmp .out
.not_esc:
    cmp ah, 4Bh                 ; Left arrow -> Previous
    je .k_prev
    cmp ah, 4Dh                 ; Right arrow -> Next
    je .k_next
    cmp al, ' '                 ; Space -> Play/Pause
    je .k_play
    cmp al, '-'
    je .k_vm5
    cmp al, '+'
    je .k_vp5
    cmp al, '='
    je .k_vp5
    cmp al, 0x0D                ; Enter -> Open CDRack
    je .k_open
    mov bl, al
    or bl, 0x20
    cmp bl, 's'
    je .k_stop
    cmp bl, 'p'
    je .k_prev
    cmp bl, 'n'
    je .k_next
    cmp bl, 'e'
    je .k_eject
    cmp bl, 'r'
    je .k_repeat
    cmp bl, 'c'
    je .k_comp
    cmp bl, 'o'
    je .k_open
    jmp .out
.k_prev:
    mov al, B_PREV
    call dk_act
    jmp short .out
.k_play:
    mov al, B_PLAY
    call dk_act
    jmp short .out
.k_stop:
    mov al, B_STOP
    call dk_act
    jmp short .out
.k_next:
    mov al, B_NEXT
    call dk_act
    jmp short .out
.k_eject:
    mov al, B_EJECT
    call dk_act
    jmp short .out
.k_repeat:
    mov al, B_REPEAT
    call dk_act
    jmp short .out
.k_comp:
    call dk_toggle_compact
    jmp short .out
.k_open:
    call dk_open_cdrack
    jmp short .out
.k_vm5:
    mov al, [dk_vol]
    sub al, 5
    jae .vset
    xor al, al
    jmp short .vset
.k_vp5:
    mov al, [dk_vol]
    add al, 5
    cmp al, 100
    jbe .vset
    mov al, 100
.vset:
    mov dl, al
    call dk_set_vol
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; View / Option toggles & live menu refresh
; =============================================================================
dk_toggle_compact:
    cmp byte [stik_li], 2       ; CGA is always compact
    je .x
    xor byte [KAP + DKP_FLAGS], DKF_COMPACT
    call stik_touch
    call dk_menulive
    mov si, [dk_win]
    call dk_sizeup
    call stik_resize
.x:
    ret

dk_toggle_amber:
    cmp byte [dk_mono], 0
    jne .x
    xor byte [KAP + DKP_FLAGS], DKF_AMBER
    call stik_touch
    call dk_menulive
    call dk_draw_lcd
.x:
    ret

dk_about:
    push cx
    push si
    push es
    push ds
    pop es
    mov si, dk_s_about
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop si
    pop cx
    ret

; dk_menulive - refresh enabled states & checkmarks across CD / Options / View.
dk_menulive:
    push ax
    push bx
    push si
    push di
    ; Menu 0: CD (items 0..4 depend on dk_bok(B_*))
    xor bx, bx                  ; item index 0..4
    mov si, dk_m_cd_items
.cd_lp:
    mov al, [dk_m_cd_bids + bx]
    mov di, [si]
    call dk_bok
    jnc .cd_ok
    dec di                      ; MENU_DIS byte precedes string
.cd_ok:
    push bx
    shl bx, 1
    mov [dk_i_cd + bx], di
    pop bx
    add si, 2
    inc bx
    cmp bx, 5
    jb .cd_lp

    ; Menu 1: Options -> Repeat (0), Amber LCD (1)
    mov al, ' '
    test byte [KAP + DKP_FLAGS], DKF_REPEAT
    jz .r_set
    mov al, '*'
.r_set:
    mov [dk_oi_rep], al

    mov al, ' '
    test byte [KAP + DKP_FLAGS], DKF_AMBER
    jz .a_set
    mov al, '*'
.a_set:
    mov [dk_oi_amb], al
    mov ax, dk_oi_amb
    cmp byte [dk_mono], 0
    je .a_ok
    dec ax
.a_ok:
    call dk_is_compact
    jz .a_fin
    mov ax, dk_oi_amb - 1       ; Compact CGA-style has no LCD colour strip
.a_fin:
    mov [dk_i_opt + 2], ax

    ; Menu 2: View -> Compact C
    mov al, ' '
    call dk_is_compact
    jz .c_set
    mov al, '*'
.c_set:
    mov [dk_vi_comp], al
    mov ax, dk_vi_comp
    cmp byte [stik_li], 2
    jne .c_ok
    dec ax
.c_ok:
    mov [dk_i_view + 0], ax
    pop di
    pop si
    pop bx
    pop ax
    ret

dk_m_cd_bids:  db B_PLAY, B_STOP, B_PREV, B_NEXT, B_EJECT
dk_m_cd_items: dw dk_ci_play, dk_ci_stop, dk_ci_prev, dk_ci_next, dk_ci_eject

dk_oncmd:
    push ax
    or ah, ah
    jz .m_cd
    cmp ah, 1
    je .m_opt
    ; Menu 2: View -> Compact
    call dk_toggle_compact
    jmp short .out
.m_cd:
    cmp al, 5
    je .cd_open
    cmp al, 6
    je .cd_close
    cmp al, 5
    jae .out
    xor ah, ah
    push bx
    mov bx, ax
    mov al, [dk_m_cd_bids + bx]
    pop bx
    call dk_act
    jmp short .out
.cd_open:
    call dk_open_cdrack
    jmp short .out
.cd_close:
    call stik_quit
    jmp short .out
.m_opt:
    or al, al
    jnz .opt_amb
    mov al, B_REPEAT
    call dk_act
    jmp short .out
.opt_amb:
    call dk_toggle_amber
.out:
    pop ax
    ret

; =============================================================================
; Window template, class, menus and static strings
; =============================================================================
dk_tpl:
    dw 430, 56, DK_W + 2, 120   ; stik_load sizes and places it (STIK_RIGHT)
    dw dk_title, dk_cls
    OS88_CLASS dk_cls, WF_KEEPH, PAINT, stik_paint, ONKEY, dk_onkey, \
               ONCLICK, stik_click, ABOUT, dk_about, ONWAKE, dk_wake, \
               ONCLOSE, stik_close, ONMOUSEUP, stik_mup, ONTIMER, stik_tick, \
               ONDRAG, dk_ondrag

dk_title:   db 'Desk CD', 0

    OS88_MENUSET dk_menus, dk_title, dk_oncmd
        OS88_MENU dk_m_cd,   dk_i_cd,   7
        OS88_MENU dk_m_opt,  dk_i_opt,  2
        OS88_MENU dk_m_view, dk_i_view, 1
    OS88_MENUSET_END dk_menus

dk_m_cd:    db 'CD', 0
dk_m_opt:   db 'Options', 0
dk_m_view:  db 'View', 0

dk_i_cd:    dw 0, 0, 0, 0, 0, dk_ci_open, dk_ci_close
            db MENU_DIS
dk_ci_play: db 'Play / Pause  Space', 0
            db MENU_DIS
dk_ci_stop: db 'Stop  S', 0
            db MENU_DIS
dk_ci_prev: db 'Previous  P', 0
            db MENU_DIS
dk_ci_next: db 'Next  N', 0
            db MENU_DIS
dk_ci_eject: db 'Eject  E', 0
dk_ci_open: db 'Open CDRack...  O', 0
dk_ci_close: db 'Close', 0

dk_i_opt:   dw dk_oi_rep, 0
dk_oi_rep:  db '  Repeat  R', 0
            db MENU_DIS
dk_oi_amb:  db '  Amber LCD', 0

dk_i_view:  dw 0
            db MENU_DIS
dk_vi_comp: db '  Compact  C', 0

dk_s_system:   db 'SYSTEM', 0
dk_s_apps:     db 'APPS', 0
dk_s_cdrako88: db 'CDRACK.O88', 0
TOASTSTR dk_s_about,    'Desk CD Sticky (v1.0)'
TOASTSTR dk_s_nocdrack, 'CDRACK.O88 not found'

; --- Included modules (os88stik.inc BEFORE dkdraw.inc for STIK_LAYOUT!) ------
%include "dkcd.inc"
%include "os88gfx.inc"
%include "os88stik.inc"
%include "dkdraw.inc"
%include "dkart.inc"

    align 16, db 0              ; os88stik.inc's read lands on a paragraph
    OS88_BSS STIK_BSS_END
    OS88_IMAGE_END
