; =============================================================================
; os8088 - apps/muswire/muswire.asm
;
; MUSIC WIRE - the online music library (SPEC.md 147).
;
; A window that searches, browses and downloads ProTracker modules from The
; Mod Archive through the proxy on os8088.com, drawn in the manner of a 2004
; music store: a metal bar with three transport buttons, a yellow LCD and a
; search field; a source list (STORE, GENRES, LIBRARY); a striped song list;
; a detail strip; a status line with the page buttons. Play plays a song IN the window,
; from memory, with Tracker's replayer and ring stream included (mwplay.inc,
; SPEC.md 147.11). Music Wire is a Wire program: on no OS disk (147.10).
;
; --- THE HTTP CLIENT IS THE WIRE'S (SPEC.md 147.1) ---------------------------
; apps/thewire/wrhttp.inc is %included UNCHANGED, and this package supplies
; every name it reads - mwnet.inc says which and how. A list (MWL1) or a song
; (MWI1) is the client's WK_CAT kind into ONE claim, [mw_lseg]; a module is
; its WK_ARC kind, whose bytes go one at a time to mwnet.inc's wr_afeed: a
; sector-aligned claim, [mw_gseg], that the worker fills and the UI task writes out
; through the file API each time it is full - The Wire's archive pause
; (wrarc.inc), with a piece of a file where The Wire has an entry.
;
; --- THE DIVISION IS THE WIRE'S (SPEC.md 20.6 rule 7, 92.5) ------------------
; A worker may not claim, touch a file or open a dialog; the UI task does
; those, the worker opens, sends and drains, and between them is [wr_wake],
; written LAST. The worker's one drawing is the LCD (wr_dstat), under the
; lock, gated by OSAPI_WM_OBSCURED in wr_nshow.
;
; --- EVERYTHING OFF THE WIRE IS HOSTILE (SPEC.md 147.2) ----------------------
; Every count is bounded by the claim it lands in (the client's own checks,
; and wr_afeed's), a list whose length is not 16+64N is refused, and every
; text field is clamped to 0x20..0x7E as it is composed (mw_fput).
;
; Every proc is a near proc with a near `ret`; ES is KERNEL_SEG on the way
; into a callback (SPEC.md 20.1).
; =============================================================================

%include "os88api.inc"
%include "netpkg.inc"               ; the driver's own header (SPEC.md 20.11)
%include "sndpkg.inc"               ; ...and SOUND.DRV's (147.12)

; --- TRACKER'S REPLAYER AND STREAM, INCLUDED (SPEC.md 147.11) ----------------
; Their bss is declared through Tracker's own macros, into an accumulator of
; its own that comes FIRST in our bss: the client's zeroed block follows it
; (WR_ZERO, below). TRK_VSH 2 is Tracker's shipped volume table, and
; TRK_STREAM_ONLY leaves out what is Tracker's face (trkring.inc).
%define TRK_VSH 2
%define TRK_STREAM_ONLY
%assign TRK_BSS 0
%macro TRKB 1
%1 equ os88_image_end + TRK_BSS
%assign TRK_BSS TRK_BSS + 1
%endmacro
%macro TRKW 1
%1 equ os88_image_end + TRK_BSS
%assign TRK_BSS TRK_BSS + 2
%endmacro
%macro TRKBUF 2
%1 equ os88_image_end + TRK_BSS
%assign TRK_BSS TRK_BSS + (%2)
%endmacro
%include "trkring.inc"              ; the stream's numbers

    OS88_HEADER 'Music Wire', mw_entry, OS88_F_ICON, OS88_STACK_384 | OS88_HIGH | OS88_HIGHMEM
                                ; MIDIRack's 384 (147.12): the sequencer,
                                ; a voice and SOUND.DRV's verb are its depth.
                                ; Over The Wire's 192 in any case: this
                                ; worker's status repaint is a two-line LCD
                                ; with a bar (wr_dstat -> mw_lcdtext ->
                                ; mw_fput/mw_text -> OSAPI_FONT_RUN), a
                                ; level deeper than a status cell, over the
                                ; same ~126 bytes of ETHER.DRV socket verb
                                ; and the 64-byte interrupt floor (SPEC.md 8.5)
    OS88_ICON16
%include "mwicon.inc"               ; build/, from docs/muswire/design/
                                    ; muswire-icon-16.png (tools/os88mwicon.py)
    OS88_ICON16_END

; =============================================================================
; GEOMETRY (SPEC.md 147.6) - content-relative, the content width fixed
;
; The content origin is 8-aligned (SPEC.md 11.94), so every x below that is a
; multiple of 8 is a single-store font_run pen. Three layouts, chosen from
; the content box's HEIGHT at every geometry pass (mw_geom):
;
;   MWL_FULL    >= 360 rows (VGA, VESA): 16-pixel rows, the three-line strip
;               with the 32x32 note at its left
;   MWL_MID     >= 200 rows (EGA, Hercules): 12-pixel rows, a two-line strip
;   MWL_COMPACT below (CGA): 10-pixel rows, no source list - a `Store:`
;               chooser - the LCD one inverted pill, and a one-line strip
;
; The row pitch, the column header's height and the strip's and the status
; line's are the layout's (mw_laytab), read into [mw_rp] [mw_hh] by mw_geom.
; =============================================================================
MW_CW       equ 560                 ; content width, every adapter
MW_FRW      equ MW_CW + 2
MW_HVGA     equ 419                 ; frame heights for OS88_PREFER: content
MW_HHERC    equ 299                 ; 400, 280 and 128
MW_HCGA     equ 147

MWL_FULL    equ 0
MWL_MID     equ 1
MWL_COMPACT equ 2
MW_HFULL    equ 360                 ; the two thresholds
MW_HMID     equ 200

MW_BARH     equ 44                  ; the metal bar (FULL, MID)
MW_CBARH    equ 14                  ; ...and the compact face's top band
MW_SRCW     equ 144                 ; the source list's width: 18 cells
MW_SBW      equ 16                  ; a scroll bar: two cells, so the text
                                    ; beside it stays on the byte grid
MW_SBX      equ MW_CW - MW_SBW      ; the song list's bar, 544
MW_DTX      equ 48                  ; the strip's text pen, right of the note
MW_DCELLS   equ 46                  ; ...and its cells (48..415)
MW_CDCELLS  equ 48                  ; the compact strip's (8..391)
MW_BTX1     equ 424                 ; the strip's two buttons
MW_BTX2     equ 551

; --- the LCD (FULL, MID) -----------------------------------------------------
MW_LCX1     equ 112
MW_LCX2     equ 383
MW_LCY1     equ 3
MW_LCY2     equ 40
MW_LTX      equ 120                 ; the two lines' pen...
MW_LTY1     equ 8
MW_LTY2     equ 19
MW_LCELLS   equ 32                  ; ...and their cells (120..375)
MW_PBX1     equ 128                 ; the progress bar's frame
MW_PBX2     equ 367
MW_PBY1     equ 31
MW_PBY2     equ 35
MW_PBW      equ MW_PBX2 - MW_PBX1 - 1   ; its interior, 238 px
; --- the search field --------------------------------------------------------
MW_SFX1     equ 392
MW_SFX2     equ 551
MW_SFY1     equ 13
MW_SFY2     equ 30
MW_SFTX     equ 416                 ; the magnifier at 396, then the text
MW_SFTY     equ 18
MW_SFCELLS  equ 16
; --- the compact face's top band ---------------------------------------------
MW_CPX1     equ 64                  ; the one-line LCD, a pill right of the
MW_CPX2     equ 255                 ; three small transport disks
MW_CLX      equ 72
MW_CLCELLS  equ 22
MW_CSTX1    equ 264                 ; the Store: chooser and its drop arrow
MW_CSTX2    equ 441
MW_CSTCELLS equ 20
MW_CSFX1    equ 448                 ; the search field and its magnifier
MW_CSFX2    equ 559
MW_CSFTX    equ 464
MW_CSFCELLS equ 11

MW_QMAX     equ 24                  ; typed characters (SPEC.md 147.2)
MW_MAXREC   equ 40                  ; records in a list (147.3)
MW_LISTMAX  equ 16 + 64 * MW_MAXREC ; 2,576: the largest MWL1
MW_INFOOFF  equ MW_LISTMAX          ; the MWI1 lands after it...
MW_INFOSZ   equ 256
MW_LCLAIM   equ MW_LISTMAX + MW_INFOSZ  ; ...in the one claim
MW_GBUF     equ 16384               ; minimum download piece (147.7)
MW_MAXGET   equ 0x100000            ; the proxy's ceiling, 1,048,576
MW_CFGMAX   equ 128                 ; WIRE.CFG: a longer one is not read

; --- MWL1 / MWI1 offsets (SPEC.md 147.3, 147.4) ------------------------------
ML_N        equ 5
ML_PAGE     equ 6
ML_PAGES    equ 8
ML_TOTAL    equ 10
MR_ID       equ 0                   ; a list record, 64 bytes at 16 + 64i
MR_TITLE    equ 4
MR_FILE     equ 36
MR_RATE     equ 48
MR_CHANS    equ 49
MR_KB       equ 50
MR_ARTIST   equ 52
MI_ID       equ 4
MI_TITLE    equ 8
MI_ARTIST   equ 40
MI_GENRE    equ 64
MI_FILE     equ 88
MI_SIZE     equ 100
MI_DLS      equ 104
MI_CHANS    equ 108
MI_RATE     equ 109
MI_FLAGS    equ 110
MIF_TOOBIG  equ 4
MIF_MIDI    equ 8                   ; a MIDI file (147.12)...
MI_TEXT     equ 128                 ; ...whose lines are its licence, its maker

; --- the button record's seven controls --------------------------------------
MWB_REW     equ 0                   ; |<< the previous row  } three round
MWB_TPLAY   equ 1                   ; >   Play              } disks of our
MWB_FWD     equ 2                   ; >>| the next row      } own (mw_tpaint)
MWB_DL      equ 3                   ; Download...
MWB_PLAY    equ 4                   ; Play
MWB_PREV    equ 5                   ; < Prev   (a page)
MWB_NEXT    equ 6                   ; Next >
MWB_N       equ 7

