; ZEPTON's world: voxel() and dt() of the cart.
;
; Heights are bytes: half world units above the sea, h = (32 - y) * 2, so
; the cart's 4-unit steps are multiples of 8. A row is 360 bytes, nine
; columns of forty. Lengths are 1/64 world unit; screen scale zf is 4.12.
;
; Depth is stored absolute. The ground does not move toward the player: a
; single distance [dist] does, and depth = stored - [dist].

NX equ 40
NZ equ 48
C_KIND equ 0                    ; K_* below, 0 = open sea: skip
C_TOP  equ 40                   ; ground height
C_COL  equ 80                   ; ground colour, 1 = sea: not drawn
C_WID  equ 120                  ; cells left in this run of equal ground
C_BTOP equ 160                  ; the floating box: its top, 0 = none
C_BHGT equ 200                  ; its height, half units
C_BWID equ 240                  ; its width, quarter cells
C_BCOL equ 280                  ; its colour, 16 = smoking crater
C_LINK equ 320                  ; the nearest cell to look at, this or leftward
ROWB   equ 360
K_GND  equ 1
K_BOX  equ 16
K_FOE  equ 4
K_OPT  equ 8
EYE    equ 32 * 64              ; cz, the camera's distance behind z = 0
SHIPZ  equ 6 * 64               ; sz

; row_ptr - AL = ring row: SI = its cells. Keeps AX, DX.
row_ptr:
    push ax
    xor ah,ah
    shl ax,1
    mov si,ax
    mov si,[row_ofs+si]
    pop ax
    ret

; s192 - AL = steps of a 192nd turn (any byte 0..191): AX = 16*sin, 8.8.
s192:
    xor ah,ah
    mov bx,ax
    shl bx,1
    mov ax,[sin192+bx]
    ret
; m192 - AX modulo 192, in AL.
m192:
    push dx
    push cx
    xor dx,dx
    mov cx,192
    div cx
    mov al,dl
    pop cx
    pop dx
    ret

; voxel - build the ring row AL from the world row [tn], then step [tn].
; PICO-8's sin() runs the other way, hence every subtraction below.
voxel:
    call row_ptr
    mov [vx_row],si
    push es
    push ds
    pop es
    cld
    mov di,si
    xor ax,ax
    mov cx,ROWB/2
    rep stosw
    pop es
    mov ax,[tn]                 ; az = tn % nz
    xor dx,dx
    mov cx,NZ
    div cx
    mov [az],dl
    mov ax,[tn]                 ; py = 16 - 16*sin((tn+32)/192)
    add ax,32
    call m192
    call s192
    add ax,16*256
    mov [vx_py],ax
    ; the row's own share: 16 + py + 16*cos(min(az,12)/12)
    mov al,[az]
    cmp al,12
    jbe .near
    mov al,12
.near:
    mov cl,4
    shl al,cl
    add al,48                   ; cosine
    cmp al,192
    jb .wrapped
    sub al,192
.wrapped:
    call s192
    add ax,[vx_py]
    add ax,16*256
    mov [vx_base],ax
    mov ax,[tn]                 ; -(tn - 4j)/48 and -(tn + j)/24, in 192nds
    shl ax,1
    shl ax,1
    call m192
    xor ah,ah
    shl ax,1
    mov bp,ax                   ; BP, DI = their table offsets from here on
    mov ax,[tn]
    mov cl,3
    shl ax,cl
    call m192
    xor ah,ah
    shl ax,1
    mov di,ax
    ; the bridge: ry = py + 8*cos(max(az,24)/24)
    mov al,[az]
    cmp al,24
    jae .late
    mov al,24
.late:
    mov cl,3
    xor ah,ah
    shl ax,cl
    add ax,48
    call m192
    call s192
    sar ax,1
    add ax,[vx_py]
    mov [vx_ry],ax
    mov byte [vx_j],0
    mov si,[vx_row]
