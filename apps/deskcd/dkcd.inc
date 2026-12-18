; =============================================================================
; os8088 - apps/deskcd/dkcd.inc
;
; Pure CDROM.DRV control & status polling via OSAPI_DRV_CALL (BH = DRVC_CD),
; shared button enablement predicate, repeat / seek / volume handling, and
; zero-idle-redraw timer handler (SPEC.md 110.18, 119.4).
;
; Label prefix: dk_.
; =============================================================================

; --- Player states ([dk_state]) ----------------------------------------------
CPS_NODRV   equ 0               ; no CDROM.DRV loaded
CPS_NODISC  equ 1               ; empty drive or open tray
CPS_DATA    equ 2               ; data-only disc
CPS_AUDIO   equ 3               ; audio disc present
CPS_NOAUD   equ 4               ; drive refused audio command (QEMU ATAPI)
CPS_ERR     equ 5               ; drive error / not ready

; --- Interactive target / button IDs -----------------------------------------
B_PREV      equ 0
B_PLAY      equ 1
B_STOP      equ 2
B_NEXT      equ 3
B_EJECT     equ 4
B_REPEAT    equ 5
B_OPEN      equ 6
DK_H_PROG   equ 7               ; progress bar seek
DK_H_VOL    equ 8               ; volume slider track
DK_H_NONE   equ 0FFh

DK_SETSZ    equ 13              ; 104 track bits / 8
DK_BACK     equ 3               ; seconds after which Prev restarts current track
DK_ERRN     equ 15              ; CPS_ERR re-probes every 15th beat (~30 s)
DK_PLAYNX   equ 18              ; ticks between readouts while playing (~1 s)

; CD_CALL - invoke CDROM.DRV (BH = DRVC_CD, BL = verb). Never assumes BH!
%macro CD_CALL 1
    mov bx, DRVC_CD * 256 + %1
    call OSAPI_DRV_CALL
%endmacro

; =============================================================================
; Bitset helpers over dk_isaud (13 bytes, track 1..99)
; =============================================================================

; dk_bpos - AL = track -> BX = byte offset, AL = bit mask. Clobbers CL.
dk_bpos:
    mov bl, al
    xor bh, bh
    mov cl, 3
    shr bx, cl
    mov cl, al
    and cl, 7
    mov al, 1
    shl al, cl
    ret

dk_bset:
    push ax
    push bx
    push cx
    call dk_bpos
    or [dk_isaud + bx], al
    pop cx
    pop bx
    pop ax
    ret

dk_isaudt:
    cmp al, [dk_first]
    jb .no
    cmp al, [dk_last]
    ja .no
    push bx
    push cx
    push ax
    call dk_bpos
    test [dk_isaud + bx], al
    pop ax
    pop cx
    pop bx
    jz .no
    stc
    ret
.no:
    clc
    ret

; dk_audfrom - find first audio track >= AL up to dk_last (CF=1 if found).
dk_audfrom:
    cmp al, [dk_last]
    ja .none
    call dk_isaudt
    jc .ok
    inc al
    jmp short dk_audfrom
.ok:
    stc
    ret
.none:
    clc
    ret

; dk_audback - find last audio track <= AL down to dk_first (CF=1 if found).
dk_audback:
    cmp al, [dk_first]
    jb .none
    call dk_isaudt
    jc .ok
    dec al
    jmp short dk_audback
.ok:
    stc
    ret
.none:
    clc
    ret

; dk_seltlen - update [dk_tlen] from [dk_sel]. Preserves AX, CX, DX.
dk_seltlen:
    push bx
    mov bl, [dk_sel]
    xor bh, bh
    cmp bl, 100
    jae .zero
    shl bx, 1
    mov bx, [dk_tlens + bx]
    mov [dk_tlen], bx
    pop bx
    ret
.zero:
    mov word [dk_tlen], 0
    pop bx
    ret

; =============================================================================
; Hardware query & polling (UI task, CDROM.DRV)
; =============================================================================

; dk_disc - probe CDROM.DRV and read disc TOC / volume if present.
; Preserves BX; clobbers AX, CX, DX, SI, DI.
dk_disc:
    push bx
    mov byte [dk_state], CPS_NODRV
    mov byte [dk_play], CDS_IDLE
    mov byte [dk_volok], 0
    mov word [dk_secs], 0
    mov word [dk_tlen], 0
    mov byte [dk_ours], 0
    CD_CALL CDV_IDENT
    jc .out
    cmp ax, CD_SIG
    jne .out
    CD_CALL CDV_DISC
    jc .refused
    mov [dk_first], al
    mov [dk_last], ah
    mov [dk_gen], dh
    mov byte [dk_state], CPS_DATA
    test dl, CDK_AUDIO
    jz .out
    mov byte [dk_state], CPS_AUDIO
    ; Clear dk_isaud bitmap
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    mov di, dk_isaud
    xor al, al
    mov cx, DK_SETSZ
    cld
    rep stosb
    pop es
    pop di
    pop cx
    pop ax
    ; Cache track lengths and audio bitmap for AL = first..last
    mov al, [dk_first]