; --- what a transfer is for --------------------------------------------------
MQ_NONE     equ 0
MQ_LIST     equ 1
MQ_INFO     equ 2
MQ_GET      equ 3                   ; Download...: into a file
MQ_PLAY     equ 4                   ; Play: into the player's claim (147.11)

MW_INFOT    equ 5                   ; ticks a selection rests before its
                                    ; MWI1 is asked for: a held arrow key is
                                    ; one request, not one per row

; =============================================================================
; THE CLIENT'S CONSTANTS (apps/thewire/wrhttp.inc reads every one by name)
; The state and kind numbers are The Wire's own, ranges and all.
; =============================================================================
WS_IDLE     equ 0
WS_OPEN     equ 1
WS_WAIT     equ 2
WS_SEND     equ 3
WS_HEAD     equ 4
WS_BODY     equ 5
WS_PAUSE    equ 6                   ; inside the in-flight range, as there
WS_DONE     equ 7
WS_FAIL     equ 8
WK_CAT      equ 0                   ; a list or a song: one claim, a body no
                                    ; longer than it
WK_PIC      equ 1                   ; (never asked for here)
WK_ARC      equ 3                   ; a module: wr_afeed, 32-bit count
WK_IDX      equ 4                   ; (never asked for here; >= WK_IDX is the
WK_XCAT     equ 5                   ; header-pause pair, and must stay above)
WW_NONE     equ 0
WW_DONE     equ 1
WW_FAIL     equ 2
WW_HDR      equ 3                   ; (only a WK_IDX/WK_XCAT body posts it)
WW_PIECE    equ 5                   ; wr_afeed: the download piece is full
WW_SIZE     equ 6                   ; wr_afeed: Play's first byte, banked -
                                    ; the UI task claims Content-Length
