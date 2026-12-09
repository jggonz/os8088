; =============================================================================
; os8088 - apps/doom/doom.asm (SPEC.md 141)
;
; DOOM for kern_mega on 386+ machines.
;
; Host 16-bit protected-mode package (OS88_HIGH | OS88_HIGHMEM) that:
;   1. Verifies kern_mega (CPU_F_PM) + 386+ CPU (CPU_386) and refuses cleanly
;      otherwise (SPEC.md 20.18, 47).
;   2. Claims a contiguous non-bridged pool block above 1MB via OSAPI_MEM_HUGE
;      (HUGE_NOBRIDGE, 3..8 MB) and wraps it in a 32-bit flat LDT pair via
;      OSAPI_SEG SEG_FLAT32 (SPEC.md 50.6.11, 141.2).
;   3. Loads DOOM32.BIN (compiled id Software DOOM / doomgeneric C engine) at
;      flat offset 0x1000, zeroes BSS, and discovers an IWAD (DOOM1.WAD,
;      DOOM.WAD, DOOM2.WAD, FREEDOOM.WAD, or OSAPI_ARG_FILE).
;   4. Runs DOOM either inside a 320x200 desktop window (VESA 8bpp BLITD,
;      VGA/EGA 4bpp Bayer-dithered BLIT4, or 1bpp Bayer-dithered BLIT1) or in
;      fullscreen VGA Mode 13h (320x200x256 via OSAPI_FSX_RUN + FSXM_VGA13),
;      toggling seamlessly at runtime via Alt+Enter or Game > Full Screen.
; =============================================================================

%include "os88api.inc"
%include "sndpkg.inc"                   ; SOUND.DRV's FM door (SPEC.md 34.12, 141.6)

    OS88_HEADER 'DOOM', dm_entry, OS88_F_ICON | OS88_F_ASSOC, OS88_STACK_DEFAULT | OS88_HIGH | OS88_HIGHMEM

    OS88_ICON16
%include "doomicon.inc"
    OS88_ICON16_END

    OS88_ASSOC16
    db 1
    OS88_ASSOC_EXT 'WAD'
    OS88_ASSOC16_END

DM_CONT_W       equ 320
DM_CONT_H       equ 200
DM_BANDS        equ 4               ; dm_blit_window's bands (DM_CONT_H / 4 = 50 rows)
DM_WIN_W        equ DM_CONT_W + 2
DM_WIN_H        equ DM_CONT_H + TITLE_H + 1

DM_MIN_KB       equ 3072            ; minimum 3MB contiguous extended RAM
DM_MAX_KB       equ 8192            ; cap arena at 8MB
DM_STACK_SIZE   equ 65536           ; 64KB 32-bit stack at top of arena
DM_LOAD_OFF     equ 0x1000          ; flat offset where DOOM32.BIN loads

; Hostcall IDs (must match apps/doom/os88doom.h)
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
HC_SND_OPEN     equ 14              ; SPEC.md 141.6.5
HC_SND_CLOSE    equ 15
HC_AUDIO_POLL   equ 16
HC_SND_KICK     equ 17

; Sound (SPEC.md 141.6)
DM_SND_RATE     equ 11025           ; DOOM's own rate
DM_SND_OPEN0    equ 4096            ; silence the open stages: a full half, any DSP
DM_MBATCH       equ 64              ; {register, value} pairs a SNDV_OPLW batch
DM_MQ_HEAD      equ 0               ; os88_musq_t (apps/doom/os88doom.h)
DM_MQ_TAIL      equ 2
DM_MQ_N         equ 4
DM_MQ_FLUSHTO   equ 6
DM_MQ_FLUSHSEQ  equ 8
DM_MQ_LATE      equ 10              ; dw: the worst lateness, 64-count units
DM_MQ_LATEN     equ 12              ; dw: writes played over 50 ms late
DM_MQ_ENT       equ 16              ; entries: dd time, db reg, val, bank, flags
DM_MQF_NOW      equ 1

OS88_FMT_VGA13  equ 0
OS88_FMT_VESA8  equ 1
OS88_FMT_VGA4   equ 2
OS88_FMT_MONO1  equ 3

OS88_IN_FOCUSED   equ 0x01
OS88_IN_FSX       equ 0x02
OS88_IN_QUIT      equ 0x04
OS88_IN_MODECHG   equ 0x08
OS88_IN_PAUSE_TOG equ 0x10

DOOM_CMD_INIT     equ 0
DOOM_CMD_STEP     equ 1
DOOM_CMD_FSX_LOOP equ 2

DM_MAXF         equ 8
DM_FSLOT_SZ     equ 32              ; 1 used + 13 name + 2 pad + 16 FSEQ cursor

; =============================================================================
; dm_entry - package entry point (SPEC.md 20.2)
; in:  DS = our segment, ES = KERNEL_SEG, IF = 1, gfx lock NOT held
; out: CF = 0, BX = window ptr; or CF = 1 to abort
; =============================================================================
dm_entry:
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
    mov byte [dm_x87], 1            ; (141.3.1); a 386SX with an empty
.no_x87:                            ; socket runs the integer path

    ; --- 2. Arm Alt+Enter and key-state map (SPEC.md 9.7, 11.2.1.1) ----------
    OS88_ALTENTER_ARM

    ; --- 3. Save launch folder & tick base -----------------------------------
    call OSAPI_FILE_HERE            ; DX = cluster, BL = drive
    mov [dm_wad_clu], dx
    mov [dm_wad_drv], bl
    call OSAPI_GET_TICKS
    mov [dm_t0], ax

    ; --- 4. Size and claim contiguous non-bridged extended-memory arena ------
    xor ax, ax
    mov bx, HUGE_NOBRIDGE
    call OSAPI_MEM_HUGE             ; AX = largest contiguous pool KB
    jc .no_mem
    cmp ax, DM_MIN_KB + 128
    jb .no_mem
    sub ax, 128                     ; leave 128KB pool headroom for kernel/drivers
    cmp ax, DM_MAX_KB
    jbe .kb_ok
    mov ax, DM_MAX_KB
.kb_ok:
    and ax, 0xFFC0                  ; 64KB multiple
    mov [dm_arena_kb], ax
    mov bx, HUGE_NOBRIDGE
    call OSAPI_MEM_HUGE             ; CF=0 -> DX = first 64KB selector, CX = 8
    jc .no_mem
    mov [dm_arena_sel], dx

    ; --- 5. Wrap arena in 32-bit flat (code32, data32) LDT pair --------------
    mov ax, [dm_arena_kb]
    mov bl, SEG_FLAT32
    call OSAPI_SEG                  ; CF=0 -> DX = code32, AX = granted KB
    jc .no_flat32
    mov [dm_cs32], dx
    mov [dm_arena_kb], ax

    ; Compute 32-bit arena_bytes = dm_arena_kb * 1024 and stack_top
    ; arena_bytes_hi = dm_arena_kb >> 6, arena_bytes_lo = dm_arena_kb << 10
    mov cx, ax
    mov dx, ax
    push cx
    mov cl, 6
    shr dx, cl
    pop ax
    mov cl, 10
    shl ax, cl
    mov [dm_arena_bytes], ax
    mov [dm_arena_bytes + 2], dx
    ; stack_top = arena_bytes - 16
    sub ax, 16
    sbb dx, 0
    mov [dm_stack_top], ax
    mov [dm_stack_top + 2], dx
    ; stack_bottom = arena_bytes - DM_STACK_SIZE (65536 -> dec dx!)
    mov ax, [dm_arena_bytes]
    mov dx, [dm_arena_bytes + 2]
    dec dx
    mov [dm_stack_bot], ax
    mov [dm_stack_bot + 2], dx

    ; --- 6. Load DOOM32.BIN from launch folder into flat 0x1000 --------------
    call dm_load_doom32
    jc .no_bin

    ; --- 7. Discover IWAD (OSAPI_ARG_FILE or standard names) -----------------
    call dm_find_iwad
    jc .no_wad

    ; --- 8. Center window on primary usable desktop --------------------------
    call OSAPI_VIDEO                ; AX = width, BX = height, CX = dock_top, DL = kind, DH = bpp
    mov [dm_vid_kind], dl
    mov [dm_vid_bpp], dh
    sub ax, DM_WIN_W
    jnc .xok
    xor ax, ax
.xok:
    shr ax, 1
    mov [dm_tpl + 0], ax
    mov ax, cx
    sub ax, MBAR_H
    sub ax, DM_WIN_H
    jnc .yok
    xor ax, ax
.yok:
    shr ax, 1
    add ax, MBAR_H
    mov [dm_tpl + 2], ax

    ; --- 9. Create window, register menus, arm first wake --------------------
    mov si, dm_tpl
    call OSAPI_WM_CREATE            ; BX = window ptr
    jc .fail_free
    mov [dm_win], bx
    OS88_REGION_MOVABLE

    ; Check if any display supports Mode 13h fullscreen
    push bx
    mov dx, 1 << FSXM_VGA13
    call fsxw_pick
    pop bx
    jc .no_fsx_cap
    mov byte [dm_can_fsx], 1
.no_fsx_cap:
    mov si, dm_menus
    call OSAPI_MENU_SET

    ; Post initial wake so DOOM_CMD_INIT runs on UI task once window is shown
    call OSAPI_WM_WAKE

    pop di
    pop si
    clc
    ret

.no_mega:
    mov si, dm_s_nomega
    jmp short .toast_abort