.toc:
    cmp al, 100
    jae .toc_done
    push ax
    CD_CALL CDV_TRACK           ; CX = length in seconds, SI = control nibble
    pop ax
    jnc .tk
    xor cx, cx
    mov si, CDT_DATA
.tk:
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov [dk_tlens + bx], cx
    test si, CDT_DATA
    jnz .next_t
    call dk_bset
.next_t:
    inc al
    cmp al, [dk_last]
    jbe .toc
.toc_done:
    mov al, [dk_sel]
    call dk_isaudt
    jc .sel_ok
    mov al, [dk_first]
    call dk_audfrom
    jc .got_first
    mov al, [dk_first]
.got_first:
    mov [dk_sel], al
.sel_ok:
    call dk_seltlen
    ; Query drive audio volume (CDV_VOLUME AL=0)
    xor al, al
    CD_CALL CDV_VOLUME
    jc .out
    ; Scale 0..255 -> 0..100 rounded: (CL * 100 + 127) / 255
    mov al, cl
    mov ah, 100
    mul ah
    add ax, 127
    mov cl, 255
    div cl
    cmp al, 100
    jbe .vok
    mov al, 100
.vok:
    mov [dk_vol], al
    mov byte [dk_volok], 1
.out:
    pop bx
    ret
.refused:
    mov byte [dk_state], CPS_NODISC
    cmp ax, CDE_NODISC
    je .out
    mov byte [dk_state], CPS_ERR
    mov byte [dk_errn], DK_ERRN
    jmp .out

; dk_poll - ask drive for live play state / media generation.
; Clobbers AX, BX, CX, DX, SI, DI.
dk_poll:
    cmp byte [dk_state], CPS_AUDIO
    je .ask
    cmp byte [dk_state], CPS_ERR
    jne .noaud
    dec byte [dk_errn]          ; a probe of a stuck drive holds the UI up
    jz .again                   ; to 20 s: only every DK_ERRN beats
    ret                         ; (SPEC.md 110.18.1)
.noaud:
    cmp byte [dk_state], CPS_NOAUD
    jne .again
    CD_CALL CDV_DISC
    jc .again
    cmp dh, [dk_gen]
    je .out                     ; stay on NO CD AUDIO until disc changes
.again:
    jmp dk_disc
.ask:
    CD_CALL CDV_STATUS          ; AL=CDS_*, AH=track, CX=secs, SI=gen; idle
    jnc .status                 ; too, so a play CDRack started is seen
    cmp byte [dk_play], CDS_IDLE
    jne .refused
    cmp ax, CDE_NOAUDIO
    jne .changed
    CD_CALL CDV_DISC            ; no audio commands (QEMU): while idle keep
    jc .changed                 ; the TOC up and watch the media generation
    cmp dh, [dk_gen]
    jne .changed
    ret
.status:
    mov bx, si
    cmp bl, [dk_gen]
    jne .changed
    mov [dk_play], al
    cmp al, CDS_PLAYING
    je .where
    cmp al, CDS_PAUSED
    je .where
    cmp al, CDS_DONE
    je .done
    cmp al, CDS_ERROR
    je .ended
    mov word [dk_secs], 0       ; CDS_IDLE: stopped elsewhere, or an end
.ended:                         ; another poller read first
    mov byte [dk_ours], 0
    ret
.done:
    cmp byte [dk_ours], 0
    je .out
    mov byte [dk_ours], 0
    test byte [KAP + DKP_FLAGS], DKF_REPEAT
    jz .stop_end
    ; Wrap to first audio track when Repeat is enabled
    mov al, [dk_first]
    call dk_audfrom
    jnc .stop_end
    xor cx, cx
    jmp short dk_playt
.stop_end:
    mov byte [dk_play], CDS_IDLE
    mov word [dk_secs], 0
    ret
.where:
    mov [dk_secs], cx
    cmp ah, [dk_sel]
    je .out
    or ah, ah
    jz .out
    mov [dk_sel], ah
    jmp dk_seltlen
.changed:
    mov byte [dk_play], CDS_IDLE
    mov byte [dk_ours], 0
    mov word [dk_secs], 0
    jmp dk_disc
.refused:
    cmp ax, CDE_NOAUDIO
    jne .changed
    mov byte [dk_state], CPS_NOAUD
    mov byte [dk_play], CDS_IDLE
    mov byte [dk_ours], 0
.out:
    ret

