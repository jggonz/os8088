; =============================================================================
; os8088 - apps/arcade/arcpm.inc - the Namco Pac-Man board, the host's half
; (ARCADE-SPEC 7). Included by arcade.asm when it is built with the ROM.
;
; The Z80 is apps/arcade/arcz80t.py's translation; this is everything around
; it: the board's cells at power-on, its one interrupt a frame (IM 2, the line
; HELD until taken or until the game clears 5000 bit 0), its joystick and
; buttons, the Namco WSG as speaker tones, and the picture.
;
; THE PICTURE (ARCADE-SPEC 7.7). VGA only, 640x480x16: the board has exactly
; 16 colours, which go into the DAC once. The 224 x 288 portrait screen is
; drawn twice as wide and one and a half times as tall - 448 x 432, centred -
; and only where something changed: a tile the Z80 wrote (the write list, as
; Space Invaders' cells) and the box each sprite left and entered. Every such
; box is COMPOSED in RAM - the tiles, then the sprites over them - and written
; to the planes once, so no pixel is drawn twice and a sprite never flickers
; over its own erase (PERFORMANCE.md rule 2).
;
; It is composed IN PLANES, a byte a plane for eight pixels, never a byte a
; pixel: a tile row's plane byte is (m0 AND S0) OR (m1 AND S1) OR (m2 AND S2)
; OR (m3 AND S3), mv being the row's pixels of value v and Sv FFh when the
; palette's colour for v has that plane's bit; a sprite row is the same in
; words, shifted into place, cut into the planes through its opaque mask. A
; byte a pixel and a conversion to planes after it cost a 3 x 3-tile box
; about 55k clocks - a 286's frame is 266k - and this is a fraction of it.
;
; The ROM part (apps/arcade/arcpmgfx.py) carries the tiles and sprites turned
; to the portrait screen, the colours, and the two tile maps.
; =============================================================================

PM_TMASK    equ 0x6400              ; ROM part (arcpmgfx.py): a tile's rows as
                                    ;   value masks, 3 bytes a row
PM_SMASK    equ 0x7C00              ;   a sprite's, 3 words a row, then flipped
PM_PSEL     equ 0xAC00              ;   a palette's plane selectors, 16 bytes
PM_POPQ     equ 0xAE00              ;   its opacity, 4 bytes
PM_DAC      equ 0xAE80              ;   16 DAC triples
PM_S2T      equ 0xAF00              ; (ty, tx) -> video RAM index
PM_T2S      equ 0xB700              ; video RAM index -> (ty << 8) | tx
PM_ROMLEN   equ 0x4000
PM_XB       equ 12                  ; the picture's left edge: byte 12 (96 px)
PM_Y0       equ 24                  ;   and its top row

; -----------------------------------------------------------------------------
; pm_reset - Pac-Man's cells at power-on. Every register kept.
; -----------------------------------------------------------------------------
pm_reset:
    push ax
    push cx
    push di
    push es
    mov es, [ar_vseg]
    mov di, 0x4800                  ; 4800-4BFF is not there: reads give BF
    mov cx, 0x400
    mov al, 0xBF
    cld
    rep stosb
    mov byte [es:PM_IN0], 0xFF      ; nothing pressed (the inputs are low
    mov byte [es:PM_IN1], 0xFF      ;   when pressed; IN1 bit 7 = upright)
    mov byte [es:PM_DSW1], 0xC9     ; 1 coin 1 credit, 3 lives, bonus at
    mov byte [es:PM_DSW2], 0xFF     ;   10000, normal, the ghosts' names
    mov word [es:ST_IX], 0xFFFF
    mov word [es:ST_IY], 0xFFFF
    mov word [es:ST_SP], 0x5000     ; the RAM's top, not MAME's FFFFh: the
    pop es                          ;   core runs on SS:SP = the view at the
                                    ;   guest's SP, and an interrupt before
                                    ;   the game's own `ld sp, 4FC0h` pushed
                                    ;   at FFF9h - past the view's limit on
                                    ;   kern_mega (a #SS, the machine reset),
                                    ;   64KB above its base in real mode. Here
                                    ;   it lands in the sprite registers, which
                                    ;   the game writes every frame
    pop di
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; pm_irq - the VBlank interrupt is due. Dropped (CF=0) when the game has it
; disabled; masked (CF=1, ST_PEND set) while IFF1 is clear; else IM 2: the PC
; onto the stack and the vector's word, I x 256 + the latched byte.
; -----------------------------------------------------------------------------
pm_irq:
    mov es, [ar_vseg]
    cmp byte [es:ST_IRQEN], 0
    je .dropped
    mov byte [es:ST_PEND], 1
    cmp byte [es:ST_INTE], 0
    je .masked
    mov byte [es:ST_INTE], 0
    mov byte [es:ST_PEND], 0
    mov bx, [es:ST_SP]
    sub bx, 2
    mov [es:ST_SP], bx
    mov ax, [es:ST_PC]
    mov [es:bx], ax
    mov bh, [es:ST_I]
    mov bl, [es:ST_VEC]
    and bl, 0xFE
    mov ax, [es:bx]
    mov [es:ST_PC], ax
.dropped:
    clc
    ret
.masked:
    stc
    ret

; -----------------------------------------------------------------------------
; pm_frame - after the frame's interrupt: the picture, the sound, the keys
; -----------------------------------------------------------------------------
pm_frame:
    call pm_render
    ; fall through

; pm_keys - IN0 (the joystick, the coin) and IN1 (the starts), active low
pm_keys:
    call ar_joyd                    ; the stick's JOYD_* (ARCADE-SPEC 15)
    mov dl, al
    mov bl, 0xFF
    mov bh, 0xFF
    mov al, [ar_pbits]
    test al, AR_COIN
    jz .nocoin
    and bl, ~0x20
.nocoin:
    test al, AR_START1
    jz .no1
    and bh, ~0x20
.no1:
    test al, AR_START2
    jz .no2
    and bh, ~0x40
.no2:
    mov si, pm_keymap
.k:
    lodsw
    or al, al
    jz .done
    call OSAPI_KEY_DOWN
    jnc .k
    not ah
    and bl, ah
    jmp .k
.done:
    mov si, pm_joymap               ; the stick: its four directions into the
.j:                                 ;   same IN0 bits the arrows clear. A
    lodsw                           ;   diagonal clears both, as two held
    or al, al                       ;   arrows do - the board picks
    jz .jdone
    test dl, al
    jz .j
    not ah
    and bl, ah
    jmp .j
.jdone:
    mov es, [ar_vseg]
    mov [es:PM_IN0], bl
    mov [es:PM_IN1], bh
    ret

pm_joymap:                          ; JOYD_* bit, IN0 bit
    db JOYD_UP, 0x01
    db JOYD_LEFT, 0x02
    db JOYD_RIGHT, 0x04
    db JOYD_DOWN, 0x08
    db 0, 0

pm_keymap:                          ; scancode, IN0 bit
    db KSC_UP, 0x01
    db KSC_LEFT, 0x02
    db KSC_RIGHT, 0x04
    db KSC_DOWN, 0x08
    db 0, 0

; -----------------------------------------------------------------------------
; pm_sound - the Namco WSG's three voices as one speaker tone: the loudest
; voice that has a frequency, at f x 96000 / 2^20 Hz (a 20-bit accumulator
; stepping at 96 kHz through a 32-sample wave). Silent when 5001 bit 0 says
; the sound is off.
; -----------------------------------------------------------------------------
pm_sound:
    mov es, [ar_vseg]
    test byte [es:PM_LATCH+1], 1
    jz .quiet
    xor dx, dx                      ; DL = the loudest volume, DI = its f
    xor di, di
    mov si, pm_voices
.v:
    lodsw                           ; AL = the volume's nibble, AH = the
    or al, al                       ;   frequency's first (lowest kept)
    jz .best
    mov bl, al
    mov bh, 0
    mov cl, [es:bx+PM_SOUND-0x40]   ; the volume
    mov bl, ah
    mov ax, [es:bx+PM_SOUND-0x40]   ; four nibbles, low first, into a word
    mov ch, [es:bx+PM_SOUND-0x40+2]
    and ax, 0x0F0F
    and ch, 0x0F
    push cx
    mov cl, 4
    shl ah, cl
    or al, ah                       ; AL = n1 | n2 << 4 ... (low byte)
    mov ah, ch
    mov ch, [es:bx+PM_SOUND-0x40+3]
    and ch, 0x0F
    shl ch, cl
    or ah, ch                       ; AH = n3 | n4 << 4
    pop cx
    or ax, ax
    jz .v
    cmp cl, dl
    jbe .v
    mov dl, cl
    mov di, ax
    jmp .v
.best:
    or dl, dl
    jz .quiet
    mov ax, di                      ; Hz = f16 x 375 / 256
    mov cx, 375
    mul cx
    or dh, dh
    jnz .quiet
    mov al, ah
    mov ah, dl
    cmp ax, 20
    jb .quiet
    jmp ar_tone
.quiet:
    jmp ar_quiet

pm_voices:                          ; the volume's register, the frequency's
    db 0x55, 0x51                   ;   (voice 0's lowest nibble is dropped)
    db 0x5A, 0x56
    db 0x5F, 0x5B
    dw 0

; pm_on / pm_off - Pac-Man picked, and given back: the shadow of the glass
; and the tiles' cached planes (64KB, ARCADE-SPEC 7.7) claimed for it and
; freed after. pm_setup clears it in every bracket
pm_on:
    mov ax, 64 * 64
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .r
    mov [pm_shseg], dx
    mov dx, [pm_shseg]              ; MOVABLE (SPEC.md 66): pm_shmv
    mov ax, pm_shmv
    call OSAPI_MEM_MOVABLE
    clc                             ; (refused - a pool claim on kern_mega,
.r:                                 ;   which moves by a rebase - it stays)
    ret
; pm_shmv / pm_rmv - Pac-Man's shadow of the glass and its built ROM part
; (ar_rseg) moved: BX = was, DX = now. A play claims nothing, so neither
; moves under the renderer (SPEC.md 66.3.1)
pm_shmv:
    mov [pm_shseg], dx
    ret
pm_rmv:
    mov [pm_rclaim], dx
    cmp [ar_rseg], bx
    jne .r
    mov [ar_rseg], dx
.r:
    ret
pm_off:
    mov dx, [pm_shseg]
    call OSAPI_MEM_FREE
    mov word [pm_shseg], 0
    xor dx, dx
    xchg dx, [pm_rclaim]
    or dx, dx
    jz .r
    call OSAPI_MEM_FREE
.r:
    ret

; =============================================================================
; pm_build - Pac-Man's BD_BUILD (docs/plans/ARCADE-RELEASE-PLAN.md 2.4): the
; recipe filled, then its ROM part MADE from the user's image - what
; apps/arcade/arcpmgfx.py made on the host before, and the layout PM_* names:
; the image at 0, the tiles' and sprites' value masks turned to the portrait,
; each palette's plane selectors and opacity, the DAC's 16 colours, and the
; two tile maps (geometry: no ROM in them). Once a pick, on a 286 a blink.
; BX = the board. CF=1: no memory, and a toast. Kept: BX
; =============================================================================
PM_PRTKB    equ 48                  ; 0000-BEFF
pm_build:
    call ar_fill
    push bx
    mov ax, PM_PRTKB * 64
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    jc .nomem
    mov [pm_rclaim], dx
    mov [ar_rseg], dx
    mov es, dx
    push ds
    mov ds, [ar_rimg]
    xor si, si
    xor di, di
    mov cx, 0x6220 / 2
    cld
    rep movsw
    xor ax, ax                      ; the derived area from nothing
    mov cx, (0xBF00 - 0x6220) / 2
    rep stosw
    pop ds
    call ar_freeimg
    push ds
    mov ds, [ar_rseg]               ; DS = ES = the part, for all of it
    call pmb_tiles
    call pmb_sprites
    call pmb_pals
    call pmb_geo
    pop ds
    mov dx, [pm_rclaim]             ; built: MOVABLE (pm_rmv)
    mov ax, pm_rmv
    call OSAPI_MEM_MOVABLE
    pop bx
    clc
    ret
.nomem:
    mov si, ar_s_nomem
    call ar_toast
    pop bx
    stc
    ret

; pmb_value - AL = a byte of a 2bpp chip, BH/BL = the masks of its pixel's
; high and low bit: out BX kept, AH = the value 0-3
pmb_value:
    xor ah, ah
    test al, bh
    jz .h
    mov ah, 2
.h:
    test al, bl
    jz .l
    inc ah
.l:
    ret

; pmb_masks - BH, BL = 80h, 08h shifted right by (CL AND 3): a 2bpp byte's
; pixel at x AND 3
pmb_masks:
    and cl, 3
    mov bx, 0x8008
    shr bh, cl
    shr bl, cl
    ret

; pmb_tiles - 6400h: each tile's 8 portrait rows as three masks (values 1-3,
; bit 7 the left pixel); a portrait (row r, column c) is the board's (x = r,
; y = 7 - c), at 4000h + tile x 16 + (8 when x < 4) + y (arcpmgfx.py)
pmb_tiles:
    mov bp, 0x4000                  ; BP = the tile's 16 bytes
    mov di, 0x6400
.tile:
    xor dx, dx                      ; DL = r
.row:
    mov si, bp
    cmp dl, 4
    jae .hi
    add si, 8
.hi:
    add si, 7                       ; y = 7 - c, c from 0
    mov cl, dl
    call pmb_masks
    mov ch, 0x80                    ; the column's bit
.col:
    mov al, [si]
    dec si
    call pmb_value
    or ah, ah
    jz .z
    push bx
    mov bl, ah
    xor bh, bh
    or [di+bx-1], ch
    pop bx
.z:
    shr ch, 1
    jnz .col
    add di, 3
    inc dl
    cmp dl, 8
    jb .row
    add bp, 16
    cmp bp, 0x5000
    jb .tile
    ret

; pmb_sprites - 7C00h: each sprite's 16 rows as three WORD masks, as drawn
; and then flipped; a portrait (row r, column c) is the board's (x = r,
; y = 15 - c), y = c when flipped, at 5000h + code x 64 + (8, 16, 24, 0)[x
; / 4] + (y AND 7) + 32 when y >= 8
pmb_sprites:
    mov ax, 0x5000                  ; the code's bytes, on the stack: no
    mov di, 0x7C00                  ;   counter is stored through CS (kern_mega
.code:                              ;   faults it: ARCADE-MEGA-PLAN M2)
    push ax
    xor ch, ch                      ; CH = flipped
