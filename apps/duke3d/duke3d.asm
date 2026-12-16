; =============================================================================
; os8088 - apps/duke3d/duke3d.asm (SPEC.md 144)
;
; Duke Nukem 3D (chocolate_duke3D) for kern_mega on 386+ machines.
;
; Host 16-bit protected-mode package (OS88_HIGH | OS88_HIGHMEM) that:
;   1. Verifies kern_mega (CPU_F_PM) + 386+ CPU (CPU_386) and refuses cleanly
;      otherwise (SPEC.md 20.18, 47).
;   2. Claims a contiguous non-bridged pool block above 1MB via OSAPI_MEM_HUGE
;      (HUGE_NOBRIDGE, 5.5..16 MB) and wraps it in a 32-bit flat LDT pair via
;      OSAPI_SEG SEG_FLAT32 (SPEC.md 50.6.11, 144.2).
;   3. Loads DUKE32.BIN at flat offset 0x1000, zeroes BSS, and discovers
;      DUKE3D.GRP (or OSAPI_ARG_FILE).
;   4. Runs Duke3D either inside a 320x200 desktop window (VESA 8bpp BLITD,
;      VGA/EGA 4bpp Bayer-dithered BLIT4, or 1bpp Bayer-dithered BLIT1) or in
;      fullscreen VGA Mode 13h (320x200x256 via OSAPI_FSX_RUN + FSXM_VGA13),
;      toggling seamlessly at runtime via Alt+Enter or Game > Full Screen.
;   5. Provides Sound Blaster PCM effects (SOUND.DRV external ring) and OPL2/3
;      MIDI music (timed queue + worker + polls).
; =============================================================================

%include "os88api.inc"
%include "sndpkg.inc"                   ; SOUND.DRV's FM door (SPEC.md 34.12, 144.4)

    OS88_HEADER 'DUKE3D', dk_entry, OS88_F_ICON | OS88_F_ASSOC, OS88_STACK_DEFAULT | OS88_HIGH | OS88_HIGHMEM

    OS88_ICON16
%include "dukeicon.inc"
    OS88_ICON16_END

    OS88_ASSOC16
    db 1
    OS88_ASSOC_EXT 'GRP'
    OS88_ASSOC16_END

DK_CONT_W       equ 320
DK_CONT_H       equ 200
DK_BANDS        equ 4               ; dk_blit_window's bands (DK_CONT_H / 4 = 50 rows)
DK_WIN_W        equ DK_CONT_W + 2
DK_WIN_H        equ DK_CONT_H + TITLE_H + 1

DK_MIN_KB       equ 5632            ; minimum 5.5MB contiguous extended RAM (8MB+ system)
DK_MAX_KB       equ 16384           ; cap arena at 16MB
DK_STACK_SIZE   equ 16384           ; 16KB host entry stack at top of arena
DK_LOAD_OFF     equ 0x1000          ; flat offset where DUKE32.BIN loads

; Hostcall IDs (must match apps/duke3d/os88duke.h)
HC_LOG          equ 1
HC_GET_TICKS_MS equ 2
HC_YIELD        equ 3
HC_FILE_OPEN    equ 4
HC_FILE_READ    equ 5
HC_FILE_WRITE   equ 6
HC_FILE_CLOSE   equ 7
HC_POLL_INPUT   equ 8
HC_PRESENT      equ 9
HC_GET_INFO     equ 10
HC_SET_TITLE    equ 11
HC_EXIT         equ 12
HC_FILE_EXISTS  equ 13
HC_SND_OPEN     equ 14              ; SPEC.md 144.4
HC_SND_CLOSE    equ 15
HC_AUDIO_POLL   equ 16
HC_SND_KICK     equ 17
HC_FILE_DELETE  equ 18
HC_FILE_LIST    equ 19

; Sound (SPEC.md 141.6, 144.4)
DK_SND_RATE     equ 11025           ; 11,025 Hz playback rate
DK_SND_OPEN0    equ 4096            ; silence the open stages: a full half, any DSP
DK_MBATCH       equ 64              ; {register, value} pairs a SNDV_OPLW batch
DK_MQ_HEAD      equ 0               ; os88_musq_t (apps/duke3d/os88duke.h)
DK_MQ_TAIL      equ 2
DK_MQ_N         equ 4
DK_MQ_FLUSHTO   equ 6
DK_MQ_FLUSHSEQ  equ 8
DK_MQ_LATE      equ 10              ; dw: the worst lateness, 64-count units
DK_MQ_LATEN     equ 12              ; dw: writes played over 50 ms late
DK_MQ_ENT       equ 16              ; entries: dd time, db reg, val, bank, flags
DK_MQF_NOW      equ 1

OS88_FMT_VGA13  equ 0
OS88_FMT_VESA8  equ 1
OS88_FMT_VGA4   equ 2
OS88_FMT_MONO1  equ 3

OS88_IN_FOCUSED   equ 0x01
OS88_IN_FSX       equ 0x02
OS88_IN_QUIT      equ 0x04
OS88_IN_MODECHG   equ 0x08
OS88_IN_PAUSE_TOG equ 0x10

DUKE_CMD_INIT     equ 0
DUKE_CMD_STEP     equ 1
DUKE_CMD_FSX_LOOP equ 2

DK_MAXF         equ 16
DK_FSLOT_SZ     equ 32              ; 1 used + 13 name + 1 write_mode + 1 pad + 16 FSEQ cursor/wtoken+size

; =============================================================================
; dk_entry - package entry point (SPEC.md 20.2)
; in:  DS = our segment, ES = KERNEL_SEG, IF = 1, gfx lock NOT held
; out: CF = 0, BX = window ptr; or CF = 1 to abort
; =============================================================================
dk_entry:
    push si
    push di

    ; --- 1. Gate: require kern_mega (CPU_F_PM) + 386+ (CPU_386) --------------
    call OSAPI_CPU_INFO             ; AL = CPU_*, AH = CPU_F_*
    test ah, CPU_F_PM
    jz .no_mega
    cmp al, CPU_386
    jb .no_386
    test ah, CPU_F_X87              ; a coprocessor in the socket (84.6):
    jz .no_x87                      ; os88float.c uses it when it is there
    mov byte [dk_x87], 1
.no_x87:

    ; --- 2. Arm Alt+Enter and key-state map (SPEC.md 9.7, 11.2.1.1) ----------
    OS88_ALTENTER_ARM

    ; --- 3. Save launch folder & tick base -----------------------------------
    call OSAPI_FILE_HERE            ; DX = cluster, BL = drive
    mov [dk_grp_clu], dx
    mov [dk_grp_drv], bl
    call OSAPI_GET_TICKS
    mov [dk_t0], ax

    ; --- 4. Size and claim contiguous non-bridged extended-memory arena ------
    xor ax, ax
    mov bx, HUGE_NOBRIDGE
    call OSAPI_MEM_HUGE             ; AX = largest contiguous pool KB
    jc .no_mem
    cmp ax, DK_MIN_KB + 128
    jb .no_mem
    sub ax, 128                     ; leave 128KB pool headroom for kernel/drivers
    cmp ax, DK_MAX_KB
    jbe .kb_ok
    mov ax, DK_MAX_KB
.kb_ok:
    and ax, 0xFFC0                  ; 64KB multiple
    mov [dk_arena_kb], ax
    mov bx, HUGE_NOBRIDGE
    call OSAPI_MEM_HUGE             ; CF=0 -> DX = first 64KB selector, CX = 8
    jc .no_mem
    mov [dk_arena_sel], dx

    ; --- 5. Wrap arena in 32-bit flat (code32, data32) LDT pair --------------
    mov ax, [dk_arena_kb]
    mov bl, SEG_FLAT32
    call OSAPI_SEG                  ; CF=0 -> DX = code32, AX = granted KB
    jc .no_flat32
    mov [dk_cs32], dx
    mov [dk_arena_kb], ax

    ; Compute 32-bit arena_bytes = dk_arena_kb * 1024 and stack_top / stack_bot
    mov cx, ax
    mov dx, ax
    push cx
    mov cl, 6
    shr dx, cl
    pop ax
    mov cl, 10
    shl ax, cl
    mov [dk_arena_bytes], ax
    mov [dk_arena_bytes + 2], dx
    ; stack_top = arena_bytes - 16
    sub ax, 16
    sbb dx, 0
    mov [dk_stack_top], ax
    mov [dk_stack_top + 2], dx
    ; stack_bottom = arena_bytes - DK_STACK_SIZE (16384)
    mov ax, [dk_arena_bytes]
    mov dx, [dk_arena_bytes + 2]
    sub ax, DK_STACK_SIZE
    sbb dx, 0
    mov [dk_stack_bot], ax
    mov [dk_stack_bot + 2], dx

    ; --- 6. Load DUKE32.BIN from launch folder into flat 0x1000 --------------
    call dk_load_duke32
    jc .no_bin

    ; --- 7. Discover GRP (OSAPI_ARG_FILE or DUKE3D.GRP) ----------------------
    call dk_find_grp
    jc .no_grp

    ; --- 8. Center window on primary usable desktop --------------------------
    call OSAPI_VIDEO                ; AX = width, BX = height, CX = dock_top, DL = kind, DH = bpp
    mov [dk_vid_kind], dl
    mov [dk_vid_bpp], dh
    sub ax, DK_WIN_W
    jnc .xok
    xor ax, ax
