; §145.2. FSX ticks drive menus, physics steps drive effects. Never touch the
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
audio_road dw 0,0               ; cursor and patch on channel 6
audio_signal dw 0,0             ; cursor and patch on channel 7
audio_load db 0
audio_speed db 0
audio_kit db 0
audio_turn db 0
audio_ground db 0
audio_tone db 0
audio_titles db 'FERRY POINT GT','AFTERHOURS V8 ','WASHOUT RALLY '

; Select from trusted tables. A renamed file or a subset of the optional
; disks must sound the same. Unknown titles keep the first VRC score.
audio_select:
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
    ret

; Drop the previous set before reusing channels 4 and 5. A race never has
; the score patches loaded, even when the player toggles M mid-lap.
audio_switch:
    call audio_close
audio_claim:
    cmp byte [pcm_files],0
    je audio_fm_claim
    cmp byte [audio_music],0
    je audio_fm_claim
    call pcm_open
    jnc audio_fm_claim.done
audio_fm_claim:
    call OSAPI_SND_CAPS
    test ax,SND_CAP_FM
    jz .done
    or bl,bl
    jz .done
    cmp byte [phase],1
    je .race
    cmp byte [audio_music],0
    je .done
    mov al,[audio_song]
    mov bl,11
    mul bl
    mov si,lead_patches
    add si,ax
    mov byte [audio_kit],SCORE_TOM
    mov cx,0600h
    jmp .patch
.race:
    cmp byte [audio_effects],0
    je .done
    mov al,[model]
    mov bl,11
    mul bl
    mov si,motor_patches
    add si,ax
    mov word [audio_road+2],rubber_patch
    mov word [audio_signal+2],launch_patch
    mov cx,0804h
.patch:
    mov al,2
    call OSAPI_SND_FM
    jc .refused
    add si,11
    cmp cx,0804h
    jne .band
    mov si,exhaust_patch
    jmp .next
.band:
    or cl,cl
    jnz .next
    mov si,band_patches
.next:
    inc cl
    cmp cl,ch
    jb .patch
    mov byte [audio_fm],1
    cmp byte [phase],1
    je engine_open
.done:
    ret
.refused:
    mov al,3
    call OSAPI_SND_FM
    ret

audio_close:
    call pcm_close
    mov word [audio_signal],0
    mov word [audio_road],0
    mov byte [audio_load],0
    mov byte [audio_speed],0
    mov al,[heading]
    mov [audio_turn],al
    mov word [audio_motor],0
    cmp byte [audio_fm],0
    je audio_stop_tone
    mov al,3                     ; key off and free this instance's voices
    call OSAPI_SND_FM
    mov byte [audio_fm],0
    mov bx,8
.clear:
    dec bx
    mov byte [audio_on+bx],0
    jnz .clear
audio_stop_tone:
    cmp byte [audio_tone],0
    je .done
    mov byte [audio_tone],0
    xor ax,ax
    xor cx,cx
    mov dl,40h
    call OSAPI_SND_TONE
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

; One sixteenth each 273/BPM screen ticks. No clock catch-up after
; racing. The next screen picks up at the saved fractional beat.
audio_score:
    cmp word [pcm_ring],0
    jne pcm_tick
    cmp byte [audio_fm],0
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
    cmp cl,5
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
    ; The tom and rim tap share a pitched percussion channel. Only
    ; replace the instrument on a transition between the two.
    cmp al,[audio_kit]
    je .pitch
    mov [audio_kit],al
    push ax
    push si
    mov si,tom_patch
    cmp al,SCORE_RIM
    jne .patch
    mov si,rim_patch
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
    cmp cl,6
    jb .voice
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
    mov [audio_beat],ax
.done:
    ret

; BX points at a patch address followed by a pitch contour. DI points
; at the channel's cursor and last patch. A patch costs eleven OPL writes,
; so a second bump or another patch of gravel reuses the instrument.
audio_trigger:
    mov si,[bx]
    add bx,2
    mov [di],bx
    cmp byte [audio_fm],0
    je .done
    xor bx,bx
    call audio_note
    cmp si,[di+2]
    je .done
    mov [di+2],si
    mov al,2
    call OSAPI_SND_FM
