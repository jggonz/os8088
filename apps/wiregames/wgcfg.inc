; =============================================================================
; os8088 - apps/wiregames/wgcfg.inc
;
; SYSTEM\APPDATA\WIREGAME.CFG (SPEC.md 155.10), through apps/os88data.inc:
; lines of `key value`, 512 bytes at most.
;
;   nick PEDRO
;   room FLEET NIGHT
;   game 2                 the game Create offers first
;   server 10.7.0.1        what Connect to Address holds
;   sname DEN              this machine's name as a server (the nick, if none)
;   serve 1                a standing server from the start
;   g2 2 GAMES             where game 2 is: a volume's number and a folder
;
; Read once, in the first wake, and written whole by a later one when
; [wg_cfgowed] says so. Neither is said when it fails: the first run has no
; file, and a disk that cannot be written keeps the settings in memory.
;
; The file is a user's to edit, so each value is checked as a datagram's is.
; DS = ES = this package, DF = 0. Both change every register but BP.
; =============================================================================

    WGV cf_state, 1             ; os88data.inc's, for this file
    WGV ui_game, 2              ; the Create face's pick, 0-based (a word, as
                                ; its radio group wants it)
%if CF_MAX < 380
  %error "cf_save can write 360 bytes"
%endif

cf_name:    db 'WIREGAME.CFG', 0

; the keys, in the order they are written; each proc below reads a value at SI
cf_keys:
    dw cf_k_nick, cf_r_nick, cf_k_room, cf_r_room, cf_k_sname, cf_r_sname
    dw cf_k_game, cf_r_game, cf_k_server, cf_r_server, cf_k_serve, cf_r_serve
    dw cf_k_g, cf_r_g, 0
cf_k_nick:  db 'nick ', 0
cf_k_room:  db 'room ', 0
cf_k_sname: db 'sname ', 0
cf_k_game:  db 'game ', 0
cf_k_server: db 'server ', 0
cf_k_serve: db 'serve ', 0
cf_k_g:     db 'g', 0

; cf_load - read it and take what it says
cf_load:
    mov si, cf_name
    mov bx, cf_buf
    xor dx, dx
    mov cx, CF_MAX
    call od_read                ; DX:AX = its bytes
    jc .names
    or dx, dx
    jnz .names
    cmp ax, CF_MAX
    ja .names
    mov bx, ax
    mov byte [cf_buf+bx], 0
    mov si, cf_buf
.line:
    cmp byte [si], 0
    je .names
    mov bx, cf_keys
.key:
    mov di, [bx]
    or di, di
    jz .skip
    push si
    call cf_match
    jnc .got
    pop si
    add bx, 4
    jmp short .key
.got:
    call [bx+2]                 ; (SI past the key)
    pop si
.skip:
    lodsb                       ; to the next line, wherever it stopped
    or al, al
    jz .names
    cmp al, 10
    jne .skip
    jmp short .line
.names:
; wg_names - the names nobody has given yet. Only once the file is read: an
; unnamed server takes the nick (155.10), and a guest's would stay with it
wg_names:
    cmp byte [wg_nick], 0
    jne .room
    call wg_rand
    mov di, ui_guest + 6        ; PLAYERnn
    aam 10                      ; AH, AL: two digits, and a tens of up to 25
    push ax
    mov al, ah
    aam 10
    mov ah, al
    pop bx
    mov al, bl
    xchg al, ah
    add ax, '00'
    stosw
    mov si, ui_guest
    mov di, wg_nick
    mov cx, WG_NICKN
    call cf_pad
.room:
    cmp byte [wg_room], 0
    jne .server
    mov si, wg_nick
    mov di, wg_room
    mov cx, WG_NAMEN
    call cf_pad
.server:
    cmp byte [sv_name], 0
    jne .out
    mov si, wg_nick
    mov di, sv_name
    mov cx, WG_NAMEN
    call cf_pad
.out:
    ret

; cf_match - does SI begin with the NUL text DI? CF = 0: yes, SI past it.
; CF = 1: no, SI anywhere. Changes AL, DI
cf_match:
    mov al, [di]
    or al, al
    jz .yes
    inc di
    cmp al, [si]
    jne .no
    inc si
    jmp short cf_match
.no:
    stc
.yes:
    ret

