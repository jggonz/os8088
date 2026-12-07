; =============================================================================
; os8088 - apps/telnet/teser.inc
;
; SERIAL CONNECTIONS OVER OSAPI_SERIAL (SPEC.md 70.14, 115)
;
; Lets Telnet connect directly to COM1 (3F8h) or COM2 (2F8h) with no network
; driver loaded, using the on-demand SERIAL.DRV desktop serial lease.
;
; --- TASK SPLIT --------------------------------------------------------------
; Open (AL=0, loads SERIAL.DRV from disk) and Close (AL=1, drops SERIAL.DRV)
; run ONLY on the UI task via W_ONWAKE (ts_wake) with no gfx lock held, so a
; floppy read never stalls under the lock and the worker never races teardown.
; Read/Write (AL=2..5) run on the worker while [te_state] == TS_UP.
;
; --- WIRE SEMANTICS ----------------------------------------------------------
; Raw 8-bit clean (8N1): RFC 854 IAC processing is bypassed in both directions,
; Enter sends bare CR (0x0D), and Zmodem receive + ANSI-BBS + full screen all
; ride on top unchanged. Optional Local Echo queues keystrokes into a 32-byte
; ring that the worker drains into te_pbyte, keeping the worker the sole writer
; of con_scr.
; =============================================================================

SR_NONE     equ 0
SR_OPEN     equ 1
SR_CLOSE    equ 2

TS_NBAUDS   equ 9
TS_BAUD_DEF equ 4                   ; 9600 baud (OSAPI_SERIAL default)
TS_ECSZ     equ 32                  ; local-echo ring (power of two)

; -----------------------------------------------------------------------------
; ts_parse - inspect te_hbuf for COM1 / COM2 [:BAUD]
; out: CF=1: not a serial address (use TCP)
;      CF=0, AX=0: valid serial address; sets te_ser_port, te_ser_div, te_ser_bidx
;      CF=0, AX=1: COM1/COM2 with an unsupported :BAUD suffix
; preserves: BX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
ts_parse:
    push bx
    push cx
    push dx
    push si
    push di
    mov si, te_hbuf
.sp:
    cmp byte [si], ' '
    jne .chk
    inc si
    jmp short .sp
.chk:
    mov al, [si]
    and al, 0xDF
    cmp al, 'C'
    jne .notser
    mov al, [si+1]
    and al, 0xDF
    cmp al, 'O'
    jne .notser
    mov al, [si+2]
    and al, 0xDF
    cmp al, 'M'
    jne .notser
    mov al, [si+3]
    sub al, '0'
    cmp al, 1
    jb .notser
    cmp al, 2
    ja .notser
    mov dl, al                      ; DL = 1 (COM1) or 2 (COM2)
    mov al, [si+4]
    or al, al
    jz .defbaud
    cmp al, ' '
    je .trail
    cmp al, ':'
    jne .notser                     ; e.g. com1.example.com -> TCP hostname
    add si, 5
    cmp byte [si], 0
    je .defbaud                     ; COM1: -> default baud
    ; match NUL/space-ended decimal string at DS:SI against ts_bstr[0..8]
    xor bx, bx
.bnext:
    mov di, [ts_bstr + bx]
    push si
.bcmp:
    mov al, [si]
    cmp al, ' '
    jne .bch
    xor al, al                      ; trailing space ends the baud token
.bch:
    cmp al, [di]
    jne .bmis
    or al, al
    jz .bmatch
    inc si
    inc di
    jmp short .bcmp
.bmis:
    pop si
    add bx, 2
    cmp bx, TS_NBAUDS * 2
    jb .bnext
    mov ax, 1                       ; unsupported baud
    clc
    jmp short .out
.bmatch:
    pop si
    shr bx, 1                       ; BL = matched baud index
    jmp short .store
.trail:                             ; accept trailing spaces after COM1/COM2
    add si, 5
.tsp:
    mov al, [si]
    or al, al
    jz .defbaud
    cmp al, ' '
    jne .notser
    inc si
    jmp short .tsp
.defbaud:
    mov bl, [te_baud_idx]
    xor bh, bh
.store:
    mov [te_ser_port], dl
    mov [te_ser_bidx], bl
    mov al, [ts_bdiv + bx]
    mov [te_ser_div], al
    xor ax, ax
    clc
    jmp short .out
