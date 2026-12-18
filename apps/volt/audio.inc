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
audio_mute_fx:
    mov word [audio_signal],0
    mov word [audio_noise],0
    mov word [audio_motor],0
    mov cx,0805h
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
    mov cx,0500h
    call audio_quiet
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
    cmp cl,1
    jne .bass
    add al,12
.bass:
    cmp cl,1
    jb .pitch
    cmp cl,2
    ja .pitch
    add al,dl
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
    inc byte [audio_cell]
    cmp byte [audio_cell],16
    jb .read
    mov byte [audio_cell],0
    mov ax,si
    sub ax,[audio_first]
    cmp ax,24*6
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
    jz .jump
    mov word [audio_signal],cue_fire
.jump:
    test al,FX_JUMP
    jz .lap
    mov word [audio_signal],cue_jump
.lap:
    test al,FX_LAP
    jz .contact
    mov word [audio_signal],cue_lap
.contact:
    mov bx,cue_blast
    test al,FX_HIT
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
    add ax,46
    xor bx,bx
    mov bl,[model]
    add ax,bx
    add ax,bx
    cmp byte [altitude],0
    je .drive
    add ax,32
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
    mov cx,0500h
    call audio_quiet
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

cue_go     dw 523,659,784,1047,1,0
cue_fire   dw 1520,880,510,295,134,0
cue_jump   dw 330,415,523,659,831,988,1,0
cue_lap    dw 784,1,988,1,1175,1,1568,1,0
cue_win    dw 523,1,659,1,784,1,1047,1,784,1047,1319,1,1568,1,1,1047,1,1,0
cue_finish dw 659,1,784,1,659,1,523,1,392,1,1,0
cue_blast  dw 245,93,157,69,113,55,72,41,32,0
cue_crash  dw 159,84,196,69,51,0
cue_bump   dw 126,76,49,0
cue_land   dw 84,51,38,0
cue_splash dw 183,492,731,617,834,428,263,0
cue_spray  dw 608,381,0
cue_gravel dw 103,166,0
cue_skid   dw 772,833,747,0
cue_brake  dw 968,914,829,670,0

; OPL modulator and carrier (20h,40h,60h,80h,E0h), then feedback.
lead_patches:
    db 21h,20h,0f4h,45h,0, 21h,0bh,0f3h,28h,0, 06h ; brass
    db 21h,15h,0f3h,36h,1, 21h,0eh,0f5h,28h,0, 08h ; drive
    db 62h,27h,0a5h,46h,0, 21h,09h,0c4h,28h,0, 02h ; pipes
    db 23h,1dh,0f6h,57h,0, 21h,0bh,0f4h,28h,0, 06h ; glass
    db 22h,1ah,0f7h,55h,0, 21h,0bh,0f4h,27h,0, 04h ; mallets
    db 21h,1bh,0b4h,35h,2, 61h,0ch,0d3h,28h,0, 04h ; reed
    db 23h,19h,0f6h,46h,1, 21h,0dh,0f5h,28h,0, 08h ; twang
band_patches:
    db 03h,21h,0f8h,67h,0, 01h,12h,0f6h,47h,0, 04h ; keys
    db 21h,1ch,0f6h,35h,0, 21h,08h,0f4h,18h,0, 04h ; bass
    db 02h,08h,0fah,89h,0, 01h,04h,0f8h,88h,0, 0ah ; kick
    db 0dh,02h,0f9h,89h,0, 03h,0fh,0f9h,89h,0, 0eh ; snare / hat
    db 22h,15h,0f0h,0ah,0, 21h,16h,0f0h,0ah,0, 0ah ; motor
    db 0bh,03h,0f6h,57h,0, 02h,0fh,0f6h,38h,0, 0eh ; road
    db 22h,17h,0f6h,58h,0, 21h,09h,0f3h,18h,0, 06h ; signals
%include "volt-score.inc"
