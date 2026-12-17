; =============================================================================
; os8088 - apps/deskcalc/deskcalc.asm
;
; DESK CALCULATOR - the fourth STICKY APP (SPEC.md 110.16): a compact,
; single-card 1980s skeuomorphic calculator pinned to the desktop beside Sheet,
; Word, or Note Pad with no dock tile and zero idle redraws.
;
; Ships as a Wire-downloadable Sticky App (DESKCALC.O88 / DESKCALC.WPK with
; --home STIKAPPS, SPEC.md 92.17.3) and includes apps/os88stik.inc on the
; shared Sticky App library (STIK_LIB in DESK.DRV, SPEC.md 110.15). State is
; saved to SYSTEM\APPDATA\DESKCALC.DAT.
;
;   deskcalc.asm  header, icon, card, payload, bss, entry, menus, keys, tick
;   kamath.inc    DEC 9-digit floating decimal + HEX 32-bit programmer mode
;                 (+ bitwise ops) + 8-entry running tape + OSAPI_CLIP_PUT/GET
;   kadraw.inc    1- or 4-plane RAM composer (BLITP / BLIT1), desktop ground
;                 sampler, 3D bevelled keys, 7-seg LCD, torn-edge paper tape
;   build/dcart.inc  host-generated 7-segment LCD digits & 5x7 glyphs
; =============================================================================

%define STIK_LIB                ; shared Sticky App library in DESK.DRV (110.15)
%include "os88api.inc"

    OS88_HEADER 'Desk Calculator', ka_entry, OS88_F_ICON | OS88_F_DESK | OS88_F_STIK, OS88_HIGH | OS88_HIGHMEM

; 16x16 desktop icon (also STIK_ICON for boot-failure fallback row, 110.4):
; a compact calculator with LCD well and 3x3 keys.
    OS88_ICON16
    dw 0x0000, 0x3FFC, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE
    dw 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x7FFE, 0x3FFC, 0x0000
    dw 0x0000, 0x3FFC, 0x4002, 0x4FF2, 0x4832, 0x4FF2, 0x4002, 0x4DB2
    dw 0x4002, 0x4DB2, 0x4002, 0x4DB2, 0x4002, 0x4002, 0x3FFC, 0x0000
    OS88_ICON16_END

; 32x32 Sticky App card (SPEC.md 110.12): desk calculator with paper tape curl,
; recessed LCD well, and 4x3 tactile keypad.
    OS88_STIKCARD 'Desk Calculator', '4-function, Hex/Dec & paper tape'
    OS88_STIKROW '................................'
    OS88_STIKROW '.........##..##..##..##.........'
    OS88_STIKROW '........################........'
    OS88_STIKROW '........#..###..#####..#........'
    OS88_STIKROW '........#..............#........'
    OS88_STIKROW '........#..####..####..#........'
    OS88_STIKROW '.....######################.....'
    OS88_STIKROW '....########################....'
    OS88_STIKROW '....##....................##....'
    OS88_STIKROW '....##..################..##....'
    OS88_STIKROW '....##..#..............#..##....'
    OS88_STIKROW '....##..#....#.##.##...#..##....'
    OS88_STIKROW '....##..#....#..#.#.#..#..##....'
    OS88_STIKROW '....##..#....#.##.##...#..##....'
    OS88_STIKROW '....##..#..............#..##....'
    OS88_STIKROW '....##..################..##....'
    OS88_STIKROW '....##....................##....'
    OS88_STIKROW '....##..###.###.###..###..##....'
    OS88_STIKROW '....##..###.###.###..###..##....'
    OS88_STIKROW '....##....................##....'
    OS88_STIKROW '....##..###.###.###..###..##....'
    OS88_STIKROW '....##..###.###.###..###..##....'
    OS88_STIKROW '....##....................##....'
    OS88_STIKROW '....##..###.###.###..###..##....'
    OS88_STIKROW '....##..###.###.###..###..##....'
    OS88_STIKROW '....##....................##....'
    OS88_STIKROW '....##..###.###.###..###..##....'
    OS88_STIKROW '....##..###.###.###..###..##....'
    OS88_STIKROW '....##....................##....'
    OS88_STIKROW '....########################....'
    OS88_STIKROW '.....######################.....'
    OS88_STIKROW '................................'
    OS88_STIKCARD_END

