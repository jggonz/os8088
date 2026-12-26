; =============================================================================
; os8088 - apps/flipper/ffshow.inc - what two tables' shows do alike (640K, ESCAPEMENT):
; source, as macros, for a table's own code. Each names its words; the labels are the
; including proc's own.
; =============================================================================
; FSW_BLINK clock - AX = steps gone by -> CX: [clock] goes on with them, and [ffg_lit] turns
; over every 0.164 s of them. Clobbers AX, BX, DX
%macro FSW_BLINK 1
    push ax
    mov ax, 21
    mul word [ffe_rate]
    mov cl, 7                   ; (/ 128)
    shr ax, cl
    pop cx
    mov bx, [%1]
    add bx, cx
    cmp bx, ax
    jb .b1
    xor byte [ffg_lit], 1
    sub bx, ax
    cmp bx, ax
    jb .b1
    xor bx, bx
.b1:
    mov [%1], bx
%endmacro

; FSW_CLOCK at, no - ATTRACT, an image: [at] = its clock as it was last seen, jumping
; to `no` when it has not gone on (a pause); ...
%macro FSW_CLOCK 2
    mov ax, [ffa_at]            ; (once a frame, and not in a pause)
    cmp ax, [%1]
    je %2
    mov [%1], ax
    mov ax, [ffq + FFQ_STEPS]
    add [ffs_t], ax
%endmacro
; FSW_LEG end, leg, legs, look, no - ...and the view has just come to an end: AL = the next
; leg of so many, to `look`; else to `no`. [end] = 1 while it stands at one
%macro FSW_LEG 5
    mov bx, [ffe_l + FFL_DESC]
    mov ax, [ffe_cam]
    xor cx, cx
    cmp ax, [bx + FFP_TOP]
    je .e
    cmp ax, [bx + FFP_MAXLINE]
    jne .n
.e:
    inc cx
.n:
    mov al, cl
    xchg al, [%1]
    cmp al, cl
    jae %5                      ; (it stood there, or it is on its way)
    mov al, [%2]
    inc ax
    cmp al, %3
    jb %4
    xor al, al
    jmp %4
%endmacro
; FSW_BEGIN new, on, end - attract begins: `new`, and the last game's score kept (the window
; says it, LAST, when the table is left from here). AL = 0, the first leg
%macro FSW_BEGIN 3
    push word [ffs_score]
    push word [ffs_score + 2]
    call %1
    pop word [ffs_score + 2]
    pop word [ffs_score]
    mov byte [%2], 1
    mov byte [%3], 1            ; (the end it may stand on is no leg's yet)
    xor al, al
%endmacro
; FSW_TARGET new, on, wait - a game was asked for: `new`, once, so many images before it. AX
; = the line it begins at. Keeps BX, SI
%macro FSW_TARGET 3
    cmp byte [%2], 0
    je .at
    mov byte [%2], 0
    push bx
    push si                     ; (the camera's speeds: ffa_target)
    call %1
    pop si
    pop bx
    mov byte [ffa_wait], %3
.at:
    mov ax, [ffo + FFO_WAIT + 5] ; (y, whole units)
    ret
%endmacro