.xok:
    shr ax, 1
    mov [dk_tpl + 0], ax
    mov ax, cx
    sub ax, MBAR_H
    sub ax, DK_WIN_H
    jnc .yok
    xor ax, ax
.yok:
    shr ax, 1
    add ax, MBAR_H
    mov [dk_tpl + 2], ax

    ; --- 9. Create window, register menus, arm first wake --------------------
    mov si, dk_tpl
    call OSAPI_WM_CREATE            ; BX = window ptr
    jc .fail_free
    mov [dk_win], bx
    OS88_REGION_MOVABLE

    ; Check if any display supports Mode 13h fullscreen
    push bx
    mov dx, 1 << FSXM_VGA13
    call fsxw_pick
    pop bx
    jc .no_fsx_cap
    mov byte [dk_can_fsx], 1
.no_fsx_cap:
    mov si, dk_menus
    call OSAPI_MENU_SET

    ; Post initial wake so DUKE_CMD_INIT runs on UI task once window is shown
    call OSAPI_WM_WAKE

    pop di
    pop si
    clc
    ret

.no_mega:
    mov si, dk_s_nomega
    jmp short .toast_abort
.no_386:
    mov si, dk_s_no386
    jmp short .toast_abort
.no_mem:
    mov si, dk_s_nomem
    jmp short .toast_abort
.no_flat32:
    mov si, dk_s_oldk
    cmp ax, 4
    ja .toast_free
    mov si, dk_s_noldt
    je .toast_free
    mov si, dk_s_noflat
    jmp short .toast_free
.no_bin:
    mov si, dk_s_nobin
    jmp short .toast_free
.no_grp:
    mov si, dk_s_nogrp
.toast_free:
    mov dx, [dk_arena_sel]
    or dx, dx
    jz .toast_abort
    call OSAPI_MEM_FREE
.toast_abort:
    push es
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
    pop es
.fail_free:
    pop di
    pop si
    stc
    ret

; =============================================================================
; dk_load_duke32 - read DUKE32.BIN into flat offset 0x1000 and zero its BSS
; out: CF = 0 ok (dk_entry_eip, dk_bss_end filled), CF = 1 missing/bad
; =============================================================================
dk_load_duke32:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    mov si, dk_s_binname
    call dk_stat_file               ; CF=0 -> DX:AX = file size
    jc .fail
    mov [dk_tmp_sz], ax
    mov [dk_tmp_sz + 2], dx
    or ax, dx
    jz .fail

    mov di, dk_ld_rseq
    call os88_rseq_new
    mov word [dk_tmp_off], 0
    mov word [dk_tmp_off + 2], 0
    mov word [dk_tmp_dst], DK_LOAD_OFF
    mov word [dk_tmp_dst + 2], 0

.rd_loop:
    mov ax, [dk_tmp_off]
    mov dx, [dk_tmp_off + 2]
    cmp dx, [dk_tmp_sz + 2]
    ja .rd_done
    jb .rd_more
    cmp ax, [dk_tmp_sz]
    jae .rd_done
.rd_more:
    mov bx, [dk_tmp_dst]
    xor cx, cx
    sub cx, bx
    jz .cap32
    cmp cx, 32768
    jbe .do_rd
.cap32:
    mov cx, 32768
.do_rd:
    mov dx, [dk_tmp_dst + 2]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dk_arena_sel]
    mov es, dx
    mov ax, [dk_tmp_off]
    mov dx, [dk_tmp_off + 2]
    mov si, dk_s_binname
    mov di, dk_ld_rseq
    call os88_rseq
    jc .fail
    or ax, ax
    jz .rd_done
    add [dk_tmp_off], ax
    adc word [dk_tmp_off + 2], 0
    add [dk_tmp_dst], ax
    adc word [dk_tmp_dst + 2], 0
    jmp .rd_loop

.rd_done:
    mov es, [dk_arena_sel]
    cmp word [es:DK_LOAD_OFF + 0], 'DM'
    jne .fail
    cmp word [es:DK_LOAD_OFF + 2], '32'
    jne .fail
    mov ax, [es:DK_LOAD_OFF + 4]
    mov dx, [es:DK_LOAD_OFF + 6]
    mov [dk_entry_eip], ax
    mov [dk_entry_eip + 2], dx
    mov ax, [es:DK_LOAD_OFF + 8]    ; bss_start
    mov dx, [es:DK_LOAD_OFF + 10]
    cmp dx, [dk_tmp_dst + 2]        ; = DK_LOAD_OFF + file_size: a truncated
    ja .fail                        ; file ends short of it, and its missing
    jb .whole                       ; tail would run as stale arena bytes (SPEC.md 144.2)
    cmp ax, [dk_tmp_dst]
    ja .fail
.whole:
    mov [dk_tmp_dst], ax
    mov [dk_tmp_dst + 2], dx
    mov ax, [es:DK_LOAD_OFF + 12]   ; bss_end
    mov dx, [es:DK_LOAD_OFF + 14]
    mov [dk_bss_end], ax
    mov [dk_bss_end + 2], dx

.z_loop:
    mov ax, [dk_bss_end]
    sub ax, [dk_tmp_dst]
    mov dx, [dk_bss_end + 2]
    sbb dx, [dk_tmp_dst + 2]
    jc .z_done
    mov cx, ax
    or dx, dx
    jnz .z_big
    or cx, cx
    jz .z_done
    jmp short .z_win
.z_big:
    mov cx, 32768
.z_win:
    mov di, [dk_tmp_dst]
    xor bx, bx
    sub bx, di
    jz .z_cap
    cmp cx, bx
    jbe .z_go
    mov cx, bx
    jmp short .z_go
.z_cap:
    cmp cx, 32768
    jbe .z_go
    mov cx, 32768
.z_go:
    mov dx, [dk_tmp_dst + 2]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dk_arena_sel]
    mov es, dx
    xor ax, ax
    push cx
    cld
    rep stosb
    pop cx
    add [dk_tmp_dst], cx
    adc word [dk_tmp_dst + 2], 0
    jmp .z_loop

.z_done:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.fail:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; =============================================================================
; dk_find_grp - find a GRP in OSAPI_ARG_FILE or launch folder
; out: CF = 0 (dk_grp_name filled), CF = 1 none found
; =============================================================================
dk_find_grp:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    call OSAPI_ARG_FILE             ; CF=0: ES:SI = 8.3 name, DX = cluster, BL = drive
    jc .scan_names
    mov [dk_grp_clu], dx
    mov [dk_grp_drv], bl
    mov di, dk_grp_name
    mov cx, 12
.cparg:
    mov al, [es:si]
    mov [di], al
    or al, al
    jz .chkarg
    inc si
    inc di
    loop .cparg
    mov byte [di], 0
.chkarg:                            ; the engine's DUKE3D*.GRP rule (findGRPToUse)
    mov si, dk_grp_name
    mov di, dk_g1                   ; its 'DUKE3D' prefix
    mov cx, 6
.chkpre:
    mov al, [si]
    cmp al, 'a'
    jb .chkup
    cmp al, 'z'
    ja .chkup
    sub al, 32
.chkup:
    cmp al, [di]
    jne .fail
    inc si
    inc di
    loop .chkpre
.chkdot:
    lodsb
    or al, al
    jz .fail
    cmp al, '.'
    jne .chkdot
    mov di, dk_ext_grp
    call dk_stricmp
    jne .fail
    jmp short .got

.scan_names:
    mov bx, dk_grp_list
.next_cand:
    mov si, [bx]
    or si, si
    jz .fail
    call dk_stat_file
    jnc .use_cand
    add bx, 2
    jmp short .next_cand

.use_cand:
    mov di, dk_grp_name
.cpw:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    or al, al
    jnz .cpw

.got:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.fail:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; =============================================================================
; dk_stat_file - find a file in [dk_grp_drv]/[dk_grp_clu] by case-insensitive 8.3 name
; in:  SI -> NUL filename (in DS)
; out: CF = 0, DX:AX = 32-bit file size; CF = 1 not found
; =============================================================================
dk_stat_file:
    push bx
    push cx
    push si
    push di
    push es

    mov dx, [dk_grp_clu]
    mov bl, [dk_grp_drv]
    call OSAPI_FILE_GOTO_Q

    push ds
    pop es
    xor cx, cx
.find_loop:
    mov di, dk_find_buf
    xor al, al
    call OSAPI_FILE_FIND_SEQ
    jc .not_found
    cmp word [dk_find_buf + 14], OSAPI_FT_DIR
    jae .find_loop
    push si
    mov di, dk_find_buf
    call dk_stricmp
    pop si
    jne .find_loop
    mov ax, [dk_find_buf + 18]
    mov dx, [dk_find_buf + 20]
    pop es
    pop di
    pop si
    pop cx
    pop bx
    clc
    ret
.not_found:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    stc
    ret

; dk_stricmp - compare DS:SI and DS:DI case-insensitively -> ZF=1 equal
dk_stricmp:
    push ax
    push si
    push di