.no_386:
    mov si, dm_s_no386
    jmp short .toast_abort
.no_mem:
    mov si, dm_s_nomem
    jmp short .toast_abort
.no_flat32:                         ; WHY, from OSAPI_SEG's reason in AX:
    mov si, dm_s_oldk               ; a kernel from before SEG_FLAT32 (the
    cmp ax, 4                       ; Wire or a copy brought DOOM to an older
    ja .toast_free                  ; install) refuses the verb with AX kept
    mov si, dm_s_noldt              ; = the KB asked, never 4 or less; 4 =
    je .toast_free                  ; no LDT pair free; 2 or 3 the claim
    mov si, dm_s_noflat             ; (SPEC.md 50.6.11, 141.2)
    jmp short .toast_free
.no_bin:
    mov si, dm_s_nobin
    jmp short .toast_free
.no_wad:
    mov si, dm_s_nowad
.toast_free:
    mov dx, [dm_arena_sel]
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
; dm_load_doom32 - read DOOM32.BIN into flat offset 0x1000 and zero its BSS
; out: CF = 0 ok (dm_entry_eip, dm_bss_end filled), CF = 1 missing/bad
; =============================================================================
dm_load_doom32:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    ; Find DOOM32.BIN size
    mov si, dm_s_binname
    call dm_stat_file               ; CF=0 -> DX:AX = file size
    jc .fail
    mov [dm_tmp_sz], ax
    mov [dm_tmp_sz + 2], dx
    or ax, dx
    jz .fail

    ; Stream file into flat arena starting at 0x00001000 using os88_rseq
    mov di, dm_ld_rseq
    call os88_rseq_new
    mov word [dm_tmp_off], 0
    mov word [dm_tmp_off + 2], 0
    mov word [dm_tmp_dst], DM_LOAD_OFF
    mov word [dm_tmp_dst + 2], 0

.rd_loop:
    mov ax, [dm_tmp_off]
    mov dx, [dm_tmp_off + 2]
    cmp dx, [dm_tmp_sz + 2]
    ja .rd_done
    jb .rd_more
    cmp ax, [dm_tmp_sz]
    jae .rd_done
.rd_more:
    ; Compute chunk = min(32768, 65536 - (dst & 0xFFFF)) - always a 512B multiple!
    mov bx, [dm_tmp_dst]            ; offset in current 64KB window
    xor cx, cx
    sub cx, bx                      ; bytes left in this 64KB window (0 = 65536)
    jz .cap32
    cmp cx, 32768
    jbe .do_rd
.cap32:
    mov cx, 32768
.do_rd:
    ; Window selector = dm_arena_sel + (dst_hi << 3)
    mov dx, [dm_tmp_dst + 2]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dm_arena_sel]
    mov es, dx
    mov ax, [dm_tmp_off]
    mov dx, [dm_tmp_off + 2]
    mov si, dm_s_binname
    mov di, dm_ld_rseq
    call os88_rseq                  ; -> CF=0, DX:AX = bytes delivered
    jc .fail
    or ax, ax
    jz .rd_done
    add [dm_tmp_off], ax
    adc word [dm_tmp_off + 2], 0
    add [dm_tmp_dst], ax
    adc word [dm_tmp_dst + 2], 0
    jmp .rd_loop

.rd_done:
    ; Verify DM32 header at arena_sel:0x1000
    mov es, [dm_arena_sel]
    cmp word [es:DM_LOAD_OFF + 0], 'DM'
    jne .fail
    cmp word [es:DM_LOAD_OFF + 2], '32'
    jne .fail
    mov ax, [es:DM_LOAD_OFF + 4]
    mov dx, [es:DM_LOAD_OFF + 6]
    mov [dm_entry_eip], ax
    mov [dm_entry_eip + 2], dx
    mov ax, [es:DM_LOAD_OFF + 8]    ; bss_start
    mov dx, [es:DM_LOAD_OFF + 10]
    mov [dm_tmp_dst], ax
    mov [dm_tmp_dst + 2], dx
    mov ax, [es:DM_LOAD_OFF + 12]   ; bss_end
    mov dx, [es:DM_LOAD_OFF + 14]
    mov [dm_bss_end], ax
    mov [dm_bss_end + 2], dx

    ; Zero BSS (bss_start .. bss_end) across 64KB windows
.z_loop:
    mov ax, [dm_bss_end]
    sub ax, [dm_tmp_dst]
    mov dx, [dm_bss_end + 2]
    sbb dx, [dm_tmp_dst + 2]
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
    mov di, [dm_tmp_dst]
    xor bx, bx
    sub bx, di                      ; space left in current 64KB window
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
    mov dx, [dm_tmp_dst + 2]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dm_arena_sel]
    mov es, dx
    xor ax, ax
    push cx
    cld
    rep stosb
    pop cx
    add [dm_tmp_dst], cx
    adc word [dm_tmp_dst + 2], 0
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
; dm_find_iwad - find an IWAD in OSAPI_ARG_FILE or launch folder
; out: CF = 0 (dm_wad_name filled), CF = 1 none found
; =============================================================================
dm_find_iwad:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    ; 1. Check OSAPI_ARG_FILE (launched by double-clicking a .WAD)
    call OSAPI_ARG_FILE             ; CF=0: ES:SI = 8.3 name, DX = cluster, BL = drive
    jc .scan_names
    mov [dm_wad_clu], dx
    mov [dm_wad_drv], bl
    mov di, dm_wad_name
    mov cx, 12
.cparg:
    mov al, [es:si]
    mov [di], al
    or al, al
    jz .got
    inc si
    inc di
    loop .cparg
    mov byte [di], 0
    jmp short .got

.scan_names:
    mov bx, dm_iwad_list
.next_cand:
    mov si, [bx]
    or si, si
    jz .fail
    call dm_stat_file
    jnc .use_cand
    add bx, 2
    jmp short .next_cand

.use_cand:
    mov di, dm_wad_name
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
; dm_stat_file - find a file in [dm_wad_drv]/[dm_wad_clu] by case-insensitive 8.3 name
; in:  SI -> NUL filename (in DS)
; out: CF = 0, DX:AX = 32-bit file size; CF = 1 not found
; =============================================================================
dm_stat_file:
    push bx
    push cx
    push si
    push di
    push es

    ; Ensure we stand in DOOM's folder
    mov dx, [dm_wad_clu]
    mov bl, [dm_wad_drv]
    call OSAPI_FILE_GOTO_Q

    push ds
    pop es
    xor cx, cx                      ; start token = 0
.find_loop:
    mov di, dm_find_buf
    xor al, al                      ; expanded size
    call OSAPI_FILE_FIND_SEQ        ; CF=0 -> filled, CX = next token
    jc .not_found
    cmp word [dm_find_buf + 14], OSAPI_FT_DIR
    jae .find_loop                  ; skip folders and '..'
    ; Compare dm_find_buf+0 with SI case-insensitively
    push si
    mov di, dm_find_buf
    call dm_stricmp
    pop si
    jne .find_loop
    mov ax, [dm_find_buf + 18]
    mov dx, [dm_find_buf + 20]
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

; dm_stricmp - compare DS:SI and DS:DI case-insensitively -> ZF=1 equal
dm_stricmp:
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
; dm_flat_in - copy CX bytes from flat DX:AX into DS:DI
dm_flat_in:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov si, ax                      ; offset in window
.l:
    or cx, cx
    jz .done
    mov bx, dx
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, [dm_arena_sel]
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

; dm_flat_out - copy CX bytes from DS:SI into flat DX:AX
dm_flat_out:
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
    add bx, [dm_arena_sel]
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

; dm_flat_cstr - copy NUL-terminated string from flat DX:AX into DS:DI (max CX-1)
dm_flat_cstr:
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
    add bx, [dm_arena_sel]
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
; dm_call32 - invoke os88_doom_main(AX) via OSAPI_SEG SEG_CALL32
; in:  AX = DOOM_CMD_*
; out: CF = 0 -> DX:AX = 32-bit return value; CF = 1 -> error/fault
; =============================================================================
dm_call32:
    push bx
    push si
    mov bx, [dm_cs32]
    mov [dm_ctx + MEGA32_CS32], bx
    mov word [dm_ctx + MEGA32_HOSTCB], dm_host_cb
    mov bx, [dm_entry_eip]
    mov [dm_ctx + MEGA32_ENTRY], bx
    mov bx, [dm_entry_eip + 2]
    mov [dm_ctx + MEGA32_ENTRY + 2], bx
    mov bx, [dm_stack_top]
    mov [dm_ctx + MEGA32_ESP], bx
    mov bx, [dm_stack_top + 2]
    mov [dm_ctx + MEGA32_ESP + 2], bx
    mov [dm_ctx + MEGA32_ARG0], ax
    mov word [dm_ctx + MEGA32_ARG0 + 2], 0
    mov word [dm_ctx + MEGA32_IDT32], 0
    mov word [dm_ctx + MEGA32_IDT32 + 2], 0
    mov si, dm_ctx
    mov bl, SEG_CALL32
    call OSAPI_SEG
    jc .fail
    mov ax, [dm_ctx + MEGA32_RET]
    mov dx, [dm_ctx + MEGA32_RET + 2]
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
; dm_host_cb - FAR callback invoked synchronously from 32-bit DOOM code
; in:  DS = our DS, ES = MEGA_SEL_MXT, SI = mega_c32_hcargs (16 bytes)
; out: DX:AX = 32-bit return value (ends in retf!)
; =============================================================================
dm_host_cb:
    push bx
    push cx
    push si
    push di
    push bp
    push es

    ; Copy 4 dword args (fn, a1, a2, a3) from ES:SI into our DS
    mov ax, [es:si + 0]
    mov [dm_hc_fn], ax
    mov ax, [es:si + 4]
    mov [dm_hc_a1], ax
    mov ax, [es:si + 6]
    mov [dm_hc_a1 + 2], ax
    mov ax, [es:si + 8]
    mov [dm_hc_a2], ax
    mov ax, [es:si + 10]
    mov [dm_hc_a2 + 2], ax
    mov ax, [es:si + 12]
    mov [dm_hc_a3], ax
    mov ax, [es:si + 14]
    mov [dm_hc_a3 + 2], ax

    mov ax, [dm_hc_fn]
    cmp ax, HC_AUDIO_POLL           ; the frequent one first (141.6.4)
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