.flip:
    xor dx, dx                      ; DL = r
.row:
    mov al, dl                      ; the row's quarter
    shr al, 1
    shr al, 1
    mov bx, pmb_quart
    cs xlatb
    xor ah, ah
    mov bp, sp
    add ax, [bp]
    mov bp, ax                      ; BP = the row's column of bytes
    mov cl, dl
    call pmb_masks
    xor dh, dh                      ; DH = c
.col:
    mov al, dh                      ; y
    or ch, ch
    jne .y
    mov al, 15
    sub al, dh
.y:
    mov ah, al
    and al, 7
    and ah, 8
    shl ah, 1
    shl ah, 1
    add al, ah
    xor ah, ah
    mov si, ax
    mov al, [ds:bp+si]              ; (the part: BP would mean SS)
    call pmb_value
    or ah, ah
    jz .z
    push bx
    push cx
    mov bl, ah
    xor bh, bh
    shl bx, 1
    mov cl, dh                      ; column c's bit
    mov ax, 0x8000
    shr ax, cl
    or [di+bx-2], ax
    pop cx
    pop bx
.z:
    inc dh
    cmp dh, 16
    jb .col
    add di, 6
    inc dl
    cmp dl, 16
    jb .row
    inc ch
    cmp ch, 2
    jb .flip
    pop ax
    add ax, 64
    cmp ax, 0x6000
    jb .code
    ret
