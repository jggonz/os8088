; =============================================================================
; os8088 - apps/wiregames/wgui.inc
;
; THE WINDOW (SPEC.md 155.10): its faces, its lines, its buttons, its keys, and
; every string it says.
;
; A FACE IS DRAWN WHOLE WHEN IT COMES UP AND BY LINES AFTER THAT. Each text
; line has a slot in ui_cache holding what the glass shows; ui_line composes
; against it and draws the cells that differ, so a beacon that changes nothing
; draws nothing. Buttons, the scroll bar and the radio groups keep what they
; last drew in the same way. Nothing here remembers a screen position over a
; callback: ui_place asks for the window's again.
;
; The state comes from the client half's frozen fields (cl_*), the core's
; (wg_*) and this file's own. A handler only changes state and sets WGD_* bits;
; the core draws (wg_draw) before the callback ends.
;
; DS = ES = this package, DF = 0, and every routine may change every register
; but BP and the segments unless it says otherwise. wg_ontimer, wg_hand and
; wg_paint see to ES; what the library calls directly (ui_place, ui_drag) uses
; DS alone.
; =============================================================================

UF_BROWSE   equ 0               ; the faces
UF_CREATE   equ 1
UF_ROOM     equ 2
UF_ASK      equ 3               ; one field: a name, or an address

UIC         equ 46              ; cells across
UIL         equ 44              ; ...a list row's, its bar beside it
UI_X        equ 8               ; the first cell, from the content's left edge
UI_BARX     equ UI_X + UIL * 8 + 2
UI_RX       equ 208             ; Create's right column
UI_MAXB     equ 4
UI_NSLOT    equ 14
UI_SLOTN    equ 1 + UIC         ; a slot: the attribute it was drawn in, and
                                ; its cells. FFh: not known, draw it
US_HEAD     equ 0               ; the heading
US_ROW      equ 1               ; ten rows: rooms, or four seats
US_DET      equ 11              ; one line about the selection
US_ST       equ 12              ; the status, two lines
UA_TEXT     equ 0               ; attributes: black on white,
UA_SEL      equ 1               ; white on black,
UA_DIS      equ 2               ; the disabled pen
UA_STALE    equ 0xFE            ; in a slot: the glass may hold anything
UI_EBUFN    equ 17              ; the field: an address and a NUL

; --- where things stand, by the height there is (ui_g) -----------------------
UG_HEAD     equ 0               ; the heading's top
UG_BOX1     equ 2               ; the list's frame
UG_BOX2     equ 4
UG_ROW      equ 6               ; its first row's text
UG_PITCH    equ 8
UG_ROWS     equ 10
UG_DET      equ 12
UG_ST       equ 14
UG_STP      equ 16
UG_BTN1     equ 18              ; the buttons
UG_BTN2     equ 20
UG_RAD      equ 22              ; Create's radio groups, and the games' pitch
UG_RPITCH   equ 24
ui_gbig:    dw 6, 18, 142, 22, 12, 10, 148, 162, 10, 186, 200, 20, 14
ui_gcga:    dw 3, 13,  75, 15, 10,  6,  79,  90,  9, 111, 123, 14, 14
UI_TALL     equ 180             ; content this high has the big one

; --- the bss -----------------------------------------------------------------
    WGV ui_face, 1              ; the face on the glass...
    WGV ui_want, 1              ; ...and the one the player asked for, when no
                                ; room decides it
    WGV ui_askaddr, 1           ; UF_ASK: 1 an address, 0 a name
    WGV ui_ox, 2                ; the content's origin, this callback
    WGV ui_oy, 2
    WGV ui_g, 2
    WGV ui_notep, 2             ; a line from wg_note, 0 none
    WGV ui_sel, 1               ; the row selected, FFh none...
    WGV ui_srid, 2              ; ...which is this room of this server: rows
    WGV ui_ssrv, 1              ; move and go
    WGV ui_top, 2               ; the first row shown
    WGV ui_seats, 2             ; the Create face's pick, 0-based: 2, 3, 4
    WGV ui_sb, 14               ; the scroll bar's block
    WGV ui_sbwas, 4             ; its total and pos as drawn, FFFFh not
    WGV ui_nb, 2                ; buttons on this face
    WGV ui_blab, UI_MAXB * 2    ; their labels, flags and rects...
    WGV ui_bflg, UI_MAXB * 2
    WGV ui_brect, UI_MAXB * 8
    WGV ui_bwas, UI_MAXB * 4    ; ...and label and flags as drawn
    WGV ui_ln, 20               ; the field (OS88LINE_SZ)
    WGV ui_ebuf, UI_EBUFN
    WGV ui_msg, 64              ; a line composed
    WGV ui_cbuf, UIC + 2        ; the line being composed
    WGV ui_cache, UI_NSLOT * UI_SLOTN

ui_init:
    mov byte [ui_sel], 0xFF
    mov word [ui_g], ui_gbig
    mov word [ui_ln+LN_BUF], ui_ebuf
    mov word [ui_ln+LN_MAX], UI_EBUFN
    mov byte [ui_ln+LN_FOCUS], 1
    jmp ui_forget

; ui_forget - nothing is drawn yet on a ground just cleared. ui_stale - the
; glass may hold anything. Change AX, CX, DI
ui_stale:
    mov al, UA_STALE
    jmp short ui_marks
ui_forget:
    mov al, 0xFF
ui_marks:
    mov di, ui_cache
    mov cx, UI_NSLOT
.slot:
    mov [di], al
    add di, UI_SLOTN
    loop .slot
    mov ax, 0xFFFF
    mov di, ui_bwas
    mov cx, UI_MAXB * 2
    rep stosw
    mov [ui_sbwas], ax
    ret

; -----------------------------------------------------------------------------
; ui_place - every rect from where the window is. The button library calls it
; too, before each press, drag and release it tests. Keeps every register
; -----------------------------------------------------------------------------
ui_place:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bx, [wg_win]
    call OSAPI_WM_CONTENT
    mov [ui_ox], ax
    mov [ui_oy], dx
    call OSAPI_WM_GEOM
    mov si, ui_gbig
    cmp dx, UI_TALL
    jae .tall
    mov si, ui_gcga
.tall:
    mov [ui_g], si
    ; --- the buttons ---
    mov bl, [ui_face]
    xor bh, bh
    shl bx, 1
    mov di, [ui_bx+bx]          ; x and width, a pair a button, 0 ends
    mov bx, ui_brect
.btn:
    mov ax, [di]
    or ax, ax
    jz .bar
    add ax, [ui_ox]
    mov [bx], ax
    add ax, [di+2]
    mov [bx+4], ax
    mov ax, [si+UG_BTN1]
    add ax, [ui_oy]
    mov [bx+2], ax
    mov ax, [si+UG_BTN2]
    add ax, [ui_oy]
    mov [bx+6], ax
    add bx, 8
    add di, 4
    jmp short .btn
