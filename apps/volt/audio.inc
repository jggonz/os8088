; §145.2. Run on the FSX task once per physics step. Never touch the
; card from an interrupt or while ES names a staging buffer.
; Like race_tick, keep BP, DS, ES. Local helpers document other inputs.
audio_music db 1
audio_effects db 1
audio_fm db 0
audio_song db 0
audio_tempo dw 0
audio_beat dw 0
audio_first dw 0
audio_bar dw 0
audio_cell db 0
audio_on times 8 db 0
audio_motor dw 0
audio_noise dw 0
audio_signal dw 0
audio_kit db 0
audio_turn db 0
audio_ground db 0
audio_tone db 0
audio_tail dw 0
audio_titles db 'FERRY POINT GT','AFTERHOURS V8 ','WASHOUT RALLY '

; Select from trusted tables. A renamed file or a subset of the optional
; disks must sound the same. Unknown titles keep the first VRC score.
audio_start:
    mov al,[course]
    cmp al,4
    jb .found
    push es
    push ds
    pop es
    mov si,audio_titles
.title:
    push si
    mov di,course_title
    mov cx,7
    cld
    repe cmpsw
    pop si
    je .match
    add si,14
    inc al
    cmp al,7
    jb .title
    mov al,4
.match:
    pop es
.found:
    mov [audio_song],al
    xor ah,ah
    mov bx,ax
    shl bx,1
    mov si,[score_songs+bx]
    lodsb
    mov [audio_tempo],ax
    mov [audio_first],si
    mov [audio_bar],si
    mov word [audio_beat],273
    mov byte [audio_cell],0
    mov byte [audio_ground],0
    mov byte [audio_turn],0
    cmp byte [audio_effects],0
    je audio_claim
    mov word [audio_signal],cue_go
audio_claim:
    call OSAPI_SND_CAPS
    test ax,SND_CAP_FM
    jz .done
    or bl,bl
    jz .done
    mov al,[audio_song]
    mov bl,11
    mul bl
    mov si,lead_patches
    add si,ax
    xor cx,cx
.patch:
    mov al,2
    call OSAPI_SND_FM
    jc .refused
    add si,11
    or cl,cl
    jnz .next
    mov si,band_patches
.next:
    inc cl
    cmp cl,8
    jb .patch
    mov byte [audio_kit],SCORE_SNARE
    inc byte [audio_fm]
.done:
    ret
.refused:
    mov al,3
    call OSAPI_SND_FM
    ret

; CL..CH-1 off. Channel 8 stays with the router.
audio_quiet:
    xor bx,bx
.loop:
    call audio_note
    inc cl
    cmp cl,ch
    jb .loop
    ret
; Race calls borrow the upper chord voice. Leave it alone when the
; group being silenced does not own it.
audio_mute_music:
    mov cx,0500h
    call audio_quiet
    cmp word [audio_signal],0
    jne .done
    mov cl,7
    jmp audio_note
.done:
    ret
audio_mute_fx:
    mov cx,0705h
    cmp word [audio_signal],0
    je .clear
    inc ch
.clear:
    mov word [audio_signal],0
    mov word [audio_noise],0
    mov word [audio_motor],0
    call audio_quiet
    cmp byte [audio_tone],0
    je .done
    mov byte [audio_tone],0
    xor ax,ax
    xor cx,cx
    mov dl,40h
    call OSAPI_SND_TONE
.done:
    ret
audio_close:
    call audio_mute_fx
    cmp byte [audio_fm],0
    je .done
    call audio_mute_music
    mov al,3
    call OSAPI_SND_FM
    mov byte [audio_fm],0
.done:
    ret

; CL channel, BX frequency or zero. Skip redundant offs but retrigger
; repeated notes. Preserve CX, DI and SI throughout the pattern reader.
audio_note:
    push di
    mov al,cl
    xor ah,ah
    mov di,ax
    cmp byte [audio_on+di],0
    je .new
    mov al,1
    call OSAPI_SND_FM
    mov byte [audio_on+di],0
.new:
    or bx,bx
    jz .done
    mov byte [audio_on+di],1
    xor al,al
    call OSAPI_SND_FM
.done:
    pop di
    ret

; One sixteenth each 273/BPM physics steps. Preserve fractional beats
; across the loop. The last lap pushes the tempo up eight BPM.
audio_score:
    cmp byte [audio_fm],0
    je .done
    cmp byte [audio_music],0
    je .done
    mov ax,[audio_beat]
    cmp ax,273
    jb .time
    sub ax,273
    mov [audio_beat],ax
    mov si,[audio_bar]
    lodsb
    mov dl,al                    ; bar's bass transposition
    mov dh,[audio_cell]
    xor cx,cx
.voice:
    lodsb
    mov bl,16
    mul bl
    mov bx,ax
    mov al,dh
    xor ah,ah
    add bx,ax
    mov al,[score_patterns+bx]
    cmp al,1
    je .next                     ; tie
    mov bx,0
    jb .send                     ; rest
    cmp cl,4
    je .kit
    cmp cl,7
    jne .lower
    add al,12                    ; upper chords, an octave above bass
    jmp .transpose
