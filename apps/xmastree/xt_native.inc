; XMASTREE native bridges (SPEC.md 140, docs/XMASTREE-SPEC.md; SPEC.md 73.3).
; cdecl, near; BP, DS and ES preserved. Each bridge is a narrow door to an
; existing OS facility, copied from the package that proved it and named
; below - no package-private FAT, instance directory or decoder.
; Started by the skeleton; the Runtime lane owns it from here.
section .text

; int xt_data_enter(void) / void xt_data_back(void): SYSTEM/APPDATA on the
; instance's own volume and back (SPEC.md 19.9.1, apps/os88data.inc).
; From apps/boratype/bt_native.inc:5-11 (_bt_data_enter/_bt_data_back).
; 0 = standing in APPDATA, -1 = it could not be reached (nothing moved).
_xt_data_enter:
    mov byte [od_gen],0             ; qa2-01: never reuse a banked folder cluster (a disk may have been swapped)
    call od_enter
    sbb ax,ax
    ret
_xt_data_back:
    call od_back
    ret

; int xt_other_instance(void): 1 when another live XMASTREE window exists,
; which makes this instance read-only for saves (XMASTREE-SPEC, saves).
; From apps/boratype/bt_native.inc:17-52 (_bt_other_instance), the name
; renamed: walk OSAPI_WM_OWNSEG over every window slot and compare the
; pinned package header (SPEC.md 20.2) - magic 'O8' and the name bytes at
; +16..+24 "XMASTREE\0" - never a title that may change. Call from main
; BEFORE this instance's own window exists.
_xt_other_instance:
    push bp
    push es
    xor ax,ax
    mov cx,MAX_WIN
.slot:
    call OSAPI_WM_OWNSEG
    jc .next
    mov bx,ds
    cmp dx,bx
    je .next
    cmp dx,KERNEL_SEG
    je .next
    mov es,dx
    cmp word [es:0],384Fh
    jne .next
    cmp word [es:16],'XM'
    jne .next
    cmp word [es:18],'AS'
    jne .next
    cmp word [es:20],'TR'
    jne .next
    cmp word [es:22],'EE'
    jne .next
    cmp byte [es:24],0
    jne .next
    mov ax,1
    jmp short .out
.next:
    inc ax
    loop .slot
    xor ax,ax
.out:
    pop es
    pop bp
    ret

; int xt_decomp(unsigned srcseg, unsigned srcoff, unsigned packed,
;               unsigned dstseg, unsigned raw)
; LZ4 (OSAPI_LZ_LZ4 = 0) from srcseg:srcoff, `packed` bytes, into dstseg:0,
; exactly `raw` bytes (<= 64KB: a claim's base, as OSAPI_DECOMP requires DI =
; 0). 0 = decoded, -1 = refused (nothing past `raw` written).
; From apps/boratype/bt_native.inc:502-521 (_bt_anim_unpack), with the
; destination a parameter instead of the band.
_xt_decomp:
    push bp
    mov bp,sp
    push ds
    push es
    push si
    push di
    mov es,[bp+10]
    mov si,[bp+6]
    mov cx,[bp+8]
    mov dx,[bp+12]
    xor bx,bx
    xor di,di
    xor ax,ax
    mov ds,[bp+4]
    call OSAPI_DECOMP
    pop di
    pop si
    pop es
    pop ds
    sbb ax,ax
    pop bp
    ret

; int xt_ask(const char *message, void *window, int buttons)
; buttons = an OS88UI_A* set (1 Yes/No, 2 Save/Discard/Cancel, 3
; Cancel/Proceed); 0 = the alert is up, -1 = refused. The answer arrives in
; C's xt_alertdone(button), -1 = dismissed. From apps/byteopoly/bp_app.inc:
; 9-51 (_bp_ask / bp_ask_done), renamed.
_xt_ask:
    push bp
    mov bp,sp
    push es
    mov ax,KERNEL_SEG                ; os88ui_ask reads our record's caption
    mov es,ax                        ; through ES (SPEC.md 75.3.5)
    mov si,[bp+4]
    mov bx,[bp+6]
    mov ax,[bp+8]
    mov di,xt_ask_done
    call os88ui_ask
    mov ax,0
    jnc .ok
    dec ax