.l:
    mov al, [si]
    mov ah, [di]
    cmp al, 'a'
    jb .a1
    cmp al, 'z'
    ja .a1
    sub al, 32
.a1:
    cmp ah, 'a'
    jb .a2
    cmp ah, 'z'
    ja .a2
    sub ah, 32
.a2:
    cmp al, ah
    jne .done
    or al, al
    jz .done
    inc si
    inc di
    jmp short .l
.done:
    pop di
    pop si
    pop ax
    ret

; =============================================================================
; Flat arena memory copy helpers (safe across 64KB window boundaries)
; =============================================================================
dk_flat_in:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov si, ax
.l:
    or cx, cx
    jz .done
    mov bx, dx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, [dk_arena_sel]
    mov es, bx
    mov al, [es:si]
    mov [di], al
    inc di
    inc si
    jnz .same
    inc dx
.same:
    dec cx
    jmp short .l
.done:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_flat_out:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov di, ax
.l:
    or cx, cx
    jz .done
    mov bx, dx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, [dk_arena_sel]
    mov es, bx
    mov al, [si]
    mov [es:di], al
    inc si
    inc di
    jnz .same
    inc dx
.same:
    dec cx
    jmp short .l
.done:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_flat_cstr:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov si, ax
    dec cx
.l:
    or cx, cx
    jz .term
    mov bx, dx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, [dk_arena_sel]
    mov es, bx
    mov al, [es:si]
    mov [di], al
    or al, al
    jz .done
    inc di
    inc si
    jnz .same
    inc dx
.same:
    dec cx
    jmp short .l
.term:
    mov byte [di], 0
.done:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; dk_call32 - invoke os88_duke_main(AX) via OSAPI_SEG SEG_CALL32
; in:  AX = DUKE_CMD_*
; out: CF = 0 -> DX:AX = 32-bit return value; CF = 1 -> error/fault
; =============================================================================
dk_call32:
    push bx
    push si
    mov bx, [dk_cs32]
    mov [dk_ctx + MEGA32_CS32], bx
    mov word [dk_ctx + MEGA32_HOSTCB], dk_host_cb
    mov bx, [dk_entry_eip]
    mov [dk_ctx + MEGA32_ENTRY], bx
    mov bx, [dk_entry_eip + 2]
    mov [dk_ctx + MEGA32_ENTRY + 2], bx
    mov bx, [dk_stack_top]
    mov [dk_ctx + MEGA32_ESP], bx
    mov bx, [dk_stack_top + 2]
    mov [dk_ctx + MEGA32_ESP + 2], bx
    mov [dk_ctx + MEGA32_ARG0], ax
    mov word [dk_ctx + MEGA32_ARG0 + 2], 0
    mov word [dk_ctx + MEGA32_IDT32], 0
    mov word [dk_ctx + MEGA32_IDT32 + 2], 0
    mov si, dk_ctx
    mov bl, SEG_CALL32
    call OSAPI_SEG
    jc .fail
    mov ax, [dk_ctx + MEGA32_RET]
    mov dx, [dk_ctx + MEGA32_RET + 2]
    pop si
    pop bx
    clc
    ret
.fail:
    pop si
    pop bx
    stc
    ret

; =============================================================================
; dk_host_cb - FAR callback invoked synchronously from 32-bit DUKE3D code
; in:  DS = our DS, ES = MEGA_SEL_MXT, SI = mega_c32_hcargs (16 bytes)
; out: DX:AX = 32-bit return value (ends in retf!)
; =============================================================================
dk_host_cb:
    push bx
    push cx
    push si
    push di
    push bp
    push es

    mov ax, [es:si + 0]
    mov [dk_hc_fn], ax
    mov ax, [es:si + 4]
    mov [dk_hc_a1], ax
    mov ax, [es:si + 6]
    mov [dk_hc_a1 + 2], ax
    mov ax, [es:si + 8]
    mov [dk_hc_a2], ax
    mov ax, [es:si + 10]
    mov [dk_hc_a2 + 2], ax
    mov ax, [es:si + 12]
    mov [dk_hc_a3], ax
    mov ax, [es:si + 14]
    mov [dk_hc_a3 + 2], ax

    mov ax, [dk_hc_fn]
    cmp ax, HC_AUDIO_POLL
    jne .hc_d1
    jmp .hc_apoll
.hc_d1:
    cmp ax, HC_SND_OPEN
    jne .hc_d2
    jmp .hc_sopen
.hc_d2:
    cmp ax, HC_SND_CLOSE
    jne .hc_d3
    jmp .hc_sclose
.hc_d3:
    cmp ax, HC_SND_KICK
    jne .hc_d4
    jmp .hc_skick
.hc_d4:
    cmp ax, HC_LOG
    je .hc_log
    cmp ax, HC_GET_TICKS_MS
    je .hc_ticks
    cmp ax, HC_YIELD
    je .hc_yield
    cmp ax, HC_FILE_OPEN
    je .hc_fopen
    cmp ax, HC_FILE_READ
    je .hc_fread
    cmp ax, HC_FILE_WRITE
    je .hc_fwrite
    cmp ax, HC_FILE_CLOSE
    je .hc_fclose
    cmp ax, HC_POLL_INPUT
    je .hc_input
    cmp ax, HC_PRESENT
    je .hc_present
    cmp ax, HC_GET_INFO
    je .hc_info
    cmp ax, HC_SET_TITLE
    je .hc_title
    cmp ax, HC_EXIT
    je .hc_exit
    cmp ax, HC_FILE_EXISTS
    je .hc_fexists
    cmp ax, HC_FILE_DELETE
    jne .hc_d5
    jmp .hc_fdel
.hc_d5:
    cmp ax, HC_FILE_LIST
    jne .ret0
    jmp .hc_flist

.ret0:
    xor ax, ax
    xor dx, dx
.done:
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    retf

; --- HC_LOG: write string to Bochs/QEMU debug port 0xE9 ----------------------
.hc_log:
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov cx, [dk_hc_a2]
    cmp cx, 127
    jbe .lg_ok
    mov cx, 127
.lg_ok:
    mov di, dk_log_buf
    call dk_flat_in
    mov si, dk_log_buf
.lg_out:
    or cx, cx
    jz .ret0
    mov al, [si]
    out 0xE9, al
    inc si
    dec cx
    jmp short .lg_out

; --- HC_GET_TICKS_MS: elapsed ms since launch (ticks * 55) -------------------
.hc_ticks:
    call OSAPI_GET_TICKS
    sub ax, [dk_t0]
    mov dx, 55
    mul dx
    jmp short .done

; --- HC_YIELD: yield to other tasks (only outside fullscreen bracket) --------
.hc_yield:
    cmp byte [dk_bracket], 0
    jne .ret0
    call OSAPI_TASK_YIELD
    jmp short .ret0

; --- HC_GET_INFO: fill os88_sysinfo_t (48 bytes) -----------------------------
.hc_info:
    mov ax, [dk_arena_bytes]
    mov [dk_sysinfo + 0], ax
    mov ax, [dk_arena_bytes + 2]
    mov [dk_sysinfo + 2], ax
    mov ax, [dk_bss_end]
    mov [dk_sysinfo + 4], ax
    mov ax, [dk_bss_end + 2]
    mov [dk_sysinfo + 6], ax
    mov ax, [dk_stack_bot]
    mov [dk_sysinfo + 8], ax
    mov ax, [dk_stack_bot + 2]
    mov [dk_sysinfo + 10], ax
    mov al, [dk_vid_kind]
    mov [dk_sysinfo + 12], al
    mov al, [dk_vid_bpp]
    mov [dk_sysinfo + 13], al
    mov al, [dk_in_fsx]
    mov [dk_sysinfo + 14], al
    mov al, [dk_x87]
    mov [dk_sysinfo + 15], al
    mov si, dk_grp_name
    mov di, dk_sysinfo + 16
    mov cx, 16
.cpinfo:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .cpinfo
    mov si, dk_sysinfo
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov cx, 48
    call dk_flat_out
    jmp .ret0

; --- HC_AUDIO_POLL: pump music queue -> pit_now ------------------------------
.hc_apoll:
    call dk_mpump
    call dk_clock
    jmp .done

; --- HC_SND_OPEN -------------------------------------------------------------
.hc_sopen:
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov di, dk_sndinfo
    mov cx, 32
    call dk_flat_in
    call dk_snd_open
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov si, dk_sndinfo
    mov cx, 32
    call dk_flat_out
    jmp .ret0

; --- HC_SND_CLOSE ------------------------------------------------------------
.hc_sclose:
    call dk_snd_close
    jmp .ret0

; --- HC_SND_KICK -------------------------------------------------------------
.hc_skick:
    call dk_snd_kick
    xor dx, dx
    jmp .done

; --- HC_FILE_EXISTS: a1 = name flat ptr -> 1 if exists, 0 else ---------------
.hc_fexists:
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov di, dk_fname_tmp
    mov cx, 13
    call dk_flat_cstr
    mov si, dk_fname_tmp
    call dk_stat_file
    jc .ret0
    mov ax, 1
    xor dx, dx
    jmp .done

