; ZEPTON's sound: the cart's effects and two songs on four channels.
; An FM card plays all four. The PC speaker plays the most important one.
; Called several times a frame with the bracket's 60 Hz clock; effect time
; runs in PICO-8's 1/120 seconds.

CH_SFX  equ 0                   ; 0FFh = idle
CH_NOTE equ 1
CH_LEFT equ 2                   ; 1/120 s to the next note
CH_SPD  equ 4
CH_SONG equ 6                   ; 1 = belongs to the song
CH_ON   equ 7                   ; key down
CH_WORD equ 8                   ; the note sounding
CH_KIT  equ 10                  ; patch loaded, 0FFh none
CH_HZ   equ 12
CH_PREV equ 14
CH_B    equ 16

; sfx - AX = effect: the first free channel, else the one oldest in turn.
; sfx_far - the same from a note later in, for a blast at depth BP.
; Both keep every register.
sfx_far:
    push cx
    push ax
    mov ax,bp
    sub ax,[dist]
    mov cl,12                   ; 8 notes over 512 units
    shr ax,cl
    mov ch,al
    pop ax
    call sfx_at
    pop cx
    ret
sfx_hold:                       ; only if it is not already sounding
    push bx
    mov bx,chans
.look:
    cmp [bx+CH_SFX],al
    je .out
    add bx,CH_B
    cmp bx,chans+4*CH_B
    jb .look
    call sfx
.out:
    pop bx
    ret
sfx:
    push cx
    xor ch,ch
    call sfx_at
    pop cx
    ret
sfx_at:                         ; AL = effect, CH = first note
    push bx
    push dx
    cmp byte [snd_on],0
    je .out
    mov dl,4
    mov bx,chans
.free:
    cmp byte [bx+CH_SFX],0FFh
    je .take
    add bx,CH_B
    dec dl
    jnz .free
    mov bl,[snd_turn]
    inc bl
    and bl,3
    mov [snd_turn],bl
    push cx
    mov cl,4
    shl bl,cl
    pop cx
    xor bh,bh
    add bx,chans
.take:
    mov [bx+CH_SFX],al
    mov [bx+CH_NOTE],ch
    mov word [bx+CH_LEFT],0
    mov byte [bx+CH_SONG],0
    call sfx_speed
    mov byte [snd_fresh],1
.out:
    pop dx
    pop bx
    ret
; sfx_speed - BX = channel: its effect's speed. Keeps the rest.
sfx_speed:
    push ax
    push si
    call sfx_ptr
    mov al,[si]
    xor ah,ah
    or al,al
    jnz .some
    inc al
.some:
    mov [bx+CH_SPD],ax
    pop si
    pop ax
    ret
sfx_ptr:                        ; BX = channel: SI = its effect
    push ax
    push dx
    mov al,[bx+CH_SFX]
    mov ah,68
    mul ah
    add ax,sfx_data
    mov si,ax
    pop dx
    pop ax
    ret

; music - AL = first pattern, 0FFh = stop.
music:
    call sound_quiet
    mov [song],al
    cmp al,0FFh
    je .out
    cmp byte [snd_on],0
    je .out
    call pattern
.out:
    ret
pattern:
    mov al,[song]
    mov ah,5
    mul ah
    mov si,ax
    add si,music_data+1
    mov word [song_left],0
    mov bx,chans
.channel:
    lodsb
    mov byte [bx+CH_SFX],0FFh
    test al,40h
    jnz .next
    mov [bx+CH_SFX],al
    mov byte [bx+CH_NOTE],0
    mov word [bx+CH_LEFT],0
    mov byte [bx+CH_SONG],1
    call sfx_speed
    push si
    call sfx_ptr
    mov ax,[bx+CH_SPD]
    mov cl,5
    shl ax,cl
    cmp word [song_left],0
    je .length                  ; the first channel, or the first that ends
    cmp byte [si+2],0
    jne .looped
.length:
    mov [song_left],ax
.looped:
    pop si
.next:
    add bx,CH_B
    cmp bx,chans+4*CH_B
    jb .channel
    ret

sound_quiet:
    push ax
    push bx
    mov bx,chans
.channel:
    mov byte [bx+CH_SFX],0FFh
    mov byte [bx+CH_ON],0
    mov byte [bx+CH_KIT],0FFh
    mov word [bx+CH_WORD],0
    add bx,CH_B
    cmp bx,chans+4*CH_B
    jb .channel
    cmp byte [snd_fm],0
    je .tone
    mov al,3
    call OSAPI_SND_FM
    jmp .out
.tone:
    call tone_off
.out:
    pop bx
    pop ax
    ret
tone_off:
    cmp word [tone_hz],0
    je .out
    push cx
    push dx
    mov word [tone_hz],0
    xor ax,ax
    xor cx,cx
    mov dl,40h
    call OSAPI_SND_TONE
    pop dx
    pop cx
