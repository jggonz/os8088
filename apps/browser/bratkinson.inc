; One-bit ready copies. Stream complete top-down scanlines; collect the
; other decoder orders in temporary space past the ready copy, then diffuse
; those rows top-down. A refused optional extension keeps the ordered path.
BA_STREAM equ 1
BA_STAGE  equ 2
BA_MAXWIN equ (BRI_TWMAX * BR_IMGRMAX * BR_CELL + 32767) / 32768
BA_STRIDE equ BRI_TWMAX + 3
%define ATK_STRIDE BA_STRIDE
%include "pxatkinson.inc"
%undef ATK_STRIDE

; UI task, just after the final position of the ready copy is known.
bri_atprep:
    push ax
    push bx
    push cx
    push dx
    push di
    push es
    mov es, [cs:PXP_SELF]
    mov byte [es:bri_atmode], 0
    cmp byte [bri_mono], 0
    je .out
    cmp byte [cs:bri_kind], BRK_GIF
    jne .decoder
    cmp byte [bri_apend], 0
    jne .out
    cmp byte [bri_ilace], 0
    jne .stage
    mov ax, [bri_fw]
    cmp ax, [bri_gw]
    jne .stage
    mov ax, [bri_fh]
    cmp ax, [bri_gh]
    jne .stage
    mov ax, [bri_ft]
    or ax, [bri_fl]
    jz .stream
    jmp short .stage
.decoder:
    test byte [cs:px_k + PXK_FLAGS], PXKF_UP | PXKF_LATE
    jnz .stage
    cmp byte [cs:px_k + PXK_PACK], PK_DEFLI
    je .stage
    cmp byte [cs:bri_kind], BRK_EXTRA
    jne .stream
.stage:
    mov ax, [bri_rbytes]
    call bri_paras
    add ax, [bri_newp]              ; absolute paragraph of staged indices
    mov [es:bri_atbase], ax
    mov bx, ax
    mov ax, [bri_tw]
    mul word [bri_th]
    add ax, 15
    adc dx, 0
    mov cl, 4
.shift:
    shr dx, 1
    rcr ax, 1
    dec cl
    jnz .shift
    add ax, bx
    jc .out
    call bri_grow                   ; optional: preserve other cached pictures
    jc .out
    mov byte [es:bri_atmode], BA_STAGE
    jmp short .out
.stream:
    mov byte [es:bri_atmode], BA_STREAM
.out:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; Worker task. Resolve the scratch windows after any relocation. If a
; selector cannot be made use the ordered mapping before consuming input.
bri_atstart:
    push ax
    push bx
    push cx
    push dx
    push di
    push es
    mov es, [cs:PXP_SELF]
    cmp byte [cs:bri_atmode], 0
    je .out
    xor ax, ax
    mov di, bri_aterr
    mov cx, BA_STRIDE
    rep stosw
    cmp byte [cs:bri_atmode], BA_STAGE
    jne .out
    mov ax, [bri_tw]
    mul word [bri_th]
    dec ax
    sbb dx, 0
    shl ax, 1
    rcl dx, 1
    mov cx, dx
    inc cx                          ; ceil(tw * th / 32768)
    mov di, bri_atwin
    mov ax, [cs:bri_atbase]
.window:
    mov dx, [br_istseg]
    call far [br_im_r_imgsub]
    jc .ordered
    mov [es:di], dx
    inc di
    inc di
    add ax, 0800h
    loop .window
    jmp short .out
.ordered:
    mov byte [es:bri_atmode], 0
.out:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; Row BX's temporary indices at ES:DI; others kept. A row is at most
; 768 bytes, so it fits within the 64K selector based at its 32K window.
bri_ataddr:
    push ax
    push bx
    push dx
    mov ax, bx
    mul word [bri_tw]
    mov di, ax
    and di, 7FFFh
    shl ax, 1
    rcl dx, 1
    mov bx, dx
    shl bx, 1
    mov es, [cs:bri_atwin + bx]
    pop dx
    pop bx
    pop ax
    ret

; Dispatch for a complete sampled row. Out-of-order GIFs still get their
; existing progressive preview while their final indices are collected.
bri_atcollect:
    push ds
    push es
    push cx
    push si
    push di
    call bri_ataddr
    mov cx, [bri_tw]
    mov ds, [cs:PXP_SELF]
    mov si, bri_trow
    rep movsb
    pop di
    pop si
    pop cx
    pop es
    pop ds
    cmp byte [cs:bri_kind], BRK_GIF
    je bri_convordered
    ret

; Every index is in. Make the ready copy after the last progressive paint
; has finished; a cancelled page can still stop between rows.
bri_atfinish:
    cmp byte [cs:bri_atmode], BA_STAGE
    jne .ok
    xor bx, bx
.row:
    call bri_gchk
    jc .out
    call bri_ataddr
    push ds
    mov cx, [bri_tw]
    mov si, di
    push es
    pop ds
    mov es, [cs:PXP_SELF]
    mov di, bri_trow
    rep movsb
    pop ds
    call bri_atpaint
    inc bx
    cmp bx, [bri_th]
    jb .row
.ok:
    clc
.out:
    ret

; Row BX of the picture. All kept. Output may begin and end inside a
; byte: keep the border and white padding already in the ready copy.
bri_atpaint:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    push bx
    mov cx, [bri_tw]
    mov es, [cs:PXP_SELF]
    push ds
    push es
    pop ds
    mov si, bri_trow
    mov bx, bri_ptab                ; unused colour plans while monochrome
    mov bp, bri_atlight
    mov di, bri_aterr + 1
    call px_atrow
    pop ds
    pop ax                          ; picture y
    xor cx, cx
    mov cl, [bri_bord]
    add ax, cx
    mul word [bri_stride]
    mov di, cx
    shr di, 1
    shr di, 1
    shr di, 1
    add di, ax
    and cl, 7
    mov dl, 80h
    shr dl, cl
    mov si, bri_ptab
    mov es, [bri_news]
    mov cx, [bri_tw]
    mov ds, [cs:PXP_SELF]
    mov ah, [es:di]
.pixel:
    lodsb
    or al, al
    jz .dark
    or ah, dl
    jmp short .next
.dark:
    not dl
    and ah, dl
    not dl
.next:
    dec cx
    jz .last
    ror dl, 1
    jnc .pixel
    mov [es:di], ah
    inc di
    mov ah, [es:di]
    jmp short .pixel
.last:
    mov [es:di], ah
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

bri_plantype: db 0
bri_atmode:  db 0
bri_atbase:  dw 0
bri_atwin:   times BA_MAXWIN dw 0
bri_aterr:   times 2 * BA_STRIDE db 0
bri_atlight: times 256 db 0
