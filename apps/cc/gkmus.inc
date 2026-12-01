; gkmus.inc - the game kit's music and effects player (SPEC.md 133.8).
; Original. C-callable (near cdecl, SPEC.md 73.3): arguments on the stack,
; AX out, BP/DS/DF kept, ES saved by every entry that loads it - a thunk the
; caller reaches next may still want ES = KERNEL_SEG.
;
; The banks are art records compiled by tools/os88gkmus.py and found through
; the band core's art lookup, bx_art_at (apps/breadxt/draw.inc), so this file
; NEEDS THE CORE included before it. A bank is resolved afresh on every use,
; never cached as a segment: the art part is a heap claim and may move.
; Offsets kept between ticks are from the part's segment base, which a move
; does not change.
;
; Routing, asked of OSAPI_SND_CAPS at every gkm_play: three FM voices on
; channels claimed by patch-load (OSAPI_SND_FM verb 2) from 0..7 - channel 8
; is the tone tier's - when a sound driver has FM AND the user's tone route
; is the driver (BL = 1); else the melody voice alone through OSAPI_SND_TONE
; at priority 20h, below every effect. Effects always go through the tone
; tier at 40h (channel 8 on FM, the speaker otherwise), so an effect takes
; the speaker over the melody and the melody comes back at its next note. A
; DUCK effect keys the FM voices off and holds them silent until it ends.
; The channels are released (verb 3) at gkm_stop, at a song's end, at
; gkm_done and the moment a note-on is refused (the driver went away, or the
; channel was revoked): music then stays off until the next gkm_play, so a
; lost claim never retries 18 times a second (Gorillas' rule, grbgm.inc).
;
; gkm_tick is the 18.2 Hz clock: it never draws and never waits. It advances
; by the OS ticks that really passed since the last call (OSAPI_GET_TICKS),
; at most GKM_CATCHUP of them, so a slow repaint skips the tune forward in
; time rather than stretching it, and only the last note of a skipped stretch
; is sounded.
;
; %define GKM_V2 (before the include) assembles the SECOND player instead
; (SPEC.md 133.8.6): GKM_NV voices (default 3) with a route mask each, v2
; banks only, four routes with fallbacks, pause and re-route in place, a
; level meter, and hardware MIDI through SOUND.DRV's MPU-401 verbs owned by a
; pinned claim. Without it every byte below is v1's, and Byteopoly, Boratype
; and tests/gkmusdemo are compared byte for byte before and after a change.
section .text

%ifdef GKM_V2
 %ifndef GKM_NV
  %define GKM_NV 3
 %endif
 %if GKM_NV < 1 || GKM_NV > 8
  %error "gkmus: GKM_NV is 1..8"
 %endif
%endif

GKM_V_PTR   equ 0       ; next event, segment offset; 0 = this voice is done
GKM_V_REM   equ 2       ; ticks left on the sounding event (signed)
GKM_V_LOOP  equ 4       ; where END goes when the song loops
GKM_V_RET   equ 6       ; the event after a pattern call
GKM_V_PST   equ 8       ; the pattern's first event
GKM_V_CNT   equ 10      ; the pattern's repeats left
GKM_V_DUR   equ 11      ; the duration a short note repeats
%ifdef GKM_V2
GKM_V_VEL   equ 12      ; the MIDI velocity (7B v)
GKM_V_CH    equ 13      ; the FM channel
GKM_V_PEND  equ 14      ; scratch: the note this tick sounds, FFh none
GKM_V_OUT   equ 15      ; nonzero: this voice sounds on the route now
GKM_V_MNOTE equ 16      ; the MIDI note it holds, 0 none
GKM_V_MCH   equ 17      ; its MIDI channel, 0..15
GKM_VSZ     equ 18
GKM_OP_VEL  equ 7Bh
GKM_SREC    equ GKM_NV*6+2  ; a v2 song record: nv x 6, then midi_off:w
GKM_PIN_P   equ 32          ; the MIDI batch claim, paragraphs (512 bytes)
GKM_MMAX    equ 496         ; a batch never passes this many bytes
GKM_RT_MIDI equ 3
GKM_R_FM    equ 1           ; gk.h's GKM_R_*: the package's choice
GKM_R_SPK   equ 2
GKM_R_OFF   equ 4
GKM_R_MT32  equ 8
GKM_SNDV_IDENT   equ 0      ; SOUND.DRV's package verbs (drivers/sound/
GKM_SNDV_MIDINFO equ 2      ; sndpkg.inc, which a package may include
GKM_SNDV_MIDOPEN equ 3      ; itself, so they are restated here under this
GKM_SNDV_MIDW    equ 4      ; file's prefix; tests/unit/t_xmmus.py holds the
GKM_SNDV_MIDCLOSE equ 5     ; two copies equal)
GKM_SND_SIG equ 'SD'
%else
GKM_V_CH    equ 12      ; the FM channel
GKM_V_PEND  equ 13      ; scratch: the note this tick sounds, FFh none
GKM_VSZ     equ 14
%endif
GKM_OP_RET  equ 7Dh
GKM_OP_CALL equ 7Eh
GKM_CATCHUP equ 8
GKM_PRIO_MUS equ 20h
GKM_PRIO_FX  equ 40h
GKM_RT_FM   equ 1       ; gk.h's GKM_FM / GKM_SPK
GKM_RT_SPK  equ 2