; --- Payload v1 (SPEC.md 110.16.5) -------------------------------------------
; Mirrored in tools/os88stik.py (DESKCALC_*); tests/unit/t_stik.py pins them.
KAP_FLAGS   equ 0               ; db KAF_*
KAF_HEX     equ 1               ; HEX 32-bit programmer mode
KAF_TAPE    equ 2               ; running paper tape shown
KAF_INIT    equ 80h             ; defaults initialized
KAP_THEME   equ 1               ; db 0 Classic LCD, 1 Amber LED
KAP_LEN     equ 16
KAP_VER     equ 1

KA_FLASH    equ 3               ; ticks a typed key stays depressed (~165ms)
KSC_DEL     equ 0x53
KSC_F9      equ 0x43

; --- Sticky App configuration (apps/os88stik.inc, SPEC.md 110.11, 110.15) ----
%define STIK_DATNAME 'DESKCALC.DAT'
%define STIK_CAP     'Desk Calc'
%define STIK_ISOPEN  'Desk Calculator is open'
%define STIK_DMGREPLACE
%define STIK_ONTICK  ka_tick
%define STIK_DESKONLY
%define STIK_WIDGET
%define STIK_VARFACE
%define STIK_SIZEUP  ka_sizeup
%define STIK_TAG     'Desk Calculator'
%define STIK_FACE_W  160
%define STIK_RIGHT   240
%define STIK_LAYOUTS ka_lays
%define STIK_PAINTCARD ka_pcard
%define STIK_ONCARD  ka_oncard
%define STIK_ONCARDUP ka_oncardup
%define GFXE_TEXT
%define GFXE_BITS
%define GFXE_BAND_W  160
%define GFXE_BAND_H  16
%define GFXE_BAND_BUF ka_band
%define GFXE_NOBUTIL

STIK_PAYLEN equ KAP_LEN
STIK_PAYVER equ KAP_VER
STIK_ICON   equ 32
STIK_BSS    equ KA_BSS
KAP         equ STIK_PAY

