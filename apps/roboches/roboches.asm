; =============================================================================
; os8088 - apps/roboches/roboches.asm
;
; RobotChess (SPEC.md 142) — Animated Black-and-White Vector BattleChess.
;
; Six distinct articulated robot classes (Sentry Bot, Fortress Mech, Strider
; Mech, Arc Priest, Sovereign Mech, Overlord Mech), each with its own animated
; multi-phase vector capture attack inside a zoomed Battle Stage. Works on
; VGA (640x480), EGA (640x350), Hercules (720x348) and CGA (640x200) in both
; windowed and full screen (OSAPI_FULLSCREEN) modes, with true 1bpp inverted
; colour support for monochrome screens.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'RobotChess', rc_entry, OS88_F_ICON | OS88_F_PARTS, OS88_STACK_256 | OS88_HIGH | OS88_HIGHMEM

; --- embedded 16x16 desktop icon (SPEC.md 20.2, flags bit 0) -----------------
; Crowned robot chess helm silhouette with visor slit and broad shoulders.
    OS88_ICON16
    ; 16 mask rows (white underlay)
    dw 0x0180                       ; .......##.......
    dw 0x07E0                       ; .....######.....
    dw 0x0180                       ; .......##.......
    dw 0x0FF0                       ; ....########....
    dw 0x1FF8                       ; ...##########...
    dw 0x1FF8                       ; ...##########...
    dw 0x1FF8                       ; ...##########...
    dw 0x0FF0                       ; ....########....
    dw 0x3FFC                       ; ..############..
    dw 0x7FFE                       ; .##############.
    dw 0x7FFE                       ; .##############.
    dw 0x3FFC                       ; ..############..
    dw 0x1FF8                       ; ...##########...
    dw 0x3FFC                       ; ..############..
    dw 0x7FFE                       ; .##############.
    dw 0x0000                       ; ................
    ; 16 data rows (black pixels)
    dw 0x0180
    dw 0x07E0
    dw 0x0180
    dw 0x0FF0
    dw 0x1818
    dw 0x13C8                       ; visor bar
    dw 0x1818
    dw 0x0FF0
    dw 0x3C3C
    dw 0x67E6
    dw 0x6426
    dw 0x3FFC
    dw 0x1998
    dw 0x381C
    dw 0x7FFE
    dw 0x0000

; --- the robots' voices: one lazy, compressed speech bank (SPEC.md 142.5) ---
; tools/os88speak.py packs apps/roboches/voice/ into build/rcvox.bin (the part)
; and build/rcvox.inc (the SPK_* clip numbers). Fetched at entry when the
; speaker can play a clip; a machine without the memory plays without voices.
%define OP_ONMOVE rc_vox_moved          ; the bank's claim MOVES (SPEC.md
%include "os88parts.inc"                ;   20.12.12): rc_vox_moved re-reads it
%include "rcvox.inc"

RC_P_VOX equ 0
    OS88_PARTS_BEGIN 1
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 0 the speech bank
    OS88_PARTS_END

; =============================================================================
; ENTRY POINT
; =============================================================================

rc_entry:
    push es
    call op_load                    ; SI is the kernel's: FIRST (SPEC.md 20.12)
    pop es
    jnc .parts_ok
    ret
.parts_ok:
    push si
    push dx
    push cx

    ; Arm Alt+Enter hotkey tracking (SPEC.md 11.2.1.1)
    OS88_ALTENTER_ARM

    ; Create our desktop window
    mov si, rc_tpl
    call OSAPI_WM_CREATE
    jc .out
    mov [rc_win], bx

    ; Declare our package region movable (SPEC.md 66.6.1)
    OS88_REGION_MOVABLE

    ; Per-adapter preferred outer window dimensions (VGA/EGA, Hercules, CGA)
    mov si, rc_pref
    call OSAPI_WM_PREFER
    mov cx, 320
    mov dx, 152
    call OSAPI_WM_MINSIZE

    ; Default game & view settings
    mov byte [rc_players], 0        ; 0 = 1P vs AI, 1 = 2 Players, 2 = Demo AI
    mov byte [rc_human_side], SIDE_WHITE
    mov byte [rc_diff], 1           ; Tactician (depth 2 alpha-beta)
    mov byte [rc_cinematics], 1     ; Battle cinematics ON
    mov byte [rc_sound], 1          ; Sound ON
    mov byte [rc_invert], 0         ; Normal polarity (I toggles Invert Mono)
    mov byte [rc_fs], 0
    mov byte [rc_sel_sq], 0FFh
    mov word [rc_sel_sq_w], 0FFFFh
    mov byte [rc_cur_sq], 52        ; e2 initial keyboard cursor
    mov byte [rc_cur_on], 0
    mov byte [rc_mode], MODE_IDLE

    ; Load persisted settings (invert, cinematics, sound, diff) if present
    call rc_cfg_load

    ; The voices, when the speaker can play a clip on this kernel
    call rc_vox_init

    ; Seed RNG off system clock ticks for varied robot AI games
    call OSAPI_GET_TICKS
    call OSAPI_SRAND

    ; Reset chess board and generate opening legal moves
    call rc_board_init
    call rc_update_status

    ; Sync dynamic menu labels and attach menu bar
    call rc_sync_menus
    mov bx, [rc_win]
    mov si, rc_menus
    call OSAPI_MENU_SET
    clc
.out:
    pop cx
    pop dx
    pop si
    ret

; =============================================================================
; WINDOW CALLBACKS (gfx lock HELD, ES = KERNEL_SEG)
; =============================================================================

; -----------------------------------------------------------------------------
; rc_paint - W_PAINT: BX = window ptr, ES = KERNEL_SEG
; -----------------------------------------------------------------------------
rc_paint:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    ; Spawn restartable animation/AI worker on first paint (SPEC.md 20.6)
    cmp byte [rc_wspawned], 0
    jne .w_ok
    mov byte [rc_wspawned], 1
    mov bx, [rc_win]
    mov ax, rc_worker
    call OSAPI_TASK_SPAWN
.w_ok:
    mov bx, [rc_win]
    call rc_layout
    call rc_sync_menus              ; update mono/color invert menu label
    call rc_render_board_all
    call rc_draw_hud

    ; Draw About card on top if currently open
    cmp byte [rc_abon], 0
    je .no_ab
    mov bx, [rc_win]
    mov si, rc_ablines
    call os88ui_about_d
.no_ab:
    ; Restore resize grow box when windowed
    cmp byte [rc_fs], 0
    jne .done
    mov bx, [rc_win]
    call OSAPI_WM_GROW
.done:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_onresize - W_ONRESIZE: SI = window ptr
; -----------------------------------------------------------------------------
rc_onresize:
    push bx
    mov bx, si
    call rc_layout
    pop bx
    ret

; -----------------------------------------------------------------------------
; rc_redraw_two_sq - fast dirty-band redraw covering old sq AL and [rc_cur_sq]
rc_redraw_two_sq:
    push ax
    push bx
    push dx
    push si
    call rc_sq_center               ; DX = old by
    mov si, dx
    mov al, [rc_cur_sq]
    call rc_sq_center               ; DX = new by
    mov ax, si
    cmp ax, dx
    jle .ord
    xchg ax, dx
.ord:
    sub ax, [rcr_sy]
    sub ax, 14
    add dx, 14
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .out
    call rc_render_board_range
    call OSAPI_WM_CLIP_CLEAR
.out:
    pop si
    pop dx
    pop bx
    pop ax
    ret

; rc_cur_hidden - the mouse hides the keyboard cursor; rc_repaint_sel takes
; its marker away with the selection's (preserves every register)
rc_cur_hidden:
    cmp byte [rc_cur_on], 0
    je .ret
    mov byte [rc_cur_on], 0
    mov byte [rc_cur_gone], 1
.ret:
    ret

; rc_repaint_sel - a selection change from a callback (gfx lock held): with
; the scene cached, only the robot selected before ([rc_osel]) and the one
; now, their markers and the targets they show (SPEC.md 142.1.2)
rc_repaint_sel:
    cmp byte [rc_cok], 0
    je rc_repaint_now
    cmp byte [rc_mode], MODE_IDLE
    jne rc_repaint_now
    push ax
    push bx
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .out
    call rc_rects_begin
    mov al, [rc_osel]
    call rc_rect_selection
    mov al, [rc_sel_sq]
    call rc_rect_selection
    cmp byte [rc_cur_gone], 0
    je .cur
    mov byte [rc_cur_gone], 0
    mov al, [rc_cur_sq]
    call rc_rect_mark
.cur:
    call rc_rects_compose
    mov al, RC_FAST_COPY
    call rc_rects_show
    call rc_draw_hud
    cmp byte [rc_fs], 0
    jne .clr
    call OSAPI_WM_GROW
.clr:
    call OSAPI_WM_CLIP_CLEAR
.out:
    mov byte [rc_cur_gone], 0
    pop bx
    pop ax
    ret

; rc_repaint_now - self-initiated full repaint from callbacks (gfx lock held)
; -----------------------------------------------------------------------------
rc_repaint_now:
    push ax
    push bx
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .out
    call rc_render_board_all
    call rc_draw_hud
    cmp byte [rc_fs], 0
    jne .clr
    call OSAPI_WM_GROW
.clr:
    call OSAPI_WM_CLIP_CLEAR
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_onclick - W_ONCLICK: CX = screen_x, DX = screen_y, SI = window ptr
; -----------------------------------------------------------------------------
rc_onclick:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    call rc_abdismiss
    jc .out                         ; click spent dismissing About card

    ; Clicking during a Battle cinematic skips it immediately
    cmp byte [rc_mode], MODE_BATTLE
    jne .not_bat
    call rc_finish_battle
    call rc_repaint_now
    jmp .out
.not_bat:
    ; Clicking during a promotion prompt selects Queen (or press Q/R/B/N)
    cmp byte [rc_mode], MODE_PROMO
    jne .not_prm
    mov al, MVF_PROMO_Q
    call rc_apply_promo
    jmp .out
.not_prm:
    ; Control panel push buttons work in any state
    call rc_hit_button
    jc .not_btn
    call rc_do_button
    jmp .out
.not_btn:
    ; Ignore board clicks while walking, AI thinking, or game over
    cmp byte [rc_mode], MODE_IDLE
    jne .out
    call rc_is_ai_turn
    jc .out
    cmp byte [rc_status], ST_CHECK
    ja .out

    ; Hide keyboard cursor when using mouse
    call rc_cur_hidden

    mov ax, cx
    call rc_hit_square              ; AL = clicked square 0..63
    jc .deselect
    call rc_click_square
    jmp short .out

