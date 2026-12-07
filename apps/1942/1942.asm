; Native 1942 remake for os8088. SPEC 101; no NES CPU interpreter.
%include "os88api.inc"
OS88_HEADER '1942', n_entry, 1 | OS88_F_PARTS, OS88_STACK_256 | OS88_HIGH | OS88_HIGHMEM
OS88_ICON16
    dw 0x0180,0x0990,0x1db8,0x1db8,0x1db8,0x7ffe,0xffff,0x1ff8
    dw 0x1db8,0x1998,0x1998,0x1998,0x1998,0x1ff8,0x0990,0x0180
    dw 0x0180,0x0990,0x1db8,0x1db8,0x1db8,0x7ffe,0xffff,0x1ff8
    dw 0x1db8,0x1998,0x1998,0x1998,0x1998,0x1ff8,0x0990,0x0180
OS88_ICON16_END
; Every graphics bank, scene and the sampled effects are PARTS of this file
; (SPEC.md 101.2, 20.12), each fetched only when its adapter is on the glass -
; they were twelve sidecar files beside the package. Nothing asks op_lazyok:
; a refused fetch is the asset error n_exclusive already reports.
%define OP_NO_LAZYOK
%include "os88parts.inc"
%macro SAVE 0
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
%endmacro
%macro RESTORE 0
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
%endmacro

n_entry:
    call op_load                    ; SI is the kernel's: the name, FIRST.
                                    ; Every part is lazy, so this is the copy
    mov ax, N_CANVAS_KB * 64             ; The sprite banks are fetched on the way
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P            ; into fullscreen and dropped on the way
    jc .out                         ; out (n_loadgfx, n_dropgfx), so the
    mov [n_canvas], dx              ; desktop holds the canvas and nothing else
    mov ax, n_canvasmv              ; ...and on the desktop it MOVES (SPEC.md
    call OSAPI_MEM_MOVABLE          ; 101.2.1): n_launch pins it for the bracket
    xor si, si                      ; The draw tables, into bss: n_yv[y] =
    xor bx, bx                      ; y*80 and n_yc[y] = (y*5/6)*80 for the 240
    xor dx, dx                      ; rows, n_xc[x] = x*5/4 for 256 columns.
.tab:                               ; SI = 2i, BX = 80i, DX = 5i
    mov ax, dx
    shr ax, 1
    shr ax, 1
    mov [n_xc+si], ax
    cmp si, 480
    jae .col
    mov [n_yv+si], bx
    mov ax, dx                      ; 5i < 1,200, so 5i/6 fits AL
    mov cl, 6
    div cl
    mov cl, 80
    mul cl
    mov [n_yc+si], ax
.col:
    add bx, 80
    add dx, 5
    inc si
    inc si
    cmp si, 512
    jb .tab
    mov si, n_tpl
    call OSAPI_WM_CREATE            ; ...and AL = the class slots this kernel
    jc .out                         ; dispatches (SPEC.md 11.104): no timer on
    cmp al, WC_ONTIMER + 1          ; kern_small, so the front end is static
    sbb al, al                      ; there (n_frontstatic 1)
    neg al
    mov [n_frontstatic], al
    mov [n_win], bx
    OS88_REGION_MOVABLE
    mov si,n_pref
    call OSAPI_WM_PREFER
    call OSAPI_GET_TICKS
    or ax, 1
    mov [n_seed], ax
    mov byte [n_sound], 1
    mov word [n_players],1
    call n_new
    mov byte [n_state], 0
    call n_frontprepare
    mov bx, [n_win]
    clc
.out:
    ret

; n_canvasmv - the canvas's relocation proc (SPEC.md 66.2, 101.2.1): it is a
; 64KB wall on the desktop, which holds nothing else of ours. ONE WORD names
; it - every reader loads [n_canvas] into ES or DS where it uses it, and the
; one claim the desktop side makes with the canvas in hand (n_frontload's
; scratch, kern_mega only) reloads it after. Inside the bracket the scenes,
; the banks and the ring are claimed while ES holds it, so there it is
; PINNED (n_launch), and this is never called
n_canvasmv:
    mov [n_canvas], dx
    ret

