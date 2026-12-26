; =============================================================================
; os8088 - tests/ffprobe/ffp4.asm
;
; FFP4: Floppy Flipper's SOUND probe. NEVER shipped and not a suite row:
; tests/ffprobe/ffp4.py builds it onto a scratch floppy and drives it.
;
; It plays Event Horizon's songs, cut-ins, stings and effects through
; apps/flipper/ffsnd.inc - the game's own sound module, included as the
; engine's spine includes it - at the GAME's frame pacing: a frame is two
; refreshes of the card (FLIPPER-SPEC 8.1), 34,050 PIT counts on the VGA (35
; a second), 39,816 on the CGA (30) and 46,930 on the Hercules (25), and
; fs_frame is called once a frame with exactly that period, as the engine
; calls it with ffe_per. There is no display here to wait on, so the frame
; is paced off PIT channel 0's count (read, never programmed: ffe_clk's way,
; bz_clk_sample's) and each frame is handed its NOMINAL period, which is what
; a frame locked to the retrace measures. The sequencer's state at frame N
; is then a pure function of N, and the host holds it to tools/ffmusic.py's
; model.
;
; A SCRIPT. The host can write a list of calls into fp4_script - five bytes
; each: the frame (a word, counted from the script's start), an operation
; (FP4_OP_*), and two arguments - and set fp4_srun; the probe then makes
; each call just before that frame's fs_frame. That is how a recorded play
; session's events, a cut to a mode's music and back, and "every effect
; twice" are played to the frame, and compared with the model.
;
; The bank and the songs are tools/ffmusic.py's parts, INCLUDED in this image
; a paragraph-aligned blob each and reached through OSAPI_SEG's SEG_SUB (no
; segment arithmetic: kern_mega's rule). The game carries them in its table
; file instead.
;
; Keys in the bracket (int 16h, the BIOS's typed keys):
;   1 - 9   song 1 - 9 at once, from its top (3 is Gravity Well; 5 - 9 the
;           modes' cut-ins)                0   the music stops
;   C       fs_cut to the next mode's cut-in, at the bar, holding this song
;   B       fs_back, at the bar          G   the Singularity's music (fs_cut)
;   Q W E R T Y   a sting (fs_sting): mode start, mode end, jackpot, lock,
;           ball lost, game over         A   the attract loop
;   X       the bumper's effect          Z   the drain's
;   S       the arm: AdLib <-> speaker (closes and opens again, silent
;           until a song is asked for)
;   F       the frame: 35 -> 30 -> 25 a second -> 70 (fs_frame at every
;           refresh of the VGA)
;   P       pause / resume (fs_pause, fs_resume)
;   + -     the music's volume            Esc leaves
; =============================================================================

%include "os88api.inc"
%include "drivers/sound/sndpkg.inc"
%include "ffsndgen.inc"         ; (build/ffp/: the songs' and the effects' numbers)

    OS88_HEADER 'FFP4', fp4_entry

FP4_CONT_W  equ 340
FP4_CONT_H  equ 66
FP4_NSONG   equ FS_NSONG        ; fp4_segs: the bank, then the songs 1 .. FP4_NSONG
FP4_SMAX    equ 700             ; script entries
FP4_OP_SONG equ 0               ; a = the song (0 stop): fs_song
FP4_OP_CUT  equ 1               ; a = the song, b = FSC_ flags: fs_cut
FP4_OP_BACK equ 2               ; b = FSC_ flags: fs_back
FP4_OP_STING equ 3              ; a = the song: fs_sting
FP4_OP_SFX  equ 4               ; a = the effect, b = its strength: fs_sfx
FP4_OP_VOL  equ 5               ; a = the volume: fs_vol
FP4_OP_SFXP equ 6               ; a = the effect, b = a priority: fs_sfx
FP4_OP_PAUSE equ 7              ; fs_pause
FP4_OP_RESUME equ 8             ; fs_resume
FP4_OP_FIT  equ 9               ; a = the fitting: [fs_fit] (tests/flipper/ffk3.py's)
FP4_OP_HANG equ 10              ; a = sub-ticks: fs_hang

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
    mov si, fp4_pars            ; the blobs' paragraphs -> their segments
    mov di, fp4_segs
    mov cx, FP4_NSONG + 1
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
    jz .scr
    xor ah, ah
    int 16h
    cmp al, 27
    je fp4_out
    call fp4_key
.scr:
    cmp byte [fp4_srun], 0
    je .snd
    call fp4_scr
.snd:
    mov ax, [fp4_period]
    xor dx, dx
    call fs_frame
fp4_done:
    inc word [fp4_fno]
    inc word [fp4_sfn]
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

; fp4_seg - AL = a song, 1 .. FP4_NSONG (0: none) -> DX = its segment (0 none).
; Clobbers AX, BX
fp4_seg:
    xor dx, dx
    or al, al
    jz .r
    cmp al, FP4_NSONG
    ja .r
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov dx, [fp4_segs + bx]
.r:
    ret

; fp4_play - AL = a song (0: none), from its top; the frame count and the
; clock's remainder from zero, so frame N of a song is the model's frame N
fp4_play:
    mov [fp4_song], al
    call fp4_seg
    call fs_song
    xor ax, ax
    mov [fs_acc], ax
    mov [fp4_fno], ax
    ret

; fp4_scr - the script: every entry whose frame is this one, in order.
; An entry is dw frame / db op, a, b; frame 0FFFFh ends it.
fp4_scr:
    mov si, [fp4_sptr]
.e:
    mov ax, [fp4_script + si]
    cmp ax, 0FFFFh
    je .end
    cmp ax, [fp4_sfn]
    jne .out
    mov cl, [fp4_script + si + 2]   ; CL = the op
    mov ax, [fp4_script + si + 3]   ; AL = a, AH = b
    add si, 5
    push si
    mov ch, ah                  ; CH = b
    cmp cl, FP4_OP_SFX
    je .sfx
    cmp cl, FP4_OP_SFXP
    je .sfxp
    cmp cl, FP4_OP_VOL
    je .vol
    cmp cl, FP4_OP_BACK
    je .back
    cmp cl, FP4_OP_PAUSE
    je .pause
    cmp cl, FP4_OP_RESUME
    je .resume
    cmp cl, FP4_OP_FIT
    je .fit
    cmp cl, FP4_OP_HANG
    je .hang
    call fp4_seg                ; DX = the song's segment
    cmp cl, FP4_OP_CUT
    je .cut
    cmp cl, FP4_OP_STING
    je .sting
    call fs_song
    jmp short .next
.cut:
    mov al, ch
    call fs_cut
    jmp short .next
.sting:
    call fs_sting
    jmp short .next
.back:
    mov al, ch
    call fs_back
    jmp short .next
.vol:
    call fs_vol
    jmp short .next
.fit:
    mov [fs_fit], al
    jmp short .next
.hang:
    xor ah, ah
    mov dx, ax
    call fs_hang
    jmp short .next
.pause:
    call fs_pause
    jmp short .next
.resume:
    call fs_resume
    jmp short .next
.sfx:
    mov dl, ch
    xor dh, dh
    xor ah, ah
    call fs_sfx
    jmp short .next
.sfxp:
    xor dx, dx
    call fs_sfx                 ; (AH = b: the priority)
.next:
    pop si
    jmp .e
.end:
    mov byte [fp4_srun], 0
.out:
    mov [fp4_sptr], si
    ret

; fp4_key - AL = a typed key
fp4_key:
    cmp al, '0'
    jb .sym
    cmp al, '9'
    ja .sym
    sub al, '0'
    jmp fp4_play
.sym:
    cmp al, '+'
    je .up
    cmp al, '='
    je .up
    cmp al, '-'
    je .down
    or al, 20h
    mov si, fp4_stkeys          ; a sting's key?
    mov cx, 6
.st:
    cmp al, [si]
    je .sting
    inc si
    loop .st
    cmp al, 's'
    je .arm
    cmp al, 'f'
    je .fps
    cmp al, 'x'
    je .x
    cmp al, 'z'
    je .z
    cmp al, 'c'
    je .cut
    cmp al, 'b'
    je .back
    cmp al, 'g'
    je .sing
    cmp al, 'a'
    je .attr
    cmp al, 'p'
    je .pause
    ret
.pause:                         ; pause, or on again
    cmp byte [fs_paus], 0
    jne .pres
    jmp fs_pause
.pres:
    jmp fs_resume
.sting:
    mov ax, si
    sub ax, fp4_stkeys
    add al, FS_SONG_SSTART + 1
    call fp4_seg
    jmp fs_sting
.cut:                           ; the next mode's cut-in, at the bar, held
    mov al, [fp4_mode]
    inc ax
    cmp al, 5
    jb .c1
    xor al, al
.c1:
    mov [fp4_mode], al
    add al, FS_SONG_MDILATE + 1
.c2:
    call fp4_seg
    mov al, FSC_BAR | FSC_HOLD
    jmp fs_cut
.sing:
    mov al, FS_SONG_MSINGUL + 1
    jmp short .c2
.back:
    mov al, FSC_BAR
    jmp fs_back
.attr:
    mov al, FS_SONG_ATTRACT + 1
    jmp fp4_play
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
    mov ax, FSX_BUMP
    jmp short .fx
.z:
    mov ax, FSX_DRAIN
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
fp4_pars:   dw (fp4_b_snd - $$) >> 4
%assign FP4_I 0
%rep FP4_NSONG
            dw (fp4_b_m %+ FP4_I - $$) >> 4
 %assign FP4_I FP4_I + 1
%endrep
fp4_stkeys: db 'qwerty'             ; the stings' keys, in the manifest's order

; what the host reads back and pokes (in the image, so the map names them)
fp4_frames: dd 0                    ; frames since Enter
fp4_fno:    dw 0                    ; frames since the song's top
fp4_period: dw 2 * 17025            ; the frame, PIT counts
fp4_stalls: dw 0                    ; frames the clock found over a tick late
fp4_last:   dw 0
fp4_due:    dw 0
fp4_sfn:    dw 0                    ; frames since the script's start
fp4_sptr:   dw 0                    ; the script's next entry, an offset in fp4_script
fp4_srun:   db 0                    ; 1: the script runs
fp4_mode:   db 4                    ; the last mode C cut to (0 - 4)
fp4_segs:   times FP4_NSONG + 1 dw 0 ; the bank's segment, then the songs'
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
fp4_legend: dw fp4_l1, fp4_l2, fp4_l3, fp4_l4, fp4_l5, 0
fp4_l1:     db 'Enter, then a song. Esc ends.', 0
fp4_l2:     db '1-9 song (3 Gravity Well, 5-9 modes)  0 stop', 0
fp4_l3:     db 'C cut to a mode  B back  G singularity', 0
fp4_l4:     db 'QWERTY stings  A attract  X Z effects', 0
fp4_l5:     db 'S AdLib/speaker  F frames  P pause  + -', 0

; --- the parts, a paragraph-aligned blob each -------------------------------------
    align 16, db 0
fp4_b_snd:  incbin "EHSND.BIN"
%include "ffp4blobs.inc"        ; (ffp4.py writes it: fp4_b_m<n>: incbin "EHM<n>.BIN", aligned)

    align 2, db 0
FSVAR fp4_wx, 2
FSVAR fp4_wy, 2
FSVAR fp4_script, 5 * FP4_SMAX + 2
    FS_VARS
    OS88_BSS FP4_NBSS + 4
    OS88_IMAGE_END