.cell:
    mov dx,[vx_base]
    sub dx,[ds:sin192+bp]
    mov ax,[sin192+di]          ; 24*sin = 16*sin * 3/2
    sub dx,ax
    sar ax,1
    sub dx,ax
    mov bl,[vx_j]
    xor bh,bh
    shl bx,1
    add dx,[cos40+bx]
    mov ax,dx
    cmp ax,28*256               ; sea, away from the river and the bridge
    jl .low
    cmp bl,11*2
    jb .open
    cmp bl,29*2
    ja .open
    mov ax,28*256
    cmp dx,32*256
    jl .low
    mov ax,32*256
.low:
    and ax,0FC00h               ; floor to 4 units
    ; colour from the height: cl[max((32+y)/8, 1)]
    mov bl,ah
    add bl,32
    jns .up
    mov bl,8
.up:
    mov cl,3
    shr bl,cl
    jnz .index
    inc bl
.index:
    xor bh,bh
    mov cl,[ramp+bx-1]
    xor ch,ch                   ; CH = K_LAVA
    mov byte [vx_bt],0
    cmp ax,-32*256              ; the crater
    jge .river
    mov cl,6
    cmp ax,-40*256
    mov ax,-24*256
    jg .river
    mov ax,-16*256
    mov cl,8
    mov byte [vx_bt],128
    mov byte [vx_bh],16
    mov byte [vx_bw],4
    mov byte [vx_bc],16
.river:
    mov bl,[vx_j]
    cmp bl,11                   ; open country
    jb .plain
    cmp bl,29
    ja .plain
    cmp bl,26
    je .bank
    cmp bl,29
    jne .water
.bank:
    cmp ax,32*256
    jge .bridge
    mov cl,13
    test byte [tn],2
    jnz .bridge
    mov cl,6
    jmp .bridge
.water:
    cmp bl,27
    je .wet
    cmp bl,28
    jne .bridge
.wet:
    mov ax,32*256
    mov cl,1
.bridge:
    cmp word [vx_py],16*256
    jge .store
    mov dx,[vx_ry]
    cmp bl,12
    jb .pier
    cmp bl,14
    ja .pier
    push dx
    add dx,8*256
    cmp ax,dx
    jge .deck
    mov ax,dx                   ; y = max(y, ry + 8)
.deck:
    pop dx
    cmp bl,12
    jne .lamp
    call .box_at_ry
    mov byte [vx_bh],16
    mov byte [vx_bw],12
    mov byte [vx_bc],13
.lamp:
    cmp bl,13
    jne .strut
    test byte [tn],1
    jnz .strut
    call .box_at_ry
    mov byte [vx_bh],4
    mov byte [vx_bw],1
    mov byte [vx_bc],7
.strut:
    test byte [tn],7
    jnz .store
    mov ax,dx
    add ax,8*256
    mov cl,6
    jmp .store
.pier:
    cmp bl,11
    je .tower
    cmp bl,15
    jne .store
.tower:
    test byte [tn],15
    jnz .store
    cmp ax,dx
    jle .store
    sub dx,24*256
    call .box_at_ry
    mov ax,dx
    add ax,8*256
    mov cl,6
    mov byte [vx_bh],16
    mov byte [vx_bw],4
    mov byte [vx_bc],5
.store:
    call .height
    mov [si+C_TOP],al
    mov [si+C_COL],cl
    mov al,[vx_bt]
    or al,al
    jz .next
.boxed:
    mov [si+C_BTOP],al
    mov ax,[vx_bh]              ; height and width
    mov [si+C_BHGT],al
    mov [si+C_BWID],ah
    mov al,[vx_bc]
    mov [si+C_BCOL],al
.next:
    inc si
    sub bp,2*16                 ; tn - 4j
    jns .a
    add bp,2*192
.a:
    add di,2*8
    cmp di,2*192
    jb .b
    sub di,2*192
.b:
    inc byte [vx_j]
    cmp byte [vx_j],NX
    jae .built
    jmp .cell
.built:
    call road
    call objects
    call merge
    inc word [tn]
    ret
.open:                          ; 28..32 is the lowest step of land
    cmp ax,32*256
    mov ax,8 | 3<<8
    jl .shore
    mov ax,1<<8
