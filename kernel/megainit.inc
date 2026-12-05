; =============================================================================
; kernel/megainit.inc - kern_mega's INIT TAIL: the last bytes of `.mega`, and
; the DOS park's scratch is laid OVER them (kern_mega size pass 3,
; docs/plans/completed/msp3/bootonce.md; SPEC.md 50.6.9)
;
; Everything here runs ONCE, at the switch (mega_pmtail and what it calls),
; in protected mode, and never again - or is a line the switch or its refusal
; reads before the first trip. The park's scratch (megados.inc's MPS_*,
; MEGA_SEL_PSCR) is written by nothing before the first DOS trip, hibernate
; or full-screen bracket, all of which come from the UI task, after kmain's
; last boot call - so the scratch can start where this tail starts
; (MEGA_SCR_OFF = MEGA_SIZE, rounded to a paragraph), and the code area
; above 1MB (MEGA_CODE_KB) and `.mega`'s rung (MEGA_PARA) hold the larger of
; the two rather than both. MEGA_SIZE is `.mega` up to this tail - the bytes
; that persist, which the park sums - and MEGA_ALL the whole section, which
; the copy up moves and MEGA_SEL_CODE's limit covers (mega_mdesc,
; mega_coldupf). kernel.asm includes this file LAST in `.mega`, before
; mega_end, so nothing persistent can land after it.
;
; ON A MACHINE THAT REFUSES protected mode none of it runs: `.mega`'s rung
; (this tail with it) is heap from the refusal on. On one whose code stays
; below 1MB ([mega_codehi] 0) `.mega` runs from its rung and the scratch is
; that rung's tail, exactly as above 1MB.
;
; A body may join only if (1) nothing calls it after mega_pmtail returns -
; no runtime caller, no hibernate resume, no DOS wake, no fault path - and
; (2) it runs only in protected mode, with `.mega` reachable. Its data is
; read through CS like any `.mega` data; the refusal's lines are the RUNG's,
; bracketed as such for os88ovlchk.
; =============================================================================
section .mega
cpu 286
mega_itail:                         ; MEGA_SIZE ends here (kernel.asm)

; THE REFUSAL'S LINES (kern_mega size pass 2: they were `.text`, conventional
; memory for ever, for a toast a machine shows at most once). `.mega`'s RUNG is
; still below 1MB, at MEGA_RAM, when mega_enterf refuses - it is given to the
; heap by the refusal itself, AFTER toast_show has copied the line - so the
; toast reads them through ES = MEGA_RAM; on a machine that switches they go
; above 1MB with the rest of `.mega` and are never read. mega_gateb (the boot
; blob) and mega_enterf name them as offsets only, which os88ovlchk enforces
; ovlchk: rung data
TOASTSTR mega_t86, "No PM: 8086-class CPU"
TOASTSTR mega_tmem, "No PM: no table room"
TOASTSTR mega_ta20, "No PM: A20 will not open"
TOASTSTR mega_ttask, "No PM: an older task"
; ovlchk: end rung data
                                ; protected mode only from here
                                ; (KERN-MEGA-SEGMENTS-PLAN)
; mega_pmtail - the rest of the switch, once `.mega` is where MEGA_SEL_CODE
; says (mega_coldup): every task and module slot converted, the pool, the
; ROM's halves in the ISR chains, the IVT kept for a reflection, the 8259,
; and the string-restart measurement. FAR, from mega_enter
mega_pmtail:
    call mega_mxtinit               ; the tables' tail, before any row is read
    call mega_frames_fix
    call mega_xminit                ; the XMEM pool behind the cells
    call mega_mpall                 ; ...and every claim's pair (MC7.4)
    call mega_mods_fix              ; ...which the modules are named by
    call mega_vfixall               ; ...and the frame buffers, ROMs and font
%ifdef VID_EXT
    call mega_vxpm                  ; ...and a VESA desktop's renderer (14.115)
