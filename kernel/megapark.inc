; =============================================================================
; kernel/megapark.inc - THE PARK STUB (docs/plans/completed/KERN-MEGA-DOS-PLAN.md 2.3
; step 9; kernel/megados.inc is the rest). Included by kernel/hiber.inc, in
; HIBER.DRV's `.modh`, under -DKERN_MEGA: mega_dosparkf copies it from there
; into the park's header, and it never runs where it is assembled.
;
; IT RUNS IN PLACE, ABOVE 1MB, IN PROTECTED MODE. kern_dos's kd_unpark opens
; A20, loads the GDT the kernel left in the header (MPK_GDT) and far-jumps to
; 08h:0, a code segment based at the park itself. So nothing of the way back
; executes in conventional memory - which the restore overwrites - or in the
; text framebuffer, which Bochs refuses to fetch instructions from at all.
;
; in:  protected mode, IF = 0, NMI off, CS = 08h (base the park), every PIC
;      line masked; the header's cells (MPK_C_*) and GDT written by the kernel;
;      DX:BX = the sum, CX = KB parked and SI:DI = the park's base, from
;      somewhere the header is NOT - kd_unpark's launch block, below 1MB -
;      so a header a stray write shrank cannot restore too little and still
;      agree with itself (KERN-MEGA-DOS-PLAN 10.4). W7's probe, which after
;      a reset has nothing else, passes the header's own. (A hibernate's
;      resume no longer comes through here: kernel/megares.inc.)
; out: the restore and a far jump to mega_dwake through the kernel's own
;      tables, or - the sum differs - a sentence, a key and a restart
;
; Every datum is `[x - mpk_stub]`, DS = 10h, the same base as CS.
; =============================================================================
cpu 286
; megados.inc's mega_dosgo, asserted here, past the equates it names
%if KDL_TICK - KDL_CLK != 10 || KDL_STAGE - KDL_TICK != 4
 %error "mega_dosgo writes KDL_CLK, KDL_TICK and KDL_STAGE as one run"
%endif
%if HS_MASKS - HS_MASKM != 1 || mega_dkm2 - mega_dkm1 != 1
 %error "mega_dosgo stores and masks HS_MASKM/S and mega_dkm1/2 a word at a time"
%endif
; MPKMARK col, char - DOSRMARK=1's trace (kernel/hbmark.inc), one character on
; row 7 of the text page kd_unpark left up, through 28h: the stub's CS is the
; park, so hbmark's CS-relative HBMARK would write above 1MB. Columns 40-44,
; after kd_unpark's own 'U' at 40 and clear of hbm_wake's 'W' at 78.
%ifdef DOSR_MARK
%macro MPKMARK 2
    push es
    push word 0x28
    pop es
    mov byte [es:HM_ROW + %1 * 2], %2
    mov byte [es:HM_ROW + %1 * 2 + 1], 0x07
    pop es
%endmacro
%else
%macro MPKMARK 2
%endmacro
%endif
mpk_stub:
    mov ax, 0x10
    mov ds, ax
    mov ss, ax
    mov es, ax
    mov sp, MPK_STACK
    cld
    MPKMARK 41, 'P'                 ; in protected mode, above 1MB
    push cx                         ; --- the cells, against what was passed:
    push dx                         ; SI:DI, DX:BX and CX in the cells' own
    push bx                         ; order, PBASE, PSUM and PKB, on the
    push si                         ; stack (whose ten bytes stay there:
    push di                         ; nothing unwinds it)
    mov si, sp
    mov di, MPK_C_PBASE
    mov cx, 5
    repe cmpsw
    jne .badc
    mov si, mpk_tabs - mpk_stub     ; ...the kernel's GDTR and IDTR, which are
    mov di, MPK_C_KGDTR             ; what the staging kernel wrote in here
    mov cx, 6
    repe cmpsw
    jne .badc
    cmp word [MPK_C_WAKE + 2], MEGA_SEL_CODE ; ...and where it jumps: one of the
    jne .badc                       ; two ways back in, and nothing else
    mov ax, [MPK_C_WAKE]
    cmp ax, mega_dwake              ; a PARK's wake: the check below
    je .pchk
    cmp ax, mega_hbwake             ; a resume's: no park, so nothing banked
    je .cells                       ; at MPK_SAVE to check against
.badc:
    jmp .bad
.pchk:                              ; a PARK keeps the KB and the base inside
    mov ax, [MPK_C_PKB]             ; the sum as well (MPS_PCHK), so a header
    cmp ax, [MPK_SAVE]              ; shrunk in BOTH places - W7's probe has
    jne .badc                       ; no other copy to pass - still differs
    mov ax, [MPK_C_PBASE]           ; from what was parked (kern_mega size
    cmp ax, [MPK_SAVE + 2]          ; pass 3: a park's wake jumped past this,
    jne .badc                       ; and a resume's skipped it on NREG = 0,
    mov ax, [MPK_C_PBASE + 2]       ; so it never ran)
    cmp ax, [MPK_SAVE + 4]
    jne .badc