; --- BSS (ours first, ending on a paragraph before STIK_BSS) -----------------
KV_SZ       equ 8
KT_SZ       equ 32
KA_TAPE_N   equ 8
KA_W        equ 160
KA_STRIDE   equ 20
KA_SLAB     equ 40
KA_MBMAX    equ 18              ; ka_mblk's most rows: the TALL digit
%assign KAB 0
%macro KAV 2
%1 equ os88_image_end + KAB
%assign KAB KAB + %2
%endmacro
    KAV ka_win, 2               ; window pointer
    KAV ka_mono, 1              ; 1 if primary display is 1bpp (menus grey themes)
    KAV ka_dbpp, 1              ; current display bpp (1, 4, 8, 16)
    KAV ka_np, 1                ; composer planes (1 or 4)
    KAV ka_gok, 1               ; desktop ground sample valid
    KAV ka_gpar, 1              ; desktop ground parity
    KAV ka_par, 1               ; active pattern parity
    KAV ka_gq, 1                ; ground sample parity scratch
    KAV ka_press, 1             ; mouse-pressed target KA_H_* (0FFh = none)
    KAV ka_fkey, 1              ; keyboard-flashed key KA_H_* (0FFh = none)
    KAV ka_dirty, 1             ; ka_act dirty bits (bit 0 LCD, bit 1 tape)
    ; Arithmetic state (ka_cur, ka_acc, ka_rep MUST stay contiguous: ka_reset!)
    KAV ka_cur, KV_SZ           ; 8: current entry / result
    KAV ka_acc, KV_SZ           ; 8: pending left operand
    KAV ka_rep, KV_SZ           ; 8: last operand for repeat '='
    KAV ka_tmp, KV_SZ           ; 8: scratch KV
    KAV ka_tmp2, KV_SZ          ; 8: scratch KV
    KAV ka_t1, KV_SZ            ; 8: tape operand A
    KAV ka_t2, KV_SZ            ; 8: tape operand B
    KAV ka_q, 8                 ; 64-bit intermediate A
    KAV ka_q2, 8                ; 64-bit intermediate B / remainder
    KAV ka_q3, 8                ; 64-bit intermediate C / divisor
    KAV ka_dst, 2               ; scratch KV pointer
    KAV ka_op, 1                ; pending binary op (0 or KK_ADD..KK_XOR)
    KAV ka_rop, 1               ; repeat '=' op
    KAV ka_top, 1               ; tape op
    KAV ka_ent, 1               ; 1 = actively typing a number
    KAV ka_opnd, 1              ; 1 = %, NOT, a shift or the tape gave cur
    KAV ka_dot, 1               ; 1 = decimal point typed in DEC entry
    KAV ka_err, 1               ; 1 = Err state
    KAV ka_hdig, 1              ; HEX entry digit count
    KAV ka_sa, 1                ; sign scratch A
    KAV ka_sb, 1                ; sign scratch B
    ; Formatted display & tape buffers
    KAV ka_dgts, 10             ; 10 LCD 7-seg digit indices (0..18)
    KAV ka_dpt, 1               ; decimal point after slot 0..9 (0FFh = none)
    KAV ka_tn, 1                ; number of valid tape entries (0..KA_TAPE_N)
    KAV ka_frev, 16             ; reverse digit scratch
    KAV ka_fstr, 16             ; formatted value scratch
    KAV ka_ctx, 24              ; LCD status context ("1234 +")
    KAV ka_tbuf, 48             ; tape formatting scratch
    KAV ka_cbuf, 32             ; clipboard copy/paste buffer
    KAV ka_tape, KA_TAPE_N * KT_SZ  ; 256: 8-entry running paper tape
    ; Layout & composer state
    KAV ka_lay, 16              ; live STIK_LAYOUT record (STIK_VARFACE)
    KAV ka_lp, 2                ; pointer to active ka_ltab entry
    KAV ka_by, 2                ; body top Y (0 or tape height)
    KAV ka_ly, 2                ; LCD well top Y
    KAV ka_hy, 2                ; HEX row top Y
    KAV ka_ky, 2                ; main keypad top Y
    KAV ka_ch, 2                ; total card height
    KAV ka_ty, 2                ; header text Y scratch
    KAV ka_r0, 2                ; damaged card rows r0..r1
    KAV ka_r1, 2
    KAV ka_y0, 2                ; current slab top/bottom/height/plane-step
    KAV ka_y1, 2
    KAV ka_sh, 2
    KAV ka_ps, 2
    KAV ka_pp, 2                ; active pattern table pointer
    KAV ka_pat, 8               ; active logical-colour 4-plane pattern
    KAV ka_gnd, 8               ; sampled desktop ground 4-plane pattern
    KAV ka_gsv, 32              ; OSAPI_GFX_SAVE scratch (up to 16bpp packed)
    KAV ka_gsx, 2               ; ground sample coords
    KAV ka_gsy, 2
    KAV ka_sp_b0, 2             ; ka_rect scratch: row count
    KAV ka_sp_b1, 2             ; whole middle bytes
    KAV ka_sp_adv, 2            ; row advance from the last byte
    KAV ka_sp_pl, 1             ; planes left
    KAV ka_sp_par, 1            ; first row's pattern parity
    KAV ka_cx0, 2               ; the paint's columns, card-local, whole bytes
    KAV ka_cx1, 2
    KAV ka_sp_lm, 1
    KAV ka_sp_rm, 1
    KAV ka_mb_n, 2              ; ka_mblk scratch: rows
    KAV ka_mb_k, 3              ; its 3 byte columns: inside the band (0FFh)
    KAV ka_mb, KA_MBMAX * 3     ; each row's mask split across its 3 bytes
    KAV ka_bid, 1               ; ka_draw_key scratch
    KAV ka_bstyle, 1
    KAV ka_bprs, 1
    KAV ka_kf, 1
    KAV ka_kh, 1
    KAV ka_ks, 1
    KAV ka_ki, 1
    KAV ka_cg, 1                ; LCD theme scratch (glass, shadow, ink)
    KAV ka_cs, 1
    KAV ka_ci, 1
    KAV ka_fexp, 2              ; key-flash expiry tick
%assign KAB (KAB + 15) & ~15
    KAV ka_band, KA_STRIDE * KA_SLAB * 4   ; 3,200: 4-plane 160x40 band
%assign KAB (KAB + 15) & ~15
KA_BSS      equ KAB
%if KA_BSS % 16
  %error "deskcalc: KA_BSS must end on a paragraph"
%endif

