; Music Wire's PC speaker output (§147.11). A single Wire package serves
; both kernels. Include the protected-mode ISR and shaper as well as their
; real-mode versions. Both libraries select the right copy at run time.
%ifndef PKG_MEGA
%define MW_BOTH
%define PKG_MEGA
%endif
%include "os88spk.inc"
%include "os88spkfx.inc"
%ifdef MW_BOTH
%undef PKG_MEGA
%undef MW_BOTH
%endif

TSP_RL      equ 8192
TSP_SPANS   equ 4
tsp_rseg    equ mw_spkring
tsp_span:   dw 256
    TRKW mw_spkring
    TRKB mw_spkbtn
%include "trkfill.inc"              ; Tracker's producer, including stamps

; The UI task holds the gfx lock. A restart or resume can arrive while a
; list or download uses the worker. Never freeze a live connection.
mw_spkplay:
    cmp byte [mw_dl], 0
    jne .busy
    cmp byte [wr_state], WS_OPEN
    jb .ready
    cmp byte [wr_state], WS_DONE
    jb .busy
.ready:
    ; The user may have switched windows during the fetch. Keep the
    ; song loaded, with the desktop live and the controls accessible.
    mov bx, [wr_win]
    call OSAPI_WM_OBSCURED
    jc .covered
    call wr_geom
    jc .covered
    mov ax, TSP_RL + SPKFX_RINGEND
    call mw_claim
    jc .mem
    mov [mw_spkring], dx            ; pinned for the ISR, freed on return
    mov word [wr_msg], mw_r_spk     ; until the speaker actually opens
    mov ax, mw_spkmain
    mov bx, [wr_win]
    mov cx, FSXF_RATE
    mov dx, 0xFFFF
    mov di, mw_ret                  ; only the speaker needs a rate IRQ
    call OSAPI_FSX_RUN
    xor dx, dx
    xchg dx, [mw_spkring]
    call OSAPI_MEM_FREE
    cmp word [wr_msg], 0
    jne .fail
    clc
    ret
.busy:
    mov si, mw_r_busy
    call mw_toast
    stc
    ret
.covered:
    mov word [wr_msg], mw_r_front
    stc
    ret
.mem:
    mov word [wr_msg], mw_r_mem
.fail:
    stc
    ret

; Same video mode and window. The worker is parked, the HTTP socket is
; closed, and the speaker ring is the sole consumer of the mixer.
mw_spkmain:
    mov di, [mw_spkring]
    mov dx, [mw_rate]
    mov ah, 0x10                    ; 4096 << 1
    xor cl, cl
    call os88spk_init
    jc .ret
    mov es, [mw_spkring]
    mov di, TSP_RL + SPKFX_RINGX
    mov ax, 0x0100 | SPKFX_PRE_DIFF ; shape the mix, keep module bytes intact
    call os88spkfx_init
    xor ax, ax
    mov [es:TSP_RL], ax
    mov [es:TSP_RL+2], ax
    call mw_restart
.pre:
    call tsp_fill
    jnc .pre
    call os88spk_go
    jc .stop
    mov word [wr_msg], 0
    mov byte [mw_pst], PS_PLAY
    mov byte [mw_spkbtn], 0xFF      ; ignore the click that started Play
    call mw_arm
    call mw_dbtns
    call wr_dstat
.loop:
    call tsp_fill
    call mw_spkcount
    cmp byte [mp_playing], 0
    jne .playing
    mov ax, [trk_consumed]
    cmp ax, [es:TSP_RL]             ; drain the last span
    je .end
.playing:
    mov ax, [mw_heard]
    mov dx, [mw_heard+2]
    call mw_secs
    cmp ax, [mw_shsec]
    je .input
    mov [mw_shsec], ax
    mov byte [mw_l2], 1
    call wr_dstat
    mov byte [mw_l2], 0
.input:
    call OSAPI_MOUSE
    mov ah, [mw_spkbtn]
    mov [mw_spkbtn], al
    not ah
    and al, ah
    test al, 1
    jnz .pause
    mov ah, 1
    int 0x16
    jz .wait
    xor ah, ah
    int 0x16
    cmp al, ' '
    je .pause
    cmp al, 27
    je .end
.wait:
    ; As in Tracker, keep mixing if the ring has room for another span.
    cmp byte [mp_playing], 0
    je .idle
    mov es, [mw_spkring]
    mov ax, [es:TSP_RL]
    sub ax, [es:TSP_RL+2]
    add ax, [tsp_span]
    cmp ax, TSP_RL
    jbe .loop
.idle:
    mov al, FSXW_FRAME
    call OSAPI_FSX_WAIT
    jmp .loop
.pause:
    call os88spk_stop
    call mw_spkcount
    jmp mw_ppause                   ; park on the last heard stamp
.end:
    call os88spk_stop
    call mw_spkcount
.stop:
    call mp_stop
    mov byte [mw_pst], PS_STOP
.ret:
    ret

mw_spkcount:
    mov es, [mw_spkring]
    mov ax, [es:TSP_RL+2]
    mov [trk_consumed], ax
    jmp mw_count