.out:
    ret

sound_open:
    mov byte [snd_fm],0
    call OSAPI_SND_CAPS
    test ax,SND_CAP_FM
    jz .out
    or bl,bl                    ; the user sends tones to the speaker
    jz .out
    mov byte [snd_fm],1
.out:
    jmp sound_quiet

; sound - catch up with the clock. Clobbers all but DS, ES.
sound:
    call clock
    mov bx,ax
    sub ax,[snd_last]
    or ax,ax
    jnz .time
    cmp byte [snd_fresh],0
    je .none
.time:
    mov [snd_last],bx
    mov byte [snd_fresh],0
    shl ax,1
    mov [snd_dt],ax
    mov byte [snd_ch],0
    mov bx,chans
.channel:
    call channel
    add bx,CH_B
    inc byte [snd_ch]
    cmp byte [snd_ch],4
    jb .channel
    cmp byte [snd_fm],0
    jne .song
    call speaker
.song:
    cmp byte [song],0FFh
    je .none
    mov ax,[snd_dt]
    sub [song_left],ax
    jg .none
    mov al,[song]               ; the next pattern, or back to the loop
    mov ah,5
    mul ah
    mov si,ax
    test byte [music_data+si],2
    jz .forward
.back:
    test byte [music_data+si],1
    jnz .set
    dec byte [song]
    sub si,5
    jns .back
    mov byte [song],0
    jmp .set
.forward:
    inc byte [song]
.set:
    mov ax,[song_left]
    push ax
    call pattern
    pop ax
    add [song_left],ax          ; keep the beat
    jg .none
    mov word [song_left],1
.none:
    ret

; channel - advance and voice the channel at BX. Keeps BX.
channel:
    cmp byte [bx+CH_SFX],0FFh
    jne .playing
    jmp key_off
.playing:
    call sfx_ptr
    mov ax,[snd_dt]
    sub [bx+CH_LEFT],ax
    jg .sounding
.note:
    mov al,[bx+CH_NOTE]         ; the next note, round the loop
    cmp al,32
    jae .end
    mov ah,[si+2]
    or ah,ah
    jz .straight
    cmp al,ah
    jb .straight
    mov al,[si+1]
.straight:
    mov [bx+CH_NOTE],al
    inc byte [bx+CH_NOTE]
    xor ah,ah
    shl ax,1
    mov di,ax
    add di,si
    mov dx,[di+4]
    mov ax,[bx+CH_WORD]
    and ax,63
    mov [bx+CH_PREV],ax
    mov ax,[bx+CH_SPD]
    add [bx+CH_LEFT],ax
    jg .strike
    mov [bx+CH_WORD],dx
    jmp .note
.end:
    mov byte [bx+CH_SFX],0FFh
    jmp key_off
.strike:
    mov [bx+CH_WORD],dx
    test dx,0E00h               ; volume 0 is a rest
    jz key_off
    ; Timbre, level and envelope make the patch.
    mov ax,dx
    mov cl,6
    shr ax,cl
    and al,63                   ; wave, volume
    mov cl,12
    mov di,dx
    shr di,cl
    cmp di,5                    ; fade out: a plucked envelope
    jne .kit
    or al,64
.kit:
    cmp al,[bx+CH_KIT]
    je .sounding
    mov [bx+CH_KIT],al
    cmp byte [snd_fm],0
    je .sounding
    call key_off
    call patch
.sounding:
    mov dx,[bx+CH_WORD]
    test dx,0E00h
    jnz .audible
    ret
.audible:
    call pitch                  ; AX = Hz now
    cmp ax,[bx+CH_HZ]
    jne .bend
    cmp byte [bx+CH_ON],0
    je .bend
    ret
.bend:
    mov [bx+CH_HZ],ax
    mov byte [bx+CH_ON],1
    cmp byte [snd_fm],0
    je .out
    push bx
    mov bx,ax
    mov cl,[snd_ch]
    xor al,al
    call OSAPI_SND_FM
    pop bx
.out:
    ret

key_off:
    cmp byte [bx+CH_ON],0
    je .out
    mov byte [bx+CH_ON],0
    cmp byte [snd_fm],0
    je .out
    push ax
    push cx
    mov al,1
    mov cl,[snd_ch]
    call OSAPI_SND_FM
    pop cx
    pop ax
.out:
    ret

; pitch - DX = the channel's note: AX = its frequency at this moment.
pitch:
    push si
    mov si,dx
    mov cl,12
    shr si,cl                   ; effect
    cmp si,6
    jb .single
    push bx                     ; arpeggio over its group of four notes
    mov ax,[bx+CH_SPD]
    mov cl,2                    ; 4/120 s fast, 8 slow, halved when quick
    cmp si,7
    jne .fast
    inc cl