; =============================================================================
; ka_entry - package entry proc (DS = CS = ours, ES = KERNEL_SEG, UI task)
; in:  SI = loader's name (passed through to stik_load)
; out: CF = 0 launched, BX = window; CF = 1 refused
; =============================================================================
ka_entry:
    push si
    push di
    mov byte [ka_press], KA_H_NONE
    mov byte [ka_fkey], KA_H_NONE
    call ka_reset
    call ka_tape_clear
    mov di, ka_tpl
    call stik_load              ; bind STIK_LIB, load state, run ka_sizeup
    jc .out
    call OSAPI_VIDEO            ; DH = primary bpp
    mov al, 0
    cmp dh, 1
    ja .col
    inc al
.col:
    mov [ka_mono], al
    mov si, ka_tpl
    call OSAPI_WM_CREATE        ; BX = window
    jc .out
    mov [ka_win], bx
    OS88_REGION_MOVABLE ka_ret
    call ka_menulive
    mov si, ka_menus
    call OSAPI_MENU_SET
    call stik_made              ; MAKE desk window, install hooks, arm tick
    clc
.out:
    pop di
    pop si
    ret

; ka_ret - no-op relocation proc (OS88_REGION_MOVABLE: no heap claims held)
ka_ret:
    ret

; ka_check_pay - validate payload v1; initialise defaults if uninitialised/bad
ka_check_pay:
    push ax
    test byte [KAP + KAP_FLAGS], KAF_INIT
    jz .def
    test byte [KAP + KAP_FLAGS], ~(KAF_INIT | KAF_HEX | KAF_TAPE)
    jnz .def
    cmp byte [KAP + KAP_THEME], 1
    jbe .ok
.def:
    mov byte [KAP + KAP_FLAGS], KAF_INIT
    mov byte [KAP + KAP_THEME], 0
.ok:
    pop ax
    ret

; =============================================================================
; ka_tick - STIK_ONTICK (UI task, gfx lock held): ZERO idle redraws!
; Only un-presses a keyboard-flashed key once its 3-tick flash expires.
; =============================================================================
ka_tick:
    mov al, [ka_fkey]
    cmp al, KA_H_NONE
    je .idle                    ; idle -> zero drawing, zero work!
    call OSAPI_GET_TICKS
    sub ax, [ka_fexp]
    js .wait                    ; not yet expired: check again soon
    mov al, [ka_fkey]
    mov byte [ka_fkey], KA_H_NONE
    call ka_draw_onekey         ; un-press that single key row (1 blit)
    clc
    ret
.wait:
    mov byte [stik_nx], 2       ; wake in 2 ticks to finish flash
.idle:
    clc
    ret

; =============================================================================
; Mouse press / release on card (STIK_ONCARD / STIK_ONCARDUP)
; in: AL = card (0), CX, DX = card-relative coords, SI = window, ES = KERNEL_SEG
; =============================================================================
ka_oncard:
    push ax
    push bx
    call ka_hit                 ; AL = KA_H_*
    cmp al, KA_H_NONE
    je .drag
    ; Cancel any keyboard flash cleanly
    cmp byte [ka_fkey], KA_H_NONE
    je .nof
    push ax
    mov al, [ka_fkey]
    mov byte [ka_fkey], KA_H_NONE
    call ka_draw_onekey
    pop ax
.nof:
    mov [ka_press], al
    cmp al, KA_H_MODE
    jae .out                    ; bezel pills & tape rows act cleanly on release
    call ka_draw_onekey         ; depress keycap (1 blit)
    jmp short .out
.drag:
    mov byte [ka_press], KA_H_NONE
    mov bx, si
    mov al, 2                   ; OSAPI_WM_DESK DRAG
    call OSAPI_WM_DESK
.out:
    pop bx
    pop ax
    ret

ka_oncardup:
    push ax
    push bx
    mov bl, [ka_press]
    cmp bl, KA_H_NONE
    je .out
    mov byte [ka_press], KA_H_NONE
    cmp bl, KA_H_MODE
    jae .chk
    mov al, bl
    call ka_draw_onekey         ; release keycap visually first
.chk:
    call ka_hit                 ; still over the same target?
    cmp al, bl
    jne .out                    ; slid off -> cancel (SPEC.md 13.5)
    ; --- Dispatch target BL ---
    cmp bl, KA_H_MODE
    je .tmode
    cmp bl, KA_H_TAPEBTN
    je .ttape
    cmp bl, KA_H_TAPE0
    jae .recall
    ; Map key ID (0..25) to KK_* action code
    call ka_id2act              ; BL -> AL = KK_* (or 0..15)
    call ka_run_act
    jmp short .out