; --- HC_LOG: write string to Bochs/QEMU debug port 0xE9 (no-op on hardware) --
.hc_log:
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov cx, [dm_hc_a2]
    cmp cx, 127
    jbe .lg_ok
    mov cx, 127
.lg_ok:
    mov di, dm_log_buf
    call dm_flat_in
    mov si, dm_log_buf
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
    sub ax, [dm_t0]
    mov dx, 55
    mul dx                          ; DX:AX = elapsed_ticks * 55 ms
    jmp short .done

; --- HC_YIELD: yield to other tasks (only outside fullscreen bracket) --------
.hc_yield:
    cmp byte [dm_in_fsx], 0
    jne .ret0
    call OSAPI_TASK_YIELD
    jmp short .ret0

; --- HC_GET_INFO: fill os88_sysinfo_t (48 bytes) -----------------------------
.hc_info:
    mov ax, [dm_arena_bytes]
    mov [dm_sysinfo + 0], ax
    mov ax, [dm_arena_bytes + 2]
    mov [dm_sysinfo + 2], ax
    mov ax, [dm_bss_end]
    mov [dm_sysinfo + 4], ax
    mov ax, [dm_bss_end + 2]
    mov [dm_sysinfo + 6], ax
    mov ax, [dm_stack_bot]
    mov [dm_sysinfo + 8], ax
    mov ax, [dm_stack_bot + 2]
    mov [dm_sysinfo + 10], ax
    mov al, [dm_vid_kind]
    mov [dm_sysinfo + 12], al
    mov al, [dm_vid_bpp]
    mov [dm_sysinfo + 13], al
    mov al, [dm_in_fsx]
    mov [dm_sysinfo + 14], al
    mov al, [dm_x87]
    mov [dm_sysinfo + 15], al       ; has_x87
    ; Copy dm_wad_name into dm_sysinfo + 16
    mov si, dm_wad_name
    mov di, dm_sysinfo + 16
    mov cx, 16
.cpinfo:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .cpinfo
    mov si, dm_sysinfo
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov cx, 48
    call dm_flat_out
    jmp .ret0

; --- HC_AUDIO_POLL: the music queue pumped -> pit_now (SPEC.md 141.6.4) ------
.hc_apoll:
    call dm_mpump
    call dm_clock                   ; DX:AX
    jmp .done

; --- HC_SND_OPEN: a1 = &os88_sndinfo_t, musq set -> filled (141.6.1) ---------
.hc_sopen:
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov di, dm_sndinfo
    mov cx, 32
    call dm_flat_in
    call dm_snd_open
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov si, dm_sndinfo
    mov cx, 32
    call dm_flat_out
    jmp .ret0

; --- HC_SND_CLOSE -------------------------------------------------------------
.hc_sclose:
    call dm_snd_close
    jmp .ret0

; --- HC_SND_KICK: a1 = the ring's total -> the stream's state (141.6.2) -------
.hc_skick:
    call dm_snd_kick
    xor dx, dx
    jmp .done

; --- HC_FILE_EXISTS: a1 = name flat ptr -> 1 if exists, 0 else ---------------
.hc_fexists:
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov di, dm_fname_tmp
    mov cx, 13
    call dm_flat_cstr
    mov si, dm_fname_tmp
    call dm_stat_file
    jc .ret0
    mov ax, 1
    xor dx, dx
    jmp .done

; --- HC_FILE_OPEN: a1 = &os88_open_req_t -> handle (1..8) or 0 ---------------
.hc_fopen:
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov di, dm_oreq
    mov cx, 12
    call dm_flat_in
    ; Copy filename
    mov ax, [dm_oreq + 0]
    mov dx, [dm_oreq + 2]
    mov di, dm_fname_tmp
    mov cx, 13
    call dm_flat_cstr
    ; Uppercase filename
    mov si, dm_fname_tmp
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
    cmp word [dm_oreq + 4], 0       ; mode == 0 (read)?
    jne .fo_write
    mov si, dm_fname_tmp
    call dm_stat_file               ; -> CF=0, DX:AX = size
    jc .ret0
    mov [dm_oreq + 8], ax
    mov [dm_oreq + 10], dx
    jmp short .fo_alloc
.fo_write:
    ; Do not allow writing over IWADs; allow cfg/save creation cleanly
    mov word [dm_oreq + 8], 0
    mov word [dm_oreq + 10], 0
.fo_alloc:
    ; Find free file slot (1..DM_MAXF)
    mov bx, dm_fslots
    mov cx, 1
.fo_scan:
    cmp byte [bx], 0
    je .fo_got
    add bx, DM_FSLOT_SZ
    inc cx
    cmp cx, DM_MAXF
    jbe .fo_scan
    jmp .ret0
.fo_got:
    mov byte [bx], 1                ; mark in use
    ; Copy filename to slot+1
    mov si, dm_fname_tmp
    lea di, [bx + 1]
    push cx
    mov cx, 13
.fcp:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .fcp
    ; Zero rseq cursor at slot+16
    lea di, [bx + 16]
    call os88_rseq_new
    ; Write updated out_size back to caller's os88_open_req_t
    mov si, dm_oreq
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov cx, 12
    call dm_flat_out
    pop ax                          ; handle 1..DM_MAXF
    xor dx, dx
    jmp .done

; --- HC_FILE_READ: a1 = &os88_io_req_t -> bytes read -------------------------
.hc_fread:
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov di, dm_ioreq
    mov cx, 16
    call dm_flat_in
    mov ax, [dm_ioreq + 0]          ; handle 1..DM_MAXF
    or ax, ax
    jz .ret0
    cmp ax, DM_MAXF
    ja .ret0
    dec ax
    mov cl, 5
    shl ax, cl                      ; * 32 (DM_FSLOT_SZ)
    add ax, dm_fslots
    mov bp, ax                      ; [ds:bp] = file slot
    cmp byte [ds:bp], 0
    je .ret0

    ; Ensure we are in DOOM's directory
    mov dx, [dm_wad_clu]
    mov bl, [dm_wad_drv]
    call OSAPI_FILE_GOTO_Q

    ; Compute ES:BX for buf_ptr (io_cache is 64KB aligned, len <= 32768)
    mov bx, [dm_ioreq + 8]          ; buf_ptr low
    mov dx, [dm_ioreq + 10]         ; buf_ptr high (window index)
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dm_arena_sel]
    mov es, dx
    mov cx, [dm_ioreq + 12]         ; len (<= 32768)
    mov ax, [dm_ioreq + 4]          ; offset low
    mov dx, [dm_ioreq + 6]          ; offset high
    lea si, [bp + 1]                ; filename
    lea di, [bp + 16]               ; FSEQ cursor
    call os88_rseq                  ; -> CF=0, DX:AX = bytes delivered
    jc .ret0
    jmp .done

; --- HC_FILE_WRITE: a1 = &os88_io_req_t -> bytes written ---------------------
.hc_fwrite:
    ; Save small files (offset 0) cleanly via OSAPI_FILE_WRITE
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov di, dm_ioreq
    mov cx, 16
    call dm_flat_in
    mov ax, [dm_ioreq + 0]
    or ax, ax
    jz .ret0
    cmp ax, DM_MAXF
    ja .ret0
    dec ax
    mov cl, 5
    shl ax, cl
    add ax, dm_fslots
    mov bp, ax
    cmp byte [ds:bp], 0
    je .ret0
    mov ax, [dm_ioreq + 4]
    or ax, [dm_ioreq + 6]
    jnz .ret0                       ; only whole-buffer writes from offset 0
    mov dx, [dm_wad_clu]
    mov bl, [dm_wad_drv]
    call OSAPI_FILE_GOTO_Q
    mov bx, [dm_ioreq + 8]
    mov dx, [dm_ioreq + 10]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dm_arena_sel]
    mov es, dx
    mov cx, [dm_ioreq + 12]
    xor dx, dx
    lea si, [bp + 1]
    call OSAPI_FILE_WRITE
    jc .ret0
    mov ax, [dm_ioreq + 12]
    xor dx, dx
    jmp .done

; --- HC_FILE_CLOSE: a1 = handle ----------------------------------------------
.hc_fclose:
    mov ax, [dm_hc_a1]
    or ax, ax
    jz .ret0
    cmp ax, DM_MAXF
    ja .ret0
    dec ax
    mov cl, 5
    shl ax, cl
    add ax, dm_fslots
    mov bx, ax
    mov byte [bx], 0
    jmp .ret0