.done:
    ret

; Bend the current note without a new attack. A negative pitch strikes
; again (e.g. the suspension rebounding). Zero ends the contour.
; Return the frequency in BX even on a one-voice machine. Preserve DX.
audio_sample:
    xor bx,bx
    mov si,[di]
    or si,si
    jz audio_trigger.done
    lodsw
    mov bx,ax
    or ax,ax
    jnz .store
    xor si,si
.store:
    mov [di],si
    or bx,bx
    jns audio_glide
    neg bx
    cmp byte [audio_fm],0
    je audio_trigger.done
    jmp audio_note

audio_glide:
    cmp byte [audio_fm],0
    je .done
    or bx,bx
    jz .off
    xor ch,ch
    mov di,cx
    mov byte [audio_on+di],1
    xor al,al
    call OSAPI_SND_FM
.done:
    ret
.off:
    jmp audio_note

audio_tick:
    cmp byte [audio_effects],0
    jne .events
    ret
.events:
    ; A rocket may strike in the very step that fired it.
    mov bx,cue_fire
    test byte [sfx],FX_FIRE
    jnz .signal
    mov bx,cue_lap
    test byte [sfx],FX_LAP
    jz .contact
.signal:
    mov di,audio_signal
    mov cl,7
    call audio_trigger
.contact:
    ; Two turns within four steps break traction. A single correction
    ; still loads the engine. Let it wind back up as the car straightens.
    xor dx,dx
    cmp byte [audio_load],0
    je .turn
    dec byte [audio_load]
.turn:
    mov al,[heading]
    xchg al,[audio_turn]
    cmp al,[heading]
    je .events_ready
    cmp byte [altitude],0
    jne .events_ready
    mov dl,[audio_load]
    mov byte [audio_load],8
.events_ready:
    mov al,[sfx]
    mov bx,cue_blast
    test al,FX_HIT
    jnz .road
    mov bx,cue_crash
    test al,FX_WALL
    jnz .road
    test al,FX_BUMP
    jz .landing
    ; Physics has already slowed the car. Use its approach speed.
    mov bx,cue_bump
    cmp byte [audio_speed],48
    jb .road
    mov bx,cue_shunt
    jmp .road
.landing:
    mov bx,cue_land
    test al,FX_LAND
    jnz .road
    mov bx,cue_exhaust
    test al,FX_FIRE
    jnz .road
    mov bx,cue_wind
    test al,FX_JUMP
    jnz .road
    cmp word [audio_road],0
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
    jb .road
    cmp al,120
    jae .road
    mov bx,cue_spray
    jmp .road
.dry:
    cmp byte [vr_surface],128
    jb .motor
    mov bx,cue_gravel
    jmp .road
.skid:
    mov bx,cue_skid
    cmp byte [vr_slip],0
    jne .road
    cmp byte [vr_speed],48
    jb .motor
    mov bx,cue_brake
    test byte [controls],2
    jnz .road
    cmp dl,4
    jb .motor
    mov bx,cue_skid
.road:
    mov di,audio_road
    mov cl,6
    call audio_trigger
.motor:
    xor ax,ax
    mov al,[vr_speed]
    mov [audio_speed],al
    or al,al
    jnz .rev
    mov [audio_motor],ax
    cmp word [pcm_ring],0
    jne .sampled
    xor bx,bx
    mov cl,4
    call audio_glide
    jmp .exhaust
.rev:
    ; Each gear spans 32 speed units. The crank slows on an upshift
    ; and spins freely when the tyres leave the ground.
    mov bx,ax
    and bl,31
    shr ax,1
    add ax,bx
    add ax,bx
    xor bx,bx
    mov bl,[model]
    add al,[motor_base+bx]
    test byte [controls],1 | 32
    jnz .power
    sub ax,9
.power:
    cmp byte [altitude],0
    je .wheels
    xor bx,bx
    mov bl,[altitude]
    shl bx,1
    add ax,bx
    add ax,12
    jmp .drive