.tmode:
    call ka_toggle_hex
    jmp short .out
.ttape:
    call ka_toggle_tape
    jmp short .out
.recall:
    ; Visible tape row r = BL - KA_H_TAPE0 (0 = top visible) ->
    ; entry index = (TROWS - 1) - r
    push si
    mov si, [ka_lp]
    mov al, [si + KL_TROWS]
    pop si
    dec al
    sub al, bl
    add al, KA_H_TAPE0
    cmp al, [ka_tn]
    jae .out
    call ka_tape_recall
    call ka_draw_lcd
.out:
    pop bx
    pop ax
    ret

; ka_id2act - BL = key ID 0..25 -> AL = action code 0..15 or KK_*
ka_id2act:
    push bx
    cmp bl, KA_H_HEX0
    jae .hex
    xor bh, bh
    mov al, [ka_idmap_dec + bx]
    call ka_is_hex
    jz .x
    mov al, [ka_idmap_hex + bx]
    jmp short .x
.hex:
    mov al, bl
    sub al, KA_H_HEX0 - 10      ; 10..15 (A..F)
.x:
    pop bx
    ret
ka_idmap_dec:
    db KK_CLR, KK_BS,  KK_NEG, KK_DIV
    db 7,      8,      9,      KK_MUL
    db 4,      5,      6,      KK_SUB
    db 1,      2,      3,      KK_ADD
    db KK_PCT, 0,      KK_DOT, KK_EQ
ka_idmap_hex:
    db KK_CLR, KK_BS,  KK_NOT, KK_DIV
    db 7,      8,      9,      KK_MUL
    db 4,      5,      6,      KK_SUB
    db 1,      2,      3,      KK_ADD
    db KK_AND, 0,      KK_OR,  KK_EQ

; ka_run_act - run action AL via ka_act, redraw ONLY changed LCD/tape slabs
ka_run_act:
    push ax
    call ka_act                 ; AH bit 0 = LCD, bit 1 = tape
    test ah, 1
    jz .nt
    call ka_draw_lcd
.nt:
    test ah, 2
    jz .done
    call ka_draw_tape
    call ka_menulive            ; Clear Tape may now be enabled
.done:
    pop ax
    ret

; ka_toggle_hex / ka_toggle_tape - toggle mode/tape, save state, resize widget
ka_toggle_hex:
    push ax
    push si
    mov al, 1
    call ka_is_hex
    jz .go
    xor al, al
.go:
    call ka_setmode
    call stik_touch
    call ka_menulive
    mov si, [ka_win]
    call ka_sizeup
    call stik_resize
    pop si
    pop ax
    ret

ka_toggle_tape:
    push si
    xor byte [KAP + KAP_FLAGS], KAF_TAPE
    call stik_touch
    call ka_menulive
    mov si, [ka_win]
    call ka_sizeup
    call stik_resize
    pop si
    ret

ka_set_theme:                   ; AL = 0 Classic LCD, 1 Amber LED
    cmp byte [ka_mono], 0
    jne .x
    cmp al, [KAP + KAP_THEME]
    je .x
    mov [KAP + KAP_THEME], al
    call stik_touch
    call ka_menulive
    call ka_draw_lcd
.x:
    ret

; =============================================================================
; Keyboard handler (W_ONKEY: AX = AL ASCII, AH scancode; SI = window, lock held)
; =============================================================================
ka_onkey:
    push ax
    push bx
    push cx
    push dx
    push si
    ; Check special scancodes first (Delete = CE, F9 = +/-)
    cmp ah, KSC_DEL
    jne .not_del
    cmp al, '.'                 ; keypad '.' with NumLock (532Eh) is '.'
    je .not_del
    mov al, KK_CE
    jmp .do_act
.not_del:
    cmp ah, KSC_F9
    jne .not_f9
    mov al, KK_NEG
    jmp .do_act
.not_f9:
    ; Control chords: Ctrl+C (0x03) Copy, Ctrl+V (0x16) Paste
    cmp al, 0x03
    jne .not_cc
    call ka_copy
    jmp .out