.bar:                           ; --- the scroll bar ---
    mov ax, [ui_ox]
    add ax, UI_BARX
    mov [ui_sb], ax
    add ax, 13
    mov [ui_sb+4], ax
    mov ax, [ui_oy]
    add ax, [si+UG_BOX1]
    mov [ui_sb+2], ax
    mov ax, [ui_oy]
    add ax, [si+UG_BOX2]
    mov [ui_sb+6], ax
    ; --- the radio groups ---
    mov ax, [ui_ox]
    add ax, UI_X
    mov [ui_rgame], ax
    add ax, 180
    mov [ui_rgame+4], ax
    mov ax, [ui_ox]
    add ax, UI_RX
    mov [ui_rseat], ax
    add ax, 120
    mov [ui_rseat+4], ax
    mov ax, [si+UG_RAD]
    add ax, [ui_oy]
    mov [ui_rgame+2], ax
    mov cx, [si+UG_RPITCH]
    mov [ui_rgame+OS88UI_RD_PITCH], cx
    mov dx, cx
    shl cx, 1
    shl cx, 1
    add cx, dx
    add cx, ax
    dec cx
    mov [ui_rgame+6], cx
    add ax, 38
    mov [ui_rseat+2], ax
    add ax, 3 * 12 - 1
    mov [ui_rseat+6], ax
    ; --- the field: Create's in the right column, UF_ASK's under its line ---
    mov ax, [ui_ox]
    mov dx, [ui_oy]
    cmp byte [ui_face], UF_CREATE
    jne .ask
    add ax, UI_RX
    add dx, [si+UG_RAD]
    add dx, 10
    jmp short .field
.ask:
    add ax, UI_X
    add dx, [si+UG_ROW]
.field:
    mov [ui_ln+LN_X1], ax
    add ax, UI_EBUFN * 8 + 8
    mov [ui_ln+LN_X2], ax
    mov [ui_ln+LN_Y1], dx
    add dx, 13
    mov [ui_ln+LN_Y2], dx
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

ui_bx:      dw ui_bxb, ui_bxc, ui_bxr, ui_bxa
ui_bxb:     dw 8, 84, 100, 84, 192, 84, 284, 84, 0      ; Browse
ui_bxc:     dw 8, 84, 100, 84, 192, 84, 0               ; Create
ui_bxr:     dw 8, 108, 124, 84, 216, 152, 0             ; Room
ui_bxa:     dw 8, 84, 100, 84, 0                        ; Ask

; =============================================================================
; Drawing
; =============================================================================
; ui_paint - W_PAINT: the face on the glass, all of it, the ground already white
ui_paint:
    call ui_place
    call ui_forget
    call ui_whole
    cmp byte [wg_dirty], 0      ; the clip may have been a part of us: what
    je .out                     ; changed since is not on the rest of it, and
    call ui_stale               ; the slots must not say so
.out:
    ret

; ui_update - what [wg_dirty] names. in: CF = 1 not a pixel of us shows
ui_update:
    pushf
    call ui_pick                ; the face there should be
    cmp al, [ui_face]
    je .same
    mov [ui_face], al
    call ui_enter
    call ui_place
    popf
    jc .blind
    mov ax, [ui_ox]             ; the face changes: the ground, then all of it
    mov bx, [ui_oy]
    push bx
    push ax
    mov bx, [wg_win]
    call OSAPI_WM_GEOM
    pop ax
    pop bx
    add cx, ax
    dec cx
    add dx, bx
    dec dx
    push ax
    mov al, CWHITE
    call OSAPI_SET_COLOR
    pop ax
    call OSAPI_GFX_FILL
    call ui_forget
    jmp short ui_whole
.same:
    popf
    jc .blind
    call ui_place
    jmp ui_lines
.blind:
    jmp ui_forget

; ui_pick - AL = the face: a room's own if there is one, else the player's.
ui_pick:
    mov al, UF_ROOM
    cmp byte [cl_state], CLS_BROWSE
    jne .out
    mov al, [ui_want]
.out:
    ret

; ui_enter - the face in AL is about to be drawn for the first time
ui_enter:
    cmp al, UF_ROOM
    jne .create
    mov byte [ui_want], UF_BROWSE       ; where Leave goes back to
    ret
.create:
    mov di, wg_room
    mov cx, WG_NAMEN
    cmp al, UF_CREATE
    je .name
    cmp al, UF_ASK
    jne .out
    mov di, wg_nick
    mov cx, WG_NICKN
    cmp byte [ui_askaddr], 0
    je .name
    mov di, ui_msg              ; the address as it stands, or nothing
    push di
    cmp byte [cl_typedon], 0
    je .noaddr
    call cf_putaddr
.noaddr:
    mov byte [di], 0
    pop di
    mov cx, UI_EBUFN - 1
    jmp short .set