.shore:
    mov [si+C_TOP],al
    mov [si+C_COL],ah
    jmp .next
.plain:
    mov bx,32*256               ; whole steps: (32 - y)*2
    sub bx,ax
    shl bx,1
    mov [si+C_TOP],bh
    mov [si+C_COL],cl
    mov al,[vx_bt]
    or al,al
    jz .next
    jmp .boxed
.box_at_ry:                     ; DX = y, 8.8
    push ax
    mov ax,dx
    call .height
    mov [vx_bt],al
    pop ax
    ret
.height:                        ; AX = y in 8.8: AL = (32 - y)*2
    neg ax
    add ax,32*256+64
    jns .sea
    xor ax,ax
.sea:
    shl ax,1
    mov al,ah
    ret
ramp db 7,10,9,4,5,3,3,1

; The coast road and its tunnel mouths, at az 33.5 .. 36.5 and beside it.
road:
    mov al,[az]
    cmp al,37
    je .mouth
    ja .out
    cmp al,34
    jb .out
    cmp word [vx_py],24*256
    jl .paved
    cmp al,34
    je .mouth
.out:
    ret
.paved:
    xor bx,bx
.cell:
    mov si,[vx_row]
    add si,bx
    mov al,[si+C_TOP]
    cmp al,48                   ; ground above y = 8 roofs the tunnel
    jbe .flat
    cmp bl,11                   ; but not over the bridge
    jb .roof
    cmp bl,15
    jbe .flat
.roof:
    mov [si+C_BTOP],al
    sub al,48
    mov [si+C_BHGT],al
    mov al,[si+C_COL]
    mov [si+C_BCOL],al
    cmp byte [si+C_BWID],0
    jne .flat
    mov byte [si+C_BWID],4
.flat:
    mov byte [si+C_TOP],16
    mov byte [si+C_COL],13
    cmp bl,26
    jb .next
    cmp bl,29
    ja .next
    mov byte [si+C_TOP],0
    mov byte [si+C_COL],1
.next:
    inc bx
    cmp bl,NX
    jb .cell
    mov si,[vx_row]
    mov al,25                   ; the bridge over the river
    call .rail
    mov al,30
    call .rail
    mov al,26
    call .post
    mov al,29
    call .post
    mov byte [si+C_BTOP+27],40
    mov byte [si+C_BWID+27],8
    mov byte [si+C_BCOL+27],5
    cmp byte [si+C_BHGT+27],0
    jne .out
    mov byte [si+C_BHGT+27],16
    ret
.mouth:
    xor bx,bx
.mcell:
    mov si,[vx_row]
    add si,bx
    mov al,[si+C_TOP]
    cmp al,48
    jbe .mnext
    mov [si+C_BTOP],al
    sub al,48
    mov [si+C_BHGT],al
    mov byte [si+C_BWID],4
    mov al,[si+C_COL]
    mov [si+C_BCOL],al
    mov byte [si+C_TOP],48
    mov byte [si+C_COL],6
.mnext:
    inc bx
    cmp bl,NX
    jb .mcell
    ret
.rail:
    call .at
    mov byte [di+C_TOP],16
    mov byte [di+C_BTOP],24
    mov byte [di+C_BHGT],8
    jmp .dress
.post:
    call .at
    mov byte [di+C_TOP],16
    mov byte [di+C_COL],6
    mov byte [di+C_BTOP],32
    cmp byte [di+C_BHGT],0
    jne .dress
    mov byte [di+C_BHGT],16
.dress:
    mov byte [di+C_BCOL],5
    cmp byte [di+C_BWID],0
    jne .placed
    mov byte [di+C_BWID],4
.placed:
    ret
.at:
    xor ah,ah
    mov di,si
    add di,ax
    ret

; obj(l,p,n,o): eight columns stamped from the sheet. Rows 0..7 are the
; ground and 8..15 the boxes, with the heights eight pixels to the right.
objects:
    cmp word [vx_py],24*256
    jge .sea
    mov bx,16 | 18<<8
    xor dl,dl
    call .stamp                 ; airport
    mov bx,1 | 10<<8
    mov dl,16
    jmp .stamp                  ; pyramid