; int gkm_init(int music_id, int sfx_id) - the bank IDs; music and effects
; on. Answers the route a song would take now: 1 FM, 2 speaker, 0 none.
_gkm_init:
    mov bx,sp
    mov ax,[ss:bx+2]
    mov [gkm_mid],ax
    mov ax,[ss:bx+4]
    mov [gkm_sid],ax
    mov byte [gkm_on],3
%ifdef GKM_V2
    jmp _gkm_route_now

; int gkm_route(int choice) - the package's CHOICE (GKM_R_*, GKM_R_MT32 ORed
; into GKM_R_MIDI). A song playing is moved to it in place: released, then
; acquired again from the same tick. Answers gkm_route_now().
_gkm_route:
    mov bx,sp
    mov al,[ss:bx+2]
    mov [gkm_ovr],al
    cmp byte [gkm_pz],0
    jne _gkm_route_now
    cmp word [gkm_cur],0
    je _gkm_route_now
    push es
    call gkm_rel
    call gkm_reacq
    pop es
; int gkm_route_now(void) - the route sounding: the song's while one plays,
; else the one the choice resolves to now (nothing is claimed to answer).
_gkm_route_now:
    cmp byte [gkm_pz],0
    jne .ask
    cmp word [gkm_cur],0
    je .ask
    xor ax,ax
    mov al,[gkm_rt]
    ret
.ask:
    jmp gkm_resolve

; int gkm_avail(void) - bit 0 FM, bit 1 a tone, bit 2 an MPU-401 answered,
; bit 3 tones go to the card. Claims nothing, probes no port.
_gkm_avail:
    call OSAPI_SND_CAPS
    and al,SND_CAP_TONE|SND_CAP_FM
    mov cl,al
    shr al,1                        ; FM -> bit 0
    and cl,SND_CAP_TONE
    shl cl,1                        ; TONE -> bit 1
    or cl,al
    test bl,bl
    jz .nb
    or cl,8
.nb:
    call gkm_hasmidi
    jc .nm
    or cl,4
.nm:
    xor ax,ax
    mov al,cl
    ret

; gkm_hasmidi: CF = 0 when SOUND.DRV identifies itself and an MPU-401
; answered at attach. Clobbers AX, BX; keeps CX, DX, SI.
gkm_hasmidi:
    push si
    push cx
    push dx
    mov bx,DRVC_SOUND*256+GKM_SNDV_IDENT
    call OSAPI_DRV_CALL
    jc .r
    cmp ax,GKM_SND_SIG
    stc
    jne .r
    mov bx,DRVC_SOUND*256+GKM_SNDV_MIDINFO
    call OSAPI_DRV_CALL
.r:
    pop dx
    pop cx
    pop si
    ret

; gkm_resolve: AX = the route the choice names now (GKM_RT_*, 0 none); the
; driver is asked, nothing is claimed. gkm_auto: Auto's answer, never MIDI.
; Clobbers BX, CX, DX.
gkm_resolve:
    mov cl,[gkm_ovr]
    and cl,7
    xor ax,ax
    cmp cl,GKM_R_OFF
    jae gkm_rret
    cmp cl,GKM_RT_MIDI
    jne gkm_rcaps
    call gkm_hasmidi
    mov ax,GKM_RT_MIDI
    jnc gkm_rret
gkm_auto:
    xor cx,cx
gkm_rcaps:                          ; CL = 0 auto, 1 FM, 2 speaker
    call OSAPI_SND_CAPS
    xor dx,dx
    test al,SND_CAP_TONE
    jz .have
    mov dl,GKM_RT_SPK
    cmp cl,GKM_R_SPK
    je .have
    test al,SND_CAP_FM
    jz .have
    cmp cl,GKM_R_FM
    je .fm
    test bl,bl                      ; the user chose the speaker: honour it
    jz .have
.fm:
    mov dl,GKM_RT_FM
.have:
    xchg ax,dx
gkm_rret:
    ret

; void gkm_pause(int on) - 1: every resource released, the voices frozen
; where they are (effects go on); 0: the route acquired afresh and the song
; continues from the same tick.
_gkm_pause:
    mov bx,sp
    cmp word [gkm_cur],0
    je .r
    mov al,[ss:bx+2]
    test al,al
    jz .resume
    cmp byte [gkm_pz],0
    jne .r
    mov byte [gkm_pz],1
    push es
    call gkm_rel
    pop es
.r:
    ret
.resume:
    cmp byte [gkm_pz],al
    je .r
    mov [gkm_pz],al
    push es
    call gkm_reacq
    call OSAPI_GET_TICKS
    mov [gkm_last],ax
    pop es
    ret

; int gkm_level(void) - low byte: the voices that struck a note on the route
; since the last call (bit k = voice k+1); high byte: the voices holding one.
_gkm_level:
    xor ax,ax
    xchg al,[gkm_ons]
    mov ah,[gkm_snd]
    ret
%else
; gkm_route: AX = AL = [gkm_rt] = the route (above). Clobbers BX, CX, DX.
gkm_route:
    call OSAPI_SND_CAPS             ; AX = caps, BL = the tone route
    xor cx,cx
    test al,SND_CAP_TONE
    jz .have
    mov cl,GKM_RT_SPK
    test al,SND_CAP_FM
    jz .have
    test bl,bl                      ; the user chose the speaker: honour it
    jz .have
    mov cl,GKM_RT_FM