.notser:
    stc
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; ts_wake - UI-task serial Open/Close handler (called from W_ONWAKE, no lock)
; preserves: all registers and flags
; -----------------------------------------------------------------------------
ts_wake:
    pushf
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp byte [te_txm], 0
    jne .out                        ; never load/drop SERIAL.DRV inside FSX
    mov al, [te_ser_req]
    cmp al, SR_OPEN
    je .do_open
    cmp al, SR_CLOSE
    je .do_close
    jmp .out
.do_close:
    call ts_close_now
    jmp .out
.do_open:
    cmp byte [te_ser_open], 0
    jne .call_open
    mov dx, ds                      ; pin region before publishing te_sbuf
    xor ax, ax                      ; (DS is the region's name on kern_mega too)
    call OSAPI_MEM_MOVABLE
.call_open:
    push ds
    pop es
    mov bl, [te_ser_port]
    or bl, 0x80                     ; user named this port (SPEC.md 115.1.1)
    mov bh, [te_ser_div]
    xor ax, ax                      ; AL = 0 Open
    mov si, te_sbuf
    call OSAPI_SERIAL
    jnc .opened
    cmp ax, 4                       ; older SERIAL.DRV before 115.1.1?
    jne .refused
    mov bl, [te_ser_port]
    mov bh, [te_ser_div]
    xor ax, ax
    mov si, te_sbuf
    call OSAPI_SERIAL
    jc .refused
.opened:
    mov byte [te_ser_open], 1
    mov byte [te_ser_old], 0
    call ts_fmt_stat                ; build "COMn <baud> 8N1" in te_serstat
    mov byte [te_ser_req], SR_NONE
    mov byte [te_state], TS_UP
    jmp short .paint
.refused:
    push ax
    mov byte [te_ser_open], 0
    mov byte [te_ser], 0
    mov dx, ds
    mov ax, te_escape.stay
    call OSAPI_MEM_MOVABLE          ; unpin region
    pop ax
    cmp ax, 9
    jbe .eknown
    mov ax, 5
.eknown:
    shl ax, 1
    mov bx, ax
    mov ax, [ts_errs + bx]
    mov [te_msg], ax
    mov byte [te_ser_req], SR_NONE
    mov byte [te_state], TS_ERR
.paint:
    call ts_drawchrome
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; ts_close_now - synchronously release the serial lease on the UI task
; preserves: all registers
; -----------------------------------------------------------------------------
ts_close_now:
    push ax
    push dx
    cmp byte [te_ser_open], 0
    je .clr
    mov al, 1                       ; AL = 1 Close
    call OSAPI_SERIAL
    mov byte [te_ser_open], 0
    mov dx, ds
    mov ax, te_escape.stay
    call OSAPI_MEM_MOVABLE          ; region may move again (SPEC.md 115)
.clr:
    mov byte [te_ser], 0
    mov byte [te_ser_req], SR_NONE
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ts_drawchrome - refresh status line and Connect/Close button from UI wake
; preserves: all registers
; -----------------------------------------------------------------------------
ts_drawchrome:
    push ax
    push bx
    push si
    cmp byte [te_txm], 0
    jne .out
    call OSAPI_GFX_LOCK
    mov bx, [te_win]
    call OSAPI_WM_OBSCURED
    jc .un
    cmp byte [te_abon], 0
    jne .un
    mov si, bx
    call te_layout
    call te_status
    call te_button
    call te_promise
.un:
    call OSAPI_GFX_UNLOCK
.out:
    pop si
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ts_req_close - worker-side serial close: stop using UART, ask UI to release
; preserves: all registers
; -----------------------------------------------------------------------------
ts_req_close:
    push bx
    mov byte [te_want], 0
    mov byte [te_state], TS_DOWN
    mov byte [te_dirty], 1
    mov byte [te_ser_req], SR_CLOSE
    mov bx, [te_win]
    call OSAPI_WM_WAKE
    pop bx
    ret

; -----------------------------------------------------------------------------
; ts_flushtx - worker-side serial TX from te_txb ring
; in:  BX = te_txr, CX = contiguous run length (1..TE_TX), DS:SI = te_txb + BX
; out: CF=0; updates [te_txr] by bytes accepted
; -----------------------------------------------------------------------------
ts_flushtx:
    push ax
    push bx
    push cx
    push si
    cmp cx, 255
    jbe .lenok
    mov cx, 255
.lenok:
    cmp byte [te_ser_old], 0
    jne .byte_loop
    mov al, 4                       ; AL = 4 Write block (SPEC.md 115.1.2)
    call OSAPI_SERIAL
    jnc .adv_ax
    cmp ax, 5
    jne .done                       ; lease closed/busy: drop out cleanly
    mov byte [te_ser_old], 1
.byte_loop:
    push dx
    xor dx, dx                      ; DX = bytes sent
.bl:
    push cx
    mov cl, [si]
    mov al, 3                       ; AL = 3 Write byte
    call OSAPI_SERIAL
    pop cx
    jc .bdone                       ; AX=7 TX full (or lease closed)
    inc si
    inc dx
    loop .bl
.bdone:
    mov ax, dx
    pop dx
.adv_ax:
    add bx, ax
    and bx, TE_TX - 1
    mov [te_txr], bx
.done:
    clc
    pop si
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ts_rx - worker-side serial RX into te_rx
; out: CX = bytes read (0..255), CF=0
; preserves: AX, BX, DX, SI, DI
; -----------------------------------------------------------------------------
ts_rx:
    push ax
    push di
    mov di, te_rx
    mov cx, 255
    cmp byte [te_ser_old], 0
    jne .byte_loop
    mov al, 5                       ; AL = 5 Read block (SPEC.md 115.1.2)
    call OSAPI_SERIAL
    jnc .got_blk
    cmp ax, 5
    jne .none
    mov byte [te_ser_old], 1
.byte_loop:
    push dx
    xor dx, dx
.rl:
    mov al, 2                       ; AL = 2 Read byte
    call OSAPI_SERIAL
    jc .rdone
    mov [di], al
    inc di
    inc dx
    loop .rl
.rdone:
    mov cx, dx
    pop dx
    jmp short .out
.got_blk:
    xor ah, ah                      ; AH is sticky LSR/overflow; AL is count
    mov cx, ax
    jmp short .out
.none:
    xor cx, cx
.out:
    clc
    pop di
    pop ax
    ret

; -----------------------------------------------------------------------------
; ts_echo_put - UI-task helper: queue AL into local-echo ring (CR -> CR LF)
; preserves: all registers
; -----------------------------------------------------------------------------
ts_echo_put:
    cmp byte [te_echo], 0
    je .out
    call ts_echo_q1
    cmp al, 13
    jne .out
    push ax
    mov al, 10
    call ts_echo_q1
    pop ax
.out:
    ret

ts_echo_q1:
    push bx
    push cx
    pushf
    cli
    mov bl, [te_ecw]
    xor bh, bh
    mov cl, bl
    inc cl
    and cl, TS_ECSZ - 1
    cmp cl, [te_ecr]
    je .full
    mov [te_ecb + bx], al
    mov [te_ecw], cl
.full:
    popf
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; ts_echo_drain - worker-side helper: feed queued local-echo bytes to te_pbyte
; preserves: all registers
; -----------------------------------------------------------------------------
ts_echo_drain:
    push ax
    push bx
.next:
    mov bl, [te_ecr]
    cmp bl, [te_ecw]
    je .out
    xor bh, bh
    mov al, [te_ecb + bx]
    inc bl
    and bl, TS_ECSZ - 1
    mov [te_ecr], bl
    cmp byte [te_zon], 0
    jne .next                       ; don't scribble over a Zmodem transfer
    call te_pbyte
    jmp short .next
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ts_fmt_stat - build "COMn <baud> 8N1" in te_serstat
; preserves: all registers
; -----------------------------------------------------------------------------
ts_fmt_stat:
    push ax
    push bx
    push si
    push di
    push es
    push ds
    pop es
    cld
    mov di, te_serstat
    mov si, ts_s_com
    call ts_cpstr
    mov al, [te_ser_port]
    add al, '0'
    stosb
    mov al, ' '
    stosb
    mov bl, [te_ser_bidx]
    xor bh, bh
    shl bx, 1
    mov si, [ts_bstr + bx]
    call ts_cpstr
    mov si, ts_s_8n1
    call ts_cpstr
    xor al, al
    stosb
    pop es
    pop di
    pop si
    pop bx
    pop ax
    ret

; --- ts_cpstr - copy NUL-terminated DS:SI to ES:DI (leaving DI on the end) ---
ts_cpstr:
.l:
    lodsb
    or al, al
    jz .d
    stosb
    jmp short .l
.d:
    ret

; -----------------------------------------------------------------------------
; ts_label - keep Serial menu items synchronized with state/baud/echo
; preserves: all registers
; -----------------------------------------------------------------------------
ts_label:
    push ax
    push bx
    push si
    push di
    push es
    push ds
    pop es
    cld
    ; Connect COM1 / COM2: greyed while connecting or connected (SPEC.md 47)
    mov al, [te_state]
    mov si, ts_it_c1
    mov bx, ts_it_c2
    cmp al, TS_OPEN
    je .dis
    cmp al, TS_WAIT
    je .dis
    cmp al, TS_UP
    jne .cset
.dis:
    dec si                          ; MENU_DIS prefix byte
    dec bx
.cset:
    mov [te_i_ser + 0*2], si
    mov [te_i_ser + 1*2], bx
    ; Baud: <rate>
    mov di, te_it_baud
    mov si, ts_s_baudp
    call ts_cpstr
    mov bl, [te_baud_idx]
    xor bh, bh
    shl bx, 1
    mov si, [ts_bstr + bx]
    call ts_cpstr
    xor al, al
    stosb
    ; Local Echo / Local Echo (on)
    mov ax, ts_it_ec0
    cmp byte [te_echo], 0
    je .eset
    mov ax, ts_it_ec1
.eset:
    mov [te_i_ser + 3*2], ax
    pop es
    pop di
    pop si
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; ts_menu - handle Serial menu commands (AL = 0..3)
; preserves: all registers
; -----------------------------------------------------------------------------
ts_menu:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp al, 2
    je .baud
    cmp al, 3
    je .echo
    ; 0 = Connect COM1, 1 = Connect COM2
    mov bl, [te_state]
    cmp bl, TS_OPEN
    je .out
    cmp bl, TS_WAIT
    je .out
    cmp bl, TS_UP
    je .out
    mov cl, al
    add cl, '1'
    push ds
    pop es
    cld
    mov di, te_hbuf
    mov si, ts_s_com
    call ts_cpstr
    mov al, cl
    stosb                           ; '1' or '2'
    mov al, ':'
    stosb
    mov bl, [te_baud_idx]
    xor bh, bh
    shl bx, 1
    mov si, [ts_bstr + bx]
    call ts_cpstr
    xor al, al
    stosb
    mov si, te_line
    call os88line_resync
    call te_toggle
    jmp short .out
.baud:
    mov al, [te_baud_idx]
    inc al
    cmp al, TS_NBAUDS
    jb .bset
    xor al, al
.bset:
    mov [te_baud_idx], al
    call ts_label
    jmp short .out
.echo:
    xor byte [te_echo], 1
    call ts_label
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- tables and strings ------------------------------------------------------
ts_bdiv:    db 192, 96, 48, 24, 12, 6, 3, 2, 1
ts_bstr:    dw ts_b0, ts_b1, ts_b2, ts_b3, ts_b4, ts_b5, ts_b6, ts_b7, ts_b8
ts_b0:      db '600', 0
ts_b1:      db '1200', 0
ts_b2:      db '2400', 0
ts_b3:      db '4800', 0
ts_b4:      db '9600', 0
ts_b5:      db '19200', 0
ts_b6:      db '38400', 0
ts_b7:      db '57600', 0
ts_b8:      db '115200', 0

ts_s_com:   db 'COM', 0
ts_s_8n1:   db ' 8N1', 0
ts_s_baudp: db 'Baud: ', 0
ts_s_baud:  db 'Unsupported baud', 0

ts_errs:    dw ts_e_bad, ts_e_busy, ts_e_settle, ts_e_mouse, ts_e_absent
            dw ts_e_bad, ts_e_bad, ts_e_bad, ts_e_drv, ts_e_bios
ts_e_busy:  db 'Serial port busy', 0
ts_e_settle: db 'Move mouse first', 0
ts_e_mouse: db 'Mouse is on port', 0
ts_e_absent: db 'Port not present', 0
ts_e_bad:   db 'Serial error', 0
ts_e_drv:   db 'Need SERIAL.DRV', 0
ts_e_bios:  db 'Port not in BIOS', 0

te_m_ser:   db 'Serial', 0
te_i_ser:   dw ts_it_c1, ts_it_c2, te_it_baud, ts_it_ec0
ts_it_c10:  db MENU_DIS
ts_it_c1:   db 'Connect COM1', 0
ts_it_c20:  db MENU_DIS
ts_it_c2:   db 'Connect COM2', 0
ts_it_ec0:  db 'Local Echo', 0
ts_it_ec1:  db 'Local Echo (on)', 0
