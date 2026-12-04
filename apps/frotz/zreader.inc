; Frotz scrollback reader (SPEC.md 61.5). The default FSX bracket parks the
; story worker. The reader owns the display, but never edits the story or
; the window's scroll position.
%include "os88alt.inc"

ZR_COLS  equ 80
ZR_ROWS  equ 25
ZR_BANK  equ 8192
ZR_USED  equ ZR_COLS * 100          ; one bank of the visible 640x200 frame

; Return CF=0 and CH = FSX_RUN's target when the machine has a CGA.
; Prefer the window's display. The VGA can set 06h, but does not implement
; the CGA's per-bank address wrap.
zr_target:
    mov bx, [zf_win]
    xor cx, cx
.ask:
    call OSAPI_FSX_CAPS
    jc .out
    cmp dl, VID_CGA
    jne .next
    test ax, 1 << FSXM_CGA640
    jnz .out                        ; TEST cleared CF
.next:
    inc ch
    mov bl, ch
    xor bh, bh
    jmp .ask
.out:
    ret

zr_available:
    cmp byte [zf_state], ZFS_RUN
    jne .no
    cmp byte [zf_ver], 6            ; v6 has pixel windows, no lower text ring
    je .no
    cmp word [zw_sbseg], 0
    je .no
    clc
    ret
.no:
    stc
    ret

zr_menu:
    push ax
    push bx
    push cx
    push dx
    call zr_target
    jc .absent
    cmp word [zf_story_menu + AMENU_NITEM], 2
    je .state
    mov word [zf_story_menu + AMENU_NITEM], 2
    OS88_ALTENTER_ARM
.state:
    call zr_available
    mov ax, zr_disabled
    jc .set
    inc ax                          ; skip the MENU_DIS prefix
.set:
    mov [zf_i_story + 2 * ZF_S_READER], ax
    jmp short .done
.absent:
    mov word [zf_story_menu + AMENU_NITEM], 1
.done:
    pop dx
    pop cx
    pop bx
    pop ax
    ret
zr_disabled: db MENU_DIS, 'Read Scrollback', 0

zr_open:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call zr_available
    jc .out
    call zr_target
    jc .out
    mov bx, [zf_win]
    mov ax, zr_read
    call OSAPI_FSX_RUN
.out:
    jmp zf_pop7

zr_read:
    push bp
    cld
    OS88_ALTENTER_SEED
    push ds
    pop es
    mov di, zr_fsi
    mov al, FSXM_CGA640
    call OSAPI_FSX_MODE
    jc .out
    cmp word [zr_fsi + FSI_STRIDE], ZR_COLS
    jne .out
    cmp word [zr_fsi + FSI_H], 200
    jne .out
    cmp word [zr_fsi + FSI_BSTEP], ZR_BANK
    jne .out
    call OSAPI_FONT_GLYPHS
    mov [zr_fontseg], dx
    mov [zr_range], ax
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    sub si, ax                      ; table + 8*(code-first)
    mov [zr_font], si

    ; The live row is the assembled line followed by its uncommitted word.
    ; The window's own painter copies at most zw_cols bytes into this row.
    push ds
    pop es
    mov di, zr_live
    mov si, zw_lbuf
    mov cx, [zw_lbn]
    cmp cx, [zw_cols]
    jbe .copyline
    mov cx, [zw_cols]                ; the window may have just narrowed
.copyline:
    mov dx, cx
    rep movsb
    mov si, zw_wbuf
    mov cx, [zw_cols]
    sub cx, dx
    jz .live
    cmp cx, [zw_wbn]
    jbe .copy
    mov cx, [zw_wbn]
.copy:
    rep movsb
.live:
    sub di, zr_live
    mov [zr_livelen], di
    mov ax, [zw_sbcount]
    inc ax                          ; last document row holds the key legend
    shl ax, 1
    mov cx, ZR_ROWS-1
.findlast:
    call zr_prev
    loop .findlast
    mov [zr_last], ax
    mov [zr_top], ax
    mov byte [zr_soft], 0
    call zr_repaint
    jmp zr_keys
.out:
    pop bp
    ret

