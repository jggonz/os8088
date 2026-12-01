; =============================================================================
; os8088 - apps/wallimp/wallimp.asm
;
; WALLIMP (SPEC.md 136.12.6-136.12.9): a PNG or a JPEG becomes the desktop's
; wallpaper. Browse... in the Control Panel launches it with the picture as
; its document; launched empty it asks for one. It decodes with PiXEL's OWN
; decoder source - apps/pixel/pxpng.asm and pxjpeg.asm, assembled a second
; time as this package's lazy parts 0 and 1 (`-DPXP_BG=170`) - and never runs
; PiXEL: the Browser's SPEC.md 71.30 pattern, with the package image as the
; host as PiXEL's resident is (106.5). The words a decoder reads through DS
; are the block between wi_pxhost and wi_pxhend in the bss below, which
; tools/brpxlink.py --block writes out as $(BUILD)/wimp/pxlink.inc.
;
; THE SHAPE (136.12.6). The UI task does every file call, one W_ONWAKE turn
; a step, so Cancel and the close box are heard between any two: the size,
; the head and its signature, the part, HEAD, the claims, then the file read
; WHOLE into at most three claims 16 KB a turn. The worker runs DECODE, the
; parts streaming the file through K_NEXT, and makes the tile; a wake applies
; it through the Control Panel's door (OSAPI_DRV_USE, DRVC_WALL) and closes.
;
; NO MASTER IS KEPT (136.12.7). Every master pixel on the sample lattice is
; ADDED into its tile cell's three word sums, and addition does not care about
; order - so K_EMIT's rows, K_SCAT's Adam7 passes and K_COLS's turned bands
; are the same few lines, and the picture is never held whole.
; =============================================================================

%include "os88api.inc"
%include "pxpart.inc"                   ; the part ABI (PXK_*, PXS_*, PXD_*)
%include "pxrec.inc"                    ; PXR_SZ, PXF_*

    OS88_HEADER 'Wallpaper', wi_entry, OS88_F_ICON | OS88_F_PARTS, OS88_HIGH | OS88_HIGHMEM
                                    ; the worker's stack class is the default,
                                    ; the largest: it runs PiXEL's decoders,
                                    ; which PiXEL runs on its own default one

    ; THE ICON IS NOT DECORATION (SPEC.md 136.12.8): an ICONLESS package never
    ; takes an icon-store row, so every listing of the folder it lives in -
    ; util360's root, SYSTEM\ - read its header again, one int 13h a visit
    ; (SPEC.md 54.7.6.1). With a body, the disk's warm ASSOC.DAT answers it.
    ; A brick tile in a frame: sixteen MASK rows, then sixteen DATA rows
    OS88_ICON16
    times 16 dw 0xFFFF
    dw 0xFFFF    ; ################
    dw 0x8001    ; #..............#
    dw 0xBFFD    ; #.############.#
    dw 0xA225    ; #.#...#...#..#.#
    dw 0xA225    ; #.#...#...#..#.#
    dw 0xBFFD    ; #.############.#
    dw 0xA885    ; #.#.#...#....#.#
    dw 0xA885    ; #.#.#...#....#.#
    dw 0xBFFD    ; #.############.#
    dw 0xA225    ; #.#...#...#..#.#
    dw 0xA225    ; #.#...#...#..#.#
    dw 0xBFFD    ; #.############.#
    dw 0xA885    ; #.#.#...#....#.#
    dw 0xBFFD    ; #.############.#
    dw 0x8001    ; #..............#
    dw 0xFFFF    ; ################
    OS88_ICON16_END

%define OP_WANT_CSEG                ; a part's CODE selector for the far call
%include "os88parts.inc"

; THE DOOR'S NUMBERS (SPEC.md 136.12.4): DRVC_WALL is os88api.inc's. The
; refusal reason the door answers is the kernel's WLR_SAVE (kernel/wallmod.inc),
; which the SDK does not publish, so its value is named here
WI_WLR_SAVE  equ 4

; --- the window (136.12.6): fixed, the same on every adapter -----------------
WI_W        equ 200
WI_H        equ 72
WI_CW       equ WI_W - 2                ; content 198 x 53
WI_CH       equ WI_H - TITLE_H - 1
WI_TX       equ 8                       ; the name's line
WI_TY       equ 6
WI_BX0      equ 8                       ; the bar's frame, content-relative
WI_BY0      equ 21
WI_BX1      equ WI_CW - 9
WI_BY1      equ 30
WI_BARW     equ WI_BX1 - WI_BX0 - 1     ; its inside: 180 px
WI_RDW      equ WI_BARW / 4             ; the file read's share of it
WI_BTW      equ 60                      ; the one button
WI_BTH      equ 15
WI_BTX      equ (WI_CW - WI_BTW) / 2
WI_BTY      equ 36
%if WI_BTY + WI_BTH > WI_CH
%error "WALLIMP's button does not fit its content"
%endif

; --- the steps (136.12.6) ------------------------------------------------------
WS_IDLE     equ 0                       ; launched empty, nothing chosen
WS_HEAD     equ 1                       ; 1-2: the size, the head, the sniff
WS_PART     equ 2                       ; 3-5: the part, HEAD, the claims
WS_READ     equ 3                       ; 6: the file, a piece a turn
WS_DEC      equ 4                       ; 7-9: the worker's, then the door
WS_BYE      equ 5                       ; done, and the toast still up: the
                                        ; window waits it out (WI_TOASTT),
                                        ; because a closing package takes its
                                        ; own toast with it (SPEC.md 59.6)
WI_TOASTT   equ 55                      ; the toast's ticks, ~3 s (TOAST_TICKS)

