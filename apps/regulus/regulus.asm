; =============================================================================
; os8088 - apps/regulus/regulus.asm - REGULUS RUN, the SPINE
;
; docs/REGULUS-SPEC.md is the binding contract and apps/regulus/rrabi.inc is
; that contract as constants; docs/plans/REGULUS-PLAN.md section 4 is why it is
; shaped like this. The spine is segment 0 of REGULUS.O88 and the only code of
; the game that ever calls the kernel:
;
;   * the identity: the header, the window, every callback (SPEC.md 20.12.5)
;   * the launch claim: nine module SLOTS, five shared DATA segments and the
;     topic store, all OP_ZERO parts of one carve, granted or refused before
;     a sector is read
;   * the module manager: a lazy part read into its slot (os88pinto.inc) AT THE
;     DOOR and RESIDENT there; a load is the image its last EXIT left,
;     checked, bound and INITed; rr_mcall, the far call into a slot
;   * the services modules far-call back into (rr_svc)
;   * the one fullscreen bracket and the frame loop inside it
;   * the debug block, at RR_DBG_OFF, and the taps
;
; NOTHING GAME-SPECIFIC GOES HERE. If a routine knows what a ship is, it is in
; the wrong segment. tools/rrbudget.py prints its size every build and WATCHES
; it past 40KB; the %error at the foot of this file is its segment's end.
; =============================================================================
%include "os88api.inc"
    OS88_HEADER 'Regulus Run', rr_entry, OS88_F_ICON | OS88_F_PARTS, OS88_HIGH | OS88_HIGHMEM