.deselect:
    cmp byte [rc_sel_sq], 0FFh
    je .out
    mov al, [rc_sel_sq]
    mov [rc_osel], al
    mov byte [rc_sel_sq], 0FFh
    mov word [rc_sel_sq_w], 0FFFFh
    call rc_cur_hidden              ; ...with the cursor the click hid
    call rc_repaint_sel

.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_onkey - W_ONKEY: AL = ascii, AH = scancode, SI = window ptr
; -----------------------------------------------------------------------------
rc_onkey:
    push ax
    push bx
    push cx
    push dx
    push si
    push di

    call rc_abdismiss
    jc .out

    ; Alt+Enter toggles Full Screen (SPEC.md 11.2.1.1)
    cmp ax, KEY_ALTENTER
    jne .not_ae
    call rc_fs_toggle
    jmp .out
.not_ae:

    ; Promotion choice keys Q / R / B / N when MODE_PROMO is active
    cmp byte [rc_mode], MODE_PROMO
    jne .not_promo
    mov bl, al
    or bl, 20h                      ; lowercase
    cmp bl, 'q'
    je .pq
    cmp bl, 'r'
    je .pr
    cmp bl, 'b'
    je .pb
    cmp bl, 'n'
    je .pn
    cmp al, 27                      ; Esc cancels promotion
    jne .out
    mov byte [rc_mode], MODE_IDLE
    call rc_repaint_now
    jmp .out
.pq:
    mov al, MVF_PROMO_Q
    call rc_apply_promo
    jmp .out
.pr:
    mov al, MVF_PROMO_R
    call rc_apply_promo
    jmp .out
.pb:
    mov al, MVF_PROMO_B
    call rc_apply_promo
    jmp .out
.pn:
    mov al, MVF_PROMO_N
    call rc_apply_promo
    jmp .out

.not_promo:
    ; Space or Enter skips an active Battle cinematic
    cmp byte [rc_mode], MODE_BATTLE
    jne .not_bskip
    cmp al, ' '
    je .do_bskip
    cmp al, 13
    jne .chk_global
.do_bskip:
    call rc_finish_battle
    call rc_repaint_now
    jmp .out
.not_bskip:

.chk_global:
    ; Global hotkeys (case-insensitive)
    mov bl, al
    or bl, 20h
    cmp bl, 'f'
    je .k_fs
    cmp bl, 'i'
    je .k_inv
    cmp bl, 'u'
    je .k_undo
    cmp bl, 'n'
    je .k_new
    cmp bl, 'b'
    je .k_cin
    cmp bl, 's'
    je .k_snd
    cmp al, 27                      ; Esc
    je .k_esc

    ; Arrow keys & Enter/Space for keyboard play
    cmp ah, KSC_UP
    je .k_up
    cmp ah, KSC_DOWN
    je .k_down
    cmp ah, KSC_LEFT
    je .k_left
    cmp ah, KSC_RIGHT
    je .k_right
    cmp al, 13
    je .k_act
    cmp al, ' '
    je .k_act
    jmp .out

.k_fs:
    call rc_fs_toggle
    jmp .out
.k_inv:
    call rc_toggle_invert
    jmp .out
.k_undo:
    call rc_do_undo
    jmp .out
.k_new:
    call rc_new_game
    jmp .out
.k_cin:
    call rc_toggle_cin
    jmp .out
.k_snd:
    call rc_toggle_snd
    jmp .out
.k_esc:
    cmp byte [rc_sel_sq], 0FFh
    je .esc_fs
    mov byte [rc_sel_sq], 0FFh
    mov word [rc_sel_sq_w], 0FFFFh
    call rc_repaint_now
    jmp .out
.esc_fs:
    cmp byte [rc_fs], 0
    je .out
    call rc_fs_exit
    jmp .out

.k_up:
    mov al, [rc_cur_sq]
    mov byte [rc_cur_on], 1
    cmp al, 8
    jb .cur_draw
    sub byte [rc_cur_sq], 8
    jmp short .cur_draw
.k_down:
    mov al, [rc_cur_sq]
    mov byte [rc_cur_on], 1
    cmp al, 56
    jae .cur_draw
    add byte [rc_cur_sq], 8
    jmp short .cur_draw
.k_left:
    mov al, [rc_cur_sq]
    mov byte [rc_cur_on], 1
    mov bl, al
    and bl, 7
    jz .cur_draw
    dec byte [rc_cur_sq]
    jmp short .cur_draw
.k_right:
    mov al, [rc_cur_sq]
    mov byte [rc_cur_on], 1
    mov bl, al
    and bl, 7
    cmp bl, 7
    jae .cur_draw
    inc byte [rc_cur_sq]
.cur_draw:
    ; Fast dirty-band cursor update (AL = old sq, [rc_cur_sq] = new sq)
    call rc_redraw_two_sq
    jmp .out

.k_act:
    cmp byte [rc_mode], MODE_IDLE
    jne .out
    call rc_is_ai_turn
    jc .out
    cmp byte [rc_status], ST_CHECK
    ja .out
    mov byte [rc_cur_on], 1
    mov al, [rc_cur_sq]
    call rc_click_square

.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_oncmd - AM_ONCMD: AL = item index, AH = menu index (0=Game, 1=View)
; -----------------------------------------------------------------------------
rc_oncmd:
    push ax
    push bx
    call rc_abdismiss

    cmp ah, 0
    jne .view_menu
    ; --- Game Menu ---
    cmp al, 0                       ; New Game
    je .c_new
    cmp al, 1                       ; Undo Move
    je .c_undo
    cmp al, 3                       ; 1P as White
    je .c_1pw
    cmp al, 4                       ; 1P as Black
    je .c_1pb
    cmp al, 5                       ; 2 Players
    je .c_2p
    cmp al, 6                       ; Robot Demo (AI vs AI)
    je .c_demo
    cmp al, 8                       ; Scout (Easy)
    je .c_d0
    cmp al, 9                       ; Tactician (Normal)
    je .c_d1
    cmp al, 10                      ; Overlord (Hard)
    je .c_d2
    jmp .out

.c_new:
    call rc_new_game
    jmp .out
.c_undo:
    call rc_do_undo
    jmp .out
.c_1pw:
    mov byte [rc_players], 0
    mov byte [rc_human_side], SIDE_WHITE
    call rc_new_game
    jmp .out
.c_1pb:
    mov byte [rc_players], 0
    mov byte [rc_human_side], SIDE_BLACK
    call rc_new_game
    jmp .out
.c_2p:
    mov byte [rc_players], 1
    call rc_new_game
    jmp short .out
.c_demo:
    mov byte [rc_players], 2
    call rc_new_game
    jmp short .out
.c_d0:
    mov byte [rc_diff], 0
    call rc_cfg_save
    call rc_sync_menus
    call rc_repaint_now
    jmp short .out
.c_d1:
    mov byte [rc_diff], 1
    call rc_cfg_save
    call rc_sync_menus
    call rc_repaint_now
    jmp short .out
.c_d2:
    mov byte [rc_diff], 2
    call rc_cfg_save
    call rc_sync_menus
    call rc_repaint_now
    jmp short .out

.view_menu:
    cmp ah, 1
    jne .out
    cmp al, 0                       ; Full Screen
    je .c_fs
    cmp al, 1                       ; Invert Monochrome / Colors
    je .c_inv
    cmp al, 2                       ; Battle Cinematics
    je .c_cin
    cmp al, 3                       ; Sound
    je .c_snd
    jmp short .out
.c_fs:
    call rc_fs_toggle
    jmp short .out
.c_inv:
    call rc_toggle_invert
    jmp short .out
.c_cin:
    call rc_toggle_cin
    jmp short .out
.c_snd:
    call rc_toggle_snd
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_about / rc_abdismiss - standard About card (os88ui.inc)
; -----------------------------------------------------------------------------
rc_about:
    push bx
    push si
    mov byte [rc_abon], 1
    mov bx, si
    mov si, rc_ablines
    call os88ui_about
    pop si
    pop bx
    ret

; out: CF = 1 if About card was open and dismissed, CF = 0 if it was closed
rc_abdismiss:
    cmp byte [rc_abon], 0
    je .no
    mov byte [rc_abon], 0
    call rc_repaint_now
    stc
    ret
.no:
    clc
    ret

; =============================================================================
; FULL SCREEN & INVERT MONOCHROME CONTROLS
; =============================================================================

rc_fs_toggle:
    cmp byte [rc_fs], 0
    jne rc_fs_exit
rc_fs_enter:
    push ax
    push bx
    cmp byte [rc_fs], 0
    jne .out
    mov byte [rc_fs], 1
    mov al, 1
    mov bx, [rc_win]
    call OSAPI_FULLSCREEN
    jnc .out
    mov byte [rc_fs], 0
.out:
    pop bx
    pop ax
    ret

rc_fs_exit:
    push ax
    push bx
    cmp byte [rc_fs], 0
    je .out
    mov byte [rc_fs], 0
    mov al, 0
    mov bx, [rc_win]
    call OSAPI_FULLSCREEN
.out:
    pop bx
    pop ax
    ret

rc_toggle_invert:
    xor byte [rc_invert], 1
    call rc_sync_menus
    call rc_cfg_save
    call rc_repaint_now
    ret

; Battle cinematics and sound: the setting, its menu label, the saved file and
; the control panel's button (callbacks: gfx lock held)
rc_toggle_cin:
    xor byte [rc_cinematics], 1
    jmp short rc_toggle_done
rc_toggle_snd:
    xor byte [rc_sound], 1
rc_toggle_done:
    call rc_sync_menus
    call rc_cfg_save
    call rc_hud_now
    ret

; rc_do_button - act on control panel button AL (0..5)
rc_do_button:
    cmp al, 0
    jne .b1
    jmp rc_do_undo
.b1:
    cmp al, 1
    jne .b2
    jmp rc_new_game
.b2:
    cmp al, 2
    je rc_toggle_cin
    cmp al, 3
    jne .b4
    jmp rc_fs_toggle
.b4:
    cmp al, 4
    jne .b5
    jmp rc_toggle_invert
.b5:
    jmp rc_toggle_snd

; Sync dynamic toggle labels in the View menu
rc_sync_menus:
    push ax
    ; Full Screen label
    mov ax, rc_mi_fs_on
    cmp byte [rc_fs], 0
    je .fs_l
    mov ax, rc_mi_fs_off
