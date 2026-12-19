; =============================================================================
; os8088 - apps/voxelcop/voxelcop.asm
;
; VoxelCopter for kern_mega on 386+ machines.
;
; Host 16-bit protected-mode package (OS88_HIGH | OS88_HIGHMEM) that:
;   1. Verifies kern_mega (CPU_F_PM) + 386+ CPU (CPU_386) and refuses cleanly
;      otherwise (SPEC.md 20.18, 47).
;   2. Claims a contiguous non-bridged pool block above 1MB via OSAPI_MEM_HUGE
;      (HUGE_NOBRIDGE, 2..4 MB) and wraps it in a 32-bit flat LDT pair via
;      OSAPI_SEG SEG_FLAT32 (SPEC.md 50.6.11, 141.2).
;   3. Streams Part 0 (OP_ASSET | OP_LAZY | OP_SELF | OP_BIG) from its own .O88
;      package at flat offset 0x1000, validates DM32, and zeroes its BSS.
;   4. Runs VoxelCopter either inside a 320x200 desktop window (VESA 8bpp BLITD,
;      VGA/EGA 4bpp BLIT4, or 1bpp BLIT1) or in fullscreen VGA Mode 13h
;      (320x200x256 via OSAPI_FSX_RUN + FSXM_VGA13), toggling at runtime via
;      Alt+Enter or Game > Full Screen.
;   5. Provides Sound Blaster PCM effects (SOUND.DRV external ring), OPL2/3
;      music (timed queue + worker + polls), and optional JOYSTICK.DRV input.
; =============================================================================

%include "os88api.inc"
%include "sndpkg.inc"                   ; SOUND.DRV's FM door (SPEC.md 34.12)

    OS88_HEADER 'VoxelCopter', vc_entry, OS88_F_ICON | OS88_F_PARTS, OS88_STACK_DEFAULT | OS88_HIGH | OS88_HIGHMEM

    OS88_ICON16
%include "vcicon.inc"
    OS88_ICON16_END

%include "os88parts.inc"
    OS88_PARTS_BEGIN 1
        OS88_PART OP_ASSET, OP_LAZY | OP_SELF | OP_BIG
    OS88_PARTS_END

VC_CONT_W       equ 320
VC_CONT_H       equ 200
VC_SHORT_H      equ 136                 ; fits above the dock at 640x200
VC_BANDS        equ 4
VC_WIN_W        equ VC_CONT_W + 2
VC_WIN_H        equ VC_CONT_H + TITLE_H + 1

VC_MIN_KB       equ 2048                ; minimum 2MB contiguous extended RAM
VC_MAX_KB       equ 4096                ; cap arena at 4MB
VC_STACK_SIZE   equ 32768               ; 32KB host entry stack at top of arena
VC_LOAD_OFF     equ 0x1000              ; flat offset where engine DM32 loads

; Hostcall IDs (must match apps/voxelcop/vxc_host.h)
HC_LOG          equ 1
HC_GET_TICKS_MS equ 2
HC_YIELD        equ 3
HC_POLL_INPUT   equ 8
HC_PRESENT      equ 9
HC_GET_INFO     equ 10
HC_SET_TITLE    equ 11
HC_EXIT         equ 12
HC_SND_OPEN     equ 14
HC_SND_CLOSE    equ 15
HC_AUDIO_POLL   equ 16
HC_SND_KICK     equ 17
HC_SET_PAL      equ 18

; Sound constants (SPEC.md 141.6, 146)
VC_SND_RATE     equ 11025               ; 11,025 Hz playback rate
VC_SND_OPEN0    equ 4096                ; silence staged at open
VC_MBATCH       equ 64                  ; {register, value} pairs per SNDV_OPLW batch
VC_MQ_HEAD      equ 0                   ; vc_musq_t (apps/voxelcop/vxc_host.h)
VC_MQ_TAIL      equ 2
VC_MQ_N         equ 4
VC_MQ_FLUSHTO   equ 6
VC_MQ_FLUSHSEQ  equ 8
VC_MQ_LATE      equ 10                  ; dw: worst lateness, 64-count units
VC_MQ_LATEN     equ 12                  ; dw: writes played over 50 ms late
VC_MQ_ENT       equ 16                  ; entries: dd time, db reg, val, bank, flags
VC_MQF_NOW      equ 1

VC_FMT_VGA13    equ 0
VC_FMT_VESA8    equ 1
VC_FMT_VGA4     equ 2
VC_FMT_MONO1    equ 3

VC_IN_FOCUSED     equ 0x01
VC_IN_FSX         equ 0x02
VC_IN_QUIT        equ 0x04
VC_IN_MODECHG     equ 0x08
VC_IN_PAUSE_TOG   equ 0x10
VC_IN_BENCH_REQ   equ 0x20
VC_IN_MISSION_REQ equ 0x40

VXC_CMD_INIT      equ 0
VXC_CMD_STEP      equ 1
VXC_CMD_FSX_LOOP  equ 2

; =============================================================================
; vc_entry - package entry point (SPEC.md 20.2)
; in:  DS = our segment, ES = KERNEL_SEG, SI = kernel name buffer, IF = 1
; out: CF = 0, BX = window ptr; or CF = 1 to abort
; =============================================================================
vc_entry:
    push si
    push di

    ; --- 1. Copy our own 8.3 name before touching ES -------------------------
    push es
    call op_load
    pop es

    ; --- 2. Gate: require kern_mega (CPU_F_PM) + 386+ (CPU_386) --------------
    call OSAPI_CPU_INFO                 ; AL = CPU_*, AH = CPU_F_*
    test ah, CPU_F_PM
    jz .no_mega
    cmp al, CPU_386
    jb .no_386
    mov [vc_cpu_tier], al

    ; --- 3. Arm Alt+Enter and key-state map (SPEC.md 9.7, 11.2.1.1) ----------
    OS88_ALTENTER_ARM

    ; --- 4. Save launch folder & tick base -----------------------------------
    call OSAPI_FILE_HERE                ; DX = cluster, BL = drive
    mov [vc_pkg_clu], dx
    mov [vc_pkg_drv], bl
    call OSAPI_GET_TICKS
    mov [vc_t0], ax

    ; --- 5. Probe optional joystick driver (SPEC.md 137.4) -------------------
    call joy_find                       ; CF=0: AL = axes, AH = type
    jc .no_joy
    mov byte [vc_has_joy], 1
    mov [vc_joy_axes], al
    mov [vc_joy_type], ah
.no_joy:

    ; --- 6. Size and claim contiguous non-bridged extended-memory arena ------
    xor ax, ax
    mov bx, HUGE_NOBRIDGE
    call OSAPI_MEM_HUGE                 ; AX = largest contiguous pool KB
    jc .no_mem
    cmp ax, VC_MIN_KB + 128
    jb .no_mem
    sub ax, 128                         ; leave 128KB pool headroom
    cmp ax, VC_MAX_KB
    jbe .kb_ok
    mov ax, VC_MAX_KB
