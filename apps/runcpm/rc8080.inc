; NEC 8080 transient backend (§74). Only _rc_has8080 is called on Intel.
; NEC V20/V30 User's Manual, section 8: CS fetches, DS addresses data,
; AL/BX/CX/DX/BP are A/HL/BC/DE/SP. RETEM restores the incoming FLAGS,
; so CALLN captures the *guest's* flags before returning through RETEM.
section .bss
RC80_LOOP_COPIES equ 8
RC80_LOOP_BYTES  equ 6
rc80_code: resb RC80_LOOP_COPIES * (RC80_LOOP_BYTES + 3)

section .text
; AAD identifies a family; check the mode itself before offering the loader.
; Borrow vector 90h so the immediate is also a NOP if a core skips only 0F FF.
_rc_has8080:
    call OSAPI_CPU_INFO
    test ah, CPU_F_NEC
    jz .absent
    pushf
    cli
    push es
    xor bx, bx
    mov es, bx
    mov di, 90h*4
    push word [es:di]
    push word [es:di+2]
    push word [es:6*4]
    push word [es:6*4+2]
    mov word [es:di], .probe
    mov [es:di+2], cs
    mov word [es:6*4], .invalid
    mov [es:6*4+2], cs
    mov dx, 8080h
    db 0fh, 0ffh, 90h                  ; BRKEM
.resume:
    pop word [es:6*4+2]
    pop word [es:6*4]
    pop word [es:di+2]
    pop word [es:di]
    pop es
    popf
    cmp bx, 8080h
    jne .absent
    mov ax, 1
    ret
.absent:
    xor ax, ax
    ret
.probe:
    db 0ebh, 03h                        ; 8080: XCHG, INX B. x86: JMP .iret
    db 0edh, 0fdh, 90h                  ; 8080: RETEM
.iret:
    iret
.invalid:
    push bp
    mov bp, sp
    mov word [bp+2], .resume
    pop bp
    iret

; int rc_run8080(int n). One credit per bounded block or virtual instruction.
; DS = guest, ES = package, SI = guest PC. The published register file
; stays current across blocks. No kernel call or yield while a vector is lent.
_rc_run8080:
    push bp
    mov bp, sp
    mov ax, [bp+4]
    push ds
    push es
    push ds
    pop es
    mov [es:_rc_z+RZ_CNT], ax
    mov ds, [es:_rc_z+RZ_SEG]
    mov si, [es:_rc_z+RZ_PC]
.next:
    mov di, rc80_code
.copy:
    xor bx, bx
    mov bl, [si]
    mov al, [cs:rc80_length+bx]
    or al, al
    jz .boundary
    cbw                             ; negative length ends a block after a store
    jns .ordinary
    neg ax
    mov cx, ax
    rep movsb
    jmp short .execute
.ordinary:
    mov cx, ax
    rep movsb
    cmp di, rc80_code+30            ; room for one last three-byte instruction
    jb .copy
    jmp short .execute
.boundary:
    cmp di, rc80_code
    je .special
    ; A short read-only body ending in Jcc back to its first byte can stay
    ; on the chip for several iterations. Stores always took .execute above.
    mov ax, bx
    and al, 0c7h
    cmp al, 0c2h
    jne .execute
    mov cx, di
    sub cx, rc80_code
    cmp cx, RC80_LOOP_BYTES
    ja .execute
    mov dx, si
    sub dx, cx
    cmp dx, [si+1]
    jne .execute
    call rc80_loop
    jmp .next_or_out
.execute:
    call rc80_finish
    call rc80_enter
    jmp .charge

.special:
    inc si
    cmp bl, 0x76
    je .halt
    cmp bl, 0xcf
    je .rst1
    cmp bl, 0xd7
    jne .io
    cmp si, 0xed01                      ; PC just past the BDOS handoff
    je .bdos
    jmp short .flow                     ; an ordinary RST 2 in a transient