.wheels:
    cmp byte [vr_speed],48
    jb .drive
    mov bl,[audio_load]
    shl bl,1
    sub al,bl
    ; Uneven rev cuts only at the limit, never during a normal pull.
    mov bl,[vr_speed]
    cmp bl,[vr_max]
    jne .drive
    mov bl,[vr_clock]
    and bl,15
    sub al,[limiter+bx]
.drive:
    ; Ease halfway to the target each step. A gear change no longer
    ; jumps an octave in one tick. Never start below the FM floor.
    cmp word [audio_motor],0
    je .first
    add ax,[audio_motor]
    inc ax
    shr ax,1
.first:
    cmp word [pcm_ring],0
    je .fm
    mov [audio_motor],ax
.sampled:
    call engine_tick
    jmp audio_layers
.fm:
    cmp ax,[audio_motor]
    je .check_throttle
    mov [audio_motor],ax
    mov bx,ax
    mov cl,4
    call audio_glide
.check_throttle:
    cmp byte [audio_fm],0
    je audio_layers
    ; Cut the second voice under engine braking. The exhaust runs a
    ; few Hz below the crank to give the firing pulses a slow beat.
    xor bx,bx
    test byte [controls],2
    jnz .exhaust
    test byte [controls],1 | 32
    jz .exhaust
    mov bx,[audio_motor]
    mov al,[vr_clock]
    and al,3
    add al,4
    sub bl,al
.exhaust:
    mov cl,5
    call audio_glide
audio_layers:
    mov di,audio_road
    mov cl,6
    call audio_sample
    mov dx,bx
    mov di,audio_signal
    mov cl,7
    call audio_sample
    cmp byte [audio_fm],0
    jne audio_click.done
    or bx,bx
    jnz .play
    mov bx,dx
    or bx,bx
    jnz .play
    test byte [vr_clock],1
    jnz audio_click.done
    mov bx,[audio_motor]
    shl bx,1
    jz audio_click.done
.play:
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

cue_fire    dw launch_patch,176,86,51,39,36,0
cue_lap     dw lap_patch,494,494,-740,740,0
cue_blast   dw blast_patch,104,68,44,40,36,31,32,28,27,25,0
cue_exhaust dw air_patch,166,135,112,89,0
cue_crash   dw crash_patch,98,51,53,-64,36,-44,32,0
cue_shunt   dw crash_patch,117,72,48,35,0
cue_bump    dw thud_patch,92,48,33,0
cue_land    dw landing_patch,87,52,34,-46,30,0
cue_wind    dw air_patch,78,92,103,107,98,0
cue_splash  dw splash_patch,90,93,85,102,99,92,91,89,0
cue_spray   dw air_patch,114,143,126,115,0
cue_gravel  dw gravel_patch,79,-103,-66,-116,0
cue_skid    dw rubber_patch,772,806,871,901,886,844,778,0
cue_brake   dw rubber_patch,1021,1070,1090,1041,983,940,798,0

; OPL modulator and carrier (20h,40h,60h,80h,E0h), then feedback.
; Keep both drum attacks pitched. The former maximum-feedback
; patches turned the backbeat and even passing road cues into hiss.
lead_patches:
    db 0x61,0x19,0xf3,0x27,0x00,0x61,0x0e,0xc2,0x17,0x00,0x06 ; Pier
    db 0x62,0x16,0xf4,0x28,0x00,0x61,0x0f,0xd3,0x17,0x00,0x06 ; Fault
    db 0x61,0x1b,0xd3,0x29,0x00,0x61,0x0b,0xb3,0x17,0x00,0x04 ; Pines
    db 0x23,0x1e,0xf4,0x38,0x00,0x61,0x0e,0xc2,0x17,0x00,0x04 ; Night
    db 0x62,0x19,0xe4,0x28,0x00,0x61,0x0d,0xc3,0x17,0x00,0x04 ; Slipstream
    db 0x61,0x16,0xd3,0x28,0x00,0x61,0x0c,0xd2,0x17,0x00,0x06 ; Freight
    db 0x61,0x15,0xf3,0x19,0x01,0x61,0x0e,0xd3,0x27,0x00,0x06 ; Storm
