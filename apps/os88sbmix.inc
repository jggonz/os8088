; =============================================================================
; apps/os88sbmix.inc - SPEECH-BANK CLIPS ON A SOUND BLASTER, MIXED (SPEC.md 143.4)
;
; os88speak.inc plays a clip through the PC speaker and FREEZES the desktop
; for it (SPEC.md 34.4). On a Sound Blaster this plays clips of any SPK1 bank
; (SPEC.md 143.2) through the DSP instead, by DMA, from ONE external ring in
; your own page-safe claim (SPEC.md 34.5.3): the call returns at once, the
; desktop and your worker keep running, and a clip asked for while another
; still sounds is SUMMED into it (8-bit unsigned, saturating), so a voice and
; an effect overlap. Every bank you mix must have the stream's one rate.
;
;   sbmix_init   AX = the rate. UI task, once. CF=1 = no mixer here: the
;                tone route is not a card (OSAPI_SND_CAPS BL = 0), no
;                PCM_BG, no SND_CAP_EXTBLK (a SOUND.DRV older than 34.5.3),
;                a rate over 22,222 Hz (where the half doubles), or no
;                8.5KB DMA claim. Then play your clips the speaker's way.
;   sbmix_play   AX = clip, DX = the bank's segment. UI TASK ONLY (verb 0 is
;                UI-callback-only, SPEC.md 20.3): a worker parks the clip and
;                OSAPI_WM_WAKEs its window, as apps/roboches does. Out CF=0
;                AX = 0, or CF=1 AX = SPK_ENOBANK (6: no bank, a bad clip, a
;                bank of another rate), 1 (another program holds the card -
;                try the next clip later) or anything else verb 0/1 answers
;                (the card is gone: call sbmix_free and fall back).
;   sbmix_idle   ANY TASK. CF=1 when a stream is open, has played all it was
;                given and nothing was asked for in SBMIX_LINGER ticks: time
;                for the UI task's sbmix_stop, so the card is not held while
;                nothing plays (another program may want it).
;   sbmix_stop   UI task. Closes the stream now (silence) and declares the
;                ring movable again. Harmless when nothing is open.
;   sbmix_free   UI task. sbmix_stop, then the claim is freed.
;
; All preserve every register but AX (and the flags). The ring is pinned from
; the open to the close and movable between (SPEC.md 66.6.4: "KEEP THAT CLAIM
; STILL while the card is armed on it"); sbmix_moved is its relocation proc.
; No segment arithmetic anywhere: on kern_mega the bank and the ring are
; selectors (KERN-MEGA-PLAN), so every byte is reached as seg:offset.
;
; HOW A CLIP GOES IN. The ring is 8,192 bytes, played in 256-byte blocks
; (SND_OPENF_BLKSH 3). The driver halts at a block boundary whose next block
; is not all fed (SPEC.md 34.5's underrun contract), so every total this
; feeds is a whole block, padded with silence, and one more block of silence
; is kept after it: the few samples the card reads past a halt are quiet.
; An OPENING total is never under SBMIX_OPEN0 (verb 0 refuses less with 7),
; so a short first clip is followed by silence up to 2,048 bytes.
; A clip starts SBMIX_LEAD after where the card IS (verb 9), so the write
; stays ahead of the DMA: it is mixed into what is queued and copied past
; it, then the total is written and verb 1 resumes a halted stream (one call
; that both extends and resumes, ANY-TASK in the driver's own cli window).
; Include os88api.inc first; os88speak.inc is not needed.
; =============================================================================

SBMIX_RL     equ 8192               ; the ring (a power of two, 4K..32K)
SBMIX_RLC    equ 1                  ; ...its size code: 4096 << 1
SBMIX_HALF   equ 256                ; the block: 2,048 >> SBMIX_BLK
SBMIX_BLK    equ 3
SBMIX_PARAS  equ (SBMIX_RL + 16) / 16   ; the ring and its control words
SBMIX_LINGER equ 36                 ; ticks of quiet before sbmix_idle says so
SBMIX_OPEN0  equ 2048               ; verb 0's least CX: the FULL half, not
                                    ; the block (34.5.3) - at <= 22,222 Hz,
                                    ; which sbmix_init holds the rate to
%ifndef SPK_ENOBANK
SPK_ENOBANK  equ 6
%endif

sbmix_seg:   dw 0                   ; the ring's claim (0 = no mixer)
sbmix_rate:  dw 0
sbmix_lead:  dw 0                   ; samples ahead of the card: rate / 16
sbmix_tot:   dw 0                   ; the stream's total, free-running
sbmix_last:  dw 0                   ; ticks at the last clip asked for
sbmix_why:   dw 0                   ; the last refusal: AL = verb 0/1's code,
                                    ; AH = 0 verb 0 / 1 verb 1 (for a test)
sbmix_hdl:   db 0
sbmix_live:  db 0                   ; 1 while a stream is open

; -----------------------------------------------------------------------------
sbmix_init:
    push bx
    push cx
    push dx
    push di
    push es
    cmp word [sbmix_seg], 0
    jne .yes
    cmp ax, 22222
    ja .no                          ; a half of 4,096: SBMIX_OPEN0 is wrong
    push ax
    call OSAPI_SND_CAPS
    mov cx, ax
    pop ax
    or bl, bl
    jz .no                          ; the tone route is the speaker: no card
    test cx, SND_CAP_PCM_BG
    jz .no
    test cx, SND_CAP_EXTBLK
    jz .no
    mov [sbmix_rate], ax
    mov cl, 4
    shr ax, cl
    mov [sbmix_lead], ax
    mov ax, SBMIX_PARAS
    mov cx, ax                      ; all of it inside one 64KB page
    mov bl, MEMP_CLAIM_HI + MEMP_CONV + MEMP_DMAPOOL
    call OSAPI_MEM_P
    jc .no
    mov [sbmix_seg], dx
    mov es, dx
    xor di, di
    mov cx, SBMIX_RL / 2
    mov ax, 8080h
    cld
    rep stosw                       ; silence, and the control words zeroed
    xor ax, ax
    stosw
    stosw
    mov ax, sbmix_moved
    call OSAPI_MEM_MOVABLE          ; idle: it may move (DX = the claim)
.yes:
    clc
    jmp short .out
.no:
    stc
.out:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    ret

; sbmix_moved - the ring MOVED (SPEC.md 66.3: BX = was, DX = now)
sbmix_moved:
    mov [sbmix_seg], dx
    ret

; -----------------------------------------------------------------------------
sbmix_play:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    cmp word [sbmix_seg], 0
    je .nobank
    ; --- the clip: SI = its offset, CX = its length (os88speak_say's checks)
    test dx, dx
    jz .nobank
    mov es, dx
    cmp word [es:0], 'SP'
    jne .nobank
    cmp word [es:2], 'K1'
    jne .nobank
    mov bx, [sbmix_rate]
    cmp bx, [es:4]
    jne .nobank                     ; one stream, one rate
    cmp ax, [es:6]
    jae .nobank
    mov si, ax
    shl si, 1
    shl si, 1
    mov cx, [es:si + 10]
    mov si, [es:si + 8]
    test cx, cx
    jz .nobank
    mov bx, si
    add bx, cx
    jc .nobank                      ; the clip runs off the segment
    mov bp, dx                      ; BP = the bank (a register, not [bp])
    call OSAPI_GET_TICKS
    mov [sbmix_last], ax
    cmp byte [sbmix_live], 0
    je .open
    ; --- a stream is open: where is the card?
    push cx
    mov al, SND_V_PPOS
    mov ah, [sbmix_hdl]
    call OSAPI_SND_STREAM           ; AX = state, DX = bytes played
    pop cx
    jc .reopen
    cmp ax, SND_ST_PLAYING
    je .playing
    cmp ax, SND_ST_UNDER
    jne .reopen                     ; ENDED or STALE: start again
    mov bx, [sbmix_tot]             ; halted: it resumes at the total
    mov dx, bx
    jmp short .room
.playing:
    mov bx, dx
    add bx, [sbmix_lead]            ; BX = where this clip starts
.room:
    ; DX = where the card is. Nothing may be written past DX + RL - HALF
    ; (the guard block after the new total, past rounding up a block). The
    ; counters are free-running, so only their DIFFERENCE is compared
    mov ax, bx
    sub ax, dx                      ; start - card: 0..SBMIX_LEAD
    neg ax
    add ax, SBMIX_RL - 3 * SBMIX_HALF   ; the most this clip may be
    jle .full
    cmp cx, ax
    jbe .fits
    mov cx, ax                      ; a clip too long for what is queued
.fits:
    mov es, [sbmix_seg]
    mov dx, bx
    sub dx, [sbmix_tot]             ; start - total
    js .under                       ; the clip begins inside what is queued
    ; at or past the total: silence up to the start, then the clip
    xchg dx, cx                     ; CX = the gap, DX = the clip's length
    mov bx, [sbmix_tot]
    mov ah, 2
    call sbmix_put                  ; fill (BX advances to the start)
    mov cx, dx
    jmp short .store
.under:
    neg dx                          ; DX = bytes queued after the start
    cmp dx, cx
    jbe .mixpart
    mov dx, cx                      ; ...all of the clip lies inside them
.mixpart:
    push cx
    mov cx, dx
    mov ah, 1
    call sbmix_put                  ; summed into what is queued
    pop cx
    sub cx, dx                      ; the rest goes past the total
.store:
    xor ah, ah
    call sbmix_put                  ; BX = the clip's end
    call sbmix_seal                 ; pad, guard, publish, verb 1
    jnc .ok
    cmp al, 7                       ; "behind the total": a SOUND.DRV before
    je .ok                          ; 34.5.3's CX fix, before the first block
                                    ; IRQ. The ISR reads the word itself
    jmp .lost
.full:
    xor ax, ax                      ; a ring already full: this one is lost,
    jmp short .ok                   ; not refused (it cannot be heard anyway)
.reopen:
    call sbmix_stop
.open:
    ; --- no stream: the clip from ring offset 0, and verb 0
    xor ax, ax
    mov dx, [sbmix_seg]
    call OSAPI_MEM_MOVABLE          ; PINNED while the card is armed on it
    mov es, dx
    cmp cx, SBMIX_RL - 2 * SBMIX_HALF
    jbe .whole
    mov cx, SBMIX_RL - 2 * SBMIX_HALF   ; the ring, less the pad and guard
.whole:
    xor bx, bx
    mov [sbmix_tot], bx
    xor ah, ah
    call sbmix_put                  ; BX = the clip's end
    call sbmix_round                ; AX = the total, whole blocks
    cmp ax, SBMIX_OPEN0
    jae .open0
    mov ax, SBMIX_OPEN0             ; verb 0 takes a full half or more
.open0:
    mov di, SBMIX_RL                ; the control words
    mov [es:di + SND_EXT_TOTAL], ax
    mov word [es:di + SND_EXT_CONS], 0
    mov [sbmix_tot], ax
    mov cx, ax
    sub cx, bx                      ; the pad...
    add cx, SBMIX_HALF              ; ...and the guard block after it
    mov ah, 2
    call sbmix_put
    mov cx, [sbmix_tot]             ; CX = the total: >= one block
    xor si, si
    mov di, es
    mov dx, [sbmix_rate]
    mov ah, SND_OPENF_RING + SND_OPENF_EXT + (SBMIX_RLC << SND_OPENF_RLSH) \
            + (SBMIX_BLK << SND_OPENF_BLKSH)
    xor al, al
    call OSAPI_SND_STREAM
    jc .refused
    mov [sbmix_hdl], ah
    mov byte [sbmix_live], 1
.ok:
    xor ax, ax                      ; (CF = 0)
    jmp short .out
.refused:
    mov [sbmix_why], ax             ; (AH = 0: verb 0)
    push ax
    mov ax, sbmix_moved             ; nothing armed on it: movable again
    mov dx, [sbmix_seg]
    call OSAPI_MEM_MOVABLE
    pop ax
    stc
    jmp short .out
.lost:
    mov [sbmix_why], ax
    mov byte [sbmix_why + 1], 1     ; verb 1
    push ax
    call sbmix_stop
    pop ax
    stc
    jmp short .out
.nobank:
    mov ax, SPK_ENOBANK
    stc
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; sbmix_round - BX = a stream position -> AX = it rounded up to a whole
; block (the driver halts at a block whose bytes are not all fed)
sbmix_round:
    mov ax, bx
    add ax, SBMIX_HALF - 1
    and ax, ~(SBMIX_HALF - 1)
    ret

; sbmix_seal - the clip is in, ending at BX: pad to a whole block (never
; behind the queued total), keep a block of silence after that, write the
; total and feed it. ES = the ring. Out CF=1 AX = verb 1's refusal.
sbmix_seal:
    push cx
    push di
    mov cx, [sbmix_tot]
    mov ax, bx
    sub ax, cx
    jns .past
    mov bx, cx                      ; ended inside what was queued
.past:
    call sbmix_round                ; AX = the new total
    mov dx, ax
    sub ax, bx                      ; the pad...
    add ax, SBMIX_HALF              ; ...and the guard block
    mov cx, ax
    push ax
    mov ah, 2
    call sbmix_put
    pop ax
    mov di, SBMIX_RL
    xor ax, ax                      ; (CF = 0)
    cmp dx, [sbmix_tot]
    je .same                        ; mixed into what was queued: no verb 1
    mov [es:di + SND_EXT_TOTAL], dx ; published last: the ISR reads it
    mov [sbmix_tot], dx
    mov cx, dx
    mov al, 1
    mov ah, [sbmix_hdl]
    call OSAPI_SND_STREAM           ; extends, and resumes a halted stream
.same:                              ; (a stream that halted meanwhile played
    pop di                          ; the queue out, the mix with it: there
    pop cx                          ; is nothing to resume)
    ret

; sbmix_put - write CX bytes into the ring at stream position BX, splitting
; at the ring's end. AH = 0 copy from BP:SI, 1 sum with BP:SI (saturating),
; 2 silence. ES = the ring. Out: BX and SI advanced, CX = 0. Keeps AH.
sbmix_put:
    push dx
    push di
    push ds
    cld
.run:
    jcxz .done
    mov di, bx
    and di, SBMIX_RL - 1
    mov dx, SBMIX_RL
    sub dx, di                      ; bytes before the ring's end
    cmp dx, cx
    jbe .part
    mov dx, cx
.part:
    sub cx, dx
    add bx, dx
    push cx
    mov cx, dx
    cmp ah, 1
    je .mix
    ja .fill
    mov ds, bp                      ; (only a copy or a sum loads it: BP is
    rep movsb                       ; no selector on a fill, and kern_mega
    jmp short .next                 ; faults on loading a bad one)
.fill:
    mov al, 80h
    rep stosb
    jmp short .next
.mix:
    mov ds, bp
.sum:
    lodsb
    xor al, 80h                     ; both signed
    mov dl, [es:di]
    xor dl, 80h
    add al, dl
    jno .keep
    mov al, 7Fh                     ; overflow: the two had DL's sign
    or dl, dl
    jns .keep
    mov al, 80h
.keep:
    xor al, 80h
    stosb
    loop .sum
.next:
    pop cx                          ; (DS stays the bank's: nothing here
    jmp short .run                  ; reads the package's segment)
.done:
    pop ds
    pop di
    pop dx
    ret

; -----------------------------------------------------------------------------
sbmix_idle:
    cmp byte [sbmix_live], 0
    je .no
    push ax
    push dx
    mov al, 3
    mov ah, [sbmix_hdl]
    call OSAPI_SND_STREAM           ; any task
    cmp ax, SND_ST_PLAYING
    je .busy
    call OSAPI_GET_TICKS
    sub ax, [sbmix_last]
    cmp ax, SBMIX_LINGER
    jb .busy
    pop dx
    pop ax
    stc
    ret
.busy:
    pop dx
    pop ax
.no:
    clc
    ret

; -----------------------------------------------------------------------------
sbmix_stop:
    cmp byte [sbmix_live], 0
    je .out
    push ax
    push dx
    mov al, 2
    mov ah, [sbmix_hdl]
    call OSAPI_SND_STREAM
    mov byte [sbmix_live], 0
    mov ax, sbmix_moved             ; nothing reads it now: it may move
    mov dx, [sbmix_seg]
    call OSAPI_MEM_MOVABLE
    pop dx
    pop ax
.out:
    ret

sbmix_free:
    call sbmix_stop
    push dx
    mov dx, [sbmix_seg]
    or dx, dx
    jz .out
    call OSAPI_MEM_FREE
    mov word [sbmix_seg], 0
.out:
    pop dx
    ret

section .text