.fs_l:
    mov [rc_m_view_items + 0], ax

    ; Invert label: explicitly names Monochrome on 1bpp screens (Hercules/CGA)
    cmp byte [rc_vid_bpp], 1
    jne .inv_col
    mov ax, rc_mi_invm_off
    cmp byte [rc_invert], 0
    je .inv_set
    mov ax, rc_mi_invm_on
    jmp short .inv_set
.inv_col:
    mov ax, rc_mi_inv_off
    cmp byte [rc_invert], 0
    je .inv_set
    mov ax, rc_mi_inv_on
.inv_set:
    mov [rc_m_view_items + 2], ax

    ; Cinematics label
    mov ax, rc_mi_cin_on
    cmp byte [rc_cinematics], 0
    jne .cin_s
    mov ax, rc_mi_cin_off
.cin_s:
    mov [rc_m_view_items + 4], ax

    ; Sound label
    mov ax, rc_mi_snd_on
    cmp byte [rc_sound], 0
    jne .snd_s
    mov ax, rc_mi_snd_off
.snd_s:
    mov [rc_m_view_items + 6], ax
    pop ax
    ret

; =============================================================================
; GAMEPLAY FLOW, SELECTION, WALK & BATTLE STATE MACHINE
; =============================================================================

; rc_is_ai_turn - out CF = 1 if AI controls [rc_turn]
rc_is_ai_turn:
    cmp byte [rc_players], 1
    je .human
    cmp byte [rc_players], 2
    je .ai
    mov al, [rc_turn]
    cmp al, [rc_human_side]
    je .human
.ai:
    stc
    ret
.human:
    clc
    ret

rc_new_game:
    mov byte [rc_mode], MODE_IDLE
    mov byte [rc_ai_active], 0
    mov byte [rc_sel_sq], 0FFh
    mov word [rc_sel_sq_w], 0FFFFh
    call rc_board_init
    call rc_update_status
    call rc_repaint_now
    ret

rc_do_undo:
    mov byte [rc_mode], MODE_IDLE
    mov byte [rc_ai_active], 0
    mov byte [rc_sel_sq], 0FFh
    mov word [rc_sel_sq_w], 0FFFFh
    call rc_undo_ply
    jc .out
    ; In 1P mode, if undoing put us on the AI's turn, undo one more ply back to human!
    cmp byte [rc_players], 0
    jne .ok
    call rc_is_ai_turn
    jnc .ok
    call rc_undo_ply
.ok:
    call rc_repaint_now
.out:
    ret

; rc_click_square - handle human selection / move on square AL (0..63)
rc_click_square:
    push ax
    push bx
    push cx
    push si

    mov bl, [rc_sel_sq]
    mov [rc_osel], bl               ; what rc_repaint_sel must take away
    mov bl, al                      ; BL = clicked square
    ; If a square is already selected, check if (sel -> bl) is a legal move
    cmp byte [rc_sel_sq], 0FFh
    je .try_select

    mov cx, [rc_ui_mcnt]
    test cx, cx
    jz .try_select
    mov si, rc_ui_moves
.find_mv:
    mov al, [si + MV_FROM]
    cmp al, [rc_sel_sq]
    jne .fm_nx
    cmp [si + MV_TO], bl
    je .found_mv
.fm_nx:
    add si, MV_SZ
    loop .find_mv
    jmp short .try_select

.found_mv:
    ; If this is a pawn promotion move, ask the human for Q/R/B/N!
    test byte [si + MV_FLAGS], MVF_PROMO_M
    jz .launch_mv
    mov al, [si + MV_FROM]
    mov [rc_prm_from], al
    mov al, [si + MV_TO]
    mov [rc_prm_to], al
    mov byte [rc_mode], MODE_PROMO
    call rc_repaint_now
    jmp short .out

.launch_mv:
    mov byte [rc_sel_sq], 0FFh
    mov word [rc_sel_sq_w], 0FFFFh
    call rc_begin_move
    jmp short .out

.try_select:
    ; Select if square holds a friendly piece of [rc_turn]
    xor bh, bh
    mov al, [rc_sq + bx]
    test al, al
    jz .clr_sel
    and al, SIDE_MASK
    cmp al, [rc_turn]
    jne .clr_sel
    mov [rc_sel_sq], bl
    mov [rc_sel_sq_w], bx
    mov ax, 880
    mov cx, 1
    call rc_tone
    call rc_repaint_sel
    mov al, [rc_sq + bx]            ; ...and the robot answers
    mov si, rc_vox_select
    call rc_vox_type
    call rc_say_now
    jmp short .out

.clr_sel:
    cmp byte [rc_sel_sq], 0FFh
    je .out
    mov byte [rc_sel_sq], 0FFh
    mov word [rc_sel_sq_w], 0FFFFh
    call rc_repaint_sel
.out:
    pop si
    pop cx
    pop bx
    pop ax
    ret

; rc_apply_promo - finish a pending human promotion with flag AL (MVF_PROMO_*)
rc_apply_promo:
    push bx
    push cx
    push si
    mov bl, al
    mov cx, [rc_ui_mcnt]
    mov si, rc_ui_moves
.lp:
    mov al, [si + MV_FROM]
    cmp al, [rc_prm_from]
    jne .nx
    mov al, [si + MV_TO]
    cmp al, [rc_prm_to]
    jne .nx
    mov al, [si + MV_FLAGS]
    and al, MVF_PROMO_M
    cmp al, bl
    je .go
.nx:
    add si, MV_SZ
    loop .lp
    mov byte [rc_mode], MODE_IDLE
    jmp short .out
.go:
    mov byte [rc_sel_sq], 0FFh
    mov word [rc_sel_sq_w], 0FFFFh
    call rc_begin_move
.out:
    pop si
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; rc_begin_move - start animated board walk for move at DS:SI
; -----------------------------------------------------------------------------
rc_begin_move:
    push ax
    push bx
    push dx

    ; Copy pending move into rc_pend_mv
    mov ax, [si]
    mov [rc_pend_mv], ax
    mov ax, [si + 2]
    mov [rc_pend_mv + 2], ax

    mov bl, [si + MV_FROM]
    xor bh, bh
    call rc_note_marks              ; what the move's end must wipe
    mov [rc_wk_from_w], bx
    mov al, [rc_sq + bx]
    mov [rc_wk_pc], al

    ; Compute start & end canvas coordinates & scales
    mov al, bl
    call rc_sq_center
    mov [rc_wk_x0], ax
    mov [rc_wk_y0], dx
    mov ax, [rcr_sx]
    mov [rc_wk_sx0], ax
    mov ax, [rcr_sy]
    mov [rc_wk_sy0], ax

    mov al, [si + MV_TO]
    call rc_sq_center
    mov [rc_wk_x1], ax
    mov [rc_wk_y1], dx
    mov ax, [rcr_sx]
    mov [rc_wk_sx1], ax
    mov ax, [rcr_sy]
    mov [rc_wk_sy1], ax

    ; Face in horizontal direction of travel
    mov word [rc_wk_dir], 1
    mov ax, [rc_wk_x1]
    cmp ax, [rc_wk_x0]
    jge .dir_ok
    mov word [rc_wk_dir], -1
.dir_ok:
    mov byte [rc_wk_frm], 0
    call rc_walk_interp
    mov byte [rc_mode], MODE_WALK

    mov ax, 330
    mov cx, 1
    call rc_tone

    pop dx
    pop bx
    pop ax
    ret

; rc_walk_interp - interpolate walking piece position & depth row for [rc_wk_frm]
rc_walk_interp:
    push ax
    push bx
    push cx
    push dx

    mov bl, [rc_wk_frm]
    xor bh, bh                      ; t = 0..8

    ; x = x0 + (x1 - x0) * t / 8
    mov ax, [rc_wk_x1]
    sub ax, [rc_wk_x0]
    imul bx
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add ax, [rc_wk_x0]
    mov [rc_wk_x], ax

    ; y = y0 + (y1 - y0) * t / 8
    mov ax, [rc_wk_y1]
    sub ax, [rc_wk_y0]
    imul bx
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add ax, [rc_wk_y0]
    mov [rc_wk_y], ax

    ; Knight leaps high in a parabolic rocket arc over pieces!
    mov cl, [rc_wk_pc]
    and cl, TYPE_MASK
    cmp cl, PC_KNIGHT
    jne .no_arc
    ; arc = (16 - (t-4)^2) * sy0 / 24
    mov ax, bx
    sub ax, 4
    imul ax
    mov cx, 16
    sub cx, ax
    mov ax, [rc_wk_sy0]
    mul cx
    mov cl, 4
    shr ax, cl
    sub [rc_wk_y], ax
.no_arc:

    ; Interpolate scale sx, sy
    mov ax, [rc_wk_sx1]
    sub ax, [rc_wk_sx0]
    imul bx
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add ax, [rc_wk_sx0]
    mov [rc_wk_sx], ax

    mov ax, [rc_wk_sy1]
    sub ax, [rc_wk_sy0]
    imul bx
    sar ax, 1
    sar ax, 1
    sar ax, 1
    add ax, [rc_wk_sy0]
    mov [rc_wk_sy], ax

    ; Depth sort row = max(from_row, to_row) so walking robot never clips behind
    mov al, [rc_pend_mv + MV_FROM]
    shr al, 1
    shr al, 1
    shr al, 1
    mov ah, [rc_pend_mv + MV_TO]
    shr ah, 1
    shr ah, 1
    shr ah, 1
    cmp al, ah
    jae .rk_ok
    mov al, ah
.rk_ok:
    mov [rc_wk_row], al

    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_walk_done - called when board walk finishes; starts Battle Stage or commits
rc_walk_done:
    push ax
    push bx
    push si

    ; Is this a capture with Battle Cinematics enabled?
    test byte [rc_pend_mv + MV_FLAGS], MVF_CAP
    jz .just_commit
    cmp byte [rc_cinematics], 0
    je .just_commit

    ; Identify attacker & defender piece bytes
    mov al, [rc_wk_pc]
    mov [rc_bat_atk], al
    mov bl, [rc_pend_mv + MV_TO]
    xor bh, bh
    mov al, [rc_sq + bx]
    test byte [rc_pend_mv + MV_FLAGS], MVF_EP
    jz .def_ok
    mov al, [rc_turn]
    xor al, SIDE_MASK
    or al, PC_PAWN
.def_ok:
    mov [rc_bat_def], al
    mov byte [rc_bat_frm], 0
    mov byte [rc_mode], MODE_BATTLE
    mov al, [rc_bat_atk]            ; the attacker's battle cry
    mov si, rc_vox_attack
    call rc_vox_type
    call rc_say_post
    jmp short .out