.cells:
%ifdef MEGA_DIAG                    ; THE TIMES ARE MEGADIAG=1's (its DOSP
    call .pit                       ; line, megados.inc's MEGA_DPITCK): the
    xor ax, ax                      ; clock starts
    mov [MPK_C_PACC], ax
    mov [MPK_C_PACC + 2], ax
%endif
    ; --- the sum, over the list after the header's cells ----------------------
    mov cx, [MPK_NREG]
    mov si, MPK_REG
    xor ax, ax
    cwd
    jcxz .summed
.reg:
    push cx                         ; the regions left
    push word [si+6]                ; lines, then the window, as 32 bits each
    push word [si+4]
    push word [si+2]
    push word [si]
.chunk:
    mov bx, sp
    mov cx, [bx+4]
    or cx, [bx+6]
    jz .rdone
    mov cx, 1024
    cmp word [bx+6], 0
    jne .n
    cmp [bx+4], cx
    jae .n
    mov cx, [bx+4]
.n:
    sub [bx+4], cx
    sbb word [bx+6], 0
    push ax
    push dx
    push cx
    mov ax, [bx]
    mov dx, [bx+2]
    mov di, MPK_GDT + 0x18          ; 18h: the window
    call .desc
    pop cx
    pop dx
    pop ax
    push ds
    push word 0x18
    pop ds
    MPK_SUMLINES
    pop ds
%ifdef MEGA_DIAG
    push ax                         ; (BX is MPK_SUMLINES's: SP's, below)
    call .pit
    pop ax
%endif
    mov bx, sp
    inc word [bx+2]
    jmp .chunk
.rdone:
    add sp, 8
    pop cx
    add si, 8
    loop .reg