; n_canvasdecl - AX = the canvas's proc, or 0 to pin it. Preserves all but
; the flags
n_canvasdecl:
    push dx
    mov dx, [n_canvas]
    call OSAPI_MEM_MOVABLE
    pop dx
    ret

n_paint:
    call n_pushall
    call n_frontpaint
    cmp byte [n_abon],0
    je .out
    mov bx,[n_win]
    mov si,n_ablines
    call os88ui_about_d
.out:
    jmp n_popall
n_about:
    call n_pushall
    mov byte [n_abon],1
    mov si, n_ablines
    call os88ui_about
    jmp n_popall
; Shared SAVE/RESTORE for routines off the per-sprite and per-frame paths:
; "call n_pushall" at entry, "jmp n_popall" for RESTORE+ret. The frame is
; SAVE's to the word, built under the return address on the stack itself: it
; used to park that address in a word written through CS, which kern_mega
; completes with a fault on every call (KERN-MEGA-PLAN item 56). Flags kept.
n_pushall:
    ; STKBALANCE-NET: +8 - banks SAVE's eight words on the CALLER's stack; n_popall pops them
    push bp                         ; [ret][bp]
    mov bp,sp
    xchg ax,[bp+2]                  ; [ax][bp], AX = the return address
    xchg bx,[bp]                    ; [ax][bx], BX = the caller's BP
    push cx
    push dx
    push si
    push di
    push bx                         ; ...BP, where SAVE puts it
    push es
    push ax
    mov ax,[bp+2]
    mov bx,[bp]
    mov bp,[bp-10]
    ret
n_popall:                           ; RESTORE, spelled out so the stack
    pop es                          ; walk sees n_pushall's eight words go
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%include "front.inc"

n_exclusive:
    mov byte [n_infs], 1
    call n_joyfind                  ; the stick, once (SPEC.md 101.7)
    ; Drain/release the launcher key before the mode switch masks IRQ1.
.release:
    mov al, KSC_ENTER
    call OSAPI_KEY_DOWN
    jc .waitrelease
    mov al, 21h                     ; F
    call OSAPI_KEY_DOWN
    jc .waitrelease
    mov al,KSC_SPACE
    call OSAPI_KEY_DOWN
    jnc .mode
.waitrelease:
    mov al, FSXW_FRAME
    call OSAPI_FSX_WAIT
    jmp .release
.mode:
    mov dl, [n_fskind]              ; the target's kind, banked by n_launch on
    mov byte [n_cga], 0             ; the desktop (SPEC.md 101.2.2)
    mov byte [n_mcga], 0
    mov al, FSXM_MODEX
    cmp dl, VID_VGA
    je .set
    mov al, FSXM_CGA320
    mov byte [n_cga], 1
    cmp dl, VID_MCGA
    jne .set
    mov byte [n_mcga], 1            ; MCGA: the CGA engine over a RAM ring (SPEC.md 101.1.1)
.set:
    push ds
    pop es
    mov di, n_fsi
    call OSAPI_FSX_MODE
    jc n_failed
    cmp byte [n_mcga], 0
    je .noring
    mov ax, 16 * 64                 ; no 6845 wrap and no start address: the ring the
    mov bl, MEMP_CLAIM              ; engine writes is 16KB of RAM (n_fsxroom priced it)
    call OSAPI_MEM_P
    jc n_nomem
    mov [n_ringseg], dx
.noring:
    call n_palette
    call n_loading
    call n_audio_open
    call n_loadgfx
    jc n_assetfailed
    mov word [n_scene], 0ffffh
    call n_scenecheck
    jc n_assetfailed
    ; Graphics I/O and time on the desktop are not sequencer time.
    call OSAPI_GET_TICKS
    mov [n_audiotick],ax