.sea:
    cmp word [tn],NZ
    jbe .out
    mov bx,6 | 6<<8
    mov dl,32
    call .stamp                 ; tower
    mov bx,16 | 18<<8
    mov dl,48
    call .stamp                 ; temple
    mov bx,8 | 30<<8
    mov dl,64
    call .stamp                 ; platforms
    mov bx,22 | 38<<8
    mov dl,64
.stamp:                         ; BL = column, BH = az base, DL = sheet x
    mov al,[az]
    sub al,bh
    jbe .out
    cmp al,9
    jae .out
    mov ah,8
    sub ah,al                   ; sheet row
    mov al,ah
    xor ah,ah
    mov cl,6
    shl ax,cl
    xor dh,dh
    shr dx,1
    add ax,dx
    add ax,gfx
    mov di,ax                   ; the colours
    xor bh,bh
    mov si,[vx_row]
    add si,bx
    xor bl,bl
.pixel:
    mov al,bl
    call .nibble
    jz .box
    mov [si+C_COL],al
    mov al,bl
    add al,8
    call .nibble
    call .tall
    mov [si+C_TOP],al
.box:
    add di,512                  ; eight sheet rows down
    mov al,bl
    call .nibble
    jz .next
    mov [si+C_BCOL],al
    mov al,bl
    add al,8
    call .nibble
    call .tall
    mov [si+C_BTOP],al
    cmp byte [si+C_BHGT],0
    jne .next
    mov byte [si+C_BHGT],16
    mov byte [si+C_BWID],4
.next:
    sub di,512
    inc si
    inc bl
    cmp bl,8
    jb .pixel
.out:
    ret
.nibble:                        ; AL = pixel across: AL = its colour, ZF
    push bx
    xor bh,bh
    mov bl,al
    shr bl,1
    mov al,[di+bx]
    jc .low
    mov cl,4
    shr al,cl
.low:
    pop bx
    and al,15
    ret
.tall:                          ; y = (4 - v)*8: h = 16v
    mov cl,4
    shl al,cl
    ret

; vopt() - runs of equal ground are one rectangle. C_WID counts the cells
; from here to the end of the run, so a view may start in the middle.
merge:
    mov si,[vx_row]
; merge_at - the same for the row at SI. Keeps nothing.
merge_at:
    push bp
    mov di,si
    lea bx,[di+NX-1]
    mov dx,1                    ; DL = the run, DH = the tallest thing: it
    mov bp,0FFFFh               ; bounds dt()'s height table
.cell:
    mov cl,[bx+C_TOP]
    mov ch,[bx+C_COL]
    cmp cx,bp
    je .same
    mov dl,0
    mov bp,cx
.same:
    inc dx
    mov [bx+C_WID],dl
    cmp cl,dh
    jbe .ground
    mov dh,cl
.ground:
    mov al,[bx]                 ; C_KIND keeps its foe and bonus bits
    and al,K_FOE | K_OPT
    cmp ch,1
    je .sea
    or al,K_GND
.sea:
    mov ah,[bx+C_BTOP]
    or ah,ah
    jz .plain
    or al,K_BOX
    cmp ah,dh
    jbe .plain
    mov dh,ah
.plain:
    mov [bx],al
    dec bx
    cmp bx,di
    jae .cell
    pop bp
    mov bl,dh
    mov ax,di                   ; which row this is
    sub ax,cells
    xor dx,dx
    mov cx,ROWB
    div cx
    xchg ax,bx
    mov [row_max+bx],al
    mov si,di
; links - C_LINK of the row at SI. Keeps SI.
links:
    push si
    xor bx,bx
    mov dl,0FFh
    mov dh,1                    ; the cell to the left ends its run
.cell:
    mov al,[si]
    or al,al
    jz .on
    cmp al,K_GND
    jne .worth
    cmp dh,1
    jne .on
.worth:
    mov dl,bl