.not_cc:
    cmp al, 0x16
    jne .not_cv
    call ka_paste
    jnc .out
    call ka_draw_lcd
    jmp .out
.not_cv:
    ; Esc: Clear if non-zero/error/pending, else release menu bar (110.14.2)
    cmp al, 0x1B
    jne .not_esc
    cmp byte [ka_err], 0
    jne .esc_clr
    cmp byte [ka_op], 0
    jne .esc_clr
    mov si, ka_cur
    call ka_viszero
    jnc .esc_clr
    ; Already clear: hand bar back to Locator
    mov bx, [ka_win]
    mov al, 3                   ; OSAPI_WM_DESK RELEASE
    call OSAPI_WM_DESK
    jmp .out
.esc_clr:
    mov al, KK_CLR
    jmp .do_act
.not_esc:
    ; Toggle keys: 'h'/'H'/'x'/'X' = HEX mode, 't'/'T' = Tape
    mov bl, al
    or bl, 0x20                 ; lowercase for letter check
    cmp bl, 'h'
    je .k_hex
    cmp bl, 'x'
    je .k_hex
    cmp bl, 't'
    je .k_tape
    ; Digits '0'..'9'
    cmp al, '0'
    jb .not_d
    cmp al, '9'
    ja .not_d
    sub al, '0'
    jmp .do_act
.not_d:
    ; Hex digits 'a'..'f' (in HEX mode); note 'c' in DEC mode is Clear!
    cmp bl, 'a'
    jb .sym
    cmp bl, 'f'
    ja .other_let
    call ka_is_hex
    jz .dec_let
    sub bl, 'a' - 10
    mov al, bl
    jmp .do_act
.dec_let:
    cmp bl, 'c'
    jne .out
    mov al, KK_CLR
    jmp .do_act
.other_let:
    cmp bl, 'n'
    jne .sym                    ; '|' '^' '~' fold above 'f' too
    mov al, KK_NEG
    jmp .do_act
.k_hex:
    call ka_toggle_hex
    jmp .out
.k_tape:
    call ka_toggle_tape
    jmp .out
.sym:
    ; Map ASCII symbol via table
    mov si, ka_keytab
.klp:
    mov bl, [si]
    or bl, bl
    jz .out
    cmp al, bl
    je .kfound
    add si, 2
    jmp short .klp
.kfound:
    mov al, [si+1]
.do_act:
    call ka_run_act             ; the LCD first: the digit shows a paint sooner
    call ka_flash_act           ; visually depress matching keypad button
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

ka_keytab:
    db '.', KK_DOT
    db '+', KK_ADD
    db '-', KK_SUB
    db '*', KK_MUL
    db '/', KK_DIV
    db '&', KK_AND
    db '|', KK_OR
    db '^', KK_XOR
    db '~', KK_NOT
    db '<', KK_SHL
    db '>', KK_SHR
    db '=', KK_EQ
    db 0x0D, KK_EQ              ; Enter
    db 0x08, KK_BS              ; Backspace
    db '%', KK_PCT
    db 0

; ka_flash_act - find keypad button ID for action AL, depress it, arm 3-tick beat
ka_flash_act:
    push ax
    push bx
    push cx
    ; Cancel previous flash if different
    cmp byte [ka_fkey], KA_H_NONE
    je .find
    push ax
    mov al, [ka_fkey]
    mov byte [ka_fkey], KA_H_NONE
    call ka_draw_onekey
    pop ax
.find:
    ; HEX digits 10..15 -> KA_H_HEX0 + (AL - 10)
    cmp al, 10
    jb .scan
    cmp al, 15
    ja .scan
    call ka_is_hex
    jz .x
    add al, KA_H_HEX0 - 10
    jmp short .arm
.scan:
    mov bx, ka_idmap_dec
    call ka_is_hex
    jz .sc
    mov bx, ka_idmap_hex
.sc:
    xor cx, cx
.slp:
    cmp [bx], al
    je .found
    inc bx
    inc cx
    cmp cx, 20
    jb .slp
    jmp short .x                ; no button on pad (e.g. XOR, SHL, CE)
.found:
    mov al, cl
.arm:
    mov [ka_fkey], al
    call ka_draw_onekey
    call OSAPI_GET_TICKS
    add ax, KA_FLASH
    mov [ka_fexp], ax
    mov [stik_tbeat], ax        ; wake stik_tick on expiry (zero idle redraws)
    mov bx, [ka_win]
    mov ax, KA_FLASH
    call OSAPI_WM_TIMER