; --- HC_POLL_INPUT: fill os88_input_t (24 bytes) -----------------------------
.hc_input:
    ; 1. Read full 16-byte hardware key-state map
    mov di, dm_inbuf
    call OSAPI_KEY_MAP
    jnc .km_ok
    ; Clear map on refusal
    push ds
    pop es
    mov di, dm_inbuf
    xor ax, ax
    mov cx, 8
    cld
    rep stosw
.km_ok:
    ; OR in any fast key taps latched by W_ONKEY since last poll, then clear latch
    mov si, dm_key_latch
    mov di, dm_inbuf
    mov cx, 16
.km_or:
    mov al, [si]
    or [di], al
    mov byte [si], 0
    inc si
    inc di
    loop .km_or

    ; 2. If in fullscreen, check Alt+Enter edge to return to windowed mode!
    cmp byte [dm_in_fsx], 0
    je .in_win
    call os88alt_edge
    jnc .in_fsx_m
    mov byte [dm_in_fsx], 0         ; Alt+Enter pressed -> exit fullscreen!
.in_fsx_m:
    call OSAPI_MOUSE_REL            ; CX = dx, DX = dy, AL = buttons
    jnc .m_ok
    xor cx, cx
    xor dx, dx
    xor al, al
.m_ok:
    mov [dm_inbuf + 16], cx
    mov [dm_inbuf + 18], dx
    mov [dm_inbuf + 20], al
    jmp short .in_flags

.in_win:
    mov word [dm_inbuf + 16], 0
    mov word [dm_inbuf + 18], 0
    mov byte [dm_inbuf + 20], 0
    ; Refresh window display adapter kind/bpp (in case window dragged across monitors)
    mov bx, [dm_win]
    call OSAPI_WM_DISPLAY           ; DL = kind, DH = bpp
    mov [dm_vid_kind], dl
    mov [dm_vid_bpp], dh

.in_flags:
    xor al, al
    cmp byte [dm_in_fsx], 0
    je .chk_top
    or al, OS88_IN_FSX | OS88_IN_FOCUSED
    jmp short .chk_q
.chk_top:
    call OSAPI_WM_TOP               ; BX = frontmost window
    cmp bx, [dm_win]
    jne .chk_q
    or al, OS88_IN_FOCUSED
.chk_q:
    cmp byte [dm_quit_req], 0
    je .chk_p
    or al, OS88_IN_QUIT
.chk_p:
    cmp byte [dm_pause_req], 0
    je .fl_done
    mov byte [dm_pause_req], 0
    or al, OS88_IN_PAUSE_TOG
.fl_done:
    mov [dm_inbuf + 21], al
    mov al, [dm_vid_kind]
    mov [dm_inbuf + 22], al
    mov al, [dm_vid_bpp]
    mov [dm_inbuf + 23], al

    ; Copy 24 bytes back to flat os88_input_t
    mov si, dm_inbuf
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov cx, 24
    call dm_flat_out
    xor ax, ax
    mov al, [dm_inbuf + 21]
    xor dx, dx
    jmp .done

; --- HC_PRESENT: blit 320x200 frame to Mode 13h or desktop window ------------
.hc_present:
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov di, dm_pres
    mov cx, 12
    call dm_flat_in

    ; Compute 64KB window selector of stage_fb (64KB-aligned -> low word == 0)
    mov dx, [dm_pres + 2]           ; fb_ptr high word = window index
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [dm_arena_sel]
    mov [dm_last_fbsel], dx
    mov al, [dm_pres + 8]           ; fmt
    mov [dm_last_fmt], al
    mov byte [dm_has_frame], 1

    cmp al, OS88_FMT_VGA13
    je .pres_vga13

    ; Windowed presentation: load VESA palette if needed, lock gfx, clip, blit
    cmp al, OS88_FMT_VESA8
    jne .pres_win_go
    cmp byte [dm_pres + 9], 0       ; pal_dirty?
    je .pres_win_go
    ; Copy 720 bytes (240 RGB triples) into dm_palbuf
    mov ax, [dm_pres + 4]
    mov dx, [dm_pres + 6]
    mov di, dm_palbuf
    mov cx, 720
    call dm_flat_in
    mov byte [dm_vesa_pal_dirty], 1

.pres_win_go:
    call OSAPI_GFX_LOCK
    mov bx, [dm_win]
    call OSAPI_WM_CLIP_SET
    jc .pres_win_unlk
    call dm_blit_window
    call OSAPI_WM_CLIP_CLEAR
.pres_win_unlk:
    call OSAPI_GFX_UNLOCK
    jmp .ret0

.pres_vga13:
    ; Fullscreen Mode 13h (320x200x256): update DAC if pal_dirty, blit 64000 bytes
    cmp byte [dm_pres + 9], 0
    je .v13_blit
    mov ax, [dm_pres + 4]
    mov dx, [dm_pres + 6]
    mov di, dm_palbuf
    mov cx, 768
    call dm_flat_in
    ; Wait for vsync before DAC write to prevent snow
    mov al, FSXW_VSYNC
    call OSAPI_FSX_WAIT
    mov dx, 0x03C8
    xor al, al
    out dx, al
    inc dx                          ; 0x03C9
    mov si, dm_palbuf
    mov cx, 768
.dac_l:
    mov al, [si]
    out dx, al
    inc si
    loop .dac_l

.v13_blit:
    ; Fast 32-bit rep movsd of 64,000 bytes (16,000 dwords) to FSI_SEG:0 (386+ guaranteed)
cpu 386
    push ds
    mov es, [dm_fsi + FSI_SEG]
    mov ds, [dm_last_fbsel]
    xor si, si
    xor di, di
    mov cx, 16000
    cld
    rep movsd
    pop ds
cpu 8086
    jmp .ret0

; --- HC_SET_TITLE: update window title ---------------------------------------
.hc_title:
    cmp byte [dm_in_fsx], 0
    jne .ret0
    mov ax, [dm_hc_a1]
    mov dx, [dm_hc_a1 + 2]
    mov di, dm_title_buf
    mov cx, 31
    call dm_flat_cstr
    mov bx, [dm_win]
    mov ax, dm_title_buf
    call OSAPI_WM_TITLE
    jmp .ret0

; --- HC_EXIT: record quit/error state ----------------------------------------
.hc_exit:
    mov byte [dm_quit_req], 1
    mov byte [dm_in_fsx], 0
    mov ax, [dm_hc_a2]
    or ax, [dm_hc_a2 + 2]
    jz .ret0
    ; Copy error message to dm_err_buf (truncated to 24 chars for toast)
    mov ax, [dm_hc_a2]
    mov dx, [dm_hc_a2 + 2]
    mov di, dm_err_buf
    mov cx, 25
    call dm_flat_cstr
    mov si, dm_err_buf
.ex_cut:
    lodsb
    cmp al, ' '
    jae .ex_cut
    mov byte [si - 1], 0            ; NUL, or the "\n" I_Error ends with
    jmp .ret0

; =============================================================================
; dm_blit_window - blit the cached 320x200 staging buffer into our window
; in:  gfx lock HELD, clip armed, DS = our DS
; preserves all registers
; =============================================================================
dm_blit_window:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es

    mov bx, [dm_win]
    call OSAPI_WM_CONTENT           ; AX = content left, DX = content top
    mov bx, dx                      ; BX = y

    mov cl, [dm_last_fmt]
    mov bp, 160                     ; VGA / EGA 4bpp: OSAPI_GFX_BLIT4, stride 160
    cmp cl, OS88_FMT_VESA8
    je .b_vesa8
    cmp cl, OS88_FMT_MONO1
    jne .bands
    push ax                         ; 1bpp: OSAPI_GFX_BLIT1, stride 40
    mov al, CWHITE
    mov ah, CBLACK
    call OSAPI_GFX_BLIT1_PEN
    pop ax
    mov bp, 40
    jmp short .bands