pmb_quart:  db 8, 16, 24, 0

; pmb_pals - ACxxh: palette p's selectors (value v, plane q: FFh when v's
; colour has bit q), AE00h its opacity, AE80h the 16 colours as DAC triples
; (MAME's resistors: 21h 47h 97h; blue 51h AEh), from the PROMs at 6000h and
; 6020h
pmb_pals:
    xor bx, bx                      ; BX = palette x 4 + value
.pv:
    mov al, [0x6020+bx]
    and al, 15
    mov di, bx
    shl di, 1
    shl di, 1                       ; (p x 16 + v x 4 = bx x 4)
    mov ah, al
    mov cx, 4
.q:
    xor dl, dl
    shr ah, 1
    jnc .q0
    dec dl
.q0:
    mov [0xAC00+di], dl
    inc di
    loop .q
    or al, al
    jz .clear
    mov byte [0xAE00+bx], 0xFF
.clear:
    inc bx
    cmp bx, 128
    jb .pv
    xor si, si                      ; the colours
    mov di, 0xAE80
.c:
    mov ah, [0x6000+si]
    mov dx, 0x2147                  ; red: bits 0-2
    mov cl, 0x97
    call .w3
    mov dx, 0x2147                  ; green: 3-5
    mov cl, 0x97
    call .w3
    xor al, al                      ; blue: 6-7
    shr ah, 1
    jnc .b1
    add al, 0x51
.b1:
    shr ah, 1
    jnc .b2
    add al, 0xAE
.b2:
    shr al, 1
    shr al, 1
    mov [di], al
    inc di
    inc si
    cmp si, 16
    jb .c
    ret
.w3:                                ; AH's next three bits weighted DH, DL, CL
    xor al, al
    shr ah, 1
    jnc .w1
    add al, dh
.w1:
    shr ah, 1
    jnc .w2
    add al, dl
.w2:
    shr ah, 1
    jnc .w4
    add al, cl
.w4:
    shr al, 1
    shr al, 1
    mov [di], al
    inc di
    ret

; pmb_geo - AF00h: the screen tile (ty, tx) -> its video RAM index; B700h
; the index -> (ty << 8) | tx, FFFFh for the 16 the screen does not show
; (MAME's landscape tilemap turned: row 27 - tx, column ty)
pmb_geo:
    mov di, 0xB700
    mov cx, 1024
    mov ax, 0xFFFF
    rep stosw
    mov di, 0xAF00
    xor dx, dx                      ; DH = ty, DL = tx
.t:
    mov bl, 29                      ; r = 27 - tx + 2
    sub bl, dl
    mov al, dh                      ; c = (ty - 2) AND FFh
    sub al, 2
    xor bh, bh
    test al, 0x20
    jz .lo
    and al, 0x1F                    ; r + (c AND 1Fh) x 32
    xor ah, ah
    mov cl, 5
    shl ax, cl
    add ax, bx
    jmp short .k
.lo:
    xor ah, ah                      ; c + r x 32
    mov cl, 5
    shl bx, cl
    add ax, bx
.k:
    mov [di], ax
    add di, 2
    mov si, ax
    shl si, 1
    mov [0xB700+si], dx
    inc dl
    cmp dl, 28
    jb .t
    xor dl, dl
    inc dh
    cmp dh, 36
    jb .t
    ret

; =============================================================================
; the WSG on a stream and on FM (ARCADE-SPEC 8.4)
; =============================================================================
PM_SBHZ     equ 10989               ; the DSP's time constant 165
PM_SBK      equ 2236                ; 96,000 x 256 / 10,989: a sample's step
PM_PROM     equ 0x6120              ; the sound PROM in the ROM part

; pm_voice - SI = a voice (0-2): AL = its volume (0 when 5001 bit 0 turns
; the sound off), AH = its waveform, DX = f16, the frequency's top 16 bits.
; ES = the view. Kept: BX, CX, SI, DI, BP
pm_voice:
    push bx
    push cx
    mov bx, si
    shl bx, 1
    mov bx, [pm_voices+bx]          ; BL = the volume's register, BH = the
    mov cl, bh                      ;   frequency's lowest kept nibble
    mov bh, 0
    mov al, [es:bx+PM_SOUND-0x40]
    and al, 0x0F
    test byte [es:PM_LATCH+1], 1
    jnz .on
    xor al, al
.on:
    mov bl, [pm_wregs+si]
    mov ah, [es:bx+PM_SOUND-0x40]
    and ah, 7
    mov bl, cl
    push ax
    mov ax, [es:bx+PM_SOUND-0x40]   ; four nibbles, low first, into a word
    mov ch, [es:bx+PM_SOUND-0x40+2]
    and ax, 0x0F0F
    and ch, 0x0F
    mov cl, 4
    shl ah, cl
    or al, ah
    mov ah, ch
    mov ch, [es:bx+PM_SOUND-0x40+3]
    and ch, 0x0F
    shl ch, cl
    or ah, ch
    mov dx, ax
    pop ax
    pop cx
    pop bx
    ret

pm_wregs:   db 0x45, 0x4A, 0x4F     ; each voice's waveform register

; pm_sbtick - a frame: each voice's step from its frequency, and its table
; built again when its waveform or volume changed
pm_sbtick:
    mov es, [ar_vseg]
    xor si, si
.v:
    call pm_voice
    push ax
    mov ax, dx                      ; the step: (f16 x 2,236) >> 8
    mov cx, PM_SBK
    mul cx
    mov al, ah
    mov ah, dl
    or dh, dh
    jz .st
    xor ax, ax                      ; past what 16 bits say: silent
.st:
    mov bx, si
    shl bx, 1
    mov [pm_vstep+bx], ax
    pop ax
    or al, al
    jnz .key
    mov word [pm_vstep+bx], 0       ; volume 0: adds nothing
.key:
    mov cl, 4
    shl ah, cl
    or al, ah                       ; AL = waveform << 4 | volume
    cmp al, [pm_vkey+si]
    je .n
    mov [pm_vkey+si], al
    call pm_wtab
.n:
    inc si
    cmp si, 3
    jb .v
    ret

; pm_wtab - SI = a voice, AL = its waveform << 4 | volume: its 256-byte
; table, each of the waveform's 32 samples (w - 8) x volume x 21 / 64 eight
; times over (8.4). Kept: SI, ES
pm_wtab:
    push es
    push si
    mov dl, al
    and dl, 0x0F
    mov [pm_wvol], dl               ; the volume
    mov bl, al
    and bx, 0x70
    shl bx, 1                       ; BX = waveform x 32
    mov ax, si
    xchg ah, al                     ; a voice's table is 256 bytes on
    mov di, [pm_wtp]
    add di, ax
    push ds
    pop es                          ; ES:DI = the table
    mov cx, 32
    mov si, bx
    add si, PM_PROM
.s:
    push ds
    mov ds, [ar_rseg]
    lodsb
    pop ds
    and al, 0x0F
    sub al, 8                       ; -8..7
    imul byte [pm_wvol]             ; AX = x the volume
    mov bx, 21
    imul bx
    push cx
    mov cl, 6
    sar ax, cl
    mov cx, 8
    rep stosb
    pop cx
    loop .s
    pop si
    pop es
    ret

; pm_mix - WRITE CX samples at ES:DI: the first sounding voice through
; its table, written; each other added in; silence when none sounds. Four
; samples a pass, the pointer moved once (8.4, 8.5)
pm_mix:
    mov [pm_mn], cx
    mov [pm_md], di
    mov byte [pm_first], 1
    xor si, si
.v:
    mov bp, [pm_vstep+si]
    or bp, bp
    jz .n
    mov dx, [pm_vph+si]
    mov bx, [pm_wtp]
    mov ax, si
    shr ax, 1
    add bh, al                      ; BH = the voice's table's page
    mov di, [pm_md]
    mov cx, [pm_mn]
    cmp byte [pm_first], 0
    je .add
    mov byte [pm_first], 0
    call pm_kset
    jmp short .ph
.add:
    call pm_kadd
.ph:
    mov [pm_vph+si], dx
.n:
    add si, 2
    cmp si, 6
    jb .v
    cmp byte [pm_first], 0
    je .r
    mov di, [pm_md]                 ; nothing sounds: silence
    mov cx, [pm_mn]
    mov al, 0x80
    rep stosb
.r:
    ret

%macro PM_K 2                       ; one sample: %1 = mov or add, %2 = where
    add dx, bp
    mov bl, dh
    mov al, [bx]
  %ifidn %1, mov
    xor al, 0x80
  %endif
    %1 [es:di+%2], al
%endmacro

; pm_kset / pm_kadd - CX samples of the voice: phase DX, step BP, its table
; at BH:00. ES:DI out. Kept: SI
pm_kset:
    push cx
    shr cx, 1
    shr cx, 1
    jz .rest
.q:
    PM_K mov, 0
    PM_K mov, 1
    PM_K mov, 2
    PM_K mov, 3
    add di, 4
    loop .q
.rest:
    pop cx
    and cx, 3
    jz .r
.o:
    PM_K mov, 0
    inc di
    loop .o
.r:
    ret

pm_kadd:
    push cx
    shr cx, 1
    shr cx, 1
    jz .rest
.q:
    PM_K add, 0
    PM_K add, 1
    PM_K add, 2
    PM_K add, 3
    add di, 4
    loop .q
.rest:
    pop cx
    and cx, 3
    jz .r
.o:
    PM_K add, 0
    inc di
    loop .o
.r:
    ret

; pm_fmframe - the three voices on channels 0-2: Hz = f16 x 375 / 256
pm_fmframe:
    mov es, [ar_vseg]
    xor si, si
.v:
    call pm_voice
    mov cl, al                      ; CL = the volume
    mov ax, dx
    mov bx, 375
    mul bx
    mov al, ah
    mov ah, dl
    or dh, dh
    jz .hz
    xor ax, ax
.hz:
    mov ch, 0
    mov bx, si
    push si
    call ar_fmset
    pop si
    inc si
    cmp si, 3
    jb .v
    ret

pm_fmpat:
    dw (pm_fmpate - pm_fmpat - 2) / 2
    AR_FMPATCH 0, 0, 0x21, 0x21, 40, 0xF0, 0xF0, 0x0F, 0x0F, 0x00
    AR_FMPATCH 1, 1, 0x21, 0x21, 40, 0xF0, 0xF0, 0x0F, 0x0F, 0x00
    AR_FMPATCH 2, 2, 0x21, 0x21, 40, 0xF0, 0xF0, 0x0F, 0x0F, 0x00
pm_fmpate:

; -----------------------------------------------------------------------------
; pm_setup - in the bracket: VGA's 640x480x16, the colours, the row table,
; and the whole screen drawn once. SI = the window. CF=1 refused.
; -----------------------------------------------------------------------------
pm_setup:
    mov ax, [ar_fscaps]             ; the target's modes (ar_play, 53.1.2.1)
    mov byte [ar_m13], 0
    mov dl, FSXM_VGA12
    test ax, 1 << FSXM_VGA12
    jnz .vga
    mov dl, FSXM_VGA13              ; an MCGA's mode 13h (39.35.5, arc13.inc)
    test ax, 1 << FSXM_VGA13
    jnz .m13
    mov word [ar_err], ar_s_vgaonly
    stc
    ret
.m13:
    mov byte [ar_m13], 1
.vga:
    mov ax, pm_wtabs + 255          ; the WSG's tables on a 256-byte page
    mov al, 0                       ;   (pm_mix indexes them by BL alone),
    mov [pm_wtp], ax                ;   and every voice's to be built
    mov word [pm_vkey], 0xFFFF
    mov byte [pm_vkey+2], 0xFF
    mov al, dl
    push es
    push ds
    pop es
    mov di, ar_fsi
    call OSAPI_FSX_MODE
    pop es
    jnc .set
    mov word [ar_err], ar_s_nomode
    ret
.set:
    mov ax, [ar_fsi+FSI_SEG]
    mov [ar_vidseg], ax
    call ar_dblinit
    mov es, [ar_rseg]               ; the 16 colours, each into the DAC
    mov si, PM_DAC                  ;   register the attribute controller's
    xor bx, bx                      ;   default palette points it at
.dac:
    mov dx, 0x3C8
    mov al, [ar_acmap+bx]
    cmp byte [ar_m13], 0
    je .dacr
    mov al, bl                      ; mode 13h: a pixel's value is its register
.dacr:
    out dx, al
    inc dx
    mov cx, 3
.rgb:
    mov al, [es:si]
    inc si
    out dx, al
    loop .rgb
    inc bx
    cmp bx, 16
    jb .dac
    cmp byte [ar_m13], 0
    je .v12rows
    mov ax, 36                      ; mode 13h: 36 tile rows into 198 rows,
    mov cx, 2                       ;   from row 1 (arc13.inc)
    mov si, a13_pmset
    mov dx, 1
    call a13_init
    jmp short .shadow
.v12rows:
    xor bx, bx                      ; the row table: 288 rows into 432, the
    mov di, pm_yoff                 ;   even rows doubled
.row:
    mov ax, bx
    shr ax, 1
    mov cx, ax
    shl ax, 1
    add ax, cx                      ; (y / 2) x 3
    test bl, 1
    jz .even
    add ax, 2
.even:
    add ax, PM_Y0
    mov cx, 80
    mul cx
    add ax, PM_XB
    mov [di], ax
    add di, 2
    inc bx
    cmp bx, 288
    jb .row
.shadow:
    mov es, [pm_shseg]              ; the shadow: the mode set left the
    xor di, di                      ;   glass black
    mov cx, PM_SHPL * 2
    xor ax, ax
    cld
    rep stosw
    mov cx, 8                       ; no sprite has been drawn yet
    mov di, pm_old
    mov ax, 0x8000
.none:
    mov [di], ax
    add di, PMS_SIZE
    loop .none
    call pm_whole
    clc
    ret


; pm_whole - the whole screen, in 4 x 4 tiles, and the write list emptied
; with every tile's flag
pm_whole:
    push ds                         ; every tile recomposed: the cache too
    pop es
    mov di, pm_tvalid
    mov cx, 28 * 36
    xor al, al
    cld
    rep stosb
    mov word [pm_ty], 0
.all:
    mov word [pm_tx], 0
.across:
    mov ax, [pm_tx]
    mov bx, [pm_ty]
    mov cx, 28
    sub cx, ax
    cmp cx, 4
    jbe .w
    mov cx, 4
.w:
    mov dx, 36
    sub dx, bx
    cmp dx, 4
    jbe .h
    mov dx, 4
.h:
    call pm_compose
    add word [pm_tx], 4
    cmp word [pm_tx], 28
    jb .across
    add word [pm_ty], 4
    cmp word [pm_ty], 36
    jb .all
    mov es, [ar_aseg]
    mov word [es:AUX_LPTR], AUX_LIST
    xor di, di
.clr:
    mov byte [es:di+PM_TFLAG], 0
    inc di
    cmp di, 0x400
    jb .clr
    ret

; -----------------------------------------------------------------------------
; pm_render - the tiles the write list names, then every sprite that moved or
; changed: the box it left and the box it is in now
; -----------------------------------------------------------------------------
PMS_X       equ 0                   ; a sprite's state: its portrait x (word,
PMS_Y       equ 2                   ;   0x8000 = not shown), y, code byte, the
PMS_ATTR    equ 4                   ;   palette byte
PMS_PAL     equ 5
PMS_SIZE    equ 6

PM_MANY     equ 96                  ; more tiles than this changed: the whole
                                    ;   screen in 4 x 4 blocks is cheaper
                                    ;   than each alone (a clear lists 1,008)
pm_render:
    mov es, [ar_aseg]
    mov ax, [es:AUX_LPTR]
    sub ax, AUX_LIST
    cmp ax, PM_MANY * 2
    jbe .few
    call pm_whole
    jmp .tilesdone
.few:
    mov si, AUX_LIST
.tiles:
    mov es, [ar_aseg]
    cmp si, [es:AUX_LPTR]
    jae .tilesdone
    mov bx, [es:si]
    add si, 2
    mov byte [es:bx+PM_TFLAG], 0
    shl bx, 1
    mov es, [ar_rseg]
    mov ax, [es:bx+PM_T2S]
    cmp ax, 0xFFFF
    je .tiles
    push si
    push ax                         ; its cache is stale: ty x 28 + tx
    mov bl, ah
    mov al, 28
    mul bl
    pop bx
    push bx
    mov bh, 0
    add bx, ax
    mov byte [pm_tvalid+bx], 0
    pop ax
    mov bl, ah
    mov bh, 0
    mov ah, 0
    mov cx, 1
    mov dx, 1
    call pm_compose
    pop si
    jmp .tiles
.tilesdone:
    mov word [es:AUX_LPTR], AUX_LIST
    call pm_sprites                 ; pm_cur from the board
    xor bx, bx                      ; BX = the sprite's offset in pm_cur
.spr:
    mov ax, [pm_cur+bx+PMS_X]
    cmp ax, [pm_old+bx+PMS_X]
    jne .moved
    mov ax, [pm_cur+bx+PMS_Y]
    cmp ax, [pm_old+bx+PMS_Y]
    jne .moved
    mov ax, [pm_cur+bx+PMS_ATTR]
    cmp ax, [pm_old+bx+PMS_ATTR]
    je .next
.moved:
    push bx
    lea si, [pm_old+bx]             ; where it was and where it is
    lea di, [pm_cur+bx]
    call pm_spritebox
    pop bx
    mov ax, [pm_cur+bx+PMS_X]
    mov [pm_old+bx+PMS_X], ax
    mov ax, [pm_cur+bx+PMS_Y]
    mov [pm_old+bx+PMS_Y], ax
    mov ax, [pm_cur+bx+PMS_ATTR]
    mov [pm_old+bx+PMS_ATTR], ax
.next:
    add bx, PMS_SIZE
    cmp bx, 8 * PMS_SIZE
    jb .spr
    ret

; pm_sprites - the eight sprites' state, from the board, into pm_cur
pm_sprites:
    push ds
    pop es
    mov di, pm_cur
    mov si, 0
.s:
    push ds
    mov ds, [ar_vseg]
    mov al, [si+0x4FF0]             ; code << 2 | y flip << 1 | x flip
    test al, 3                      ;   (MAME's fx is bit 0); held here
    jpe .same                       ;   swapped, x flip in bit 1, the one
    xor al, 3                       ;   that reverses a turned sprite's rows
.same:
    mov ah, [si+0x4FF1]             ; the palette
    mov cl, [si+PM_SPRXY]           ; MAME: sx = 272 - [5061], sy = [5060]
    mov ch, [si+PM_SPRXY+1]         ;   - 31; turned, portrait x = 239 -
    pop ds                          ;   [5060] and y = 272 - [5061]
    and ah, 0x1F
    mov [di+PMS_ATTR], ax
    mov ax, 239
    mov dl, cl
    mov dh, 0
    sub ax, dx
    cmp si, 6                       ; MAME's xoffsethack: sprites 0-2 sit
    jae .xo                         ;   one pixel over
    dec ax
.xo:
    mov [di+PMS_X], ax
    mov ax, 272
    mov dl, ch
    sub ax, dx
    mov [di+PMS_Y], ax
    add di, PMS_SIZE
    add si, 2
    cmp si, 16
    jb .s
    ret

; pm_sprbox - the tile box a sprite's state covers. SI -> the state. CF=1
; nothing on the screen; else AX = the first tile across, BX = down, CX =
; across, DX = down. Clobbers nothing else.
pm_sprbox:
    mov ax, [si+PMS_X]
    cmp ax, 0x8000
    je .none
    mov dx, [si+PMS_Y]
    cmp ax, -15                     ; wholly off the screen: nothing
    jl .none
    cmp ax, 224
    jge .none
    cmp dx, 1
    jl .none
    cmp dx, 272
    jge .none
    mov cx, ax                      ; tiles: x / 8 .. (x + 15) / 8, clipped
    add cx, 15
    sar cx, 1
    sar cx, 1
    sar cx, 1
    sar ax, 1
    sar ax, 1
    sar ax, 1
    jns .xin
    xor ax, ax
.xin:
    cmp cx, 27
    jle .xok
    mov cx, 27
.xok:
    sub cx, ax
    inc cx                          ; CX = tiles across
    mov bx, dx
    add bx, 15
    sar bx, 1
    sar bx, 1
    sar bx, 1
    sar dx, 1
    sar dx, 1
    sar dx, 1
    cmp bx, 33
    jle .yok
    mov bx, 33
.yok:
    sub bx, dx
    inc bx
    xchg bx, dx                     ; BX = the first tile row, DX = rows
    clc
    ret
.none:
    stc
    ret

; pm_spritebox - a sprite moved or changed: SI -> where it was, DI -> where
; it is. One box for both when they fit 4 x 4 tiles, else each its own.
pm_spritebox:
    push di
    call pm_sprbox
    jc .newonly
    mov [pm_ox], ax
    mov [pm_oy], bx
    add cx, ax
    mov [pm_ox1], cx
    add dx, bx
    mov [pm_oy1], dx
    pop si
    call pm_sprbox
    jc .oldonly
    add cx, ax                      ; the union
    add dx, bx
    cmp ax, [pm_ox]
    jle .u1
    mov ax, [pm_ox]
.u1:
    cmp bx, [pm_oy]
    jle .u2
    mov bx, [pm_oy]
.u2:
    cmp cx, [pm_ox1]
    jge .u3
    mov cx, [pm_ox1]
.u3:
    cmp dx, [pm_oy1]
    jge .u4
    mov dx, [pm_oy1]
.u4:
    sub cx, ax
    sub dx, bx
    cmp cx, 4
    ja .apart
    cmp dx, 4
    ja .apart
    jmp pm_compose
.apart:
    push si
    call pm_sprbox
    call pm_compose
    pop si
.oldonly:
    mov ax, [pm_ox]
    mov bx, [pm_oy]
    mov cx, [pm_ox1]
    sub cx, ax
    mov dx, [pm_oy1]
    sub dx, bx
    jmp pm_compose
.newonly:
    pop si
    call pm_sprbox
    jc .out
    jmp pm_compose
.out:
    ret

; -----------------------------------------------------------------------------
; pm_compose - AX = the first tile across, BX = down, CX = tiles across (1-4),
; DX = tiles down (1-4): compose them and every sprite over them in pm_pl,
; then put them on the screen. Clobbers every register but DS.
; -----------------------------------------------------------------------------
pm_compose:
    mov [pm_ctx], ax
    mov [pm_cty], bx
    mov [pm_ctw], cx
    mov [pm_cth], dx
    mov es, [ar_rseg]
    xor bp, bp                      ; BP = the tile row in the box
.trow:
    xor dx, dx                      ; DX = the tile across in the box
.tcol:
    mov ax, [pm_cty]                ; its video RAM index: the map
    add ax, bp
    mov cl, 28
    mul cl
    add ax, [pm_ctx]
    add ax, dx
    mov [pm_t], ax                  ; the screen tile's number, for its cache
    mov bx, ax
    mov di, bp                      ; its place in pm_pl: row (tile row x 8)
    mov cl, 5                       ;   x 4, + the tile across
    shl di, cl
    add di, dx
    add di, pm_pl
    cmp byte [pm_tvalid+bx], 0      ; composed before, and not written since:
    je .compute                     ;   its 32 plane bytes from the cache
    push dx
    push ds
    mov si, ax
    mov cl, 5
    shl si, cl
    add si, PM_CACHE
    push ds
    pop es
    mov ds, [pm_shseg]
    mov dx, 4
.cpl:
    mov cx, 8
.cr:
    movsb
    add di, 3
    loop .cr
    add di, 128 - 32
    dec dx
    jnz .cpl
    pop ds
    pop dx
    mov es, [ar_rseg]
    jmp .tdone
.compute:
    shl ax, 1
    mov bx, ax
    mov bx, [es:bx+PM_S2T]
    push ds
    mov ds, [ar_vseg]
    mov al, [bx+0x4000]             ; the tile
    mov ah, [bx+0x4400]             ; its palette
    pop ds
    push ax
    mov al, ah                      ; the palette's 16 selectors, to pm_sel
    and al, 0x1F
    mov ah, 0
    mov cl, 4
    shl ax, cl
    add ax, PM_PSEL
    mov si, ax
    mov cx, 8
    mov di, pm_sel
.sel:
    mov ax, [es:si]
    mov [di], ax
    add si, 2
    add di, 2
    loop .sel
    pop ax                          ; its masks: the tile x 24
    mov ah, 0
    mov si, ax
    shl ax, 1
    add ax, si
    mov cl, 3
    shl ax, cl
    add ax, PM_TMASK
    mov si, ax
    mov di, bp                      ; pm_pl again: DI was the selectors'
    mov cl, 5
    shl di, cl
    add di, dx
    add di, pm_pl
    push dx
    push di
    mov ch, 8
.row:
    mov bh, [es:si]                 ; BH, DL, DH = the values 1, 2, 3
    mov dl, [es:si+1]
    mov dh, [es:si+2]
    add si, 3
    mov bl, bh                      ; BL = value 0: none of them
    or bl, dl
    or bl, dh
    not bl
%assign PL 0
%rep 4
    mov al, bl
    and al, [pm_sel+PL]
    mov ah, bh
    and ah, [pm_sel+4+PL]
    or al, ah
    mov ah, dl
    and ah, [pm_sel+8+PL]
    or al, ah
    mov ah, dh
    and ah, [pm_sel+12+PL]
    or al, ah
    mov [di+PL*128], al
%assign PL PL+1
%endrep
    add di, 4
    dec ch
    jnz .row
    pop si                          ; ...and into the cache, valid from now
    push si
    push ds
    pop es
    mov di, [pm_t]
    mov byte [pm_tvalid+di], 1
    mov cl, 5
    shl di, cl
    add di, PM_CACHE
    push es
    mov es, [pm_shseg]
    mov dx, 4
.spl:
    mov cx, 8
.sr:
    movsb
    add si, 3
    loop .sr
    add si, 128 - 32
    dec dx
    jnz .spl
    pop es
    pop di
    pop dx
    mov es, [ar_rseg]
.tdone:
    inc dx
    cmp dx, [pm_ctw]
    jb .tcol
    inc bp
    cmp bp, [pm_cth]
    jb .trow
    call pm_overlay
    jmp pm_put

; pm_overlay - every sprite over the box, 7 first so that 0 is on top: each
; row's masks (words, bit 15 the left pixel) shifted to the box's place, the
; planes cut through the row's opaque mask and its colours ORed in
pm_overlay:
    mov ax, [pm_ctx]                ; the box in pixels: X0, Y0..Y1
    mov cl, 3
    shl ax, cl
    mov [pm_bx0], ax
    mov ax, [pm_cty]
    shl ax, cl
    mov [pm_by0], ax
    mov dx, [pm_cth]
    shl dx, cl
    add ax, dx
    cmp ax, 272                     ; sprites are clipped to the playfield's
    jbe .ycl                        ;   rows 16-271 (MAME's spriteclip)
    mov ax, 272
.ycl:
    mov [pm_by1], ax
    mov ax, [pm_ctw]
    shl ax, cl
    add ax, [pm_bx0]
    mov [pm_bx1], ax
    mov word [pm_s], 7 * PMS_SIZE
.spr:
    mov bx, [pm_s]
    mov ax, [pm_cur+bx+PMS_X]
    cmp ax, 0x8000
    je .next
    cmp ax, [pm_bx1]                ; across: does it touch the box at all?
    jge .next
    add ax, 16
    cmp ax, [pm_bx0]
    jle .next
    mov dx, [pm_cur+bx+PMS_Y]       ; down: rows max(y, Y0, 16) ..
    mov [pm_sy], dx                 ;   min(y + 16, Y1)
    mov cx, dx
    cmp cx, [pm_by0]
    jge .y0
    mov cx, [pm_by0]
.y0:
    cmp cx, 16
    jge .y0b
    mov cx, 16
.y0b:
    mov [pm_iy0], cx
    add dx, 16
    cmp dx, [pm_by1]
    jle .y1
    mov dx, [pm_by1]
.y1:
    cmp dx, cx
    jle .next
    mov [pm_iy1], dx
    mov ax, [pm_cur+bx+PMS_X]       ; its shift into the box's 32 bits
    sub ax, [pm_bx0]
    mov [ar_sh], ax
    mov al, [pm_cur+bx+PMS_PAL]     ; its selectors and opacity, widened
    mov ah, 0                       ;   to words: 16 selectors then 4
    mov cl, 4
    shl ax, cl
    add ax, PM_PSEL
    mov si, ax
    mov cx, 16
    mov di, pm_selw
.sel:
    mov al, [es:si]
    mov ah, al
    mov [di], ax
    inc si
    add di, 2
    loop .sel
    mov al, [pm_cur+bx+PMS_PAL]
    mov ah, 0
    shl ax, 1
    shl ax, 1
    add ax, PM_POPQ
    mov si, ax
    mov cx, 4
    mov di, pm_opqw
.opq:
    mov al, [es:si]
    mov ah, al
    mov [di], ax
    inc si
    add di, 2
    loop .opq
    mov al, [pm_cur+bx+PMS_ATTR]    ; its masks: (code x 2 + y flip) x 96
    mov [pm_flip], al
    mov ah, 0
    shr al, 1
    rcl ah, 1                       ; AH = the y flip (bit 0)
    shr al, 1                       ; AL = the code
    shl al, 1
    or al, ah                       ; code x 2 + flip, < 128
    mov ah, 96
    mul ah
    add ax, PM_SMASK
    mov [pm_sbase], ax
    mov bx, [pm_iy0]
.row:
    mov ax, bx                      ; r = y - sy, the x flip reversing rows
    sub ax, [pm_sy]
    test byte [pm_flip], 2
    jz .rf
    neg ax
    add ax, 15
.rf:
    mov si, ax
    shl ax, 1
    add ax, si
    shl ax, 1
    add ax, [pm_sbase]
    mov si, ax
    push bx
    mov bx, [es:si]                 ; BX, CX, DX: values 1, 2, 3
    mov cx, [es:si+2]
    mov dx, [es:si+4]
    mov ax, bx                      ; value 0: none of them
    or ax, cx
    or ax, dx
    not ax
    mov [pm_m], ax
    mov [pm_m+2], bx
    mov [pm_m+4], cx
    mov [pm_m+6], dx
    pop bx                          ; the screen row again: BX held masks
    push bx
    call pm_sprrow
    pop bx
    inc bx
    cmp bx, [pm_iy1]
    jb .row
.next:
    sub word [pm_s], PMS_SIZE
    jns .spr
    ret

; pm_sprrow - pm_m's four value masks for one row onto pm_pl's row BX (a
; screen row). Each mask is shifted ONCE into the box's 32 pixels (pm_sm);
; the opaque mask is the OR of those whose colour is not 0, the planes the
; OR of those whose colour has the plane's bit, all in words (pm_opqw,
; pm_selw: FFFFh or 0), and each plane is cut through the opaque mask
pm_sprrow:
    sub bx, [pm_by0]                ; the box row's bytes: pm_pl + row x 4
    shl bx, 1
    shl bx, 1
    add bx, pm_pl
%assign V 0
%rep 4
    mov ax, [pm_m+V*2]
    call ar_shift
    mov [pm_sm+V*4], dx
    mov [pm_sm+V*4+2], ax
%assign V V+1
%endrep
    mov dx, [pm_sm]                 ; NOT O, the box's two words
    and dx, [pm_opqw]
    mov ax, [pm_sm+2]
    and ax, [pm_opqw]
%assign V 1
%rep 3
    mov cx, [pm_sm+V*4]
    and cx, [pm_opqw+V*2]
    or dx, cx
    mov cx, [pm_sm+V*4+2]
    and cx, [pm_opqw+V*2]
    or ax, cx
%assign V V+1
%endrep
    not dx
    not ax
    mov [pm_o], dx
    mov [pm_o+2], ax
%assign PL 0
%rep 4
    mov dx, [pm_sm]                 ; plane PL: the masks whose colour has it
    and dx, [pm_selw+PL*2]
    mov ax, [pm_sm+2]
    and ax, [pm_selw+PL*2]
%assign V 1
%rep 3
    mov cx, [pm_sm+V*4]
    and cx, [pm_selw+(V*4+PL)*2]
    or dx, cx
    mov cx, [pm_sm+V*4+2]
    and cx, [pm_selw+(V*4+PL)*2]
    or ax, cx
%assign V V+1
%endrep
    mov cx, [bx+PL*128]
    and cx, [pm_o]
    or cx, dx
    mov [bx+PL*128], cx
    mov cx, [bx+PL*128+2]
    and cx, [pm_o+2]
    or cx, ax
    mov [bx+PL*128+2], cx
%assign PL PL+1
%endrep
    ret

; pm_put - pm_pl's box onto the screen, a plane at a time - one map-mask
; write each - every byte doubled across, every even row doubled down, and
; ONLY the bytes that differ from the shadow of the glass (part 7, a byte a
; plane for 8 portrait pixels): a sprite that moved a pixel changes a few
; bytes of its box, and VGA memory, across the ISA bus, was a quarter of a
; 286's time in play when the box was written whole (MEASURED, 86Box).
; DS = the shadow here; our own data is reached through CS.
PM_SHPL     equ 288 * 28            ; the shadow: plane p at p x 8064
PM_CACHE    equ 0x8000              ; ...and above it, each screen tile's 32
                                    ;   plane bytes as last composed (part 7)
pm_put:
    cmp byte [ar_m13], 0
    je .v12
    jmp pm_put13                    ; an MCGA: the same box onto mode 13h
.v12:
    mov ax, [pm_cth]                ; rows = tiles down x 8
    mov cl, 3
    shl ax, cl
    mov [pm_rows], ax
    mov es, [ar_vidseg]
    push ds
    mov ax, pm_pl                   ; on the stack, never through CS (kern_mega
    push ax                         ;   faults a store there: ARCADE-MEGA-PLAN
    xor ax, ax                      ;   M2): the plane's composed bytes, and
    push ax                         ;   its shadow
    mov ds, [cs:pm_shseg]
    mov cl, 1                       ; CL = the plane's map-mask bit
.plane:
    mov dx, 0x3C4
    mov al, 2
    mov ah, cl
    out dx, ax
    push cx
    mov bp, sp                      ; [BP+2] the shadow's plane, [BP+4] the
    mov si, [bp+4]                  ;   composed bytes'
    mov ax, [cs:pm_cty]             ; the shadow's first row: (cty x 8) x
    mov cl, 3                       ;   28 + ctx, in this plane - a 16-bit
    shl ax, cl                      ;   multiply: rows reach 287, and an
    mov bx, ax                      ;   8-bit one wrapped the bottom rows
    mov cx, 28                      ;   onto the top
    mul cx
    add ax, [cs:pm_ctx]
    add ax, [bp+2]                  ; AX = the shadow's row, row to row
    shl bx, 1                       ; the first screen row's table entry
    add bx, pm_yoff
    mov bp, [cs:pm_ctx]             ; the box's byte across: 2 a tile
    shl bp, 1
    xor dx, dx
.prow:
    mov di, [cs:bx]
    add di, bp
    mov cx, [cs:pm_ctw]
    push si
    push bx
    xchg bx, ax                     ; BX = the shadow's row
.pb:
    mov al, [cs:si]
    inc si
    cmp al, [bx]
    je .same
    mov [bx], al
    push bx
    mov bl, al
    mov bh, 0
    shl bx, 1
    mov ax, [cs:ar_dbl+bx]
    pop bx
    mov [es:di], ax
    test dl, 1                      ; an even row is two screen rows
    jnz .same
    mov [es:di+80], ax
.same:
    inc bx
    add di, 2
    loop .pb
    xchg ax, bx                     ; AX = past the box in the shadow's row
    pop bx
    pop si
    add si, 4
    add bx, 2
    sub ax, [cs:pm_ctw]             ; ...and the next row's
    add ax, 28
    inc dx
    cmp dx, [cs:pm_rows]
    jb .prow
    pop cx
    mov bp, sp
    add word [bp+2], 128
    add word [bp], PM_SHPL
    shl cl, 1
    cmp cl, 16
    jb .plane
    add sp, 4
    pop ds
    mov dx, 0x3C4                   ; all planes again, for whoever is next
    mov ax, 0x0F02
    out dx, ax
    ret


; pm_put13 - pm_pl's box onto mode 13h: 224 columns from 48, 288 rows into
; 200 (arc13.inc's a13_put does the groups); the shadow is pm_shseg's
PM13_X0     equ 48
pm_put13:
    mov word [a13_pl], pm_pl
    mov ax, [pm_shseg]
    mov [a13_shseg], ax
    mov word [a13_tw], 28
    mov ax, [pm_ctx]
    mov [a13_bx], ax
    mov cl, 3
    shl ax, cl
    add ax, PM13_X0
    mov [a13_xd], ax
    mov ax, [pm_cty]
    mov [a13_by], ax
    mov ax, [pm_ctw]
    mov [a13_bw], ax
    mov ax, [pm_cth]
    mov [a13_bh], ax
    jmp a13_put
