; =============================================================================
; THE RARELY USED UI, IN PART 0 (SPEC.md 71.24, roadmap S3)
; =============================================================================

; --- frame and place the context panel inside the current band --------------
br_cx_ctxshow:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov si, [br_win]
    call far [br_dl_r_measure]
    mov bx, [br_win]
    call OSAPI_WM_CLIP_SET          ; the popup must not paint beyond this window
    jc .clipfail
    cmp byte [br_ctxopen], 0
    je .choose
    mov byte [br_ctxopen], 0
    call br_cx_ctxerase                 ; GFX_FRAME is XOR: erase its whole old box
    call far [br_dl_r_paint_band]       ; replace an existing popup before drawing
    call far [br_dl_r_sbar]             ; the popup must not leave marks on the bar
.choose:
    mov byte [br_ctxkind], 0
    mov byte [br_ctxh], BR_CTXH
    mov word [br_ctxlink], 0FFFFh
    mov word [br_ctximg], 0FFFFh
    ; Resolve the pointer first. A retained text selection must not mask the
    ; link-specific actions when the user right-clicks directly on a link.
.hit:
    mov cx, [br_ctxpx]
    mov dx, [br_ctxpy]
    mov byte [br_hiflag], 0
    call far [br_dl_r_hitofs]
    jc .selection
    cmp byte [br_hiflag], 0         ; a picture's box: Save Image As (71.32)
    je .noimg                       ; - br_build marked the hit cell as one,
    mov bx, [br_hiimg]              ; which a byte of 25 in the document
    cmp bx, 32                      ; cannot fake (a link's nibble can be)
    jae .noimg                      ; (BR_IMGTMAX)
    cmp bx, [br_imgn]
    jae .noimg
    mov [br_ctximg], bx
.noimg:
    call far [br_dl_r_linkat]
    jc .imgonly
    mov [br_ctxlink], ax
    mov byte [br_ctxkind], 1
    mov byte [br_ctxh], BR_CTXH_LINK
    cmp word [br_ctximg], 0FFFFh
    je .measure
    mov byte [br_ctxh], BR_CTXH_LINK + 12 ; a linked picture: a fourth row
    jmp .measure
.imgonly:
    cmp word [br_ctximg], 0FFFFh
    je .selection
    mov byte [br_ctxkind], 3
    mov byte [br_ctxh], BR_CTXH_COPY
    jmp .measure
.selection:
    cmp byte [br_selkind], 0
    je .measure
    mov byte [br_ctxkind], 2
    mov byte [br_ctxh], BR_CTXH_COPY
.measure:
    ; Size each popup from its actual longest label. The old per-kind fixed
    ; widths left a broad empty strip beside short menu text.
    cmp byte [br_ctxkind], 2
    je .measurecopy
    cmp byte [br_ctxkind], 3
    je .measureimg
    cmp byte [br_ctxkind], 1
    je .measurelink
    mov si, br_s_ctxsave
    call OSAPI_FONT_WIDTH
    mov di, ax
    cmp byte [br_viewsrc], 0
    jne .measureclose
    mov si, br_s_ctxview
    call OSAPI_FONT_WIDTH
    jmp .measuremax
.measureclose:
    mov si, br_s_ctxclose
    call OSAPI_FONT_WIDTH
.measuremax:
    cmp ax, di
    jae .measurepad
    mov ax, di
    jmp .measurepad
.measurelink:
    mov si, br_s_ctxopen
    call OSAPI_FONT_WIDTH
    mov di, ax
    mov si, br_s_ctxcopy
    call OSAPI_FONT_WIDTH
    cmp ax, di
    jb .measurelinkdl
    mov di, ax
.measurelinkdl:
    mov si, br_s_ctxdl
    call OSAPI_FONT_WIDTH
    cmp ax, di
    jb .measurelinkim
    mov di, ax
.measurelinkim:
    mov ax, di
    cmp word [br_ctximg], 0FFFFh
    je .measurepad
    mov si, br_s_ctximg
    call OSAPI_FONT_WIDTH
    cmp ax, di
    jae .measurepad
    mov ax, di
    jmp .measurepad
.measureimg:
    mov si, br_s_ctximg
    call OSAPI_FONT_WIDTH
    jmp .measurepad
.measurecopy:
    mov si, br_s_ctxselcopy
    call OSAPI_FONT_WIDTH
.measurepad:
    add ax, BR_CTXPAD
    mov [br_ctxw], al
.place:
    mov cx, [br_ctxpx]
    mov ax, cx
    sub ax, [br_cx]
    jns .xok
    xor ax, ax
.xok:
    add ax, BR_CTXGAP              ; open right of the pointer when possible
    mov bx, [br_cols]               ; the page band ends before the scroll bar
    mov cl, 3
    shl bx, cl
    xor dx, dx
    mov dl, [br_ctxw]
    sub bx, dx
    jns .xmax
    xor bx, bx
.xmax:
    cmp ax, bx
    jbe .xstore
    mov ax, [br_ctxpx]              ; open leftward when the menu would cross
    sub ax, [br_cx]                 ; the viewport's right edge, leaving room
    xor dx, dx
    mov dl, [br_ctxw]
    sub ax, dx
    sub ax, BR_CTXGAP
    jns .xbound
    xor ax, ax
.xbound:
    cmp ax, bx
    jbe .xstore
    mov ax, bx
.xstore:
    mov [br_ctxx], ax
    mov ax, [br_ctxpy]
    sub ax, [br_cy]
    jns .yok
    xor ax, ax
.yok:
    add ax, BR_CTXGAP               ; and below the pointer when it fits
    mov bx, [br_rows]               ; only complete painted rows can erase it
    mov cl, 3
    shl bx, cl
    xor dx, dx
    mov dl, [br_ctxh]
    sub bx, dx
    jns .ymax
    xor bx, bx
.ymax:
    cmp ax, bx
    jbe .yset
    mov ax, [br_ctxpy]
    sub ax, [br_cy]
    sub ax, BR_CTXGAP
    jns .yup
    xor ax, ax
.yup:
    sub ax, [br_ctxh]
    jns .yflip
    xor ax, ax
.yflip:
    cmp ax, bx
    jbe .yset
    mov ax, bx
.yset:
    mov [br_ctxy], ax
.draw:
    mov byte [br_ctxopen], 1
    call br_cx_ctxdraw
.clipfail:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; Draw the selected popup size. Coordinates are relative to the band so the
; window may move without a saved screen rectangle becoming stale.

br_cx_ctxdraw:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov ax, [br_cx]
    add ax, [br_ctxx]
    mov [br_ctxpx], ax
    mov bx, [br_cy]
    add bx, [br_ctxy]
    mov [br_ctxpy], bx
    mov al, CWHITE
    call OSAPI_SET_COLOR
    ; GFX_FILL's callback clip path widens the white rectangle to the clip's
    ; left edge. Paint only the interior rows with explicit bounded spans, so
    ; text before the popup is left untouched. The black frame follows below.
    mov si, [br_ctxpy]
    inc si
    mov di, [br_ctxpy]
    xor ax, ax
    mov al, [br_ctxh]
    dec ax
    add di, ax
.fillrow:
    mov ax, [br_ctxpx]
    inc ax
    mov bx, [br_ctxpx]
    xor cx, cx
    mov cl, [br_ctxw]
    sub cx, 2
    add bx, cx
    mov dx, si
    push si
    push di
    call OSAPI_GFX_HLINE
    pop di
    pop si
    inc si
    cmp si, di
    jb .fillrow
    mov al, CBLACK
    call OSAPI_SET_COLOR
    ; Draw the four menu edges from their explicit endpoints. gfx_frame's
    ; clipped outline was extending its horizontal strips to the clip's left
    ; edge on this callback path, even though the saved popup rect was narrow.
    mov ax, [br_ctxpx]
    mov bx, ax
    xor cx, cx
    mov cl, [br_ctxw]
    dec cx
    add bx, cx
    mov dx, [br_ctxpy]
    call OSAPI_GFX_HLINE
    mov ax, [br_ctxpx]
    mov bx, ax
    xor cx, cx
    mov cl, [br_ctxw]
    dec cx
    add bx, cx
    mov dx, [br_ctxpy]
    xor cx, cx
    mov cl, [br_ctxh]
    dec cx
    add dx, cx
    call OSAPI_GFX_HLINE
    mov ax, [br_ctxpx]
    mov bx, [br_ctxpy]
    mov dx, bx
    xor cx, cx
    mov cl, [br_ctxh]
    dec cx
    add dx, cx
    call OSAPI_GFX_VLINE
    mov ax, [br_ctxpx]
    xor bx, bx
    mov bl, [br_ctxw]
    dec bx
    add ax, bx
    mov bx, [br_ctxpy]
    mov dx, bx
    xor cx, cx
    mov cl, [br_ctxh]
    dec cx
    add dx, cx
    call OSAPI_GFX_VLINE
    mov cx, [br_ctxpx]
    add cx, 2
    mov dx, [br_ctxpy]
    cmp byte [br_ctxkind], 3
    je .onerowimg
    cmp byte [br_ctxkind], 2
    jne .tworow
    add dx, 4
    mov si, br_s_ctxselcopy
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    jmp .out
.tworow:
    add dx, 2
    cmp byte [br_ctxkind], 0
    jne .link
    mov si, br_s_ctxsave
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    mov cx, [br_ctxpx]
    add cx, 2
    mov dx, [br_ctxpy]
    add dx, 14
    cmp byte [br_viewsrc], 0
    jne .close_source
    mov si, br_s_ctxview
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    jmp .out
.close_source:
    mov si, br_s_ctxclose
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    jmp .out
.link:
    mov si, br_s_ctxopen
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    mov cx, [br_ctxpx]
    add cx, 2
    mov dx, [br_ctxpy]
    add dx, 14
    mov si, br_s_ctxcopy
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    mov cx, [br_ctxpx]
    add cx, 2
    mov dx, [br_ctxpy]
    add dx, 26
    mov si, br_s_ctxdl
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    cmp word [br_ctximg], 0FFFFh
    je .out
    mov cx, [br_ctxpx]
    add cx, 2
    mov dx, [br_ctxpy]
    add dx, 38
    jmp short .imgrow
.onerowimg:
    add dx, 4
.imgrow:
    mov si, br_s_ctximg
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; CF=1 always: the popup owns this click, including an outside click which
; dismisses it and lets the next deliberate click start a fresh action.

br_cx_ctxclick:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bx, [br_win]
    call OSAPI_WM_CLIP_SET
    jc .consumed
    mov ax, [br_cx]
    add ax, [br_ctxx]
    cmp cx, ax
    jb .dismiss
    xor bx, bx
    mov bl, [br_ctxw]
    dec bx
    add ax, bx
    cmp cx, ax
    ja .dismiss
    mov ax, [br_cy]
    add ax, [br_ctxy]
    cmp dx, ax
    jb .dismiss
    xor bx, bx
    mov bl, [br_ctxh]
    dec bx
    add ax, bx
    cmp dx, ax
    ja .dismiss
    cmp byte [br_ctxkind], 2
    je .copyselection
    cmp byte [br_ctxkind], 3
    je .saveimg
    mov ax, [br_cy]
    add ax, [br_ctxy]
    add ax, 13
    cmp dx, ax
    jb .first
    cmp byte [br_ctxkind], 1
    jne .second
    add ax, 13
    cmp dx, ax
    jb .second
    add ax, 12
    cmp dx, ax
    jb .third
    cmp word [br_ctximg], 0FFFFh
    jne .saveimg                    ; the fourth row of a linked picture
.third:
    mov al, 2
    jmp .action
.second:
    mov al, 1
    jmp .action
.first:
    xor al, al
.action:
    mov [br_ctxclickitem], al
    mov byte [br_ctxopen], 0
    call br_cx_ctxerase
    call far [br_dl_r_paint_band]
    call far [br_dl_r_sbar]
    cmp byte [br_ctxkind], 0
    jne .link
    cmp byte [br_ctxclickitem], 0
    jne .source
    call far [br_dl_r_saveas]
    jmp .consumed
.source:
    call br_cx_srctoggle
    jmp .consumed
.link:
    cmp byte [br_ctxclickitem], 2
    je .download
    cmp byte [br_ctxclickitem], 0
    jne .copylink
    mov ax, [br_ctxlink]
    call far [br_dl_r_follow]
    jmp .consumed
.copylink:
    call br_cx_ctxcopylink
    jmp .consumed
.download:
    mov ax, [br_ctxlink]
    call br_dlx_link
    jmp .consumed
.copyselection:
    mov byte [br_ctxopen], 0
    call br_cx_ctxerase
    call far [br_dl_r_paint_band]
    call far [br_dl_r_sbar]
    call br_copyselection
    jmp .consumed
.saveimg:                           ; Save Image As: the Download Manager on
    mov byte [br_ctxopen], 0        ; the picture's own URL (71.32)
    call br_cx_ctxerase
    call far [br_dl_r_paint_band]
    call far [br_dl_r_sbar]
    mov ax, 0FFFEh
    call br_dlx_link
    jmp .consumed
.dismiss:
    mov byte [br_ctxopen], 0
    call br_cx_ctxerase
    call far [br_dl_r_paint_band]
    call far [br_dl_r_sbar]
.consumed:
    stc
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; GFX_FRAME is an XOR outline. Blank the popup's recorded rectangle before
; repainting the document so no old menu width or edge survives a replacement.

br_cx_ctxerase:
    push ax
    push bx
    push cx
    push dx
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov ax, [br_cx]
    add ax, [br_ctxx]
    mov bx, [br_cy]
    add bx, [br_ctxy]
    mov cx, ax
    xor dx, dx
    mov dl, [br_ctxw]
    dec dx
    add cx, dx
    mov dx, bx
    xor ax, ax
    mov al, [br_ctxh]
    dec ax
    add dx, ax
    call OSAPI_GFX_FILL
    pop dx
    pop cx
    pop bx
    pop ax
    ret


br_cx_ctxcopylink:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov bx, [br_ctxlink]
    cmp bx, [br_lnkn]
    jae .out
    shl bx, 1
    mov si, [br_lnkoff+bx]
    mov es, [br_lnkseg]
    xor cx, cx
.len:
    cmp cx, BR_UBUF
    jae .put
    cmp byte [es:si], 0
    je .put
    inc si
    inc cx
    jmp .len
.put:
    sub si, cx
    call OSAPI_CLIP_PUT
    jc .out
    mov word [br_nmsg], br_s_copied
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret


; The three below write the records in the URL store, so they refuse (CF=1)
; with no store: br_bmrefresh claims it first, and its refusal is theirs.
; ES is the store on the way out of the first two.
br_cx_bmaddmem:
    cmp word [br_urlseg], 0
    je .full
    mov es, [br_urlseg]
    xor bx, bx
    mov bl, [es:BR_BMCOUNT]
    cmp bl, BR_BMMAX
    jae .full
    mov ax, bx
    mov di, BR_BMRECSZ
    mul di
    add ax, BR_BMREC
    mov di, ax
    mov si, br_bmreqtitle
    cmp byte [si], 0
    jne .title
    mov si, br_bmrequrl
.title:
    mov cx, BR_BMTITLE
    call far [br_dl_r_bcopyz]
    mov ax, bx
    mov di, BR_BMRECSZ
    mul di
    add ax, BR_BMURLBASE
    mov di, ax
    mov si, br_bmrequrl
.url:
    mov cx, BR_BMURL
    call far [br_dl_r_bcopyz]
    inc byte [es:BR_BMCOUNT]
    clc
    ret
.full:
    stc
    ret


br_cx_bmremove:
    mov si, br_bmrequrl
    call far [br_dl_r_bmfindurl]        ; CF=1 with no store as well
    jc .out
    mov es, [br_urlseg]
    mov bx, ax
    inc bx
    cmp bl, [es:BR_BMCOUNT]
    jae .last
    mov ax, bx
    mov di, BR_BMRECSZ
    mul di
    add ax, BR_BMREC
    mov si, ax
    dec bx
    mov ax, bx
    mov di, BR_BMRECSZ
    mul di
    add ax, BR_BMREC
    mov di, ax
    xor ax, ax
    mov al, [es:BR_BMCOUNT]
    sub ax, bx
    dec ax
    mov dx, BR_BMRECSZ
    mul dx
    mov cx, ax
    push ds
    push es
    pop ds                          ; both ends are the store's
    cld
    rep movsb
    pop ds
.last:
    dec byte [es:BR_BMCOUNT]
    clc
    ret
.out:
    ret


br_cx_bmwrite:
    cmp word [br_urlseg], 0
    jne .store
    stc
    ret
.store:
    mov es, [br_urlseg]
    mov si, br_s_bmfile
    mov bx, BR_URLBM
    ; Persist only live records. A fixed-capacity write was 1,477 bytes even
    ; for one bookmark (three sectors on the 360KB disk), keeping the whole OS
    ; in the disk driver's synchronous transfer path for needless I/O.
    xor ax, ax
    mov al, [es:BR_BMCOUNT]
    mov di, BR_BMRECSZ
    mul di
    add ax, BR_BMHEADER
    mov cx, ax
    mov di, br_bmstamp              ; ES:BX the store's image, DI our stamp
    xor ax, ax
    call far [br_dl_r_pagepin]          ; pinned for the call, as br_bmrefresh
    call far [br_dl_r_odwrite]
    call far [br_dl_r_pageunpin]        ; AX and the flags kept
    ret


; --- View Source / Close Source (SPEC.md 71.24) ------------------------------
; The raw source projected into the document claim, a line break as the
; Browser's own D_BR. It reads the source through br_srcptr and writes the
; document through br_obuf and br_flushbuf, so it is right past 64 KiB, in EMS
; and under kern_mega - where it read [br_srcseg]:SI and wrote [br_docseg]:DI
; with 16-bit offsets, sized the document as [br_dockb] << 10 (which wraps at
; 64 KiB) and ignored the source's high word.
;
; The source and the document share EMS's frame, so a chunk of source is read
; with the output buffer EMPTY: a chunk is at most BR_SRCCHUNK bytes, each
; emits at most one, and br_obuf takes 250 before br_put would flush - so
; nothing remaps the frame under ES:SI until the chunk is done and
; br_flushbuf writes it out.
BR_SRCCHUNK equ 248
br_cx_srctoggle:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov ax, [br_srclen]
    or ax, [br_srclen_hi]
    jz .none
    cmp word [br_srcseg], 0
    jne .have
    cmp word [br_srcemshnd], 0
    je .none
.have:
    cmp byte [br_viewsrc], 0
    jne .rendered
    mov byte [br_viewsrc], 1
    mov word [br_doclen], 0
    mov word [br_doclen_hi], 0
    mov byte [br_on], 0
    mov byte [br_docfull], 0
    xor ax, ax                      ; DX:AX = the source position
    xor dx, dx
    xor bl, bl                      ; BL = 1: the last byte was a CR
.chunk:
    cmp dx, [br_srclen_hi]
    jb .more
    ja .endraw
    cmp ax, [br_srclen]
    jae .endraw
.more:
    call far [br_dl_r_flushbuf]     ; empty, before the source is mapped
    cmp byte [br_docfull], 0
    jne .endraw                     ; the document is at its ceiling
    call far [br_dl_r_srcptr]       ; ES:SI, [br_srcwinlen] its end, and
    mov cx, [br_srcwinlen]          ; [br_spoint] the position asked for
    sub cx, si                      ; what the window still reaches
    jbe .endraw                     ; (a refused map reaches nothing)
    cmp cx, BR_SRCCHUNK
    jbe .lim
    mov cx, BR_SRCCHUNK
.lim:
    mov ax, [br_srclen]             ; ...and what the source still has,
    sub ax, [br_spoint]             ; which is at least one here
    mov dx, [br_srclen_hi]
    sbb dx, [br_spoint+2]
    jnz .left                       ; 64 KiB or more: the chunk stands
    cmp ax, cx
    jae .left
    mov cx, ax
.left:
    mov ax, [br_spoint]
    mov dx, [br_spoint+2]
    add ax, cx                      ; the position after this chunk
    adc dx, 0
.byte:
    push ax
    mov al, [es:si]
    inc si
    cmp al, 10
    jne .notlf
    or bl, bl                       ; the LF of a CR LF: one break, which
    mov bl, 0                       ; the CR already put
    jnz .next
    jmp short .line
.notlf:
    mov bl, 0
    cmp al, 13
    jne .notcr
    mov bl, 1
.line:
    mov al, D_BR
    jmp short .emit
.notcr:
    cmp al, 9
    jne .ctl
    mov al, ' '
.ctl:
    cmp al, 32
    jb .replace
    cmp al, 126
    jbe .emit
.replace:
    mov al, '?'
.emit:
    push bx
    mov bl, [br_on]
    xor bh, bh
    mov [bx+br_obuf], al            ; br_put's store, without its flush: the
    inc byte [br_on]                ; chunk cannot fill br_obuf
    pop bx
.next:
    pop ax
    loop .byte
    jmp .chunk
.endraw:
    cmp byte [br_docfull], 0
    jne .ended                      ; br_docensure refused: truncated, and the
    push bx                         ; D_END is the one byte it cannot take
    mov bl, [br_on]
    xor bh, bh
    mov byte [bx+br_obuf], D_END
    inc byte [br_on]
    pop bx
    call far [br_dl_r_flushbuf]
.ended:
    jmp .layout
.rendered:
    mov byte [br_viewsrc], 0
    mov byte [br_parse_started], 0  ; A FRESH PARSE, not a resume: br_parse
    mov byte [br_parse_final], 1    ; resumes at the saved source cursor when
                                    ; this is set, and that cursor is at the
                                    ; END - so Close Source re-parsed nothing
                                    ; and left the raw-source projection as
                                    ; the document, with every form and link
                                    ; record pointing into it
    call far [br_dl_r_parse]
.layout:
    mov word [br_cols], 0
    mov word [br_top], 0
    mov word [br_ptop], 0
    mov si, [br_win]
    call far [br_dl_r_measure]
    call far [br_dl_r_paint_band]
    call far [br_dl_r_sbar]
    call far [br_dl_r_settitle]
    jmp short .out
.none:
    mov word [br_nmsg], br_s_srcnone
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- br_cx_bmcommit - one queued bookmark operation against the records ------
; br_bmservice's commit, after its refresh has read the file and br_bmfindurl
; has set [br_bmsaved] for the queued URL: add or remove, then write.
; out: CF=0 and [br_nmsg] says which; CF=1 failed (br_bmservice re-reads and
; says so). Clobbers AX, BX, CX, DX, SI, DI, ES
br_cx_bmcommit:
    cmp byte [br_bmopwork], 1
    jne .remove
    cmp byte [br_bmsaved], 0
    jne .saved                      ; already in the file: it IS saved, and
    call br_cx_bmaddmem             ; the request's "Saving..." must not stand
    jc .failed
    call br_cx_bmwrite
    jc .failed
.saved:
    mov word [br_nmsg], br_s_bmsaved
    clc
    ret
.remove:
    cmp byte [br_bmsaved], 0
    je .removed                     ; not in the file: it IS removed
    call br_cx_bmremove
    call br_cx_bmwrite
    jc .failed
.removed:
    mov word [br_nmsg], br_s_bmremoved
    clc
    ret
.failed:
    stc
    ret

; --- br_cx_submit - compose the query and say what it would fetch ---------------
; BROWSER-PLAN 7.4. With no transport yet the URL is BUILT and REPORTED rather
; than fetched, which is exactly what 10 step 4 asks for: the encoder is
; checkable by printing the URL a submit would produce.
br_cx_submit:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov [br_submitform], al
    xor ah, ah
    mov bx, ax
    shl bx, 1
    mov si, [br_formtarget+bx]
    mov es, [br_lnkseg]
    mov dl, [br_formowner+bx]
    call far [br_dl_r_targetroute]
    jc .outes
.targetok:
    xor ah, ah
    mov bx, ax
    mov al, [bx+br_fmethods]
    mov [br_post], al               ; one-shot method consumed by br_go
    mov word [br_un], 0
    mov byte [br_url], 0
    mov byte [br_urlcut], 0
    mov byte [br_dest], 1
    cmp byte [br_post], 0
    jne .q
    xor ah, ah
    mov bl, BR_ACTMAX
    mul bl
    mov si, ax
    add si, br_factions             ; this submit button's action, verbatim
.act:
    mov al, [si]
    or al, al
    jz .q
    call far [br_dl_r_uput]
    inc si
    jmp .act
.q:
    cmp byte [br_post], 0
    jne .fields
    mov al, '?'
    call far [br_dl_r_uput]
.fields:
    xor cx, cx                      ; CX = field index
    mov byte [br_pair], 0            ; mapping a dword value also uses DX
.fld:
    cmp cl, [br_fn]
    jae .button
    mov al, cl
    call far [br_dl_r_fld]
    mov al, [br_submitform]
    cmp [bx+FLD_FORM], al
    jne .nextf
    cmp byte [bx+FLD_TYPE], 2
    jb .named
    cmp byte [bx+FLD_LEN], 0
    je .nextf
.named:
    cmp byte [bx+FLD_NAME], 0
    je .nextf
    cmp byte [br_pair], 0
    jz .amp0
    mov al, '&'
    call far [br_dl_r_uput]
.amp0:
    mov byte [br_pair], 1
    push cx
    mov si, bx
    add si, FLD_NAME
.nm:
    mov al, [si]
    or al, al
    jz .eq
    call far [br_dl_r_encb]
    inc si
    jmp .nm
.eq:
    mov al, '='
    call far [br_dl_r_uput]
    cmp byte [bx+FLD_TYPE], 1
    je .choiceval
    cmp byte [bx+FLD_TYPE], 2
    jae .choiceval
.textval:
    mov ax, [bx+FLD_OFS]
    mov dx, [bx+FLD_OFS+2]
    call far [br_dl_r_docmap]
    mov si, di
    mov cl, [bx+FLD_LEN]
    xor ch, ch
.val:
    or cx, cx
    jz .doneval
    mov al, [es:si]
    call far [br_dl_r_encb]
    inc si
    dec cx
    jmp .val
.choiceval:
    mov si, bx
    add si, FLD_VALUE
.cv:
    mov al, [si]
    or al, al
    jz .doneval
    call far [br_dl_r_encb]
    inc si
    jmp .cv
.doneval:
    pop cx
.nextf:
    inc cl
    jmp .fld
.button:                            ; --- the CLICKED submit button, alone ---
    mov al, [br_subhit]             ; 0FFh: Return in a field, no button
    cmp al, 0FFh
    je .hid
    xor ah, ah
    mov bl, BR_SUBSZ
    mul bl
    mov bx, ax
    add bx, br_subs
    mov ax, [bx+SUB_AEND]
    sub ax, [bx+SUB_ASTART]
    mov dx, [bx+SUB_AEND+2]
    sbb dx, [bx+SUB_ASTART+2]
    or dx, dx                       ; one tag is bounded by the source window
    jnz .hid
    mov [br_fattrlen], ax
    mov ax, [bx+SUB_ASTART]
    mov dx, [bx+SUB_ASTART+2]
    call far [br_dl_r_srcptr]           ; remap the retained source after parsing
    mov [br_astart], si
    add si, [br_fattrlen]
    mov [br_aend], si
    mov di, br_a_name
    call far [br_dl_r_getattr]
    jc .hid                         ; an unnamed button is not a control
    cmp byte [br_pair], 0
    jz .bamp0
    mov al, '&'
    call far [br_dl_r_uput]
.bamp0:
    mov byte [br_pair], 1
    mov dx, 1
    call far [br_dl_r_henc]             ; the name, percent-encoded
    mov al, '='
    call far [br_dl_r_uput]
    mov di, br_a_value
    call far [br_dl_r_getattr]
    jc .hid
    call far [br_dl_r_henc]
.hid:
    xor ax, ax
    mov al, [br_submitform]
    mov bx, ax
    shl bx, 1
    mov cx, [br_hnws+bx]
    jcxz .say
    mov bx, BR_HIDMAX
    push dx                          ; preserve scratch across the table index MUL
    mul bx
    pop dx
    mov si, ax
    add si, br_hids
    cmp byte [br_pair], 0
    jz .hloop
    mov al, '&'
    call far [br_dl_r_uput]
    mov byte [br_pair], 1
.hloop:
    jcxz .say
    mov al, [si]
    call far [br_dl_r_uput]             ; already encoded at parse time
    inc si
    dec cx
    jmp .hloop
.say:
    mov byte [br_dest], 0
    cmp byte [br_urlcut], 0
    je .show
    cmp byte [br_post], 0
    jne .posttoo
    mov si, br_s_urltoo
    jmp .too
.posttoo:
    mov si, br_s_datatoo
.too:
    mov byte [br_post], 0
    mov [br_nmsg], si
    mov byte [br_nstate], BN_ERR
    call far [br_dl_r_status]
    pop es
    jmp .out
.show:
    cmp byte [br_post], 0
    jne .posttoast
    call far [br_dl_r_toasturl]     ; (the primary's: its strings are there)
    mov si, br_url
    call br_cx_formresolve
    jmp .resolved
.posttoast:
    call far [br_dl_r_toastpost]
    mov al, [br_submitform]
    xor ah, ah
    mov bl, BR_ACTMAX
    mul bl
    mov si, ax
    add si, br_factions             ; resolve the action without the body/query
    call br_cx_formresolve
.resolved:
    pop es
    jc .clearpost
                                    ; into a page (NET-STACK-PLAN stage D').
                                    ;
                                    ; **RESOLVED FIRST, AND THAT IS NOT
                                    ; OPTIONAL**: a form's action is a URL like
                                    ; any other and is usually RELATIVE -
                                    ; FrogFind's is `/`, so the composed thing
                                    ; is `/?q=...`, which br_split rightly
                                    ; refuses as not-http. The search box could
                                    ; be typed into and never submitted
                                    ; anywhere. One call, the link resolver's,
                                    ; so an action and an href cannot come to
                                    ; disagree about what `/` means
    call far [br_dl_r_targetgo]         ; GET forms can target a composed child
    jmp short .out
.clearpost:
    mov byte [br_post], 0
.out:                               ; br_resolve refused and has already said
    pop di                          ; why on the status line
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.outes:                             ; br_targetroute refused, ES still pushed
    pop es
    jmp short .out

; Resolve a form action against the BASE HREF saved for its owning document.
; The host/path globals are borrowed only for this resolution and restored on
; both success and refusal so later links keep the page's original base.

br_cx_formresolve:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov [br_formsrc], si
    push ds
    pop es
    mov si, br_host
    mov di, br_formhost
    mov cx, BR_HOSTMAX
    cld
    rep movsb
    mov si, br_path
    mov di, br_formpath
    mov cx, BR_PATHMAX
    rep movsb
    mov al, [br_pendingflag]
    mov [br_formpending], al
    mov byte [br_pendingflag], 0
    xor bx, bx
    mov al, [br_submitform]
    xor ah, ah
    mov bx, ax
    mov al, [br_formowner+bx]
    or al, al
    jnz .framebase
    mov si, [br_rootbaseoff]
    jmp short .basecheck
.framebase:
    dec al
    xor bx, bx
    mov bl, al
    shl bx, 1
    mov si, [br_framebaseoff+bx]
.basecheck:
    cmp si, 0FFFFh
    je .resolve
    mov es, [br_lnkseg]
    mov di, br_ubuf
.copybase:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    test al, al
    jnz .copybase
    mov si, br_ubuf
    call far [br_dl_r_split]
    jc .badbase                    ; retained bases should already be valid
.resolve:
    push ds
    pop es                          ; actions and GET URLs live in this package
    mov si, [br_formsrc]
    call far [br_dl_r_resolve]
    pushf
    pop ax
    and ax, 1
    mov [br_formrescf], al
    jmp short .restore
.badbase:
    mov byte [br_formrescf], 1
.restore:
    push ds
    pop es
    mov si, br_formhost
    mov di, br_host
    mov cx, BR_HOSTMAX
    cld
    rep movsb
    mov si, br_formpath
    mov di, br_path
    mov cx, BR_PATHMAX
    rep movsb
    mov al, [br_formpending]
    mov [br_pendingflag], al
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    cmp byte [br_formrescf], 0
    jne .refused
    clc
    ret
.refused:
    stc
    ret

; =============================================================================
; IMAGE MAPS (SPEC.md 71.32): a left click on a picture whose <img> named a
; map. DX:AX = the hit (br_hitofs's); [br_mapx], [br_mapy] the pointer;
; [br_hicell], [br_hislice], [br_hiimg] the cell's place. CF=0 always: the
; click is the map's, whether an area answers it or not. All kept
; =============================================================================
br_cx_mapclick:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    push ax
    push dx
    mov bx, [br_hiimg]
    mov cl, 4
    shl bx, cl
    mov bl, [br_itab + bx + 1]      ; IT_FLG: the border in bits 3..7
    mov cl, 3
    shr bl, cl
%ifdef BR_DEPTH
    and bl, 15                      ; (IF_DEPTH is bit 7)
%endif
    xor bh, bh                      ; BX = the border
    mov al, [br_hicell]             ; x = the cell's pixels in the box, less
    xor ah, ah                      ; the border
    mov cl, 3
    shl ax, cl
    mov si, [br_mapx]
    sub si, [br_cx]
    and si, 7
    add ax, si
    sub ax, bx
    cmp byte [br_pic_kind], VID_CGA
    jne .mapx
    sar ax, 1                       ; two CGA columns per map pixel; keep a negative border
.mapx:
    mov [br_mapqx], ax
    mov al, [br_hislice]
    xor ah, ah
    shl ax, cl
    mov si, [br_mapy]
    sub si, [br_cy]
    and si, 7
    add ax, si
    sub ax, bx
    mov [br_mapqy], ax
    pop dx
    pop ax
    cmp word [br_mapqx], 0
    jl .out                         ; on the border: nothing
    cmp word [br_mapqy], 0
    jl .out
    mov bx, [br_hiimg]
    shl bx, 1
    mov bx, [br_imap + bx]
    cmp bx, 1
    jne .areas
    call far [br_dl_r_linkat]       ; ISMAP: the link it sits in, ?x,y after
    jc .out
    mov byte [br_mapq], 1
    call far [br_dl_r_follow]
    jmp short .out
.areas:                             ; USEMAP: the first area of its map that
    xor cx, cx                      ; holds the point
.a:
    cmp cl, [br_arean]
    jae .out
    mov si, cx
    push cx
    mov cl, 3
    shl si, cl
    pop cx
    add si, br_areas
    cmp [si + AR_MAP], bx
    jne .an
    call br_cx_areain
    jnc .hit
.an:
    inc cx
    jmp .a
.hit:
    mov ax, [si + AR_LNK]
    cmp ax, 0FFFFh
    je .out                         ; nohref: the area answers nothing
    call far [br_dl_r_follow]
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret

; br_cx_areain - DS:SI = an area: CF=0 the point [br_mapqx], [br_mapqy] is
; in it. AX, DX, DI, BP, ES clobbered
br_cx_areain:
    push bx
    push cx
    push si
    mov al, [si + AR_SHP]
    cmp al, 3
    je .yes                         ; default: everything
    mov di, [si + AR_CRD]
    cmp di, 0FFFFh
    je .no
    mov es, [br_lnkseg]
    mov bl, al
    cmp bl, 1
    je .circle
    cmp bl, 2
    je .poly
    ; --- rect: x1, y1, x2, y2, either order
    call br_cx_crd
    jc .no
    mov bx, ax
    call br_cx_crd
    jc .no
    mov cx, ax
    call br_cx_crd
    jc .no
    mov dx, ax
    call br_cx_crd
    jc .no
    mov bp, ax                      ; BX, CX = x1, y1; DX, BP = x2, y2
    mov ax, [br_mapqx]
    call .between                   ; BX <= AX <= DX, either way round
    jc .no
    mov bx, cx
    mov dx, bp
    mov ax, [br_mapqy]
    call .between
    jc .no
.yes:
    clc
    jmp short .out
.no:
    stc
.out:
    pop si
    pop cx
    pop bx
    ret
.between:
    cmp bx, dx
    jle .b1
    xchg bx, dx
.b1:
    cmp ax, bx
    jl .bn
    cmp ax, dx
    jg .bn
    clc
    ret
.bn:
    stc
    ret
.circle:                            ; cx, cy, r: dx^2 + dy^2 <= r^2
    call br_cx_crd
    jc .no
    mov bx, [br_mapqx]
    sub bx, ax
    call br_cx_crd
    jc .no
    mov cx, [br_mapqy]
    sub cx, ax
    call br_cx_crd
    jc .no
    mul ax                          ; DX:AX = r^2 (r >= 0)
    push dx
    push ax
    mov ax, bx
    imul ax
    mov bx, ax
    mov bp, dx                      ; BP:BX = dx^2
    mov ax, cx
    imul ax
    add ax, bx
    adc dx, bp                      ; DX:AX = dx^2 + dy^2
    pop bx
    pop cx                          ; CX:BX = r^2
    cmp dx, cx
    jb .yes
    ja .no
    cmp ax, bx
    jbe .yes
    jmp .no
.poly:                              ; crossings of a ray to the right
    call br_cx_crd
    jc .no
    mov [br_mapx], ax               ; (the click's pointer is spent: these
    call br_cx_crd                  ; two words keep the first vertex)
    jc .no
    mov [br_mapy], ax
    mov bx, [br_mapx]               ; BX, CX = the vertex before
    mov cx, ax
    xor bp, bp                      ; BP bit 0 = inside
.pv:
    call br_cx_crd
    jc .close
    mov dx, ax
    call br_cx_crd
    jc .close
    xchg ax, dx                     ; AX, DX = this vertex
    call .edge
    mov bx, ax
    mov cx, dx
    jmp .pv
.close:
    mov ax, [br_mapx]
    mov dx, [br_mapy]
    call .edge
    test bp, 1
    jnz .yes
    jmp .no
; .edge - the edge (BX, CX) -> (AX, DX): BP ^= 1 when it crosses the ray
; from the point. All but BP kept
.edge:
    push ax
    push bx
    push cx
    push dx
    push si
    mov si, [br_mapqy]
    cmp cx, si                      ; (yi > y) != (yj > y)?
    jg .e1
    cmp dx, si
    jg .ecross
    jmp short .eout
.e1:
    cmp dx, si
    jg .eout
.ecross:                            ; x < (xj - xi)(y - yi) / (yj - yi) + xi
    push bx                         ; xi
    sub ax, bx                      ; xj - xi
    sub si, cx                      ; y - yi
    sub dx, cx                      ; yj - yi (not 0: the test above)
    mov cx, dx
    imul si                         ; DX:AX
    idiv cx                         ; |quotient| <= |xj - xi|
    pop bx
    add ax, bx
    cmp [br_mapqx], ax
    jge .eout
    xor bp, 1
.eout:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; br_cx_crd - ES:DI = coords text: AX = the next number (signed; anything but
; a digit or '-' between them), DI past it. CF=1 none left. Others kept
br_cx_crd:
    push bx
    push cx
    push dx
.sk:
    mov al, [es:di]
    or al, al
    jz .none
    cmp al, '-'
    je .num
    cmp al, '0'
    jb .nx
    cmp al, '9'
    jbe .num
.nx:
    inc di
    jmp .sk
.num:
    xor cx, cx                      ; CL = negative
    cmp al, '-'
    jne .dg
    inc cx
    inc di
.dg:
    xor bx, bx
.d:
    mov al, [es:di]
    sub al, '0'
    cmp al, 9
    ja .end
    inc di
    cmp bx, 4096                    ; clamped: a picture is at most 4,096
    jae .d                          ; wide, and the products stay in range
    xor ah, ah
    push ax
    mov ax, bx
    mov dx, 10
    mul dx
    pop bx
    add bx, ax
    jmp .d
.end:
    cmp bx, 4096
    jbe .sg
    mov bx, 4096
.sg:
    mov ax, bx
    jcxz .ok
    neg ax
.ok:
    clc
    jmp short .out
.none:
    stc
.out:
    pop dx
    pop cx
    pop bx
    ret

; === Save As's write (1.8 size pass): br_saved in the primary is a thunk ===
; -----------------------------------------------------------------------------
; br_saved - Save As's completion proc
; in:  AL:DX = the folder chosen (br_saved's OSAPI_FILE_HERE, its drive and
;      cluster), SI = our window, DI = the chosen name; UI task, gfx lock
;      held, the dialog window already gone
; out: nothing
;
; The name is COPIED before anything else happens: the kernel's buffer is
; valid for this call only (SPEC.md 38.6), and OSAPI_FILE_WRITE is a mount, a
; chain walk and a directory commit between here and reading it.
; -----------------------------------------------------------------------------
br_cx_saved:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov [br_win], si
    mov byte [br_dl_gohome], 1      ; home again at the next part fetch
    cmp byte [es:di], 0
    je .out                         ; cancelled
    call far [br_dl_r_getname]
    mov bl, al                      ; AL:DX = br_saved's bank of the folder
    call OSAPI_FILE_GOTO_QM         ; chosen: the part was read at home, the
    jc .failed                      ; file goes where the user put it
    cmp word [br_srcseg], 0
    jne .plainwrite
    cmp word [br_srcemshnd], 0
    je .out                         ; the page went while the dialog was up
    call br_cx_savesrc
    jc .failed
    mov si, br_s_saved
    mov al, BN_DONE
    jmp short .say
.plainwrite:
.write:
    mov si, br_name
    mov es, [br_srcseg]
    xor bx, bx
    mov cx, [br_srclen]
    mov dx, [br_srclen_hi]          ; **DX:CX IS THE COUNT**, not a 16-bit
    xor ax, ax
    call far [br_dl_r_srcpin]                  ; pinned for the write (br_srcpin's header)
    call OSAPI_FILE_WRITE           ; 32-bit: a 16-bit one here writes whatever
    mov ax, br_reloc                ; was in DX as the high word
    call far [br_dl_r_srcpin]                  ; ...and free to move again, CF kept
    jc .failed
    mov si, br_s_saved
    mov al, BN_DONE                 ; ...and it FINISHED, which is not the same
    jmp short .say                  ; as it failed
.failed:
    mov si, br_s_wfail
    mov al, BN_ERR
.say:
    mov [br_nmsg], si
    mov [br_nstate], al             ; br_status shows the message on either,
                                    ; because both are finished states; the
                                    ; next navigation clears it
    call far [br_dl_r_status]
.out:
    pop es                          ; (br_pop7's pops: it is the primary's)
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; Save an EMS-backed source without pulling it into conventional memory.
; Chunk boundaries are multiples of the destination cluster (up to 32 KiB).
br_cx_savesrc:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov cx, [br_srclen]             ; ONE BAR FOR THE SAVE (SPEC.md 12.8.10):
    mov dx, [br_srclen_hi]          ; a chunk a call, so the bar filled once
    call OSAPI_FS_OP                ; per 32 KB. Its answer is KEPT (on the
    sbb ax, ax                      ; stack, 0 = ours): a download may own
    push ax                         ; the Browser's one operation, and this
                                    ; must not end that one
    call OSAPI_FILE_DFREE
    jc .fail
    cmp bx, 64
    ja .fail                        ; one EMS window cannot feed a larger FAT cluster
    mov ax, bx
    mov cl, 9
    shl ax, cl                      ; cluster bytes
    or ax, ax
    jz .fail
    mov [br_savecluster], ax
    mov cx, ax
    mov ax, 32768
    xor dx, dx
    div cx
    or dx, dx
    mov ax, 32768
    jz .chunksize
    mov ax, [br_savecluster]        ; unusual non-divisor cluster size
.chunksize:
    mov [br_savechunk], ax
    mov word [br_saveoff], 0
    mov word [br_saveoff+2], 0
    mov word [br_savetoken], 0
    mov byte [br_savemode], 0
.next:
    mov ax, [br_saveoff]
    mov dx, [br_saveoff+2]
    call far [br_dl_r_srcemsmap]
    jc .fail
    mov bx, si
    mov ax, [br_srclen]
    sub ax, [br_saveoff]
    mov dx, [br_srclen_hi]
    sbb dx, [br_saveoff+2]
    or dx, dx
    jnz .fullchunk
    cmp ax, [br_savechunk]
    ja .fullchunk
    mov [br_saveamount], ax
    jmp short .writechunk
.fullchunk:
    mov ax, [br_savechunk]
    mov [br_saveamount], ax
.writechunk:
    mov si, br_name
    mov cx, [br_saveamount]
    cmp byte [br_savemode], 0
    jne .appendchunk
    xor dx, dx
    call OSAPI_FILE_WRITE
    jc .fail
    mov byte [br_savemode], 1
    jmp short .advanced
.appendchunk:
    cmp byte [br_savemode], 2
    je .append
    mov al, 0
    mov di, [br_savetoken]
    call OSAPI_FILE_WRITE_SEQ
    jnc .seqok
    cmp ax, FERR_NAME
    jne .fail
    mov byte [br_savemode], 2
.append:
    mov si, br_name
    mov ax, [br_saveoff]
    mov dx, [br_saveoff+2]
    call far [br_dl_r_srcemsmap]
    jc .fail
    mov bx, si
    mov si, br_name
    mov cx, [br_saveamount]
    mov dx, -1                      ; at the file's END (SPEC.md 18.4.7.3)
    call OSAPI_FILE_WRITE_AT
    jc .fail
    jmp short .advanced
.seqok:
    mov [br_savetoken], di
    mov byte [br_savemode], 1
.advanced:
    mov ax, [br_saveamount]
    add [br_saveoff], ax
    adc word [br_saveoff+2], 0
    mov ax, [br_saveoff+2]
    cmp ax, [br_srclen_hi]
    jb .next
    ja .finished
    mov ax, [br_saveoff]
    cmp ax, [br_srclen]
    jb .next
.finished:
    cmp byte [br_savemode], 1
    jne .ok
    mov si, br_name
    mov al, 0
    mov di, [br_savetoken]
    xor cx, cx
    call OSAPI_FILE_WRITE_SEQ
    jc .fail
.ok:
    clc
    jmp short .out
.fail:
    stc
.out:
    pop dx                          ; the begin's answer
    pushf
    or dx, dx
    jnz .notours
    xor cx, cx                      ; DX:CX = 0: the end of ours
    call OSAPI_FS_OP
.notours:
    popf
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; === Options > an item (1.8 size pass): br_optcmd in the primary is a thunk ===
; --- br_optcmd - Options > item AL ------------------------------------------
br_cx_optcmd:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    cmp al, OPT_N
    jb .toggle
    cld
    mov si, br_ubuf                 ; Set Home Page: the address in the bar
    mov di, br_ocfg + 6
    mov cx, BR_UBUF - 1
.h:
    lodsb
    mov [di], al
    inc di
    or al, al
    jz .save
    loop .h
    mov byte [di], 0
    jmp short .save
.toggle:
    mov cl, al
    mov bx, 1
    shl bx, cl
    xor [br_opts], bx
    call far [br_dl_r_optapply]
.save:
    mov word [br_ocfg], 'BO'
    mov word [br_ocfg + 2], '01'
    mov ax, [br_opts]
    mov [br_ocfg + 4], ax
    mov si, br_ocfg + 6             ; the file's length: through the URL's NUL
    xor cx, cx
.l:
    inc cx
    lodsb
    or al, al
    jnz .l
    add cx, 6
    push ds
    pop es
    mov bx, br_ocfg
    mov si, br_s_optfile
    mov di, br_ostamp
    call far [br_dl_r_odwrite]
    call far [br_dl_r_okrel]                   ; ...and the page again, as it now reads
    jc .out
    call far [br_dl_r_reload]
.out:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