n_loop:
    call OSAPI_GET_TICKS
    mov [n_frametick],ax
    mov ah, 1
    int 16h
    jz .frame
    xor ah, ah
    int 16h
    cmp al, 27
    je n_exit
    or al, 20h
    cmp al, 'f'
    je n_exit
    cmp al, 'm'
    jne .notmute
    xor byte [n_sound], 1
    call n_audio_quiet
.notmute:
    cmp al, 'c'
    jne .notpal
    inc byte [n_profile]
    cmp byte [n_profile], 3
    jb .pal
    mov byte [n_profile], 0
.pal:
    call n_palette
.notpal:
    cmp al, 'p'
    jne .notpause
    cmp byte [n_state], 1
    jne .notpause
    xor byte [n_paused], 1
    call n_audio_quiet
    call n_refresh
.notpause:
    cmp byte [n_state],0
    jne .selected
    cmp al,'1'
    je .one
    cmp al,'2'
    jne .selected
    mov word [n_players],2
    call n_refresh
    jmp n_loop
.one:
    mov word [n_players],1
    call n_refresh
    jmp n_loop
.selected:
    cmp al, 'n'
    je .new
    ; OR 20h changed CR to 2Dh.
    cmp al, 2dh
    jne n_loop
    cmp byte [n_state], 1
    jne .new
    cmp word [n_flightphase],3
    jne .unpause
    mov word [n_flightphasetime],0
.unpause:
    mov byte [n_paused], 0
    call n_refresh
    jmp n_loop
.new:
    call n_new
    call n_refresh
    jmp n_loop
.frame:
    call n_scenecheck
    jc n_assetfailed
    cmp byte [n_state], 1
    jne .present
    cmp byte [n_paused], 0
    jne .present
    call n_erase
    call n_update
    call n_draw
    cmp byte [n_state], 1
    je .present
    call n_refresh
.present:
    call n_audio
    call n_present
n_frame_end:
    call n_waitframe
    jmp n_loop
n_waitframe:
    ; Cap simulation at the 18.2 Hz system clock, even under FASTTICK's
    ; 54.6 Hz IRQ0. Recheck after every yield; one sub-tick is not a frame.
    ; A busy XT that already crossed a tick proceeds without extra delay
    ; or catch-up updates. Equality also handles the 16-bit tick wrap.
    call OSAPI_GET_TICKS
    cmp ax,[n_frametick]
    jne .out
    mov al, FSXW_FRAME
    call OSAPI_FSX_WAIT
    jmp n_waitframe
.out:
    ret
n_failed:
    mov byte [n_error], 1
    jmp n_exit
n_nomem:
    mov byte [n_error], 3
    jmp n_exit
n_assetfailed:
    mov byte [n_error], 2
n_exit:
    call n_audio_close
    call n_dropgfx
    mov byte [n_infs], 0
    ret

n_tpl: dw 52,32,452,284,n_title,n_cls
    OS88_CLASS n_cls, 0, PAINT, n_paint, ONKEY, n_key, ONCLICK, n_click, \
               ABOUT, n_about, ONTIMER, n_fronttimer