WIRE_XCATMAX equ 0                  ; no header-pause kind is asked for
WC_SIZE     equ 0                   ; wr_selrec points to the length or ceiling
WC_STEM     equ 0                   ; (WK_PIC / WK_XCAT's, never reached)
WR_HOSTMAX  equ 48
WR_TAILMAX  equ 112                 ; wr_f_cat: `list?src=topscore&p=65535&q=`
                                    ; is 28 and 24 typed bytes are at most 72
WR_PATHMAX  equ 16 + WR_TAILMAX     ; '/music/v1/' and the tail
WR_REQFIX   equ 96                  ; The Wire's three fixed strings, 78
WR_REQMAX   equ WR_REQFIX + WR_HOSTMAX + WR_PATHMAX
WR_CHUNK    equ 1024
WR_HLINE    equ 32
%if WR_REQMAX > WR_CHUNK
  %error "wr_reqb must fit inside wr_rxb"
%endif

; =============================================================================
; mw_entry - the package entry point (SPEC.md 20.2)
; in:  DS = ES = our segment; out: BX = window ptr, CF clear
; It makes the window and kicks itself: the config read, the claim and the
; first fetch happen in the first wake, with the window on the glass.
; =============================================================================
mw_entry:
    mov si, mw_tpl
    call OSAPI_WM_CREATE
    jc .out
    mov [wr_win], bx
    mov ax, bx                          ; the gesture library's two slots
    mov bx, mw_btrec                    ; (SPEC.md 20.5.1.3)
    mov dx, mw_onclick
    call os88ui_btninit
    mov bx, [wr_win]
    mov word [mw_sel], 0xFFFF
    mov byte [mw_src], 2                ; Top Downloads, until the user says
    mov byte [mw_srcf], 2               ; ...and the compact chooser's
    OS88_REGION_MOVABLE_NOKEEP mw_ret   ; OUR REGION MAY MOVE (SPEC.md 66.6.1)
    mov bx, [wr_win]                    ; BX re-loaded before each hook
    mov si, mw_sizes
    call OSAPI_WM_PREFER
    mov bx, [wr_win]
    mov cx, MW_FRW
    mov dx, MW_HCGA
    call OSAPI_WM_MINSIZE
    mov bx, [wr_win]
    mov si, mw_menus
    call OSAPI_MENU_SET
    mov bx, [wr_win]
    call OSAPI_WM_WAKE
    clc
.out:
    ret

; --- the template, the class and the three sizes -----------------------------
mw_tpl:
    dw 8, 24, MW_FRW, MW_HVGA           ; left, clear of the icon column
    dw mw_ttl, mw_cls
; ONCLICK is the library's (os88ui_btnclick): it takes a press on a button
; first and chains to mw_onclick (SPEC.md 20.5.1.3.3). WF_OWNBG: the paint
; lays every pixel itself, so the metal never flashes white first.
    OS88_CLASS mw_cls, WF_OWNBG, PAINT, mw_paint, ONKEY, mw_onkey, \
               ONCLICK, os88ui_btnclick, ABOUT, mw_about, ONWAKE, mw_onwake, \
               ONCLOSE, mw_onclose, ONMOUSEUP, mw_onup, ONTIMER, mw_ontimer, \
               ONDRAG, mw_ondrag, ONWHEEL, mw_onwheel

    OS88_PREFER mw_sizes, MW_FRW, MW_HVGA,  MW_FRW, MW_HHERC,  MW_FRW, MW_HCGA

; =============================================================================
; mw_geom (wr_geom) - where everything is, this pass
; out: CF = 1 the window is not visible. EVERY register kept.
;
; At the top of every painter and every hit test - the worker's LCD repaint
; included (wrhttp.inc's wr_nshow calls it by The Wire's name), always under
; the gfx lock, so the two tasks never write these words at once.
; =============================================================================
wr_geom:
mw_geom:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bx, [wr_win]
    or bx, bx
    jz .no
    call OSAPI_WM_GEOM                  ; CX = content w, DX = content h
    jc .no
    mov [mw_cw], cx
    mov [mw_ch], dx
    call OSAPI_WM_CONTENT               ; AX = left, DX = top
    mov [mw_ox], ax
    mov [mw_oy], dx
    mov ax, [mw_ch]
    mov bl, MWL_FULL
    cmp ax, MW_HFULL
    jae .lay
    mov bl, MWL_MID
    cmp ax, MW_HMID
    jae .lay
    mov bl, MWL_COMPACT
.lay:
    mov [mw_lay], bl
    xor bh, bh                          ; --- the layout's pitches
    mov si, bx
    shl si, 1
    shl si, 1
    add si, bx
    add si, mw_laytab                   ; SI = its five bytes
    xor cx, cx
    mov cl, [si]
    mov [mw_rp], cx
    mov cl, [si+1]
    mov [mw_hh], cx
    mov cl, [si+3]
    mov [mw_sth], cx
    sub ax, cx
    mov [mw_sy], ax                     ; the status line's top
    mov cl, [si+2]
    sub ax, cx
    mov [mw_dy], ax                     ; the detail strip's top
    mov cl, [si+4]
    mov [mw_hy], cx                     ; the column header, under the bar
    add cx, [mw_hh]
    mov [mw_ly], cx                     ; ...and the first row under it
    mov word [mw_lx], MW_SRCW
    cmp bl, MWL_COMPACT
    jne .rows
    mov word [mw_lx], 0
.rows:
    mov ax, [mw_dy]
    sub ax, cx
    jbe .one
    xor dx, dx
    div word [mw_rp]                    ; AX = whole rows
    or ax, ax
    jnz .rok
.one:
    mov ax, 1                           ; MINSIZE keeps this unreachable
.rok:
    mov [mw_rows], ax
    mov ax, MW_SBX                      ; the list's text cells
    sub ax, [mw_lx]
    mov cl, 3
    shr ax, cl
    mov [mw_lcells], ax
    ; --- the source list (FULL, MID): its rows and whether it needs a bar
    mov ax, [mw_dy]
    sub ax, [mw_hy]
    xor dx, dx
    div word [mw_rp]
    mov [mw_srows], ax
    mov byte [mw_sbar], 0
    mov word [mw_scells], MW_SRCW / 8
    cmp ax, MW_NSRC
    jae .nobar
    mov byte [mw_sbar], 1
    mov word [mw_scells], (MW_SRCW - MW_SBW) / 8
.nobar:
    call mw_brects
    call mw_sbset
    clc
    jmp short .out
.no:
    stc
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- mw_brects - the seven button rects, ABSOLUTE, from the layout -----------
; Also the record's label table: the compact face's captions are narrower.
mw_brects:
    push es
    push ds                             ; ES = OURS for the stosw below: a
    pop es                              ; callback enters with KERNEL_SEG
    mov di, mw_rects
    mov al, [mw_lay]
    mov ah, 8 * MWB_N
    mul ah
    add ax, mw_bfull
    mov si, ax                          ; SI = the layout's table
    mov word [mw_btrec + OS88UI_BT_LABELS], mw_lblw
    cmp byte [mw_lay], MWL_COMPACT
    jne .tab
    mov word [mw_btrec + OS88UI_BT_LABELS], mw_lblc
.tab:
    mov cx, MWB_N
.one:
    lodsw                               ; x1
    add ax, [mw_ox]
    stosw
    lodsw                               ; y1 and its anchor
    call .y
    stosw
    lodsw                               ; x2
    add ax, [mw_ox]
    stosw
    lodsw                               ; y2
    call .y
    stosw
    loop .one
    pop es
    ret
; A y word is a small offset from an ANCHOR its top bits name: 0000h the
; content top, 4000h the detail strip, 8000h the status line
.y:
    mov dx, ax
    and ax, 0x0FFF
    add ax, [mw_oy]
    and dx, 0xC000
    jz .yr
    cmp dx, 0x4000
    jne .ys
    add ax, [mw_dy]
    ret
.ys:
    add ax, [mw_sy]
.yr:
    ret

MWA_D       equ 0x4000                  ; the strip's anchor
MWA_S       equ 0x8000                  ; the status line's
mw_bfull:                               ; FULL: 22x22 disks, 20-row buttons
    dw 8, 11, 29, 32                    ; |<<
    dw 34, 11, 55, 32                   ; >
    dw 60, 11, 81, 32                   ; >>|
    dw MW_BTX1, MWA_D + 6, MW_BTX2, MWA_D + 25      ; Download...
    dw MW_BTX1, MWA_D + 30, MW_BTX2, MWA_D + 49     ; Play in Tracker
    dw 400, MWA_S + 3, 471, MWA_S + 16              ; < Prev
    dw 480, MWA_S + 3, 551, MWA_S + 16              ; Next >
                                        ; MID: 22x18 disks, the 36-row strip
    dw 8, 13, 29, 30
    dw 34, 13, 55, 30
    dw 60, 13, 81, 30
    dw MW_BTX1, MWA_D + 3, MW_BTX2, MWA_D + 16
    dw MW_BTX1, MWA_D + 19, MW_BTX2, MWA_D + 32
    dw 400, MWA_S + 2, 471, MWA_S + 13
    dw 480, MWA_S + 2, 551, MWA_S + 13
                                        ; COMPACT: 16x9 disks in the band, the
    dw 4, 2, 19, 10                     ; strip's two and the status line's
    dw 24, 2, 39, 10                    ; arrows 11 rows each
    dw 44, 2, 59, 10
    dw 400, MWA_D + 1, 471, MWA_D + 11  ; Download
    dw 480, MWA_D + 1, 551, MWA_D + 11  ; Play
    dw 480, MWA_S + 1, 511, MWA_S + 11  ; <
    dw 520, MWA_S + 1, 551, MWA_S + 11  ; >

; --- the three layouts' pitches: row, column header, strip, status, bar ------
mw_laytab:
    db 16, 16, 56, 20, MW_BARH          ; FULL
    db 12, 12, 36, 16, MW_BARH          ; MID
    db 10, 10, 12, 12, MW_CBARH         ; COMPACT

; --- mw_sbset - the two scroll bars' blocks (os88ui's seven words) -----------
mw_sbset:
    mov ax, [mw_ox]
    add ax, MW_SBX
    mov [mw_lsb + 0], ax
    add ax, MW_SBW - 1
    mov [mw_lsb + 4], ax
    mov ax, [mw_oy]
    add ax, [mw_ly]
    mov [mw_lsb + 2], ax
    mov ax, [mw_oy]
    add ax, [mw_dy]
    dec ax
    mov [mw_lsb + 6], ax
    mov ax, [mw_n]
    mov [mw_lsb + 8], ax
    mov ax, [mw_rows]
    mov [mw_lsb + 10], ax
    mov ax, [mw_top]
    mov [mw_lsb + 12], ax
    mov ax, [mw_ox]                     ; --- the source list's
    add ax, MW_SRCW - MW_SBW
    mov [mw_ssb + 0], ax
    add ax, MW_SBW - 1
    mov [mw_ssb + 4], ax
    mov ax, [mw_oy]
    add ax, [mw_hy]
    mov [mw_ssb + 2], ax
    mov ax, [mw_oy]
    add ax, [mw_dy]
    dec ax
    mov [mw_ssb + 6], ax
    mov word [mw_ssb + 8], MW_NSRC
    mov ax, [mw_srows]
    mov [mw_ssb + 10], ax
    mov ax, [mw_stop]
    mov [mw_ssb + 12], ax
    ret