.ok:
    pop es
    pop bp
    ret
; the alert's completion: AL = the button, OS88UI_ACANCEL = dismissed
xt_ask_done:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cld
    xor ah,ah
    cmp al,OS88UI_ACANCEL
    jne .have
    mov ax,-1
.have:
    push ax
    call _xt_alertdone
    add sp,2
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; ---- the runtime's own stopwatch (XMASTREE-SPEC 7.3, the xmastreeperf row) --
; XT_PF_N slots, each {mark lo, hi, last lo, hi, max lo, hi}, in 838 ns units
; of apps/os88pit.inc's pit_now (an hour before it wraps). The package marks
; where work arises and takes spans where it ends; a host reader (MartyPC
; pkg_read of _xt_pf) reads last and max without pausing anything. Cheap
; enough to stay in the shipped build: a span is one pit_now and a compare.
XT_PF_N equ 14
; void xt_pf_mark(int i)
_xt_pf_mark:
    push bp
    mov bp,sp
    call pit_now
    mov bx,[bp+4]
    mov cx,bx
    shl bx,1
    add bx,cx
    shl bx,1
    shl bx,1                        ; i * 12
    mov [_xt_pf+bx],ax
    mov [_xt_pf+bx+2],dx
    pop bp
    ret
; void xt_pf_span(int i, int from): last[i] = now - mark[from], max[i] kept
_xt_pf_span:
    push bp
    mov bp,sp
    call pit_now
    mov bx,[bp+6]
    mov cx,bx
    shl bx,1
    add bx,cx
    shl bx,1
    shl bx,1                        ; from * 12
    sub ax,[_xt_pf+bx]
    sbb dx,[_xt_pf+bx+2]
    mov bx,[bp+4]
    mov cx,bx
    shl bx,1
    add bx,cx
    shl bx,1
    shl bx,1                        ; i * 12
    mov [_xt_pf+bx+4],ax
    mov [_xt_pf+bx+6],dx
    cmp dx,[_xt_pf+bx+10]
    jb .keep
    ja .new
    cmp ax,[_xt_pf+bx+8]
    jbe .keep
.new:
    mov [_xt_pf+bx+8],ax
    mov [_xt_pf+bx+10],dx
.keep:
    pop bp
    ret
; unsigned xt_pf_elapsed(int from): now - mark[from], saturated at 65535
; (55 ms): what a slice asks between strips
_xt_pf_elapsed:
    push bp
    mov bp,sp
    call pit_now
    mov bx,[bp+4]
    mov cx,bx
    shl bx,1
    add bx,cx
    shl bx,1
    shl bx,1                        ; from * 12
    sub ax,[_xt_pf+bx]
    sbb dx,[_xt_pf+bx+2]
    jz .fit
    mov ax,0FFFFh
.fit:
    pop bp
    ret
; void xt_pf_add(int i, int from): last[i] += now - mark[from] (32 bits),
; max[i] += 1 - an accumulator and its count, for the phases of a strip
_xt_pf_add:
    push bp
    mov bp,sp
    call pit_now
    mov bx,[bp+6]
    mov cx,bx
    shl bx,1
    add bx,cx
    shl bx,1
    shl bx,1                        ; from * 12
    sub ax,[_xt_pf+bx]
    sbb dx,[_xt_pf+bx+2]
    mov bx,[bp+4]
    mov cx,bx
    shl bx,1
    add bx,cx
    shl bx,1
    shl bx,1                        ; i * 12
    add [_xt_pf+bx+4],ax
    adc [_xt_pf+bx+6],dx
    add word [_xt_pf+bx+8],1
    adc word [_xt_pf+bx+10],0
    pop bp
    ret
section .bss
_xt_pf: resw XT_PF_N * 6
section .text

%include "os88pit.inc"
%include "os88data.inc"
section .text