WI_FCHUNK   equ 64512                   ; a file claim's bytes (126 sectors)
WI_NFILE    equ 3                       ; ...and how many: 189 KB in all
WI_FMAXKB   equ WI_NFILE * WI_FCHUNK / 1024
WI_FLATKB   equ 63                      ; a PACKED file, read whole: one claim
WI_PIECE    equ 16384                   ; the file read's turn
WI_HEADMAX  equ 2048                    ; a head (pxhmore.inc's PH_HEADMAX)
WI_WALMAX   equ 20 + 2048 + 512         ; the largest .WAL (SPEC.md 136.2)
%if WI_FMAXKB != 189
%error "136.12.6 says 189 KB: three file claims of 64,512"
%endif

; -----------------------------------------------------------------------------
; wi_entry - package entry point (SPEC.md 20.2)
; in:  DS = CS = our segment, ES = KERNEL_SEG, SI = the file we came out of
; out: BX = window ptr, CF clear (CF set = abort)
; -----------------------------------------------------------------------------
wi_entry:
    push es
    call op_load                    ; FIRST (os88parts.inc rule 1)
    pop es
    jc .fail
    call OSAPI_ARG_FILE             ; the picture, if Browse sent one
    jc .nodoc
    mov di, px_fname
    mov cx, 12
.cp:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    loop .cp
    mov byte [di], 0
    mov [wi_dir], dx
    mov [wi_vol], bl
    mov byte [wi_st], WS_HEAD
    mov word [wi_btlbl], wi_s_cancel
.nodoc:
    call OSAPI_FILE_HERE            ; home: where every part fetch reads
    mov [wi_hdir], dx               ; WALLIMP.O88 from (os88parts' op_name)
    mov [wi_hvol], bl
    mov si, wi_tpl
    call OSAPI_WM_CREATE
    jc .fail
    mov [wi_win], bx
    OS88_REGION_MOVABLE             ; SPEC.md 66.6.1: our region may move;
                                    ; the worker is restartable at the top of
                                    ; its loop only (wi_worker)
    push bx
    mov ax, bx
    mov bx, wi_btrec
    mov dx, wi_onclick
    call os88ui_btninit
    pop bx
    clc
    ret
.fail:
    stc
    ret

; =============================================================================
; THE WINDOW
; =============================================================================

; wi_paint - W_PAINT: the name, the bar, the button, the About card last.
; Hires the worker and kicks the first wake, once each
wi_paint:
    push si
    mov bx, si
    cmp byte [wi_spawned], 0
    jne .hired
    mov ax, wi_worker
    call OSAPI_TASK_SPAWN           ; the lock is held: a callback
    jc .hired                       ; (refused: the next paint asks again)
    mov byte [wi_spawned], 1
.hired:
    cmp byte [wi_kicked], 0
    jne .kicked
    mov byte [wi_kicked], 1
    call OSAPI_WM_WAKE              ; the first turn: the import, or the dialog
.kicked:
    mov word [wi_shown], 0          ; the content is white: the bar from 0
    call wi_line
    call wi_frame
    call wi_bar
    mov si, bx                      ; (wi_line took SI)
    call wi_place
    mov bx, wi_btrec
    mov al, 1
    call os88ui_btn
    pop si
    cmp byte [wi_btrec + OS88UI_BT_N], 0
    jne .out
    mov bx, si
    mov si, wi_ablines
    call os88ui_about_d             ; the About card, over the content
    mov si, bx
.out:
    ret

; wi_line - the name's line: the picture, or "No picture". BX = window; the
; clip armed. Clobbers AX, CX, DX, SI
wi_line:
    call OSAPI_WM_CONTENT
    mov cx, ax
    add cx, WI_TX
    add dx, WI_TY
    mov si, px_fname
    cmp byte [si], 0
    jne .run
    mov si, wi_s_none
.run:
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    ret

; wi_frame - the bar's frame. BX = window. Clobbers AX, CX, DX
wi_frame:
    push bx
    mov al, CBLACK
    call OSAPI_SET_COLOR
    call OSAPI_WM_CONTENT
    mov cx, ax
    add ax, WI_BX0
    add cx, WI_BX1
    mov bx, dx
    add bx, WI_BY0
    add dx, WI_BY1
    call OSAPI_GFX_FRAME
    pop bx
    ret

; wi_bar - the bar's fill from [wi_shown] to [wi_prog], and nothing else: it
; only grows, so no pixel is written twice. BX = window, the clip armed.
; Clobbers AX, CX, DX
wi_bar:
    mov ax, [wi_prog]
    cmp ax, [wi_shown]
    jbe .out
    push bx
    push si
    mov si, ax
    mov al, CBLACK
    call OSAPI_SET_COLOR
    call OSAPI_WM_CONTENT           ; AX = left, DX = top
    mov cx, ax
    add ax, WI_BX0 + 1
    add ax, [wi_shown]              ; from the first pixel not yet shown...
    add cx, WI_BX0
    add cx, si                      ; ...to the last now owed
    mov bx, dx
    add bx, WI_BY0 + 1
    add dx, WI_BY1 - 1
    mov [wi_shown], si
    call OSAPI_GFX_FILL
    pop si
    pop bx
.out:
    ret

; wi_place - the button's rect, screen coordinates (os88ui's place proc).
; SI = the window. Preserves all
wi_place:
    push ax
    push bx
    push dx
    mov bx, si
    call OSAPI_WM_CONTENT
    add ax, WI_BTX
    add dx, WI_BTY
    mov [wi_rect], ax
    mov [wi_rect + 2], dx
    add ax, WI_BTW - 1
    add dx, WI_BTH - 1
    mov [wi_rect + 4], ax
    mov [wi_rect + 6], dx
    pop dx
    pop bx
    pop ax
    ret

; wi_ondrag / wi_onup - the button's gesture (SPEC.md 13.8): it fires on the
; release. Open... while idle; Cancel otherwise
wi_ondrag:
    mov bx, wi_btrec
    jmp os88ui_btndrag

wi_onup:
    mov bx, wi_btrec
    call os88ui_btnup               ; AX = fired + 1, 0 = slid off
    or ax, ax
    jz wi_ret
    cmp byte [wi_st], WS_IDLE
    je wi_dlg
    cmp byte [wi_st], WS_BYE
    je wi_close                     ; OK: the window goes, and its toast
    ; fall into wi_cancel

; wi_cancel - Cancel or Esc: the UI task's steps end at its next turn; a
; decode is told to stop, and its answer closes the window. All but AX kept
wi_cancel:
    mov byte [wi_cancd], 1
    cmp byte [wi_st], WS_DEC
    jne .wake
    mov byte [wi_abort], 1          ; every service answers PXD_ABORT now
    ret
.wake:
    push bx
    mov bx, [wi_win]
    call OSAPI_WM_WAKE
    pop bx
wi_ret:
    ret

; wi_onkey - Esc is Cancel (and closes an idle window)
wi_onkey:
    cmp al, 27
    jne wi_ret
    cmp byte [wi_st], WS_IDLE
    je wi_close
    cmp byte [wi_st], WS_BYE
    je wi_close
    jmp wi_cancel

; wi_dlg - the Standard File dialog, Open (136.12.6: launched empty). The
; gfx lock is held. Clobbers AX, BX, DI, SI
wi_dlg:
    mov al, FDLG_OPEN
    mov bx, [wi_win]
    mov di, wi_dlgdone
    xor si, si
    call OSAPI_FILE_DLG
    ret


; wi_dlgdone - the dialog's answer (SPEC.md 38.6): AL = the mode, SI = our
; window, DI = the name in the kernel's segment (ES), the folder the user
; chose is current. The gfx lock is held, and our content is ours to repaint
wi_dlgdone:
    mov bx, si
    push si
    mov si, px_fname
    mov cx, 12
.cp:
    mov al, [es:di]
    mov [si], al
    or al, al
    jz .cpd
    inc di
    inc si
    loop .cp
    mov byte [si], 0
.cpd:
    call OSAPI_FILE_HERE            ; the picture's folder: where we stand
    mov [wi_dir], dx
    mov [wi_vol], bl
    mov byte [wi_st], WS_HEAD
    mov word [wi_btlbl], wi_s_cancel
    pop si
    mov bx, si
    call OSAPI_WM_WAKE              ; the import's first turn
    call OSAPI_WM_CLIP_SET
    jc wi_ret
    ; fall into wi_repaint

; wi_repaint - the content white and painted again. SI = BX = the window,
; the clip armed
wi_repaint:
    mov al, CWHITE
    call OSAPI_SET_COLOR
    call OSAPI_WM_CONTENT
    mov bx, dx
    mov cx, ax
    add cx, WI_CW - 1
    add dx, WI_CH - 1
    call OSAPI_GFX_FILL
    jmp wi_paint

; wi_about / wi_onclick - the standard About card (SPEC.md 12.2), Timer's
; shape: the button count is 0 while the card is up
wi_about:
    mov byte [wi_btrec + OS88UI_BT_N], 0
    mov bx, si
    mov si, wi_ablines
    jmp os88ui_about

wi_onclick:
    mov al, 1
    xchg al, [wi_btrec + OS88UI_BT_N]
    cmp al, 1
    jnc .out                        ; no card: the press is not ours
    mov bx, si
    call OSAPI_WM_CLIP_SET
    jc .out
    call wi_repaint
    stc
.out:
    ret

; wi_close - our window goes, once (OSAPI_WM_CLOSE: do not call it twice)
wi_close:
    cmp byte [wi_closing], 0
    jne .out
    mov byte [wi_closing], 1
    push bx
    mov bx, [wi_win]
    call OSAPI_WM_CLOSE
    pop bx
.out:
    ret

; wi_progdraw - the bar's new pixels, from a wake (the UI task, the lock not
; held). Clobbers AX, BX, CX, DX
wi_progdraw:
    mov ax, [wi_prog]
    cmp ax, [wi_shown]
    jbe .out
    cmp byte [wi_btrec + OS88UI_BT_N], 0
    je .out                         ; the About card is over it
    call OSAPI_GFX_LOCK
    mov bx, [wi_win]
    push es
    mov ax, KERNEL_SEG
    mov es, ax
    test word [es:bx + W_FLAGS], 2
    pop es
    jz .un
    call OSAPI_WM_CLIP_SET
    jc .un
    call wi_bar
.un:
    call OSAPI_GFX_UNLOCK
.out:
    ret

; =============================================================================
; W_ONWAKE - the UI task's steps (136.12.6), one a turn
; =============================================================================
wi_onwake:
    cmp byte [wi_closing], 0
    jne .out
    mov al, [wi_st]
    cmp al, WS_DEC
    je wi_s_dec
    cmp al, WS_BYE
    je wi_s_bye
    cmp byte [wi_cancd], 0
    jne .quiet
    cmp al, WS_IDLE
    jne .step
    cmp byte [wi_asked], 0          ; launched empty: the dialog, once
    jne .out
    mov byte [wi_asked], 1
    call OSAPI_GFX_LOCK
    call wi_dlg
    call OSAPI_GFX_UNLOCK
.out:
    ret
.quiet:
    xor si, si
    jmp wi_end
.step:
    cmp al, WS_PART
    je .part
    ja .read
    call wi_s_head
    jmp short .after
.part:
    call wi_s_part
    jmp short .after
.read:
    call wi_s_read
.after:
    jc wi_end                       ; SI = the toast, or 0
    call wi_progdraw
    mov bx, [wi_win]
    call OSAPI_WM_WAKE              ; the next turn
    ret