; =============================================================================
; wr_sv / wr_rs - save AX..DI and ES for the CALLER (The Wire's, verbatim in
; behaviour: `call wr_sv` first, and the routine's own `ret` on every exit
; goes through wr_rs). UI-task routines only - the worker never uses it.
; =============================================================================
wr_sv:
    ; STKBALANCE-OK: banks seven registers AND wr_rs's address under R's
    ; return, so R's own `ret` lands in wr_rs - R is balanced as written
    push bx
    mov bx, sp
    xchg ax, [ss:bx+2]
    push cx
    push dx
    push si
    push di
    push es
    mov bx, wr_rs
    push bx
    push ax
    mov bx, sp
    mov ax, [ss:bx+16]
    mov bx, [ss:bx+14]
    ret
wr_rs:
    ; STKBALANCE-OK: never called - reached by the `ret` of a routine that
    ; began with `call wr_sv`, and pops what wr_sv banked for it
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
mw_ret:                                 ; a lone `ret`: also the REGION's
    ret                                 ; relocation proc (mw_entry)

; =============================================================================
; COMPOSING - DI is the write pointer, DS:DI, advanced; every helper keeps
; every other register
; =============================================================================

; --- wr_sput - the NUL string at DS:SI to DS:DI; DI left ON the written NUL --
wr_sput:
    push ax
    push si