.on:
    mov [si+C_LINK],dl
    mov dh,[si+C_WID]
    inc si
    inc bx
    cmp bl,NX
    jb .cell
    pop si
    ret
; --- the view ------------------------------------------------------------------
; zoom - AX = stored depth: [zf] = 128/z in 4.12. CF = 1: too near to draw.
; Keeps SI, DI, BX.
zoom:
    sub ax,[dist]
    add ax,EYE
    cmp ax,1040
    jb .near
    mov cx,ax
    mov dx,200h                 ; 128 * 4096 * 64
    xor ax,ax
    div cx
    mov [zf],ax
    clc
    ret
.near:
    stc
    ret

; sc_x, sc_y - AX = world (1/64): AX = screen. sc_w - AX = a length.
; Keep BX, CX, SI, DI.
sc_x:
    add ax,[px]
    imul word [zf]
    sar dx,1
    sar dx,1
    mov ax,dx
    sub ax,[cam_x]
    ret
sc_y:
    add ax,[py]
    imul word [zf]
    sar dx,1
    sar dx,1
    mov ax,dx
    sub ax,[cam_y]
    ret
sc_w:
    imul word [zf]
    sar dx,1
    sar dx,1
    mov ax,dx
    ret

; Rows are walked from the nearest out, and each row from the right, which
; is the cart's painting order backwards. [hidden] holds the highest ground
; drawn so far over each column. A farther rectangle always ends higher up
; the screen than a nearer one, so what lies below that line is covered.
; The rectangles that survive are painted from the list's end: the cart's
; order, less the pixels nobody sees.
LIST_MAX equ 576                ; the most seen in 800 frames of 48 rows is 498
terrain:
    push es
    push ds
    pop es
    cld
    mov di,hidden
    mov ax,VIEW_H | VIEW_H<<8
    mov cx,64
    rep stosw
    mov word [list_p],list
    mov bl,[ring]
    xor bh,bh
    shl bx,1
    mov ax,[row_z+bx]
    sub ax,[dist]
    cmp ax,683                  ; a whole row away: CF = 0
    mov al,1
    sbb al,0
    mov [t_fog0],al
    mov al,[ring]
    mov [t_i],al
    mov byte [t_k],0
.row:
    call terrain_row
    test byte [t_k],7
    jnz .quiet
    call sound
.quiet:
    inc byte [t_i]
    cmp byte [t_i],NZ
    jb .ring
    mov byte [t_i],0
.ring:
    inc byte [t_k]
    mov al,[t_k]
    cmp al,[far_rows]
    jb .row
    pop es
    ; and paint
    mov si,[list_p]
.paint:
    cmp si,list
    jbe .done
    sub si,6
    mov cx,[si]
    mov dx,[si+2]
    mov bl,[si+4]
    push si
    cmp cl,0FFh
    je .thing
    call [d_rect]
    jmp .painted
.thing:
    call thing
.painted:
    pop si
    jmp .paint
.done:
    mov word [pal_ptr],pal_id
    ret

; LEVEL field - the height at SI: DL = screen row.
%macro LEVEL 1
    mov al,[si+%1]
    test al,7
    jnz %%odd
    shr al,1
    shr al,1
    shr al,1
    mov bx,t_y
    xlat
    mov dl,al
    jmp short %%done
%%odd:
    call level
%%done:
%endmacro
terrain_row:
    mov bl,[t_i]
    xor bh,bh
    shl bx,1
    mov ax,[row_ofs+bx]
    mov [t_cells],ax
    mov ax,[row_z+bx]
    call zoom
    jc .out
    ; the farthest rows fade, four or five as the nearest one stands
    mov ax,pal_id
    mov bl,[far_rows]
    sub bl,[t_k]
    sub bl,[t_fog0]
    cmp bl,5
    jae .clear
    mov cl,4
    shl bl,cl
    xor bh,bh
    lea ax,[fog_map+bx]
.clear:
    mov [t_fog],ax
    mov ax,[py]                 ; the sea's own row
    add ax,32*64
    mul word [zf]
    shr dx,1
    rcr ax,1
    shr dx,1
    rcr ax,1                    ; 16.16
    sub dx,[cam_y]
    jns .seen