; wi_end - SI = a toast or 0: say it, give everything back, close
wi_end:
    call wi_free
    or si, si
    jz wi_close                     ; silent: Cancel or the close box
    cmp byte [wi_spawned], 0
    je .now                         ; (no worker to tick the wait: say it and
    push ds                         ; go, which takes the toast too)
    pop es
    mov cx, WI_TOASTT
    call OSAPI_TOAST
    call OSAPI_GET_TICKS
    mov [wi_byet], ax
    mov byte [wi_st], WS_BYE        ; the worker posts the wakes from here on
    mov word [wi_btlbl], wi_s_ok
    call OSAPI_GFX_LOCK             ; the button says OK; nothing else moves
    mov bx, [wi_win]
    push es
    mov ax, KERNEL_SEG
    mov es, ax
    test word [es:bx + W_FLAGS], 2
    pop es
    jz .un
    call OSAPI_WM_CLIP_SET
    jc .un
    mov si, bx
    call wi_place
    mov bx, wi_btrec
    mov al, 1
    call os88ui_btn
.un:
    call OSAPI_GFX_UNLOCK
    ret
.now:
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
    jmp wi_close

; wi_s_bye - WS_BYE's turn: close once the toast has had its time
wi_s_bye:
    call OSAPI_GET_TICKS
    sub ax, [wi_byet]
    cmp ax, WI_TOASTT + 1
    jae wi_close
    ret

; wi_s_dec - the worker's turn: the bar while it works; its answer once the
; job byte is clear; then the door (136.12.6 step 9)
wi_s_dec:
    cmp byte [wi_job], 0
    je .done
    jmp wi_progdraw
.done:
    xor si, si
    cmp byte [wi_cancd], 0
    jne wi_end                      ; Cancel: nothing changed, nothing said
    mov al, [wi_res]
    or al, al
    jz .apply
    call wi_pxdmsg
    jmp wi_end
.apply:
    mov word [wi_prog], WI_BARW
    call wi_progdraw
    call OSAPI_GFX_LOCK             ; the door is a callback's (SPEC.md 117.3)
    push ds
    pop es
    mov si, wi_wal
    mov cx, [wi_wlen]
    mov ax, (DRVU_UP << 8) | DRVC_WALL
    call OSAPI_DRV_USE
    pushf
    push ax
    call OSAPI_GFX_UNLOCK
    pop ax
    popf
    mov si, wi_t_set
    jnc .say
    mov si, wi_t_save
    cmp al, WI_WLR_SAVE
    je .say
    mov si, wi_t_unav
.say:
    jmp wi_end

; wi_pxdmsg - AL = a part's PXD_*: SI = its toast, 0 for a stop. All else kept
wi_pxdmsg:
    xor si, si
    cmp al, PXD_ABORT
    je .out
    mov si, wi_t_big
    cmp al, PXD_BIG
    je .out
    mov si, wi_t_mem
    cmp al, PXD_MEM
    je .out
    mov si, wi_t_unsup
.out:
    ret

; =============================================================================
; STEPS 1-2: the size, the head, the signature (UI task). CF = 1 SI = the
; toast, 0 for none; else the next step is set
; =============================================================================
wi_s_head:
    mov dx, [wi_dir]
    mov bl, [wi_vol]
    call OSAPI_FILE_GOTO_QM
    jc .rd
    push ds
    pop es
    mov si, px_fname
    xor bx, bx
    xor cx, cx
    xor dx, dx
    call OSAPI_FILE_READ            ; THE SIZE PROBE: no room, no data I/O
    jnc .notpic                     ; an empty file
    cmp ax, FERR_BIG
    jne .rd
    cmp dx, WI_FMAXKB
    ja .big
    mov [wi_kb], dx
    call OSAPI_FILE_DFREE           ; BX = sectors a cluster
    jnc .cl
    mov bx, 1
.cl:
    cmp bx, 64
    jae .big                        ; a 32 KB cluster: no head claim holds it
    mov ax, bx
    mov cl, 9
    shl ax, cl
    mov [px_clsz], ax
    mov cx, ax                      ; the head: max(cluster, 2 KB) read, a
    cmp ax, WI_HEADMAX              ; cluster more for ph_more's reads
    jae .t
    mov ax, WI_HEADMAX
.t:
    mov [wi_tcl], ax
    add cx, ax
    mov [px_hcap], cx
    mov ax, cx
    add ax, 15
    mov cl, 4
    shr ax, cl
    call wi_claimd
    jc .mem
    mov [px_hseg], dx
    mov es, dx
    xor bx, bx
    mov cx, [wi_tcl]
    xor ax, ax
    xor dx, dx
    mov si, px_fname
    call OSAPI_FILE_READ_AT         ; DX:AX = the bytes delivered
    jc .rd
    or dx, dx
    jnz .full
    cmp ax, WI_HEADMAX
    jbe .len
.full:
    mov ax, WI_HEADMAX
.len:
    mov [wi_hlen], ax
    call wi_sniff
    jnc .kind
    cmp ax, 8                       ; PACKED on the disk (SPEC.md 20.14)?
    jb .notpic
    cmp word [es:0], 'CZ'
    jne .notpic
    cmp byte [es:3], 0
    jne .notpic
    cmp word [wi_kb], WI_FLATKB     ; ...then whole, expanded, in one claim
    ja .big
    mov ax, [wi_kb]
    mov cl, 6
    shl ax, cl
    call wi_claimd
    jc .mem
    mov [wi_fseg], dx
    mov es, dx
    xor bx, bx
    mov cx, [wi_kb]
    mov cl, 10
    mov ax, [wi_kb]
    shl ax, cl
    mov cx, ax
    xor dx, dx
    mov si, px_fname
    call OSAPI_FILE_READ            ; DX:AX = what it expanded to
    jc .rd
    or dx, dx
    jnz .big
    mov [wi_flen], ax
    mov [wi_fsize], ax
    mov byte [wi_fn], 1
    mov byte [wi_packed], 1
    call wi_hfree
    mov es, [wi_fseg]
    call wi_sniff
    jc .notpic
.kind:
    mov [wi_kind], al
    mov byte [wi_st], WS_PART
    clc
    ret
.notpic:
    mov si, wi_t_notpic
    stc
    ret
.big:
    mov si, wi_t_big
    stc
    ret
.mem:
    mov si, wi_t_mem
    stc
    ret
.rd:
    mov si, wi_t_read
    stc
    ret

