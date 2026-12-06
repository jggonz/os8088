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
CPL_GW      equ 294             ; the gallery group's width
CPL_CX0     equ CPL_L + 5       ; the first card's left
CPL_CP      equ 72              ; ...and the cards' pitch: a picture and its
                                ; label's run (CX + 2) on a byte, every column
%if (CPL_CX0 + 2) % 8 || CPL_CP % 8
  %error "cpw_wal: a card's label run is off a byte"
%endif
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
CPL_N       equ CPW_W_PAGE + 0  ; db files in the gallery          } one word:
CPL_SEL     equ CPW_W_PAGE + 1  ; db the selected card (0 None,    } an entry
                                ;    CPL_UNK none)                 } sets both
CPL_LIVE    equ CPW_W_PAGE + 2  ; db the card whose wallpaper is on the desktop
CPL_ROWS    equ CPW_W_PAGE + 3  ; db card rows
CPL_CX      equ CPW_W_PAGE + 4  ; dw the card being drawn: left (top: CPL_CY)
CPL_GB      equ CPW_W_PAGE + 6  ; dw the groups' bottom              } cpl_geo
CPL_IT      equ CPW_W_PAGE + 8  ; dw the information group's top     } lays
CPL_BT      equ CPW_W_PAGE + 10 ; dw the buttons' top                } these
CPL_MX      equ CPW_W_PAGE + 12 ; dw the monitor's left: CPT_X0 ...  } out in
CPL_MY      equ CPW_W_PAGE + 14 ; dw ...top: CPT_Y0 (cpt_elems')     } order
CPL_CY      equ CPW_W_PAGE + 16 ; dw the card being drawn: top
CPL_K       equ CPW_W_PAGE + 18 ; db ... its index                   } one
CPL_FULL    equ CPW_W_PAGE + 19 ; db 1 = its picture too             } word
CPL_PX      equ CPW_W_PAGE + 20 ; dw a press: x ... (CPT_PX: cpt_hit's,
CPL_PY      equ CPW_W_PAGE + 22 ; dw ... y           cpt_press's)
CPL_E       equ CPW_W_PAGE + 24 ; 28 bytes: the entry in hand (cpl_getent)
CPL_LN      equ CPW_W_PAGE + 52 ; 9 bytes: the live wallpaper's name
CPL_LV      equ CPW_W_PAGE + 61 ; db the live slot: 0 unread, 1 holds CPL_LN's
                                ; tile, 2 refused (SPEC.md 136.7.2, cpl_lv)
CPL_ERR     equ CPW_W_PAGE + 62 ; db why the gallery is empty or short, a
                                ; CPLE_* (SPEC.md 136.7.4.1); 0 = nothing
CPL_LS      equ CPW_W_PAGE + 63 ; dw the live slot's offset in the claim, fixed
                                ; when the claim is sized (a resize moves
                                ; CPL_ROWS)
%if CPL_LS + 2 > CPW_W_PAGE + CPW_W_PAGEN
  %error "cpw_wal: the Wallpaper page outgrew the page's working bytes"
%endif
%if CPL_SEL != CPL_N + 1 || CPL_ERR != CPL_LV + 1 || CPL_FULL != CPL_K + 1
  %error "cpw_wal: an entry and cpl_card store these pairs as words"
%endif
%if CPL_IT != CPL_GB + 2 || CPL_BT != CPL_GB + 4 || CPL_MX != CPL_GB + 6 || CPL_MY != CPL_GB + 8
  %error "cpw_wal: cpl_geo lays CPL_GB..CPL_MY out one word after another"
%endif
%if CPL_MX != CPT_X0 || CPL_MY != CPT_Y0 || CPL_PX != CPT_PX || CPL_PY != CPT_PY
  %error "cpw_wal: the monitor is cpt_elems' table, the press cpt_hit's"
%endif

CPLE_MEM    equ 1               ; the claim was refused
CPLE_DISK   equ 2               ; the system disk did not read
CPLE_DIR    equ 3               ; no SYSTEM\WALLPAPR
CPLE_NONE   equ 4               ; ...or nothing in it that loads

CPL_ID_APL  equ CPW_ID0 + 1     ; Apply's armed id   } cpt_press arms button n
CPL_ID_BRW  equ CPW_ID0 + 2     ; Browse...'s        } (cpl_bt's) as ID0 + 1 + n

