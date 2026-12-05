; =============================================================================
; os8088 - cpw_wal.inc
;
; The wide Wallpaper page (SPEC.md 136.7), assembled into CPWIDE.DRV after the
; Theme page (cpwide.inc %includes it). Prefix `cpl_`. ES = the asset claim,
; DS = KERNEL_SEG, the gfx lock held, every coordinate CONTENT-relative (the
; kit's contract, SPEC.md 135.5). Internal procs clobber what they like but
; ES, DS - and a proc that needs ES elsewhere (the wallpaper claim, a file's
; slot) puts it back before it returns.
;
; WHAT IS DRAWN. A gallery of cards (None, then each *.WAL of SYSTEM\WALLPAPR\
; - up to 7 at 616x408, 11 at 760x520), a monitor previewing the selected
; one, two lines of file information, Browse... and Apply (SPEC.md 136.7.3). A card is a 64x64
; picture, a 2px ring and an 8-character label; the picture and the monitor's
; screen are each ONE OSAPI_GFX_BLIT4 of a tile composed in a buffer, so no
; pixel is drawn under another.
;
; WHAT IS READ. One heap claim, made on the page's first paint after a panel
; open and freed when the page is left (cpl_free): an entry table, a staging
; buffer and one SLOT per file holding the WHOLE file as dskw_read_x delivered
; it (a tile is read in place, never copied). A repaint finds it and reads
; nothing. cpw_page's top and cpw_close call cpl_free. EVERY byte of the claim
; is CPW_W_WSEG:offset - a slot is an OFFSET, never the claim's segment plus
; paragraphs: on kern_mega the claim is an LDT selector and that sum is an
; unrelated one (#GP, QA-6; SPEC.md 136.7.5).
;
; THE GATE. Only CPL_OP (= CPG_WALL, 30, SPEC.md 136.4): AL = 0 query,
; AL = 1 choose (SI = cp_sbuf, a NUL name), AL = 2 none, AL = 5 Browse... Until CTRL.DRV carries
; it the gate answers CF = 1 and the page toasts "Wallpaper unavailable".
; =============================================================================

%ifdef KERN_BIG
%ifdef WAL_PAGE
section .modv

CPL_OP      equ CPG_WALL        ; SPEC.md 136.4 (cpwlay.inc)

; --- the layout, content-relative (SPEC.md 136.7.2) ---------------------------
CPL_L       equ CPW_PX + 8      ; the groups' left: 129
CPL_GY      equ 52              ; the groups' top
CPL_GW      equ 286             ; the gallery group's width
CPL_CX0     equ CPL_L + 4       ; the first card's left
CPL_CY0     equ CPL_GY + CPK_BANDH + 4  ; ...and top
CPL_PXL     equ CPL_L + CPL_GW + 8  ; the preview group's left
CPL_MW      equ 112             ; the monitor
CPL_MH      equ 106
CPL_SW      equ 48              ; the monitor's screen: 96 x 72 px = 48 bytes
CPL_SH      equ 72
CPL_UNK     equ 0FEh            ; CPL_LIVE / CPL_SEL: a wallpaper that is no card

; --- the wallpaper claim (SPEC.md 136.7.5) ------------------------------------
CPL_ESZ     equ 28              ; an entry: cw, ch, slot offset, size, name8, file13
CPL_FB      equ 308             ; dsk_find_x's 24-byte answer (after 11 entries)
CPL_STG     equ 336             ; the staging buffer, 3,456 bytes
CPL_SLOT0   equ 3792            ; the first slot (a paragraph: 237)
CPL_SLOTSZ  equ 2080            ; a slot, 130 paragraphs
CPL_SLACK   equ 512             ; the last file's mono tail
CPL_NMAX    equ 11

; --- kept bytes (CPW_W_KEEP, SPEC.md 135.5.1) ---------------------------------
CPW_W_WON   equ CPW_W_KEEP + 3  ; db 1 = a claim is held
CPW_W_WSEG  equ CPW_W_KEEP + 4  ; dw ...its segment
%if CPW_W_WSEG + 2 > CPW_W_KEEP + CPW_W_KEEPN
  %error "cpw_wal: the kept bytes outgrew CPW_W_KEEPN"
%endif

; --- the page block (CPW_W_PAGE, 80 bytes) ------------------------------------
CPL_N       equ CPW_W_PAGE + 0  ; db files in the gallery
CPL_SEL     equ CPW_W_PAGE + 1  ; db the selected card (0 None, CPL_UNK none)
CPL_LIVE    equ CPW_W_PAGE + 2  ; db the card whose wallpaper is on the desktop
CPL_ROWS    equ CPW_W_PAGE + 3  ; db card rows
CPL_GB      equ CPW_W_PAGE + 4  ; dw the groups' bottom
CPL_IT      equ CPW_W_PAGE + 6  ; dw the information group's top
CPL_BT      equ CPW_W_PAGE + 8  ; dw the buttons' top
CPL_MX      equ CPW_W_PAGE + 10 ; dw the monitor's left
CPL_MY      equ CPW_W_PAGE + 12 ; dw ...top
CPL_PX      equ CPW_W_PAGE + 14 ; dw a press: x ...
CPL_PY      equ CPW_W_PAGE + 16 ; dw ... y
CPL_CX      equ CPW_W_PAGE + 18 ; dw the card being drawn: left ...
CPL_CY      equ CPW_W_PAGE + 20 ; dw ... top
CPL_K       equ CPW_W_PAGE + 22 ; db ... its index
CPL_FULL    equ CPW_W_PAGE + 23 ; db 1 = its picture too
CPL_E       equ CPW_W_PAGE + 24 ; 28 bytes: the entry in hand (cpl_getent)
CPL_LN      equ CPW_W_PAGE + 52 ; 9 bytes: the live wallpaper's name
CPL_LV      equ CPW_W_PAGE + 61 ; db the live slot: 0 unread, 1 holds CPL_LN's
                                ; tile, 2 refused (SPEC.md 136.7.2, cpl_lv)
CPL_LS      equ CPW_W_PAGE + 62 ; dw ...its offset in the claim, fixed when the
                                ; claim is sized (a resize moves CPL_ROWS)
CPL_ERR     equ CPW_W_PAGE + 64 ; db why the gallery is empty or short, a
                                ; CPLE_* (SPEC.md 136.7.4.1); 0 = nothing
%if CPL_ERR + 1 > CPW_W_PAGE + CPW_W_PAGEN
  %error "cpw_wal: the Wallpaper page outgrew the page's working bytes"
%endif

CPLE_MEM    equ 1               ; the claim was refused
CPLE_DISK   equ 2               ; the system disk did not read
CPLE_DIR    equ 3               ; no SYSTEM\WALLPAPR
CPLE_NONE   equ 4               ; ...or nothing in it that loads

CPL_ID_APL  equ CPW_ID0 + 1     ; Apply's armed id
CPL_ID_BRW  equ CPW_ID0 + 2     ; Browse...'s

TOASTSTR cpl_t_nowal, 'Wallpaper unavailable'
TOASTSTR cpl_t_bad,   'Not a wallpaper'

; -----------------------------------------------------------------------------
; cpl_geo - the page's geometry from the content box (SPEC.md 136.7.2)
; -----------------------------------------------------------------------------
cpl_geo:
    call cpw_sty
    mov bx, ax                  ; BX = STY
    sub ax, 85
    mov [es:CPL_GB], ax
    sub ax, 72
    xor dx, dx
    mov cx, 82
    div cx
    cmp ax, 3
    jbe .r
    mov ax, 3
.r:
    mov [es:CPL_ROWS], al
    lea ax, [bx - 77]
    mov [es:CPL_IT], ax
    lea ax, [bx - 28]
    mov [es:CPL_BT], ax
    mov ax, [es:CPW_W_CW]       ; the monitor: centred in the preview group
    sub ax, CPL_PXL - 1 + 9 + CPL_MW
    shr ax, 1
    add ax, CPL_PXL
    mov [es:CPL_MX], ax
    mov ax, [es:CPL_GB]
    sub ax, CPL_GY + CPK_BANDH + CPL_MH
    shr ax, 1
    add ax, CPL_GY + CPK_BANDH
    mov [es:CPL_MY], ax
    ret


; -----------------------------------------------------------------------------
; cpw_wal_paint - the whole page (cpw_page's, while [cp_sel] is CP_IWAL)
; The frame first, then the cards: a gallery's files arrive one read at a time
; and each is drawn as it does (SPEC.md 136.7.4)
; -----------------------------------------------------------------------------
cpw_wal_paint:
    mov byte [es:CPV_LIVE], 0   ; the page block is this page's now
    mov byte [es:CPW_D_ON], 0
    call cpw_sty                ; the ground, the page area to the status rule
    mov dx, ax
    dec dx
    dec dx
    mov byte [gfx_color], CWHITE
    mov ax, CPW_PX
    mov bx, CPW_BY
    mov cx, [es:CPW_W_CW]
    dec cx
    call cpw_fill
    call cpl_geo
    mov ax, CPL_L               ; --- the three groups
    mov bx, CPL_GY
    mov cx, CPL_L + CPL_GW - 1
    mov dx, [es:CPL_GB]
    mov si, cpl_s_gal
    call cpk_group
    mov ax, CPL_PXL
    mov cx, [es:CPW_W_CW]
    sub cx, 9
    mov si, cpl_s_pre
    call cpk_group
    mov ax, CPL_L
    mov bx, [es:CPL_IT]
    mov dx, bx
    add dx, 41
    mov si, cpl_s_inf
    call cpk_group
    call cpl_monitor            ; --- the monitor's bezel
    call cpl_query
    cmp byte [es:CPW_W_WON], 0
    jne .have
    mov byte [es:CPW_W_WON], 1  ; --- a fresh entry: the live one is selected,
    mov byte [es:CPL_N], 0      ; the None card goes up at once and the files
    mov byte [es:CPL_LV], 0     ; (the live slot is read when it is wanted)
    mov byte [es:CPL_ERR], 0
    mov al, [es:CPL_LIVE]       ; are read - each drawn as it arrives
    mov [es:CPL_SEL], al
    call cpl_claim              ; (the staging buffer the cards are built in)
    xor al, al
    mov ah, 1
    call cpl_card
    call cpl_load
    jmp short .lit
.have:
    call cpl_resolve            ; --- a repaint: nothing is read
    xor cx, cx
.c:
    mov al, cl
    mov ah, 1
    push cx
    call cpl_card
    pop cx
    inc cx
    cmp cl, [es:CPL_N]
    jbe .c
.lit:
    call cpl_preview
    call cpl_info
    call cpl_bbtn
    call cpk_button             ; Browse...
    call cpl_btn
    jmp cpk_button

; -----------------------------------------------------------------------------
; cpl_query - what is on the desktop now (CPG_WALL AL = 0)
; out: [CPL_LN] its name (8 characters, space padded); [CPL_LIVE] = 0 None,
;      CPL_UNK while a wallpaper is shown and no card has matched it yet.
;      A NAME that differs from the last one asked sets [CPL_SEL] = CPL_UNK:
;      the wallpaper changed under the page (a Browse answer, an import
;      through the door, SPEC.md 136.7.3), so it selects afresh as an entry
;      does - cpl_match then puts the selection on the live card, if any
; -----------------------------------------------------------------------------
cpl_query:
    mov byte [es:CPL_LIVE], 0
    mov ah, CPL_OP
    xor al, al
    call cpw_gate
    jc .r                       ; no gate: nothing is shown
    or al, al
    jz .none
    mov di, CPL_LN
    mov cx, 8
.n:
    mov al, [si]
    or al, al
    jz .p                       ; (a NUL stands as the padding, SI stays)
    inc si
    jmp short .s
.p:
    mov al, ' '
.s:
    cmp [es:di], al
    je .k
    mov byte [es:CPL_SEL], CPL_UNK  ; another wallpaper: select afresh
    mov byte [es:CPL_LV], 0     ; ...and its tile is read again
.k:
    mov [es:di], al
    inc di
    loop .n
    mov byte [es:CPL_LIVE], CPL_UNK
.r:
    ret
.none:
    mov [es:CPL_LN], al         ; AL = 0, which no name holds: the next
    ret                         ; wallpaper is a change, whatever its name

; cpl_match - AL = card k: if the live wallpaper's name is its name, it is the
; live card (and the selected one while nothing is selected yet)
cpl_match:
    cmp byte [es:CPL_LIVE], CPL_UNK
    jne .r
    push ax
    call cpl_getent
    push ds
    push es
    pop ds
    cld
    mov si, CPL_E + 6
    mov di, CPL_LN
    mov cx, 8
    repe cmpsb
    pop ds
    pop ax
    jne .r
    mov [es:CPL_LIVE], al
    cmp byte [es:CPL_SEL], CPL_UNK
    jne .r
    mov [es:CPL_SEL], al
.r:
    ret

; cpl_resolve - a repaint: the live card among the entries already read
cpl_resolve:
    mov cl, 1
.l:
    cmp cl, [es:CPL_N]
    ja .r
    mov al, cl
    push cx
    call cpl_match
    pop cx
    inc cl
    jmp short .l
.r:
    ret

; -----------------------------------------------------------------------------
; cpl_getent - AL = card k: the entry into [CPL_E] (28 bytes). None (k = 0) is
; synthesised: cw = 0 and the name "None". Keeps every register
; -----------------------------------------------------------------------------
cpl_getent:
    push ax
    push cx
    push si
    push di
    push ds
    cld
    or al, al
    jnz .f
    xor ax, ax
    mov di, CPL_E
    mov cx, CPL_ESZ / 2
    rep stosw
    push cs
    pop ds
    mov si, cpl_s_none
    mov di, CPL_E + 6
    mov cl, 8
    rep movsb
    jmp short .o
.f:
    dec al
    mov ah, CPL_ESZ
    mul ah
    mov si, ax
    mov ds, [es:CPW_W_WSEG]
    mov di, CPL_E
    mov cx, CPL_ESZ / 2
    rep movsw
.o:
    pop ds
    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; cpl_stg - the entry in hand as a picture in the staging buffer: its colour
; tile repeated to BX bytes (2 px each) by DX rows; None (cw = 0) is the
; theme's own ground. Stride = BX
;
; A tile row is copied once (tw = cw / 2 bytes, 4..32) and the row's rest is
; that copy replicated by an overlapping `rep movsb`; the tile's rows likewise
; (min(ch, DX) of them, then the whole band replicated down) - so the cost is
; moves, never a per-pixel loop
; -----------------------------------------------------------------------------
cpl_stg:
    push ds
    push es
    mov al, [es:CPL_E]
    or al, al
    jz .gnd
    xor ah, ah
    shr ax, 1
    mov bp, ax                  ; BP = tw
    mov al, [es:CPL_E + 1]
    xor ah, ah                  ; AX = ch
    mov si, [es:CPL_E + 2]      ; the slot's offset in the claim
    add si, 20
    mov es, [es:CPW_W_WSEG]
    push es
    pop ds                      ; DS:SI = the file's tile
    mov di, CPL_STG
    cmp ax, dx
    jbe .n
    mov ax, dx
.n:
    push dx                     ; rows
    push ax                     ; rows composed
    mov dx, ax
.r:
    mov cx, bp
    rep movsb                   ; the tile row
    mov ax, bx
    sub ax, bp
    jz .nx
    push si
    push ds
    push es
    pop ds
    mov si, di
    sub si, bp
    mov cx, ax
    rep movsb                   ; ...repeated to the row's width
    pop ds
    pop si
.nx:
    dec dx
    jnz .r
    pop ax                      ; rows composed
    pop dx
    sub dx, ax                  ; rows still owed
    jz .o
    push ax
    mov ax, dx
    mul bx
    mov cx, ax                  ; ...the band replicated down: DI is right
    push es
    pop ds
    mov si, CPL_STG
    rep movsb
    pop ax
    jmp short .o
.gnd:
    mov al, [thm_kind]          ; the theme's desktop colour (Color and Windows
    cmp al, THM_COLOR           ; wear the live Color row)
    jbe .k
    mov al, THM_COLOR
.k:
    mov ah, THM_ROW_BYTES
    mul ah
    add ax, thm_tab
    mov si, ax
    mov al, [si + 5]
    mov es, [es:CPW_W_WSEG]
    mov di, CPL_STG
    mov ah, 0                   ; AH = the row-to-row toggle
    cmp al, THM_DITHER
    jne .sol
    mov al, 0x0F                ; the dither: a black/white checker
    mov ah, 0xFF
    jmp short .g
.sol:
    mov ah, al
    mov cl, 4
    shl al, cl
    or al, ah
    mov ah, 0
.g:
    mov cx, bx
    rep stosb
    xor al, ah
    dec dx
    jnz .g
.o:
    pop es
    pop ds
    ret

; cpl_put - the staging buffer to the screen: AX/BX = x/y (content-relative),
; CX/DX = width/height in pixels, BP = its stride in bytes
cpl_put:
    add ax, [es:CPW_W_OX]
    add bx, [es:CPW_W_OY]
    push es
    mov es, [es:CPW_W_WSEG]
    mov si, CPL_STG
    call KERNEL_SEG:api_gfx_blit4
    pop es
    ret

; -----------------------------------------------------------------------------
; cpl_card - one card
; in:  AL = k (0 None, 1.. a file), AH = 1 its picture too (a full paint),
;      0 the ring and the label alone (a selection moved)
; -----------------------------------------------------------------------------
cpl_card:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov [es:CPL_K], al
    mov [es:CPL_FULL], ah
    call cpl_getent
    mov bl, [es:CPL_K]
    mov al, bl
    and al, 3
    mov ah, 70
    mul ah
    add ax, CPL_CX0
    mov [es:CPL_CX], ax
    mov al, bl
    shr al, 1
    shr al, 1
    mov ah, 82
    mul ah
    add ax, CPL_CY0
    mov [es:CPL_CY], ax
    cmp byte [es:CPL_FULL], 0
    je .ring
    cmp word [es:CPW_W_WSEG], 0 ; no claim, no pictures
    je .ring
    mov bx, 32                  ; the picture, one blit
    mov dx, 64
    call cpl_stg
    mov ax, [es:CPL_CX]
    add ax, 2
    mov bx, [es:CPL_CY]
    add bx, 2
    mov cx, 64
    mov dx, 64
    mov bp, 32
    call cpl_put
.ring:
    call cpl_ring
    call cpl_label
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cpl_frame - a frame of thickness SI inside AX/BX/CX/DX, in the pen: four
; fills that do not overlap. Keeps AX, BX, CX, DX
cpl_frame:
    push dx
    mov dx, bx
    add dx, si
    dec dx
    call cpw_fill               ; top
    pop dx
    push bx
    mov bx, dx
    sub bx, si
    inc bx
    call cpw_fill               ; bottom
    pop bx
    push bx
    push dx
    add bx, si
    sub dx, si
    push cx
    mov cx, ax
    add cx, si
    dec cx
    call cpw_fill               ; left
    pop cx
    push ax
    mov ax, cx
    sub ax, si
    inc ax
    call cpw_fill               ; right
    pop ax
    pop dx
    pop bx
    ret

; cpl_ring - the card's ring: 2px blue when selected, 2px black when it is the
; live one, else 1px black over 1px white
cpl_ring:
    mov ax, [es:CPL_CX]
    mov bx, [es:CPL_CY]
    mov cx, ax                  ; AX/BX/CX/DX = left, top, right, bottom
    add cx, 67
    lea dx, [bx + 79]
    mov si, 2
    push ax
    mov al, [es:CPL_K]
    cmp al, [es:CPL_SEL]
    jne .nsel
    pop ax
    mov byte [gfx_color], CBLUE
    jmp cpl_frame
.nsel:
    cmp al, [es:CPL_LIVE]
    jne .plain
    pop ax
    mov byte [gfx_color], CBLACK
    jmp cpl_frame
.plain:
    pop ax
    mov byte [gfx_color], CBLACK
    dec si
    call cpl_frame
    mov byte [gfx_color], CWHITE
    inc ax
    inc bx
    dec cx
    dec dx
    jmp cpl_frame

; cpl_label - the name centred in 8 cells under the picture, the 2 rows of
; pad above and below it, on blue when selected (one run and two fills)
cpl_label:
    mov bx, 8
.t:
    cmp byte [es:CPL_E + 5 + bx], ' '
    jne .tl
    dec bx
    jnz .t
.tl:                            ; BX = the trimmed length
    mov di, CPW_W_STR
    mov ax, 8
    sub ax, bx
    shr ax, 1
    mov cx, ax
    mov al, ' '
    rep stosb
    mov cx, bx
    mov si, CPL_E + 6
.cp:
    jcxz .tail
    mov al, [es:si]
    stosb
    inc si
    dec cx
    jmp short .cp
.tail:
    mov cx, di
    sub cx, CPW_W_STR
    neg cx
    add cx, 8
    mov al, ' '
    rep stosb
    mov byte [es:di], 0
    mov bp, (CWHITE << 8) | CBLACK
    mov al, [es:CPL_K]
    cmp al, [es:CPL_SEL]
    jne .u
    mov bp, (CBLUE << 8) | CWHITE
.u:
    mov ax, bp
    mov [gfx_color], ah
    mov ax, [es:CPL_CX]
    add ax, 2
    mov bx, [es:CPL_CY]
    add bx, 66
    mov cx, ax
    add cx, 63
    lea dx, [bx + 1]
    call cpw_fill
    add bx, 10
    add dx, 10
    call cpw_fill
    mov cx, ax
    mov dx, [es:CPL_CY]
    add dx, 68
    mov si, CPW_W_STR
    mov ax, bp
    mov bl, 2
    jmp cpw_run

; -----------------------------------------------------------------------------
; cpl_monitor - the preview's bezel, neck and base (11 fills); the screen
; between is cpl_preview's one blit
; -----------------------------------------------------------------------------
cpl_monitor:
    mov di, [es:CPL_MX]
    mov bp, [es:CPL_MY]
    mov si, cpl_mtab
.l:
    mov al, [cs:si]
    cmp al, 0xFF
    je .r
    mov [gfx_color], al
    mov al, [cs:si + 1]
    xor ah, ah
    add ax, di
    mov bl, [cs:si + 2]
    xor bh, bh
    add bx, bp
    mov cl, [cs:si + 3]
    xor ch, ch
    add cx, di
    mov dl, [cs:si + 4]
    xor dh, dh
    add dx, bp
    call cpw_fill
    add si, 5
    jmp short .l
.r:
    ret

; cpl_preview - the monitor's screen: the selected tile 1:1, a miniature menu
; bar and window composed into the same buffer, ONE blit. No card selected
; (CPL_UNK: the live wallpaper is none of them) is the LIVE tile (cpl_lv), and
; None's ground only when that cannot be read
cpl_preview:
    cmp word [es:CPW_W_WSEG], 0
    je .z
    mov al, [es:CPL_SEL]
    cmp al, CPL_UNK
    jne .g
    call cpl_lv
    jnc .e
    xor al, al
.g:
    call cpl_getent
.e:
    mov bx, CPL_SW
    mov dx, CPL_SH
    call cpl_stg
    push es                     ; the window's rects into the staging bytes
    mov es, [es:CPW_W_WSEG]
    mov si, cpl_wtab
.l:
    cmp byte [cs:si], 0xFF
    je .d
    mov bl, [cs:si]             ; BL = the row
.y:
    mov al, bl
    mov ah, CPL_SW
    mul ah
    add ax, CPL_STG
    mov cl, [cs:si + 2]
    xor ch, ch
    add ax, cx
    mov di, ax
    mov cl, [cs:si + 3]
    sub cl, [cs:si + 2]
    inc cl
    mov al, [cs:si + 4]
    cld
    rep stosb
    inc bl
    cmp bl, [cs:si + 1]
    jbe .y
    add si, 5
    jmp short .l
.d:
    pop es
    mov ax, [es:CPL_MX]
    add ax, 8
    mov bx, [es:CPL_MY]
    add bx, 8
    mov cx, CPL_SW * 2
    mov dx, CPL_SH
    mov bp, CPL_SW
    jmp cpl_put
.z:
    ret

; cpl_lv - the live wallpaper as the entry in hand, for a preview of no card:
; [CPL_E] = its cw, ch and the LIVE SLOT's offset, CF = 0; CF = 1 it cannot be
; read. The slot is the claim's last (cpl_claim takes one past the gallery's)
; and holds SYSTEM\APPDATA\DESKWALL.WAL (SPEC.md 136.4), read ONCE per name
; that cpl_query sees (CPL_LV), so a repaint reads nothing
cpl_lv:
    mov bx, [es:CPL_LS]         ; BX = the slot's offset
    cmp byte [es:CPL_LV], 0
    jne .have
    mov byte [es:CPL_LV], 2     ; refused, unless the read below lands
    push bx
    CPWC drv_vol_bank
    CPWC drv_mounted
    jc .back
    mov si, cpl_s_sys
    call cpl_cd
    jc .back
    mov si, cpl_s_app
    call cpl_cd
    jc .back
    mov si, cpl_s_dw
    call cpw_stage              ; SI = cp_sbuf
    pop bx
    push bx
    mov es, [es:CPW_W_WSEG]     ; ES:BX = the slot, an OFFSET (QA-6)
    mov cx, CPL_SLOTSZ + CPL_SLACK
    xor dx, dx
    CPWC dskw_read_x            ; AX = the bytes
    jc .back
    call cpl_chkp               ; the active copy is padded to WL_FMAX
    jc .back
    mov es, [cs:cpw_dseg]
    mov byte [es:CPL_LV], 1
.back:
    CPWC drv_vol_back
    mov es, [cs:cpw_dseg]
    pop bx
.have:
    cmp byte [es:CPL_LV], 1
    jne .no
    mov [es:CPL_E + 2], bx
    push ds
    mov ds, [es:CPW_W_WSEG]
    mov ax, [bx + 6]            ; cw, ch
    pop ds
    mov [es:CPL_E], ax
    clc
    ret
.no:
    stc
    ret

; -----------------------------------------------------------------------------
; cpl_info - the file information's two lines
; -----------------------------------------------------------------------------
cpl_info:
    mov di, CPW_W_STR
    mov al, [es:CPL_SEL]
    cmp byte [es:CPL_ERR], 0    ; why there are no cards (136.7.4.1), while
    je .sel                     ; no file's card is the selection
    or al, al
    jz .why
    cmp al, CPL_UNK
    je .why
.sel:
    cmp al, CPL_UNK
    je .unk
    call cpl_getent
    cmp byte [es:CPL_E], 0
    je .none
    mov si, CPL_E + 14          ; BRICKS.WAL - 64 x 64, 16 colours,
.f:
    mov al, [es:si]
    or al, al
    jz .fd
    stosb
    inc si
    jmp short .f
.fd:
    mov si, cpl_s_d1
    call cpw_strcat
    xor ah, ah
    mov al, [es:CPL_E]
    call cpw_utoa
    mov si, cpl_s_x
    call cpw_strcat
    xor ah, ah
    mov al, [es:CPL_E + 1]
    call cpw_utoa
    mov si, cpl_s_c16
    call cpw_strcat
    xor dx, dx
    call cpl_line
    mov di, CPW_W_STR           ; mono version included - 2.5K
    mov si, cpl_s_mono
    call cpw_strcat
    mov ax, [es:CPL_E + 4]
    mov cx, 10
    mul cx
    add ax, 512
    mov cl, 10
    shr ax, cl                  ; tenths of a K, rounded
    xor dx, dx
    mov cx, 10
    div cx
    mov bx, dx
    call cpw_utoa
    mov byte [es:di], '.'
    inc di
    mov al, bl
    add al, '0'
    mov [es:di], al
    inc di
    mov byte [es:di], 'K'
    inc di
    mov dx, 12
    jmp short cpl_line
.none:
    mov si, cpl_s_n1
    call cpw_strcat
    xor dx, dx
    call cpl_line
    mov di, CPW_W_STR
    mov si, cpl_s_n2
    jmp short .l2
.why:
    mov bl, [es:CPL_ERR]
    xor bh, bh
    shl bx, 1
    mov si, [cs:cpl_etab + bx - 2]
    call cpw_strcat
    xor dx, dx
    call cpl_line
    mov di, CPW_W_STR
    mov si, cpl_s_x + 3         ; the second line blank (a NUL)
    jmp short .l2
.unk:
    mov si, CPL_LN              ; a wallpaper that is no card
    mov cx, 8
.u:
    mov al, [es:si]
    stosb
    inc si
    loop .u
    mov si, cpl_s_u1
    call cpw_strcat
    xor dx, dx
    call cpl_line
    mov di, CPW_W_STR
    mov si, cpl_s_u2
.l2:
    call cpw_strcat
    mov dx, 12
; cpl_line - the line at ES:CPW_W_STR (DI at its NUL) padded to 56 cells, drawn
; at DX under the group's band: one opaque run
cpl_line:
    mov cx, CPW_W_STR + 56
    sub cx, di
    jbe .d
    mov al, ' '
    rep stosb
.d:
    mov byte [es:di], 0
    add dx, [es:CPL_IT]
    add dx, 16
    mov cx, CPL_L + 8
    mov si, CPW_W_STR
    mov ax, (CWHITE << 8) | CBLACK
    mov bl, 2
    jmp cpw_run

; -----------------------------------------------------------------------------
; cpl_btn - Apply: AX/BX/CX/DX = its rect, SI = the label, DI = its look
; (greyed when there is nothing to commit). Browse... is cpl_bbtn
; -----------------------------------------------------------------------------
cpl_btn:
    mov bx, [es:CPL_BT]
    mov dx, bx
    add dx, 17
    mov cx, [es:CPW_W_CW]
    sub cx, 9
    mov ax, cx
    sub ax, 79
    mov si, cpl_s_apl
    mov di, OS88UI_DIS
    push ax
    mov al, [es:CPL_SEL]
    cmp al, CPL_UNK
    je .r
    cmp al, [es:CPL_LIVE]
    je .r
    mov di, OS88UI_DEF
.r:
    pop ax
    ret

; cpl_bbtn - Browse...: the same out registers as cpl_btn; always enabled
cpl_bbtn:
    mov bx, [es:CPL_BT]
    mov dx, bx
    add dx, 17
    mov cx, [es:CPW_W_CW]
    sub cx, 9
    mov ax, cx
    sub ax, 163
    sub cx, 84
    mov si, cpl_s_brw
    xor di, di
    ret

; cpl_hit - is the press ([CPL_PX/PY]) inside AX/BX/CX/DX? CF = 0 inside
cpl_hit:
    cmp [es:CPL_PX], ax
    jl .n
    cmp [es:CPL_PY], bx
    jl .n
    cmp [es:CPL_PX], cx
    jg .n
    cmp [es:CPL_PY], dx
    jg .n
    clc
    ret
.n:
    stc
    ret

; -----------------------------------------------------------------------------
; cpw_wal_click - a press on the page (AX/BX = the point, content-relative)
; A card SELECTS on the press; a button is armed, drawn pressed, and fires on
; the release (cpw_wal_up)
; -----------------------------------------------------------------------------
cpw_wal_click:
    mov [es:CPL_PX], ax
    mov [es:CPL_PY], bx
    call cpl_geo
    call cpl_bbtn               ; --- Browse...
    call cpl_hit
    jc .na
    mov di, OS88UI_DOWN
    call cpk_button
    mov byte [es:CPW_W_LIT], 1
    mov ax, CPL_ID_BRW
    CPWC os88ui_arm
    ret
.na:
    call cpl_btn                ; --- Apply
    test di, OS88UI_DIS
    jnz .nb
    call cpl_hit
    jc .nb
    mov di, OS88UI_DOWN
    call cpk_button
    mov byte [es:CPW_W_LIT], 1
    mov ax, CPL_ID_APL
    CPWC os88ui_arm
    ret
.nb:
    mov ax, [es:CPL_PX]         ; --- a card
    sub ax, CPL_CX0
    jl .r
    xor dx, dx
    mov cx, 70
    div cx
    cmp ax, 4
    jae .r
    cmp dx, 68
    jae .r
    mov si, ax
    mov ax, [es:CPL_PY]
    sub ax, CPL_CY0
    jl .r
    xor dx, dx
    mov cx, 82
    div cx
    mov bl, [es:CPL_ROWS]
    xor bh, bh
    cmp ax, bx
    jae .r
    cmp dx, 80
    jae .r
    shl ax, 1
    shl ax, 1
    add ax, si
    cmp al, [es:CPL_N]
    ja .r
    jmp cpl_select
.r:
    ret
; cpl_select - card AL becomes the selection: the ring moves, the preview, the
; information and Apply's look follow (SPEC.md 136.7.3)
cpl_select:
    mov bl, [es:CPL_SEL]
    cmp al, bl
    je .r
    mov [es:CPL_SEL], al
    push ax
    mov al, bl
    cmp al, CPL_UNK
    je .n
    xor ah, ah
    call cpl_card               ; the card losing the ring
.n:
    pop ax
    xor ah, ah
    call cpl_card               ; ...and the one gaining it
    call cpl_preview
    call cpl_info
    call cpl_btn
    jmp cpk_button
.r:
    ret

; -----------------------------------------------------------------------------
; cpw_wal_drag - the pointer moved with Browse... or Apply pressed: drawn down
; over it, up off it (SPEC.md 13.8.2), only on a change (cpw_lit)
; in:  AX = what was armed, CX/DX = the point, content-relative
; -----------------------------------------------------------------------------
cpw_wal_drag:
    mov di, cpl_bbtn
    cmp ax, CPL_ID_BRW
    je .g
    mov di, cpl_btn
    cmp ax, CPL_ID_APL
    jne .r
.g:
    mov [es:CPL_PX], cx
    mov [es:CPL_PY], dx
    call cpl_geo
    call di                     ; AX..DX = its rect, SI/DI = its look
    push ax
    call cpl_hit
    mov al, 0
    jc .l
    inc ax
.l:
    call cpw_lit
    jz .z                       ; the glass already shows it
    test al, al
    pop ax
    jz .d
    mov di, OS88UI_DOWN
.d:
    jmp cpk_button
.z:
    pop ax
.r:
    ret

; -----------------------------------------------------------------------------
; cpw_wal_up - the release of a wide control on this page
; in:  AX = what was armed, CX/DX = the SCREEN point
; -----------------------------------------------------------------------------
cpw_wal_up:
    mov di, cpl_bbtn
    cmp ax, CPL_ID_BRW
    je .g
    mov di, cpl_btn
    cmp ax, CPL_ID_APL
    jne .r
.g:
    call cpw_org
    sub cx, [es:CPW_W_OX]
    sub dx, [es:CPW_W_OY]
    mov [es:CPL_PX], cx
    mov [es:CPL_PY], dx
    call cpl_geo
    push di
    call di
    push ax
    push bx
    push cx
    push dx
    call cpk_button             ; the press drew it down: up again, always
    pop dx
    pop cx
    pop bx
    pop ax
    call cpl_hit
    pop di
    jc .r                       ; slid off: nothing
    cmp di, cpl_bbtn
    je cpl_browse
    jmp cpl_apply
.r:
    ret
; cpl_browse - the gate's BROWSE (CPG_WALL AL = 5, SPEC.md 136.12): the dialog
; and its answer are CTRL.DRV's, and the answer applies at once (Q5)
cpl_browse:
    mov ah, CPL_OP
    mov al, 5
    call cpw_gate
    jnc .r
    mov si, cpl_t_nowal
    jmp cpl_toast
.r:
    ret
; cpl_apply - the selection through the gate: a bare 8.3 name (a built-in, in
; SYSTEM\WALLPAPR\) staged in cp_sbuf, or None
cpl_apply:
    mov al, [es:CPL_SEL]
    or al, al
    jz .none
    cmp al, CPL_UNK
    je .r
    call cpl_getent
    mov di, cp_sbuf
    mov si, CPL_E + 14
.c:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    or al, al
    jnz .c
    mov ah, CPL_OP
    mov al, 1
    mov si, cp_sbuf
    jmp short .go
.none:
    mov ah, CPL_OP
    mov al, 2
.go:
    call cpw_gate
    jnc .r
    mov si, cpl_t_nowal         ; a refusal: the page is as it was
    cmp al, 3                   ; WLR_BAD (D2)
    jne .t
    mov si, cpl_t_bad
.t:
    jmp short cpl_toast
.r:
    ret
; cpl_toast - SI = an image string, put on the bar
cpl_toast:
    push es
    push cx
    PUSH_CSDATA
    pop es
    xor cx, cx
    KDOOR toast_show
    pop cx
    pop es
    ret

; -----------------------------------------------------------------------------
; cpl_load - the gallery's files: claim, walk SYSTEM\WALLPAPR\, read each
; straight into its own slot, keep the valid ones, draw each card as it lands
; in:  ES = the asset claim; [CPL_ROWS] set. out: ES = the asset claim
; A refusal anywhere ends the walk with what was taken (a gallery of None
; alone when the claim is refused) - the page stays usable
; -----------------------------------------------------------------------------
cpl_claim:
    mov al, [es:CPL_ROWS]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    dec ax                      ; the files that fit
    mov cx, CPL_SLOTSZ
    mul cx
    add ax, CPL_SLOT0
    mov [es:CPL_LS], ax         ; ...and the live slot past them (cpl_lv)
    add ax, CPL_SLOTSZ + CPL_SLACK
    CPWC mem_bytes_gp_x         ; AX = paragraphs
    mov bx, MEM_K_MOD
    CPWC mem_claimp_hi_x        ; DX = the claim, top-down
    mov es, [cs:cpw_dseg]
    jc .no
    mov [es:CPW_W_WSEG], dx
    ret
.no:
    mov byte [es:CPL_ERR], CPLE_MEM
    ret

cpl_load:
    cmp word [es:CPW_W_WSEG], 0
    je .r
    CPWC drv_vol_bank
    CPWC drv_mounted
    jc .disk
    mov si, cpl_s_sys
    call cpl_cd
    jc .nodir
    mov si, cpl_s_dir
    call cpl_cd
    jc .nodir
    xor ax, ax
    push ax                     ; the walk's token (SPEC.md 19.7.1.1)
.next:
    mov es, [cs:cpw_dseg]
    mov al, [es:CPL_ROWS]
    shl al, 1
    shl al, 1
    dec al
    cmp [es:CPL_N], al
    jae .done
    mov es, [es:CPW_W_WSEG]
    mov di, CPL_FB
    pop cx
    mov ax, 0x0100
    call COLD_SEG:dsk_find_x
    push cx
    jc .end
    test byte [es:di + 13], 0x10
    jnz .next
    mov si, di
.dot:
    mov al, [es:si]
    or al, al
    jz .next
    inc si
    cmp al, '.'
    jne .dot
    cmp word [es:si], 'WA'      ; ...WAL
    jne .next
    cmp word [es:si + 2], 'L'
    jne .next
    cmp word [es:di + 20], 0
    jne .next
    mov ax, [es:di + 18]        ; the size it BECOMES (136.2: 28 .. 2,580)
    cmp ax, 28
    jb .next
    cmp ax, 2580
    ja .next
    push ax
    mov si, di
    mov bx, cp_sbuf             ; its name, staged for the read
.sn:
    mov al, [es:si]
    mov [bx], al
    inc si
    inc bx
    or al, al
    jnz .sn
    mov es, [cs:cpw_dseg]       ; the slot: claim:3792 + 2080 n - an OFFSET,
    mov al, [es:CPL_N]          ; never paragraphs added to the claim (on
    xor ah, ah                  ; kern_mega that is a selector, QA-6)
    mov cx, CPL_SLOTSZ
    mul cx
    add ax, CPL_SLOT0
    mov bx, ax                  ; ES:BX = the slot
    mov es, [es:CPW_W_WSEG]
    mov cx, CPL_SLOTSZ + CPL_SLACK
    xor dx, dx
    mov si, cp_sbuf
    CPWC dskw_read_x            ; AX = the bytes
    pop cx                      ; ...which must be what the directory said
    jc .next
    cmp ax, cx
    jne .next
    call cpl_chk                ; ES:BX = the file
    jc .next
    call cpl_take
    mov es, [cs:cpw_dseg]
    mov al, [es:CPL_N]          ; k = the card just made
    call cpl_match
    mov ah, 1
    call cpl_card
    jmp .next
.end:                           ; the walk's CF: the end, or a read that failed
    cmp al, FERR_NOENT
    je .done
    mov es, [cs:cpw_dseg]
    mov byte [es:CPL_ERR], CPLE_DISK
.done:
    pop ax
    mov es, [cs:cpw_dseg]
    cmp byte [es:CPL_N], 0
    jne .back
    cmp byte [es:CPL_ERR], 0
    jne .back
    mov byte [es:CPL_ERR], CPLE_NONE
    jmp short .back
.nodir:                         ; AL = cpl_cd's reason
    mov es, [cs:cpw_dseg]
    mov byte [es:CPL_ERR], CPLE_DIR
    cmp al, FERR_NOENT
    je .back
.disk:
    mov es, [cs:cpw_dseg]
    mov byte [es:CPL_ERR], CPLE_DISK
.back:
    CPWC drv_vol_back
    mov es, [cs:cpw_dseg]
.r:
    ret

; cpl_cd - stand in the folder SI (an image string) of the current directory:
; stage, stat (a FOLDER), go (stm_gohome's step). out CF = 1 not there
cpl_cd:
    call cpw_stage
    CPWC dskw_stat_x            ; AL = attribute, BX = first cluster
    jc .r
    test al, 0x10
    jz .no
%ifdef OS88_FAT32
    mov ax, bx                  ; BX:[dsk_ch] - a folder at k x 10000h is not
    CLU_TAX                     ; cluster 0 (19.12.3)
    jz .no
%else
    or bx, bx
    jz .no
%endif
    mov al, [dsk_bootvol]
    CPWC dsk_goto
.r:
    ret
.no:
    mov al, FERR_NOENT          ; not a folder is as good as absent
    stc
    ret

; cpl_chk - ES:BX = a file of AX bytes: CF = 0 when it is a SPEC.md 136.2
; file exactly (magic, version 1, flags 0, widths 8..64 a power of two,
; heights 1..64, and the length the header adds up to). Keeps BX.
; cpl_chkp: the same, but a file LONGER than its header's sum is taken - the
; active copy, which wl_save pads to WL_FMAX (SPEC.md 136.4.1)
cpl_chkp:
    mov di, 1
    jmp short cpl_chk.go
cpl_chk:
    xor di, di
.go:
    mov dx, ax
    cmp word [es:bx], 'WA'
    jne .bad
    cmp word [es:bx + 2], 'LP'
    jne .bad
    cmp word [es:bx + 4], 1
    jne .bad
    mov al, [es:bx + 6]
    call .w
    jc .r
    mov al, [es:bx + 8]
    call .w
    jc .r
    mov al, [es:bx + 7]
    call .h
    jc .r
    mov al, [es:bx + 9]
    call .h
    jc .r
    mov al, [es:bx + 7]
    mul byte [es:bx + 6]
    shr ax, 1
    add ax, 20
    mov si, ax
    mov al, [es:bx + 9]
    mul byte [es:bx + 8]
    mov cl, 3
    shr ax, cl
    add ax, si
    cmp dx, ax
    jb .bad                     ; shorter than its header: never
    je .r
    or di, di                   ; longer: only the padded active copy
    jnz .r
.bad:
    stc
.r:
    ret
.w:
    cmp al, 8
    jb .e
    cmp al, 64
    ja .e
    mov ah, al
    dec ah
    test al, ah
    jnz .e
    clc
    ret
.h:
    dec al
    cmp al, 63
    ja .e
    clc
    ret
.e:
    stc
    ret

; cpl_take - ES:BX = the slot (a valid file of AX bytes), cp_sbuf its staged
; name: entry [CPL_N] of the claim, and [CPL_N] + 1
cpl_take:
    mov dx, bx                  ; DX = the slot's offset
    mov bx, ax                  ; BX = the file's size
    mov es, [cs:cpw_dseg]
    mov al, [es:CPL_N]
    mov ah, CPL_ESZ
    mul ah
    mov di, ax
    inc byte [es:CPL_N]
    mov es, [es:CPW_W_WSEG]
    cld
    push di
    add di, 14
    mov si, cp_sbuf
    mov cx, 13
    rep movsb                   ; the 8.3 name
    pop di
    push ds
    push es
    pop ds                      ; DS = the claim
    mov si, dx
    mov ax, [si + 6]            ; cw, ch
    stosw
    mov ax, dx                  ; the slot's offset
    stosw
    mov ax, bx                  ; the file's size
    stosw
    add si, 10                  ; the display name: printable ASCII or '.'
    mov cx, 8
.nm:
    mov al, [si]                ; (DS is the claim's: not lodsb, os88ovlchk)
    inc si
    cmp al, 0x20
    jb .b
    cmp al, 0x7E
    jbe .k
.b:
    mov al, '.'
.k:
    stosb
    loop .nm
    pop ds
    ret

; -----------------------------------------------------------------------------
; cpl_free - the claim goes back (leaving the page, closing the panel)
; -----------------------------------------------------------------------------
cpl_free:
    cmp byte [es:CPW_W_WON], 0
    je .r
    mov byte [es:CPW_W_WON], 0
    mov dx, [es:CPW_W_WSEG]
    mov word [es:CPW_W_WSEG], 0
    or dx, dx
    jz .r
    mov bx, MEM_K_MOD
    CPWC mem_free_x
    mov es, [cs:cpw_dseg]
.r:
    ret

; --- the tables ----------------------------------------------------------------
; the monitor, relative to its top left: colour, x1, y1, x2, y2
cpl_mtab:
    db CBLACK, 0, 0, 111, 0         ; the outline
    db CBLACK, 0, 91, 111, 91
    db CBLACK, 0, 1, 0, 90
    db CBLACK, 111, 1, 111, 90
    db CLGRAY, 1, 1, 110, 7         ; the bezel round the 96x72 screen
    db CLGRAY, 1, 80, 110, 90
    db CLGRAY, 1, 8, 7, 79
    db CLGRAY, 104, 8, 110, 79
    db CDGRAY, 48, 92, 63, 99       ; the neck
    db CLGRAY, 32, 100, 79, 104     ; the base
    db CBLACK, 32, 105, 79, 105
    db 0xFF
; the screen's menu bar and window, in the staging bytes: first row, last row,
; first byte, last byte, the two pixels' byte (0 black, FFh white)
cpl_wtab:
    db 0, 4, 0, 47, 0xFF            ; the menu bar and its rule
    db 5, 5, 0, 47, 0x00
    db 18, 53, 12, 35, 0xFF         ; the window
    db 18, 18, 12, 35, 0x00
    db 22, 22, 12, 35, 0x00
    db 53, 53, 12, 35, 0x00
    db 18, 53, 12, 12, 0x00
    db 18, 53, 35, 35, 0x00
    db 0xFF

; why the gallery has no cards: the information line of each CPLE_*, in its
; order. Said as information: an empty folder is the user's own business
cpl_etab:   dw cpl_e_mem, cpl_e_dsk, cpl_e_dir, cpl_e_non
cpl_e_mem:  db 'Not enough memory to list them. Close an app.', 0
cpl_e_dsk:  db 'Cannot read the system disk.', 0
cpl_e_dir:  db 'No SYSTEM\WALLPAPR folder on the boot disk.', 0
cpl_e_non:  db 'No wallpapers found in SYSTEM\WALLPAPR.', 0

cpl_s_gal:  db 'Gallery', 0
cpl_s_pre:  db 'Preview', 0
cpl_s_inf:  db 'File information', 0
cpl_s_apl   equ cpv_s_apply     ; the Display page's 'Apply': one copy in
                                ; CPWIDE.DRV, which sits at MOD_MAX_KB
cpl_s_brw:  db 'Browse...', 0
cpl_s_sys:  db 'SYSTEM', 0
cpl_s_dir:  db 'WALLPAPR', 0
cpl_s_app:  db 'APPDATA', 0
cpl_s_dw:   db 'DESKWALL.WAL', 0
cpl_s_none: db 'None    '
cpl_s_d1:   db ' - ', 0
cpl_s_x:    db ' x ', 0
cpl_s_c16:  db ', 16 colours,', 0
cpl_s_mono: db 'mono version included - ', 0
cpl_s_n1:   db 'None - no picture', 0
cpl_s_n2:   db "The desktop keeps its theme's ground.", 0
cpl_s_u1:   db ' - not in the gallery', 0
cpl_s_u2:   db 'Choose a card, then Apply, to replace it.', 0
%endif
%endif