.c:
    lodsb
    mov [di], al
    or al, al
    jz .out
    inc di
    jmp short .c
.out:
    pop si
    pop ax
    ret

; --- mw_fput - at most CX bytes of the field at ES:SI to DS:DI, CLAMPED ------
; A NUL ends the field; any other byte outside 0x20..0x7E becomes '?'
; (SPEC.md 147.2: every text field is clamped before it is drawn). No NUL is
; written - the composer pads.
mw_fput:
    push ax
    push cx
    push si
    jcxz .out
.c:
    es lodsb
    or al, al
    jz .out
    cmp al, ' '
    jb .q
    cmp al, 0x7E
    jbe .st
.q:
    mov al, '?'
.st:
    mov [di], al
    inc di
    loop .c
.out:
    pop si
    pop cx
    pop ax
    ret

; --- wr_snum - AX as decimal to DS:DI ----------------------------------------
wr_snum:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in CX
    push ax
    push bx
    push cx
    push dx
    xor cx, cx
    mov bx, 10
.d:
    xor dx, dx
    div bx
    push dx
    inc cx
    or ax, ax
    jnz .d
.e:
    pop ax
    add al, '0'
    mov [di], al
    inc di
    loop .e
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- mw_dnum - DX:AX as decimal to DS:DI (a 32-bit id or count) --------------
mw_dnum:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in CX
    push ax
    push bx
    push cx
    push dx
    push si
    xor cx, cx
    mov bx, 10