; cf_pad - a name: from SI, to its NUL or its line's end, into CX bytes at DI
; padded with spaces, each character made safe. Spaces in front are dropped;
; nothing but spaces leaves DI as it was. Changes AL, CX, SI, DI
cf_pad:
    lodsb
    cmp al, ' '
    je cf_pad
    jb .out                     ; (a NUL, or a line's end)
.put:
    cmp al, 0x7E
    jbe .ok
    mov al, '?'
.ok:
    stosb
    dec cx
    jz .out
    lodsb
    cmp al, ' '
    jae .put
    mov al, ' '
    rep stosb
.out:
    ret

cf_r_nick:
    mov di, wg_nick
    mov cx, WG_NICKN
    jmp short cf_pad
cf_r_room:
    mov di, wg_room
    jmp short cf_r_12
cf_r_sname:
    mov di, sv_name
cf_r_12:
    mov cx, WG_NAMEN
    jmp short cf_pad
cf_r_game:
    lodsb
    sub al, '1'
    cmp al, WG_GAMES
    jae .no
    mov [ui_game], al
.no:
    ret
cf_r_server:
    mov di, cl_typed
    call cf_addr
    jc .no
    mov byte [cl_typedon], 1
.no:
    ret
cf_r_serve:
    lodsb
    cmp al, '1'
    jne .no
    mov [sv_takes], al
    and byte [sv_takes], 1
.no:
    ret
cf_r_g:                         ; `2 1 GAMES`: a game, a volume, a folder
    lodsb
    sub al, '1'
    cmp al, WG_GAMES
    jae .no
    mov bl, al                  ; (BX is the key table's: this line is done)
    xor bh, bh
    lodsb
    call cf_num                 ; AX
    jc .no
    cmp ax, 254
    ja .no
    inc ax
    push ax
    mov al, WL_DIRN
    mul bl
    add ax, wl_dir
    mov di, ax
    pop ax
    push di
    mov cx, WL_DIRN
    cmp byte [si], ' '
    jne .dir
    inc si
.dir:
    mov ah, [si]
    inc si
    cmp ah, ' '
    jbe .end
    mov [di], ah
    inc di
    loop .dir
    pop di                      ; too long to be one of ours
    mov byte [di], 0
    ret
.end:
    mov byte [di], 0
    pop di
    mov [wl_vol+bx], al
.no:
    ret

; cf_num - AX = the decimal at SI, SI past it. CF = 1: none, or over 65535.
; Changes CX, DX
cf_num:
    xor ax, ax
    xor cx, cx
    cmp byte [si], '0'
    jb .bad
    cmp byte [si], '9'
    ja .bad
.digit:
    mov cl, [si]
    sub cl, '0'
    jb .end
    cmp cl, 10
    jae .end
    inc si
    mov dx, 10
    mul dx
    jc .ret
    add ax, cx
    jnc .digit
.ret:
    ret
.bad:
    stc
    ret
.end:
    clc
    ret

; cf_addr - a dotted address at SI into six bytes at DI, the port WG_PORT.
; CF = 1: not one a datagram can go to, DI's bytes spoiled
; Changes AX, CX, DX, SI, DI
cf_addr:
    push bx
    mov bl, 4
    mov bh, [si]                ; (for its first byte's bounds)
.part:
    call cf_num
    jc .out
    cmp ax, 255
    ja .bad
    cmp bl, 4
    jne .store
    or al, al
    jz .bad
    cmp al, 224
    jae .bad
.store:
    stosb
    dec bl
    jz .last
    lodsb
    cmp al, '.'
    je .part
.bad:
    stc
.out:
    pop bx
    ret
.last:
    cmp byte [si], ' '          ; nothing after it
    ja .bad
    mov ax, WG_PORT
    stosw
    clc
    jmp short .out

; cf_save - the whole file
cf_save:
    call wl_gohome              ; (a chooser cancelled may have left us elsewhere)
    mov di, cf_buf
    mov si, cf_k_nick
    call cf_put
    mov si, wg_nick
    mov cx, WG_NICKN
    call cf_line
    mov si, cf_k_room
    call cf_put
    mov si, wg_room
    mov cx, WG_NAMEN
    call cf_line
    mov si, cf_k_sname
    call cf_put
    mov si, sv_name
    mov cx, WG_NAMEN
    call cf_line
    mov si, cf_k_game
    call cf_put
    mov al, [ui_game]
    add al, '1'
    stosb
    call cf_end
    cmp byte [cl_typedon], 0
    je .serve
    mov si, cf_k_server
    call cf_put
    call cf_putaddr
    call cf_end
.serve:
    mov si, cf_k_serve
    call cf_put
    mov al, [sv_takes]
    add al, '0'
    stosb
    call cf_end
    xor bx, bx
.g:
    mov al, [wl_vol+bx]
    or al, al
    jz .next
    dec ax
    push ax
    mov al, 'g'
    stosb
    mov al, bl
    add al, '1'
    mov ah, ' '
    stosw
    pop ax
    call cf_dec
    mov al, ' '
    stosb
    mov al, WL_DIRN
    mul bl
    add ax, wl_dir
    mov si, ax
    call cf_put
    call cf_end
.next:
    inc bx
    cmp bx, WG_GAMES
    jb .g
    mov cx, di
    sub cx, cf_buf
    mov si, cf_name
    mov bx, cf_buf
    mov di, cf_state
    jmp od_write

; cf_putaddr - cl_typed's address in dotted form at DI. Changes AX, BX, CX, SI
cf_putaddr:
    mov si, cl_typed
    mov cx, 4
.part:
    lodsb
    call cf_dec
    mov al, '.'
    stosb
    loop .part
    dec di
    ret

; cf_dec - AL in decimal at DI. Changes AX
cf_dec:
    aam 10                      ; AH the tens, to 25
    push ax
    mov al, ah
    or al, al
    jz .units
    aam 10
    or ah, ah
    jz .tens
    push ax
    mov al, ah
    add al, '0'
    stosb
    pop ax
.tens:
    add al, '0'
    stosb
.units:
    pop ax
    add al, '0'
    stosb
    ret

; cf_put - the NUL text SI at DI. Changes AL, SI
cf_put:
    lodsb
    or al, al
    jz .out
    stosb
    jmp short cf_put
.out:
    ret

; cf_line - CX bytes of a padded name at SI, and the line's end
cf_line:
    rep movsb
.trim:
    cmp byte [di-1], ' '
    jne cf_end
    dec di
    jmp short .trim
cf_end:
    mov ax, 0x0A0D
    stosw
    ret
