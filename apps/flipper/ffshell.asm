; =============================================================================
; os8088 - apps/flipper/ffshell.asm - Floppy Flipper's SHELL (part 5)
;
; THE DESKTOP WINDOW (FLIPPER-SPEC 57): the marquee, the table's picture, the
; list of tables with each one's best score, a read-out in the display's own
; dot font, the options and the Play button. Everything the window draws and
; every press it hit-tests is here; the spine (flipper.asm) keeps the window,
; its callbacks as thunks, every file call and every claim, and the block
; this part reads its state from (ffabi.inc FFSB_*).
;
; A PART OF ITS OWN, fetched for the window and DROPPED for a game's length
; (the plan, 13.1: "shell - window only"): a launch holds as many claims as
; an owner may on the Hercules (FLIPPER-SPEC 5.7), and the game has no use
; for 26KB of window while it runs. So nothing here outlives a drop: what
; must is the spine's block.
;
; THE FACE IS DRAWN AS FIELDS (apps/cdrack/crdraw.inc's way, SPEC.md 119.6):
; the marquee and the read-out are each composed into one band here and put
; down by one OSAPI_GFX_BLIT1 under a pen, the picture is one OSAPI_GFX_BLITP
; (four planes, the colour desktops) or one BLIT1 (the one-bit ones), a list
; row is one opaque OSAPI_FONT_RUN, and the controls are the system's own
; (apps/os88ui.inc: the button and its press-drag-release, the check box, the
; radio group, the About card). Nothing is filled and then drawn over but at
; a change of page, which is a new scene.
;
; A verb is entered as the engine's are (ffabi.inc FF_VERB_IN: BX = this
; part's data segment) with ES:DI = the spine's block and SI = the window,
; and answers AX = FFSA_*. It calls the kernel's DRAWING and window-geometry
; cells with its own DS and nothing else: no file, no claim (SPEC.md 20.12.5).
; Nothing is read or written through CS.
;
; Labels are ffw_. The font and the pictures' sizes are tools/ffshart.py's
; (build/ffshart.inc).
; =============================================================================

    cpu 8086
    bits 16
    org 0

%include "os88api.inc"
%include "ffabi.inc"

ffw_hdr:
    db 'FFM', 'S', FF_ABI, FFSH_NVERB
    dw ffw_end
    dw ffw_v_paint, ffw_v_key, ffw_v_click, ffw_v_drag, ffw_v_up, ffw_v_about
    dw ffw_v_newpic
    dw ffw_buf                  ; FFSH_BUFP
%if ($ - ffw_hdr) != FFSH_BUFP + 2
 %error "the shell's header is not ffabi.inc's"
%endif

FFW_W       equ FFSH_CW         ; the content's width, every layout
FFW_BS      equ FFW_W / 8       ; the marquee band's stride
FFW_LCMAX   equ 52
%define FFW_LC  [ffw_lc]        ; a list row's characters: the layout's
FFW_LROWS   equ 5               ; rows the list shows
%define FFW_DCOLS [ffw_dc]      ; the read-out's dots across, the list's width and
                                ; its margins': two a character...
FFW_DCMAX   equ (FFW_LCMAX + 2) * 2
FFW_DROWS   equ 19              ; ...and down: two lines of seven, and margins
FFW_DBS     equ FFW_DCMAX * 4 / 8 ; its band's stride (a dot is 4 pixels on)
FFW_LOGOX   equ 55              ; the logo's first dot: 83 dots of 6, centred
FFW_PICX    equ 8
FFW_C1      equ 16              ; the options' three columns
FFW_C2      equ 216
FFW_C3      equ 416
FFW_CW      equ 184
FFW_BX0     equ 408             ; the buttons: Options (or nothing)...
FFW_BX1     equ 504             ; ...and Play (or Done)
FFW_BW0     equ 88
FFW_BW1     equ 96
FFW_BX2     equ 272             ; ...and Reload tables, in the row with them
FFW_BW2     equ 128

; a layout: every line that differs between a 480-line desktop, a 350 (the
; Hercules's 348) and a 200. Picked from the content's height at every verb
L_PY        equ 0               ; the logo: rows a dot...
L_DH        equ 2               ; ...and of those, lit
L_BULB      equ 4               ; the bulbs: rows in from the edge, rows lit
L_PICH      equ 6               ; the picture's rows and width at most: its card's inside
L_PICW      equ 8
L_RX        equ 10              ; where the right column begins
L_LISTY     equ 12
L_LP        equ 14              ; rows a list row
L_DPY       equ 16              ; the read-out: rows a dot, and lit
L_DDH       equ 18
L_STY       equ 20              ; the status line
L_OY        equ 22              ; the options' first row
L_OP        equ 24              ; ...and rows a row
L_KEYY      equ 26              ; the game's keys, two lines under the options
L_OG        equ 28              ; rows between a group of the options and the boxes under
                                ; it, which are no part of it
L_LC        equ 30              ; the list's characters
L_SHX       equ 32              ; a card's shadow: pixels across...
L_SHY       equ 34              ; ...and rows
L_EDGE      equ 36              ; where the apron's cards begin and end: FFW_EDGES
L_MH        equ L_EDGE + 2 * FFWE_M ; the marquee's rows,
L_H         equ L_EDGE + 2 * FFWE_H ; the content's: what the layout needs,
L_BTNY      equ L_EDGE + 2 * FFWE_B ; and the buttons' first
L_SIZE      equ L_EDGE + 2 * FFWE_0

; a layout's edges, by number: rows, then pixels across
FFWE_M      equ 0               ; the marquee's foot
FFWE_Y      equ 1               ; the cards' top
FFWE_PB     equ 2               ; the picture's card's foot
FFWE_LB     equ 3               ; the list's
FFWE_D      equ 4               ; the read-out
FFWE_DB     equ 5
FFWE_B      equ 6               ; the buttons
FFWE_BB     equ 7
FFWE_S      equ 8               ; the status line's card
FFWE_SB     equ 9
FFWE_H      equ 10              ; the content's foot
FFWE_P      equ 11              ; the picture's card's right
FFWE_C      equ 12              ; the right column
FFWE_0      equ 13              ; every layout's (ffw_edges): the content's left,
FFWE_L      equ 14              ; the picture's card's left,
FFWE_R      equ 15              ; the right column's right, the content's
FFWE_W      equ 16
FFWE_B2     equ 17              ; Reload, Options, Play, and each one's right
FFWE_B2E    equ 18
FFWE_B0     equ 19
FFWE_B0E    equ 20
FFWE_B1     equ 21
FFWE_B1E    equ 22
FFWE_SH     equ 80h             ; + this: and a card's shadow past it
; the marquee's rows, the cards' top, the picture's card's foot, the list's, the read-out,
; the buttons, the status line's card, the content's rows; the picture's card's right
%macro FFW_EDGES 12
    dw %1, %2, %3, %4, %5, %6, %7, %8, %9, %10, %11, %12, %12 + 12
%endmacro

%macro FFW_IN 0
    FF_VERB_IN
    cld
    mov [ffw_sbo], di
    mov [ffw_sbs], es
    mov [ffw_win], si
    call ffw_origin
%endmacro
%macro FFW_OUT 0                ; (AX = the answer)
    mov si, [ffw_win]
    FF_VERB_OUT
%endmacro
; ES:BX = the spine's block
%macro FFW_SB 0
    les bx, [ffw_sbo]
%endmacro

; =============================================================================
; THE VERBS
; =============================================================================
; FFSH_PAINT - the whole face, every pixel of it (the window is WF_OWNBG: the
; kernel lays no ground). The clip is armed
ffw_v_paint:
    FFW_IN
    call ffw_face
    xor ax, ax
    FFW_OUT

; ffw_face - the marquee, the page, and the About card over them when it is up
ffw_face:
    call ffw_marquee
    call ffw_body
    cmp byte [ffw_abon], 0
    je .r
    mov bx, [ffw_win]
    mov si, ffw_ablines
    call os88ui_about_d
.r:
    ret

; FFSH_ABOUT - the card, up
ffw_v_about:
    FFW_IN
    mov byte [ffw_abon], 1
    mov bx, [ffw_win]
    mov si, ffw_ablines
    call os88ui_about
    xor ax, ax
    FFW_OUT

; ffw_abdown - the card taken down if it is up. CF = 1: it was, and the key
; or the press is spent on it
ffw_abdown:
    mov si, [ffw_win]
    mov bx, ffw_abon
    mov ax, ffw_face
    jmp os88ui_abdismiss

; ffw_clip - the clip armed for a draw from a key or a press. CF = 1: not one
; pixel of the window shows
ffw_clip:
    mov bx, [ffw_win]
    call OSAPI_WM_CLIP_SET
    ret

; FFSH_NEWPIC - the buffer holds another picture (or none): thinned for a
; 350-line desktop, and drawn
ffw_v_newpic:
    FFW_IN
    cmp byte [ffw_page], 0
    jne .r
    call ffw_clip
    jc .r
    call ffw_pic
.r:
    xor ax, ax
    FFW_OUT

; -----------------------------------------------------------------------------
; FFSH_KEY - AX = the key (AL its character, AH its scan code)
; -----------------------------------------------------------------------------
ffw_v_key:
    FFW_IN
    push ax
    call ffw_abdown
    pop ax
    jc .none
    cmp byte [ffw_page], 0
    jne .opt
    cmp al, 13
    je .play
    cmp ah, 48h                 ; Up, Down: the table
    je .up
    cmp ah, 50h
    je .down
    or al, 20h
    cmp al, 'r'
    je .reload
    cmp al, 'o'
    jne .none
    mov al, 1
    call ffw_turn
.none:
    xor ax, ax
.out:
    FFW_OUT
.play:
    call ffw_canplay
    jc .none
    call ffw_rate
    mov ax, FFSA_PLAY
    jmp short .out
.reload:
    call ffw_canload
    jc .stale
    call ffw_reload
    jmp short .out
.stale:
    call ffw_stale
    jmp short .none
.up:
    FFW_SB
    mov al, [es:bx + FFSB_SEL]
    or al, al
    jz .none
    dec al
    jmp short .sel
.down:
    FFW_SB
    mov al, [es:bx + FFSB_SEL]
    inc al
    cmp al, [es:bx + FFSB_NTAB]
    jae .none
.sel:
    call ffw_select
    mov ax, FFSA_SEL
    jmp short .out
.opt:
    cmp al, 13                  ; Enter, Esc: done
    je .done
    cmp al, 27
    je .done
    or al, 20h
    mov si, ffw_okeys           ; a letter: its control, as a press on it
.k:
    cmp byte [si], 0
    je .none
    cmp al, [si]
    je .hit
    add si, 3
    jmp short .k
.hit:
    mov si, [si + 1]
    call ffw_okey
    jmp short .none
.done:
    call ffw_done
    jmp short .out

; -----------------------------------------------------------------------------
; FFSH_CLICK - a press at CX, DX: a button is armed (it fires on the release,
; SPEC.md 13.5), a list row is selected, a control is set
; -----------------------------------------------------------------------------
ffw_v_click:
    FFW_IN
    push cx
    push dx
    call ffw_abdown
    pop dx
    pop cx
    jc .none
    cmp byte [ffw_page], 0
    jne .btn
    push cx                     ; a greyed button takes no press (SPEC.md 47)
    push dx
    mov si, ffw_brects + 8
    call ffw_canplay
    call .grey
    jc .gr
    mov si, ffw_brects + 16
    call ffw_canload
    call .grey
    jnc .gr
    call ffw_stale
    stc
.gr:
    pop dx
    pop cx
    jc .none
.btn:
    mov bx, ffw_btns
    call os88ui_btnpress
    or ax, ax
    jnz .none
    cmp byte [ffw_page], 0
    jne .opt
    call ffw_listhit            ; AL = the row's table, CF = 1 none
    jc .none
    FFW_SB
    cmp al, [es:bx + FFSB_SEL]
    je .none
    call ffw_select
    mov ax, FFSA_SEL
    jmp short .out
.opt:
    call ffw_ohit
.none:
    xor ax, ax
.out:
    FFW_OUT
.grey:                          ; CF = 1: the button at SI is greyed; -> CF = 1 when
    mov bx, sp                  ; the press is on it as well
    mov dx, [ss:bx + 2]
    mov cx, [ss:bx + 4]
    jnc .gn
    cmp cx, [si]
    jb .gc
    cmp dx, [si + 2]
    jb .gc
    cmp [si + 4], cx
    jb .gc
    cmp [si + 6], dx
    jb .gc
    stc
    ret
.gc:
    clc
.gn:
    ret

; FFSH_DRAG - the pressed button follows the pointer
ffw_v_drag:
    FFW_IN
    mov bx, ffw_btns
    call os88ui_btndrag
    xor ax, ax
    FFW_OUT

; FFSH_UP - the release: the button under it fires, if the press was its own
ffw_v_up:
    FFW_IN
    mov bx, ffw_btns
    call os88ui_btnup           ; AX = the button that fired, plus one
    or ax, ax
    jz .out
    cmp byte [ffw_page], 0
    jne .done
    dec ax
    jz .opts
    dec ax
    jz .play
    call ffw_canload
    mov ax, FFSA_NONE
    jc .out
    call ffw_reload
    jmp short .out
.opts:
    mov al, 1                   ; Options
    call ffw_turn
    xor ax, ax
    jmp short .out
.play:
    call ffw_canplay
    mov ax, FFSA_NONE
    jc .out
    call ffw_rate
    mov ax, FFSA_PLAY
    jmp short .out
.done:
    call ffw_done
.out:
    FFW_OUT

; ffw_done - the options are done: the tables' page, and the settings written
; if one changed. -> AX = FFSA_*
ffw_done:
    xor al, al
    call ffw_turn
    xor ax, ax
    cmp byte [ffw_dirty], 0
    je .r
    mov byte [ffw_dirty], 0
    mov ax, FFSA_SAVE
.r:
    ret

; ffw_turn - AL = the page to show
ffw_turn:
    FFW_SB
    mov [es:bx + FFSB_PAGE], al
    mov [ffw_page], al
    call ffw_place
    call ffw_clip
    jc .r
    call ffw_body
.r:
    ret

; ffw_canplay - CF = 1: Play is greyed (there is no table, or no display here
; runs the game)
ffw_canplay:
    FFW_SB
    cmp byte [es:bx + FFSB_NTAB], 1
    jb .r
    cmp byte [es:bx + FFSB_CARD], 0FFh
    je .no
    clc
    ret
.no:
    stc
.r:
    ret

; ffw_canload - CF = 1: Reload tables is greyed, for the memory it wants is not
; there: AX = the KB that are, [FFSB_NEED] those it wants. Clobbers BX, CX, ES
ffw_canload:
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; BX = the heap's, paragraphs
    mov cl, 6
    shr bx, cl
    mov ax, bx
    add ax, FFW_OWNKB
    FFW_SB
    cmp ax, [es:bx + FFSB_NEED]
    ret

; ffw_reload - the status line says a disk is being read. -> AX = FFSA_RELOAD
ffw_reload:
    call ffw_clip
    jc .r
    mov si, ffw_s_read
    call ffw_say
.r:
    mov ax, FFSA_RELOAD
    ret

; -----------------------------------------------------------------------------
; ffw_origin - where the window is and which layout it has room for, the
; block's page, and every rect a press is tested against. A window is moved
; without being painted, so this runs at the head of every verb. Keeps AX,
; CX, DX
; -----------------------------------------------------------------------------
ffw_origin:
    push ax
    push cx
    push dx
    mov bx, [ffw_win]
    mov [ffw_btns + OS88UI_BT_WIN], bx
    call OSAPI_WM_CONTENT       ; AX = the content's left, DX = its top
    mov [ffw_ox], ax
    mov [ffw_oy], dx
    call OSAPI_WM_GEOM          ; DX = its rows
    mov si, ffw_ltall
    cmp dx, [si + L_H]
    jae .lay
    mov si, ffw_lmid
    cmp dx, [si + L_H]
    jae .lay
    mov si, ffw_lshort
.lay:
    mov [ffw_lay], si
    mov ax, [si + L_LC]
    mov [ffw_lc], ax
    inc ax
    inc ax
    shl ax, 1
    mov [ffw_dc], ax
    FFW_SB
    mov al, [es:bx + FFSB_PAGE]
    mov [ffw_page], al
    mov al, [es:bx + FFSB_DMODES] ; the display's lines: the table's own
    xor ah, ah                  ; way, and each of the card's
    inc ax
    mov [ffw_rdl + OS88UI_RD_N], ax
    mov ax, [si + L_RX]        ; where a launch says it is loading
    mov [es:bx + FFSB_STX], ax
    mov ax, [si + L_STY]
    mov [es:bx + FFSB_STY], ax
    call ffw_place
    pop dx
    pop cx
    pop ax
    ret

; ffw_place - the buttons' rects and the controls', for the page that shows
ffw_place:
    mov si, [ffw_lay]
    mov di, ffw_brects
    mov ax, FFW_BX1
    mov cx, FFW_BW1
    cmp byte [ffw_page], 0
    jne .one
    mov ax, FFW_BX0             ; the tables' page: Options, then Play
    mov cx, FFW_BW0
    call .rect
    mov ax, FFW_BX1
    mov cx, FFW_BW1
    call .rect
    mov ax, FFW_BX2             ; ...and Reload tables, level with the list
    mov cx, FFW_BW2
    call .rect
    mov word [ffw_btns + OS88UI_BT_N], 3
    mov word [ffw_btns + OS88UI_BT_LABELS], ffw_blab0
    mov word [ffw_btns + OS88UI_BT_FLAGS], ffw_bflg0
    mov word [ffw_bflg0 + 2], OS88UI_DEF
    mov word [ffw_bflg0 + 4], 0
    call ffw_canload
    jnc .cl
    mov word [ffw_bflg0 + 4], OS88UI_DIS
.cl:
    call ffw_canplay
    jnc .r
    mov word [ffw_bflg0 + 2], OS88UI_DEF | OS88UI_DIS
.r:
    ret
.one:
    call .rect                  ; the options': Done
    mov word [ffw_btns + OS88UI_BT_N], 1
    mov word [ffw_btns + OS88UI_BT_LABELS], ffw_blab1
    mov word [ffw_btns + OS88UI_BT_FLAGS], ffw_bflg1
    ; ...and the controls: a column's x, a row's y, so many rows
    mov ax, [si + L_OP]
    mov [ffw_rsnd_p], ax
    mov [ffw_rdl_p], ax
    mov [ffw_rtilt_p], ax
    mov bx, ffw_rsnd
    mov ax, FFW_C1
    mov dx, 1
    mov cx, 3
    call ffw_crect
    mov bx, ffw_cmus
    mov dx, 4
    call ffw_cbox
    mov bx, ffw_rdl
    mov ax, FFW_C2
    mov dx, 1
    mov cx, [ffw_rdl + OS88UI_RD_N]
    call ffw_crect
    mov bx, ffw_cball           ; (under the group, however many rows it is)
    mov dx, [ffw_rdl + OS88UI_RD_N]
    inc dx
    call ffw_cbox
    mov bx, ffw_cfine
    inc dx
    call ffw_cbox
    mov bx, ffw_rtilt           ; what a game is made with: the tilt, the balls, the
    mov ax, FFW_C3              ; flippers' keys
    mov dx, 1
    mov cx, 3
    call ffw_crect
    mov bx, ffw_cball5
    mov dx, 4
    call ffw_cbox
    mov bx, ffw_ckeys
    inc dx
    jmp ffw_cbox
.rect:                          ; AX = a button's x, CX = its width -> [DI]
    add ax, [ffw_ox]
    mov [di], ax
    add ax, cx
    dec ax
    mov [di + 4], ax
    mov ax, [ffw_oy]
    add ax, [si + L_BTNY]
    mov [di + 2], ax
    add ax, [si + L_EDGE + 2 * FFWE_BB]
    sub ax, [si + L_BTNY]
    dec ax
    mov [di + 6], ax
    add di, 8
    ret

; ffw_cbox - a box's rect, at column AX and row DX: under the gap. Clobbers CX
ffw_cbox:
    mov cx, 1
    call ffw_crect
    mov cx, [si + L_OG]
    add [bx + 2], cx
    add [bx + 6], cx
    ret

; ffw_crect - BX = a control's record: its rect at column AX, row DX, CX rows
; tall. Keeps AX, SI
ffw_crect:
    push ax
    push dx
    add ax, [ffw_ox]
    mov [bx], ax
    add ax, FFW_CW - 1
    mov [bx + 4], ax
    mov ax, [si + L_OP]
    mul dx                      ; (DX is the row: pushed above)
    add ax, [si + L_OY]
    add ax, [ffw_oy]
    mov [bx + 2], ax
    mov dx, ax
    mov ax, [si + L_OP]
    push dx
    mul cx
    pop dx
    add ax, dx
    dec ax
    mov [bx + 6], ax
    pop dx
    pop ax
    ret

; =============================================================================
; THE FACE
; =============================================================================
; ffw_body - the page under the marquee
ffw_body:
    cmp byte [ffw_page], 0
    je ffw_main
    mov si, ffw_owhite
    call ffw_apron
    jmp ffw_opts

; ffw_main - the tables' page: the apron and its cards, the picture, the list,
; the read-out, the buttons, the status line
ffw_main:
    mov si, ffw_alist
    call ffw_apron
    call ffw_head
    call ffw_pic
    call ffw_list
    call ffw_dmd
    mov bx, ffw_btns
    mov al, 1
    call os88ui_btn
    mov al, 2
    call os88ui_btn
ffw_reload3:
    mov bx, ffw_btns
    mov al, 3
    call os88ui_btn
    ; the status line: what the last press came to, the launch's answer, why Play
    ; or Reload is grey, or the keys
    FFW_SB
    mov al, [es:bx + FFSB_MSG]
    cbw
    shl ax, 1
    jz .nomsg
    xchg si, ax
    mov si, [ffw_msgs - 2 + si]
    jmp short .say
.nomsg:
    mov si, ffw_s_notab
    cmp byte [es:bx + FFSB_NTAB], 0
    je .say
    mov si, ffw_s_nodisp
    cmp byte [es:bx + FFSB_CARD], 0FFh
    je .say
    cmp byte [es:bx + FFSB_ERR], 0
    jne ffw_sayerr
    call ffw_canload
    mov si, ffw_s_keys
    jnc .say
    mov si, ffw_s_has
    call ffw_kb
    mov ax, [es:bx + FFSB_NEED]
    mov si, ffw_s_need
    call ffw_kb
    mov si, ffw_s_needs
.say:
ffw_say:                        ; SI = the status line's sentence
    mov di, [ffw_lay]
    mov cx, [di + L_RX]
    mov dx, [di + L_STY]
    jmp ffw_text
ffw_sayerr:                     ; the launch's answer is the spine's sentence:
    mov si, [es:bx + FFSB_EMSG] ; copied here, where a run can be read from (ff_errs:
    mov di, ffw_row             ; its sentences are 36 characters)
.cp:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    or al, al
    jnz .cp
    mov si, ffw_row
    jmp short ffw_say

; ffw_stale - Reload was pressed and is grey, whatever the glass says: the memory went
; while the window was covered, and a raise puts its old pixels back (SPEC.md 11.96).
; The button and the reason, as they are now
ffw_stale:
    call ffw_clip
    jc .r
    call ffw_place
    jmp ffw_reload3
.r:
    ret

; -----------------------------------------------------------------------------
; THE APRON: a dotted ground and white cards on it. EVERY PIXEL ONCE, but for Play's
; ring: the ground is laid round the cards and the buttons, never under them, and a
; picture's card is an edge with nothing in it. ONE LIST for the three layouts
; (ffw_alist): an op and four sides a row, a side a number into the layout's own edges
; (FFW_EDGES) or, from FFWE_0, into those every layout has. A far side is the first
; pixel past it, so two things side by side name one edge.
; The pattern is the SCREEN's (OSAPI_GFX_FILL_PAT) and a drag replays the window's
; pixels where it lands (SPEC.md 11.96.12), so its rows are counted from the window's
; top; across, a content's left is always on a byte
; -----------------------------------------------------------------------------
FFWA_PAT    equ 1               ; the ground
FFWA_WHITE  equ 2
FFWA_BLACK  equ 3
FFWA_FRAME  equ 4               ; from here a frame: black,
FFWA_YELLOW equ 5               ; in the lamps' colour,
FFWA_EDGE   equ 6               ; in white
FFWA_IN     equ 10h             ; + a pixel inside its sides,
FFWA_IN2    equ 20h             ; ...two, and in the tall layout alone,
FFWA_OUT    equ 0F0h            ; ...one outside
ffw_apron:                      ; SI = the list
.n:
    lodsb
    cbw
    or ax, ax
    jz .r
    mov di, ax
    and di, 0Fh                 ; DI = the op,
    mov cl, 4
    sar ax, cl                  ; AX = how far inside (signed)
    mov bp, ax
    call .xy                    ; the near corner...
    add ax, bp
    add bx, bp
    push ax
    push bx
    call .xy                    ; ...and the far one
    stc
    sbb ax, bp
    stc
    sbb bx, bp
    xchg cx, ax
    xchg dx, bx
    pop bx
    pop ax
    cmp bp, 2                   ; (a card's second rule wants rows a short list has not)
    jne .on
    push bx
    mov bx, [ffw_lay]
    cmp word [bx + L_LP], 11
    pop bx
    jb .n
.on:
    push si
    push ax
    mov al, [ffw_apen - 1 + di]
    call OSAPI_SET_COLOR
    pop ax
    cmp di, FFWA_FRAME
    jae .fr
    dec di                      ; FFWA_PAT
    jz .pat
    call OSAPI_GFX_FILL
.o:
    pop si
    jmp short .n
.fr:
    call OSAPI_GFX_FRAME
    jmp short .o
.pat:
    mov si, [ffw_oy]
    neg si
    and si, 3
    add si, ffw_pat
    call OSAPI_GFX_FILL_PAT
    jmp short .o
.xy:                            ; the next two sides of the list: AX, BX on the screen
    mov dx, [ffw_lay]
    add dx, L_SHX
    call .side
    add ax, [ffw_ox]
    push ax
    inc dx
    inc dx
    call .side
    add ax, [ffw_oy]
    xchg bx, ax
    pop ax
.r:
    ret
.side:                          ; DX = where the shadow's size that way is. Clobbers BX, CX
    lodsb
    xor ah, ah
    shl al, 1                   ; CF = 1: past the shadow
    sbb cx, cx
    xchg bx, ax
    cmp bl, 2 * FFWE_0
    jae .all
    add bx, [ffw_lay]
    add bx, L_EDGE - (ffw_edges - 2 * FFWE_0)
.all:
    mov ax, [bx + ffw_edges - 2 * FFWE_0]
    mov bx, dx
    and cx, [bx]
    add ax, cx
    ret
; ffw_head - the list's heading, on its card, and a line under it
ffw_head:
    mov di, [ffw_lay]
    mov dx, [di + L_LISTY]
    sub dx, 12
    mov cx, [di + L_RX]
    add cx, 8
    mov si, ffw_s_cap
    call ffw_text
    mov ax, FFW_LC              ; "Best score" ends where the scores do
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov cx, [di + L_RX]
    add cx, ax
    push cx
    sub cx, 11 * 8
    mov si, ffw_s_bests
    call ffw_text
    mov al, CBLACK
    call OSAPI_SET_COLOR
    pop cx
    mov ax, [ffw_ox]
    add cx, ax
    dec cx
    add ax, [di + L_RX]
    add dx, [ffw_oy]
    add dx, 9
    mov bx, dx
    call OSAPI_GFX_FILL
    ret

ffw_apen:   db CWHITE, CWHITE, CBLACK, CBLACK, CYELLOW, CWHITE
ffw_pat:    times 3 db 0FFh, 0DDh, 0FFh, 077h ; (twelve rows: eight from any of four)

; ffw_kb - AX (under 1000) in three figures at SI. Clobbers AX, CX
ffw_kb:
    mov cl, 10
    div cl
    add ah, '0'
    mov [si + 2], ah
    xor ah, ah
    div cl
    add ax, '00'
    mov [si], ax
    ret

; ffw_text - SI = a string, CX and DX = its place in the content: one opaque
; run, black on white. Keeps BX, SI, DI
ffw_text:
    mov ax, (CWHITE << 8) | CBLACK
ffw_run:                        ; (...in AL on AH)
    push cx
    push dx
    add cx, [ffw_ox]
    add dx, [ffw_oy]
    call OSAPI_FONT_RUN
    pop dx
    pop cx
    ret

; -----------------------------------------------------------------------------
; THE MARQUEE: FLOPPY FLIPPER in dots, between two rows of bulbs, composed
; into the band and put down once
; -----------------------------------------------------------------------------
ffw_marquee:
    mov si, [ffw_lay]
    mov word [ffw_bs], FFW_BS
    mov ax, [si + L_MH]
    call ffw_bclear
    ; the bulbs: one in every eight pixels, a row or two in from each edge
    mov bx, [si + L_BULB]       ; BL = rows in, BH = rows lit
.b:
    mov al, bl
    xor ah, ah
    call .brow
    mov ax, [si + L_MH]
    dec ax
    sub al, bl
    call .brow
    inc bl
    dec bh
    jnz .b
    ; the logo: a dot is 6 pixels across and 5 lit, its corners cut where it
    ; has the rows for it
    mov word [ffw_px], 6
    mov word [ffw_dm], 0F800h
    mov ax, [si + L_PY]
    mov [ffw_py], ax
    mov ax, [si + L_DH]
    mov [ffw_dh], ax
    mov word [ffw_drm], 0F800h
    cmp ax, 3
    jb .sq
    mov word [ffw_drm], 07000h
.sq:
    mov ax, [si + L_PY]         ; centred: (MH - 7 PY + (PY - DH)) / 2
    mov dx, ax
    shl ax, 1
    shl ax, 1
    shl ax, 1
    sub ax, dx                  ; 7 PY
    neg ax
    add ax, [si + L_MH]
    add ax, dx
    sub ax, [si + L_DH]
    shr ax, 1
    mov dx, ax
    mov bx, FFW_LOGOX
    push si
    mov si, ffw_s_logo
    call ffw_dots
    pop si
    mov ax, (CBLACK << 8) | CYELLOW
    call OSAPI_GFX_BLIT1_PEN
    push ds
    pop es
    mov dx, [si + L_MH]
    mov si, ffw_band
    mov bp, FFW_BS
    mov ax, [ffw_ox]
    mov bx, [ffw_oy]
    mov cx, FFW_W
    call OSAPI_GFX_BLIT1
    ret
.brow:                          ; AX = a band row: bulbs along it
    push di
    push cx
    push dx
    mov cx, FFW_BS
    mul cx
    mov di, ax
    add di, ffw_band
.bb:
    mov byte [di], 3Ch
    inc di
    loop .bb
    pop dx
    pop cx
    pop di
    ret

; ffw_bclear - the band cleared: AX rows of [ffw_bs] bytes. Keeps SI
ffw_bclear:
    push es
    push di
    push cx
    push dx
    mul word [ffw_bs]
    pop dx
    mov cx, ax
    inc cx
    shr cx, 1
    inc cx                      ; (and the slack a dot's second byte may take)
    push ds
    pop es
    mov di, ffw_band
    xor ax, ax
    rep stosw
    pop cx
    pop di
    pop es
    ret

; -----------------------------------------------------------------------------
; ffw_dots - SI = a string, set in the display's 5 x 7 font into the band:
; BX = its first dot's x there (pixels), DX = its first row. A dot is [ffw_px]
; pixels by [ffw_py] rows, lit [ffw_dm] (a word, from its left) for [ffw_dh]
; rows, the first and last of them [ffw_drm]. A space, a comma, a point and a
; colon take four dots, not six. -> BX = the x after it. Keeps DX
; -----------------------------------------------------------------------------
ffw_dots:
    mov [ffw_doty], dx
.ch:
    lodsb
    or al, al
    jz .r
    call ffw_gix                ; AL = the glyph, CF = 1 a narrow one
    push si
    push dx
    push bx
    jnc .wide
    sub bx, [ffw_px]            ; (its dots are in the glyph's middle)
.wide:
    mov ah, 7
    mul ah
    mov si, ax
    add si, fsa_font
    mov cx, 7
.row:
    lodsb                       ; a row's five dots, bit 4 the left one
    push cx
    push bx
    mov cx, 5
.col:
    test al, 10h
    jz .no
    call ffw_dot
.no:
    shl al, 1
    add bx, [ffw_px]
    loop .col
    pop bx
    pop cx
    add dx, [ffw_py]
    loop .row
    pop bx
    pop dx
    pop si
    mov al, [si - 1]
    call ffw_gix
    mov ax, 6
    jnc .adv
    mov ax, 4
.adv:
    mul word [ffw_px]           ; (DX: restored below)
    add bx, ax
    mov dx, [ffw_doty]
    jmp short .ch
.r:
    ret

; ffw_gix - AL = a character -> AL = its glyph (0: a space, for one the font
; has not got), CF = 1 when it is a narrow one. Keeps everything else
ffw_gix:
    cmp al, 'a'
    jb .u
    cmp al, 'z'
    ja .u
    sub al, 20h
.u:
    sub al, 20h
    jb .sp
    cmp al, FSA_NGLYPH
    jb .ok
.sp:
    xor al, al
.ok:
    or al, al                   ; ' '
    jz .n
    cmp al, ',' - 20h
    je .n
    cmp al, '.' - 20h
    je .n
    cmp al, ':' - 20h
    je .n
    clc
    ret
.n:
    stc
    ret

; ffw_dotw - SI = a string -> AX = its width in dots. Keeps everything else
ffw_dotw:
    push si
    push cx
    xor cx, cx
.c:
    lodsb
    or al, al
    jz .r
    call ffw_gix
    jc .n
    add cx, 2
.n:
    add cx, 4
    jmp short .c
.r:
    mov ax, cx
    or ax, ax
    jz .z
    dec ax                      ; (no gap after the last)
.z:
    pop cx
    pop si
    ret

; ffw_dot - one dot into the band at pixel BX, row DX. Keeps every register
ffw_dot:
    push ax
    push bx
    push cx
    push dx
    push di
    mov ax, dx
    mul word [ffw_bs]
    mov di, bx
    shr di, 1
    shr di, 1
    shr di, 1
    add di, ax
    add di, ffw_band
    mov cl, bl
    and cl, 7
    mov bx, [ffw_dh]
    mov dx, bx
.k:
    mov ax, [ffw_drm]           ; the first row and the last...
    cmp dx, bx
    je .m
    cmp dx, 1
    je .m
    mov ax, [ffw_dm]            ; ...and those between
.m:
    shr ax, cl
    or [di], ah
    or [di + 1], al
    add di, [ffw_bs]
    dec dx
    jnz .k
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; THE PICTURE: the selected table's, as the spine unpacked it into the buffer
; (four planes for a colour desktop, one bit a pixel for the others), or a
; black box where there is none
; -----------------------------------------------------------------------------
ffw_pic:
    call ffw_thin
    FFW_SB
    mov si, [ffw_lay]
    mov dx, [es:bx + FFSB_PICH]
    or dx, dx
    jz .box
    mov cx, [es:bx + FFSB_PICW]
    mov bp, cx
    shr bp, 1
    shr bp, 1
    shr bp, 1                   ; BP = a row's bytes
    cmp byte [es:bx + FFSB_ART], FFK_VGA
    jne .mono
    mov ax, bp                  ; the step to the next plane: rows x bytes,
    push dx                     ; and bit 14: walk an armed clip (SPEC.md
    mul dx                      ; 5.4.3.6)
    pop dx
    mov di, ax
    or di, 4000h
    call .fit
    push ds
    pop es
    mov ax, [ffw_ox]
    add ax, FFW_PICX
    mov bx, [ffw_oy]
    call ffw_picy
    mov si, [si + L_PICW]
    sub si, cx
    jz .whole
    shr si, 1                   ; an EGA's is narrower than the card made for the
    push dx                     ; Hercules's: in its middle, black at each side
    push ax
    mov al, CBLACK
    call OSAPI_SET_COLOR
    pop ax
    add dx, bx
    dec dx
    call .side
    add ax, si
    push ax
    add ax, cx
    call .side
    pop ax
    pop dx
.whole:
    mov si, ffw_buf
    call OSAPI_GFX_BLITP
    jnc .r
    mov si, [ffw_lay]           ; refused (a display with no planes, a window
.box:                           ; across two displays): the box
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov ax, [ffw_ox]
    add ax, FFW_PICX
    mov cx, ax
    add cx, [si + L_PICW]
    dec cx
    mov bx, [ffw_oy]
    call ffw_picy
    mov dx, bx
    add dx, [si + L_PICH]
    dec dx
    call OSAPI_GFX_FILL
.r:
    ret
.side:                          ; SI pixels from AX, rows BX to DX. Keeps all
    push cx
    mov cx, ax
    add cx, si
    dec cx
    call OSAPI_GFX_FILL
    pop cx
    ret
.fit:                           ; a picture is the layout's box at most (a
    cmp dx, [si + L_PICH]       ; table's file is not ours to trust: no other
    jbe .fh                     ; size may reach the list beside it)
    mov dx, [si + L_PICH]
.fh:
    cmp cx, [si + L_PICW]
    jbe .fw
    mov cx, [si + L_PICW]
.fw:
    ret
.mono:
    call .fit
    mov ax, (CBLACK << 8) | CWHITE
    call OSAPI_GFX_BLIT1_PEN
    push ds
    pop es
    mov ax, [ffw_ox]
    add ax, FFW_PICX
    mov bx, [ffw_oy]
    call ffw_picy
    mov si, ffw_buf
    call OSAPI_GFX_BLIT1
    ret

; ffw_picy - BX, the content's top, to the picture's: its card's edges in. Keeps the rest
ffw_picy:
    add bx, [si + L_EDGE + 2 * FFWE_Y]
    inc bx
    inc bx
    ret

; ffw_thin - a 350-line desktop shows the 480-line picture with every fourth
; row left out (three rows in four is the pixel's shape, near enough): done
; once, in place, when the picture arrives. The block's rows follow
ffw_thin:
    FFW_SB
    test byte [es:bx + FFSB_FLAGS], FFSBF_EGA
    jz .r
    cmp byte [es:bx + FFSB_ART], FFK_VGA
    jne .r
    mov dx, [es:bx + FFSB_PICH]
    or dx, dx
    jz .r
    mov ax, [es:bx + FFSB_PICW]
    mov cl, 3
    shr ax, cl
    mov bp, ax                  ; BP = a row's bytes
    push es
    push bx
    push ds
    pop es
    mov si, ffw_buf
    mov di, si
    mov bh, 4                   ; planes
.p:
    xor bl, bl                  ; the row's number, mod 4
    mov ax, dx                  ; rows
.y:
    mov cx, bp
    inc bl
    test bl, 3
    jz .skip
    rep movsb
    jmp short .n
.skip:
    add si, cx
.n:
    dec ax
    jnz .y
    dec bh
    jnz .p
    pop bx
    pop es
    mov ax, dx                  ; rows kept: H - H / 4
    shr ax, 1
    shr ax, 1
    sub dx, ax
    mov [es:bx + FFSB_PICH], dx
    and byte [es:bx + FFSB_FLAGS], ~FFSBF_EGA ; (once a picture: the spine
.r:                             ; sets it again with the next)
    ret

; -----------------------------------------------------------------------------
; THE LIST: a row a table, its name and its best score, the selected one
; white on black. One opaque run a row
; -----------------------------------------------------------------------------
ffw_list:
    FFW_SB
    mov cl, [es:bx + FFSB_NTAB]
    xor ch, ch
    jcxz .hint
    call ffw_ltop               ; AL = the first table shown
.row:
    push ax
    push cx
    call ffw_lrow
    pop cx
    pop ax
    inc al
    mov ah, al
    sub ah, [ffw_top]
    cmp ah, FFW_LROWS
    jae .r
    loop .row
    FFW_SB
    cmp byte [es:bx + FFSB_NTAB], 1
    jne .r
.hint:                          ; one table is not an empty list: say so
    mov si, [ffw_lay]
    mov dx, [si + L_LP]
    shl dx, 1
    add dx, [si + L_LISTY]
    mov cx, [si + L_RX]
    add cx, 8
    FFW_SB
    mov di, ffw_s_none
    cmp byte [es:bx + FFSB_NTAB], 0
    je .h1
    mov di, ffw_s_chg           ; (what "Reload tables" waits for, where it is seen)
    cmp byte [es:bx + FFSB_MSG], FFSM_CHANGE
    je .h1
    mov di, ffw_s_oth
    cmp byte [es:bx + FFSB_MSG], FFSM_GAME
    je .h1
    mov di, ffw_s_one
.h1:
    mov si, [di]
    call ffw_text
    mov si, [ffw_lay]
    add dx, [si + L_LP]
    mov si, [di + 2]
    call ffw_text
.r:
    ret

; ffw_ltop - AL = the first table the list shows, so the selected one is in it
ffw_ltop:
    FFW_SB
    mov al, [es:bx + FFSB_SEL]
    sub al, FFW_LROWS - 1
    jae .t
    xor al, al
.t:
    mov [ffw_top], al
    ret

; ffw_lrow - AL = a table: its row, where it stands in the list
ffw_lrow:
    push ax
    call ffw_mkrow
    pop ax
    FFW_SB
    mov dx, (CWHITE << 8) | CBLACK
    cmp al, [es:bx + FFSB_SEL]
    jne .ink
    mov dx, (CBLACK << 8) | CWHITE
.ink:
    push dx
    sub al, [ffw_top]
    xor ah, ah
    mov si, [ffw_lay]
    mul word [si + L_LP]
    add ax, [si + L_LISTY]
    mov dx, ax
    mov cx, [si + L_RX]
    pop ax
    push ax                     ; the bar's head room: the font's capitals
    push cx                     ; stand on a cell's top row, and a white
    push dx                     ; letter against the bar's edge reads badly -
    mov al, ah                  ; so the row or two above take the ground's
    call OSAPI_SET_COLOR        ; colour too (one fill, beside the run's own
    mov ax, cx                  ; ground: no pixel twice)
    add ax, [ffw_ox]
    mov cx, ax
    push ax
    mov ax, FFW_LC
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add cx, ax
    dec cx
    pop ax                      ; (the bar's left again)
    add dx, [ffw_oy]
    mov bx, dx
    dec dx
    dec bx
    cmp word [si + L_LP], 10
    jb .hr
    dec bx
.hr:
    call OSAPI_GFX_FILL
    pop dx
    pop cx
    pop ax
    mov si, ffw_row
    jmp ffw_run

; ffw_rec - AL = a listed table -> ES:BX = its record in the settings
ffw_rec:
    FFW_SB
    push ax
    xor ah, ah
    push si
    mov si, ax
    mov al, [es:bx + si + FFSB_TIDX]
    pop si
    mov ah, FFYT_SIZE
    mul ah
    add bx, ax
    add bx, FFSB_CFG + FFY_TAB
    pop ax
    ret

; ffw_mkrow - AL = a table: [ffw_row] = a space, its name, its best score in
; figures at the right, a space
ffw_mkrow:
    call ffw_rec
    mov di, ffw_row
    mov cx, FFW_LC
.sp:
    mov byte [di], ' '
    inc di
    loop .sp
    mov byte [di], 0
    mov di, ffw_row + 1
    mov si, FFYT_NAME
    mov cx, 16
.nm:
    mov al, [es:bx + si]
    or al, al
    jz .best
    mov [di], al
    inc si
    inc di
    loop .nm
.best:
    mov ax, [es:bx + FFYT_BEST]
    mov dx, [es:bx + FFYT_BEST + 2]
    mov cx, ax
    or cx, dx
    jz .r
    call ffw_num                ; SI = its figures, CX = how many
    mov di, ffw_row - 1
    add di, FFW_LC
    sub di, cx
.cp:
    lodsb
    mov [di], al
    inc di
    loop .cp
.r:
    ret

; ffw_num - DX:AX in figures, a comma every three -> SI = them (NUL ended),
; CX = how many characters. Clobbers AX, BX, DX, DI
ffw_num:
    mov di, ffw_nbuf + 15
    mov byte [di], 0
    mov bx, 10
    xor cx, cx
.d:
    mov si, ax
    mov ax, dx
    xor dx, dx
    div bx
    xchg ax, si
    div bx                      ; SI:AX = the quotient, DX = a figure
    add dl, '0'
    dec di
    mov [di], dl
    mov dx, si
    inc cx
    mov si, ax
    or si, dx
    jz .done
    cmp cl, 3
    jne .d
    xor cx, cx
    dec di
    mov byte [di], ','
    jmp short .d
.done:
    mov si, di
    mov cx, ffw_nbuf + 15
    sub cx, di
    ret

; ffw_listhit - CX, DX = a press -> AL = the table whose row it is on, or
; CF = 1. Keeps CX, DX
ffw_listhit:
    mov si, [ffw_lay]
    mov ax, cx
    sub ax, [ffw_ox]
    sub ax, [si + L_RX]
    jb .no
    shr ax, 1
    shr ax, 1
    shr ax, 1
    cmp ax, FFW_LC
    jae .no
    mov ax, dx
    sub ax, [ffw_oy]
    sub ax, [si + L_LISTY]
    jb .no
    push dx
    xor dx, dx
    div word [si + L_LP]
    pop dx
    cmp ax, FFW_LROWS
    jae .no
    push ax
    call ffw_ltop
    pop ax
    add al, [ffw_top]
    FFW_SB
    cmp al, [es:bx + FFSB_NTAB]
    jae .no
    clc
    ret
.no:
    stc
    ret

; ffw_select - AL = the table selected now: the two rows that change (or the
; list, when it must scroll) and the read-out. The picture follows when the
; spine has read it (FFSH_NEWPIC)
ffw_select:
    FFW_SB
    mov ah, [es:bx + FFSB_SEL]
    mov [es:bx + FFSB_SEL], al
    and byte [es:bx + FFSB_FLAGS], ~FFSBF_PLAYED
    mov byte [es:bx + FFSB_ERR], 0
    push ax
    call ffw_clip
    pop ax
    jc .r
    mov cl, [ffw_top]
    push ax
    push cx
    call ffw_ltop
    pop cx
    pop ax
    cmp cl, [ffw_top]
    jne .all
    push ax
    mov al, ah                  ; the one that was
    call ffw_lrow
    pop ax
    call ffw_lrow
    jmp short .d
.all:
    call ffw_list
.d:
    call ffw_dmd
.r:
    ret

; -----------------------------------------------------------------------------
; THE READ-OUT, in the display's own font: the table's name (or the score of
; the game just played) over its best score. Composed into the band, put down
; once, red on black
; -----------------------------------------------------------------------------
ffw_dmd:
    mov si, [ffw_lay]
    mov word [ffw_bs], FFW_DBS
    mov ax, [si + L_DPY]
    mov [ffw_py], ax
    mov cx, FFW_DROWS
    mul cx
    push ax                     ; the band's rows
    call ffw_bclear
    mov word [ffw_px], 4
    mov word [ffw_dm], 0E000h
    mov word [ffw_drm], 0E000h
    mov ax, [si + L_DDH]
    mov [ffw_dh], ax
    FFW_SB
    cmp byte [es:bx + FFSB_NTAB], 0
    jne .tab
    mov si, ffw_s_dno1
    mov al, 2
    call .centre
    mov si, ffw_s_dno2
    mov al, 10
    call .centre
    jmp .put
.tab:
    ; THE BEST, AND UNDER IT THE PLAYER'S OWN: the last game's score with the letters it was
    ; given, or, before a game, the second best. With one score or none, what there is under
    ; the table's name or LAST
    mov al, [es:bx + FFSB_SEL]
    call ffw_rec
    mov ax, [es:bx + FFYT_BEST]
    mov dx, [es:bx + FFYT_BEST + 2]
    mov cx, ax
    or cx, dx
    jz .few
    call ffw_hi                 ; ES:BX = the rest of the three
    call ffw_last               ; CX:DI = the last score, CF = 1: no game yet
    jc .second
    cmp di, ax
    jne .own
    cmp cx, dx
    je .second
.own:
    mov ax, di
    mov dx, cx
    mov si, ffw_s_last
    cmp ax, [es:bx + 3]
    jne .o2
    cmp dx, [es:bx + 5]
    je .n2
.o2:
    cmp ax, [es:bx + 10]
    jne .two
    cmp dx, [es:bx + 12]
    jne .two
    add bx, 7
    jmp short .n2
.second:
    mov ax, [es:bx + 3]
    mov dx, [es:bx + 5]
    mov si, ffw_s_2nd
    mov cx, ax
    or cx, dx
    jz .few
.n2:
    add bx, 7
    call ffw_name
.two:                           ; SI = whose, DX:AX = the score, under the best
    mov bl, 10
    call .score
    mov bl, 2
    jmp short .best
.few:
    FFW_SB
    mov al, [es:bx + FFSB_SEL]
    test byte [es:bx + FFSB_FLAGS], FFSBF_PLAYED
    jz .name
    call ffw_last
    mov ax, di
    mov dx, cx
    mov si, ffw_s_last
    mov bl, 2
    call .score
    jmp short .l2
.name:
    call ffw_rec                ; the name, into the row (a run's is our DS's)
    mov di, ffw_row
    mov si, FFYT_NAME
    mov cx, 13
.nm:
    mov al, [es:bx + si]
    mov [di], al
    inc si
    inc di
    or al, al
    loopnz .nm
    mov byte [di], 0
    mov si, ffw_row
    mov al, 2
    call .centre
.l2:
    mov bl, 10
.best:
    push bx
    FFW_SB
    mov al, [es:bx + FFSB_SEL]
    call ffw_rec
    mov ax, [es:bx + FFYT_BEST]
    mov dx, [es:bx + FFYT_BEST + 2]
    mov cx, ax
    or cx, dx
    jnz .b1
    pop bx
    mov si, ffw_s_noscore
    mov al, 10
    call .centre
    jmp short .put
.b1:
    call ffw_hi
    mov si, ffw_s_best
    call ffw_name               ; whose it is; the word BEST when nobody said
    pop bx
    call .score
.put:
    mov ax, (CBLACK << 8) | CLRED
    call OSAPI_GFX_BLIT1_PEN
    mov si, [ffw_lay]
    push ds
    pop es
    mov ax, [ffw_ox]
    add ax, [si + L_RX]
    sub ax, 8                   ; (the list's margins are its own)
    mov bx, [ffw_oy]
    add bx, [si + L_EDGE + 2 * FFWE_D]
    inc bx                      ; (its frame, and the lamps' line)
    inc bx
    pop dx                      ; the rows
    mov si, ffw_band
    mov bp, FFW_DBS
    mov cx, FFW_DCOLS
    shl cx, 1
    shl cx, 1
    call OSAPI_GFX_BLIT1
    ret
.centre:                        ; SI = a line, AL = its dot row
    xor ah, ah
    mul word [ffw_py]
    mov dx, ax
    mov [ffw_doty], dx
    call ffw_dotw
    neg ax
    add ax, FFW_DCOLS
    jns .c1
    xor ax, ax
.c1:
    shr ax, 1
    shl ax, 1
    shl ax, 1
    mov bx, ax
    jmp ffw_dots
.score:                         ; SI = a label, DX:AX = a score, BL = the row:
    push si                     ; the label at the left, the figures at the
    push bx                     ; right - the figures alone if both do not fit
    call ffw_num                ; SI = the figures
    pop bx
    mov al, bl
    xor ah, ah
    mul word [ffw_py]
    mov dx, ax
    mov [ffw_doty], dx
    call ffw_dotw
    mov cx, ax                  ; CX = the figures' dots
    mov bx, FFW_DCOLS
    dec bx
    dec bx
    sub bx, ax
    shl bx, 1
    shl bx, 1
    push cx
    call ffw_dots
    pop cx
    pop si
    call ffw_dotw
    add ax, cx
    add ax, 8
    cmp ax, FFW_DCOLS
    ja .s1
    mov bx, 2 * 4
    mov dx, [ffw_doty]
    call ffw_dots
.s1:
    ret


; =============================================================================
; THE OPTIONS
; =============================================================================
; ffw_opts - the page: three columns under the marquee. Standard controls,
; read from the settings as they are drawn
ffw_opts:
    call ffw_oload
    mov si, ffw_s_osnd          ; the captions
    mov ax, FFW_C1
    call .cap
    mov si, ffw_s_odl
    mov ax, FFW_C2
    call .cap
    mov si, ffw_s_otilt
    mov ax, FFW_C3
    call .cap
    mov bx, ffw_rsnd
    xor di, di
    call os88ui_rad
    mov bx, ffw_cmus
    call os88ui_chk
    mov bx, ffw_rdl
    call os88ui_rad
    mov bx, ffw_cball
    call os88ui_chk
    mov bx, ffw_cfine
    mov di, [ffw_finefl]
    call os88ui_chk
    xor di, di
    mov bx, ffw_rtilt
    call os88ui_rad
    mov bx, ffw_cball5
    call os88ui_chk
    mov bx, ffw_ckeys
    call os88ui_chk
    call ffw_gkeys
    mov bx, ffw_btns
    mov al, 1
    call os88ui_btn
    mov si, [ffw_lay]
    mov dx, [si + L_STY]
    mov cx, FFW_C1
    mov si, ffw_s_ogrey
    cmp word [ffw_finefl], 0
    jne .say
    mov si, ffw_s_odone
.say:
    jmp ffw_text
.cap:                           ; SI = a caption, AX = its column: row 0
    push si
    mov si, [ffw_lay]
    mov dx, [si + L_OP]
    sub dx, 7
    sar dx, 1
    add dx, [si + L_OY]
    pop si
    mov cx, ax
    jmp ffw_text

; ffw_gkeys - the game's keys, two lines where there is room, as the box has them
ffw_gkeys:
    mov si, [ffw_lay]
    mov dx, [si + L_KEYY]
    mov cx, FFW_C1
    mov di, ffw_s_gk
    cmp byte [ffw_ckeys + OS88UI_CK_ON], 0
    je .set
    add di, 4
.set:
    mov si, [di]
    call ffw_text
    mov si, [ffw_lay]
    add dx, [si + L_LP]
    mov si, [di + 2]
    jmp ffw_text

; ffw_hi - ES:BX = the selected table's 17 bytes behind its best score (FFY_HI): the
; best's letters, and two times a score and its. Keeps the rest
ffw_hi:
    push ax
    push si
    FFW_SB
    mov al, [es:bx + FFSB_SEL]
    xor ah, ah
    mov si, ax
    mov al, [es:bx + si + FFSB_TIDX]
    mov ah, FFYH_SIZE
    mul ah
    add bx, ax
    add bx, FFSB_CFG + FFY_HI
    pop si
    pop ax
    ret

; ffw_name - ES:BX = three letters: SI = them as a word, or as it was when there are none
ffw_name:
    cmp byte [es:bx], 0
    je .r
    push ax
    mov ax, [es:bx]
    mov si, ffw_s_who
    mov [si], ax
    mov al, [es:bx + 2]
    mov [si + 2], al
    pop ax
.r:
    ret

; ffw_last - CX:DI = the last game's score; CF = 1: there was none. Keeps the rest
ffw_last:
    push bx
    FFW_SB
    mov di, [es:bx + FFSB_LAST]
    mov cx, [es:bx + FFSB_LAST + 2]
    test byte [es:bx + FFSB_FLAGS], FFSBF_PLAYED
    pop bx
    jnz .r                      ; (CF = 0)
    stc
.r:
    ret

; ffw_oload - the controls' states, from the settings and the card
ffw_oload:
    FFW_SB
    mov al, [es:bx + FFSB_CFG + FFY_SND]
    xor si, si
.s:
    cmp al, [ffw_sndmap + si]
    je .s1
    inc si
    cmp si, 3
    jb .s
    xor si, si
.s1:
    mov [ffw_rsnd + OS88UI_RD_SEL], si
    mov al, [es:bx + FFSB_CFG + FFY_MUS]
    mov [ffw_cmus + OS88UI_CK_ON], al
    mov al, [es:bx + FFSB_CFG + FFY_DLINE]
    xor ah, ah
    cmp ax, [ffw_rdl + OS88UI_RD_N] ; (ffw_origin's: the card's ways, and one)
    jb .d1
    xor al, al
.d1:
    mov [ffw_rdl + OS88UI_RD_SEL], ax
    mov al, [es:bx + FFSB_CFG + FFY_SET]
    mov cl, al
    call ffw_ball               ; (what will happen, whoever chose it)
    mov [ffw_cball + OS88UI_CK_ON], al
                                ; A BOX'S STATE IS 0 OR 1 (os88ui.inc turns it with an XOR):
    mov al, FFS_FINE            ; one left as its bit in the record, a 2, a 16, could
    call .one                   ; not be taken off again
    mov [ffw_cfine + OS88UI_CK_ON], al
    mov al, FFYO_BALL5
    call .one
    mov [ffw_cball5 + OS88UI_CK_ON], al
    mov al, FFYO_KEYS2
    call .one
    mov [ffw_ckeys + OS88UI_CK_ON], al
    mov al, cl
    xor si, si                  ; the tilt: strict, normal, loose
    test al, FFYO_STRICT
    jnz .t
    inc si
    test al, FFYO_LOOSE
    jz .t
    inc si
.t:
    mov [ffw_rtilt + OS88UI_RD_SEL], si
    mov word [ffw_finefl], 0
    test byte [es:bx + FFSB_FLAGS], FFSBF_NOFINE
    jnz .nofine                 ; (...and on an EGA)
    cmp byte [es:bx + FFSB_CARD], FFK_VGA ; the fine scroll is the 6845
    jne .r                      ; cards' (FLIPPER-SPEC 8.3): greyed on a VGA
.nofine:
    mov word [ffw_finefl], OS88UI_DIS
    mov byte [ffw_cfine + OS88UI_CK_ON], 0
.r:
    jmp ffw_place               ; (the display's rows may have changed)
.one:                           ; AL = a bit: AL = 1 where the record (CL) has it, or 0
    and al, cl
    cmp al, 1
    sbb al, al
    inc al
    ret

; -----------------------------------------------------------------------------
; THE BALL'S RATE (FLIPPER-SPEC 101). ffw_ball - AL = a record's FFY_SET: AL = FFS_RATE2
; when the ball goes at every refresh with it on this machine, or 0. Keeps the rest
; -----------------------------------------------------------------------------
ffw_ball:
    test al, FFYO_HALF
    jnz .no
    and al, FFS_RATE2
    jnz .r
    call ffw_fast
    mov al, FFS_RATE2
    jnc .r
.no:
    xor al, al
.r:
    ret

; ffw_rate - what a launch is told of it: FFSB_RATE's two bytes. Clobbers AX, BX, ES
ffw_rate:
    FFW_SB
    mov al, [es:bx + FFSB_CFG + FFY_SET]
    call ffw_ball
    mov ah, 0
    cmp word [ffw_cal], FFW_QUICK
    ja .s
    mov ah, FFYO_QUICK
.s:
    mov [es:bx + FFSB_RATE], ax
    ret

; ffw_fast - CF = 0: this machine holds the ball at every refresh on this card: a 286
; and up, or a test's count (ffw_speed) no higher than the card's. Keeps every register
%if FFS_RATE2 != 1
 %error "the ball's box is FFS_RATE2 as it stands"
%endif
FFW_QUICK   equ 3500            ; ...and one that halves every step at half refresh
ffw_fastn:  dw 2260, 2900, 2900 ; by FFK_*: the VGA, the CGA, the Hercules
ffw_fast:
    push ax
    push bx
    push es
    cmp word [ffw_cal], 0
    jne .known
    mov word [ffw_cal], 1
    call OSAPI_CPU_INFO
    cmp al, CPU_286
    jae .known
    call ffw_speed
.known:
    FFW_SB
    mov bl, [es:bx + FFSB_CARD]
    xor bh, bh
    cmp bl, FFK_HERC            ; (0FFh: nothing plays here)
    ja .no
    shl bx, 1
    mov ax, [ffw_fastn + bx]
    cmp ax, [ffw_cal]
    jmp short .r
.no:
    stc
.r:
    pop es
    pop bx
    pop ax
    ret

; ffw_speed - [ffw_cal] = THE TEST: PIT counts for sixteen rounds of what a frame's
; work is made of - a signed multiply, bytes of memory put together, a jump and a call -
; the least of eight runs (a tick, another task's turn). ONE multiply: a V20 has them at
; a third of the price, and with two of them it was called quicker than the game finds
; it (FLIPPER-SPEC 101.2). A run is some 4 ms on a 4.77 MHz 8088. Keeps every register
FFW_RUNS    equ 8
ffw_speed:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov di, 0FFFFh              ; DI = the least
    mov byte [ffw_runs], FFW_RUNS
.run:
    call pit_now
    push ax
    mov si, 16
.w:
    mov bx, ffw_ltall           ; (bytes that are the same every time)
    mov cx, 8
.m:
    mov al, [bx]
    and al, [bx + 1]
    or al, [bx + 2]
    inc bx
    shl al, 1
    jc .o
    mov [ffw_ny], al
.o:
    loop .m
    mov ax, 11585
    imul word [ffw_nx]
    call .far
    dec si
    jnz .w
    call pit_now
    pop bx
    sub ax, bx                  ; (a run is far under a word of counts)
    cmp ax, di
    jae .next
    mov di, ax
.next:
    dec byte [ffw_runs]
    jnz .run
    mov [ffw_cal], di
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.far:
    shl ax, 1
    rcl dx, 1
    mov [ffw_ny], dx
    ret
%include "os88pit.inc"

; ffw_ostore - the settings, from the controls' states
ffw_ostore:
    FFW_SB
    mov si, [ffw_rsnd + OS88UI_RD_SEL]
    mov al, [ffw_sndmap + si]
    mov [es:bx + FFSB_CFG + FFY_SND], al
    mov al, [ffw_cmus + OS88UI_CK_ON]
    mov [es:bx + FFSB_CFG + FFY_MUS], al
    mov al, [ffw_rdl + OS88UI_RD_SEL]
    mov [es:bx + FFSB_CFG + FFY_DLINE], al
    mov al, [es:bx + FFSB_CFG + FFY_SET] ; THE BALL'S BOX: not touched, what is kept
    mov ah, al                  ; stands (a file's yes from another machine too)
    call ffw_ball
    and ah, FFS_RATE2 | FFYO_HALF
    mov cl, [ffw_cball + OS88UI_CK_ON] ; (0 or FFS_RATE2)
    cmp al, cl
    je .b
    xor ax, ax                  ; clicked to what the machine would choose: the
    call ffw_ball               ; machine's again
    cmp al, cl
    je .b
    mov ah, FFS_RATE2           ; ...or the player's own yes, or no
    or cl, cl
    jnz .b
    mov ah, FFYO_HALF
.b:
    mov al, ah
    mov ah, [es:bx + FFSB_CFG + FFY_SET] ; (a greyed box says nothing: what is kept is
    cmp word [ffw_finefl], 0    ; for the next machine)
    jne .f1
    mov ah, [ffw_cfine + OS88UI_CK_ON]
    or ah, ah
    jz .f1
    mov ah, FFS_FINE
.f1:
    and ah, FFS_FINE
    or al, ah
    cmp byte [ffw_cball5 + OS88UI_CK_ON], 0
    je .b5
    or al, FFYO_BALL5
.b5:
    cmp byte [ffw_ckeys + OS88UI_CK_ON], 0
    je .k2
    or al, FFYO_KEYS2
.k2:
    mov si, [ffw_rtilt + OS88UI_RD_SEL]
    or al, [ffw_tiltmap + si]
    mov [es:bx + FFSB_CFG + FFY_SET], al
    mov byte [ffw_dirty], 1
    ret

; ffw_ohit - a press at CX, DX on the options: the control under it takes it
; and draws its own change (os88ui.inc: two rows of a group, a box's mark)
ffw_ohit:
    mov bx, ffw_rsnd
    call os88ui_radhit
    jnc .rad
    mov bx, ffw_rdl
    call os88ui_radhit
    jnc .rad
    mov bx, ffw_rtilt
    call os88ui_radhit
    jnc .rad
    mov bx, ffw_cmus
    call os88ui_chkhit
    jnc .ours
    mov bx, ffw_cball
    call os88ui_chkhit
    jnc .ours
    mov bx, ffw_cball5
    call os88ui_chkhit
    jnc .ours
    mov bx, ffw_ckeys
    call os88ui_chkhit
    jnc .keys
    cmp word [ffw_finefl], 0    ; (a greyed box takes no press)
    jne .r
    mov bx, ffw_cfine
    call os88ui_chkhit
    jc .r
.keys:
    call ffw_gkeys              ; (the lines that name them)
.ours:
    call ffw_ostore
.r:
    ret
.rad:
    jz .ours                    ; (the pick moved)
    ret

; ffw_okey - SI = a control's key record's proc: a letter is a press on its
; control
ffw_okey:
    push si
    call ffw_clip
    pop si
    jc .r
    call si
    call ffw_ostore
.r:
    ret
ffw_k_snd:                      ; S: the next device
    mov bx, ffw_rsnd
ffw_k_rad:
    mov si, [bx + OS88UI_RD_SEL]
    mov ax, si
    inc ax
    cmp ax, [bx + OS88UI_RD_N]
    jb .s
    xor ax, ax
.s:
    mov [bx + OS88UI_RD_SEL], ax
    call os88ui_raddot          ; the row that lost the pick: its dot...
    mov si, ax
    jmp os88ui_raddot           ; ...and the one that has it (SPEC.md 13.17.4)
ffw_k_dl:                       ; D: the display's lines
    mov bx, ffw_rdl
    jmp short ffw_k_rad
ffw_k_mus:                      ; M
    mov bx, ffw_cmus
ffw_k_chk:
    xor byte [bx + OS88UI_CK_ON], 1
    xor di, di
    jmp os88ui_chkmark
ffw_k_ball:                     ; B
    mov bx, ffw_cball
    jmp short ffw_k_chk
ffw_k_fine:                     ; F
    cmp word [ffw_finefl], 0
    jne ffw_k_none
    mov bx, ffw_cfine
    jmp short ffw_k_chk
ffw_k_none:
    ret
ffw_k_tilt:                     ; T
    mov bx, ffw_rtilt
    jmp short ffw_k_rad
ffw_k_five:                     ; G: the balls a game
    mov bx, ffw_cball5
    jmp short ffw_k_chk
ffw_k_keys:                     ; K
    mov bx, ffw_ckeys
    call ffw_k_chk
    jmp ffw_gkeys

; =============================================================================
; DATA
; =============================================================================
ffw_ltall:                      ; a 480-line desktop: a square pixel
    dw 6, 5, 0201h
    dw 208, 144, 176
    dw 81, 11
    dw 4, 3
    dw 263
    dw 66, 16, 188, 8
    dw 52, 4, 4
    FFW_EDGES 54, 60, 272, 139, 146, 226, 234, 254, 259, 275, FFSH_HT, 154
ffw_lmid:                       ; 350 lines, and the Hercules's 348
    dw 4, 3, 0101h
    dw 152, 160, 192
    dw 57, 10
    dw 3, 2
    dw 198
    dw 42, 13, 150, 7
    dw 50, 3, 2
    FFW_EDGES 36, 40, 196, 108, 112, 173, 177, 193, 196, 208, FFSH_HM, 170
ffw_lshort:                     ; 200 lines: a pixel 2.4 tall. A dot is two
    dw 2, 2, 0100h              ; rows and both lit: one lit row in two was
                                ; a logo of dashes, too faint to read
    dw 96, 192, 224
    dw 34, 9
    dw 2, 2
    dw 145
    dw 20, 13, 108, 6
    dw 46, 3, 2
    FFW_EDGES 18, 20, 120, 81, 84, 126, 129, 141, 143, 154, FFSH_HS, 202
%if ($ - ffw_ltall) != 3 * L_SIZE
 %error "a layout is not L_SIZE"
%endif

ffw_edges:  dw 0, 6, 602, FFW_W ; every layout's: the content, the cards, and the buttons
            dw FFW_BX2, FFW_BX2 + FFW_BW2, FFW_BX0, FFW_BX0 + FFW_BW0, FFW_BX1, FFW_BX1 + FFW_BW1

%macro FFWA 5
    db %1, %2, %3, %4, %5
%endmacro
%macro FFWA_CARD 6              ; a card's edge and its shadow, and the ground in the two
    FFWA FFWA_FRAME, %1, FFWE_Y, %2, %3 ; corners a shadow leaves: its left, right, foot,
    FFWA FFWA_PAT, %2, FFWE_Y, %5, FFWE_Y + FFWE_SH ; and its left's, right's and foot's shadow
    FFWA FFWA_BLACK, %2, FFWE_Y + FFWE_SH, %5, %6
    FFWA FFWA_PAT, %1, %3, %4, %6
    FFWA FFWA_BLACK, %4, %3, %2, %6
%endmacro
ffw_owhite:                     ; the options' page
    FFWA FFWA_WHITE, FFWE_0, FFWE_M, FFWE_W, FFWE_H
    db 0
ffw_alist:
    FFWA FFWA_PAT, FFWE_0, FFWE_M, FFWE_W, FFWE_Y
    FFWA FFWA_PAT, FFWE_0, FFWE_Y, FFWE_L, FFWE_H
    FFWA_CARD FFWE_L, FFWE_P, FFWE_PB, FFWE_L + FFWE_SH, FFWE_P + FFWE_SH, FFWE_PB + FFWE_SH ; the picture's
    FFWA FFWA_EDGE + FFWA_IN, FFWE_L, FFWE_Y, FFWE_P, FFWE_PB
    FFWA FFWA_PAT, FFWE_L, FFWE_PB + FFWE_SH, FFWE_P + FFWE_SH, FFWE_H
    FFWA FFWA_PAT, FFWE_P + FFWE_SH, FFWE_Y, FFWE_C, FFWE_H
    FFWA_CARD FFWE_C, FFWE_R, FFWE_LB, FFWE_C + FFWE_SH, FFWE_R + FFWE_SH, FFWE_LB + FFWE_SH ; the list's
    FFWA FFWA_WHITE + FFWA_IN, FFWE_C, FFWE_Y, FFWE_R, FFWE_LB
    FFWA FFWA_FRAME + FFWA_IN2, FFWE_C, FFWE_Y, FFWE_R, FFWE_LB
    FFWA FFWA_PAT, FFWE_R + FFWE_SH, FFWE_Y, FFWE_W, FFWE_LB + FFWE_SH
    FFWA FFWA_PAT, FFWE_R, FFWE_LB + FFWE_SH, FFWE_W, FFWE_H
    FFWA FFWA_PAT, FFWE_C, FFWE_LB + FFWE_SH, FFWE_R, FFWE_D
    FFWA FFWA_FRAME, FFWE_C, FFWE_D, FFWE_R, FFWE_DB ; the read-out's
    FFWA FFWA_YELLOW + FFWA_IN, FFWE_C, FFWE_D, FFWE_R, FFWE_DB
    FFWA FFWA_PAT, FFWE_C, FFWE_DB, FFWE_R, FFWE_B
    FFWA FFWA_PAT, FFWE_C, FFWE_B, FFWE_B2, FFWE_BB ; between the buttons
    FFWA FFWA_PAT, FFWE_B2E, FFWE_B, FFWE_B0, FFWE_BB
    FFWA FFWA_PAT, FFWE_B0E, FFWE_B, FFWE_B1, FFWE_BB
    FFWA FFWA_PAT, FFWE_B1E, FFWE_B, FFWE_R, FFWE_BB
    FFWA FFWA_PAT, FFWE_C, FFWE_BB, FFWE_R, FFWE_S
    FFWA FFWA_EDGE + FFWA_OUT, FFWE_B1, FFWE_B, FFWE_B1E, FFWE_BB ; between Play and its ring
    FFWA FFWA_FRAME, FFWE_C, FFWE_S, FFWE_R, FFWE_SB ; the status line's
    FFWA FFWA_WHITE + FFWA_IN, FFWE_C, FFWE_S, FFWE_R, FFWE_SB
    FFWA FFWA_PAT, FFWE_C, FFWE_SB, FFWE_R, FFWE_H
    db 0

ffw_s_logo: db 'FLOPPY FLIPPER', 0
ffw_s_cap:  db 'Tables on this disk', 0
ffw_s_one:  dw ffw_s_one1, ffw_s_one2
ffw_s_none: dw ffw_s_non1, ffw_s_non2
ffw_s_chg:  dw ffw_s_chg1, ffw_s_chg2
ffw_s_oth:  dw ffw_s_oth1, ffw_s_oth2
ffw_s_one1: db 'The one table on this disk.', 0
ffw_s_one2: db 'Others come on other disks.', 0
ffw_s_non1: db 'No table is on this disk.', 0
ffw_s_non2: db 'Put another in, then Reload.', 0
ffw_s_chg1: db 'Ready for another disk: put', 0
ffw_s_chg2: db 'it in, then Reload again.', 0
ffw_s_oth1: db 'NOT RELOADED: this disk has', 0
ffw_s_oth2: db 'no game, or another version.', 0
ffw_s_keys: db 'Enter plays.  O: options.  R: reload tables', 0
ffw_s_notab: db 'A table is a file: its name ends in .FFT', 0
ffw_s_read: db 'Reading the disk...                            ', 0
%if $ - ffw_s_read != 47 + 1
 %error "a sentence's 47 characters: the CGA's card holds no more"
%endif
ffw_s_needs: db 'Reload tables needs '
ffw_s_need: db '000K free, has '
ffw_s_has:  db '000K', 0
ffw_s_bests: db 'Best score', 0
ffw_msgs:   dw ffw_m1, ffw_m2, ffw_m3, ffw_m4, ffw_m5, ffw_m6, ffw_m7
%if ($ - ffw_msgs) != 2 * FFSM_N
 %error "a sentence for each FFSM_*"
%endif
ffw_m1:     db 'Change the disk now, then Reload tables again', 0
ffw_m2:     db "Put the game's own disk in, then Reload tables", 0
ffw_m3:     db 'No disk to read: put one in, then Reload tables', 0
ffw_m4:     db 'A table here is damaged, or of another version', 0
ffw_m5:     db "Scores are written when the game's disk is back", 0
ffw_m6:     db "Scores unsaved! Game's disk in, close again", 0
ffw_m7:     db 'The game could not be read off its disk', 0
ffw_s_nodisp: db 'No display here can run the game.', 0
ffw_s_last: db 'LAST', 0
ffw_s_best: db 'BEST', 0
ffw_s_2nd:  db '2ND', 0
ffw_s_who:  db 0, 0, 0, 0       ; (a name: ffw_name)
ffw_s_noscore: db 'NO SCORE YET', 0
ffw_s_dno1: db 'NO TABLE', 0
ffw_s_dno2: db 'ON THIS DISK', 0
ffw_s_osnd: db 'Sound', 0
ffw_s_odl:  db 'The dot display', 0
ffw_s_otilt: db 'Tilt', 0
ffw_s_gk:   dw ffw_s_gk1, ffw_s_gk2, ffw_s_gk3, ffw_s_gk4
ffw_s_gk1:  db 'In the game:  the Shift keys (or Z and /) flip.  Space: the plunger. ', 0
ffw_s_gk2:  db 'The arrows nudge.  P pauses.  R: a new game.  Esc or F: back here.   ', 0
ffw_s_gk3:  db 'In the game:  the Shift keys (or arrows) flip.  Space: the plunger.  ', 0
ffw_s_gk4:  db 'Z, / and Up nudge.  P pauses.  R: a new game.  Esc or F: back here.  ', 0
%if ffw_s_gk3 - ffw_s_gk2 != ffw_s_gk2 - ffw_s_gk1 || ffw_s_gk4 - ffw_s_gk3 != ffw_s_gk2 - ffw_s_gk1
 %error "a line of keys is drawn over the other set's"
%endif
ffw_s_ogrey: db 'Greyed: not on this display.  '
ffw_s_odone: db 'Enter: done', 0

ffw_ablines: dw ffw_ab1, ffw_ab2, ffw_ab3, ffw_ab4, ffw_ab5, 0
ffw_ab1:    db 'Floppy Flipper', 0
ffw_ab2:    db 'Pinball for os8088', 0
ffw_ab3:    db 'A table is a file beside the game', 0
ffw_ab4:    db 0
ffw_ab5:    db 'Contributed by Elendilon', 0

; the buttons: one record, aimed at the page's (ffw_place)
    OS88UI_BTNREC ffw_btns, ffw_brects, ffw_blab0, ffw_bflg0, 3
ffw_brects: times 12 dw 0
ffw_blab0:  dw ffw_s_bopt, ffw_s_bplay, ffw_s_bload
ffw_blab1:  dw ffw_s_bdone
ffw_bflg0:  dw 0, OS88UI_DEF, 0
ffw_bflg1:  dw OS88UI_DEF
ffw_s_bopt: db 'Options', 0
ffw_s_bplay: db 'Play', 0
ffw_s_bload: db 'Reload tables', 0
ffw_s_bdone: db 'Done', 0

; the options' controls (os88ui.inc's records)
ffw_rsnd:
    dw 0, 0, 0, 0
    dw ffw_rsnd_i, 3, 0
ffw_rsnd_p: dw 0, 0             ; (the pitch: ffw_crect's caller's, below)
ffw_rsnd_i: dw ffw_s_snd0, ffw_s_snd1, ffw_s_snd2
ffw_s_snd0: db 'AdLib, if fitted', 0
ffw_s_snd1: db 'PC speaker', 0
ffw_s_snd2: db 'No sound', 0
ffw_sndmap: db 0, 1, 3          ; ffsnd.inc's FS_M_AUTO, FS_M_SPK, FS_M_OFF (the
                                ; spine holds these to it)
ffw_cmus:
    dw 0, 0, 0, 0
    dw ffw_s_mus
    db 0, 0
ffw_s_mus:  db 'Music', 0
ffw_rdl:
    dw 0, 0, 0, 0
    dw ffw_rdl_i, 2, 0
ffw_rdl_p:  dw 0, 0
ffw_rdl_i:  dw ffw_s_dlt, ffw_s_dl0, ffw_s_dl1, ffw_s_dl2
ffw_s_dlt:  db "The table's choice", 0
ffw_s_dl0:  db 'Every line', 0
ffw_s_dl1:  db 'Every other line', 0
ffw_s_dl2:  db 'One line in three', 0
ffw_cball:
    dw 0, 0, 0, 0
    dw ffw_s_ball
    db 0, 0
ffw_s_ball: db 'Ball every refresh', 0
ffw_cfine:
    dw 0, 0, 0, 0
    dw ffw_s_fine
    db 0, 0
ffw_s_fine: db 'Fine scroll', 0
ffw_rtilt:
    dw 0, 0, 0, 0
    dw ffw_rtilt_i, 3, 0
ffw_rtilt_p: dw 0, 0
ffw_rtilt_i: dw ffw_s_ti0, ffw_s_ti1, ffw_s_ti2
ffw_s_ti0:  db 'Strict', 0
ffw_s_ti1:  db 'Normal', 0
ffw_s_ti2:  db 'Loose', 0
ffw_tiltmap: db FFYO_STRICT, 0, FFYO_LOOSE
ffw_cball5:
    dw 0, 0, 0, 0
    dw ffw_s_ball5
    db 0, 0
ffw_s_ball5: db 'Five balls a game', 0
ffw_ckeys:
    dw 0, 0, 0, 0
    dw ffw_s_ckeys
    db 0, 0
ffw_s_ckeys: db 'The arrows flip', 0
ffw_okeys:                      ; a letter, its proc
    db 's'
    dw ffw_k_snd
    db 'm'
    dw ffw_k_mus
    db 'd'
    dw ffw_k_dl
    db 'b'
    dw ffw_k_ball
    db 'f'
    dw ffw_k_fine
    db 't'
    dw ffw_k_tilt
    db 'g'
    dw ffw_k_five
    db 'k'
    dw ffw_k_keys
    db 0

%include "ffshart.inc"          ; the font (tools/ffshart.py)

%define OS88UI_ABOUT
%define OS88UI_ABDISMISS
%define OS88UI_NOBTNINIT        ; the press, the drag and the release are
%define OS88UI_CHK              ; handed in by the spine's thunks
%define OS88UI_RAD
%include "os88ui.inc"
%if (ffw_rsnd_p - ffw_rsnd) != OS88UI_RD_PITCH || (ffw_rdl_p - ffw_rdl) != OS88UI_RD_PITCH || (ffw_rtilt_p - ffw_rtilt) != OS88UI_RD_PITCH
 %error "a radio group's record is not os88ui.inc's"
%endif

; --- state, and the two buffers: zeros in the image (the part is packed) ------
ffw_sbo:    dw 0                ; the spine's block, for this verb's length:
ffw_sbs:    dw 0                ; its offset and its segment (adjacent: LES)
ffw_win:    dw 0
ffw_ox:     dw 0                ; the content's origin
ffw_oy:     dw 0
ffw_lay:    dw ffw_ltall
ffw_bs:     dw 0                ; the band: its stride
ffw_px:     dw 0                ; a dot: its pitch, its lit pixels and rows
ffw_py:     dw 0
ffw_dm:     dw 0
ffw_drm:    dw 0
ffw_dh:     dw 0
ffw_doty:   dw 0                ; the line being set: its first row
ffw_finefl: dw 0                ; the fine scroll's box: OS88UI_DIS on a VGA
ffw_cal:    dw 0                ; the speed test's count (0: not run yet)...
ffw_nx:     dw 11585            ; ...and its own words
ffw_ny:     dw 0
ffw_runs:   db 0
ffw_page:   db 0
ffw_top:    db 0                ; the first table the list shows
ffw_abon:   db 0
ffw_dirty:  db 0                ; a setting changed since the last write
ffw_lc:     dw 0                ; the layout's list, in characters, and read-out, in dots
ffw_dc:     dw 0
ffw_row:    times FFW_LCMAX + 2 db 0 ; a list row, a sentence
ffw_nbuf:   times 16 db 0
    align 2, db 0
ffw_band:   times FFW_BS * 54 + 4 db 0 ; the marquee's band, and the read-out's
ffw_buf:    times FFSH_BUFSZ db 0   ; a table's first sectors, then its picture
ffw_end:
%if FFW_DBS * FFW_DROWS * 4 > FFW_BS * 54
 %error "the read-out's band is bigger than the marquee's"
%endif
%if FSA_PICMAX + FFSH_HEADB > FFSH_BUFSZ
 %error "FFSH_BUFSZ does not hold the biggest picture and a read"
%endif