zr_keys:
    call os88alt_edge
    jc .exit
    mov ah, 1
    int 16h
    jnz .key
    mov al, FSXW_TICK
    call OSAPI_FSX_WAIT
    jmp zr_keys
.key:
    xor ah, ah
    int 16h
    cmp al, 27
    je .exit
    cmp ah, 0x3C                    ; F2, for a clone with different wrapping
    je .method
    mov dl, ah
    mov ax, [zr_top]
    cmp dl, KEY_UP
    je .up
    cmp dl, KEY_DOWN
    je .down
    mov cx, ZR_ROWS
    cmp dl, KEY_PGUP
    je .pgup
    cmp dl, KEY_PGDN
    je .pgdn
    cmp dl, KEY_HOME
    je .home
    cmp dl, KEY_END
    jne zr_keys
    mov ax, [zr_last]
    jmp short .jump
.home:
    xor ax, ax
    jmp short .jump
.pgup:
    call zr_prev
    loop .pgup
    jmp short .jump
.pgdn:
    call zr_next
    loop .pgdn
    cmp ax, [zr_last]
    jbe .jump
    mov ax, [zr_last]
.jump:
    cmp ax, [zr_top]
    je zr_keys
    mov [zr_top], ax
    jmp short .draw
.up:
    or ax, ax
    jz zr_keys
    call zr_prev
    mov [zr_top], ax
    cmp byte [zr_soft], 0
    jne .draw
    call zr_band_make               ; the one new row above the old view
    mov si, zr_band + 6*ZR_COLS      ; its bottom pair appears first
    mov bx, -ZR_COLS
    mov dx, -2*ZR_COLS
    jmp short .move
.down:
    cmp ax, [zr_last]
    jae zr_keys
    call zr_next
    mov [zr_top], ax
    cmp byte [zr_soft], 0
    jne .draw
    mov cx, ZR_ROWS-1
.bottom:
    call zr_next
    loop .bottom
    call zr_band_make
    mov si, zr_band
    mov bx, ZR_COLS
    mov dx, 2*ZR_COLS
.move:
    mov cx, 4
.step:
    mov di, [zr_origin]
    add di, bx
    and di, ZR_BANK-1
    mov [zr_origin], di
    or bx, bx
    js .put
    add di, ZR_USED-ZR_COLS         ; last physical pair in the NEW viewport
    and di, ZR_BANK-1
.put:
    call zr_pair
    call zr_present
    add si, dx
    loop .step
    jmp zr_keys
.method:
    xor byte [zr_soft], 1
.draw:
    call zr_repaint
    jmp zr_keys
.exit:
    mov word [zr_origin], 0
    call zr_present
    pop bp
    ret

; AX encodes (logical record * 2) and the second half of an overwide row in
; bit zero. Stepping this iterator preserves the old document's line breaks,
; even after a drag from an 89-column Hercules window onto a CGA.
zr_next:
    test al, 1
    jnz .one
    call zr_wide
    ja .one
    inc ax
.one:
    inc ax
    ret
zr_prev:
    or ax, ax
    jz .out
    dec ax
    test al, 1
    jz .out
    dec ax
    call zr_wide
    jbe .out
    inc ax
.out:
    ret

zr_wide:
    push ax
    push cx
    push dx
    push si
    push es
    call zr_source
    cmp cx, ZR_COLS
    pop es
    pop si
    pop dx
    pop cx
    pop ax
    ret

; ES:SI characters, CX length, DL style. Past the legend is blank paper.
zr_source:
    push di
    shr ax, 1
    cmp ax, [zw_sbcount]
    jb .stored
    push ds
    pop es
    mov si, zr_live
    mov cx, [zr_livelen]
    mov dl, [zw_style]
    je .out
    dec ax
    cmp ax, [zw_sbcount]
    mov dl, ZST_ROMAN
    mov cx, 0
    jne .out
    mov si, zr_help
    mov cx, zr_help_end-zr_help
    jmp short .out
.stored:
    call zw_lineptr
    mov si, di
    mov cl, [es:si]
    xor ch, ch
    mov dl, [es:si+1]
    add si, ZW_LHDR