; wi_sniff - ES:0 = AX bytes of the file's start: CF = 0 AL = 0 a PNG, 1 a
; JPEG, by the SIGNATURE (SPEC.md 71.30's); CF = 1 neither. AX kept on CF = 1
wi_sniff:
    cmp ax, 8
    jb .no
    cmp word [es:0], 0x5089         ; 89 50 4E 47 0D 0A 1A 0A
    jne .jpeg
    cmp word [es:2], 0x474E
    jne .no
    cmp word [es:4], 0x0A0D
    jne .no
    cmp word [es:6], 0x0A1A
    jne .no
    xor al, al
    ret
.jpeg:
    cmp word [es:0], 0xD8FF         ; FF D8 FF
    jne .no
    cmp byte [es:2], 0xFF
    jne .no
    mov al, 1
    ret
.no:
    stc
    ret

; wi_claimd - AX paragraphs a DISK may write into (512-aligned): CF = 0 DX
; = it. wi_claimc - the same where only the CPU writes. BX, CX kept
wi_claimd:
    push bx
    mov bl, MEMP_CLAIM
    jmp short wi_claim
wi_claimc:
    push bx
    mov bl, MEMP_CLAIM | MEMP_CPU
wi_claim:
    call OSAPI_MEM_P
    pop bx
    ret

; wi_hfree - the head claim back, if it is held. All kept
wi_hfree:
    push dx
    xor dx, dx
    xchg dx, [px_hseg]
    or dx, dx
    jz .out
    call OSAPI_MEM_FREE
.out:
    pop dx
    ret

; wi_free - every claim back, and the part (wi_end). All but flags kept
wi_free:
    push ax
    push bx
    push dx
    call wi_hfree
    mov bx, wi_segs
.f:
    xor dx, dx
    xchg dx, [bx]
    or dx, dx
    jz .n
    call OSAPI_MEM_FREE
.n:
    inc bx
    inc bx
    cmp bx, wi_segs + 2 * WI_NSEGS
    jb .f
    xor al, al
    xchg al, [wi_held]
    or al, al
    jz .out
    dec al
    call op_drop
.out:
    pop dx
    pop bx
    pop ax
    ret

; =============================================================================
; STEPS 3-5: the part, HEAD, the geometry and the claims (UI task)
; =============================================================================
wi_s_part:
    mov dx, [wi_hdir]               ; the part is read out of WALLIMP.O88, in
    mov bl, [wi_hvol]               ; the folder it was launched from
    call OSAPI_FILE_GOTO_QM
    mov al, [wi_kind]
    call op_fetch                   ; toasts its own refusal
    pushf
    mov dx, [wi_dir]
    mov bl, [wi_vol]
    call OSAPI_FILE_GOTO_QM         ; back where the picture is
    popf
    jnc .got
    xor si, si
    stc
    ret
.got:
    mov al, [wi_kind]
    inc ax
    mov [wi_held], al
    mov al, PXF_PNG                 ; (the record's format, as the Browser's)
    cmp byte [wi_kind], 0
    je .fmt
    mov al, PXF_JPEG
.fmt:
    mov [px_cur + PXR_FMT], al
    cmp byte [wi_packed], 0
    jne .flat
    mov ax, [px_hseg]               ; read in place: ph_more reads the later
    mov [px_k + PXK_HSEG], ax       ; heads itself (px_rflat 0)
    mov ax, [wi_hlen]
    mov [px_k + PXK_HLEN], ax
    mov ax, [wi_kb]                 ; PXK_FSZ: the KB bound, x 1,024
    mov dx, ax
    mov cl, 6
    shr dx, cl
    mov cl, 10
    shl ax, cl
    jmp short .fsz
.flat:
    mov byte [px_rflat], 1          ; packed: the file whole, in memory
    mov ax, [wi_fseg]
    mov [px_flatseg], ax
    mov [px_k + PXK_HSEG], ax
    mov ax, [wi_fsize]
    mov [px_flatlen], ax
    mov [px_k + PXK_HLEN], ax
    xor dx, dx
.fsz:
    mov [px_k + PXK_FSZ], ax
    mov [px_k + PXK_FSZ + 2], dx
    mov bx, PXV_HEAD
    call wi_pcall                   ; CF = 1 AX = a PXD_*
    call wi_hfree                   ; (flags kept)
    jnc .head
    call wi_pxdmsg
    stc
    ret
.head:
    call wi_geom
    mov si, wi_t_unsup
    jc .no
    call wi_claims
    mov si, wi_t_mem
    jc .no
    cmp byte [wi_packed], 0
    jne wi_go                       ; packed: the file is already here
    mov byte [wi_st], WS_READ
    clc
    ret
.no:
    stc
    ret

; wi_go - the decode to the worker: the job byte set LAST. CF = 1 SI = the
; toast when there is no worker to give it to
wi_go:
    mov si, wi_t_mem
    cmp byte [wi_spawned], 0
    stc
    je .out
    mov word [wi_prog], WI_RDW
    mov byte [wi_st], WS_DEC
    mov byte [wi_job], 1
    clc
.out:
    ret

; wi_pcall - BX = a vector of the part [wi_kind]: stamped (PXP_SELF, PXP_PKG,
; PXP_PKGD - pxpart.inc rules 2 and 6) and far-called with DS = ours, DI =
; px_k. CF and AX are its answer. AX, BX, CX, DX, SI, DI clobbered
wi_pcall:
    push bp
    push es
    mov al, [wi_kind]
    call op_seg                     ; the part's DATA segment
    mov es, ax
    mov [es:PXP_SELF], ax
    mov ax, cs
    mov [es:PXP_PKG], ax
    mov ax, ds
    mov [es:PXP_PKGD], ax
    shl bx, 1
    mov ax, [es:PXP_VEC + bx]
    mov [wi_pfar], ax
    mov al, [wi_kind]
    call op_cseg                    ; ...and its CODE selector, for the call
    mov [wi_pfar + 2], ax
    mov di, px_k
    push ds
    call far [wi_pfar]
    pop ds
    pop es
    pop bp
    ret

; =============================================================================
; THE GEOMETRY (SPEC.md 136.12.7): cw, the scale, the master, ch and the crop,
; the two axes' tables, the work claim's layout and the scratch. CF = 1 the
; picture has no scale to decode at
; =============================================================================
wi_geom:
    mov ax, [px_k + PXK_SW]
    mov cx, 64                      ; cw: 64, or the nearest of 8/16/32/64
    cmp ax, 48                      ; ties going up
    jae .cw
    mov cl, 32
    cmp ax, 24
    jae .cw
    mov cl, 16
    cmp ax, 12
    jae .cw
    mov cl, 8
.cw:
    mov [wi_cw], cx
    xor dx, dx                      ; DL = s: a PNG's is 0
    cmp byte [wi_kind], 0
    je .s
    mov dl, 3                       ; a JPEG's: the coarsest offered whose
.try:                               ; master is still cw wide...
    mov bl, dl
    xor bh, bh
    shl bx, 1
    cmp word [px_k + PXK_DSC + bx], 0xFFFF
    je .tn
    mov ax, [px_k + PXK_SW]
    mov cl, dl
    shr ax, cl
    cmp ax, [wi_cw]
    jae .s
.tn:
    dec dl
    jns .try
    xor dl, dl                      ; ...else the finest offered
.f:
    mov bl, dl
    xor bh, bh
    shl bx, 1
    cmp word [px_k + PXK_DSC + bx], 0xFFFF
    jne .s
    inc dl
    cmp dl, 4
    jb .f
    jmp .bad
.s:
    mov [wi_scl], dl
    mov cl, dl
    mov ax, [px_k + PXK_SW]
    shr ax, cl
    mov [wi_mw], ax
    mov si, ax
    mov ax, [px_k + PXK_SH]
    shr ax, cl
    mov [wi_mh], ax
    or ax, ax
    jz .bad
    or si, si
    jz .bad
    ; --- ch, and the crop -------------------------------------------------
    mul word [wi_cw]                ; DX:AX = Mh cw
    push dx
    push ax
    mov ax, 68
    mul si                          ; DX:AX = 68 Mw
    mov bx, ax
    mov cx, dx
    pop ax
    pop dx
    cmp dx, cx
    ja .crop
    jb .round
    cmp ax, bx
    jae .crop
.round:
    mov bx, si
    shl bx, 1
    shl bx, 1
    add ax, bx                      ; + 4 Mw: rounded to the nearest 8
    adc dx, 0
    div si                          ; under 72
    and ax, 0xFFF8
    jnz .ch
    mov al, 8
.ch:
    mov [wi_ch], ax
    mov ax, [wi_mh]
    mov [wi_sr], ax
    mov word [wi_y0], 0
    jmp short .axes
.crop:
    mov word [wi_ch], 64
    mov ax, 64
    xor dx, dx
    div word [wi_cw]
    mul si                          ; sr = Mw x 64 / cw
    mov [wi_sr], ax
    mov bx, [wi_mh]
    sub bx, ax
    shr bx, 1
    mov [wi_y0], bx
.axes:
    mov ax, [wi_cw]
    shl ax, 1
    mov [wi_cw2], ax
    mov ax, [wi_ch]
    shl ax, 1
    mov [wi_ch2], ax
    mov ax, [wi_mw]
    mov cx, [wi_cw]
    mov di, wi_xf
    call wi_axis
    mov [wi_stx], ax
    mov ax, [wi_sr]
    mov cx, [wi_ch]
    mov di, wi_yf
    call wi_axis
    mov [wi_sty], ax
    ; --- the work claim: the row at 0, the cells, the palette --------------
    mov al, 1
    cmp byte [px_k + PXK_RF], RF_RGB
    jne .b1
    mov al, 3
.b1:
    mov [wi_bpp], al
    mov ax, [wi_mw]
    cmp byte [wi_bpp], 3
    jne .rb
    mov cx, ax
    shl ax, 1
    add ax, cx
.rb:
    add ax, 15
    and ax, 0xFFF0
    mov [wi_co], ax
    mov ax, [wi_cw]
    mov cx, 6
    mul cx
    mov [wi_cw6], ax
    mul word [wi_ch]
    add ax, [wi_co]
    mov [wi_po], ax
    add ax, 768 + 15
    mov cl, 4
    shr ax, cl
    mov [wi_wpara], ax
    mov ax, [px_k + PXK_DPARA]      ; the scratch: a PNG's, or a JPEG's at
    cmp byte [wi_kind], 0           ; its scale
    je .dp
    mov bl, [wi_scl]
    xor bh, bh
    shl bx, 1
    mov ax, [px_k + PXK_DSC + bx]
.dp:
    or ax, ax
    jnz .dp1
    inc ax
.dp1:
    mov [wi_dpara], ax
    clc
    ret
.bad:
    stc
    ret

; wi_axis - AX = L, CX = n cells, DI = the axis's tables (first sample a
; word a cell, then past-the-end a word a cell at +128, then the count a
; byte at +256): every cell's samples (136.12.7). out AX = the step
wi_axis:
    push bp
    mov bp, ax
    mov [wi_an], cx
    cmp bp, cx
    jb .up
    mov bx, cx                      ; step = ceil(L / 16 n)
    mov cl, 4
    shl bx, cl
    mov ax, bp
    add ax, bx
    dec ax
    xor dx, dx
    div bx
    mov [wi_astep], ax
    xor si, si                      ; SI = k