band_patches:
    db 0x21,0x10,0xf2,0x18,0x00,0x22,0x0b,0xf3,0x17,0x00,0x0a ; guitar
    db 0x21,0x11,0xf6,0x49,0x00,0x21,0x09,0xf4,0x16,0x00,0x06 ; bass
    db 0x02,0x0d,0xfb,0x8c,0x00,0x01,0x05,0xf7,0x8b,0x00,0x04 ; kick
tom_patch:
    db 0x03,0x0b,0xfa,0x99,0x00,0x01,0x09,0xf6,0x87,0x00,0x06 ; tom
    db 0x21,0x10,0xe3,0x26,0x00,0x62,0x10,0xc3,0x16,0x00,0x07 ; synth chords
rim_patch:
    db 0x04,0x13,0xfa,0x8a,0x00,0x02,0x1a,0xfa,0x89,0x00,0x06 ; rim tap
; Same order as garage_names. The exhaust beats below the crank.
limiter db 0,1,0,5,7,3,1,0,2,0,1,0,4,6,2,1
motor_base db 34,29,31,30,32,38,33,28
motor_patches:
    db 0x21,0x05,0xf2,0x19,0x00,0x22,0x1a,0xf1,0x1b,0x00,0x0a ; Fiero
    db 0x21,0x06,0xf0,0x09,0x00,0x21,0x1a,0xf0,0x0b,0x00,0x0a ; Trans Am
    db 0x21,0x04,0xf2,0x19,0x00,0x22,0x1a,0xf1,0x1b,0x00,0x0a ; Firebird
    db 0x21,0x06,0xf1,0x19,0x00,0x23,0x1a,0xf0,0x0b,0x00,0x0a ; Mustang
    db 0x21,0x07,0xf1,0x19,0x00,0x22,0x19,0xf0,0x0b,0x00,0x0a ; Camaro
    db 0x21,0x08,0xf2,0x19,0x00,0x23,0x1a,0xf0,0x0b,0x00,0x0a ; BMW
    db 0x21,0x05,0xf2,0x19,0x00,0x21,0x19,0xf1,0x1b,0x00,0x0a ; Jeep
    db 0x21,0x04,0xf1,0x19,0x00,0x21,0x1a,0xf0,0x0b,0x00,0x0a ; G-Class
; The next three patches are consecutive for audio_claim.
exhaust_patch:
    db 0x20,0x07,0xc1,0x19,0x00,0x21,0x18,0xe1,0x1a,0x00,0x0a
rubber_patch:
    db 0x21,0x11,0xc0,0x0b,0x00,0x21,0x19,0x94,0x59,0x00,0x0e
launch_patch:
    db 0x04,0x08,0xf4,0x6a,0x00,0x01,0x0e,0xf5,0x6a,0x00,0x0c
landing_patch:
    db 0x03,0x06,0xfa,0x8b,0x00,0x01,0x0d,0xf5,0x7a,0x00,0x0a
thud_patch:
    db 0x07,0x02,0xfa,0x8a,0x00,0x01,0x0a,0xf6,0x69,0x00,0x0a
crash_patch:
    db 0x0e,0x03,0xf6,0x7a,0x00,0x01,0x0c,0xf5,0x6a,0x00,0x0c
blast_patch:
    db 0x04,0x08,0xf5,0x7a,0x00,0x01,0x08,0xf3,0x6a,0x00,0x0c
air_patch:
    db 0x03,0x05,0xd2,0x6b,0x00,0x02,0x1b,0xc5,0x5b,0x00,0x0c
splash_patch:
    db 0x05,0x0b,0x91,0x3a,0x00,0x02,0x19,0xb5,0x69,0x00,0x0e
gravel_patch:
    db 0x07,0x03,0xfa,0x8b,0x00,0x01,0x15,0xf9,0x9c,0x00,0x0c
lap_patch:
    db 0x02,0x14,0xf7,0x69,0x00,0x01,0x14,0xf5,0x38,0x00,0x06
%include "volt-score.inc"
