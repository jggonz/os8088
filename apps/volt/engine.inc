; §145.2. One 720-degree cycle per 16-bit phase wrap. The DSP plays a
; 4 KiB ring in 256-byte blocks. Beyond its control words, BH selects
; a load and AL the crank angle, all in the same conventional claim.
ENG_RING equ 4096
ENG_QUIET equ ENG_RING/256 + 1
ENG_COAST equ ENG_QUIET + 1
ENG_POWER equ ENG_COAST + 4
engine_angle dw 0
engine_step dw 0
engine_target dw 0
engine_level db 0
engine_want db 0
; Pitch multipliers in sixteenths, in garage order. Each increment
; of the phase step is 120 * 11111 / 65536, about 20 rpm.
engine_ratios db 37,32,34,35,33,43,30,34

; FM channels 4 and 5 are already reserved in case DMA is unavailable.
engine_open:
%ifndef PKG_MEGA
    cmp word [bank_seg],0
    je .done
%endif
    call OSAPI_SND_CAPS
    test ax,SND_CAP_PCM_BG
    jz .done
    test ax,SND_CAP_EXTBLK
    jz .done
    mov ax,(ENG_POWER+1)*16
    call pcm_alloc
    jc .done
    push es
    mov es,dx
    xor di,di
    mov ax,8080h
    mov cx,ENG_COAST*128
    cld
    rep stosw
    mov ah,[model]
    xor al,al
    shl ax,1
    push ds
%ifdef PKG_MEGA
    mov si,engine_samples
%else
    mov si,engine_samples-bank_start
    mov ds,[bank_seg]
%endif
    add si,ax
    ; Precompute three intermediate loads. Fade by changing pages
    ; every 32 samples instead of multiplying in the 8088 mixing loop.
    mov cx,256
.mix:
    lodsb
    mov ah,[si+255]
    mov [es:di+1024],ah
    stosb
    add al,ah
    rcr al,1
    mov [es:di+511],al
    add ah,al
    rcr ah,1
    mov [es:di+767],ah
    add al,[si-1]
    rcr al,1
    mov [es:di+255],al
    loop .mix
    pop ds
    xor si,si
    mov [engine_angle],si
    mov [engine_step],si
    mov [engine_target],si
    mov byte [engine_level],ENG_QUIET
    mov cx,2048                 ; minimum opening total, even with short blocks
    mov [es:ENG_RING+SND_EXT_TOTAL],cx
    mov [es:ENG_RING+SND_EXT_CONS],si
    mov word [es:ENG_RING+4],1
    mov di,es
    pop es
    mov dx,11111
    mov ax,(SND_OPENF_EXT | SND_OPENF_RING | (3 << SND_OPENF_BLKSH)) << 8
    call OSAPI_SND_STREAM
    jc .failed
    mov [pcm_handle],ah
.done:
    ret
.failed:
    jmp pcm_free

; The drive model supplies a smoothed rev target. Briefly unload on
; an upshift, or whenever the driver lifts or applies the brakes.
engine_tick:
    xor bx,bx
    mov bl,[model]
    mov ax,[audio_motor]
    mul byte [engine_ratios+bx]
    mov cl,4
    shr ax,cl
    mov bl,ENG_QUIET
    or ax,ax
    jz .level
    inc bl
    test byte [controls],2
    jnz .level
    test byte [controls],1 | 32
    jz .level
    mov dx,[engine_target]
    sub dx,ax
    cmp dx,36
    jge .level
    mov bl,ENG_POWER
.level:
    mov [engine_want],bl
    mov [engine_target],ax
    mov al,3
    mov ah,[pcm_handle]
    call OSAPI_SND_STREAM
    jc .failed
    cmp ax,SND_ST_UNDER
    ja .failed
    push es
    mov es,[pcm_ring]
    mov di,[es:ENG_RING+SND_EXT_TOTAL]
    ; Keep five blocks ahead of the completed block count. Counters
    ; wrap at 64 KiB. Never overwrite even part of the current block.
    add dx,5*256
    sub dx,di
    or dx,dx                    ; signed lead after the 16-bit subtraction wraps
    jg .fill
    pop es
    ret
.failed:
    mov word [audio_motor],0    ; force a new FM attack next step
    jmp pcm_close
.fill:
    push bp
    push ds
    push es
    pop ds
    mov bp,dx
    mov dx,[cs:engine_angle]
    mov si,[cs:engine_step]
    xor bl,bl
    mov bh,[cs:engine_level]
    cld
.chunk:
    cmp bh,[cs:engine_want]
    je .pitch
    jb .up
    dec bh
    jmp .pitch
.up:
    inc bh
.pitch:
    ; Approach the new pitch throughout the buffer instead of
    ; changing it in a single step at the 18 Hz simulation rate.
    mov ax,[cs:engine_target]
    sub ax,si
    js .down
    add ax,7
.down:
    mov cl,3
    sar ax,cl
    add si,ax
    ; Vary combustion timing a little even at steady road speed.
    ; A 16-bit Galois LFSR perturbs only this chunk, never the target.
    mov ax,[ENG_RING+4]
    shr ax,1
    jnc .drift
    xor ax,0b400h
.drift:
    mov [ENG_RING+4],ax
    mov al,ah
    cbw
    mov cl,4
    sar ax,cl
    add ax,si
    push si
    mov si,ax
    and di,ENG_RING-1
    ; XLAT uses DS:[BX+AL]. Keep the load page in BX. Eight samples
    ; per branch save seven taken LOOPs and their 8088 prefetch stalls.
    mov cx,4
.sample:
%rep 8
    mov al,dh
    xlat
    stosb
    add dx,si
%endrep
    loop .sample
    pop si
    sub bp,32
    test bp,255
    jnz .chunk
    add word [ENG_RING+SND_EXT_TOTAL],256
    or bp,bp
    jnz .chunk
    mov cx,[ENG_RING+SND_EXT_TOTAL]
    pop ds
    pop bp
    pop es
    mov [engine_angle],dx
    mov [engine_step],si
    mov [engine_level],bh
    mov al,1                    ; resume even if it ran dry during the fill
    mov ah,[pcm_handle]
    call OSAPI_SND_STREAM
    jc .failed
    ret