OS88_PREFER n_pref,452,284,452,284,452,154
n_title: db '1942',0
n_errmsg: db 'Fullscreen requires a VGA or CGA display.',0
n_asseterr: db 'The 1942 graphics could not be loaded.',0
n_memerr: db 'Not enough memory for the 1942 graphics.',0
n_ablines: dw n_title,n_credit,n_credit2,n_credit3,n_credit4,0
n_credit: db 'Native remake for os8088',0
n_credit2: db '1942 original game: Capcom (1985)',0
n_credit3: db 'Original art / native VGA and CGA sprites',0
n_credit4: db 'Ported by Jorge Gonzalez',0
n_hud: db '000000  L3 R3  STAGE 01',0
n_msgselect: db '1 OR 2 PLAYERS    1',0
n_msgtitle: db '1 9 4 2',0
n_msgstart: db 'ENTER TO TAKE OFF',0
n_msghint: db 'SPACE FIRES  X ROLLS',0
n_msgover: db 'GAME OVER',0
n_msgwin: db 'MISSION COMPLETE',0
n_msgnew: db 'N FOR A NEW GAME',0
n_msgpause: db 'PAUSED',0
n_msgresume: db 'P TO RESUME',0
%include "1942art.inc"
%include "video.inc"
%include "game.inc"
%include "campaign.inc"
%include "motion.inc"
%include "scroll.inc"
; -----------------------------------------------------------------------------
; THE STICK (SPEC.md 101.7, 137.8): ADDS 8-way flight (stick A), fire (its
; button 1) and the roll (button 2) to the keys, which all keep working.
; n_joyfind - once per flight: is a DRVC_JOY driver attached?
; n_joyread - once per frame: [n_jd] = JOYD_*, [n_jb] = buttons held (both 0
;             with no driver or no answer). Preserves every register
; -----------------------------------------------------------------------------
n_joyfind:
    push ax
    push cx
    push dx
    mov byte [n_jok], 0
    call joy_find
    jc .r
    mov byte [n_jok], 1
.r:
    pop dx
    pop cx
    pop ax
    ret

n_joyread:
    push ax
    push bx
    push cx
    mov word [n_jd], 0              ; (n_jd and n_jb: adjacent bytes)
    cmp byte [n_jok], 0
    je .r
    xor al, al
    call joy_read
    jc .r
    mov [n_jd], cl
    mov [n_jb], bl
.r:
    pop cx
    pop bx
    pop ax
    ret

%define OS88UI_ABOUT
%define OS88UI_NOBTN
%include "os88ui.inc"
%include "os88joy.inc"
%include "os88fsxw.inc"             ; fsxw_pick (SPEC.md 53.1.2.1)
%assign NBSS OP_BSS                 ; the parts standard's bss comes first
%macro VAR 2
    %1 equ os88_image_end + NBSS
    %assign NBSS NBSS + %2
