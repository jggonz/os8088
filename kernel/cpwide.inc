; =============================================================================
; os8088 - cpwide.inc
;
; CPWIDE.DRV (SPEC.md 135): the wide Control Panel's second FACE, an on-demand
; module (SPEC.md 2.8, MOD_CPW) loaded BESIDE CTRL.DRV when the panel opens on
; a colour primary of at least 640x480. Prefix `cpw_`. kern_big, kern_emu and
; kern_mega only: kern_small never assembles a byte of SPEC.md 135.
;
; WHAT IS HERE AND WHAT IS NOT (SPEC.md 135.1, decision D2). CTRL.DRV keeps
; every setting, every state change and every compact page; this image draws
; the wide chrome - the grouped page list, the header strip, the status line -
; and HOSTS the compact pages in its page area by asking CTRL.DRV to paint and
; click them at an origin (CPE_GATE, SPEC.md 135.4). The shared widget kit of
; SPEC.md 135.5 is cpwkit.inc, %included at the foot of this file into the
; same image, so the wave-2 pages that join it draw with the same procs.
;
; HOW IT IS ENTERED. One far entry, cpw_ev, with the event in BP (CWV_*,
; cpwlay.inc): CTRL.DRV's far entries forward to it while [cp_wide] is 1
; (cp_wfwd), and its open and close paths call it for CWV_OPEN / CWV_CLOSE.
; DS = KERNEL_SEG on every entry, so the kernel's data is plain references,
; and kernel code is reached by far calls through cells and shims (cw_*,
; apic_*) or this image's own KGO hop (CPWC/CPWK, below).
;
; ITS STATE AND ITS ASSETS ARE IN ITS OWN IMAGE (SPEC.md 135.2, 135.6).
; CPWIDE.DAT - the icons and the driver catalog tools/cpwdat.py builds - is
; ASSEMBLED INTO this image (cpw_dat, an incbin at its foot), and the working
; memory - the origin, the list's entries, the status line's cache, the icon
; staging buffer - is its bss tail (cpw_wa), zero at every load and every
; re-adoption (MOD_H_SCR, SPEC.md 2.8.3) and zeroed again at every open. So
; every handler runs with ES = this image's own DATA view - its segment, or
; on kern_mega in protected mode its writable data alias (PUSH_CSDATA) - its
; state is `[es:CPW_W_*]`, the icon blitter's source is ES:SI as
; OSAPI_GFX_BLIT4 wants it, and cpw_dseg names that view. One file, one read
; (the owner's no-required-sidecar rule, driver size pass 2): it was a second
; file, CPWIDE.DAT, read into a heap claim of its own at every open.
; =============================================================================

%ifdef KERN_BIG
%include "cpwfmt.inc"

CPW_NENT    equ 1               ; CPWIDE.DRV's mod_fp entries, in CPWFP: one,
                                ; cpw_ev, the event in BP (SPEC.md 135.4)

; --- the working area: CPW_WAN bytes of the image's bss tail (cpw_wa), ------
; --- ES-relative like everything a handler keeps (SPEC.md 135.5.1) ---------
CPW_W_OX    equ cpw_wa + 0      ; dw  the content box's left, SCREEN x
CPW_W_OY    equ cpw_wa + 2      ; dw  ...its top
CPW_W_CW    equ cpw_wa + 4      ; dw  ...its width (W_W - 2)
CPW_W_CH    equ cpw_wa + 6      ; dw  ...its height (W_H - TITLE_H - 1)
CPW_W_WIN   equ cpw_wa + 8      ; dw  the window, from the last window event
CPW_W_ES0   equ cpw_wa + 10     ; dw  the caller's ES at this event, which the
                                ;     gate is called with (cpw_gate)
CPW_W_SKB   equ cpw_wa + 12     ; dw  the status line's cache: free KB...
CPW_W_SLD   equ cpw_wa + 14     ; db  ...drivers loaded...
CPW_W_STO   equ cpw_wa + 15     ; db  ...of how many rows
CPW_W_NL    equ cpw_wa + 16     ; db  list entries built
CPW_W_LSEL  equ cpw_wa + 17     ; db  the record the header and page last drew
CPW_W_FULL  equ cpw_wa + 18     ; db  1 inside a full list paint (cpw_lrow)
CPW_W_KIT   equ cpw_wa + 20     ; 12 bytes: the kit's scratch (cpwkit.inc)
CPW_W_LIST  equ cpw_wa + 32     ; the list's entries, CPW_LMAX x 4 bytes:
CPW_LMAX    equ 28              ;   +0 db 80h|heading or 0, +1 db the record,
                                ;   +2 dw the entry's top, content-relative
CPW_W_STR   equ CPW_W_LIST + CPW_LMAX * 4   ; +144: a composed line, 96 bytes
CPW_W_PAGE  equ CPW_W_STR + 96  ; +240: THE PAGE BLOCK, 80 bytes, the page
CPW_W_PAGEN equ 80              ;   SHOWING owns whole: each wide page lays its
                                ;   own map over all of it (SPEC.md 135.5.1),
                                ;   so leaving a page is losing its block - a
                                ;   page rebuilds it on a fresh entry, and what
                                ;   must outlive a visit lives in KEEP below
CPW_W_KEEP  equ CPW_W_PAGE + CPW_W_PAGEN    ; +320: bytes kept across visits,
CPW_W_DFLT  equ CPW_W_KEEP + 0  ; db  the Drivers page's filter (0 All, CWC_*)
CPW_W_DSEL  equ CPW_W_KEEP + 1  ; db  ...its selected drv_tab row, 0FFh none
CPW_W_DON   equ CPW_W_KEEP + 2  ; db  1 = the page block is the Drivers page's
                                ;     (cpw_page clears it for any other page)
CPW_LINEMAX equ 48              ; a driver's header line, with its NUL (SPEC.md 31.9.4)
                                ; (KEEP + 3..5 are the Wallpaper page's, cpw_wal.inc)
CPW_W_LIT   equ CPW_W_KEEP + 6  ; db  1 = the armed wide control is DRAWN
                                ;     pressed: set at its press, followed by
                                ;     every drag (SPEC.md 13.8.2), 0 at the
                                ;     release - one gesture, any page
CPW_W_DMG   equ CPW_W_KEEP + 8  ; 4 dw: the rect THIS paint owes, content-
                                ;     relative, inclusive (cpw_paint's
                                ;     OSAPI_WM_DAMAGE, read by cpw_dhit)
CPW_W_GND   equ CPW_W_KEEP + 7  ; db  1 while a page's table is drawn on the
                                ;     white ground cpd_ground has JUST laid
                                ;     (cpd_paint): its white rows skip their
                                ;     own ground, and rows the damage misses
                                ;     are not drawn (cpk_tbrows)
CPW_W_KEEPN equ 16              ; (none spare)
CPW_W_ICON  equ CPW_W_KEEP + CPW_W_KEEPN    ; +336: the icon staging buffer,
CPW_WAN     equ 32 + CPW_LMAX * 4 + 96 + CPW_W_PAGEN + CPW_W_KEEPN + CWD_I32_PIX
                                ; ...one 32x32: 848 bytes in all, the bss tail
CPW_W_END   equ cpw_wa + CPW_WAN    ; (an equ: %if takes the forward label
%if CPW_W_ICON + CWD_I32_PIX != CPW_W_END ; through one, never bare)
  %error "cpwide: CPW_WAN is not the working area's length"
%endif
%if CPW_W_LIT >= CPW_W_ICON || CPW_W_DFLT < CPW_W_PAGE + CPW_W_PAGEN
  %error "cpwide: the kept bytes must lie between the page block and the icons"
%endif
CPW_WSZ     equ cpw_dat         ; CPWIDE.DAT's first byte, ES-relative: every
                                ; offset the file holds is from here (135.6)

; --- the page list (SPEC.md 135.3), content-relative --------------------------
CPW_LT0     equ 4               ; the first heading's top
CPW_HH      equ 13              ; a heading's height: 3 rows, its words, 2
CPW_HG      equ 3               ; ...and the air under it
CPW_RH      equ 20              ; a row's pitch: a 19-row bar and one of air
CPW_GG      equ 6               ; the air between one group and the next
CPW_LIX     equ 5               ; a row's 16x16 icon x (its y is the top + 2)
CPW_LTX     equ 24              ; ...and its name's x (the top + 6), on a byte

; --- the header strip (SPEC.md 135.3), x from CPW_PX --------------------------
CPW_HIX     equ 7               ; the 32x32 icon, PX + 7 (a byte)
CPW_HIY     equ 5
CPW_HTX     equ 47              ; the title and the description, PX + 47 (a byte)
CPW_HTY     equ 10
CPW_HDY     equ 24
CPW_HRY     equ CPW_HDRH - 3    ; 41: the rule under it

; the hosted rect cp_page erases, content-relative (cp_page, ctrl.inc)
CPW_HW      equ CP_CW - CP_DIVX - 1 ; 229: x PX .. PX + 228
CPW_HB      equ CPW_BY + CP_CH  ; 176: its first row BELOW

; KGO_PAIR's sites for this image (kernel.asm): CPWK = a near `.text`
; routine, CPWC = a near `.cold` one, both through cpw_kgo / cpw_cgo below
%macro CPWK 1
    call cpw_kgo
    dw %1
%endmacro
%macro CPWC 1
    call cpw_cgo
    dw %1
%endmacro

; =============================================================================
; CPWIDE.DRV - the module image
; =============================================================================
section .modv
modv_hdr:
    dw 0x384F                   ; MOD_H_MAGIC
    db MOD_VER, MOD_CPW         ; MOD_H_VER, MOD_H_ID
    dw BUILD_NUM, MOD_STAMP     ; MOD_H_BUILD, MOD_H_STAMP (SPEC.md 2.8.2)
    dw modv_end, CPW_NENT       ; MOD_H_IMG, MOD_H_NENT
    dw MODV_BSS                 ; MOD_H_SCR: the whole bss tail (cpw_dseg,
                                ; the working area) - KEPT at its drop, the
                                ; tail zeroed again (SPEC.md 2.8.3)
    dw cpw_ev

; -----------------------------------------------------------------------------
; cpw_ev - CPWIDE.DRV's one entry (SPEC.md 135.4), entered FAR
; in:  BP = CWV_*; the event's own registers (cpwlay.inc); DS = KERNEL_SEG
; out: CF (CWV_OPEN's answer; nothing for the rest); every register but BP
;      preserved - the forwarder in CTRL.DRV (cp_wfwd) owns BP
;
; Every event but CWV_OPEN finds cpw_dseg set by the open; one that does not
; (a forward before the open) is dropped. The handlers are near procs entered
; with ES = this image's data view and every input register as it came.
; -----------------------------------------------------------------------------
cpw_ev:
    push es
    push di
    push si
    push dx
    push cx
    push bx
    push ax
    mov di, sp                  ; [ss:di+12] = the caller's ES
    cmp bp, CWV_OPEN
    je .go
    cmp word [cs:cpw_dseg], 0
    je .out                     ; no face: nothing to do (CF = 0 from the cmp)
    PUSH_CSDATA                 ; ES = this image as DATA, MADE AT EVERY EVENT
    pop es                      ; and not the open's stored view, which on
                                ; kern_mega was found holding 9500h, a
                                ; PARAGRAPH, at the first event after an open:
                                ; loaded as a selector, #GP 9500 at 1024:0026
                                ; and the machine rebooted (mega-netcoexist,
                                ; 2026-11-28). CS is always current, so a view
                                ; made from it cannot be stale whatever moved;
                                ; cpw_dseg is the open's flag
    push word [ss:di+12]
    pop word [es:CPW_W_ES0]
    cmp bp, CWV_WIN
    jae .go
    mov [es:CPW_W_WIN], si
.go:
    add bp, bp
    call [cs:bp + cpw_evt]
.out:
    pop ax
    pop bx
    pop cx
    pop dx
    pop si
    pop di
    pop es
    retf

cpw_evt:
    dw cpw_paint, cpw_click, cpw_up, cpw_drag, cpw_key
    dw cpw_tick, cpw_listev, cpw_close, cpw_open
    dw cpw_bak_ev               ; CWV_BAK (cpw_bak.inc, SPEC.md 31.17.5)
%if ($ - cpw_evt) / 2 != CWV_N
  %error "cpwide: cpw_evt and the CWV_* events disagree"
%endif

; -----------------------------------------------------------------------------
; cpw_gate - call CTRL.DRV's CPE_GATE (SPEC.md 135.4) with the caller's ES
; in:  AH = CPG_*, the op's registers; ES = the image's data view
; out: the op's; ES = the image's data view again
; -----------------------------------------------------------------------------
cpw_gate:
    push es
    mov es, [es:CPW_W_ES0]
    call far [CPFP + CPE_GATE*4]
    pop es
    ret

; =============================================================================
; CWV_OPEN / CWV_CLOSE (SPEC.md 135.2)
; =============================================================================

; -----------------------------------------------------------------------------
; cpw_open - the face is ready: the window's size, and the working area
; in:  nothing (CTRL.DRV's open, before app_launch); DS = KERNEL_SEG
; out: CF = 0 - always: CPWIDE.DAT is this image's own bytes, which mod_need
;      read and mod_check stamped with the code (SPEC.md 2.8.2), so nothing
;      is left to refuse. cp_tpl holds the wide size; cpw_dseg names the
;      image's data view; the working area is zero (its KEPT bytes are per
;      open, SPEC.md 135.5.1)
; -----------------------------------------------------------------------------
cpw_open:
    mov ax, CPW_W1              ; the size (SPEC.md 135.2): 616x408 on a
    mov dx, CPW_H1              ; 640x480 primary, 760x520 from 800x600 up
    cmp word [vid_pw], 800
    jb .sz
    cmp word [vid_ph], 600
    jb .sz
    mov ax, CPW_W2
    mov dx, CPW_H2
.sz:
    mov byte [cp_cls + WC_STYLE], WF_OWNBG  ; the face paints every pixel it
                                ; has (SPEC.md 135.3.2): no white fill under
                                ; it, and its chrome may be a cached BAND
    mov [cp_tpl + 4], ax
    mov [cp_tpl + 6], dx
    neg ax                      ; ...centred on the primary
    add ax, [vid_pw]
    shr ax, 1
    mov [cp_tpl], ax
    neg dx
    add dx, [vid_ph]
    shr dx, 1
    cmp dx, MBAR_H
    jge .y
    mov dx, MBAR_H
.y:
    mov [cp_tpl + 2], dx
    PUSH_CSDATA                 ; ES = this image as DATA (kern_mega: the
    pop es                      ; writable alias of its code selector)
    mov [es:cpw_dseg], es       ; (through the view itself: no CSDO, which
                                ; on kern_mega is a far call - vsp1)
    call cpw_tbuild             ; the icons' plane table (cpw_iplan)
    mov di, cpw_wa              ; the working area, zeroed
    mov cx, CPW_WAN / 2
    xor ax, ax                  ; (CF = 0: the answer - stosw writes no flag)
    cld
    rep stosw
    ; fall into cpw_dall: CF = 0 rides through its stores

; cpw_dall - the damage is EVERYTHING: what every path but cpw_paint draws
; under (a page change, a list event, a click). Keeps all, the flags too
; (`mov`, never `xor`: CF = 0 from cpw_open rides through; DF = 0 as ever)
cpw_dall:
    push ax
    push di
    mov di, CPW_W_DMG
    mov ax, 0
    stosw                       ; left, top: 0
    stosw
    mov ax, 7FFFh
    stosw                       ; right, bottom: everything
    stosw
    pop di
    pop ax
    ret

; -----------------------------------------------------------------------------
; cpw_close - CWV_CLOSE: a Test... reverts, and the compact template goes back
; in:  ES = the image's data view. out: nothing
;
; cpw_dseg is NOT zeroed here: cp_wclose drops MOD_CPW straight after this
; event, and the drop zeroes the bss tail it is in (a kept image, SPEC.md
; 2.8.3) or frees the image - so the next open finds 0 either way, and no
; event can reach this image between the two (its slots are disarmed)
; -----------------------------------------------------------------------------
cpw_close:
%ifdef WAL_PAGE
    call cpl_free               ; the Wallpaper page's claim (136.7.5)
%endif
    call cpv_quit               ; a Test... running reverts first (135.9.3)
    mov byte [cp_cls + WC_STYLE], 0 ; the compact face is filled for (31.1)
    push ds                     ; the compact face's template back, so a
    pop es                      ; panel opened next on CGA (or after a
    mov di, cp_tpl              ; refusal) is the window SPEC.md 31.1 pins -
    mov ax, CP_TX               ; four stosw through ES = DS, the last thing
    stosw                       ; this event does (cpw_ev restores ES and DI;
    mov ax, CP_TY               ; DF = 0 as ever: vsp1, -3)
    stosw
    mov ax, CP_TW
    stosw
    mov ax, CP_TH
    stosw
    ret

; -----------------------------------------------------------------------------
; cpw_stage - an image string at CS:SI into cp_sbuf (cp_stage's shape, this
;             image's copy). out: SI = cp_sbuf; every other register kept
; -----------------------------------------------------------------------------
cpw_stage:
    push ax
    push cx
    push di
    mov di, cp_sbuf
    mov cx, CP_SBUF - 1
.c:
    cs lodsb
    mov [di], al
    inc di
    or al, al
    loopnz .c
    mov byte [di], 0
    mov si, cp_sbuf
    pop di
    pop cx
    pop ax
    ret

; =============================================================================
; CWV_PAINT and the chrome (SPEC.md 135.3)
; =============================================================================

; -----------------------------------------------------------------------------
; cpw_org - the window's content box into the working area
; in:  [es:CPW_W_WIN]. out: nothing; every register kept
; -----------------------------------------------------------------------------
cpw_org:
    push ax
    push bx
    push dx
    mov bx, [es:CPW_W_WIN]
    call KERNEL_SEG:cw_wm_content   ; AX/DX = the content's top left
    mov [es:CPW_W_OX], ax
    mov [es:CPW_W_OY], dx
    mov ax, [bx+W_W]
    dec ax
    dec ax
    mov [es:CPW_W_CW], ax
    mov ax, [bx+W_H]
    sub ax, TITLE_H + 1
    mov [es:CPW_W_CH], ax
    pop dx
    pop bx
    pop ax
    ret

; cpw_sty - the status line's top, content-relative, in AX
cpw_sty:
    mov ax, [es:CPW_W_CH]
    sub ax, CPW_STH
    ret

; cpw_sty2 - DX = the last row above the status line's rule (its top - 2,
; content-relative): the page list's and the page area's bottom. Keeps the
; rest
cpw_sty2:
    mov dx, [es:CPW_W_CH]
    sub dx, CPW_STH + 2
    ret

; -----------------------------------------------------------------------------
; cpw_paint - CWV_PAINT: what the kernel says this paint owes, and no more
; in:  SI = the window (gfx lock held). out: nothing
;
; THE CHROME IS A CACHED BAND (SPEC.md 135.3.2, 11.96.11). The page list with
; its rule is the LEFT band and the header strip the TOP one: the furniture a
; repaint otherwise DRAWS - a 16x16 blit and a name a row, the 32x32 and two
; lines - while the whole content at four planes is twice what one save-under
; claim can hold (wm_su_take's 64,512). So a raise or a move puts those back
; as a blit and hands this paint the content minus them; the status line is
; not banked, its numbers changing under a covering window.
;
; EACH REGION IS DRAWN ONLY WHERE THE DAMAGE REACHES IT (SPEC.md 11.90.2): a
; window slid off the page body repaints the body and nothing else. The list
; is laid out whatever it is told, because the clicks read it.
; -----------------------------------------------------------------------------
CPW_BANDL   equ (CPW_LW + 1 + 7) & ~7   ; 128: the left band's extent. A band
                                ; ending mid-byte costs every restore an edge
                                ; merge down its whole height (wm_su_edge,
                                ; SPEC.md 11.96.8); the 7 body columns it takes
                                ; with it are the page's ground, and the body
                                ; repaint covers them whenever it runs
cpw_paint:
    call cpw_org
    call cpw_big
    jb cpw_small
    mov bx, si                  ; BX = the window, for the two kernel calls
    xor ax, ax                  ; AL = 0, the LEFT edge: the list and its rule
    mov cx, CPW_BANDL           ; ...out to a whole byte (below)
    CPWK wm_band
    mov al, 2                   ; the TOP edge: the header strip (and the
    mov cx, CPW_HDRH            ; list's first rows, which it spans)
    CPWK wm_band                ; (CF = 1 refused: whole paints, as before)
    mov ax, WFB_SAVEU * 256 + 1 ; ...and the promise those bands need, on
    CPWK wm_flag                ; EVERY page: what changes while covered - the
                                ; clock, a wallpaper preview - is the body's
    CPWK wm_damage              ; AX..DX = what this paint owes, SCREEN
    sub ax, [es:CPW_W_OX]
    sub cx, [es:CPW_W_OX]
    sub bx, [es:CPW_W_OY]
    sub dx, [es:CPW_W_OY]
    mov di, CPW_W_DMG           ; ...content-relative, into [CPW_W_DMG]
    stosw                       ; (AX..DX and DI are spent: each is loaded
    xchg ax, bx                 ; again below, and cpw_ev restores DI)
    stosw
    xchg ax, cx
    stosw
    xchg ax, dx
    stosw
    call cpw_lbuild
    xor ax, ax                  ; --- the list and the rule right of it
    xor bx, bx
    mov cx, CPW_LW
    call cpw_sty2
    call cpw_dhit
    jc .nl
    call cpw_list
    call cpw_sty2               ; the rule between the list and the page
    mov byte [gfx_color], CBLACK
    mov ax, CPW_LW
    xor bx, bx
    mov cx, ax
    call cpw_fill
.nl:
    mov ax, CPW_PX              ; --- the header strip
    xor bx, bx
    mov cx, [es:CPW_W_CW]
    mov dx, CPW_HDRH - 1
    call cpw_dhit
    jc .nh
    mov al, 1
    call cpw_hdr
.nh:
    mov ax, CPW_PX              ; --- the page body
    mov bx, CPW_BY
    call cpw_sty2
    call cpw_dhit
    jc .np
    call cpw_page
.np:
    call cpw_sty                ; --- the status line and its rule
    xchg ax, bx
    dec bx
    xor ax, ax
    mov dx, [es:CPW_W_CH]
    call cpw_dhit
    jc .r
    mov al, 1
    call cpw_status
.r:
    jmp cpw_dall                ; ...and every other path draws everything

; cpw_dclip - content rect AX/BX/CX/DX (inclusive) cut to this paint's
; damage: CF = 0 and the cut rect, CF = 1 nothing of it is owed. A GROUND is
; laid through this, so whatever is drawn on it outside the damage lands on
; pixels that were already right (SPEC.md 135.3.2). Keeps the rest
cpw_dclip:
    push si
    mov si, CPW_W_DMG
    cmp ax, [es:si]
    jge .1
    mov ax, [es:si]
.1:
    cmp bx, [es:si + 2]
    jge .2
    mov bx, [es:si + 2]
.2:
    cmp cx, [es:si + 4]
    jle .3
    mov cx, [es:si + 4]
.3:
    cmp dx, [es:si + 6]
    jle .4
    mov dx, [es:si + 6]
.4:
    pop si
    cmp cx, ax
    jl .no
    cmp dx, bx
    jl .no
    CLC_OR_STC .no
    ret

; cpw_dhit - does content rect AX/BX/CX/DX (inclusive) meet this paint's
; damage? CF = 0 yes. An EMPTY damage (x1 > x2) meets nothing. Keeps all
cpw_dhit:
    push si
    mov si, [es:CPW_W_DMG + 4]  ; SI = the damage's right
    cmp si, [es:CPW_W_DMG]
    jl .no                      ; empty: draw nothing at all (11.90.2)
    cmp ax, si
    jg .no
    cmp cx, [es:CPW_W_DMG]
    jl .no
    cmp bx, [es:CPW_W_DMG + 6]
    jg .no
    cmp dx, [es:CPW_W_DMG + 2]
    jl .no
    CLC_OR_STC .no
    pop si
    ret

; cpw_big - CF = 0 the window holds the face; CF = 1 it is in the SMALL state
; (cpw_small), where nothing but its line - and the Display page's Keep group
; during a Test, which that page guards itself (cpv_big) - is drawn or
; pressed (SPEC.md 135.2). Reads the content box cpw_org last wrote; keeps all
cpw_big:
    cmp word [es:CPW_W_CW], CPW_W1 - 2
    jb .r
    cmp word [es:CPW_W_CH], CPW_H1 - TITLE_H - 1
.r:
    ret

; -----------------------------------------------------------------------------
; cpw_small - the window is smaller than the face (a vid_switch while it was
; open, SPEC.md 135.2): ground and one line, and nothing that would draw past
; its edge. Closing and opening the panel again chooses the face again.
; -----------------------------------------------------------------------------
cpw_small:
    cmp byte [cp_sel], CP_IVID  ; the Display page in a test: its Keep group
    jne .line                   ; (SPEC.md 135.9.3)
    call cpv_small
    jnc cpw_big.r               ; (a `ret`)
.line:
    xor ax, ax
    xor bx, bx
    mov dx, [es:CPW_W_CH]
    dec dx
    call cpw_wfillr
    mov cx, 8
    mov dx, cx
    mov si, cpw_s_small
    mov ax, (CWHITE << 8) | CBLACK
    xor bl, bl
    jmp cpw_run

; -----------------------------------------------------------------------------
; cpw_lbuild - lay the page list out: its entries into [es:CPW_W_LIST]
; in:  nothing. out: [es:CPW_W_NL]; SI kept, AX BX CX DX DI BP spent (no
;      caller keeps one across it: each reloads, or the status line spends it)
;
; The groups are cpw_lay's, in the image; a record the compact face hides
; (SPEC.md 31.10.1 - [cp_hide]) is hidden here too, and the driver-owned pages
; (SPEC.md 31.9) go where cpw_lay says, under HARDWARE. A row that would run
; into the status line is not laid out (SPEC.md 135.3: the list does not
; scroll; it holds 13 static rows and six driver pages at 640x480).
; -----------------------------------------------------------------------------
cpw_lbuild:
    push si
    call cpw_sty
    sub ax, CPW_RH + 1
    mov bp, ax                  ; BP = the lowest top a row may have
    mov di, CPW_W_LIST
    mov dx, CPW_LT0             ; DX = the next entry's top
    xor cx, cx                  ; CL = entries (DI past them)
    mov si, cpw_lay
.next:
    cs lodsb
    cmp al, 0xFE
    ja .done                    ; FFh
    je .drv
    test al, 0x80
    jz .rec
    cmp di, CPW_W_LIST          ; --- a heading: the gap above all but the
    je .h1                      ; first
    add dx, CPW_GG
.h1:
    mov ah, 0
    call .put
    add dx, CPW_HH + CPW_HG
    jmp short .next
.rec:
    cmp al, 8                   ; --- a static row, unless the compact face
    jae .show                   ; hides it (records 8+ never are)
    push cx
    mov cl, al
    mov bl, 1
    shl bl, cl
    pop cx
    test [cp_hide], bl
    jnz .next
.show:
    call .row
    jmp short .next
.drv:                           ; --- the driver-owned pages: records
    mov al, 0xFF                ; CP_ITEMS + k for each class that publishes
    CPWC drv_cp_class_x         ; one (cp_nitems' count, SPEC.md 31.9)
    mov bl, al                  ; BL = how many (under 128)
    mov al, CP_ITEMS
.dl:
    dec bl
    js .next
    call .row
    inc al
    jmp short .dl
.done:
    mov [es:CPW_W_NL], cl
    pop si
    ret
.row:                           ; AL = the record: one row, if it fits
    cmp dx, bp
    jg .full
    mov ah, al
    mov al, 0
    call .put
    mov al, ah
    add dx, CPW_RH
.full:
    ret
.put:                           ; AL = 80h|heading or 0, AH = the record;
    cmp cl, CPW_LMAX            ; AX and DX kept
    jae .pr
    stosw
    xchg ax, dx
    stosw                       ; +2: the top
    xchg ax, dx
    inc cl
.pr:
    ret

; the static layout: 80h|n is heading n, a byte below 80h a record, FEh the
; driver pages and FFh the end (SPEC.md 135.3)
cpw_lay:
    db 0x80, 0, CP_ITIME, CP_IKEY, CP_IFDD, CP_IBAK
    db 0x81, CP_IDRV, CP_IVID, CP_ISND, 0xFE
%ifdef WAL_PAGE
    db 0x82, CP_ITHM, CP_IWAL, CP_IDOCK, 0xFF   ; (SPEC.md 136.7.1)
%else
    db 0x82, CP_ITHM, CP_IDOCK, 0xFF
%endif
cpw_heads:  dw cpw_s_h0, cpw_s_h1, cpw_s_h2

; -----------------------------------------------------------------------------
; cpw_list - the whole page list: its ground, headings, bars, icons and names
; in:  the entries built. out: nothing
;
; The ground is laid in the spans BETWEEN the headings and the selected bar,
; so no pixel of either is written twice (CLAUDE.md, Performance rule 2);
; then each row's icon and name go down on what is under them.
; -----------------------------------------------------------------------------
cpw_list:
    xor bx, bx                  ; BX = the first row not yet grounded
    call cpw_lent
    jcxz .tail
.g:
    mov dx, [es:si+2]           ; DX = this entry's top
    mov al, [es:si]
    test al, 0x80
    jnz .head
    mov al, [es:si+1]
    cmp al, [cp_sel]
    jne .gn
    call .ground                ; the selected bar: the ground above it,
    mov byte [gfx_color], CBLUE ; then the bar
    push dx
    call .bar
    pop bx
    add bx, CPW_RH - 1
    jmp short .gn
.head:                          ; a heading: dark grey words on the ground,
    and al, 0x7F                ; its text rows laid as the run and its two
    cbw                         ; margins, the rows round them the ground's
    add ax, ax
    xchg di, ax                 ; DI = the heading's index, a word (cpw_fill
    add dx, 3                   ; keeps it)
    call .ground
    push si
    push cx
    mov si, [cs:di + cpw_heads]
    xor ax, ax
    mov bx, dx
    mov cx, 3
    add dx, 7
    call cpw_wfill              ; the margin left of the run...
    mov cx, 4
    mov dx, bx
    mov ax, (CWHITE << 8) | CDGRAY
    xor bl, bl
    call cpw_run                ; ...the words alone (CX = past them)...
    xchg ax, cx
    mov cx, CPW_LW - 1
    mov bx, dx
    add dx, 7
    call cpw_wfill              ; ...and the rest of their rows, ONE fill
                                ; (white again: a renderer may leave the pen
                                ; at the ink)
    pop cx                      ; where the words were padded to 14 cells
    pop si                      ; (driver size pass 2: 18 glyph cells a list)
    mov bx, [es:si+2]
    add bx, CPW_HH - 2          ; the ground resumes under the words
.gn:
    add si, 4
    loop .g
.tail:
    call cpw_sty2               ; ...and the last span, to the rule above
    cmp bx, dx                  ; the status line
    jg .rows
    mov byte [gfx_color], CWHITE
    call .band
.rows:
    mov byte [es:CPW_W_FULL], 1 ; --- and every row's icon and name
    call cpw_lent
    jcxz .out
.r:
    test byte [es:si], 0x80
    jnz .rn
    call cpw_lrow
.rn:
    add si, 4
    loop .r
.out:
    mov byte [es:CPW_W_FULL], 0
    ret
.ground:                        ; BX = the first ungrounded row, DX = the
    cmp bx, dx                  ; next thing's top: white between
    jge .gr
    push dx
    mov byte [gfx_color], CWHITE
    dec dx
    call .band
    pop dx
.gr:
    ret
.bar:                           ; a row's bar, from its top DX: BX..DX
    mov bx, dx                  ; = the top..the top + 18 (cpw_lrow's too)
    add dx, CPW_RH - 2
.band:                          ; the list's full width, rows BX..DX;
    push cx                     ; AX spent, CX kept
    xor ax, ax
    mov cx, CPW_LW - 1
    call cpw_fill
    pop cx
    ret

; cpw_lent - SI = the list's first entry, CX = how many (no flag set: each
; caller tests CX with jcxz). Keeps the rest
cpw_lent:
    mov si, CPW_W_LIST
    mov cl, [es:CPW_W_NL]
    xor ch, ch
    ret

; -----------------------------------------------------------------------------
; cpw_lrow - one row of the list: its bar (unless a full paint laid it), its
; icon and its name
; in:  ES:SI = the entry. out: nothing; AX CX SI kept, BX DX DI spent (its
;      callers are cpw_list's loop and cpw_select)
; -----------------------------------------------------------------------------
cpw_lrow:
    push ax
    push cx
    push si
    mov dx, [es:si+2]           ; DX = the row's top
    mov al, [es:si+1]           ; AL = its record
    mov di, (CWHITE << 8) | CBLUE   ; DI = ink : ground, selected...
    cmp al, [cp_sel]
    je .full
    mov di, (CBLACK << 8) | CWHITE  ; ...or not
.full:
    cmp byte [es:CPW_W_FULL], 0
    jne .icon                   ; a full paint laid the ground and the bar
    push ax
    push dx
    mov ax, di
    mov [gfx_color], al
    call cpw_list.bar
    pop dx
    pop ax
.icon:
    push ax
    call cpw_recicon            ; AL = its 16x16 icon
    mov bx, di                  ; BL = the ground
    mov cx, CPW_LIX
    inc dx                      ; (the top + 2)
    inc dx
    xor ah, ah
    call cpw_icon
    pop ax
    mov ah, CPG_NAME            ; ...and its name, staged by CTRL.DRV
    call cpw_gate               ; SI = cp_sbuf
    mov cx, CPW_LTX
    add dx, 4                   ; (the top + 6)
    mov ax, di
    xchg al, ah                 ; AL = ink, AH = ground
    mov bl, 1
    call cpw_run
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; cpw_recicon - a record's icons and description
; in:  AL = a record
; out: AL = its 16x16 icon, AH = its 32x32 one, SI -> its one-line
;      description in the image (CS); nothing else
;
; A static page's are cpw_rtab's row; a driver's page (SPEC.md 31.9) is named
; by its CLASS - a disk's, a network's, or the generic gear.
; -----------------------------------------------------------------------------
cpw_recicon:
    push bx
    cmp al, CP_ITEMS
    jae .drv
    cbw                         ; (a record: under 128)
    add ax, ax
    add ax, ax
    xchg bx, ax
    mov ax, [cs:bx + cpw_rtab]
    mov si, [cs:bx + cpw_rtab + 2]
    pop bx
    ret
.drv:
    sub al, CP_ITEMS
    CPWC drv_cp_class_x         ; AL = its class, CF = 1 gone
    mov si, cpw_s_ddrv
    mov bx, (CWI32_GEAR << 8) | CWI16_GEAR
    jc .have
%ifdef OS88_ZIP
    cmp al, DRVC_DISK
    je .hdd
    cmp al, DRVC_ZIP            ; the Zip drive's page (SPEC.md 138.6) is a
    jne .nd                     ; disk's too: the same art, none new
.hdd:
%else
    cmp al, DRVC_DISK
    jne .nd
%endif
    mov bx, (CWI32_HDD << 8) | CWI16_HDD
.nd:
    cmp al, DRVC_NET
    jne .nn
    mov bx, (CWI32_NET << 8) | CWI16_NET
.nn:
    cmp al, 11                  ; DRVC_JOY (SPEC.md 137; the literal until os88api.inc has it)
    jne .have
    mov bx, (CWI32_JOY << 8) | CWI16_JOY
.have:
    xchg ax, bx
    pop bx
    ret

; one row per static record, in record order: 16x16, 32x32, description
%macro CPWREC 4                 ; record, icon16, icon32, description
  %if %1 != ($ - cpw_rtab) / 4
    %error "cpwide: cpw_rtab is out of record order at %1"
  %endif
    db %2, %3
    dw %4
%endmacro
cpw_rtab:
    CPWREC 0,         CWI16_SCHED,  CWI32_SCHED,  cpw_s_dsch
    CPWREC CP_ITIME,  CWI16_TIME,   CWI32_TIME,   cpw_s_dtim
    CPWREC CP_IDRV,   CWI16_DRV,    CWI32_DRV,    cpw_s_ddrv2
    CPWREC CP_IVID,   CWI16_DISP,   CWI32_DISP,   cpw_s_dvid
    CPWREC CP_ISND,   CWI16_SOUND,  CWI32_SOUND,  cpw_s_dsnd
    CPWREC CP_ITHM,   CWI16_THEME,  CWI32_THEME,  cpw_s_dthm
%ifdef WAL_PAGE                 ; the record sits after Theme, as cp_items has it
    CPWREC CP_IWAL,   CWI16_WALL,   CWI32_WALL,   cpw_s_dwal
%endif
    CPWREC CP_IDOCK,  CWI16_DOCK,   CWI32_DOCK,   cpw_s_ddck
    CPWREC CP_IFDD,   CWI16_FLOPPY, CWI32_FLOPPY, cpw_s_dfdd
    CPWREC CP_IKEY,   CWI16_KEYB,   CWI32_KEYB,   cpw_s_dkey
    CPWREC CP_IBAK,   CWI16_FLOPPY, CWI32_FLOPPY, cpw_s_dbak ; 31.17: a disk
%if ($ - cpw_rtab) / 4 != CP_ITEMS
  %error "cpwide: cpw_rtab needs one row per static record (CP_ITEMS)"
%endif

; -----------------------------------------------------------------------------
; cpw_hdr - the header strip: the page's 32x32 icon, its title, its line
; in:  AL = 1 a full paint (the strip's ground and rule first), 0 a page change
; out: nothing
;
; On a page change nothing is erased: the icon is opaque, and each line is a
; font_run padded with its own paper to the right edge (cpw_runp), so the new
; words replace the old in one pass (CLAUDE.md, Performance rules 1-2).
; -----------------------------------------------------------------------------
cpw_hdr:
    or al, al
    jz .text
    mov ax, CPW_PX                  ; --- the strip's ground, the rule and
    xor bx, bx                      ; the two rows of air under it
    mov dx, CPW_HRY - 1
    call cpw_wfillr
    mov byte [gfx_color], CBLACK
    mov bx, CPW_HRY
    mov dx, bx
    call cpw_fill
    inc bx
    mov dx, CPW_HDRH - 1
    call cpw_wfill
.text:
    mov al, [cp_sel]
    mov [es:CPW_W_LSEL], al
    push ax
    call cpw_recicon            ; AH = the 32x32 icon, SI = the line
    mov al, ah
    mov ah, 1
    mov bl, CWHITE
    mov cx, CPW_PX + CPW_HIX
    mov dx, CPW_HIY
    call cpw_icon
    mov di, si                  ; the line, for after the title
    pop ax
    push ax                     ; the record, for the line below
    mov ah, CPG_NAME
    call cpw_gate               ; SI = the title, staged
    mov cx, CPW_PX + CPW_HTX
    mov dx, CPW_HTY
    mov ax, (CWHITE << 8) | CBLACK
    mov bl, 1
    call cpw_runp
    pop ax
    cmp al, CP_ITEMS
    jb .ln                      ; a static page: its own row's line
    mov ah, CPG_LINE            ; a driver page may bring its own (SPEC.md
    call cpw_gate               ; 31.9.4): AX:SI in its segment, CF = 1 none
    jc .ln
    push ds                     ; ...copied into the icon buffer (free now
    push cx                     ; the icon is down) because the font reads
    mov ds, ax                  ; through DS and cp_sbuf holds 27 characters
    mov di, CPW_W_ICON          ; (DI: the generic line is not wanted)
    mov cx, CPW_LINEMAX
.cl:
    lodsb                       ; ovlchk: lods DS = the driver's segment (AX)
    stosb
    or al, al
    loopnz .cl
    mov byte [es:di-1], 0       ; bound hit: terminate (a no-op on the NUL)
    pop cx
    pop ds
    mov si, CPW_W_ICON
    mov bl, 2                   ; BL = 2: the line is the window's (ES)
    jmp short .lr
.ln:
    xor bl, bl                  ; BL = 0: the line is the image's (CS)
    mov si, di
.lr:
    mov cx, CPW_PX + CPW_HTX
    mov dx, CPW_HDY
    mov ax, (CWHITE << 8) | CBLACK
    jmp cpw_runp

; -----------------------------------------------------------------------------
; cpw_page - the page area: a wide page's own paint, or the HOSTED compact one
; in:  nothing. out: nothing
;
; The Drivers list is cpd_paint's (SPEC.md 135.8). Hosted (SPEC.md 135.3): cp_page's own erase covers the compact pane's rect,
; CPW_HW x CP_CH from the page area's top left, so this lays the ground only
; to its right and below it, and CTRL.DRV paints the page at the hosted origin
; through the gate. Every page is hosted until a wave-2 page takes its record
; (SPEC.md 135.9, 135.11).
; -----------------------------------------------------------------------------
cpw_page:
    mov al, [cp_sel]            ; AL = the page (no paint's input)
%ifdef WAL_PAGE
    cmp al, CP_IWAL             ; the Wallpaper page (136.7); any other page
    je cpw_wal_paint            ; gives its claim back
    call cpl_free               ; (AL kept)
%endif
    cmp al, CP_IVID             ; the Display page draws itself (135.9)...
    je .vid
    mov byte [es:CPV_LIVE], 0   ; ...and builds itself afresh after another
    call cpw_dwant              ; CF = 0: the Drivers list - its own page,
    jnc cpd_paint               ; which asks CPW_D_ON whether this is a fresh
    mov byte [es:CPW_D_ON], 0   ; entry (135.5.1): any other page clears it
    cmp al, CP_ITHM
    je cpw_thm_paint            ; the Theme page is drawn natively (135.11)
    cmp al, CP_IBAK
    je cpw_bak_paint            ; ...and the Backup page (31.17.5)
    mov bx, [es:CPW_W_WIN]
    mov ah, CPG_HPAINT          ; the page FIRST: CF = 1 says it was a WIDE
    call cpw_gate               ; driver page, which lays its own ground over
    jc cpw_dsync.r              ; the whole page area (SPEC.md 135.3.1)
    mov ax, CPW_PX + CPW_HW     ; right of the hosted rect
    mov bx, CPW_BY
    mov dx, CPW_HB - 1
    call cpw_wfillr
    mov bx, CPW_HB              ; ...and the ground under it: the pages'
    jmp cpd_groundb             ; ground from the hosted rect's foot
.vid:
    mov byte [es:CPW_D_ON], 0
    jmp cpv_page

; -----------------------------------------------------------------------------
; cpw_dsync - after a hosted page acted: the Drivers page comes back when its
; Ports view went Back (SPEC.md 31.15) - the hosted pane is replaced whole
; in:  nothing. out: nothing
; -----------------------------------------------------------------------------
cpw_dsync:
    cmp byte [es:CPW_D_ON], 0
    jne .r
    call cpw_dwant              ; CF = 0 wanted
    jc .r
    jmp cpd_paint
.r:
    ret

; -----------------------------------------------------------------------------
; cpw_status - the status line (SPEC.md 135.3): free memory, drivers loaded of
; how many, and that the settings are saved at the close
; in:  AL = 1 a full paint (always drawn, its rule and margins too), 0 only if
;      a number changed. out: nothing
; -----------------------------------------------------------------------------
cpw_status:
    push ax
    call COLD_SEG:mmf_osapi_mem_avail   ; AX = the heap's largest claim, KB
    mov cx, ax
    pop ax
    xor dx, dx                  ; DL = loaded, DH = rows
    mov bx, drv_tab
    mov ah, DRV_MAX
.d:
    cmp word [bx+DRVR_FILE], 0
    je .dn
    inc dh
    cmp word [bx+DRVR_SEG], 0
    je .dn
    inc dl
.dn:
    add bx, DRVR_SIZE
    dec ah
    jnz .d
    or al, al
    jnz .draw
    cmp cx, [es:CPW_W_SKB]
    jne .draw
    cmp dx, [es:CPW_W_SLD]
    je .out
.draw:
    mov [es:CPW_W_SKB], cx
    mov [es:CPW_W_SLD], dx
    mov di, CPW_W_STR           ; compose: "412K free - 3 of 14 drivers loaded
    xchg ax, cx                 ; - settings saved when the panel closes"
    mov bx, dx                  ; BX = the counts (cpw_ucat keeps it)
    mov si, cpw_s_st1           ; SI: each cat leaves it on the next string
    call cpw_ucat               ; (st1, st2, st3 lie end to end, below)
    mov al, bl
    cbw                         ; (a count of drv_tab rows: under 128)
    call cpw_ucat
    mov al, bh
    cbw
    call cpw_ucat
    call cpw_sty
    xchg bx, ax                 ; BX = the band's top
    mov byte [gfx_color], CBLACK    ; the rule above it
    dec bx
    xor ax, ax
    mov cx, [es:CPW_W_CW]
    dec cx
    mov dx, bx
    call cpw_fill
    inc bx
    mov byte [gfx_color], CLGRAY    ; the band's rows above and below the text
    lea dx, [bx+2]
    call cpw_fill
    add bx, 11
    mov dx, [es:CPW_W_CH]
    dec dx
    call cpw_fill
    sub bx, 8                   ; ...and its left margin (AX is 0 still)
    mov cx, 7                   ; (8 wide, so the text is on a byte:
    lea dx, [bx+7]              ; font_run's single store, SPEC.md 6.1)
    call cpw_fill
    mov cx, 8
    mov dx, bx
    mov si, CPW_W_STR
    mov ax, (CLGRAY << 8) | CBLACK
    mov bl, 2
    call cpw_runp
.out:
    ret

; cpw_utoa - AX as decimal at ES:DI, DI advanced to the NUL it writes; AX,
; CX, DX spent
cpw_utoa:
    ; STKBALANCE-OK: a 0 pushed first, one digit pushed a turn, and the second loop pops until it pops that 0 - balanced by VALUE, which no walk can follow
    mov cx, 10                  ; (the 0 under the digits is the NUL: no
    xor dx, dx                  ; count, no BX banked - vsp1, -5)
    push dx
.dv:
    xor dx, dx
    div cx
    add dl, '0'
    push dx
    or ax, ax
    jnz .dv
.em:
    pop ax
    stosb
    or al, al
    jnz .em
    dec di
    ret

; cpw_ucat - cpw_utoa, then cpw_strcat: AX as decimal and the image string
; at CS:SI after it; DI at the NUL, SI past it; AX, CX, DX spent
cpw_ucat:
    call cpw_utoa
    ; fall into cpw_strcat

; cpw_strcat - the image string at CS:SI onto ES:DI, NUL kept; DI at the NUL,
; SI past it
cpw_strcat:
    push ax
.c:
    cs lodsb
    stosb
    or al, al
    jnz .c
    dec di
    pop ax
    ret

; =============================================================================
; The edges (SPEC.md 135.3): the list's are this image's, the page area's go
; to the hosted page through the gate
; =============================================================================

; -----------------------------------------------------------------------------
; cpw_click - CWV_CLICK: CX/DX = the SCREEN point, SI = the window
; -----------------------------------------------------------------------------
cpw_click:
    call cpw_org
%ifdef OS88UI_SBDRAG
    mov byte [os88ui_sbd_on], 0 ; A PRESS CANNOT ARRIVE DURING A LIVE THUMB
                                ; DRAG (SPEC.md 13.10.5.7): one that is set
                                ; here lost its release, and must not route
                                ; this gesture's edges to a table (cpw_edge)
%endif
    mov byte [es:CPW_W_LIT], 0  ; ...nor may a lost release's pressed look
    mov ax, cx
    sub ax, [es:CPW_W_OX]
    mov bx, dx
    sub bx, [es:CPW_W_OY]
    cmp byte [cp_sel], CP_IVID  ; the Display page takes the whole window's
    je cpv_click                ; press: its test holds the list (135.9.3)
    call cpw_big                ; the small state: nothing to press (135.2)
    jb .none
    cmp ax, CPW_LW
    jl .list
    cmp bx, CPW_BY
    jl .none                    ; the header: nothing to press
    push ax
    call cpw_sty
    dec ax
    cmp bx, ax
    pop ax
    jge .none                   ; the status line
%ifdef WAL_PAGE
    cmp byte [cp_sel], CP_IWAL
    je cpw_wal_click            ; the Wallpaper page's own press (136.7.3)
%endif
    cmp byte [cp_sel], CP_ITHM
    je cpw_thm_click            ; the Theme page's own press (135.11)
    cmp byte [cp_sel], CP_IBAK
    je cpw_bak_click            ; the Backup page's (31.17.5)
    cmp byte [es:CPW_D_ON], 0   ; the Drivers page's own press (135.8)
    jne cpd_click
    mov ah, CPG_HCLICK          ; the page: the hosted page's own press
    call cpw_gate
    jmp cpw_dsync
.list:
    or ax, ax
    jl .none                    ; the border
    call cpw_lent               ; which row?
    jcxz .none
.l:
    test byte [es:si], 0x80
    jnz .ln
    mov ax, [es:si+2]
    cmp bx, ax
    jl .ln
    add ax, CPW_RH - 1
    cmp bx, ax
    jl .hit
.ln:
    add si, 4
    loop .l
.none:
    ret
.hit:
    mov al, [es:si+1]
    cmp al, [cp_sel]
    je .none                    ; already showing
    ; fall into cpw_select

; -----------------------------------------------------------------------------
; cpw_select - make record AL the page, redrawing what changed (SPEC.md
;              135.3): the row losing the bar, the row gaining it, the header
;              strip and the page area - never the chrome around them
; in:  AL = a record; the entries built. out: nothing
; -----------------------------------------------------------------------------
cpw_select:
    mov ah, [cp_sel]
    mov [cp_sel], al
%ifdef OS88_DRIVERS
    mov byte [cp_dview], 0      ; another page: Drivers comes back as its list
%endif
    xchg al, ah
    call cpw_lfind              ; the row the bar leaves...
    jc .new
    call cpw_lrow
.new:
    mov al, ah
    call cpw_lfind              ; ...and the one it arrives at
    jc .hdr
    call cpw_lrow
.hdr:
    xor al, al
    call cpw_hdr
    jmp cpw_page

; cpw_lfind - record AL -> ES:SI = its list entry; CF = 1 not shown
cpw_lfind:
    push cx
    call cpw_lent
    jcxz .no
.l:
    test byte [es:si], 0x80
    jnz .n
    cmp [es:si+1], al
    je .yes
.n:
    add si, 4
    loop .l
.no:
    stc
.yes:                           ; (`cmp` equal leaves CF = 0)
    pop cx
    ret

; -----------------------------------------------------------------------------
; cpw_up / cpw_drag - the release and the drag (SPEC.md 13.8.3) belong to
; whatever took the press: a live thumb drag is a table's (cpwkit.inc,
; SPEC.md 13.10.5), a wide control's arm is CPW_ID0 and up (the kit's,
; cpwkit.inc), and anything else is the hosted page's own, so its body runs
; through the gate with the edge's registers.
;
; A wide control TRACKS the pointer as every control in the system does
; (SPEC.md 13.8.2): a drag off it draws it up, a drag back on draws it down
; again, and [CPW_W_LIT] is what the glass shows, so a pointer moving inside
; or outside it costs a compare and no pixels. The page answers "is this
; content point over control AX" and draws the change.
; -----------------------------------------------------------------------------
cpw_up:
    mov ah, CPG_HUP
    jmp short cpw_edge
cpw_drag:
    mov ah, CPG_HDRAG
cpw_edge:
    call cpw_org
    call cpw_big                ; the small state: no edge acts or draws...
    jnb .ok
    cmp byte [cp_sel], CP_IVID  ; ...but the Display page guards its own,
    jne .r                      ; cpv_up. (In the other order the `je .ok`
.ok:                            ; was `74 08`, kern_emu's COLD_SEG 0874h
                                ; three bytes after [cp_sel]'s low byte EAh
                                ; once SPEC.md 34.15.2 grew the .bss:
                                ; mod_cfix's scan would have re-pointed it,
                                ; MOVABLE-COLD-PLAN 4)
%ifdef OS88UI_SBDRAG
    CPWC os88ui_sbdragging      ; a thumb drag owns the gesture whole
    jnc .thumb
%endif
    push ax
    CPWC os88ui_armed           ; AX = the armed control, 0 = none
    cmp ax, CPW_ID0
    jae .wide
    pop ax
%ifdef WAL_PAGE
    cmp byte [cp_sel], CP_IWAL  ; (the Wallpaper page arms only wide controls)
    je .r
%endif
    call cpw_gate
    jmp cpw_dsync
.wide:
    pop bx                      ; BH = the edge, AX = the armed control
    cmp bh, CPG_HUP
    je .up
    sub cx, [es:CPW_W_OX]       ; --- the drag: the point, content-relative
    sub dx, [es:CPW_W_OY]
    cmp byte [cp_sel], CP_IVID
    je cpv_drag
    cmp byte [cp_sel], CP_ITHM
    je cpw_thm_drag
    cmp byte [cp_sel], CP_IBAK
    je cpw_bak_drag
%ifdef WAL_PAGE
    cmp byte [cp_sel], CP_IWAL
    je cpw_wal_drag
%endif
    jmp cpd_drag
.up:
    mov byte [es:CPW_W_LIT], 0  ; the release puts it up, whatever it does
    cmp byte [cp_sel], CP_IVID  ; the Display page's controls (135.9.5)
    je cpv_up
    CPWC os88ui_fire            ; a wide control's release: disarmed, and the
%ifdef WAL_PAGE                 ; page's to act on - the Wallpaper page's
    cmp byte [cp_sel], CP_IWAL  ; buttons (136.7.3), the Theme page's (135.11),
    je cpw_wal_up               ; else the Drivers page's (135.8)
%endif
    cmp byte [cp_sel], CP_ITHM
    je cpw_thm_up
    cmp byte [cp_sel], CP_IBAK
    je cpw_bak_up
    jmp cpd_rel
%ifdef OS88UI_SBDRAG
.thumb:                         ; --- the table whose thumb the press took
    mov bx, CPD_TB
    cmp byte [cp_sel], CP_IVID
    jne .tb
    mov bx, CPV_TB
.tb:
    cmp ah, CPG_HUP
    je cpk_tbdrop
    jmp cpk_tbdrag
%endif
.r:
    ret

; cpw_lit - the tracking test every page's drag makes: AL = 1 the pointer is
; over the armed control, 0 not. ZF = 1 when that is what the glass already
; shows (nothing to draw); else [CPW_W_LIT] = AL and ZF = 0. Keeps all
cpw_lit:
    cmp al, [es:CPW_W_LIT]
    je .r
    mov [es:CPW_W_LIT], al
.r:
    ret

; cpw_key - CWV_KEY: AX = the key, SI = the window. The Drivers page's, or the
; hosted page's.
cpw_key:
    cmp byte [cp_sel], CP_IVID  ; the Display page's: Esc reverts a test
    je cpv_key
    call cpw_org
    call cpw_big                ; the small state: no key acts or draws
    jb cpw_tick.r
%ifdef WAL_PAGE
    cmp byte [cp_sel], CP_IWAL  ; the Wallpaper page takes no key
    je cpw_tick.r
%endif
    cmp byte [es:CPW_D_ON], 0
    jne cpd_key                 ; the Drivers page: Up and Down
    mov bx, ax
    mov ah, CPG_HKEY
    jmp cpw_gate

; cpw_tick - CWV_TICK: the hosted Date/Time page's clock, when it is showing,
; or a driver page's DSV_CPTICK (SPEC.md 31.9.4) - CTRL.DRV's cp_tick_x asks
; that page again, hosted or wide alike
cpw_tick:
    mov al, [cp_sel]            ; (AL: no tick's input)
    cmp al, CP_IVID             ; a Test... counting down (SPEC.md 135.9.4)
    je cpv_tick
    cmp al, CP_ITIME
    je .host
    cmp al, CP_ITEMS            ; a driver's page (31.9.4)
    jb .r
.host:
    call cpw_org                ; (the last window event's window)
    call cpw_big                ; the small state: no clock drawn over it
    jb .r
    mov ah, CPG_HTICK
    jmp cpw_gate
.r:
    ret

; -----------------------------------------------------------------------------
; cpw_listev - CWV_LIST: a driver came up or went down (cp_list's call in
; CTRL.DRV), so the list's membership may have moved: the list, and the
; status line's numbers. A selection that went with it (cp_drv_gone_x) brings
; the header and the page.
; -----------------------------------------------------------------------------
cpw_listev:
    mov al, KIND_CTRL           ; (DI is cpw_ev's to restore)
    KDOOR inst_find_kind        ; DI = the panel's record
    mov bx, [di+I_WIN]
    jc .r
    mov [es:CPW_W_WIN], bx
    call cpw_org
    call cpw_big                ; the small state: nothing drawn (135.2); the
    jb .r                       ; next full paint builds the list anyway
    call cpw_lbuild
    call cpw_list
    xor al, al
    call cpw_status
    mov al, [cp_sel]
    cmp al, [es:CPW_W_LSEL]
    je .same
    xor al, al
    call cpw_hdr
    jmp cpw_page
.same:
    cmp byte [es:CPW_D_ON], 0   ; a driver came up or went by itself: the
    je .r                       ; Drivers page's rows and its DETAILS
    call cpd_build              ; (the same rows: a driver's coming or going
    mov bx, CPD_TB              ; moves no drv_tab row, so the count, the top
    call cpk_tbrows             ; and the scroll bar's picture stand - the
    jmp cpd_det                 ; rows alone, cpwpages' finding)
.r:
    ret

; =============================================================================
; The Drivers page (SPEC.md 135.8) is cpw_drv.inc, below
; =============================================================================
; cpw_dwant - CF = 0 the catalog belongs on the screen: the Drivers page
; showing its list. Keeps all
cpw_dwant:
    cmp byte [cp_sel], CP_IDRV
    stc
    jne .r
    cmp byte [cp_dview], 1      ; CF = 1 just when it is 0...
    cmc                         ; ...and CF = 0 then
.r:
    ret

; -----------------------------------------------------------------------------
; cpw_cat - a drv_tab row's record in CPWIDE.DAT's catalog, by its FILE name
; in:  AL = the row. out: CF = 0 and ES:DI = the record; CF = 1 none (DI
;      spent). Every other register kept
; The records are fixed (CWD_CAT_SZ) and a 0 byte follows the last, where the
; next FILE would start (135.7): no count to load.
; -----------------------------------------------------------------------------
cpw_cat:
    push ax
    push bx
    push si
    call cpd_rowp               ; BX = the row
    mov si, [bx + DRVR_FILE]    ; DS:SI = its name
    mov di, CPW_WSZ + CWD_OFFCAT        ; (a constant: cpwfmt.inc's)
.r:
    cmp byte [es:di + CWD_C_FILE], 1    ; the 0 after the last record:
    jb .out                     ; CF = 1, none
    xor bx, bx
.c:
    mov al, [si + bx]
    cmp al, [es:di + bx]
    jne .n
    or al, al
    jz .out                     ; (CF = 0 from the `or`...
    inc bx
    cmp bx, 12
    jb .c
    jmp short .out              ; ...and from the `cmp`)
.n:
    add di, CWD_CAT_SZ
    jmp short .r
.out:
    pop si
    pop bx
    pop ax
    ret

%include "cpw_drv.inc"

; --- the image's strings ------------------------------------------------------
cpw_s_h0    equ cpl_s_sys       ; the Wallpaper page's 'SYSTEM': one copy
                                ; in the image, at its MOD_MAX_KB
cpw_s_h1:   db 'HARDWARE', 0
cpw_s_h2:   db 'APPEARANCE', 0
cpw_s_dsch: db 'How programs share the processor.', 0
cpw_s_dtim: db 'Set the clock, and how the menu bar shows it.', 0
cpw_s_ddrv2: db 'Browse and configure device drivers.', 0
cpw_s_dvid: db 'Choose the display adapter and its mode.', 0
cpw_s_dsnd: db 'Where tones go, and a test of the card.', 0
cpw_s_dthm: db 'Choose colours and desktop effects.', 0
cpw_s_ddck: db 'Where the dock sits, and whether it hides.', 0
cpw_s_dwal: db 'Cover the desktop with a repeating picture.', 0
cpw_s_dfdd: db 'The floppy drives this machine has.', 0
cpw_s_dkey: db 'The keyboard layout, and a place to try it.', 0
cpw_s_dbak: db 'Copy the settings to a floppy, and back.', 0
cpw_s_ddrv: db 'Settings this driver publishes.', 0
cpw_s_small: db 'Close and reopen the Control Panel.', 0
cpw_s_st1:  db 'K free - ', 0      ; these three END TO END: cpw_status
cpw_s_st2:  db ' of ', 0            ; walks them with one SI
cpw_s_st3:  db ' drivers loaded - settings saved when the panel closes', 0
%if cpw_s_st2 - cpw_s_st1 != 10 || cpw_s_st3 - cpw_s_st2 != 5
  %error "cpwide: cpw_status walks st1, st2 and st3 with one SI: end to end"
%endif

%include "cpw_thm.inc"          ; the Theme page (SPEC.md 135.11), same image
%include "cpw_bak.inc"          ; the Backup page (SPEC.md 31.17.5), same image
%include "cpw_wal.inc"          ; the Wallpaper page (SPEC.md 136.7), same image

; KGO_PAIR's hop for this image (kernel.asm): cpw_kgo / cpw_cgo
KGO_PAIR cpw

; cpw_wfillr - cpw_wfill out to the content's right edge: CX = the width - 1
; (and so out); cpw_wfill - cpw_fill in white: [gfx_color] = CWHITE. Both
; FALL INTO cpw_fill, cpwkit.inc's first code
cpw_wfillr:
    mov cx, [es:CPW_W_CW]
    dec cx
cpw_wfill:
    mov byte [gfx_color], CWHITE
.fall:
%include "cpwkit.inc"           ; the widget kit (SPEC.md 135.5), same image
%if cpw_fill - cpw_wfill.fall != 0
  %error "cpwide: cpw_wfill falls into cpw_fill, so cpwkit.inc must open with it"
%endif
%include "cpw_vid.inc"          ; the Display page (SPEC.md 135.9), same image

; CPWIDE.DAT (SPEC.md 135.6), LAST of the image's initialised bytes: the
; blob tools/cpwdat.py wrote (build/cpwdat.bin, a prerequisite of the
; kernel's assembly), immutable - nothing writes a byte of it, so a KEPT
; image (SPEC.md 2.8.3) is its file's own. Read through ES, at CPW_WSZ
section .modv

; -----------------------------------------------------------------------------
; cpw_icond - cpw_icon's body (cpwkit.inc jumps here; its contract): one icon
; out of CPWIDE.DAT, its transparent pixels the ground
; in:  AL = the icon's index (CWI16_* or CWI32_*), AH = 0 a 16x16 / 1 a
;      32x32; BL = the ground colour; CX/DX = x/y, content-relative
; out: nothing; every register kept
;
; An icon has no mask (SPEC.md 135.6): every nibble is stored XORed with the
; icon's KEY, a colour none of its opaque pixels uses, so a 0 nibble is a
; transparent pixel. On a byte, and when OSAPI_GFX_BLITP's probe takes the
; block, cpw_iplan makes it planes and ONE BLITP copies them (SPEC.md
; 135.3.3). Otherwise each 0 nibble is made ground ^ key, the byte is XORed
; with the key in both nibbles, and the result is staged; the buffer goes
; down in ONE OSAPI_GFX_BLIT4, no ground under it, any ground colour. The
; copy is `es lodsb` / `stosb`, ES the image's data view on both sides
; (SPEC.md 2.8.6's rule for a module's lods), at this assembly's constants
; (cpwfmt.inc), never the header's.
; -----------------------------------------------------------------------------
cpw_icond:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    add cx, [es:CPW_W_OX]
    add dx, [es:CPW_W_OY]
    push cx                     ; the screen position, for the blit
    push dx
    mov bh, bl                  ; BH = the ground
    mov dx, (16 << 8) | 7       ; DH = the side, DL = log2 of its bytes
    mov bp, CPW_WSZ + CWD_OFFKEY            ; BP = its keys' table...
    mov si, CPW_WSZ + CWD_OFF16             ; SI = its block
    or ah, ah
    jz .s
    mov dx, (32 << 8) | 9
    mov bp, CPW_WSZ + CWD_OFFKEY + CWI16_N
    mov si, CPW_WSZ + CWD_OFF32
.s:
    xor ah, ah
    add bp, ax                  ; ...BP = its key
    mov cl, dl
    shl ax, cl
    add si, ax                  ; SI = its pixels
    mov dl, [es:bp]             ; DL = the key
    mov bp, sp                  ; [bp] y, [bp+2] x
    mov cl, dh
    xor ch, ch                  ; CX = the side
    test byte [bp+2], 7         ; --- on a byte, and the planes take it? one
    jnz .pk                     ; OSAPI_GFX_BLITP: a copy, not BLIT4's run
    push bx                     ; a colour (SPEC.md 135.6)
    push dx
    mov ax, [bp+2]
    mov bx, [bp]
    mov dx, cx
    mov di, 0C000h              ; (the PROBE, walking a clip: CF only)
    call KERNEL_SEG:api_gfx_blitp
    pop dx
    pop bx
    jc .pk
    call cpw_iplan              ; the planes, DI = their step, BP = G
    jmp short .go
.pk:
    mov al, dl                  ; --- 4bpp for BLIT4: every 0 nibble the
    mov ah, 0x11                ; ground ^ key, the byte XORed with the key
    mul ah                      ; AL = the key in both nibbles
    mov dl, al                  ; DL = it, DH = the side
    xor bh, dl
    and bh, 0x0F                ; BH = ground ^ key
    mov bl, bh
    mov cl, 4
    shl bl, cl                  ; BL = (ground ^ key) << 4
    mov al, dh
    mul al
    shr ax, 1
    xchg cx, ax                 ; CX = the bytes
    mov di, CPW_W_ICON
    cld
.b:
    es lodsb
    test al, 0xF0
    jnz .h
    or al, bl
.h:
    test al, 0x0F
    jnz .l
    or al, bh
.l:
    xor al, dl
    stosb
    loop .b
    mov bp, dx
    mov cl, 9
    shr bp, cl                  ; BP = the stride, half the side
    xor di, di                  ; (DI 0: BLIT4)
.go:
    mov cl, dh
    xor ch, ch
    mov dx, cx                  ; CX = DX = the side
    pop bx                      ; (y)
    pop ax                      ; (x)
    mov si, CPW_W_ICON          ; ES:SI = the staged pixels or planes
    or di, di
    jz .b4
    call KERNEL_SEG:api_gfx_blitp
    jmp short .out
.b4:
    call KERNEL_SEG:api_gfx_blit4
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; cpw_iplan - an icon's stored pixels (ES:SI, DH = its side) as PLANES at
; CPW_W_ICON for OSAPI_GFX_BLITP, its key's transparent nibbles the ground
; (BH), DL = the key. Plane-major: plane p is side x side / 8 bytes at
; p x that, a row side / 8 of them.
; out: DI = 4000h + the plane step (the clip walk asked for), BP = the row
;      stride; AX BX CX SI spent, DX kept
;
; Eight pixels (four bytes) at a time, and no bit at a time: cpw_tp turns a
; byte into its two pixels' bits as four 2-bit fields, one a plane; four of
; those are a 4x4 matrix of fields, and two swaps transpose it, so CL CH DL DH
; are the eight pixels' planes 0..3. The key is put right after, on whole
; planes: m (the opaque pixels) is the OR of the four, and a plane is
; itself ^ G ^ (D & m), with G the ground's bit and D the ground's ^ the
; key's, as 00h/FFh bytes (cpw_tpm). Stored planar, the icons would pack
; 950 bytes worse (SPEC.md 135.6), so this is the price of the 4bpp file.
; -----------------------------------------------------------------------------
cpw_iplan:
    push dx
    mov al, bh                  ; --- the masks: D0 D1 G0 G1 D2 D3 G2 G3 as
    xor al, dl                  ; words, a plane's bit to 00h/FFh
    mov ah, bh
    mov di, cpw_tpm
    mov cx, 2
.m:
    shr al, 1                   ; (D's pair as one word, then G's: BH is
    sbb bl, bl                  ; free once AL and AH hold the ground - two
    shr al, 1                   ; stores where there were four, vsp1, -8)
    sbb bh, bh
    mov [es:di], bx
    shr ah, 1
    sbb bl, bl
    shr ah, 1
    sbb bh, bh
    mov [es:di+2], bx
    add di, 4
    loop .m
    mov al, dh
    mul al                      ; AX = side x side
    mov cl, 3
    shr ax, cl
    xchg bp, ax                 ; BP = a plane's bytes
    lea ax, [bp+si]
    add ax, bp
    add ax, bp
    add ax, bp                  ; (half the side squared: the stored bytes)
    mov [es:cpw_tpe], ax
    mov bx, cpw_tp
    mov di, CPW_W_ICON
.g:
    es lodsb                    ; --- four bytes, their fields
    es xlatb
    mov cl, al
    es lodsb
    es xlatb
    mov ch, al
    es lodsb
    es xlatb
    mov dl, al
    es lodsb
    es xlatb
    mov dh, al
    mov ax, dx                  ; the 2x2 blocks: CL CH's right halves for
    shr ax, 1                   ; DL DH's left
    shr ax, 1
    shr ax, 1
    shr ax, 1
    xor ax, cx
    and ax, 0F0Fh
    xor cx, ax
    shl ax, 1
    shl ax, 1
    shl ax, 1
    shl ax, 1
    xor dx, ax
    mov al, ch                  ; ...and inside each block
    shr al, 1
    shr al, 1
    xor al, cl
    and al, 33h
    xor cl, al
    shl al, 1
    shl al, 1
    xor ch, al
    mov al, dh
    shr al, 1
    shr al, 1
    xor al, dl
    and al, 33h
    xor dl, al
    shl al, 1
    shl al, 1
    xor dh, al
    mov al, cl                  ; m, in both bytes
    or al, ch
    or al, dl
    or al, dh
    mov ah, al
    push ax
    and ax, [es:bx - 8]
    xor ax, [es:bx - 6]
    xor cx, ax                  ; planes 0 and 1
    pop ax
    and ax, [es:bx - 4]
    xor ax, [es:bx - 2]
    xor dx, ax                  ; planes 2 and 3
    mov [es:di], cl
    mov [es:bp+di], ch
    add di, bp
    add di, bp
    mov [es:di], dl
    mov [es:bp+di], dh
    sub di, bp
    sub di, bp
    inc di
    cmp si, [es:cpw_tpe]
    jb .g
    lea di, [bp + 4000h]        ; DI = the plane step, the walk asked for
    pop dx
    mov bp, dx
    mov cl, 11
    shr bp, cl                  ; BP = side / 8, the row stride
    ret

; cpw_tbuild - cpw_tp: byte b's two pixels (b's high nibble the left) as
; four fields, plane 0's at bits 7..6 down to plane 3's at 1..0, each
; field the left pixel's bit then the right's. Every register kept
cpw_tbuild:
    push ax
    push bx
    push cx
    push dx
    xor bx, bx
.t:
    mov dl, bl
    mov dh, bl
    mov cl, 4
    shr dh, cl
    mov cx, 4
.p:
    shr dh, 1
    rcl ah, 1
    shr dl, 1
    rcl ah, 1
    loop .p
    mov [es:bx + cpw_tp], ah
    inc bl
    jnz .t
    pop dx
    pop cx
    pop bx
    pop ax
    ret

    align 2, db 0               ; (on a word, as it has always been)
cpw_dat:
    incbin "cpwdat.bin"
    align 2, db 0               ; (and the bss tail after it on one too)

section .modvb                  ; ...and its bss: the data view's name and the
cpw_bss:                        ; working area, zeros in the file
cpw_dseg:   resw 1              ; this image's data view (0 = not open).
                                ; Written at open through the view (ES);
                                ; read [cs:]
cpw_wa:     resb CPW_WAN        ; the working area (above, SPEC.md 135.5.1)
cpw_tpe:    resw 1              ; cpw_iplan: the stored pixels' end...
cpw_tpm:    resb 8              ; ...its masks (at cpw_tp - 8, [bx - n])...
cpw_tp:     resb 256            ; ...and its table, built at open
section .text
%endif