.summed:                            ; (SI = the list's end: the copies)
    cmp ax, [MPK_C_PSUM]
    jne .bad
    cmp dx, [MPK_C_PSUM + 2]
    jne .bad
    MPKMARK 42, 'S'                 ; the sum agrees
    ; --- THE COPIES, before the restore (MPK_NCPY) ----------------------------
    ; the banked table bytes back into the kernel's tables (MPK_PCPY), a runs
    ; park's later runs out of the image, and the HMA's 64KB (MC4). This stub
    ; runs on its own GDT with IF = 0 and NMI off, so the kernel's GDT, LDT
    ; and IDT are only data
    mov bp, [MPK_NCPY]
.cpy:
    or bp, bp
    jz .cpyd
    call .xcopy
    add si, MPK_CPYSZ
    dec bp
    jmp short .cpy
.cpyd:
    ; --- the restore: the IVT, then 500h .. P - never the BDA ----------------
    ; two copies of the list's kind, out of the image past the header, built
    ; on the stack and taken by .xcopy (kern_mega size pass 3: they were a
    ; loop and a .move of their own). The rest first, then the IVT: with IF
    ; = 0 and NMI off nothing between them reads either
    mov ax, [MPK_C_PBASE]
    mov dx, [MPK_C_PBASE + 2]
    add ax, MPK_HDR
    adc dx, 0                       ; DX:AX = the image of linear 0
    push 0                          ; the IVT: 400h bytes...
    push 0x400
    push 0                          ; ...to 0...
    push 0
    push dx                         ; ...from the image's
    push ax
    add ax, 0x500
    adc dx, 0
    mov bx, [MPK_C_PKB]
    mov cx, bx
    shl bx, 10
    shr cx, 6                       ; CX:BX = P, in bytes
    sub bx, 0x500
    sbb cx, 0
    push cx                         ; 500h .. P...
    push bx
    push 0
    push 0x500
    push dx
    push ax
    mov si, sp
    call .xcopy                     ; (SI kept)
    add si, MPK_CPYSZ
    call .xcopy
.restored:
    MPKMARK 43, 'R'                 ; conventional memory is back
%ifdef MEGA_DIAG                    ; BX = ms out, CX = ms back: mega_dwake
    call .pit                       ; reads them for MEGADIAG=1 alone
    mov ax, [MPK_C_PACC]            ; kern_dos left PIT channel 0 in the
    mov dx, [MPK_C_PACC + 2]        ; ROM's mode 3: two counts a clock
    mov bx, 2 * 1193
    mov cx, 0xFFFF
    cmp dx, bx
    jae .tset
    div bx
    mov cx, ax
.tset:
    mov bx, [MPK_C_POUT]
%endif
    MPKMARK 44, 'K'                 ; ...into the kernel's tables and out
    lgdt [MPK_C_KGDTR]              ; the kernel's own tables, verified
    lidt [MPK_C_KIDTR]
    jmp far [MPK_C_WAKE]            ; mega_dwake, or a resume's mega_hbwake

.bad:                               ; --- THE SUM DIFFERS (12.1 item 3) ---------
    MPKMARK 42, 'X'
    mov ax, [mpk_tabs - mpk_stub + 2] ; W7's anchor goes first: a park judged
    mov dx, [mpk_tabs - mpk_stub + 4] ; damaged is not one for the next boot to
    mov di, MPK_GDT + 0x18          ; find and take back (it did, in Bochs,
    call .desc                      ; with the header's own shrunk cells)
    push word 0x18
    pop es
    xor ax, ax
    xor di, di
    mov cx, 4
    rep stosw
    push word 0x28                  ; 28h: the text page kd_unpark left up
    pop es
    mov si, mpk_s_bad - mpk_stub
    mov di, 12 * 160
    mov ah, 0x4F
.say:
    lodsb
    or al, al
    jz .key
    stosw
    jmp short .say
.key:
    in al, 0x64                     ; ...a key: anything already waiting is
    test al, 1                      ; not the answer
    jz .k1
    in al, 0x60
    jmp short .key
.k1:
    in al, 0x64
    test al, 1
    jz .k1
    in al, 0x60
    test al, 0x80
    jnz .k1
    mov al, 0x8F                    ; a whole POST: shutdown code 0
    out 0x70, al
    xor al, al
    out 0x71, al
    xor cx, cx
.kbw:
    in al, 0x64
    test al, 2
    loopnz .kbw
    mov al, 0xFE                    ; the 8042's reset line
    out 0x64, al
.h:
    hlt
    jmp short .h

.xcopy:                             ; [SI] = {dd from, dd to, dd bytes}: the
    push word [si+10]               ; copy, 32KB a window. Clobbers AX BX CX
    push word [si+8]                ; DX DI
    push word [si+6]
    push word [si+4]
    push word [si+2]
    push word [si]
.xc:
    mov bx, sp                      ; [bx] from, [bx+4] to, [bx+8] bytes left
    mov cx, [bx+8]
    or cx, [bx+10]
    jz .xcd
    mov cx, 0x8000
    cmp word [bx+10], 0
    jne .xn
    cmp [bx+8], cx
    jae .xn
    mov cx, [bx+8]
.xn:
    sub [bx+8], cx
    sbb word [bx+10], 0
    mov ax, [bx]
    mov dx, [bx+2]
    mov di, MPK_GDT + 0x18
    call .desc
    mov ax, [bx+4]
    mov dx, [bx+6]
    mov di, MPK_GDT + 0x20
    call .desc
    add [bx], cx
    adc word [bx+2], 0
    add [bx+4], cx
    adc word [bx+6], 0
    push si
    push ds
    push es
    push word 0x18
    pop ds
    push word 0x20
    pop es
    xor si, si
    xor di, di
    shr cx, 1
    rep movsw
    pop es
    pop ds
    pop si
%ifdef MEGA_DIAG
    call .pit
%endif
    jmp short .xc
.xcd:
    add sp, 12
    ret

.desc:                              ; [DS:DI] = a 64KB data descriptor, base
    mov word [di], 0xFFFF           ; DX:AX
    mov [di+2], ax
    mov [di+4], dl
    mov byte [di+5], 0x92
    mov word [di+6], 0
    ret

%ifdef MEGA_DIAG
.pit:                               ; PIT ch0's counts since the last call,
    xor al, al                      ; into MPK_C_PACC. Clobbers AX, BX
    out 0x43, al
    in al, 0x40
    mov ah, al
    in al, 0x40
    xchg al, ah
    mov bx, [MPK_C_PPREV]
    mov [MPK_C_PPREV], ax
    sub bx, ax
    add [MPK_C_PACC], bx
    adc word [MPK_C_PACC + 2], 0
    ret
%endif

mpk_tabs    dw MEGA_GDT_N * 8 - 1   ; mega_gdtr and mega_idtr, as the cells
            dw 0, 0                 ; must hold them - their BASES written
            dw 256 * 8 - 1          ; in by mega_dstubup when the stub is
            dw 0, 0                 ; staged, the tables moving with the
                                    ; machine since KERN-MEGA-MEMORY-PLAN MC2
mpk_s_bad   db "os8088: "
mpk_s_name  db "            "       ; the program's name (mega_dosgo)
            db " wrote over the parked session. Press a key to restart.", 0
mpk_stub_end:
%if mpk_stub_end - mpk_stub > MPK_GDT
 %error "the park stub runs into its GDT in the park's header"
%endif
cpu 8086