.kb_ok:
    and ax, 0xFFC0                      ; 64KB multiple
    mov [vc_arena_kb], ax
    mov bx, HUGE_NOBRIDGE
    call OSAPI_MEM_HUGE                 ; CF=0 -> DX = first 64KB selector, CX = 8
    jc .no_mem
    mov [vc_arena_sel], dx

    ; --- 7. Wrap arena in 32-bit flat (code32, data32) LDT pair --------------
    mov ax, [vc_arena_kb]
    mov dx, [vc_arena_sel]
    mov bl, SEG_FLAT32
    call OSAPI_SEG                      ; CF=0 -> DX = code32, AX = granted KB
    jc .no_flat32
    mov [vc_cs32], dx
    mov [vc_arena_kb], ax

    ; Compute 32-bit arena_bytes = vc_arena_kb * 1024 and stack_top / stack_bot
    mov cx, ax
    mov dx, ax
    push cx
    mov cl, 6
    shr dx, cl
    pop ax
    mov cl, 10
    shl ax, cl
    mov [vc_arena_bytes], ax
    mov [vc_arena_bytes + 2], dx
    ; stack_top = arena_bytes - 16
    sub ax, 16
    sbb dx, 0
    mov [vc_stack_top], ax
    mov [vc_stack_top + 2], dx
    ; stack_bottom = arena_bytes - VC_STACK_SIZE (32768)
    mov ax, [vc_arena_bytes]
    mov dx, [vc_arena_bytes + 2]
    sub ax, VC_STACK_SIZE
    sbb dx, 0
    mov [vc_stack_bot], ax
    mov [vc_stack_bot + 2], dx

    ; --- 8. Load Part 0 (DM32 engine) into flat 0x1000 and zero its BSS ------
    call vc_load_code32
    jc .no_bin

    ; --- 9. Center window on primary usable desktop --------------------------
    call OSAPI_VIDEO                    ; AX = w, BX = h, CX = dock_top, DL = kind, DH = bpp
    mov [vc_vid_kind], dl
    mov [vc_vid_bpp], dh
    sub ax, VC_WIN_W
    jnc .xok
    xor ax, ax
.xok:
    shr ax, 1
    mov [vc_tpl + 0], ax
    mov ax, cx
    sub ax, MBAR_H
    cmp ax, VC_WIN_H
    jae .height_ok
    mov word [vc_tpl + 6], VC_SHORT_H + TITLE_H + 1
    mov word [vc_band_h], VC_SHORT_H / VC_BANDS
.height_ok:
    sub ax, [vc_tpl + 6]
    jnc .yok
    xor ax, ax
.yok:
    shr ax, 1
    add ax, MBAR_H
    mov [vc_tpl + 2], ax

    ; --- 10. Create window, register menus, arm first wake -------------------
    mov si, vc_tpl
    call OSAPI_WM_CREATE                ; BX = window ptr
    jc .fail_free
    mov [vc_win], bx
    OS88_REGION_MOVABLE

    push bx
    mov dx, 1 << FSXM_VGA13
    call fsxw_pick
    pop bx
    jc .no_fsx_cap
    mov byte [vc_can_fsx], 1
.no_fsx_cap:
    mov si, vc_menus
    call OSAPI_MENU_SET

    call OSAPI_WM_WAKE

    pop di
    pop si
    clc
    ret

.no_mega:
    mov si, vc_s_nomega
    jmp short .toast_abort
.no_386:
    mov si, vc_s_no386
    jmp short .toast_abort
.no_mem:
    mov si, vc_s_nomem
    jmp short .toast_abort
.no_flat32:
    mov si, vc_s_oldk
    cmp ax, 4
    ja .toast_free
    mov si, vc_s_noldt
    je .toast_free
    mov si, vc_s_noflat
    jmp short .toast_free
.no_bin:
    mov si, vc_s_nobin
.toast_free:
    mov dx, [vc_arena_sel]
    or dx, dx
    jz .toast_abort
    mov word [vc_arena_sel], 0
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
; vc_load_code32 - stream Part 0 into flat offset 0x1000 and zero its BSS
; Handles sector-unaligned Part 0 offsets via head-slack shift.
; out: CF = 0 ok (vc_entry_eip, vc_bss_end filled), CF = 1 missing/bad
; =============================================================================
vc_load_code32:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es

    ; Row 0: compute 32-bit file start offset = [si+OP_R_OFF] << OP_GSH
    xor al, al
    call op_row                         ; SI -> row 0
    mov ax, [si + OP_R_OFF]
    or ax, ax
    jz .fail
    xor dx, dx
    mov cx, OP_GSH
.shl_off:
    shl ax, 1
    rcl dx, 1
    loop .shl_off
    mov [vc_part_off], ax
    mov [vc_part_off + 2], dx

    ; Uncompressed Part 0 length in DX:AX
    call op_lenx
    mov [vc_part_len], ax
    mov [vc_part_len + 2], dx
    or ax, dx
    jz .fail
    cmp word [vc_part_len + 2], 0
    jne .len_ok
    cmp word [vc_part_len], 16
    jb .fail
.len_ok:

    ; Compute 512-byte sector-aligned read start and head slack
    mov ax, [vc_part_off]
    mov dx, [vc_part_off + 2]
    mov bx, ax
    and bx, 511
    mov [vc_part_slack], bx
    and ax, 0xFE00
    mov [vc_tmp_off], ax
    mov [vc_tmp_off + 2], dx

    ; total_needed = part_len + part_slack
    mov ax, [vc_part_len]
    mov dx, [vc_part_len + 2]
    add ax, bx
    adc dx, 0
    mov [vc_tmp_sz], ax
    mov [vc_tmp_sz + 2], dx

    ; Stand in our package folder so op_name resolves there
    mov dx, [vc_pkg_clu]
    mov bl, [vc_pkg_drv]
    call OSAPI_FILE_GOTO_Q
    jc .fail

    mov di, vc_ld_rseq
    call os88_rseq_new
    mov word [vc_bytes_rd], 0
    mov word [vc_bytes_rd + 2], 0
    mov word [vc_tmp_dst], VC_LOAD_OFF
    mov word [vc_tmp_dst + 2], 0

.rd_loop:
    ; rem = vc_tmp_sz - vc_bytes_rd
    mov ax, [vc_tmp_sz]
    sub ax, [vc_bytes_rd]
    mov dx, [vc_tmp_sz + 2]
    sbb dx, [vc_bytes_rd + 2]
    jc .rd_done
    mov cx, ax
    or dx, dx
    jnz .cap32
    or cx, cx
    jz .rd_done
    cmp cx, 32768
    jbe .rnd_sec
.cap32:
    mov cx, 32768
    jmp short .chk_win
.rnd_sec:
    add cx, 511                         ; whole sector capacity for OSAPI_FILE_READ_SEQ
    and cx, 0xFE00
.chk_win:
    mov bx, [vc_tmp_dst]
    xor ax, ax
    sub ax, bx                          ; 0 -> full 64KB remaining in window
    jz .do_rd
    cmp cx, ax
    jbe .do_rd
    mov cx, ax
.do_rd:
    mov dx, [vc_tmp_dst + 2]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [vc_arena_sel]
    mov es, dx
    mov ax, [vc_tmp_off]
    mov dx, [vc_tmp_off + 2]
    mov si, op_name
    mov di, vc_ld_rseq
    call os88_rseq
    jc .fail
    mov bx, ax
    or bx, dx
    jz .rd_done
    add [vc_bytes_rd], ax
    adc [vc_bytes_rd + 2], dx
    add [vc_tmp_off], ax
    adc [vc_tmp_off + 2], dx
    add [vc_tmp_dst], ax
    adc [vc_tmp_dst + 2], dx
    jmp .rd_loop

.rd_done:
    ; Verify all needed bytes arrived (slack + part_len)
    mov ax, [vc_bytes_rd]
    sub ax, [vc_tmp_sz]
    mov dx, [vc_bytes_rd + 2]
    sbb dx, [vc_tmp_sz + 2]
    jc .fail

    ; If part_off was not sector-aligned, shift part_len bytes down over slack
    mov ax, [vc_part_slack]
    or ax, ax
    jz .shifted
    add ax, VC_LOAD_OFF
    mov [vc_sh_src], ax
    mov word [vc_sh_src + 2], 0
    mov word [vc_sh_dst], VC_LOAD_OFF
    mov word [vc_sh_dst + 2], 0
    mov ax, [vc_part_len]
    mov [vc_sh_rem], ax
    mov ax, [vc_part_len + 2]
    mov [vc_sh_rem + 2], ax

.sh_loop:
    mov ax, [vc_sh_rem]
    mov dx, [vc_sh_rem + 2]
    mov cx, ax
    or dx, dx
    jnz .sh_32
    or cx, cx
    jz .shifted
    cmp cx, 32768
    jbe .sh_swin
.sh_32:
    mov cx, 32768
.sh_swin:
    xor ax, ax
    sub ax, [vc_sh_src]
    jz .sh_dwin
    cmp cx, ax
    jbe .sh_dwin
    mov cx, ax
