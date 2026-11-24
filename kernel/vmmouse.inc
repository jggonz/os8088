; =============================================================================
; vmmouse.inc - the kernel's half of the VMware absolute pointer (SPEC.md 9.11)
;
; A row, a gate byte, a dispatch, a boot attach and a pump. EVERYTHING ELSE -
; the protocol, the 386 island, the 8042 bracket - is VMMOUSE.DRV, read off
; the system disk when SYSTEM.CFG asks for it and on no other machine.
;
; **WHY THE SPLIT.** The backdoor protocol is 32-bit: `in eax, dx` with a dword
; magic. An 8088 has no EAX and 0x66 is not a prefix there, so the protocol
; cannot be spoken by the machine this project is calibrated against and there
; is nothing on that machine to speak it to. Carried resident it cost the XT
; **548 bytes of kernel image**, which tools/kernsize.py priced as a crossed
; 512-byte footprint rung - 512 bytes of every machine's RAM, gone. That is
; SPEC.md 41.12's argument for XMEM.DRV word for word, and it gets the same
; answer.
;
; It is also the only arrangement that closes the hibernate hole. A [cpu_tier]
; gate in front of resident 386 code is sound while the machine stays the same
; machine; SPEC.md 87 writes RAM wholesale and validates magic, build, stamp,
; mem_top and vid_kind on resume - not the CPU - so an image taken on a 386
; and resumed on an 8088 restores both the code and the "it is on" byte and
; the 8088 executes `push eax`. CLAUDE.md names xt-mfm as the machine to
; hibernate on. Hibernate DETACHES every driver that is not DRVC_DISK or
; DRVC_FILE before it writes (SPEC.md 87.4 step 1), so a file cannot make that
; trip.
;
; **DRVC_OVL WITH A drv_tab ROW**, which is a combination nothing else in the
; tree uses, and each half is doing work:
;   - DRVC_OVL, so it takes no publication class (SPEC.md 51.2.1) and
;     DRVC_MAX stays 5. A class is how a PACKAGE finds a driver; the kernel is
;     this one's only caller and holds the row, so there is nothing to find.
;   - a row, so SYSTEM.CFG carries a bit for it and the Control Panel's
;     Drivers page can turn it off. SPEC.md 41.12 declined a row for XMEM on
;     the grounds that "a machine either has memory up there or it does not"
;     and a tick box "would only ever be a way to break a working machine".
;     Half of that applies here and half does not: whether the backdoor EXISTS
;     is likewise not a matter of opinion, but whether the user wants the
;     pointer ungrabbed is - and the probe is 386 code, so unlike xm_sniff
;     there is no resident test that could answer the first question anyway.
;     The bit is therefore both the request and the record of it.
;
; **kern_emu ONLY** (SPEC.md 9.11.7), and that is a tightening of what this
; file first shipped as. It was KERN_BIG only, by XMEM's reasoning: kern_small
; is the 128-256KB product and every machine it runs on is an 8086. That
; argument was right and it did not go far enough, because the machine the
; whole project is calibrated against - the 4.77 MHz 8088 in an IBM PC/XT -
; runs kern_big, and it can no more speak a 32-bit backdoor protocol than a
; kern_small machine can. What was left resident on it after the driver split
; is a gate byte, a dispatch, a boot attach, a pump and the two sites that
; branch over it - ui_task's pass and task_yield: real bytes of a real budget,
; on a machine where [vmm_on] is nailed to 0 for the life of the product.
;
; So the split goes one step further than XMEM's. XMEM keeps a resident sniff
; on kern_big because an 8086 CAN ask whether there is memory above 1MB and the
; answer differs per machine. Here the probe itself is 386 code (vmm_boot_x's
; [cpu_tier] gate, below), so there is no resident question an XT could ask and
; nothing it could do with the answer. The honest cost on that machine is
; therefore ZERO, and a third build is what makes zero available: kern_emu is
; kern_big plus this file, for v86 in a browser and for a desktop hypervisor,
; and `make emu` is what builds it.
;
; **AND THE DISK GOES WITH THE BYTES.** VMMOUSE.DRV is out of $(DRIVERS) and on
; the kern_emu disks alone. A file no resident code can name is not "unused" on
; a kern_big floppy, it is unreachable - SPEC.md 24.5's rule, which is already
; why kern_small carries no `.DRV` at all - and on the 360KB system disk, which
; had 17 of 354 clusters left, it was one of them.
; =============================================================================