; --- HC_FILE_DELETE: a1 = name flat ptr -> 0 ok, 1 err -----------------------
.hc_fdel:
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov di, dk_fname_tmp
    mov cx, 13
    call dk_flat_cstr
    ; Never delete .GRP, .BIN, or .O88
    mov si, dk_fname_tmp
    call dk_is_protected
    jc .fdel_no
    mov dx, [dk_grp_clu]
    mov bl, [dk_grp_drv]
    call OSAPI_FILE_GOTO_Q
    mov si, dk_fname_tmp
    call OSAPI_FILE_DELETE
    jc .fdel_no
    jmp .ret0
.fdel_no:
    mov ax, 1
    xor dx, dx
    jmp .done

; --- HC_FILE_LIST: a1 = token (0 start), a2 = flat ptr to 16B name -> next token or 0
.hc_flist:
    mov dx, [dk_grp_clu]
    mov bl, [dk_grp_drv]
    call OSAPI_FILE_GOTO_Q
    push ds
    pop es
    mov cx, [dk_hc_a1]
.fl_next:
    mov di, dk_find_buf
    xor al, al
    call OSAPI_FILE_FIND_SEQ
    jc .fl_end
    cmp word [dk_find_buf + 14], OSAPI_FT_DIR
    jae .fl_next
    ; Copy 13-byte NUL name to flat a2
    push cx
    mov si, dk_find_buf
    mov ax, [dk_hc_a2]
    mov dx, [dk_hc_a2 + 2]
    mov cx, 13
    call dk_flat_out
    pop ax                          ; next token (> 0)
    xor dx, dx
    jmp .done
.fl_end:
    jmp .ret0

; --- HC_FILE_OPEN: a1 = &os88_open_req_t -> handle (1..DK_MAXF) or 0 ---------
.hc_fopen:
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov di, dk_oreq
    mov cx, 12
    call dk_flat_in
    mov ax, [dk_oreq + 0]
    mov dx, [dk_oreq + 2]
    mov di, dk_fname_tmp
    mov cx, 13
    call dk_flat_cstr
    ; Uppercase filename
    mov si, dk_fname_tmp
.upf:
    mov al, [si]
    or al, al
    jz .upfd
    cmp al, 'a'
    jb .upfn
    cmp al, 'z'
    ja .upfn
    sub al, 32
    mov [si], al
.upfn:
    inc si
    jmp short .upf
.upfd:
    cmp word [dk_oreq + 4], 0       ; mode == 0 (read)?
    jne .fo_write
    mov si, dk_fname_tmp
    call dk_stat_file               ; -> CF=0, DX:AX = size
    jc .ret0
    mov [dk_oreq + 8], ax
    mov [dk_oreq + 10], dx
    jmp short .fo_alloc
.fo_write:
    mov si, dk_fname_tmp
    call dk_is_protected
    jc .ret0
    mov word [dk_oreq + 8], 0
    mov word [dk_oreq + 10], 0
.fo_alloc:
    mov bx, dk_fslots
    mov cx, 1
.fo_scan:
    cmp byte [bx], 0
    je .fo_got
    add bx, DK_FSLOT_SZ
    inc cx
    cmp cx, DK_MAXF
    jbe .fo_scan
    jmp .ret0
.fo_got:
    mov byte [bx], 1                ; mark in use
    mov al, [dk_oreq + 4]
    mov [bx + 14], al               ; write mode flag
    mov byte [bx + 15], 0
    mov si, dk_fname_tmp
    lea di, [bx + 1]
    push cx
    mov cx, 13
.fcp:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .fcp
    lea di, [bx + 16]
    call os88_rseq_new              ; zeroes cursor / write token at slot+16
    mov si, dk_oreq
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov cx, 12
    call dk_flat_out
    pop ax
    xor dx, dx
    jmp .done

; --- HC_FILE_READ: a1 = &os88_io_req_t -> bytes read -------------------------
.hc_fread:
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov di, dk_ioreq
    mov cx, 16
    call dk_flat_in
    mov ax, [dk_ioreq + 0]
    or ax, ax
    jz .ret0
    cmp ax, DK_MAXF
    ja .ret0
    dec ax
    mov cl, 5
    shl ax, cl
    add ax, dk_fslots
    mov bp, ax
    cmp byte [ds:bp], 0
    je .ret0

    mov dx, [dk_grp_clu]
    mov bl, [dk_grp_drv]
    call OSAPI_FILE_GOTO_Q

    mov bx, [dk_ioreq + 8]
    mov dx, [dk_ioreq + 10]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dk_arena_sel]
    mov es, dx
    mov cx, [dk_ioreq + 12]
    mov ax, [dk_ioreq + 4]
    mov dx, [dk_ioreq + 6]
    lea si, [bp + 1]
    lea di, [bp + 16]
    call os88_rseq
    jc .ret0
    jmp .done

; --- HC_FILE_WRITE: a1 = &os88_io_req_t -> bytes written ---------------------
; offset 0 uses OSAPI_FILE_WRITE (create/truncate); offset > 0 appends via
; OSAPI_FILE_WRITE_SEQ with token at [ds:bp + 16] (supports >32KB savegames).
; There is no positioned write: an offset other than 0 or the committed size
; kept at [ds:bp + 18] is refused (0), never written somewhere else.
.hc_fwrite:
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov di, dk_ioreq
    mov cx, 16
    call dk_flat_in
    mov ax, [dk_ioreq + 0]
    or ax, ax
    jz .ret0
    cmp ax, DK_MAXF
    ja .ret0
    dec ax
    mov cl, 5
    shl ax, cl
    add ax, dk_fslots
    mov bp, ax
    cmp byte [ds:bp], 0
    je .ret0
    cmp byte [ds:bp + 14], 0        ; writable?
    je .ret0
    mov dx, [dk_grp_clu]
    mov bl, [dk_grp_drv]
    call OSAPI_FILE_GOTO_Q
    mov bx, [dk_ioreq + 8]
    mov dx, [dk_ioreq + 10]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dk_arena_sel]
    mov es, dx
    mov cx, [dk_ioreq + 12]
    mov ax, [dk_ioreq + 4]
    or ax, [dk_ioreq + 6]
    jnz .fw_seq
    xor dx, dx
    lea si, [bp + 1]
    call OSAPI_FILE_WRITE
    jc .ret0
    mov word [ds:bp + 16], 0        ; reset seq token
    mov ax, [dk_ioreq + 12]
    mov [ds:bp + 18], ax            ; committed size = this write
    mov word [ds:bp + 20], 0
    xor dx, dx
    jmp .done
.fw_seq:
    mov ax, [dk_ioreq + 4]
    cmp ax, [ds:bp + 18]            ; only at the committed end
    jne .ret0
    mov ax, [dk_ioreq + 6]
    cmp ax, [ds:bp + 20]
    jne .ret0
    lea si, [bp + 1]
    mov di, [ds:bp + 16]
    xor al, al
    call OSAPI_FILE_WRITE_SEQ
    jc .ret0
    mov [ds:bp + 16], di
    mov ax, [dk_ioreq + 12]
    add [ds:bp + 18], ax
    adc word [ds:bp + 20], 0
    xor dx, dx
    jmp .done

; --- HC_FILE_CLOSE: a1 = handle ----------------------------------------------
.hc_fclose:
    mov ax, [dk_hc_a1]
    or ax, ax
    jz .ret0
    cmp ax, DK_MAXF
    ja .ret0
    dec ax
    mov cl, 5
    shl ax, cl
    add ax, dk_fslots
    mov bx, ax
    mov byte [bx], 0
    jmp .ret0

; --- HC_POLL_INPUT: fill os88_input_t (24 bytes) -----------------------------
.hc_input:
    mov di, dk_inbuf
    call OSAPI_KEY_MAP
    jnc .km_ok
    push ds
    pop es
    mov di, dk_inbuf
    xor ax, ax
    mov cx, 8
    cld
    rep stosw
.km_ok:
    mov si, dk_key_latch
    mov di, dk_inbuf
    mov cx, 16
.km_or:
    mov al, [si]
    or [di], al
    mov byte [si], 0
    inc si
    inc di
    loop .km_or

    cmp byte [dk_in_fsx], 0
    je .in_win
    call os88alt_edge
    jnc .in_fsx_m
    mov byte [dk_in_fsx], 0
.in_fsx_m:
    call OSAPI_MOUSE_REL
    jnc .m_ok
    xor cx, cx
    xor dx, dx
    xor al, al
.m_ok:
    mov [dk_inbuf + 16], cx
    mov [dk_inbuf + 18], dx
    mov [dk_inbuf + 20], al
    jmp short .in_flags

.in_win:
    mov word [dk_inbuf + 16], 0
    mov word [dk_inbuf + 18], 0
    mov byte [dk_inbuf + 20], 0
    mov bx, [dk_win]
    call OSAPI_WM_DISPLAY
    mov [dk_vid_kind], dl
    mov [dk_vid_bpp], dh

.in_flags:
    xor al, al
    cmp byte [dk_in_fsx], 0
    je .chk_top
    or al, OS88_IN_FSX | OS88_IN_FOCUSED
    jmp short .chk_q
