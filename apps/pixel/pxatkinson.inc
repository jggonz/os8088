; Convert CX indexed samples at DS:SI to bytes 0/1 at ES:BX (advanced).
; DS:BP = 256 signed, centered luminances; DS:DI = first error cell.
; ATK_STRIDE bytes separate two signed-byte rows; allow guards at -1,+1,+2.
; The caller starts both rows at zero. For a closed tile use a separate
; pair of guard cells on either side. DS, ES and BP kept; DF clear.
px_atrow:
    push bp
    xchg bx, bp                     ; BX = XLAT table, BP = output cursor
.pixel:
    mov al, [di]
    cbw
    mov dx, ax
    lodsb
    xlatb
    cbw
    add ax, dx                      ; corrected luminance minus 128
    mov dh, 0
    js .dark
    inc dh
    sub ax, 255
.dark:
    add ax, 128                     ; signed error, always in -128..127
    mov [es:bp], dh
    inc bp
    sar al, 1
    sar al, 1
    sar al, 1                       ; q = error / 8 rounded down
    ; All contributions fit in a signed byte (at most six times -16..15).
    ; E[x-1] is already next row's cell. E[x+1], E[x+2] are still
    ; this row's. F[x] carries yesterday's q to tomorrow's row.
    mov ah, [di + ATK_STRIDE]
    mov [di + ATK_STRIDE], al
    add ah, al
    add ah, [di + ATK_STRIDE - 1]   ; q[x-1] (the guard is always zero)
    mov [di], ah
    add [di - 1], al
    add [di + 1], al
    add [di + 2], al
    inc di
    loop .pixel
    mov bx, bp
    pop bp
    ret