.k:
    mov ax, si
    mul bp
    div word [wi_an]                ; AX = floor(k L / n)
    call .ceil
    push ax                         ; its first sample's lattice index
    mul word [wi_astep]
    mov bx, si
    shl bx, 1
    mov [di + bx], ax
    lea ax, [si + 1]
    mul bp
    div word [wi_an]                ; AX = floor((k+1) L / n)
    mov [di + bx + 128], ax
    call .ceil
    pop dx
    sub ax, dx
    mov bx, si
    mov [bx + di + 256], al
    inc si
    cmp si, [wi_an]
    jb .k
    mov ax, [wi_astep]
    pop bp
    ret
.ceil:                              ; AX = ceil(AX / step)
    add ax, [wi_astep]
    dec ax
    xor dx, dx
    div word [wi_astep]
    ret
.up:                                ; an upscale: the nearest one
    xor si, si
.u:
    mov ax, si
    shl ax, 1
    inc ax
    mul bp
    mov bx, [wi_an]
    shl bx, 1
    div bx                          ; floor((2k+1) L / 2n)
    mov bx, si
    shl bx, 1
    mov [di + bx], ax
    inc ax
    mov [di + bx + 128], ax
    mov bx, si
    mov byte [bx + di + 256], 1
    inc si
    cmp si, [wi_an]
    jb .u
    mov ax, 1
    pop bp
    ret

; wi_claims - the scratch, the work claim and the file's claims (step 5),
; each sized before the file is read. CF = 1 one was refused
wi_claims:
    mov ax, [wi_dpara]
    call wi_claimc
    jc .no
    mov [wi_dseg], dx
    mov ax, [wi_wpara]
    call wi_claimc
    jc .no
    mov [wi_wseg], dx
    cmp byte [wi_packed], 0
    jne .ok
    mov ax, [wi_kb]                 ; DX:AX = the bytes still to place
    mov dx, ax
    mov cl, 6
    shr dx, cl
    mov cl, 10
    shl ax, cl
    xor bx, bx
.f:
    mov cx, dx
    or cx, ax
    jz .fd
    mov cx, WI_FCHUNK
    or dx, dx
    jnz .cl
    cmp ax, cx
    jae .cl
    mov cx, ax                      ; the last: to a whole sector
    add cx, 511
    and cx, 0xFE00
.cl:
    sub ax, cx
    sbb dx, 0
    jnc .pos
    xor ax, ax
    xor dx, dx
.pos:
    push ax
    push dx
    mov [wi_fcap + bx], cx
    mov ax, cx
    mov cl, 4
    shr ax, cl
    call wi_claimd
    mov [wi_fseg + bx], dx          ; (0 on a refusal: wi_free skips it)
    jnc .got
    mov word [wi_fseg + bx], 0
.got:
    pop dx
    pop ax
    jc .no
    inc bx
    inc bx
    cmp bx, 2 * WI_NFILE
    jb .f
.fd:
    shr bx, 1
    mov [wi_fn], bl
.ok:
    clc
    ret
.no:
    stc
    ret

; =============================================================================
; STEP 6: the file, 16 KB a turn (UI task)
; =============================================================================
wi_s_read:
    mov bl, [wi_rdc]
    cmp bl, [wi_fn]
    jae .whole
    xor bh, bh
    shl bx, 1
    mov cx, [wi_fcap + bx]
    sub cx, [wi_rdo]
    jnz .some
    inc byte [wi_rdc]               ; this claim is full: the next
    mov word [wi_rdo], 0
    jmp wi_s_read
.some:
    cmp cx, WI_PIECE
    jbe .c
    mov cx, WI_PIECE
.c:
    mov es, [wi_fseg + bx]
    mov bx, [wi_rdo]
    mov ax, [wi_roff]
    mov dx, [wi_roff + 2]
    mov si, px_fname
    mov di, wi_rcur
    call os88_rseq                  ; DX:AX = the bytes delivered
    jc .rd
    add [wi_rdo], ax
    add [wi_roff], ax
    adc word [wi_roff + 2], 0
    mov bl, [wi_rdc]
    xor bh, bh
    shl bx, 1
    add [wi_flen + bx], ax
    push ax
    call wi_rprog
    pop ax
    cmp ax, cx
    jb .whole                       ; short: the file's end
    clc
    ret
.whole:
    mov ax, [wi_roff]
    mov [wi_fsize], ax
    mov ax, [wi_roff + 2]
    mov [wi_fsize + 2], ax
    jmp wi_go
.rd:
    mov si, wi_t_read
    stc
    ret

; wi_rprog - the bar's first quarter, from the bytes read. All kept
wi_rprog:
    push ax
    push cx
    push dx
    mov ax, [wi_roff]
    mov dx, [wi_roff + 2]
    mov cx, 10
.kb:
    shr dx, 1
    rcr ax, 1
    loop .kb
    mov cx, WI_RDW
    mul cx
    mov cx, [wi_kb]
    jcxz .out
    div cx
    cmp ax, WI_RDW
    jbe .p
    mov ax, WI_RDW
.p:
    cmp ax, [wi_prog]
    jbe .out
    mov [wi_prog], ax
.out:
    pop dx
    pop cx
    pop ax
    ret

; =============================================================================
; THE WORKER (SPEC.md 20.6): PiXEL's shape (106.9) - restartable at the top of
; its loop, where it holds nothing, and withdrawn before any job
; =============================================================================
wi_worker:
.top:
    OS88_WORKER_RESTARTABLE wi_worker
    push ds
    pop es
    mov bx, [wi_win]
    call OSAPI_TASK_ALIVE           ; the close box ends us here
    push ax
    xor ax, ax
    call OSAPI_TASK_RESTARTABLE     ; ...withdrawn
    pop ax
    cmp byte [wi_job], 0
    jne .run
    cmp byte [wi_st], WS_BYE        ; the toast's wait: a wake every pass
    jne .sl
    mov bx, [wi_win]
    call OSAPI_WM_WAKE
.sl:
    mov ax, 2
    call OSAPI_TASK_SLEEP
    jmp short .top
.run:
    call wi_wjob                    ; AL = the answer
    push ds
    pop es
    mov [wi_res], al
    mov byte [wi_job], 0            ; LAST
    mov bx, [wi_win]
    call OSAPI_WM_WAKE
    jmp short .top

; wi_wjob - DECODE, then the tile. out AL = 0, or a PXD_*
wi_wjob:
    mov es, [wi_wseg]               ; the cells to zero
    mov di, [wi_co]
    mov cx, [wi_po]
    sub cx, di
    shr cx, 1
    xor ax, ax
    cld
    rep stosw
    cmp byte [px_k + PXK_RF], RF_GREY
    jne .ctx
    mov cx, 256                     ; the greys, as a palette
.g:
    stosb
    stosb
    stosb
    inc al
    loop .g
.ctx:
    mov al, [wi_scl]
    mov [px_k + PXK_SCL], al
    mov ax, [wi_mw]
    mov [px_k + PXK_MW], ax
    mov ax, [wi_mh]
    mov [px_k + PXK_MH], ax
    mov ax, [wi_wseg]
    mov [px_k + PXK_RSEG], ax
    mov ax, [wi_dseg]
    mov [px_k + PXK_DSEG], ax
    mov word [px_k + PXK_SPAL], px_spal
    push ds
    pop es
    mov si, wi_svctab
    mov di, px_k + PXK_SVC
    mov cx, PXS_N
    rep movsw
    mov ax, [wi_fsize]
    mov [px_k + PXK_FSZ], ax
    mov ax, [wi_fsize + 2]
    mov [px_k + PXK_FSZ + 2], ax
    mov byte [wi_nxt], 0
    mov ax, ds
    mov [wi_dsel], ax
    call OSAPI_GET_TICKS
    mov [wi_wtick], ax
    mov bx, PXV_DECODE
    call wi_pcall
    jc .no
    call wi_tile
    xor al, al
    ret
.no:
    or al, al                       ; (a refusal is never 0)
    jnz .r
    mov al, PXD_DATA
.r:
    ret

wi_svctab:
    dw wi_sv_next, wi_sv_emit, wi_sv_scat, wi_sv_tick, wi_sv_pal
    dw wi_sv_cols, wi_sv_ring
%if ($ - wi_svctab) != 2 * PXS_N
%error "wi_svctab does not have PXS_N services"
%endif

; =============================================================================
; THE SERVICES (136.12.6): far-called by the part, each with its own DS
; ([cs:wi_dsel]), answering CF; CF = 1 AX = PXD_ABORT once Cancel is pressed
; =============================================================================