TOASTSTR cpl_t_nowal, 'Wallpaper unavailable'
TOASTSTR cpl_t_bad,   'Not a wallpaper'

; -----------------------------------------------------------------------------
; cpl_geo - the page's geometry from the content box (SPEC.md 136.7.2)
; out: CPL_GB..CPL_MY, CPL_ROWS; AX BX CX DI spent
; -----------------------------------------------------------------------------
cpl_geo:
    call cpw_sty
    xchg ax, bx                 ; BX = STY
    mov di, CPL_GB
    lea ax, [bx - 85]
    stosw                       ; CPL_GB
    lea ax, [bx - 77]
    stosw                       ; CPL_IT
    lea ax, [bx - 28]
    stosw                       ; CPL_BT
    mov ax, [es:CPW_W_CW]       ; the monitor: centred in the preview group
    sub ax, CPL_PXL - 1 + 9 + CPL_MW
    shr ax, 1
    add ax, CPL_PXL
    stosw                       ; CPL_MX
    lea ax, [bx - 85 - (CPL_GY + CPK_BANDH + CPL_MH)]
    shr ax, 1
    add ax, CPL_GY + CPK_BANDH
    stosw                       ; CPL_MY
    lea ax, [bx - 85 - 72]      ; the card rows, at most 3
    mov cl, 82
    div cl
    cmp al, 3
    jbe .r
    mov al, 3
.r:
    mov [es:CPL_ROWS], al
    ret


; -----------------------------------------------------------------------------
; cpw_wal_paint - the whole page (cpw_page's, while [cp_sel] is CP_IWAL)
; The frame first, then the cards: a gallery's files arrive one read at a time
; and each is drawn as it does (SPEC.md 136.7.4)
; -----------------------------------------------------------------------------
cpw_wal_paint:
    mov byte [es:CPV_LIVE], 0   ; the page block is this page's now
    mov byte [es:CPW_D_ON], 0
    call cpd_ground             ; the ground, the page area to the status rule
    call cpl_geo
    mov ax, CPL_L               ; --- the three groups
    mov bx, CPL_GY
    mov cx, CPL_L + CPL_GW - 1
    mov dx, [es:CPL_GB]
    mov si, cpl_s_gal
    call cpk_group
    mov ax, CPL_PXL
    call cpt_r9
    mov si, cpl_s_pre
    call cpk_group
    mov ax, CPL_L
    mov bx, [es:CPL_IT]
    lea dx, [bx + 41]
    mov si, cpl_s_inf
    call cpk_group
    mov si, cpl_mtab            ; --- the monitor's bezel, neck and base (11
    call cpt_elems              ; fills at CPL_MX/MY); the screen between is
                                ; cpl_preview's one blit
    call cpl_query
    cmp byte [es:CPW_W_WON], 0
    jne .have
    mov byte [es:CPW_W_WON], 1  ; --- a fresh entry: the live one is selected,
    xor ax, ax                  ; the None card goes up at once and the files
    mov [es:CPL_LV], ax         ; are read - each drawn as it arrives (the
    mov ah, [es:CPL_LIVE]       ; live slot is read when it is wanted; LV and
    mov [es:CPL_N], ax          ; ERR, then N and SEL, are word pairs)
    call cpl_claim              ; (the staging buffer the cards are built in)
    mov ax, 0x0100
    call cpl_card
    call cpl_load
    jmp short .lit
.have:
    call cpl_resolve            ; --- a repaint: nothing is read
    xor cx, cx