.out:
    pop di
    ret
zr_help: db 'Up/Down: scroll   PgUp/PgDn   Home/End   F2: switch scroll method   Esc: story'
zr_help_end:

; Render an 80-column text row in ordinary RAM. An arrow step builds it once.
; Two adjacent font bytes are the two bank scanlines published together.
zr_band_make:
    push ax
    push ds
    pop es
    mov di, zr_band
    mov ax, 0xFFFF                   ; black text on white paper
    mov cx, 4*ZR_COLS
    rep stosw
    pop ax
    push ax
    call zr_source
    pop ax
    test al, 1
    jz .first
    add si, ZR_COLS
    sub cx, ZR_COLS
.first:
    or cx, cx
    jnz .nonempty
    ret
.nonempty:
    cmp cx, ZR_COLS
    jbe .count
    mov cx, ZR_COLS
.count:
    mov di, zr_chars
    push cx
.copy:
    mov al, [es:si]
    inc si
    mov [di], al
    inc di
    loop .copy
    pop cx
    mov es, [zr_fontseg]
    mov si, zr_chars
    mov di, zr_band
    mov bp, [zr_font]
    mov dh, dl                      ; style flags
    and dl, ZST_REVERSE | ZST_BOLD
    neg dl
    sbb dl, dl
    not dl                          ; FF = black ink on white, 00 = reverse
.glyph:
    lodsb
    cmp al, [zr_range]
    jb .missing
    cmp al, [zr_range+1]
    jbe .have
.missing:
    mov al, '?'
.have:
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov bx, ax
    add bx, bp
%assign line 0
%rep 4
    mov ax, [es:bx+line]
    xor al, dl
    xor ah, dl
    mov [di+line*ZR_COLS], al
    mov [di+(line+1)*ZR_COLS], ah
%assign line line+2
%endrep
    test dh, ZST_ITALIC
    jz .inked
    mov al, dl
    not al
    mov [di+7*ZR_COLS], al
.inked:
    inc di
    loop .glyph
.out:
    ret

; Place one scanline from SI into each bank at DI, preserving the caller's
; row pointer. A wrap can land 16, 32, 48 or 64 bytes into the 80-byte strip.
zr_pair:
    push ax
    push bx
    push cx
    push si
    push di
    mov es, [zr_fsi+FSI_SEG]
    mov bx, di
    call .strip
    mov di, bx
    add di, ZR_BANK
    call .strip
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret
.strip:
    mov cx, ZR_BANK
    sub cx, bx
    cmp cx, ZR_COLS
    jb .split
    mov cx, ZR_COLS/2
    rep movsw
    ret
.split:
    mov ax, ZR_COLS
    sub ax, cx
    shr cx, 1
    rep movsw
    sub di, ZR_BANK
    mov cx, ax
    shr cx, 1
    rep movsw
    ret

; Copy 25 whole rows at fixed origin. Used for entry, page jumps, and the
; alternate software method. Arrow steps in hardware mode never come here.
zr_repaint:
    mov word [zr_origin], 0
    call zr_present
    mov ax, [zr_top]
    xor di, di
    mov cx, ZR_ROWS
.row:
    push ax
    push cx
    push di
    call zr_band_make
    pop di
    mov cx, 4
    mov si, zr_band
.pair:
    call zr_pair
    add si, 2*ZR_COLS
    add di, ZR_COLS
    loop .pair
    pop cx
    pop ax
    call zr_next
    loop .row
    ret

; The CRTC takes a WORD address. The hidden pair is ready before this wait;
; publish it at retrace before preparing the next pair.
zr_present:
    push ax
    push bx
    push dx
    mov al, FSXW_VSYNC
    call OSAPI_FSX_WAIT
    mov bx, [zr_origin]
    shr bx, 1
    mov dx, 0x3D4
    mov al, 12
    out dx, al
    inc dx
    mov al, bh
    out dx, al
    dec dx
    mov al, 13
    out dx, al
    inc dx
    mov al, bl
    out dx, al
    pop dx
    pop bx
    pop ax
    ret