.have:
    mov [gkm_rt],cl
    xchg ax,cx
    ret
%endif

; int gkm_playing(void) - the song playing, -1 none
_gkm_playing:
    mov ax,[gkm_cur]
    dec ax
    ret

; void gkm_volume(int music_on, int sfx_on)
_gkm_volume:
    mov bx,sp
    xor cx,cx
    cmp word [ss:bx+2],0
    je .m
    inc cx
.m:
    cmp word [ss:bx+4],0
    je .s
    or cl,2
.s:
    mov [gkm_on],cl
    test cl,2
    jnz .fx
    call gkm_fxend
.fx:
    test cl,1
    jz _gkm_stop
    ret

; void gkm_done(void) - at close: the effect forgotten, the music stopped and
; every channel released. A tone already granted expires on its own lease.
_gkm_done:
    call gkm_fxend
%ifdef GKM_V2
    call _gkm_stop
    push es
    call gkm_rel                    ; whatever is held, held no longer
    pop es
    ret
; void gkm_stop(void) - the music silenced and everything the route held
; given back; a paused song is forgotten
_gkm_stop:
    xor ax,ax
    cmp [gkm_cur],ax
    je .r
    mov [gkm_cur],ax
    mov [gkm_pz],al
    push es
    call gkm_rel
    pop es
.r:
    ret

; gkm_rel: give back what the route holds - the FM channels (verb 3), or the
; MPU (held notes off, sustain and all-notes-off on every channel used, then
; SNDV_MIDCLOSE and the pinned claim freed), or the melody's tone. The voices
; are untouched. Clobbers AX, BX, CX, DX, SI, ES.
gkm_rel:
    mov byte [gkm_snd],0
    mov al,[gkm_held]
    mov byte [gkm_held],0
    test al,1
    jz .nf
    mov al,3                        ; all-off: keys off and releases
    call OSAPI_SND_FM
    ret
.nf:
    test al,2
    jnz .midi
    cmp byte [gkm_rt],GKM_RT_SPK
    jne .r
    xor ax,ax                       ; the melody's tone off - refused, rightly,
    xor cx,cx                       ; while an effect holds the tier
    mov dl,GKM_PRIO_MUS
    call OSAPI_SND_TONE
.r:
    ret
.midi:
    xor dx,dx                       ; DX = the channels used, a bit each
    mov di,gkm_v
.held:
    cmp byte [di+GKM_V_OUT],0
    je .hn
    mov cl,[di+GKM_V_MCH]
    mov bx,1
    shl bx,cl
    or dx,bx
    mov ah,[di+GKM_V_MNOTE]
    test ah,ah
    jz .hn
    call gkm_moff
.hn:
    add di,GKM_VSZ
    cmp di,gkm_v+GKM_NV*GKM_VSZ
    jb .held
    mov cx,0B0h                     ; per channel: sustain off, all notes off
.ch:
    shr dx,1
    jnc .cn
    mov al,cl
    call gkm_mstat
    mov ax,0040h
    call gkm_mput2
    mov ax,007Bh
    call gkm_mput2
.cn:
    inc cx
    test dx,dx
    jnz .ch
    call gkm_mflush
    mov es,[gkm_pin]
    mov bx,DRVC_SOUND*256+GKM_SNDV_MIDCLOSE
    call OSAPI_DRV_CALL_AT
    xor dx,dx
    xchg dx,[gkm_pin]
    call OSAPI_MEM_FREE
    ret

; gkm_moff: AH = the note DI's voice holds: its note-on at velocity 0 into
; the batch, and the voice holds nothing. Clobbers AX.
gkm_moff:
    mov al,[di+GKM_V_MCH]
    or al,90h
    call gkm_mstat
    mov al,ah
    xor ah,ah
    mov [di+GKM_V_MNOTE],ah
; gkm_mput2: AL then AH into the batch
gkm_mput2:
    call gkm_mput
    mov al,ah