.sh_dwin:
    xor ax, ax
    sub ax, [vc_sh_dst]
    jz .sh_go
    cmp cx, ax
    jbe .sh_go
    mov cx, ax
.sh_go:
    mov ax, [vc_sh_src + 2]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, [vc_arena_sel]
    mov bx, [vc_sh_dst + 2]
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, [vc_arena_sel]
    mov si, [vc_sh_src]
    mov di, [vc_sh_dst]
    mov es, bx
    push cx
    push ds
    mov ds, ax
    cld
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop ds
    pop cx
    add [vc_sh_src], cx
    adc word [vc_sh_src + 2], 0
    add [vc_sh_dst], cx
    adc word [vc_sh_dst + 2], 0
    sub [vc_sh_rem], cx
    sbb word [vc_sh_rem + 2], 0
    jmp .sh_loop

.shifted:
    ; loaded_end = VC_LOAD_OFF + part_len
    mov ax, [vc_part_len]
    mov dx, [vc_part_len + 2]
    add ax, VC_LOAD_OFF
    adc dx, 0
    mov [vc_tmp_dst], ax
    mov [vc_tmp_dst + 2], dx

    ; Validate DM32 header at flat VC_LOAD_OFF
    mov es, [vc_arena_sel]
    cmp word [es:VC_LOAD_OFF + 0], 'DM'
    jne .fail
    cmp word [es:VC_LOAD_OFF + 2], '32'
    jne .fail
    mov ax, [es:VC_LOAD_OFF + 4]
    mov dx, [es:VC_LOAD_OFF + 6]
    mov [vc_entry_eip], ax
    mov [vc_entry_eip + 2], dx
    mov ax, [es:VC_LOAD_OFF + 8]        ; bss_start
    mov dx, [es:VC_LOAD_OFF + 10]
    cmp dx, [vc_tmp_dst + 2]            ; bss_start <= loaded_end
    ja .fail
    jb .whole
    cmp ax, [vc_tmp_dst]
    ja .fail
.whole:
    mov [vc_tmp_dst], ax
    mov [vc_tmp_dst + 2], dx
    mov ax, [es:VC_LOAD_OFF + 12]       ; bss_end
    mov dx, [es:VC_LOAD_OFF + 14]
    mov [vc_bss_end], ax
    mov [vc_bss_end + 2], dx

.z_loop:
    mov ax, [vc_bss_end]
    sub ax, [vc_tmp_dst]
    mov dx, [vc_bss_end + 2]
    sbb dx, [vc_tmp_dst + 2]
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
    mov di, [vc_tmp_dst]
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
    mov dx, [vc_tmp_dst + 2]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [vc_arena_sel]
    mov es, dx
    xor ax, ax
    push cx
    cld
    rep stosb
    pop cx
    add [vc_tmp_dst], cx
    adc word [vc_tmp_dst + 2], 0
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
; Flat arena memory copy helpers (safe across 64KB window boundaries)
; =============================================================================
vc_flat_in:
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
    add bx, [vc_arena_sel]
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

vc_flat_out:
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
    add bx, [vc_arena_sel]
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

vc_flat_cstr:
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
    add bx, [vc_arena_sel]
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
; vc_call32 - invoke vxc_main(AX) via OSAPI_SEG SEG_CALL32
; in:  AX = VXC_CMD_*
; out: CF = 0 -> DX:AX = 32-bit return value; CF = 1 -> error/fault
; =============================================================================
vc_call32:
    push bx
    push si
    mov bx, [vc_cs32]
    mov [vc_ctx + MEGA32_CS32], bx
    mov word [vc_ctx + MEGA32_HOSTCB], vc_host_cb
    mov bx, [vc_entry_eip]
    mov [vc_ctx + MEGA32_ENTRY], bx
    mov bx, [vc_entry_eip + 2]
    mov [vc_ctx + MEGA32_ENTRY + 2], bx
    mov bx, [vc_stack_top]
    mov [vc_ctx + MEGA32_ESP], bx
    mov bx, [vc_stack_top + 2]
    mov [vc_ctx + MEGA32_ESP + 2], bx
    mov [vc_ctx + MEGA32_ARG0], ax
    mov word [vc_ctx + MEGA32_ARG0 + 2], 0
    mov word [vc_ctx + MEGA32_IDT32], 0
    mov word [vc_ctx + MEGA32_IDT32 + 2], 0
    mov si, vc_ctx
    mov bl, SEG_CALL32
    call OSAPI_SEG
    jc .fail
    mov ax, [vc_ctx + MEGA32_RET]
    mov dx, [vc_ctx + MEGA32_RET + 2]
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
; vc_host_cb - FAR callback invoked synchronously from 32-bit VoxelCopter code
; in:  DS = our DS, ES = MEGA_SEL_MXT, SI = mega_c32_hcargs (16 bytes)
; out: DX:AX = 32-bit return value (ends in retf!)
; =============================================================================
vc_host_cb:
    push bx
    push cx
    push si
    push di
    push bp
    push es

    mov ax, [es:si + 0]
    mov [vc_hc_fn], ax
    mov ax, [es:si + 4]
    mov [vc_hc_a1], ax
    mov ax, [es:si + 6]
    mov [vc_hc_a1 + 2], ax
    mov ax, [es:si + 8]
    mov [vc_hc_a2], ax
    mov ax, [es:si + 10]
    mov [vc_hc_a2 + 2], ax
    mov ax, [es:si + 12]
    mov [vc_hc_a3], ax
    mov ax, [es:si + 14]
    mov [vc_hc_a3 + 2], ax

    mov ax, [vc_hc_fn]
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
    cmp ax, HC_SET_PAL
    jne .hc_d5
    jmp .hc_setpal
.hc_d5:
    cmp ax, HC_LOG
    je .hc_log
    cmp ax, HC_GET_TICKS_MS
    je .hc_ticks
    cmp ax, HC_YIELD
    je .hc_yield
    cmp ax, HC_POLL_INPUT
    jne .hc_d6
    jmp .hc_input
.hc_d6:
    cmp ax, HC_PRESENT
    jne .hc_d7
    jmp .hc_present
.hc_d7:
    cmp ax, HC_GET_INFO
    je .hc_info
    cmp ax, HC_SET_TITLE
    jne .hc_d8
    jmp .hc_title
.hc_d8:
    cmp ax, HC_EXIT
    jne .ret0
    jmp .hc_exit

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
    mov ax, [vc_hc_a1]
    mov dx, [vc_hc_a1 + 2]
    mov cx, [vc_hc_a2]
    cmp cx, 127
    jbe .lg_ok
    mov cx, 127
.lg_ok:
    mov di, vc_log_buf
    call vc_flat_in
    mov si, vc_log_buf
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
    sub ax, [vc_t0]
    mov dx, 55
    mul dx
    jmp short .done

; --- HC_YIELD: yield to other tasks (only outside fullscreen bracket) --------
.hc_yield:
    cmp byte [vc_bracket], 0
    jne .ret0
    call OSAPI_TASK_YIELD
    jmp short .ret0

; --- HC_GET_INFO: fill vc_sysinfo_t (32 bytes) -------------------------------
.hc_info:
    mov ax, [vc_arena_bytes]
    mov [vc_sysinfo + 0], ax
    mov ax, [vc_arena_bytes + 2]
    mov [vc_sysinfo + 2], ax
    mov ax, [vc_bss_end]
    mov [vc_sysinfo + 4], ax
    mov ax, [vc_bss_end + 2]
    mov [vc_sysinfo + 6], ax
    mov ax, [vc_stack_bot]
    mov [vc_sysinfo + 8], ax
    mov ax, [vc_stack_bot + 2]
    mov [vc_sysinfo + 10], ax
    mov al, [vc_vid_kind]
    mov [vc_sysinfo + 12], al
    mov al, [vc_vid_bpp]
    mov [vc_sysinfo + 13], al
    mov al, [vc_in_fsx]
    mov [vc_sysinfo + 14], al
    mov al, [vc_cpu_tier]
    mov [vc_sysinfo + 15], al
    mov al, [vc_has_joy]
    mov [vc_sysinfo + 16], al
    mov al, [vc_joy_type]
    mov [vc_sysinfo + 17], al
    mov al, [vc_joy_axes]
    mov [vc_sysinfo + 18], al
    mov ax, [vc_tpl + 6]
    sub ax, TITLE_H + 1
    mov [vc_sysinfo + 19], al
    mov di, vc_sysinfo + 20
    mov cx, 12
    xor al, al