.c:
    mov ax, cx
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
    mov al, 1
    call cpl_bt
    call cpk_button             ; Browse...
    mov al, 0
    call cpl_bt
    jmp cpk_button              ; Apply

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
    mov ax, CPL_OP << 8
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
; theme's own ground. Stride = BX. Keeps BX; AX CX DX SI DI BP spent
;
; A tile row is copied once (tw = cw / 2 bytes, 4..32) and the row's rest is
; that copy replicated by an overlapping `rep movsb`; the tile's rows likewise
; (min(ch, DX) of them, then the whole band replicated down) - so the cost is
; moves, never a per-pixel loop
; -----------------------------------------------------------------------------
cpl_stg:
    push ds
    push es
    mov cx, [es:CPL_E]          ; CL = cw, CH = ch
    mov si, [es:CPL_E + 2]      ; the slot's offset in the claim
    mov es, [es:CPW_W_WSEG]
    mov di, CPL_STG
    or cl, cl
    jz .gnd
    mov al, ch
    cbw                         ; AX = ch (64 at most)
    shr cl, 1
    xor ch, ch
    mov bp, cx                  ; BP = tw
    add si, 20
    push es
    pop ds                      ; DS:SI = the file's tile, DS = ES = the claim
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
    mov cx, bx
    sub cx, bp
    jz .nx
    push si
    mov si, di
    sub si, bp
    rep movsb                   ; ...repeated to the row's width
    pop si
.nx:
    dec dx
    jnz .r
    pop ax                      ; rows composed
    pop dx
    sub dx, ax                  ; rows still owed
    jz .o
    mov ax, dx
    mul bx
    xchg ax, cx                 ; ...the band replicated down: DI is right
    mov si, CPL_STG
    rep movsb
    jmp short .o
.gnd:
    mov al, [thm_kind]          ; the theme's desktop colour (Color and Windows
    call cpt_rowp               ; wear the live Color row)
    mov al, [si + 5]
    cmp al, THM_DITHER
    jne .sol
    mov ax, 0xFF0F              ; the dither: a black/white checker, AH the
    jmp short .g                ; row-to-row toggle
.sol:
    mov ah, 11h                 ; the colour in both nibbles, AH = 0 (a
    mul ah                      ; colour is under 16: x 11h fits AL - vsp1)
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
; out: AX BX CX DX SI DI BP spent
; -----------------------------------------------------------------------------
cpl_card:
    mov [es:CPL_K], ax          ; CPL_K, CPL_FULL
    call cpl_getent             ; (keeps AX)
    mov bl, al
    and al, 3
    mov ah, CPL_CP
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
    mov bp, bx
    mov ax, [es:CPL_CX]
    inc ax
    inc ax
    mov bx, [es:CPL_CY]
    inc bx
    inc bx
    mov cx, 64
    mov dx, cx
    call cpl_put
.ring:
    call cpl_ring
    jmp cpl_label