.out:
    ret
.seen:
    mov [t_sea],ax
    mov [t_sea+2],dx
    ; The left edge of column 0, then of every column that shows.
    mov ax,[px]
    sub ax,(NX/2)*8*64
    imul word [zf]
    sar dx,1
    rcr ax,1
    sar dx,1
    rcr ax,1
    sub dx,[cam_x]
    mov bl,ah                   ; to 24.8
    mov bh,dl
    mov al,dh
    cbw
    mov dx,ax
    mov ax,bx
    mov bx,[zf]
    shr bx,1                    ; a column's width, 8.8
    xor si,si                   ; first column
    or dx,dx
    js .left
    jnz .out
    cmp ah,128
    jae .out
    mov [t_x],ah
    jmp .edges
.left:
    neg dx
    neg ax
    sbb dx,0
    div bx
    cmp ax,NX
    jae .out
    mov si,ax
    mov ax,dx
    neg ax
    mov byte [t_x+si],0
.edges:
    mov [t_firstc],si
    lea di,[t_x+si]
    mov cx,NX                   ; edges to go: to column 40 or past 127
    sub cx,si
    mov si,ax
    neg ax
    add ax,8000h-1
    add ax,bx
    xor dx,dx
    div bx
    cmp ax,cx
    jbe .fits
    mov ax,cx
.fits:
    add di,ax
    mov [t_xend],di
    ; Open sea, or nothing in the view worth a look? Half the rows end here.
    mov bx,[t_cells]
    mov cx,[t_firstc]
    lea bp,[bx+di-t_x-1]
    cmp byte [ds:bp+C_LINK],0FFh
    je .bare
    cmp [ds:bp+C_LINK],cl
    jae .shows
.bare:
    add bx,cx
    test byte [bx],K_GND
    jnz .shows
    ret
.shows:
    mov bx,[zf]
    shr bx,1
    sub di,NX
    mov dx,ax                   ; five bytes a step in the ladder
    shl ax,1
    shl ax,1
    add ax,dx
    neg ax
    add ax,.ladder+5*NX
    xchg ax,si
    jmp si
.ladder:
%assign I 1
%rep NX
    add ax,bx
    mov [byte di+I],ah
%assign I I+1
%endrep
    mov di,[t_xend]
    cmp byte [di],128
    jb .walls
    mov byte [di],127
.walls:
    ; Heights to screen rows: sea level, then one step every 4 units.
    mov ax,[t_sea]
    mov dx,[t_sea+2]
    mov si,dx
    cmp si,VIEW_H-1
    jle .floor
    mov si,VIEW_H-1
.floor:
    mov bx,si
    mov [t_bot],bl
    mov bl,[t_i]
    xor bh,bh
    mov bl,[row_max+bx]
    mov cl,3
    add bx,7
    shr bx,cl
    inc bx                      ; entries
    push ax
    mov ax,[zf]
    mov cl,6
    mov bp,ax
    shl bp,cl
    mov cl,10
    shr ax,cl
    mov si,ax                   ; SI:BP = 4 units on the screen
    pop ax
    mov cx,bx
    mov di,t_y
    xchg ax,dx                  ; AX:DX, and it starts on or below the top
.below:
    cmp ax,VIEW_H
    jb .level
    mov byte [di],VIEW_H
    inc di
    sub dx,bp
    sbb ax,si
    js .low
    loop .below
    jmp .leveled
.low:
    dec cx
    jz .leveled
    jmp .above
.level:
    stosb
    sub dx,bp
    sbb ax,si
    js .low
    loop .level
    jmp .leveled
.above:
    xor al,al
    rep stosb
.leveled:
    mov bx,[t_xend]
    dec bx
    sub bx,t_x
    ; Links lead from each cell worth a look to the next on its left.
.walk:
    mov si,[t_cells]
    mov bl,[bx+si+C_LINK]
    cmp bl,0FFh
    je .last
    cmp bl,[t_firstc]
    jb .last