; wi_svok - the close box (OSAPI_TASK_ALIVE) and the cancel: CF = 1 stop.
; DS = ours. All but the flags kept
wi_svok:
    push bx
    mov bx, [wi_win]
    call OSAPI_TASK_ALIVE
    pop bx
    cmp byte [wi_abort], 0
    je .ok
    stc
    ret
.ok:
    clc
    ret

; wi_wprog - AX = the picture's rows done: the bar, and a wake at most every
; three ticks. All kept
wi_wprog:
    push ax
    push bx
    push cx
    push dx
    mov cx, [px_k + PXK_SH]
    jcxz .w
    cmp ax, cx
    jbe .m
    mov ax, cx
.m:
    mov dx, WI_BARW - WI_RDW
    mul dx
    div cx
    add ax, WI_RDW
    cmp ax, [wi_prog]
    jbe .w
    mov [wi_prog], ax
.w:
    call OSAPI_GET_TICKS
    mov bx, ax
    sub ax, [wi_wtick]
    cmp ax, 3
    jb .x
    mov [wi_wtick], bx
    mov bx, [wi_win]
    call OSAPI_WM_WAKE
.x:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; K_NEXT - the next file claim, ES:SI and CX; CF = 1 after the last
wi_sv_next:
    push ds
    mov ds, [cs:wi_dsel]
    call wi_svok
    jc .end2
    push bx
.l:
    mov bl, [wi_nxt]
    cmp bl, [wi_fn]
    jae .end
    inc byte [wi_nxt]
    xor bh, bh
    shl bx, 1
    mov cx, [wi_flen + bx]
    jcxz .l
    mov es, [wi_fseg + bx]
    xor si, si
    pop bx
    pop ds
    clc
    retf
.end:
    pop bx
.end2:
    pop ds
    stc
    retf

; K_RING - neither part calls it: the end
wi_sv_ring:
    stc
    retf

; K_TICK - AX = progress: the bar
wi_sv_tick:
    push ds
    mov ds, [cs:wi_dsel]
    call wi_svok
    jc wi_svab
    call wi_wprog
    pop ds
    clc
    retf