.name:
    mov si, di                  ; a padded name without its padding
    mov di, ui_msg
    push di
    push cx
    call cf_line                ; (and a line's end, over which the NUL goes)
    sub di, 2
    mov byte [di], 0
    pop cx
    pop di
.set:
    inc cx
    mov [ui_ln+LN_MAX], cx
    mov si, ui_ln
    jmp os88line_set
.out:
    ret

; ui_whole - everything on the face, nothing known of the glass
ui_whole:
    clc
    call OSAPI_GFX_PEN
    mov al, [ui_face]
    cmp al, UF_BROWSE
    jne .create
    mov ax, [ui_ox]             ; the list's frame: its bar shares the side
    mov cx, ax
    add ax, UI_X - 3
    add cx, UI_BARX
    mov bx, [ui_sb+2]
    mov dx, [ui_sb+6]
    call OSAPI_GFX_FRAME
    jmp short ui_lines
.create:
    cmp al, UF_CREATE
    jne .ask
    mov bx, ui_rgame
    mov ax, [ui_game]
    mov [bx+OS88UI_RD_SEL], ax
    xor di, di
    call os88ui_rad
    call ui_seatrad
    mov si, ui_s_rname
    xor ax, ax
    call .label
    mov si, ui_s_players
    mov ax, 28
    call .label
    jmp short .field
.ask:
    cmp al, UF_ASK
    jne ui_lines
.field:
    mov si, ui_ln
    call os88line_draw
    jmp short ui_lines
.label:                         ; SI, AX rows into the right column
    mov bx, [ui_g]
    add ax, [bx+UG_RAD]
    add ax, [ui_oy]
    mov dx, ax
    mov cx, [ui_ox]
    add cx, UI_RX
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    ret

; ui_lines - the heading, the rows, the detail, the status, the buttons
ui_lines:
    call ui_track
    mov bl, [ui_face]
    xor bh, bh
    shl bx, 1
    call [ui_linesof+bx]
    call ui_status
    jmp ui_buttons
ui_linesof: dw ui_browse, ui_create, ui_room, ui_ask

; --- composing a line --------------------------------------------------------
; tx_new - ui_cbuf blank, DI at its start. Changes AX, CX
tx_new:
    mov di, ui_cbuf
    mov cx, UIC / 2
    mov ax, '  '
    rep stosw
    mov di, ui_cbuf
    ret
; tx_str - the NUL text SI at DI, as far as the line goes. Changes AL, SI, DI
tx_str:
    lodsb
    or al, al
    jz .out
    cmp di, ui_cbuf + UIC
    jae .out
    stosb
    jmp short tx_str
.out:
    ret

; ui_line - slot AL's line drawn from ui_cbuf where it differs from the glass
; in: AL = the slot, AH = UA_*, CX = its cells, DX = its top, content-relative
ui_line:
    mov bl, al
    mov al, UI_SLOTN
    push ax
    mul bl
    add ax, ui_cache
    mov di, ax
    pop ax
    mov si, ui_cbuf
    mov bl, [di]
    mov [di], ah
    inc di
    cmp bl, ah
    je .same
    cmp bl, 0xFF                ; not known, on a ground just cleared
    je .new
    cmp bl, UA_SEL
    jae .edge                   ; (UA_SEL, or UA_STALE)
.new:
    cmp ah, UA_SEL
    jne .all
.edge:
    call ui_edges
    jmp short .all
.same:
    repe cmpsb
    je .out
    dec si
    dec di
    inc cx
.all:
    mov bx, cx                  ; BX = the cells from the first that differs
    jcxz .out
    push si
    push di
    rep movsb                   ; (the slot is the line now)
    pop di
    pop si
    mov byte [si+bx], 0
    add dx, [ui_oy]
    mov cx, si
    sub cx, ui_cbuf
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add cx, UI_X
    add cx, [ui_ox]
    mov al, ah
    mov ah, 0
    mov bx, ax
    shl bx, 1
    cmp al, UA_DIS
    jne .pen
    stc
    call OSAPI_GFX_PEN
.pen:
    mov ax, [ui_inks+bx]
    call OSAPI_FONT_RUN
    clc
    call OSAPI_GFX_PEN
    ret
.out:
    ret
; ui_edges - the selection's band is a pixel more than its letters, above and
; below: drawn, or taken away. AH = the attribute, DX as ui_line. Keeps all
ui_edges:
    push ax
    push bx
    push cx
    push dx
    mov al, CWHITE
    cmp ah, UA_SEL
    jne .ink
    mov al, CBLACK
.ink:
    call OSAPI_SET_COLOR
    add dx, [ui_oy]
    dec dx
    push dx
    call .rule
    pop dx
    add dx, 9
    call .rule
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.rule:
    mov ax, [ui_ox]
    add ax, UI_X
    mov bx, ax
    add bx, UIL * 8 - 1
    call OSAPI_GFX_HLINE
    ret
ui_inks:    dw (CWHITE << 8) | CBLACK, (CBLACK << 8) | CWHITE
            dw (CWHITE << 8) | CDGRAY

; --- Browse ------------------------------------------------------------------
ui_browse:
    call tx_new
    mov si, ui_s_cols
    cmp word [cl_nrows], 0
    jne .head
    mov si, ui_s_rooms
.head:
    call tx_str
    call ui_head
    mov bx, [ui_g]              ; the bar, if what it says has changed
    mov ax, [bx+UG_ROWS]
    mov [ui_sb+10], ax
    mov ax, [cl_nrows]
    mov [ui_sb+8], ax
    mov dx, [ui_top]
    mov [ui_sb+12], dx
    cmp ax, [ui_sbwas]
    jne .bar
    cmp dx, [ui_sbwas+2]
    je .rows
.bar:
    mov [ui_sbwas], ax
    mov [ui_sbwas+2], dx
    mov bx, ui_sb
    call os88ui_sbar
.rows:
    xor cx, cx
.row:
    push cx
    call tx_new
    pop ax
    push ax
    add ax, [ui_top]
    mov cl, UA_TEXT
    cmp ax, [cl_nrows]
    jae .blank
    push ax
    call ui_row                 ; composed
    pop ax
    push ax
    call ui_rowwhy              ; SI = why not, 0 it can be joined
    pop ax
    mov cl, UA_TEXT
    or si, si
    jz .can
    mov cl, UA_DIS
.can:
    cmp al, [ui_sel]
    jne .blank
    mov cl, UA_SEL
.blank:
    pop ax
    push ax
    mov ch, cl
    call ui_rowy                ; DX
    mov ah, ch
    add al, US_ROW
    mov cx, UIL
    call ui_line
    pop cx
    inc cx
    mov bx, [ui_g]
    cmp cx, [bx+UG_ROWS]
    jb .row
    ; the line about the one selected
    call tx_new
    mov al, [ui_sel]
    cmp al, 0xFF
    je .detail
    xor ah, ah
    push ax
    call ui_rowwhy
    or si, si
    jz .where
    call tx_str
    pop ax
    jmp short .detail
.where:
    mov si, ui_s_on             ; `On DEN`, its server
    call tx_str
    pop ax
    call ui_rowat               ; SI
    mov al, SRV_SIZE
    mul byte [si+ROW_SRV]
    add ax, cl_srv + SRV_NAME
    mov si, ax
    mov cx, WG_NAMEN
    rep movsb
.detail:
    mov dx, US_DET | (UA_TEXT << 8)
    mov bx, UG_DET
    jmp short ui_put

; ui_head - ui_cbuf as the heading
ui_head:
    mov dx, US_HEAD | (UA_TEXT << 8)
    mov bx, UG_HEAD
; ui_put - DL the slot, DH the attribute, BX which UG_* is its top
ui_put:
    mov ax, dx
    add bx, [ui_g]
    mov dx, [bx]
    mov cx, UIC
    jmp ui_line

; ui_rowy - DX = the top of row AL on the glass. Keeps the rest
ui_rowy:
    push ax
    push bx
    mov bx, [ui_g]
    mul byte [bx+UG_PITCH]
    add ax, [bx+UG_ROW]
    mov dx, ax
    pop bx
    pop ax
    ret

; ui_rowat - SI = row AL of cl_rows. Changes AX
ui_rowat:
    mov ah, ROW_SIZE
    mul ah
    add ax, cl_rows
    mov si, ax
    ret

; ui_row - row AL composed: the game, the room, how full, its maker
ui_row:
    call ui_rowat
    push si
    mov al, [si+ROW_GAME]
    call ui_gamename            ; SI, a NUL text
    call tx_str
    pop si
    push si
    add si, ROW_NAME
    mov di, ui_cbuf + 15
    mov cx, WG_NAMEN
    rep movsb
    pop si
    mov di, ui_cbuf + 30
    mov al, [si+ROW_TAKEN]
    mov ah, '/'
    add al, '0'
    stosw
    mov al, [si+ROW_SEATS]
    add al, '0'
    stosb
    add si, ROW_NICK
    mov di, ui_cbuf + 36
    mov cx, WG_NICKN
    rep movsb
    ret

; ui_rowwhy - SI = the line that says why row AL cannot be joined, 0 it can
ui_rowwhy:
    call ui_rowat
    mov bl, [si+ROW_GAME]
    dec bl
    cmp bl, WG_GAMES
    mov ax, ui_s_nogame
    jae .no
    cmp byte [si+ROW_REV], WG_REV
    mov ax, ui_r4
    jne .no
    cmp byte [si+ROW_STATE], RS_OPEN
    mov ax, ui_r3
    jne .no
    mov al, [si+ROW_TAKEN]
    cmp al, [si+ROW_SEATS]
    mov ax, ui_r2
    jae .no
    xor bh, bh
    mov al, [wg_gst+bx]
    cmp al, WLE_NOGAME + 1
    je .game
    cmp al, WLE_LONG + 1
    je .game
    xor si, si
    ret
.game:
    lea ax, [bx+1]
    jmp ui_gamewhy
.no:
    mov si, ax
    ret

; ui_rowof - AL = the row of room AX on server BL. CF = 1 it has gone
; Changes AX, CX, SI
ui_rowof:
    push dx
    mov dx, ax
    mov si, cl_rows
    mov cx, [cl_nrows]
    jcxz .no
    xor al, al
.row:
    cmp [si+ROW_RID], dx
    jne .next
    cmp [si+ROW_SRV], bl
    je .out                     ; (CF = 0)
.next:
    add si, ROW_SIZE
    inc ax
    loop .row
.no:
    stc
.out:
    pop dx
    ret

; ui_track - the selection follows its room, and the view stays in range
ui_track:
    cmp byte [ui_sel], 0xFF
    je .first
    mov ax, [ui_srid]
    mov bl, [ui_ssrv]
    call ui_rowof
    jnc .set
.first:                         ; none, or it has gone: the first
    mov byte [ui_sel], 0xFF
    cmp word [cl_nrows], 0
    je .range
    xor al, al
    call ui_select
    jmp short .range
.set:
    mov [ui_sel], al
.range:
    mov bx, [ui_g]
    mov ax, [cl_nrows]
    sub ax, [bx+UG_ROWS]
    jae .most
    xor ax, ax
.most:
    cmp [ui_top], ax
    jbe .out
    mov [ui_top], ax
.out:
    ret

; ui_select - row AL is the one selected, and in view
ui_select:
    mov [ui_sel], al
    or byte [wg_dirty], WGD_LIST
    push ax
    call ui_rowat
    mov ax, [si+ROW_RID]
    mov [ui_srid], ax
    mov al, [si+ROW_SRV]
    mov [ui_ssrv], al
    pop ax
    xor ah, ah
    cmp ax, [ui_top]
    jae .low
    mov [ui_top], ax
.low:
    mov bx, [ui_g]
    sub ax, [bx+UG_ROWS]
    jb .out
    inc ax
    cmp ax, [ui_top]
    jbe .out
    mov [ui_top], ax
.out:
    ret

; --- Create and the asking face ----------------------------------------------
ui_create:
    mov si, ui_s_create
ui_onehead:
    push si
    call tx_new
    pop si
    call tx_str
    jmp ui_head
ui_ask:
    mov si, ui_s_askname
    cmp byte [ui_askaddr], 0
    je ui_onehead
    mov si, ui_s_askaddr
    jmp short ui_onehead

; ui_seatrad - Players: only WireArena seats more than two
ui_seatrad:
    mov bx, ui_rseat
    xor di, di
    cmp word [ui_game], WG_ARENA - 1
    je .draw
    mov word [ui_seats], 0
    mov di, OS88UI_DIS
.draw:
    mov ax, [ui_seats]
    mov [bx+OS88UI_RD_SEL], ax
    call os88ui_rad
    clc
    call OSAPI_GFX_PEN
    ret

; --- Room --------------------------------------------------------------------
ui_room:
    call tx_new
    cmp byte [cl_seat+D_TYPE], 0
    je .head
    mov al, [cl_seat+SEAT_GAME]
    call ui_gamename
    call tx_str
    mov si, ui_s_dash
    call tx_str
    mov si, cl_seat + SEAT_NAME
    mov cx, WG_NAMEN
    rep movsb
.head:
    call ui_head
    xor cx, cx
.seat:
    push cx
    call tx_new
    pop ax
    push ax
    call ui_seat
    pop ax
    push ax
    shl al, 1                   ; (every other row of the list's)
    call ui_rowy
    shr al, 1
    add al, US_ROW
    mov ah, UA_TEXT
    mov cx, UIC
    call ui_line
    pop cx
    inc cx
    cmp cl, 4                   ; (a compact fourth stands just under the
    jb .seat                    ; list's frame, which this face has not)
    ret

; ui_seat - seat AL composed: its number, its nick, what it is doing
ui_seat:
    cmp byte [cl_seat+D_TYPE], 0
    je .out
    cmp al, [cl_seat+SEAT_SEATS]
    jae .out
    mov bl, al
    add al, '1'
    stosb
    inc di
    inc di
    mov al, SEAT_MSZ
    mul bl
    mov si, ax
    add si, cl_seat + SEAT_MEMB
    push bx
    mov bl, [si+SEAT_MST]
    mov cx, WG_NICKN
    or bl, bl                   ; (nobody: the name there is zeros, made `?`)
    jz .nobody
    rep movsb
.nobody:
    add di, cx
    inc di
    inc di
    xor bh, bh
    shl bx, 1
    mov si, [ui_mstates+bx]
    cmp byte [cl_seat+SEAT_STATE], RS_PLAY
    jne .word
    cmp bl, M_HERE * 2
    jne .word
    mov si, ui_s_isback
.word:
    call tx_str
    pop bx
    mov di, ui_cbuf + 24
    or bl, bl
    jnz .you
    cmp byte [cl_seat+SEAT_MEMB+SEAT_MST], M_EMPTY
    je .you
    mov si, ui_s_maker
    call tx_str
.you:
    cmp bl, [cl_seat+SEAT_YOU]
    jne .out
    mov di, ui_cbuf + 36
    mov si, ui_s_you
    call tx_str
.out:
    ret

; ui_taken - AL = how many are in the room, AH = how many of the others are not
; ready. Changes BX, CX, SI
ui_taken:
    xor ax, ax
    mov si, cl_seat + SEAT_MEMB + SEAT_MST
    mov cx, 4
.seat:
    mov bl, [si]
    cmp bl, M_EMPTY
    je .next
    inc ax
    cmp cl, 4                   ; (the maker is always ready)
    je .next
    cmp bl, M_READY
    je .next
    inc ah
.next:
    add si, SEAT_MSZ
    loop .seat
    ret

; --- the status lines: one message, over two lines at a space ----------------
ui_status:
    call ui_say                 ; SI
    push si
    call tx_new
    pop si
    mov bx, -1                  ; does it fit one?
.len:
    inc bx
    cmp byte [si+bx], 0
    je .cut
    cmp bx, UIC
    jb .len                     ; longer: back from the 47th to a space
.space:
    cmp byte [si+bx], ' '
    je .cut
    dec bx
    jnz .space
    mov bx, UIC
.cut:
    mov cx, bx
    rep movsb
    push si
    mov dx, US_ST | (UA_TEXT << 8)
    mov bx, UG_ST
    call ui_put
    call tx_new
    pop si
    cmp byte [si], ' '
    jne .second
    inc si
.second:
    call tx_str
    mov bx, [ui_g]
    mov dx, [bx+UG_ST]
    add dx, [bx+UG_STP]
    mov ax, US_ST + 1
    mov cx, UIC
    jmp ui_line

; ui_say - SI = the most important thing there is to say
ui_say:
    mov si, [ui_notep]
    or si, si
    jnz .out
    mov al, [wg_net]
    mov bl, al
    xor bh, bh
    shl bx, 1
    jmp [.nets+bx]
.nets:
    dw .starting, .starting, .wait, .busy, .bad, .up, .up
.starting:
    mov si, ui_s_starting
    ret
.wait:
    mov si, ui_s_getting
    cmp byte [wg_tries], WG_PATIENCE
    jb .out
    mov si, ui_s_noaddr
    ret
.busy:
    mov si, ui_s_held
    cmp byte [wg_back], 0
    jne .out
    mov si, ui_s_busy
    ret
.bad:
    mov al, [wg_neterr]
    mov si, ui_s_cable
    cmp al, WNE_CABLE
    je .out
    xor bh, bh
    mov bl, al
    cmp al, 9
    jb .known
    mov bl, 3
.known:
    shl bx, 1
    mov si, [ui_drve+bx]
.out:
    ret
.up:
    mov al, [cl_reason]
    or al, al
    jnz ui_why
    mov bl, [cl_state]
    xor bh, bh
    shl bx, 1
    jmp [.states+bx]
.states:
    dw .browse, .asking, .room, .armed, .started
.browse:
    cmp byte [ui_face], UF_ASK
    je .blank
    mov al, [ui_game]           ; Create's game, looked for and not there
    inc ax
    cmp byte [ui_face], UF_CREATE
    jne .list
    call ui_gstate
    mov si, ui_s_blank
    jnz .out
    mov al, [ui_game]
    inc ax
    jmp ui_gamewhy
.list:
    mov si, ui_s_older
    mov al, [cl_other]
    or al, [sv_other]
    jnz .out
    mov si, ui_s_serving
    cmp byte [sv_takes], 0
    jne .out
    mov si, ui_s_blank
    cmp word [cl_nrows], 0
    jne .out
    mov si, ui_s_looking
    ret
.blank:
    mov si, ui_s_blank
    ret
.asking:
    mov si, ui_s_asking
    ret
.armed:
    mov si, ui_s_armed
    ret
.started:
    mov si, ui_s_started
    ret
.room:
    mov al, [cl_seat+SEAT_GAME]
    call ui_gfile
    mov si, ui_s_nowrite
    jz .rout
    mov si, ui_s_patient
    cmp byte [cl_patient], 0
    jne .rout
    cmp byte [cl_seat+SEAT_YOU], 0
    je .maker
    mov si, ui_s_waitstart
    cmp byte [cl_ready], 0
    jne .rout
    mov si, ui_s_press
.rout:
    ret
.maker:
    call ui_taken
    mov si, ui_s_waitplay
    cmp al, 2
    jb .rout
    mov si, ui_s_waitready
    or ah, ah
    jnz .rout
    mov si, ui_s_go
    ret

; ui_why - SI = reason AL's line
ui_why:
    mov si, ui_s_noreply
    cmp al, R_NOREPLY
    je .out
    mov bl, al
    xor bh, bh
    cmp al, R_MAX
    jbe .have
    xor bx, bx
.have:
    shl bx, 1
    mov si, [ui_reasons+bx]
.out:
    ret

; ui_gamename - SI = game AL's name, `Unknown game` if it is none of ours
ui_gamename:
    mov bl, al
    dec bl
    cmp bl, WG_GAMES
    mov si, ui_s_unknown
    jae .out
    xor bh, bh
    shl bx, 1
    mov si, [ui_gnames+bx]
.out:
    ret

; ui_gamewhy - SI = why game AL (one of ours) cannot be played here, composed
ui_gamewhy:
    push di
    mov bl, al
    xor bh, bh
    mov ah, [wg_gst+bx-1]
    push ax
    call ui_gamename
    mov di, ui_msg
    pop ax
    cmp ah, WLE_LONG + 1
    jne .none
    push si
    mov si, ui_s_move
    call cf_put
    pop si
    call cf_put
    mov si, ui_s_shorter
    jmp short .end
.none:
    call cf_put
    mov si, ui_s_notyours
.end:
    call cf_put
    mov byte [di], 0
    mov si, ui_msg
    pop di
    ret

; ui_gstate - ZF = 1: game AL was looked for and cannot be played (Locate...)
; Changes AL, BX. An id that is none of ours is ZF = 0
ui_gstate:
    mov bl, al
    dec bl
    cmp bl, WG_GAMES
    jae .no
    xor bh, bh
    mov al, [wg_gst+bx]
    cmp al, WLE_NOGAME + 1
    je .out
    cmp al, WLE_LONG + 1
.out:
    ret
.no:
    or bl, 1
    ret

; ui_gfile - ZF = 1: game AL's start file cannot be written. Changes BX
ui_gfile:
    mov bl, al
    dec bl
    cmp bl, WG_GAMES
    jae ui_gstate.no
    xor bh, bh
    cmp byte [wg_gst+bx], WLE_NOFILE + 1
    ret

; =============================================================================
; The buttons: what each face has, which can act, and the ones that changed
; =============================================================================
ui_buttons:
    call ui_blive
    mov bx, [ui_btrec+OS88UI_BT_N]
    xor si, si
.one:
    mov di, si
    shl di, 1
    mov ax, [ui_blab+di]
    mov dx, [ui_bflg+di]
    shl di, 1
    cmp ax, [ui_bwas+di]
    jne .draw
    cmp dx, [ui_bwas+di+2]
    je .next
.draw:
    mov [ui_bwas+di], ax
    mov [ui_bwas+di+2], dx
    push bx
    push si
    mov ax, si
    inc ax
    mov bx, ui_btrec
    call os88ui_btn
    pop si
    pop bx
.next:
    inc si
    cmp si, bx
    jb .one
    ret

; ui_blive - ui_blab and ui_bflg as they should be now
ui_blive:
    mov di, ui_bflg             ; all greyed, and then those that can act
    mov ax, OS88UI_DIS
    mov cx, UI_MAXB
    rep stosw
    mov bl, [ui_face]
    xor bh, bh
    shl bx, 1
    jmp [.faces+bx]
.faces:
    dw .browse, .create, .room, .ask

.browse:
    mov si, ui_lb
    mov cx, 4
    call ui_labels
    or word [ui_bflg], OS88UI_DEF       ; (greyed too: its ring is not erased)
    cmp byte [wg_net], NW_BAD
    je .again
    cmp byte [wg_net], NW_UP
    jne .out
    call ui_canjoin
    jnz .more
    and word [ui_bflg], ~OS88UI_DIS
.more:
    mov word [ui_bflg+2], 0
.again:
    mov word [ui_bflg+6], 0
    mov al, [ui_sel]
    cmp al, 0xFF
    je .out
    call ui_rowat
    mov al, [si+ROW_GAME]
.locate:
    call ui_gstate
    jnz .out
    mov word [ui_bflg+4], 0
.out:
    ret

.create:
    mov si, ui_lc
    mov cx, 3
    call ui_labels
    or word [ui_bflg], OS88UI_DEF
    mov word [ui_bflg+4], 0     ; Cancel
    cmp byte [wg_net], NW_UP
    jne .where
    cmp word [ui_ln+LN_LEN], 0
    je .where
    and word [ui_bflg], ~OS88UI_DIS
.where:
    mov al, [ui_game]
    inc ax
    call ui_gstate
    jnz .out
    mov word [ui_bflg+2], 0
    ret

.ask:
    mov si, ui_la
    mov cx, 2
    call ui_labels
    mov word [ui_bflg], OS88UI_DEF
    mov word [ui_bflg+2], 0
    ret

.room:
    mov si, ui_lr
    mov cx, 3
    call ui_labels
    or word [ui_bflg], OS88UI_DEF
    mov al, [cl_state]
    cmp al, CLS_AWAY
    jne .leave
    mov al, [wg_net]
    cmp al, NW_UP
    je .out
    ja .back                    ; NW_AWAY: the game has it. Else it was asked
    mov word [ui_bflg+2], 0     ; for after a match: Leave
    cmp al, NW_BAD              ; refused: asked again by hand
    jne .out
.back:
    mov word [ui_bflg+4], 0     ; Back to the Room
    ret
%if NW_AWAY != NW_UP + 1 || NW_BAD > NW_UP
  %error "ui_blive tells the two sides of NW_UP by one compare"
%endif
.leave:
    mov word [ui_bflg+2], 0
    cmp al, CLS_ROOM
    jne .out
    cmp byte [cl_seat+D_TYPE], 0
    je .out
    cmp byte [cl_seat+SEAT_YOU], 0
    jne .guest
    mov word [ui_blab], ui_b_start
    cmp byte [cl_starting], 0
    jne .out
    cmp byte [cl_seat+SEAT_STATE], RS_PLAY
    jne .start
    mov word [ui_blab], ui_b_reopen
    jmp short .first
.start:
    call ui_taken
    cmp al, 2
    jb .out
    or ah, ah
    jnz .out
.guest:
    cmp byte [cl_seat+SEAT_STATE], RS_OPEN
    jne .out
    mov al, [cl_seat+SEAT_GAME]
    call ui_gfile
    jz .out
.first:
    and word [ui_bflg], ~OS88UI_DIS
    cmp byte [cl_ready], 0
    je .rout
    or word [ui_bflg], OS88UI_LATCH
.rout:
    ret

; ui_labels - CX labels from SI, the face's
ui_labels:
    mov [ui_btrec+OS88UI_BT_N], cx
    mov di, ui_blab
    rep movsw
    ret

; ui_canjoin - ZF = 1: the row selected can be joined. Changes AX, BX, SI
ui_canjoin:
    mov al, [ui_sel]
    cmp al, 0xFF
    je .no
    call ui_rowwhy
    or si, si
    ret
.no:
    or al, al                   ; (ZF = 0)
    ret

; =============================================================================
; The hand: presses, keys and the menus. AX, CX, DX as the kernel gave them
; =============================================================================
; ui_click - a press no button took. CX = x, DX = y, on the screen
ui_click:
    call ui_place
    call ui_hush
    mov al, [ui_face]
    cmp al, UF_ROOM
    je .out
    cmp al, UF_BROWSE
    jne .field
    cmp word [cl_nrows], 0
    je .out
    mov bx, ui_sb
    call os88ui_sbhit
    cmp al, OS88UI_SBNONE
    jne .bar
    mov ax, dx                  ; a row?
    mov bx, [ui_g]
    sub ax, [ui_oy]
    sub ax, [bx+UG_ROW]
    jb .out
    div byte [bx+UG_PITCH]
    xor ah, ah
    cmp ax, [bx+UG_ROWS]
    jae .out
    add ax, [ui_top]
    cmp ax, [cl_nrows]
    jae .out
    sub cx, [ui_ox]
    cmp cx, UI_BARX
    jae .out
    jmp ui_select
.bar:
    mov ah, 0
    mov cx, 1
    cmp al, OS88UI_SBTHUMB
    je .out
    cmp al, OS88UI_SBDOWN
    jbe .by
    mov bx, [ui_g]
    mov cx, [bx+UG_ROWS]
.by:
    test al, 1                  ; the arrow and the page up are the odd ones
    jz .down
    neg cx
.down:
    mov ax, cx
    jmp ui_scroll
.field:
    push ax
    mov si, ui_ln
    call os88line_click
    pop ax
    jnc .redraw
    cmp al, UF_CREATE
    jne .out
    mov bx, ui_rseat
    call os88ui_radhit
    jc .game
    mov ax, [bx+OS88UI_RD_SEL]
    mov [ui_seats], ax
.out:
    ret
.game:
    mov bx, ui_rgame
    call os88ui_radhit
    jc .out
    jnz .out
    mov ax, [bx+OS88UI_RD_SEL]
    mov [ui_game], ax
    mov byte [wg_cfgowed], 1
    or byte [wg_dirty], WGD_STAT
    jmp ui_seatrad
.redraw:
    jmp os88line_draw

; ui_scroll - the list AX rows further down (signed)
ui_scroll:
    add ax, [ui_top]
    jns .low
    xor ax, ax
.low:
    mov [ui_top], ax            ; (ui_track brings it back from past the end)
    or byte [wg_dirty], WGD_LIST
    ret

ui_wheel:                       ; AX = notches
    cmp byte [ui_face], UF_BROWSE
    jne .out
    call ui_place
    mov bx, ui_sb
    mov cx, 1
    call os88ui_sbwheel
    jc .out
    mov [ui_top], ax
    or byte [wg_dirty], WGD_LIST
.out:
    ret

; ui_drag - W_ONDRAG, ui_up - a release: the button library's halves
ui_drag:
    mov bx, ui_btrec
    jmp os88ui_btndrag
ui_up:
    mov bx, ui_btrec
    call os88ui_btnup
    dec ax
    js ui_hush.out
; ui_fire - button AL of this face, if it can act
ui_fire:
    mov ah, 0
    mov bx, ax
    shl bx, 1
    test word [ui_bflg+bx], OS88UI_DIS
    jnz ui_hush.out
    mov al, [ui_face]
    shl al, 1
    shl al, 1
    shl al, 1
    add bx, ax
    call ui_hush
    jmp [ui_acts+bx]
ui_acts:
    dw ui_dojoin, ui_docreate, ui_dolocate, wg_refresh
    dw ui_make, ui_dolocate, ui_cancel, 0
    dw ui_go, cl_leave, wg_goback, 0
    dw ui_ok, ui_cancel, 0, 0

; ui_hush - a press takes the last message away, in a room too, or why the last
; start failed would stand over `Press Ready` for good. Keeps every register
ui_hush:
    cmp word [ui_notep], 0
    je .reason
    mov word [ui_notep], 0
    or byte [wg_dirty], WGD_STAT
.reason:
    cmp byte [cl_reason], 0
    je .out
    mov byte [cl_reason], 0
    or byte [wg_dirty], WGD_STAT
.out:
    ret

ui_dojoin:
    mov al, [ui_sel]
    call ui_rowat
    jmp wg_joinrow
ui_docreate:
    mov al, UF_CREATE
ui_to:                          ; the face AL, when no room has its own
    mov [ui_want], al
    or byte [wg_dirty], WGD_ALL
    ret
ui_cancel:
    mov al, UF_BROWSE
    jmp short ui_to
ui_dolocate:
    mov al, [ui_game]
    inc ax
    cmp byte [ui_face], UF_CREATE
    je .have
    mov al, [ui_sel]
    call ui_rowat
    mov al, [si+ROW_GAME]
.have:
    jmp wl_locate
ui_make:                        ; Create
    mov si, ui_ebuf
    mov di, wg_room
    mov cx, WG_NAMEN
    call cf_pad
    mov byte [wg_cfgowed], 1
    mov al, [ui_game]
    inc ax
    mov ah, [ui_seats]
    inc ah
    inc ah
    jmp wg_create
ui_go:                          ; Ready, or the maker's Start and Reopen Room
    cmp byte [cl_seat+SEAT_YOU], 0
    jne .ready
    jmp wg_start
.ready:
    mov al, [cl_ready]
    xor al, 1
    mov dx, [wg_now]
    jmp cl_setready
ui_ok:
    cmp byte [ui_askaddr], 0
    jne .address
    mov si, ui_ebuf
    mov di, wg_nick
    mov cx, WG_NICKN
    call cf_pad
    mov byte [wg_cfgowed], 1
    jmp short ui_cancel
.address:
    mov si, ui_ebuf
    mov di, ui_msg
    call cf_addr
    jc .bad
    mov si, ui_msg
    call cl_connect
    mov byte [wg_cfgowed], 1
    jmp ui_cancel
.bad:
    mov si, ui_s_badaddr
    jmp wg_note

; ui_key - AL the character, AH the scan code
ui_key:
    call ui_place
    cmp al, 27
    je .escape
    cmp al, 13
    je .enter
    cmp byte [ui_face], UF_ROOM
    je .room
    cmp byte [ui_face], UF_BROWSE
    je .list
    push ax
    call ui_hush
    pop ax
    mov si, ui_ln               ; the field has the keys, but for the games'
    push ax
    push word [ui_ln+LN_VIEW]
    mov bx, [si+LN_LEN]
    mov dx, [si+LN_CAR]
    call os88line_key
    pop ax
    jc .arrows
    call os88line_edit
    or byte [wg_dirty], WGD_STAT ; (Create is greyed without a name)
    pop ax
    ret
.arrows:
    pop ax
    cmp byte [ui_face], UF_CREATE
    jne .out
    mov bx, [ui_game]
    call .step
    jz .out
    cmp bx, WG_GAMES
    jae .out
    mov [ui_game], bx
    mov [ui_rgame+OS88UI_RD_SEL], bx
    mov byte [wg_cfgowed], 1
    or byte [wg_dirty], WGD_STAT
    call ui_regame
    jmp ui_seatrad
.list:
    mov bl, [ui_sel]
    xor bh, bh
    call .step
    jz .out
    cmp bx, [cl_nrows]
    jae .out
    mov al, bl
    jmp ui_select
.step:                          ; BX moved by an arrow, or ZF = 1
    or al, al
    jnz .none
    cmp ah, 0x50
    je .down
    cmp ah, 0x48
    jne .none
    dec bx
    jmp short .stepped
.down:
    inc bx
.stepped:
    or ah, ah                   ; (ZF = 0)
    ret
.none:
    xor ax, ax
.out:
    ret
.enter:                         ; the default is every face's first, but after
    xor ax, ax                  ; a match the one that goes back
    cmp byte [cl_state], CLS_AWAY
    jne .fire
    mov al, 2
.fire:
    jmp ui_fire
.room:
    cmp al, ' '
    je .enter
    ret
.escape:
    cmp byte [ui_face], UF_ROOM ; (not out of a room: Leave is a decision)
    je .out
    cmp byte [ui_face], UF_BROWSE
    je .hush
    jmp ui_cancel
.hush:
    jmp ui_hush

; ui_regame - the games' rings drawn again, on their ground
ui_regame:
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov ax, [ui_rgame]
    mov bx, [ui_rgame+2]
    mov cx, ax
    add cx, OS88UI_RDBOX - 1
    mov dx, [ui_rgame+6]
    call OSAPI_GFX_FILL
    mov bx, ui_rgame
    xor di, di
    call os88ui_rad
    clc
    call OSAPI_GFX_PEN
    ret

; ui_menus - the items as they should read now. Changes AX, BX, SI
ui_menus:
    mov bx, ui_i_room           ; greyed, and a byte on for the live ones
    mov word [bx], ui_mi_create
    mov word [bx+2], ui_mi_join
    mov word [bx+4], ui_mi_refresh
    mov word [bx+6], ui_mi_name
    mov word [ui_i_serv], ui_mi_connect
    mov word [ui_i_serv+2], ui_mi_local
    mov word [ui_i_serv+4], ui_mi_soff
    cmp byte [sv_takes], 0
    je .state
    mov word [ui_i_serv+4], ui_mi_son
.state:
    cmp byte [cl_state], CLS_BROWSE
    jne .out
    inc word [bx+6]             ; (a room has its own face: nothing asked now)
    inc word [ui_i_serv]
    inc word [ui_i_serv+2]
    cmp byte [wg_net], NW_BAD
    je .refresh
    cmp byte [wg_net], NW_UP
    jne .out
    inc word [bx]
    push bx
    call ui_canjoin
    pop bx
    jnz .refresh
    inc word [bx+2]
.refresh:
    inc word [bx+4]
.out:
    ret

; ui_command - menu AH's item AL
ui_command:
    call ui_place
    call ui_hush
    mov bl, ah
    xor bh, bh
    shl bl, 1
    shl bl, 1
    add bl, al
    shl bx, 1
    jmp [.does+bx]
.does:
    dw ui_docreate, ui_dojoin, wg_refresh, .name
    dw .connect, .local, wg_serve
.name:
    mov byte [ui_askaddr], 0
    jmp short .ask
.connect:
    mov byte [ui_askaddr], 1
.ask:
    cmp byte [ui_face], UF_ASK  ; (one for the other: a face of its own)
    jne .new
    mov byte [ui_face], 0xFF
.new:
    mov al, UF_ASK
    jmp ui_to
.local:
    mov byte [wg_cfgowed], 1
    xor si, si
    jmp cl_connect

; =============================================================================
; The records
; =============================================================================
    OS88UI_BTNREC ui_btrec, ui_brect, ui_blab, ui_bflg, 4, ui_place

ui_rgame:   dw 0, 0, 0, 0, ui_gnames, WG_GAMES, 0, 20, 0
ui_rseat:   dw 0, 0, 0, 0, ui_seatn, 3, 0, 12, 0
ui_seatn:   dw .two, .three, .four
.two:       db '2', 0
.three:     db '3', 0
.four:      db '4', 0

ui_lb:      dw ui_b_join, ui_b_create, ui_b_locate, ui_b_refresh
ui_lc:      dw ui_b_make, ui_b_locate, ui_b_cancel
ui_lr:      dw ui_b_ready, ui_b_leave, ui_b_back
ui_la:      dw ui_b_ok, ui_b_cancel

ui_i_room:  dw ui_mi_create, ui_mi_join, ui_mi_refresh, ui_mi_name
ui_i_serv:  dw ui_mi_connect, ui_mi_local, ui_mi_soff

; =============================================================================
; The strings
; =============================================================================
ui_b_join:    db 'Join', 0
ui_b_create:  db 'Create...', 0
ui_b_locate:  db 'Locate...', 0
ui_b_refresh: db 'Refresh', 0
ui_b_make:    db 'Create', 0
ui_b_cancel:  db 'Cancel', 0
ui_b_ready:   db 'Ready', 0
ui_b_start:   db 'Start', 0
ui_b_reopen:  db 'Reopen Room', 0
ui_b_leave:   db 'Leave', 0
ui_b_back:    db 'Back to the Room', 0
ui_b_ok:      db 'OK', 0

ui_mi_create:  db MENU_DIS, 'Create Room...', 0
ui_mi_join:    db MENU_DIS, 'Join Room', 0
ui_mi_refresh: db MENU_DIS, 'Refresh', 0
ui_mi_name:    db MENU_DIS, 'Your Name...', 0
ui_mi_connect: db MENU_DIS, 'Connect to Address...', 0
ui_mi_local:   db MENU_DIS, 'Local Network', 0
ui_mi_soff:    db 'Serve Rooms: Off', 0
ui_mi_son:     db 'Serve Rooms: On', 0

ui_gnames:  dw ui_g1, ui_g2, ui_g3, ui_g4, ui_g5
ui_g1:      db 'WireBall', 0
ui_g2:      db 'WireFleet', 0
ui_g3:      db 'WireArena', 0
ui_g4:      db 'Byteopoly', 0
ui_g5:      db 'Cuban Dominoes', 0
ui_s_unknown: db 'Unknown game', 0

ui_guest:   db 'PLAYER00', 0    ; (wg_names draws the digits)
ui_s_rooms: db 'Rooms on this network', 0
ui_s_cols:  db 'Game           Room         Players Maker', 0
ui_s_on:    db 'On ', 0
ui_s_create: db 'A new room', 0
ui_s_rname: db 'Room name', 0
ui_s_players: db 'Players', 0
ui_s_askname: db 'Your name in the rooms, up to 8 letters:', 0
ui_s_askaddr: db 'The address of a server, such as 10.7.0.1:', 0
ui_s_dash:  db ' - ', 0
ui_s_maker: db 'made it', 0
ui_s_you:   db 'you', 0
ui_s_isback: db 'is back', 0
ui_mstates: dw ui_s_empty, ui_s_here, ui_s_ready, ui_s_playing
ui_s_empty: db '(empty)', 0
ui_s_here:  db 'is here', 0
ui_s_ready: db 'is ready', 0
ui_s_playing: db 'is playing', 0
ui_s_blank: db 0

; --- the status lines: 92 characters at most, and a space by the 47th --------
ui_s_starting: db 'Starting the network...', 0
ui_s_getting: db 'Getting a network address...', 0
ui_s_noaddr: db 'No network address. See Control Panel, Ethernet.', 0
ui_s_busy:  db 'Another program is using the network.', 0
ui_s_held:  db 'The game is still using the network.', 0
ui_s_cable: db 'The parallel cable carries no datagrams. '
            db 'WireGames needs an Ethernet card.', 0
ui_drve:    dw ui_s_none, ui_s_nodisk, ui_s_nofile, ui_s_odd, ui_s_mem
            dw ui_s_card, ui_s_busy, ui_s_odd, ui_s_card
ui_s_none:  db 'This edition of os8088 has no network.', 0
ui_s_nodisk: db 'Put the system disk in and try again.', 0
ui_s_nofile: db 'The system disk has no ETHER.DRV.', 0
ui_s_mem:   db 'There is not enough memory for the network driver.', 0
ui_s_card:  db 'WireGames needs an Ethernet card.', 0
ui_s_odd:   db 'The network driver could not be started.', 0
ui_s_looking: db 'Looking for rooms. Create... makes one here.', 0
ui_s_serving: db 'This computer is serving rooms.', 0
ui_s_older: db 'A newer WireGames is on this network.', 0
ui_s_asking: db 'Asking for a seat...', 0
ui_s_armed: db 'Starting the game...', 0
ui_s_started: db 'Started. When the game closes, press Back to the Room.', 0
ui_s_nowrite: db 'This disk cannot be written. Copy WireGames to one that '
            db 'can.', 0
ui_s_patient: db 'Waiting for the others to come back.', 0
ui_s_press: db 'Press Ready when you are.', 0
ui_s_waitstart: db 'Waiting for the maker to start.', 0
ui_s_waitplay: db 'Waiting for players.', 0
ui_s_waitready: db 'Waiting for everyone to be ready.', 0
ui_s_go:    db 'Everyone is ready. Press Start.', 0
ui_s_notyours: db ' is not on your disks.', 0
ui_s_move:  db 'Move ', 0
ui_s_shorter: db ' to a shorter folder.', 0
ui_s_badaddr: db 'That is not an address. Four numbers with dots, such as '
            db '10.7.0.1.', 0
ui_s_noreply: db 'No answer.', 0
ui_s_nogame: db 'This WireGames does not know that game.', 0

ui_reasons: dw ui_s_blank, ui_r1, ui_r2, ui_r3, ui_r4, ui_r5, ui_r6, ui_r7
            dw ui_r8, ui_r9, ui_r10, ui_r11, ui_r12, ui_r13, ui_r14, ui_r15
            dw ui_r16, ui_r17
%if ($ - ui_reasons) / 2 != R_MAX + 1
  %error "ui_reasons: a line a reason"
%endif
ui_r1:      db 'That room is gone.', 0
ui_r2:      db 'That room is full.', 0
ui_r3:      db 'That room has already started.', 0
ui_r4:      db 'That room plays another version of the game.', 0
ui_r5:      db 'The server has no space for another room.', 0
ui_r6:      db 'That server takes no rooms.', 0
ui_r7:      db 'The maker left and the room closed.', 0
ui_r8:      db 'There are too few players.', 0
ui_r9:      db 'Someone is not ready.', 0
ui_r10:     db 'A computer could not write its start file.', 0
ui_r11:     db 'A computer did not answer.', 0
ui_r12:     db 'The server heard nothing from you for too long.', 0
ui_r13:     db 'The server was started again.', 0
ui_r14:     db 'The server stopped.', 0
ui_r15:     db 'The players are too far apart for this game.', 0
ui_r16:     db 'Only the maker starts the game.', 0
ui_r17:     db 'The game is not on one of the computers.', 0

ui_closing: db 'Playing closes '        ; (34 at most: os88ui_ask's)
.n:         db '0 other rooms.', 0

ui_about:   dw .a, .b, .c, .d, .e, .f, .g, 0
.a:         db 'WireGames', 0
.b:         db 'Rooms for games across a network', 0
.c:         db ' ', 0
.d:         db 'There is no encryption and nobody', 0
.e:         db 'proves who they are. Play with', 0
.f:         db 'people you know, on a network', 0
.g:         db 'you trust.', 0
