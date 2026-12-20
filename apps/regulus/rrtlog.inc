; =============================================================================
; os8088 - apps/regulus/rrtlog.inc - THE LEDGER (REGULUS-SPEC 20.17,
; 2026-12-14): what a talk's CHOICE gave and took, said on a page of its own
; AFTER the choice's actions and BEFORE its next node (or the talk's end).
; Included by rrtalk.inc. What it says, a lose's NAME -n and a `rep SPK`
; loss's STANDING -n are no longer said in the foot.
;
; THE CHANGE LOG is a DIFF, not a hook in each op: st_ttake snapshots what
; the page can say (st_tlcp 0: the hold's 32 cells, the credits, the six
; standings, jump and sub fuel) before the first action, and again after the
; last (st_tlcp 1); st_tlbld writes one ENTRY per thing that moved -
; db kind (TLK_*, bit 7 a LOSS), db id, dw the amount (saturating at
; 65,535) - so every op that moves one of them is caught however it got
; there (a roll's outcome, a lose, a pinch, a board's crate), and two givecr
; are one line by construction. THE ORDER (tools/rrtalk.py ledger() is the
; same walk, so a host check holds the guest's buffer to it): credits; the
; things, by their first cell (the hold before, then the hold after); jump
; fuel; sub fuel; the standings, faction 1 to 6; (23.18.8) the PILOTS MET,
; a card each RRRN_PMEET bit the choice set (`+1 PILOT: ODA`). ST_TLGN
; entries at most.
;
; THE PAGE (st_tlpage) is a talk page: the title LEDGER, a blank, a line an
; entry - `+555 CREDITS`, `+1 CRATE`, `-1 THE FEDS STANDING` - a blank, and
; `> CONTINUE`; each row over the cells it held (st_plen), as a node's
; step puts them, in the column the speaker's box left (its box kept: no
; box redrawn). Any key goes on to what the choice named (st_tlgo).
; Its fields lie over st_cpg after the pages' own (ST_POVEND): no bss.
; =============================================================================