.rst1:
    mov ax, si
    sub ax, 0xff01                      ; 33 BIOS stubs, three bytes apart
    cmp ax, 3*32
    ja .flow
    mov cl, 3
    div cl
    test ah, ah
    jz .bios
    jmp short .flow
.io:
    cmp bl, 0xd3                        ; OUT consumes its port number
    je .port
    cmp bl, 0xdb                        ; open bus follows RunCPM's IN = 0
    jne .interrupt
    mov byte [es:_rc_z+RZ_AF], 0
.port:
    inc si
    jmp short .charge
.interrupt:
    cmp bl, 0xf3                        ; guest DI / EI: no interrupt source
    je .charge
    cmp bl, 0xfb
    je .charge
    cmp bl, 0xe9                        ; PCHL
    jne .flow
    mov si, [es:_rc_z+RZ_HL]
    jmp short .charge
.flow:
    call rc80_flow
    jc .unsupported
.charge:
    dec word [es:_rc_z+RZ_CNT]
.next_or_out:
    jnz .next
    mov ax, RC_RUN_SLICE
    jmp short .exit
.bios:
    mov ax, RC_RUN_BIOS
    jmp short .trap
.bdos:
    mov ax, RC_RUN_BDOS
.trap:
    dec word [es:_rc_z+RZ_CNT]           ; even consecutive handoffs yield
    jmp short .exit
.halt:
    mov ax, RC_RUN_HALT
    jmp short .stopped
.unsupported:
    mov ax, 4                            ; RC_RUN_BAD8080
.stopped:
    dec si
.exit:
    mov [es:_rc_z+RZ_PC], si
    mov [es:_rc_z+RZ_REASON], ax
    pop es
    pop ds
    pop bp
    ret

; BL = virtual opcode. Only documented 8080 control transfers get here.
; Decode low three bits after handling the three unconditional forms.
rc80_flow:
    cmp bl, 0xc0
    jb .bad
    cmp bl, 0xc3
    je .jump
    cmp bl, 0xcd
    je .call
    cmp bl, 0xc9
    je .ret
    mov al, bl
    and al, 7
    cmp al, 7
    je .rst
    test al, 1
    jnz .bad
    ; Rcc (0), Jcc (2), Ccc (4). All x6 immediates are native.
    call rc80_condition
    jnz .untaken
    test al, al
    jz .ret
    cmp al, 2
    je .jump
.call:
    mov dx, [si]
    inc si
    inc si
.push:
    mov bx, [es:_rc_z+RZ_SP]
    sub bx, 2
    mov [es:_rc_z+RZ_SP], bx
    mov [bx], si
    mov si, dx
    clc
    ret
.rst:
    and bx, 38h
    mov dx, bx
    jmp short .push
.jump:
    mov si, [si]
    clc
    ret
.ret:
    mov bx, [es:_rc_z+RZ_SP]
    mov si, [bx]
    inc bx
    inc bx
    mov [es:_rc_z+RZ_SP], bx
    clc
    ret
.untaken:
    test al, al
    jz .done
    inc si
    inc si
.done:
    clc
    ret
.bad:
    stc
    ret

; ZF set when BL's 8080 condition is satisfied. Preserves AL and SI.
rc80_condition:
    mov dl, bl
    mov cl, 4
    shr bl, cl
    and bx, 3
    mov ah, [cs:.masks+bx]              ; Z, C, P, S
    test ah, [es:_rc_z+RZ_AF+1]
    mov ah, 0
    jz .condition
    mov ah, 8
.condition:
    xor ah, dl
    test ah, 8
    ret
.masks: db 40h, 1, 4, 80h

RC80_ENTER equ 60h
RC80_LEAVE equ 61h

rc80_finish:
    mov al, 0c3h                        ; JMP trusted mode-switch tail
    stosb
    mov ax, rc80_return
    stosw
    ret
rc80_return:
    db 0edh, 0edh, RC80_LEAVE           ; CALLN capture the flags
    db 0edh, 0fdh                       ; RETEM