.lower:
    cmp al,32                    ; lower codes are relative to the chord
    jae .pitch
.transpose:
    add al,dl
    jmp .pitch
.kit:
    ; The snare and closed hi-hat share one percussion channel. Only
    ; replace the instrument on a transition between the two.
    cmp al,[audio_kit]
    je .pitch
    mov [audio_kit],al
    push ax
    push si
    mov si,snare_patch
    cmp al,SCORE_HAT
    jne .patch
    mov si,hat_patch
.patch:
    mov al,2
    call OSAPI_SND_FM
    pop si
    pop ax
.pitch:
    xor ah,ah
    shl ax,1
    mov bx,ax
    mov bx,[score_hz+bx]
.send:
    call audio_note
.next:
    inc cl
    cmp cl,5
    jb .voice
    cmp cl,8
    je .advance
    mov cl,7
    cmp word [audio_signal],0
    je .voice
    inc si                       ; skip the borrowed voice, keep bar sync
.advance:
    inc byte [audio_cell]
    cmp byte [audio_cell],16
    jb .read
    mov byte [audio_cell],0
    mov ax,si
    sub ax,[audio_first]
    cmp ax,24*7
    jb .bar
    mov si,[audio_first]
.bar:
    mov [audio_bar],si
.read:
    mov ax,[audio_beat]
.time:
    add ax,[audio_tempo]
    cmp byte [lap],3
    jb .save
    add ax,8
.save:
    mov [audio_beat],ax
.done:
    ret

; Both effect lanes use terminated Hz contours. Signals outrank motor
; and noise on a one-voice machine. Zero releases, 1 holds for a tick.
; DI points to a cursor, returns BX = Hz, ZF set for silence.
audio_sample:
    xor bx,bx
    mov si,[di]
    or si,si
    jz .done
    lodsw
    mov bx,ax
    or ax,ax
    jnz .store
    xor si,si
.store:
    mov [di],si
.done:
    ret

audio_tick:
    call audio_score
    mov al,[sfx]
    cmp byte [audio_effects],0
    jne .events
    ret
.events:
    ; A rocket may strike in the very step that fired it.
    test al,FX_FIRE
    jz .lap
    mov word [audio_signal],cue_fire
.lap:
    test al,FX_LAP
    jz .contact
    mov word [audio_signal],cue_lap
.contact:
    mov bx,cue_blast
    test al,FX_HIT
    jnz .noise
    mov bx,cue_exhaust
    test al,FX_FIRE
    jnz .noise
    mov bx,cue_crash
    test al,FX_WALL
    jnz .noise
    mov bx,cue_bump
    test al,FX_BUMP
    jnz .noise
    mov bx,cue_land
    test al,FX_LAND
    jnz .noise
    mov bx,cue_wind
    test al,FX_JUMP
    jnz .noise
    cmp word [audio_noise],0
    jne .motor
    cmp byte [altitude],0
    jne .motor
    cmp byte [vr_speed],0
    je .motor
    mov al,[vr_surface]
    xchg al,[audio_ground]
    cmp byte [vr_surface],113
    jb .skid
    cmp byte [vr_surface],120
    jae .dry
    mov bx,cue_splash
    cmp al,113
    jb .noise
    cmp al,120
    jae .noise
    mov bx,cue_spray
    jmp .rumble
.dry:
    cmp byte [vr_surface],128
    jb .motor
    mov bx,cue_gravel
.rumble:
    test byte [vr_clock],3
    jnz .motor
    jmp .noise
.skid:
    cmp byte [vr_speed],45
    jb .motor
    mov bx,cue_brake
    test byte [controls],2
    jnz .noise
    mov bx,cue_skid
    mov al,[heading]
    cmp al,[audio_turn]
    je .motor
.noise:
    mov [audio_noise],bx
.motor:
    mov al,[heading]
    mov [audio_turn],al
    ; Drop the fundamental at each upshift. Free revs over jumps.
    xor ax,ax
    mov al,[vr_speed]
    mov bx,ax
    and bl,31
    add ax,bx
    add ax,bx
    add ax,36
    xor bx,bx
    mov bl,[model]
    add ax,bx
    add ax,bx
    cmp byte [altitude],0
    je .drive
    ; Unload the wheels. Let the pitch follow the arc of the jump.
    xor bx,bx
    mov bl,[altitude]
    shl bx,1
    add ax,bx
    add ax,12
.drive:
    mov bx,ax
    cmp byte [audio_fm],0
    je .speaker
    cmp bx,[audio_motor]
    je audio_layers
    mov [audio_motor],bx
    mov cl,5
    mov byte [audio_on+5],1
    xor al,al                    ; glide without key-off
    call OSAPI_SND_FM
    jmp audio_layers