%endmacro
VAR n_abon,1
VAR n_jd,1                          ; the stick: JOYD_* (SPEC.md 101.7)
VAR n_jb,1                          ;   ...its buttons held (adjacent: n_jd)
VAR n_jok,1                         ;   ...a driver is attached
VAR n_frontstatic,1
VAR n_frontready,2
VAR n_frontband,2
VAR n_frontx,2
VAR n_fronty,2
VAR n_frontscale,1
VAR n_frontkind,1
VAR n_frontwant,1
VAR n_fronthelp,1
VAR n_frontlbl,1
VAR n_labels,4*N_FRONT_LABEL       ; the four rendered menu labels (101.5)
VAR n_canvas,2
VAR n_win,2
VAR n_seed,2
VAR n_error,1
VAR n_infs,1
VAR n_cga,1
VAR n_mcga,1                         ; 1 = MCGA (n_cga is 1 too): B800 is presented from n_ringseg
VAR n_mscr,1                         ; this frame scrolled (or is whole): present the ring's window
VAR n_ringseg,2                      ; the MCGA's 16KB ring claim (101.1.1)
VAR n_rbase,2                        ; n_rectpass: the ring offset base and the segment it writes
VAR n_rdst,2
VAR n_fskind,1                       ; the full-screen target's kind (n_launch)
VAR n_fsdisp,1                       ; ...and its display, FSX_RUN's CH
VAR n_profile,1
VAR n_sound,1
VAR n_state,1
VAR n_paused,1
VAR n_fsi,FSI_SIZE
VAR n_px,2
VAR n_py,2
VAR n_lives,2
VAR n_rolls,2
VAR n_roll,2
VAR n_xheld,1
VAR n_grace,2
VAR n_fire,2
VAR n_weapon,2
VAR n_scorelo,2
VAR n_scorehi,2
VAR n_stage,2
VAR n_spawned,2
VAR n_spawnwait,2
VAR n_enemyfirecount,2
VAR n_bigfirecount,2
VAR n_burstleft,2
VAR n_burstwait,2
VAR n_burstptr,2
VAR n_burstangle,2
VAR n_burstperiod,2
VAR n_frames,2
VAR n_bossmade,1
VAR n_huddirty,1
VAR n_enemies,12*ESIZE
VAR n_shots,16*4
VAR n_bullets,16*8
VAR n_blasts,8*6
VAR n_pickx,2
VAR n_picky,2
VAR n_islandy,2
VAR n_wavey,2
; Native renderer scratch and per-page damage lists. *N_ROM: cartridge-route
; state, zero bytes (an alias) in the original-art build that never uses it.
VAR n_graphics,2
VAR n_graphics2,2
VAR n_graphicsc,2                  ; ...the two banks' CODE selectors
VAR n_graphics2c,2
VAR n_scene,2
VAR n_bank,2
VAR n_page,2
VAR n_drawbase,2
VAR n_background,1
VAR n_rendered,1
VAR n_savedbase,2
VAR n_counts,4
VAR n_oldcount,2
VAR n_rects,3072
VAR n_origin,2
VAR n_width,2
VAR n_height,2
VAR n_phase,2
VAR n_cacheptr,2
VAR n_compiled,1
VAR n_blitptr,4
VAR n_record,2
VAR n_vorigin,2
VAR n_scroll,2
VAR n_worldy,2*N_ROM
VAR n_worldpage,2*N_ROM
VAR n_scrollstage,2
VAR n_ringstart,2
VAR n_ringend,2
VAR n_ringbytes,2
VAR n_worldheight,2
VAR n_scanline,256*N_ROM
VAR n_rowmap,2*N_ROM
VAR n_rowtile,2*N_ROM
VAR n_rowhalf,2*N_ROM
VAR n_cacheend,2
VAR n_cachestart,2
VAR n_rowdest,2*N_ROM
VAR n_rowrepeat,2
VAR n_toprow,2*N_ROM
VAR n_toppage,2*N_ROM
VAR n_logicalrow,2*N_ROM
VAR n_cgastart,2
VAR n_prepare,1
VAR n_damagevalid,1
VAR n_damagecount,2
VAR n_damageend,2
VAR n_spans,400
VAR n_vbases,4
VAR n_vscrolls,4
VAR n_shift,2
VAR n_showbase,2
VAR n_spriteid,2
VAR n_spriteseg,2
VAR n_players,2
VAR n_activeplayer,2
VAR n_playersave,36
VAR n_flightphase,2
VAR n_flightphasetime,2
VAR n_distance,2
VAR n_routefrac,2
VAR n_scrollfrac,2
VAR n_scrollrows,2
VAR n_endclear,2
VAR n_entryseq,2
VAR n_motion,12*24
VAR n_event,2
VAR n_waveslive,192
VAR n_orangewave,16
VAR n_kills,2
VAR n_picktype,2
VAR n_wings,2
VAR n_percent,2
VAR n_percentbonus,4
VAR n_rollbonus,2
VAR n_nextlife,2
VAR n_secretkills,2
VAR n_secretlimit,2
VAR n_highlo,2
VAR n_highhi,2
VAR n_extended,2
VAR n_bosslive,1
VAR n_rebuild,1
VAR n_musicptr,2
VAR n_musicwait,2
VAR n_musicfreq,2
VAR n_musicsent,2
VAR n_effectptr,2
VAR n_effectwait,2
VAR n_effectfreq,2
VAR n_effectsent,2
VAR n_audiofm,1
VAR n_pcmseg,2
VAR n_pcmactive,1
VAR n_pcmhandle,1
VAR n_pcmflags,1
VAR n_pcmlen,2
VAR n_pcmpri,1
VAR n_pcmpending,1
VAR n_tonesent,2
VAR n_audiotick,2
VAR n_frametick,2
VAR n_audioelapsed,2
VAR n_yv,480                         ; built by n_entry (were 1942art.inc's)
VAR n_yc,480
VAR n_xc,512
OS88_BSS NBSS
OS88_IMAGE_END