.just_commit:
    call rc_commit_pending
.out:
    pop si
    pop bx
    pop ax
    ret

rc_finish_battle:
    call rc_commit_pending
    ret

; Commit [rc_pend_mv] to board, reset mode to IDLE, trigger check/mate sound
rc_commit_pending:
    push ax
    push cx
    push si
    mov byte [rc_mode], MODE_IDLE
    mov si, rc_pend_mv
    call rc_commit_move
    ; Play check/mate/move audio cue
    mov al, [rc_status]
    cmp al, ST_MATE
    je .sfx_mate
    cmp al, ST_CHECK
    je .sfx_chk
    jmp short .out
.sfx_chk:
    mov ax, 740
    mov cx, 3
    call rc_tone
    mov ax, SPK_KING_CHECK          ; the Overlord calls it
    call rc_say_post
    jmp short .out
.sfx_mate:
    mov ax, 523
    mov cx, 4
    call rc_tone
    mov ax, SPK_KING_MATE
    call rc_say_post
.out:
    pop si
    pop cx
    pop ax
    ret

; =============================================================================
; VOICES (SPEC.md 142.5): apps/os88speak.inc over the lazy bank part
; =============================================================================

; rc_vox_init - entry: fetch the bank when os88pcm_play can sound here
rc_vox_init:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov word [rc_vox_seg], 0
    call OSAPI_SND_CAPS             ; AX = caps
    test ax, SND_CAP_PCM_EXCL
    jz .out                         ; kern_small: no clip player, no bank
    mov al, RC_P_VOX
    call op_fetch                   ; CF=1: no room - a toast said so
    jc .out
    mov al, RC_P_VOX
    call op_seg
    mov [rc_vox_seg], ax
    mov al, RC_P_VOX
    call op_movable                 ; rc_vox_moved re-reads [rc_vox_seg]
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_vox_moved - OP_ONMOVE: the bank's claim moved; ask for it again
rc_vox_moved:
    mov al, RC_P_VOX
    call op_seg
    mov [rc_vox_seg], ax
    ret