%endif

    ; --- the ROM's halves, in the chains the ISRs already make ---------------
    mov word [sch_old08], mega_t08  ; THROUGH MEGA_SEL_CODE: both live in
    mov word [sch_old08+2], MEGA_SEL_CODE ; `.mega`. It is not 0x0060, which
    mov word [kbm_old9], mega_k09   ; matters - kbm_isr refuses to chain to
    mov word [kbm_old9+2], MEGA_SEL_CODE ; its OWN CS (the `.selfchain`
                                    ; guard) and would swallow every key

    ; --- the IVT keeps the BIOS's own tick and keyboard, for a reflection ----
    push word MEGA_SEL_LOW0
    pop es
    mov ax, [mega_old08]
    mov [es:0x08*4], ax
    mov ax, [mega_old08+2]
    mov [es:0x08*4+2], ax
    mov ax, [mega_old09]
    mov [es:0x09*4], ax
    mov ax, [mega_old09+2]
    mov [es:0x09*4+2], ax
    mov ax, mega_r15                ; ...and int 15h through mega_r15, so the
    xchg ax, [es:0x15*4]            ; ROM's int 09h tells the key-state map
    mov [mega_old15], ax            ; what it took (14.119)
    mov ax, KERNEL_SEG
    xchg ax, [es:0x15*4+2]
    mov [mega_old15+2], ax
    push ds                         ; ...and a COPY of IVT 08h-0Fh at 20h-27h:
    push cx                         ; the 8259 stays at its protected-mode base
    push es                         ; through every reflection (mega_svc), so
    pop ds                          ; an IRQ the BIOS takes in real mode comes
    mov si, 0x08*4                  ; in on 20h-27h. Those are DOS's vectors,
    mov di, MEGA_PIC_BASE*4         ; which nothing here has
    mov cx, 16
    cld
    rep movsw
    pop cx
    pop ds
    push ds
    pop es
    call mega_ivt_sync  ; its copy of the IRQ vectors, from now

    call KERNEL_SEG:mega_pic_pmf    ; IRQ0-7 to 20h-27h
    in al, 0x70                     ; NMI back on
    and al, 0x7F
    out 0x70, al
    sti
    call mega_strcal                ; how this CPU restarts a faulted string
                                    ; write (KERN-MEGA-PLAN 10.3 item 54.1),
                                    ; before anything can fault one
                                    ; (the boot's FAT windows and read-ahead
                                    ; store go above 1MB in mem_hicaches_f,
                                    ; AFTER mem_xlatf: freed here, by
                                    ; paragraph, they were not - KERN-MEGA-
                                    ; PLAN 14.121)
%ifdef MEGA_E9
    mov si, mega_mon                ; (the harness reads [mega_on] instead)
    call mm_say
%endif
    push es                         ; ...and on the GLASS: the menu bar says it
    push word MEGA_SEL_CODE         ; for a few seconds (toast_show only
    pop es                          ; stages - it COPIES the line, which is
    mov si, mega_mtoast             ; this tail's; the UI task's first idle
                                    ; pass draws it)
%ifdef MEGA_DIAG
    cmp byte [cpu_tier], CPU_386    ; ...naming the way BACK it will use,
    jb .t286                        ; which is the thing a field run is for
    mov si, mega_mtoast3
.t286:
%endif
    mov cx, 146                     ; for eight seconds: long enough to
                                    ; photograph
    KDOOR toast_show
    pop es
    retf

; THE SWITCH'S OWN LINE (kern_mega size pass 3: it was `.text`, conventional
; memory for ever, for a toast staged once). mega_pmtail hands it to
; toast_show through ES = MEGA_SEL_CODE, and toast_show COPIES it
%ifdef MEGA_DIAG                    ; the field build names the way BACK
TOASTSTR mega_mtoast, "protected, 286 reset"
TOASTSTR mega_mtoast3, "protected, 386 CR0"
%else                               ; ...a shipped one only that it got in,
TOASTSTR mega_mtoast, "Entered protected mode" ; which is true on any CPU
%endif