; (the stop's answer, DS still pushed)
wi_svab:
    pop ds
    mov ax, PXD_ABORT
    stc
    retf

; K_PAL - an indexed picture's palette, into the work claim's
wi_sv_pal:
    push ds
    mov ds, [cs:wi_dsel]
    call wi_svok
    jc wi_svab
    cmp byte [px_k + PXK_RF], RF_IDX
    jne .ok
    push cx
    push si
    push di
    push es
    mov es, [wi_wseg]
    mov di, [wi_po]
    mov si, px_spal
    mov cx, 768 / 2
    cld
    rep movsw
    pop es
    pop di
    pop si
    pop cx
.ok:
    pop ds
    clc
    retf

; K_EMIT - master row AX in the row buffer; DX = the progress or FFFFh
wi_sv_emit:
    push ds
    mov ds, [cs:wi_dsel]
    call wi_svok
    jc wi_svab
    push bx
    xor bx, bx                      ; every column
    mov [wi_sx0], bx
    mov [wi_smask], bx
    pop bx
    jmp short wi_rowsv

; K_SCAT - an Adam7 pass's row AX: its pixels at columns CL + k CH
wi_sv_scat:
    push ds
    mov ds, [cs:wi_dsel]
    call wi_svok
    jc wi_svab
    push cx
    mov [wi_sx0], cl
    mov byte [wi_sx0 + 1], 0
    mov cl, ch
    xor ch, ch
    dec cx
    mov [wi_smask], cx
    pop cx
    ; fall into wi_rowsv

; wi_rowsv - EMIT's and SCAT's body: the row buffer's row AX into the cells
; (DS = ours, pushed DS on the stack). DX = the progress or FFFFh
wi_rowsv:
    push ax
    cmp dx, 0xFFFF
    jne .p
    mov dx, ax
    inc dx
.p:
    xchg ax, dx
    call wi_wprog
    xchg ax, dx
    push bx
    mov bx, [wi_wseg]
    mov [wi_pseg], bx
    xor bx, bx
    mov [wi_poff], bx
    mov [wi_xlo], bx
    mov bx, [wi_mw]
    mov [wi_xhi], bx
    pop bx
    call wi_acc
    pop ax
    pop ds
    clc
    retf

; K_COLS - a JPEG's turned band: ES:SI = BX master rows of DX pixels, the
; top-left at row AX, column CX
wi_sv_cols:
    push ds
    mov ds, [cs:wi_dsel]
    call wi_svok
    jc wi_svab
    push ax
    push bx
    push cx
    push si
    push di
    push bp
    mov [wi_pseg], es
    mov [wi_xlo], cx
    mov [wi_xhi], cx
    add [wi_xhi], dx
    xor di, di
    mov [wi_sx0], di
    mov [wi_smask], di
    mov bp, dx                      ; BP = a row's bytes, DI = CX's
    mov di, cx
    cmp byte [wi_bpp], 3
    jne .b
    shl bp, 1
    add bp, dx
    shl di, 1
    add di, cx
.b:
    sub si, di                      ; SI = where column 0 would be
    mov cx, bx
    jcxz .done
.r:
    mov [wi_poff], si
    call wi_acc
    add si, bp
    inc ax
    loop .r
.done:
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    pop ds
    clc
    retf

; =============================================================================
; THE ADDITION (136.12.7): master row AX's pixels on the sample lattice into
; their cells' sums. The pixels are [wi_pseg]:[wi_poff] + x x bpp for x in
; [wi_xlo, wi_xhi), and only those with x >= [wi_sx0] and (x - [wi_sx0]) AND
; [wi_smask] = 0. DS = ours on entry; every register kept
; =============================================================================
wi_acc:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    sub ax, [wi_y0]
    jb .out
    cmp ax, [wi_sr]
    jae .out
    mov bx, ax                      ; BX = py
    mov cx, [wi_sty]
    cmp cx, 1
    je .lat
    xor dx, dx
    div cx
    or dx, dx
    jnz .out                        ; not a sampled row
.lat:
    mov es, [wi_pseg]
    mov ds, [wi_wseg]               ; DS = the cells: ours through CS now
    xor si, si                      ; SI = cy, x 2
.cy:
    cmp si, [cs:wi_ch2]
    jae .out
    cmp [cs:wi_yf + si], bx
    ja .out                         ; the cells below start later still
    cmp bx, [cs:wi_ye + si]
    jae .ncy
    push si
    push bx
    call wi_accrow
    pop bx
    pop si
.ncy:
    inc si
    inc si
    jmp short .cy
.out:
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; wi_accrow - the row into cell row SI / 2 (DS = the work claim, ES = the
; pixels). AX, BX, CX, DX, SI, DI, BP clobbered
wi_accrow:
    mov ax, si
    shr ax, 1
    mul word [cs:wi_cw6]
    add ax, [cs:wi_co]
    mov di, ax                      ; DI = cell (cy, 0)
    xor bp, bp                      ; BP = cx, x 2
.cx:
    cmp bp, [cs:wi_cw2]
    jae .done
    mov bx, [cs:wi_xf + bp]         ; BX = x, DX = the cell's end
    mov dx, [cs:wi_xe + bp]
    cmp dx, [cs:wi_xhi]
    jbe .e
    mov dx, [cs:wi_xhi]
.e:
    cmp bx, [cs:wi_xlo]
    jae .x
    push dx                         ; a band starting later (COLS): its
    mov ax, [cs:wi_xlo]             ; first lattice column
    add ax, [cs:wi_stx]
    dec ax
    xor dx, dx
    div word [cs:wi_stx]
    mul word [cs:wi_stx]
    mov bx, ax
    pop dx
.x:
    cmp bx, dx
    jae .ncx
    mov ax, bx
    sub ax, [cs:wi_sx0]
    jb .nx
    test ax, [cs:wi_smask]
    jnz .nx
    mov si, bx
    cmp byte [cs:wi_bpp], 3
    jne .p1
    shl si, 1
    add si, bx
    add si, [cs:wi_poff]
    xor ah, ah
    mov al, [es:si]
    add [di], ax
    mov al, [es:si + 1]
    add [di + 2], ax
    mov al, [es:si + 2]
    add [di + 4], ax
    jmp short .nx
.p1:
    add si, [cs:wi_poff]
    mov al, [es:si]
    xor ah, ah
    mov si, ax
    shl si, 1
    add si, ax
    add si, [cs:wi_po]
    mov al, [si]
    add [di], ax
    mov al, [si + 1]
    add [di + 2], ax
    mov al, [si + 2]
    add [di + 4], ax
.nx:
    add bx, [cs:wi_stx]
    jmp short .x
.ncx:
    add di, 6
    inc bp
    inc bp
    jmp .cx
.done:
    ret

; =============================================================================
; THE TILE (136.12.7): the cells' averages through the cube and its plans,
; their luminance, and the mono tile; the .WAL in [wi_wal], [wi_wlen] bytes.
; The worker, DS = ours
; =============================================================================
wi_tile:
    push ds
    pop es
    mov di, wi_wal                  ; --- the header ---------------------
    mov ax, 'WA'
    stosw
    mov ax, 'LP'
    stosw
    mov ax, 1                       ; version 1, flags 0
    stosw
    mov al, [wi_cw]
    mov ah, [wi_ch]
    stosw
    mov al, [wi_cw]                 ; mw = cw, mh = ch / 2
    mov ah, [wi_ch]
    shr ah, 1
    stosw
    mov si, px_fname                ; the name: the stem, upper case
    mov cx, 8
.nm:
    lodsb
    cmp al, '.'
    je .pad
    or al, al
    jz .pad
    cmp al, 'a'
    jb .up
    cmp al, 'z'
    ja .up
    sub al, 'a' - 'A'
.up:
    cmp al, ' '
    jb .bad
    cmp al, 0x7E
    jbe .put
.bad:
    mov al, '_'
.put:
    stosb
    loop .nm
    jmp short .res
.pad:
    dec si
    mov al, ' '
    rep stosb
.res:
    xor ax, ax
    stosw                           ; reserved
    ; --- the colour tile, and each cell's luminance kept in its R word -----
    mov es, [wi_wseg]
    mov word [wi_ty], 0
.cyl:
    mov word [wi_tx], 0
.cxl:
    call wi_cell                    ; AL = the colour index
    test byte [wi_tx], 1
    jnz .odd
    mov cl, 4
    shl al, cl
    mov [wi_hold], al
    jmp short .cn
.odd:
    or al, [wi_hold]
    mov [di], al
    inc di
.cn:
    inc word [wi_tx]
    mov ax, [wi_tx]
    cmp ax, [wi_cw]
    jb .cxl
    inc word [wi_ty]
    mov ax, [wi_ty]
    cmp ax, [wi_ch]
    jb .cyl
    ; --- the mono tile: rows 2y and 2y + 1, averaged --------------------
    mov word [wi_ty], 0
.my:
    mov word [wi_tx], 0
.mb:
    xor dl, dl                      ; DL = the byte, DH = its bits
    mov dh, 8
.mx:
    mov ax, [wi_ty]
    shl ax, 1
    push dx
    mul word [wi_cw]                ; (DX is the byte and its count)
    pop dx
    add ax, [wi_tx]
    mov bx, ax
    shl bx, 1
    add bx, ax
    shl bx, 1
    add bx, [wi_co]                 ; ES:BX = cell (x, 2y)
    mov si, [wi_cw6]
    mov al, [es:bx]
    xor ah, ah
    mov cl, [es:bx + si]            ; ...and (x, 2y + 1)
    xor ch, ch
    add ax, cx
    shr ax, 1                       ; AX = l
    mov bx, [wi_ty]
    and bx, 3
    shl bx, 1
    shl bx, 1
    mov cx, [wi_tx]
    and cx, 3
    add bx, cx
    mov cl, [wi_b4 + bx]
    xor ch, ch
    shl cx, 1
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add cx, 8
    cmp cx, ax                      ; lit when l > m x 16 + 8: CF
    rcl dl, 1
    inc word [wi_tx]
    dec dh
    jnz .mx
    mov [di], dl
    inc di
    mov ax, [wi_tx]
    cmp ax, [wi_cw]
    jb .mb
    inc word [wi_ty]
    mov ax, [wi_ch]
    shr ax, 1
    cmp [wi_ty], ax
    jb .my
    sub di, wi_wal
    mov [wi_wlen], di
    ret

; wi_cell - cell ([wi_tx], [wi_ty]): its averaged colour through the cube and
; px_plcube (136.12.7), AL = the palette index; its luminance left in the
; low byte of its R sum. ES = the work claim, DS = ours. DI kept
wi_cell:
    push di
    mov bx, [wi_tx]
    mov al, [wi_xn + bx]
    mov bx, [wi_ty]
    mul byte [wi_yn + bx]
    mov cx, ax                      ; CX = n
    mov ax, [wi_ty]
    mul word [wi_cw6]
    mov di, ax
    mov ax, [wi_tx]
    mov bx, 6
    mul bx
    add di, ax
    add di, [wi_co]                 ; ES:DI = the cell's sums
    mov bx, [wi_ty]                 ; the threshold: tile-local
    and bx, 7
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov ax, [wi_tx]
    and ax, 7
    add bx, ax
    mov al, [px_bayer + bx]
    mov [wi_d], al
    xor si, si                      ; R, G, B: the averages
.av:
    mov ax, cx
    shr ax, 1
    mov bx, si
    add ax, [es:bx + di]
    xor dx, dx
    div cx
    shr si, 1
    mov [wi_rgb + si], al
    shl si, 1
    inc si
    inc si
    cmp si, 6
    jb .av
    ; --- the cube point: R and B in six levels, G in seven ---------------
    mov al, [wi_rgb]
    mov cl, 5
    call wi_q
    mov ah, 7
    mul ah
    mov bl, al                      ; BL = qr x 7
    mov al, [wi_rgb + 1]
    mov cl, 6
    call wi_q
    add al, bl
    mov ah, 6
    mul ah
    mov bl, al                      ; BL = (qr x 7 + qg) x 6
    mov al, [wi_rgb + 2]
    mov cl, 5
    call wi_q
    add bl, al
    xor bh, bh
    mov ax, bx
    shl bx, 1
    add bx, ax                      ; its plan: c1, c2, t
    mov al, [px_plcube + bx]
    mov ah, [wi_d]
    cmp ah, [px_plcube + bx + 2]
    jae .c1
    mov al, [px_plcube + bx + 1]
.c1:
    push ax
    ; --- the luminance, into the R sum's low byte --------------------------
    mov al, [wi_rgb]
    xor ah, ah
    mov cx, 299
    mul cx
    mov bx, ax
    mov si, dx
    mov al, [wi_rgb + 1]
    xor ah, ah
    mov cx, 587
    mul cx
    add bx, ax
    adc si, dx
    mov al, [wi_rgb + 2]
    xor ah, ah
    mov cx, 114
    mul cx
    add ax, bx
    adc dx, si
    mov cx, 1000
    div cx
    mov [es:di], al
    pop ax
    pop di
    ret

; wi_q - AL = a channel, CL = its levels less one (5 or 6), [wi_d] the
; threshold: AL = its level, one up when what is past it beats the threshold.
; AH, CX, DX clobbered
wi_q:
    xor ah, ah
    xor ch, ch
    mul cx                          ; AX = t = v x k
    mov cx, 255
    xor dx, dx
    div cx                          ; AX = t / 255, DX = t mod 255
    push ax
    mov ax, dx
    mov cl, 6
    shl ax, cl
    xor dx, dx
    mov cx, 255
    div cx                          ; AX = 64 (t mod 255) / 255
    cmp al, [wi_d]
    pop ax
    jbe .out
    inc ax
.out:
    ret

wi_b4:      db 0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5

; --- shared source: the threshold table and the cube's shipped plans (PiXEL's
; px_bayer and px_plcube, SPEC.md 106.11). wicube.inc is the Makefile's slice
; of apps/pixel/pxplans.inc from px_plcube: to px_plgrey: - the one table of
; the file's seven WALLIMP reads, 768 of its 3,282 bytes
%include "pxbayer.inc"
%include "wicube.inc"                ; px_plcube alone, cut out of pxplans.inc
%include "os88rseq.inc"

; --- data ------------------------------------------------------------------------
wi_tpl:     dw 220, 140, WI_W, WI_H
            dw wi_ttl, wi_cls
    OS88_CLASS wi_cls, 0, PAINT, wi_paint, ONKEY, wi_onkey, \
               ONCLICK, os88ui_btnclick, ABOUT, wi_about, ONWAKE, wi_onwake, \
               ONMOUSEUP, wi_onup, ONDRAG, wi_ondrag
wi_ttl:     db 'Wallpaper', 0
wi_s_none:  db 'No picture', 0
wi_s_cancel: db 'Cancel', 0
wi_s_open:  db 'Open...', 0
wi_s_ok:    db 'OK', 0
wi_btlbl:   dw wi_s_open
wi_bflags:  dw OS88UI_FILL
    OS88UI_BTNREC wi_btrec, wi_rect, wi_btlbl, wi_bflags, 1, wi_place
wi_ablines:
    dw wi_ab1, wi_ab2, 0
wi_ab1:     db 'Picture to wallpaper', 0
wi_ab2:     db 'PNG and JPG', 0