.d:
    mov si, ax                          ; DX:AX / 10, the high half first
    mov ax, dx
    xor dx, dx
    div bx                              ; AX = high quotient, DX = carry
    xchg ax, si                         ; SI = high quotient, AX = low half
    div bx                              ; AX = low quotient, DX = the digit
    push dx
    inc cx
    mov dx, si
    mov si, ax
    or si, dx
    jnz .d
.e:
    pop ax
    add al, '0'
    mov [di], al
    inc di
    loop .e
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- mw_kfig - DX:AX bytes as 'NNK' to DS:DI, rounded UP ---------------------
mw_kfig:
    push ax
    push cx
    push dx
    add ax, 1023
    adc dx, 0
    mov cl, 10
.s:
    shr dx, 1
    rcr ax, 1
    dec cl
    jnz .s
    call mw_dnum
    mov byte [di], 'K'
    inc di
    pop dx
    pop cx
    pop ax
    ret

; --- mw_pad - spaces from DI to BX (exclusive), then a NUL at BX -------------
; A composition that ran PAST BX is cut there: the NUL goes at BX either way.
mw_pad:
    cmp di, bx
    jae .t
    mov byte [di], ' '
    inc di
    jmp short mw_pad
.t:
    mov byte [bx], 0
    ret

; --- mw_upper - AL to upper case ---------------------------------------------
mw_upper:
    cmp al, 'a'
    jb .r
    cmp al, 'z'
    ja .r
    sub al, 32
.r:
    ret

; --- mw_lrec - ES:SI = list record AX (0-based); AX kept ---------------------
mw_lrec:
    push ax
    push cx
    mov cl, 6
    shl ax, cl
    add ax, 16
    mov si, ax
    mov es, [mw_lseg]
    pop cx
    pop ax
    ret

; =============================================================================
; THE RELOCATION PROC (SPEC.md 66) - THREE WORDS NAME OUR CLAIMS
; in: BX = where a claim WAS, DX = where it is; no claim, no draw, no file
;
; [mw_lseg] the list-and-song claim, [mw_gseg] the download's piece, and
; [wr_dseg], the worker's copy of whichever one a transfer is filling. The
; worker re-reads [wr_dseg] each pass and a RUNNING worker pins our claims
; (SPEC.md 66.3.1); a file call that holds ES:BX over the piece pins it first
; (mw_wput).
; =============================================================================
mw_reloc:
    cmp bx, [mw_bseg]                   ; THE PLAYER'S MODULE (147.11)
    je mw_breloc
    mov si, mw_lseg
    call .one
    mov si, mw_gseg
    call .one
    mov si, wr_dseg
.one:
    cmp [si], bx
    jne .r
    mov [si], dx
.r:
    ret

