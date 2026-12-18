; =============================================================================
; os8088 - apps/win16/w16hole.inc
;
; A CHILD INSIDE A WS_CLIPCHILDREN PARENT IS A HOLE IN ITS DC (SPEC.md
; 124.35.1). WIN16's clip is one rectangle, so a drawing call (an export row
; with W16B_DRAW) on such a window's DC runs once for each band around the
; first visible child inside the clip: above it, below it, left and right of
; it. Part 9's: part 3 is full, and the image has a test and a call.
; =============================================================================

section .w16sys

; w16s_holes - BX = a W16B_DRAW call's slot, [w16_nargb] its argument bytes.
; CF=1: there is no hole - dispatch it as ever (BX kept). CF=0: it ran once a
; band, AX:DX the last run's answer, the clip and the rest as they were.
; Keeps BX, CX, SI, DI, BP and ES.
HO_HWND equ -2                      ; the frame, below the six pushes
HO_HL   equ -4                      ; the hole, screen, inclusive
HO_HT   equ -6
HO_HR   equ -8
HO_HB   equ -10
HO_CL   equ -12                     ; the clip as the call found it
HO_CT   equ -14
HO_CR   equ -16
HO_CB   equ -18
HO_CX   equ -20                     ; the current position as it found it
HO_CY   equ -22
HO_PASS equ -24
HO_SLOT equ -26
HO_AX   equ -28                     ; the last run's answer
HO_DX   equ -30
HO_SIZE equ 30

w16s_holes:
    push cx
    push si
    push di
    push es
    push bp
    mov bp, sp
    sub sp, HO_SIZE
    mov [bp + HO_SLOT], bx
    ICALL w16_args                  ; the call's DC, its last argument
    add bx, [w16_nargb]
    mov ax, [es:bx - 2]
    cmp ax, W16_HDC
    je .shared
    cmp word [w16_odseg], 0         ; an own DC: made the open DC, as its
    je .no                          ;   handler would (SPEC.md 124.25.11);
    mov cx, ax                      ;   a memory DC, or anything else, is
    sub cx, W16_ODC0                ;   not a window's
    jb .no
    cmp cx, 2 * W16_NODC
    jae .no
    SLCALL w16od_res
    cmp ax, W16_HDC
    je .open
    jmp .no
.shared:
    cmp byte [w16_odcur], 0         ; the shared DC named while an own DC is
    jne .no                         ;   open: its handler swaps them
.open:
    cmp byte [w16_dcon], 0
    je .no
    cmp byte [w16_dchide], 0
    jne .no
    mov bx, [w16_dcwnd]
    or bx, bx
    jz .no
    test word [bx + W16W_STYLE + 2], WS_CLIPCH_HI
    jz .no
    ICALL w16_origin                ; AX/DX = its client's top left
    jc .no
    mov di, ax                      ; DI/CX = the origin
    mov cx, dx
    ICALL w16_rec2hwnd
    mov [bp + HO_HWND], ax
    mov si, w16_wnd
.kid:
    mov al, [si + W16W_FLAGS]
    and al, W16WF_USED | W16WF_VIS | W16WF_DYING
    cmp al, W16WF_USED | W16WF_VIS
    jne .next
    test word [si + W16W_STYLE + 2], WS_CHILD_HI
    jz .next
    mov ax, [bp + HO_HWND]
    cmp [si + W16W_PARENT], ax
    jne .next
    mov ax, [si + W16W_X]           ; its window rectangle on the screen,
    add ax, di                      ;   cut to the clip
    cmp ax, [w16_cl]
    jge .l
    mov ax, [w16_cl]
.l:
    mov [bp + HO_HL], ax
    mov ax, [si + W16W_Y]
    add ax, cx
    cmp ax, [w16_ct]
    jge .t
    mov ax, [w16_ct]
.t:
    mov [bp + HO_HT], ax
    mov ax, [si + W16W_X]
    add ax, [si + W16W_CX]
    add ax, di
    dec ax
    cmp ax, [w16_cr]
    jle .r
    mov ax, [w16_cr]
.r:
    mov [bp + HO_HR], ax
    cmp ax, [bp + HO_HL]
    jl .next
    mov ax, [si + W16W_Y]
    add ax, [si + W16W_CY]
    add ax, cx
    dec ax
    cmp ax, [w16_cb]
    jle .b
    mov ax, [w16_cb]
.b:
    mov [bp + HO_HB], ax
    cmp ax, [bp + HO_HT]
    jge .hole
.next:
    add si, W16W_SIZE
    cmp si, w16_wnd + W16_MAXWND * W16W_SIZE
    jb .kid
.no:
    mov bx, [bp + HO_SLOT]
    stc
    jmp .out
.hole:
    mov ax, [w16_cl]                ; the clip and the position, kept
    mov [bp + HO_CL], ax
    mov ax, [w16_ct]
    mov [bp + HO_CT], ax
    mov ax, [w16_cr]
    mov [bp + HO_CR], ax
    mov ax, [w16_cb]
    mov [bp + HO_CB], ax
    mov ax, [w16_curx]
    mov [bp + HO_CX], ax
    mov ax, [w16_cury]
    mov [bp + HO_CY], ax
    mov word [bp + HO_PASS], 0
.pass:
    mov ax, [bp + HO_CL]            ; the band: the clip, then cut
    mov [w16_cl], ax
    mov ax, [bp + HO_CT]
    mov [w16_ct], ax
    mov ax, [bp + HO_CR]
    mov [w16_cr], ax
    mov ax, [bp + HO_CB]
    mov [w16_cb], ax
    mov al, [bp + HO_PASS]
    cmp al, 1
    jb .above
    je .below
    mov dx, [bp + HO_HT]            ; left and right: the hole's rows
    mov [w16_ct], dx
    mov dx, [bp + HO_HB]
    mov [w16_cb], dx
    cmp al, 3
    je .right
    mov dx, [bp + HO_HL]            ; left of it
    dec dx
    mov [w16_cr], dx
    jmp short .run
.right:
    mov dx, [bp + HO_HR]
    inc dx
    mov [w16_cl], dx
    jmp short .run
.above:
    mov dx, [bp + HO_HT]
    dec dx
    mov [w16_cb], dx
    jmp short .run
.below:
    mov dx, [bp + HO_HB]
    inc dx
    mov [w16_ct], dx
.run:
    mov ax, [bp + HO_CX]
    mov [w16_curx], ax
    mov ax, [bp + HO_CY]
    mov [w16_cury], ax
    mov ax, KERNEL_SEG              ; as the gate gives a handler
    mov es, ax
    mov bx, [bp + HO_SLOT]
    mov ax, [w16_nargb]
    ICALL w16_dispatch1
    mov [bp + HO_AX], ax
    mov [bp + HO_DX], dx
    cmp byte [w16_state], W16S_ENDED
    je .done
    inc byte [bp + HO_PASS]
    cmp byte [bp + HO_PASS], 4
    jb .pass
.done:
    mov ax, [bp + HO_CL]            ; the clip as it was
    mov [w16_cl], ax
    mov ax, [bp + HO_CT]
    mov [w16_ct], ax
    mov ax, [bp + HO_CR]
    mov [w16_cr], ax
    mov ax, [bp + HO_CB]
    mov [w16_cb], ax
    mov ax, [bp + HO_AX]
    mov dx, [bp + HO_DX]
    mov bx, [bp + HO_SLOT]
    clc
.out:
    mov sp, bp
    pop bp
    pop es
    pop di
    pop si
    pop cx
    ret

section .text