%include "os88parts.inc"        ; (a slot's CODE selector: rr_bpair's pair,
                                ; as op_cseg's - SPEC.md 20.12.13)
    OS88_ICON16                 ; a ship, nose up, on a white tile
    dw 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff
    dw 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff, 0xffff
    dw 0x0000, 0x0180, 0x0180, 0x03c0, 0x03c0, 0x07e0, 0x0660, 0x0e70
    dw 0x1e78, 0x3e7c, 0x7ffe, 0x7ffe, 0x63c6, 0x4182, 0x0180, 0x0000
    OS88_ICON16_END
%include "rrabi.inc"
%include "rrpstore.inc"         ; RR_PSTORE_KB: THE PILOT STORE (rrface.py --store,
                                ; REGULUS-SPEC 21.8), TABLES past RRF_OFF
%include "rrlayout.inc"         ; RRS_*_N/_AT: the DERIVED carve (rrbudget.py
                                ; --emit, REGULUS-SPEC 2) - the spine's alone
%define NVX_PEER                ; (NAV's peer rows' offsets: rr_npool's
%define NVX_NOCTX               ; THE POOL, 23.19.13 - rrnavx.inc)
%include "rrnavx.inc"
%include "rrencdir.inc"         ; REGULUS.ENC's directory (rrenc.py): THE BASE
%if ENC_BASE && ENC_BCHG > RR_RUNRAM_LEAST - RRE_HLIST - ENC_STAGE
 %error "THE BASE set does not fit the least machine's run's RAM (REGULUS-SPEC 23.15.2)"
%endif                          ; fits the least machine, so every run loads it
%if ENC_ESSN > RR_RUNRAM_LEAST - RRE_HLIST - ENC_STAGE
 %error "THE ESSENTIALS (the CORE sets, a pilot's end set, three meetings) do not fit the least machine's run's RAM (REGULUS-SPEC 23.19.4)"
%endif                          ; ...nor, at their worst, the always-loaded
%include "rrgalv.inc"             ; GALVER, GENVER (rrgal.py --emit: the fence)
%include "rrshipf.inc"          ; the slot fence's limits (rrship.py emit-fence)
%include "rrtopic.inc"          ; the TOPICS' equates (rrtext.py --emit, 19.11)
%include "rrkits.inc"           ; THE KITS' table (rrgroup.py kits, 7.6)
%include "rrcgadsw.inc"         ; RR_CGAD: make RRCGAD=1's (21.8.2), off shipped
%include "rrwatchsw.inc"        ; RR_WATCH: make RRWATCH=1's, THE WATCHDOG (19.10.10)
%include "rrev.inc"             ; THE EVERYTHING PART's sections (rrgroup.py every)
%include "../kernel/lzfilt.inc" ; LZ_UNE8: THE IMAGE's modules' filter (7.6)
%if RRK_WIN + RRK_ROOM > RRP_OFF
 %error "the topic window passes MODELS' PROPS (REGULUS-SPEC 11.6.4)"
%endif
%include "sndpkg.inc"           ; SOUND.DRV's FM verbs (SPEC.md 34.12)

; --- THE DEBUG BLOCK (rrabi.inc RRDB_*; tools/rrprobe.py reads it) -----------
rr_dbg:
    db 'RRDB'
    db RR_ABI
    times RRDB_NMOD - 5 db 0
    db RR_NMOD                  ; (a host walks the module directory with it)
    times RRDB_INFO - RRDB_NMOD - 1 db 0
    dw rr_info, rr_sres         ; RRDB_INFO, RRDB_SRES
    times RRDB_MDIR - RRDB_SRES - 2 db 0    ; (spare: the cache's until RR_ABI 70)
    dw rr_mdir                  ; RRDB_MDIR
    times RRDB_SIZE - RRDB_MDIR - 2 db 0
%if (rr_dbg - $$) != RR_DBG_OFF || ($ - rr_dbg) != RRDB_SIZE
 %error "the debug block is RRDB_SIZE bytes at RR_DBG_OFF"
%endif
rr_sdue:                        ; THE SOUND-DUE WORD (REGULUS-SPEC 9, 14.2):
    dw 0                        ; rate periods rr_sndpt has not taken. The
%if (rr_sdue - $$) != RR_SDUE_OFF ; hook adds, rr_sndpt takes them all, and a
 %error "the sound-due word is at RR_SDUE_OFF" ; module's RR_SNDPOLL reads it
%endif
rr_opt:                         ; THE OPTIONS RECORD (rrabi.inc RRO_*,
    db 0, 0, 1, 1, 0, 0, 0, 0   ; REGULUS-SPEC 5.3): interlace off, 16 dust,
    db 0, 0, 1, 0               ; sound and music on; no file read yet (DEFS)
%if (rr_opt - $$) != RR_OPT_OFF || ($ - rr_opt) != RRO_SIZE
 %error "the options record is RRO_SIZE bytes at RR_OPT_OFF"
%endif
rr_sdir:                        ; THE SAVE DIRECTORY (REGULUS-SPEC 19.7.4):
    db RRRW_NONE, 0             ; the folder's why, CUR (none), then where
    dw rr_srec                  ; the ONE record is (rr_srec, in the bss)
    times RRSS_N db RRSW_EMPTY  ; ...and each slot's RRSW_*
    db 0
%if (rr_sdir - $$) != RR_RUN_OFF || ($ - rr_sdir) != RRSAV_SIZE
 %error "the save directory is RRSAV_SIZE bytes at RR_RUN_OFF"
%endif

; --- the part table's rows (os88parts.inc), in rrabi.inc's order -------------
RR_ROW_BLK      equ 0                       ; THE CARVE (REGULUS-SPEC 2.5, RR_ABI
                                            ; 171): ONE OP_ZERO row cut at
                                            ; paragraphs (rrlayout.inc's *_AT) -
                                            ; THE MODULE BLOCK, THE ADAPTER'S
                                            ; BLOCK (2.4: cut at the door,
                                            ; rr_bcut), STATE, SCENE, MODELS,
                                            ; THE TOPIC STORE (and a debug
                                            ; package's X1)
RR_ROW_MOD      equ 1                       ; ...then the lazy parts: DBG's
                                            ; (a debug package's alone)...
RR_ROW_SEG      equ RR_NSLOT                ; rr_segd's WORDS: a slot's by its
RR_NWORD        equ RR_NSLOT + RR_NSEG      ; number, then the shared segments'
%ifdef RR_DEBUG                             ; DBG's row, only in a DEBUG
RR_NMODP        equ 1                       ; package (make RRDEBUG=1: the
%else                                       ; owner, 2026-12-07 - DBG is not
RR_NMODP        equ 0                       ; a release feature, REGULUS-SPEC 16)
%endif
RR_ROW_EV       equ RR_ROW_MOD + RR_NMODP   ; ...THE EVERYTHING PART and THE
RR_ROW_KIT      equ RR_ROW_EV + 1           ; KITS (7.6, RR_ABI 135: rr_gread)...
RR_ROW_WT       equ RR_ROW_KIT + 1          ; ...THE WINDOW'S PICTURE, three
RR_NWT          equ 3                       ; (colour, mono tall, mono short:
                                            ; REGULUS-SPEC 15.11, rrwintitle.py)
RR_ROW_ENC      equ RR_ROW_WT + RR_NWT      ; ...and THE ENCOUNTER PACK, REGULUS.ENC
                                            ; (23.14.2): read by RRSV_ENCRD only
%ifndef RR_RAHW
RR_RAHW         equ 4                       ; the read-ahead's width at a door,
%endif                                      ; in 4.5KB chunks (REGULUS-SPEC 2.3)
RR_TEXT_MAX     equ 3840                    ; MODELS' bytes the TEXT may use
                                            ; (rrtext.py's MAXSIZE; rrbudget
                                            ; holds the two the same)

%macro RR_TAP 1                 ; a tap: a not-taken branch with nobody home
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jz %%no
    mov ax, %1                  ; (AH = 0: no stage)
    call rr_tap
%%no:
%endmacro

; =============================================================================
; the entry proc, and the window
; =============================================================================
rr_entry:
    clc                         ; kern_small refuses the relative mouse, and
    call OSAPI_MOUSE_REL        ; Regulus Run refuses kern_small: no FSXF_RATE
    jc .small                   ; there and a 70.5KB heap (overall plan 3)
    push es                     ; (op_load spends ES)
    call op_load                ; THE LAUNCH CLAIM, all of it, before a sector
    pop es                      ; of a module is read. A refusal has said why
    jc .out                     ; in a toast (SPEC.md 20.12.3)
    mov si, rr_tpl
    call OSAPI_WM_CREATE
    jc .out
    OS88_REGION_MOVABLE rr_ret
    mov [rr_win], bx
    call rr_wsize               ; the picture's size on each adapter (15.11)
    mov si, rr_menus
    call OSAPI_MENU_SET
    call OSAPI_GET_TICKS        ; RRSV_RAND's state: the system ticks since
    mov [rr_seed], ax           ; boot, the user's own time (18.17)
    call rr_oload               ; the options file, once (REGULUS-SPEC 5.3)
    call rr_rload               ; the save slots, once (19.7)
    mov byte [rr_dbg + RRDB_FSXM], RRG_NOMODE
    mov bx, [rr_win]
    clc
.out:
    ret
.small:
    push ds
    pop es
    mov si, rr_t_small
    xor cx, cx
    call OSAPI_TOAST
    stc
    ret
rr_ret:                         ; (the region's relocation proc: it holds no
    ret                         ; word naming itself outside the bracket)

; =============================================================================
; THE WINDOW'S FACE (REGULUS-SPEC 15.11): one picture - the scene, the name and
; PRESS ENTER, tools/rrwintitle.py's - put down in ONE blit, every pixel once
; (the class is WF_OWNBG). The picture is a part read into a claim of the
; WINDOW'S (rr_wtget) and given back at the door (rr_fly), so it is never in
; memory during play and the launch claim does not carry it. The About text,
; and a face with no picture (no room, no disk, a display the blit refuses),
; are opaque runs and fills (rr_tface).
; =============================================================================
rr_paint:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bx, [rr_win]
    call OSAPI_WM_CONTENT       ; AX = the content's left, DX = its top
    mov [rr_wx], ax
    mov [rr_wy], dx
    call OSAPI_WM_GEOM          ; CX = its width, DX = its height
    jc .x
    mov [rr_ww], cx
    mov [rr_wh], dx
    cmp byte [rr_wtno], 0       ; inside the door (a bracket's restore): no
    je .pic                     ; picture is read now - the door's end paints
    mov byte [rr_wtpend], 1     ; once, when the bracket is over (rr_fly)
    jmp short .x
.pic:
    call rr_wtget               ; ES = the picture
    jc .bare
    call rr_wtdraw
    jnc .ab
.bare:
    mov si, rr_bare_t
    mov cl, RR_BAREN
    call rr_tface
.ab:
    cmp byte [rr_abon], 0       ; THE ABOUT CARD last, over the picture
    je .x                       ; (SPEC.md 12.2, 20.5.1: os88ui's, the
    mov bp, sp                  ; kernel's region armed for this paint)
    mov es, [bp]                ; (ES = the kernel's again: the entry's)
    mov bx, [rr_win]
    mov si, rr_ablines
    call os88ui_about_d
.x:
..@rr_pop8:                     ; (size pass: rr_fly's and rr_tpset's tail,
    pop es                      ; and from DI rr_repaint's)
    pop bp
..@rr_pop6:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; rr_wtpick - AL = the picture's part row for the display the window is on:
; colour on a VGA or an EGA (the planes), mono SHORT on a 640 x 200 desktop,
; mono TALL on the rest (Hercules, an MCGA at 480 lines, a VESA desktop -
; which OSAPI_GFX_BLITP refuses). Clobbers BX, CX, DX
rr_wtpick:
    mov bx, [rr_win]
    call OSAPI_FSX_CAPS         ; DL = the window's display's VID_* kind
    mov al, RR_ROW_WT
    cmp dl, VID_VGA
    je .x
    cmp dl, VID_EGA
    je .x
    mov al, RR_ROW_WT + 2
    cmp dl, VID_CGA
    je .x
    push ax
    call OSAPI_VIDEO            ; BX = the screen's height
    pop ax
    cmp bx, 300
    jb .x
    mov al, RR_ROW_WT + 1
.x:
    ret

; rr_wtget - CF=0: ES = the picture the window's display wants, held; CF=1:
; none (no room for its claim, its read failed, or its bytes are not one).
; A held picture of another display's is given back first. The claim is the
; part's length and op_into's 1,536 for the read, regrown to the length
; after it and declared MOVABLE (rr_wtmove). Clobbers all but DS
rr_wtget:
    call rr_wtpick              ; AL = the row
    cmp word [rr_wtseg], 0
    je .ld
    cmp al, [rr_wtrow]
    je .have
    call rr_wtfree
.ld:
    mov [rr_wtrow], al
    call op_row                 ; SI = its row
    mov ax, [si + OP_R_LEN]
    cmp ax, 65535 - 1536 - 15
    ja .no                      ; (hostile: no read could hold it)
    add ax, 1536
    push ax                     ; the read's room, in bytes
    add ax, 15
    mov cl, 4
    shr ax, cl
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P            ; DX = the claim
    pop cx
    jc .no
    mov [rr_wtseg], dx
    mov es, dx
    mov dx, cx
    mov al, [rr_wtrow]
    call op_row
    mov di, op_name
    mov al, [op_table + OP_T_FMT]
    call op_into                ; CX = its bytes, at ES:0
    jc .bad
    cmp cx, [es:RRW_SIZE]       ; THE HEAD (15.11), hostile until proved: its
    jne .bad                    ; own length...
    cmp word [es:0], 'RW'       ; ...the signature and the version...
    jne .bad
    cmp byte [es:3], 1
    jne .bad
    mov ax, [es:RRW_STRIDE]     ; ...the bits exactly the part: the stride by
    mul word [es:RRW_H]         ; the rows (by four planes on a colour one)
    jc .bad                     ; and the head
    cmp byte [es:2], 'C'
    jne .m
    cmp ax, 16384               ; (a plane's bytes: BLITP's step is 14 bits)
    jae .bad
    cmp ax, [es:RRW_PSTEP]
    jne .bad
    shl ax, 1
    shl ax, 1
.m:
    add ax, RRW_HEAD
    jc .bad
    cmp ax, cx
    jne .bad
    mov ax, [es:RRW_W]          ; ...the width the stride's, 1..255 rows
    add ax, 7
    mov cl, 3
    shr ax, cl
    cmp ax, [es:RRW_STRIDE]
    jne .bad
    mov ax, [es:RRW_H]
    dec ax
    cmp ax, 255
    jae .bad
    mov ax, [es:RRW_SIZE]       ; the read's room given back: the length
    add ax, 15
    mov cl, 4
    shr ax, cl
    mov dx, [rr_wtseg]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P            ; (a shrink: in place)
    jc .mv
    mov [rr_wtseg], dx
.mv:
    mov dx, [rr_wtseg]
    mov ax, rr_wtmove
    call OSAPI_MEM_MOVABLE
.have:
    mov es, [rr_wtseg]
    clc
    ret
.bad:
    call rr_wtfree
.no:
    stc
    ret

; rr_wtmove - the picture's claim moved (SPEC.md 66): BX was, DX is now
rr_wtmove:
    mov [rr_wtseg], dx
    ret

; rr_wtfree - the picture's claim given back, if one is held. Keeps every
; register
rr_wtfree:
    push dx
    xor dx, dx
    xchg dx, [rr_wtseg]
    or dx, dx
    jz .x
    call OSAPI_MEM_FREE
.x:
    pop dx
    ret

; rr_wtdraw - ES = the picture: put down at the content's origin, one
; OSAPI_GFX_BLITP (its planes, an armed clip region walked) or one
; OSAPI_GFX_BLIT1 (white on black), then the content past it, when the
; window is bigger, one fill right of it and one under it. CF=1: the blit
; refused and nothing is drawn. Clobbers all but DS, ES
rr_wtdraw:
    mov si, RRW_HEAD
    mov bp, [es:RRW_STRIDE]
    mov cx, [es:RRW_W]          ; the picture, cut to the content (a window
    cmp cx, [rr_ww]             ; the screen clamped: no region is armed on
    jbe .w                      ; a window nothing covers, so the box is the
    mov cx, [rr_ww]             ; only fence)
.w:
    mov dx, [es:RRW_H]
    cmp dx, [rr_wh]
    jbe .h
    mov dx, [rr_wh]
.h:
    mov ax, [rr_wx]
    mov bx, [rr_wy]
    cmp byte [es:2], 'C'
    jne .mono
    or ax, ax                   ; BLITP refuses a block off the screen in x:
    jns .l                      ; whole bytes off the left are skipped here
    neg ax                      ; (the origin is snapped to 8, SPEC.md 11.94)
    cmp ax, cx
    jae .rest                   ; (none of it on the screen)
    sub cx, ax
    push cx
    mov cl, 3
    shr ax, cl
    pop cx
    add si, ax
    xor ax, ax
.l:
    push ax
    push bx
    push cx
    push dx
    call OSAPI_VIDEO            ; AX = the screen's width
    mov di, ax
    pop dx
    pop cx
    pop bx
    pop ax
    sub di, ax                  ; ...and past the right, cut to it
    jbe .rest
    cmp cx, di
    jbe .r
    mov cx, di
.r:
    mov di, [es:RRW_PSTEP]
    or di, 4000h                ; (DI bit 14: a region WALKED, SPEC.md 5.4.3.6)
    call OSAPI_GFX_BLITP
    jc .x
    jmp short .rest
.mono:
    push ax
    mov ax, (CBLACK << 8) | CWHITE ; a set bit white, a clear one black
    call OSAPI_GFX_BLIT1_PEN
    pop ax
    call OSAPI_GFX_BLIT1
    jc .x
.rest:
    mov ax, [rr_wx]             ; the content right of the picture...
    mov cx, ax
    add ax, [es:RRW_W]
    add cx, [rr_ww]
    dec cx
    mov bx, [rr_wy]
    mov dx, bx
    add dx, [rr_wh]
    dec dx
    call rr_tfill
    mov ax, [rr_wx]             ; ...and under it
    mov cx, [es:RRW_W]
    cmp cx, [rr_ww]
    jbe .u
    mov cx, [rr_ww]
.u:
    add cx, ax
    dec cx
    add bx, [es:RRW_H]
    call rr_tfill
    clc
.x:
    ret

; rr_tfill - AX, BX, CX, DX = x1, y1, x2, y2 (inclusive) filled black;
; nothing when the rect is empty. Keeps every register
rr_tfill:
    cmp cx, ax
    jl .x
    cmp dx, bx
    jl .x
    push ax
    mov al, CBLACK
    call OSAPI_SET_COLOR
    pop ax
    call OSAPI_GFX_FILL
.x:
    ret

; rr_tface - SI = CL lines of RR_TXTW cells, white on black from the
; content's (8, 8), 12 rows apart, every other pixel of the content one fill:
; the About text, and the face with no picture. Clobbers all but DS, ES
rr_tface:
    mov bx, [rr_wy]             ; BX = the first row not yet drawn
    mov dx, bx
    add dx, 8                   ; DX = this line's top
.l:
    push cx
    push dx
    mov ax, [rr_wx]             ; the rows above the line
    mov cx, ax
    add cx, [rr_ww]
    dec cx
    dec dx
    call rr_tfill
    pop bx                      ; BX = the line's top
    mov dx, bx
    add dx, 7
    mov cx, ax
    add cx, 7
    call rr_tfill               ; its left margin...
    add ax, 8 + RR_TXTW * 8     ; ...its right...
    mov cx, [rr_wx]
    add cx, [rr_ww]
    dec cx
    call rr_tfill
    push bx
    mov cx, [rr_wx]             ; ...and its text, one opaque run
    add cx, 8
    mov dx, bx
    mov ax, (CBLACK << 8) | CWHITE
    call OSAPI_FONT_RUN
    pop bx
    add bx, 8
    mov dx, bx
    add dx, 4
    add si, RR_TXTW + 1
    pop cx
    dec cl
    jnz .l
    mov ax, [rr_wx]             ; the rows under the last line
    mov cx, ax
    add cx, [rr_ww]
    dec cx
    mov dx, [rr_wy]
    add dx, [rr_wh]
    dec dx
    jmp rr_tfill

; rr_wsize - at the entry, BX = the window, ES = the kernel's: the frame that
; makes the content the picture's size on each adapter (OSAPI_WM_PREFER),
; its chrome what the template's frame has round its content
rr_wsize:
    call OSAPI_WM_GEOM          ; CX, DX = the template's content (CF = 1,
    mov ax, [es:bx + W_W]       ; not shown yet: the size is answered anyway)
    sub ax, cx                  ; AX = the chrome across
    mov cx, [es:bx + W_H]
    sub cx, dx                  ; CX = and down
    mov dx, ax
    add dx, RRW_WIDE
    mov [rr_sizes], dx          ; VGA (and EGA) and Hercules TALL, the CGA
    mov [rr_sizes + 4], dx      ; SHORT
    mov [rr_sizes + 8], dx
    mov dx, cx
    add dx, RRW_TALL
    mov [rr_sizes + 2], dx
    mov [rr_sizes + 6], dx
    add cx, RRW_SHORT
    mov [rr_sizes + 10], cx
    mov si, rr_sizes
    call OSAPI_WM_PREFER
    ret

rr_about:                       ; the ABOUT slot (SPEC.md 12.2): the
    mov byte [rr_abon], 1       ; system's card, os88ui's (REGULUS-SPEC
    mov bx, [rr_win]            ; 15.11; the owner, Q143: "about card to
    mov si, rr_ablines          ; its normal spot") - the next key, click or
    jmp os88ui_about            ; paint takes it down (rr_onkey)
rr_repaint:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bx, [rr_win]
    call OSAPI_WM_CLIP_SET
    jc .n
    call rr_paint
.n:
    jmp ..@rr_pop6

; rr_onup - the release of a press in the content (WC_ONMOUSEUP; the press's
; WC_ONCLICK is rr_ret): CX, DX on the screen. Inside the content it is the
; Enter key's - the About text down, or into the game (REGULUS-SPEC 15.11)
rr_onup:
    push si
    mov si, cx
    mov di, dx
    mov bx, [rr_win]
    call OSAPI_WM_CONTENT       ; AX, DX = the content's origin
    sub si, ax
    sub di, dx
    call OSAPI_WM_GEOM          ; CX, DX = its size
    jc .x
    cmp si, cx                  ; (unsigned: left of it or above it is out)
    jae .x
    cmp di, dx
    jae .x
    mov al, 13
    call rr_onkey
.x:
    pop si
    ret

rr_onkey:                       ; AL = the key
    cmp byte [rr_abon], 0
    je .key
    mov byte [rr_abon], 0
    jmp short rr_repaint
.key:
    cmp al, 13
    jne rr_ret
rr_oncmd:                       ; the Game menu's one item: Fly
; -----------------------------------------------------------------------------
; rr_fly - THE DOOR. A window callback: UI task, gfx lock held.
;
; Everything the bracket will need from the kernel that a REAL-MODE bracket on
; kern_mega cannot ask for is asked HERE (REGULUS-SPEC 6): the segments, the
; adapter's capabilities, and the first mode's modules, read off the disk.
; -----------------------------------------------------------------------------
rr_fly:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    call rr_wtfree              ; THE WINDOW'S PICTURE given back first, and
    mov byte [rr_wtno], 1       ; none read until the door is over (15.11)
    mov ax, cs                  ; who we are, for the modules' context blocks
    mov [rr_scs], ax            ; (rr_main asks again: a real-mode bracket's
    mov ax, ds                  ; copy of this region is somewhere else)
    mov [rr_sds], ax
    mov bx, cs                  ; CS and DS two selectors at the door: the
    sub ax, bx                  ; kernel runs protected (kern_mega), so a
    jz .dr                      ; real-mode bracket will refuse a file write
    mov al, 1                   ; (rr_sv_fwrite defers it to the exit)
.dr:
    mov [rr_dpm], al
    mov byte [rr_dbg + RRDB_ERR], 0
    mov byte [rr_geom + RRG_MODE], RRG_NOMODE
    call rr_segs
    jc .bad
    mov bx, [rr_win]
    call OSAPI_FSX_CAPS         ; AX = the settable modes, DL = the VID_* kind
    mov [rr_caps], ax
    xor dh, dh
    mov [rr_kind], dx
    mov [rr_info + RRI_KIND], dl
    mov bl, MEMP_AVAIL          ; the heap as it stands, for the debugger: the
    call OSAPI_MEM_P            ; game claims nothing after launch
    jnc .av
    xor ax, ax
    xor bx, bx
.av:
    mov [rr_info + RRI_FREE], bx
    mov [rr_info + RRI_LARGE], ax
    ; --- THE ALTERNATES (REGULUS-SPEC 7.1): of a slot whose directory rows
    ; are RRMC_ALT, the ONE this machine loads - rr_alt, a byte a slot
    ; (rr_vid slot V's, rr_r3id slot W2's). A new alternate is a row of
    ; rr_mdir and a line here.
    mov byte [rr_vid], RRM_VP   ; a VGA or an EGA with mode 0Dh: slot V's
    mov byte [rr_r3id], RRM_R3DP ; occupant is VP, not VID, and slot W2's
    test word [rr_caps], 1 << FSXM_VGA0D ; the planar R3D (REGULUS-SPEC 8.3,
    jz .nvp                     ; 11.5)
    cmp byte [rr_kind], VID_VGA ; (the CAPS' answer, kept: OSAPI_MEM_P took
    je .r3                      ; AX and DX)
    cmp byte [rr_kind], VID_EGA
    je .r3
.nvp:                           ; else the format VID's PICK takes first:
    mov byte [rr_vid], RRM_VID
    mov byte [rr_r3id], RRM_R3DH ; a LONE Hercules - the kernel will flip to
    test word [rr_caps], FSXC_PAGE1 ; its page 1 (SPEC.md 53.10.2) - draws
    jnz .r3                     ; the hidden page (REGULUS-SPEC 8.4); a
    mov byte [rr_r3id], RRM_R3D ; Hercules beside a colour card COMPOSE (its
    test word [rr_caps], 1 << FSXM_HERC ; vid_cand), the 1bpp R3D;
    jnz .r3                     ; else CGA's 320x200, the 2bpp one, and
    mov byte [rr_r3id], RRM_R3DC ; VID's CGA build with it (VIDC, 13)
    mov byte [rr_vid], RRM_VIDC
.r3:
    call rr_bcut                ; THE ADAPTER'S BLOCK cut for this machine
    jc .bad                     ; (REGULUS-SPEC 2.4) - again if it moved
    cmp byte [rr_opt + RRO_DEFS], 0 ; no options file: the machine's defaults
    je .od                      ; (5.3), once
    mov byte [rr_opt + RRO_DEFS], 0
    call OSAPI_CPU_INFO         ; AL = the tier: an 8088-class machine
    cmp al, CPU_8086            ; (8088/8086/V20/V30) takes FAST BACKDROPS and
    mov al, 1                   ; INTERLACE on every adapter...
    jne .o2
    mov [rr_opt + RRO_FACET], al
    jmp short .o1
.o2:                            ; ...a 286 or later FULL (FACET stays 0) and
    cmp byte [rr_r3id], RRM_R3DC ; the interlace on 1bpp alone (R3D, R3DH:
    je .od                      ; Hercules both), whole on CGA, EGA and VGA
    cmp byte [rr_r3id], RRM_R3DP
    je .od
.o1:
    mov [rr_opt + RRO_ILACE], al
.od:
    call rr_sndprobe            ; what sound there is (RRSV_SNDINFO's answer)
    mov word [rr_swseg], 0FFFFh ; no wake word until SND's INIT names one
    mov al, RR_RAHW             ; THE KERNEL'S READ-AHEAD, COMMANDED (SPEC.md
    call OSAPI_DSK_CACHE        ; 18.95.8; REGULUS-SPEC 2.3): the width the
                                ; game's own reads gain from, held for the
                                ; door and its bracket; DSK_RAH_AUTO again
                                ; at .out (the caller owns putting it back)
    test byte [rr_dbg + RRDB_FLAGS], RRDF_RESUME ; (a return door that had no
    jnz .door                   ; disk: this Enter goes back into the flight)
    mov byte [rr_emode], RRMO_TITLE
    ; --- THE DOOR PROPER, and THE RETURN DOOR (REGULUS-SPEC 7.4): everything
    ; a bracket cannot do on every kernel - read a part - is done here, and a
    ; bracket that wanted a module not resident in its slot comes back to
    ; here for it (rr_redo), STATE and SCENE as they stood
.door:
    mov byte [rr_tfail], 0      ; (a topic this door cannot read: no loop)
    call rr_cfill               ; THE RESIDENT MODULES: the door's reads -
    jc .bad                     ; this machine's KIT, THE EVERYTHING PART's
                                ; section A (the bases, the ART, TEXT, PROPS,
                                ; THE TOPIC STORE) and THE IMAGE (7.6)
    call rr_ckld                ; the cockpit composer (13.2.1), when wanted
    jc .bad                     ; (one the bracket asked for: K5, not a loop)
    call rr_glyld               ; the glyphs, once, into TABLES (13.4)
    mov al, [rr_emode]
    call rr_setmode             ; the mode's modules, loaded and INITed
    jc .bad
    xor ax, ax
    xchg al, [rr_want]          ; a module a load inside the bracket wanted
    or al, al                   ; and the mode does not name (Shift+F10's DBG)
    jz .prep
    call rr_mapid
    jc .prep
    mov bl, [si + 1]
    xor bh, bh
    shl bx, 1
    cmp al, [rr_slnv + bx + 1]
    je .prep
    call rr_mload
    jc .bad
.prep:
    call rr_gopend              ; the door's one bar ends (7.6.10): the
                                ; bracket's door takes the widget down
    mov si, rr_rlist
    mov di, rr_rlist_bank
    call os88real_prep          ; every segment word's real-mode twin, banked
    mov cx, FSXF_RATE | FSXF_REAL
    jnc .ask
    mov cx, FSXF_RATE           ; one has none (above 1MB): stay protected
.ask:
    mov ax, rr_main
    mov bx, [rr_win]
    mov dx, RR_RATE_DIV
    mov di, rr_hook
    xor si, si                  ; FSXR_REAL in, the kernel's answer out
    xor bp, bp                  ; no FSXL_ list: nothing is read by READ_SEQ...
    test byte [rr_sndf], RRSNI_FMUP
    jz .run                     ; ...but a claimed FM chip is written through
    mov bp, rr_fsxl             ; SOUND.DRV, which a real-mode bracket must
.run:                           ; carry low (SPEC.md 53.2.3, W4)
    call OSAPI_FSX_RUN
    mov si, rr_t_fsx
    jc .say
    xor al, al
    xchg al, [rr_redo]
    or al, al
    jz .ran
    call rr_dwrite              ; (a write the bracket deferred: its bytes are
    call rr_rflush              ; in a slot the loads are about to reuse;
    call rr_sdload              ; the slot RRRQ_LOAD sent us for, 19.7.4;
    call rr_edload              ; the encounter sets RRSV_ENCRD kept, 23.14.3;
    mov al, [rr_dbg + RRDB_MODE] ; and the run's save it kept)
    mov [rr_emode], al          ; THE RETURN DOOR: the mode the bracket was
    or byte [rr_dbg + RRDB_FLAGS], RRDF_RESUME ; in (or going to), resumed
    mov ax, cs                  ; (who we are HERE again: a real-mode bracket
    mov [rr_scs], ax            ; left its copy's paragraphs in these, and the
    mov ax, ds                  ; loads below bind the modules with them)
    mov [rr_sds], ax
    jmp .door
.ran:
    cmp byte [rr_dbg + RRDB_ERR], 0
    je .out
.bad:
    call rr_gopend              ; (a failed door's bar, 7.6.10)
    call rr_unload_all
    mov si, rr_t_disk           ; K5: a part or a module's file could not be
    cmp byte [rr_dbg + RRDB_ERR], RRE_READ ; read - the disk is out. Enter
    je .say                     ; tries again (and a resumed flight stays so)
    and byte [rr_dbg + RRDB_FLAGS], ~RRDF_RESUME & 0xFF
    mov si, rr_t_mod
.say:
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
.out:
    call rr_dwrite              ; a write the bracket could not make
    call rr_rflush              ; ...and the run's save it kept (18.22)
    call rr_osave               ; the options, when they changed (5.3)
    call rr_fmoff               ; the chip back, whatever the bracket did
    mov al, DSK_RAH_AUTO        ; the read-ahead the kernel's to size again
    call OSAPI_DSK_CACHE
    mov byte [rr_wtno], 0       ; the window's picture again: a paint the
    xor al, al                  ; door put off is made now, once (15.11)
    xchg al, [rr_wtpend]
    or al, al
    jz .pp
    call rr_repaint
.pp:
    jmp ..@rr_pop8

; =============================================================================
; the bracket
; =============================================================================

; rr_hook - FSXF_RATE's hook (SPEC.md 53.2.2): AX = the periods since it last
; ran. It counts and does nothing else - no kernel call, no stack to speak of,
; and it touches no segment word, so it is safe from its first call; the ready
; byte is there because a protected-mode call before the real-mode entry
; writes the copy that is about to be overwritten (53.2.3).
rr_hook:
    cmp byte [rr_hookon], 0
    je .n
    add [rr_periods], ax
    add [rr_sdue], ax           ; (the sound's periods owed: rr_sndpt)
    add [rr_clk], ax            ; (the clock's periods: rr_clock)
%if RR_WATCH
    cmp byte [rr_dbg + RRDB_WDOG], 0 ; THE WATCHDOG (REGULUS-SPEC 19.10.10):
    jne .n                      ; not once fired - else the periods with no
    add [rr_dbg + RRDB_WDC], ax ; sign of the foreground (.frame and rr_sndpt
    mov ax, [rr_dbg + RRDB_WDC] ; zero the count) - 3 s of them 'D', and
    mov bl, 'D'                 ; over a disk transfer (rr_hush's 8000h) a
    cmp ax, RR_WDP              ; stop of 20 s 'T' (19.10.10.1: the third
    jb .n                       ; freeze painted nothing in 60 s)
    or ah, ah
    jns rr_wdfire
    mov bl, 'T'
    cmp ax, 8000h + RR_WDT
    jae rr_wdfire
%endif
.n:
    ret
%if RR_WATCH

; THE WATCHDOG (REGULUS-SPEC 19.10.10, the owner, 2026-12-16): the frame
; loop and the sound service point are the foreground's signs of life;
; RR_WDP rate periods (3.0 s) with neither, and no disk transfer begun
; (rr_hush's 8000h), and the foreground has STOPPED - the hook still runs,
; so IT paints what the spine last knew in the screen's top left corner, on
; every page the mode shows, once (RRDB_WDOG latched for the bracket), with
; no kernel call and a few words of stack (SPEC.md 53.2.2):
;   row 0  WD mm ssvv ee llll pppp - the mode row, the last verb called
;          (slot, verb; slot | 80h: it returned), the last service (| 80h:
;          returned), the frame stage list's place (rr_lp), the hook's SP
;   rows 1-4  28 words of the stack from that SP, raw: the kernel's IRQ0
;          frame and above it the stopped code's own (decoded on the host:
;          tools/rrwatch.py)
RR_WDP      equ 110             ; rate periods: 110 / 36.41 Hz = 3.0 s
RR_WDT      equ 728             ; ...over a disk transfer: 20.0 s (19.10.10.1)
RR_WDW      equ 7               ; stack words a row
RR_WDX      equ 2               ; the text's first column (a Hercules monitor
                                ; can hide the first: MartyPC's glass does)
rr_wdidle:                      ; THE FRAME LOOP IDLE with the hook silent
    pushf                       ; (19.10.10.1): 'H', from the foreground, at
    cli                         ; IF = 0 so the hook cannot paint across it
    mov bl, 'H'
    call rr_wdfire
    popf
    ret
rr_wdfire:                      ; (from rr_hook: SP its entry SP, DS ours;
    cmp byte [rr_dbg + RRDB_WDOG], 0 ; BL = 'D', 'T' or 'H': row 0's mark)
    jne .x
    mov byte [rr_dbg + RRDB_WDOG], 2 ; (firing: counted no more, one paint)
    mov [rr_wdmk], bl
    mov bp, sp
    cld
    cmp byte [rr_geom + RRG_MODE], RRG_NOMODE
    jne .md                     ; no mode on the card: nothing to paint on,
    xor ax, ax                  ; and the watchdog armed again from zero
    mov [rr_dbg + RRDB_WDC], ax
    mov [rr_dbg + RRDB_WDOG], al
    ret
.md:
    cmp byte [rr_geom + RRG_FMT], RRF_PLANAR16
    jne .p
    mov dx, 3C4h                ; mode 0Dh: the planar card's RESTING state
    mov ax, 0F02h               ; (rrabi.inc), whatever the stopped verb
    out dx, ax                  ; left - map mask 0Fh, write mode 0, no
    mov dl, 0CEh                ; set/reset, no rotate, bit mask FFh
    mov ax, 0005h
    out dx, ax
    mov al, 01h
    out dx, ax
    mov al, 03h
    out dx, ax
    mov ax, 0FF08h
    out dx, ax
.p:
    mov ax, RR_WDX << 8
    mov [rr_wdrc], ax           ; row 0, column RR_WDX
    mov al, 'W'
    mov ah, [rr_wdmk]
    call rr_wdp2
    mov al, [rr_dbg + RRDB_MODE]
    call rr_wdh2
    call rr_wdsp
    mov ax, [rr_dbg + RRDB_WBC]
    push ax
    call rr_wdh2
    pop ax
    mov al, ah
    call rr_wdh2
    call rr_wdsp
    mov al, [rr_dbg + RRDB_WSV]
    call rr_wdh2
    call rr_wdsp
    mov ax, [rr_lp]
    call rr_wdh4
    call rr_wdsp
    mov ax, bp
    call rr_wdh4
    xor si, si
.r:
    call rr_wdsp                ; (the row's rest blank, over the art)
    cmp byte [rr_wdrc + 1], RR_WDX + RR_WDW * 5
    jb .r
    mov ax, [rr_wdrc]
    inc al                      ; the next row, column RR_WDX
    mov ah, RR_WDX
    mov [rr_wdrc], ax
    mov cx, RR_WDW
.w:
    mov ax, [bp + si]           ; (SS: the stack)
    call rr_wdh4
    call rr_wdsp
    inc si
    inc si
    loop .w
    cmp si, 4 * RR_WDW * 2
    jb .r
    mov byte [rr_dbg + RRDB_WDOG], 1 ; (painted: a host reads it whole)
.x:
    ret

; rr_wdh4 - AX in four hex digits at the pen; rr_wdh2 - AL in two;
; rr_wdsp - a blank; rr_wdp2 - AL then AH. Keep BP SI CX
rr_wdh4:
    push ax
    mov al, ah
    call rr_wdh2
    pop ax
rr_wdh2:
    push ax
    push cx
    mov cl, 4
    shr al, cl
    pop cx
    call .d
    pop ax
.d:
    and al, 0Fh
    add al, '0'
    cmp al, '9'
    jbe rr_wdput
    add al, 'A' - '9' - 1
    jmp short rr_wdput
rr_wdsp:
    mov al, ' '
    jmp short rr_wdput
rr_wdp2:
    push ax
    call rr_wdput
    pop ax
    mov al, ah
; rr_wdput - AL = a character at the pen (rr_wdrc: row, column), on RRG_VSEG
; and RRG_VSEG1 when the mode flips; the pen moves on. Keeps BP SI CX
rr_wdput:
    push cx
    push si
    sub al, RR_GLYPH_FIRST
    cmp al, RR_GLYPH_LAST - RR_GLYPH_FIRST
    jbe .g
    mov al, '?' - RR_GLYPH_FIRST
.g:
    xor ah, ah
    mov cl, 3
    shl ax, cl
    add ax, RR_GLYPH_OFF
    xchg ax, si                 ; the glyph's eight rows, out of TABLES
    push ds
    pop es
    mov di, rr_wdgl
    push ds
    mov ds, [rr_segd + (RR_ROW_SEG + RRSEG_TABLES) * 2]
    movsw
    movsw
    movsw
    movsw
    pop ds
    mov es, [rr_geom + RRG_VSEG]
    call .pg
    mov ax, [rr_geom + RRG_VSEG1]
    or ax, ax
    jz .n
    mov es, ax
    call .pg
.n:
    inc byte [rr_wdrc + 1]
    pop si
    pop cx
    ret
.pg:                            ; ES = a page: the eight lines
    xor si, si
.l:
    mov al, [rr_wdrc]           ; y = row x 8 + the line
    mov cl, 3
    shl al, cl
    add ax, si
    xor ah, ah
    mov cl, [rr_geom + RRG_BANKS]
    or cl, cl
    jnz .b
    inc cx
.b:
    div cl                      ; AL = the bank row, AH = the bank
    mov ch, ah
    xor ah, ah
    mul word [rr_geom + RRG_SSTRIDE]
    mov cl, 5
    shl ch, cl
    add ah, ch                  ; + the bank x 2000h
    xchg ax, di
    mov al, [rr_wdrc + 1]       ; + the column's card byte(s)
    xor ah, ah
    mov dl, [rr_wdgl + si]
    cmp byte [rr_geom + RRG_FMT], RRF_2BPP
    je .c2
    add di, ax
    mov [es:di], dl             ; 1bpp, and planar at rest: the byte itself
    jmp short .nx
.c2:
    shl ax, 1
    add di, ax
    mov dh, dl                  ; 2bpp: each pixel's bit twice, colour 3
    mov cx, 8
.x2:
    shl dl, 1
    rcl ax, 1
    shl dh, 1
    rcl ax, 1
    loop .x2
    xchg al, ah
    mov [es:di], ax
.nx:
    inc si
    cmp si, 8
    jb .l
    ret
%endif

; rr_main - the bracket's entry proc: SI = our window, ES = KERNEL_SEG
rr_main:
    mov si, rr_rlist
    mov di, rr_rlist_bank
    call os88real_swap          ; FIRST: a real-mode bracket's segments
    mov ax, cs                  ; the segment we run in NOW (53.2.3: never a
    mov [rr_scs], ax            ; word banked before the call)
    mov ax, ds
    mov [rr_sds], ax
    xor ax, ax
    mov [rr_dbg + RRDB_TICKS], ax
    mov [rr_dbg + RRDB_TICKS + 2], ax
    mov [rr_dbg + RRDB_FRAMES], ax
    mov [rr_dbg + RRDB_FRAMES + 2], ax
    mov [rr_periods], ax
    mov [rr_sdue], ax
    mov [rr_ssleep], ax
    mov [rr_sskip], ax
    mov [rr_stk], ax
    mov [rr_inp], ax
    mov [rr_kn], al
    mov [rr_kc], ax             ; (the mode slots' places in the key queue:
    mov [rr_kc + 2], al         ; M1, M3, M4)
    mov [rr_thra], al           ; (no throttle setting asked: 19.12.1)
    inc word [rr_info + RRI_DOORS]
    mov [rr_quit], al
    mov [rr_nreq], al
    mov [rr_cross], al
    mov [rr_lpend], al          ; no flip pending, no retrace period known
    mov [rr_vnone], al          ; (RRSV_LATCH measures it in this bracket)
    mov [rr_vper], ax
    mov al, RRDF_BRACKET
    mov bx, cs                  ; a package's CS and DS are one paragraph in
    cmp bx, [rr_sds]            ; real mode (SPEC.md 53.1) and two selectors
    je .real                    ; in kern_mega's protected mode
    or al, RRDF_PM
.real:
    and byte [rr_dbg + RRDB_FLAGS], ~(RRDF_BRACKET | RRDF_PM | RRDF_HOST | RRDF_RESUME) & 0xFF
    or [rr_dbg + RRDB_FLAGS], al
    call rr_dvon                ; INT 0 ours for the bracket (19.10.11)
    call rr_bindall             ; every loaded module's cells, as they are now
%if RR_WATCH
    xor ax, ax                  ; THE WATCHDOG (19.10.10): no count, not fired
    mov [rr_dbg + RRDB_WDC], ax
    mov [rr_dbg + RRDB_WDOG], al
    mov [rr_wdi], ax            ; (no idle wait counted: 19.10.10.1)
%endif
    mov byte [rr_hookon], 1
    call rr_video               ; VID picks, the kernel sets, VID draws
    jc .leave

    ; --- THE FRAME LOOP (overall plan 5) ----------------------------------
.frame:
    xor ax, ax
%if RR_WATCH
    mov [rr_dbg + RRDB_WDC], ax ; (a sign of life: the watchdog's count, 19.10.10)
%endif
    xchg ax, [rr_periods]       ; (one instruction: the hook cannot split it)
    or ax, ax
    jnz .have
%if RR_WATCH
    inc word [rr_wdi]           ; THE WATCHDOG (19.10.10.1): RR_WDP waits in
    cmp word [rr_wdi], RR_WDP   ; a row, every one ended by an IRQ0, and the
    jne .wt                     ; hook counted no period - it has gone
    call rr_wdidle              ; silent: 'H', once
.wt:
%endif
    mov al, FSXW_FRAME          ; nothing owed: sleep to the next rate period
    call OSAPI_FSX_WAIT
    jmp short .frame
.have:
%if RR_WATCH
    mov word [rr_wdi], 0
%endif
    cmp ax, RR_TICKCAP          ; a slow machine runs slow; it never spirals
    jbe .n
    mov ax, RR_TICKCAP
.n:
    mov [rr_dbg + RRDB_NTICK], al
    mov [rr_n], al
    call rr_input               ; the keys, ONCE a frame: a burst of catch-up
                                ; ticks runs back to back, so each would have
                                ; read the same keys (and a kernel call each)
.tick:                          ; ---- one SIM TICK
    test byte [rr_dbg + RRDB_FLAGS], RRDF_HOST | RRDF_PAUSE
    jnz .hosted                 ; the host steps the simulation (RRMB_STEP),
                                ; or PAUSED: no tick (REGULUS-SPEC 19.12.2)
    call rr_tick1
.hosted:
    dec byte [rr_n]
    jnz .tick
    mov si, [rr_lframe]         ; ---- one FRAME: the mode's stages, a tap
    mov al, RRT_STAGE           ; after each, and the sound wherever a period
    call rr_run                 ; is owed (rr_run's rr_sndpt)
    add word [rr_dbg + RRDB_FRAMES], 1
    adc word [rr_dbg + RRDB_FRAMES + 2], 0
    RR_TAP RRT_FRAME_END
    xor al, al
    xchg al, [rr_cross]
    mov [rr_dbg + RRDB_CROSS], al
    call rr_mailbox             ; ---- between frames: the host's command,
    call rr_requests            ; then the queued module and mode requests
    cmp byte [rr_quit], 0
    je .frame

.leave:
    mov byte [rr_hookon], 0
    call rr_unload_all          ; every EXIT verb, while the segments stand
    call rr_dvoff               ; INT 0 the ROM's again
    and byte [rr_dbg + RRDB_FLAGS], ~(RRDF_BRACKET | RRDF_PM) & 0xFF
    mov byte [rr_dbg + RRDB_FSXM], RRG_NOMODE
    mov si, rr_rlist
    mov di, rr_rlist_bank
    call os88real_swap          ; LAST: every word back before we return
    call rr_dbgsync
    ret                         ; ...and the kernel restores the desktop

; THE DIVIDE GUARD (REGULUS-SPEC 19.10.11, 2026-12-22): INT 0 is ours while
; the bracket runs, on an 8086-class machine. The IBM ROMs' own handler
; (F000:FF47 on the 27 OCT 82 5150) writes FFh to the 8259's mask: ONE divide
; overflow anywhere and no timer, no key and no redraw comes again, the last
; note held. Ours counts it, keeps where it was and returns: the quotient is
; wrong and the game goes on, as it always did on GLaBIOS.
; NOT past CPU_8086: a 286 returns TO the divide, so an IRET would loop.
; rr_dvon - DS = CS = ours (real mode, by the tier). Clobbers AX
rr_dvon:
    call OSAPI_CPU_INFO         ; AL = the tier
    or al, al
    jnz .x                      ; ([rr_dvold + 2] stays 0: not taken)
    push es
    xor ax, ax
    mov es, ax
    mov [rr_dvn], ax
    pushf
    cli
    mov ax, rr_dvisr
    xchg ax, [es:0]
    mov [rr_dvold], ax
    mov ax, cs
    xchg ax, [es:2]
    mov [rr_dvold + 2], ax
    popf
    pop es
.x:
    ret

; rr_dvoff - the vector as rr_dvon found it, if it took it. Clobbers AX
rr_dvoff:
    xor ax, ax
    xchg ax, [rr_dvold + 2]
    or ax, ax
    jz .x
    push es
    push ax
    xor ax, ax
    mov es, ax
    pop ax
    pushf
    cli
    mov [es:2], ax
    mov ax, [rr_dvold]
    mov [es:0], ax
    popf
    pop es
.x:
    ret

rr_dvisr:                       ; the CPU pushed the address AFTER the divide
    push bp
    mov bp, sp
    push ax
    inc word [cs:rr_dvn]
    mov ax, [bp + 2]
    mov [cs:rr_dvat], ax        ; ...the last one's, IP then CS
    mov ax, [bp + 4]
    mov [cs:rr_dvat + 2], ax
    pop ax
    pop bp
    iret

; rr_tick1 - one SIM TICK: the mode's TICK stages with rr_inp, between taps
rr_tick1:
    RR_TAP RRT_TICK_IN
    add word [rr_dbg + RRDB_TICKS], 1
    adc word [rr_dbg + RRDB_TICKS + 2], 0
    mov si, [rr_ltick]
    xor al, al
    call rr_run
    RR_TAP RRT_TICK_OUT
    ret

; rr_run - SI -> a list of (db slot, db verb) pairs ended by 0FFh, AL = the
; first tap to raise after each (0 = none). Each verb is entered with AX = the
; input word, DX = the tick counter (low), CX = the frame counter (low).
rr_run:
    mov [rr_tapn], al
.l:
    mov bx, [si]                ; BL = the slot, BH = the verb
    cmp bl, 0FFh
    je .x
    inc si
    inc si
    mov [rr_lp], si
    mov ax, [rr_inp]
    mov dx, [rr_dbg + RRDB_TICKS]
    mov cx, [rr_dbg + RRDB_FRAMES]
    call rr_mcall
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG   ; (no debugger: no tap, and
    jz .nt                      ; its number is not counted - DBG comes and
    mov al, [rr_tapn]           ; goes between frames, never inside a list)
    or al, al
    jz .nt
    inc byte [rr_tapn]
    mov si, [rr_lp]             ; AH = the stage just run: slot << 4 | verb
    mov ah, [si - 2]
    mov cl, 4
    shl ah, cl
    or ah, [si - 1]
    call rr_tap
.nt:
    cmp word [rr_sdue], 0       ; BETWEEN STAGES: the sound, if a period is
    je .ns                      ; owed (most gaps: none, and a compare)
    call rr_sndpt
.ns:
    mov si, [rr_lp]
    jmp short .l
.x:
    ret

; rr_sndpt - THE SOUND SERVICE POINT (overall plan 5.1; REGULUS-SPEC 14.2):
; slot S's SERVICE with EVERY rate period the hook has counted since its last
; call (AX), so the sound keeps the rate's time and not the frame's. Called
; after every stage of both lists, around the mode set, and from a module's
; long loop (RRSV_SNDPOLL): each simulation tick is followed by a service that
; reads its events, and no note waits for a frame. SERVICE answers how many
; periods it may SLEEP through; the spine lets them pass with no call while
; the WAKE WORD it registered (RRSV_SNDWAKE) is zero or was raised by no
; simulation tick since the call (a frozen fight's). Nothing is dropped
; here: SND skips what a long gap missed (14.2). Clobbers everything but DS
rr_sndpt:
%if RR_WATCH
    mov word [rr_dbg + RRDB_WDC], 0 ; (a sign of life: the watchdog, 19.10.10)
%endif
    cmp word [rr_sdue], 0
    je .x
    test byte [rr_dbg + RRDB_FLAGS], RRDF_PAUSE
    jnz .no                     ; PAUSED (19.12.2): HUSHed, nothing keyed
    cmp byte [rr_slnv + RRS_S * 2], 0
    jne .go
.no:
    mov word [rr_sdue], 0       ; nobody in S: the periods are nobody's (a
                                ; poll must not find them owed for ever)
    ret
.go:
..@rr_sndpt_go:                 ; (a measurement's mark: a period taken)
    xor ax, ax
    xchg ax, [rr_sdue]          ; (one instruction: the hook cannot split it)
    add ax, [rr_sskip]          ; AX = every period since SERVICE's last call
    mov [rr_sskip], ax
    cmp ax, [rr_ssleep]
    ja .call
    les bx, [rr_wptr]           ; asleep: unless the wake word says otherwise
    cmp word [es:bx], 0         ; - raised by a simulation tick since the
    je .x                       ; last call: a frozen fight's events, or a
    mov bx, [rr_dbg + RRDB_TICKS] ; held one's, wake nothing
    cmp bx, [rr_stk]
    je .x
.call:
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jz .c1                      ; the debugger's clock: the service is timed
    call rr_clock               ; and kept out of the stage it follows
    mov [rr_ts0], ax            ; (REGULUS-SPEC 9; one is far under 55 ms,
.c1:                            ; so the low words are enough)
    xor ax, ax
    xchg ax, [rr_sskip]         ; AX = the periods since its last call
    mov dx, [rr_dbg + RRDB_TICKS]
    mov [rr_stk], dx
    mov cx, [rr_dbg + RRDB_FRAMES]
    mov bx, RRS_S | (RRV_S_SERVICE << 8)
    call rr_mcall
    jnc .s
    xor ax, ax
.s:
    mov [rr_ssleep], ax
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jz .x
    call rr_clock
    sub ax, [rr_ts0]
    add [rr_tsnd], ax
..@rr_sndpt_done:               ; (a measurement's mark: every way out)
.x:
    ret

; rr_kpoll - THE SPINE'S OWN LONG LOOPS' service point (REGULUS-SPEC 14.2):
; an unpack (rr_unlzb, a match at a time) and the line lists (rr_kfix, a
; paragraph at a time) run with DS and ES any segment, so the sound-due word
; and the flags are read through CS (the spine's image, as rr_kwrap's token
; table is) and rr_sndpt is called with DS = CS - in a REAL-MODE bracket,
; where CS is the spine's segment. The door and a protected-mode bracket (a
; test build's) skip it. rr_kpgo: the word already found non-zero. Keeps
; every register; the flags are lost
rr_kpoll:
    cmp word [cs:rr_sdue], 0
    je rr_kpx
rr_kpgo:
    test byte [cs:rr_dbg + RRDB_FLAGS], RRDF_PM
    jnz rr_kpx
    test byte [cs:rr_dbg + RRDB_FLAGS], RRDF_BRACKET
    jz rr_kpx
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    push cs
    pop ds
    call rr_sndpt
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
rr_kpx:
    ret

; rr_hush - slot S's HUSH: every voice off before a gap nothing can service
; through - a disk transfer (REGULUS-SPEC 14.2). Keeps BP; clobbers the rest
; but DS
rr_hush:
%if RR_WATCH
    mov word [rr_dbg + RRDB_WDC], 8000h ; (a disk transfer: the watchdog
%endif                          ; waits for the next sign of life, 19.10.10)
    push bp
    mov bx, RRS_S | (RRV_S_HUSH << 8)
    call rr_mcall
    pop bp
    ret

; rr_tap - AL = an RRT_*, AH = the stage (or 0): X1's tap verb, when it is
; home. X1's is TIMED (REGULUS-SPEC 9): it is handed the PIT
; counts since its previous call returned, less the sound service's (SI low,
; DI high) and the sound service's (CX), and its own time goes to RRI_TDBG
rr_tap:
    mov [rr_tapv], ax
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jz .x
    call rr_clock
    mov [rr_tnow], ax
    mov [rr_tnow + 2], dx
    sub ax, [rr_tout]
    sbb dx, [rr_tout + 2]
    xor cx, cx
    xchg cx, [rr_tsnd]
    sub ax, cx
    sbb dx, 0
    xchg ax, si
    mov di, dx
    mov ax, [rr_tapv]
    mov dx, [rr_dbg + RRDB_TICKS]
    mov bx, RRS_X1 | (RRV_X1_TAP << 8)
    call rr_mcall
    call rr_clock
    mov [rr_tout], ax
    mov [rr_tout + 2], dx
    sub ax, [rr_tnow]
    sbb dx, [rr_tnow + 2]
    add [rr_info + RRI_TDBG], ax
    adc [rr_info + RRI_TDBG + 2], dx
.x:
    ret

; rr_clock - DX:AX = the bracket's clock in PIT counts (838 ns): the rate
; hook's periods x RR_RATE_DIV and channel 0's count into the period, which
; FSXF_RATE runs in mode 2 from RR_RATE_DIV down (REGULUS-SPEC 9). Read as
; apps/os88pit.inc reads its pair - whose pit_now is wrong in this bracket:
; the word before and after the latch, and the PIC's IRR for a reload the
; hook has not counted yet. Clobbers AX, DX and the flags
rr_clock:
    push cx
.again:
    mov dx, [rr_clk]
    pushf
    cli
    mov al, 0
    out 0x43, al                ; latch counter 0 (a read: nothing reloads)
    jmp short $+2
    in al, 0x40
    mov cl, al
    jmp short $+2
    in al, 0x40
    mov ch, al
    mov al, 0x0A                ; OCW3: the next read of 0x20 is the IRR
    out 0x20, al
    jmp short $+2
    in al, 0x20
    popf
    cmp dx, [rr_clk]
    jne .again
    neg cx
    add cx, RR_RATE_DIV         ; CX = counts into the period, 0..DIV-1
    test al, 1
    jz .c
    cmp cx, RR_RATE_DIV / 2     ; IRQ0 pending and under half a period in:
    jae .c                      ; the reload came before the latch
    inc dx
.c:
%if RR_RATE_DIV != 32768
 %error "rr_clock: the periods are a shift of 15"
%endif
    mov ax, dx                  ; DX:AX = periods << 15 | CX
    shr dx, 1
    ror ax, 1
    and ax, 0x8000
    or ax, cx
    pop cx
    ret

; rr_input - sample the keys: the HELD keys into the input word (one
; OSAPI_KEY_MAP and a table, rr_keys: rrabi.inc RRIN_*), then the BIOS ring
; for the spine's own two keys
rr_input:
    push ds
    pop es
    mov di, rr_kmap
    call OSAPI_KEY_MAP          ; (kern_small refuses it, and never gets here)
    xor dx, dx
    mov bx, rr_kmap
    mov si, rr_keys
    mov cx, RR_NHELD
.k:
    lodsw                       ; AL = the key's byte in the map, AH = its bit
    xlat                        ; (the map's byte: a byte of code for four)
    test al, ah
    lodsw                       ; AX = its bit in the input word
    jz .n
    or dx, ax
.n:
    loop .k
.kd:
    mov [rr_inp], dx
    mov al, [rr_kmap + (41h >> 3)]  ; F7: FRAMES A SECOND on or off (13.2.1),
    and al, 1 << (41h & 7)          ; on the press (the map's edge). F7, not
    xchg al, [rr_f7]                ; F12: an IBM 83-key keyboard has no
    cmp al, [rr_f7]                 ; F11 or F12
    jae .kf
    xor byte [rr_dbg + RRDB_FLAGS], RRDF_FPS
.kf:
    ; THE KEY QUEUE (REGULUS-SPEC 6.2): what its OWNER slot has read goes -
    ; M1's, M3's in a mode with RRMF_KEYM3, M4's with RRMF_KEYM4 - and the
    ; other mode slots' places move down with it
    mov bl, [rr_dbg + RRDB_MODE]
    xor bh, bh
    mov al, [rr_modeflg + bx]
    xor bx, bx
    test al, RRMF_KEYM3
    jz .own4
    inc bx
.own4:
    test al, RRMF_KEYM4
    jz .own
    mov bl, 2
.own:
    mov ah, [rr_kslot + bx]     ; (rr_slnv's offset of the owner's id)
    mov [rr_kfl], ax            ; AL = the mode's flags, AH = that offset
    ; THE THROTTLE'S TWO SETTINGS (REGULUS-SPEC 19.12.1): A asks for 0, D for
    ; the class's top speed, and the spine flies the throttle there - W's bit
    ; (up) or S's (down) in the word, at the ship's own rate - until it is
    ; reached, W or S is held, or a screen comes up (a mode with music or a
    ; key owner: not a flying one). The simulation, a recording and the bot
    ; see only the two held bits; the speed is last frame's (RRSI_SPEED)
    test al, RRMF_SPKMUS | RRMF_KEYM3 | RRMF_KEYM4
    jnz .kt0
    test byte [rr_kmap + (RRK_STOP >> 3)], 1 << (RRK_STOP & 7)
    jz .ka
    mov byte [rr_thra], 1
.ka:
    test byte [rr_kmap + (RRK_FULL >> 3)], 1 << (RRK_FULL & 7)
    jz .kb
    mov byte [rr_thra], 2
.kb:
    test dl, RRIN_THR_UP | RRIN_THR_DN
    jnz .kt0                    ; W or S held: the hand is on the throttle
    mov al, [rr_thra]
    or al, al
    jz .kt
    push es
    mov es, [rr_segd + (RR_NSLOT + RRSEG_SCENE) * 2]
    mov si, [es:RRSI + RRSI_SPEED]
    mov cx, [es:RRSI + RRSI_SPEED + 2]
    pop es
    dec al                      ; (AH is rr_kfl's offset, not 0)
    jnz .kfull
    or si, si                   ; A: to 0, from either side
    jz .kt0
    mov al, RRIN_THR_DN
    jg .kp
    mov al, RRIN_THR_UP
    jmp short .kp
.kfull:
    cmp si, cx                  ; D: to the top
    jge .kt0
    mov al, RRIN_THR_UP
    or si, si                   ; (from reverse the up-bit STOPS at 0, and
    jnz .kp                     ; that stop holds while the bit is down:
    test byte [rr_thrw], al     ; one frame without it, then on up - rrsim
    jz .kp                      ; thrust_rule's latch)
    xor ax, ax
.kp:
    or dl, al
    mov [rr_thrw], al
    mov [rr_inp], dx
    jmp short .kq
.kt0:
    mov byte [rr_thra], 0
.kt:
    mov byte [rr_thrw], 0
.kq:
    xor cx, cx
    xchg cl, [rr_kc + bx]       ; CX = keys the owner took
    jcxz .ring
    mov bl, 2                   ; (the owner's own place is 0 now: none to
.oth0:                          ; move down)
    sub [rr_kc + bx], cl
    jnc .oth
    mov byte [rr_kc + bx], 0
.oth:
    dec bx
    jns .oth0
    sub [rr_kn], cl
    mov si, cx
    shl si, 1
    add si, rr_kq
    mov di, rr_kq
    mov cx, RR_NKEY             ; (the tail copied is past the count: unread)
    rep movsw
.ring:
    mov ah, 1
    int 16h
    jz .x
    xor ah, ah
    int 16h
    cmp ax, 5D00h               ; Shift+F10: the debugger in or out, in
    je .f10                     ; every mode (REGULUS-SPEC 6.2, 16, 18.17);
                                ; plain F10 is queued: SHL's SAVE NOW (18.22)
    test byte [rr_kfl], RRMF_KEYS ; a mode that takes the keys gets every
    jz .esc                     ; one, Esc included, from RRSV_KEY - while
    mov bl, [rr_kfl + 1]        ; the queue's owner is home. The ring is
    xor bh, bh                  ; DRAINED into a queue of RR_NKEY, the rest
    cmp byte [rr_slnv + bx], 0  ; dropped: a held key's repeats must not fill
    je .esc                     ; the BIOS ring and lose the next key pressed
    mov bl, [rr_kn]
    cmp bl, RR_NKEY
    jae .ring
    inc byte [rr_kn]
    shl bx, 1
    mov [rr_kq + bx], ax
    jmp short .ring
.f10:
    mov ax, 3 << 8
    call rr_reqput
    jmp short .ring
.esc:
    cmp al, 27                  ; Esc leaves (SPEC.md 53.7, 11.2.1)
    jne .x
    mov byte [rr_quit], 1
.x:
    ret
; rr_reqput - AX = a request (AH = 1 a module: AL its id, or RRQ_UNLOAD | a
; slot; AH = 2 a mode: AL its row; AH = 3 the debugger in or out), queued for
; the frame's end. CF=1 = full
rr_reqput:
    push bx
    mov bl, [rr_nreq]
    cmp bl, RR_NREQ
    cmc
    jc .full
    xor bh, bh
    shl bx, 1
    mov [rr_req + bx], ax
    inc byte [rr_nreq]
.full:
    pop bx
    ret

; rr_requests - carry out what was queued, in the order it was asked
rr_requests:
    mov byte [rr_reqi], 0
.l:
    mov bl, [rr_reqi]
    cmp bl, [rr_nreq]
    jae .x
    inc byte [rr_reqi]
    xor bh, bh
    shl bx, 1
    mov ax, [rr_req + bx]
    call rr_doreq
    jmp short .l
.x:
    mov byte [rr_nreq], 0
    ret
rr_doreq:
    cmp ah, 2
    je rr_setmode
    cmp ah, 3
    je rr_dbgtog
    cmp ah, 4
    je rr_optgo
    test al, RRQ_UNLOAD
    jz rr_mload
    and al, 0x7F
    jmp rr_munload

; rr_optgo - THE OPTIONS CHANGED (REGULUS-SPEC 5.4): each slot class that
; has an options verb is told, here, between two frames - its module applies
; the record to its own code and tables, so no frame tests an option. An
; empty slot or a module without the verb costs rr_mcall's compare
rr_optgo:
    mov byte [rr_optq], 0
    mov si, rr_optv
.l:
    mov bx, [si]                ; BL = a slot, BH = its options verb
    inc si
    inc si
    cmp bl, 0FFh
    je .x
    push si
    call rr_mcall
    pop si
    jmp short .l
.x:
    clc
    ret
rr_optv:    db RRS_W1, RRV_W1_OPTS      ; FLT: the packet's flag, the dust
            db RRS_S, RRV_S_OPTS        ; SND: sound, music
            db RRS_V, RRV_V_OPTS        ; VID, VP: the portraits and comms
            db 0FFh, 0FFh

; rr_dbgtog - Shift+F10: DBG into slot X1, or out (rr_dbgoff). rr_dbgoff - X1
; emptied, and inside the bracket the video mode set afresh: the overlay
; drew over VID's console and SHL's screen, and a new geometry generation is
; what makes both draw whole again (REGULUS-SPEC 16)
rr_dbgtog:
%ifdef RR_DEBUG
    cmp byte [rr_slnv + RRS_X1 * 2 + 1], 0
    jne rr_dbgoff
    mov byte [rr_opt + RRO_DEBUG], 1 ; DEBUG MODE on for the session (H-S11:
    mov al, RRM_DBG             ; not marked dirty - REGULUS.CFG keeps it
                                ; only if another option is saved)
    jmp rr_mload
%else
    clc                         ; (a release package has no DBG: the key is
    ret                         ; nothing - make RRDEBUG=1 builds one that has)
%endif
rr_dbgoff:
    mov al, RRS_X1
    call rr_munload
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET
    jz .x
    call rr_video
    jnc .x
    mov byte [rr_quit], 1
.x:
    clc
    ret

; rr_mailbox - the host's command (rrabi.inc RRMB_*), at the frame's end
rr_mailbox:
    mov al, [rr_dbg + RRMB_CMD]
    or al, al
    jz .x
    mov bx, [rr_dbg + RRMB_ARG0]
    cmp al, RRMB_DBG0
    jb .mine
    test byte [rr_dbg + RRDB_FLAGS], RRDF_DBG
    jnz .x                      ; DBG's: it answers at its own tap
.none:
    jmp .opt                    ; (RRMB_OPT, or nobody's)
.mine:
    cmp al, RRMB_PING
    jne .q
    lea ax, [bx + 1]
    mov dx, [rr_dbg + RRDB_TICKS]
    mov [rr_dbg + RRMB_RES1], dx
    jmp short .done
.q:
    cmp al, RRMB_QUIT
    jne .ld
    mov byte [rr_quit], 1
    jmp short .ok
.ld:
    mov ah, al
    mov al, bl
    cmp ah, RRMB_LOAD
    jne .ul
    call rr_mload
    jmp short .err
.ul:
    cmp ah, RRMB_UNLOAD
    jne .md
    cmp al, RR_NSLOT
    jae .none
    cmp al, RRS_X1
    jne .ul1
    call rr_dbgoff
    jmp short .ok
.ul1:
    call rr_munload
    jmp short .ok
.md:
    cmp ah, RRMB_MODE
    jne .host
    call rr_setmode
    jmp short .err
.host:
    cmp ah, RRMB_HOST           ; the host takes the simulation's clock...
    jne .step
    and byte [rr_dbg + RRDB_FLAGS], ~RRDF_HOST & 0xFF
    or bx, bx
    jz .ok
    or byte [rr_dbg + RRDB_FLAGS], RRDF_HOST
    jmp short .ok
.step:
    cmp ah, RRMB_STEP           ; ...and steps it: ARG1 ticks of input ARG0
    jne .none
    mov [rr_inp], bx
    mov cx, [rr_dbg + RRMB_ARG1]
    jcxz .sx
.sl:
    push cx
    call rr_tick1
    pop cx
    loop .sl
.sx:
    mov ax, [rr_dbg + RRDB_TICKS]
    mov [rr_dbg + RRMB_RES1], ax
    jmp short .ok
.err:
    mov ah, 0                   ; AL = the RRE_* on CF=1
    jc .done
.ok:
    xor ax, ax
.done:
    mov [rr_dbg + RRMB_RES0], ax
    mov byte [rr_dbg + RRMB_CMD], 0
    inc byte [rr_dbg + RRMB_SEQ]
.x:
    ret
.opt:
    cmp byte [rr_dbg + RRMB_CMD], RRMB_OPT  ; an option, as RRSV_OPTSET sets
    jne .on                     ; one but not marked for the file: ARG0 = it,
    mov bx, [rr_dbg + RRMB_ARG0] ; ARG1 = its value
    mov al, [rr_dbg + RRMB_ARG1]
    call rr_optset
    jc .on
    jmp .ok
.on:
    cmp byte [rr_dbg + RRMB_CMD], RRMB_EVICT ; a KEEP module's resident image
    jne .nb                     ; forgotten: a test's way to a miss (7.4)
    mov al, [rr_dbg + RRMB_ARG0]
    call rr_cevid
    jmp .err
.nb:
    mov ax, RRMB_NONE           ; nobody answers that command
    jmp .done

; rr_video - VID picks a mode, the kernel sets it, VID draws its frame and
; fills the geometry record, which then goes to every module. CF=1 = none.
rr_video:
    mov word [rr_vtry], 0
.try:
    mov ax, [rr_caps]
    mov dx, [rr_kind]
    mov cx, [rr_vtry]
    mov bx, RRS_V | (RRV_V_PICK << 8)
    call rr_mcall               ; AL = an FSXM_* to try
    jc .none
    push ax
    call rr_sndpt               ; the sound, either side of the mode set
    pop ax                      ; (REGULUS-SPEC 14.2)
    push ds
    pop es
    mov di, rr_fsi
    call OSAPI_FSX_MODE
    pushf
    call rr_sndpt
    popf
    jnc .set
    inc word [rr_vtry]
    jmp short .try
.set:
    mov bl, [rr_dbg + RRDB_MODE] ; CX = the mode's RRMF_VSET: VID draws its
    xor bh, bh                  ; cockpit for a mode that shows it, and
    mov cl, [rr_modeflg + bx]   ; nothing for one whose screen is the
    and cx, RRMF_VSET | RRMF_CKPT ; shell's (the door's TITLE: REGULUS-SPEC
    jcxz .nck                   ; 8.1). A CKPT mode KEEPS a cockpit, so one
                                ; a RETURN DOOR resumes (the HOLD, a panel)
                                ; is given one: a VSET mode entered from it
                                ; sets no video mode, and found none (6.3)
    push cx
    call rr_ckpose              ; THE COCKPIT: composed for the ship flown
    call rr_npool               ; when the art buffer holds another (13.2.1);
    call rr_ckaf                ; THE POOL rolled and read (23.19.13) - both
    call rr_ckoff               ; under LOADING..., taken off only now, so
    pop cx                      ; the cockpit drawn next is the first thing
.nck:                           ; on the glass after it
    mov dx, [rr_sds]
    mov si, rr_fsi
    mov bx, RRS_V | (RRV_V_SETUP << 8)
    call rr_mcall
    jc .none
    push ds
    pop es
    mov di, rr_geom
    mov si, [rr_slctx + RRS_V * 2]
    add si, RRC_GEOM
    mov cx, RRG_SIZE / 2
    push ds
    mov ds, [rr_segd + RRS_V * 2]
    cld
    rep movsw                   ; VID's record -> ours...
    pop ds
    inc byte [rr_gen]
    mov al, [rr_gen]
    mov [rr_geom + RRG_GEN], al
    mov al, [rr_geom + RRG_MODE]
    mov [rr_dbg + RRDB_FSXM], al
    call rr_bindall             ; ...-> everyone's
    clc
    ret
.none:
    mov byte [rr_dbg + RRDB_ERR], RRE_VIDEO
    stc
    ret

; =============================================================================
; the module manager
; =============================================================================

; rr_segs - at the door: every slot's and shared segment's word, and every
; slot's code selector, cut out of THE CARVE at its paragraph (rr_spara,
; REGULUS-SPEC 2.5) - but the pieces of THE ADAPTER'S BLOCK (0FFFFh:
; rr_bcut's, once the adapter is known, 2.4) - and THE TOPIC STORE's.
; CF=1 = one is refused (kern_mega: no LDT entry). Clobbers AX BX DI
rr_segs:
    xor di, di
.l:
    mov ax, [rr_spara + di]
    cmp ax, 0FFFFh              ; (a piece of the block's)
    je .n
    cmp di, RR_NSLOT * 2
    jae .d
    call rr_bpair               ; a slot: its data and code words
    jc .bad
    jmp short .n
.d:
    call rr_bsub0               ; a shared segment: its data word
    jz .bad
    mov [rr_segd + di], ax
.n:
    inc di
    inc di
    cmp di, RR_NWORD * 2
    jb .l
    mov ax, RR_TOPICS_AT        ; THE TOPIC STORE (19.11.2)
    call rr_bsub0
    jz .bad
    mov [rr_tsseg], ax
    mov [rr_info + RRI_TSSEG], ax
    clc
    ret
.bad:
    mov byte [rr_dbg + RRDB_ERR], RRE_SEGS
    stc
    ret

; rr_bcut - at the door, the machine picked (rr_r3id): THE ADAPTER'S BLOCK
; (REGULUS-SPEC 2.4, RR_ABI 125) cut into its pieces - TABLES at the block's
; paragraph, then slots V and W2 (data and code), COMPOSE and the composer's
; home to the block's end - as rr_btab's row for this machine says (rrbudget
; derives it: rrlayout.inc's RR_BTAB). A machine not the one the block was
; cut for (rr_bcutid: the first door, the window moved to another display)
; is a RE-CUT: V and W2 hold nothing, the KIT is had no more (this
; adapter's deltas, pilot store, 21.8, and composer: 7.6), COMPOSE is zeroed and the home holds no
; composer and no lend (13.2.2: RRSV_RUNRAM AL=0). CF=1: a piece refused
; (kern_mega: no LDT entry), RRDB_ERR = RRE_SEGS. Clobbers AX BX CX SI DI ES
rr_bcut:
    mov al, [rr_r3id]
    mov si, rr_btab
    mov cx, RRB_N
.f:
    cmp [si], al
    je .got
    add si, RRB_SIZE
    loop .f
    jmp .bad                    ; (no row: rrbudget's MACHINES has it not)
.got:
    mov ax, [si + RRB_VCAP]
    mov [rr_bcapv], ax
    mov ax, [si + RRB_WCAP]
    mov [rr_bcapw], ax
    mov ax, [si + RRB_KCAP]
    mov [rr_bcapk], ax
    mov ax, RR_BLK_AT           ; TABLES: the block's own paragraph
    call rr_bsub0
    jz .bad
    mov [rr_segd + (RR_ROW_SEG + RRSEG_TABLES) * 2], ax
    mov ax, [si + RRB_C]
    call rr_bsub0
    jz .bad
    mov [rr_segd + (RR_ROW_SEG + RRSEG_COMPOSE) * 2], ax
    mov ax, [si + RRB_V]
    mov di, RRS_V * 2
    call rr_bpair
    jc .bad
%ifndef RR_DEBUG
    mov [rr_segc + RRS_X1 * 2], ax  ; (a release package's X1: V's words,
    mov ax, [rr_segd + RRS_V * 2]   ; 2.1.2)
    mov [rr_segd + RRS_X1 * 2], ax
%endif
    mov ax, [si + RRB_W]
    mov di, RRS_W2 * 2
    call rr_bpair
    jc .bad
    mov ax, [si + RRB_K]
    mov di, rr_ckds - rr_segd
    call rr_bpair
    jc .bad
    mov [rr_ckcs], ax
    mov ax, [si + RRB_K]        ; (23.20) THE MISSION SEGMENT: behind the
    add ax, RRE_ESEG / 16       ; home's RRE_ESEG bytes, every machine
    call rr_bsub0
    jz .bad
    mov [rr_mseg], ax
    mov al, [rr_r3id]
    cmp al, [rr_bcutid]
    je .ok
    mov [rr_bcutid], al         ; --- THE RE-CUT ---
    mov byte [rr_sres + RRS_V], 0
    mov byte [rr_sres + RRS_W2], 0
    mov byte [rr_kok], 0        ; this machine's KIT (7.6): its pilot store,
                                ; its composer, its deltas
    mov cx, [si + RRB_K]
    sub cx, [si + RRB_C]        ; COMPOSE's paragraphs...
    shl cx, 1
    shl cx, 1
    shl cx, 1                   ; ...in words
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_COMPOSE) * 2]
    xor ax, ax
    xor di, di
    cld
    rep stosw
    mov es, [rr_ckds]
    mov [es:0], ax              ; the home: no composer, no lend
.ok:
    clc
    ret
.bad:
    mov byte [rr_dbg + RRDB_ERR], RRE_SEGS
    stc
    ret

; rr_bpair - AX = paragraphs into THE CARVE, DI = a word's offset from
; rr_segd: its data segment there, AX = its code selector (for rr_segc at
; the same offset, or rr_ckcs). CF=1 refused. Keeps SI
rr_bpair:
    push ax
    call rr_bsub0
    pop bx
    jz .no
    mov [rr_segd + di], ax
    mov ax, bx
    mov bl, OP_SUBV_C           ; a code/data PAIR under CPU_F_PM (as op_cseg)
    call rr_bsub
    jz .no
    mov bx, ax
    call OSAPI_CPU_INFO         ; AX only
    OS88_CODESEL bx, ah
    mov ax, bx
    cmp di, RR_NSLOT * 2
    jae .k
    mov [rr_segc + di], ax
.k:
    clc
    ret
.no:
    stc
    ret

; rr_bsub - AX = paragraphs into THE CARVE (REGULUS-SPEC 2.5), BL = 0 or
; OP_SUBV_C: AX = that paragraph's segment (op_sub: SEG_SUB, or SEG_SUBC's
; data half, on kern_mega), ZF=1 refused. Keeps BX CX DX SI DI (rr_bsub0:
; BL = 0, and BL zeroed)
rr_bsub0:
    xor bl, bl
rr_bsub:
    add ax, [op_runp]           ; THE CARVE, row 0 and the only scratch row:
    mov [op_subv], bl           ; past the run (op_seg's .scratch, at 0 KB)
    call op_sub
    mov byte [op_subv], 0
    or ax, ax
    ret

; rr_setmode - AL = a mode row: load what its slots want and are not holding,
; and take its stage lists. CF=1 = AL an RRE_* (and RRDB_ERR)
rr_setmode:
    cmp al, RR_NMODE
    jae .bad
    mov ah, al
    xchg ah, [rr_dbg + RRDB_MODE]
    mov [rr_omode], ah          ; (the mode it leaves: RRMF_CKPT)
    and byte [rr_dbg + RRDB_FLAGS], ~RRDF_PAUSE & 0FFh ; (no mode is entered
                                ; paused: 19.12.2)
    mov bx, [rr_kc]             ; the key queue may change OWNER with the
    cmp bl, bh                  ; mode: a key any mode slot has read is
    jae .kc                     ; read (the new owner must not take the Esc
    mov bl, bh                  ; that left the old one's screen)
.kc:
    cmp bl, [rr_kc + 2]
    jae .kc2
    mov bl, [rr_kc + 2]
.kc2:
    mov bh, bl
    mov [rr_kc], bx
    mov [rr_kc + 2], bl
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov si, [rr_modetab + bx]
    mov [rr_mrow], si
    add si, RR_NSLOT
    mov [rr_ltick], si
.sk:
    lodsb                       ; the frame list follows the tick list's 0FFh
    cmp al, 0FFh
    je .fl
    inc si
    jmp short .sk
.fl:
    mov [rr_lframe], si
    mov byte [rr_mi], 0
.l:
    mov bl, [rr_mi]
    cmp bl, RR_NSLOT
    jae .ok
    inc byte [rr_mi]
    xor bh, bh
    mov si, [rr_mrow]
    mov al, [si + bx]           ; the occupant this row wants (0 = as it is)
    or al, al
    jz .l
    call rr_mapid               ; (an id of no directory row: rr_mload's
    shl bx, 1                   ; to refuse)
    cmp al, [rr_slnv + bx + 1]
    je .l
    call rr_mload
    jnc .l
    ret                         ; (RRE_AGAIN: the return door sets it again)
.ok:
    call rr_tpset               ; the row's TOPIC (19.11), when it names one
    cmp byte [rr_twant], 0      ; ...and a topic a module asked for (RRSV_TOPIC)
    je .tw
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET
    jnz .tw                     ; (at a door only)
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    xor al, al
    xchg al, [rr_twant]
    cmp al, [rr_info + RRI_TOPIC]
    je .tw2
    call rr_tpcopy              ; (out of THE STORE: section A's, 7.6)
.tw2:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.tw:
    mov bl, [rr_dbg + RRDB_MODE]
    xor bh, bh                  ; a mode that draws its own screen whole (VID's
    test byte [rr_modeflg + bx], RRMF_VSET  ; cockpit) after one that drew
    jz .ok2                     ; something else: the video mode set afresh,
    mov bl, [rr_omode]          ; - not after one whose frame kept the
    cmp bl, RR_NMODE            ; cockpit (a jump's: an arrival is no 0.3 s
    jae .vs                     ; mode set, Wave N4)
    test byte [rr_modeflg + bx], RRMF_CKPT
    jnz .ok2
.vs:
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET  ; inside the bracket (the
    jz .ok2                     ; door's first mode is set by rr_main)
    call rr_video
    jnc .ok2
    mov byte [rr_quit], 1
    mov al, RRE_VIDEO
    ret
.ok2:
    clc
    ret
.bad:
    mov al, RRE_NOMOD
    mov [rr_dbg + RRDB_ERR], al
    stc
    ret

; THE TOPICS (REGULUS-SPEC 19.11, Wave H3). A mode row's topic byte
; (rr_modetop) names the TOPIC part its screens read their words from; the
; spine reads it into MODELS' TOPIC WINDOW [RRK_WIN, RRP_OFF) - the console
; form's save-under's region - when the row is set and the window holds
; another (RRI_TOPIC). At a door the part is read there; inside the bracket
; nothing is read on any kernel (6.3): a row that must have it (no
; RRTP_SOFT) leaves by THE RETURN DOOR, which reads it, as a module's miss
; does; a SOFT row goes without until a door. A row whose frames may write
; the window (RRTP_CLOB: SCR's save-under) leaves it holding none. A read
; that fails fails nothing: RRI_TOPIC 0, the screen goes without its words,
; and this door's bracket does not come back for it (rr_tfail).
; rr_tpset - the mode row in force (RRDB_MODE): its topic. Keeps everything
rr_tpset:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bl, [rr_dbg + RRDB_MODE]
    xor bh, bh
    mov al, [rr_modetop + bx]
    test al, RRTP_CLOB
    jz .t
    mov byte [rr_info + RRI_TOPIC], 0
    jmp short .x
.t:
    mov ah, al
    and al, RRTP_ID
    jz .x                       ; (no topic: the window as it is)
    cmp al, [rr_info + RRI_TOPIC]
    je .x                       ; held
    call rr_tpcopy              ; THE STORE (19.11.2): a copy, any kernel
    jnc .x
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET
    jnz .in
    mov [rr_tfail], al          ; at a door: section A could not be read
    jmp short .x                ; (its door said so: K5) - none this bracket
.in:
    test ah, RRTP_SOFT
    jnz .x
    cmp al, [rr_tfail]
    je .x                       ; (this door could not read it)
    call rr_doorm               ; THE RETURN DOOR, after this frame
.x:
    jmp ..@rr_pop8

; rr_tpcopy - AL = a topic (RRK_*): out of THE TOPIC STORE into the window,
; when the store holds it (rr_tokb) - UNPACKED from its 'RRZ' record
; (19.11.5), or copied when it is kept whole ('RRK': rrtext.UNPACKED) -
; legal inside any bracket on any kernel: both segments are words of
; rr_rlist, and rr_unlzb and rr_kfix call nothing but rr_kpgo (the sound's
; service, 14.2: slot S's SERVICE, nested here - REGULUS-SPEC 19.10.9).
; CF=1: not stored.
; Keeps AL; clobbers BX CX SI DI
rr_tpcopy:
    call rr_tbit
    jc .x
    test [rr_tokb + bx], ch
    stc
    jz .x
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov si, [rr_tsoff + bx - 2]
    push ax
    push dx
    push ds
    push es
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_MODELS) * 2]
    mov ds, [rr_tsseg]
    mov cx, [si + RRZ_HEAD - 2] ; a record (every topic PACKED since the size
    add si, RRZ_HEAD            ; pass, 19.11.5.2): its stream, THE TEXT below
    mov di, RRK_WIN             ; the window its dictionary (19.11.5.1)
    call rr_unlzb
    mov si, RRK_WIN
    call rr_kfix                ; (19.11.7: its line lists made again)
    pop es
    pop ds
    pop dx
    pop ax
    mov [rr_info + RRI_TOPIC], al
    inc byte [rr_info + RRI_TCOPY]
    clc
.x:
    ret

; rr_tbit - AL = a topic id: BX its byte of rr_tokb, CH its bit; CF=1 no
; such topic (0, past RRK_N). Keeps AL; clobbers CL
rr_tbit:
    mov bl, al
    xor bh, bh
    dec bx
    cmp bx, RRK_N
    jae .no
    mov cl, bl
    and cl, 7
    mov ch, 1
    shl ch, cl
    mov cl, 3
    shr bx, cl
    clc
    ret
.no:
    stc
    ret

%include "rrunpk.inc"

rr_tsoff:                       ; each topic's place in the store (rrtext.py)
%assign rr_i 1
%rep RRK_N
    dw RRK_T %+ rr_i %+ _OFF
 %assign rr_i rr_i + 1
%endrep

; rr_mload - AL = a module id: its image RESIDENT in its slot (REGULUS-SPEC
; 7.1, 7.4), checked, bound, INITed. The slot's occupant is EXITed first.
; CF=1 = AL an RRE_* (and RRDB_ERR), and the slot is empty. A module not
; resident: at the door it is read into its slot; INSIDE THE BRACKET nothing
; is read on any kernel - the game leaves the bracket for the RETURN DOOR
; (rr_fly) and comes back, CF=1 AL = RRE_AGAIN meanwhile. Clobbers
; everything but DS.
rr_mload:
    call rr_mapid               ; AL = this machine's id, SI -> its row
    jnc .found
    mov al, RRE_NOMOD           ; (no row: no slot whose image to forget)
    jmp .fail2
.found:
    mov [rr_ld_id], al
    mov [rr_ld_row], si
    mov al, [si + 1]
    mov [rr_ld_slot], al
    call rr_munload             ; (AL = the slot)
    mov bl, [rr_ld_slot]
    call rr_ldcap               ; ES = the slot, rr_ld_cap its bytes
    mov bl, [rr_ld_slot]        ; EVERY MODULE IS RESIDENT (7.4, RR_ABI 70):
    xor bh, bh                  ; its slot holds the image its last EXIT left
    mov al, [rr_ld_id]          ; (rr_sres), and its INIT takes that - no
    cmp [rr_sres + bx], al      ; copy, no read
    jne .miss                   ; not there (yet, or the composer took a KEEP
    inc word [rr_info + RRI_CRES] ; module's slot): read it, at the door
    mov cx, [es:RRH_IMAGE]
    jmp short .got
.miss:
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET
    jz .door
    inc word [rr_info + RRI_CMISS] ; THE RETURN DOOR: asked for, and the
    mov al, [rr_ld_id]          ; bracket left after this frame
    mov [rr_want], al
    mov al, 1
    mov [rr_redo], al
    mov [rr_quit], al
    mov al, RRE_AGAIN
    stc
    ret
.door:
    mov si, [rr_ld_row]
    mov al, RRE_NOMOD           ; THE DOOR'S READS made every module of THE
    test byte [si + 3], RRMC_GRP | RRMC_ALT ; IMAGE and both alternates
    jnz .fail                   ; resident (rr_cfill, 7.6): a miss is none
    call rr_cread               ; DBG: into its slot, resident from now on
    jc .fail
.got:
    mov al, RRE_MAGIC
    cmp word [es:RRH_MAGIC], 'RR'
    jne .fail
    cmp word [es:RRH_MAGIC + 2], 'M1'
    jne .fail
    mov ah, [rr_ld_id]
    cmp [es:RRH_ID], ah
    jne .fail
    mov ah, [rr_ld_slot]
    cmp [es:RRH_SLOT], ah
    jne .fail
    cmp [es:RRH_IMAGE], cx
    jne .fail
    mov al, RRE_ABI
    cmp byte [es:RRH_ABI], RR_ABI
    jne .fail
    mov al, RRE_SIZE
    mov di, cx                  ; ES:DI = the bss...
    mov cx, [es:RRH_BSS]
    mov bx, di
    add bx, cx
    jc .fail
    cmp bx, [rr_ld_cap]
    ja .fail
    mov dx, [es:RRH_CTX]        ; the context block inside the image, the
    cmp dx, RRH_VERBS           ; verbs' table below it
    jb .fail
    add dx, RRC_SIZE
    jc .fail
    cmp dx, di
    ja .fail
    mov dl, [es:RRH_NVERBS]
    xor dh, dh
    shl dx, 1
    add dx, RRH_VERBS
    cmp dx, [es:RRH_CTX]
    ja .fail
    xor al, al
    cld
    rep stosb                   ; ...zeroed
    mov bl, [rr_ld_slot]
    xor bh, bh
    shl bx, 1
    mov al, [es:RRH_NVERBS]
    mov ah, [rr_ld_id]
    mov [rr_slnv + bx], ax
    mov ax, [es:RRH_CTX]
    mov [rr_slctx + bx], ax
    call rr_bindall
    mov bl, [rr_ld_slot]
    mov bh, RRV_INIT
    call rr_mcall
    jnc .ok
    push ax
    mov bl, [rr_ld_slot]        ; INIT refused: the slot is emptied WITHOUT
    xor bh, bh                  ; an EXIT (it never came up)
    shl bx, 1
    mov word [rr_slnv + bx], 0
    call rr_dbgsync
    pop ax
    cmp ax, RRE_READ            ; (a file it needs could not be read: the
    je .fail                    ; door's "insert the disk", K5)
    mov al, RRE_INIT
.fail:
    mov bl, [rr_ld_slot]        ; a failed load leaves no image anybody may
    xor bh, bh                  ; take as resident
    mov byte [rr_sres + bx], 0
.fail2:
    mov [rr_dbg + RRDB_ERR], al
    stc
.ok:
    ret

; rr_ldcap - BL = a slot: ES = its segment, rr_ld_cap and DX = its bytes.
; Clobbers BX
rr_ldcap:
    xor bh, bh
    shl bx, 1
    mov dx, [rr_slotn + bx]     ; the slot's bytes (2.5: paragraph cuts)
    or dx, dx
    jnz .c
    mov dx, [rr_bcapv]          ; (0: V or W2, a piece of THE ADAPTER'S
    cmp bl, RRS_V * 2           ; BLOCK, this machine's cut, 2.4)
    je .c
    mov dx, [rr_bcapw]
.c:
    mov [rr_ld_cap], dx
    mov es, [rr_segd + bx]
    ret

; -----------------------------------------------------------------------------
; THE RESIDENT MODULES (REGULUS-SPEC 7.4, RR_ABI 70: the module cache is gone).
; Every module lives in its own SLOT, its image as its last EXIT left it
; (rr_sres). Nothing here runs inside the bracket but the host's rr_cevid.
; -----------------------------------------------------------------------------

; rr_cfill - at the door (REGULUS-SPEC 7.6): what this machine loads that is
; not resident read and expanded - DBG's own part (a debug package's), then
; THE DOOR'S READS (rr_gread): this machine's KIT, THE EVERYTHING PART's
; section A and THE IMAGE, each when it is wanted.
; CF=1: a read failed, AL and RRDB_ERR = the RRE_*. Clobbers all but DS
rr_cfill:
    mov si, rr_mdir
.l:
    cmp byte [si], 0
    je .ev
    test byte [si + 3], RRMC_GRP | RRMC_ALT
    jnz .n                      ; (the door's reads, below)
    mov bl, [si + 1]            ; resident in its slot already?
    xor bh, bh
    mov al, [si]
    cmp [rr_sres + bx], al
    je .n
    push si
    call rr_cread
    pop si
    jc .bad
.n:
    add si, RRMD_SIZE
    jmp short .l
.ev:
    call rr_gread
    jnc .x
.bad:
    mov [rr_dbg + RRDB_ERR], al
    stc
.x:
    ret

; THE EVERYTHING PART AND THE KITS (REGULUS-SPEC 7.6, RR_ABI 135; the owner,
; 2026-12-08: "we always load everything except the individual renderer
; type and the cockpit art, so we can store the rest as one 'part' on
; disk"). Two plain parts (tools/rrgroup.py), read into THE MODULE BLOCK -
; THE CARVE's first paragraphs (2.5: W1..S cut together) - at a door:
;
;   THIS MACHINE'S KIT (rr_ktab, rr_krun: rrkits.inc) - its R3D delta, its
;   VID delta, its pilot store and its composer, ONE run of the KITS part -
;   read into the block's BOTTOM and expanded: the deltas into V and W2
;   (waiting for their bases), the store into TABLES, the composer into its
;   home. When the window's display has no kit's modules resident (the
;   first door, a re-cut).
;   SECTION A of THE EVERYTHING PART - the table, the BASES' streams and the
;   DATA's - read into the block's TOP: a base expanded into its slot when
;   this machine loads the base itself, else into the block's bottom (the
;   kit's read is spent) as a delta's SCRATCH and added to the delta
;   (rr_dapply); the data into their shared segments. With a kit, or when
;   the data were never had (rr_dok).
;   THE IMAGE - one stream of the whole block as the carve lays it - read
;   into the block's top and expanded IN PLACE from W1's first byte (its
;   stream ends at or past its last byte, SPEC.md 20.13.7: rrbudget holds
;   it at the worst sector slack), each module's near-call filter undone
;   (LZ_UNE8: the kernel undoes one only under 64KB of output). After
;   section A (whose bytes it overwrites), or when a module of it is not
;   resident (RRMB_EVICT's miss).
;
; THE BLOCK IS EVERY MODULE'S, so a door that reads anything into it re-lays
; them all: every module EXITs first (rr_unload_all - the PIN rule, 7.4:
; INIT takes a pristine image as it takes the image its EXIT left) and the
; mode's loads INIT them again. No module's slot is any read's scratch but
; at such a door: nothing reads one member out of THE IMAGE (7.6.3).
RRGH_VER    equ 3               ; the part's header (rrgroup.py): 'RG', 3, n,
RRGH_N      equ 3               ; dd its bytes
RRGH_SIZE   equ 8
RRGE_KIND   equ 0               ; an entry: db kind (0 a module, 'B' a base,
RRGE_DEST   equ 1               ; 'I' THE IMAGE, else a data letter), db
RRGE_X      equ 2               ; rr_segd's word (0FFh THE TOPIC STORE), dw X
RRGE_LEN    equ 4               ; (a data member's paragraph; a module's
RRGE_PACKED equ 6               ; flags; THE IMAGE's bits 16-23 of its length
RRGE_SOFF   equ 8               ; and its stream's), dw the bytes, the
RRGE_ID     equ 10              ; stream's, the stream's offset (bits 0-15),
RRGE_SOFFH  equ 11              ; db the id, the offset's bits 16-23
RRGE_SIZE   equ 12
RRGE_FE8    equ 1               ; a module's flag: near-call filtered
RR_GCHUNK   equ 0FE00h          ; a READ_AT's most: whole sectors in a word
RR_GMAX     equ RREV_NI         ; THE IMAGE's entry and its modules' (rr_gtab)
%if RRS_W1_AT != 0
 %error "THE MODULE BLOCK begins THE CARVE (2.5: its reads in whole sectors)"
%endif
RRKT_SIZE   equ 8               ; a kit member (RR_KTAB): db kind ('D' 'F'
RRKT_ID     equ 1               ; 'C'), db its id (a delta's module, a
RRKT_LEN    equ 2               ; store's VID, a composer's letter), dw its
RRKT_PACKED equ 4               ; bytes, its stream's, its paragraph in the
RRKT_PARA   equ 6               ; part
rr_ktab:    RR_KTAB             ; (rrkits.inc, tools/rrgroup.py kits)
rr_krun:    RR_KRUN             ; db a machine's R3D id, its first member,
                                ; their count, 0

; rr_gread - THE DOOR'S READS (above): what is wanted read, expanded and
; checked, every module of it RESIDENT (rr_sres). CF=1: AL = an RRE_*, and
; nothing the reads touched resident (the kit to be read again). Clobbers
; all but DS. (`.res` is where a host finds each module whole: ES:0 its
; image, CX its bytes - tests/regulusmods.py's breakpoint.)
rr_gread:
    xor ax, ax                  ; AL: the kit wanted - none had, or V's or
    cmp byte [rr_kok], 0        ; W2's alternate not resident
    je .kw
    mov bl, [rr_vid]
    cmp [rr_sres + RRS_V], bl
    jne .kw
    mov bl, [rr_r3id]
    cmp [rr_sres + RRS_W2], bl
    je .k0
.kw:
    inc ax
.k0:
    mov ah, al                  ; AH: section A - with a kit (its bases), or
    cmp byte [rr_dok], 0        ; the data never had
    jne .a0
    mov ah, 1
.a0:
    mov [rr_gwk], ax
    or ah, ah
    jnz .go                     ; (THE IMAGE after section A, always)
    mov si, rr_mdir             ; ...or a module of it not resident
.il:
    cmp byte [si], 0
    je .none
    test byte [si + 3], RRMC_GRP
    jz .in
    mov bl, [si + 1]
    xor bh, bh
    mov al, [si]
    cmp [rr_sres + bx], al
    jne .go
.in:
    add si, RRMD_SIZE
    jmp short .il
.none:
    clc
    ret
.go:
    call rr_unload_all          ; THE BLOCK IS EVERY MODULE'S (above)
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    call rr_gbar                ; ...and ONE BAR for all of it (7.6.10)
    mov si, rr_mdir             ; every module of THE IMAGE forgotten: its
.fg:                            ; slot is about to be overwritten
    cmp byte [si], 0
    je .fk
    test byte [si + 3], RRMC_GRP
    jz .fn
    mov bl, [si + 1]
    xor bh, bh
    mov byte [rr_sres + bx], 0
.fn:
    add si, RRMD_SIZE
    jmp short .fg
.fk:
    cmp byte [rr_gwk], 0
    je .sa
    call rr_kread               ; --- THIS MACHINE'S KIT ---
    jc .no
.sa:
    cmp byte [rr_gwa], 0
    je .im0
    mov word [rr_goff], 0       ; --- SECTION A ---
    mov word [rr_goff + 2], 0
    mov word [rr_glen2], RREV_ALEN & 0FFFFh
    mov word [rr_glen2 + 2], RREV_ALEN >> 16
    mov ax, 0100h | RR_ROW_EV   ; (into the block's top)
    call rr_grun
    jc .no
    mov es, [rr_gseg]
    mov si, [rr_gslk]
    cmp word [es:si], 'RG'
    jne .bad
    cmp byte [es:si + 2], RRGH_VER
    jne .bad
    cmp byte [es:si + RRGH_N], RREV_N
    jne .bad
    add si, RRGH_SIZE
    mov [rr_gsa], si            ; (the table's first entry, in rr_gseg)
    add si, (RREV_N - RREV_NI) * RRGE_SIZE
    mov di, rr_gtab             ; THE IMAGE's entry and its modules', kept:
    mov cx, RREV_NI * RRGE_SIZE ; its read overwrites the table
    call rr_gcopy
    mov byte [rr_gn], RREV_N - RREV_NI
    mov byte [rr_gph], 'A'
.ae:                            ; --- a member of section A ---
    mov es, [rr_gseg]
    mov si, [rr_gsa]
    mov di, rr_gtmp
    mov cx, RRGE_SIZE
    call rr_gcopy
    mov bx, rr_gtmp
    mov ax, [bx + RRGE_SOFF]    ; its stream
    mov dl, [bx + RRGE_SOFFH]
    xor dh, dh
    call rr_gsrcat
    jc .bad
    mov bx, rr_gtmp
    cmp byte [bx + RRGE_KIND], 'B'
    jne .ad
    mov al, [bx + RRGE_DEST]    ; A BASE (7.5): its slot, V or W2
    cmp al, RRS_V
    je .bs
    cmp al, RRS_W2
    jne .bad
.bs:
    mov bl, al
    xor bh, bh
    mov al, [rr_alt + bx]
    mov bx, rr_gtmp
    cmp al, [bx + RRGE_ID]
    je .bd                      ; this machine loads the base itself
    mov si, rr_kdlv             ; ...or a delta of it waits in the slot
    cmp byte [bx + RRGE_DEST], RRS_V
    je .bw
    mov si, rr_kdlw
.bw:
    cmp word [si], 0
    je .anx                     ; (neither: another machine's base)
    mov ax, [bx + RRGE_LEN]     ; THE SCRATCH: the block's bottom, below
    add ax, 15                  ; section A's read
    mov cl, 4
    shr ax, cl
    cmp ax, [rr_gpara]
    ja .bad
    mov es, [rr_segd + RRS_W1 * 2]
    call rr_gdec
    jc .bad
    mov [rr_dbs], es
    mov bx, rr_gtmp
    mov bl, [bx + RRGE_DEST]
    call rr_ldcap               ; ES = the delta's slot
    mov si, rr_kdlv
    mov bx, rr_gtmp
    cmp byte [bx + RRGE_DEST], RRS_V
    je .bv
    mov si, rr_kdlw
.bv:
    xor cx, cx
    xchg cx, [si]               ; CX = the delta part's bytes
    call rr_dapply              ; CX = the module's
    mov bx, rr_gtmp
    mov al, [bx + RRGE_DEST]
    xor ah, ah
    mov bx, ax
    mov al, [rr_alt + bx]       ; (the delta's id: the slot's alternate)
    jmp .res
.bd:
    mov bl, [bx + RRGE_DEST]
    call rr_ldcap               ; ES = the slot, DX its bytes
    mov bx, rr_gtmp
    cmp [bx + RRGE_LEN], dx
    ja .bad
    call rr_gdec
    jc .bad
    mov bx, rr_gtmp
    mov cx, [bx + RRGE_LEN]
    mov al, [bx + RRGE_ID]
    mov bl, [bx + RRGE_DEST]
    xor bh, bh
    jmp .res
.ad:                            ; THE DATA: into its segment
    call rr_gcap                ; (X and its bytes inside it)
    jc .bad
    call rr_gdest
    jc .bad
    call rr_gdec
    jc .bad
    mov bx, rr_gtmp
    mov al, [bx + RRGE_KIND]
    mov cx, [bx + RRGE_LEN]     ; 'RR', its letter, 1, and its size
    cmp word [es:0], 'RR'
    jne .bad
    cmp [es:2], al
    jne .bad
    cmp byte [es:3], 1
    jne .bad
    cmp [es:RRA_SIZE], cx
    jne .bad
    cmp al, 'Z'                 ; (a PACKED topic, 19.11.5)
    je .tk
    cmp al, 'K'
    jne .anx
.tk:
    mov al, [bx + RRGE_ID]      ; a TOPIC: its id, and the store holds it
    cmp [es:7], al
    jne .bad
    call rr_tbit
    jc .bad
    or [rr_tokb + bx], ch
    mov al, [rr_tokb]           ; (RRI_TOK: ids 1-8, a host's)
    mov [rr_info + RRI_TOK], al
    inc byte [rr_info + RRI_TREAD]
.anx:
    add word [rr_gsa], RRGE_SIZE
    dec byte [rr_gn]
    jz .ax
    jmp .ae
.ax:
    mov ax, [rr_kdlv]           ; a delta whose base never came: the part
    or ax, [rr_kdlw]            ; is not this spine's
    jnz .bad
    mov byte [rr_dok], 1
.im0:
    mov bx, rr_gtab             ; --- THE IMAGE ---
    cmp byte [bx + RRGE_KIND], 'I'
    jne .bad
    mov ax, [bx + RRGE_SOFF]
    mov [rr_goff], ax
    mov al, [bx + RRGE_SOFFH]
    xor ah, ah
    mov [rr_goff + 2], ax
    mov ax, [bx + RRGE_PACKED]
    mov [rr_glen2], ax
    mov al, [bx + RRGE_X + 1]
    xor ah, ah
    mov [rr_glen2 + 2], ax
    mov ax, 0100h | RR_ROW_EV   ; (into the block's top)
    call rr_grun
    jc .no
    xor ax, ax
    xor dx, dx
    call rr_gsrcat              ; DS:SI its stream (the read's first byte)
    jc .bad
    mov bx, rr_gtab
    mov es, [rr_segd + RRS_W1 * 2]  ; ES:0 THE MODULE BLOCK
    xor di, di
    mov cx, [bx + RRGE_PACKED]
    mov dx, [bx + RRGE_LEN]
    mov ax, [bx + RRGE_X]       ; AL the length's bits 16-23, AH the stream's
    mov bl, al
    xor bh, bh                  ; BX:DX = THE IMAGE's bytes, AH:CX its stream's
    cmp bx, RR_MBLK >> 12       ; (never past THE MODULE BLOCK)
    jb .imk
    ja .bad
    cmp dx, (RR_MBLK << 4) & 0FFFFh
    ja .bad
.imk:
    mov al, RRKIT_FMT | OSAPI_LZ_BIG
    mov si, [rr_gsi]
    push ds
    mov ds, [rr_gsrc]
    call OSAPI_DECOMP           ; expanded IN PLACE, down from W1:0
    pop ds
    jc .bad
    mov word [rr_gent], rr_gtab + RRGE_SIZE
    mov byte [rr_gn], RREV_NI - 1
    mov byte [rr_gph], 'I'
.ie:                            ; --- a module of THE IMAGE ---
    mov bx, [rr_gent]
    cmp byte [bx + RRGE_KIND], 0
    jne .bad
    mov al, [bx + RRGE_ID]
    call rr_mfind               ; SI -> its row: RRMC_GRP, in its slot
    jc .bad
    test byte [si + 3], RRMC_GRP
    jz .bad
    mov al, [bx + RRGE_DEST]
    cmp [si + 1], al
    jne .bad
    mov bl, al
    call rr_ldcap               ; ES = the slot, DX its bytes
    mov bx, [rr_gent]
    mov di, [bx + RRGE_LEN]
    cmp di, dx
    ja .bad
    test byte [bx + RRGE_X], RRGE_FE8
    jz .if
    LZ_UNE8                     ; its near-call filter undone (ES:0..DI)
    mov ax, di                  ; ...a pass of about 15 cycles a byte: it
    mov cl, 4                   ; FEEDS the door's bar a sixteenth of the
    shr ax, cl                  ; module, about its time against a sector's
    call OSAPI_FS_PROG          ; read (RREV_IE8, 7.6.10)
.if:
    mov cx, di
    mov al, [bx + RRGE_ID]
    mov bl, [bx + RRGE_DEST]
    xor bh, bh
.res:                           ; (ES:0 the module, CX its bytes: a host's
                                ; breakpoint here reads it whole)
    mov [rr_sres + bx], al      ; RESIDENT from now on
    cmp byte [rr_gph], 'I'
    je .inx
    jmp .anx
.inx:
    add word [rr_gent], RRGE_SIZE
    dec byte [rr_gn]
    jnz .ie
    clc
    ret
.bad:
    mov al, RRE_STREAM
.no:
    push ax
    mov byte [rr_kok], 0        ; a failed door: nothing it touched held - the
    mov byte [rr_sres + RRS_V], 0   ; kit read again, and THE IMAGE
    mov byte [rr_sres + RRS_W2], 0
    mov word [rr_kdlv], 0
    mov word [rr_kdlw], 0
    mov si, rr_mdir
.nf:
    cmp byte [si], 0
    je .nx
    test byte [si + 3], RRMC_GRP
    jz .nn
    mov bl, [si + 1]
    xor bh, bh
    mov byte [rr_sres + bx], 0
.nn:
    add si, RRMD_SIZE
    jmp short .nf
.nx:
    pop ax
    stc
    ret

; rr_kplan - this machine's kit run (rr_krun by rr_r3id): rr_goff and
; rr_glen2 its offset and bytes in the part, rr_gn its members, rr_gent the
; first, rr_kp0 its paragraph. CF=1: AL = RRE_NOMOD. Clobbers AX, BX, CX,
; DX, SI
rr_kplan:
    mov si, rr_krun
    mov cx, RRKIT_NRUN
    mov al, [rr_r3id]
.f:
    cmp [si], al
    je .got
    add si, 4
    loop .f
    mov al, RRE_NOMOD
    stc
    ret
.got:
    mov al, [si + 2]
    mov [rr_gn], al             ; the run's members...
    mov al, RRKT_SIZE
    mul byte [si + 1]
    add ax, rr_ktab
    mov [rr_gent], ax           ; ...from the first
    mov bx, ax
    mov ax, [bx + RRKT_PARA]
    mov [rr_kp0], ax            ; the run's paragraph in the part
    mov al, RRKT_SIZE
    mov cl, [si + 2]
    dec cx
    mul cl
    add bx, ax                  ; BX -> the last member
    mov ax, [bx + RRKT_PARA]
    sub ax, [rr_kp0]
    mov cl, 4
    shl ax, cl                  ; (a run is under 64KB: rrbudget)
    add ax, [bx + RRKT_PACKED]
    mov [rr_glen2], ax          ; the run's bytes
    mov word [rr_glen2 + 2], 0
    mov ax, [rr_kp0]
    mov dx, ax
    shl ax, cl
    mov cl, 12
    shr dx, cl
    mov [rr_goff], ax           ; ...and its offset in the part
    mov [rr_goff + 2], dx
    clc
    ret

; rr_gbar - THE DOOR'S ONE BAR (REGULUS-SPEC 7.6.10; SPEC.md 12.8.8-12.8.12):
; the reads rr_gread is about to make - the KIT's run when rr_gwk, SECTION
; A's when rr_gwa, THE IMAGE's always - summed in the WHOLE SECTORS each
; moves (rr_gplan: what the kernel steps the bar by, a sector a unit), AND
; the packed bytes every OSAPI_DECOMP after them expands (the kit's members'
; RRKT_PACKED, RREV_APK, RREV_IPK: what the kernel reports a decode by,
; under OSAPI_FS_FEED), declared as ONE OSAPI_FS_OP. So every READ_AT and
; every expansion of the door steps one scale, a byte read and a packed byte
; decoded alike (LZB's decode is about a sector's disk time a sector: 7.6.10),
; and the bar only grows, empty to full. The lengths are the build's:
; rr_krun / rr_ktab (rrkits.inc), RREV_ALEN, RREV_APK and RREV_IPK
; (rrev.inc). Refused (CF=1: advisory) each read is its own bar, as before;
; a kernel without the feed (SPEC.md 12.8.12) reads bit 15 as 2GB and the
; bar stands near empty, equally advisory. rr_gopend ends it, before the
; bracket (rr_fly) and at a failed door.
; Clobbers AX, BX, CX, DX, SI
rr_gbar:
    call rr_gopend              ; (none should be open: a door's own)
    xor ax, ax
    mov [rr_gtot], ax
    mov [rr_gtot + 2], ax
    cmp byte [rr_gwk], 0
    je .a
    call rr_kplan               ; the kit's run (rr_kread plans it again)
    jc .a
    mov bx, [rr_gent]           ; ...its members' streams, each expanded
    mov cl, [rr_gn]
    xor ch, ch
.kd:
    mov ax, [bx + RRKT_PACKED]
    call rr_gadd1
    add bx, RRKT_SIZE
    loop .kd
    mov al, RR_ROW_KIT
    call rr_gadd
.a:
    cmp byte [rr_gwa], 0
    je .i
    xor ax, ax
    mov [rr_goff], ax           ; SECTION A: the part's first RREV_ALEN
    mov [rr_goff + 2], ax
    mov word [rr_glen2], RREV_ALEN & 0FFFFh
    mov word [rr_glen2 + 2], RREV_ALEN >> 16
    mov al, RR_ROW_EV
    call rr_gadd
    mov ax, RREV_APK            ; ...and every member's stream expanded
    call rr_gadd1
.i:
    mov word [rr_goff], RREV_ALEN & 0FFFFh  ; THE IMAGE: its stream, after
    mov word [rr_goff + 2], RREV_ALEN >> 16 ; section A
    mov word [rr_glen2], RREV_IPK & 0FFFFh
    mov word [rr_glen2 + 2], RREV_IPK >> 16
    mov al, RR_ROW_EV
    call rr_gadd
    mov ax, RREV_IPK & 0FFFFh   ; ...and expanded, and its modules'
    call rr_gadd1               ; filters undone (RREV_IE8)
    mov ax, RREV_IE8
    call rr_gadd1
%if RREV_IPK >> 16
    add word [rr_gtot + 2], RREV_IPK >> 16
%endif
    mov cx, [rr_gtot]
    mov dx, [rr_gtot + 2]
    or dh, OSAPI_FS_FEED >> 8   ; ...the decodes FEED it (SPEC.md 12.8.12)
    call OSAPI_FS_OP            ; DX:CX = the door's bytes
    jc .x
    mov byte [rr_gop], 1        ; ours to end
.x:
    ret
rr_gadd:                        ; AL = the row: rr_gtot += the read's sectors
    call rr_gplan
    add [rr_gtot], dx
    adc [rr_gtot + 2], ax
    ret
rr_gadd1:                       ; AX: rr_gtot += AX bytes
    add [rr_gtot], ax
    adc word [rr_gtot + 2], 0
    ret

; rr_gopend - the door's bar's OSAPI_FS_OP ended, if rr_gbar opened one: the
; next gfx_unlock - or the bracket's door (SPEC.md 12.8.5.2) - takes the
; widget down. Clobbers CX, DX
rr_gopend:
    cmp byte [rr_gop], 0
    je .x
    mov byte [rr_gop], 0
    xor cx, cx
    xor dx, dx
    call OSAPI_FS_OP            ; DX:CX = 0: the end
.x:
    ret

; rr_kread - THIS MACHINE'S KIT (above): its run (rr_krun, by rr_r3id) read
; into the block's bottom and every member expanded - a delta into its slot
; (its bytes in rr_kdlv / rr_kdlw: its base comes with section A), the
; pilot store into TABLES at RRF_OFF, the composer into its home. CF=1: AL
; = an RRE_*, the composer's home holding none. Clobbers all but DS
rr_kread:
    mov byte [rr_kok], 0
    call rr_kplan               ; the run: rr_goff, rr_glen2 (and rr_gn,
    jc rr_kmem.no               ; rr_gent, rr_kp0)
    mov ax, RR_ROW_KIT          ; (into the block's bottom)
    call rr_grun
    jc rr_kmem.no

rr_kmem:
    mov es, [rr_ckds]           ; the home: no composer until one is whole
    mov word [es:0], 0
.m:                             ; --- a member ---
    mov bx, [rr_gent]
    mov ax, [bx + RRKT_PARA]
    sub ax, [rr_kp0]
    mov cl, 4
    shl ax, cl
    xor dx, dx
    call rr_gsrcat              ; its stream
    jc .bad
    mov bx, [rr_gent]
    mov al, [bx]
    cmp al, 'D'
    je .d
    cmp al, 'F'
    je .s
    cmp al, 'C'
    jne .bad
    mov es, [rr_ckds]           ; THE COMPOSER: into its home
    mov dx, [rr_bcapk]
    jmp short .x
.s:
%if RR_CGAD
    mov al, [bx + RRKT_ID]      ; THE PILOT STORE: this machine's (its VID),
    mov ah, [rr_vid]            ; into TABLES at RRF_OFF (21.8) - on CGA
    cmp al, ah                  ; mode 0Dh's, VIDC's INIT deriving its own
    je .sv
    cmp ax, RRM_VP | (RRM_VIDC << 8) ; out of it there (21.8.2)
    jne .bad
.sv:
%else
    mov al, [bx + RRKT_ID]      ; THE PILOT STORE: this machine's (its VID),
    cmp al, [rr_vid]            ; into TABLES at RRF_OFF (21.8)
    jne .bad
%endif
    mov dx, [rr_segd + (RR_ROW_SEG + RRSEG_TABLES) * 2]
    mov ax, RRF_OFF / 16
    mov cx, [bx + RRKT_LEN]
    add cx, 15
    shr cx, 1
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov bl, SEG_SUB
    call OSAPI_SEG              ; a DERIVED segment (6.3)
    jc .bad
    mov es, dx
    mov dx, 0FFFFh - RRF_OFF
    jmp short .x
.d:
    mov al, [bx + RRKT_ID]      ; A DELTA: this machine's alternate of its
    call rr_mfind               ; slot (V or W2), into the slot
    jc .bad
    mov bl, [si + 1]
    xor bh, bh
    cmp al, [rr_alt + bx]
    jne .bad
    test byte [si + 3], RRMC_DELTA
    jz .bad
    mov byte [rr_sres + bx], 0
    call rr_ldcap               ; ES = the slot, DX its bytes
.x:
    mov bx, [rr_gent]
    cmp [bx + RRKT_LEN], dx
    ja .bad
    mov cx, [bx + RRKT_PACKED]
    mov dx, [bx + RRKT_LEN]
    call rr_gdec2
    jc .bad
    mov bx, [rr_gent]
    mov al, [bx]
    mov cx, [bx + RRKT_LEN]
    cmp al, 'D'
    jne .ck
    mov si, rr_kdlv             ; the delta's bytes, until its base comes
    mov ah, [bx + RRKT_ID]
    cmp ah, [rr_vid]
    je .dv
    mov si, rr_kdlw
.dv:
    mov [si], cx
    jmp short .nx
.ck:
    mov ah, 'F'                 ; a store's or a composer's head: 'RR', its
    cmp al, 'C'                 ; letter, 1 and its size
    jne .c2
    mov ah, [bx + RRKT_ID]
.c2:
    cmp word [es:0], 'RR'
    jne .bad
    cmp [es:2], ah
    jne .bad
    cmp byte [es:3], 1
    jne .bad
    cmp [es:RRA_SIZE], cx
    jne .bad
.nx:
    add word [rr_gent], RRKT_SIZE
    dec byte [rr_gn]
    jnz .m
    mov byte [rr_kok], 1
    clc
    ret
.bad:
    mov es, [rr_ckds]
    mov word [es:0], 0
    mov al, RRE_STREAM
.no:
    stc
    ret

; rr_gplan - rr_grun's arithmetic alone: AL = the part's row, rr_goff and
; rr_glen2 the run (32 bits each) -> rr_gslk, rr_goff (on its sector),
; rr_gend and rr_glen, AX:DX = rr_glen: the WHOLE SECTORS the read moves,
; which is what the kernel steps the door's bar by (7.6.10, rr_gbar).
; Clobbers AX, CX, DX, SI
rr_gplan:
    call op_row                 ; SI -> the part's row
    mov ax, [si + OP_R_OFF]
    mov dx, ax
    mov cl, OP_GSH              ; `off` is in PARAGRAPHS (SPEC.md 20.12.2)
    shl ax, cl
    mov cl, 16 - OP_GSH
    shr dx, cl                  ; DX:AX = the part's byte offset...
    add ax, [rr_goff]
    adc dx, [rr_goff + 2]       ; ...and the run's
    mov cx, ax
    and cx, 511                 ; CX = the head slack...
    sub ax, cx                  ; ...and the read starts on its sector
    mov [rr_gslk], cx
    mov [rr_goff], ax
    mov [rr_goff + 2], dx
    mov dx, [rr_glen2]
    mov ax, [rr_glen2 + 2]
    add dx, cx
    adc ax, 0
    mov [rr_gend], dx           ; (the bytes that must arrive)
    mov [rr_gend + 2], ax
    add dx, 511
    adc ax, 0
    and dx, 0FE00h              ; AX:DX = the read, whole sectors
    mov [rr_glen], dx
    mov [rr_glen + 2], ax
    ret

; rr_grun - a RUN of a part read into THE MODULE BLOCK, chunk by chunk:
; AL = the part's row, AH = 0 into the block's bottom or 1 its top (the
; read ENDING at the block's end), rr_goff its byte offset in the part, and
; rr_glen2 its bytes (32 bits each). Out: rr_gseg the read's segment, the
; run's first byte rr_gslk bytes into it; rr_gpara its paragraph in the
; block (rr_gblk W1's segment). The block's start is a 512-byte boundary (a
; claim's, and the carve's rows are whole KB), so in real mode every 64KB
; DMA page the read crosses falls on a sector of it and a chunk ends there
; (the kernel would split it and bounce a sector). CF=1: AL = RRE_SIZE or
; RRE_READ. Clobbers all but DS
rr_grun:
    push ax
    inc word [rr_info + RRI_CREAD]
    call rr_gplan               ; AX:DX = the read, whole sectors
    pop bx                      ; (BH: the top)
    mov cx, 4
.sh:
    shr ax, 1
    rcr dx, 1
    loop .sh
    or ax, ax                   ; (a 1MB read: no block is that big)
    jnz .fit
    xor ax, ax                  ; the block's bottom...
    or bh, bh
    jz .top
    mov ax, RR_MBLK             ; ...or its top
    sub ax, dx
    jb .fit
.top:
    cmp dx, RR_MBLK
    ja .fit
    mov [rr_gpara], ax
    mov [rr_gcur], ax
    mov dx, [rr_segd + RRS_W1 * 2]  ; THE MODULE BLOCK's first slot
    mov [rr_gblk], dx
    xor cx, cx                  ; (64KB, or to the claim's end)
    mov bl, SEG_SUB
    call OSAPI_SEG              ; DX = ...+ AX paragraphs, never a sum (6.3)
    jc .rdx
    mov [rr_gseg], dx
    xor ax, ax
    mov [rr_gdone], ax
    mov [rr_gdone + 2], ax
.rd:                            ; --- THE READ, a chunk at a time ---
    mov cx, [rr_glen]           ; CX = what is left...
    mov dx, [rr_glen + 2]
    sub cx, [rr_gdone]
    sbb dx, [rr_gdone + 2]
    jnz .c0
    cmp cx, RR_GCHUNK
    jbe .c1
.c0:
    mov cx, RR_GCHUNK           ; ...at most a word's whole sectors
.c1:
    cmp byte [rr_dpm], 0        ; real mode: ending at a 64KB DMA page when
    jne .c2                     ; one falls on a sector of the read (the
    mov ax, [rr_gblk]           ; kernel splits one that does not itself)
    add ax, [rr_gcur]
    neg ax
    and ax, 0FFFh               ; AX = paragraphs to the next page
    jz .c2
    test al, 31
    jnz .c2
    cmp ax, RR_GCHUNK >> 4
    jae .c2
    push cx
    mov cl, 4
    shl ax, cl
    pop cx
    cmp ax, cx
    jae .c2
    xchg ax, cx                 ; CX = the bytes to the page
.c2:
    mov [rr_gchk], cx
    mov dx, [rr_gseg]
    mov ax, [rr_gcur]
    cmp ax, [rr_gpara]
    je .c3                      ; the first chunk: the read's own segment
    mov dx, [rr_gblk]
    xor cx, cx
    mov bl, SEG_SUB
    call OSAPI_SEG              ; a later one: the block + its paragraphs
    jc .rdx
.c3:
    mov es, dx
    xor bx, bx                  ; ES:0 the buffer
    mov cx, [rr_gchk]
    mov si, op_name
    mov ax, [rr_goff]
    mov dx, [rr_goff + 2]
    add ax, [rr_gdone]
    adc dx, [rr_gdone + 2]
    call OSAPI_FILE_READ_AT     ; DX:AX = the bytes delivered
    jc .rdx
    mov cx, [rr_gchk]
    or dx, dx
    jnz .c4
    cmp ax, cx
    jae .c4
    add [rr_gdone], ax          ; short: the file ends here
    adc word [rr_gdone + 2], 0
    jmp short .rend
.c4:
    add [rr_gdone], cx
    adc word [rr_gdone + 2], 0
    mov ax, cx
    mov cl, 4
    shr ax, cl
    add [rr_gcur], ax
    mov ax, [rr_gdone + 2]
    cmp ax, [rr_glen + 2]
    jb .rd
    ja .rend
    mov ax, [rr_gdone]
    cmp ax, [rr_glen]
    jb .rd
.rend:
    mov ax, [rr_gdone + 2]      ; short of the run's end: the file ends
    cmp ax, [rr_gend + 2]       ; before the run does
    jb .rdx
    ja .ok
    mov ax, [rr_gdone]
    cmp ax, [rr_gend]
    jb .rdx
.ok:
    clc
    ret
.fit:
    mov al, RRE_SIZE
    stc
    ret
.rdx:
    mov al, RRE_READ
    stc
    ret

; rr_gsrcat - DX:AX = a byte of the run rr_grun read: rr_gsrc:rr_gsi its
; address (a segment derived at its paragraph, so a stream past the read's
; first 64KB is one too). CF=1 refused. Clobbers AX, BX, CX, DX
rr_gsrcat:
    add ax, [rr_gslk]
    adc dx, 0
    mov cx, ax
    and cx, 15
    mov [rr_gsi], cx
    mov cx, 4
.s:
    shr dx, 1
    rcr ax, 1
    loop .s
    add ax, [rr_gpara]
    mov dx, [rr_gblk]
    xor cx, cx
    mov bl, SEG_SUB
    call OSAPI_SEG
    mov [rr_gsrc], dx
    ret

; rr_gcopy - CX bytes from ES:SI to DS:DI. Clobbers CX, SI, DI
rr_gcopy:
    push ds
    push ds
    push es
    pop ds
    pop es
    cld
    rep movsb
    pop ds
    ret

; rr_gcap - rr_gtmp a data member's entry: CF=1 when its paragraph X and its
; bytes pass its destination's (section A's three: TABLES, MODELS, THE TOPIC
; STORE), or it names another. Clobbers AX, BX, CX, DX
rr_gcap:
    mov bx, rr_gtmp
    mov al, [bx + RRGE_DEST]
    mov dx, RRK_STORE
    cmp al, 0FFh
    je .c
    mov dx, RR_TABLES_KB * 1024
    cmp al, RR_ROW_SEG + RRSEG_TABLES
    je .c
    mov dx, RR_MODELS_SIZE
    cmp al, RR_ROW_SEG + RRSEG_MODELS
    jne .no
.c:
    mov ax, [bx + RRGE_X]
    cmp ax, 1000h               ; (64KB: past every one)
    jae .no
    mov cl, 4
    shl ax, cl
    add ax, [bx + RRGE_LEN]
    jc .no
    cmp dx, ax                  ; (CF=1: past it)
    ret
.no:
    stc
    ret

; rr_gdest - rr_gtmp a data member's entry: ES = its destination (a
; DERIVED segment for one past its segment's start: the PROPS, the topics).
; CF=1 refused. Clobbers AX, BX, CX, DX, SI
rr_gdest:
    mov bx, rr_gtmp
    mov al, [bx + RRGE_DEST]
    mov dx, [rr_tsseg]
    cmp al, 0FFh
    je .dg
    cmp al, RR_NWORD
    jae .no
    xor ah, ah
    mov si, ax
    shl si, 1
    mov dx, [rr_segd + si]
.dg:
    mov ax, [bx + RRGE_X]
    or ax, ax
    jz .d0
    mov cx, [bx + RRGE_LEN]     ; past its start: a DERIVED segment (6.3)
    add cx, 15
    mov si, cx
    mov cl, 4
    shr si, cl
    mov cx, si
    mov bl, SEG_SUB
    call OSAPI_SEG
    jc .no
.d0:
    mov es, dx
    clc
    ret
.no:
    stc
    ret

; rr_gdec - rr_gtmp's stream (rr_gsrc:rr_gsi) expanded at ES:0 - its bytes
; and its stream's under 64KB. rr_gdec2: CX = the stream's bytes, DX the
; output's. CF=1 refused. Clobbers AX, BX, CX, DX, SI, DI
rr_gdec:
    mov bx, rr_gtmp
    mov cx, [bx + RRGE_PACKED]
    mov dx, [bx + RRGE_LEN]
rr_gdec2:
    mov al, RRKIT_FMT
    xor bx, bx
    xor di, di
    mov si, [rr_gsi]
    push ds
    mov ds, [rr_gsrc]
    call OSAPI_DECOMP           ; ES:0 = the member
    pop ds
    ret

; rr_ckrd - ES = the composer's home, AH = its letter, DX = the room: the
; composer read there alone - ITS KIT MEMBER (RRKIT_CKH, RRKIT_CKL) as an
; op_into row of its own at the member's paragraph - unless the home holds
; it ('RR', the letter, 1, its size). A read that fails leaves no mark.
; Clobbers all but DS
rr_ckrd:
    cmp word [es:0], 'RR'
    jne .rd
    cmp byte [es:2], ah
    jne .rd
    cmp byte [es:3], 1
    je .x
.rd:
    push es
    push ax
    push dx
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    mov al, RR_ROW_KIT
    call op_row                 ; SI -> the kits' row
    pop dx
    pop ax
    pop es
    mov bx, RRKIT_CKL * RRKT_SIZE
    cmp ah, 'H'
    jne .m
    mov bx, RRKIT_CKH * RRKT_SIZE
.m:
    mov ax, [si + OP_R_OFF]
    add ax, [rr_ktab + bx + RRKT_PARA]
    mov [rr_ckrow + OP_R_OFF], ax
    mov ax, [rr_ktab + bx + RRKT_LEN]
    mov [rr_ckrow + OP_R_LEN], ax
    mov ax, [rr_ktab + bx + RRKT_PACKED]
    mov [rr_ckrow + OP_R_ZKB], ax
    mov word [rr_ckrow + OP_R_KIND], OP_ASSET | (OP_COMP << 8)
    inc word [rr_info + RRI_CREAD]
    mov si, rr_ckrow
    mov di, op_name
    mov al, RRKIT_FMT
    call op_into                ; CX = its bytes, at ES:0
    jc .no
    cmp cx, [es:RRA_SIZE]       ; (the member's length is its own size word)
    je .x
.no:
    mov word [es:0], 0
.x:
    ret

; THE COCKPIT COMPOSER (REGULUS-SPEC 13.2.1). The picked ship's cockpit is
; VID's art stream in MODELS' art buffer, composed by the run-entry part
; (rrckp.asm) at a mode set that wants a cockpit the buffer does not hold.
; The part is a member of this machine's KIT (7.6), expanded into ITS HOME
; (a piece of THE ADAPTER'S BLOCK, 2.4) with the kit, and far-called through
; the home's own code segment (rr_ckcs). A run's RAM lent the home since
; (rr_sv_runram) reads it again ALONE (rr_ckrd).
; rr_ckld - at the door: this machine's composer read into its home when the
; art buffer is not this format's or the bracket asked (rr_ckreq), and the
; home does not hold it already. A failed read the bracket did not ask for
; fails nothing: the cockpit is then the instruments on black. One it asked
; for is CF=1, RRE_READ (K5: the bracket would only ask again)
rr_ckld:
    call rr_ckfmt               ; AL = the format's key, AH = the letter
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_MODELS) * 2]
    mov bl, [es:RR_ARTB_OFF]
    and bl, 0F8h
    xor bl, al
    xor bh, bh
    xchg bh, [rr_ckreq]
    or bl, bh
    jz .x                       ; this format's art, and nothing asked
    mov es, [rr_ckds]
    mov dx, [rr_bcapk]          ; (the home: to the block's end, 2.4)
    push bx
    push ax
    call rr_ckrd
    pop ax
    pop bx
    or bh, bh                   ; (CF=0)
    jz .x                       ; (not asked: a failure fails nothing)
    mov es, [rr_ckds]           ; asked: the home holds it now ('RR', the
    cmp word [es:0], 'RR'       ; letter, 1), or the door fails
    jne .no
    cmp byte [es:2], ah
    jne .no
    cmp byte [es:3], 1
    je .x                       ; (CF=0)
.no:
    mov byte [rr_dbg + RRDB_ERR], RRE_READ
    stc
.x:
    ret

; rr_ckfmt - AL = this machine's art key (RR_ARTK_ON | the format << 3), AH =
; its composer's letter: Hercules 0 'H', the CGA 1 'L', mode 0Dh 2 'L'
rr_ckfmt:
    mov ax, ('H' << 8) | RR_ARTK_ON
    cmp byte [rr_vid], RRM_VID
    je .x
    mov ax, ('L' << 8) | RR_ARTK_ON | (1 << 3)
    cmp byte [rr_vid], RRM_VIDC
    je .x
    mov al, RR_ARTK_ON | (2 << 3)
.x:
    ret

; rr_ckpose - in rr_video, the mode set and VID's SETUP not yet run: the
; ship flown's cockpit into the art buffer if it holds another. The composer
; draws it on the cleared card and encodes it there; VID's SETUP then expands
; it as at any mode set. No composer in its home (a run's RAM had it, 13.2.2;
; RRMB_EVICT RRM_CK): it is READ here, inside the bracket, under the same
; LOADING... - the kernel's file slots are legal in a bracket (SPEC.md 53.7).
; Only a REAL-MODE bracket on kern_mega cannot (its table refuses READ_AT and
; DECOMP, SPEC.md 53.2.3): there the bracket is left for the RETURN DOOR,
; which reads it (rr_ckreq), and this mode set draws the cockpit the buffer
; holds. A read that fails leaves no art: the instruments on black
rr_ckpose:
    call rr_ckaf                ; AH = the format, DL its key, DH the letter
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_STATE) * 2]
    xor bl, bl
    test byte [es:RRST_SCEN + RRSN_FLAGS], RRSNF_SET
    jz .c
    mov bl, [es:RRST_SCEN + RRSN_PLAYER]
    cmp bl, 8
    jb .c
    mov bl, 2                   ; (no class of rrship's: CORSAIR)
.c:
    or dl, bl                   ; DL = the key wanted
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_MODELS) * 2]
    cmp [es:RR_ARTB_OFF], dl
    je .x                       ; held
    call .has
    je .on
    call rr_sinrm
    jc .ask                     ; (kern_mega's real-mode bracket: the door)
.on:
    push ax
    push bx
    push dx
    call rr_ckon                ; LOADING... while it reads and works
    mov bp, sp
    mov ah, [bp + 1]            ; (the DX pushed: DH the letter)
    mov es, [rr_ckds]           ; THE COMPOSER'S HOME (RR_ABI 87), read
    mov dx, [rr_bcapk]          ; when it does not hold the composer (the
    call rr_ckrd                ; home: to the block's end, 2.4)
    pop dx
    pop bx
    pop ax
    call .has
    jne .bad
    mov si, [es:RRCK_ENTRY]
    mov word [es:RRCK_POLL], RR_SDUE_OFF    ; ITS SOUND POLL: the due word
    mov cx, [rr_sds]                        ; and the service entry, so its
    mov [es:RRCK_POLL + 2], cx              ; long loops keep the music
    mov word [es:RRCK_POLL + 4], rr_svc     ; going (RRSV_SNDPOLL, 14.2)
    mov cx, [rr_scs]
    mov [es:RRCK_POLL + 6], cx
    push dx
    mov al, bl                  ; AL = the ship, AH = the format
    mov bx, [rr_fsi + FSI_SEG]  ; BX = the card (page 0): Hercules's; the
    xor dx, dx                  ; 'L' part reads neither - its canvas is its
                                ; own, past its bss in its home (8.2.1)
    push ax                     ; (AH, the format: the message off after)
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_MODELS) * 2]
    mov byte [es:RR_ARTB_OFF], 0    ; (none while it is written)
    mov di, RR_ARTB_OFF + 2
    mov cx, RR_ARTB_SIZE - 2
    push word [rr_ckcs]         ; the far call through the stack:
    push si                     ; CS is never read (REGULUS-SPEC 3 rule 3)
    mov bp, sp
    push ds
    mov ds, [rr_ckds]
    call far [ss:bp]
    pop ds
    pop si
    pop si
    pop ax                      ; (the message stays: rr_video takes it
    pop dx                      ; off, after THE POOL's read - 23.19.13)
    jc .x
    mov [es:RR_ARTB_OFF], dl    ; the key, last
.x:
    ret
.bad:                           ; the read failed: no art, the message off
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_MODELS) * 2]
    mov byte [es:RR_ARTB_OFF], 0
    jmp rr_ckoff
.has:                           ; ES = the home; ZF=1: it holds this machine's
    mov es, [rr_ckds]           ; composer ('RR', the letter DH, 1)
    cmp word [es:0], 'RR'
    jne .hx
    cmp byte [es:2], dh
    jne .hx
    cmp byte [es:3], 1
.hx:
    ret
.ask:
    mov byte [rr_ckreq], 1      ; THE RETURN DOOR, for the composer
    mov byte [rr_redo], 1
    mov byte [rr_quit], 1
    ret

; rr_npool - in rr_video, the cockpit composed (13.2.1): THE POOL rolled and
; read NOW, under LOADING... (REGULUS-SPEC 23.19.13) - NAV's peer row, NAV's
; ne_pool, which reads nothing when the run's RAM holds this run's pool and
; refuses when there is no run's RAM (no run, a recording, no cockpit). NAV
; not LOADED in M2, or a REAL-MODE bracket (its read is the return door's,
; rr_sinrm): nothing - NAV's first tick asks, as it always has. LOADED, not
; linked: rr_blink links an image M2 merely holds, and an image never entered
; has no context block bound (rr_bindall binds loaded slots), so nv_enter
; would take STATE and the service from zeros - the attract demo's row and
; a skirmish's FLIGHT leave M2 as it is. A read with no message up puts
; LOADING... up (rr_sv_encrd, rr_npv). Clobbers AX BX CX DX SI DI ES
rr_npool:
    cmp byte [rr_slnv + RRS_M2 * 2 + 1], RRM_NAV
    jne .x
    mov ax, [rr_links + 4]      ; NAV's data (rr_blink: M2 holds its image)
    call rr_sinrm
    jc .x
    mov byte [rr_npv], 1
    push bp
    push ds
    push word [rr_links + 2]    ; the far call through the stack: CS is
    mov bx, [rr_links]          ; never read (REGULUS-SPEC 3 rule 3)
    add bx, NVX_OPOOL
    push bx
    mov bp, sp
    mov ds, ax
    call far [ss:bp]
    add sp, 4
    pop ds
    pop bp
    mov byte [rr_npv], 0
.x:
    ret

; rr_ckon - AH = the format (RRF_*): LOADING... on the glass while the
; composer works (13.2.1). The CGA and mode 0Dh compose in RAM, so it goes on
; page 0, which the composer never reads. A Hercules composes ON page 0 and
; its encoder reads every byte of it (a ROW compares whole rows, the view's
; too, and a SKIP in the view expects zeros), so there it goes on PAGE 1,
; shown for the while; where page 1 is not ours (FSXC_PAGE1 clear: a colour
; card beside it decodes B8000h) there is no message.
; Clobbers AX BX CX DX SI DI ES
rr_ckon:
    mov byte [rr_ckmv], 0
    cmp ah, RRF_1BPP
    jne .on
    test word [rr_caps], FSXC_PAGE1
    jz .x                       ; (no page 1 of ours: no message)
    push ax
    mov al, FSXP_NOW            ; page 0 again: the kernel's page call is what
    call OSAPI_FSX_PAGE         ; turns page 1's decode on (3BFh), and until
                                ; then a write to B8000h lands on page 0
    mov dx, [rr_fsi + FSI_SEG]  ; page 1, 8000h on, ASKED (rr_segat): never
    mov ax, 0800h               ; a sum, which under kern_mega's protected
    call rr_segat               ; mode names another descriptor (6.3)
    jc .p1x                     ; (no LDT entry: no message)
    mov [rr_ckp1], ax           ; (rr_ckmsg: page 1)
    mov es, ax                  ; page 1, hidden, cleared - it holds the last
    xor di, di                  ; screen it showed - and the message drawn
    xor ax, ax                  ; on it, then shown (a Hercules shows a page
    mov cx, 4000h               ; at once): one pass on the glass
    cld
    rep stosw
    pop ax
    push ax
    mov byte [rr_ckmv], 1
    mov cl, 0FFh
    call rr_ckmsg
    mov al, 1 | FSXP_NOW
    call OSAPI_FSX_PAGE
.p1x:
    pop ax
    ret
.on:
    mov byte [rr_ckmv], 1
    mov cl, 0FFh
    jmp short rr_ckmsg
.x:
    ret

; rr_ckoff - AH = the format: rr_ckon's message black again (the view is
; SKIP in the art, so it would stand until the view is drawn over) and, on a
; Hercules, page 0 shown again, as the mode set left it for VID's SETUP -
; and the BIOS ring emptied of the keys pressed while it stood (23.19.13).
; Clobbers AX BX CX DX SI DI ES
rr_ckoff:
    cmp byte [rr_ckmv], 0
    je .x
    mov byte [rr_ckmv], 0
    push ax
    xor cl, cl
    call rr_ckmsg
    pop ax
    mov word [rr_ckp1], 0
    cmp ah, RRF_1BPP
    jne .k
    mov al, FSXP_NOW            ; page 0
    call OSAPI_FSX_PAGE
.k:
    mov ah, 1                   ; THE KEYS PRESSED UNDER IT go (23.19.13):
    int 16h                     ; LOADING... is no screen, so a key there
    jz .x                       ; is no answer to the one that follows it
    xor ah, ah                  ; (a playtester's skipped the tutorial's
    int 16h                     ; first page)
    jmp short .k
.x:
    ret

; rr_ckaf - AH = the format (RRF_*) of the video module loaded
rr_ckaf:
    call rr_ckfmt
    mov dx, ax
    mov ah, RRF_1BPP
    cmp dh, 'H'
    je .x
    mov ah, RRF_2BPP
    test dl, 1 << 4
    jz .x
    mov ah, RRF_PLANAR16
.x:
    ret

; rr_ckmsg - AH = the format (RRF_*), CL = 0FFh: LOADING... across the
; middle of the 3D view, white on the black the mode set left, one pass
; (13.2.1) - on page 0, or page 1 on a Hercules (rr_ckon); CL = 0: the same
; cells black again. Clobbers AX BX CX DX SI DI ES
rr_ckmsg:
    push ds
    pop es
    mov di, rr_ckmb             ; the glyphs, a character's eight rows
    mov si, rr_t_load           ; after another (zeros to take it off)
    mov dx, [rr_segd + (RR_ROW_SEG + RRSEG_TABLES) * 2]
    mov bh, ah
.c:
    lodsb
    or al, al
    jz .w
    mov bl, cl
    sub al, RR_GLYPH_FIRST
    xor ah, ah
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, RR_GLYPH_OFF
    push si
    push ds
    mov si, ax
    mov ds, dx
    mov cx, 8
.g:
    lodsb
    and al, bl
    stosb
    loop .g
    pop ds
    pop si
    mov cl, bl
    jmp short .c
.w:
    mov si, rr_ckmh             ; this format's row: db the format, bank
.f:                             ; mask, rows-a-bank shift, dw y0, stride,
    cmp [si], bh                ; the first byte
    je .ff
    add si, RR_CKMH_SZ
    jmp short .f
.ff:
    mov ax, [rr_ckp1]           ; (a Hercules under the composer: page 1,
    or ax, ax                   ; 8000h on, the segment rr_ckon asked for)
    jnz .p0
    mov ax, [rr_fsi + FSI_SEG]
.p0:
    mov es, ax
    cmp bh, RRF_PLANAR16
    jne .r0
    mov dx, 3C4h                ; mode 0Dh: every plane
    mov ax, 0F02h
    out dx, ax
.r0:
    xor bp, bp                  ; BP = the glyph row
.row:
    mov ax, [si + 3]
    add ax, bp                  ; AX = the screen row
    mov bl, al
    and bl, [si + 1]
    xor bh, bh
    mov cl, 13
    shl bx, cl                  ; its bank
    mov cl, [si + 2]
    shr ax, cl
    mul word [si + 5]
    add ax, bx
    add ax, [si + 7]            ; (the first byte)
    mov di, ax
    mov bx, rr_ckmb
    add bx, bp
    mov cx, RR_CKM_N
.ch:
    mov al, [bx]
    cmp byte [si], RRF_2BPP
    je .two
    stosb
    jmp short .nx
.two:
    push cx                     ; the CGA: each pixel two bits, colour 3
    mov ah, al
    mov cx, 8
.e:
    shl dx, 1
    shl dx, 1
    shl ah, 1
    sbb al, al
    and al, 3
    or dl, al
    loop .e
    mov al, dh
    stosb
    mov al, dl
    stosb
    pop cx
.nx:
    add bx, 8
    loop .ch
    inc bp
    cmp bp, 8
    jb .row
    ret
RR_CKM_N    equ 10
rr_t_load:  db 'LOADING...', 0
%if ($ - rr_t_load) != RR_CKM_N + 1
 %error "rr_t_load is RR_CKM_N characters"
%endif
; per format: db RRF_*, bank mask, rows-a-bank shift, dw y0, stride, first
; byte - the view's middle (VID's geometry: Hercules (136, 16) 448 x 208,
; the CGA and mode 0Dh (32, 8) 256 x 128)
rr_ckmh:
    db RRF_1BPP, 3, 2
    dw 16 + 104 - 4, 90, (136 + 224 - RR_CKM_N * 4) / 8
    db RRF_2BPP, 1, 1
    dw 8 + 64 - 4, 80, (32 + 128 - RR_CKM_N * 4) / 4
    db RRF_PLANAR16, 0, 0
    dw 8 + 64 - 4, 40, (32 + 128 - RR_CKM_N * 4) / 8
RR_CKMH_SZ  equ ($ - rr_ckmh) / 3

; rr_cread - SI -> a directory row with a part of its own (DBG, a debug
; package's): its part read with op_into into its own slot, and the slot
; marked as holding it (rr_sres: RESIDENT, 7.4 - rr_mload checks the image
; as for any load). CF=0: CX = the image's bytes at ES:0, ES = the slot.
; CF=1: AL = an RRE_*. Clobbers everything but DS
rr_cread:
    mov [rr_ld_row], si
    mov bl, [si + 1]            ; the slot is about to be overwritten: it
    xor bh, bh                  ; holds no resident image until this read
    mov byte [rr_sres + bx], 0  ; has made one
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    mov si, [rr_ld_row]
    mov bl, [si + 1]
    call rr_ldcap
    call rr_into                ; CX = the part's bytes, at ES:0
    jc .er
.st:
    mov si, [rr_ld_row]         ; RESIDENT from now on
    mov bl, [si + 1]
    xor bh, bh
    mov al, [si]
    mov [rr_sres + bx], al
    clc
    ret
.er:
    mov bx, ax                  ; an OPI_E_* -> its RRE_*
    mov al, [rr_opie + bx - 1]
    stc
    ret

; THE DELTAS (REGULUS-SPEC 7.5, RR_ABI 49). An RRMC_DELTA row's part is
; tools/rrdelta.py's: [0, L) the module with every byte under an aligned run
; its own minus its BASE's (mod 256), then n runs of dw target offset, dw
; base offset, dw length, then dw the base's id, dw L. Since RR_ABI 135
; (7.6) a delta is a member of its machine's KIT, expanded into its slot,
; and its BASE - its slot's build that is no delta - a member of THE
; EVERYTHING PART, expanded into THE MODULE BLOCK's bottom when section A is
; read and added (rr_gread). The runs never cover the base's header or
; context block, which the spine writes. The slot then holds the module byte
; for byte: nothing at draw time knows.

; rr_into - SI -> a directory row, ES = a segment, DX = its bytes: the row's
; part read there (op_into), counted (RRI_CREAD). CF=1 AX = an OPI_E_*
rr_into:
    inc word [rr_info + RRI_CREAD]
    mov al, [si + 2]
    call op_row
    mov di, op_name
    mov al, [op_table + OP_T_FMT]
    jmp op_into

; rr_dapply - ES = the slot, CX = the delta part's bytes at ES:0, the base at
; [rr_dbs]: every run's base bytes added, a word a step. CX = the module's
; bytes out. Clobbers AX, BX, DX, SI, DI, BP
rr_dapply:
    push ds
    mov bx, cx
    mov dx, [es:bx - 2]         ; DX = L, the module's length
    lea bp, [bx - 4]            ; BP = the runs' end (a number: no [bp] here)
    mov bx, dx                  ; BX -> the first run
    mov ds, [rr_dbs]            ; DS:SI the base, ES:DI the module
    cld
.r:
    cmp bx, bp
    jae .x
    mov di, [es:bx]
    mov si, [es:bx + 2]
    mov cx, [es:bx + 4]
    add bx, 6
    shr cx, 1
    jnc .w
    lodsb                       ; (an odd run: its first byte alone)
    add [es:di], al
    inc di
.w:
    jcxz .r
.l:
    lodsw                       ; mod 256 a byte: no carry between them
    add al, [es:di]
    add ah, [es:di + 1]
    stosw
    loop .l
    jmp short .r
.x:
    pop ds
    mov cx, dx
    ret

; rr_cevid - AL = a module id: a KEEP module's RESIDENT image forgotten (the
; host's RRMB_EVICT: a test's way to a miss - its next load reads it again).
; CF=1 AL = RRE_NOMOD: no such module resident, or a PIN one. Clobbers AX,
; BX, SI
rr_cevid:
    cmp al, RRM_CK              ; THE COMPOSER'S HOME (13.2.1): forgotten
    jne .m
    push es
    mov es, [rr_ckds]
    mov word [es:0], 0
    pop es
    jmp short .ev
.m:
    call rr_mfind
    jc .no
    test byte [si + 3], RRMC_GRP
    jz .no
    mov bl, [si + 1]
    xor bh, bh
    cmp [rr_sres + bx], al
    jne .no
    mov byte [rr_sres + bx], 0
.ev:
    inc word [rr_info + RRI_CEVICT]
    clc
    ret
.no:
    mov al, RRE_NOMOD
    stc
    ret

; rr_unload_all / rr_munload - AL = a slot: its occupant's EXIT, and the slot
; marked empty. Nothing happens to an empty slot. Clobbers everything but DS.
rr_unload_all:
    mov al, RR_NSLOT - 1
.l:
    push ax
    call rr_munload
    pop ax
    dec al
    jns .l
    ret
rr_munload:
    mov bl, al
    xor bh, bh
    push bx
    shl bx, 1
    cmp byte [rr_slnv + bx + 1], 0
    pop bx
    je .x
    push bx
    mov bh, RRV_EXIT
    call rr_mcall
    pop bx
    shl bx, 1
    mov word [rr_slnv + bx], 0
    jmp rr_dbgsync              ; (near: rr_bindall grew, RRC_LNAV)
.x:
    ret

; rr_blink - one LINK (RRC_LNAV, RRC_LSTN): module AL's verb 6 word (its
; exports' jump table) and slot BL's CODE and DATA segments wherever slot BL
; holds AL's image - its HEADER's id, loaded or not (SCR calls NAV in a
; Skirmish's scan, FLT calls STN before the first hold) - 0:0:0 else; written
; at DI, DI advanced past it. Not rr_sres: RRMB_EVICT forgets an image it
; leaves whole, and a later bind must not zero a caller's link to it - only
; the door overwrites a slot of THE IMAGE, all unloaded (REGULUS-SPEC 3 rule
; 2). BH = 0. Clobbers AX BX CX DX ES
rr_blink:
    shl bx, 1
    mov es, [rr_segd + bx]
    xor cx, cx
    xor dx, dx
    cmp [es:RRH_ID], al
    mov ax, cx                  ; (keeps the flags)
    jne .w
    mov cx, es
    mov dx, [rr_segc + bx]
    mov ax, [es:RRH_VERBS + RRV_NAV_XJT * 2]    ; (RRV_STN_XJT: verb 6 too)
.w:
    mov [di], ax
    mov [di + 2], dx
    mov [di + 4], cx
    add di, 6
    ret

; rr_bindall - write every loaded module's ds_cell and context block from the
; words we hold now. Called after a load, after the mode set, and first thing
; in the bracket: "whenever a segment could have changed" (overall plan 4.4).
; Then rr_dbgsync - the debug block's copy of the same. Keeps DS.
rr_bindall:
    mov di, rr_links            ; THE LINKS (RRC_LNAV, 17.21.1; RRC_LSTN,
    mov bx, RRS_M2              ; 12.7.13.1): NAV's, then STN's
    mov al, RRM_NAV
    call rr_blink
    mov bl, RRS_M4
    mov al, RRM_STN
    call rr_blink
    mov ax, [rr_segd + RRS_W1 * 2]  ; RRC_LFLT (3.2): FLT's data segment
    mov es, ax                  ; where W1 holds FLT's image (its header, as
    cmp byte [es:RRH_ID], RRM_FLT   ; rr_blink)
    je .f
    xor ax, ax
.f:
    mov [di], ax
    inc di
    inc di
    mov bx, RRS_M3              ; RRC_LSCR (28.14): SCR's, THE PRICE ENGINE
    mov al, RRM_SCR
    call rr_blink
    push ds
    pop es
    xor bx, bx
    cld
.s:
    cmp byte [rr_slnv + bx + 1], 0
    je .n
    mov es, [rr_segd + bx]
    mov ax, es
    mov [es:RRH_DS], ax
    mov di, [rr_slctx + bx]
    mov si, rr_segd + RR_NSLOT * 2
    mov cx, RR_NSEG
    rep movsw                   ; RRC_STATE.. RRC_MODELS
    mov ax, rr_svc
    stosw                       ; RRC_SVC
    mov ax, [rr_scs]
    stosw
    mov ax, [rr_sds]
    stosw                       ; RRC_SDS
    mov si, rr_geom
    mov cx, RRG_SIZE / 2
    rep movsw                   ; RRC_GEOM
    mov si, rr_links            ; RRC_LNAV, RRC_LSTN, RRC_LFLT, RRC_LSCR:
    mov cx, 10                  ; the links
    rep movsw
.n:
    inc bx
    inc bx
    cmp bx, RR_NSLOT * 2
    jb .s
    call rr_wakeptr
rr_dbgsync:
    push ds
    pop es
    cld
    mov ax, [rr_sds]
    mov [rr_dbg + RRDB_SPINE], ax
    mov si, rr_segd + RR_NSLOT * 2
    mov di, rr_dbg + RRDB_SEGS
    mov cx, RR_NSEG
    rep movsw
    xor bx, bx
    xor si, si
.l:
    mov ax, [rr_segd + bx]
    mov dl, [rr_slnv + bx + 1]
    or dl, dl
    jnz .o
    xor ax, ax
.o:
    mov [rr_dbg + RRDB_SLOTSEG + bx], ax
    mov [rr_dbg + RRDB_SLOTID + si], dl
    inc si
    inc bx
    inc bx
    cmp si, RR_NSLOT
    jb .l
    mov al, [rr_dbg + RRDB_FLAGS]
    and al, ~RRDF_DBG & 0xFF
    cmp byte [rr_slnv + RRS_X1 * 2 + 1], 0
    je .nd
    or al, RRDF_DBG
.nd:
    mov [rr_dbg + RRDB_FLAGS], al
    ret

; -----------------------------------------------------------------------------
; rr_mcall - BL = a slot, BH = a verb: far-call it in the slot's occupant,
; DS = the module's data for the call. AX, CX, DX, SI and DI go in as the verb
; takes them; out its AX and flags. BX, BP and ES are not passed and every
; register but DS is the verb's to clobber. CF=1, AX = RRE_NOVERB when the
; slot is empty or has no such verb - so calling into an empty slot is cheap
; and legal, which is what lets the loop run a mode whose module is absent.
;
; Built as push/push/RETF, apps/wirearena's wa_rcall: the verb's offset is
; read through the MODULE's DS and nothing at all through CS, which is what a
; code selector under kern_mega needs.
; -----------------------------------------------------------------------------
rr_mcall:
    ; STKBALANCE-OK: a far CALL built by hand - the return (CS:rr_mret) and
    ; the target are pushed and RETF enters the module, whose own RETF comes
    ; back to rr_mret, which pops the DS pushed before them
%if RR_WATCH
    mov [rr_dbg + RRDB_WBC], bx ; (the watchdog's breadcrumb, 19.10.10)
%endif
    push ds
    push cs
    mov bp, rr_mret             ; (an offset: no word of memory read for it)
    push bp
    mov bp, ax                  ; (the verb's AX)
    mov al, bh
    cbw
    xor bh, bh
    shl bx, 1
    cmp al, [rr_slnv + bx]      ; an empty slot has no verbs
    jae .no
    inc byte [rr_cross]
    push word [rr_segc + bx]
    mov ds, [rr_segd + bx]
    shl ax, 1
    xchg ax, bx
    push word [RRH_VERBS + bx]  ; (the module's DS: its own verb table)
    mov ax, bp
    cld                         ; a verb is entered with DF = 0
    retf
.no:
    add sp, 4
    pop ds
%if RR_WATCH
    or byte [rr_dbg + RRDB_WBC], 80h ; (returned)
%endif
    mov ax, RRE_NOVERB
    stc
    ret
rr_mret:
    ; STKBALANCE-OK: the far return of rr_mcall's verb lands here, one push
    ; deep, and this pops it
    pop ds
%if RR_WATCH
    pushf                       ; (the verb's CF kept)
    or byte [rr_dbg + RRDB_WBC], 80h ; (returned: the breadcrumb, 19.10.10)
    popf
%endif
    cld
    ret

; =============================================================================
; rr_svc - THE SERVICE ENTRY (far; a module's RR_SVC). AH = an RRSV_*, the
; word above the return address = our own data segment, which RETF 2 drops.
; Keeps every register but AX and the flags. [bp-n] below is the CALLER's:
;   [bp-2] DS  [bp-4] ES  [bp-6] DI  [bp-8] SI  [bp-10] DX  [bp-12] CX
;   [bp-14] BX
; =============================================================================
rr_svc:
    push bp
    mov bp, sp
    push ds
    mov ds, [bp + 6]
%if RR_WATCH
    mov [rr_dbg + RRDB_WSV], ah ; (the watchdog's breadcrumb, 19.10.10)
%endif
    push es
    push di
    push si
    push dx
    push cx
    push bx
    cld
    cmp ah, RRSV_COUNT
    cmc
    jc .out
    mov bl, ah
    xor bh, bh
    shl bx, 1
    call [rr_svtab + bx]
.out:
%if RR_WATCH
    pushf                       ; (the service's flags kept)
    or byte [rr_dbg + RRDB_WSV], 80h ; (returned)
    popf
%endif
    pop bx
    pop cx
    pop dx
    pop si
    pop di
    pop es
    pop ds
    pop bp
    retf 2

rr_svtab:
    dw rr_sv_fread, rr_sv_fwrite, rr_sv_modreq, rr_sv_modereq, rr_sv_tone
    dw rr_sv_rand, rr_sv_trace, rr_sv_panic, rr_sv_quit, rr_sv_glyphs
    dw rr_sv_sndinfo, rr_sv_fmclaim, rr_fmoff, rr_sv_oplw, rr_sv_sndwake
    dw rr_sv_key, rr_sv_setinp, rr_sv_info, rr_sv_page, rr_sv_segat
    dw rr_sv_sndpoll, rr_sv_optset, rr_sv_latch, rr_sv_sndcue, rr_sv_run
    dw rr_sv_topic, rr_sv_tentry, rr_sv_pause, rr_sv_flush, rr_sv_unlzb
    dw rr_sv_runram, rr_sv_encrd
%if ($ - rr_svtab) != RRSV_COUNT * 2
 %error "rr_svtab has one entry per RRSV_*"
%endif

rr_sv_optset:                   ; BL = an option, AL = its value (5.3)
    mov bx, [bp - 14]           ; (the caller's BX)
    call rr_optset
    jc .x
    mov word [rr_opt + RRO_DIRTY], 1    ; (DIRTY, and DEFS cleared: a choice)
.x:
    ret
; rr_optset - BX = an option, AL = its value: into the record, RRO_GEN
; bumped, and ONE request queued for the frame's end (rr_optgo) however many
; options a frame sets. The request has a place of its own past the queue's
; RR_NREQ (rr_optq: at most one is ever pending), so it is never dropped.
; CF=1: no such option. Keeps every register but BX
rr_optset:
    cmp bx, RRO_NOPT
    cmc
    jc .x
    mov [rr_opt + bx], al
    inc byte [rr_opt + RRO_GEN]
    cmp byte [rr_optq], 0
    jne .x                      ; (CF = 0)
    inc byte [rr_optq]
    mov bl, [rr_nreq]
    xor bh, bh
    shl bx, 1
    mov word [rr_req + bx], 4 << 8
    inc byte [rr_nreq]
    clc
.x:
    ret

; -----------------------------------------------------------------------------
; THE OPTIONS FILE (REGULUS-SPEC 5.3): SYSTEM\APPDATA\REGULUS.CFG on the
; instance's own volume (SPEC.md 19.9, apps/os88data.inc - Clear Skies' shape,
; apps/skies/csset.inc): 'RRO', 3 and the RRO_NOPT option bytes. Read once in
; the entry proc; written after the bracket returns when RRSV_OPTSET changed
; one, never inside it (a real-mode bracket on kern_mega has no file write).
; A file of another size or magic leaves the defaults standing; a value out
; of range is clamped to 1. UI task only.
; -----------------------------------------------------------------------------
RR_OFSZ     equ 4 + RRO_NOPT
rr_oload:
    push ds
    pop es
    mov si, rr_ofile
    mov bx, rr_obuf
    mov cx, RR_OFSZ
    xor dx, dx
    call od_read
    jc .x
    or dx, dx
    jnz .x
    cmp ax, RR_OFSZ
    jne .x
    mov si, rr_obuf
    mov di, rr_omagic
    mov cx, 4
    repe cmpsb
    jne .x
    mov di, rr_opt
%ifdef RR_DEBUG
    mov cx, RRO_NOPT
%else
%if RRO_DEBUG != RRO_NOPT - 1
 %error "RRO_DEBUG must be the last option byte: a release package reads one fewer"
%endif
.nodbg:                         ; a RELEASE package has no debug mode, so it
    mov cx, RRO_NOPT - 1        ; does not READ the byte: a REGULUS.CFG a debug
%endif                          ; package wrote with it set loads as off and,
.c:                             ; nothing else setting it, is never saved set
    lodsb                       ; (19.12)
    cmp di, rr_opt + RRO_SLOT   ; the slot less one, 0..8 (19.7)...
    jne .one
    cmp al, RRSS_N - 1
    jbe .s
    xor al, al
    jmp short .s
.one:
    cmp al, 1                   ; ...the rest 0 or 1
    jbe .s
    mov al, 1
.s:
    stosb
    loop .c
    mov byte [rr_opt + RRO_DEFS], 0
.x:
    ret
rr_osave:
    cmp byte [rr_opt + RRO_DIRTY], 0
    je .x
    mov byte [rr_opt + RRO_DIRTY], 0
    push ds
    pop es
    mov si, rr_omagic
    mov di, rr_obuf
    movsw
    movsw
    mov si, rr_opt
    mov cx, RRO_NOPT / 2
    rep movsw
    mov si, rr_ofile
    mov bx, rr_obuf
    mov cx, RR_OFSZ
    mov di, rr_oip
    call od_write
.x:
    ret

; -----------------------------------------------------------------------------
; THE SAVE SLOTS (REGULUS-SPEC 19.7, 19.7.4): ONE FILE A SLOT,
; SYSTEM\APPDATA\REGULUSn.SAV, 1,024 bytes - the slot record - and no file for
; an empty slot. The spine holds ONE record (rr_srec: CUR's) and the
; directory at RR_RUN_OFF (each slot's RRSW_*). The entry proc LISTS the
; folder once (which slots have a file) and reads the selected slot's file;
; any other is read ON DEMAND (RRRQ_LOAD: SHL's title at a rest), whole, and
; FENCED (the file is hostile: SPEC.md 19; tools/rrship.py load_slot is the
; reference). Nothing is read inside a run. A save writes CUR's file whole
; (od_write_at: in place after the session's first full write); D deletes
; the file. In a real-mode bracket on kern_mega the writes and deletes are
; kept for the exit and a read is the RETURN DOOR (rr_rflush, rr_sdload).
; What a run's numbers MEAN (the award) is SHL's: END, NEW and ABANDON hand
; the spine the slot's META.
; -----------------------------------------------------------------------------
rr_rload:                       ; UI task, DS = ours: the listing, then the
    call od_enter               ; selected slot's file (19.7.4)
    jc .x                       ; (no SYSTEM\APPDATA: RRRW_NONE, nine EMPTY)
    mov byte [rr_sdir + RRSAV_WHY], RRRW_OK
    xor cx, cx
.n:
    push ds
    pop es
    mov di, od_find
    xor al, al                  ; (the size a reader gets)
    call OSAPI_FILE_FIND_SEQ    ; CX = the next position
    jc .end
    cmp word [od_find + 14], OSAPI_FT_DIR
    jae .n                      ; (files only)
    push cx
    push ds
    pop es
    mov si, od_find             ; 'REGULUS', a digit 1-9, '.SAV'
    mov di, rr_rfile
    mov cx, RR_SDIG
    repe cmpsb
    jne .no
    lodsb
    sub al, '1'
    cmp al, RRSS_N - 1
    ja .no
    inc di
    mov cl, 5
    repe cmpsb
    jne .no
    cbw
    xchg bx, ax                 ; BX = the slot less one
    mov al, RRSW_BAD            ; a file not 1,024 bytes: refused unread
    cmp word [od_find + 18], RRRS_SIZE
    jne .set
    cmp word [od_find + 20], 0
    jne .set
    mov al, RRSW_FILE
    cmp byte [rr_sfirst], 0     ; (the listing's first slot file)
    jne .set
    inc bx
    mov [rr_sfirst], bl
    dec bx
.set:
    mov [rr_sdir + RRSAV_SW + bx], al
.no:
    pop cx
    jmp short .n
.end:
    call od_back
    mov bl, [rr_opt + RRO_SLOT] ; THE SELECTION: REGULUS.CFG's slot when it
    xor bh, bh                  ; has a file, else the listing's first
    cmp byte [rr_sdir + RRSAV_SW + bx], RRSW_FILE
    je rr_sload
    mov al, [rr_sfirst]
    dec al
    js .x
    mov [rr_opt + RRO_SLOT], al
    jmp short rr_sload
.x:
    ret

; rr_sload - RRRQ_LOAD: the SELECTED slot's file read whole into rr_srec and
; fenced, when its RRSW_* is FILE or ERR. CF=0 AX 0 nothing read, AX 1 read
; (OK, BAD, or EMPTY: gone since the listing); CF=1 AX FERR_* the read
; failed (ERR: the file kept, read again on Enter). Clobbers all but DS BP
rr_sload:
    mov cl, [rr_opt + RRO_SLOT]
    inc cx
    call rr_sptr                ; SI = rr_srec, BX = the slot less one
    cmp byte [rr_sdir + RRSAV_SW + bx], RRSW_FILE
    jb .z                       ; (FILE, or ERR: a read that failed)
    call rr_scur                ; rr_srec is nobody's now
    call rr_sname               ; SI -> its file's name
    push ds
    pop es
    mov bx, rr_srec
    mov cx, RRRS_SIZE
    xor dx, dx
    call od_read                ; DX:AX = bytes; CF=1 AX = FERR_*
    jc .f
    or dx, dx
    jnz .bad
    cmp ax, RRRS_SIZE
    jne .bad
    mov cl, [rr_sslot]
    call rr_sfence              ; OK (CUR) or BAD (zeroed)
.one:
    mov ax, 1
    clc
    ret
.z:
    xor ax, ax                  ; (CF=0)
    ret
.f:
    mov dl, RRSW_EMPTY          ; gone since the listing: EMPTY
    cmp ax, FERR_NOENT
    je .sw
    cmp ax, FERR_BIG
    je .bad
    push ax
    mov dl, RRSW_ERR            ; a disk error: the file is still there -
    call .sw                    ; SAVE NOT READ, read again on Enter and
    pop ax                      ; never written over (19.7.4)
    stc
    ret
.bad:
    mov dl, RRSW_BAD
.sw:
    call rr_szero
    mov bl, [rr_sslot]
    xor bh, bh
    mov [rr_sdir + RRSAV_SW - 1 + bx], dl
    jmp short .one

; rr_sptr - CL = a slot (1..9) -> SI = rr_srec, BX = the slot less one,
; rr_sslot = CL. Keeps the rest
rr_sptr:
    mov [rr_sslot], cl
    mov bl, cl
    dec bx
    xor bh, bh
    mov si, rr_srec
    ret

; rr_sname - [rr_sslot]'s file name: SI -> 'REGULUSn.SAV'. Keeps the rest
rr_sname:
    push ax
    mov al, [rr_sslot]
    add al, '0'
    mov [rr_rfile + RR_SDIG], al
    pop ax
    mov si, rr_rfile
    ret

; rr_scur - CUR given up: its slot, when OK, is a FILE again (19.7.4).
; Keeps all but flags
rr_scur:
    push bx
    mov bl, [rr_sdir + RRSAV_CUR]
    xor bh, bh
    mov byte [rr_sdir + RRSAV_CUR], bh
    dec bx
    js .x
    cmp byte [rr_sdir + RRSAV_SW + bx], RRSW_OK
    jne .x
    mov byte [rr_sdir + RRSAV_SW + bx], RRSW_FILE
.x:
    pop bx
    ret

; rr_szero - rr_srec zeroed. Keeps all but flags
rr_szero:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    mov di, rr_srec
    mov cx, RRRS_SIZE / 2
    xor ax, ax
    rep stosw
    pop es
    pop di
    pop cx
    pop ax
    ret

; rr_sfence - CL = the slot rr_srec was read for: fenced - OK and CUR, or
; BAD and zeroed (an all-zero file is BAD: a slot with no pilot has no file).
; Clobbers AX BX DX SI DI ES; keeps CX
rr_sfence:
    push cx
    call rr_sptr
    call rr_scheck
    mov al, RRSW_OK
    jnc .set
    call rr_szero
    mov al, RRSW_BAD
.set:
    mov [rr_sdir + RRSAV_SW + bx], al
    cmp al, RRSW_OK
    jne .x
    mov al, [rr_sslot]          ; (rr_scheck clobbered CL)
    mov [rr_sdir + RRSAV_CUR], al
.x:
    pop cx
    ret

; rr_scheck - SI -> a slot record: CF=0 when the fence keeps
; it (rrship.load_slot and run_ok, rule for rule; the tables are rrship's,
; generated: rrshipf.inc). Keeps BX SI; clobbers AX CX DX DI
rr_scheck:
    push bx
    cmp word [si + RRRS_MAGIC], 'RR'
    jne .no
    cmp word [si + RRRS_MAGIC + 2], 'SL'
    jne .no
    cmp byte [si + RRRS_VER], RRRS_V
    jne .no
    cmp word [si + RRRS_BYTES], RRRS_SIZE
    jne .no
    mov al, [si + RRRS_STATE]
    dec ax
    cmp al, RRS_ADRIFT - 1
    ja .no                      ; (a state 1..7)
    call rr_ssum
    cmp ax, [si + RRRS_SUM]
    jne .no
    test byte [si + RRRS_META + RRMS_UNLOCKED], 1
    jz .no                      ; (WREN, always)
    cmp byte [si + RRRS_META + RRMS_LCLASS], RRSHP_CLASSMAX
    jae .no
    cmp byte [si + RRRS_META + RRMS_LBG], 16
    jae .no
    lea di, [si + RRRS_RUN]
    cmp byte [si + RRRS_STATE], RRS_FRESH
    jne .run
    mov cx, RRRN_NODES / 2      ; FRESH: no run, its part all zero
.fz:
    cmp word [di], 0
    jne .no
    inc di
    inc di
    loop .fz
    jmp .ok
.run:
    cmp word [di + RRRN_MAGIC], 'RN'
    jne .no
    cmp word [di + RRRN_VER], RG_GALVER_S | (RG_GENVER_S << 8)
                                ; (rrgal.py's GALVER, GENVER: rrgalv.inc)
    jne .no
    cmp byte [di + RRRN_NODE], 32
    jae .no
    mov al, [di + RRRN_FROM]
    cmp al, 0FFh
    je .fr
    cmp al, 32
    jae .no
.fr:
    mov al, [di + RRRN_FLAGS]
    and al, RRRNF_ALIVE         ; ALIVE exactly when LIVE
    cmp byte [si + RRRS_STATE], RRS_LIVE
    je .lv
    xor al, RRRNF_ALIVE
.lv:
    cmp al, RRRNF_ALIVE
    jne .no
    cmp byte [di + RRRN_SHIP + RRSH_SET], 1  ; THE SHIP: written, a class
    jne .no
    mov cl, [di + RRRN_SHIP + RRSH_CLASS]
    cmp cl, RRSHP_CLASSES
    jae .no
    test byte [di + RRRN_FLAGS], RRRNF_DEBUG
    jnz .ul                     ; (debug mode flies a locked class)
    mov ax, [si + RRRS_META + RRMS_UNLOCKED]
    shr ax, cl
    test al, 1
    jz .no
.ul:
    cmp byte [di + RRRN_SHIP + RRSH_ROUTE], RRSHP_ROUTES
    jae .no
    cmp byte [di + RRRN_SHIP + RRSH_BRK], RRSHP_BRKS
    ja .no
    xor bx, bx                  ; THE FITS (RR_ABI 53, rrship.mount_ok and
.m:                             ; util_ok): mount k's WEAPON and utility
    mov al, [di + RRRN_SHIP + RRSH_PARTS + bx]  ; slot k's UTILITY - 0 the
    mov dx, rrshp_fwfit         ; stock, 0FFh empty, else a row whose fit
    mov ah, RRSHP_NWPN          ; mask has the bit class x 2 + k
    call .fit
    jc .no
    mov al, [di + RRRN_SHIP + RRSH_UTIL + bx]
    mov dx, rrshp_fufit
    mov ah, RRSHP_NUTIL
    push bx                     ; (15.10.3) SPARE HARDPOINT: the second
    test byte [di + RRRN_PERKS + RRPB_SPARE], RRPM_SPARE  ; slot takes
    jz .u1                      ; what the first takes (rrship.util_ok's
    xor bx, bx                  ; spare)
.u1:
    call .fit
    pop bx
    jc .no
    inc bx
    cmp bl, 2
    jb .m
.p:                             ; each PART in its own slot (2..5)
    mov al, [di + RRRN_SHIP + RRSH_PARTS + bx]
    or al, al
    jz .pn
    cmp al, RRSHP_PARTS
    jae .no
    mov ah, bl
    mov bl, al
    mov al, [rrshp_fpslot + bx]
    mov bl, ah
    cmp al, ah
    jne .no
.pn:
    inc bx
    cmp bl, RRSHP_SLOTS
    jb .p
    mov bl, cl                  ; the breached cells inside the mask, and
    shl bx, 1                   ; the cells usable: the mask less them
    shl bx, 1
    mov ax, [di + RRRN_SHIP + RRSH_HDMG]
    mov dx, [di + RRRN_SHIP + RRSH_HDMG + 2]
    mov cx, ax
    and cx, [rrshp_fmask + bx]
    cmp cx, ax
    jne .no
    mov cx, dx
    and cx, [rrshp_fmask + bx + 2]
    cmp cx, dx
    jne .no
    not ax
    not dx
    and ax, [rrshp_fmask + bx]
    and dx, [rrshp_fmask + bx + 2]
    mov [rr_fu], ax
    mov [rr_fu + 2], dx
    mov ax, [di + RRRN_CREDITS + 2]     ; credits at most 9,999,999
    cmp ax, RRSHP_CRMAX >> 16
    ja .no
    jb .cr
    cmp word [di + RRRN_CREDITS], RRSHP_CRMAX & 0FFFFh
    ja .no
.cr:
    cmp byte [di + RRRN_BG], RRSHP_BGS
    jae .no
    cmp byte [di + RRRN_INTRO], RRSHP_INTROMAX
    ja .no
    mov [rr_hsi], si            ; THE HOLD: every cell an item known, its
    lea si, [di + RRRN_HOLD]    ; count 1..its stack, in a usable cell; an
    mov cx, 32                  ; empty cell's count 0
    xor bh, bh
.h:
    lodsw                       ; AL the item, AH the count
    shr word [rr_fu + 2], 1
    rcr word [rr_fu], 1
    sbb dl, dl                  ; DL = 0FFh: this cell is usable
    or al, al
    jnz .it
    or ah, ah
    jnz .nos
    jmp short .hn
.it:
    or dl, dl
    jz .nos
    cmp al, RRSHP_ITEMS
    jb .bare
    cmp ah, 1                   ; past the table, ONE: a MISSION CRATE
    jne .nos                    ; (24.12; 19.7.2, 2026-12-13: CRATE's stack,
    cmp al, RRSHP_IMSN          ; its log slot not asked), or AN UPGRADED
    jb .nos                     ; INSTANCE (19.18.5) whose ARMOURY entry
    cmp al, RRSHP_IMSN + RRSHP_MSNN ; names a weapon a mount takes, or a
    jb .hn                      ; part; the one item between them refused
    je .nos
%if RRSHP_IMSN + RRSHP_MSNN + 1 != RRSHP_IARM
%error "rr_scheck: the je refuses ONE item between the crates and the armoury"
%endif
    cmp al, RRSHP_IARM + RRSHP_ARMN
    jae .nos
    push si
    sub al, RRSHP_IARM
    mov bl, RRARM_SIZE
    mul bl
    mov si, ax
    add si, di
    mov al, [si + RRRN_ARMOURY]
    xor ah, ah
    test al, RRSHP_ARMPART
    jz .aw
    and al, 7Fh
    jz .anos
    cmp al, RRSHP_PARTS
    jb .aok
    jmp short .anos
.aw:
    cmp al, RRSHP_NWPN
    jae .anos
    shl ax, 1
    mov si, ax
    cmp word [rrshp_fwfit + si], 0
    jne .aok
.anos:
    pop si
    xor bh, bh
    jmp short .nos
.aok:
    pop si
    xor bh, bh
    jmp short .hn
.bare:
    or ah, ah
    jz .nos
    mov bl, al
    cmp ah, [rrshp_fstack + bx]
    ja .nos
.hn:
    loop .h
    mov si, [rr_hsi]
.ok:
    pop bx
    clc
    ret
.nos:
    mov si, [rr_hsi]
.no:
    pop bx
    stc
    ret
.fit:                           ; AL an id, AH the table's rows, DX the
    or al, al                   ; table, BL k, CL the class -> CF = 1
    jz .fok                     ; refused. Clobbers AX DX
    cmp al, 0FFh
    je .fok
    cmp al, ah
    jae .fno
    push bx
    push cx
    xor ah, ah
    shl ax, 1
    add ax, dx
    shl cl, 1
    add cl, bl                  ; the bit: class x 2 + k
    xchg bx, ax
    mov dx, [bx]
    shr dx, cl
    pop cx
    pop bx
    test dl, 1
    jz .fno
.fok:
    clc
    ret
.fno:
    stc
    ret

; rr_ssum - SI -> a slot record: AX = RRRS_SUM over its 255 words before it,
; s = rol(s, 1) + w from 0 (18.22's rule). Keeps SI; clobbers CX DX
rr_ssum:
    push si
    mov cx, RRRS_SUM / 2
    xor dx, dx
.l:
    lodsw
    rol dx, 1
    add dx, ax
    loop .l
    xchg ax, dx
    pop si
    ret

; RRSV_RUN (19.7, 19.7.4) - AL = an RRRQ_*, on the SELECTED slot (RRO_SLOT):
; SAVE, END / NEW / ABANDON (the caller's ES:DI -> the slot's META, 64
; bytes), CONT, SEL (the caller's DL = a slot, 1..9), DEL, LOAD, META
rr_sv_run:
    mov cl, [rr_opt + RRO_SLOT]
    inc cx                      ; CL = the slot, 1..9 (rr_oload's clamp)
    mov [rr_sslot], cl
    cmp al, RRRQ_SEL
    je .sel
    cmp al, RRRQ_DEL
    je .del
    cmp al, RRRQ_CONT
    je .cont
    cmp al, RRRQ_META
    je .meta
    cmp al, RRRQ_LOAD
    je .load
    cmp al, RRRQ_ABANDON
    ja .bad
    mov [rr_sop], al
    call rr_sptr                ; SI = rr_srec, BX = the slot less one
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_STATE) * 2]
    cmp word [es:RRST_RUN + RRRN_MAGIC], 'RN'
    jne .bad                    ; (not a run's block: nothing to save)
    push ds
    pop es
    cmp byte [rr_sdir + RRSAV_SW + bx], RRSW_OK
    je .k
    call rr_scur                ; no record the fence kept: rr_srec is this
    call rr_szero               ; slot's, from zero, and (a SAVE's) META a
    mov ax, 1                   ; new pilot's
    mov [si + RRRS_META + RRMS_UNLOCKED], ax
    mov [si + RRRS_META + RRMS_BGUNL], ax
    mov [si + RRRS_META + RRMS_PERKS], al   ; (one perk slot: 15.10)
.k:
    cmp byte [rr_sop], RRRQ_SAVE
    je .pack
    lea di, [si + RRRS_META]    ; END, NEW, ABANDON: the META SHL worked out
    push si
    mov si, [bp - 6]            ; (the caller's DI and ES)
    mov cx, RRMS_SIZE / 2
    push ds
    mov ds, [bp - 4]
    rep movsw
    pop ds
    pop si
.pack:                          ; the block's saved part...
    mov ax, [si + RRRS_RUN + RRRN_GAL]
    mov [rr_fu], ax             ; (the record's galaxy head: ABANDON keeps it,
    mov ax, [si + RRRS_RUN + RRRN_GAL + 2]  ; CONT having zeroed STATE's)
    mov [rr_fu + 2], ax
    mov ax, [rr_segd + (RR_ROW_SEG + RRSEG_STATE) * 2]
    lea di, [si + RRRS_RUN]
    push si
    push ds
    mov ds, ax                  ; DS = STATE, ES = ours
    mov si, RRST_RUN
    mov cx, RRRN_NODES / 2
    rep movsw
    pop ds
    pop si
    cmp byte [rr_sop], RRRQ_ABANDON
    jne .nm                     ; ABANDON keeps the record's node name and
    mov ax, [rr_fu]             ; galaxy head: rrship.run_end, the record's
    mov [si + RRRS_RUN + RRRN_GAL], ax  ; run with ALIVE cleared
    mov ax, [rr_fu + 2]
    mov [si + RRRS_RUN + RRRN_GAL + 2], ax
    jmp short .hd
.nm:
    mov ax, [rr_segd + (RR_ROW_SEG + RRSEG_STATE) * 2]
    lea di, [si + RRRS_NAME]    ; ...and its node's name
    push si
    push ds
    mov ds, ax
    mov bl, [RRST_RUN + RRRN_NODE]
    and bx, 31
    shl bx, 1
    shl bx, 1
    shl bx, 1
    lea si, [RRST_RUN + RRRN_NAMES + bx]
    movsw
    movsw
    movsw
    movsw
    pop ds
    pop si
.hd:
    mov word [si + RRRS_MAGIC], 'RR'
    mov word [si + RRRS_MAGIC + 2], 'SL'
    mov ah, [rr_sslot]
    mov al, RRRS_V
    mov [si + RRRS_VER], ax     ; (the version, then the slot: its file's)
    mov byte [si + RRRS_FLAGS], 0
    mov word [si + RRRS_BYTES], RRRS_SIZE
    mov al, RRS_ABANDONED
    cmp byte [rr_sop], RRRQ_ABANDON
    je .st
    mov ah, [si + RRRS_RUN + RRRN_FLAGS]
    mov al, RRS_LIVE            ; ALIVE: LIVE; REGULUS: WON; else KILLED
    test ah, RRRNF_ALIVE
    jnz .st
    mov al, RRS_WON
    test ah, RRRNF_REGULUS
    jnz .st
    mov al, RRS_STRANDED        ; (F1) no jump fuel: STRANDED
    test ah, RRRNF_STRANDED
    jnz .st
    mov al, RRS_ADRIFT          ; (F2) lost in subspace: ADRIFT
    test ah, RRRNF_ADRIFT
    jnz .st
    mov al, RRS_KILLED
.st:
    mov [si + RRRS_STATE], al
.sum:
    call rr_ssum
    mov [si + RRRS_SUM], ax
    mov bl, [rr_sslot]          ; THIS slot's record, CUR, kept
    xor bh, bh
    mov [rr_sdir + RRSAV_CUR], bl
    mov byte [rr_sdir + RRSAV_SW - 1 + bx], RRSW_OK
    jmp rr_swrite
.meta:                          ; (15.10) META: the caller's into the record
    call rr_sptr                ; the fence kept, its sum again; DL bit 0:
    mov al, [rr_sdir + RRSAV_SW + bx]   ; written, else memory only
    cmp al, RRSW_OK
    je .mk
    cmp al, RRSW_FILE           ; (FILE or ERR: a file not read - refused)
    jae .bad
    call rr_scur                ; EMPTY or BAD (NEW RUN's pages, 15.10.1:
    call rr_szero               ; XYZZY's CROWNS): a FRESH record of this
    mov word [si + RRRS_MAGIC], 'RR'    ; slot, from zero - a pilot and
    mov word [si + RRRS_MAGIC + 2], 'SL' ; no run - CUR, and OK
    mov ah, cl
    mov al, RRRS_V
    mov [si + RRRS_VER], ax     ; (the version, then the slot)
    mov byte [si + RRRS_STATE], RRS_FRESH
    mov word [si + RRRS_BYTES], RRRS_SIZE
    mov [rr_sdir + RRSAV_CUR], cl
    mov byte [rr_sdir + RRSAV_SW + bx], RRSW_OK
.mk:
    push ds
    pop es
    lea di, [si + RRRS_META]
    push si
    mov si, [bp - 6]            ; (the caller's DI and ES)
    mov cx, RRMS_SIZE / 2
    push ds
    mov ds, [bp - 4]
    rep movsw
    pop ds
    pop si
    test byte [bp - 10], 1
    jnz .sum
    call rr_ssum
    mov [si + RRRS_SUM], ax
    xor ax, ax
    clc
    ret
.del:                           ; DEL: its FILE deleted, its record with it
    call rr_sinrm
    jc .dk
    call rr_hush                ; (the voices off: a disk transfer, 14.2)
    call rr_sdel                ; (failed: the slot as it was - its file is
    jc .dx                      ; still there)
    mov cl, [rr_sslot]
    call .dz
    xor ax, ax                  ; (CF=0)
    ret
.dk:
    call .dz
    mov ax, 1                   ; a real-mode bracket: kept for its exit
    shl ax, cl
    or [rr_ddue], ax            ; (bit n: slot n)
    jmp ..@rr_defer
.dz:                            ; CL = the slot: EMPTY, and its record gone
    call rr_sptr
    cmp cl, [rr_sdir + RRSAV_CUR]
    jne .d1
    call rr_szero
    mov byte [rr_sdir + RRSAV_CUR], 0
    mov byte [rr_rdue], 0       ; (a kept write of it is moot)
.d1:
    mov byte [rr_sdir + RRSAV_SW + bx], RRSW_EMPTY
    mov byte [rr_rip + bx], 0   ; (a new file's first write is a full one)
.dx:
    ret
.sel:                           ; SEL: the caller's DL, remembered with the
    mov al, [bp - 10]           ; options (written when they are, 5.3)
    dec ax
    cmp al, RRSS_N - 1
    ja .bad
    mov [rr_opt + RRO_SLOT], al
    mov word [rr_opt + RRO_DIRTY], 1
    inc ax                      ; ONE record held: a kept write of another
    cmp al, [rr_sdir + RRSAV_CUR] ; slot is made first - the return door
    je .s0                      ; (19.7.4: never a replaced record's)
    cmp byte [rr_rdue], 0
    je .s0
    call rr_door
.s0:
    xor ax, ax
    ret
.load:                          ; LOAD: the selected slot's file, read now -
    call rr_sptr                ; or by the return door in a real-mode
    cmp byte [rr_sdir + RRSAV_SW + bx], RRSW_FILE ; bracket (rr_sdload)
    jb .l0                      ; (FILE or ERR)
    call rr_sinrm
    jc .ld
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    jmp rr_sload
.ld:
    mov byte [rr_sldue], 1
..@rr_doordef:                  ; (size pass) THE RETURN DOOR asked, and
    call rr_door                ; ..@rr_defer: RRSV_DEFER answered, CF=0
..@rr_defer:
    mov ax, RRSV_DEFER
    clc
    ret
.l0:
    xor ax, ax
    ret
.cont:                          ; a LIVE slot's run into STATE, its galaxy
    call rr_sptr                ; unmade (run_gal 0: NAV regenerates it)
    cmp byte [rr_sdir + RRSAV_SW + bx], RRSW_OK
    jne .bad
    cmp byte [si + RRRS_STATE], RRS_LIVE
    jne .bad
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_STATE) * 2]
    add si, RRRS_RUN
    mov di, RRST_RUN
    mov cx, RRRN_NODES / 2
    rep movsw
    xor ax, ax
    mov [es:RRST_RUN + RRRN_GAL], ax
    mov [es:RRST_RUN + RRRN_GAL + 2], ax
    mov ax, [es:RRST_RUN + RRRN_GSEED]
    clc
    ret
.bad:
    mov ax, FERR_NAME
    stc
    ret

; rr_door - THE RETURN DOOR after this frame (7.4): the save slots' kept
; work (rr_rflush, rr_sdload) made there. Keeps all but flags.
; rr_doorm - the same, counted in RRI_CMISS (size pass: three sites' words)
rr_doorm:
    inc word [rr_info + RRI_CMISS]
rr_door:
    mov byte [rr_redo], 1
    mov byte [rr_quit], 1
    ret

; rr_sinrm - CF=1: inside a REAL-MODE bracket on kern_mega - no file cell
; (19.7.4: a write or a delete kept for the exit, a read the return door).
; Keeps all
rr_sinrm:
    cmp byte [rr_dpm], 0
    je .no
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET
    jz .no
    test byte [rr_dbg + RRDB_FLAGS], RRDF_PM
    jnz .no
    stc
    ret
.no:
    clc
    ret

; rr_swrite - CUR's record (rr_srec) to its file, whole: od_write_at - in
; place after the session's first (full) write of that file - or kept for the
; exit in a real-mode bracket. CF=0 AX 0 or RRSV_DEFER, CF=1 AX = FERR_*
rr_swrite:
    call rr_sinrm
    jnc .now
    mov byte [rr_rdue], 1       ; kept: CUR's, at the bracket's exit
    mov al, [rr_sslot]
    call rr_sdbit
    not ax
    and [rr_ddue], ax           ; (a delete kept before it is moot)
    jmp ..@rr_defer
.now:
    call rr_hush                ; a disk transfer: the voices off first (14.2)
rr_rwrite:                      ; [rr_sslot]'s file from rr_srec
    call rr_sname
    push ds
    pop es
    mov bx, rr_srec
    mov cx, RRRS_SIZE
    xor ax, ax                  ; (the record IS the file)
    mov di, [rr_sslot]
    and di, 0FFh
    add di, rr_rip - 1          ; its own in-place stamp
    jmp od_write_at

; rr_sdel - [rr_sslot]'s file deleted (a file already gone is no error).
; CF=0 AX 0, CF=1 AX = FERR_* (FERR_NOENT: no SYSTEM\APPDATA)
rr_sdel:
    call rr_sname
    jmp od_delete

; rr_sdbit - AL = a slot -> AX = its bit in rr_ddue. Keeps the rest
rr_sdbit:
    push cx
    mov cl, al
    mov ax, 1
    shl ax, cl
    pop cx
    ret

; rr_rflush - after the bracket: the deletes and CUR's save a real-mode
; bracket kept (19.7.4), and a toast for what was saved
rr_rflush:
    xor dx, dx                  ; DX = the answer to say: none yet
    mov cx, RRSS_N
.d:
    mov al, cl
    call rr_sdbit
    test [rr_ddue], ax
    jz .dn
    mov [rr_sslot], cl
    push cx
    push dx
    call rr_sdel
    pop dx
    pop cx
    jnc .dn
    xchg dx, ax                 ; (a delete refused: said below)
.dn:
    loop .d
    mov [rr_ddue], cx           ; (CX = 0)
    cmp byte [rr_rdue], 0
    je .said
    mov byte [rr_rdue], 0
    mov al, [rr_sdir + RRSAV_CUR]
    mov [rr_sslot], al
    call rr_rwrite
    mov si, rr_t_rsav
    jnc .say
    xchg dx, ax
.said:
    or dx, dx
    jz .x
    mov si, rr_t_rbad
    cmp dx, FERR_NOENT          ; no SYSTEM\APPDATA there: said (19.9)
    jne .say
    mov si, rr_t_rnoap
.say:
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
.x:
    ret

; rr_sdload - at the return door, after rr_rflush: the read RRRQ_LOAD kept
rr_sdload:
    cmp byte [rr_sldue], 0
    je .x
    mov byte [rr_sldue], 0
    call rr_sload
.x:
    ret

rr_sv_sndpoll:                  ; the service point from a module's long loop
    push bp                     ; (RR_SNDPOLL; REGULUS-SPEC 14.2). Slot S is a
    call rr_sndpt               ; leaf - SND never polls - so this nests once
    pop bp
    clc
    ret
rr_sv_sndcue:                   ; AL = a cue (RRCUE_*; REGULUS-SPEC 14.3):
    cmp byte [rr_slnv + RRS_S * 2], 0   ; into slot S's control block, and
    je .x                       ; the sleep SERVICE asked for forgotten, so
    mov es, [rr_segd + RRS_S * 2]   ; the next service point calls it
    mov bx, [es:RRH_CTX]
    mov [es:bx + RRC_SIZE + RRSNC_CUE], al
    mov word [rr_ssleep], 0
.x:
    clc
    ret
rr_sv_page:                     ; AL = a display page (REGULUS-SPEC 8.3),
    push ax                     ; | RRP_NOW: no wait (SPEC.md 53.10.1)
    call OSAPI_FSX_PAGE
    pop ax
    jc .x
    test al, RRP_NOW
    jz .x                       ; (CF = 0: TEST's)
    cmp byte [rr_kind], VID_HERC ; a Hercules shows it at once; a CRTC at
    je .x                       ; the next retrace: RRSV_LATCH's to wait for
    call rr_clock
    mov [rr_lflip], ax
    mov [rr_lflip + 2], dx
    mov byte [rr_lpend], 1
    clc
.x:
    ret

; rr_sv_latch - the last RRP_NOW flip has LATCHED (REGULUS-SPEC 8.3): a CRTC
; takes a start address at the next vertical retrace, and until then the page
; left is still on the glass. Nothing tells us when that was, so the spine
; PREDICTS it: the retrace period (rr_vper, PIT counts, measured over
; RR_VMEAS retraces the first time it is asked) and one retrace's time
; (rr_vt) put the latch at the first retrace after the flip; if the clock is
; past it by RR_VMARGIN the page is ours, else FSXW_VSYNC - which returns as
; the retrace begins, the latch itself - and that retrace re-anchors rr_vt and
; refines the period over the whole span since the last. The prediction errs
; LATE (rr_vt is taken after the poll that saw the retrace), so it only ever
; waits when it need not, never the reverse; a span past RR_VSPAN x 64K
; counts (0.9 s) is not trusted and waits. A machine whose retrace is not a
; steady period (rr_vnone) waits every time - the flip's old cost
RR_VMEAS    equ 8               ; retraces the first measurement spans
RR_VMARGIN  equ 600             ; counts the prediction must be past (0.5 ms)
RR_VSPAN    equ 16              ; 64K counts the prediction may run from rr_vt
rr_sv_latch:
    cmp byte [rr_lpend], 0
    je .ok                      ; no flip pending
    mov byte [rr_lpend], 0
    cmp byte [rr_vnone], 0
    jne .wait
    mov cx, [rr_vper]
    or cx, cx
    jnz .pred
    jmp .meas                   ; no period yet
.pred:
    mov ax, [rr_lflip]          ; d = the flip less the anchor
    mov dx, [rr_lflip + 2]
    sub ax, [rr_vt]
    sbb dx, [rr_vt + 2]
    cmp dx, RR_VSPAN
    jae .wait                   ; too far: not trusted (and DIV's bound)
    div cx                      ; DX = d mod the period
    sub cx, dx                  ; CX = the flip to its retrace...
    add cx, RR_VMARGIN          ; ...and the margin
    call rr_clock               ; how long since the flip
    sub ax, [rr_lflip]
    sbb dx, [rr_lflip + 2]
    jnz .ok                     ; (64K counts and more: long past)
    cmp ax, cx
    jae .ok                     ; past it: latched
.wait:
    mov al, FSXW_VSYNC          ; not yet: the retrace that latches it
    call OSAPI_FSX_WAIT
    cmp byte [rr_vnone], 0
    jne .ok
    call rr_clock               ; THE ANCHOR, and the period refined over
    push ax                     ; the span since the last: k = the periods
    push dx                     ; in it, rounded, and span / k if that is
    sub ax, [rr_vt]             ; within 1/64 of the period we had
    sbb dx, [rr_vt + 2]
    cmp dx, RR_VSPAN
    jae .anc
    mov cx, [rr_vper]
    mov bx, ax                  ; (the span: DX:BX)
    mov si, dx
    mov di, cx
    shr di, 1
    add ax, di
    adc dx, 0
    div cx                      ; AX = k
    cmp ax, 2
    jb .anc
    xchg ax, cx                 ; CX = k
    mov ax, bx
    mov dx, si
    div cx                      ; AX = span / k
    mov dx, ax
    sub dx, [rr_vper]
    jns .ab
    neg dx
.ab:
    mov cl, 6
    mov bx, [rr_vper]
    shr bx, cl
    cmp dx, bx
    jae .anc
    mov [rr_vper], ax
.anc:
    pop dx
    pop ax
    mov [rr_vt], ax
    mov [rr_vt + 2], dx
.ok:
    clc
    ret
.meas:                          ; THE PERIOD: RR_VMEAS retraces, once a
    mov al, FSXW_VSYNC          ; bracket (a few tenths of a second)
    call OSAPI_FSX_WAIT
    call rr_clock
    push ax
    push dx
    mov al, FSXW_VSYNC
    mov cx, RR_VMEAS
.m:
    call OSAPI_FSX_WAIT         ; (AL = FSXW_VSYNC: every register kept)
    loop .m
    call rr_clock
    mov [rr_vt], ax
    mov [rr_vt + 2], dx
    pop cx
    pop bx
    sub ax, bx
    sbb dx, cx
    mov cx, RR_VMEAS
    cmp dx, cx
    jae .none
    div cx
    cmp ax, 8000                ; 6.7 .. 25 ms: a refresh. Anything else
    jb .none                    ; (a status port that never changes, which
    cmp ax, 30000               ; FSXW_VSYNC times out on) is no period
    ja .none
    mov [rr_vper], ax
    jmp short .ok
.none:
    mov byte [rr_vnone], 1
    jmp short .ok
rr_sv_segat:                    ; BX = a segment, CX = paragraphs -> AX: a
    mov dx, [bp - 14]           ; segment based there (REGULUS-SPEC 5.2) -
    mov ax, [bp - 12]           ; OSAPI_SEG's SEG_AT re-aiming our one window
rr_segat:                       ; (the spine's own: DX, AX; clobbers BX CX DX)
    mov cx, [rr_pwin]           ; under kern_mega's protected mode, where a
    mov bl, SEG_AT              ; sum names another descriptor. Refused - a
    call OSAPI_SEG              ; real-mode kernel, or a real-mode bracket's
    jc .sum                     ; twin - the sum is ours (SPEC.md 50.6.11)
    or dx, dx
    stc
    jz .x                       ; no LDT entry free
    mov [rr_pwin], dx
    xchg ax, dx
    clc
.x:
    ret
.sum:
    add ax, dx
    clc
    ret

rr_sv_name:                     ; the caller's DS:SI name -> ours (the file
    push ds                     ; cells read a name in the CALLER's segment,
    pop es                      ; and to the kernel the caller is the spine)
    mov di, rr_fname
    mov si, [bp - 8]
    mov cx, 12
    push ds
    mov ds, [bp - 2]
    rep movsb
    pop ds
    mov byte [di], 0
    mov si, rr_fname
    mov es, [bp - 4]
    mov bx, [bp - 6]            ; ES:BX = the caller's ES:DI
    mov cx, [bp - 12]
    xor dx, dx
    ret
rr_sv_fread:
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    call rr_sv_name
    call OSAPI_FILE_READ        ; DX:AX = bytes read; CF=1 AX = FERR_*
    ret
rr_sv_fwrite:                   ; inside a REAL-MODE bracket on kern_mega the
    call rr_sv_name             ; kernel has no file write (REGULUS-SPEC 6.3):
    cmp byte [rr_dpm], 0        ; the request is kept - its bytes stay where
    je .now                     ; they are, in a slot or a shared segment -
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET  ; and written when the
    jz .now                     ; bracket returns (rr_dwrite). One is kept:
    test byte [rr_dbg + RRDB_FLAGS], RRDF_PM       ; a second replaces it
    jnz .now
    mov ax, es
    xor di, di
.f:
    cmp ax, [rr_segd + di]
    je .got
    inc di
    inc di
    cmp di, RR_NWORD * 2
    jb .f
    mov ax, FERR_NAME           ; not one of our segments
    stc
    ret
.got:
    mov [rr_dfidx], di
    mov [rr_dfoff], bx
    mov [rr_dfcnt], cx
    push ds
    pop es
    mov di, rr_dfname
    mov cx, 13
    rep movsb
    mov byte [rr_dfon], 1
    jmp ..@rr_defer
.now:
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    call rr_sv_name
    call OSAPI_FILE_WRITE
    ret

; rr_dwrite - after the bracket: the write rr_sv_fwrite kept, through the
; segment word as it is now (the selector again), and a toast either way
rr_dwrite:
    cmp byte [rr_dfon], 0
    je .x
    mov byte [rr_dfon], 0
    mov bx, [rr_dfidx]
    mov es, [rr_segd + bx]
    mov bx, [rr_dfoff]
    mov cx, [rr_dfcnt]
    xor dx, dx
    mov si, rr_dfname
    call OSAPI_FILE_WRITE
    mov si, rr_t_dsav
    jnc .say
    mov si, rr_t_dbad
.say:
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
.x:
    ret
rr_sv_flush:                    ; a kept write wanted NOW (REGULUS-SPEC
    cmp byte [rr_dfon], 0       ; 15.4.1): CF=0 none is kept; CF=1 THE RETURN
    je .x                       ; DOOR after this frame - rr_dwrite writes it
    call rr_doorm               ; before the bracket is entered again
    stc
    ret
.x:
    clc
    ret
rr_sv_unlzb:                    ; the caller's DS:SI, an LZB stream of CX
    push ds                     ; bytes, into its ES:DI (19.11.6): rr_unlzb,
    mov ds, [bp - 2]            ; the store's own unpacker
    call rr_unlzb
    pop ds
    mov [bp - 6], di            ; (the caller's DI: past the last byte)
    clc
    ret
rr_sv_runram:                   ; THE RUN'S RAM (REGULUS-SPEC 13.2.2): the
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_STATE) * 2]  ; composer's home, lent
    mov al, [es:RRST_SCEN + RRSN_FLAGS] ; in a run whose cockpit is composed,
    and al, RRSNF_RUN | RRSNF_LOAD      ; no recording playing (a demo's
    cmp al, RRSNF_RUN                   ; replay never asks the lend)
    jne .no                     ; - nothing composes again
    mov bl, [es:RRST_SCEN + RRSN_PLAYER]    ; before the run ends (no hull
    call rr_ckfmt               ; is bought in one), and the next composition
    or al, bl                   ; finds no 'RR' there and reads it again in
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_MODELS) * 2] ; the bracket, as
    cmp [es:RR_ARTB_OFF], al    ; after RRMB_EVICT RRM_CK (rr_ckpose)
    jne .no
    mov es, [rr_ckds]
    xor ax, ax
    cmp word [es:0], RRCK_LENT
    jne .f
    inc ax                      ; (AL = 1: lent before, as it was left)
.f:
    mov word [es:0], RRCK_LENT
    mov [bp - 4], es
    mov word [bp - 6], RRCK_LHEAD
    mov bx, RR_RUNRAM_LEAST     ; (23.20: CX the home's bytes - RRE_ESEG on
    mov [bp - 12], bx           ; every machine, THE MISSION SEGMENT behind
    mov [bp - 14], bx           ; them; BX the least machine's, 23.14.1)
    mov bx, [rr_mseg]           ; (DX THE MISSION SEGMENT, 23.20)
    mov [bp - 10], bx
    clc
    ret
.no:
    stc
    ret

; rr_sv_encrd - RRSV_ENCRD (REGULUS-SPEC 23.14.3): the caller's ES:DI the
; run's RAM's head, CX its list's rows, BX the staging room. The caller's ES
; is [rr_ckds] (RRSV_RUNRAM's), so only the offsets are kept: at the return
; door [rr_ckds] is the home in the door's own addressing (a selector on
; kern_mega, 6.3) where the bracket's ES was a real-mode paragraph
rr_sv_encrd:
    mov ax, [bp - 6]
    mov [rr_ehead], ax
    mov ax, [bp - 12]
    mov [rr_en], al
    mov word [rr_enck], 0FFFFh  ; (the window's chunk is another run's)
    call rr_sinrm
    jc .rm
    cmp byte [rr_npv], 0        ; (23.19.13) in rr_video's rr_npool with no
    je rr_encrd                 ; message up (the art held: nothing
    cmp byte [rr_ckmv], 0       ; composed) - LOADING... for the read;
    jne rr_encrd                ; rr_video takes it off
    call rr_ckaf
    call rr_ckon
    jmp rr_encrd                ; kern_big, a protected bracket: now
.rm:
    mov byte [rr_edue], 1       ; A REAL-MODE BRACKET: the return door's
    jmp ..@rr_doordef

; rr_edload - at the return door: the read RRSV_ENCRD kept
rr_edload:
    cmp byte [rr_edue], 0
    je rr_sv_enctop.x
    mov byte [rr_edue], 0
    mov es, [rr_ckds]
    cmp word [es:0], RRCK_LENT  ; (the home composed again since: no run's
    jne rr_sv_enctop.x          ; RAM - NAV finds no head and asks again)
;   (falls into rr_encrd)

; rr_encrd - THE SETS' READ, COALESCED (REGULUS-SPEC 23.19.13): the list's
; rows in the pack's FILE order, not the list's - each READ_AT a SPAN of the
; rows that lie next to one another in the pack (and the sets between them
; that the roll did not take, read and dropped), as long as the span's whole
; sectors fit the free room behind the sets (rr_er0: the base's and the pool
; table's place and the staging room, up to the least machine's end - none
; of it written before the read is in); each row's own bytes are then moved
; down to the place NAV gave it. The disk is crossed once, outward, in as few
; calls as the room allows (23.19.13: 26 int 13h calls -> 11 on galaxy 2A17).
; A row's dd offset's top byte (always 0: the pack is < 16 MB) marks it while
; the read runs - 1 in the span being read, 80h read - and is 0 again after.
; The head's state RRES_READ, or RRES_BAD (a refused or short read). AX = 0.
; Clobbers all but DS BP
rr_encrd:
    call rr_hush                ; a disk transfer: the voices off first (14.2)
    mov al, RR_ROW_ENC
    call op_row                 ; SI -> the pack's part row
    mov ax, [si + OP_R_OFF]
    mov dx, ax
    mov cl, OP_GSH              ; `off` is in PARAGRAPHS (SPEC.md 20.12.2)
    shl ax, cl
    mov cl, 16 - OP_GSH
    shr dx, cl
    mov [rr_epo], ax            ; DX:AX = the pack's byte offset in the file
    mov [rr_epo + 2], dx
    mov es, [rr_ckds]
    mov bx, [rr_ehead]
    mov byte [es:bx + RRE_HSTATE], RRES_BAD
    mov word [rr_er0], 0        ; THE FREE ROOM (23.20): THE MISSION SEGMENT,
    mov word [rr_ecap], (RRE_MSEG - 1) & 0FE00h ; still empty, whole sectors
.span:
    call .least                 ; SI = the first row of a span
    jc .msn
    mov byte [es:si + 7], 1
    mov ax, [es:si + 4]
    mov dx, [es:si + 6]
    xor dh, dh
    mov [rr_ef], ax             ; (its offset in the pack, the span's base)
    mov [rr_ef + 2], dx
    add ax, [rr_epo]
    adc dx, [rr_epo + 2]
    mov cx, ax
    and cx, 511                 ; CX = the head slack, the read on its sector
    sub ax, cx
    mov [rr_epos], ax           ; (the span's first sector in the file)
    mov [rr_epos + 2], dx
    mov [rr_eslk], cx
    add cx, [es:si + 2]
    mov [rr_eneed], cx          ; (the bytes that must arrive)
.ext:
    call .least                 ; the next row in the pack: in the span
    jc .rd                      ; while its end's sectors fit the room
    mov ax, [es:si + 4]
    mov dx, [es:si + 6]
    sub ax, [rr_ef]
    sbb dx, [rr_ef + 2]
    jnz .rd
    add ax, [rr_eslk]
    jc .rd
    add ax, [es:si + 2]
    jc .rd
    cmp ax, [rr_ecap]
    ja .rd
    mov [rr_eneed], ax
    mov byte [es:si + 7], 1
    jmp short .ext
.rd:
    mov ax, [rr_epos]
    mov dx, [rr_epos + 2]
    mov cx, [rr_eneed]
    add cx, 511
    and cx, 0FE00h              ; whole sectors
    mov bx, [rr_er0]
    mov si, op_name
    mov es, [rr_mseg]
    call OSAPI_FILE_READ_AT     ; DX:AX = the bytes delivered
    jc .x
    or dx, dx
    jnz .ok
    cmp ax, [rr_eneed]
    jb .x                       ; (short: the pack is not the one built)
.ok:
    mov es, [rr_ckds]           ; EACH ROW OF THE SPAN to its place
    mov bx, [rr_ehead]
    add bx, RRE_HLIST
    mov dl, [rr_en]
.mv:
    cmp byte [es:bx + 7], 1
    jne .mn
    mov byte [es:bx + 7], 80h
    mov si, [es:bx + 4]         ; (the offset's low word: inside a span,
    sub si, [rr_ef]             ; a difference under 64 KB)
    add si, [rr_eslk]
    add si, [rr_er0]
    mov di, [es:bx]
    mov cx, [es:bx + 2]
    push ds
    mov ds, [rr_mseg]           ; (out of THE MISSION SEGMENT, 23.20)
    cld
    rep movsb
    pop ds
.mn:
    add bx, 8
    dec dl
    jnz .mv
    jmp .span
.msn:                           ; THE MISSION REGION (23.20): ONE read, in
%if ENC_NMSETS                  ; place - its whole sectors into THE
    mov ax, ENC_MOFF & 0FFFFh   ; MISSION SEGMENT at RRE_MPLACE less its head
    mov dx, ENC_MOFF >> 16      ; slack, so every set lands where NAV's
    add ax, [rr_epo]            ; list put it (RRE_MPLACE + its offset in
    adc dx, [rr_epo + 2]        ; the region); every run, no roll
    mov bx, ax
    and bx, 511
    sub ax, bx                  ; DX:AX the region's first sector
    lea cx, [bx + ENC_MZBYTES]  ; (23.20.9: the region as the part stores
    mov [rr_eneed], cx          ; it - each set's records and names packed -
    add cx, 511                 ; read to ENC_MZPLACE, a read's tail under
    and cx, 0FE00h              ; the segment's end, and unpacked FORWARD
    neg bx                      ; from RRE_MPLACE below it)
    add bx, ENC_MZPLACE
    mov si, op_name
    mov es, [rr_mseg]
    call OSAPI_FILE_READ_AT
    jc .mx
    or dx, dx
    jnz .mz
    cmp ax, [rr_eneed]
    jb .mx
.mz:
    push ds
    push es
    pop ds                      ; DS = ES = THE MISSION SEGMENT
    mov si, ENC_MZPLACE
    mov di, RRE_MPLACE
    mov al, ENC_NMSETS
.ms:                            ; A SET: its place even (a 0 byte, as the
    push ax                     ; pack's pad), its head's 4 words, its
    test di, 1                  ; records' stream, its chunk rows and
    jz .me                      ; streams as they are, its names' stream
    mov byte [di], 0
    inc di
.me:
    movsw
    movsw
    movsw
    movsw
    call .mzs
    lodsw
    xchg ax, cx
    shr cx, 1                   ; (the rows and streams a word at a time:
    rep movsw                   ; ~39 KB a run)
    adc cx, cx
    rep movsb
    call .mzs
    pop ax
    dec al
    jnz .ms
    pop ds
    mov es, [rr_ckds]
%endif
.done:
    mov bx, [rr_ehead]
    lea si, [bx + RRE_HLIST]
    mov cl, [rr_en]
    xor ch, ch
.cl:
    mov byte [es:si + 7], 0     ; (the marks off)
    add si, 8
    loop .cl
    mov di, [es:bx + RRE_HBASE]     ; THE BASE (REGULUS-SPEC 23.15.2): the
    or di, di                       ; first row's set's one chunk unpacked at
    jz .nb                          ; the place NAV left for it, once a run
    mov si, [es:bx + RRE_HLIST]
    mov cx, [es:si + 8]             ; (its chunk row's packed bytes: no
    add si, 8 + 4                   ; records, one row)
    push ds
    push es
    pop ds
    call rr_unlzb
    pop ds
    mov bx, [rr_ehead]
.nb:
    mov byte [es:bx + RRE_HSTATE], RRES_READ
.x:
    xor ax, ax
    ret
%if ENC_NMSETS
.mx:
    mov es, [rr_ckds]
    jmp short .x
; .mzs - DS:SI a dw + an LZB stream of that many bytes -> ES:DI (rr_unlzb:
; SI past it, the sound served a match at a time)
.mzs:
    lodsw
    xchg ax, cx
    jmp rr_unlzb
%endif
; .least - ES = the run's RAM -> SI the unread row (its mark 0) whose set
; lies first in the pack; CF=1 none left. Clobbers AX CX DX DI
.least:
    mov di, [rr_ehead]
    add di, RRE_HLIST
    mov cl, [rr_en]
    xor ch, ch
    xor si, si
.lf:
    cmp byte [es:di + 7], 0
    jne .ln
    test byte [es:di], RRE_MSEGB    ; (23.20: THE MISSION REGION's rows are
    jnz .ln                         ; .msn's)
    or si, si
    jz .lt
    mov ax, [es:di + 4]
    mov dx, [es:di + 6]
    cmp dx, [es:si + 6]
    jne .lc
    cmp ax, [es:si + 4]
.lc:
    jae .ln
.lt:
    mov si, di
.ln:
    add di, 8
    loop .lf
    cmp si, 1                   ; (CF: SI = 0, none)
    ret

; rr_sv_enctop - RRSV_TOPIC's RRK_ENC (REGULUS-SPEC 23.14.4): the chunk NAV's fire
; named (STATE's RRNV_ECHK) unpacked out of THE RUN'S RAM into MODELS' topic
; window, as topic RRK_ENC - unless the window holds that chunk already. No
; read, any bracket: rr_unlzb calls nothing but rr_kpgo (14.2, 19.10.9).
; CF=1: the run's RAM not lent.
; THE BASE (23.15.3): copied to the window's start first, the chunk unpacked
; behind it - rr_unlzb's matches copy out of ES:DI - offset and check
; nothing, so they reach into the base unchanged - and moved down to RRK_WIN,
; where STN's talk reads a topic (rrenc.guest_open is this, statement for statement)
rr_sv_enctop:
    mov es, [rr_ckds]
    cmp word [es:0], RRCK_LENT
    stc
    jne .x
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_STATE) * 2]
    mov si, [es:RRST_NAV + RRNV_ECHK]
    mov cx, [es:RRST_NAV + RRNV_ECHK + 2]
    cmp byte [rr_info + RRI_TOPIC], RRK_ENC
    jne .rd
    cmp si, [rr_enck]
    jne .rd
    cmp ch, [rr_enck + 2]       ; (23.20: and its segment's bit)
    je .x                       ; (CF = 0: held)
.rd:
    mov [rr_enck], si
    mov [rr_enck + 2], ch
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_MODELS) * 2]
    mov di, RRK_WIN
    mov dx, [rr_mseg]           ; (23.20: THE MISSION SEGMENT's chunk -
    push ds                     ; packed's bit 15 - the base still the home's)
    mov ds, [rr_ckds]
    mov ax, [RRCK_LHEAD + RRE_HBASE]
    or ax, ax
    jz .nb                      ; (no base: unpacked in place, moved nowhere)
    push si
    push cx
    xchg ax, si
    mov cx, RRE_BASE / 2
    rep movsw                   ; (rr_svc's cld) the base, DI past it
    pop cx
    pop si
.nb:
    test ch, RRE_ECHKM >> 8
    jz .nh
    and ch, ~(RRE_ECHKM >> 8) & 0FFh
    mov ds, dx
.nh:
    push di
    call rr_unlzb               ; the chunk behind the base...
    pop si
    call rr_kfix                ; ...made whole at RRK_WIN (19.11.7)
    pop ds
    mov byte [rr_info + RRI_TOPIC], RRK_ENC
    clc
.x:
    ret

; THE LINE LISTS MADE AGAIN (REGULUS-SPEC 19.11.7, RR_ABI 185). A topic or a
; chunk is STORED without its paragraphs' line lists when its head's flag
; byte says so (RRKH_LISTS): the words pack, the lists do not. The window
; holds the whole form, so no reader changed. No read, any bracket: these
; call nothing. tools/rrtext.py's expand_lists and guest_wrap are these,
; statement for statement; tests/unit/t_regulus_kexp.py runs THESE bytes.
; rr_kfix - ES = MODELS, SI = an image in it, DI = its end: the whole topic
; at RRK_WIN. A stored image is moved to the window's TOP first, so the one
; walk serves a topic unpacked at RRK_WIN and a chunk behind the base: the
; whole form fits the window (the builders refuse another), so the walk's
; writes never reach what it has still to read.
; Clobbers AX BX CX DX SI DI
rr_kfix:
    push bp
    push ds
    push es
    pop ds
    mov cx, di
    sub cx, si
    test byte [si + RRKH_FLAGS], RRKH_LISTS
    jnz .exp
    mov di, RRK_WIN             ; a whole image: down (DI <= SI: forward is
    cmp si, di                  ; safe), or where it is
    je .x
    rep movsb
    jmp short .x
.exp:
    lea si, [di - 1]
    mov di, RRK_WIN + RRK_ROOM - 1
    std
    rep movsb
    cld
    lea si, [di + 1]
    ; rr_kexp - DS = ES = MODELS, SI = a stored image: whole at RRK_WIN
    mov di, RRK_WIN
    mov bp, si                  ; the stored image: its rows' offsets' base
    mov cl, [si + 6]
    xor ch, ch
    push cx                     ; the entries
    shl cx, 1
    shl cx, 1
    add cx, RRK_HEAD
    rep movsb                   ; the head and the rows
    mov byte [RRK_WIN + RRKH_FLAGS], ch
    pop cx
    mov bx, RRK_WIN + RRK_HEAD  ; the entry's row
    jcxz .size
.ent:
    push cx
    mov ax, di
    sub ax, RRK_WIN
    mov [bx + 2], ax            ; the row's offset the whole image's
    mov ax, [RRK_WIN + 4]       ; the entry's end: the stored image's size,
    loop .nx                    ; or the next row's offset - not yet made over
    jmp short .en
.nx:
    mov ax, [bx + 6]
.en:
    add ax, bp
    push ax
    movsw                       ; pic, picid
    call .z                     ; the title
    call .z                     ; the sub
    lodsb
    stosb                       ; the paragraphs
    mov cl, al
    xor ch, ch
    jcxz .tail
.para:
    push cx
    mov dx, di                  ; the paragraph's text, as the window holds it
    call .z
    push si
    mov ah, [RRK_WIN + 8]       ; the NARROW list, then the WIDE one
    call rr_kwrap
    mov ah, [RRK_WIN + 9]
    call rr_kwrap
    pop si
    pop cx
    call rr_kpoll               ; (a paragraph: the sound keeps time, 14.2)
    loop .para
.tail:
    pop cx                      ; the rest of the entry as it is
    sub cx, si
    rep movsb
    add bx, 4
    pop cx
    loop .ent
.size:
    sub di, RRK_WIN
    mov [RRK_WIN + 4], di
.x:
    pop ds
    pop bp
    ret
.z:
    lodsb
    stosb
    or al, al
    jnz .z
    ret

; rr_kwrap - DS = ES = MODELS, DX = a NUL-ended text, AH = a width in cells,
; DI = where its line list goes (db lines, db a line's bytes each): THE WRAP
; (rrtext.wrap, rrtalk.wrap) - greedy at blanks, a word past the width split,
; a token (1..RRK_TOKN) counted at its widest (rr_ktokw); a line's blank is
; not in it. DI past the list. Keeps AH BX DX BP; clobbers AL CX SI
rr_kwrap:
    push bx
    push dx
    push bp
    mov bx, di                  ; the count's place
    mov byte [bx], 0
    inc di
.line:
    mov si, dx                  ; DX the line's first byte
    xor bp, bp                  ; BP past the last blank (0: none)
    xor cl, cl                  ; CL the cells before SI
.sc:
    cmp cl, ah
    ja .cut
    lodsb
    or al, al
    jz .end                     ; the rest fits
    mov ch, 1
    cmp al, RRK_TOKN
    ja .ch
    push bx
    mov bx, rr_ktokw - 1
    cs xlatb
    pop bx
    mov ch, al
    jmp short .adv
.ch:
    cmp al, ' '
    jne .adv
    or cl, cl                   ; (a blank that begins a line is no cut)
    jz .adv
    mov bp, si
.adv:
    add cl, ch
    jmp short .sc
.cut:
    or bp, bp
    jnz .sp
.end:
    dec si                      ; the split (the width's cells end here), or
    mov bp, si                  ; the NUL: the next line begins where this ends
    jmp short .emit
.sp:
    lea si, [bp - 1]            ; the blank: the line ends before it
.emit:
    mov cx, si
    sub cx, dx
    mov al, cl
    stosb
    inc byte [bx]
    mov dx, bp
    cmp byte [ds:bp + 0], 0
    jne .line
    pop bp
    pop dx
    pop bx
    ret
rr_ktokw:
    RR_KTOKW
rr_sv_pause:                    ; AL = 1 PAUSE, 0 resume (REGULUS-SPEC 19.12.2):
    and byte [rr_dbg + RRDB_FLAGS], ~RRDF_PAUSE & 0FFh  ; RRDF_PAUSE, and the
    or al, al                   ; voices off (SND's HUSH) - the frames go on
    jz .x                       ; with no tick and no sound service
    or byte [rr_dbg + RRDB_FLAGS], RRDF_PAUSE
    jmp rr_hush
.x:
    ret
rr_sv_key:                      ; the caller's next key of the queue, 0 none:
    xor bx, bx                  ; slots M3 and M4 have a place of their own in
    mov ax, [bp - 2]            ; it, every other caller M1's (REGULUS-SPEC
    cmp ax, [rr_segd + RRS_M3 * 2] ; 6.2). The caller is told by its DS
    jne .m4
    inc bx
.m4:
    cmp ax, [rr_segd + RRS_M4 * 2]
    jne .m1
    mov bl, 2
.m1:
    mov al, [rr_kc + bx]
    cmp al, [rr_kn]
    jae .none
    inc byte [rr_kc + bx]
    cbw
    shl ax, 1
    xchg ax, bx
    mov ax, [rr_kq + bx]
    clc
    ret
.none:
    xor ax, ax
    ret
rr_sv_info:                     ; the INFO record's offset (REGULUS-SPEC 5.2)
    mov ax, rr_info
    clc
    ret
rr_sv_setinp:                   ; BX = the input word for the rest of the tick
    mov ax, [bp - 14]
    mov [rr_inp], ax
    clc
    ret
rr_sv_modereq:
    mov ah, 2
    jmp rr_reqput
rr_sv_modreq:                   ; (RR_ABI 19: a module already in its slot
    test al, RRQ_UNLOAD         ; is no request - a load would INIT it
    jnz .q                      ; afresh, over what it has on the screen)
    push ax
    call rr_mapid
    jc .p
    mov bl, [si + 1]
    xor bh, bh
    shl bx, 1
    cmp al, [rr_slnv + bx + 1]
    jne .p
    pop ax
    clc
    ret
.p:
    pop ax
.q:
    mov ah, 1
    jmp rr_reqput
rr_sv_tone:                     ; CF and AL (the owner generation) are
    mov ax, [bp - 14]           ; OSAPI_SND_TONE's, through rr_svc's pops: a
    mov cx, [bp - 12]           ; refusal (a higher priority sounding, or a
    mov dl, 0x40                ; real-mode bracket on kern_mega, whose table
    call OSAPI_SND_TONE         ; has no tone) reaches the module as CF=1
    ret

; --- SOUND (REGULUS-SPEC 14.1). What the machine has is asked at the DOOR
; (rr_sndprobe), the chip is claimed there by SND's INIT, and every write
; inside the bracket is OSAPI_DRV_CALL_AT - a door a real-mode bracket keeps
; when SOUND.DRV is carried low (rr_fsxl). The claim is released by the spine
; after the bracket whoever forgot, because FM verb 3 is not in the real-mode
; table: inside one SND's FMREL is refused and this one is not.
rr_sndprobe:
    mov byte [rr_sndf], RRSNI_TONE
    call OSAPI_SND_CAPS         ; a sound driver's FM bit...
    test ax, SND_CAP_FM
    jz .x
    mov bx, (DRVC_SOUND << 8) | SNDV_IDENT
    call OSAPI_DRV_CALL         ; ...SOUND.DRV's, verb 0 first (SPEC.md 20.11.1)
    jc .x
    cmp ax, SND_SIG
    jne .x
    mov al, SND_FM_INFO         ; ...and a chip: OPL2 or OPL3 (claims nothing)
    call OSAPI_SND_FM
    jc .x
    mov [rr_fmkind], al
    or byte [rr_sndf], RRSNI_FM
.x:
    ret
rr_sv_sndinfo:
    mov al, [rr_sndf]
    and al, ~RRSNI_SPKMUS & 0xFF
    mov bl, [rr_dbg + RRDB_MODE]
    xor bh, bh
    test byte [rr_modeflg + bx], RRMF_SPKMUS
    jz .n
    or al, RRSNI_SPKMUS
.n:
    mov ah, [rr_fmkind]
    clc
    ret
rr_sv_fmclaim:                  ; every melodic channel, OPL2 mode: 0..7
    test byte [rr_sndf], RRSNI_FMUP
    jnz .ok
    test byte [rr_sndf], RRSNI_FM
    stc
    jz .x
    mov al, SND_FM_CLAIM
    xor cl, cl
    call OSAPI_SND_FM
    jc .x
    or byte [rr_sndf], RRSNI_FMUP
.ok:
    mov al, [rr_sndf]
    clc
.x:
    ret
rr_fmoff:                       ; RRSV_FMREL, and the door's: FM verb 3 - all
    test byte [rr_sndf], RRSNI_FMUP  ; off, the chip given back
    jz .x
    mov al, 3
    call OSAPI_SND_FM
    jc .x
    and byte [rr_sndf], ~RRSNI_FMUP & 0xFF
.x:
    clc
    ret
rr_sv_sndwake:                  ; BL = an RRSEG_* (0FFh none), DI = an offset
    mov bl, [bp - 14]
    mov ax, 0FFFFh
    cmp bl, RR_NSEG
    jae .n
    xor bh, bh
    shl bx, 1
    lea ax, [bx + RR_NSLOT * 2]     ; ...as rr_segd's offset of its word
.n:
    mov [rr_swseg], ax
    mov ax, [bp - 6]
    mov [rr_swoff], ax
; rr_wakeptr - rr_wptr, the wake word's FAR POINTER, from the segment words
; as they are now (a real-mode bracket swaps them: REGULUS-SPEC 3 rule 4); no
; wake word is a zero of our own. Clobbers AX and BX
rr_wakeptr:
    mov bx, [rr_swseg]
    mov ax, [rr_sds]
    cmp bx, 0FFFFh
    je .z
    mov ax, [rr_segd + bx]
    mov bx, [rr_swoff]
    jmp short .p
.z:
    mov bx, rr_zero
.p:
    mov [rr_wptr], bx
    mov [rr_wptr + 2], ax
    clc
    ret
rr_sv_oplw:                     ; the caller's DS:SI, CX pairs: ES = its DS is
    mov ax, SNDE_NOCLAIM        ; what _AT hands the driver (SPEC.md 20.11.2)
    test byte [rr_sndf], RRSNI_FMUP
    stc
    jz .x
    mov es, [bp - 2]
    mov si, [bp - 8]
    mov cx, [bp - 12]
    mov bx, (DRVC_SOUND << 8) | SNDV_OPLW
    call OSAPI_DRV_CALL_AT
.x:
    ret
rr_sv_rand:                     ; a 16-bit LCG of the spine's own, STIRRED
    call rr_clock               ; (REGULUS-SPEC 18.17, 2026-12-13): the
    xor ax, dx                  ; bracket's clock in PIT counts (rr_clock:
    add ax, [rr_seed]           ; ports, no kernel call, so it answers in
    mov dx, 25173               ; every kind of bracket) added before each
    mul dx                      ; step, over a state the launch seeded off
    add ax, 13849               ; the system ticks since boot (rr_entry) -
    mov [rr_seed], ax           ; a 5150 has no clock, and its boots take
    clc                         ; the same ticks: the user's moments differ
    ret
rr_sv_trace:
    mov ax, [bp - 14]
    mov [rr_dbg + RRDB_TRACE], ax
    clc
    ret
rr_sv_glyphs:                   ; RETIRED (RR_ABI 34): the glyphs are in
    stc                         ; TABLES (rr_glyld)
    ret

; rr_glyld - at the door, after the ART: the kernel's 8x8 glyphs for 32..95
; into TABLES at RR_GLYPH_OFF, ONCE for every module (REGULUS-SPEC 13.4; a
; foreign mode may not ask for them, SPEC.md 53.7). None: zeros, blank text.
; Clobbers everything but DS
rr_glyld:
    mov es, [rr_segd + (RR_ROW_SEG + RRSEG_TABLES) * 2]
    mov di, RR_GLYPH_OFF
    call OSAPI_FONT_GLYPHS      ; DX:SI = the table, AL..AH its codes
    mov cx, RR_GLYPH_BYTES / 2
    cld
    cmp al, RR_GLYPH_FIRST
    ja .no
    cmp ah, RR_GLYPH_LAST
    jb .no
    mov bl, RR_GLYPH_FIRST
    sub bl, al
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add si, bx
    push ds
    mov ds, dx
    rep movsw
    pop ds
    ret
.no:
    xor ax, ax
    rep stosw
    ret
rr_sv_panic:
    mov [rr_dbg + RRDB_ERR], al
rr_sv_quit:
    mov byte [rr_quit], 1
    clc
    ret

rr_sv_topic:                    ; AL = a topic (19.11.2): held? DL = a landing
    or al, al
    jnz .t
    xchg al, [rr_tland]         ; AL 0: the landing kept, and cleared
    xor ah, ah
    clc
    ret
.t:
    cmp al, RRK_ENC             ; THE ENCOUNTER'S CHUNK (23.14.4): no store
    je rr_sv_enctop             ; topic, no door - out of the run's RAM
    cmp al, [rr_info + RRI_TOPIC]
    je .x                       ; (CF = 0: held)
    call rr_tpcopy              ; (the store's: a copy)
    jnc .x
    mov dx, [bp - 10]           ; (the caller's DX)
    or dl, dl
    jz .no
    test byte [rr_dbg + RRDB_FLAGS], RRDF_BRACKET
    jz .no
    mov [rr_twant], al          ; THE RETURN DOOR reads it, and the caller
    mov [rr_tland], dl          ; finds its landing again
    call rr_doorm
.no:
    stc
.x:
    ret

; rr_sv_tentry - AL = a topic, the caller's BL = a kind and BH = an id, ES:DI
; (the caller's) -> a room of the caller's CX bytes (REGULUS-SPEC 19.11.3):
; the entry UNPACKED out of THE STORE's entry table (19.11.5.2) - no
; window, no read, any bracket - and the caller's CX its bytes, CF=0; CF=1
; no such topic in the store, no table, no such entry, or longer than the
; room. A body runs to the next row's offset (rrtext packs them in row
; order), the last to the table's size. ES:DI must be MODELS' RRT_SHIPBUF:
; THE TEXT just below it is the streams' dictionary
rr_sv_tentry:
    mov dx, [bp - 14]           ; DX = kind, id (the caller's BX)
    call rr_tbit
    jc .no
    test [rr_tokb + bx], ch
    jz .no
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov si, [rr_tsoff + bx - 2]
    push ds
    mov ds, [rr_tsseg]
    add si, [si + RRZ_HEAD - 2] ; past the record's stream: its ENTRY TABLE
    add si, RRZ_HEAD            ; (19.11.5.2: 'RE', n, 0, dw its bytes)
    cmp word [si], 'R' | 'E' << 8
    jne .nf
    mov cl, [si + 2]
    xor ch, ch
    lea bx, [si + 6]
    jcxz .nf
.l:
    cmp [bx], dx
    je .got
    add bx, 4
    loop .l
.nf:
    pop ds
.no:
    stc
    ret
.got:
    mov ax, [si + 4]            ; (the last: to the table's size)
    dec cx
    jz .e
    mov ax, [bx + 6]            ; (else: to the next row's offset)
.e:
    mov bx, [bx + 2]
    sub ax, bx
    add si, bx                  ; SI -> the body: dw its bytes, its stream
    dec ax
    dec ax
    xchg ax, cx                 ; CX = the stream's bytes
    lodsw
    cmp ax, [bp - 12]           ; (the room)
    ja .nf
    mov [bp - 12], ax
    call rr_unlzb               ; into the caller's ES:DI - RRT_SHIPBUF, THE
    pop ds                      ; TEXT below it its dictionary (19.11.5.2)
    clc
    ret

%include "os88real.inc"
%include "os88pinto.inc"

; =============================================================================
; data
; =============================================================================
rr_tpl:
    dw 60, 60, 240, 72
    dw rr_title, rr_cls
    OS88_CLASS rr_cls, WF_OWNBG, PAINT, rr_paint, ONKEY, rr_onkey, \
        ONCLICK, rr_ret, ABOUT, rr_about, ONMOUSEUP, rr_onup
    OS88_MENUSET rr_menus, rr_title, rr_oncmd
        OS88_MENU rr_m_game, rr_m_items, 1
    OS88_MENUSET_END rr_menus
rr_m_items: dw rr_m_fly
rr_m_game:  db 'Game', 0
rr_m_fly:   db 'Fly', 0
rr_title:   db 'Regulus Run', 0

; THE WINDOW'S PICTURE's head (REGULUS-SPEC 15.11, tools/rrwintitle.py): 'RW',
; the kind ('C' four planes, 'T' or 'S' 1bpp), 1, then these words
RRW_SIZE    equ 4               ; the part's bytes, the head's included
RRW_W       equ 6               ; pixels across
RRW_H       equ 8               ; rows, 1..255
RRW_STRIDE  equ 10              ; bytes a row (a plane's row on 'C')
RRW_PSTEP   equ 12              ; a plane's bytes on 'C' (BLITP's DI), else 0
RRW_HEAD    equ 16              ; ...and the bits from here
RRW_WIDE    equ 320             ; the content the frame is sized to (rr_wsize):
RRW_TALL    equ 192             ; the pictures' own sizes, which rrwintitle.py
RRW_SHORT   equ 88              ; --selfcheck holds to these
rr_sizes:   times 6 dw 0        ; OSAPI_WM_PREFER's table, filled by rr_wsize
                                ; (in the image: the kernel reads it at use)

; the text face (rr_tface): lines of RR_TXTW cells
RR_TXTW     equ 26
RR_BAREN    equ 2
rr_bare_t:                      ; the face with no picture
    db 'Regulus Run               ', 0
    db 'Press Enter to fly        ', 0
%if ($ - rr_bare_t) != RR_BAREN * (RR_TXTW + 1)
 %error "rr_bare_t is lines of RR_TXTW cells each"
%endif
; THE ABOUT CARD's lines (os88ui.inc, OS88UI_ABPACK: end to end, each with its
; NUL, OS88UI_ABEND after the last; the owner, Q143)
rr_ablines:
    db 'Regulus Run', 0
    db 'A space combat game', 0
    db 'for os8088', 0
    db 0
    db 'Contributed by Elendilon', 0
    db OS88UI_ABEND
%define OS88UI_ABOUT            ; the standard About card and nothing else
%define OS88UI_NOBTN            ; (no standard button in the window)
%define OS88UI_ABPACK
%include "os88ui.inc"

TOASTSTR rr_t_small, 'Needs kern_big or mega'
TOASTSTR rr_t_mod, 'A game module failed'
TOASTSTR rr_t_fsx, 'No full screen here'
TOASTSTR rr_t_dsav, 'Flight saved'
TOASTSTR rr_t_dbad, 'Flight not saved'
TOASTSTR rr_t_disk, 'Insert the Regulus disk'
TOASTSTR rr_t_rsav, 'Game saved'
TOASTSTR rr_t_rbad, 'Game not saved'
TOASTSTR rr_t_rnoap, 'No SYSTEM\APPDATA folder'

rr_ofile:   db 'REGULUS.CFG', 0 ; the options (rr_oload, rr_osave)
rr_omagic:  db 'RRO', 3         ; version 3: an older file predates the 8088's FAST
                                ; (2) and INTERLACE (3) defaults (5.3)
rr_oip:     db 0                ; os88data.inc's in-place stamp, REGULUS.CFG
rr_rfile:   db 'REGULUS1.SAV', 0 ; a save slot's file, its digit at +7 (19.7.4)
RR_SDIG     equ 7
rr_rip:     times RRSS_N db 0   ; ...each file's in-place stamp
rr_rdue:    db 0                ; ...CUR's save a real-mode bracket kept
    RRSHP_FENCE                 ; the slot fence's tables (rrshipf.inc)
%define OD_WRITE_AT             ; od_write_at: a slot's file in place
%define OD_REC RRRS_SIZE         ; (a slot record is 1,024 bytes: RR_ABI 113)
%define OD_DELETE               ; od_delete: D's file gone (19.7.4)
%include "os88data.inc"
rr_fsxl:    db FSXL_DRV, DRVC_SOUND, FSXL_END   ; the bracket's list, FM held
rr_zero:    dw 0                ; the wake word when there is none
rr_opie:    db RRE_READ, RRE_FIT, RRE_READ, RRE_STREAM  ; by OPI_E_* - 1
rr_slotn:                       ; a slot's BYTES (0: a piece of THE ADAPTER'S
    dw 0, RRS_W1_N, 0, RRS_M1_N, RRS_S_N, RRS_X1_N   ; BLOCK, 2.4; REGULUS-SPEC
    dw RRS_M2_N, RRS_M3_N, RRS_M4_N                  ; 2.5, the size pass, 2026-12-12)
%if ($ - rr_slotn) != RR_NSLOT * 2
 %error "rr_slotn: a size per slot"
%endif
rr_spara:                       ; by rr_segd's WORD: its paragraph in THE CARVE
    dw 0FFFFh, RRS_W1_AT, 0FFFFh, RRS_M1_AT, RRS_S_AT   ; (2.5); 0FFFFh a piece
%ifdef RR_DEBUG                                         ; of THE ADAPTER'S BLOCK,
    dw RRS_X1_AT                                        ; rr_bcut's: V, W2 and a
%else                                                   ; release package's X1 -
    dw 0FFFFh                                           ; V's words, 2.1.2)
%endif
    dw RRS_M2_AT, RRS_M3_AT, RRS_M4_AT
    dw RR_STATE_AT, RR_SCENE_AT, 0FFFFh, 0FFFFh, RR_MODELS_AT ; (COMPOSE TABLES
%if ($ - rr_spara) != RR_NWORD * 2                            ; the block's)
 %error "rr_spara: a paragraph per word"
%endif
%if RRSEG_STATE != 0 || RRSEG_SCENE != 1 || RRSEG_COMPOSE != 2 || RRSEG_TABLES != 3 || RRSEG_MODELS != 4
 %error "rr_spara: the shared words in RRSEG_* order"
%endif
RRB_ID      equ 0               ; rr_btab (rrlayout.inc's RR_BTAB, rrbudget.py
RRB_V       equ 2               ; btab): db the machine's R3D id, 0; dw the
RRB_W       equ 4               ; paragraphs into the block of V, W2, COMPOSE
RRB_C       equ 6               ; and the home (TABLES at 0); dw the bytes of V,
RRB_K       equ 8               ; W2 and the home (to the block's end)
RRB_VCAP    equ 10
RRB_WCAP    equ 12
RRB_KCAP    equ 14
RRB_SIZE    equ 16
rr_btab:
    RR_BTAB
%if ($ - rr_btab) != RRB_N * RRB_SIZE
 %error "rr_btab: RRB_SIZE bytes a machine"
%endif
rr_kslot:   db RRS_M1 * 2 + 1, RRS_M3 * 2 + 1, RRS_M4 * 2 + 1 ; the key queue's
                                ; owner: rr_slnv's offset of its id, M1, M3, M4

; rr_mfind - AL = a module id -> SI = its directory row; CF=1 none. Keeps
; every other register
rr_mfind:
    mov si, rr_mdir
.f:
    cmp byte [si], 0
    je .no
    cmp [si], al
    je .x                       ; (CF = 0)
    add si, RRMD_SIZE
    jmp short .f
.no:
    stc
.x:
    ret

; rr_mapid - AL = a module id -> the one this machine loads for it, and SI =
; that one's directory row: a row with RRMC_ALT is one of its slot's
; ALTERNATES, and the door chose the slot's (rr_alt: VP for VID on a VGA or
; an EGA that offers mode 0Dh, the R3D build for the adapter's format). A
; mode row names any member of the set. CF=1: no such id. Keeps BX
rr_mapid:
    call rr_mfind
    jc .x
    test byte [si + 3], RRMC_ALT
    jz .x                       ; (CF = 0)
    push bx
    mov bl, [si + 1]
    xor bh, bh
    mov al, [rr_alt + bx]
    pop bx
    jmp short rr_mfind
.x:
    ret

; THE MODULE DIRECTORY: db id, slot, the part's row, its class (RRMC_PIN,
; | RRMC_GRP for a module of THE IMAGE - every machine's, REGULUS-SPEC 7.6 -
; | RRMC_ALT for one of its slot's alternates, | RRMC_DELTA for an
; alternate that is a delta against its slot's BASE, 7.5). Every one is
; RESIDENT in its slot and so must take, at INIT, the image its EXIT left
; (7.4): `regulusmods` holds every one to that. A new module is a line here
; and a member of THE IMAGE (the Makefile's RREV_MODS, its slot in THE
; MODULE BLOCK) - REGULUS-SPEC 7.3 is the checklist. A new ALTERNATE is a
; delta in a KIT (the Makefile's RRKIT_MEMS, rrbudget.py's MACHINES) and the
; door's line that picks it (rr_fly). The part rows: the alternates' deltas
; THE KITS', the bases and THE IMAGE's modules THE EVERYTHING PART's.
RRMD_SIZE   equ 4
RRMC_ADEL   equ RRMC_PIN | RRMC_ALT | RRMC_DELTA
rr_mdir:
    db RRM_VIDC, RRS_V,  RR_ROW_KIT, RRMC_ADEL
    db RRM_VP,   RRS_V,  RR_ROW_KIT, RRMC_ADEL
    db RRM_VID,  RRS_V,  RR_ROW_EV,  RRMC_PIN | RRMC_ALT   ; the BASE
    db RRM_R3DC, RRS_W2, RR_ROW_KIT, RRMC_ADEL
    db RRM_R3DP, RRS_W2, RR_ROW_KIT, RRMC_ADEL
    db RRM_R3DH, RRS_W2, RR_ROW_KIT, RRMC_ADEL
    db RRM_R3D,  RRS_W2, RR_ROW_EV,  RRMC_PIN | RRMC_ALT   ; the BASE
%ifdef RR_DEBUG
    db RRM_DBG,  RRS_X1, RR_ROW_MOD, RRMC_PIN               ; a DEBUG build's
%endif
    db RRM_FLT,  RRS_W1, RR_ROW_EV,  RRMC_GRP      ; THE IMAGE (7.6): found
    db RRM_NAV,  RRS_M2, RR_ROW_EV,  RRMC_GRP      ; by id (rr_mfind), THE
    db RRM_SCR,  RRS_M3, RR_ROW_EV,  RRMC_GRP      ; BLOCK's order: MBLOCK
    db RRM_SHL,  RRS_M1, RR_ROW_EV,  RRMC_GRP
    db RRM_STN,  RRS_M4, RR_ROW_EV,  RRMC_GRP
    db RRM_SND,  RRS_S,  RR_ROW_EV,  RRMC_GRP
RR_NMOD     equ ($ - rr_mdir) / RRMD_SIZE
    db 0

; THE HELD KEYS: RRKEY a make scancode, its bit in the input word (RRIN_*)
; - as the map's byte and bit (OSAPI_KEY_MAP: bit sc & 7 of byte sc >> 3),
; reckoned here rather than a key a frame
%macro RRKEY 2
    db (%1) >> 3, 1 << ((%1) & 7)
    dw %2
%endmacro
rr_keys:
    RRKEY 0x50, RRIN_PITCH_UP           ; Down arrow: the stick pulled back
    RRKEY 0x48, RRIN_PITCH_DN           ; Up arrow
    RRKEY 0x4B, RRIN_YAW_L
    RRKEY 0x4D, RRIN_YAW_R
    RRKEY 0x10, RRIN_ROLL_L             ; Q
    RRKEY 0x12, RRIN_ROLL_R             ; E
    RRKEY 0x11, RRIN_THR_UP             ; W (A until 19.12.1: WASD)
    RRKEY 0x1F, RRIN_THR_DN             ; S (Z until 19.12.1)
    RRKEY 0x39, RRIN_FIRE1              ; Space
    RRKEY 0x1D, RRIN_FIRE2              ; Ctrl (and X, until X became SCAN)
    RRKEY 0x0F, RRIN_NEXT               ; Tab
    RRKEY 0x21, RRIN_FLARE              ; F
    RRKEY 0x31, RRIN_NAV                ; N
    RRKEY 0x24, RRIN_JUMP               ; J
    RRKEY 0x1C, RRIN_ACT                ; Enter
    RRKEY 0x30, RRIN_BURN               ; B: COURSER (RR_ABI 69; for now)
RR_NHELD    equ ($ - rr_keys) / 4
; THE THROTTLE'S SETTINGS (REGULUS-SPEC 19.12.1): held, read by rr_input off
; the same map, in no input bit (rrtext.py reads these two lines too)
RRK_STOP    equ 0x1E                    ; A: the throttle to 0
RRK_FULL    equ 0x20                    ; D: the throttle to the top

; THE MODE TABLE (REGULUS-SPEC 15): a row is RR_NSLOT occupants (0 = leave
; the slot as it is), the TICK stages and the FRAME stages, each a list of
; (slot, verb) ended by 0FFh. A stage whose slot is empty costs a compare.
; EVERY ROW NAMES EVERY MODULE A FLIGHT NEEDS, so the door's mode (the title)
; loads them all and no mode change reads the disk: a real-mode bracket on
; kern_mega refuses a load (6.3). Rows are RRMO_* (rrabi.inc).
rr_modetab: dw rr_mtitle, rr_msetup, rr_mflight, rr_mresult, rr_mdemo
            dw rr_msystem, rr_mjump, rr_mmap, rr_mdock, rr_mpanel
            dw rr_mjump         ; the LANE (18.20): a jump's row - NAV writes
                                ; the whole packet (the tunnel), FLT ticks
            dw rr_mhold, rr_mhold   ; HOLD, STATION (19.13): STN's screens
%if ($ - rr_modetab) != RR_NMODE * 2
 %error "rr_modetab: one row per RRMO_*"
%endif
rr_modeflg:                     ; by mode row: RRMF_* (rrabi.inc)
    db RRMF_SPKMUS | RRMF_KEYS  ; title
    db RRMF_SPKMUS | RRMF_KEYS  ; setup
    db RRMF_KEYS | RRMF_VSET    ; flight
    db RRMF_SPKMUS | RRMF_KEYS  ; result
    db RRMF_KEYS | RRMF_VSET    ; the demo
    db RRMF_KEYS | RRMF_VSET    ; system
    db RRMF_KEYS | RRMF_CKPT    ; jump (entered from SYSTEM: the cockpit stands)
    db RRMF_SPKMUS | RRMF_KEYS | RRMF_KEYM3 ; the map
    db RRMF_SPKMUS | RRMF_KEYS | RRMF_KEYM3 ; docked
    db RRMF_KEYS | RRMF_KEYM3 | RRMF_CKPT ; the panel (the cockpit stands:
                                ; SCR puts its message slot back, R3D's
                                ; window ends with a packet's w 0 - N6)
    db RRMF_KEYS | RRMF_CKPT    ; the lane (entered from SYSTEM, as a jump)
    db RRMF_SPKMUS | RRMF_KEYS | RRMF_KEYM4 | RRMF_CKPT ; the hold and the
    db RRMF_SPKMUS | RRMF_KEYS | RRMF_KEYM4 | RRMF_CKPT ; station: the cockpit
                                ; stands, and R3D makes its view whole again
                                ; on the way out (RRSLH_VIEW; REGULUS-SPEC 19.13)
%if ($ - rr_modeflg) != RR_NMODE
 %error "rr_modeflg: a byte per RRMO_*"
%endif
rr_modetop:                     ; by mode row: its TOPIC (RRTP_*, 19.11)
    db RRK_SHIPS | RRTP_SOFT    ; title: the NEW RUN pages' words (H5), read
                                ; at the door that enters it, never missed
    db 0                        ; setup
    db RRTP_CLOB                ; flight (S's scan: SCR's save-under)
    db 0                        ; result
    db 0                        ; the demo
    db RRTP_CLOB                ; system
    db RRTP_CLOB                ; jump
    db RRTP_CLOB                ; the map
    db RRTP_CLOB                ; docked
    db RRTP_CLOB                ; the panel
    db RRTP_CLOB                ; the lane
    db RRK_STATION              ; the hold (a copy out of the store, 19.11.2)
    db RRK_STATION              ; the station
%if ($ - rr_modetop) != RR_NMODE
 %error "rr_modetop: a byte per RRMO_*"
%endif
; A row's occupants are RR_NSLOT bytes BY SLOT NUMBER (V W1 W2 M1 S X1 M2 M3
; M4 - RR_ABI 107 took X2's out of the middle: RR_OCC fails the assembly on
; a row of the wrong length)
%macro RR_OCC 1
 %if ($ - %1) != RR_NSLOT
  %error "a mode row's occupants: one byte a slot, RR_NSLOT of them"
 %endif
%endmacro
%macro RR_ALL 0                 ; the occupants of a SKIRMISH's rows: what a
%%o: db RRM_VID, RRM_FLT, RRM_R3D, RRM_SHL, RRM_SND, 0, 0, 0, 0 ; flight
    RR_OCC %%o                  ; needs, in every row - never NAV (M2, M3, M4,
%endmacro                       ; as they are)
%macro RR_ALLN 0                ; ...and of a SYSTEM's: the same, NAV and its
%%o: db RRM_VID, RRM_FLT, RRM_R3D, RRM_SHL, RRM_SND, 0, RRM_NAV, RRM_SCR, 0
    RR_OCC %%o                  ; screens (REGULUS-SPEC 17.21); M4 as it is
%endmacro
rr_mtitle:                      ; the title and the setup: SHL hands R3D a
rr_msetup:                      ; ship to turn and draws its own screen
    RR_ALL
    db 0FFh
    db RRS_M1, RRV_M_FRAME
    db RRS_W2, RRV_W2_DRAW
    db RRS_V, RRV_V_PRESENT
    db 0FFh
rr_mflight:                     ; the fight: the simulation, the renderer,
    RR_ALL                      ; VID and its cockpit; SHL watches the keys,
    db RRS_W1, RRV_W1_TICK      ; the result and the black box
    db 0FFh
    db RRS_W1, RRV_W1_FRAME
    db RRS_M3, RRV_M_FRAME      ; S's scan (RR_ABI 19): SCR, when SHL has
    db RRS_W2, RRV_W2_DRAW      ; asked for it - an empty M3 is no verb
    db RRS_V, RRV_V_HUD         ; (before the present: on a mode that flips
    db RRS_V, RRV_V_PRESENT     ; it draws the hidden page, shown with the
    db RRS_M1, RRV_M_FRAME      ; frame, never the page just left - 8.3)
    db 0FFh
rr_mresult:                     ; the result: SHL's text, and its SCENE
    RR_ALL                      ; in the view by the ending (REGULUS-SPEC
    db 0FFh                     ; 18.22.2, RR_ABI 133: the title's row)
    db RRS_M1, RRV_M_FRAME
    db RRS_W2, RRV_W2_DRAW
    db RRS_V, RRV_V_PRESENT
    db 0FFh
rr_mdemo:                       ; the attract demo: a fight whose inputs SHL
    RR_ALL                      ; plays from a recording (RRSV_SETINP)
    db RRS_M1, RRV_M_TICK
    db RRS_W1, RRV_W1_TICK
    db 0FFh
    db RRS_W1, RRV_W1_FRAME
    db RRS_W2, RRV_W2_DRAW
    db RRS_V, RRV_V_HUD         ; (before the present: on a mode that flips
    db RRS_V, RRV_V_PRESENT     ; it draws the hidden page, shown with the
    db RRS_M1, RRV_M_FRAME      ; frame, never the page just left - 8.3)
    db 0FFh
; --- PHASE 2's rows (REGULUS-SPEC 15.1, 17): a SYSTEM's modes name NAV in
; slot M2, beside FLT and SHL. SHL's FRAME is in every row that ticks, so F9,
; the F keys, the notes and Esc are where they are in a fight.
rr_msystem:                     ; flying in a system: NAV ticks FIRST (its
    RR_ALLN                     ; spool's autopilot substitutes the input
    db RRS_M2, RRV_M_TICK       ; word FLT then flies by: RRSV_SETINP)
    db RRS_W1, RRV_W1_TICK
    db 0FFh
    db RRS_W1, RRV_W1_FRAME     ; FLT's packet...
    db RRS_M3, RRV_M_FRAME      ; the screens: the keys, the hails, the form
    db RRS_M2, RRV_M_FRAME      ; ...and NAV's markers into it
    db RRS_W2, RRV_W2_DRAW
    db RRS_V, RRV_V_HUD
    db RRS_V, RRV_V_PRESENT
    db RRS_M1, RRV_M_FRAME
    db 0FFh
rr_mjump:                       ; a jump: NAV writes the whole packet. FLT
    RR_ALLN                     ; ticks here too, by the word NAV hands it
    db RRS_M2, RRV_M_TICK       ; (only NAV's own bits: nothing turns,
    db RRS_W1, RRV_W1_TICK      ; fires or thrusts), and records: a mode
    db 0FFh                     ; request lands between FRAMES, so who ticks
                                ; must not depend on the row (REGULUS-SPEC
                                ; 17.7, Wave N4)
    db RRS_M3, RRV_M_FRAME      ; (the screens before NAV: 17.21)
    db RRS_M2, RRV_M_FRAME
    db RRS_W2, RRV_W2_DRAW
    db RRS_V, RRV_V_HUD
    db RRS_V, RRV_V_PRESENT
    db RRS_M1, RRV_M_FRAME
    db 0FFh
rr_mmap:                        ; the map and an interaction's screen: the
rr_mdock:                       ; screens draw the card themselves; nothing
    RR_ALLN                     ; ticks, and the keys are theirs (RRMF_KEYM3)
    db 0FFh
    db RRS_M3, RRV_M_FRAME
    db RRS_M1, RRV_M_TICK       ; SHL's SCREEN KEYS: F2-F6, F9, F10 (19.12.2)
    db 0FFh
rr_mhold:                       ; THE HOLD AND THE STATION (REGULUS-SPEC 19.13):
    db RRM_VID, RRM_FLT, RRM_R3D, RRM_SHL, RRM_SND, 0, RRM_NAV, RRM_SCR
    db RRM_STN                  ; STN's screens in the view, its pages and
                                ; talks (19.13.4); nothing ticks and
    RR_OCC rr_mhold
    db 0FFh                     ; nothing else draws - a dialog's pause (the
    db RRS_M4, RRV_M_FRAME      ; owner) - and the keys are STN's (KEYM4)
    db RRS_M1, RRV_M_TICK       ; (SHL's screen keys: F2-F6, F9, F10, 19.12.2)
    db RRS_V, RRV_V_HELD        ; ...and the COCKPIT kept true round them: a
    db 0FFh                     ; purchase's cells (STN's st_hud) on every
                                ; page, the message line STN's (RR_ABI 82)
rr_mpanel:                      ; THE PANEL (REGULUS-SPEC 17.12): a text
    RR_ALLN                     ; facility whose placement is not decided.
    db 0FFh                     ; This row hosts the kind that takes the VIEW:
    db RRS_M3, RRV_M_FRAME      ; its owner writes the packet (a sub-window
    db RRS_M2, RRV_M_FRAME      ; object, or nothing - a planet's backdrop
    db RRS_W2, RRV_W2_DRAW      ; NAV's, RRSL_VPOI), nothing ticks, no HUD
    db RRS_V, RRV_V_PRESENT
    db RRS_M1, RRV_M_TICK       ; (SHL's screen keys: F2-F6, F9, F10, 19.12.2)
    db 0FFh

; os88real.inc's list: every word below that holds a segment, and its bank
rr_rlist:
%assign rr_i 0
%rep RR_NWORD
    dw rr_segd + rr_i * 2
 %assign rr_i rr_i + 1
%endrep
%assign rr_i 0
%rep RR_NSLOT
    dw rr_segc + rr_i * 2
 %assign rr_i rr_i + 1
%endrep
    dw rr_tsseg                 ; THE TOPIC STORE (19.11.2)
    dw rr_ckds                  ; THE COMPOSER'S HOME (13.2.1), data and code
    dw rr_ckcs
    dw rr_mseg                  ; (23.20) THE MISSION SEGMENT
    dw 0
rr_rlist_bank:
    times RR_NWORD + RR_NSLOT + 4 dw 0

; THE PART TABLE (SPEC.md 20.12). The carve is the slots and the shared
; segments - all scratch, so launch reads no part at all and a refusal costs
; no disk - and every module is a lazy row the spine reads for itself.
    OS88_PARTS_BEGIN RR_ROW_ENC + 1
      OS88_PART OP_SEG, OP_ZERO, RR_CARVE_KB        ; 0  THE CARVE (2.5): THE
                                                    ;    MODULE BLOCK, THE
                                                    ;    ADAPTER'S BLOCK, STATE,
                                                    ;    SCENE, MODELS, THE
                                                    ;    TOPIC STORE, cut at
                                                    ;    paragraphs
%ifdef RR_DEBUG
      OS88_PART OP_SEG, OP_LAZY | OP_COMP | OP_SELF ; build/rrdbg.bin (DEBUG)
%endif
      OS88_PART OP_SEG, OP_LAZY | OP_SELF | OP_BIG  ; THE EVERYTHING PART (7.6,
                                                    ; rrgroup.py every)
      OS88_PART OP_ASSET, OP_LAZY | OP_SELF | OP_BIG ; THE KITS (rrgroup.py kits)
%rep RR_NWT                                         ; THE WINDOW'S PICTURE (15.11):
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP | OP_SELF ; colour, mono tall, mono
%endrep                                             ; short, read into a claim of
                                                    ; the window's (rr_wtget)
      OS88_PART OP_ASSET, OP_LAZY | OP_SELF | OP_BIG ; THE ENCOUNTER PACK (23.14.2:
                                                    ; already LZB within, so not
                                                    ; OP_COMP; read a set at a time
                                                    ; by its own 32-bit offsets -
                                                    ; OP_BIG since m41-m68 took it
                                                    ; past 65,024 bytes, 23.17.7)
    OS88_PARTS_END

; --- bss: the parts standard's words first, ours after them ------------------
%assign RR_BSSN OP_BSS
%macro RRVAR 2
%1 equ os88_image_end + RR_BSSN
 %assign RR_BSSN RR_BSSN + (%2)
%endmacro
RR_NREQ     equ 4
RR_NKEY     equ 8               ; keys a frame may queue for the mode module
RRVAR rr_win, 2
RRVAR rr_abon, 1
RRVAR rr_hookon, 1              ; the hook counts only while this is set
RRVAR rr_quit, 1
RRVAR rr_n, 1                   ; ticks left of this frame's catch-up
RRVAR rr_periods, 2             ; rate periods the hook has counted
RRVAR rr_sskip, 2               ; the sound's periods since SERVICE's last call
RRVAR rr_stk, 2                 ; ...and the simulation's tick at that call
RRVAR rr_ssleep, 2              ; ...the ones it said it may sleep through
RRVAR rr_swseg, 2               ; its WAKE WORD: rr_segd's offset of the
RRVAR rr_swoff, 2               ;   segment (0FFFFh none), the word's offset
RRVAR rr_wptr, 4                ; ...and as a far pointer (rr_wakeptr)
RRVAR rr_info, RRI_SIZE         ; THE INFO RECORD (RRSV_INFO): the door's
rr_sndf     equ rr_info + RRI_SND   ; RRSNI_*: what sound there is, the claim
rr_fmkind   equ rr_info + RRI_FM    ; SND_OPL2 / SND_OPL3
RRVAR rr_clk, 2                 ; the rate hook's periods, for rr_clock
RRVAR rr_tout, 4                ; the clock when X1's last tap returned
RRVAR rr_tnow, 4                ; ...and when this one was called
RRVAR rr_tsnd, 2                ; the sound service's counts since that
RRVAR rr_ts0, 2                 ; ...and the clock's low word as one began
RRVAR rr_inp, 2                 ; the tick's input word
RRVAR rr_omode, 1               ; the mode rr_setmode left
RRVAR rr_kn, 1                  ; keys queued for the mode modules (RRSV_KEY)
RRVAR rr_kc, 3                  ; ...how many of them slot M1 has read, M3, M4
RRVAR rr_kfl, 2                 ; this frame: db the mode's RRMF_*, db rr_slnv's
                                ; offset of the queue's owner's id
RRVAR rr_kq, RR_NKEY * 2 + RR_NKEY * 2  ; (and the tail rr_input's move reads)
RRVAR rr_dpm, 1                 ; the door ran protected (kern_mega)
RRVAR rr_dfon, 1                ; a write kept for the bracket's exit...
RRVAR rr_dfidx, 2               ; ...rr_segd's offset of its segment word
RRVAR rr_dfoff, 2
RRVAR rr_dfcnt, 2
RRVAR rr_dfname, 13
RRVAR rr_scs, 2                 ; our own code and data segments, as we run
RRVAR rr_sds, 2
RRVAR rr_segd, RR_NWORD * 2     ; data segments: the slots, then the shared
RRVAR rr_segc, RR_NSLOT * 2     ; the slots' code selectors
RRVAR rr_slnv, RR_NSLOT * 2     ; per slot: db verbs (0 = empty), db id
RRVAR rr_slctx, RR_NSLOT * 2    ; ...and its context block's offset
RRVAR rr_links, 20              ; RRC_LNAV, RRC_LSTN, RRC_LFLT, RRC_LSCR as rr_bindall writes them
RRVAR rr_geom, RRG_SIZE         ; the adapter geometry record, the master
RRVAR rr_gen, 1
RRVAR rr_cross, 1               ; boundary crossings this frame
RRVAR rr_tapn, 1
RRVAR rr_mi, 1
RRVAR rr_nreq, 1
RRVAR rr_reqi, 1
RRVAR rr_ld_id, 1
RRVAR rr_ld_slot, 1
RRVAR rr_ld_row, 2              ; its rr_mdir row
RRVAR rr_ld_cap, 2
RRVAR rr_tapv, 2
RRVAR rr_lp, 2
RRVAR rr_mrow, 2
RRVAR rr_ltick, 2
RRVAR rr_lframe, 2
RRVAR rr_vtry, 2
RRVAR rr_caps, 2
RRVAR rr_alt, RR_NSLOT          ; by slot: of its ALTERNATES (RRMC_ALT), the
rr_vid      equ rr_alt + RRS_V  ; id this machine loads - slot V's (VID, VP)
rr_r3id     equ rr_alt + RRS_W2 ; and slot W2's R3D build, by format; 0 none
RRVAR rr_pwin, 2                ; RRSV_SEGAT's window (kern_mega PM), 0 none
RRVAR rr_lflip, 4               ; RRSV_LATCH: the clock at the last RRP_NOW
RRVAR rr_vt, 4                  ; flip, a retrace's (the anchor), the period
RRVAR rr_vper, 2                ; (0 not measured), none to be had, and a
RRVAR rr_vnone, 1               ; flip pending
RRVAR rr_lpend, 1
RRVAR rr_sres, RR_NSLOT         ; by slot: the module whose image it holds
                                ; as its EXIT left it (7.4); 0 none (a host
                                ; reads it through RRDB_SRES)
RRVAR rr_dbs, 2                 ; rr_dapply: the delta's base's segment (7.5)
RRVAR rr_want, 1                ; the module a load inside the bracket missed
%if RR_WATCH
RRVAR rr_wdrc, 2                ; THE WATCHDOG's pen: db the text row, db the column
RRVAR rr_wdgl, 8                ; ...and the glyph it puts (19.10.10)
RRVAR rr_wdi, 2                 ; idle frame-loop waits in a row (19.10.10.1)
RRVAR rr_wdmk, 1                ; row 0's mark: 'D', 'T' or 'H'
%endif
RRVAR rr_gn, 1                  ; rr_gread (7.6): the entries left,
RRVAR rr_gph, 1                 ; ...the section ('A', 'I'),
RRVAR rr_gwk, 1                 ; ...the KIT wanted, SECTION A wanted
RRVAR rr_gwa, 1                 ; (a word: rr_gwk's),
RRVAR rr_gop, 1                 ; ...1 = rr_gbar's OSAPI_FS_OP is ours to end,
RRVAR rr_gtot, 4                ; ...and the bytes it declared (7.6.10),
RRVAR rr_gent, 2                ; ...the entry (rr_gtab, rr_ktab),
RRVAR rr_gsa, 2                 ; ...section A's next, in rr_gseg,
RRVAR rr_gseg, 2                ; ...the read's segment,
RRVAR rr_gslk, 2                ; ...the head slack, the bytes to arrive, the
RRVAR rr_gend, 4                ; read, the run's own (32 bits),
RRVAR rr_glen, 4
RRVAR rr_glen2, 4
RRVAR rr_goff, 4                ; ...the read's offset in the file,
RRVAR rr_gblk, 2                ; ...THE MODULE BLOCK's first slot, the read's
RRVAR rr_gpara, 2               ; paragraph in it, the next chunk's, the
RRVAR rr_gcur, 2                ; bytes read, this chunk's,
RRVAR rr_gdone, 4
RRVAR rr_gchk, 2
RRVAR rr_gsrc, 2                ; ...and a stream, DS:SI
RRVAR rr_gsi, 2
RRVAR rr_gtmp, RRGE_SIZE        ; ...section A's entry, copied,
RRVAR rr_gtab, RR_GMAX * RRGE_SIZE ; ...THE IMAGE's and its modules', copied
RRVAR rr_kp0, 2                 ; THE KIT: its run's first paragraph,
RRVAR rr_kdlv, 2                ; ...a delta's bytes waiting in V for its
RRVAR rr_kdlw, 2                ; base, in W2 (0 none)
RRVAR rr_kok, 1                 ; this machine's KIT expanded (7.6)
RRVAR rr_dok, 1                 ; THE EVERYTHING PART's data had (7.6)
RRVAR rr_ckrow, OP_ROW          ; rr_ckrd: the composer's own row
RRVAR rr_ckds, 2                ; THE COMPOSER'S HOME: data, code (13.2.1)
RRVAR rr_ckcs, 2
RRVAR rr_mseg, 2                ; (23.20) THE MISSION SEGMENT: the home + RRE_ESEG
RRVAR rr_bcapv, 2               ; THE ADAPTER'S BLOCK as cut (2.4): slot
RRVAR rr_bcapw, 2               ; V's bytes, W2's, the composer's home's
RRVAR rr_bcapk, 2
RRVAR rr_bcutid, 1              ; ...for this machine (its R3D id; 0 none)
RRVAR rr_ckreq, 1               ; the bracket asked the door for the composer
RRVAR rr_f7, 1                  ; F7 held at the last frame (RRDF_FPS)
RRVAR rr_thra, 1                ; the throttle's setting asked: 0 none, 1 A
                                ; (to 0), 2 D (to the top) - 19.12.1
RRVAR rr_thrw, 1                ; the bit rr_input pressed for it last frame
RRVAR rr_ckmb, RR_CKM_N * 8     ; rr_ckmsg's glyphs
RRVAR rr_ckmv, 1                ; rr_ckon drew it (rr_ckoff takes it off)
RRVAR rr_npv, 1                 ; in rr_video's rr_npool (23.19.13)
RRVAR rr_tfail, 1               ; a topic this door could not read (19.11)
RRVAR rr_tsseg, 2               ; THE TOPIC STORE's segment (19.11.2)
RRVAR rr_tokb, (RRK_N + 7) / 8  ; ...a bit a topic it holds (19.11.5)
RRVAR rr_twant, 1               ; a topic RRSV_TOPIC sent the door for...
RRVAR rr_tland, 1               ; ...and its caller's landing byte
RRVAR rr_redo, 1                ; ...and the bracket is left for it: the
RRVAR rr_emode, 1               ; RETURN DOOR, into this mode
RRVAR rr_kind, 2
RRVAR rr_seed, 2
RRVAR rr_req, (RR_NREQ + 1) * 2   ; (and rr_optset's one, 5.4)
RRVAR rr_optq, 1                ; an options request is queued
RRVAR rr_fsi, FSI_SIZE
RRVAR rr_fname, 13
RRVAR rr_kmap, KEYMAP_BYTES     ; OSAPI_KEY_MAP's answer, a tick at a time
RRVAR rr_obuf, RR_OFSZ          ; the options file, read or about to be written
RRVAR rr_sop, 1                 ; RRSV_RUN: the request...
RRVAR rr_sslot, 1               ; ...on this slot (1..9)
RRVAR rr_fu, 4                  ; the fence: the cells usable...
RRVAR rr_hsi, 2                 ; ...and the record, while it walks the hold
RRVAR rr_srec, RRRS_SIZE        ; ONE slot record: CUR's (19.7.4)
RRVAR rr_sfirst, 1              ; the listing's first slot file, + 1
RRVAR rr_sldue, 1               ; RRRQ_LOAD kept for the return door
RRVAR rr_edue, 1                ; RRSV_ENCRD kept for the return door (23.14.3)
RRVAR rr_en, 1                  ; ...its rows left
RRVAR rr_ehead, 2               ; ...the run's RAM's head (an offset in [rr_ckds])
RRVAR rr_erow, 2                ; ...the row being read
RRVAR rr_eslk, 2                ; ...its head slack
RRVAR rr_eneed, 2               ; ...the bytes that must arrive
RRVAR rr_epo, 4                 ; ...the pack's offset in REGULUS.O88
RRVAR rr_epos, 4                ; ...a span's first sector's, in the file (23.19.13)
RRVAR rr_ef, 4                  ; ...its first row's offset in the pack
RRVAR rr_er0, 2                 ; ...the free room behind the sets: where
RRVAR rr_ecap, 2                ;    a span is read, and its whole sectors
RRVAR rr_dvold, 4               ; INT 0's vector as the bracket found it, its
                                ; segment 0 when it was not taken (19.10.11)
RRVAR rr_dvn, 2                 ; divide faults this bracket...
RRVAR rr_dvat, 4                ; ...and where the last one came from, IP:CS
RRVAR rr_enck, 3                ; the chunk the topic window holds (RRK_ENC)
RRVAR rr_ddue, 2                ; a bit a slot: a DELETE a real-mode bracket kept
RRVAR rr_ckp1, 2                ; rr_ckmsg's page 1 segment, 0 page 0 (a Hercules under the composer)
RRVAR rr_wtseg, 2               ; THE WINDOW'S PICTURE (15.11): its claim, 0 none
RRVAR rr_wtrow, 1               ; ...the part row it holds
RRVAR rr_wtno, 1                ; ...set through the door: no picture is read
RRVAR rr_wtpend, 1              ; ...and a paint the door put off
RRVAR rr_wx, 2                  ; the content box at the paint: x, y,
RRVAR rr_wy, 2
RRVAR rr_ww, 2                  ; ...width, height
RRVAR rr_wh, 2
    OS88_BSS RR_BSSN
    OS88_IMAGE_END
%if (OS88_IMAGE_SIZE + OS88_BSS_SIZE) > 65536
 %error "THE SPINE NO LONGER FITS ITS SEGMENT: it holds nothing game-specific - move the routine to a module (docs/REGULUS-SPEC.md 2)"
%endif