; --- mw_claim - OSAPI_MEM_P's MEMP_CLAIM for AX BYTES -------------------------
; out: CF, DX = the base. Clobbers AX, BL, CL. The verb next to the call, so
; tests/unit/t_pins.py reads this as a claim WRAPPER and every caller as a
; claim site (The Wire's wr_claim).
mw_claim:
    add ax, 15
    mov cl, 4
    shr ax, cl
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    ret

%include "mwdraw.inc"                   ; the roles and the painters
%include "mwact.inc"                    ; input and the actions
%include "mwnet.inc"                    ; the client's names and the wake
%include "mwplay.inc"                   ; the player (147.11)...
%include "trkplay.inc"                  ; ...Tracker's replayer...
%include "trkstream.inc"                ; ...its ring...
%include "trkfeed.inc"                  ; ...and its worker's feed pass

%include "mwmidi.inc"                   ; MIDI songs: MIDIRack's engine (147.12)
%include "mwspk.inc"                    ; same song through the PC speaker

; --- mw_breloc - mw_reloc's arm for the player's module: the replayer's words
; move with it - but only once mp_load has made them about this claim
; (Tracker's trk_reloc, whose list MP_REBASE is; after trkplay.inc, which
; defines it)
mw_breloc:
    mov [mw_bseg], dx
    cmp bx, [mp_blobseg]
    jne .r
    push ax
    push cx
    mov ax, dx
    sub ax, bx                          ; AX = the paragraph delta
    MP_REBASE
    pop cx
    pop ax
.r:
    ret
%include "wrhttp.inc"                   ; THE WIRE'S CLIENT, unchanged (147.1)
%include "mwtxt.inc"                    ; every string, the source table

; =============================================================================
; The menus (SPEC.md 12.2)
; =============================================================================
    OS88_MENUSET mw_menus, mw_ttl, mw_oncmd
        OS88_MENU mw_m_file, mw_i_file, 3
        OS88_MENU mw_m_song, mw_i_song, 2
    OS88_MENUSET_END mw_menus
mw_i_file:  dw mw_it_dl, mw_it_play, mw_it_close
mw_i_song:  dw mw_it_prev, mw_it_next

; the button group (SPEC.md 20.5.1.3): flags rewritten by mw_dbtns each pass,
; mw_geom its PLACE proc - a window dragged by its title is replayed and
; never painted, so the library asks for the rects from where it IS
mw_btflg:   times MWB_N dw OS88UI_FILL
    OS88UI_BTNREC mw_btrec, mw_rects, mw_lblw, mw_btflg, MWB_N, mw_geom

%define OS88UI_SCROLL                   ; the two lists' bars...
%define OS88UI_SBDRAG                   ; ...and their thumbs (SPEC.md 13.10.5)
%define OS88UI_ABOUT                    ; the standard card (SPEC.md 20.5.1)
%define OS88UI_NOGLYPH                  ; no check box, no radio
%define OS88UI_BOWN                     ; the transport disks are ours
%include "os88ui.inc"
%define OS88SOCK_STATE
%include "os88sock.inc"                 ; net_find (SPEC.md 72, 20.11.1)
; the composed bands (SPEC.md 5.12.8): a list row, a source row, the column
; header - text, the stars and the icons ANDed on the byte grid into one 1bpp
; band (mwdraw.inc's mw_btext / mw_bblit), one BLIT1 each
MWG_BW      equ 560                     ; the content's width
MWG_BST     equ MWG_BW / 8
MWG_BH      equ 16                      ; the tallest row (FULL)
%include "mwart.inc"                    ; build/: tools/os88mwart.py's pictures

    OS88_BSS MW_BSS
    OS88_IMAGE_END

; =============================================================================
; loader-zeroed bss (SPEC.md 21 step 5). ZERO IS A WORKING STATE for all of
; it but [mw_sel], which mw_entry sets to 0xFFFF.
;
; TRACKER'S BSS COMES FIRST (TRK_BSS bytes, trkplay.inc's and mwplay.inc's
; TRKB/TRKW/TRKBUF), then THE CLIENT'S BLOCK in The Wire's order: wr_start
; zeroes WR_ZEROW words from os88_image_end + WR_ZERO, which must be wr_got
; .. wr_rxn and nothing else.
; =============================================================================
%assign MWB_ TRK_BSS
%macro MWV 2                            ; name, bytes
%1 equ os88_image_end + MWB_
%assign MWB_ MWB_ + (%2)
%endmacro
WR_ZERO     equ MWB_
%assign MWZ_ MWB_
    MWV wr_got, 4                       ; dword: body bytes so far
    MWV wr_clen, 4                      ; dword: Content-Length
    MWV wr_code, 2
    MWV wr_hline, 2
    MWV wr_hlen, 2
    MWV wr_sent, 2
    MWV wr_msg, 2                       ; what the LCD's second line says
    MWV wr_rxp, 2
    MWV wr_rxn, 2
WR_ZEROW    equ (MWB_ - MWZ_) / 2
%if MWB_ - MWZ_ != 22
  %error "the client's zeroed block is wr_got .. wr_rxn, 22 bytes"
%endif
    MWV wr_win, 2
    MWV wr_hired, 1
    MWV wr_wake, 1                      ; THE ONE BYTE (SPEC.md 92.5)
    MWV wr_wkind, 1
    MWV wr_gen, 1
    MWV wr_gen0, 1
    MWV wr_state, 1
    MWV wr_kind, 1
    MWV wr_hnd, 1
    MWV wr_apw, 1                       ; the wake a pause posts (WW_PIECE)
    MWV mw_wake0, 1
    MWV wr_dseg, 2
    MWV wr_dbase, 2
    MWV wr_dmax, 2
    MWV wr_reqn, 2
    MWV wr_port, 2
    MWV wr_shown, 2
    MWV wr_catlen, 2                    ; what a WK_CAT transfer delivered
    MWV wr_hbuf, WR_HLINE
    MWV wr_host, WR_HOSTMAX
    MWV wr_fname, 12                    ; the id in decimal, for get?id=
    MWV wr_f_cat, WR_TAILMAX            ; list?... / info?id=..., after the
                                        ; prefix (wr_pathbuild's WK_CAT arm)
    MWV wr_path, WR_PATHMAX
    MWV wr_nmsg, 40                     ; 'Music Wire did not answer (NNN)'
    MWV wr_rxb, WR_CHUNK                ; NETV_RECV's landing, OUR segment
wr_reqb     equ wr_rxb                  ; the request, composed by the worker
                                        ; before any RECV (The Wire's reason)
; --- the window and its geometry --------------------------------------------
    MWV mw_ready, 1
    MWV mw_hid, 1                       ; this UI hold may not draw
    MWV mw_lay, 1                       ; MWL_*
    MWV mw_sbar, 1                      ; the source list has a bar
    MWV mw_abon, 1                      ; the About card is up
    MWV mw_nodrv, 1                     ; no network (SPEC.md 147.8)
    MWV mw_focus, 1                     ; 1 = the search field has the keys
    MWV mw_req, 1                       ; MQ_*: what the transfer is for
    MWV mw_src, 1                       ; the source row on the glass
    MWV mw_srcf, 1                      ; ...and the one the last fetch was of
    MWV mw_lib, 1                       ; the list is the LIBRARY
    MWV mw_iok, 1                       ; [mw_lseg]:MW_INFOOFF is this song's
    MWV mw_dl, 1                        ; a download is running
    MWV mw_have, 1                      ; [mw_dlname] is on a disk
    MWV mw_libok, 1                     ; [mw_libdir] / [mw_libvol] are real
    MWV mw_libvol, 1
    MWV mw_dlvol, 1
    MWV mw_grey, 1                      ; bit n = button n greyed, as drawn
    MWV mw_greyok, 1                    ; [mw_grey] describes the glass
    MWV mw_qlen, 1
    MWV mw_infoq, 1                     ; a song's MWI1 is owed at the timer
    MWV mw_fsop, 1                      ; our OSAPI_FS_OP bar is open
    MWV mw_ox, 2
    MWV mw_oy, 2
    MWV mw_cw, 2
    MWV mw_ch, 2
    MWV mw_lx, 2                        ; the list's text pen (content x)
    MWV mw_ly, 2                        ; its first row
    MWV mw_hy, 2                        ; its column header
    MWV mw_lcells, 2
    MWV mw_rows, 2
    MWV mw_dy, 2                        ; the detail strip (FULL, MID)
    MWV mw_sy, 2                        ; the status line
    MWV mw_srows, 2
    MWV mw_rp, 2                        ; the layout's row pitch...
    MWV mw_hh, 2                        ; ...column header...
    MWV mw_sth, 2                       ; ...and status line (mw_laytab)
    MWV mw_scells, 2
    MWV mw_th, 2                        ; the role table: mw_tcol / mw_tbw
    MWV mw_pbw, 2                       ; the progress bar's drawn width
    MWV mw_lseg, 2                      ; THE CLAIMS (mw_reloc)
    MWV mw_gseg, 2
    MWV mw_gfill, 2                     ; bytes in the piece
    MWV mw_gsize, 4                     ; MWI1 estimate, then the actual length
    MWV mw_n, 2                         ; records in the list
    MWV mw_page, 2
    MWV mw_pages, 2
    MWV mw_total, 2
    MWV mw_sel, 2                       ; the selected record, 0xFFFF none
    MWV mw_top, 2                       ; the first visible row
    MWV mw_stop, 2                      ; ...and source row
    MWV mw_infoid, 4                    ; the id the MWI1 was asked for
    MWV mw_dlid, 4                      ; the id [mw_dlname] holds
    MWV mw_dldir, 2                     ; ...and where it is
    MWV mw_libdir, 2
    MWV mw_dvname, 2                    ; mw_dive's name, banked
; --- the player (mwplay.inc, SPEC.md 147.11) ---------------------------------
    MWV mw_pm, 1                        ; CPU_F_PM: segments are selectors
    MWV mw_pst, 1                       ; PS_*
    MWV mw_pmode, 1                     ; mw_pgo's AL
    MWV mw_plib, 1                      ; the player's song is the library's
    MWV mw_b0, 1                        ; the module's first byte, banked
    MWV mw_l2, 1                        ; wr_dstat: the LCD's line 2 only
    MWV mw_tgl, 1                       ; the round disk shows || (as drawn)
    MWV mw_msgage, 1                    ; seconds a message has had line 2
    MWV mw_rate, 2                      ; the stream's rate, Hz
    MWV mw_crate, 2                     ; clock units a second (mw_secs)
    MWV mw_pkind, 1                     ; 1 = the song is a MIDI file (147.12)
    MWV mr_seqon, 1                     ; ...the worker may run it
    MWV mr_inpass, 1                    ; ...is inside a pass
    MWV mr_out, 1                       ; ...and the output open, MRO_*
    MWV mw_bseg, 2                      ; THE MODULE'S CLAIM (mw_reloc)
    MWV mw_bwin, 2                      ; the worker's window into it
    MWV mw_boff, 2                      ; ...and its offset there
    MWV mw_bstep, 2                     ; the window's step to the next 64KB
    MWV mw_rcap, 4                      ; a library read's capacity
    MWV mw_heard, 4                     ; samples the card has played
    MWV mw_ptot, 4                      ; ...and the song's, mp_timeat's
    MWV mw_lastc, 2                     ; the stream's count, last pass
    MWV mw_shsec, 2                     ; the second the LCD shows
    MWV mw_msgl, 2                      ; the message mw_msgage is timing
    MWV mw_pid, 4                       ; the player's song: its id...
    MWV mw_pname, 14                    ; ...its file name...
    MWV mw_ptitle, 34                   ; ...and its title
    MWV mw_rects, 8 * MWB_N
    MWV mw_lsb, 14
    MWV mw_ssb, 14
    MWV mw_free, 4                      ; free bytes before the first write
    MWV mw_wtok, 2                      ; plain WRITE_SEQ token
    MWV mw_created, 1                   ; only delete a file we wrote
    MWV mw_query, MW_QMAX + 2
    MWV mw_dlname, 14
    MWV mw_dltitle, 34
    MWV mw_line, 80                     ; the UI painters' compose buffer
    MWV mw_lcd1, MW_LCELLS + 2          ; the LCD's two lines - composed by
    MWV mw_lcd2, MW_LCELLS + 2          ; either task, always under the lock
    MWV mw_lcdt, MW_LCELLS + 2          ; ...and what they are centred FROM
    MWV mw_lcdu, MW_LCELLS + 2
    MWV mw_omsg, 48                     ; an outcome sentence (and a toast)
    MWV mw_fbuf, OSAPI_FIND_SZ
    MWV mw_cfgb, MW_CFGMAX
    MWV mw_icr, 2 + 4 * 16              ; a transport tile, composed
    MWV mw_tpen, 2                      ; ...its pen
    MWV mw_tdim, 2                      ; ...and its greying checkerboard
    MWV mw_fseg, 2                      ; the 8x8 glyph table (mw_theme)
    MWV mw_foff, 2
    MWV mw_f01, 2                       ; ...its first and last codes
    MWV mw_bold, 1                      ; mw_btext letters bold
    MWV mw_band, MWG_BST * MWG_BH       ; the composing band: a row, a field
MW_BSS      equ MWB_