; SI = original Jcc, BL = opcode, CX = length. Each copy except the last
; exits early on the inverse condition. The last leaves the decision to
; the host, which can return a slice with the correct next guest PC.
rc80_loop:
    push si
    push ds
    push es
    pop ds
    mov dx, RC80_LOOP_COPIES-1
    xor bl, 8                           ; inverse Jcc
.emit:
    mov al, bl
    stosb
    mov ax, rc80_return
    stosw
    mov si, rc80_code
    push cx
    rep movsb
    pop cx
    dec dx
    jnz .emit
    call rc80_finish
    pop ds
    pop si
.run:
    call rc80_enter
    mov bl, [si]
    call rc80_condition
    jnz .finished
    dec word [es:_rc_z+RZ_CNT]
    jnz .run
    mov si, [si+1]                      ; taken; resume the loop next wake
    ret
.finished:
    add si, 3
    dec word [es:_rc_z+RZ_CNT]
    ret

rc80_enter:
    pushf
    cli
    push es
    xor ax, ax
    mov es, ax
    mov di, RC80_ENTER*4
    push word [es:di]
    push word [es:di+2]
    push word [es:di+4]
    push word [es:di+6]
    mov word [es:di], rc80_code
    mov [es:di+2], cs
    mov word [es:di+4], rc80_capture
    mov [es:di+6], cs
    mov ax, [cs:_rc_z+RZ_AF]
    mov bx, [cs:_rc_z+RZ_HL]
    mov cx, [cs:_rc_z+RZ_BC]
    mov dx, [cs:_rc_z+RZ_DE]
    mov bp, [cs:_rc_z+RZ_SP]
    sahf
    db 0x0f, 0xff, RC80_ENTER           ; BRKEM imm8 (package only)
    pop word [es:di+6]
    pop word [es:di+4]
    pop word [es:di+2]
    pop word [es:di]
    pop es
    popf
    mov [es:_rc_z+RZ_AF], ax
    mov [es:_rc_z+RZ_HL], bx
    mov [es:_rc_z+RZ_BC], cx
    mov [es:_rc_z+RZ_DE], dx
    mov [es:_rc_z+RZ_SP], bp
    ret

rc80_capture:
    push bp
    mov bp, sp
    mov ah, [bp+6]                      ; CALLN's stacked FLAGS (SS)
    pop bp
    iret                                ; back to the trusted RETEM

; Signed instruction lengths. Zero transfers to the virtual boundary above.
; Every guest store ends the block, including PUSH, XTHL and INR/DCR M.
; Undefined opcodes (especially ED CALLN/RETEM), I/O, EI/DI, HALT and all
; changes of PC have zero length. Immediate data is copied without decoding.
rc80_length:
    db 1,3,-1,1,1,1,2,1,  0,1,1,1,1,1,2,1   ; 00..0f
    db 0,3,-1,1,1,1,2,1,  0,1,1,1,1,1,2,1   ; 10..1f
    db 0,3,-3,1,1,1,2,1,  0,1,3,1,1,1,2,1   ; 20..2f
    db 0,3,-3,1,-1,-1,-2,1, 0,1,3,1,1,1,2,1 ; 30..3f
    times 3*16 db 1                         ; 40..6f MOV register
    db -1,-1,-1,-1,-1,-1,0,-1              ; 70..77 MOV M,r / HALT
    times 8+64 db 1                         ; 78..bf MOV A,r / ALU
    db 0,1,0,0,0,-1,2,0,  0,0,0,0,0,0,2,0   ; c0..cf
    db 0,1,0,0,0,-1,2,0,  0,0,0,0,0,0,2,0   ; d0..df
    db 0,1,0,-1,0,-1,2,0, 0,0,0,1,0,0,2,0   ; e0..ef
    db 0,1,0,0,0,-1,2,0,  0,1,0,0,0,0,2,0   ; f0..ff