; gkm_mput: AL into the batch in the pinned claim (dropped past GKM_MMAX,
; which the compiler's budget never reaches). Keeps every register.
gkm_mput:
    push bx
    push es
    mov es,[gkm_pin]
    mov bx,[gkm_mn]
    cmp bx,GKM_MMAX
    jae .x
    mov [es:bx],al
    inc word [gkm_mn]
.x:
    pop es
    pop bx
    ret
; gkm_mstat: AL = a status byte, sent unless it is the running one
gkm_mstat:
    cmp al,[gkm_mrs]
    je .r
    mov [gkm_mrs],al
    jmp gkm_mput
.r:
    ret

; gkm_mflush: the batch out in ONE SNDV_MIDW; running status starts again.
; CF = 1 refused (gkm_lost is then set). Clobbers AX, BX, CX, SI.
gkm_mflush:
    xor cx,cx
    mov [gkm_mrs],cl
    xchg cx,[gkm_mn]
    jcxz .r
    push es
    push dx
    mov es,[gkm_pin]
    xor si,si
    mov bx,DRVC_SOUND*256+GKM_SNDV_MIDW
    call OSAPI_DRV_CALL_AT
    pop dx
    pop es
    jnc .r
    mov byte [gkm_lost],1
.r:
    ret
%else
; void gkm_stop(void) - the music silenced and its FM channels released
_gkm_stop:
    xor ax,ax
    cmp [gkm_cur],ax
    je .r
    mov [gkm_cur],ax
    cmp [gkm_held],al
    je .spk
    mov [gkm_held],al
    mov al,3                        ; all-off: keys off and releases
    call OSAPI_SND_FM
    ret
.spk:
    xor cx,cx                       ; the melody's tone off - refused, rightly,
    mov dl,GKM_PRIO_MUS             ; while an effect holds the tier
    call OSAPI_SND_TONE
.r:
    ret
%endif

; gkm_mbank / gkm_xbank: ES:SI = the song / effects bank; CF = 1 absent or
; not a bank (an ID the part does not hold reads as anything, and the magic
; refuses it). Clobbers AX, BX.
gkm_mbank:
    mov bx,[gkm_mid]
    mov ax,'GM'
    jmp short gkm_bank
gkm_xbank:
    mov bx,[gkm_sid]
    mov ax,'GX'
gkm_bank:
    push ax
    call bx_art_at
    pop ax
    jc .r
    cmp ax,[es:si]
    je .r                           ; equal: CF = 0
    stc
.r:
    ret

; void gkm_play(int song, int loop) - the song from its start (whatever was
; playing stops first); loop 1 = forever, 0 = once, then silence and release.
%ifdef GKM_V2
_gkm_play:
    push bp
    mov bp,sp
    push es
    call _gkm_stop
    test byte [gkm_on],1
    jz .out
    call gkm_mbank
    jc .out
    cmp byte [es:si+2],2            ; a v2 bank, built for this many voices
    jne .out
    cmp byte [es:si+10],GKM_NV
    jne .out
    mov bx,[bp+4]
    xor ax,ax
    mov al,[es:si+3]
    cmp bx,ax                       ; unsigned: a negative song is refused too
    jae .out
    mov [gkm_base],si
    mov al,GKM_SREC
    mul bl
    add ax,si
    add ax,12
    mov [gkm_srec],ax
    xchg ax,bx                      ; ES:BX = voice 0's (start, loop, patch, route)
    mov dx,[es:bx+GKM_NV*6]         ; DX = the MIDI block (velocities), 0 none
    test dx,dx
    jz .nb
    add dx,si
.nb:
    mov di,gkm_v
.v:
    mov ax,[es:bx+2]
    add ax,si
    mov [di+GKM_V_LOOP],ax
    mov ax,[es:bx]
    test ax,ax
    jz .z                           ; a silent voice stays done
    add ax,si
.z:
    mov [di+GKM_V_PTR],ax
    xor ax,ax
    mov [di+GKM_V_REM],ax
    mov [di+GKM_V_MNOTE],al
    mov al,100
    test dx,dx
    jz .vel
    xchg bx,dx
    mov al,[es:bx+3]
    add bx,6
    xchg bx,dx
.vel:
    mov [di+GKM_V_VEL],al
    add bx,6
    add di,GKM_VSZ
    cmp di,gkm_v+GKM_NV*GKM_VSZ
    jb .v
    mov ax,[bp+4]
    inc ax
    mov [gkm_cur],ax
    mov al,[bp+6]
    mov [gkm_loop],al
    call gkm_acq
    test al,al
    jz .none
    call OSAPI_GET_TICKS
    mov [gkm_last],ax
    xor ax,ax                       ; the first notes now, not a tick late
    call gkm_mstep
.out:
    pop es
    pop bp
    ret
.none:
    call _gkm_stop
    jmp short .out

; gkm_reacq: the route acquired again for the song in place (a re-route, a
; resume); stopped when nothing can sound it. Clobbers all but BP, DS.
gkm_reacq:
    call gkm_mbank
    jc .stop
    call gkm_acq
    test al,al
    jnz .r
.stop:
    jmp _gkm_stop
.r:
    ret

; gkm_acq: the choice resolved, then claimed with its fallbacks; every
; voice's OUT set from its route mask, and its FM channel (FM) or its MIDI
; channel and setup (MIDI). gkm_acqas: AL = the route to try. ES:SI = the
; bank. AX = the route that sounds, 0 none. Clobbers BX, CX, DX, DI.
gkm_acq:
    call gkm_resolve
gkm_acqas:
    mov [gkm_rt],al
    xor ah,ah                       ; AH = the route's bit in the mask
    test al,al
    jz .mark
    mov cl,al
    mov ah,1
    dec cl
    shl ah,cl
.mark:
    mov bx,[gkm_srec]
    mov di,gkm_v
.m:
    mov ch,[es:bx+5]
    and ch,ah
    mov [di+GKM_V_OUT],ch
    add bx,6
    add di,GKM_VSZ
    cmp di,gkm_v+GKM_NV*GKM_VSZ
    jb .m
    cmp al,GKM_RT_MIDI
    je .midi
    cmp al,GKM_RT_FM
    jne .r
    push si                         ; FM: a channel for every sounding voice
    mov bx,[gkm_srec]
    mov di,gkm_v
    xor cx,cx                       ; CL = the next channel to try
.f:
    cmp byte [di+GKM_V_OUT],0
    je .fn
    pop si
    push si
    mov al,[es:bx+4]                ; the patch's 11 bytes, read in place:
    mov ah,11                       ; verb 2 stages from the caller's DS, so
    mul ah                          ; DS names the bank for the call
    add ax,[es:si+6]
    add si,ax
    push ds
    push es
    pop ds
.try:
    cmp cl,8                        ; 8 is the tone tier's: never ours
    jae .fail
    mov al,2                        ; patch-load claims the channel
    call OSAPI_SND_FM
    inc cx                          ; (CF survives inc)
    jc .try
    pop ds
    mov [di+GKM_V_CH],cl
    dec byte [di+GKM_V_CH]
    or byte [gkm_held],1
.fn:
    add bx,6
    add di,GKM_VSZ
    cmp di,gkm_v+GKM_NV*GKM_VSZ
    jb .f
    pop si
    mov al,GKM_RT_FM
.r:
    xor ah,ah
    ret
.fail:                              ; all or none - and then the speaker
    pop ds
    pop si
    mov al,3
    call OSAPI_SND_FM
    mov byte [gkm_held],0
    mov al,GKM_RT_SPK
    jmp gkm_acqas
.midi:
    call gkm_mopen
    mov al,GKM_RT_MIDI
    jnc .r
    call gkm_auto                   ; refused: Auto's answer, never MIDI
    jmp gkm_acqas

; gkm_mopen: the MPU ours through a pinned claim, then the song's setup:
; GM System On (not for an MT-32), and each sounding voice's program, volume
; and pan. CF = 1 refused, nothing held. ES:SI = the bank. Clobbers AX, BX,
; CX, DX, DI.
gkm_mopen:
    push si
    push es
    mov ax,GKM_PIN_P
    mov bl,MEMP_CLAIM|MEMP_CPU|MEMP_CONV
    xor cx,cx                       ; no head; conventional on kern_mega
    call OSAPI_MEM_P
    jc .no
    mov [gkm_pin],dx
    mov es,dx                       ; the owner is the claim, which never moves
    mov bx,DRVC_SOUND*256+GKM_SNDV_MIDOPEN
    call OSAPI_DRV_CALL_AT
    jnc .own
    xor dx,dx
    xchg dx,[gkm_pin]
    call OSAPI_MEM_FREE
    stc
.no:
    pop es
    pop si
    ret
.own:
    pop es
    pop si
    or byte [gkm_held],2
    xor ax,ax
    mov [gkm_mn],ax
    mov [gkm_mrs],al
    test byte [gkm_ovr],GKM_R_MT32
    jnz .prog
    mov di,gkm_gmon
.g:
    mov al,[di]
    call gkm_mput
    inc di
    cmp di,gkm_gmon+6
    jb .g
.prog:
    mov bx,[gkm_srec]
    mov bx,[es:bx+GKM_NV*6]
    add bx,si                       ; ES:BX = voice 1's six bytes
    mov di,gkm_v
.p:
    cmp byte [di+GKM_V_OUT],0
    je .pn
    mov al,[es:bx]
    and al,0Fh
    mov [di+GKM_V_MCH],al
    mov cl,al
    or al,0C0h
    call gkm_mstat
    mov al,[es:bx+1]                ; the GM program, or the MT-32's
    test byte [gkm_ovr],GKM_R_MT32
    jz .gm
    mov al,[es:bx+2]
.gm:
    call gkm_mput
    mov al,cl
    or al,0B0h
    call gkm_mstat
    mov al,7
    mov ah,[es:bx+4]
    call gkm_mput2
    mov al,10
    mov ah,[es:bx+5]
    call gkm_mput2
.pn:
    add bx,6
    add di,GKM_VSZ
    cmp di,gkm_v+GKM_NV*GKM_VSZ
    jb .p
    call gkm_mflush
    clc
    ret
gkm_gmon: db 0F0h,7Eh,7Fh,09h,01h,0F7h  ; GENERAL MIDI SYSTEM ON
%else
_gkm_play:
    push bp
    mov bp,sp
    push es
    call _gkm_stop
    test byte [gkm_on],1
    jz .out
    call gkm_route
    test al,al
    jz .out
    call gkm_mbank
    jc .out
    mov bx,[bp+4]
    xor ax,ax
    mov al,[es:si+3]
    cmp bx,ax                       ; unsigned: a negative song is refused too
    jae .out
    mov [gkm_base],si
    mov al,18                       ; a song's record: 3 x 6 bytes
    mul bl
    add ax,si
    add ax,8
    xchg ax,bx                      ; ES:BX = voice 0's (start, loop, patch)
    mov di,gkm_v
    xor cx,cx                       ; CL = the next channel to try
.v:
    mov ax,[es:bx+2]
    add ax,si
    mov [di+GKM_V_LOOP],ax
    mov ax,[es:bx]
    test ax,ax
    jz .z                           ; a silent voice stays done
    add ax,si
.z:
    mov [di+GKM_V_PTR],ax
    mov word [di+GKM_V_REM],0
    cmp byte [gkm_rt],GKM_RT_FM
    jne .n
    push si
    mov al,[es:bx+4]                ; the patch's 11 bytes, read in place:
    mov ah,11                       ; verb 2 stages from the caller's DS, so
    mul ah                          ; DS names the bank for the call
    add ax,[es:si+6]
    add si,ax
    push ds
    push es
    pop ds
.try:
    cmp cl,8                        ; 8 is the tone tier's: never ours
    jae .fail
    mov al,2                        ; patch-load claims the channel
    call OSAPI_SND_FM
    inc cx                          ; (CF survives inc)
    jc .try
    pop ds
    mov [di+GKM_V_CH],cl
    dec byte [di+GKM_V_CH]
    mov byte [gkm_held],1
    pop si
.n:
    add bx,6
    add di,GKM_VSZ
    cmp di,gkm_v+3*GKM_VSZ
    jb .v
    mov ax,[bp+4]
    inc ax
    mov [gkm_cur],ax
    mov al,[bp+6]
    mov [gkm_loop],al
    call OSAPI_GET_TICKS
    mov [gkm_last],ax
    xor ax,ax                       ; the first notes now, not a tick late
    call gkm_mstep
.out:
    pop es
    pop bp
    ret
.fail:                              ; three channels or none
    pop ds
    pop si
    mov word [gkm_cur],1            ; (gkm_stop's test)
    call _gkm_stop
    jmp short .out
%endif

; void gkm_tick(void) - once per OS tick, from the package's timer
_gkm_tick:
    push es
    call OSAPI_GET_TICKS
    mov dx,ax
    xchg dx,[gkm_last]
    sub ax,dx                       ; the ticks that passed
    jz .out
    cmp ax,GKM_CATCHUP
    jbe .ok
    mov ax,GKM_CATCHUP
.ok:
    push ax
    call gkm_fstep
    pop ax
    call gkm_mstep
.out:
    pop es
    ret

%ifdef GKM_V2
; gkm_mstep: AX = the ticks that passed (0 = sound what is due now). Runs
; every voice's stream whatever the route (a voice that does not sound keeps
; time), sends the step's MIDI as one batch, makes a refused route fall back
; in place, and ends the song (and releases) when all are done.
gkm_mstep:
    cmp word [gkm_cur],0
    je .r
    cmp byte [gkm_pz],0
    jne .r
    push ax
    call gkm_mbank
    pop dx                          ; DX = elapsed, all the way down
    jnc .have
    jmp _gkm_stop                   ; the bank went away
.have:
    mov byte [gkm_vbit],1
    mov di,gkm_v
.voice:
    mov si,[di+GKM_V_PTR]
    test si,si
    jz .next
    sub [di+GKM_V_REM],dx
    mov byte [di+GKM_V_PEND],0FFh
.fetch:
    cmp word [di+GKM_V_REM],0
    jg .store
.op:
    mov al,[es:si]
    inc si
    mov ah,al
    and al,7Fh
    cmp al,GKM_OP_VEL
    jb .note
    je .vel
    cmp al,GKM_OP_RET
    je .ret
    cmp al,GKM_OP_CALL
    je .call
    mov si,[di+GKM_V_LOOP]          ; END: loop, or the voice is done
    cmp byte [gkm_loop],0
    jne .op
    xor si,si
    mov byte [di+GKM_V_PEND],0      ; key off
    jmp short .store
.vel:
    mov al,[es:si]
    inc si
    mov [di+GKM_V_VEL],al
    jmp short .op
.call:
    mov bx,[es:si]
    add bx,[gkm_base]
    mov [di+GKM_V_PST],bx
    mov al,[es:si+2]
    mov [di+GKM_V_CNT],al
    add si,3
    mov [di+GKM_V_RET],si
    mov si,bx
    jmp short .op
.ret:
    mov si,[di+GKM_V_PST]
    dec byte [di+GKM_V_CNT]
    jnz .op
    mov si,[di+GKM_V_RET]
    jmp short .op
.note:
    test ah,ah
    jns .same
    mov ah,[es:si]                  ; a new duration
    inc si
    mov [di+GKM_V_DUR],ah
.same:
    mov [di+GKM_V_PEND],al
    mov bl,[di+GKM_V_DUR]
    xor bh,bh
    add [di+GKM_V_REM],bx
    jmp short .fetch
.store:
    mov [di+GKM_V_PTR],si
    mov al,[di+GKM_V_PEND]
    cmp al,0FFh
    je .next
    call gkm_out
.next:
    shl byte [gkm_vbit],1
    add di,GKM_VSZ
    cmp di,gkm_v+GKM_NV*GKM_VSZ
    jb .voice
    test byte [gkm_held],2
    jz .lost
    call gkm_mflush                 ; the step's MIDI: one SNDV_MIDW
.lost:
    cmp byte [gkm_lost],0
    je .done
    push word [gkm_rt]              ; a refusal: FM goes to the speaker,
    call gkm_rel                    ; MIDI to Auto's answer, in place
    mov byte [gkm_lost],0           ; (the release's own refusal too)
    call gkm_mbank
    pop ax
    jc .stop
    cmp al,GKM_RT_FM
    mov al,GKM_RT_SPK
    je .as
    call gkm_auto
.as:
    call gkm_acqas
    test al,al
    jz .stop
.done:
    mov di,gkm_v
    xor ax,ax
.d:
    or ax,[di+GKM_V_PTR]
    add di,GKM_VSZ
    cmp di,gkm_v+GKM_NV*GKM_VSZ
    jb .d
    test ax,ax
    jnz .r
.stop:
    jmp _gkm_stop                   ; every voice done: a `once` song's end
.r:
    ret

; gkm_out: AL = the note index (0 = a rest), DI = the voice, ES = the bank:
; sounded on the route if the voice sounds there. Clobbers AX, BX, CX, SI.
gkm_out:
    cmp byte [di+GKM_V_OUT],0
    je .rr
    push dx
    mov cl,[gkm_rt]
    cmp cl,GKM_RT_MIDI
    je .midi
    xor bx,bx
    test al,al
    jz .hz
    mov bl,al
    shl bx,1
    mov si,[gkm_base]
    add bx,[es:si+4]                ; the Hz table
    mov bx,[es:bx+si-2]
.hz:                                ; BX = Hz, 0 = a rest
    cmp cl,GKM_RT_FM
    jne .spk
    cmp byte [gkm_lost],0
    jne .r
    cmp byte [gkm_duck],0
    jne .r
    mov cl,[di+GKM_V_CH]
    mov al,1                        ; key off: every note retriggers
    call OSAPI_SND_FM
    jc .lost
    test bx,bx
    jz .lvl
    xor al,al
    call OSAPI_SND_FM
    jnc .lvl
.lost:                              ; refused: the step's end falls back
    mov byte [gkm_lost],1
    jmp short .r
.spk:
    test bx,bx
    jz .lvl
    xchg ax,bx
    mov cx,[di+GKM_V_REM]           ; the note's ticks, a tick short when it is
    cmp cx,2                        ; long enough to leave a gap
    jbe .t
    dec cx
.t:
    mov dl,GKM_PRIO_MUS
    call OSAPI_SND_TONE
    jmp short .lvl
.midi:
    mov ah,[di+GKM_V_MNOTE]         ; the note held, off first
    test ah,ah
    jz .on
    push ax
    call gkm_moff
    pop ax
.on:
    test al,al
    jz .lvl
    xor bx,bx
    mov bl,al
    mov si,[gkm_base]
    add bx,[es:si+8]                ; the MIDI note table
    mov ah,[es:bx+si-1]
    mov al,[di+GKM_V_MCH]
    or al,90h
    call gkm_mstat
    mov al,ah
    mov [di+GKM_V_MNOTE],al
    mov ah,[di+GKM_V_VEL]
    call gkm_mput2
.lvl:                               ; the meter, from what really sounded
    mov ah,[gkm_vbit]
    cmp byte [di+GKM_V_PEND],0
    je .rest
    or [gkm_ons],ah
    or [gkm_snd],ah
    jmp short .r
.rest:
    not ah
    and [gkm_snd],ah
.r:
    pop dx
.rr:
    ret
%else
; gkm_mstep: AX = the ticks that passed (0 = sound what is due now). Runs the
; three voices' streams; ends the song (and releases) when all are done.
gkm_mstep:
    cmp word [gkm_cur],0
    je .r
    push ax
    call gkm_mbank
    pop dx                          ; DX = elapsed, all the way down
    jnc .have
    jmp _gkm_stop                   ; the bank went away
.have:
    mov di,gkm_v
.voice:
    mov si,[di+GKM_V_PTR]
    test si,si
    jz .next
    sub [di+GKM_V_REM],dx
    mov byte [di+GKM_V_PEND],0FFh
.fetch:
    cmp word [di+GKM_V_REM],0
    jg .store
.op:
    mov al,[es:si]
    inc si
    mov ah,al
    and al,7Fh
    cmp al,GKM_OP_RET
    jb .note
    je .ret
    cmp al,GKM_OP_CALL
    je .call
    mov si,[di+GKM_V_LOOP]          ; END: loop, or the voice is done
    cmp byte [gkm_loop],0
    jne .op
    xor si,si
    mov byte [di+GKM_V_PEND],0      ; key off
    jmp short .store
.call:
    mov bx,[es:si]
    add bx,[gkm_base]
    mov [di+GKM_V_PST],bx
    mov al,[es:si+2]
    mov [di+GKM_V_CNT],al
    add si,3
    mov [di+GKM_V_RET],si
    mov si,bx
    jmp short .op
.ret:
    mov si,[di+GKM_V_PST]
    dec byte [di+GKM_V_CNT]
    jnz .op
    mov si,[di+GKM_V_RET]
    jmp short .op
.note:
    test ah,ah
    jns .same
    mov ah,[es:si]                  ; a new duration
    inc si
    mov [di+GKM_V_DUR],ah
.same:
    mov [di+GKM_V_PEND],al
    mov bl,[di+GKM_V_DUR]
    xor bh,bh
    add [di+GKM_V_REM],bx
    jmp short .fetch
.store:
    mov [di+GKM_V_PTR],si
    mov al,[di+GKM_V_PEND]
    cmp al,0FFh
    je .next
    call gkm_out
.next:
    add di,GKM_VSZ
    cmp di,gkm_v+3*GKM_VSZ
    jb .voice
    mov ax,[gkm_v+GKM_V_PTR]
    or ax,[gkm_v+GKM_VSZ+GKM_V_PTR]
    or ax,[gkm_v+2*GKM_VSZ+GKM_V_PTR]
    jnz .r
    jmp _gkm_stop                   ; every voice done: a `once` song's end
.r:
    ret

; gkm_out: AL = the note index (0 = a rest), DI = the voice, ES = the bank.
; Clobbers AX, BX, CX, SI.
gkm_out:
    push dx
    xor bx,bx
    test al,al
    jz .hz
    mov bl,al
    shl bx,1
    mov si,[gkm_base]
    add bx,[es:si+4]                ; the Hz table
    mov bx,[es:bx+si-2]
.hz:                                ; BX = Hz, 0 = a rest
    cmp byte [gkm_rt],GKM_RT_FM
    jne .spk
    cmp byte [gkm_held],0
    je .r
    cmp byte [gkm_duck],0
    jne .r
    mov cl,[di+GKM_V_CH]
    mov al,1                        ; key off: every note retriggers
    call OSAPI_SND_FM
    jc .lost
    test bx,bx
    jz .r
    xor al,al
    call OSAPI_SND_FM
    jnc .r
.lost:                              ; refused: release, and no music until
    mov al,3                        ; the next gkm_play
    call OSAPI_SND_FM
    xor ax,ax
    mov [gkm_held],al
    mov [gkm_cur],ax
    jmp short .r
.spk:
    cmp di,gkm_v                    ; the speaker plays the melody alone
    jne .r
    test bx,bx
    jz .r
    xchg ax,bx
    mov cx,[di+GKM_V_REM]           ; the note's ticks, a tick short when it is
    cmp cx,2                        ; long enough to leave a gap
    jbe .t
    dec cx
.t:
    mov dl,GKM_PRIO_MUS
    call OSAPI_SND_TONE
.r:
    pop dx
    ret
%endif

; void gkm_sfx(int effect) - an effect from its start, replacing any playing
_gkm_sfx:
    push es
    test byte [gkm_on],2
    jz .out
    call gkm_xbank
    jc .out
    mov bx,sp
    mov bx,[ss:bx+4]
    xor ax,ax
    mov al,[es:si+3]
    cmp bx,ax
    jae .out
    shl bx,1
    add si,[es:bx+si+4]             ; the effect: flags, then its steps
    mov al,[es:si]
    inc si
    mov [gkm_fptr],si
    mov word [gkm_frem],0
    test al,1
    jz .go
%ifdef GKM_V2
    test byte [gkm_held],1
    jz .go
    mov byte [gkm_duck],1           ; a DUCK effect: the FM voices off
    mov byte [gkm_snd],0
    mov di,gkm_v
.k:
    cmp byte [di+GKM_V_OUT],0
    je .kn
    mov cl,[di+GKM_V_CH]
    mov al,1
    call OSAPI_SND_FM
.kn:
    add di,GKM_VSZ
    cmp di,gkm_v+GKM_NV*GKM_VSZ
    jb .k
%else
    cmp byte [gkm_held],0
    je .go
    mov byte [gkm_duck],1           ; a DUCK effect: the FM voices off
    mov di,gkm_v
.k:
    mov cl,[di+GKM_V_CH]
    mov al,1
    call OSAPI_SND_FM
    add di,GKM_VSZ
    cmp di,gkm_v+3*GKM_VSZ
    jb .k
%endif
.go:
    xor ax,ax                       ; the first step now
    call gkm_fstep
.out:
    pop es
    ret

; gkm_fstep: AX = the ticks that passed. Each step is one tone with its own
; lease (CX ticks), so nothing has to turn it off.
gkm_fstep:
    cmp word [gkm_fptr],0
    je gkm_fxret
    sub [gkm_frem],ax
    call gkm_xbank
    jc gkm_fxend
.step:
    cmp word [gkm_frem],0
    jg gkm_fxret
    mov si,[gkm_fptr]
    mov cl,[es:si]                  ; ticks; 0 = the end
    test cl,cl
    jz gkm_fxend
    mov ax,[es:si+1]
    add si,3
    mov [gkm_fptr],si
    xor ch,ch
    add [gkm_frem],cx
    test ax,ax
    jz .step                        ; a rest: the last tone's lease ends it
    mov dl,GKM_PRIO_FX
    call OSAPI_SND_TONE
    jmp short .step
gkm_fxend:
    mov word [gkm_fptr],0
    mov byte [gkm_duck],0
gkm_fxret:
    ret

section .bss
%ifdef GKM_V2
gkm_srec:  resw 1           ; the song record's offset in its segment
gkm_pin:   resw 1           ; the MIDI claim (owner and batch), 0 none
gkm_mn:    resw 1           ; bytes in the batch
gkm_ovr:   resb 1           ; the package's choice, GKM_R_*
gkm_pz:    resb 1           ; paused: released, the voices frozen
gkm_lost:  resb 1           ; a refusal this step: fall back at its end
gkm_mrs:   resb 1           ; the running status, 0 none
gkm_vbit:  resb 1           ; the voice being stepped, as a bit
gkm_ons:   resb 1           ; the meter: struck since the last read
gkm_snd:   resb 1           ;            holding a note now
%endif
gkm_mid:   resw 1
gkm_sid:   resw 1
gkm_cur:   resw 1           ; the song playing + 1; 0 = none
gkm_base:  resw 1           ; the song bank's offset in its segment
gkm_last:  resw 1           ; OSAPI_GET_TICKS at the last step
gkm_fptr:  resw 1           ; the effect's next step; 0 = none
gkm_frem:  resw 1
%ifdef GKM_V2
gkm_v:     resb GKM_NV*GKM_VSZ
%else
gkm_v:     resb 3*GKM_VSZ
%endif
gkm_rt:    resb 1
gkm_on:    resb 1           ; bit 0 music, bit 1 effects
gkm_loop:  resb 1
gkm_held:  resb 1           ; FM channels claimed
gkm_duck:  resb 1
section .text