.speaker:
    ; Short leases. Leave the speaker quiet at rest.
    shl bx,1
    cmp byte [vr_speed],0
    jne .moving
    xor bx,bx
.moving:
    mov [audio_motor],bx
audio_layers:
    mov di,audio_noise
    call audio_sample
    cmp byte [audio_fm],0
    je .mono
    mov cl,6
    call audio_note
    cmp word [audio_signal],0
    je audio_click.done
    mov di,audio_signal
    call audio_sample
    cmp bx,1
    je audio_click.done
    mov cl,7
    jmp audio_note
.mono:
    mov dx,bx
    mov di,audio_signal
    call audio_sample
    jnz .play
    mov bx,dx
    or bx,bx
    jnz .play
    test byte [vr_clock],1
    jnz audio_click.done
    mov bx,[audio_motor]
.play:
    cmp bx,1
    jbe audio_click.done
    mov ax,bx
audio_click:
    cmp byte [audio_effects],0
    je .done
    mov cx,2
    mov dl,40h
    call OSAPI_SND_TONE
    jc .done
    mov byte [audio_tone],1
.done:
    ret

audio_finish:
    call audio_mute_fx
    call audio_mute_music
    cmp byte [audio_effects],0
    je audio_close
    mov ax,cue_win
    cmp byte [place],1
    je .start
    mov ax,cue_finish
.start:
    mov [audio_signal],ax
    call OSAPI_GET_TICKS
    mov [audio_tail],ax
    jmp audio_layers

; The result screen has no simulation. Advance the finite stinger on
; guest ticks and give up the channels even if the player walks away.
audio_result:
    cmp word [audio_signal],0
    je .done
    call OSAPI_GET_TICKS
    cmp ax,[audio_tail]
    je .done
    mov [audio_tail],ax
    call audio_layers
    cmp word [audio_signal],0
    je audio_close
.done:
    ret

cue_go      dw 110,1,165,0
cue_fire    dw 310,175,90,52,0
cue_lap     dw 294,1,440,1,1,0
cue_win     dw 196,1,247,294,1,392,1,1,294,392,494,1,587,1,1,1,0
cue_finish  dw 294,1,247,1,196,1,1,0
cue_blast   dw 160,75,43,93,48,35,51,42,29,25,0
cue_exhaust dw 624,312,149,76,0
cue_crash   dw 116,61,87,54,37,0
cue_bump    dw 96,59,0
cue_land    dw 71,42,31,0
cue_wind    dw 174,263,356,388,0
cue_splash  dw 127,317,510,392,243,168,0
cue_spray   dw 368,199,0
cue_gravel  dw 81,153,0
cue_skid    dw 454,485,398,0
cue_brake   dw 617,554,411,324,0

; OPL modulator and carrier (20h,40h,60h,80h,E0h), then feedback.
lead_patches:
    db 0x61,0x14,0xf3,0x19,0x01,0x61,0x0c,0xd3,0x19,0x00,0x08 ; Pier
    db 0x62,0x12,0xf4,0x29,0x01,0x61,0x0b,0xe2,0x19,0x00,0x06 ; Fault
    db 0x61,0x18,0xd3,0x29,0x00,0x61,0x0a,0xc3,0x18,0x01,0x08 ; Pines
    db 0x63,0x19,0xf3,0x28,0x00,0x61,0x0b,0xe2,0x29,0x00,0x08 ; Night
    db 0x62,0x16,0xe4,0x28,0x01,0x61,0x0b,0xd3,0x18,0x00,0x08 ; Slipstream
    db 0x61,0x10,0xd3,0x28,0x00,0x61,0x0c,0xe2,0x19,0x01,0x08 ; Freight
    db 0x61,0x11,0xf3,0x19,0x01,0x61,0x0d,0xf3,0x29,0x00,0x0a ; Storm
band_patches:
    db 0x23,0x0a,0xf4,0x39,0x00,0x22,0x0c,0xf3,0x27,0x00,0x0c ; guitar
    db 0x21,0x0f,0xf6,0x49,0x00,0x21,0x09,0xf4,0x17,0x00,0x08 ; bass
    db 0x02,0x04,0xfa,0x8c,0x00,0x01,0x07,0xf7,0x9b,0x00,0x08 ; kick
snare_patch:
    db 0x0c,0x00,0xf5,0x87,0x00,0x01,0x0a,0xf5,0x87,0x00,0x0e ; snare
    db 0x21,0x09,0xf2,0x19,0x00,0x21,0x1d,0xf0,0x0a,0x00,0x0c ; motor
    db 0x0d,0x04,0xf5,0x47,0x00,0x02,0x14,0xf5,0x38,0x00,0x0e ; road
    db 0x21,0x0e,0xf6,0x79,0x01,0x22,0x0b,0xf6,0x6a,0x00,0x0b ; keys / signals
hat_patch:
    db 0x0e,0x00,0xfa,0x8a,0x00,0x08,0x18,0xf9,0x8a,0x00,0x0e ; hat
%include "volt-score.inc"