.cpad:
    mov [di], al
    inc di
    loop .cpad
    mov si, vc_sysinfo
    mov ax, [vc_hc_a1]
    mov dx, [vc_hc_a1 + 2]
    mov cx, 32
    call vc_flat_out
    jmp .ret0

; --- HC_AUDIO_POLL: a1!=0 pure clock read; a1==0 pump music + latch keys ----
.hc_apoll:
    cmp word [vc_hc_a1], 0
    jne .ap_clock_only
    cmp byte [vc_in_fsx], 0
    je .ap_no_key
    push di
    push si
    push cx
    push ax
    mov di, vc_key_tmp
    call OSAPI_KEY_MAP
    jc .ap_kdone
    mov si, vc_key_tmp
    mov di, vc_key_latch
    mov cx, 16
.ap_kor:
    mov al, [si]
    or [di], al
    inc si
    inc di
    loop .ap_kor
.ap_kdone:
    pop ax
    pop cx
    pop si
    pop di
.ap_no_key:
    call vc_mpump
.ap_clock_only:
    call vc_clock
    jmp .done

; --- HC_SND_OPEN -------------------------------------------------------------
.hc_sopen:
    mov ax, [vc_hc_a1]
    mov dx, [vc_hc_a1 + 2]
    mov di, vc_sndinfo
    mov cx, 32
    call vc_flat_in
    call vc_snd_open
    mov ax, [vc_hc_a1]
    mov dx, [vc_hc_a1 + 2]
    mov si, vc_sndinfo
    mov cx, 32
    call vc_flat_out
    jmp .ret0

; --- HC_SND_CLOSE ------------------------------------------------------------
.hc_sclose:
    call vc_snd_close
    jmp .ret0

; --- HC_SND_KICK -------------------------------------------------------------
.hc_skick:
    call vc_snd_kick
    xor dx, dx
    jmp .done

; --- HC_SET_PAL: copy 768B 6-bit RGB palette, wait vsync, program VGA DAC ----
.hc_setpal:
    mov ax, [vc_hc_a1]
    mov dx, [vc_hc_a1 + 2]
    mov di, vc_palbuf
    mov cx, 768
    call vc_flat_in
    mov al, FSXW_VSYNC
    call OSAPI_FSX_WAIT
    mov dx, 0x03C8
    xor al, al
    out dx, al
    inc dx
    mov si, vc_palbuf
    mov cx, 768
.sp_dac:
    mov al, [si]
    out dx, al
    inc si
    loop .sp_dac
    jmp .ret0

; --- HC_POLL_INPUT: fill vc_input_t (44 bytes) -------------------------------
.hc_input:
    mov di, vc_inbuf
    call OSAPI_KEY_MAP
    jnc .km_ok
    push ds
    pop es
    mov di, vc_inbuf
    xor ax, ax
    mov cx, 8
    cld
    rep stosw
.km_ok:
    mov si, vc_key_latch
    mov di, vc_inbuf
    mov cx, 16
.km_or:
    mov al, [si]
    or [di], al
    mov byte [si], 0
    inc si
    inc di
    loop .km_or

    cmp byte [vc_in_fsx], 0
    je .in_win
    call os88alt_edge
    jnc .in_fsx_m
    mov byte [vc_in_fsx], 0
.in_fsx_m:
    call OSAPI_MOUSE_REL
    jnc .m_ok
    xor cx, cx
    xor dx, dx
    xor al, al
.m_ok:
    mov [vc_inbuf + 16], cx
    mov [vc_inbuf + 18], dx
    mov [vc_inbuf + 20], al
    jmp short .in_flags

.in_win:
    mov word [vc_inbuf + 16], 0
    mov word [vc_inbuf + 18], 0
    mov byte [vc_inbuf + 20], 0
    mov bx, [vc_win]
    call OSAPI_WM_DISPLAY
    mov [vc_vid_kind], dl
    mov [vc_vid_bpp], dh

.in_flags:
    xor al, al
    cmp byte [vc_in_fsx], 0
    je .chk_top
    or al, VC_IN_FSX | VC_IN_FOCUSED
    mov bx, [vc_fsi + FSI_SEG]
    mov [vc_inbuf + 24], bx
    jmp short .chk_q
.chk_top:
    mov word [vc_inbuf + 24], 0
    call OSAPI_WM_TOP
    cmp bx, [vc_win]
    jne .chk_q
    or al, VC_IN_FOCUSED
.chk_q:
    cmp byte [vc_quit_req], 0
    je .chk_p
    or al, VC_IN_QUIT
.chk_p:
    cmp byte [vc_pause_req], 0
    je .chk_b
    mov byte [vc_pause_req], 0
    or al, VC_IN_PAUSE_TOG
.chk_b:
    cmp byte [vc_bench_req], 0
    je .chk_m
    mov byte [vc_bench_req], 0
    or al, VC_IN_BENCH_REQ
.chk_m:
    mov byte [vc_inbuf + 26], 0
    cmp byte [vc_mission_pend], 0
    je .fl_done
    mov byte [vc_mission_pend], 0
    mov bl, [vc_mission_req]
    mov [vc_inbuf + 26], bl
    or al, VC_IN_MISSION_REQ
.fl_done:
    mov [vc_inbuf + 21], al
    mov al, [vc_vid_kind]
    mov [vc_inbuf + 22], al
    mov al, [vc_vid_bpp]
    mov [vc_inbuf + 23], al
    mov byte [vc_inbuf + 27], 0

    ; Joystick state (+28..39)
    cmp byte [vc_has_joy], 0
    je .joy_zero
    mov di, vc_joys
    call joy_state
    jc .joy_zero
    mov al, [vc_joys + JOYS_X1]
    mov [vc_inbuf + 28], al
    mov al, [vc_joys + JOYS_Y1]
    mov [vc_inbuf + 29], al
    mov al, [vc_joys + JOYS_X2]
    mov [vc_inbuf + 30], al
    mov al, [vc_joys + JOYS_Y2]
    mov [vc_inbuf + 31], al
    mov al, [vc_joys + JOYS_BTN]
    mov [vc_inbuf + 32], al
    mov al, [vc_joys + JOYS_PRESS]
    mov [vc_inbuf + 33], al
    mov al, [vc_joys + JOYS_DIRA]
    mov [vc_inbuf + 34], al
    mov al, [vc_joys + JOYS_HAT]
    mov [vc_inbuf + 35], al
    mov al, [vc_joys + JOYS_THR]
    mov [vc_inbuf + 36], al
    mov al, [vc_joys + JOYS_RUD]
    mov [vc_inbuf + 37], al
    mov al, [vc_joys + JOYS_AXES]
    mov [vc_inbuf + 38], al
    mov al, [vc_joy_type]
    mov [vc_inbuf + 39], al
    jmp short .joy_done
.joy_zero:
    xor ax, ax
    mov [vc_inbuf + 28], ax
    mov [vc_inbuf + 30], ax
    mov [vc_inbuf + 32], ax
    mov [vc_inbuf + 34], ax
    mov [vc_inbuf + 36], ax
    mov [vc_inbuf + 38], ax
.joy_done:
    xor ax, ax
    mov [vc_inbuf + 40], ax
    mov [vc_inbuf + 42], ax

    mov si, vc_inbuf
    mov ax, [vc_hc_a1]
    mov dx, [vc_hc_a1 + 2]
    mov cx, 44
    call vc_flat_out
    xor ax, ax
    mov al, [vc_inbuf + 21]
    xor dx, dx
    jmp .done