; -----------------------------------------------------------------------------
; rc_cache_size - after a layout: the scene cache (SPEC.md 142.1.2) is one
; byte per 8 canvas pixels, [rc_bw]/8 by [rc_bh] (about 30 KB at most). It is
; claimed only from a heap that keeps 32 KB more free beside it, claimed again
; at every layout (rc_cache_sub's selectors go with the old claim), and its
; rows are stale until the next whole-board render
; ([rc_cok]). No claim: every frame is composed in full, as it always was.
; preserves: every register
; -----------------------------------------------------------------------------
RC_CACHE_SPARE equ 32 * 64          ; paragraphs the heap keeps free beside it
rc_cache_size:
    push ax
    push bx
    push cx
    push dx
    mov byte [rc_cok], 0
    mov byte [rc_stage_ok], 0
    ; Three parts in one claim: the scene, the bare-board layer (each
    ; rc_bw/8 x rc_bh) and the Battle Stage's own columns x its rows
    call rc_stage_xs
    call rc_dirty_cols
    mov ax, [rc_dcb0]
    mov [rc_scb0], ax
    mov dx, [rc_dcbn]
    mov [rc_scbn], dx
    mov ax, [rc_bat_h]
    inc ax
    mul dx                          ; stage bytes (< 64 KB)
    add ax, 15
    mov cl, 4
    shr ax, cl
    push ax                         ; stage paragraphs
    mov ax, [rc_bw]
    mov cl, 3
    shr ax, cl
    mov [rc_cstr], ax
    mul word [rc_bh]                ; DX:AX = bytes (< 64 KB)
    add ax, 15
    mov cl, 4
    shr ax, cl                      ; scene paragraphs
    mov [rc_lpara], ax
    shl ax, 1
    mov [rc_spara], ax
    pop cx
    add ax, cx                      ; all three
    cmp word [rc_cseg], 0           ; a new layout gives the claim back
    je .claim                       ; even when it still fits: its parts'
    mov dx, [rc_cseg]               ; SEG_SUB selectors go with it
    call OSAPI_MEM_FREE
    mov word [rc_cseg], 0
.claim:
    push ax
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P                ; AX = the largest run, paragraphs
    pop cx
    jc .out
    sub ax, RC_CACHE_SPARE
    jb .out
    cmp ax, cx
    jb .out                         ; not without crowding the heap
    mov ax, cx
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P                ; DX = base, AX = paragraphs granted
    jc .out
    mov [rc_cseg], dx
    mov ax, rc_cache_moved          ; it moves (SPEC.md 66): one word names it
    call OSAPI_MEM_MOVABLE
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_cache_moved - the compactor moved the cache: BX = old base, DX = new
rc_cache_moved:
    cmp bx, [rc_cseg]
    jne .out
    mov [rc_cseg], dx
.out:
    ret

; rc_vox_type - AL = piece byte, SI = a per-type clip row -> AX = clip
rc_vox_type:
    push bx
    mov bl, al
    and bx, TYPE_MASK
    mov ax, 0FFFFh
    jz .out
    dec bx
    shl bx, 1
    mov ax, [si + bx]
.out:
    pop bx
    ret

; rc_say_now - say clip AX from the UI task (a callback or W_ONWAKE). Blocks
; for the clip, the desktop frozen (SPEC.md 34.4); silent when Sound is off,
; there is no bank, or AX = 0FFFFh. Preserves every register.
rc_say_now:
    cmp ax, 0FFFFh
    je .ret
    cmp byte [rc_sound], 0
    je .ret
    push ax
    push bx
    push dx
    mov dx, [rc_vox_seg]
    mov bx, rc_pcm_tab
    call os88speak_say
    pop dx
    pop bx
    pop ax
.ret:
    ret

; rc_say_post - ask the UI task to say clip AX (the worker may not play one,
; SPEC.md 34.4): the clip is parked and the window woken. Preserves all.
rc_say_post:
    cmp ax, 0FFFFh
    je .ret
    cmp byte [rc_sound], 0
    je .ret
    cmp word [rc_vox_seg], 0
    je .ret
    push ax
    push bx
    inc ax
    mov [rc_say_req], ax
    mov bx, [rc_win]
    call OSAPI_WM_WAKE
    pop bx
    pop ax
.ret:
    ret

; rc_onwake - W_ONWAKE (UI task, lock not held): say the parked clip
rc_onwake:
    push ax
    xor ax, ax
    xchg ax, [rc_say_req]
    test ax, ax
    jz .out
    dec ax
    call rc_say_now
.out:
    pop ax
    ret

; Per-type clip rows (pawn, knight, bishop, rook, queen, king): rcvox.inc
rc_vox_select: SPK_ROW_SELECT
rc_vox_attack: SPK_ROW_ATTACK

; =============================================================================
; WORKER TASK (OS88_WORKER_RESTARTABLE, drives animations & AI ticks!)
; =============================================================================

rc_worker:
    OS88_WORKER_RESTARTABLE rc_worker

.loop:
    mov bx, [rc_win]
    call OSAPI_TASK_ALIVE           ; exits cleanly on window close; parks on compact

    call rc_pace                    ; one frame per 2 ticks (~110 ms, ~9 FPS),
                                    ; or at once when drawing took longer

    ; Pause animations while About card is displayed
    cmp byte [rc_abon], 0
    jne .loop

    ; --- Branch 1: Board Walk Animation ---
    cmp byte [rc_mode], MODE_WALK
    jne .not_walk
    inc byte [rc_wk_frm]
    cmp byte [rc_wk_frm], RC_WALK_FRAMES
    jbe .wk_draw
    call rc_walk_done
    call rc_worker_redraw_all
    jmp short .loop
.wk_draw:
    call rc_walk_interp
    call rc_worker_redraw_walk
    jmp short .loop

    ; --- Branch 2: Zoomed Vector Battle Stage ---
.not_walk:
    cmp byte [rc_mode], MODE_BATTLE
    jne .not_bat
    call rc_battle_sfx
    inc byte [rc_bat_frm]
    cmp byte [rc_bat_frm], RC_BAT_FRAMES
    jb .bt_draw
    call rc_finish_battle
    call rc_worker_redraw_all
    jmp short .loop
.bt_draw:
    call rc_worker_redraw_battle
    jmp short .loop

    ; --- Branch 3: Idle / AI Thinking ---
.not_bat:
    cmp byte [rc_mode], MODE_IDLE
    jne .loop

    cmp byte [rc_status], ST_CHECK
    ja .loop                        ; game over

    call rc_is_ai_turn
    jnc .human_idle

    ; AI's turn!
    cmp byte [rc_ai_active], 0
    jne .ai_cont
    call rc_ai_start
    cmp byte [rc_ai_active], 0
    je .loop
    call rc_worker_redraw_hud
.ai_cont:
    call rc_ai_step
    jnc .loop                       ; more root moves to evaluate next tick
    mov si, rc_ai_best
    call rc_begin_move
    call rc_worker_redraw_all
    jmp .loop

.human_idle:
    ; Subtle idle animation pulse (blinking antenna / hover bob on selected robot)
    inc byte [rc_idle_cnt]
    test byte [rc_idle_cnt], 3
    jnz .loop
%ifndef RC_FREEZE_IDLE               ; rcperf's frame-exact builds hold it
    inc byte [rc_idle_ph]
%endif
    cmp byte [rc_sel_sq], 0FFh
    je .loop
    mov bx, [rc_win]
    call OSAPI_WM_OBSCURED
    jc .loop
    call rc_worker_redraw_sel
    jmp .loop

; rc_pace - the worker's frame clock: sleep out what is left of
; RC_FRAME_TICKS since the last frame began, or only yield when the frame
; that just ended took longer (a fixed sleep after it made every slow frame
; that much slower). Clobbers AX, DX.
RC_FRAME_TICKS equ 2
rc_pace:
    call OSAPI_GET_TICKS            ; AX = now
    mov dx, [rc_next_tick]
    sub dx, ax                      ; ticks to the deadline
    jle .late
    cmp dx, RC_FRAME_TICKS
    jbe .wait
    mov dx, RC_FRAME_TICKS          ; a deadline from before a long stop
.wait:
    mov ax, dx
    call OSAPI_TASK_SLEEP
    jmp short .next
.late:
    call OSAPI_TASK_YIELD
.next:
    call OSAPI_GET_TICKS
    add ax, RC_FRAME_TICKS
    mov [rc_next_tick], ax
    ret

; Worker redraw helpers (acquire lock, check obscured, arm clip, draw, unlock)
rc_worker_redraw_all:
    push ax
    push bx
    call OSAPI_GFX_LOCK
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .unlk
    call rc_redraw_moved            ; only what the move changed, cached
    jnc .hud
    call rc_render_board_all
.hud:
    call rc_draw_hud
    cmp byte [rc_fs], 0
    jne .clr
    call OSAPI_WM_GROW
.clr:
    call OSAPI_WM_CLIP_CLEAR
.unlk:
    call OSAPI_GFX_UNLOCK
    pop bx
    pop ax
    ret

rc_worker_redraw_walk:
    push ax
    push bx
    push cx
    push dx
    call OSAPI_GFX_LOCK
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .unlk
    ; Dirty Y span covering both endpoints of the walk + knight jump arc!
    mov ax, [rc_wk_y0]
    mov dx, [rc_wk_y1]
    cmp ax, dx
    jle .yo
    xchg ax, dx
.yo:
    sub ax, [rc_wk_sy0]
    sub ax, 36
    add dx, 8
    ; The first frame repaints the whole span (the selection's marks and the
    ; robot's own square go); every later one only the walker's box, from the
    ; scene the first one left in the cache (SPEC.md 142.1.2)
    cmp byte [rc_cok], 0
    je .span
    cmp byte [rc_wk_frm], 1
    ja .box
    ; The first frame, cached: inside the span, the robot's square, the
    ; selection's markers and the walker - what the span repaint changed
    call rc_rects_begin
    mov [rc_rcy0], ax
    mov [rc_rcy1], dx
    mov al, [rc_pend_mv + MV_FROM]
    call rc_rect_sq
    call rc_rect_mark
    call rc_rect_targets
    call rc_walker_bbox
    call rc_rect_add
    call rc_rects_compose
    mov al, RC_FAST_WALK
    call rc_rects_show
    jmp .keep
.box:
    mov [rc_dy0], ax                ; the span bounds the box: what the
    mov [rc_dy1], dx                ; whole-span repaint would draw
    call rc_walker_bbox             ; AX..CX x, BX..DX y, now
    cmp ax, [rc_wkb_x0]
    jle .x0
    mov ax, [rc_wkb_x0]             ; ...joined with where it was
.x0:
    cmp cx, [rc_wkb_x1]
    jge .x1
    mov cx, [rc_wkb_x1]
.x1:
    cmp bx, [rc_wkb_y0]
    jle .y0
    mov bx, [rc_wkb_y0]
.y0:
    cmp dx, [rc_wkb_y1]
    jge .y1
    mov dx, [rc_wkb_y1]
.y1:
    cmp bx, [rc_dy0]
    jge .y0s
    mov bx, [rc_dy0]
.y0s:
    cmp dx, [rc_dy1]
    jle .y1s
    mov dx, [rc_dy1]
.y1s:
    mov [rc_dy0], bx
    mov [rc_dy1], dx
    call rc_dirty_cols              ; AX..CX -> [rc_dx0], [rc_dx1], byte columns
    mov byte [rc_fast], RC_FAST_WALK
    mov ax, bx
    call rc_render_board_range
    mov byte [rc_fast], 0
    jmp short .keep
.span:
    call rc_render_board_range
.keep:
    call rc_walker_bbox             ; where the walker is drawn now
    mov [rc_wkb_x0], ax
    mov [rc_wkb_x1], cx
    mov [rc_wkb_y0], bx
    mov [rc_wkb_y1], dx
    call OSAPI_WM_CLIP_CLEAR
.unlk:
    call OSAPI_GFX_UNLOCK
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_stage_xs - AX..CX = the canvas columns a battle frame redraws: the
; stage's, and a byte either side, where its fighters' strokes can run past
; its edge (the full-board renderer let them land there; rc_dirty_cols clips
; to the canvas). Preserves the rest.
rc_stage_xs:
    mov ax, [rc_bat_x0]
    mov cx, ax
    add cx, [rc_bat_w]
    add cx, 7
    sub ax, 8
    ret

; rc_dirty_cols - canvas x span AX..CX to whole bytes on the canvas:
; [rc_dx0]/[rc_dx1] = their pixels, [rc_dcb0]/[rc_dcbn] = its byte columns
; preserves: BX, DX, SI, DI, BP, ES (clobbers AX, CX)
rc_dirty_cols:
    test ax, ax
    jns .a
    xor ax, ax
.a:
    and al, 0F8h                    ; whole bytes: everything drawn is tested
    mov [rc_dx0], ax                ; against the pixels that are committed
    shr ax, 1
    shr ax, 1
    shr ax, 1
    mov [rc_dcb0], ax
    or cl, 7
    mov ax, [rc_bw]
    dec ax
    cmp cx, ax
    jle .b
    mov cx, ax
.b:
    mov [rc_dx1], cx
    shr cx, 1
    shr cx, 1
    shr cx, 1
    inc cx
    sub cx, [rc_dcb0]
    jg .c
    mov cx, 1
.c:
    mov [rc_dcbn], cx
    ret

; =============================================================================
; DIRTY RECTS (SPEC.md 142.1.2): what a move changes, drawn into the scene
; cache from the bare-board layer and then shown, instead of the whole window
; =============================================================================
RC_NRECT equ 24

; rc_rects_begin - empty the list; rows clip to the whole canvas
; preserves every register
rc_rects_begin:
    push ax
    mov word [rc_nrect], 0
    mov word [rc_rcy0], 0
    mov ax, [rc_bh]
    dec ax
    mov [rc_rcy1], ax
    pop ax
    ret

; rc_rect_add - canvas rect AX=x0, BX=y0, CX=x1, DX=y1 onto the list,
; clipped to the canvas and rows [rc_rcy0..rc_rcy1]; a full list grows its
; last entry. Keeps the union in rc_ux0..rc_uy1. Preserves every register.
rc_rect_add:
    push ax
    push bx
    push cx
    push dx
    push di
    test ax, ax
    jns .x0
    xor ax, ax
.x0:
    mov di, [rc_bw]
    dec di
    cmp cx, di
    jle .x1
    mov cx, di
.x1:
    test bx, bx
    jns .y0
    xor bx, bx
.y0:
    cmp bx, [rc_rcy0]
    jge .y0c
    mov bx, [rc_rcy0]
.y0c:
    cmp dx, [rc_rcy1]
    jle .y1c
    mov dx, [rc_rcy1]
.y1c:
    mov di, [rc_bh]
    dec di
    cmp dx, di
    jle .y1b
    mov dx, di
.y1b:
    cmp ax, cx
    jg .out
    cmp bx, dx
    jg .out
    mov di, [rc_nrect]
    test di, di
    jnz .grow_u
    mov [rc_ux0], ax
    mov [rc_uy0], bx
    mov [rc_ux1], cx
    mov [rc_uy1], dx
    jmp short .store
.grow_u:
    cmp ax, [rc_ux0]
    jge .u0
    mov [rc_ux0], ax
.u0:
    cmp bx, [rc_uy0]
    jge .u1
    mov [rc_uy0], bx
.u1:
    cmp cx, [rc_ux1]
    jle .u2
    mov [rc_ux1], cx
.u2:
    cmp dx, [rc_uy1]
    jle .store
    mov [rc_uy1], dx
.store:
    cmp di, RC_NRECT
    jb .new
    dec di                          ; full: the last one grows to hold it
    shl di, 1
    shl di, 1
    shl di, 1
    add di, rc_rects
    cmp ax, [di]
    jge .m0
    mov [di], ax
.m0:
    cmp bx, [di + 2]
    jge .m1
    mov [di + 2], bx
.m1:
    cmp cx, [di + 4]
    jle .m2
    mov [di + 4], cx
.m2:
    cmp dx, [di + 6]
    jle .out
    mov [di + 6], dx
    jmp short .out
.new:
    inc word [rc_nrect]
    shl di, 1
    shl di, 1
    shl di, 1
    add di, rc_rects
    mov [di], ax
    mov [di + 2], bx
    mov [di + 4], cx
    mov [di + 6], dx
.out:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_union_add - grow the union by canvas rect AX=x0, BX=y0, CX=x1, DX=y1
; without listing it: a rect the cache already holds, to be shown only.
; Needs a listed rect first. Preserves every register.
rc_union_add:
    cmp ax, [rc_ux0]
    jge .u0
    mov [rc_ux0], ax
.u0:
    cmp bx, [rc_uy0]
    jge .u1
    mov [rc_uy0], bx
.u1:
    cmp cx, [rc_ux1]
    jle .u2
    mov [rc_ux1], cx
.u2:
    cmp dx, [rc_uy1]
    jle .u3
    mov [rc_uy1], dx
.u3:
    ret

; rc_rect_sq - the box of a robot standing on square AL (AL >= 64: none)
; rc_rect_mark - the box of square AL's highlight marker (rc_mark_sq)
; preserve every register
rc_rect_sq:
    cmp al, 64
    jae .ret
    push ax
    push bx
    push cx
    push dx
    call rc_sq_center
    call rc_robot_box
    call rc_rect_add
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

rc_rect_mark:
    cmp al, 64
    jae .ret
    push ax
    push bx
    push cx
    push dx
    call rc_sq_center               ; the marker sits at (cx, by - 3), +-14
    mov cx, ax
    add cx, 15
    sub ax, 15
    mov bx, dx
    sub bx, 18
    add dx, 12
    call rc_rect_add
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; rc_rect_walker - the walker's box as last drawn ([rc_wkb_*])
rc_rect_walker:
    push ax
    push bx
    push cx
    push dx
    mov ax, [rc_wkb_x0]
    mov bx, [rc_wkb_y0]
    mov cx, [rc_wkb_x1]
    mov dx, [rc_wkb_y1]
    call rc_rect_add
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_rect_targets - the markers a human's selection showed ([rc_otg])
rc_rect_targets:
    push ax
    push cx
    push si
    mov cl, [rc_notg]
    xor ch, ch
    jcxz .out
    mov si, rc_otg
.lp:
    mov al, [si]
    call rc_rect_mark
    inc si
    loop .lp
.out:
    pop si
    pop cx
    pop ax
    ret

; rc_rect_selection - square AL's robot, its marker and every target its
; selection shows (AL >= 64: none). Preserves every register.
rc_rect_selection:
    cmp al, 64
    jae .ret
    push cx
    push si
    call rc_rect_sq
    call rc_rect_mark
    mov cx, [rc_ui_mcnt]
    jcxz .out
    mov si, rc_ui_moves
.lp:
    cmp [si + MV_FROM], al
    jne .nx
    push ax
    mov al, [si + MV_TO]
    call rc_rect_mark
    pop ax
.nx:
    add si, MV_SZ
    loop .lp
.out:
    pop si
    pop cx
.ret:
    ret

; rc_rects_compose - draw every listed rect into the scene cache (no commit)
; rc_rects_show - commit the union with RC_FAST_* AL (COPY, WALK or BAT)
; rc_show - commit canvas rect AX=x0, BX=y0, CX=x1, DX=y1 with RC_FAST_* SI
; gfx lock held, clip armed; preserve every register
rc_rects_compose:
    push ax
    push bx
    push cx
    push dx
    push si
    call rc_rects_merge
    mov si, rc_rects
    mov cx, [rc_nrect]
    jcxz .out
.lp:
    push cx
    mov ax, [si]
    mov cx, [si + 4]
    call rc_dirty_cols
    mov ax, [si + 2]
    mov dx, [si + 6]
    mov [rc_dy0], ax
    mov [rc_dy1], dx
    mov byte [rc_fast], RC_FAST_RECT
    call rc_render_board_range
    mov byte [rc_fast], 0
    pop cx
    add si, 8
    loop .lp
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; rc_rects_merge - fold rects together while one compose of their bounding
; box costs no more than composing both: every compose pass redraws each robot
; that overlaps its rect, so neighbouring squares, markers and targets drawn
; apart pay for the same robots twice. The bounding box is recomposed from the
; bare-board layer like any other rect, so the pixels are the same.
; preserves: all
; -----------------------------------------------------------------------------
RC_MERGE_SLACK equ 160              ; byte-rows one more compose pass costs

rc_rects_merge:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
.again:
    mov si, rc_rects
.i_lp:
    lea di, [si + 8]
.j_lp:
    mov ax, [rc_nrect]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, rc_rects                ; end of the list
    cmp di, ax
    jb .pair
    add si, 8                       ; next i; done when it has no j left
    lea di, [si + 8]
    cmp di, ax
    jb .j_lp
    jmp .out
.pair:
    mov ax, [si]
    mov bx, [si + 2]
    mov cx, [si + 4]
    mov dx, [si + 6]
    call rc_rect_area
    mov bp, ax
    mov ax, [di]
    mov bx, [di + 2]
    mov cx, [di + 4]
    mov dx, [di + 6]
    call rc_rect_area
    add bp, ax
    add bp, RC_MERGE_SLACK          ; what composing both apart costs
    mov ax, [si]
    cmp ax, [di]
    jle .u0
    mov ax, [di]
.u0:
    mov bx, [si + 2]
    cmp bx, [di + 2]
    jle .u1
    mov bx, [di + 2]
.u1:
    mov cx, [si + 4]
    cmp cx, [di + 4]
    jge .u2
    mov cx, [di + 4]
.u2:
    mov dx, [si + 6]
    cmp dx, [di + 6]
    jge .u3
    mov dx, [di + 6]
.u3:
    push ax
    call rc_rect_area
    cmp ax, bp
    pop ax
    jbe .fold
    add di, 8
    jmp .j_lp
.fold:
    mov [si], ax                    ; i = the bounding box
    mov [si + 2], bx
    mov [si + 4], cx
    mov [si + 6], dx
    dec word [rc_nrect]             ; j = the last rect
    mov bx, [rc_nrect]
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, rc_rects
    mov ax, [bx]
    mov [di], ax
    mov ax, [bx + 2]
    mov [di + 2], ax
    mov ax, [bx + 4]
    mov [di + 4], ax
    mov ax, [bx + 6]
    mov [di + 6], ax
    jmp .again
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rc_rect_area - rect AX,BX..CX,DX (x0,y0,x1,y1 inclusive) in byte-rows
; out: AX; preserves: BX, CX, DX, SI, DI, BP, ES
rc_rect_area:
    push cx
    push dx
    shr cx, 1
    shr cx, 1
    shr cx, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    sub cx, ax
    inc cx                          ; byte columns
    sub dx, bx
    inc dx                          ; rows
    mov ax, cx
    mul dx                          ; at most 48 * 285: one word
    pop dx
    pop cx
    ret

rc_rects_show:
    cmp word [rc_nrect], 0
    je .ret
    push ax
    push bx
    push cx
    push dx
    push si
    mov ah, 0
    mov si, ax
    cmp al, RC_FAST_COPY
    je .each
    mov ax, [rc_ux0]
    mov bx, [rc_uy0]
    mov cx, [rc_ux1]
    mov dx, [rc_uy1]
    call rc_show
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret
.each:
    ; A copy shows the merged rects one by one: markers at opposite ends of
    ; the board need not send the board between them to the screen
    call rc_rects_merge
    push di
    mov di, rc_rects
    mov cx, [rc_nrect]
.e_lp:
    push cx
    mov ax, [di]
    mov bx, [di + 2]
    mov cx, [di + 4]
    mov dx, [di + 6]
    call rc_show
    pop cx
    add di, 8
    loop .e_lp
    pop di
    jmp .out

rc_show:
    cmp bx, dx
    jg .ret
    push ax
    push bx
    push cx
    push dx
    push si
    push dx
    call rc_dirty_cols              ; AX..CX -> columns
    pop dx
    mov [rc_dy0], bx
    mov [rc_dy1], dx
    mov ax, si
    mov [rc_fast], al
    mov ax, bx
    call rc_render_board_range
    mov byte [rc_fast], 0
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.ret:
    ret

; rc_redraw_moved - draw what a move just changed, with the scene cached:
; the start of an AI's walk (MODE_WALK, frame 0), a battle's first frame
; (MODE_BATTLE) or the move's end (MODE_IDLE). CF=1: not here - the caller
; draws the whole board. Gfx lock held, clip armed. Preserves every register.
rc_redraw_moved:
    cmp byte [rc_cok], 0
    je .no
    push ax
    push bx
    push cx
    push dx
    push si
    call rc_rects_begin
    mov al, [rc_mode]
    cmp al, MODE_WALK
    je .start
    cmp al, MODE_BATTLE
    je .battle
    cmp al, MODE_IDLE
    jne .full
    cmp byte [rc_status], ST_CHECK
    ja .full                        ; the game's end: the whole board once

    ; --- the move's end: both squares and their markers, the last move's
    ; markers, the walker's last box, the selection's markers, the stage
    mov al, [rc_pend_mv + MV_FROM]
    call rc_rect_sq
    call rc_rect_mark
    mov al, [rc_pend_mv + MV_TO]
    call rc_rect_sq
    call rc_rect_mark
    mov al, [rc_olf]
    call rc_rect_mark
    mov al, [rc_olt]
    call rc_rect_mark
    call rc_rect_walker
    call rc_rect_targets
    mov bl, [rc_pend_mv + MV_FROM]
    and bl, 38h                     ; the mover's row
    test byte [rc_pend_mv + MV_FLAGS], MVF_EP
    jz .no_ep
    mov al, [rc_pend_mv + MV_TO]
    and al, 7
    or al, bl                       ; the pawn taken in passing
    call rc_rect_sq
.no_ep:
    test byte [rc_pend_mv + MV_FLAGS], MVF_CASTLE
    jz .no_castle
    mov al, [rc_pend_mv + MV_TO]
    and al, 7
    cmp al, 4
    mov al, bl
    jb .long
    or al, 7                        ; h-file rook to the f-file
    call rc_rect_sq
    and al, 38h
    or al, 5
    call rc_rect_sq
    jmp short .no_castle
.long:
    call rc_rect_sq                 ; a-file rook to the d-file
    or al, 3
    call rc_rect_sq
.no_castle:
    mov byte [rc_stage_ok], 0
    call rc_rects_compose
    cmp byte [rc_bat_shown], 0
    je .no_stage
    mov byte [rc_bat_shown], 0
    call rc_stage_xs
    mov bx, [rc_bat_y0]
    mov dx, bx
    add dx, [rc_bat_h]
    call rc_rect_add                ; after the compose: the scene under the
.no_stage:                          ; stage is kept, so it is shown only
    mov al, RC_FAST_COPY
    call rc_rects_show
    jmp .done

    ; --- an AI's walk starts: its robot leaves its square for the walker
.start:
    mov al, [rc_pend_mv + MV_FROM]
    call rc_rect_sq
    call rc_walker_bbox
    call rc_rect_add
    mov [rc_wkb_x0], ax
    mov [rc_wkb_x1], cx
    mov [rc_wkb_y0], bx
    mov [rc_wkb_y1], dx
    call rc_rects_compose
    mov al, RC_FAST_WALK            ; the walker and the robots in front of
                                    ; it, drawn over the union
    call rc_rects_show
    jmp .done

    ; --- a battle opens: the walker goes, the attacker stands on its own
    ; square again under the stage, and the stage's first frame is drawn
.battle:
    call rc_rect_walker
    mov al, [rc_pend_mv + MV_FROM]
    call rc_rect_sq
    call rc_rect_mark               ; the selection's markers the walk's
    call rc_rect_targets            ; span left standing go now
    call rc_rects_compose
    mov byte [rc_stage_ok], 0
    mov byte [rc_bat_shown], 1
    mov si, RC_FAST_COPY
    mov ax, [rc_ux0]                ; above the stage
    mov bx, [rc_uy0]
    mov cx, [rc_ux1]
    mov dx, [rc_bat_y0]
    dec dx
    call rc_show
    mov bx, [rc_bat_y0]             ; below it
    add bx, [rc_bat_h]
    inc bx
    mov dx, [rc_uy1]
    call rc_show
    call rc_stage_xs                ; its rows: its columns, widened to the
    mov bx, [rc_bat_y0]             ; union's where the union reaches them
    mov dx, bx
    add dx, [rc_bat_h]
    cmp [rc_uy1], bx
    jl .bt_show
    cmp [rc_uy0], dx
    jg .bt_show
    cmp ax, [rc_ux0]
    jle .bt_x1
    mov ax, [rc_ux0]
.bt_x1:
    cmp cx, [rc_ux1]
    jge .bt_show
    mov cx, [rc_ux1]
.bt_show:
    mov si, RC_FAST_BAT
    call rc_show
    mov byte [rc_stage_ok], 1       ; its background is kept now
.done:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.full:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.no:
    stc
    ret

; rc_note_marks - at a move's start, what its end must wipe: the last move's
; markers, and the targets a human's selection of square BL showed
; preserves every register
rc_note_marks:
    push ax
    push cx
    push si
    push di
    mov al, [rc_last_from]
    mov [rc_olf], al
    mov al, [rc_last_to]
    mov [rc_olt], al
    mov byte [rc_bat_shown], 0
    mov byte [rc_notg], 0
    mov byte [rc_wk_hum], 0
    call rc_is_ai_turn
    jc .out                         ; an AI selects nothing
    mov byte [rc_wk_hum], 1
    mov cx, [rc_ui_mcnt]
    jcxz .out
    mov si, rc_ui_moves
    mov di, rc_otg
.lp:
    cmp [si + MV_FROM], bl
    jne .nx
    cmp byte [rc_notg], RC_MAXTG
    jae .out
    mov al, [si + MV_TO]
    mov [di], al
    inc di
    inc byte [rc_notg]
.nx:
    add si, MV_SZ
    loop .lp
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret
RC_MAXTG equ 32

rc_worker_redraw_battle:
    push ax
    push bx
    push cx
    push dx
    call OSAPI_GFX_LOCK
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .unlk
    ; Only redraw bands overlapping the Vector Battle Stage - and, with the
    ; scene cached, only the stage's own columns over it (SPEC.md 142.1.2)
    cmp byte [rc_cok], 0
    je .full
    call rc_stage_xs
    call rc_dirty_cols
    mov byte [rc_fast], RC_FAST_BAT
.full:
    mov ax, [rc_bat_y0]
    mov dx, ax
    add dx, [rc_bat_h]
    call rc_render_board_range
    cmp byte [rc_fast], 0
    je .nst
    mov byte [rc_stage_ok], 1       ; every stage row's background is cached
.nst:
    mov byte [rc_fast], 0
    call rc_draw_stage_title
    call OSAPI_WM_CLIP_CLEAR
.unlk:
    call OSAPI_GFX_UNLOCK
    pop dx
    pop cx
    pop bx
    pop ax
    ret

rc_worker_redraw_sel:
    push ax
    push bx
    push dx
    call OSAPI_GFX_LOCK
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .unlk
    mov al, [rc_sel_sq]
    cmp al, 64
    jae .clr
    cmp byte [rc_cok], 0            ; cached: only its own box (SPEC.md
    je .rows                        ; 142.1.2 - no other robot idles)
    call rc_rects_begin
    call rc_rect_sq
    call rc_rects_compose
    mov al, RC_FAST_COPY
    call rc_rects_show
    jmp short .clr
.rows:
    call rc_sq_center
    mov ax, dx
    sub ax, [rcr_sy]
    sub ax, 8
    add dx, 8
    call rc_render_board_range
.clr:
    call OSAPI_WM_CLIP_CLEAR
.unlk:
    call OSAPI_GFX_UNLOCK
    pop dx
    pop bx
    pop ax
    ret

rc_worker_redraw_hud:
    push bx
    call OSAPI_GFX_LOCK
    mov bx, [rc_win]
    call OSAPI_WM_CLIP_SET
    jc .unlk
    call rc_draw_hud
    call OSAPI_WM_CLIP_CLEAR
.unlk:
    call OSAPI_GFX_UNLOCK
    pop bx
    ret

; =============================================================================
; SOUND EFFECTS & PERSISTENT SETTINGS (SYSTEM\APPDATA\ROBOCHES.CFG)
; =============================================================================

; rc_tone - play finite tone if [rc_sound] != 0 (AX=freq Hz, CX=ticks)
rc_tone:
    cmp byte [rc_sound], 0
    je .ret
    push ax
    push dx
    mov dl, 40h                     ; normal game priority
    call OSAPI_SND_TONE
    pop dx
    pop ax
.ret:
    ret

; Synchronized distinct per-robot battle sound cues
rc_battle_sfx:
    push ax
    push bx
    push cx
    mov al, [rc_bat_frm]
    cmp al, 6
    je .atk_cue
    cmp al, 12
    je .hit_cue
    cmp al, 17
    je .shat_cue
    jmp short .out
.atk_cue:
    mov bl, [rc_bat_atk]
    and bl, TYPE_MASK
    xor bh, bh
    shl bx, 1
    mov ax, [rc_sfx_atk + bx]
    mov cx, 2
    call rc_tone
    jmp short .out
.hit_cue:
    mov ax, 220
    mov cx, 2
    call rc_tone
    jmp short .out
.shat_cue:
    mov ax, 130
    mov cx, 3
    call rc_tone
.out:
    pop cx
    pop bx
    pop ax
    ret

rc_sfx_atk:
    dw 440, 1200, 520, 1500, 140, 980, 110

; Persistent settings record (8 bytes: 'R','C',1,invert,cinematics,sound,diff,0)
rc_cfg_load:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    push ds
    pop es
    mov si, rc_cfg_name
    mov bx, rc_cfg_buf
    xor dx, dx
    mov cx, 8
    call od_read
    jc .out
    cmp word [rc_cfg_buf], 'CR'     ; 'R','C' little-endian
    jne .out
    cmp byte [rc_cfg_buf + 2], 1
    jne .out
    mov al, [rc_cfg_buf + 3]
    and al, 1
    mov [rc_invert], al
    mov al, [rc_cfg_buf + 4]
    and al, 1
    mov [rc_cinematics], al
    mov al, [rc_cfg_buf + 5]
    and al, 1
    mov [rc_sound], al
    mov al, [rc_cfg_buf + 6]
    cmp al, 2
    ja .out
    mov [rc_diff], al
.out:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

rc_cfg_save:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    mov word [rc_cfg_buf], 'CR'
    mov byte [rc_cfg_buf + 2], 1
    mov al, [rc_invert]
    mov [rc_cfg_buf + 3], al
    mov al, [rc_cinematics]
    mov [rc_cfg_buf + 4], al
    mov al, [rc_sound]
    mov [rc_cfg_buf + 5], al
    mov al, [rc_diff]
    mov [rc_cfg_buf + 6], al
    mov byte [rc_cfg_buf + 7], 0
    push ds
    pop es
    mov si, rc_cfg_name
    mov bx, rc_cfg_buf
    mov cx, 8
    mov di, rc_cfg_st
    call od_write
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; MODULE INCLUDES
; =============================================================================

%include "rcboard.inc"
%include "rcai.inc"
%include "rcvec.inc"
%include "rcrobots.inc"
%include "rcdraw.inc"

; =============================================================================
; TABLES, MENUS & SHARED SDK INCLUDES
; =============================================================================

rc_tpl:
    dw 48, 24, 512, 320
    dw rc_ttl, rc_cls

    OS88_CLASS rc_cls, WF_SIZABLE | WF_OWNBG | WF_1BPP, \
               PAINT, rc_paint, ONKEY, rc_onkey, ONCLICK, rc_onclick, \
               ABOUT, rc_about, ONRESIZE, rc_onresize, ONWAKE, rc_onwake

    ; Preferred frame sizes: VGA/EGA (512x304), Hercules (560x300), CGA (496x170)
    OS88_PREFER rc_pref, 512, 304, 560, 300, 496, 170

    OS88_MENUSET rc_menus, rc_name, rc_oncmd
        OS88_MENU rc_m_game_t, rc_m_game_items, RC_MG_N
        OS88_MENU rc_m_view_t, rc_m_view_items, RC_MV_N
    OS88_MENUSET_END rc_menus

rc_name:       db 'RobotChess', 0
rc_ttl:        db 'RobotChess', 0
rc_cfg_name:   db 'ROBOCHES.CFG', 0

rc_m_game_t:   db 'Game', 0
rc_m_game_items:
    dw rc_mi_new, rc_mi_undo, rc_mi_sep
    dw rc_mi_1pw, rc_mi_1pb, rc_mi_2p, rc_mi_demo, rc_mi_sep
    dw rc_mi_d0, rc_mi_d1, rc_mi_d2
RC_MG_N equ ($ - rc_m_game_items) / 2

rc_mi_new:     db 'New Game       N', 0
rc_mi_undo:    db 'Undo Move      U', 0
rc_mi_sep:     db MENU_DIS, '----------------', 0
rc_mi_1pw:     db '1P vs AI (White)', 0
rc_mi_1pb:     db '1P vs AI (Black)', 0
rc_mi_2p:      db '2 Players', 0
rc_mi_demo:    db 'Robot Demo', 0
rc_mi_d0:      db 'Level: Scout', 0
rc_mi_d1:      db 'Level: Tactician', 0
rc_mi_d2:      db 'Level: Overlord', 0

rc_m_view_t:   db 'View', 0
rc_m_view_items:
    dw rc_mi_fs_on, rc_mi_invm_off, rc_mi_cin_on, rc_mi_snd_on
RC_MV_N equ ($ - rc_m_view_items) / 2

rc_mi_fs_on:   db 'Full Screen    F', 0
rc_mi_fs_off:  db 'Windowed       F', 0
rc_mi_invm_off:db 'Invert Mono: Off', 0
rc_mi_invm_on: db 'Invert Mono: On ', 0
rc_mi_inv_off: db 'Invert: Off    I', 0
rc_mi_inv_on:  db 'Invert: On     I', 0
rc_mi_cin_on:  db 'Battles: On    B', 0
rc_mi_cin_off: db 'Battles: Off   B', 0
rc_mi_snd_on:  db 'Sound: On      S', 0
rc_mi_snd_off: db 'Sound: Off     S', 0

rc_ablines:
    dw rc_ab1, rc_ab2, rc_ab3, rc_ab4, rc_ab5, rc_ab6, rc_ab7, 0
rc_ab1: db 'RobotChess', 0
rc_ab2: db 0
rc_ab3: db 'Animated black-and-white vector BattleChess.', 0
rc_ab4: db 'Six robot classes with distinct capture attacks.', 0
rc_ab5: db 'Mouse or Arrows+Enter to move. U undo, N new.', 0
rc_ab6: db 'F / Alt+Enter: full screen. I: invert monochrome.', 0
rc_ab7: db 'Space/Click skips active battle cinematics.', 0

; Shared SDK includes (at the end of code, before BSS)
%define GFXE_ASPECT
%include "os88gfx.inc"

%define OS88UI_ABOUT
%define OS88UI_NOBTN
%include "os88ui.inc"

%include "os88data.inc"

%include "os88pcm.inc"
%include "os88speak.inc"

; =============================================================================
; BSS (zeroed by loader after os88_image_end, SPEC.md 20.5)
; =============================================================================
%assign RC_BSS OP_BSS                ; the parts standard's words come first
%macro RC_WORD 1
%1 equ os88_image_end + RC_BSS
%assign RC_BSS RC_BSS + 2
%endmacro
%macro RC_BYTE 1
%1 equ os88_image_end + RC_BSS
%assign RC_BSS RC_BSS + 1
%endmacro
%macro RC_BUF 2
%1 equ os88_image_end + RC_BSS
%assign RC_BSS RC_BSS + (%2)
%endmacro

; Window, mode & settings
RC_WORD rc_win
RC_WORD rc_cx0
RC_WORD rc_cy0
RC_WORD rc_cw
RC_WORD rc_ch
RC_WORD rc_bx0
RC_WORD rc_bw
RC_WORD rc_bh
RC_WORD rc_hud_x
RC_WORD rc_hud_w
RC_WORD rc_h_por_y                  ; control panel layout (rc_hud_layout)
RC_WORD rc_h_por_h
RC_WORD rc_h_horiz
RC_WORD rc_h_info_y
RC_WORD rc_h_log_y
RC_WORD rc_h_log_h
RC_WORD rc_h_btn_y
RC_WORD rc_hb_px
RC_WORD rc_hb_py
RC_BYTE rc_hbf_ink
RC_BUF  rc_lr, RC_LOG_MAX * 4
RC_WORD rc_aspect_q8
RC_WORD rc_top_y
RC_WORD rc_bot_y
RC_WORD rc_plinth
RC_WORD rc_mid_x
RC_WORD rc_top_hw
RC_WORD rc_bot_hw
RC_BUF  rc_ry, 18                   ; 9 rank Y words
RC_BUF  rc_rhw, 18                  ; 9 rank half-width words

RC_BYTE rc_vid_kind
RC_BYTE rc_vid_bpp
RC_BYTE rc_fs
RC_BYTE rc_invert
RC_BYTE rc_cinematics
RC_BYTE rc_sound
RC_BYTE rc_players
RC_BYTE rc_human_side
RC_BYTE rc_diff
RC_BYTE rc_mode
RC_BYTE rc_abon
RC_BYTE rc_wspawned
RC_BYTE rc_hud_ink
RC_BYTE rc_hud_pap
RC_BYTE rc_cfg_st
RC_BUF  rc_cfg_buf, 8

; Selection, cursor & idle animation
RC_BYTE rc_sel_sq
RC_WORD rc_sel_sq_w
RC_BYTE rc_cur_sq
RC_BYTE rc_cur_on
RC_BYTE rc_idle_cnt
RC_BYTE rc_idle_ph
RC_BYTE rc_prm_from
RC_BYTE rc_prm_to

; Walk & Battle animation state
RC_BUF  rc_pend_mv, MV_SZ
RC_WORD rc_wk_from_w
RC_WORD rc_wk_x0
RC_WORD rc_wk_y0
RC_WORD rc_wk_x1
RC_WORD rc_wk_y1
RC_WORD rc_wk_sx0
RC_WORD rc_wk_sy0
RC_WORD rc_wk_sx1
RC_WORD rc_wk_sy1
RC_WORD rc_wk_x
RC_WORD rc_wk_y
RC_WORD rc_wk_sx
RC_WORD rc_wk_sy
RC_WORD rc_wk_dir
RC_BYTE rc_wk_pc
RC_BYTE rc_wk_frm
RC_BYTE rc_wk_row

; The scene cache (SPEC.md 142.1.2) and an animation frame's dirty box
RC_WORD rc_cseg                     ; 0 = none
RC_WORD rc_cstr                     ; bytes per cached row = rc_bw / 8
RC_BYTE rc_cok                      ; every cached row is the scene's
RC_WORD rc_next_tick                ; rc_pace's deadline
RC_WORD rc_lpara                    ; the bare-board layer: rc_cseg + this
RC_WORD rc_spara                    ; the stage buffer: rc_cseg + this
RC_WORD rc_scb0                     ; the stage's byte columns
RC_WORD rc_scbn
RC_WORD rc_nrect                    ; the dirty-rect list
RC_BUF  rc_rects, RC_NRECT * 8
RC_WORD rc_ux0                      ; ...and its union
RC_WORD rc_uy0
RC_WORD rc_ux1
RC_WORD rc_uy1
RC_WORD rc_rcy0                     ; rows the list is clipped to
RC_WORD rc_rcy1
RC_BYTE rc_olf                      ; the last move's markers at a move's start
RC_BYTE rc_olt
RC_BYTE rc_wk_hum                   ; a human started it: its targets showed
RC_BYTE rc_bat_shown                ; the stage is up and must go at the end
RC_BYTE rc_notg
RC_BYTE rc_osel                     ; the selection before a click
RC_BYTE rc_cur_gone                 ; a click just hid the keyboard cursor
RC_BUF  rc_otg, RC_MAXTG
RC_BYTE rc_fast                     ; RC_FAST_*: this frame is a cached one
RC_BYTE rc_stage_ok                 ; the cache holds the stage's background
RC_BYTE rc_bt_bgonly                ; rc_draw_battle: the background alone
RC_WORD rc_dx0
RC_WORD rc_dx1
RC_WORD rc_dy0
RC_WORD rc_dy1
RC_WORD rc_dcb0
RC_WORD rc_dcbn
RC_WORD rc_wkb_x0                   ; the walker's box as last drawn
RC_WORD rc_wkb_x1
RC_WORD rc_wkb_y0
RC_WORD rc_wkb_y1
RC_WORD rc_fr_x0                    ; rc_draw_front's rect
RC_WORD rc_fr_x1
RC_WORD rc_fr_y0
RC_WORD rc_fr_y1
RC_WORD rc_bat_x0
RC_WORD rc_bat_y0
RC_WORD rc_bat_w
RC_WORD rc_bat_h
RC_WORD rc_bt_x1
RC_WORD rc_bt_y1
RC_WORD rc_bt_x2
RC_WORD rc_bt_y2
RC_WORD rc_bt_fy
RC_WORD rc_bt_midx
RC_WORD rc_bt_ax
RC_WORD rc_bt_dx
RC_WORD rc_bt_by
RC_WORD rc_bt_def_by
RC_WORD rc_bt_ty
RC_BYTE rc_bat_atk
RC_BYTE rc_bat_def
RC_BYTE rc_bat_frm

; Vector renderer state (rcvec.inc)
RC_WORD rcv_sx0
RC_WORD rcv_sy0
RC_WORD rcv_w
RC_WORD rcv_h
RC_WORD rcv_y0
RC_WORD rcv_y1
RC_WORD rcv_paper
RC_WORD rcv_lsy
RC_WORD rcv_lsy80
RC_WORD rcv_le1
RC_WORD rcv_le2
RC_WORD rcv_ty1
RC_WORD rcv_ty2
RC_WORD rcv_tx1l
RC_WORD rcv_tx1r
RC_WORD rcv_tx2l
RC_WORD rcv_tx2r
RC_WORD rcv_th
RC_WORD rcv_cb0                     ; committed byte columns (rcv_commit)
RC_WORD rcv_cbn
RC_BUF  rcv_edl, RCV_E_SZ           ; rcv_trap's left and right edges
RC_BUF  rcv_edr, RCV_E_SZ
RC_WORD rcv_ccx
RC_WORD rcv_ccy
RC_WORD rcv_crx
RC_WORD rcv_cry
RC_WORD rcv_bx1
RC_WORD rcv_by1
RC_WORD rcv_bx2
RC_WORD rcv_by2
RC_WORD rcv_bseed
RC_WORD rcv_bamp
RC_WORD rcv_px
RC_WORD rcv_py
RC_BYTE rcv_ink

; Robot renderer state (rcrobots.inc)
RC_WORD rcr_cx
RC_WORD rcr_by
RC_WORD rcr_sx
RC_WORD rcr_sy
RC_WORD rcr_dir
RC_BYTE rcr_side
RC_BYTE rcr_type
RC_BYTE rcr_anim
RC_BYTE rcr_pose
RC_BYTE rcr_sway
RC_BYTE rcr_fill_ink
RC_BYTE rcr_line_ink
RC_BYTE rcr_vis_ink
RC_BYTE rcr_acc_ink
RC_BYTE rcr_ext_ink
RC_BYTE rcr_p0
RC_BYTE rcr_p1
RC_BYTE rcr_p2
RC_BYTE rcr_p3
RC_BYTE rcr_p4
RC_BYTE rcr_p5

; Chess engine state (rcboard.inc)
RC_BUF  rc_sq, 64
RC_BYTE rc_turn
RC_BYTE rc_castle
RC_BYTE rc_ep
RC_BYTE rc_halfmove
RC_WORD rc_fullmove
RC_BYTE rc_wking
RC_BYTE rc_bking
RC_BYTE rc_status
RC_BYTE rc_last_from
RC_BYTE rc_last_to
RC_WORD rc_hist_n
RC_BUF  rc_wcap, 8
RC_BUF  rc_bcap, 8
RC_BYTE rc_log_n
RC_BUF  rc_log, RC_LOG_MAX * RC_LOG_STR
RC_BUF  rc_cap_buf, 16
RC_WORD rc_gen_buf
RC_WORD rc_gen_cnt
RC_BYTE rc_gen_from
RC_BYTE rc_gen_fr
RC_BYTE rc_gen_fc
RC_BUF  rc_cand, MV_SZ
RC_BUF  rc_tmp_undo, UN_SZ
RC_WORD rc_ui_mcnt
RC_BUF  rc_ui_moves, RC_MAX_MOVES * MV_SZ
RC_BUF  rc_hist, RC_MAX_HIST * UN_SZ

; AI state (rcai.inc)
RC_BYTE rc_ai_active
RC_BYTE rc_ai_depth
RC_BYTE rc_ai_ply
RC_WORD rc_ai_rcnt
RC_WORD rc_ai_ridx
RC_WORD rc_ai_best_sc
RC_WORD rc_ai_alpha
RC_BUF  rc_ai_best, MV_SZ
RC_BUF  rc_ai_frm, AI_MAX_PLY * AIF_SZ
RC_BUF  rc_ai_undo, AI_MAX_PLY * UN_SZ
RC_BUF  rc_ai_moves, AI_MAX_PLY * RC_MAX_MOVES * MV_SZ

; Voices: the bank's segment, a parked clip + 1, os88pcm_play's table
RC_WORD rc_vox_seg
RC_WORD rc_say_req
RC_BUF  rc_pcm_tab, 256

; Offscreen 1bpp horizontal band buffer (640 x 64 = 5,120 bytes)
RC_BUF  rc_band, RCV_BAND_SZ

    OS88_BSS RC_BSS
    OS88_IMAGE_END