; mega_mxtinit - at the switch (mega_pmtail, first): MEGA_SEL_MXT aimed at
; the tables' tail, past the IDT's last gate in the block [mega_tbllin] names
; (MEGA_MXT_SIZE), and the tail zeroed - every row of mega_ustab and
; mega_wtab free. A hibernate's resume puts its image's tail back over it
; afterwards with the rest of the block (hbm_xruns), descriptor and all.
; Clobbers AX CX DI
mega_mxtinit:
    push dx
    push es
    mov ax, [mega_ldtend]
    xor dx, dx
    add ax, MEGA_IDT_SIZE
    add ax, [mega_tbllin]           ; DX:AX = the tail's linear base
    adc dx, [mega_tbllin+2]
    push word MEGA_SEL_WIN          ; the GDT as data
    pop es
    mov di, MEGA_SEL_MXT
    mov word [es:di], MEGA_MXT_SIZE - 1 ; (bytes 6-7: 0, as the GDT's build
    mov [es:di+2], ax               ; left every padding entry)
    mov [es:di+4], dl
    mov byte [es:di+5], 0x92        ; present, ring 0, data, writable
    push word MEGA_SEL_MXT
    pop es
    xor di, di
    mov cx, MEGA_MXT_SIZE / 2
    xor ax, ax
    cld
    rep stosw
    push bx                         ; ...and mega_fkvec's IVT cells as the
    push si                         ; switch finds them, for mega_fkivt
    push ds                         ; (KERN-MEGA-PLAN 14.141)
    push word MEGA_SEL_LOW0
    pop ds
    mov di, mega_ivts
    xor bx, bx
.iv:
    mov al, [cs:mega_fkvec+bx]
    inc bx
    cbw
    shl ax, 2
    stosw                           ; the cell
    xchg si, ax
    movsw                           ; its offset and segment
    movsw
    cmp bx, MEGA_FKVN
    jb .iv
    pop ds
    pop si
    pop bx
    pop es
    pop dx
    ret