.look:
    add si,bx
    lea di,[t_x+bx]
    mov al,[si]
    test al,K_FOE | K_BOX | K_OPT
    jnz .busy
.ground:
    mov bl,[si+C_WID]
    xor bh,bh
    add bx,di
    cmp bx,[t_xend]
    jbe .inside
    mov bx,[t_xend]
.inside:
    mov cl,[di]
    mov ch,[bx]
    LEVEL C_TOP
    cmp dl,VIEW_H
    jae .next
    mov dh,[t_bot]
    mov al,[si+C_COL]
    call emit
.next:
    mov bx,si
    sub bx,[t_cells]
    cmp bl,[t_firstc]
    jbe .rowdone
    dec bx
    jmp .walk
.last:                          ; the view may cut a run of ground
    mov bl,[t_firstc]
    test byte [bx+si],K_GND
    jnz .look
.rowdone:
    ret

; A cell with more than ground: the foe, the box, the ground, the bonus.
.busy:
    test al,K_FOE
    jz .box
    mov bx,foes
    mov dl,FOE_N
.foe:
    call .mine
    jne .notfoe
    mov al,0
    call emit_thing
.notfoe:
    add bx,FOE_B
    dec dl
    jnz .foe
.box:
    test byte [si],K_BOX
    jz .bground
    call box
.bground:
    test byte [si],K_GND
    jz .next
    mov ax,si
    sub ax,[t_cells]
    cmp al,[t_firstc]
    je .bhead
    cmp byte [si+C_WID-1],1
    jne .bonus
.bhead:
    mov bl,[si+C_WID]
    xor bh,bh
    add bx,di
    cmp bx,[t_xend]
    jbe .binside
    mov bx,[t_xend]
.binside:
    mov cl,[di]
    mov ch,[bx]
    LEVEL C_TOP
    cmp dl,VIEW_H
    jae .bonus
    mov dh,[t_bot]
    mov al,[si+C_COL]
    call emit
.bonus:
    test byte [si],K_OPT
    jz .next
    mov bx,opts
    mov dl,OPT_N
.opt:
    call .mine
    jne .notopt
    mov al,1
    call emit_thing
.notopt:
    add bx,OPT_B
    dec dl
    jnz .opt
    jmp .next
.mine:                          ; ZF: the object at BX stands on this cell
    cmp byte [bx+E_ON],0
    je .no
    mov al,[bx+E_I]
    cmp al,[t_i]
    jne .no
    mov ax,si
    sub ax,[t_cells]
    cmp al,[bx+E_J]
    ret
.no:
    or bx,bx                    ; NZ
    ret

; level - AL = height: DL = screen row. Keeps CX, SI, DI.
level:
    xor ah,ah
    test al,7
    jnz .odd
    shr al,1
    shr al,1
    shr al,1
    mov bx,ax
    mov dl,[t_y+bx]
    ret
.odd:                           ; bridges and craters stand between steps
    push cx
    mul word [zf]               ; h/2 * zf/4096, in 16.16: times 8
    mov cx,3
.scale:
    shl ax,1
    rcl dx,1
    loop .scale
    pop cx
    mov bx,[t_sea]
    sub bx,ax
    mov ax,[t_sea+2]
    sbb ax,dx
    mov dl,0
    js .top
    mov dl,VIEW_H
    cmp ax,VIEW_H
    jae .top
    mov dl,al
.top:
    ret

; emit - CL,CH = x; DL,DH = y; AL = colour: list it if it shows, and hide
; what is behind it. Keeps SI, DI.
emit:
    push si
    push di
    mov di,[list_p]
    mov bx,[t_fog]
    xlat
    mov [di+4],al
    mov [di],cx
    mov bl,cl
    xor bh,bh
    lea si,[hidden+bx]
    mov al,ch
    sub al,cl
    xor ah,ah
    mov cx,ax
    inc cx
    xor bl,bl
.column:
    lodsb
    cmp al,dl
    jbe .hid
    mov [si-1],dl
    cmp al,bl
    jbe .hid
    mov bl,al
.hid:
    loop .column
    jmp emit_end