; dk_playt - start playing audio track AL from CX seconds into the track.
dk_playt:
    mov [dk_sel], al
    mov [dk_secs], cx
    call dk_seltlen
    mov byte [dk_ours], 1
    mov byte [dk_play], CDS_PLAYING
    xor ah, ah                  ; play through last contiguous audio track
    CD_CALL CDV_PLAY
    jc .fail
    ret
.fail:
    cmp ax, CDE_NOAUDIO
    jne .chk_disc
    mov byte [dk_state], CPS_NOAUD
    mov byte [dk_play], CDS_IDLE
    mov byte [dk_ours], 0
    ret
.chk_disc:
    jmp dk_disc

; =============================================================================
; Shared enablement predicate & actions (SPEC.md 47)
; =============================================================================

; dk_bok - is target AL (B_PREV..B_OPEN) currently live?
; out: CF = 0 live, CF = 1 disabled. Preserves all registers.
dk_bok:
    cmp al, B_REPEAT
    je .yes
    cmp al, B_OPEN
    je .yes
    cmp al, B_EJECT
    je .eject
    cmp byte [dk_state], CPS_AUDIO
    jne .no
    cmp al, B_STOP
    je .stop
    cmp al, B_NEXT
    jbe .yes
    jmp short .no
.stop:
    cmp byte [dk_play], CDS_PLAYING
    je .yes
    cmp byte [dk_play], CDS_PAUSED
    je .yes
.no:
    stc
    ret
.eject:
    cmp byte [dk_state], CPS_NODRV
    je .no
.yes:
    clc
    ret

; dk_act - execute action for button AL (already verified or checked here).
dk_act:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call dk_bok
    jc .out
    call dk_snap                ; before the drive call: dk_refresh compares
    cmp al, B_OPEN
    je .open
    cmp al, B_REPEAT
    je .repeat
    cmp al, B_EJECT
    je .eject
    cmp al, B_STOP
    je .stop
    cmp al, B_PLAY
    je .play
    cmp al, B_NEXT
    je .next
    ; --- B_PREV: restart if > 3s in, else previous audio track (wrapping) ---
    mov al, [dk_sel]
    cmp byte [dk_play], CDS_PLAYING
    je .chk_back
    cmp byte [dk_play], CDS_PAUSED
    jne .prev_t
.chk_back:
    cmp word [dk_secs], DK_BACK
    ja .go_track
.prev_t:
    dec al
    call dk_audback
    jc .go_track
    mov al, [dk_last]
    call dk_audback
    jc .go_track
    mov al, [dk_sel]
    jmp short .go_track
.next:
    mov al, [dk_sel]
    inc al
    call dk_audfrom
    jc .go_track
    mov al, [dk_first]
    call dk_audfrom
    jc .go_track
    mov al, [dk_sel]
.go_track:
    cmp byte [dk_play], CDS_PLAYING
    je .play0
    cmp byte [dk_play], CDS_PAUSED
    je .play0
    mov [dk_sel], al
    mov word [dk_secs], 0
    call dk_seltlen
    jmp short .done_poll
.play0:
    xor cx, cx
    call dk_playt
    jmp short .done_poll
.play:
    cmp byte [dk_play], CDS_PLAYING
    je .do_pause
    cmp byte [dk_play], CDS_PAUSED
    je .do_resume
    mov al, [dk_sel]
    xor cx, cx
    call dk_playt
    jmp short .done_poll
.do_pause:
    CD_CALL CDV_PAUSE
    jmp short .done_poll
.do_resume:
    CD_CALL CDV_RESUME
    jmp short .done_poll
.stop:
    CD_CALL CDV_STOP
    mov byte [dk_ours], 0
    mov byte [dk_play], CDS_IDLE
    mov word [dk_secs], 0
    jmp short .done_poll
.eject:
    mov byte [dk_ours], 0
    mov byte [dk_play], CDS_IDLE
    mov word [dk_secs], 0
    mov byte [dk_errn], 1       ; CPS_ERR too: the poll below re-probes
    xor al, al                  ; 0 = open tray
    cmp byte [dk_state], CPS_NODISC
    jne .ej_go
    inc ax                      ; 1 = close tray when empty
.ej_go:
    CD_CALL CDV_EJECT
.done_poll:
    call dk_poll
    call dk_soon
    call dk_menulive
    call dk_refresh             ; only what changed, not the whole card
    jmp short .out
.repeat:
    xor byte [KAP + DKP_FLAGS], DKF_REPEAT
    call stik_touch
    call dk_menulive
    mov al, B_REPEAT
    call dk_draw_btn
    jmp short .out