; mega_vfixall - at the switch (mega_pmtail), after mega_mpall: VSEG's four
; words become selectors, and so does every segment the video and font layers
; hold - vid_tab's column, the live block's three, each display context's
; three, the full-screen modes' rows and the glyph table's (KERN-MEGA-MEMORY-
; PLAN MC7.4). Clobbers nothing
mega_vfixall:
    push ax
    push cx
    push di
    mov ax, mega_vword              ; VSEG's four are at or above A000h, so
    call mega_vwalk                 ; mega_vword makes each mega_useg's
    pop di                          ; (mega_ustab empty: mega_mxtinit's)
    pop cx
    pop ax
    ret

; mega_vword - DI = a kernel word that names a SEGMENT (DS = KDATA): a frame
; buffer's or a ROM's becomes mega_useg's selector over it, a claim's base its
; pair's data half (mega_p2d), anything else stays. Clobbers nothing
mega_vword:
    push ax
    push dx
    mov ax, [di]
    cmp ax, 0xA000
    jb .lo
    call mega_useg
    jc .o
    mov [di], ax
    jmp short .o
.lo:
    mov dx, ax
    call mega_p2d
    jc .o
    mov [di], dx
.o:
    pop dx
    pop ax
    ret

; mega_mpall - at the switch (mega_pmtail): a pair for every claim real
; mode made (mem_sel is empty: mega_mxtinit zeroed the tail). Clobbers
; nothing
mega_mpall:
    pusha                           ; (once, at the switch: 286 code)
    mov si, mem_tab                 ; (mem_sel empty: mega_mxtinit's)
.l:
    cmp word [ss:si+MC_SEG], 0
    je .n
    call MEGA_SEL_CODE:mega_mpnewf
.n:
    add si, MC_SIZE
    cmp si, mem_tab + MEM_MAX * MC_SIZE
    jb .l
    popa
    ret

%ifdef VID_EXT
; mega_vxpm - at the switch (mega_pmtail), after mega_mpall and mega_vfixall,
; IF = 0: the VESA desktop into protected mode (KERN-MEGA-PLAN 14.115).
; vx_boot_x armed [vx_ep] in real mode with the image's PARAGRAPH, and every
; hook far-calls through it - so before the first interrupt can draw the
; arrow, the image is told its selectors (VXV_PM: window A's and the
; kernel's data, which the boot's question already showed it takes) and the
; hook is re-pointed at its pair's CODE half.
;
; NOT THROUGH drv_call, and not from the claim walk after the switch: every
; holder still names the claim by paragraph until kmain's mem_xlatf, which
; rewrites [vx_ep+2] (a MEM_RR_ONE holder, for the compactor) to the DATA
; half - a far call through which is #GP(sel). So the pair comes from
; mega_p2d, the image is called the way drv_pkg_disp does it (DS its data
; half, code half : PKG_DISP), and once [vx_ep+2] is the code half it no
; longer matches the paragraph mem_xlatf looks for. A refusal leaves the
; hook on vx_null, which draws nothing and faults nothing. Clobbers nothing
mega_vxpm:
    cmp word [vx_ep+2], 0
    je .ret                         ; not armed: no VESA desktop
    pusha                           ; (once, at the switch: 286 code)
    push es
    mov dx, [vx_ep+2]
    call mega_p2d                   ; DX = the image's DATA selector
    jc .off
    mov ax, VGA_SEG
    call mega_useg                  ; AX = window A's data selector
    jc .off
    mov cx, dx                      ; CX = the image's data half
    mov dx, ax                      ; DX = window A, VXV_PM's argument
    mov bp, [vesa_row+DRVR_ENT]
    mov ax, cx
    sub ax, 8
    push ax                         ; the far target: code half...
    mov ax, PKG_DISP
    push ax                         ; ...: the dispatcher
    mov si, sp
    push ds
    pop es                          ; ES = KDATA, the kernel the image banks
    push ds
    mov ds, cx                      ; DS = the image's data half
    mov al, VXV_PM
    call far [ss:si]
    pop ds
    pop ax                          ; (pops: CF is the image's answer)
    pop ax
    jc .off
    mov [vx_ep+2], ax               ; the code half
    jmp short .out
.off:
    mov word [vx_ep], vx_null       ; draws nothing, faults nothing
    mov word [vx_ep+2], KERNEL_SEG
.out:
    pop es
    popa
.ret:
    ret
%endif

; mega_xminit - the pool behind the cells, from mega_enter
mega_xminit:                        ; (the table empty: mega_mxtinit zeroed
    mov ax, [mega_fixkb]            ; the tail, and an entry with a KB of 0
                                    ; is a free one)            ; the pool: from 1MB to the fixed area
    cmp ax, MEGA_HMA_KB             ; (mega_layoutf, KERN-MEGA-MEMORY-PLAN
    jbe .none                       ; MC2) - and nothing past the HMA, none.
                                    ; THE HMA IS POOL (MC4): its first 64KB,
                                    ; reached last by every top-down claim;
                                    ; a DOS trip keeps its own claims above
                                    ; it ([mega_mxflr]) and saves what stands
                                    ; there with the park
    mov word [xm_svc+XMV_CAPS], mx_caps
    mov word [xm_svc+XMV_ALLOC], mx_alloc
    mov word [xm_svc+XMV_FREE], mx_free
    mov word [xm_svc+XMV_COPY], mx_copy
    mov word [xm_svc+XMV_RELINST], mx_relinst
    mov [xm_kb], ax                 ; THE GATE, last (xmem.inc's note)
.none:
    ret

; mega_mods_fix - the module slots the BOOT armed hold a real-mode segment
; (mod_check stores the CODE half only once mega_pm is set), so every loaded
; module is converted here, after mega_mpall has made its claim's pair
; (KERN-MEGA-MEMORY-PLAN MC7.4): MODR_SEG becomes the pair's DATA selector and
; a slot naming its image's segment the pair's CODE half, data - 8. A
; disarmed slot (mod_gone, KERNEL_SEG) is already right. mod_fpr's
; arithmetic, inline: that one is `.cold`.
mega_mods_fix:
    push ax
    push bx
    push cx
    push dx
    push di
    mov bx, mod_tab
.r:
    cmp bx, mod_tab_end
    jae .done
    mov ax, [bx+MODR_SEG]
    mov dx, ax
    call mega_p2d                   ; DX = its claim's data selector
    jc .n
    mov [bx+MODR_SEG], dx
    sub dx, 8                       ; DX = its code half
    mov di, bx
    shr di, 1
    mov cx, [di + mod_fpt + 2 - (MOD_TAB_OFF >> 1)]
    mov di, [di + mod_fpt - (MOD_TAB_OFF >> 1)]
    sub cx, di
    shr cx, 2
    jcxz .n
.s:
    cmp [di+2], ax
    jne .k
    mov [di+2], dx
.k:
    add di, 4
    loop .s
.n:
    add bx, MODR_SIZE
    jmp short .r
.done:
    mov di, dkv                     ; ...and the two vector tables a module
    mov cx, DKI_N                   ; writes ITSELF into with `mov reg, cs`
    call mega_vfix                  ; (DOCK.DRV's dkv, WIN95.DRV's thv): right
    mov di, thv                     ; in protected mode, a real-mode segment
    mov cx, THV_N                   ; if the boot hooked them
    call mega_vfix
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; DI = a table of CX far pointers: every segment that is a claim's base - a
; module image's - becomes that claim's CODE half. Clobbers AX, CX, DI, flags.
mega_vfix:
    push dx
.l:
    mov dx, [di+2]
    call mega_p2d
    jc .k
    sub dx, 8
    mov [di+2], dx
.k:
    add di, 4
    loop .l
    pop dx
    ret

; mega_strcal - measure it (mega_enter, protected mode, DS = KDATA) into
; mega_sdr / mega_sdp; a MEGA_E9 build also says it on E9, as `kern_mega:
; string restart r<si><di><cx><ip> p...`. The probe's #GP comes HERE, not
; through the fault reporter: the IDT's gate 0Dh is aimed at .gp for the two
; probes (IF off) and put back after, so the reporter carries no test for it
; and the kernel no cells to hand the registers over in (kern_mega size pass
; 3 - mega_gpw's mega_scal test and mega_strcal_gp were resident for good).
; The probe's own registers ARE the frame's: SI, DI and CX as the CPU left
; them at the fault, BX the record, DX the probe's first byte, AX where it
; resumes. Preserves every register
mega_strcal:
    pusha
    push es
    pushf
    cli
    cld
    mov ax, MEGA_SEL_IDT            ; #GP to .gp, for the probes alone
    mov es, ax
    mov ax, .gp
    xchg ax, [es:0x0D * 8]
    push ax                         ; (the reporter's stub, for after)
    mov ax, KERNEL_SEG              ; the kernel's CODE selector: read-only
    mov es, ax
    mov bx, mega_sdr
    mov dx, .i1
    mov ax, .r1
    call .probe
.i1:
    rep movsb
.r1:
    mov bx, mega_sdp
    mov dx, .i2
    mov ax, .r2
    call .probe
.i2:
    movsb
.r2:
    mov ax, MEGA_SEL_IDT            ; ...and #GP back to the reporter
    mov es, ax
    pop word [es:0x0D * 8]
%ifdef MEGA_E9
    mov si, mega_mscal
    call mm_puts
    mov si, mega_sdr
    mov cx, 8
.say:
    cmp cx, 4
    jne .d
    push si
    mov si, mega_mscalp
    call mm_puts
    pop si
.d:
    mov al, [si]
    add al, '0'
    call mm_putc
    inc si
    loop .say
    mov al, 10
    call mm_putc
%endif
    popf
    pop es
    popa
    ret
.probe:                             ; SI = DI = MEGA_SCOFF, CX = MEGA_SCCNT
    mov si, MEGA_SCOFF
    mov di, MEGA_SCOFF
    mov cx, MEGA_SCCNT              ; WHAT .gp MEASURES AGAINST: it was
    ret                             ; "as given", so a boot that reached
                                    ; mega_enter with CX = 0 ran a REP MOVSB
                                    ; of nothing, took no fault, and read
                                    ; "restarts exactly" on a 286 that does
                                    ; not (KERN-MEGA-PLAN 14.30). No fault
                                    ; at all leaves the record 0
.gp:                                ; THE PROBE'S #GP: [BX] = SI, DI, CX
    ; STKBALANCE-OK: an interrupt gate's handler - drops the error code and
    ; returns by iret to the label AX named, past the probe
    pop bp                          ; (the error code)
    mov bp, sp
    xchg ax, [ss:bp]                ; AX = the IP the CPU saved; the iret
    sub ax, dx                      ; resumes at the label instead. How far
    mov [bx+3], al                  ; past the probe's first byte the CPU put
                                    ; IP: 0 is the prefix, as the manual says.
                                    ; Reported only - nothing acts on it
    xchg ax, si                     ; ...and SI, DI, CX moved, in ELEMENTS
    sub ax, MEGA_SCOFF
    call .one
    mov [bx], al
    xchg ax, di
    sub ax, MEGA_SCOFF
    call .one
    mov [bx+1], al
    mov ax, MEGA_SCCNT
    sub ax, cx
    call .one
    mov [bx+2], al
    iret
.one:                               ; AX = 0..MEGA_SCCNT-1 as it is; anything
    cmp ax, MEGA_SCCNT              ; else -> 0. It WAS "1 -> 1, else 0", and
    jb .o1                          ; 86Box's 80286 takes CX down by TWO at
    xor al, al                      ; the first faulting element of a REP
.o1:                                ; MOVSB while SI and DI move by one - so
    ret                             ; the probe read 0, and every restart
                                    ; copied two bytes short (KERN-MEGA-PLAN
                                    ; 14.32). Measured, not capped: the
                                    ; figure is what strfix gives back

; mega_frames_fix - every live task but the running one was suspended in real
; mode, so its saved DS and ES may say KERNEL_SEG, which is CODE now: a store
; through either would fault. Both become the data alias. Its CS is right as
; it is - 0x0060 is code - and a package's worker cannot exist yet, nothing
; having been launched before the desktop.
mega_frames_fix:
    push ax
    push bx
    push cx
    push di
    mov bx, sch_tasks
    xor cx, cx
.t:
    cmp byte [bx+T_STATE], 0
    je .n
    cmp cl, [sch_cur]
    je .n
    mov di, [bx+T_SP]
    cmp word [ss:di], KERNEL_SEG    ; the saved DS...
    jne .es
    mov word [ss:di], MEGA_SEL_KDATA
.es:
    cmp word [ss:di+2], KERNEL_SEG  ; ...and ES
    jne .n
    mov word [ss:di+2], MEGA_SEL_KDATA
.n:
    add bx, T_SIZE
    inc cx
    cmp cx, MAX_TASKS
    jb .t
    pop di
    pop cx
    pop bx
    pop ax
    ret

; the cells mega_mxtinit copies into mega_ivts (mega.inc's MEGA_FKVN)
mega_fkvec  db 0x02, 0x21, 0x2F, 0x31, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39
            db 0x3A, 0x3B, 0x3C, 0x3D
%if $ - mega_fkvec != MEGA_FKVN
  %error "mega_fkvec: MEGA_FKVN cells, one row of mega_ivts each"
%endif

section .text
cpu 8086