; cpl_ring - the card's ring: 2px blue when selected, 2px black when it is the
; live one, else 1px black over 1px white (cpt_frame's)
cpl_ring:
    mov si, 2
    mov dl, CBLUE
    mov al, [es:CPL_K]
    cmp al, [es:CPL_SEL]
    je .f
    mov dl, CBLACK
    cmp al, [es:CPL_LIVE]
    je .f
    dec si
.f:
    mov [gfx_color], dl
    mov ax, [es:CPL_CX]
    mov bx, [es:CPL_CY]
    mov cx, ax                  ; AX/BX/CX/DX = left, top, right, bottom
    add cx, 67
    lea dx, [bx + 79]
    call cpt_frame
    dec si
    jnz .r                      ; 2px: whole
    inc si
    mov byte [gfx_color], CWHITE
    inc ax
    inc bx
    dec cx
    dec dx
    jmp cpt_frame
.r:
    ret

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
    mov di, CPW_W_STR           ; 8 blank cells and the NUL...
    mov cx, 8
    mov al, ' '
    rep stosb
    mov [es:di], cl
    mov ax, 8                   ; ...and the name over their middle
    sub ax, bx
    shr ax, 1
    add ax, CPW_W_STR
    xchg ax, di
    mov cx, bx
    mov si, CPL_E + 6
    push ds
    push es
    pop ds
    rep movsb
    pop ds
    mov bp, (CWHITE << 8) | CBLACK
    mov al, [es:CPL_K]
    cmp al, [es:CPL_SEL]
    jne .u
    mov bp, (CBLUE << 8) | CWHITE
.u:
    mov ax, bp
    mov [gfx_color], ah
    mov ax, [es:CPL_CX]
    inc ax
    inc ax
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
    lea dx, [bx - 8]            ; the text's top, CY + 68
    mov si, CPW_W_STR
    mov ax, bp
    mov bl, 2
    jmp cpw_run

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
    mov cl, [cs:si + 3]         ; (the run's width, from the table)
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
    mov si, cpl_s_app
    call cpl_sysd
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
    es lodsb
    or al, al
    jz .fd
    stosb
    jmp short .f
.fd:
    mov si, cpl_s_d1
    call cpw_strcat
    mov al, [es:CPL_E]
    cbw
    call cpw_utoa
    mov si, cpl_s_x
    call cpw_strcat
    mov al, [es:CPL_E + 1]
    cbw
    call cpw_utoa
    mov si, cpl_s_c16
    call cpl_l1                 ; mono version included - 2.5K
    mov si, cpl_s_mono
    call cpw_strcat
    mov ax, [es:CPL_E + 4]
    mov cx, 10
    mul cx
    add ax, 512
    mov cl, 10
    shr ax, cl                  ; tenths of a K, rounded
    div cl                      ; AL = the K, AH = the tenth
    mov bl, ah
    xor ah, ah
    call cpw_utoa
    mov ah, bl
    add ah, '0'
    mov al, '.'
    stosw
    mov al, 'K'
    stosb
    jmp short .l2e
.none:
    mov si, cpl_s_n1
    call cpl_l1
    mov si, cpl_s_n2
    jmp short .l2
.why:
    mov bl, [es:CPL_ERR]
    xor bh, bh
    shl bx, 1
    mov si, [cs:cpl_etab + bx - 2]
    call cpl_l1
    mov si, cpl_s_x + 3         ; the second line blank (a NUL)
    jmp short .l2
.unk:
    mov si, CPL_LN              ; a wallpaper that is no card
    mov cx, 8
    push ds
    push es
    pop ds
    rep movsb
    pop ds
    mov si, cpl_s_u1
    call cpl_l1
    mov si, cpl_s_u2
.l2:
    call cpw_strcat
.l2e:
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
    mov cx, CPL_L + 7           ; (on a byte: font_run's single store)
    mov si, CPW_W_STR
    mov ax, (CWHITE << 8) | CBLACK
    mov bl, 2
    jmp cpw_run

; cpl_l1 - the image string SI onto the line at ES:DI, drawn as the first
; line; DI = CPW_W_STR again, for the second
cpl_l1:
    call cpw_strcat
    xor dx, dx
    call cpl_line
    mov di, CPW_W_STR
    ret

; -----------------------------------------------------------------------------
; cpl_bt - the page's button proc (cpt_press's, cpt_at's): AL = 0 Apply, 1
; Browse... -> AX/BX/CX/DX its rect, SI its label, DI its look (Apply greyed
; when there is nothing to commit; Browse... always enabled)
; -----------------------------------------------------------------------------
cpl_bt:
    mov bx, [es:CPL_BT]
    lea dx, [bx + 17]
    call cpt_r9
    sub cx, 4                   ; (each label on a byte: R is 8n + 7)
    or al, al
    jz .apl
    sub cx, 88
    mov si, cpl_s_brw
    xor di, di
    jmp short .x
.apl:
    mov si, cpl_s_apl
    mov di, OS88UI_DIS
    mov al, [es:CPL_SEL]
    cmp al, CPL_UNK
    je .x
    cmp al, [es:CPL_LIVE]
    je .x
    mov di, OS88UI_DEF
.x:
    mov ax, cx
    sub ax, 79
    ret

; -----------------------------------------------------------------------------
; cpw_wal_click - a press on the page (AX/BX = the point, content-relative)
; A card SELECTS on the press; a button is armed, drawn pressed, and fires on
; the release (cpw_wal_up) - cpt_press's
; -----------------------------------------------------------------------------
cpw_wal_click:
    mov si, cpl_geo
    mov bp, cpl_bt
    call cpt_press
    jnc .card
.r:
    ret
.card:
    mov ax, [es:CPL_PX]         ; --- a card
    sub ax, CPL_CX0
    jl .r
    mov cl, CPL_CP
    div cl                      ; AL = the column, AH = x inside its pitch
    cmp al, 4
    jae .r
    cmp ah, 68
    jae .r
    xchg ax, si                 ; (SI's low byte)
    mov ax, [es:CPL_PY]
    sub ax, CPL_CY0
    jl .r
    mov cl, 82
    div cl                      ; AL = the row, AH = y inside its pitch
    cmp al, [es:CPL_ROWS]
    jae .r
    cmp ah, 80
    jae .r
    shl al, 1
    shl al, 1
    add ax, si                  ; AL = the card
    cmp al, [es:CPL_N]
    ja .r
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
    mov al, 0
    call cpl_bt
    jmp cpk_button
.r:
    ret

; -----------------------------------------------------------------------------
; cpw_wal_up / cpw_wal_drag - the release of Browse... or Apply, and the
; pointer moving with one pressed: cpt_up / cpt_drag (SPEC.md 13.8.2)
; in:  AX = what was armed; CX/DX = the point - the SCREEN's for the release,
;      content-relative for the drag
; -----------------------------------------------------------------------------
cpw_wal_drag:
    mov di, cpt_drag
    jmp short cpl_edge
cpw_wal_up:
    sub cx, [es:CPW_W_OX]
    sub dx, [es:CPW_W_OY]
    mov di, cpl_edge.up
cpl_edge:
    sub ax, CPL_ID_APL
    cmp ax, 1
    ja .r
    mov si, cpl_geo
    mov bp, cpl_bt
    jmp di
.r:
    ret
.up:
    call cpt_up
    jc .r                       ; slid off: nothing
    dec ax
    jnz cpl_apply               ; AX was 0: Apply; 1: Browse...
; cpl_browse - the gate's BROWSE (CPG_WALL AL = 5, SPEC.md 136.12): the dialog
; and its answer are CTRL.DRV's, and the answer applies at once (Q5)
cpl_browse:
    mov ax, (CPL_OP << 8) | 5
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
    je cpl_browse.r
    call cpl_getent
    mov di, cp_sbuf
    mov si, CPL_E + 14
.c:
    es lodsb
    mov [di], al
    inc di
    or al, al
    jnz .c
    mov ax, (CPL_OP << 8) | 1
    mov si, cp_sbuf
    jmp short .go
.none:
    mov ax, (CPL_OP << 8) | 2
.go:
    call cpw_gate
    jnc cpl_browse.r
    mov si, cpl_t_nowal         ; a refusal: the page is as it was
    cmp al, 3                   ; WLR_BAD (D2)
    jne cpl_toast
    mov si, cpl_t_bad
; cpl_toast - SI = an image string, put on the bar
cpl_toast:                      ; (ES is the image's data view already: both
    push es                     ; callers come straight from cpw_gate, which
    push cx                     ; hands it back - vsp1, -2 and kern_mega's
    xor cx, cx                  ; mega_csdata call)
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
    shl al, 1
    shl al, 1
    dec ax                      ; the files that fit
    call cpl_slot
    mov [es:CPL_LS], ax         ; ...and the live slot past them (cpl_lv)
    add ax, CPL_SLOTSZ + CPL_SLACK
    CPWC mem_bytes_gp_x         ; AX = paragraphs
    mov bx, MEM_K_MOD
    CPWC mem_claimp_hi_x        ; DX = the claim, top-down
    mov es, [cs:cpw_dseg]
    jc .no
    mov [es:CPW_W_WSEG], dx
.r:                             ; (cpl_load's no-claim return, a short jump
    ret                         ; away - kern_mega size pass 3, -3)
.no:
    mov byte [es:CPL_ERR], CPLE_MEM
    ret

cpl_load:
    cmp word [es:CPW_W_WSEG], 0
    je cpl_claim.r
    mov si, cpl_s_dir
    call cpl_sysd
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
    es lodsb
    or al, al
    jz .next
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
    es lodsb
    mov [bx], al
    inc bx
    or al, al
    jnz .sn
    mov es, [cs:cpw_dseg]       ; the slot: claim:3792 + 2080 n - an OFFSET,
    mov al, [es:CPL_N]          ; never paragraphs added to the claim (on
    call cpl_slot               ; kern_mega that is a selector, QA-6)
    xchg ax, bx                 ; ES:BX = the slot
    mov es, [es:CPW_W_WSEG]
    mov cx, CPL_SLOTSZ + CPL_SLACK
    xor dx, dx
    mov si, cp_sbuf
    CPWC dskw_read_x            ; AX = the bytes
    pop cx                      ; ...which must be what the directory said
    jc .tonext                  ; (.tonext: the loop's own jump back, a
    cmp ax, cx                  ; short hop where .next is a near one -
    jne .tonext                 ; kern_mega size pass 3, -9)
    call cpl_chk                ; ES:BX = the file
    jc .tonext
    call cpl_take
    mov es, [cs:cpw_dseg]
    mov al, [es:CPL_N]          ; k = the card just made
    call cpl_match
    mov ah, 1
    call cpl_card
.tonext:
    jmp .next
.end:                           ; the walk's CF: the end, or a read that failed
    cmp al, FERR_NOENT
    je .done
    pop cx                      ; (the walk's token)
    mov ah, CPLE_DISK
    jmp short .err
.done:
    pop ax
    mov es, [cs:cpw_dseg]
    cmp byte [es:CPL_N], 0
    jne .back
    cmp byte [es:CPL_ERR], 0
    jne .back
    mov ah, CPLE_NONE
    jmp short .err
.nodir:                         ; AL = cpl_sysd's reason
    mov ah, CPLE_DIR
    cmp al, FERR_NOENT
    je .err
    mov ah, CPLE_DISK
.err:
    mov es, [cs:cpw_dseg]
    mov [es:CPL_ERR], ah
.back:
    CPWC drv_vol_back
    mov es, [cs:cpw_dseg]
    ret

; cpl_slot - AL = n: AX = slot n's offset in the claim, CPL_SLOT0 + CPL_SLOTSZ
; n (an OFFSET, SPEC.md 136.7.5). CX DX spent
cpl_slot:
    cbw                         ; (n <= CPL_NMAX: under 128)
    mov cx, CPL_SLOTSZ
    mul cx
    add ax, CPL_SLOT0
    ret

; cpl_sysd - the boot volume banked (drv_vol_back is owed, whatever the
; answer) and SYSTEM\<SI> stood in. out: CF = 1 not, AL = why (FERR_NOENT: a
; folder absent; anything else, the disk)
cpl_sysd:
    push si
    CPWC drv_vol_bank
    xor ax, ax                  ; (a volume that did not mount: not NOENT)
    CPWC drv_mounted
    mov si, cpl_s_sys
    jc .o
    call cpl_cd
.o:
    pop si
    jnc cpl_cd                  ; (one jcc inverted - kern_mega size pass
    ret                         ; 3, -2)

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
    or ax, [dsk_ch]             ; cluster 0 (19.12.3)
                                ; - CLU_TAX as one OR
                                ; (AX is 0 on .no as it was, and AL is
                                ; reloaded: kern_mega size pass 3, -5)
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
; the monitor, relative to its top left (cpt_elems' table, its literal colours
; 80h + a colour): colour, x1, y1, x2, y2
cpl_mtab:
    db 80h|CBLACK, 0, 0, 111, 0         ; the outline
    db 80h|CBLACK, 0, 91, 111, 91
    db 80h|CBLACK, 0, 1, 0, 90
    db 80h|CBLACK, 111, 1, 111, 90
    db 80h|CLGRAY, 1, 1, 110, 7         ; the bezel round the 96x72 screen
    db 80h|CLGRAY, 1, 80, 110, 90
    db 80h|CLGRAY, 1, 8, 7, 79
    db 80h|CLGRAY, 104, 8, 110, 79
    db 80h|CDGRAY, 48, 92, 63, 99       ; the neck
    db 80h|CLGRAY, 32, 100, 79, 104     ; the base
    db 80h|CBLACK, 32, 105, 79, 105
    db 0xFF
; the screen's menu bar and window, in the staging bytes: first row, last row,
; first byte, last byte, the two pixels' byte (0 black, FFh white)
%macro CPLW 5                   ; rows y1..y2, bytes x1..x2, the byte: stored
    db %1, %2, %3, %4 - %3 + 1, %5  ; as x1 and the WIDTH (vsp1: no arithmetic
%endmacro                       ; per run in cpl_preview)
cpl_wtab:
    CPLW 0, 4, 0, 47, 0xFF          ; the menu bar and its rule
    CPLW 5, 5, 0, 47, 0x00
    CPLW 18, 53, 12, 35, 0xFF       ; the window
    CPLW 18, 18, 12, 35, 0x00
    CPLW 22, 22, 12, 35, 0x00
    CPLW 53, 53, 12, 35, 0x00
    CPLW 18, 53, 12, 12, 0x00
    CPLW 18, 53, 35, 35, 0x00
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