.open:
    call dk_open_cdrack
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_seek - seek current audio track to CX seconds.
dk_seek:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    cmp byte [dk_state], CPS_AUDIO
    jne .out
    call dk_snap
    mov al, [dk_sel]
    call dk_playt
    call dk_poll
    call dk_soon
    call dk_menulive
    call dk_refresh
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dk_soon - while playing, bring the next beat to DK_PLAYNX ticks out, as
; dk_tick's cadence does, so the first readout after Play is not a slow beat
; away. A 1-tick timer lets stik_tick re-arm at the soonest deadline.
; Clobbers AX, BX.
dk_soon:
    cmp byte [dk_play], CDS_PLAYING
    jne .out
    call OSAPI_GET_TICKS
    add ax, DK_PLAYNX
    mov bx, ax
    sub bx, [stik_tbeat]
    jns .out                    ; the armed beat is as soon already
    mov [stik_tbeat], ax
    mov bx, [dk_win]
    mov ax, 1
    call OSAPI_WM_TIMER
.out:
    ret

; dk_set_vol - set drive volume to DL (0..100) and redraw slider+pct only.
dk_set_vol:
    push ax
    push bx
    push cx
    push dx
    cmp byte [dk_volok], 0
    je .out
    cmp dl, 100
    jbe .ok
    mov dl, 100
.ok:
    cmp dl, [dk_vol]
    je .out                     ; unchanged -> zero work
    ; Convert 0..100 -> 0..255 rounded: (DL * 255 + 50) / 100
    mov al, dl
    mov ah, 255
    mul ah
    add ax, 50
    mov cl, 100
    div cl
    mov cl, al
    mov ch, al
    push dx
    mov al, 1                   ; set
    CD_CALL CDV_VOLUME
    pop dx
    jc .out
    mov [dk_vol], dl
    mov [KAP + DKP_VOL], dl     ; the last level set, not applied: no save
    call dk_draw_vol            ; 1 narrow blit
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; dk_tick - STIK_ONTICK (UI task, gfx lock held): ZERO idle redraws!
; =============================================================================
dk_tick:
    cmp byte [dk_drag], 0
    je .poll
    clc
    ret
.poll:
    call dk_snap
    call dk_poll

    ; Fast ~1s polling only while actively playing; 36-tick ~2s beat when idle
    cmp byte [dk_play], CDS_PLAYING
    jne .slow_beat
    mov byte [stik_nx], DK_PLAYNX
    jmp short .cmp
.slow_beat:
    mov byte [stik_nx], 0
.cmp:
    call dk_refresh
    clc
    ret

; dk_snap - snapshot what the face shows, before a poll or an action, for
; dk_refresh. Preserves all registers.
dk_snap:
    push ax
    mov al, [dk_state]
    mov [dk_ost], al
    mov al, [dk_play]
    mov [dk_oplay], al
    mov al, [dk_sel]
    mov [dk_osel], al
    mov al, [dk_last]
    mov [dk_olast], al
    mov ax, [dk_secs]
    mov [dk_osecs], ax
    mov al, [dk_vol]
    mov [dk_ovol], al
    mov al, [dk_volok]
    mov [dk_ovolok], al
    call dk_fillw
    mov [dk_ofw], al
    pop ax
    ret

; dk_refresh - compare against dk_snap and redraw only what changed: the
; whole card on a state or volok change, the LCD and Play/Stop on a play
; change, the slider on a volume change, the LCD on a track change, and on a
; seconds-only change just the MM:SS cells and the bar's moved columns.
; Every draw goes through stik_redrawr, clipped to what shows: a covered
; corner must not drop a change the snapshot has already taken. Clobbers AX.
dk_refresh:
    mov al, [dk_state]
    cmp al, [dk_ost]
    jne .dirty_full
    mov al, [dk_play]
    cmp al, [dk_oplay]
    jne .dirty_play
    mov al, [dk_volok]
    cmp al, [dk_ovolok]
    jne .dirty_full
    mov al, [dk_vol]
    cmp al, [dk_ovol]
    jne .dirty_vol
    mov al, [dk_sel]
    cmp al, [dk_osel]
    jne .dirty_lcd
    mov al, [dk_last]
    cmp al, [dk_olast]
    jne .dirty_lcd
    mov ax, [dk_secs]
    cmp ax, [dk_osecs]
    jne .dirty_secs
    ret
.dirty_secs:
    jmp dk_draw_secs            ; 1 narrow blit, 2 when the bar moved
.dirty_lcd:
    jmp dk_draw_lcd             ; 1 narrow blit for track/time/bar
.dirty_vol:
    jmp dk_draw_vol             ; 1 narrow blit
.dirty_play:
    call dk_menulive
    call dk_draw_lcd
    mov al, B_PLAY
    call dk_draw_btn
    mov al, B_STOP
    jmp dk_draw_btn
.dirty_full:
    call dk_menulive
    jmp dk_rall