.x:
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Menus & About (SPEC.md 110.16.4)
; =============================================================================
ka_about:
    push cx
    push si
    push es
    push ds
    pop es
    mov si, ka_s_about
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop si
    pop cx
    ret

; ka_menulive - refresh ticks and greying across Mode & View menus
ka_menulive:
    push ax
    push bx
    ; Mode menu: Decimal vs Hex ticks + bitwise greying
    mov al, '*'
    mov ah, ' '
    call ka_is_hex
    jz .m_set
    xchg al, ah
.m_set:
    mov [ka_mi_dec], al
    mov [ka_mi_hex], ah
    ; Bitwise items 2..7: enabled in HEX, greyed in DEC
    mov bx, 0
    call ka_is_hex
    jnz .bw_on
    ; Greyed: point each slot at MENU_DIS byte one before string
    mov word [ka_i_mode + 4],  ka_mi_and - 1
    mov word [ka_i_mode + 6],  ka_mi_or  - 1
    mov word [ka_i_mode + 8],  ka_mi_xor - 1
    mov word [ka_i_mode + 10], ka_mi_not - 1
    mov word [ka_i_mode + 12], ka_mi_shl - 1
    mov word [ka_i_mode + 14], ka_mi_shr - 1
    jmp short .view
.bw_on:
    mov word [ka_i_mode + 4],  ka_mi_and
    mov word [ka_i_mode + 6],  ka_mi_or
    mov word [ka_i_mode + 8],  ka_mi_xor
    mov word [ka_i_mode + 10], ka_mi_not
    mov word [ka_i_mode + 12], ka_mi_shl
    mov word [ka_i_mode + 14], ka_mi_shr
.view:
    ; View menu: Paper Tape tick, Clear Tape greying, Themes
    mov al, ' '
    test byte [KAP + KAP_FLAGS], KAF_TAPE
    jz .vt
    mov al, '*'
.vt:
    mov [ka_vi_tape], al
    mov ax, ka_vi_ctape
    cmp byte [ka_tn], 0
    jne .vc
    mov ax, ka_vi_ctape - 1     ; greyed when tape empty
.vc:
    mov [ka_i_view + 2], ax
    ; Themes (greyed on 1bpp)
    cmp byte [ka_mono], 0
    jne .thm_dis
    mov word [ka_i_view + 4], ka_vi_lcd
    mov word [ka_i_view + 6], ka_vi_amb
    mov al, '*'
    mov ah, ' '
    cmp byte [KAP + KAP_THEME], 0
    je .tset
    xchg al, ah
.tset:
    mov [ka_vi_lcd], al
    mov [ka_vi_amb], ah
    jmp short .x
.thm_dis:
    mov word [ka_i_view + 4], ka_vi_lcd - 1
    mov word [ka_i_view + 6], ka_vi_amb - 1
.x:
    pop bx
    pop ax
    ret

; ka_oncmd - menu handler: AH = menu index (0..2), AL = item index
ka_oncmd:
    push ax
    push bx
    push si
    or ah, ah
    jz .m_calc
    cmp ah, 1
    je .m_mode
    ; --- Menu 2: View ---
    cmp al, 0
    je .v_tape
    cmp al, 1
    je .v_ctape
    cmp al, 2
    je .v_lcd
    mov al, 1
    call ka_set_theme
    jmp short .out
.v_lcd:
    xor al, al
    call ka_set_theme
    jmp short .out
.v_tape:
    call ka_toggle_tape
    jmp short .out
.v_ctape:
    call ka_tape_clear
    call ka_menulive
    call ka_draw_tape
    jmp short .out
.m_calc:
    ; --- Menu 0: Calculator ---
    cmp al, 0
    je .c_clr
    cmp al, 1
    je .c_ce
    cmp al, 2
    je .c_copy
    cmp al, 3
    je .c_paste
    call stik_quit              ; item 4: Close
    jmp short .out
.c_clr:
    mov al, KK_CLR
    call ka_run_act
    jmp short .out
.c_ce:
    mov al, KK_CE
    call ka_run_act
    jmp short .out
.c_copy:
    call ka_copy
    jmp short .out
.c_paste:
    call ka_paste
    jnc .out
    call ka_draw_lcd
    jmp short .out