; --- HC_PRESENT: blit 320x200 frame to Mode 13h or desktop window ------------
.hc_present:
    mov ax, [vc_hc_a1]
    mov dx, [vc_hc_a1 + 2]
    mov di, vc_pres
    mov cx, 12
    call vc_flat_in

    mov dx, [vc_pres + 2]
    shl dx, 1
    shl dx, 1
    shl dx, 1
    add dx, [vc_arena_sel]
    mov [vc_last_fbsel], dx
    mov al, [vc_pres + 8]
    mov [vc_last_fmt], al
    mov byte [vc_has_frame], 1

    cmp al, VC_FMT_VGA13
    je .pres_vga13

    cmp al, VC_FMT_VESA8
    jne .pres_win_go
    cmp byte [vc_pres + 9], 0
    je .pres_win_go
    mov ax, [vc_pres + 4]
    mov dx, [vc_pres + 6]
    mov di, vc_palbuf
    mov cx, 720
    call vc_flat_in
    mov byte [vc_vesa_pal_dirty], 1

.pres_win_go:
    cmp byte [vc_bracket], 0            ; Alt+Enter out, still Mode 13h (SPEC.md 53.7)
    jne .ret0
    call OSAPI_GFX_LOCK
    mov bx, [vc_win]
    call OSAPI_WM_CLIP_SET
    jc .pres_win_unlk
    call vc_blit_window
    call OSAPI_WM_CLIP_CLEAR
.pres_win_unlk:
    call OSAPI_GFX_UNLOCK
    jmp .ret0

.pres_vga13:
    cmp byte [vc_pres + 9], 0
    je .v13_blit
    mov ax, [vc_pres + 4]
    mov dx, [vc_pres + 6]
    mov di, vc_palbuf
    mov cx, 768
    call vc_flat_in
    mov al, FSXW_VSYNC
    call OSAPI_FSX_WAIT
    mov dx, 0x03C8
    xor al, al
    out dx, al
    inc dx
    mov si, vc_palbuf
    mov cx, 768
.dac_l:
    mov al, [si]
    out dx, al
    inc si
    loop .dac_l

.v13_blit:
cpu 386
    push ds
    mov es, [vc_fsi + FSI_SEG]
    mov ds, [vc_last_fbsel]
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
    cmp byte [vc_bracket], 0
    jne .ret0
    mov ax, [vc_hc_a1]
    mov dx, [vc_hc_a1 + 2]
    mov di, vc_title_buf
    mov cx, 31
    call vc_flat_cstr
    mov bx, [vc_win]
    mov ax, vc_title_buf
    call OSAPI_WM_TITLE
    jmp .ret0

; --- HC_EXIT -----------------------------------------------------------------
.hc_exit:
    mov byte [vc_quit_req], 1
    mov byte [vc_in_fsx], 0
    mov ax, [vc_hc_a2]
    or ax, [vc_hc_a2 + 2]
    jz .ret0
    mov ax, [vc_hc_a2]
    mov dx, [vc_hc_a2 + 2]
    mov di, vc_err_buf
    mov cx, 25
    call vc_flat_cstr
    mov si, vc_err_buf
.ex_cut:
    lodsb
    cmp al, ' '
    jae .ex_cut
    mov byte [si - 1], 0
    jmp .ret0

; =============================================================================
; vc_blit_window - blit the cached 320x200 staging buffer into our window
; =============================================================================
vc_blit_window:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es

    mov bx, [vc_win]
    call OSAPI_WM_CONTENT
    mov bx, dx

    mov cl, [vc_last_fmt]
    mov bp, 160
    cmp cl, VC_FMT_VESA8
    je .b_vesa8
    cmp cl, VC_FMT_MONO1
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
    cmp byte [vc_vesa_pal_dirty], 0
    je .bands
    push ax
    push bx
    push bp
    push ds
    pop es
    mov si, vc_palbuf
    mov ax, 16
    xor cx, cx
    mov dx, 240
    call OSAPI_GFX_BLITD
    pop bp
    pop bx
    pop ax
    jc .out
    mov byte [vc_vesa_pal_dirty], 0

.bands:
    xor si, si
    mov di, VC_BANDS
.band:
    mov es, [vc_last_fbsel]
    mov cx, VC_CONT_W
    mov dx, [vc_band_h]
    push ax
    push bx
    push si
    push bp
    cmp byte [vc_last_fmt], VC_FMT_VESA8
    je .bd_8
    cmp byte [vc_last_fmt], VC_FMT_MONO1
    je .bd_1
    call OSAPI_GFX_BLIT4
    clc                                 ; BLIT4 has no carry result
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
    jc .out
    dec di
    jz .out
    call vc_mpump
    add bx, [vc_band_h]
    push ax
    mov ax, bp
    mov dx, [vc_band_h]
    mul dx
    add si, ax
    pop ax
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
vc_paint:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp byte [vc_has_frame], 0
    je .loading
    call vc_blit_window
    jmp short .chk_ab
.loading:
    mov al, CBLACK
    call OSAPI_SET_COLOR
    mov bx, si
    call OSAPI_WM_CONTENT
    mov bx, dx
    mov cx, ax
    add cx, VC_CONT_W - 1
    add dx, [vc_tpl + 6]
    sub dx, TITLE_H + 2
    call OSAPI_GFX_FILL
    mov si, vc_s_loading
    cmp byte [vc_dead], 0
    je .ldmsg
    mov si, vc_err_buf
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
    add cx, VC_CONT_W / 2
    add cx, ax
    mov dx, bx
    mov ax, [vc_tpl + 6]
    sub ax, TITLE_H + 1
    shr ax, 1
    add dx, ax
    sub dx, 4
    mov ax, (CBLACK << 8) | CWHITE
    call OSAPI_FONT_RUN
.chk_ab:
    pop si
    cmp byte [vc_abon], 0
    je .out
    push si
    mov bx, si
    mov si, vc_ablines
    call os88ui_about_d
    pop si
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

vc_onwake:
    push ax
    push bx
    push dx

    cmp byte [vc_quit_req], 0
    je .no_q0
    jmp .do_close
.no_q0:
    cmp byte [vc_dead], 0
    je .live
    jmp .out
.live:
    cmp byte [vc_inited], 0
    jne .running
    mov byte [vc_inited], 1
    mov ax, VXC_CMD_INIT
    call vc_call32
    jc .fault_out
    cmp ax, 2
    je .do_close
    test dx, 0x8000
    jz .init_ok
    jmp .do_close