%ifdef KERN_EMU

%include "vmmabi.inc"           ; the kernel <-> image contract, SHARED as
                                ; source with drivers/vmmouse/vmmouse.asm and
                                ; never copied (CLAUDE.md)

MOU_VMROW   equ 6               ; [mou_port] once the backdoor has won. Serial
                                ; rows are byte offsets into a word table, so
                                ; they are 0 and 2; mou_p2_byte's is
                                ; MOU_P2ROW = 4. SIX IS REACHABLE BY NO DEVICE,
                                ; which is the point: every `cmp bl,[mou_port]`
                                ; in the serial decoder then fails, and
                                ; mou_lockon retires both UARTs because
                                ; neither matches either

; -----------------------------------------------------------------------------
; The gate. THE ROW IS drv_tab's row 5, declared in driver.inc beside the other
; five so that DRV_MAX, the settings bitmap and drv_memk cannot drift from it;
; `vmm_row` is its label there.
;
; In .text and not .bss, because -f bin zeroes nothing and this is read at
; boot - and, more sharply than for XMEM, because [vmm_on] is what stands
; between an 8088 and a far call into an image that is not loaded. A warm boot
; re-reads either from the disk (int 19h is a full reload, and .bss comes back
; as the image's zero padding); .text states the 0 where it is read.
; -----------------------------------------------------------------------------
vmm_on      db 0                ; THE GATE. 1 = the image is attached and the
                                ; backdoor won the contest. Every poll site
                                ; compares this byte and nothing else, so a
                                ; machine without the file pays one compare
vmm_busy    db 0                ; vmm_poll's re-entrancy guard: task_yield is a
                                ; caller, so two task slices can race one
                                ; drain - the host's one queue, and the one
                                ; vmm_drn below (SPEC.md 9.11.3)
vmm_drn     db 0                ; ...and its drain counter. A byte and not a
                                ; register, because the apply path spends SI.
                                ; Live only inside one poll

; -----------------------------------------------------------------------------
; vmm_poll - drain the image's queue and apply each report (SPEC.md 9.11.3)
;
; in:  [vmm_on] set - the VMM_POLL macro is the gate and every caller uses it
; out: nothing (all registers preserved)
;
; Called from ui_task's pass and from task_yield, so from EVERY task. The body
; only ever runs under a hypervisor, where the CPU is not the target's - but
; the STACK it runs on is every task's, and that is a space question rather
; than a time one.
;
; **THE PRIVATE-STACK SWAP IS THE WHOLE OF THAT ANSWER.** SPEC.md 9.10 moved
; the mou_apply -> cur_move chain onto mou_pstack precisely so it stops being
; "a cost every slice must be sized for simultaneously", and kernel.asm's
; STK0_SIZE was halved to 512 citing that removal in terms - "what lands on a
; task stack is that task's own call chain and nothing arriving from outside
; it". Polling the backdoor from task_yield puts that same chain back on the
; caller's stack by a different door: measured at task_yield's deepest path
; going 28 -> 66 bytes, which computes the 128-byte idle slice to within one
; word of sch_stkdie. So the apply runs on mou_pstack, and #147's invariant
; holds unchanged.
;
; It is safe to borrow because nothing can be on it at the same time:
; vmm_poll holds IF = 0 from MOUPRIV_ENTER to MOUPRIV_LEAVE, and both mouse
; ISRs run IF = 0 from gate to iret (SPEC.md 9.10). vmm_boot_x's mou_lockon
; normally keeps both ISRs silent too - IER 0 on both UARTs, both lines
; masked, mou_p2_off - but a serial lease (SPEC.md 115) re-arms one line, and
; the IF = 0 argument is what covers that.
;
; The swap is INSIDE the cli, and that is load-bearing rather than tidy: SP is
; what sch_switch saves into the task's record, so a tick taken while SP points
; into mou_pstack would bank the mouse's stack as that task's and never get it
; back.
; -----------------------------------------------------------------------------
vmm_poll:
    push ax                     ; (banked first: the busy arm spends AL, and
    mov al, 1                   ; the scheduler's site need not bank it)
                                ; RE-ENTRANCY GUARD (xchg is atomic on 8086):
    xchg al, [vmm_busy]         ; task_yield is a caller, so an IF=1 window in
    or  al, al                  ; the drain can be preempted into another task
    jz  .go                     ; that yields and also polls. The IMAGE has
    pop ax
    ret                         ; no scratch to race any more - each read is
                                ; atomic under vmm_atom's cli - but a report
                                ; is READ and APPLIED under two separate
                                ; cli's, so a second drainer in the gap
                                ; would apply the next report before this
                                ; one, and vmm_drn is one counter. The other
                                ; slice will drain it; skip. AL and the flags
                                ; are spent on this path, which is why the
                                ; header says "all registers preserved" only
                                ; below
.go:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es                     ; mou_apply's tail is written for ISR context,
                                ; where every register was saved on entry -
                                ; cur_move spends SI/DI/BP and loads ES for
                                ; VRAM. From a task this routine owes all of
                                ; that back itself
    mov byte [vmm_drn], VMM_DRAIN   ; a MEMORY counter, not a register: the
                                    ; apply path below spends SI
.pass:
    ; --- the image's READ verb, dispatched in line (xm_dsp's shape, SPEC.md
    ; 41.12). It was vmm_dsp, a routine with this one caller (D6's size pass,
    ; SPEC.md 136.10: the call, its ret and two ES overrides, -6). **BX IS
    ; NOT BANKED, AND THAT IS THE CONTRACT RATHER THAN AN OMISSION**:
    ; VMMV_READ ANSWERS IN IT. A first draft staged the row pointer in BX and
    ; pushed it round the far call, which restored the row address over the y
    ; coordinate the image had just returned - a pointer whose x tracked and
    ; whose y never moved, which reads as a scaling bug and is not one. Name
    ; the row directly: a link-time constant spends no register. DS is the
    ; kernel's here (both callers hold it), so the two reads before DS moves
    ; need no override; the far call's does, and ES is the kernel's for it.
    mov al, VMMV_READ
    push ds
    push es
    KES                         ; ES = KERNEL_SEG: what the image reads the
                                ; things it was handed through
    mov  bp, [vmm_row+DRVR_ENT]
    mov  ds, [vmm_row+DRVR_SEG]
    call COLD_SEG:wm_nest_pushd_x   ; SPEC.md 66.6.3 - this site is .text
    call far [es:vmm_row+DRVR_DISP]
    pop  es
    pop  ds                     ; ...and DS names the kernel again, which is
    call COLD_SEG:wm_nest_pop_x ; the segment the pop reads
    jc  .out                    ; CF=1 nothing queued; else AX/BX raw, CL
                                ; buttons, CH 1 = a relative delta
    or  ch, ch
    jnz .rel

    ; --- absolute: scale 0..0xFFFF onto the LIVE screen ----------------------
    ; [vid_w]/[vid_h] and never SCREEN_W/SCREEN_H (CLAUDE.md): the reference
    ; values are VGA's and this has to land on the pixel on all four
    ; geometries. DX = (x * vid_w) >> 16, so 0 -> 0 and 0xFFFF -> vid_w - 1 for
    ; every width - the top of the range can never address one past the edge,
    ; which is what leaves mou_clamp nothing to catch on a single display.
    xchg si, ax                 ; x, banked - mul spends AX and DX and
    mov  ax, [vid_h]            ; nothing else, so CL's buttons stand (D6's
    mul  bx                     ; size pass: the push/pop of CX round these
    mov  bx, dx                 ; two was dead, and the two `xchg`s are a
    mov  ax, [vid_w]            ; byte each under the `mov`s, -4)
    mul  si                     ; BX = y, scaled
    xchg ax, dx                 ; AX = x, scaled (DX is the arm's, below)
    mov  dx, mou_apply_abs      ; DX = the arm: neither apply takes it (both
    jmp short .apply            ; are AX/BX/CL), and every register is owed
.rel:                           ; back by the ladder below anyway
    neg bx                      ; positive is UP on this wire, like the PS/2
                                ; one, so the screen's dy is its negation
                                ; (SPEC.md 9.9.3)
    mov  dx, mou_apply_w        ; (CL bits 2-7 are the wheel, vmmabi.inc)
.apply:                         ; ONE stack swap for both arms (D6's size pass,
    pushf                       ; SPEC.md 136.10): MOUPRIV_ENTER/LEAVE are 28
    cli                         ; bytes, and they were written out twice
    MOUPRIV_ENTER               ; ...and the swap inside it (see the header)
    call dx
    MOUPRIV_LEAVE
    popf
    dec byte [vmm_drn]
    jnz .pass
.out:
    dec byte [vmm_busy]         ; 1 -> 0: the guard above set it (D6: a
                                ; byte under the `mov byte` it replaced)
    jmp kret_es                 ; the eight-register ladder (SPEC.md 15.1.2):
                                ; kern_emu runs on a 386, where the jump is
                                ; nothing against the backdoor's own `in`

%endif                          ; KERN_EMU

; VMM_POLL - drain the backdoor's queue if it won the contest (SPEC.md 9.11.3).
;
; **Expands to nothing on kern_big AND kern_small** (SPEC.md 9.11.7) - it is
; defined unconditionally and tests KERN_EMU in its body, so a call site needs
; no %ifdef of its own and the two shipped kernels assemble it to no bytes at
; all. Used by ui_task's pass, which already holds DS = KERNEL_SEG;
; task_yield's site is written out
; longhand in sched.inc because it does not.
;
; DS-RELATIVE HERE and cs-relative at task_yield's site, which is not an
; inconsistency: a segment override costs two bytes, and this caller
; already holds the kernel's DS, so paying it here would buy nothing.
; task_yield's caller may be a package, so that one site pays it and gets back
; far more - see sched.inc.
%macro VMM_POLL 0
%ifdef KERN_EMU
    cmp byte [vmm_on], 0
    jz %%no_vmm
    call vmm_poll
%%no_vmm:
%endif
%endmacro

%ifdef KERN_EMU
B3SECT                          ; `.boot3` since BOOT3-PLAN wave 4
; -----------------------------------------------------------------------------
; vmm_boot_x - attach the image and settle the contest (SPEC.md 9.11.2)
;
; in:  nothing.  out: nothing (all registers preserved)
;
; kmain calls this straight after drv_boot_x, which is what loaded the row if
; SYSTEM.CFG asked for it. It runs AFTER mouse_init, so the serial identify
; window and the PS/2 probe have already happened and the contest may already
; be settled on a real mouse - which is why this settles it again rather than
; skipping ahead of it. That order is not free (a browser pays MOU_IDWIN for a
; mouse it will not use) and it is the right one anyway: a machine whose
; backdoor turns out not to answer still has whatever it really has.
;
; **THE CPU GATE IS HERE, AND IT IS THE LAST ONE.** Below this point there is
; no [cpu_tier] test anywhere, because below this point there is no kernel code
; that could need one - the 386 instructions are all in a file that a machine
; failing this compare never reads a sector of. cpu_detect runs from the boot
; overlay long before drv_boot_x, so the tier is published.
;
; IN `.boot3` (the blob until BOOT3-PLAN wave 4), beside xm_boot_x, which is
; the same shape - attach an overlay drv_boot_x has already read, once, and
; give it back on a refusal. It runs once and is given back to the heap with
; the rest of `.boot3` at mem_unblob_x.
; It used to be `.cold`, resident for the life of the machine, because the blob
; was full when it was written; SPEC.md 2.9.14 made the blob one section and
; SPEC.md 2.5 folded the old `.ovl` into it, and the room that left is what
; this spends (SPEC.md 9.11.2.1).
;
; CS IS `.boot3`'s here, not KERNEL_SEG, so every edge out is far: driver.inc's
; drvf_* entries for drv_call and drv_release (xm_boot_x's), and the
; ovw_mou_lockon thunk in `.text`. DS is the kernel's (SPEC.md 1's near model)
; and every store below goes through it.
; -----------------------------------------------------------------------------
vmm_boot_x:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es                     ; the attach is a driver's code: ES too
    mov bx, vmm_row
    cmp byte [cpu_tier], CPU_386
    jne .hw                     ; an 8086 or a 286: the image is 386 code and
                                ; must not be READ, let alone entered. If a
                                ; SYSTEM.CFG from a faster machine asked for
                                ; it, say so in the row rather than obey it
    cmp word [bx+DRVR_SEG], 0   ; drv_boot_x loads a wanted row; a DRVC_OVL
    je  .out                    ; one stops after drv_check with the segment
                                ; live. Zero = not wanted, or the load failed
                                ; and the row already carries the DRVE_*
    mov bp, [bx+DRVR_ENT]
    mov ax, (VMM_ABI_VER << 8) | DRVV_ATTACH    ; AH: the ABI the image
    call b3_cgo                 ; checks against its own
    dw drv_call
    jc  .refuse

    ; --- won: settle the contest, as mou_settle does for the others ----------
    mov byte [mou_port],  MOU_VMROW
    mov byte [mou_line],  MOU_P2LINE
    mov al, 1
    mov [mou_seen], al
    mov [mou_ptr], al           ; the machine HAS a pointer (SPEC.md 9.6.6)
    mov [mou_idany], al         ; ...so mou_hotplug stands down too
    call KERNEL_SEG:ovw_mou_lockon  ; retire both UARTs: IER 0, both lines
                                    ; masked, and mou_p2_off for the aux side
    mov byte [vmm_on], 1        ; LAST, and deliberately so: it is the gate
    jmp short .out              ; every poll site reads. An immediate store
                                ; and not AL's: mou_lockon spends AX..CX since
                                ; kernel size pass 18 (this is `.boot3`, given
                                ; back, so the two bytes are nobody's)

.refuse:
    mov bx, vmm_row             ; RE-ESTABLISHED: drv_call's callee may spend
                                ; BX, and xm_boot_x records what reading a
                                ; stale one cost. No backdoor on this machine
.hw:
    mov byte [bx+DRVR_ERR], DRVE_HW ; 'No hardware found', and it is the
                                ; honest answer on BOTH paths rather than a
                                ; spared string: a machine that cannot execute
                                ; the image has no hardware this driver can
                                ; drive either
    cmp word [bx+DRVR_SEG], 0   ; ...and hand the image straight back - on the
    je  .out                    ; CPU path only if drv_boot_x read it anyway,
    call b3_cgo   ; which has no tier test of its own
    dw drv_release              ; (`.boot3`'s hop: drvf_drv_release went)
.out:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    retf                        ; FAR: kmain_o reaches this with B3CALL

section .text
%endif                          ; KERN_EMU