.chk_top:
    call OSAPI_WM_TOP
    cmp bx, [dk_win]
    jne .chk_q
    or al, OS88_IN_FOCUSED
.chk_q:
    cmp byte [dk_quit_req], 0
    je .chk_p
    or al, OS88_IN_QUIT
.chk_p:
    cmp byte [dk_pause_req], 0
    je .fl_done
    mov byte [dk_pause_req], 0
    or al, OS88_IN_PAUSE_TOG
.fl_done:
    mov [dk_inbuf + 21], al
    mov al, [dk_vid_kind]
    mov [dk_inbuf + 22], al
    mov al, [dk_vid_bpp]
    mov [dk_inbuf + 23], al

    mov si, dk_inbuf
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov cx, 24
    call dk_flat_out
    xor ax, ax
    mov al, [dk_inbuf + 21]
    xor dx, dx
    jmp .done

; --- HC_PRESENT: blit 320x200 frame to Mode 13h or desktop window ------------
.hc_present:
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov di, dk_pres
    mov cx, 12
    call dk_flat_in

    mov dx, [dk_pres + 2]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dk_arena_sel]
    mov [dk_last_fbsel], dx
    mov al, [dk_pres + 8]
    mov [dk_last_fmt], al
    mov byte [dk_has_frame], 1

    cmp al, OS88_FMT_VGA13
    je .pres_vga13

    cmp al, OS88_FMT_VESA8
    jne .pres_win_go
    cmp byte [dk_pres + 9], 0
    je .pres_win_go
    mov ax, [dk_pres + 4]
    mov dx, [dk_pres + 6]
    mov di, dk_palbuf
    mov cx, 720
    call dk_flat_in
    mov byte [dk_vesa_pal_dirty], 1

.pres_win_go:
    cmp byte [dk_bracket], 0        ; Alt+Enter out, still Mode 13h (SPEC.md
    jne .ret0                       ; 53.7): stage only, restore's dk_paint draws
    call OSAPI_GFX_LOCK
    mov bx, [dk_win]
    call OSAPI_WM_CLIP_SET
    jc .pres_win_unlk
    call dk_blit_window
    call OSAPI_WM_CLIP_CLEAR
.pres_win_unlk:
    call OSAPI_GFX_UNLOCK
    jmp .ret0

.pres_vga13:
    cmp byte [dk_pres + 9], 0
    je .v13_blit
    mov ax, [dk_pres + 4]
    mov dx, [dk_pres + 6]
    mov di, dk_palbuf
    mov cx, 768
    call dk_flat_in
    mov al, FSXW_VSYNC
    call OSAPI_FSX_WAIT
    mov dx, 0x03C8
    xor al, al
    out dx, al
    inc dx
    mov si, dk_palbuf
    mov cx, 768
.dac_l:
    mov al, [si]
    out dx, al
    inc si
    loop .dac_l

.v13_blit:
cpu 386
    push ds
    mov es, [dk_fsi + FSI_SEG]
    mov ds, [dk_last_fbsel]
    xor si, si
    xor di, di
    mov cx, 16000
    cld
    rep movsd
    pop ds
cpu 8086
    jmp .ret0

; --- HC_SET_TITLE ------------------------------------------------------------
.hc_title:
    cmp byte [dk_bracket], 0
    jne .ret0
    mov ax, [dk_hc_a1]
    mov dx, [dk_hc_a1 + 2]
    mov di, dk_title_buf
    mov cx, 31
    call dk_flat_cstr
    mov bx, [dk_win]
    mov ax, dk_title_buf
    call OSAPI_WM_TITLE
    jmp .ret0

; --- HC_EXIT -----------------------------------------------------------------
.hc_exit:
    mov byte [dk_quit_req], 1
    mov byte [dk_in_fsx], 0
    mov ax, [dk_hc_a2]
    or ax, [dk_hc_a2 + 2]
    jz .ret0
    mov ax, [dk_hc_a2]
    mov dx, [dk_hc_a2 + 2]
    mov di, dk_err_buf
    mov cx, 25
    call dk_flat_cstr
    mov si, dk_err_buf
.ex_cut:
    lodsb
    cmp al, ' '
    jae .ex_cut
    mov byte [si - 1], 0
    jmp .ret0

; dk_is_protected - CF=1 if DS:SI ends in .GRP, .BIN, or .O88
dk_is_protected:
    push ax
    push bx
    push si
    push di
.find_dot:
    lodsb
    or al, al
    jz .ok
    cmp al, '.'
    jne .find_dot
    mov bx, si
    mov di, dk_ext_grp
    call dk_stricmp
    je .prot
    mov si, bx
    mov di, dk_ext_bin
    call dk_stricmp
    je .prot
    mov si, bx
    mov di, dk_ext_o88
    call dk_stricmp
    je .prot
.ok:
    pop di
    pop si
    pop bx
    pop ax
    clc
    ret
.prot:
    pop di
    pop si
    pop bx
    pop ax
    stc
    ret

; =============================================================================
; dk_blit_window - blit the cached 320x200 staging buffer into our window
; =============================================================================
dk_blit_window:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es

    mov bx, [dk_win]
    call OSAPI_WM_CONTENT
    mov bx, dx

    mov cl, [dk_last_fmt]
    mov bp, 160
    cmp cl, OS88_FMT_VESA8
    je .b_vesa8
    cmp cl, OS88_FMT_MONO1
    jne .bands
    push ax
    mov al, CWHITE
    mov ah, CBLACK
    call OSAPI_GFX_BLIT1_PEN
    pop ax
    mov bp, 40
    jmp short .bands

.b_vesa8:
    mov bp, 320
    cmp byte [dk_vesa_pal_dirty], 0
    je .bands
    push ax
    push bx
    push bp
    push ds
    pop es
    mov si, dk_palbuf
    mov ax, 16
    xor cx, cx
    mov dx, 240
    call OSAPI_GFX_BLITD
    mov byte [dk_vesa_pal_dirty], 0
    pop bp
    pop bx
    pop ax

.bands:
    xor si, si
    mov di, DK_CONT_H / DK_BANDS
.band:
    mov es, [dk_last_fbsel]
    mov cx, DK_CONT_W
    mov dx, DK_CONT_H / DK_BANDS
    push ax
    push bx
    push si
    push bp
    cmp byte [dk_last_fmt], OS88_FMT_VESA8
    je .bd_8
    cmp byte [dk_last_fmt], OS88_FMT_MONO1
    je .bd_1
    call OSAPI_GFX_BLIT4
    jmp short .bd_done
.bd_8:
    call OSAPI_GFX_BLITD
    jmp short .bd_done
.bd_1:
    call OSAPI_GFX_BLIT1
.bd_done:
    pop bp
    pop si
    pop bx
    pop ax
    cmp di, DK_CONT_H
    jae .out
    call dk_mpump
    add bx, DK_CONT_H / DK_BANDS
    push ax
    mov ax, bp
    mov dx, DK_CONT_H / DK_BANDS
    mul dx
    add si, ax
    pop ax
    add di, DK_CONT_H / DK_BANDS
    jmp short .band

.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Window callbacks
; =============================================================================
dk_paint:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp byte [dk_has_frame], 0
    je .loading
    call dk_blit_window
    jmp short .chk_ab
.loading:
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov bx, si
    call OSAPI_WM_CONTENT
    mov bx, dx
    mov cx, ax
    add cx, DK_CONT_W - 1
    add dx, DK_CONT_H - 1
    call OSAPI_GFX_FILL
    mov si, dk_s_loading
    cmp byte [dk_dead], 0
    je .ldmsg
    mov si, dk_err_buf
.ldmsg:
    push ax
    push si
    xor cx, cx
.ldlen:
    lodsb
    or al, al
    jz .ldlen_d
    inc cx
    jmp short .ldlen
.ldlen_d:
    pop si
    pop ax
    shl cx, 1
    shl cx, 1
    neg cx
    add cx, DK_CONT_W / 2
    add cx, ax
    mov dx, bx
    add dx, 96
    mov ax, (CBLACK << 8) | CWHITE
    call OSAPI_FONT_RUN
.chk_ab:
    pop si
    cmp byte [dk_abon], 0
    je .out
    push si
    mov bx, si
    mov si, dk_ablines
    call os88ui_about_d
    pop si
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_onwake:
    push ax
    push bx
    push dx

    cmp byte [dk_quit_req], 0
    je .no_q0
    jmp .do_close
.no_q0:
    cmp byte [dk_dead], 0
    je .live
    jmp .out
.live:
    cmp byte [dk_inited], 0
    jne .running
    mov byte [dk_inited], 1
    mov ax, DUKE_CMD_INIT
    call dk_call32
    jc .fault_out
    cmp ax, 2
    je .do_close
    test dx, 0x8000
    jz .init_ok
    jmp .do_close