.b_vesa8:
    mov bp, 320                     ; 8bpp: OSAPI_GFX_BLITD, stride 320
    cmp byte [dm_vesa_pal_dirty], 0
    je .bands
    push ax
    push bx
    push bp
    push ds
    pop es
    mov si, dm_palbuf
    mov ax, 16                      ; first DAC entry (0..15 stay desktop's)
    xor cx, cx                      ; CX = 0 -> palette form
    mov dx, 240                     ; 240 RGB triples
    call OSAPI_GFX_BLITD
    mov byte [dm_vesa_pal_dirty], 0
    pop bp
    pop bx
    pop ax

    ; The frame goes down in DM_BANDS bands with the music queue pumped
    ; between them: a whole frame's blit is the longest stretch the UI task
    ; holds the machine with no pump (SPEC.md 141.6.4)
.bands:
    xor si, si
    mov di, DM_CONT_H / DM_BANDS
.band:
    mov es, [dm_last_fbsel]
    mov cx, DM_CONT_W
    mov dx, DM_CONT_H / DM_BANDS
    push ax
    push bx
    push si
    push bp
    cmp byte [dm_last_fmt], OS88_FMT_VESA8
    je .bd_8
    cmp byte [dm_last_fmt], OS88_FMT_MONO1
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
    cmp di, DM_CONT_H
    jae .out
    call dm_mpump
    add bx, DM_CONT_H / DM_BANDS
    push ax
    mov ax, bp
    mov dx, DM_CONT_H / DM_BANDS
    mul dx
    add si, ax
    pop ax
    add di, DM_CONT_H / DM_BANDS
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

; dm_paint - W_PAINT (SI = win ptr, gfx lock HELD, clip armed)
dm_paint:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp byte [dm_has_frame], 0
    je .loading
    call dm_blit_window
    jmp short .chk_ab
.loading:
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov bx, si
    call OSAPI_WM_CONTENT           ; AX = left, DX = top
    mov bx, dx
    mov cx, ax
    add cx, DM_CONT_W - 1
    add dx, DM_CONT_H - 1
    call OSAPI_GFX_FILL
    mov si, dm_s_loading
    cmp byte [dm_dead], 0
    je .ldmsg
    mov si, dm_err_buf              ; stopped: what stopped it (141.4.2)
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
    shl cx, 1                       ; CX = 4 * len: half its 8-px width
    neg cx
    add cx, DM_CONT_W / 2
    add cx, ax                      ; centred
    mov dx, bx
    add dx, 96
    mov ax, (CBLACK << 8) | CWHITE
    call OSAPI_FONT_RUN
.chk_ab:
    pop si
    cmp byte [dm_abon], 0
    je .out
    push si
    mov bx, si
    mov si, dm_ablines
    call os88ui_about_d
    pop si
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_onwake - W_ONWAKE (SI = win ptr, UI task, gfx lock NOT held!)
dm_onwake:
    push ax
    push bx
    push dx

    cmp byte [dm_quit_req], 0
    je .no_q0
    jmp .do_close
.no_q0:
    cmp byte [dm_dead], 0           ; stopped (141.4.2): the window shows why
    je .live                        ; and DOOM32 is never entered again -
    jmp .out                        ; until the user closes it
.live:
    ; 1. First wake: initialize DOOM engine (loads WAD, draws title screen)
    cmp byte [dm_inited], 0
    jne .running
    mov byte [dm_inited], 1
    mov ax, DOOM_CMD_INIT
    call dm_call32
    jc .fault_out
    test dx, 0x8000
    jz .init_ok
    jmp .do_close
.init_ok:
    ; Arm 1-tick timer for continuous windowed play
    mov bx, [dm_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.running:
    ; 2. Fullscreen transition requested (via Alt+Enter or Game > Full Screen)?
    cmp byte [dm_want_fsx], 0
    je .step_win
    mov byte [dm_want_fsx], 0
    call dm_enter_fsx
    cmp byte [dm_quit_req], 0
    jne .do_close
    cmp byte [dm_err_buf], 0        ; a fault in the loop, or I_Error
    jne .do_close
    ; Back in windowed mode: repaint our window and resume timer
    mov bx, [dm_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.step_win:
    ; 3. Step DOOM (up to 2 tics per 18.2Hz tick -> 35Hz real-time play)
    mov ax, DOOM_CMD_STEP
    call dm_call32
    jc .fault_out
    cmp ax, 2
    je .do_close
    test dx, 0x8000
    jnz .do_close
    cmp byte [dm_want_fsx], 0
    jne .repost
    mov bx, [dm_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.repost:
    mov bx, [dm_win]
    call OSAPI_WM_WAKE
    jmp .out

.fault_out:
    call dm_fault_line
.do_close:
    ; A fault's line (.fault_out) or I_Error's message (HC_EXIT) means DOOM
    ; STOPPED rather than quit: the window stays, saying why in its body and
    ; a toast, and the next close request closes it. A closing package takes
    ; its own toast with it (toast_owner_gone, 59.6), so a toast followed by
    ; WM_CLOSE said nothing at all. A plain quit closes at once
    cmp byte [dm_err_buf], 0
    je .closew
    cmp byte [dm_dead], 0
    jne .closew                     ; already showing it: the user's close
    mov byte [dm_dead], 1
    mov byte [dm_quit_req], 0
    call dm_snd_close               ; a stopped DOOM is a silent one (141.6.5)
    mov byte [dm_has_frame], 0      ; dm_paint draws the reason now
    push cx
    push si
    push es
    push ds
    pop es
    mov si, dm_err_buf
    xor cx, cx
    call OSAPI_TOAST
    pop es
    call OSAPI_GFX_LOCK
    mov bx, [dm_win]
    call OSAPI_WM_CLIP_SET
    jc .dc_unlk
    mov si, bx
    call dm_paint
    call OSAPI_WM_CLIP_CLEAR
.dc_unlk:
    call OSAPI_GFX_UNLOCK
    pop si
    pop cx
    jmp .out
.closew:
    mov bx, [dm_win]
    call OSAPI_WM_CLOSE
.out:
    pop dx
    pop bx
    pop ax
    ret

; =============================================================================
; dm_fault_line - dm_call32 failed (CF): compose what stopped DOOM into
; dm_err_buf, and log it to port 0xE9
; in:  AX = what SEG_CALL32 returned in AX (its refusal reason)
; out: AX clobbered
; =============================================================================
dm_fault_line:
    mov [dm_tmp_sz], ax             ; SEG_CALL32's refusal reason, if it was one
    ; Log fault_vec and fault_eip to port 0xE9 for diagnostics
    mov al, '!'
    out 0xE9, al
    mov ax, [dm_ctx + MEGA32_FVEC]
    call dm_e9_hex16
    mov al, '@'
    out 0xE9, al
    mov ax, [dm_ctx + MEGA32_FEIP + 2]
    call dm_e9_hex16
    mov ax, [dm_ctx + MEGA32_FEIP]
    call dm_e9_hex16
    mov al, 10
    out 0xE9, al
    ; Name what stopped it (.do_close shows it, 141.4.2):
    ; "DOOM fault 10D @0004A1F2" - 0x100|vector and the 32-bit EIP for a
    ; CPU exception (1FF: a vector the 32-bit IDT does not route), or
    ; "DOOM fault 000 @0000000N" for SEG_CALL32's own refusal N
    push cx
    push si
    push di
    mov si, dm_s_fhead
    mov di, dm_err_buf
.h:
    lodsb
    or al, al
    jz ._d
    mov [di], al
    inc di
    jmp short .h
._d:
    mov ax, [dm_ctx + MEGA32_FVEC]
    or ax, ax
    jnz ._v
    mov ax, [dm_tmp_sz]             ; a refusal: its reason in the EIP field
    mov [dm_ctx + MEGA32_FEIP], ax
    mov word [dm_ctx + MEGA32_FEIP + 2], 0
    xor ax, ax
._v:
    mov cx, 3
    call dm_hexn
    mov byte [di], ' '
    mov byte [di + 1], '@'
    add di, 2
    mov ax, [dm_ctx + MEGA32_FEIP + 2]
    mov cx, 4
    call dm_hexn
    mov ax, [dm_ctx + MEGA32_FEIP]
    mov cx, 4
    call dm_hexn
    mov byte [di], 0
    pop di
    pop si
    pop cx
    ret

; dm_hexn - CX hex digits of AX (the low 4*CX bits, most significant first)
; at DS:DI; DI advanced past them. AX, CX clobbered
dm_hexn:
    push bx
    push dx
    mov dx, ax
    mov bx, cx
    shl bx, 1
    shl bx, 1                       ; BX = 4 * CX bits to skip from the top
    mov ax, 16
    sub ax, bx
    xchg ax, cx                     ; CX = 16 - 4*digits, AX = digits
    rol dx, cl                      ; the first digit's nibble on top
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

dm_e9_hex16:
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

; dm_ontimer - W_ONTIMER (SI = win ptr, gfx lock HELD -> just wake UI task)
dm_ontimer:
    mov bx, si
    call OSAPI_WM_WAKE
    ret

; dm_onkey - W_ONKEY (AX = key: AH = scancode, AL = ascii; SI = win ptr, gfx lock HELD)
dm_onkey:
    cmp ax, KEY_ALTENTER
    jne .latch
    call dm_req_fsx
    ret
.latch:
    ; Latch make scancode AH (1..127) so fast single taps are never missed
    ; between 18.2Hz windowed timer polls
    push ax
    push bx
    push cx
    mov al, ah
    and al, 0x7F
    jz .ldone
    mov bl, al
    xor bh, bh
    mov cl, 3
    shr bx, cl                      ; byte index 0..15
    mov cl, al
    and cl, 7
    mov al, 1
    shl al, cl
    or [dm_key_latch + bx], al
.ldone:
    pop cx
    pop bx
    pop ax
    ret

; dm_onclick - W_ONCLICK (dismiss About card if showing)
dm_onclick:
    mov bx, dm_abon
    mov ax, dm_paint
    jmp os88ui_abdismiss

; dm_oncmd - AM_ONCMD (AL = item, AH = menu, SI = win ptr, gfx lock HELD)
dm_oncmd:
    cmp al, 0
    je .cmd_fsx
    cmp al, 1
    je .cmd_pause
    cmp al, 2
    je .cmd_quit
    ret
.cmd_fsx:
    jmp short dm_req_fsx
.cmd_pause:
    mov byte [dm_pause_req], 1
    ret
.cmd_quit:
    mov byte [dm_quit_req], 1
    mov bx, si
    call OSAPI_WM_WAKE
    ret

dm_req_fsx:
    cmp byte [dm_can_fsx], 0
    je .nofsx
    mov byte [dm_want_fsx], 1
    mov bx, [dm_win]
    call OSAPI_WM_WAKE
    ret
.nofsx:
    push es
    push ds
    pop es
    mov si, dm_s_nofsx
    xor cx, cx
    call OSAPI_TOAST
    pop es
    ret

; dm_about - WC_ABOUT (SI = win ptr, gfx lock HELD)
dm_about:
    mov byte [dm_abon], 1
    mov bx, si
    mov si, dm_ablines
    jmp os88ui_about

; dm_onclose - WC_ONCLOSE (free arena cleanly on close)
dm_onclose:
    mov byte [dm_quit_req], 1
    call dm_snd_close               ; the card stopped before the memory goes
    mov cx, 64                      ; and a worker's pump, if one was cut
.mw:                                ;   off mid-batch, let finish: it reads
    cmp byte [dm_mbusy], 0          ;   the queue out of the arena
    je .mwok
    call OSAPI_TASK_YIELD
    loop .mw
.mwok:
    mov dx, [dm_arena_sel]
    or dx, dx
    jz .ok
    mov word [dm_arena_sel], 0
    call OSAPI_MEM_FREE
.ok:
    clc                             ; CF = 0 -> allow close
    ret

; =============================================================================
; dm_enter_fsx / dm_fsx_proc - Fullscreen Mode 13h (320x200x256) bracket
; Called from dm_onwake (UI task, gfx lock NOT held).
; =============================================================================
dm_enter_fsx:
    push ax
    push bx
    push cx
    push dx
    mov bx, [dm_win]
    mov dx, 1 << FSXM_VGA13
    call fsxw_pick                  ; CH = target display (0 = window's own)
    jc .out
    mov ax, dm_fsx_proc
    mov cl, 0                       ; flags = 0 (protected-mode bracket)
    call OSAPI_FSX_RUN
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

dm_fsx_proc:
    push ax
    push bx
    push cx
    push dx
    push di
    push es

    ; Switch adapter to VGA Mode 13h (320x200x256 linear at FSI_SEG:0)
    push ds
    pop es
    mov di, dm_fsi
    mov al, FSXM_VGA13
    call OSAPI_FSX_MODE
    jc .out

    ; Discard stale desktop relative mouse delta and seed Alt+Enter latch
    call OSAPI_MOUSE_REL
    OS88_ALTENTER_SEED

    mov byte [dm_in_fsx], 1
    mov ax, DOOM_CMD_FSX_LOOP
    call dm_call32
    jnc .ran
    call dm_fault_line              ; dm_onwake stops on it (141.4.2)
.ran:
    mov byte [dm_in_fsx], 0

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
dm_tpl:
    dw 160, 100, DM_WIN_W, DM_WIN_H
    dw dm_ttl, dm_cls

    OS88_CLASS dm_cls, 0, \
        PAINT,   dm_paint, \
        ONKEY,   dm_onkey, \
        ONCLICK, dm_onclick, \
        ABOUT,   dm_about, \
        ONWAKE,  dm_onwake, \
        ONCLOSE, dm_onclose, \
        ONTIMER, dm_ontimer

    OS88_MENUSET dm_menus, dm_ttl, dm_oncmd
        OS88_MENU dm_m_game, dm_i_game, 3
    OS88_MENUSET_END dm_menus

dm_ttl:      db 'DOOM', 0
dm_m_game:   db 'Game', 0
dm_i_game:   dw dm_it_fsx, dm_it_pause, dm_it_quit
dm_it_fsx:   db 'Full Screen', 0
dm_it_pause: db 'Pause', 0
dm_it_quit:  db 'Quit', 0

dm_s_binname: db 'DOOM32.BIN', 0
dm_s_loading: db 'Loading DOOM...', 0

dm_iwad_list:
    dw dm_w1, dm_w2, dm_w3, dm_w4, 0
dm_w1: db 'DOOM1.WAD', 0
dm_w2: db 'DOOM.WAD', 0
dm_w3: db 'DOOM2.WAD', 0
dm_w4: db 'FREEDOOM.WAD', 0

TOASTSTR dm_s_nomega, 'Needs kern_mega + 386+'
TOASTSTR dm_s_no386,  'Needs a 386+ CPU'
TOASTSTR dm_s_nomem,  'Need 3MB extended RAM'
TOASTSTR dm_s_noflat, '32-bit segment refused'
TOASTSTR dm_s_oldk,   'Needs a newer os8088'
TOASTSTR dm_s_noldt,  'Out of LDT selectors'
TOASTSTR dm_s_nobin,  'Missing DOOM32.BIN'
TOASTSTR dm_s_nowad,  'No DOOM WAD found'
TOASTSTR dm_s_nofsx,  'No Mode 13h display'
dm_s_fhead: db 'DOOM fault ', 0       ; dm_err_buf's head (141.4.2)

dm_ablines:
    dw dm_ab1, dm_ab2, dm_ab3, dm_ab4, dm_ab5, 0
dm_ab1: db 'DOOM for os8088 (kern_mega)', 0
dm_ab2: db '32-bit i386 protected mode', 0
dm_ab3: db 'Engine: id Software (GPLv2)', 0
dm_ab4: db 'Alt+Enter: Window / Fullscreen', 0
dm_ab5: db 'Arrows/Ctrl/Space/Shift/Esc', 0


; =============================================================================
; SOUND (SPEC.md 141.6): the effects stream, the FM claim and the music queue
; =============================================================================

; dm_snd_open - HC_SND_OPEN's work, once a session (UI task, inside
; DOOM_CMD_INIT's W_ONWAKE). in: dm_sndinfo = the 32-bit side's record (musq
; at +16). out: dm_sndinfo filled (141.6.1). Keeps every register
dm_snd_open:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp byte [dm_sopen], 0
    je .first
    jmp .fill
.first:
    mov byte [dm_sopen], 1
    mov ax, [dm_sndinfo + 16]       ; the queue: window selector and offset
    mov [dm_mq_off], ax
    mov ax, [dm_sndinfo + 18]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, [dm_arena_sel]
    mov [dm_mq_sel], ax
    call OSAPI_SND_CAPS             ; AX = caps, DX bit 1 = a sound driver
    test dl, 2                      ;   is loaded. NOT BL: that is where a
    jnz .card                       ;   TONE goes, 0 on a card with no FM
    jmp .fill
.card:
    mov [dm_scaps], ax
    test ax, SND_CAP_PCM_BG
    jz .fm
    xor cl, cl                      ; the best format the caps name
    test ax, SND_CAP_STEREO
    jz .try
    mov cl, SND_FMT_STEREO
    test ax, SND_CAP_PCM16
    jz .try
    mov cl, SND_FMT_STEREO | SND_FMT_16
.try:
    mov [dm_sfmt], cl
    call dm_pcm_try
    jnc .fm
    mov cl, [dm_sfmt]               ; refused: the next row down (141.6.1)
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
    mov byte [dm_sfmt], 0
.fm:
    test word [dm_scaps], SND_CAP_FM
    jz .fill
    mov bh, DRVC_SOUND              ; ASK IT FIRST (SPEC.md 20.11.1)
    mov bl, SNDV_IDENT
    call OSAPI_DRV_CALL
    jc .fill
    cmp ax, SND_SIG
    jne .fill
    mov al, SND_FM_INFO
    call OSAPI_SND_FM               ; AL = the chip, AH = channels
    jc .fill
    xor cl, cl
    cmp al, SND_OPL3
    jne .claim
    mov cl, 1                       ; OPL3 mode where the chip has it
.claim:
    mov al, SND_FM_CLAIM
    call OSAPI_SND_FM               ; AL = the mode granted, AH = channels
    jc .fill
    mov [dm_sfm], al
    mov [dm_sfmch], ah
    mov es, [dm_mq_sel]             ; the queue's flush count taken as seen
    mov bx, [dm_mq_off]
    mov ax, [es:bx + DM_MQ_FLUSHSEQ]
    mov [dm_mseq], ax
    mov byte [dm_mq_on], 1
    call dm_mw_hire
.fill:
    mov di, dm_sndinfo
    xor ax, ax
    mov cx, 8                       ; +0..+15 rebuilt, musq kept
.z:
    mov [di], ax
    add di, 2
    loop .z
    mov al, [dm_spcm]
    mov [dm_sndinfo + 0], al
    or al, al
    jz .nofmt
    mov al, [dm_sfmt]
    mov [dm_sndinfo + 1], al
    mov al, [dm_sshift]
    mov [dm_sndinfo + 2], al
    mov word [dm_sndinfo + 4], DM_SND_RATE
    mov ax, [dm_rseg]
    mov [dm_sndinfo + 6], ax
    mov ax, [dm_rlen]
    mov [dm_sndinfo + 8], ax
    mov ax, [dm_sblk]
    mov [dm_sndinfo + 10], ax
    mov word [dm_sndinfo + 12], DM_SND_OPEN0
.nofmt:
    mov al, [dm_sfm]
    mov [dm_sndinfo + 3], al
    mov al, [dm_sfmch]
    mov [dm_sndinfo + 14], al
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; dm_pcm_try - the ring claimed, silence staged, verb 11 (a format) and
; verb 0 (141.6.2). in: [dm_sfmt]. out: CF=0 the stream is open; CF=1
; refused and nothing kept. Clobbers AX, BX, CX, DX, SI, DI, ES
dm_pcm_try:
    xor cl, cl                      ; the shift: 8-bit mono 0, 8-bit stereo 1,
    mov al, [dm_sfmt]               ;   16-bit stereo 2
    test al, SND_FMT_STEREO
    jz .sh
    inc cl
    test al, SND_FMT_16
    jz .sh
    inc cl
.sh:
    mov [dm_sshift], cl
    mov ax, 8192                    ; RL: 0.74 s of sound in each format
    shl ax, cl
    mov [dm_rlen], ax
    mov cl, 4
    shr ax, cl
    inc ax                          ; + the control words' paragraph
    mov cx, ax                      ; the head: all of it, page-safe
    mov bl, MEMP_CONV + MEMP_DMAPOOL + MEMP_CLAIM_HI
    call OSAPI_MEM_P                ; born pinned; a DMA ring (tests/pins.txt)
    jnc .got
    jmp .no
.got:
    mov [dm_rseg], dx
    mov es, dx
    xor di, di
    mov cx, [dm_rlen]
    shr cx, 1
    mov ax, 0x8080                  ; 8-bit silence
    test byte [dm_sfmt], SND_FMT_16
    jz .fillr
    xor ax, ax                      ; 16-bit silence
.fillr:
    cld
    rep stosw
    mov di, [dm_rlen]
    mov word [es:di + SND_EXT_TOTAL], DM_SND_OPEN0
    mov word [es:di + SND_EXT_CONS], 0
    mov ah, [dm_sfmt]
    or ah, ah
    jz .open
    mov al, SND_V_FMT               ; the format, in this callback, right
    call OSAPI_SND_STREAM           ;   before verb 0 (SPEC.md 34.5.5)
    jc .free
    or ax, ax
    jnz .free
.open:
    mov ah, [dm_sshift]             ; RLSH code = shift + 1 (8KB << shift)
    inc ah
    mov cl, SND_OPENF_RLSH
    shl ah, cl
    or ah, SND_OPENF_RING + SND_OPENF_EXT
    test word [dm_scaps], SND_CAP_EXTBLK
    jz .nblk
    or ah, 3 << SND_OPENF_BLKSH     ; the block an eighth of the half
.nblk:
    xor al, al
    mov dx, DM_SND_RATE
    mov di, [dm_rseg]
    xor si, si
    mov cx, DM_SND_OPEN0
    call OSAPI_SND_STREAM
    jc .free
    mov [dm_shand], ah
    mov byte [dm_spcm], 1
    mov ax, 2048                    ; the regime's half: 4,096 on a DSP 4.xx
    test word [dm_scaps], SND_CAP_ADPCM4Q
    jz .half
    mov ax, 4096
.half:
    test word [dm_scaps], SND_CAP_EXTBLK
    jz .blk
    mov cl, 3
    shr ax, cl
.blk:
    mov [dm_sblk], ax
    clc
    ret
.free:
    mov dx, [dm_rseg]
    call OSAPI_MEM_FREE
    mov word [dm_rseg], 0
.no:
    stc
    ret

; dm_snd_close - the stream closed and its ring freed, the chip given back
; and the queue forgotten (141.6.5). Idempotent. Keeps every register
dm_snd_close:
    push ax
    push dx
    cmp byte [dm_spcm], 0
    je .fm
    mov byte [dm_spcm], 0
    mov al, 2
    mov ah, [dm_shand]
    call OSAPI_SND_STREAM
    mov dx, [dm_rseg]
    mov word [dm_rseg], 0
    or dx, dx
    jz .fm
    call OSAPI_MEM_FREE
.fm:
    mov byte [dm_mq_on], 0          ; the worker and the poll stop pumping
    cmp byte [dm_sfm], 0
    je .out
    mov byte [dm_sfm], 0
    mov al, 3                       ; all off: our channels, the claim, OPL2
    call OSAPI_SND_FM
.out:
    pop dx
    pop ax
    ret

; dm_snd_kick - the stream's state; resumed with the total when underrun-
; paused (141.6.2). in: [dm_hc_a1] = the total. out: AX = SND_ST_*
dm_snd_kick:
    push cx
    push dx
    cmp byte [dm_spcm], 0
    je .stale
    mov al, 3
    mov ah, [dm_shand]
    call OSAPI_SND_STREAM           ; AX = the state, DX = consumed
    jc .stale
    cmp ax, SND_ST_UNDER
    jne .out
    push ax
    mov cx, [dm_hc_a1]
    mov al, 1
    mov ah, [dm_shand]
    call OSAPI_SND_STREAM
    pop ax
    jmp short .out
.stale:
    mov ax, SND_ST_STALE
.out:
    pop dx
    pop cx
    ret

; dm_mw_hire - the music worker, once (141.6.3). The hostcall runs inside a
; W_ONWAKE, which holds no gfx lock, and OSAPI_TASK_SPAWN wants it held
dm_mw_hire:
    cmp byte [dm_mwon], 0
    jne .r
    push ax
    push bx
    call OSAPI_GFX_LOCK
    mov ax, dm_mworker
    mov bx, [dm_win]
    call OSAPI_TASK_SPAWN
    pushf
    call OSAPI_GFX_UNLOCK
    popf
    pop bx
    pop ax
    jc .r                           ; no slot: the polls alone pump
    mov byte [dm_mwon], 1
    OS88_WORKER_RESTARTABLE dm_mworker
.r:
    ret

; dm_mpump - every queued write whose time has come, to the chip in
; SNDV_OPLW batches with a {0, bank} pair wherever the bank changes; a flush
; honoured first (141.6.3). Exclusive by [dm_mbusy]. out: [dm_mhas] = 1 and
; [dm_mnext] = the next entry's time when one is waiting. Keeps every register
dm_mpump:
    cmp byte [dm_mq_on], 0
    jne .on
    ret
.on:
    pushf
    cli
    cmp byte [dm_mbusy], 0
    je .take
    popf
    ret
.take:
    mov byte [dm_mbusy], 1
    popf
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    call dm_clock
    mov [dm_mnow], ax
    mov [dm_mnow + 2], dx
    mov byte [dm_mhas], 0
    mov es, [dm_mq_sel]
    mov bx, [dm_mq_off]
    mov ax, [es:bx + DM_MQ_FLUSHSEQ]
    cmp ax, [dm_mseq]
    je .nf
    mov [dm_mseq], ax               ; a flush: everything before flush_to goes
    mov ax, [es:bx + DM_MQ_FLUSHTO]
    mov [es:bx + DM_MQ_TAIL], ax
.nf:
    xor cx, cx
    mov di, dm_mbuf
    mov byte [dm_mbank], 0          ; a batch starts in bank 0 (sound.asm)
.next:
    mov si, [es:bx + DM_MQ_TAIL]
    cmp si, [es:bx + DM_MQ_HEAD]
    je .send
    mov bp, si
    shl bp, 1
    shl bp, 1
    shl bp, 1
    add bp, bx
    add bp, DM_MQ_ENT
    test byte [es:bp + 7], DM_MQF_NOW
    jnz .due
    mov ax, [es:bp]
    mov dx, [es:bp + 2]
    sub ax, [dm_mnow]
    sbb dx, [dm_mnow + 2]
    js .late                        ; signed: the hourly wrap is harmless
    or ax, dx
    jz .due
    mov ax, [es:bp]                 ; not yet: the worker's next wake
    mov [dm_mnext], ax
    mov ax, [es:bp + 2]
    mov [dm_mnext + 2], ax
    mov byte [dm_mhas], 1
    jmp .send
.late:                              ; DX:AX = time - now < 0: how late, kept
    not dx                          ;   as the worst in 64-count units
    neg ax                          ;   (141.6.3's instrument)
    sbb dx, -1
    cmp dx, 64                      ; 64 << 16 counts / 64 = 65,536 units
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
    cmp ax, 932                     ; 50 ms = 59,659 counts = 932 units:
    jb .lcnt                        ;   counted as well (late_n)
    inc word [es:bx + DM_MQ_LATEN]
.lcnt:
    cmp ax, [es:bx + DM_MQ_LATE]
    jbe .due
    mov [es:bx + DM_MQ_LATE], ax
.due:
    cmp cx, DM_MBATCH - 2
    jb .room
    cmp byte [dm_mone], 0           ; the worker's pass: one batch, and it
    je .full                        ; comes straight back for the rest
    mov byte [dm_mhas], 1
    mov ax, [dm_mnow]
    mov [dm_mnext], ax
    mov ax, [dm_mnow + 2]
    mov [dm_mnext + 2], ax
    jmp .send
.full:
    call .flush
.room:
    mov al, [es:bp + 6]             ; the bank
    cmp al, [dm_mbank]
    je .same
    mov [dm_mbank], al
    mov byte [di], 0
    mov [di + 1], al
    add di, 2
    inc cx
.same:
    mov ax, [es:bp + 4]             ; register, value
    mov [di], ax
    add di, 2
    inc cx
    inc si
    cmp si, [es:bx + DM_MQ_N]
    jb .st
    xor si, si
.st:
    mov [es:bx + DM_MQ_TAIL], si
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
    mov byte [dm_mbusy], 0
    ret
; .flush - DS:dm_mbuf = CX pairs to the chip; then an empty batch in bank 0.
; Keeps BX, SI, BP and ES
.flush:
    jcxz .fr
    push bx
    push si
    push bp
    push es
    push ds
    pop es
    mov si, dm_mbuf
    mov bh, DRVC_SOUND
    mov bl, SNDV_OPLW
    call OSAPI_DRV_CALL
    pop es
    pop bp
    pop si
    pop bx
.fr:
    xor cx, cx
    mov di, dm_mbuf
    mov byte [dm_mbank], 0
    ret

; dm_clock - DX:AX = pit_now, NEVER BACKWARDS. pit_now can read a tick early
; (the counter reloaded, IRQ0 still pending): a span from just before is then
; negative, so the answer is held to the last one (MIDIRack's mrw_clock,
; SPEC.md 105.8.1). The UI task and the worker both read it; a race between
; them only ever answers the later of two true readings
dm_clock:
    call pit_now
    cmp byte [dm_cseed], 0          ; the first answer is taken as it is
    je .seed
    push ax
    push dx
    sub ax, [dm_clast]
    sbb dx, [dm_clast + 2]
    pop dx
    pop ax
    jns .new
    mov ax, [dm_clast]
    mov dx, [dm_clast + 2]
    ret
.seed:
    mov byte [dm_cseed], 1
.new:
    mov [dm_clast], ax
    mov [dm_clast + 2], dx
    ret

; dm_mworker - the music worker (141.6.3): pumps between the UI task's steps,
; asleep a tick while the next write is a tick or more away, yielding while it
; is nearer - so a write is late by a task switch, not by a tick (MIDIRack's
; FM worker, SPEC.md 105.8.1). Frozen in the fullscreen bracket, where the
; 32-bit run polls without a break
dm_mworker:
.loop:
    mov bx, [dm_win]
    call OSAPI_TASK_ALIVE
    cmp byte [dm_mq_on], 0
    je .sleep
    ; The worker's pass runs with interrupts off, one batch of at most
    ; DM_MBATCH writes (SNDV_OPLW writes each pair in its own cli window and
    ; never sets IF): a worker the tick switched out INSIDE a pump held
    ; [dm_mbusy] across a whole DOOM step and refused every poll in it - the
    ; QEMU timeline's 150-550 ms holes (SPEC.md 141.6.4)
    pushf
    cli
    mov byte [dm_mone], 1
    call dm_mpump
    mov byte [dm_mone], 0
    popf
    cmp byte [dm_mhas], 0
    je .sleep
    call dm_clock
    mov cx, [dm_mnext]
    mov si, [dm_mnext + 2]
    sub cx, ax
    sbb si, dx                      ; SI:CX = next - now
    js .yield
    or si, si
    jnz .sleep                      ; a tick (65,536 counts) or more away
.yield:
    call OSAPI_TASK_YIELD
    jmp short .loop
.sleep:
    mov ax, 1
    call OSAPI_TASK_SLEEP
    jmp short .loop

; --- Shared includes (before OS88_BSS) ---------------------------------------
%include "os88pit.inc"                  ; pit_now: the music queue's clock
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
dm_win          equ os88_image_end + 0          ; dw: window ptr
dm_arena_sel    equ dm_win + 2                  ; dw: first 64KB arena selector
dm_arena_kb     equ dm_arena_sel + 2            ; dw: arena size in KB
dm_cs32         equ dm_arena_kb + 2             ; dw: 32-bit flat code selector
dm_arena_bytes  equ dm_cs32 + 2                 ; dd: arena size in bytes
dm_stack_top    equ dm_arena_bytes + 4          ; dd: 32-bit stack top
dm_stack_bot    equ dm_stack_top + 4            ; dd: 32-bit stack bottom
dm_entry_eip    equ dm_stack_bot + 4            ; dd: DOOM32 entry EIP
dm_bss_end      equ dm_entry_eip + 4            ; dd: DOOM32 BSS end (= heap start)
dm_wad_clu      equ dm_bss_end + 4              ; dw: WAD folder cluster
dm_wad_drv      equ dm_wad_clu + 2              ; db: WAD folder drive
dm_vid_kind     equ dm_wad_drv + 1              ; db: VID_*
dm_vid_bpp      equ dm_vid_kind + 1             ; db: display bpp
dm_can_fsx      equ dm_vid_bpp + 1              ; db: 1 if FSXM_VGA13 available
dm_in_fsx       equ dm_can_fsx + 1              ; db: 1 while inside FSX bracket
dm_want_fsx     equ dm_in_fsx + 1               ; db: 1 when user asks for FSX
dm_inited       equ dm_want_fsx + 1             ; db: 1 after DOOM_CMD_INIT
dm_has_frame    equ dm_inited + 1               ; db: 1 after first DG_DrawFrame
dm_quit_req     equ dm_has_frame + 1            ; db: 1 when quit requested
dm_pause_req    equ dm_quit_req + 1             ; db: 1 when menu Pause picked
dm_abon         equ dm_pause_req + 1            ; db: 1 while About card up
dm_last_fmt     equ dm_abon + 1                 ; db: last OS88_FMT_*
dm_vesa_pal_dirty equ dm_last_fmt + 1           ; db: 1 if VESA DAC needs reload
dm_t0           equ dm_vesa_pal_dirty + 1       ; dw: launch system tick
dm_last_fbsel   equ dm_t0 + 2                   ; dw: 64KB window sel of stage_fb
dm_tmp_sz       equ dm_last_fbsel + 2           ; dd: temp file size
dm_tmp_off      equ dm_tmp_sz + 4               ; dd: temp file offset
dm_tmp_dst      equ dm_tmp_off + 4              ; dd: temp flat dest addr
dm_hc_fn        equ dm_tmp_dst + 4              ; dw: hostcall fn
dm_hc_a1        equ dm_hc_fn + 2                ; dd: hostcall arg 1
dm_hc_a2        equ dm_hc_a1 + 4                ; dd: hostcall arg 2
dm_hc_a3        equ dm_hc_a2 + 4                ; dd: hostcall arg 3
dm_ctx          equ dm_hc_a3 + 4                ; MEGA32_SIZE (30 bytes)
dm_fsi          equ dm_ctx + MEGA32_SIZE        ; FSI_SIZE (16 bytes)
dm_ld_rseq      equ dm_fsi + FSI_SIZE           ; FSEQ_SIZE (16 bytes)
dm_find_buf     equ dm_ld_rseq + FSEQ_SIZE      ; OSAPI_FIND_SZ (24 bytes)
dm_wad_name     equ dm_find_buf + OSAPI_FIND_SZ ; 16 bytes
dm_fname_tmp    equ dm_wad_name + 16            ; 16 bytes
dm_title_buf    equ dm_fname_tmp + 16           ; 32 bytes
dm_err_buf      equ dm_title_buf + 32           ; 32 bytes
dm_sysinfo      equ dm_err_buf + 32             ; 48 bytes
dm_oreq         equ dm_sysinfo + 48             ; 12 bytes
dm_ioreq        equ dm_oreq + 12                ; 16 bytes
dm_inbuf        equ dm_ioreq + 16               ; 24 bytes
dm_key_latch    equ dm_inbuf + 24               ; 16 bytes (latched W_ONKEY taps)
dm_pres         equ dm_key_latch + 16           ; 12 bytes
dm_log_buf      equ dm_pres + 12                ; 128 bytes
dm_fslots       equ dm_log_buf + 128            ; DM_MAXF * DM_FSLOT_SZ (256 bytes)
dm_palbuf       equ dm_fslots + DM_MAXF * DM_FSLOT_SZ ; 768 bytes
dm_x87          equ dm_palbuf + 768             ; db: 1 if CPU_F_X87 (141.3.1)
dm_dead         equ dm_x87 + 1                  ; db: 1 once DOOM STOPPED (141.4.2)
; sound (SPEC.md 141.6)
dm_sndinfo      equ dm_dead + 1                 ; 32 bytes: os88_sndinfo_t
dm_mbuf         equ dm_sndinfo + 32             ; DM_MBATCH * 2 bytes: OPL pairs
dm_mq_sel       equ dm_mbuf + DM_MBATCH * 2     ; dw: the queue's arena window
dm_mq_off       equ dm_mq_sel + 2               ; dw: ...and offset in it
dm_mseq         equ dm_mq_off + 2               ; dw: the flush count last seen
dm_mnow         equ dm_mseq + 2                 ; dd: the pump's pit_now
dm_mnext        equ dm_mnow + 4                 ; dd: the next entry's time
dm_rseg         equ dm_mnext + 4                ; dw: the effects ring's claim
dm_rlen         equ dm_rseg + 2                 ; dw: RL
dm_sblk         equ dm_rlen + 2                 ; dw: the card's block
dm_scaps        equ dm_sblk + 2                 ; dw: OSAPI_SND_CAPS
dm_sopen        equ dm_scaps + 2                ; db: HC_SND_OPEN has run
dm_spcm         equ dm_sopen + 1                ; db: the stream is open
dm_sfmt         equ dm_spcm + 1                 ; db: SND_FMT_*
dm_sshift       equ dm_sfmt + 1                 ; db: frame shift
dm_shand        equ dm_sshift + 1               ; db: the stream's handle
dm_sfm          equ dm_shand + 1                ; db: SND_OPL2/3 claimed, or 0
dm_sfmch        equ dm_sfm + 1                  ; db: channels claimed
dm_mq_on        equ dm_sfmch + 1                ; db: the queue is live
dm_mbusy        equ dm_mq_on + 1                ; db: a pump is running
dm_mhas         equ dm_mbusy + 1                ; db: [dm_mnext] is valid
dm_mbank        equ dm_mhas + 1                 ; db: the batch's bank
dm_mwon         equ dm_mbank + 1                ; db: the worker is hired
dm_clast        equ dm_mwon + 1                 ; dd: dm_clock's last answer
dm_cseed        equ dm_clast + 4                ; db: [dm_clast] holds an answer
dm_mone         equ dm_cseed + 1                ; db: the worker's one-batch pass
dm_bss_total    equ (dm_mone + 1) - os88_image_end

    OS88_BSS dm_bss_total
    OS88_IMAGE_END