TOASTSTR wi_t_notpic, 'Not a PNG or JPG'
TOASTSTR wi_t_big, 'Picture too big'
TOASTSTR wi_t_mem, 'Not enough memory'
TOASTSTR wi_t_read, "Can't read the picture"
TOASTSTR wi_t_unsup, 'Picture not supported'
TOASTSTR wi_t_set, 'Wallpaper set'
TOASTSTR wi_t_save, "Can't write system disk"
TOASTSTR wi_t_unav, 'Wallpaper unavailable'

%define OS88UI_ABOUT
%define OS88UI_NOGLYPH
%include "os88ui.inc"

    OS88_PARTS_BEGIN 2
      OS88_PART OP_SEG, OP_COMP | OP_LAZY   ; 0 PNG  (apps/pixel/pxpng.asm)
      OS88_PART OP_SEG, OP_COMP | OP_LAZY   ; 1 JPEG (apps/pixel/pxjpeg.asm)
    OS88_PARTS_END

; =============================================================================
; BSS - an equ chain after the parts standard's own (os88parts.inc)
; =============================================================================
WIB         equ os88_image_end + OP_BSS
wi_win      equ WIB + 0             ; word: our window
wi_dir      equ WIB + 2             ; word: the picture's folder...
wi_vol      equ WIB + 4             ; byte: ...and volume
wi_hvol     equ WIB + 5             ; byte: home's volume...
wi_hdir     equ WIB + 6             ; word: ...and folder (WALLIMP.O88's)
wi_st       equ WIB + 8             ; byte: WS_*
wi_spawned  equ WIB + 9             ; byte: the worker is hired
wi_kicked   equ WIB + 10            ; byte: the first wake is posted
wi_cancd    equ WIB + 11            ; byte: Cancel was pressed
wi_abort    equ WIB + 12            ; byte: ...during a decode: the services
wi_closing  equ WIB + 13            ; byte: OSAPI_WM_CLOSE has been called
wi_shown    equ WIB + 14            ; word: the bar's pixels on the glass
wi_prog     equ WIB + 16            ; word: ...and owed
wi_rect     equ WIB + 18            ; 4 words: the button
wi_asked    equ WIB + 26            ; byte: the dialog has been opened
wi_kind     equ WIB + 27            ; byte: 0 PNG, 1 JPEG: the part
wi_held     equ WIB + 28            ; byte: the part fetched, + 1
wi_packed   equ WIB + 29            ; byte: packed on the disk, read whole
wi_job      equ WIB + 30            ; byte: the worker's job (set LAST)
wi_res      equ WIB + 31            ; byte: ...and its answer
wi_kb       equ WIB + 32            ; word: the KB the file needs
wi_tcl      equ WIB + 34            ; word: the head's read
wi_hlen     equ WIB + 36            ; word: ...and its bytes, 2 KB at most
wi_dsel     equ WIB + 38            ; word: our DS, for the services
wi_pfar     equ WIB + 40            ; dword: a part's vector
wi_segs     equ WIB + 44            ; THE CLAIMS wi_free gives back:
wi_fseg     equ wi_segs             ; 3 words: the file's
wi_dseg     equ wi_segs + 6         ; word: the scratch
wi_wseg     equ wi_segs + 8         ; word: the work claim
WI_NSEGS    equ 5
wi_fcap     equ WIB + 54            ; 3 words: the file claims' bytes...
wi_flen     equ WIB + 60            ; 3 words: ...and what is in them
wi_fn       equ WIB + 66            ; byte: how many
wi_rdc      equ WIB + 67            ; byte: the one being read
wi_rdo      equ WIB + 68            ; word: ...how far into it
wi_roff     equ WIB + 70            ; dword: the file offset
wi_fsize    equ WIB + 74            ; dword: the file's exact size
wi_rcur     equ WIB + 78            ; FSEQ_SIZE: os88_rseq's cursor
wi_nxt      equ WIB + 94            ; byte: K_NEXT's next claim
wi_bpp      equ WIB + 95            ; byte: 3 truecolour, else 1
wi_scl      equ WIB + 96            ; byte: the scale
wi_d        equ WIB + 97            ; byte: wi_cell's threshold
wi_cw       equ WIB + 98            ; word: the tile: cw...
wi_ch       equ WIB + 100           ; word: ...ch
wi_mw       equ WIB + 102           ; word: the master: Mw...
wi_mh       equ WIB + 104           ; word: ...Mh
wi_sr       equ WIB + 106           ; word: its rows used...
wi_y0       equ WIB + 108           ; word: ...from here
wi_stx      equ WIB + 110           ; word: the lattice steps
wi_sty      equ WIB + 112
wi_co       equ WIB + 114           ; word: the cells' offset in the work claim
wi_po       equ WIB + 116           ; word: ...and the palette's
wi_cw6      equ WIB + 118           ; word: a cell row's bytes
wi_cw2      equ WIB + 120           ; word: cw x 2
wi_ch2      equ WIB + 122           ; word: ch x 2
wi_wpara    equ WIB + 124           ; word: the work claim's paragraphs
wi_dpara    equ WIB + 126           ; word: the scratch's
wi_an       equ WIB + 128           ; word: wi_axis's n...
wi_astep    equ WIB + 130           ; word: ...and step
wi_pseg     equ WIB + 132           ; word: wi_acc's pixels...
wi_poff     equ WIB + 134           ; word: ...where column 0 would be
wi_xlo      equ WIB + 136           ; word: ...the columns there
wi_xhi      equ WIB + 138
wi_sx0      equ WIB + 140           ; word: SCAT's first column...
wi_smask    equ WIB + 142           ; word: ...and its step less one
wi_wtick    equ WIB + 144           ; word: the last progress wake
wi_tx       equ WIB + 146           ; word: wi_tile's cell
wi_ty       equ WIB + 148
wi_hold     equ WIB + 150           ; byte: a pending left nibble
wi_rgb      equ WIB + 151           ; 3 bytes: a cell's average
wi_wlen     equ WIB + 154           ; word: the .WAL's bytes
wi_byet     equ WIB + 156           ; word: WS_BYE's start, in ticks
wi_xf       equ WIB + 158           ; THE AXES (wi_axis): X's first samples,
wi_xe       equ wi_xf + 128         ; past-the-ends and counts...
wi_xn       equ wi_xf + 256
wi_yf       equ wi_xf + 320         ; ...and Y's
wi_ye       equ wi_yf + 128
wi_yn       equ wi_yf + 256
wi_wal      equ wi_yf + 320         ; WI_WALMAX: the .WAL
; THE HOST BLOCK (136.12.6): what the decoder parts read through DS, by these
; names - tools/brpxlink.py --block wi_pxhost wi_pxhend writes them out
wi_pxhost   equ wi_wal + WI_WALMAX
px_k        equ wi_pxhost           ; the context, DI on every call
px_cur      equ px_k + PXK_SZ       ; (a PNG marks PXR_KEEP in it)
px_spal     equ px_cur + PXR_SZ     ; the source palette (PXK_SPAL)
px_fname    equ px_spal + 768       ; the picture's 8.3 name, NUL
px_rflat    equ px_fname + 16       ; byte: 1 the file is in memory
px_abort    equ px_rflat + 1        ; (PLANS's alone, below and these four)
px_onworker equ px_rflat + 2
px_hchan    equ px_rflat + 3
px_flatseg  equ px_rflat + 4        ; word: the in-memory file...
px_flatlen  equ px_rflat + 6        ; dword: ...and its bytes
px_hseg     equ px_rflat + 10       ; word: the head claim (0: none)
px_hcap     equ px_rflat + 12       ; word: its capacity
px_clsz     equ px_rflat + 14       ; word: the volume's cluster, bytes
px_win      equ px_rflat + 16
wi_pxplans  equ px_rflat + 18       ; THE NAMES ONLY PLANS READS: PLANS is
px_pal      equ wi_pxplans          ; never called (136.12.6), so they share
px_plan     equ wi_pxplans          ; two bytes the part can name and no
px_mwc      equ wi_pxplans          ; call of ours reaches
px_n0       equ wi_pxplans
px_n1       equ wi_pxplans
px_n2       equ wi_pxplans
px_dv0      equ wi_pxplans
px_dv1      equ wi_pxplans
px_hn       equ wi_pxplans
px_hs1      equ wi_pxplans
px_hmean    equ wi_pxplans
px_hsd      equ wi_pxplans
px_hmin     equ wi_pxplans
px_hmax     equ wi_pxplans
px_tbuf     equ wi_pxplans
%ifdef PKG_MEGA
px_hrun     equ wi_pxplans          ; (the arm's PX_TAILAT, PLANS's too)
%endif
wi_pxhend   equ wi_pxplans + 2
WI_BSS      equ wi_pxhend - WIB
    OS88_BSS OP_BSS + WI_BSS
    OS88_IMAGE_END
