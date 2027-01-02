; dm_file.inc - \SYSTEM\APPDATA\DOMINO.DAT through apps/os88data.inc, and the
; cable's flush. Near cdecl (SPEC.md 73.3).
%include "os88data.inc"
section .text
dm_fname: db 'DOMINO.DAT', 0
dm_fst:   db 0                  ; os88data's byte for this file

; unsigned dm_load(void *buf, unsigned cap): the bytes read, 0 for none
_dm_load:
    push bp
    mov bp, sp
    push es
    push si
    push di
    push ds
    pop es
    mov bx, [bp+4]
    mov cx, [bp+6]
    xor dx, dx
    mov si, dm_fname
    call od_read
    jnc .ok
    xor ax, ax
.ok:
    pop di
    pop si
    pop es
    pop bp
    ret

; int dm_save(const void *buf, unsigned n): 0, or -1
_dm_save:
    push bp
    mov bp, sp
    push es
    push si
    push di
    push ds
    pop es
    mov bx, [bp+4]
    mov cx, [bp+6]
    mov si, dm_fname
    mov di, dm_fst
    call od_write
    mov ax, 0
    jnc .ok
    dec ax
.ok:
    pop di
    pop si
    pop es
    pop bp
    ret

; int dm_ck_room(void): the room's port (os88match.inc's MT_ON): 0 no room, 1
; wanted, 2 up, 3 refused or closed
_dm_ck_room:
    mov al, [mt_blk+MT_ON]
    xor ah, ah
    ret

; void dm_ck_flush(void): bytes waiting for the cable, into the lease's ring.
; Read and Write are the two serial calls the bracket allows
_dm_ck_flush:
    push bp
    push si
    push di
    cmp byte [lk_blk+LK_OPEN], 0
    je .shut
    call lk_flush
.shut:
    pop di
    pop si
    pop bp
    ret