TLK_CR      equ 1               ; the kinds (tools/rrtalk.py TLK_*)
TLK_ITEM    equ 2
TLK_JF      equ 3
TLK_SF      equ 4
TLK_REP     equ 5
TLK_PIL     equ 6               ; (23.18.8) a PILOT MET: id the card
TLK_LOSS    equ 80h
ST_TLGN      equ 8               ; entries at most (16 rows: 2 + 8 + 2)
st_tsum     equ ST_POVEND       ; db 1: the ledger is up
st_tlnx     equ st_tsum + 1     ; db the choice's next node (RRTK_END none)
st_tlout    equ st_tlnx + 1     ; db ...its outcome when it ends the talk
st_tln      equ st_tlout + 1    ; db the entries
st_tlog     equ st_tln + 1      ; ST_TLGN x 4: the entries
st_tlb      equ st_tlog + 4 * ST_TLGN ; 64 + 64: the hold before, after;
ST_TLR      equ 13              ; (a side: dd credits, 6 standings, jf, sf,
st_tlr      equ st_tlb + 128    ; 23.18.8's RRRN_PMEET) 13 + 13
ST_TLEND    equ st_tlr + 2 * ST_TLR
%if ST_TLEND - st_cpg > 24 * 2 * 41
 %error "rrtlog: the ledger's fields pass st_cpg"
%endif
%if FNV_SFUEL != FNV_JFUEL + 1 || STN_LANEF != 1
 %error "rrtlog: jump and sub fuel one word, a lane a unit"
%endif

; st_tlcp - BX = 0 before, 1 after: the hold, the credits, the standings,
; the fuel copied out of STATE (the hold to st_tlb + 64 x BX, the rest to
; st_tlr + ST_TLR x BX; 23.18.8: the PILOTS MET last). Keeps DS; clobbers
; AX CX SI DI ES
st_tlcp:
    push ds
    call st_ess
    push ds
    push es
    pop ds                      ; DS = STATE ...
    pop es                      ; ... ES = ours
    cld
    mov di, bx
    mov cl, 6
    shl di, cl
    add di, st_tlb
    mov si, RRST_RUN + RRRN_HOLD
    mov cx, 32
    rep movsw                   ; the hold
    mov al, ST_TLR
    mul bl
    add ax, st_tlr
    xchg ax, di
    mov si, RRST_RUN + RRRN_CREDITS
    movsw
    movsw                       ; the credits
    mov si, RRST_RUN + RRRN_STAND
    mov cl, 3
    rep movsw                   ; the standings
    mov si, RRST_NAV + FNV_JFUEL
    movsw                       ; jump fuel, sub fuel
    mov si, RRST_RUN + RRRN_PMEET
    movsb                       ; (23.18.8) the pilots met
    pop ds
    ret

; st_tlbld - the entries: st_tlcp 1, then each thing that moved since st_tlcp
; 0, in THE ORDER (above), into st_tlog -> st_tln. Clobbers all but DS
st_tlbld:
    mov bx, 1
    call st_tlcp
    mov di, st_tlog
    mov ax, [st_tlr + ST_TLR]   ; THE CREDITS: after - before, 32 bits
    mov dx, [st_tlr + ST_TLR + 2]
    sub ax, [st_tlr]
    sbb dx, [st_tlr + 2]
    mov bx, TLK_CR
    call .add
    xor si, si                  ; THE THINGS: each id at its first cell
.it:
    mov bl, [st_tlb + si]
    or bl, bl
    jz .in
    xor bp, bp
.sn:
    cmp bp, si                  ; (seen at an earlier cell: done)
    jae .tot
    cmp [ds:st_tlb + bp], bl
    je .in
    inc bp
    inc bp
    jmp short .sn
.tot:
    xor ax, ax                  ; AX = after - before, its cells' counts
    xor bp, bp
.tc:
    cmp [ds:st_tlb + bp], bl
    jne .tn
    mov cl, [ds:st_tlb + bp + 1]
    xor ch, ch
    cmp bp, 64
    jae .ta
    neg cx
.ta:
    add ax, cx
.tn:
    inc bp
    inc bp
    cmp bp, 128
    jb .tc
    mov bh, bl
    mov bl, TLK_ITEM
    cwd
    push si
    call .add
    pop si
.in:
    inc si
    inc si
    cmp si, 128
    jb .it
    mov si, 10                  ; THE FUEL: unsigned bytes
    mov bx, TLK_JF
.fu:
    mov al, [st_tlr + ST_TLR + si]
    xor ah, ah
    mov cl, [st_tlr + si]
    xor ch, ch
    sub ax, cx
    cwd
    call .add
    inc bx
    inc si
    cmp si, 12
    jb .fu
    mov bx, TLK_REP | (1 << 8)  ; THE STANDINGS: signed bytes
    mov si, 4
.st:
    mov al, [st_tlr + si]
    cbw
    xchg ax, cx
    mov al, [st_tlr + ST_TLR + si]
    cbw
    sub ax, cx
    cwd
    call .add
    inc bh
    inc si
    cmp si, 10
    jb .st
    mov al, [st_tlr + 12]       ; (23.18.8) THE PILOTS MET: a bit the choice
    not al                      ; set, +1 an entry, card 0 first
    and al, [st_tlr + ST_TLR + 12]
    mov bx, TLK_PIL
.pl:
    shr al, 1
    jnc .pn
    push ax
    mov ax, 1
    cwd
    call .add
    pop ax
.pn:
    inc bh
    or al, al
    jnz .pl
    mov ax, di
    sub ax, st_tlog
    shr ax, 1
    shr ax, 1
    mov [st_tln], al
    ret
.add:                           ; DX:AX signed, BL kind, BH id: an entry
    mov cx, ax                  ; unless 0 (or the log full). Keeps BX SI
    or cx, dx
    jz .ax
    cmp di, st_tlog + 4 * ST_TLGN
    jae .ax
    mov [di + 1], bh
    mov cl, bl
    or dx, dx
    jns .pos
    or cl, TLK_LOSS
    neg dx
    neg ax
    sbb dx, 0
.pos:
    mov [di], cl
    or dx, dx                   ; (past 65,535: 65,535)
    jz .w
    mov ax, 0FFFFh
.w:
    mov [di + 2], ax
    add di, 4
.ax:
    ret

; st_tlshow - after a choice's actions: AL = its next node (RRTK_END none),
; AH = its outcome (RRTE_*) -> CF=1 THE LEDGER is up (any key goes on:
; st_tlgo), CF=0 nothing moved and nothing shown. Keeps AX
st_tlshow:
    push ax
    mov [st_tlnx], ax           ; (and st_tlout)
    call st_tlbld
    pop ax
    cmp byte [st_tln], 0
    jne st_tlpage
    clc
    ret

; st_tlpage - THE LEDGER on the page: every row over what it held. Keeps AX;
; CF=1
st_tlpage:
    push ax
    mov byte [st_tsum], 1
    mov byte [st_tdone], 1      ; (no typing under it)
    mov word [st_t3], 0
.row:
    call st_t3bx
    cmp bx, [st_prows]
    jb .r0
    mov si, st_s_tlon           ; THE FOOT: ENTER:ON
    call st_tfoot1
    pop ax
    stc
    ret
.r0:
    call st_tclrp               ; (CX = the view's cells)
    xor di, di
    mov dx, [st_tx0]            ; DX = the row's first cell
    or bx, bx
    jnz .r1
    inc di                      ; ROW 0, the title: ' LEDGER' from cell 0
    xor dx, dx
    call st_pccx
    mov si, st_s_tlttl
    mov al, AT_LAB
    call st_tat
    jmp short .put
.r1:
    cmp bx, 1                   ; (row 1: blank, never put)
    je .nx
    mov cx, 25                  ; (the text column's cells: 25, 42)
    call st_pw2
    jb .n
    mov cx, 42
.n:
    mov al, [st_tln]            ; AX = the entries
    xor ah, ah
    sub bx, 2
    jb .put
    cmp bx, ax
    jae .ch
    shl bx, 1
    shl bx, 1
    call st_tlent               ; AN ENTRY
    jmp short .put
.ch:
    sub bx, ax                  ; (its blank, then CONTINUE)
    cmp bx, 1
    jne .put
    mov word [st_tb], '> '
    mov di, 2
    mov si, st_s_tlcon
    mov al, AT_TTL
    call st_tat
.put:                           ; DI cells from cell DX, over the row's end
    call st_t3bx
    mov cl, [st_plen + bx]
    xor ch, ch
    sub cx, dx
    jae .c0
    xor cx, cx
.c0:
    cmp cx, di
    jae .c1
    mov cx, di
.c1:
    mov ax, dx
    add ax, di
    or di, di
    jnz .c2
    xor ax, ax
.c2:
    mov [st_plen + bx], al
    jcxz .nx
    call st_bx8
    jnz .py
    mov bl, [st_pwide]          ; (the title clear of the view's top frame)
.py:
    mov ax, dx
    call st_ax8
    call st_tput0
.nx:
    inc word [st_t3]
    jmp .row

; st_tlent - BX = an entry x 4, CX the cells at most: its words into st_tb at
; cell DI (AT_VAL) - `+n NAME`, `-n NAME` -> DI past them
st_tlent:
    mov al, [st_tlog + bx]
    push ax
    mov ah, '+'
    test al, TLK_LOSS
    jz .s
    mov ah, '-'
.s:
    mov [st_tb + di], ah
    inc di
    push bx
    push cx
    push dx
    push di
    mov ax, [st_tlog + bx + 2]
    call st_d16                 ; (SI the digits)
    pop di
    pop dx
    pop cx
    mov al, AT_VAL
    call st_tat
    pop bx
    pop ax
    and al, 7Fh
    mov bl, [st_tlog + bx + 1]  ; BL = the id
    mov si, st_s_nocr + 2       ; ' CREDITS'
    cmp al, TLK_CR
    je .w
    mov byte [st_tb + di], ' '
    inc di
    cmp al, TLK_ITEM
    jne .f
    push cx                     ; A THING: its name, 10 cells at most
    call st_item
    pop cx
    push cx
    mov ax, di
    add ax, 10
    cmp ax, cx
    jae .i
    xchg ax, cx
.i:
    mov al, AT_VAL
    call st_tat
    pop cx
    ret
.f:
    cmp al, TLK_PIL             ; (23.18.8) A PILOT: PILOT: and the card's
    jne .f1                     ; pilot's name (rrtk_pnames, id 13 + card)
    push bx
    mov si, st_s_tlpil
    mov al, AT_VAL
    call st_tat
    pop bx
    add bl, RRPL_VANCE - 1
    mov si, rrtk_pnames
    call st_strn
    jmp short .w
.f1:
    mov si, st_s_tjmp
    cmp al, TLK_JF
    je .w
    mov si, st_s_tsub
    cmp al, TLK_SF
    je .w
    dec bl                      ; A STANDING: the faction's word, STANDING
    mov si, st_s_tlfac
    call st_strn
    mov al, AT_VAL
    call st_tat
    mov byte [st_tb + di], ' '
    inc di
    mov si, st_s_trep
.w:
    mov al, AT_VAL
    jmp st_tat

; st_tlgo - THE LEDGER's key: on to the choice's next node, or the talk's end
st_tlgo:
    mov byte [st_tsum], 0
    mov ax, [st_tlnx]           ; AL the node, AH the outcome
    cmp al, RRTK_END
    jne .go
    mov al, ah
    jmp st_tfin
.go:
    jmp st_ttake.go

st_s_tlttl: db 'LEDGER', 0
st_s_tlcon: db 'CONTINUE', 0
st_s_tlon:  db 'ENTER:ON', 0
st_s_tlpil: db 'PILOT: ', 0        ; (23.18.8) +1 PILOT: ODA
st_s_tlfac: db 'MERIDIAN', 0, 'GORSE CO', 0, 'SCALLYWAGS', 0  ; (tools/rrfac.py
            db 'THE FEDS', 0, 'THE ORG', 0, 'THE KLANG', 0  ; WORDS 1..6)
