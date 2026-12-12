; =============================================================================
; os8088 - apps/regulus/rrhops.inc - THE GALAXY'S LANES AND THE PLACE HASH:
; in_hops (a node's lanes to every node) and in_hash (one LCG step of
; rrgal.mix(gseed, b)). SHARED SOURCE (rrintel.inc, the missions' rrmsnc.inc
; - NAV's, which has no rrintel), included once a module: the guard below.
; DS = the including module (in_dist), ES = STATE.
; =============================================================================
%ifndef RRHOPS_IN
%define RRHOPS_IN

; in_hops - AL = a node -> in_dist[n] its lanes from it (0FFh: none, or no
; such node). The galaxy's cache (RRRN_NODES: 4 neighbours, 0FFh none) a
; level at a time - 32 nodes, a dozen levels at most. Keeps all but AX
in_hops:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    mov di, in_dist
    mov cx, 32
    push ax
    mov al, 0FFh
    rep stosb
    pop ax
    pop es
    mov bl, al
    xor bh, bh
    and bl, 1Fh
    mov byte [in_dist + bx], 0
    xor dl, dl                  ; DL = the level
.lv:
    xor dh, dh                  ; DH = 1: the level reached a node
    xor bx, bx
.n:
    cmp bl, [es:RRST_RUN + RRRN_GAL]
    jae .nx
    cmp [in_dist + bx], dl
    jne .nn
    mov si, bx
    shl si, 1
    shl si, 1
    shl si, 1
    mov cx, 4
.nb:
    mov al, [es:RRST_RUN + RRRN_NODES + 4 + si]
    cmp al, 32
    jae .nbn
    xor ah, ah
    mov di, ax
    cmp byte [in_dist + di], 0FFh
    jne .nbn
    mov al, dl
    inc ax
    mov [in_dist + di], al
    mov dh, 1
.nbn:
    inc si
    loop .nb
.nn:
    inc bx
    jmp short .n
.nx:
    inc dl
    or dh, dh
    jnz .lv
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; in_hash - AX = b -> AX = one LCG step of rrgal.mix(gseed, b): the draw's
; word, and (22.14) a talk-made site's SEED (rrsite.site_seed). Clobbers DX
%ifndef RRHOPS_NOHASH          ; (STN: NAV's, through rrnavx.inc's peer row)
in_hash:
    mov dx, 40503
    mul dx
    xor ax, [es:RRST_RUN + RRRN_GSEED]
    push cx
    mov cx, 4
.l:
    mov dx, 25173
    mul dx
    add ax, 13849
    loop .l
    pop cx
    ret

%endif
%endif