.init_ok:
    mov bx, [vc_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.running:
    cmp byte [vc_want_fsx], 0
    je .step_win
    mov byte [vc_want_fsx], 0
    call vc_enter_fsx
    cmp byte [vc_quit_req], 0
    jne .do_close
    cmp byte [vc_err_buf], 0
    jne .do_close
    mov bx, [vc_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.step_win:
    mov ax, VXC_CMD_STEP
    call vc_call32
    jc .fault_out
    cmp ax, 2
    je .do_close
    test dx, 0x8000
    jnz .do_close
    cmp byte [vc_want_fsx], 0
    jne .repost
    mov bx, [vc_win]
    mov ax, 1
    call OSAPI_WM_TIMER
    jmp .out

.repost:
    mov bx, [vc_win]
    call OSAPI_WM_WAKE
    jmp .out

.fault_out:
    call vc_fault_line
.do_close:
    cmp byte [vc_err_buf], 0
    je .closew
    cmp byte [vc_dead], 0
    jne .closew
    mov byte [vc_dead], 1
    mov byte [vc_quit_req], 0
    call vc_snd_close
    mov byte [vc_has_frame], 0
    push cx
    push si
    push es
    push ds
    pop es
    mov si, vc_err_buf
    xor cx, cx
    call OSAPI_TOAST
    pop es
    call OSAPI_GFX_LOCK
    mov bx, [vc_win]
    call OSAPI_WM_CLIP_SET
    jc .dc_unlk
    mov si, bx
    call vc_paint
    call OSAPI_WM_CLIP_CLEAR
.dc_unlk:
    call OSAPI_GFX_UNLOCK
    pop si
    pop cx
    jmp .out
.closew:
    mov bx, [vc_win]
    call OSAPI_WM_CLOSE
.out:
    pop dx
    pop bx
    pop ax
    ret

vc_fault_line:
    mov [vc_tmp_sz], ax
    mov al, '!'
    out 0xE9, al
    mov ax, [vc_ctx + MEGA32_FVEC]
    call vc_e9_hex16
    mov al, '@'
    out 0xE9, al
    mov ax, [vc_ctx + MEGA32_FEIP + 2]
    call vc_e9_hex16
    mov ax, [vc_ctx + MEGA32_FEIP]
    call vc_e9_hex16
    mov al, 10
    out 0xE9, al

    push cx
    push si
    push di
    mov si, vc_s_fhead
    mov di, vc_err_buf
.h:
    lodsb
    or al, al
    jz ._d
    mov [di], al
    inc di
    jmp short .h
._d:
    mov ax, [vc_ctx + MEGA32_FVEC]
    or ax, ax
    jnz ._v
    mov ax, [vc_tmp_sz]
    mov [vc_ctx + MEGA32_FEIP], ax
    mov word [vc_ctx + MEGA32_FEIP + 2], 0
    xor ax, ax
._v:
    mov cx, 3
    call vc_hexn
    mov byte [di], ' '
    mov byte [di + 1], '@'
    add di, 2
    mov ax, [vc_ctx + MEGA32_FEIP + 2]
    mov cx, 4
    call vc_hexn
    mov ax, [vc_ctx + MEGA32_FEIP]
    mov cx, 4
    call vc_hexn
    mov byte [di], 0
    pop di
    pop si
    pop cx
    ret

vc_hexn:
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

vc_e9_hex16:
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

vc_ontimer:
    mov bx, si
    call OSAPI_WM_WAKE
    ret

vc_onkey:
    cmp ax, KEY_ALTENTER
    jne .latch
    call vc_req_fsx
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
    or [vc_key_latch + bx], al
.ldone:
    pop cx
    pop bx
    pop ax
    ret

vc_onclick:
    mov bx, vc_abon
    mov ax, vc_paint
    jmp os88ui_abdismiss

vc_oncmd:
    cmp al, 0
    je .cmd_fsx
    cmp al, 4
    jbe .cmd_mission
    cmp al, 5
    je .cmd_bench
    cmp al, 6
    je .cmd_pause
    cmp al, 7
    je .cmd_quit
    ret
.cmd_fsx:
    jmp short vc_req_fsx
.cmd_mission:
    dec al
    mov [vc_mission_req], al
    mov byte [vc_mission_pend], 1
    mov bx, si
    call OSAPI_WM_WAKE
    ret
.cmd_bench:
    mov byte [vc_bench_req], 1
    mov bx, si
    call OSAPI_WM_WAKE
    ret
.cmd_pause:
    mov byte [vc_pause_req], 1
    ret
.cmd_quit:
    mov byte [vc_quit_req], 1
    mov bx, si
    call OSAPI_WM_WAKE
    ret

vc_req_fsx:
    cmp byte [vc_can_fsx], 0
    je .nofsx
    mov byte [vc_want_fsx], 1
    mov bx, [vc_win]
    call OSAPI_WM_WAKE
    ret
.nofsx:
    push es
    push ds
    pop es
    mov si, vc_s_nofsx
    xor cx, cx
    call OSAPI_TOAST
    pop es
    ret

vc_about:
    mov byte [vc_abon], 1
    mov bx, si
    mov si, vc_ablines
    jmp os88ui_about

vc_onclose:
    mov byte [vc_quit_req], 1
    call vc_snd_close
    mov cx, 64
.mw:
    cmp byte [vc_mbusy], 0
    je .mwok
    call OSAPI_TASK_YIELD
    loop .mw
.mwok:
    mov dx, [vc_arena_sel]
    or dx, dx
    jz .ok
    mov word [vc_arena_sel], 0
    call OSAPI_MEM_FREE
.ok:
    clc
    ret

; =============================================================================
; Fullscreen Mode 13h (320x200x256) bracket
; =============================================================================
vc_enter_fsx:
    push ax
    push bx
    push cx
    push dx
    mov bx, [vc_win]
    mov dx, 1 << FSXM_VGA13
    call fsxw_pick
    jc .out
    call OSAPI_GFX_LOCK                 ; W_ONWAKE holds none; fsx_run wants it
    mov ax, vc_fsx_proc                 ; held (SPEC.md 53.1, 53.6)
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

vc_fsx_proc:
    push ax
    push bx
    push cx
    push dx
    push di
    push es

    push ds
    pop es
    mov di, vc_fsi
    mov al, FSXM_VGA13
    call OSAPI_FSX_MODE
    jc .out

    call OSAPI_MOUSE_REL
    OS88_ALTENTER_SEED

    mov byte [vc_in_fsx], 1
    mov byte [vc_bracket], 1
    mov ax, VXC_CMD_FSX_LOOP
    call vc_call32
    jnc .ran
    call vc_fault_line
.ran:
    mov byte [vc_in_fsx], 0
    mov byte [vc_bracket], 0
    mov byte [vc_vesa_pal_dirty], 1     ; mode set reloads DAC 0..15 only
    cmp byte [vc_last_fmt], VC_FMT_VGA13
    jne .out
    mov byte [vc_has_frame], 0          ; quit/fault: no windowed frame staged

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
vc_band_h: dw VC_CONT_H / VC_BANDS
vc_tpl:
    dw 160, 100, VC_WIN_W, VC_WIN_H
    dw vc_ttl, vc_cls

    OS88_CLASS vc_cls, 0, \
        PAINT,   vc_paint, \
        ONKEY,   vc_onkey, \
        ONCLICK, vc_onclick, \
        ABOUT,   vc_about, \
        ONWAKE,  vc_onwake, \
        ONCLOSE, vc_onclose, \
        ONTIMER, vc_ontimer

    OS88_MENUSET vc_menus, vc_ttl, vc_oncmd
        OS88_MENU vc_m_game, vc_i_game, 8
    OS88_MENUSET_END vc_menus

vc_ttl:       db 'VoxelCopter', 0
vc_m_game:    db 'Game', 0
vc_i_game:    dw vc_it_fsx, vc_it_m1, vc_it_m2, vc_it_m3, vc_it_m4
              dw vc_it_bench, vc_it_pause, vc_it_quit
vc_it_fsx:    db 'Full Screen', 0
vc_it_m1:     db 'Mission 1: Emerald', 0
vc_it_m2:     db 'Mission 2: Canyon', 0
vc_it_m3:     db 'Mission 3: Frost', 0
vc_it_m4:     db 'Mission 4: Volcano', 0
vc_it_bench:  db 'Run Benchmark', 0
vc_it_pause:  db 'Pause', 0
vc_it_quit:   db 'Quit', 0

vc_s_loading: db 'Loading VoxelCopter...', 0

TOASTSTR vc_s_nomega, 'Needs kern_mega + 386+'
TOASTSTR vc_s_no386,  'Needs a 386+ CPU'
TOASTSTR vc_s_nomem,  'Need 2MB extended RAM'
TOASTSTR vc_s_noflat, '32-bit segment refused'
TOASTSTR vc_s_oldk,   'Needs a newer os8088'
TOASTSTR vc_s_noldt,  'Out of LDT selectors'
TOASTSTR vc_s_nobin,  'Failed to load engine'
TOASTSTR vc_s_nofsx,  'No Mode 13h display'
vc_s_fhead: db 'VC fault ', 0

vc_ablines:
    dw vc_ab1, vc_ab2, vc_ab3, vc_ab4, vc_ab5, 0
vc_ab1: db 'VoxelCopter for os8088', 0
vc_ab2: db '32-bit i386 protected mode', 0
vc_ab3: db 'Alt+Enter: Window / Fullscreen', 0
vc_ab4: db 'Arrows/WASD/Space/P/Esc', 0
vc_ab5: db 'Optional JOYSTICK & SOUND.DRV', 0

; =============================================================================
; SOUND (SPEC.md 141.6, 146): effects stream, FM claim and music queue
; =============================================================================
vc_snd_open:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    cmp byte [vc_sopen], 0
    je .first
    jmp .fill
.first:
    mov byte [vc_sopen], 1
    mov ax, [vc_sndinfo + 16]
    mov [vc_mq_off], ax
    mov ax, [vc_sndinfo + 18]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add ax, [vc_arena_sel]
    mov [vc_mq_sel], ax
    call OSAPI_SND_CAPS                 ; AX = caps, DX bit 1 = sound driver loaded
    test dl, 2
    jnz .card
    jmp .fill
.card:
    mov [vc_scaps], ax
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
    mov [vc_sfmt], cl
    call vc_pcm_try
    jnc .fm
    mov cl, [vc_sfmt]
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
    mov byte [vc_sfmt], 0
.fm:
    test word [vc_scaps], SND_CAP_FM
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
    mov [vc_sfm], al
    mov [vc_sfmch], ah
    mov es, [vc_mq_sel]
    mov bx, [vc_mq_off]
    mov ax, [es:bx + VC_MQ_FLUSHSEQ]
    mov [vc_mseq], ax
    mov byte [vc_mq_on], 1
    call vc_mw_hire
.fill:
    mov di, vc_sndinfo
    xor ax, ax
    mov cx, 8
.z:
    mov [di], ax
    add di, 2
    loop .z
    mov al, [vc_spcm]
    mov [vc_sndinfo + 0], al
    or al, al
    jz .nofmt
    mov al, [vc_sfmt]
    mov [vc_sndinfo + 1], al
    mov al, [vc_sshift]
    mov [vc_sndinfo + 2], al
    mov word [vc_sndinfo + 4], VC_SND_RATE
    mov ax, [vc_rseg]
    mov [vc_sndinfo + 6], ax
    mov ax, [vc_rlen]
    mov [vc_sndinfo + 8], ax
    mov ax, [vc_sblk]
    mov [vc_sndinfo + 10], ax
    mov word [vc_sndinfo + 12], VC_SND_OPEN0
.nofmt:
    mov al, [vc_sfm]
    mov [vc_sndinfo + 3], al
    mov al, [vc_sfmch]
    mov [vc_sndinfo + 14], al
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

vc_pcm_try:
    xor cl, cl
    mov al, [vc_sfmt]
    test al, SND_FMT_STEREO
    jz .sh
    inc cl
    test al, SND_FMT_16
    jz .sh
    inc cl
.sh:
    mov [vc_sshift], cl
    mov ax, 8192
    shl ax, cl
    mov [vc_rlen], ax
    mov cl, 4
    shr ax, cl
    inc ax
    mov cx, ax
    mov bl, MEMP_CONV + MEMP_DMAPOOL + MEMP_CLAIM_HI
    call OSAPI_MEM_P
    jnc .got
    jmp .no
.got:
    mov [vc_rseg], dx
    mov es, dx
    xor di, di
    mov cx, [vc_rlen]
    shr cx, 1
    mov ax, 0x8080
    test byte [vc_sfmt], SND_FMT_16
    jz .fillr
    xor ax, ax
.fillr:
    cld
    rep stosw
    mov di, [vc_rlen]
    mov word [es:di + SND_EXT_TOTAL], VC_SND_OPEN0
    mov word [es:di + SND_EXT_CONS], 0
    mov ah, [vc_sfmt]
    or ah, ah
    jz .open
    mov al, SND_V_FMT
    call OSAPI_SND_STREAM
    jc .free
    or ax, ax
    jnz .free
.open:
    mov ah, [vc_sshift]
    inc ah
    mov cl, SND_OPENF_RLSH
    shl ah, cl
    or ah, SND_OPENF_RING + SND_OPENF_EXT
    test word [vc_scaps], SND_CAP_EXTBLK
    jz .nblk
    or ah, 3 << SND_OPENF_BLKSH
.nblk:
    xor al, al
    mov dx, VC_SND_RATE
    mov di, [vc_rseg]
    xor si, si
    mov cx, VC_SND_OPEN0
    call OSAPI_SND_STREAM
    jc .free
    mov [vc_shand], ah
    mov byte [vc_spcm], 1
    mov ax, 2048
    test word [vc_scaps], SND_CAP_ADPCM4Q
    jz .half
    mov ax, 4096
.half:
    test word [vc_scaps], SND_CAP_EXTBLK
    jz .blk
    mov cl, 3
    shr ax, cl
.blk:
    mov [vc_sblk], ax
    clc
    ret
.free:
    mov dx, [vc_rseg]
    call OSAPI_MEM_FREE
    mov word [vc_rseg], 0
.no:
    stc
    ret

vc_snd_close:
    push ax
    push dx
    cmp byte [vc_spcm], 0
    je .fm
    mov byte [vc_spcm], 0
    mov al, 2
    mov ah, [vc_shand]
    call OSAPI_SND_STREAM
    mov dx, [vc_rseg]
    mov word [vc_rseg], 0
    or dx, dx
    jz .fm
    call OSAPI_MEM_FREE
.fm:
    mov byte [vc_mq_on], 0
    cmp byte [vc_sfm], 0
    je .out
    mov byte [vc_sfm], 0
    mov al, 3
    call OSAPI_SND_FM
.out:
    pop dx
    pop ax
    ret

vc_snd_kick:
    push cx
    push dx
    cmp byte [vc_spcm], 0
    je .stale
    mov al, 3
    mov ah, [vc_shand]
    call OSAPI_SND_STREAM
    jc .stale
    cmp ax, SND_ST_UNDER
    jne .out
    push ax
    mov cx, [vc_hc_a1]
    mov al, 1
    mov ah, [vc_shand]
    call OSAPI_SND_STREAM
    pop ax
    jmp short .out
.stale:
    mov ax, SND_ST_STALE
.out:
    pop dx
    pop cx
    ret

vc_mw_hire:
    cmp byte [vc_mwon], 0
    jne .r
    push ax
    push bx
    cmp byte [vc_bracket], 0            ; in the bracket vc_enter_fsx holds the
    jne .hold                           ; lock already, and it is not re-entrant
    call OSAPI_GFX_LOCK
.hold:
    mov ax, vc_mworker
    mov bx, [vc_win]
    call OSAPI_TASK_SPAWN
    pushf
    cmp byte [vc_bracket], 0
    jne .held
    call OSAPI_GFX_UNLOCK
.held:
    popf
    pop bx
    pop ax
    jc .r
    mov byte [vc_mwon], 1
    OS88_WORKER_RESTARTABLE vc_mworker
.r:
    ret

vc_mpump:
    cmp byte [vc_mq_on], 0
    jne .on
    ret
.on:
    pushf
    cli
    cmp byte [vc_mbusy], 0
    je .take
    popf
    ret
.take:
    mov byte [vc_mbusy], 1
    popf
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    call vc_clock
    mov [vc_mnow], ax
    mov [vc_mnow + 2], dx
    mov byte [vc_mhas], 0
    mov es, [vc_mq_sel]
    mov bx, [vc_mq_off]
    mov ax, [es:bx + VC_MQ_FLUSHSEQ]
    cmp ax, [vc_mseq]
    je .nf
    mov [vc_mseq], ax
    mov ax, [es:bx + VC_MQ_FLUSHTO]
    mov [es:bx + VC_MQ_TAIL], ax
.nf:
    xor cx, cx
    mov di, vc_mbuf
    mov byte [vc_mbank], 0
.next:
    mov si, [es:bx + VC_MQ_TAIL]
    cmp si, [es:bx + VC_MQ_HEAD]
    je .send
    mov bp, si
    shl bp, 1
    shl bp, 1
    shl bp, 1
    add bp, bx
    add bp, VC_MQ_ENT
    test byte [es:bp + 7], VC_MQF_NOW
    jnz .due
    mov ax, [es:bp]
    mov dx, [es:bp + 2]
    sub ax, [vc_mnow]
    sbb dx, [vc_mnow + 2]
    js .late
    or ax, dx
    jz .due
    mov ax, [es:bp]
    mov [vc_mnext], ax
    mov ax, [es:bp + 2]
    mov [vc_mnext + 2], ax
    mov byte [vc_mhas], 1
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
    inc word [es:bx + VC_MQ_LATEN]
.lcnt:
    cmp ax, [es:bx + VC_MQ_LATE]
    jbe .due
    mov [es:bx + VC_MQ_LATE], ax
.due:
    cmp cx, VC_MBATCH - 2
    jb .room
    cmp byte [vc_mone], 0
    je .full
    mov byte [vc_mhas], 1
    mov ax, [vc_mnow]
    mov [vc_mnext], ax
    mov ax, [vc_mnow + 2]
    mov [vc_mnext + 2], ax
    jmp .send
.full:
    call .flush
.room:
    mov al, [es:bp + 6]
    cmp al, [vc_mbank]
    je .same
    mov [vc_mbank], al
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
    cmp si, [es:bx + VC_MQ_N]
    jb .st
    xor si, si
.st:
    mov [es:bx + VC_MQ_TAIL], si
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
    mov byte [vc_mbusy], 0
    ret
.flush:
    jcxz .fr
    push bx
    push si
    push bp
    push es
    push ds
    pop es
    mov si, vc_mbuf
    mov bh, DRVC_SOUND
    mov bl, SNDV_OPLW
    call OSAPI_DRV_CALL
    pop es
    pop bp
    pop si
    pop bx
.fr:
    xor cx, cx
    mov di, vc_mbuf
    mov byte [vc_mbank], 0
    ret

vc_clock:
    call pit_now
    cmp byte [vc_cseed], 0
    je .seed
    push ax
    push dx
    sub ax, [vc_clast]
    sbb dx, [vc_clast + 2]
    pop dx
    pop ax
    jns .new
    mov ax, [vc_clast]
    mov dx, [vc_clast + 2]
    ret
.seed:
    mov byte [vc_cseed], 1
.new:
    mov [vc_clast], ax
    mov [vc_clast + 2], dx
    ret

vc_mworker:
.loop:
    mov bx, [vc_win]
    call OSAPI_TASK_ALIVE
    cmp byte [vc_mq_on], 0
    je .sleep
    pushf
    cli
    mov byte [vc_mone], 1
    call vc_mpump
    mov byte [vc_mone], 0
    popf
    cmp byte [vc_mhas], 0
    je .sleep
    call vc_clock
    mov cx, [vc_mnext]
    mov si, [vc_mnext + 2]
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
%include "os88joy.inc"

%define OS88UI_ABOUT
%define OS88UI_NOBTN
%define OS88UI_ABDISMISS
%include "os88ui.inc"

; =============================================================================
; Loader-zeroed BSS (follows os88parts.inc's OP_BSS bytes)
; =============================================================================
vc_win          equ os88_image_end + OP_BSS
vc_arena_sel    equ vc_win + 2
vc_arena_kb     equ vc_arena_sel + 2
vc_cs32         equ vc_arena_kb + 2
vc_arena_bytes  equ vc_cs32 + 2
vc_stack_top    equ vc_arena_bytes + 4
vc_stack_bot    equ vc_stack_top + 4
vc_entry_eip    equ vc_stack_bot + 4
vc_bss_end      equ vc_entry_eip + 4
vc_pkg_clu      equ vc_bss_end + 4
vc_pkg_drv      equ vc_pkg_clu + 2
vc_cpu_tier     equ vc_pkg_drv + 1
vc_vid_kind     equ vc_cpu_tier + 1
vc_vid_bpp      equ vc_vid_kind + 1
vc_can_fsx      equ vc_vid_bpp + 1
vc_in_fsx       equ vc_can_fsx + 1
vc_want_fsx     equ vc_in_fsx + 1
vc_inited       equ vc_want_fsx + 1
vc_has_frame    equ vc_inited + 1
vc_quit_req     equ vc_has_frame + 1
vc_pause_req    equ vc_quit_req + 1
vc_bench_req    equ vc_pause_req + 1
vc_mission_req  equ vc_bench_req + 1
vc_mission_pend equ vc_mission_req + 1
vc_has_joy      equ vc_mission_pend + 1
vc_joy_axes     equ vc_has_joy + 1
vc_joy_type     equ vc_joy_axes + 1
vc_abon         equ vc_joy_type + 1
vc_last_fmt     equ vc_abon + 1
vc_vesa_pal_dirty equ vc_last_fmt + 1
vc_t0           equ vc_vesa_pal_dirty + 1
vc_last_fbsel   equ vc_t0 + 2
vc_part_off     equ vc_last_fbsel + 2
vc_part_len     equ vc_part_off + 4
vc_part_slack   equ vc_part_len + 4
vc_bytes_rd     equ vc_part_slack + 2
vc_tmp_sz       equ vc_bytes_rd + 4
vc_tmp_off      equ vc_tmp_sz + 4
vc_tmp_dst      equ vc_tmp_off + 4
vc_sh_src       equ vc_tmp_dst + 4
vc_sh_dst       equ vc_sh_src + 4
vc_sh_rem       equ vc_sh_dst + 4
vc_hc_fn        equ vc_sh_rem + 4
vc_hc_a1        equ vc_hc_fn + 2
vc_hc_a2        equ vc_hc_a1 + 4
vc_hc_a3        equ vc_hc_a2 + 4
vc_ctx          equ vc_hc_a3 + 4
vc_fsi          equ vc_ctx + MEGA32_SIZE
vc_ld_rseq      equ vc_fsi + FSI_SIZE
vc_joys         equ vc_ld_rseq + FSEQ_SIZE
vc_title_buf    equ vc_joys + JOYS_SIZE
vc_err_buf      equ vc_title_buf + 32
vc_sysinfo      equ vc_err_buf + 32
vc_inbuf        equ vc_sysinfo + 32
vc_key_latch    equ vc_inbuf + 44
vc_key_tmp      equ vc_key_latch + 16
vc_pres         equ vc_key_tmp + 16
vc_log_buf      equ vc_pres + 12
vc_palbuf       equ vc_log_buf + 128
vc_dead         equ vc_palbuf + 768
vc_sndinfo      equ vc_dead + 1
vc_mbuf         equ vc_sndinfo + 32
vc_mq_sel       equ vc_mbuf + VC_MBATCH * 2
vc_mq_off       equ vc_mq_sel + 2
vc_mseq         equ vc_mq_off + 2
vc_mnow         equ vc_mseq + 2
vc_mnext        equ vc_mnow + 4
vc_rseg         equ vc_mnext + 4
vc_rlen         equ vc_rseg + 2
vc_sblk         equ vc_rlen + 2
vc_scaps        equ vc_sblk + 2
vc_sopen        equ vc_scaps + 2
vc_spcm         equ vc_sopen + 1
vc_sfmt         equ vc_spcm + 1
vc_sshift       equ vc_sfmt + 1
vc_shand        equ vc_sshift + 1
vc_sfm          equ vc_shand + 1
vc_sfmch        equ vc_sfm + 1
vc_mq_on        equ vc_sfmch + 1
vc_mbusy        equ vc_mq_on + 1
vc_mhas         equ vc_mbusy + 1
vc_mbank        equ vc_mhas + 1
vc_mwon         equ vc_mbank + 1
vc_clast        equ vc_mwon + 1
vc_cseed        equ vc_clast + 4
vc_mone         equ vc_cseed + 1
vc_bracket      equ vc_mone + 1                 ; vc_fsx_proc's call32 is running
vc_bss_total    equ (vc_bracket + 1) - os88_image_end

    OS88_BSS vc_bss_total
    OS88_IMAGE_END