.init_ok:
    mov bx, [dk_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.running:
    cmp byte [dk_want_fsx], 0
    je .step_win
    mov byte [dk_want_fsx], 0
    call dk_enter_fsx
    cmp byte [dk_quit_req], 0
    jne .do_close
    cmp byte [dk_err_buf], 0
    jne .do_close
    mov bx, [dk_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.step_win:
    mov ax, DUKE_CMD_STEP
    call dk_call32
    jc .fault_out
    cmp ax, 2
    je .do_close
    test dx, 0x8000
    jnz .do_close
    cmp byte [dk_want_fsx], 0
    jne .repost
    mov bx, [dk_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.repost:
    mov bx, [dk_win]
    call OSAPI_WM_WAKE
    jmp .out

.fault_out:
    call dk_fault_line
.do_close:
    cmp byte [dk_err_buf], 0
    je .closew
    cmp byte [dk_dead], 0
    jne .closew
    mov byte [dk_dead], 1
    mov byte [dk_quit_req], 0
    call dk_snd_close
    mov byte [dk_has_frame], 0
    push cx
    push si
    push es
    push ds
    pop es
    mov si, dk_err_buf
    xor cx, cx
    call OSAPI_TOAST
    pop es
    call OSAPI_GFX_LOCK
    mov bx, [dk_win]
    call OSAPI_WM_CLIP_SET
    jc .dc_unlk
    mov si, bx
    call dk_paint
    call OSAPI_WM_CLIP_CLEAR
.dc_unlk:
    call OSAPI_GFX_UNLOCK
    pop si
    pop cx
    jmp .out
.closew:
    mov bx, [dk_win]
    call OSAPI_WM_CLOSE
.out:
    pop dx
    pop bx
    pop ax
    ret

dk_fault_line:
    mov [dk_tmp_sz], ax
    mov al, '!'
    out 0xE9, al
    mov ax, [dk_ctx + MEGA32_FVEC]
    call dk_e9_hex16
    mov al, '@'
    out 0xE9, al
    mov ax, [dk_ctx + MEGA32_FEIP + 2]
    call dk_e9_hex16
    mov ax, [dk_ctx + MEGA32_FEIP]
    call dk_e9_hex16
    mov al, 10
    out 0xE9, al

    push cx
    push si
    push di
    mov si, dk_s_fhead
    mov di, dk_err_buf
.h:
    lodsb
    or al, al
    jz ._d
    mov [di], al
    inc di
    jmp short .h
._d:
    mov ax, [dk_ctx + MEGA32_FVEC]
    or ax, ax
    jnz ._v
    mov ax, [dk_tmp_sz]
    mov [dk_ctx + MEGA32_FEIP], ax
    mov word [dk_ctx + MEGA32_FEIP + 2], 0
    xor ax, ax
._v:
    mov cx, 3
    call dk_hexn
    mov byte [di], ' '
    mov byte [di + 1], '@'
    add di, 2
    mov ax, [dk_ctx + MEGA32_FEIP + 2]
    mov cx, 4
    call dk_hexn
    mov ax, [dk_ctx + MEGA32_FEIP]
    mov cx, 4
    call dk_hexn
    mov byte [di], 0
    pop di
    pop si
    pop cx
    ret

dk_hexn:
    push bx
    push dx
    mov dx, ax
    mov bx, cx
    shl bx, 1
    shl bx, 1
    mov ax, 16
    sub ax, bx
    xchg ax, cx
    rol dx, cl
    mov cx, ax
.hn:
    rol dx, 1
    rol dx, 1
    rol dx, 1
    rol dx, 1
    mov al, dl
    and al, 0x0F
    add al, '0'
    cmp al, '9'
    jbe .hp
    add al, 7
.hp:
    mov [di], al
    inc di
    loop .hn
    pop dx
    pop bx
    ret

dk_e9_hex16:
    push ax
    push cx
    push dx
    mov dx, ax
    mov cx, 4
.l:
    rol dx, 1
    rol dx, 1
    rol dx, 1
    rol dx, 1
    mov al, dl
    and al, 0x0F
    add al, '0'
    cmp al, '9'
    jbe .p
    add al, 7
.p:
    out 0xE9, al
    loop .l
    pop dx
    pop cx
    pop ax
    ret

dk_ontimer:
    mov bx, si
    call OSAPI_WM_WAKE
    ret

dk_onkey:
    cmp ax, KEY_ALTENTER
    jne .latch
    call dk_req_fsx
    ret
.latch:
    push ax
    push bx
    push cx
    mov al, ah
    and al, 0x7F
    jz .ldone
    mov bl, al
    xor bh, bh
    mov cl, 3
    shr bx, cl
    mov cl, al
    and cl, 7
    mov al, 1
    shl al, cl
    or [dk_key_latch + bx], al
.ldone:
    pop cx
    pop bx
    pop ax
    ret

dk_onclick:
    mov bx, dk_abon
    mov ax, dk_paint
    jmp os88ui_abdismiss

dk_oncmd:
    cmp al, 0
    je .cmd_fsx
    cmp al, 1
    je .cmd_pause
    cmp al, 2
    je .cmd_quit
    ret
.cmd_fsx:
    jmp short dk_req_fsx
.cmd_pause:
    mov byte [dk_pause_req], 1
    ret
.cmd_quit:
    mov byte [dk_quit_req], 1
    mov bx, si
    call OSAPI_WM_WAKE
    ret

dk_req_fsx:
    cmp byte [dk_can_fsx], 0
    je .nofsx
    mov byte [dk_want_fsx], 1
    mov bx, [dk_win]
    call OSAPI_WM_WAKE
    ret
.nofsx:
    push es
    push ds
    pop es
    mov si, dk_s_nofsx
    xor cx, cx
    call OSAPI_TOAST
    pop es
    ret

dk_about:
    mov byte [dk_abon], 1
    mov bx, si
    mov si, dk_ablines
    jmp os88ui_about

dk_onclose:
    mov byte [dk_quit_req], 1
    call dk_snd_close
    mov cx, 64
.mw:
    cmp byte [dk_mbusy], 0
    je .mwok
    call OSAPI_TASK_YIELD
    loop .mw
.mwok:
    mov dx, [dk_arena_sel]
    or dx, dx
    jz .ok
    mov word [dk_arena_sel], 0
    call OSAPI_MEM_FREE
.ok:
    clc
    ret

; =============================================================================
; Fullscreen Mode 13h (320x200x256) bracket
; =============================================================================
dk_enter_fsx:
    push ax
    push bx
    push cx
    push dx
    mov bx, [dk_win]
    mov dx, 1 << FSXM_VGA13
    call fsxw_pick
    jc .out
    call OSAPI_GFX_LOCK             ; W_ONWAKE holds none; fsx_run wants it
    mov ax, dk_fsx_proc             ; held (SPEC.md 53.1, 53.6)
    mov cl, 0
    call OSAPI_FSX_RUN
    pushf
    call OSAPI_GFX_UNLOCK
    popf
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_fsx_proc:
    push ax
    push bx
    push cx
    push dx
    push di
    push es

    push ds
    pop es
    mov di, dk_fsi
    mov al, FSXM_VGA13
    call OSAPI_FSX_MODE
    jc .out

    call OSAPI_MOUSE_REL
    OS88_ALTENTER_SEED

    mov byte [dk_in_fsx], 1
    mov byte [dk_bracket], 1
    mov ax, DUKE_CMD_FSX_LOOP
    call dk_call32
    jnc .ran
    call dk_fault_line
.ran:
    mov byte [dk_in_fsx], 0
    mov byte [dk_bracket], 0
    mov byte [dk_vesa_pal_dirty], 1 ; mode set reloads DAC 0..15 only
    cmp byte [dk_last_fmt], OS88_FMT_VGA13
    jne .out
    mov byte [dk_has_frame], 0      ; quit/fault: no windowed frame staged

.out:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Window template, class, menus, and static strings
; =============================================================================
dk_tpl:
    dw 160, 100, DK_WIN_W, DK_WIN_H
    dw dk_ttl, dk_cls

    OS88_CLASS dk_cls, 0, \
        PAINT,   dk_paint, \
        ONKEY,   dk_onkey, \
        ONCLICK, dk_onclick, \
        ABOUT,   dk_about, \
        ONWAKE,  dk_onwake, \
        ONCLOSE, dk_onclose, \
        ONTIMER, dk_ontimer

    OS88_MENUSET dk_menus, dk_ttl, dk_oncmd
        OS88_MENU dk_m_game, dk_i_game, 3
    OS88_MENUSET_END dk_menus

dk_ttl:      db 'Duke Nukem 3D', 0
dk_m_game:   db 'Game', 0
dk_i_game:   dw dk_it_fsx, dk_it_pause, dk_it_quit
dk_it_fsx:   db 'Full Screen', 0
dk_it_pause: db 'Pause', 0
dk_it_quit:  db 'Quit', 0

dk_s_binname: db 'DUKE32.BIN', 0
dk_s_loading: db 'Loading Duke Nukem 3D...', 0
dk_ext_grp:   db 'GRP', 0
dk_ext_bin:   db 'BIN', 0
dk_ext_o88:   db 'O88', 0

dk_grp_list:
    dw dk_g1, 0
dk_g1: db 'DUKE3D.GRP', 0

TOASTSTR dk_s_nomega, 'Needs kern_mega + 386+'
TOASTSTR dk_s_no386,  'Needs a 386+ CPU'
TOASTSTR dk_s_nomem,  'Need 5.5MB extended RAM'
TOASTSTR dk_s_noflat, '32-bit segment refused'
TOASTSTR dk_s_oldk,   'Needs a newer os8088'
TOASTSTR dk_s_noldt,  'Out of LDT selectors'
TOASTSTR dk_s_nobin,  'Missing DUKE32.BIN'
TOASTSTR dk_s_nogrp,  'No DUKE3D.GRP found'
TOASTSTR dk_s_nofsx,  'No Mode 13h display'
dk_s_fhead: db 'Duke fault ', 0

dk_ablines:
    dw dk_ab1, dk_ab2, dk_ab3, dk_ab4, dk_ab5, 0
dk_ab1: db 'Duke Nukem 3D for os8088', 0
dk_ab2: db '32-bit i386 protected mode', 0
dk_ab3: db 'Engine: Build / 3DR (GPLv2)', 0
dk_ab4: db 'Alt+Enter: Window / Fullscreen', 0
dk_ab5: db 'Arrows/Ctrl/Space/A/Z/Esc', 0


; =============================================================================
; SOUND (SPEC.md 144.4): the effects stream, the FM claim and the music queue
; =============================================================================

dk_snd_open:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp byte [dk_sopen], 0
    je .first
    jmp .fill
.first:
    mov byte [dk_sopen], 1
    mov ax, [dk_sndinfo + 16]
    mov [dk_mq_off], ax
    mov ax, [dk_sndinfo + 18]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, [dk_arena_sel]
    mov [dk_mq_sel], ax
    call OSAPI_SND_CAPS             ; AX = caps, DX bit 1 = sound driver loaded
    test dl, 2
    jnz .card
    jmp .fill
.card:
    mov [dk_scaps], ax
    test ax, SND_CAP_PCM_BG
    jz .fm
    xor cl, cl
    test ax, SND_CAP_STEREO
    jz .try
    mov cl, SND_FMT_STEREO
    test ax, SND_CAP_PCM16
    jz .try
    mov cl, SND_FMT_STEREO | SND_FMT_16
.try:
    mov [dk_sfmt], cl
    call dk_pcm_try
    jnc .fm
    mov cl, [dk_sfmt]
    or cl, cl
    jz .nopcm
    cmp cl, SND_FMT_STEREO
    je .mono
    mov cl, SND_FMT_STEREO
    jmp short .try
.mono:
    xor cl, cl
    jmp short .try
.nopcm:
    mov byte [dk_sfmt], 0
.fm:
    test word [dk_scaps], SND_CAP_FM
    jz .fill
    mov bh, DRVC_SOUND
    mov bl, SNDV_IDENT
    call OSAPI_DRV_CALL
    jc .fill
    cmp ax, SND_SIG
    jne .fill
    mov al, SND_FM_INFO
    call OSAPI_SND_FM
    jc .fill
    xor cl, cl
    cmp al, SND_OPL3
    jne .claim
    mov cl, 1
.claim:
    mov al, SND_FM_CLAIM
    call OSAPI_SND_FM
    jc .fill
    mov [dk_sfm], al
    mov [dk_sfmch], ah
    mov es, [dk_mq_sel]
    mov bx, [dk_mq_off]
    mov ax, [es:bx + DK_MQ_FLUSHSEQ]
    mov [dk_mseq], ax
    mov byte [dk_mq_on], 1
    call dk_mw_hire
.fill:
    mov di, dk_sndinfo
    xor ax, ax
    mov cx, 8
.z:
    mov [di], ax
    add di, 2
    loop .z
    mov al, [dk_spcm]
    mov [dk_sndinfo + 0], al
    or al, al
    jz .nofmt
    mov al, [dk_sfmt]
    mov [dk_sndinfo + 1], al
    mov al, [dk_sshift]
    mov [dk_sndinfo + 2], al
    mov word [dk_sndinfo + 4], DK_SND_RATE
    mov ax, [dk_rseg]
    mov [dk_sndinfo + 6], ax
    mov ax, [dk_rlen]
    mov [dk_sndinfo + 8], ax
    mov ax, [dk_sblk]
    mov [dk_sndinfo + 10], ax
    mov word [dk_sndinfo + 12], DK_SND_OPEN0
.nofmt:
    mov al, [dk_sfm]
    mov [dk_sndinfo + 3], al
    mov al, [dk_sfmch]
    mov [dk_sndinfo + 14], al
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dk_pcm_try:
    xor cl, cl
    mov al, [dk_sfmt]
    test al, SND_FMT_STEREO
    jz .sh
    inc cl
    test al, SND_FMT_16
    jz .sh
    inc cl
.sh:
    mov [dk_sshift], cl
    mov ax, 8192
    shl ax, cl
    mov [dk_rlen], ax
    mov cl, 4
    shr ax, cl
    inc ax
    mov cx, ax
    mov bl, MEMP_CONV + MEMP_DMAPOOL + MEMP_CLAIM_HI
    call OSAPI_MEM_P
    jnc .got
    jmp .no
.got:
    mov [dk_rseg], dx
    mov es, dx
    xor di, di
    mov cx, [dk_rlen]
    shr cx, 1
    mov ax, 0x8080
    test byte [dk_sfmt], SND_FMT_16
    jz .fillr
    xor ax, ax
.fillr:
    cld
    rep stosw
    mov di, [dk_rlen]
    mov word [es:di + SND_EXT_TOTAL], DK_SND_OPEN0
    mov word [es:di + SND_EXT_CONS], 0
    mov ah, [dk_sfmt]
    or ah, ah
    jz .open
    mov al, SND_V_FMT
    call OSAPI_SND_STREAM
    jc .free
    or ax, ax
    jnz .free
.open:
    mov ah, [dk_sshift]
    inc ah
    mov cl, SND_OPENF_RLSH
    shl ah, cl
    or ah, SND_OPENF_RING + SND_OPENF_EXT
    test word [dk_scaps], SND_CAP_EXTBLK
    jz .nblk
    or ah, 3 << SND_OPENF_BLKSH
.nblk:
    xor al, al
    mov dx, DK_SND_RATE
    mov di, [dk_rseg]
    xor si, si
    mov cx, DK_SND_OPEN0
    call OSAPI_SND_STREAM
    jc .free
    mov [dk_shand], ah
    mov byte [dk_spcm], 1
    mov ax, 2048
    test word [dk_scaps], SND_CAP_ADPCM4Q
    jz .half
    mov ax, 4096
.half:
    test word [dk_scaps], SND_CAP_EXTBLK
    jz .blk
    mov cl, 3
    shr ax, cl
.blk:
    mov [dk_sblk], ax
    clc
    ret
.free:
    mov dx, [dk_rseg]
    call OSAPI_MEM_FREE
    mov word [dk_rseg], 0
.no:
    stc
    ret

dk_snd_close:
    push ax
    push dx
    cmp byte [dk_spcm], 0
    je .fm
    mov byte [dk_spcm], 0
    mov al, 2
    mov ah, [dk_shand]
    call OSAPI_SND_STREAM
    mov dx, [dk_rseg]
    mov word [dk_rseg], 0
    or dx, dx
    jz .fm
    call OSAPI_MEM_FREE
.fm:
    mov byte [dk_mq_on], 0
    cmp byte [dk_sfm], 0
    je .out
    mov byte [dk_sfm], 0
    mov al, 3
    call OSAPI_SND_FM
.out:
    pop dx
    pop ax
    ret

dk_snd_kick:
    push cx
    push dx
    cmp byte [dk_spcm], 0
    je .stale
    mov al, 3
    mov ah, [dk_shand]
    call OSAPI_SND_STREAM
    jc .stale
    cmp ax, SND_ST_UNDER
    jne .out
    push ax
    mov cx, [dk_hc_a1]
    mov al, 1
    mov ah, [dk_shand]
    call OSAPI_SND_STREAM
    pop ax
    jmp short .out
.stale:
    mov ax, SND_ST_STALE
.out:
    pop dx
    pop cx
    ret

dk_mw_hire:
    cmp byte [dk_mwon], 0
    jne .r
    push ax
    push bx
    cmp byte [dk_bracket], 0        ; in the bracket dk_enter_fsx holds the
    jne .hold                       ; lock already, and it is not re-entrant
    call OSAPI_GFX_LOCK
.hold:
    mov ax, dk_mworker
    mov bx, [dk_win]
    call OSAPI_TASK_SPAWN
    pushf
    cmp byte [dk_bracket], 0
    jne .held
    call OSAPI_GFX_UNLOCK
.held:
    popf
    pop bx
    pop ax
    jc .r
    mov byte [dk_mwon], 1
    OS88_WORKER_RESTARTABLE dk_mworker
.r:
    ret

dk_mpump:
    cmp byte [dk_mq_on], 0
    jne .on
    ret
.on:
    pushf
    cli
    cmp byte [dk_mbusy], 0
    je .take
    popf
    ret
.take:
    mov byte [dk_mbusy], 1
    popf
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    call dk_clock
    mov [dk_mnow], ax
    mov [dk_mnow + 2], dx
    mov byte [dk_mhas], 0
    mov es, [dk_mq_sel]
    mov bx, [dk_mq_off]
    mov ax, [es:bx + DK_MQ_FLUSHSEQ]
    cmp ax, [dk_mseq]
    je .nf
    mov [dk_mseq], ax
    mov ax, [es:bx + DK_MQ_FLUSHTO]
    mov [es:bx + DK_MQ_TAIL], ax
.nf:
    xor cx, cx
    mov di, dk_mbuf
    mov byte [dk_mbank], 0
.next:
    mov si, [es:bx + DK_MQ_TAIL]
    cmp si, [es:bx + DK_MQ_HEAD]
    je .send
    mov bp, si
    shl bp, 1
    shl bp, 1
    shl bp, 1
    add bp, bx
    add bp, DK_MQ_ENT
    test byte [es:bp + 7], DK_MQF_NOW
    jnz .due
    mov ax, [es:bp]
    mov dx, [es:bp + 2]
    sub ax, [dk_mnow]
    sbb dx, [dk_mnow + 2]
    js .late
    or ax, dx
    jz .due
    mov ax, [es:bp]
    mov [dk_mnext], ax
    mov ax, [es:bp + 2]
    mov [dk_mnext + 2], ax
    mov byte [dk_mhas], 1
    jmp .send
.late:
    not dx
    neg ax
    sbb dx, -1
    cmp dx, 64
    jb .lsh
    mov ax, 0xFFFF
    jmp short .lmax
.lsh:
    push cx
    mov cx, 6
.lsr:
    shr dx, 1
    rcr ax, 1
    loop .lsr
    pop cx
.lmax:
    cmp ax, 932
    jb .lcnt
    inc word [es:bx + DK_MQ_LATEN]
.lcnt:
    cmp ax, [es:bx + DK_MQ_LATE]
    jbe .due
    mov [es:bx + DK_MQ_LATE], ax
.due:
    cmp cx, DK_MBATCH - 2
    jb .room
    cmp byte [dk_mone], 0
    je .full
    mov byte [dk_mhas], 1
    mov ax, [dk_mnow]
    mov [dk_mnext], ax
    mov ax, [dk_mnow + 2]
    mov [dk_mnext + 2], ax
    jmp .send
.full:
    call .flush
.room:
    mov al, [es:bp + 6]
    cmp al, [dk_mbank]
    je .same
    mov [dk_mbank], al
    mov byte [di], 0
    mov [di + 1], al
    add di, 2
    inc cx
.same:
    mov ax, [es:bp + 4]
    mov [di], ax
    add di, 2
    inc cx
    inc si
    cmp si, [es:bx + DK_MQ_N]
    jb .st
    xor si, si
.st:
    mov [es:bx + DK_MQ_TAIL], si
    jmp .next
.send:
    call .flush
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    mov byte [dk_mbusy], 0
    ret
.flush:
    jcxz .fr
    push bx
    push si
    push bp
    push es
    push ds
    pop es
    mov si, dk_mbuf
    mov bh, DRVC_SOUND
    mov bl, SNDV_OPLW
    call OSAPI_DRV_CALL
    pop es
    pop bp
    pop si
    pop bx
.fr:
    xor cx, cx
    mov di, dk_mbuf
    mov byte [dk_mbank], 0
    ret

dk_clock:
    call pit_now
    cmp byte [dk_cseed], 0
    je .seed
    push ax
    push dx
    sub ax, [dk_clast]
    sbb dx, [dk_clast + 2]
    pop dx
    pop ax
    jns .new
    mov ax, [dk_clast]
    mov dx, [dk_clast + 2]
    ret
.seed:
    mov byte [dk_cseed], 1
.new:
    mov [dk_clast], ax
    mov [dk_clast + 2], dx
    ret

dk_mworker:
.loop:
    mov bx, [dk_win]
    call OSAPI_TASK_ALIVE
    cmp byte [dk_mq_on], 0
    je .sleep
    pushf
    cli
    mov byte [dk_mone], 1
    call dk_mpump
    mov byte [dk_mone], 0
    popf
    cmp byte [dk_mhas], 0
    je .sleep
    call dk_clock
    mov cx, [dk_mnext]
    mov si, [dk_mnext + 2]
    sub cx, ax
    sbb si, dx
    js .yield
    or si, si
    jnz .sleep
.yield:
    call OSAPI_TASK_YIELD
    jmp short .loop
.sleep:
    mov ax, 1
    call OSAPI_TASK_SLEEP
    jmp short .loop

; --- Shared includes (before OS88_BSS) ---------------------------------------
%include "os88pit.inc"
%include "os88fsxw.inc"
%include "os88rseq.inc"
%include "os88alt.inc"

%define OS88UI_ABOUT
%define OS88UI_NOBTN
%define OS88UI_ABDISMISS
%include "os88ui.inc"

; =============================================================================
; Loader-zeroed BSS
; =============================================================================
dk_win          equ os88_image_end + 0
dk_arena_sel    equ dk_win + 2
dk_arena_kb     equ dk_arena_sel + 2
dk_cs32         equ dk_arena_kb + 2
dk_arena_bytes  equ dk_cs32 + 2
dk_stack_top    equ dk_arena_bytes + 4
dk_stack_bot    equ dk_stack_top + 4
dk_entry_eip    equ dk_stack_bot + 4
dk_bss_end      equ dk_entry_eip + 4
dk_grp_clu      equ dk_bss_end + 4
dk_grp_drv      equ dk_grp_clu + 2
dk_vid_kind     equ dk_grp_drv + 1
dk_vid_bpp      equ dk_vid_kind + 1
dk_can_fsx      equ dk_vid_bpp + 1
dk_in_fsx       equ dk_can_fsx + 1
dk_want_fsx     equ dk_in_fsx + 1
dk_inited       equ dk_want_fsx + 1
dk_has_frame    equ dk_inited + 1
dk_quit_req     equ dk_has_frame + 1
dk_pause_req    equ dk_quit_req + 1
dk_abon         equ dk_pause_req + 1
dk_last_fmt     equ dk_abon + 1
dk_vesa_pal_dirty equ dk_last_fmt + 1
dk_t0           equ dk_vesa_pal_dirty + 1
dk_last_fbsel   equ dk_t0 + 2
dk_tmp_sz       equ dk_last_fbsel + 2
dk_tmp_off      equ dk_tmp_sz + 4
dk_tmp_dst      equ dk_tmp_off + 4
dk_hc_fn        equ dk_tmp_dst + 4
dk_hc_a1        equ dk_hc_fn + 2
dk_hc_a2        equ dk_hc_a1 + 4
dk_hc_a3        equ dk_hc_a2 + 4
dk_ctx          equ dk_hc_a3 + 4
dk_fsi          equ dk_ctx + MEGA32_SIZE
dk_ld_rseq      equ dk_fsi + FSI_SIZE
dk_find_buf     equ dk_ld_rseq + FSEQ_SIZE
dk_grp_name     equ dk_find_buf + OSAPI_FIND_SZ
dk_fname_tmp    equ dk_grp_name + 16
dk_title_buf    equ dk_fname_tmp + 16
dk_err_buf      equ dk_title_buf + 32
dk_sysinfo      equ dk_err_buf + 32
dk_oreq         equ dk_sysinfo + 48
dk_ioreq        equ dk_oreq + 12
dk_inbuf        equ dk_ioreq + 16
dk_key_latch    equ dk_inbuf + 24
dk_pres         equ dk_key_latch + 16
dk_log_buf      equ dk_pres + 12
dk_fslots       equ dk_log_buf + 128            ; DK_MAXF * DK_FSLOT_SZ (512 bytes)
dk_palbuf       equ dk_fslots + DK_MAXF * DK_FSLOT_SZ
dk_x87          equ dk_palbuf + 768
dk_dead         equ dk_x87 + 1
dk_sndinfo      equ dk_dead + 1
dk_mbuf         equ dk_sndinfo + 32
dk_mq_sel       equ dk_mbuf + DK_MBATCH * 2
dk_mq_off       equ dk_mq_sel + 2
dk_mseq         equ dk_mq_off + 2
dk_mnow         equ dk_mseq + 2
dk_mnext        equ dk_mnow + 4
dk_rseg         equ dk_mnext + 4
dk_rlen         equ dk_rseg + 2
dk_sblk         equ dk_rlen + 2
dk_scaps        equ dk_sblk + 2
dk_sopen        equ dk_scaps + 2
dk_spcm         equ dk_sopen + 1
dk_sfmt         equ dk_spcm + 1
dk_sshift       equ dk_sfmt + 1
dk_shand        equ dk_sshift + 1
dk_sfm          equ dk_shand + 1
dk_sfmch        equ dk_sfm + 1
dk_mq_on        equ dk_sfmch + 1
dk_mbusy        equ dk_mq_on + 1
dk_mhas         equ dk_mbusy + 1
dk_mbank        equ dk_mhas + 1
dk_mwon         equ dk_mbank + 1
dk_clast        equ dk_mwon + 1
dk_cseed        equ dk_clast + 4
dk_mone         equ dk_cseed + 1
dk_bracket      equ dk_mone + 1                 ; dk_fsx_proc's call32 is running
dk_bss_total    equ (dk_bracket + 1) - os88_image_end

    OS88_BSS dk_bss_total
    OS88_IMAGE_END