; emit_box - the same for a floating box, which hides nothing.
emit_box:
    push si
    push di
    mov di,[list_p]
    mov bx,[t_fog]
    xlat
    mov [di+4],al
    mov [di],cx
    mov bl,cl
    xor bh,bh
    lea si,[hidden+bx]
    mov al,ch
    sub al,cl
    xor ah,ah
    mov cx,ax
    inc cx
    xor bl,bl
.column:
    lodsb
    cmp al,bl
    jbe .lower
    mov bl,al
.lower:
    loop .column
emit_end:
    or bl,bl                    ; BL = the lowest row still open, plus one
    jz .out
    dec bl
    cmp bl,dh
    jae .whole
    mov dh,bl
.whole:
    cmp dl,dh
    ja .out
    mov [di+2],dx
    cmp di,list+(LIST_MAX-1)*6
    jae .out
    add di,6
    mov [list_p],di
.out:
    pop di
    pop si
    ret

; emit_thing - AL = 0 foe or 1 bonus at BX, painted in its place in the order.
emit_thing:
    push di
    mov di,[list_p]
    cmp di,list+(LIST_MAX-1)*6
    jae .out
    mov byte [di],0FFh
    mov [di+1],al
    mov [di+2],bx
    mov ax,[t_fog]
    mov [di+4],ax
    add di,6
    mov [list_p],di
.out:
    pop di
    ret

box:
    mov al,[si+C_BTOP]
    call level
    cmp dl,VIEW_H
    jb .seen
    ret
.seen:
    ; Wreckage and craters smoke. The cart rolls once a frame at 60 Hz.
    mov al,[si+C_BCOL]
    or al,al
    jz .ember
    cmp al,16
    jne .solid
    mov ax,16*64
    mov bl,6
    jmp smoke_cell
.ember:
    push dx
    mov ax,8*64
    xor bl,bl
    call smoke_cell
    pop dx
.solid:
    mov cl,[di]
    mov al,[si+C_BWID]
    cmp al,1
    je .post
    shr al,1
    shr al,1
    xor ah,ah
    mov bx,ax
    add bx,di
    cmp bx,[t_xend]
    jbe .edge
    mov bx,[t_xend]
.edge:
    mov ch,[bx]
    jmp .rows
.post:                          ; a quarter wide, in the middle
    mov ax,[zf]
    shr ax,1
    mov bx,ax
    shr ax,1
    add ax,bx
    mov al,ah
    shr al,1
    shr al,1
    add cl,al
    mov al,bh
    shr al,1
    shr al,1
    add al,cl
    cmp cl,127
    ja .gone
    cmp al,127
    jbe .thin
    mov al,127
.thin:
    mov ch,al
.rows:
    push dx
    mov al,[si+C_BTOP]
    sub al,[si+C_BHGT]
    jnc .above
    xor al,al
.above:
    push cx
    call level
    pop cx
    mov al,dl
    pop dx
    cmp al,VIEW_H
    jb .low
    mov al,VIEW_H-1
.low:
    mov dh,al
    mov al,[si+C_BCOL]
    jmp emit_box
.gone:
    ret

; smoke_cell - AX = chance in 65536 a step, BL = colour, for the box at SI.
smoke_cell:
    push ax
    mov al,[steps]
    xor ah,ah
    mov cx,ax
    pop ax
    mul cx
    mov cx,ax
    call rnd
    cmp ax,cx
    jae .none
    push si
    push di
    mov dl,bl                   ; colour
    mov bl,[t_i]
    xor bh,bh
    shl bx,1
    mov bp,[row_z+bx]
    mov ax,si
    sub ax,[t_cells]
    sub ax,NX/2
    mov cl,9
    shl ax,cl
    add ax,4*64
    mov bx,ax
    mov al,[si+C_BTOP]
    xor ah,ah
    mov cl,5
    shl ax,cl
    neg ax
    add ax,32*64
    mov cx,ax
    mov ax,2*64
    call puff                   ; BX,CX = x,y; BP = depth; AX = size; DL
    pop di
    pop si
.none:
    ret