.fast:
    cmp ax,8
    ja .rate
    dec cl
.rate:
    mov ax,[snd_last]
    shl ax,1
    shr ax,cl
    and al,3
    mov ah,[bx+CH_NOTE]
    dec ah
    and ah,28
    or al,ah
    xor ah,ah
    push ax
    call sfx_ptr
    pop ax
    shl ax,1
    mov di,ax
    add di,si
    mov dx,[di+4]
    pop bx
    mov si,7
.single:
    mov di,dx
    and di,63
    shl di,1
    mov ax,[pitch_hz+di]
    cmp si,1
    jne .drop
    mov di,[bx+CH_PREV]         ; slide in from the note before
    shl di,1
    mov cx,[pitch_hz+di]
    sub cx,ax
    push ax
    mov ax,cx
    imul word [bx+CH_LEFT]
    idiv word [bx+CH_SPD]
    pop cx
    add ax,cx
    jmp .limit
.drop:
    cmp si,3
    jne .vibrato
    mul word [bx+CH_LEFT]
    div word [bx+CH_SPD]
    jmp .limit
.vibrato:
    cmp si,2
    jne .limit
    test byte [snd_last],4
    jz .limit
    mov cx,ax
    mov di,cx
    mov cl,6
    shr di,cl
    add ax,di
.limit:
    cmp ax,19                   ; the card's floor
    jae .in
    mov ax,19
.in:
    pop si
    ret

; patch - load the instrument for [bx+CH_KIT] on the channel. Keeps BX, SI.
patch:
    push bx
    push si
    push es
    push ds
    pop es
    mov al,[bx+CH_KIT]
    mov dl,al
    and al,7
    mov ah,11
    mul ah
    mov si,ax
    add si,patches
    mov di,patch_buf
    mov cx,11
    cld
    rep movsb
    pop es
    mov bl,dl
    mov cl,3
    shr bl,cl
    and bx,7
    mov al,[levels+bx]
    add [patch_buf+6],al        ; the carrier sets the loudness
    test dl,64
    jz .held
    and byte [patch_buf+5],~20h & 255
    mov byte [patch_buf+7],0F5h
    mov byte [patch_buf+8],0F5h
.held:
    mov al,2
    mov cl,[snd_ch]
    mov si,patch_buf
    call OSAPI_SND_FM
    pop si
    pop bx
    ret
levels db 63,38,30,24,18,12,6,0
; PICO-8's eight waves as OPL2 pairs: modulator 20h 40h 60h 80h E0h, the
; carrier's five, feedback and connection.
patches:
    db 21h,26h,0F0h,0Fh,0, 21h,02h,0F0h,0Fh,0, 00h  ; triangle
    db 21h,1Eh,0F0h,0Fh,0, 21h,03h,0F0h,0Fh,0, 08h  ; tilted saw
    db 21h,17h,0F0h,0Fh,0, 21h,04h,0F0h,0Fh,0, 0Ch  ; saw
    db 22h,18h,0F0h,0Fh,0, 21h,04h,0F0h,0Fh,0, 04h  ; square
    db 23h,1Bh,0F0h,0Fh,0, 21h,04h,0F0h,0Fh,0, 06h  ; pulse
    db 21h,14h,0F0h,0Fh,0, 22h,05h,0F0h,0Fh,0, 01h  ; organ
    db 2Eh,00h,0F0h,0Fh,0, 27h,03h,0F0h,0Fh,0, 0Eh  ; noise
    db 0E1h,1Ah,0F0h,0Fh,0, 61h,03h,0F0h,0Fh,0, 08h ; phaser

; speaker - one voice: an effect before the song, the lead before the bass.
speaker:
    mov bx,chans
    mov cx,4
    xor si,si
.look:
    cmp byte [bx+CH_ON],0
    je .next
    mov ax,[bx+CH_WORD]
    and ax,1C0h
    cmp ax,6*64                 ; noise loses to any note
    je .noise
    cmp byte [bx+CH_SONG],0
    je .found
    or si,si
    jnz .next
    mov si,bx
    jmp .next
.noise:
    cmp byte [bx+CH_SONG],0
    jne .next
.found:
    mov si,bx
.next:
    add bx,CH_B
    loop .look
    or si,si
    jnz .play
    jmp tone_off
.play:
    mov ax,[si+CH_WORD]
    and ax,1C0h
    cmp ax,6*64
    mov ax,[si+CH_HZ]
    jne .tone
    call rnd                    ; a rattle for noise
    and ax,1023
    add ax,[si+CH_HZ]
.tone:
    cmp ax,[tone_hz]
    je .out
    mov [tone_hz],ax
    xor cx,cx
    mov dl,40h
    call OSAPI_SND_TONE
.out:
    ret