.m_mode:
    ; --- Menu 1: Mode ---
    cmp al, 0
    je .mo_dec
    cmp al, 1
    je .mo_hex
    ; Bitwise ops 2..7 -> KK_AND..KK_SHR
    mov bl, al
    sub bl, 2
    xor bh, bh
    mov al, [ka_bw_cmd + bx]
    call ka_run_act
    jmp short .out
.mo_dec:
    call ka_is_hex
    jz .out
    call ka_toggle_hex
    jmp short .out
.mo_hex:
    call ka_is_hex
    jnz .out
    call ka_toggle_hex
.out:
    pop si
    pop bx
    pop ax
    ret
ka_bw_cmd:  db KK_AND, KK_OR, KK_XOR, KK_NOT, KK_SHL, KK_SHR

; =============================================================================
; Window template, class, menus and static strings
; =============================================================================
ka_tpl:
    dw 400, 56, KA_W + 2, 187   ; stik_load sizes and places it (STIK_RIGHT)
    dw ka_title, ka_cls
    OS88_CLASS ka_cls, WF_KEEPH, PAINT, stik_paint, ONKEY, ka_onkey, \
               ONCLICK, stik_click, ABOUT, ka_about, ONWAKE, stik_wake, \
               ONCLOSE, stik_close, ONMOUSEUP, stik_mup, ONTIMER, stik_tick

ka_title:   db 'Desk Calculator', 0

    OS88_MENUSET ka_menus, ka_title, ka_oncmd
        OS88_MENU ka_m_calc, ka_i_calc, 5
        OS88_MENU ka_m_mode, ka_i_mode, 8
        OS88_MENU ka_m_view, ka_i_view, 4
    OS88_MENUSET_END ka_menus

ka_m_calc:  db 'Calculator', 0
ka_m_mode:  db 'Mode', 0
ka_m_view:  db 'View', 0

ka_i_calc:  dw ka_ci_clr, ka_ci_ce, ka_ci_copy, ka_ci_paste, ka_ci_close
ka_ci_clr:   db 'Clear  C', 0
ka_ci_ce:    db 'Clear Entry  Del', 0
ka_ci_copy:  db 'Copy  Ctrl+C', 0
ka_ci_paste: db 'Paste  Ctrl+V', 0
ka_ci_close: db 'Close', 0

ka_i_mode:  dw ka_mi_dec, ka_mi_hex, 0, 0, 0, 0, 0, 0
ka_mi_dec:  db '* Decimal  H', 0
ka_mi_hex:  db '  Hex (32-bit)  H', 0
            db MENU_DIS
ka_mi_and:  db 'AND  &', 0
            db MENU_DIS
ka_mi_or:   db 'OR  |', 0
            db MENU_DIS
ka_mi_xor:  db 'XOR  ^', 0
            db MENU_DIS
ka_mi_not:  db 'NOT  ~', 0
            db MENU_DIS
ka_mi_shl:  db 'Shift Left  <', 0
            db MENU_DIS
ka_mi_shr:  db 'Shift Right  >', 0

ka_i_view:  dw ka_vi_tape, 0, 0, 0
ka_vi_tape: db '  Paper Tape  T', 0
            db MENU_DIS
ka_vi_ctape: db 'Clear Tape', 0
            db MENU_DIS
ka_vi_lcd:  db '* Classic LCD', 0
            db MENU_DIS
ka_vi_amb:  db '  Amber LED', 0

TOASTSTR ka_s_about,  'Desk Calculator (v1.0)'
TOASTSTR ka_s_copied, 'Copied to clipboard'
TOASTSTR ka_s_nocopy, 'Clipboard full'

; --- Included modules (os88stik.inc BEFORE kadraw.inc for STIK_LAYOUT!) ------
%include "kamath.inc"
%include "os88gfx.inc"
%include "os88stik.inc"
%include "kadraw.inc"
%include "dcart.inc"
%if KCART_DT_H != 18 || KCART_DM_H != 14 || KCART_DC_H != 10
  %error "kadraw.inc ka_ltab's digit heights (18, 14, 10) are not dcart.inc's - tools/os88dcart.py DIGIT_SETS"
%endif

    align 16, db 0              ; os88stik.inc's read lands on a paragraph
    OS88_BSS STIK_BSS_END
    OS88_IMAGE_END
