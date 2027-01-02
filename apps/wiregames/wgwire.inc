; =============================================================================
; os8088 - apps/wiregames/wgwire.inc
;
; WHAT BOTH HALVES DO TO A DATAGRAM (SPEC.md 155.3, 155.6): the envelope's
; checks, a text field made safe, a header laid. Nothing here calls the OS, so
; tests/wgengine_sv.py and wgengine_cl.py run it with their half on the host.
;
; Everywhere: DS = ES = this package, DF = 0. Each routine says what it
; changes; the rest is kept.
; =============================================================================

pr_lens:                        ; a type's exact length, 0 = no such type
    db 0, 64, 64, 64, 16, 16, 16, 16, 0, 0, 0, 0, 0, 0, 0, 0
    db 32, 64, 64, 16, 28, 16
PR_NTYPE    equ $ - pr_lens

pr_most:    db 2, 2, 4, 2, 2    ; the most players, by game - 1
%if $ - pr_most != WG_GAMES
  %error "pr_most: a byte a game"
%endif

; pr_env - 155.6's checks of a source and an envelope, in its order, all but
; the sid's and the fields'
; in:  SI = the datagram, CX = its length, BX = its source's six bytes, DI = 1
;      it came off the card, 0 through the ring
; out: CF=0: AL = its type, in pr_lens. CF=1, drop it: AL = 1 another version
;      of WireGames, else 0. Changes AX
; The TYPE'S SIDE is the caller's: the core sends a type under WGT_TOCL to
; the server half and every other datagram to the client half, which checks it
pr_env:
    mov al, [bx]
    or al, al                   ; nobody outside is the local player...
    jnz .src
    or di, di
    jnz .bad
.src:
    cmp al, 224                 ; ...nor a group, nor everyone
    jae .bad
    cmp cx, 8
    jb .bad
    cmp cx, WG_DMAX
    ja .bad
    cmp word [si+D_MAGIC], WG_MAGICW
    jne .bad
    cmp byte [si+D_VER], WG_VERSION
    jne .ver
    mov al, [si+D_TYPE]
    cmp al, PR_NTYPE
    jae .bad
    push bx
    mov bl, al
    xor bh, bh
    mov ah, [pr_lens+bx]
    pop bx
    or ah, ah
    jz .bad
    cmp ah, cl                  ; (CX is under 256)
    jne .bad
    clc
    ret
.ver:
    mov al, 1
    stc
    ret
.bad:
    mov al, 0
    stc
    ret

; pr_rid - is AX a rid? in: DL = the slots there are. CF=1 no. Changes nothing
pr_rid:
    push ax
    test ax, 0xFFF0
    jz .no
    and al, 15
    cmp al, dl
    cmc                         ; CF=0 below
    pop ax
    ret
.no:
    pop ax
    stc
    ret

; pr_game - AL = a game id: CF=0 and AH = its most players, CF=1 (AH = 4) not
; one of ours. Changes AH
pr_game:
    push bx
    mov ah, 4
    mov bl, al
    dec bl
    cmp bl, WG_GAMES
    cmc
    jc .out
    xor bh, bh
    mov ah, [pr_most+bx]        ; (CF is 0)
.out:
    pop bx
    ret

; pr_text - a text field: CX bytes from SI to DI, each outside 20h-7Eh as `?`.
; SI and DI step past it. Changes AL, CX
pr_text:
    lodsb
    cmp al, 0x20
    jb .q
    cmp al, 0x7E
    jbe .put
.q:
    mov al, '?'
.put:
    stosb
    loop pr_text
    ret

; pr_head - a datagram begun: the header at DI and zeros to the type's length
; in:  DI = 64 bytes, AL = the type, DX = the sid, CX = the +6 word
; out: CX = its length, DI as it was: fill the body by D_* offsets. Changes AX
pr_head:
    push di
    push bx
    push ax
    push cx
    xor ax, ax
    mov cx, WG_DMAX / 2
    rep stosw
    pop cx
    pop ax
    sub di, WG_DMAX
    mov word [di+D_MAGIC], WG_MAGICW
    mov ah, al
    mov al, WG_VERSION
    mov [di+D_VER], ax          ; (and the type)
    mov [di+D_SID], dx
    mov [di+D_W], cx
    mov bl, ah
    xor bh, bh
    mov cl, [pr_lens+bx]
    xor ch, ch
    pop bx
    pop di
    ret
%if D_TYPE != D_VER + 1
  %error "pr_head stores the version and the type as one word"
%endif
