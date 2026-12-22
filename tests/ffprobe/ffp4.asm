; =============================================================================
; os8088 - tests/ffprobe/ffp4.asm
;
; FFP4: Floppy Flipper's MUSIC probe. NEVER shipped and not a suite row:
; tests/ffprobe/ffp4.py builds it onto a scratch floppy and drives it.
;
; It plays Event Horizon's four candidate songs through apps/flipper/ffsnd.inc
; - the game's own sound module, included as the engine's spine will include
; it - at the GAME's frame pacing: a frame is two refreshes of the card
; (FLIPPER-SPEC 8.1), 34,050 PIT counts on the VGA (35 a second), 39,816 on
; the CGA (30) and 46,930 on the Hercules (25), and fs_frame is called once a
; frame with exactly that period, as the engine will call it with ffe_per.
; There is no display here to wait on, so the frame is paced off PIT channel
; 0's count (read, never programmed: ffe_clk's way, bz_clk_sample's) and each
; frame is handed its NOMINAL period, which is what a frame locked to the
; retrace measures. The sequencer's state at frame N is then a pure function
; of N, and the host holds it to tools/ffmusic.py's model.
;
; The bank and the songs are tools/ffmusic.py's parts, INCLUDED in this image
; a paragraph-aligned blob each and reached through OSAPI_SEG's SEG_SUB (no
; segment arithmetic: kern_mega's rule). The game will carry them in its
; table file instead.
;
; Keys in the bracket (int 16h, the BIOS's typed keys):
;   1 - 4   the song, from its top        0   the music stops
;   S       the arm: AdLib <-> speaker (closes and opens again, silent
;           until a song is asked for)
;   F       the frame: 35 -> 30 -> 25 a second -> 70 (fs_frame at every
;           refresh of the VGA: what a call a refresh would sound like)
;   X, Z    the effect channel: effect 0, effect 1 (Bonanza's, placeholders)
;   + -     the music's volume            Esc leaves
; =============================================================================

%include "os88api.inc"
%include "drivers/sound/sndpkg.inc"

    OS88_HEADER 'FFP4', fp4_entry

FP4_CONT_W  equ 340
FP4_CONT_H  equ 56

; -----------------------------------------------------------------------------
fp4_entry:
    push si
    mov si, fp4_tpl
    call OSAPI_WM_CREATE
    pop si
    ret

; fp4_paint - W_PAINT: the legend
fp4_paint:
    push si
    mov bx, si
    call OSAPI_WM_CONTENT
    mov [fp4_wx], ax
    mov [fp4_wy], dx
    mov si, fp4_legend
    mov dx, 6
.l:
    lodsw
    or ax, ax
    jz .r
    push si
    mov si, ax
    mov cx, [fp4_wx]
    add cx, 6
    push dx
    add dx, [fp4_wy]
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    pop dx
    add dx, 10
    pop si
    jmp short .l
.r:
    pop si
    ret

; fp4_onkey - W_ONKEY: Enter runs it
fp4_onkey:
    push si
    cmp al, 13
    jne .r
    mov bx, si
    mov ax, fp4_main
    xor cx, cx
    call OSAPI_FSX_RUN
    jnc .back
    mov byte [fp4_res], 'N'
.back:
    pop si
    push si
    mov bx, si
    call OSAPI_WM_CLIP_SET
    jc .r
    call fp4_paint
.r:
    pop si
    ret

; =============================================================================
; fp4_main - the bracket: DS = CS = ours, SI = the window, ES = KERNEL_SEG.
; No mode is set: the desktop stays on the glass and nothing here draws.
; =============================================================================
fp4_main:
    push es
    cld
    mov si, fp4_pars            ; the five blobs' paragraphs -> their segments
    mov di, fp4_segs
    mov cx, 5
.seg:
    lodsw
    push cx
    push si
    push di
    mov dx, ds
    xor cx, cx
    mov bl, SEG_SUB
    call OSAPI_SEG
    pop di
    pop si
    pop cx
    jc fp4_fail
    mov [di], dx
    inc di
    inc di
    loop .seg
    mov ax, [fp4_segs]
    call fs_open
    mov byte [fp4_res], 'K'
    mov al, [fs_arm]
    mov [fp4_arm0], al
    call fp4_clk0               ; (silent until a song is asked for: the
                                ; first one then finds the chip untouched)
fp4_frame:
    call fp4_wait               ; the frame's period, off the PIT
    mov ah, 1
    int 16h
    jz .snd
    xor ah, ah
    int 16h
    cmp al, 27
    je fp4_out
    call fp4_key
.snd:
    mov ax, [fp4_period]
    xor dx, dx
    call fs_frame
fp4_done:
    inc word [fp4_fno]
    add word [fp4_frames], 1
    adc word [fp4_frames + 2], 0
    jmp short fp4_frame
fp4_fail:
    mov byte [fp4_res], 'F'
    pop es
    ret
fp4_out:
    call fs_close
    pop es
    ret

; fp4_play - AL = a song, 1 - 4 (0: none), from its top; the frame count and
; the clock's remainder from zero, so frame N of a song is the model's frame N
fp4_play:
    mov [fp4_song], al
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov dx, [fp4_segs + bx]     ; (song 0 reads the bank's: unused below)
    or ax, ax
    jnz .s
    xor dx, dx
.s:
    call fs_song
    xor ax, ax
    mov [fs_acc], ax
    mov [fp4_fno], ax
    ret

; fp4_key - AL = a typed key
fp4_key:
    cmp al, '0'
    jb .sym
    cmp al, '4'
    ja .sym
    sub al, '0'
    jmp short fp4_play
.sym:
    cmp al, '+'
    je .up
    cmp al, '='
    je .up
    cmp al, '-'
    je .down
    or al, 20h
    cmp al, 's'
    je .arm
    cmp al, 'f'
    je .fps
    cmp al, 'x'
    je .x
    cmp al, 'z'
    je .z
    ret
.up:
    cmp byte [fp4_vol], 15
    jae .r
    inc byte [fp4_vol]
    jmp short .vol
.down:
    cmp byte [fp4_vol], 0
    je .r
    dec byte [fp4_vol]
.vol:
    mov al, [fp4_vol]
    jmp fs_vol
.x:
    xor ax, ax
    jmp short .fx
.z:
    mov ax, 1
.fx:
    xor dx, dx
    jmp fs_sfx
.fps:
    mov bl, [fp4_fpsi]
    inc bx
    cmp bl, 4
    jb .f
    xor bl, bl
.f:
    mov [fp4_fpsi], bl
    xor bh, bh
    shl bx, 1
    mov ax, [fp4_periods + bx]
    mov [fp4_period], ax
.r:
    ret
.arm:                           ; the other arm: closed, opened again
    call fs_close
    mov al, FS_M_SPK
    cmp byte [fp4_arm0], FS_A_FM
    je .a
    mov al, FS_M_AUTO
.a:
    mov [fs_mode], al
    mov ax, [fp4_segs]
    call fs_open
    mov al, [fs_arm]
    mov [fp4_arm0], al
    xor al, al                  ; (no song: the next one asked for starts on
    jmp fp4_play                ; a chip nothing has been written to)

; -----------------------------------------------------------------------------
; the frame's clock: PIT channel 0, latched and read (ffeng.asm's ffe_clk,
; Bonanza's bz_clk_sample). The count runs DOWN 65,536 a tick, so last - now,
; in 16 bits, is the counts since the last sample across one reload.
; -----------------------------------------------------------------------------
; fp4_pit - AX = the count now.  Clobbers nothing else
fp4_pit:
    pushf
    cli
    xor al, al
    out 43h, al                 ; latch channel 0
    in al, 40h
    mov ah, al
    in al, 40h
    xchg al, ah
    popf
    ret

fp4_clk0:
    call fp4_pit
    mov [fp4_last], ax
    mov word [fp4_due], 0
    ret

; fp4_wait - spin until a frame's period has passed since the last frame was
; due (the remainder carried: the frames do not drift)
fp4_wait:
    call fp4_pit
    mov bx, [fp4_last]
    mov [fp4_last], ax
    sub bx, ax                  ; counts since the last sample
    add bx, [fp4_due]
    jc .over                    ; (more than a tick's worth owed: a stall)
    mov [fp4_due], bx
    cmp bx, [fp4_period]
    jb fp4_wait
    sub bx, [fp4_period]
    mov [fp4_due], bx
    ret
.over:
    mov word [fp4_due], 0
    inc word [fp4_stalls]
    ret

; --- the game's sound module, as the spine will include it -----------------------
%assign FP4_NBSS 0
%macro FSVAR 2
    %1 equ os88_image_end + FP4_NBSS
    %assign FP4_NBSS FP4_NBSS + (%2)
%endmacro
%include "ffsnd.inc"

; --- data ---------------------------------------------------------------------
fp4_periods: dw 2 * 17025, 2 * 19908, 2 * 23465     ; FFK_REFP x 2: VGA, CGA, Hercules
            dw 17025                                ; ...and EVERY refresh of the VGA
fp4_pars:   dw (fp4_b_snd - $$) >> 4, (fp4_b_m0 - $$) >> 4, (fp4_b_m1 - $$) >> 4
            dw (fp4_b_m2 - $$) >> 4, (fp4_b_m3 - $$) >> 4

; what the host reads back and pokes (in the image, so the map names them)
fp4_frames: dd 0                    ; frames since Enter
fp4_fno:    dw 0                    ; frames since the song's top
fp4_period: dw 2 * 17025            ; the frame, PIT counts
fp4_stalls: dw 0                    ; frames the clock found over a tick late
fp4_last:   dw 0
fp4_due:    dw 0
fp4_segs:   times 5 dw 0            ; the bank's segment, then the four songs'
fp4_song:   db 0
fp4_fpsi:   db 0
fp4_vol:    db 15
fp4_arm0:   db 0
fp4_res:    db '?'                  ; K ran, N no bracket, F a segment refused

fp4_tpl:
    dw 120, 90, FP4_CONT_W + 2, FP4_CONT_H + TITLE_H + 2
    dw fp4_ttl, fp4_cls
    OS88_CLASS fp4_cls, 0, PAINT, fp4_paint, ONKEY, fp4_onkey
fp4_ttl:    db 'Flipper probe 4', 0
fp4_legend: dw fp4_l1, fp4_l2, fp4_l3, fp4_l4, 0
fp4_l1:     db 'Enter, then a song. Esc ends.', 0
fp4_l2:     db '1-4 the song   0 stop   S AdLib/speaker', 0
fp4_l3:     db 'F 35/30/25/70 a second  X Z an effect', 0
fp4_l4:     db '+ - the volume', 0

; --- the parts, a paragraph-aligned blob each -------------------------------------
    align 16, db 0
fp4_b_snd:  incbin "EHSND.BIN"
    align 16, db 0
fp4_b_m0:   incbin "EHM0.BIN"
    align 16, db 0
fp4_b_m1:   incbin "EHM1.BIN"
    align 16, db 0
fp4_b_m2:   incbin "EHM2.BIN"
    align 16, db 0
fp4_b_m3:   incbin "EHM3.BIN"

    align 2, db 0
FSVAR fp4_wx, 2
FSVAR fp4_wy, 2
    FS_VARS
    OS88_BSS FP4_NBSS + 4
    OS88_IMAGE_END
