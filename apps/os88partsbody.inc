; =============================================================================
; os8088 - apps/os88partsbody.inc
;
; THE PARTS STANDARD'S CODE (SPEC.md 20.12), emitted by OS88_PARTS_CODE.
;
; **DO NOT %include THIS FILE.** It is the second half of apps/os88parts.inc
; and it is emitted for you, after your table - which is the whole reason it
; is a file of its own. The gates below read OP_HAS_XMS, OP_HAS_LAZY,
; OP_HAS_COMP, OP_HAS_ZERO and OP_HAS_OPT, and those are DERIVED FROM YOUR
; TABLE by the OS88_PART macro, so they do not exist until the table has been
; written. Code emitted at the include point cannot be gated on a declaration
; that comes after it.
;
; WHAT THE GATES ARE FOR. The standard grew through five waves after its cost
; was last estimated - scratch and optional parts, XMS, lazy parts,
; compression, the C SDK - and every one of those waves measured its bill in
; KERNEL bytes and found zero, which was true and was the wrong number to
; watch. The PACKAGE's bill went 500-700 (estimated,
; docs/plans/completed/O88-MULTISEG-PLAN.md 6.4) to 2,536 measured, and a
; package using one plain part carried every byte of it. It carries 800 now,
; and a table with every flag on emits what it always did (SPEC.md 20.12.9).
;
; A GATE HERE IS NOT A SIZE KNOB. It is the observation that a package which
; declares no OP_LAZY row can never reach op_fetch, and the call graph says so
; exactly: op_fetch, op_drop, op_lazyok and op_lin are public entry points
; reached from nothing inside this file, and op_xload, op_unpack and op_scrub
; have one caller each in op_load, behind a test that is false for every row
; of such a table. Nothing here decides what a package may do; the table does,
; and this follows it.
; =============================================================================

; -----------------------------------------------------------------------------
; op_load - claim and read every part (SPEC.md 20.12)
; in:  SI = the entry proc's, still holding the kernel's name pointer, and
;      ES = KERNEL_SEG - so call this FIRST, from the entry proc
; out: CF=0 and op_seg answers for every part; CF=1 = refused, and a toast
;      has already said why
; clobbers: AX, BX, CX, DX, SI, DI, ES
;
; THE ORDER IS THE POINT. Sizing comes first and reads nothing: the table is
; already in front of us, so a machine that cannot fit this package is told so
; before a single disk revolution is spent - which is the third thing the
; whole design exists for (docs/plans/completed/O88-MULTISEG-PLAN.md 0).
; -----------------------------------------------------------------------------
op_load:
    ; --- the name, out of the kernel's buffer and into ours ----------------
    ; A byte loop and not a rep movsb: the source is ES:SI and the
    ; destination DS:DI, which is the wrong way round for a string move, and
    ; swapping the segment registers to suit it costs more than this does.
    mov di, op_name
    mov cx, 13
.copy:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    dec cx
    jnz .copy
    mov byte [op_name+12], 0    ; ...terminated whatever arrived

    push ds
    pop es                      ; ES is ours from here: every slot below that
                                ; takes ES:SI or ES:BX means OUR buffer
%if OP_HAS_CARVE

%if OP_HAS_XMS
    ; --- is there a store to put the OP_XMS parts in? ----------------------
    ; ASKED FIRST, because the answer moves those parts between two totals:
    ; with a store they are a span of their own above 1MB, and without one
    ; they are ordinary filed parts inside the carved run. That is what makes
    ; OP_XMS a HINT and not a mode (SPEC.md 20.12.4), and on every 8088 - the
    ; machine this OS targets - there is no store at all (SPEC.md 41).
    ; OSAPI_XMEM_CAPS reads two bytes and is legal in any context.
    ;
    ; GATED (20.12.9): with no OP_XMS row there is nothing the answer could
    ; move, so the question is not asked and [op_xmson] stays the 0 the loader
    ; zeroed it to - which is what every test of it below reads.
    mov byte [op_xmson], 0
    call OSAPI_XMEM_CAPS        ; AX = KB the pool can still hand out
    or ax, ax
    jz .nostore
    mov byte [op_xmson], 1
.nostore:
%endif

    ; --- size, from the table alone: NO DISK IS READ HERE ------------------
    call op_size
    jc .toobig
%if OP_HAS_XMS
    cmp byte [op_xmson], 0
    je .sized
    call OSAPI_XMEM_CAPS        ; ...and what the store must actually hold. A
                                ; second CAPS rather than a trial allocation:
    cmp ax, [op_xmskb]          ; a question costs nothing and a claim that is
    jae .sized                  ; going to be given back is a claim somebody
    mov byte [op_xmson], 0      ; else could have had in between
    call op_size                ; ...so size it again, conventionally
    jc .toobig
.sized:
%endif
    ; --- ONE OPERATION for every read below (SPEC.md 12.8.10) --------------
    ; The carve is read 32KB a take and the XMS span through its own staging
    ; buffer, so the file widget filled once a take; op_asop makes it one bar.
    ; The total is the packed run plus the span in whole granules, which is
    ; SHORT by the head slack of each read (under a cluster): the bar clamps
    ; full a moment early rather than ending short. Sizing has ceilings that
    ; keep it in a word of paragraphs: under OP_RUNMAX + 4,096 (op_size), and
    ; a granule IS a paragraph (SPEC.md 20.12.2), so there is nothing to shift
%ifndef OP_NO_FSOP
    mov ax, [op_secs]
%if OP_HAS_XMS
    add ax, [op_xsecs]
%endif
    mov bx, .body
    jmp op_asop                 ; ...whose ret is op_load's
.body:
%endif
    mov ax, [op_allp]
    or ax, [op_reqp]
%if OP_HAS_XMS
    jnz .grant
    ; Nothing conventional to claim - but a table of nothing but OP_XMS rows,
    ; on a machine whose store took them, still has a SPAN to load, and it
    ; needs the cluster size the same as a carve does. Without this arm the
    ; span was never read and op_seg answered 0 for every part on a 286, while
    ; the same package worked on an 8088 where the store is absent and the
    ; rows fall back into the carve.
    cmp word [op_xsecs], 0
    je .done                    ; a table of nothing to claim
    call op_clbget
    jc .nodisk
    call op_xload
    jc .ioerr
    jmp short .done
%else
    jz .done                    ; NOTHING TO CLAIM AT ALL - which without an
                                ; OP_XMS row means there is nothing to do
                                ; either, so this is the whole of the arm
                                ; above. A table of one OP_LAZY row is the
                                ; case that reaches it
%endif
.grant:

    ; --- what the machine will grant, and the OPTIONAL parts are the give --
    ; ALL OR NONE, and one retry (SPEC.md 20.12.4). Dropping optional parts
    ; one at a time is a search, and a search whose order the author cannot
    ; predict is worse than a rule they can: a package that wants finer
    ; control declares the parts it can live without and asks op_optok which
    ; way it went.
    mov byte [op_optok], 1      ; ...and it STAYS 1 with no OP_OPT row, which
                                ; is the true answer to `were the optional
                                ; parts granted` when there are none
    mov bl, MEMP_AVAIL          ; AX = the largest claim, in PARAGRAPHS - the
    call OSAPI_MEM_P            ; unit op_size totalled in, so the compare is
                                ; exact: the answer is a whole number of
                                ; granules, and a request fits it exactly when
                                ; its own rounding to the granule does (SPEC.md
                                ; 50.3.7). The KB door it replaces could only
                                ; say whole KB, and the totals were KB to match
%if OP_HAS_OPT
    mov bx, ax
    cmp bx, [op_allp]
    jae .fits
    mov byte [op_optok], 0
    cmp bx, [op_reqp]
    jb .nomem
.fits:
    mov ax, [op_allp]
    cmp byte [op_optok], 0
    jne .pok
    mov ax, [op_reqp]
.pok:
%else
    cmp ax, [op_reqp]           ; GATED (20.12.9): with nothing optional the
    jb .nomem                   ; two totals are the same number, so there is
    mov ax, [op_reqp]           ; no give to make and no retry to make it on
%endif
    mov [op_np], ax

    ; --- the cluster size, which is what the alignment turns on ------------
    ; ONLY WHEN THERE IS A RUN. A table of nothing but scratch reads no disk
    ; at all, and asking a volume its geometry when there is nothing to read
    ; off it would make a memory operation depend on a disk being there.
    cmp word [op_secs], 0
%if OP_HAS_XMS
    jne .clb
    cmp word [op_xsecs], 0      ; ...and the SPAN reads the disk too, so a
    je .claim                   ; table of scratch plus OP_XMS rows asks
.clb:                           ; as well - op_xload with [op_clb] = 0 refused
                                ; every such package as `Cannot read my parts`
%else
    je .claim                   ; no span to read, so a run of nothing is the
                                ; only way out of asking the volume
%endif
    call op_clbget              ; ...asked once, and cached (op_clbget)
    jc .nodisk
.claim:
    call op_claim               ; ONE claim: the run and every granted scratch
    jc .nomem                   ; part after it
    cmp word [op_secs], 0
    je .zero
    call op_read
    jc .ioerr
%if OP_HAS_COMP
    cmp byte [op_zn], 0         ; ...and if any of it arrived COMPRESSED, walk
    je .zero                    ; it down out of where it landed (20.12.7). It
    call op_unpack              ; is the only thing a compressed part costs at
    jc .fail                    ; run time, and op_unpack has said why
%endif
.zero:
%if OP_HAS_ZERO
    call op_scrub               ; ...and the scratch, which cost no disk
    jc .nomem                   ; (no window to zero it through: op_at)
%endif
    call op_subpre              ; ...and every part's segment ASKED, once,
    jc .nomem                   ; here where a refusal has a way out (op_sub)
%if OP_HAS_XMS
    cmp byte [op_xmson], 0
    je .done
    call op_xload               ; ...and the span that goes above 1MB
    jc .ioerr
%endif
.done:
    clc
    ret

%if OP_HAS_COMP
.fail:                          ; op_unpack has already put its own message up
    stc
    ret
%endif
.toobig:
    mov si, op_s_big
    jmp op_say
.nomem:
    mov si, op_s_mem
    jmp op_say
.nodisk:
    mov si, op_s_disk
    jmp op_say
.ioerr:
    mov si, op_s_read
    jmp op_say
    nop                         ; (never run: op_subpre's call and its jc are
                                ; five bytes, and every package's code after
                                ; this keeps the parity it had)
%else
    ; GATED (SPEC.md 20.12.9): EVERY ROW IS LAZY, so there is no carve to size,
    ; claim or read - the name above is the whole of the load, and op_size,
    ; op_claim and op_unpack below are reached from nothing
    clc
    ret
%endif                              ; OP_HAS_CARVE

%if OP_HAS_CARVE
; GATED (SPEC.md 20.12.9): op_size and op_claim - only a table with a row in the carve reaches them

; -----------------------------------------------------------------------------
; op_size - how much the carved parts want, from the table alone
; out: CF=0 with [op_first]/[op_secs]/[op_usecs]/[op_bend] and the two
;      totals [op_reqp]/[op_allp] filled, IN PARAGRAPHS, and [op_secs] = 0
;      meaning nothing is filed; CF=1 = it cannot be expressed
; clobbers: AX, BX, CX, DX, SI, flags
;
; NO DISK IS READ HERE and that is the whole of goal 3: the table is in the
; image the kernel has already read, so a package knows what it needs before
; it has spent a revolution finding out.
;
; The carve is the run from the FIRST filed part's first granule to the LAST
; one's last, so parts contiguous in the file are contiguous in the claim and
; one read serves all of them. os88pkg.py appends in table order, so the rows
; ascend and the first filed row anchors the run.
; -----------------------------------------------------------------------------
op_size:
    mov word [op_secs], 0
    mov word [op_usecs], 0      ; ...ungated: the .norun path does not
                                ; write it, and op_claim reads
                                ; op_usecs whatever the table says
%if OP_HAS_COMP
    mov byte [op_zn], 0
%endif
    mov word [op_reqp], 0       ; BOTH TOTALS ARE PARAGRAPHS (SPEC.md 50.3.7):
%if OP_HAS_OPT                  ; the carve's sectors and the scratch's KB are
    mov word [op_allp], 0       ; each exact in them, and the claim is made
                                ; through OSAPI_MEM_P, which rounds to the
                                ; granule and not to a KB. With nothing
                                ; optional this stays 0, which is what
                                ; op_load's `or ax, [op_reqp]` then reads:
                                ; the two totals are one number
%endif
%if OP_HAS_XMS
    mov word [op_xoff], 0
    mov word [op_xsecs], 0
    mov word [op_xmskb], 0
%endif
    mov si, op_table + OP_T_ROWS
    mov cl, [op_t_n]
    xor ch, ch
    xor bx, bx                  ; BX = the run's first granule, 0 = none yet
    xor dx, dx                  ; DX = one past its last
.one:
    or cx, cx                   ; not jcxz: the body outgrew an 8-bit
    jnz .body                   ; displacement, and an 8086 conditional jump
    jmp .run                    ; is short-range too
.body:
    mov ax, [si+OP_R_OFF]
    or ax, ax
%if OP_HAS_ZERO
    jnz .filed
    jmp .scratch                ; no file bytes: it is scratch, and it costs
                                ; no disk at all - which is what makes a
                                ; working set DECLARABLE rather than claimed
                                ; from the entry proc and refused afterwards
%else
    jz .next                    ; no file bytes and no scratch row declared:
                                ; os88pkg.py gives every filed row an offset,
                                ; so there is nothing this can be
%endif
.filed:
%if OP_HAS_LAZY
    test byte [si+OP_R_FLAG], OP_LAZY
    jz .eager
    jmp .next                   ; A LAZY PART IS IN NO TOTAL AND IN NO RUN.
                                ; That is the whole of what lazy is here: not
                                ; a mechanism, a row this loop steps over
                                ; (docs/plans/completed/O88-MULTISEG-PLAN.md 6.3). op_fetch
                                ; claims and reads it later, on its own, and
                                ; os88pkg.py has put every lazy row AFTER the
                                ; run so stepping over one cannot leave a hole
                                ; in the middle of it
.eager:
%endif
%if OP_HAS_XMS
    test byte [si+OP_R_FLAG], OP_XMS
    jz .conv
    cmp byte [op_xmson], 0
    je .conv                    ; no store on this machine, so it falls back
                                ; and is an ordinary filed part - which is
                                ; what makes OP_XMS a HINT and not a mode
    push ax                     ; --- it is going ABOVE 1MB: its own span ----
    or word [op_xoff], 0
    jnz .xspan
    mov [op_xoff], ax           ; the first XMS row anchors that span, and
.xspan:                         ; os88pkg.py has put them all after the
    mov ax, [si+OP_R_LEN]       ; conventional ones
    add ax, 1023
    jc .ovfa
    push cx
    mov cl, 10
    shr ax, cl
    pop cx
    add [op_xmskb], ax
    jc .ovfa
    pop ax
    push ax
    push cx
    mov cx, [si+OP_R_LEN]
    add cx, OP_GRAN - 1
    jc .ovfx
    push ax
    mov ax, cx
    mov cl, OP_GSH
    shr ax, cl
    mov cx, ax
    pop ax
    add ax, cx
    pop cx
    sub ax, [op_xoff]
    cmp ax, [op_xsecs]
    jbe .xdone
    mov [op_xsecs], ax
.xdone:
    pop ax
    jmp .next
.conv:
%endif
    or bx, bx
    jnz .have
    mov bx, ax                  ; the first filed row anchors the run
.have:
%if OP_HAS_BIG
    ; --- THE SAME ROW IN 32 BITS (SPEC.md 20.12.15) --------------------------
    ; What the arm below does with words, with the lengths op_lenx and op_pkx
    ; answer. DX is the run's end and is banked: both helpers answer in it
    push dx
    push cx
    push ax                     ; the row's first granule
%if OP_HAS_COMP
    call op_lenx                ; the UNPACKED total, which the claim is cut
    call op_gr                  ; from (SPEC.md 20.12.7)
    jc .ovfb
    add [op_usecs], ax
    jc .ovfb
    test byte [si+OP_R_FLAG], OP_COMP
    jz .bclen
    inc byte [op_zn]
.bclen:
%endif
    call op_pkx                 ; ...and the DISK extent, exactly: op_bend
    mov [op_bend], ax
    mov [op_bendh], dx
    call op_gr                  ; ...and in granules
    jc .ovfb
    xchg ax, cx                 ; CX = them
    pop ax
    push ax
    sub ax, bx                  ; granules from the run's start, as bytes
    mov dx, ax                  ; in 32 bits, onto op_bend
    push cx
    mov cl, OP_GSH
    shl ax, cl
    mov cl, 16 - OP_GSH
    shr dx, cl
    pop cx
    add [op_bend], ax
    adc [op_bendh], dx
    pop ax
    add ax, cx                  ; one past this row
    pop cx
    pop dx
    jc .bad
    cmp ax, dx
    jbe .next
    mov dx, ax
    jmp .next
.ovfb:
    pop ax
    pop cx
    pop dx
    jmp .bad
%else
    push cx
    push ax
%if OP_HAS_COMP
    mov ax, [si+OP_R_LEN]       ; the UNPACKED total, which is what the CLAIM
    add ax, OP_GRAN - 1         ; is cut from - so a compressed row costs the
    jc .ovfd                    ; machine exactly what it would have cost
    mov cl, OP_GSH              ; uncompressed, and refusing still reads no
    shr ax, cl                  ; disk at all (SPEC.md 20.12.7)
    add [op_usecs], ax
    jc .ovfd
    pop ax
    push ax
%endif

    mov cx, [si+OP_R_LEN]       ; ...and the DISK extent, which on a compressed
%if OP_HAS_COMP
    test byte [si+OP_R_FLAG], OP_COMP   ; row is the PACKED length in zkb. The
    jz .clen                            ; two are the same run measured at its
    mov cx, [si+OP_R_ZKB]               ; two ends
    inc byte [op_zn]
.clen:
%endif
    mov [op_bend], cx           ; ...AND THE RUN'S EXACT BYTE END, which the
                                ; granule count below is not. A part is padded
                                ; UP to a granule in the file, but the last one
                                ; is the end of the FILE - so a packed length
                                ; that is not a granule multiple leaves those
                                ; bytes not merely unread but ABSENT, and
                                ; op_want asking for them is `Cannot read my
                                ; parts` on a package that is entirely
                                ; correct. Rows are laid out in increasing
                                ; order, so the last one to reach here wins
    add cx, OP_GRAN - 1         ; the row's length is in BYTES; the run is
    jc .ovfd                    ; measured in whole GRANULES, because that is
    mov ax, cx                  ; the granularity a part is laid out on
    mov cl, OP_GSH
    shr ax, cl
    mov cx, ax
    pop ax
    push ax
    sub ax, bx                  ; granules from the run's start...
    push cx
    push ax
    mov cl, 16 - OP_GSH
    shr ax, cl
    mov [op_bendh], ax          ; ...as bytes, in 32 bits: the run may pass
    pop ax                      ; 64KB now, and the high half of n << 9 is
    mov cl, OP_GSH              ; n >> 7 (n << 4: n >> 12)
    shl ax, cl
    pop cx
    add [op_bend], ax           ; ...so this is (off - first) * 16 + packed
    adc word [op_bendh], 0
    pop ax
    add ax, cx
    pop cx
    jc .bad
    cmp ax, dx
    jbe .next
    mov dx, ax
    jmp short .next             ; ...and this row ends the run so far, which
                                ; op_bend above has already recorded EXACTLY.
                                ; [op_tail] used to be measured here as well -
                                ; the padding after the last body - and
                                ; subtracted again in op_claim, which counted
                                ; it twice
%endif                              ; OP_HAS_BIG
%if OP_HAS_ZERO
.scratch:
    push ax
    push cx
    mov ax, [si+OP_R_ZKB]       ; zkb KB is zkb << 6 paragraphs, exactly, and
    mov cl, 6                   ; OS88_PART refuses a row of 1,024 KB or more
    shl ax, cl                  ; at assembly - past a word of paragraphs, and
    pop cx                      ; past any conventional heap - so the shift
                                ; cannot wrap and only the SUM needs a test
%if OP_HAS_OPT
    add [op_allp], ax           ; every scratch part counts toward the total...
    jc .ovfa
    test byte [si+OP_R_FLAG], OP_OPT
    jnz .optonly
%endif
    add [op_reqp], ax           ; ...and only a REQUIRED one toward the floor
    jc .ovfa
.optonly:
    pop ax
%endif
.next:
    add si, OP_ROW
    dec cx
    jmp .one

.run:
%if OP_HAS_XMS
    cmp word [op_xsecs], 128 << (9 - OP_GSH)    ; the span is climbed through one WORD of
    jae .bad                    ; bytes (op_xload: `shl ax, 9`), so it has the
                                ; same 64KB ceiling the carve has below - 128
                                ; sectors read as 0 there, and 180 as 26,624
%endif
    or bx, bx
    jz .norun
    mov [op_first], bx
    sub dx, bx
    jbe .bad                    ; a run of nothing, out of rows that are filed
    mov [op_secs], dx
    cmp dx, OP_RUNMAX
    jae .bad                    ; THE CARVE MAY PASS 64KB (SPEC.md 20.12.11):
                                ; op_cap counts PARAGRAPHS and op_want and
                                ; op_bend are 32 bits, so what bounds it is R
                                ; plus the read, plus a cluster of head slack,
                                ; fitting a word of paragraphs - which
                                ; OP_SECMAX does with a 32KB cluster. It was
                                ; 128 here, with op_cap a word of BYTES, and
                                ; `ja` against that was a SILENT off-by-one:
                                ; 128 << 9 is 65,536, a word of ZERO, and the
                                ; package was handed segments into a claim
                                ; that was never filled. Nothing here shifts
                                ; sectors into bytes in a word any more

    ; ...and the same run at its UNPACKED end, which is what the CLAIM is cut
    ; from. With no compressed row the two are equal by construction - the
    ; packer lays each part at roundup16(len) past the one before - so
    ; everything below reads exactly as it did (SPEC.md 20.12.7).
    ;
    ; GATED (20.12.9): "equal by construction" is not a remark, it is the
    ; whole of what a table with no OP_COMP row needs. The second total is
    ; then the first, copied - and the accumulation that built it in the loop
    ; above went with the gate.
%if OP_HAS_COMP
    mov ax, [op_usecs]
    cmp ax, OP_RUNMAX
    jae .bad                    ; the carve's own ceiling, on the side that
                                ; decides the claim rather than the read
%else
    mov [op_usecs], dx          ; DX is still op_secs
    mov ax, dx
%endif
                                ; (granules ARE paragraphs, SPEC.md 20.12.2)
    add [op_reqp], ax           ; the carve is never optional: it is one claim
    jc .bad                     ; and one read, and half of it is not a thing
%if OP_HAS_OPT
    add [op_allp], ax
    jc .bad
%endif
.norun:
    clc
    ret
%if OP_HAS_XMS
.ovfx:                          ; the .xspan path banks AX *and* CX, so its
    pop cx                      ; overflow exit has to give BOTH back: with a
    pop ax                      ; single pop it returned at depth +1 and `ret`
    stc                         ; took the saved AX for its return address
    ret                         ; (SPEC.md 20.12)
%endif
.ovfd:                          ; the .conv arm banks AX *and* CX, so its
    pop ax                      ; overflow exit gives both back, for the same
    pop cx                      ; reason
    jmp short .bad
%if OP_HAS_ZERO
.ovfa:                          ; ...and the scratch arm banks AX alone
    pop ax
%endif
.bad:
    stc
    ret

; -----------------------------------------------------------------------------
; op_claim - ONE claim for the whole carved run, plus the alignment slack
; out: CF=0 and [op_base]/[op_slack]/[op_off]/[op_cap] filled; CF=1 = refused
; clobbers: AX, BX, CX, DX, flags
;
; THE SLACK IS THE ALIGNMENT, AND IT COSTS A SEGMENT ADJUSTMENT AND NOTHING
; ELSE (SPEC.md 20.12.2). OSAPI_FILE_READ_AT wants a cluster-aligned offset,
; a cluster is 512 bytes to 32KB, and the volume is not known when the file is
; packed - so the read starts at the cluster boundary AT OR BELOW the run and
; the head slack lands in front of it. Because parts are 16-aligned in the
; file the slack is a multiple of 16, and a heap claim is
; paragraph-aligned: part i's base is claim + (slack + its offset) / 16, exact
; on every volume, with no copy and no second buffer. On a 1.44MB floppy the
; cluster is 512 bytes and the slack is the run's place in its sector.
; -----------------------------------------------------------------------------
op_claim:
    mov word [op_slack], 0
    mov word [op_cap], 0
    mov word [op_runp], 0
    mov word [op_rpara], 0
    cmp word [op_secs], 0
    je .scratchonly             ; nothing to read: the claim is scratch alone
    mov ax, [op_first]          ; the run's first granule -> its byte offset,
    mov dx, ax                  ; in 32 bits: a 1MB file is 65,536 granules, so
    mov cl, OP_GSH              ; granule * 16 does not fit a word. The high
    shl ax, cl                  ; half of (n << 4) is (n >> 12), which is two
    mov cl, 16 - OP_GSH         ; shifts rather than a 32-bit one the 8086
    shr dx, cl                  ; does not have

    mov bx, [op_clb]            ; slack = offset mod cluster bytes, and a
    dec bx                      ; cluster size is a power of two - so this is
    and bx, ax                  ; an AND, and only the low word can carry it
    mov [op_slack], bx
    sub ax, bx
    sbb dx, 0
    mov [op_off], ax            ; ...and the read starts there
    mov [op_off+2], dx

    mov ax, [op_bend]           ; capacity = slack + the run, rounded up to a
    mov dx, [op_bendh]          ; whole number of clusters, which is the
    add ax, bx                  ; slot's other precondition - in 32 bits
    adc dx, 0
    mov [op_want], ax           ; ...and before the rounding, THIS is what has
    mov [op_want+2], dx
                                ; to arrive - op_read's fourth input. NOT less
                                ; [op_tail]: op_bend is the run's EXACT byte
                                ; end (see op_size) and so already excludes the
                                ; padding after the last body, which is what
                                ; the subtraction here was for. Doing both
                                ; counted it TWICE - harmless on a large run
                                ; only in the sense that it asked for `tail`
                                ; bytes FEWER than it should have, weakening
                                ; the one check that says the run was not
                                ; short - and fatal on a small one: a run
                                ; shorter than that padding WRAPPED this word
                                ; and `Cannot read my parts` came back for a
                                ; package that was entirely correct. A parts
                                ; payload under 512 bytes could not load at
                                ; all (SPEC.md 20.12.7.3)
                                ; BOUND op_size could not apply: the slack is
                                ; up to a cluster short of 32KB and is not
                                ; known until here, so a 64KB run on a
                                ; 32KB-cluster volume overflows this word. It
                                ; is refused rather than wrapped
    mov cx, [op_clb]
    dec cx
    add ax, cx
    adc dx, 0
    not cx
    and ax, cx
    mov cl, 4                   ; ...and in PARAGRAPHS, which a run under
    shr ax, cl                  ; OP_RUNMAX granules fits in a word
    mov cl, 12
    shl dx, cl
    or ax, dx
    mov [op_cap], ax

    ; --- R: how far UP the packed run lands (SPEC.md 20.12.7) --------------
    ; The image's trick one level up, and the same arithmetic: read the packed
    ; bytes high enough that expanding them downwards can never overtake the
    ; source. At the start of part i the write pointer is at sum(len) and the
    ; read pointer at R + sum(packed), both over the rows before it - so the
    ; gap is R - (unpacked - packed) accumulated, which is at its smallest at
    ; the very end and is OP_MARGIN there by construction. Within one part the
    ; measured margin bounds the dip, and os88pkg.py refuses a part that needs
    ; more than OP_MARGIN.
    ;
    ; **AND THE EXTRA GRANULE IS NOT A ROUNDING HABIT.** Both totals above are
    ; measured in whole GRANULES, so a row contributes roundup16(len) to one
    ; and roundup16(packed) to the other - and what row i actually needs is
    ; (len - packed) + its own measured margin, in EXACT bytes. The telescoping
    ; leaves gap(i) >= (roundup16(len) - roundup16(packed)) + OP_MARGIN,
    ; which is short of that by up to 15 when packed lands one byte past a
    ; granule boundary and len lands on one. 16 closes it for every row at
    ; once - and the SECTOR rounding after it is the disk's, not the gap's.
%if OP_HAS_COMP
    cmp byte [op_zn], 0
    je .plainrun                ; nothing compressed: R is 0 and the run lands
    mov ax, [op_usecs]          ; at the base, exactly as it always has
    sub ax, [op_secs]           ; (unpacked - packed) granules, plus the one
    inc ax                      ; extra granule below, as paragraphs - and
    add ax, 31                  ; then a whole SECTOR, because R is where a
    and ax, 0FFE0h              ; DISK READ lands (every disk-visible base is
                                ; 512-aligned, SPEC.md 20.12.2.1)
%if OP_MARGIN
    add ax, ((OP_MARGIN + 511) >> 9) << 5   ; a SECTOR multiple, so R + the
%endif                                      ; read below stays one too
    mov [op_rpara], ax          ; ...in paragraphs, which is what a segment
.plainrun:                      ; adjustment takes
%endif

    ; The claim's share for the run is R PLUS THE READ, and that one quantity
    ; covers both things that have to fit: the read occupies R + op_cap from
    ; the base, and the unpacked carve occupies slack + the unpacked run - and
    ; R + op_cap >= (unpacked - packed + margin) + (slack + packed), which is
    ; slack + unpacked + margin, so the read is always the larger. With
    ; nothing compressed R is 0 and this is the line that was here before.
%if OP_HAS_COMP
    mov ax, [op_rpara]          ; R and the read, both in paragraphs
    add ax, [op_cap]
    jc .no
%else
    mov ax, [op_cap]            ; ...and "with nothing compressed R is 0" is
                                ; the line that was here before compression,
                                ; which is exactly what the gate restores
%endif
    mov [op_runp], ax           ; the READ's share of the claim, in PARAGRAPHS
                                ; - the slack included, because the read
                                ; starts at the cluster below the run and
                                ; those bytes land in front of it - and this
                                ; is where the scratch begins. It is a whole
                                ; number of SECTORS (the cap is clusters and
                                ; R is sectors), so the scratch starts
                                ; 512-aligned like any claim's base (CLAUDE.md:
                                ; every disk-visible base). It was rounded up
                                ; to a KB here, for the KB door the claim
                                ; went through, and that rounding sat in the
                                ; middle of the claim where no shrink reaches

.scratchonly:
    ; ONE CLAIM FOR ALL OF IT. MEM_OWNER_MAX is 8 claims per owner word
    ; (SPEC.md 50) and a package's own claims carry its segment, so a package
    ; with six parts must not make six claims. The scratch that was GRANTED is
    ; op_np less the run's own paragraphs - op_size put the run in both
    ; totals, and op_np is whichever of them the machine allowed.
    mov dx, [op_usecs]          ; DX = run granules = paragraphs, op_size's
    mov bx, [op_np]             ; figure - and op_size's is the UNPACKED one,
                                ; which is what it put in both totals
    sub bx, dx                  ; BX = the granted scratch, in paragraphs
    mov ax, [op_runp]
    add ax, bx
    jc .no
    or ax, ax
    jz .no                      ; a claim of nothing is not a claim
    ; **TOP-DOWN, LIKE THE REGION IT MAY BECOME** (SPEC.md 20.12.10.8). A
    ; package's region is claimed top-down (`mem_claim_hi_x`) and so are a
    ; driver image and a kernel module: the top of the heap IS the set of
    ; CS-based claims, and this is one - it is code you far-call, and on a
    ; re-home it becomes the region itself. Claimed bottom-up it landed at the
    ; FLOOR, left the loader's freed region as a hole beneath it that no single
    ; contiguous claim can use, and cost DOS 6 KB of the arena it hands
    ; its program. Measured there: 437 -> 431 KB, 5,120 of hole and 1,024 of
    ; carve head slack. The hole SURVIVED a posted compaction, which is an
    ; open question and not this routine's - SPEC.md 20.12.10.8.1 has the
    ; three measurements and the repro.
    xor cx, cx                  ; THE PARAGRAPH DOOR, TOP-DOWN, WITH NO HEAD
    mov bl, MEMP_CLAIM_HI + MEMP_CONV ; (SPEC.md 50.3.7): the claim to the granule
    call OSAPI_MEM_P            ; and not to a KB - the run is a sector count
    jc .no                      ; and the scratch whole KB, so a KB claim
                                ; carried up to 1KB the carve never touched.
                                ; It is the CONVENTIONAL heap on every kernel,
                                ; which is why it replaces the DMA door with
                                ; CX = 0 and not OSAPI_MEM_CLAIM_HI
                                ; (KERN-MEGA-PLAN 14.12): on kern_mega an
                                ; OS88_HIGHMEM package's plain claim may go
                                ; to the pool above 1MB, and every part's
    mov [op_base], dx           ; place below is PARAGRAPHS from this base
    mov ax, [op_rpara]          ; ...and R paragraphs up is where op_read fills
    mov [op_rdseg], ax
    clc
    ret
.no:
    stc
    ret

%endif                              ; OP_HAS_CARVE

; ...and the standard READS NOTHING for a table with neither a carve nor a
; row it fetches - every lazy row OP_SELF, the package reading each one for
; itself (MIDIRack's faces, SPEC.md 105.9.5) - so op_read, op_say, op_clbget,
; their four refusals and os88_rseq are reached from nothing there. A table
; with either assembles to the byte it did (SPEC.md 20.12.9.4)
; ...UNLESS the package asks: `%define OP_WANT_READ` before os88parts.inc
; keeps op_read, op_clbget and os88_rseq for a package that reads its OP_SELF
; rows with them (Excitebike's xb_partget, SPEC.md 102.10) - a DEFINE and not
; a derived flag, for OP_NO_LAZYOK's reason: what decides it is the program's
; CALLS, which no table row sees (SPEC.md 20.12.9.2, 20.12.9.4)
%ifdef OP_WANT_READ
%assign OP_HAS_READ 1
%else
%assign OP_HAS_READ OP_HAS_CARVE || OP_HAS_FETCH
%endif
%if OP_HAS_READ
; -----------------------------------------------------------------------------
; op_read - the carved run, OP_CHUNK bytes at a time
; out: CF=0; CF=1 = the file could not be read
; clobbers: AX, BX, CX, DX, SI, DI, ES, flags
;
; ONE READ PER CHUNK AND NOT ONE PER PART: the parts are contiguous in the
; file and contiguous in the claim, so this is the carve the kernel-side
; design had, arrived at by arithmetic instead of by a kernel mechanism.
;
; IN: [op_off] where, [op_cap] how much to ask for, [op_base] where it lands,
; and [op_want] HOW MUCH MUST ACTUALLY ARRIVE - which is not [op_cap], because
; that is rounded up to a cluster and the file may end inside the last one.
; The caller sets all four: op_claim for the carve, op_fetch for a lazy part.
; It is the caller's because the two reads measure different things, and
; computing it here from the CARVE's words is what made a lazy fetch demand
; the carve's byte count and refuse every time.
; -----------------------------------------------------------------------------
op_read:
    push bp
    mov di, [op_cap]            ; DI = bytes still to move
    mov bp, [op_rdseg]          ; BP = where the next chunk lands, in
                                ; PARAGRAPHS past [op_base] - 0 until a part
                                ; is COMPRESSED, and R when one is (SPEC.md
                                ; 20.12.7). Every caller sets it
.chunk:
    or di, di                   ; DI = PARAGRAPHS still to move, which is what
    jz .done                    ; lets a run pass 64KB
    mov ax, OP_CHUNK >> 4
    cmp di, ax
    jae .full
    mov ax, di
.full:
    push ax
    mov cl, 4
    shl ax, cl
    mov cx, ax                  ; ...and this chunk in bytes, for the read
    mov ax, bp
    call op_atb
    jc .pc                      ; (no window: op_at - CF survives the pop)
    mov es, ax                  ; ES = BP paragraphs up the claim
    xor bx, bx
    mov si, op_name
    mov ax, [op_off]
    mov dx, [op_off+2]
    push di
    mov di, op_rcur             ; one FAT link a chunk, not a walk from the
    call os88_rseq              ; front (SPEC.md 18.4.8.1): out DX:AX = the
    pop di                      ; bytes delivered
.pc:
    pop cx
    jc .fail
    mov bx, ax
    or bx, dx
    jz .done                    ; at or past the end, and [op_want] below is
                                ; what turns that into a refusal

    sub [op_want], ax           ; ...how much of what MUST arrive just did,
    sbb [op_want+2], dx         ; in 32 bits; a borrow is more than was owed,
    jnc .adv                    ; which is all of it
    mov word [op_want], 0
    mov word [op_want+2], 0
.adv:
    sub di, cx                  ; advance by what was ASKED for, which is a
    add bp, cx                  ; whole number of clusters; a short final take
    mov ax, cx                  ; is the contract and the loop ends above
    mov cl, 4
    shl ax, cl
    add [op_off], ax
    adc word [op_off+2], 0
    jmp short .chunk
.done:
    ; **A SHORT RUN IS A REFUSAL, and it did not used to be.** The loop above
    ; stops when the file runs out, and wave 2 left the consequence to "the
    ; package's own checks on the parts" - which means every package inventing
    ; a way to tell a claim that was filled from one that was not. The
    ; standard can simply tell: it asked for bytes at a known offset and knows
    ; how many arrived. A truncated .O88 - a bad copy, an interrupted write -
    ; now refuses at load with a message, instead of handing the package
    ; segments into a claim holding whatever the heap had. Wave 6's first
    ; consumer is what found it: C64 was about to grow a hand-written "is the
    ; ROM really there" test that belongs here (docs/plans/completed/O88-MULTISEG-PLAN.md 11).
    mov ax, [op_want]
    or ax, [op_want+2]
    jnz .fail
    push ds
    pop es
    pop bp
    clc
    ret
.fail:
    push ds
    pop es
    pop bp
    stc
    ret

; -----------------------------------------------------------------------------
; op_at - a segment for AX paragraphs into the claim at DX, for NOW
; in:  AX = paragraphs, DX = the claim's segment or selector, BX -> op_wa or
;      op_wb, the window to aim; out: AX = the segment. DX and flags
;      clobbered, every other register kept. op_ata is op_at through op_wa,
;      and op_atb that over the carve ([op_base]); both clobber BX too
;
; THE SUM the walks below always did, asked of the kernel first
; (KERN-MEGA-MEMORY-PLAN MC7): under kern_mega's protected mode DX is a
; selector and DX + AX names some other descriptor, so OSAPI_SEG's SEG_AT
; aims the window at [BX] there instead - 64KB of reach, good until the same
; window is aimed again. Every real-mode kernel REFUSES that verb with every
; register kept, and then the sum is the answer: one far call on a load path
; whose every step is a disk read. Two windows because two walks hold two
; pointers at once, op_unpack's landing and its stream. A window is aimed at
; RAM and not tied to the claim, which is safe because every claim this
; walks is PINNED while it runs: op_movable comes after the load, and a
; fetch's claim is its own until the fetch returns.
;
; NO LDT ENTRY FREE IS CF=0 AND DX=0 from the kernel, the NULL selector, and
; it is REFUSED here with CF=1 and AX = 0 (the window word is 0 then too,
; which is what it held: only a NEW window can fail, a re-aim cannot). It
; used to be returned as the segment, on the belief that a load through it
; faults and writes nothing - and it does not: kern_mega's mega_null0 RUNS an
; access through a null DS or ES as segment 0, so the read, the expansion or
; the scrub through it landed in the interrupt vector table. Every real-mode
; kernel's sum is never 0, so CF=0 there always.
; -----------------------------------------------------------------------------
op_atb:
    mov dx, [op_base]
op_ata:
    mov bx, op_wa
op_at:
    push cx
    mov cx, [bx]                ; the window to re-aim, 0 = a new one
    push bx
    mov bl, SEG_AT
    call OSAPI_SEG              ; DX = the window...
    pop bx
    jnc .made
    add dx, ax                  ; ...or, refused, the sum: a real-mode kernel
.made:
    mov [bx], dx
    xchg ax, dx
    cmp ax, 1                   ; CF = 1 exactly when AX = 0: no LDT entry
    pop cx
    ret
%endif                              ; OP_HAS_READ
%if OP_HAS_COMP && OP_HAS_CARVE
; GATED (SPEC.md 20.12.9): op_unpack - only a table with an OP_COMP row IN THE CARVE can reach it (a lazy one is op_fetch's)

; -----------------------------------------------------------------------------
; op_unpack - walk the run down out of where it was read (SPEC.md 20.12.7)
; out: CF=0; CF=1 = a stream was refused, and a toast has said so
; clobbers: AX, BX, CX, DX, SI, DI, ES, flags
;
; **CALLED ONLY WHEN A ROW IS COMPRESSED**, and it is the whole of what a
; compressed part costs at run time. op_read has put the PACKED run R
; paragraphs up the claim; this walks the rows in order, moving the write
; pointer by roundup16(len) and the read pointer by roundup16(packed), and
; either EXPANDS the row or MOVES it down.
;
; THE GAP IS THE INVARIANT AND IT NEVER CLOSES. At the top of row i the write
; pointer is at sum(len) and the read pointer at R + sum(packed), both over the
; rows already done, so the gap is R - sum(len - packed) - and R was cut as
; (total unpacked - total packed) + OP_MARGIN, so the gap is at its smallest
; at the LAST row and is OP_MARGIN there. Inside one row the decoder's own
; measured margin bounds the dip, and os88pkg.py refuses a part needing more
; than OP_MARGIN. A plain row in between is a forward `rep movsb` down, which
; is safe for the same reason and for the ordinary one as well.
;
; BOTH POINTERS ARE SEGMENTS WITH OFFSET ZERO. Every step is a multiple of 16
; (a granule, SPEC.md 20.12.2), so the walk is paragraph arithmetic and nothing here
; can carry past a segment - which is also what OSAPI_DECOMP wants (DI = 0,
; SPEC.md 20.13.3).
; -----------------------------------------------------------------------------
op_unpack:
    push bp
    mov ax, [op_slack]
    mov cl, 4
    shr ax, cl                  ; the slack is a multiple of 16 (20.12.2)
    mov bp, ax                  ; BP = where the next row LANDS, and
    add ax, [op_rpara]          ; [op_zsrc] where its bytes are NOW - both
    mov [op_zsrc], ax           ; PARAGRAPHS past [op_base], op_at's to load

    mov si, op_table + OP_T_ROWS
    mov cl, [op_t_n]
    xor ch, ch
.one:
    or cx, cx
    jnz .body
    jmp .done
.body:
    cmp word [si+OP_R_OFF], 0
    je .next                    ; scratch: no file bytes and no place in the run
    test byte [si+OP_R_FLAG], OP_LAZY
    jnz .next                   ; not in the run at all - and never compressed
    test byte [si+OP_R_FLAG], OP_XMS
    jz .inrun
    cmp byte [op_xmson], 0
    jne .next                   ; it went above 1MB and op_xload has it
.inrun:
    push cx
    push si
    test byte [si+OP_R_FLAG], OP_COMP
    jz .plain
%if OP_HAS_ZFILL
    test byte [si+OP_R_FLAG], OP_ZFILL
    jnz .zfill                  ; two streams and the zeros round them
%endif

%if OP_HAS_BIG
    ; --- THE SAME WALK IN 32 BITS (SPEC.md 20.12.15) -------------------------
    call op_unpto               ; ES = the landing, BX = the stream
    jc .refuse
    push bx                     ; the stream's segment, for after the lengths
    call op_lenx
    push dx
    push ax                     ; the UNPACKED length...
    call op_pkx
    mov cx, ax                  ; ...and the PACKED one, AH:CX - read here,
    mov ah, dl                  ; where op_table is still DS's
    mov al, [op_table + OP_T_FMT]
    or al, OSAPI_LZ_BIG
    pop dx
    pop bx                      ; BX:DX = the exact output, 32 bits
    pop di
    push ds
    mov ds, di
    xor si, si
    xor di, di
    call OSAPI_DECOMP
.zjoin:
    pop ds
    push ds
    pop es
    jc .refuse
    jmp short .bstep
.plain:                         ; --- or move it down, OP_CHUNK at a time -----
    call op_lenx                ; DX:AX = the bytes still to move
    push bp                     ; the two pointers, which the pieces advance
    push word [op_zsrc]         ; and the step below advances again WHOLE
.pc:
    mov cx, ax
    or dx, dx
    jnz .pfull
    cmp ax, OP_CHUNK
    jbe .pgo
.pfull:
    mov cx, OP_CHUNK
.pgo:
    jcxz .pend
    sub ax, cx
    sbb dx, 0
    push dx
    push ax
    push cx
    call op_unpto               ; ES = the landing, BX = the stream, aimed at
    pop cx                      ; this piece (AX, BX, DX gone)
    jc .prf
    push ds
    push si
    mov ds, bx
    xor si, si
    xor di, di
    cld
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop si
    pop ds
    add bp, OP_CHUNK >> 4
    add word [op_zsrc], OP_CHUNK >> 4
    pop ax
    pop dx
    jmp short .pc
.prf:
    pop ax
    pop dx
    pop word [op_zsrc]
    pop bp
    jmp .refuse
.pend:
    pop word [op_zsrc]
    pop bp
    push ds
    pop es
.bstep:
    pop si
    push si
    call op_pkx                 ; the READ pointer by the packed length...
    call op_gr
    add [op_zsrc], ax
    call op_lenx                ; ...and the landing by the unpacked one, both
    call op_gr                  ; in granules - op_size has already proved
                                ; neither reaches a megabyte; the ADD after
                                ; the arms is both arms'
%else
    call op_unpto               ; ES = the landing, BX = the stream
    jc .refuse                  ; (no window: op_at)
    mov cx, [si+OP_R_ZKB]       ; --- expand it ------------------------------
    mov dx, [si+OP_R_LEN]
    push ds
    mov al, [op_table + OP_T_FMT]   ; THE FORMAT, AND IT IS READ HERE BECAUSE
    xor ah, ah                      ; op_table is OUR data - one instruction
                                    ; later DS is the stream's and this byte is
                                    ; unreachable. The first version banked the
                                    ; source SEGMENT in AX instead and handed
                                    ; the decoder its low half as the format,
                                    ; which refused every stream: `A part will
                                    ; not unpack` on a package whose bytes,
                                    ; lengths and pointers were all correct
    mov ds, bx
    xor si, si                  ; DS:SI is the stream, at the base of where the
    xor di, di                  ; read put it - **and DI = 0**, which is the
    xor bx, bx                  ; contract (SPEC.md 20.13.3). BX:DX is the
                                ; 32-bit expected output and a part is 16 bits
    call OSAPI_DECOMP           ; by os88pkg.py, so the high word is zero
.zjoin:                         ; ...and an OP_ZFILL row leaves through here
    pop ds
    push ds
    pop es
    jc .refuse
    pop si
    push si
    mov ax, [si+OP_R_ZKB]       ; the READ pointer moves by the PACKED length
    jmp short .step
.plain:                         ; --- or move it down, which is the same walk -
    call op_unpto               ; ES = the landing, BX = the stream
    jc .refuse
    mov cx, [si+OP_R_LEN]
    push ds
    mov ds, bx
    xor si, si
    xor di, di
    cld
    rep movsb
    pop ds
    push ds
    pop es
    pop si
    push si
    mov ax, [si+OP_R_LEN]
.step:
    add ax, OP_GRAN - 1         ; both pointers step by whole GRANULES, which
    and ax, -OP_GRAN            ; is the granularity a part is laid out on
    mov cl, 4
    shr ax, cl                  ; ...as paragraphs
    add [op_zsrc], ax
    mov ax, [si+OP_R_LEN]       ; ...and the landing pointer by the UNPACKED
    add ax, OP_GRAN - 1         ; length, rounded the same way
    and ax, -OP_GRAN
    mov cl, 4
    shr ax, cl
%endif                              ; OP_HAS_BIG
    add bp, ax
    pop si
    pop cx
.next:
    add si, OP_ROW
    dec cx
    jmp .one
.done:
    pop bp
    clc
    ret
.refuse:
    pop si
    pop cx
    pop bp
    mov si, op_s_zbad
    jmp op_say
%if OP_HAS_ZFILL

; --- an OP_ZFILL row: TWO streams, and zeros round them (SPEC.md 20.12.7.5) --
; The stored part is a head and two streams, and every byte of the row the two
; do not write is ZERO - so a bss, or a hole the package fills itself, costs
; neither the disk nor a decoder writing it out one match at a time:
;
;     +0 S1   bytes the first stream writes, at the row's offset 0
;     +2 P1   ...its packed length
;     +4 B    where the second one starts writing: a multiple of 16, >= S1
;     +6 S2   bytes it writes
;     +8      stream 1, then stream 2 (zkb - 8 - P1 bytes)
;
; TWO and not one, because DOS.O88's part 0 is the shape it is for: a header,
; then the core's 18,910-byte slot, then the program, then its bss - so the
; zeros are a HOLE and a TAIL, and a row that could only drop a tail would
; still ship and decode the hole (SPEC.md 96.44.17). The second stream needs
; a window of its own: OSAPI_DECOMP takes DI = 0, so it lands on a paragraph.
;
; THE HEAD IS FILE DATA, so what it says is held to the row before a byte is
; written: B and S2 inside `len`, S1 at or below B. OSAPI_DECOMP never writes
; past what it is told, so those three are what keep every write inside the
; row. P1 is not checked - a wrong one is a wrong READ, which the decoder
; refuses. Where stream 2 may begin without the fill under it overrunning its
; input is os88pkg.py's to prove (B + P2 <= len, SPEC.md 20.12.7.5).
;
; IT LEAVES BY THE PLAIN STREAM'S OWN EXIT (.zjoin), with the stack that path
; has there and CF its answer.
.zfill:
    call op_unpto               ; ES = the landing, BX = the stream
    jc .refuse                  ; (no window: op_at)
    push ds                     ; [bp+14] ours
    push bp                     ; [bp+12] the landing's paragraph
    mov ax, [si+OP_R_LEN]
    mov cx, [si+OP_R_ZKB]
    mov dl, [op_table + OP_T_FMT]
    mov ds, bx
    xor si, si                  ; DS:SI = the head
    mov bx, [si+4]              ; BX = B
    sub ax, bx
    jb .zbad                    ; B past the row
    sub ax, [si+6]
    jb .zbad                    ; S2 past what is left of it
    cmp bx, [si]
    jb .zbad                    ; S1 past B
    sub cx, [si+2]
    sub cx, 8                   ; CX = P2
    ; **THE HEAD IS READ ONCE, HERE, AND BANKED.** It is the first eight
    ; bytes of the PACKED row, and the row is expanded IN PLACE: stream 1's
    ; output runs up from the landing and may pass the head - which the
    ; in-place rule allows, the head being consumed before the stream it
    ; heads. Read again after stream 1, as it was, the head of a row whose
    ; landing sits close under its packed bytes is stream 1's own output: a
    ; second ZFILL row in one carve is exactly that shape (DOS.O88's window,
    ; SPEC.md 96.44.19), and it expanded stream 2 to the wrong length at the
    ; wrong place and ran into the rubble.
    push word [si+2]            ; [bp+10] P1
    push word [si+6]            ; [bp+8]  S2
    push bx                     ; [bp+6]  B
    push ax                     ; [bp+4] the TAIL: len - B - S2
    push dx                     ; [bp+2] the format, in DL
    push cx                     ; [bp]   P2
    mov bp, sp
    mov dx, [si]
    mov cx, [si+2]
    call .zdec                  ; stream 1, at the row's base
    jc .zout
    mov cx, [bp+6]
    sub cx, di
    call .zero                  ; [S1, B) is zero
    mov ax, [bp+6]              ; ...and stream 2 lands at B, through the
    mov cl, 4                   ; landing's window aimed there: OSAPI_DECOMP
    shr ax, cl                  ; takes DI = 0, so it starts on a paragraph
    add ax, [bp+12]
    push ds
    mov ds, [bp+14]             ; op_atb wants OUR DS
    call op_atb                 ; AX = the window (BX, DX gone)
    pop ds
    mov es, ax
    mov dx, [bp+8]
    mov si, [bp+10]
    add si, 8                   ; stream 2 follows the head and stream 1
    mov cx, [bp]
    call .zdec1
    jc .zout
    mov cx, [bp+4]
    call .zero                  ; [B + S2, len) is zero, and CF = 0
.zout:
    lea sp, [bp+12]             ; the six words, CF kept (lea sets no flag)
.zbad:
    pop bp
    jmp .zjoin
; .zdec: CX packed bytes at DS:8 -> DX bytes at ES:0; .zdec1 takes SI as given
.zdec:
    mov si, 8
.zdec1:
    mov al, [bp+2]
    xor di, di
    xor bx, bx
    call OSAPI_DECOMP           ; DS, ES and BP come back (SPEC.md 20.13.3)
    ret
; .zero: CX zero bytes at ES:DI, in words; CF = 0. Clobbers AX, CX, DI
.zero:
    xor ax, ax
    shr cx, 1
    rep stosw
    adc cx, cx                  ; ...the odd byte, and CF = 0 after it
    rep stosb
    ret
%endif

; op_unpto - ES = op_unpack's landing (BP) and BX = its stream ([op_zsrc]),
; each through a window of its own; CF=1 = no window (op_at). Clobbers AX,
; BX, DX, flags, and ES only when CF=0
op_unpto:
    mov ax, bp
    call op_atb
    jc .r
    mov es, ax
    mov ax, [op_zsrc]
    mov dx, [op_base]
    mov bx, op_wb
    call op_at
    mov bx, ax
.r:
    ret
%endif                              ; OP_HAS_COMP
%if OP_HAS_XMS
; GATED (SPEC.md 20.12.9): op_xload and op_lin - only a table with an OP_XMS row can reach them

; -----------------------------------------------------------------------------
; op_xload - the OP_XMS span, in ONE block above 1MB (SPEC.md 20.12.4)
; out: CF=0 and [op_xlin] = the block's 32-bit linear base; CF=1 = it could
;      not be had, and nothing above 1MB is left claimed
; clobbers: AX, BX, CX, DX, SI, DI, ES, flags
;
; ONE BLOCK FOR THE WHOLE SPAN, and each part's base is an offset inside it.
; That is the SDK's own advice - "the table is small, so take one big block
; and subdivide it yourself rather than many" - and it is the carve's argument
; one address space along: os88pkg.py lays the OP_XMS parts contiguously after
; the conventional ones, so contiguous in the file is contiguous up there.
;
; THE LOADER CANNOT READ A FILE INTO EXTENDED MEMORY, so the bytes go through
; a TRANSIENT conventional claim: read a chunk, copy it up, and give the claim
; back. A machine that cannot spare the staging buffer cannot load the part
; either - the fallback claim would be the whole part, which is bigger - so
; the XMS path never SAVES a machine that is already full at load time. It
; saves the machine afterwards, which is the point.
;
; THE BLOCK IS STAMPED WITH THIS INSTANCE and force-freed at close, because
; the loader brackets the entry call with the instance's stamp (SPEC.md
; 41.5.1) - so a package claiming from its entry proc is attributed to itself,
; and ld_unreserve sweeps it if the entry then refuses. Nothing here is owed
; to teardown.
; -----------------------------------------------------------------------------
op_xload:
    mov word [op_xlin], 0
    mov word [op_xlin+2], 0
    cmp word [op_xsecs], 0
    je .none

    mov ax, [op_xmskb]          ; --- the block, in one ask ------------------
    mov dx, ax
    mov cl, 10
    shl ax, cl
    mov cl, 6
    shr dx, cl                  ; DX:AX = KB * 1024, the high half being KB>>6
    call OSAPI_XMEM_ALLOC       ; out DX:AX = the 32-bit linear base
    jc .no
    mov [op_xlin], ax
    mov [op_xlin+2], dx
    mov [op_xcur], ax           ; the climb starts at the base and walks; the
    mov [op_xcur+2], dx         ; base itself never moves

    ; --- where the read starts, and the head slack it lands past ------------
    ; The same arithmetic op_claim does, for the same reason: a read may only
    ; BEGIN on a cluster boundary and the span begins on a 16-byte one.
    mov ax, [op_xoff]
    mov dx, ax
    mov cl, OP_GSH
    shl ax, cl
    mov cl, 16 - OP_GSH
    shr dx, cl                  ; DX:AX = the span's byte offset, in 32 bits
    mov bx, [op_clb]
    dec bx
    and bx, ax
    mov [op_xslack], bx
    sub ax, bx
    sbb dx, 0
    mov [op_xrd], ax
    mov [op_xrd+2], dx

    mov ax, [op_xsecs]          ; the span's bytes...
    mov cl, OP_GSH
    shl ax, cl
    mov [op_xleft], ax          ; ...still to copy UP
    add ax, bx                  ; ...and to READ, with the slack in front
    jc .free
    mov dx, [op_clb]
    dec dx
    add ax, dx
    jc .free
    not dx
    and ax, dx                  ; rounded to whole clusters, the slot's other
    mov [op_xneed], ax          ; precondition

    mov ax, OP_CHUNK            ; --- the staging claim ----------------------
    cmp ax, [op_xneed]
    jbe .stage
    mov ax, [op_xneed]          ; a small span needs no 32KB buffer, and
.stage:                         ; op_xneed is already a cluster multiple
    mov [op_xcap], ax
    mov cl, 4                   ; ...in PARAGRAPHS, exact: whole clusters are
    shr ax, cl                  ; whole sectors, so OSAPI_MEM_P's granule
    xor cx, cx                  ; rounding adds nothing to it where the KB
    mov bl, MEMP_CLAIM + MEMP_CONV ; door rounded a 512-byte cluster's buffer up
    call OSAPI_MEM_P            ; to 1KB. CONVENTIONAL on every kernel, as a
    jc .free                    ; buffer a disk read lands in should be
    mov [op_xstg], dx

.chunk:
    cmp word [op_xleft], 0
    je .fin
    mov cx, [op_xcap]           ; read one bufferful, cluster-aligned
    mov es, [op_xstg]
    xor bx, bx
    mov si, op_name
    mov ax, [op_xrd]
    mov dx, [op_xrd+2]
    mov di, op_rcur
    call os88_rseq
    jc .drop
    mov bx, ax
    or bx, dx
    jz .drop                    ; past the end with [op_xleft] still owed: a
                                ; TRUNCATED file, and SPEC.md 20.12.4 says the
                                ; standard refuses it - the same answer op_read
                                ; gives a short carve. It used to be `.fin`,
                                ; a success with a half-filled block

    mov si, [op_xslack]         ; ...and up it goes. The slack is only in
    mov word [op_xslack], 0     ; front of the FIRST chunk
    mov cx, [op_xcap]
    sub cx, si                  ; CX = the real bytes in this bufferful
    cmp cx, [op_xleft]
    jbe .even
    mov cx, [op_xleft]
.even:
    sub [op_xleft], cx
    inc cx                      ; OSAPI_XMEM_COPY wants an EVEN count and a
    and cl, 0xFE                ; span's last chunk need not be one. The
                                ; buffer holds whole CLUSTERS, so the extra
                                ; byte is inside it, and the block is rounded
                                ; to KB, so it lands inside that too
    mov es, [op_xstg]
    mov ax, [op_xcur]
    mov dx, [op_xcur+2]
    push cx
    xor di, di                  ; 0 = conventional -> extended
    call OSAPI_XMEM_COPY
    pop cx
    jc .drop

    add [op_xcur], cx           ; the linear cursor walks with it...
    adc word [op_xcur+2], 0
    mov ax, [op_xcap]           ; ...and the file cursor by a whole bufferful,
    add [op_xrd], ax            ; because that is what a cluster-aligned
    adc word [op_xrd+2], 0      ; resume point has to be
    jmp .chunk

.fin:
    push ds                     ; ES OFF THE BUFFER FIRST: the loop above left
    pop es                      ; it there, and an X cell RESTORES the
                                ; caller's ES on the way out - under kern_mega
                                ; a selector the free just released, so every
                                ; climb cost a #GP fixup (tests/pxsmega.py's
                                ; launch, 0060:0513 = api_x.done's pop es)
    mov dx, [op_xstg]           ; the buffer was always transient: it exists
    call OSAPI_MEM_FREE         ; for the length of one span's climb
.none:
    clc
    ret
.drop:
    push ds                     ; (the same: ES is still the buffer)
    pop es
    mov dx, [op_xstg]
    call OSAPI_MEM_FREE
.free:
    mov ax, [op_xlin]           ; give the block back: a package that refuses
    mov dx, [op_xlin+2]         ; must leave nothing above 1MB either, and
    or ax, dx                   ; ld_unreserve would only sweep it on an
    jz .no                      ; ABORT - this path may be a soft failure
    mov ax, [op_xlin]
    mov dx, [op_xlin+2]
    call OSAPI_XMEM_FREE
.no:
    mov word [op_xlin], 0
    mov word [op_xlin+2], 0
    stc
    ret

; -----------------------------------------------------------------------------
; op_lin - the OSAPI_XMEM_ALLOC TOKEN of part AL, when it went above 1MB:
;      the block's token plus the part's offset, for OSAPI_XMEM_COPY. It is
;      the part's linear base on a real-mode kernel and NOT on kern_mega in
;      protected mode, where the block moves (SPEC.md 50.6.10)
; in:  AL = the part index
; out: DX:AX = its token, 0:0 = it is not up there (which is every
;      tier-0 machine, and then op_seg answers instead)
; clobbers: AX, DX (the outputs), flags
; -----------------------------------------------------------------------------
op_lin:
    push bx
    push cx
    push si
    xor ah, ah
    cmp al, [op_t_n]
    jae .none
    cmp byte [op_xmson], 0
    je .none
    call op_row
    test byte [si+OP_R_FLAG], OP_XMS
    jz .none
    mov bx, [si+OP_R_OFF]
    or bx, bx
    jz .none
    sub bx, [op_xoff]           ; granules into the span...
    mov ax, bx
    mov cl, OP_GSH
    xor dx, dx
    shl ax, cl
    mov cl, 16 - OP_GSH
    shr bx, cl
    mov dx, bx                  ; ...as a 32-bit byte offset
    add ax, [op_xlin]
    adc dx, [op_xlin+2]
    jmp short .out
.none:
    xor ax, ax
    xor dx, dx
.out:
    pop si
    pop cx
    pop bx
    ret
%endif                              ; OP_HAS_XMS

; -----------------------------------------------------------------------------
; op_seg - the base segment of part AL
; in:  AL = the part index
; out: AX = its segment, 0 = it is not there
; clobbers: AX (the output), flags
; -----------------------------------------------------------------------------
op_seg:
    push bx
    push cx
    push dx
    push si
    xor ah, ah
    cmp al, [op_t_n]
    jae .none
    call op_row                 ; SI -> the row, AX preserved
%if OP_HAS_LAZY
    test byte [si+OP_R_FLAG], OP_LAZY
    jz .notlazy
    xor ax, ax                  ; A LAZY ROW BANKS ITS SEGMENT IN ITS OWN zkb
    test byte [si+OP_R_FLAG], OP_FETCHED    ; WORD - but only once OP_FETCHED
    jz .out                                 ; says so (SPEC.md 20.12.7.4).
    mov ax, [si+OP_R_ZKB]                   ; Before that the word is the
    jmp .out                                ; PACKED LENGTH on a compressed row
                                ; and zero on a plain one, so `non-zero` is not
                                ; the question. The
                                ; jump is NEAR: 20.12.7's walk went in below
                                ; and .out is past it. The
                                ; table is in the image, which is this
                                ; instance's own RAM, so it is per-instance
                                ; state that costs no bss and needs no second
                                ; array indexed in step with the rows; zkb is
                                ; free because os88pkg.py refuses OP_LAZY on a
                                ; scratch part, which is the rule that makes
                                ; the word available (SPEC.md 20.12.4)
.notlazy:
%endif
%if OP_HAS_CARVE                    ; ...and with no carve every row is lazy
%if OP_HAS_XMS
    test byte [si+OP_R_FLAG], OP_XMS
    jz .conv
    cmp byte [op_xmson], 0
    jne .none                   ; it went ABOVE 1MB: op_lin is what answers,
                                ; and a segment for it does not exist
.conv:
%endif
    mov bx, [si+OP_R_OFF]
    or bx, bx
%if OP_HAS_ZERO
    jz .scratch                 ; no file bytes: it is in the scratch area
%else
    jz .none                    ; no file bytes and no scratch part declared:
                                ; os88pkg.py gives every filed row an offset,
                                ; so this cannot be a row of ours
%endif

%if OP_HAS_COMP
    cmp byte [op_zn], 0
    jne .zwalk                  ; a compressed row is in the table, so the
                                ; claim is NOT the disk's layout any more
%endif

    mov ax, bx                  ; --- a filed part: inside the carved run ----
    sub ax, [op_first]          ; granules past the run's start, which
                                ; are paragraphs (SPEC.md 20.12.2)
    mov dx, [op_slack]
    mov cl, 4
    shr dx, cl                  ; the head slack in paragraphs - exact, because
    add ax, dx                  ; it is a multiple of 16 (SPEC.md 20.12.2)
    call op_sub                 ; ...and AX paragraphs into the carve
    jmp .out

%if OP_HAS_COMP
    ; --- ...or the UNPACKED layout, which op_unpack laid down (20.12.7) -----
    ; The arithmetic above reads the DISK's layout - part i sits where its own
    ; granules sit - and that is exactly what compressing one breaks. So this
    ; walks the rows instead and accumulates roundup16(len), which is where
    ; op_unpack put each of them. **It answers the same address as the
    ; arithmetic above when nothing is compressed** - the packer lays part i at
    ; roundup16(len) past part i-1, so the sum IS (off - first) * 16 - which
    ; is why the fast path can stay and why a package with no compressed part
    ; is untouched.
.zwalk:
    push ax                     ; AL = the index we are placing
    mov dx, [op_slack]
    mov cl, 4
    shr dx, cl                  ; DX = paragraphs from the base, running
    xor bx, bx                  ; BX = the row we are stepping over
.zw:
    cmp bl, al
    jae .zfound
    push ax
    mov ax, bx
    call op_row                 ; SI -> row BX
    pop ax
    cmp word [si+OP_R_OFF], 0
    je .zwnext                  ; scratch: not in the run
    test byte [si+OP_R_FLAG], OP_LAZY
    jnz .zwnext                 ; not in the run either
    test byte [si+OP_R_FLAG], OP_XMS
    jz .zwadd
    cmp byte [op_xmson], 0
    jne .zwnext                 ; it went above 1MB
.zwadd:
    push ax
%if OP_HAS_BIG
    push dx
    call op_lenx                ; the UNPACKED length, 20 bits (20.12.15)
    call op_gr
    pop dx
%else
    mov ax, [si+OP_R_LEN]       ; the UNPACKED length, rounded to a granule
    add ax, OP_GRAN - 1
    and ax, -OP_GRAN
    mov cl, 4
    shr ax, cl
%endif
    add dx, ax
    pop ax
.zwnext:
    inc bx
    jmp short .zw
.zfound:
    pop ax
    mov ax, dx
    call op_sub
    jmp short .out
%endif

%if OP_HAS_ZERO
.scratch:                       ; --- scratch: after the run, in TABLE order --
    ; It is walked rather than banked because the answer depends on which
    ; OPTIONAL parts were granted, and that is one byte the caller can also
    ; read (op_optok) rather than a second table nobody maintains.
%if OP_HAS_OPT
    test byte [si+OP_R_FLAG], OP_OPT
    jz .place
    cmp byte [op_optok], 0
    je .none                    ; refused, and the package carries on without
                                ; it - which is what OP_OPT is (SPEC.md 47)
%endif
.place:
    xor dx, dx                  ; DX = the KB of scratch laid down before it
    push ax
    xor bx, bx                  ; BX = the index we are placing
.walk:
    cmp bl, al
    jae .found
    push ax
    mov ax, bx
    call op_row
    pop ax
    cmp word [si+OP_R_OFF], 0
    jne .wnext                  ; filed: it is not in this area
%if OP_HAS_OPT
    test byte [si+OP_R_FLAG], OP_OPT
    jz .wadd
    cmp byte [op_optok], 0
    je .wnext                   ; refused: it takes up no room
.wadd:
%endif
    add dx, [si+OP_R_ZKB]
.wnext:
    inc bx
    jmp short .walk
.found:
    pop ax
    mov ax, dx
    mov cl, 6
    shl ax, cl                  ; KB -> paragraphs (1KB = 64 of them)...
    add ax, [op_runp]           ; ...past the run, which op_claim counted in
    call op_sub                 ; paragraphs and not in KB (SPEC.md 50.3.7)
    jmp short .out
%endif                          ; OP_HAS_ZERO - the scratch area
%endif                          ; OP_HAS_CARVE
.none:
    xor ax, ax
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

%if OP_HAS_CARVE
; -----------------------------------------------------------------------------
; op_sub - AX paragraphs into the carve, as op_seg answers them ([op_subv])
; in:  AX = paragraphs past [op_base]; out: AX = the answer; flags clobbered
;
; THE SUM, asked of the kernel (OSAPI_SEG's SEG_SUB, or SEG_SUBC for
; op_cseg's pair): every real-mode kernel answers [op_base] + AX, and
; kern_mega's protected mode, where the carve is a selector and adding
; paragraphs to one names some other descriptor (KERN-MEGA-MEMORY-PLAN MC7),
; bases a SUB selector at that paragraph - the same one every time it is
; asked, moving with the carve and freed with it. A refusal (no LDT entry) is
; 0, op_seg's "not there" - which a caller that knows its part IS there does
; not test, and a use of the null selector does not fault: kern_mega's
; mega_null0 completes it as segment 0, the interrupt vector table. So
; op_load asks every part once (op_subpre) and refuses the launch there;
; after that each ask is the same window asked again - the carve's base and
; end never change, a move rebasing the descriptor with it - which the kernel
; answers from the entry it made. op_cseg's pairs are not asked ahead: a far
; call through 0 loads CS, which is a #GP the kernel closes the package for.
; -----------------------------------------------------------------------------
op_sub:
    test byte [op_subv], OP_SUBV_RAW
    jz .seg
    inc ax                      ; paragraphs + 1: 0 is still "not there"
    ret
.seg:
    push bx
    push cx
    push dx
    mov dx, [op_base]
    mov bl, SEG_SUB
    add bl, [op_subv]
    xor cx, cx                  ; to the carve's end, 64KB at most
    call OSAPI_SEG
    xchg ax, dx
    jnc .ok
    xor ax, ax
.ok:
    pop dx
    pop cx
    pop bx
    ret

; op_subpre - op_load's last step: op_seg asked for every part, each part in
; the carve's answer checked against its RAW one (op_subv) - a part placed
; there whose segment comes back 0 was refused (op_sub). out: CF=1 one was;
; clobbers AX, CX, DX, flags. A real-mode kernel answers every one
op_subpre:
    xor cx, cx                  ; CL = the part
.p:
    cmp cl, [op_t_n]
    jae .ok
    mov al, cl
    mov byte [op_subv], OP_SUBV_RAW
    call op_seg                 ; AX = paragraphs + 1, 0 = not in the carve
    mov byte [op_subv], 0
    xchg ax, dx
    mov al, cl
    call op_seg                 ; AX = its segment, 0 = not there
    or dx, dx
    jz .n
    or ax, ax
    jz .no
.n:
    inc cx
    jmp short .p
.ok:
    clc
    ret
.no:
    stc
    ret
%endif

%ifdef OP_WANT_CSEG
; -----------------------------------------------------------------------------
; op_cseg - the selector to FAR CALL part AL's code through
; in:  AL = the part index
; out: AX = the selector, 0 = it is not there
; clobbers: AX (the output), flags
;
; op_seg is the part's DATA segment, and stays the one to read it through. On
; every real-mode kernel the two are the same word. Under kern_mega (CPU_F_PM)
; a far call through the data segment is #GP and the kernel completes it with
; mega_gpfix, a fault per transfer, so this hands back the claim's CODE alias
; instead (os88api.inc OS88_CODESEL, docs/plans/KERN-MEGA-PLAN.md M4). A part's
; segment is on the paragraph grid because the carve is (SPEC.md 20.12.2), which
; is what makes the alias exist. Ask at the moment the vector is BUILT, after
; any fetch or move - like op_seg's, the answer is true of this instant.
;
; Opt-in - `%define OP_WANT_CSEG` before os88parts.inc - for OP_WANT_READ's
; reason: what decides it is a CALL the package makes, which no row sees, and a
; package that never far-calls a part assembles to the byte it did.
; -----------------------------------------------------------------------------
op_cseg:
    mov byte [op_subv], OP_SUBV_C ; a part in the carve: a code/data PAIR
    call op_seg                 ; under CPU_F_PM (SEG_SUBC), so the code half
    mov byte [op_subv], 0       ; below is DX - 8 as for any claim
    or ax, ax
    jz .out                     ; not there: 0, never the alias of 0
    push bx
    mov bx, ax
    call OSAPI_CPU_INFO         ; AX only (SPEC.md 20.3's slot); any context
    OS88_CODESEL bx, ah
    mov ax, bx
    pop bx
.out:
    ret
%endif                          ; OP_WANT_CSEG

%if OP_HAS_CARVE || OP_HAS_FETCH
; GATED (SPEC.md 20.12.9.4): op_say and the refusals below it - only the carve
; and op_fetch refuse, so a table whose every row is lazy AND OP_SELF (the
; package reads and refuses for itself, SPEC.md 102.10, 105.9.5) reaches
; neither - even one that asked for op_read with OP_WANT_READ

; -----------------------------------------------------------------------------
; op_say - put SI's string up and refuse (module-internal)
; in:  SI = a NUL-terminated string in our segment; out: CF=1
; -----------------------------------------------------------------------------
op_say:
%ifdef OP_HUSH
    cmp word [OP_HUSH], 0       ; HUSHED (SPEC.md 20.12.9.7): the package's
    je .say                     ; word, nonzero, takes the sentence instead -
    mov [OP_HUSH], si           ; an op_fetch inside an fsx bracket, where a
    stc                         ; toast is a drawing slot (SPEC.md 53.7), and
    ret                         ; the package says it after the bracket
.say:
%endif
%ifdef OP_SAYGATE
    cmp byte [OP_SAYGATE], 0    ; a package's byte, nonzero: say NOTHING - an
    jne .quiet                  ; fsx bracket after its mode set, where a toast
%endif                          ; would draw into its framebuffer (SPEC.md 53.7)
    push ds
    pop es                      ; OSAPI_TOAST wants ES:SI (SPEC.md 59)
    xor cx, cx
    call OSAPI_TOAST
%ifdef OP_SAYGATE
.quiet:
%endif
    stc
    ret

; -----------------------------------------------------------------------------
; op_asop - run the near routine at BX as ONE file operation (SPEC.md 12.8.10)
; in:  AX = the paragraphs it will read, 0 = none; BX = the routine
; out: the routine's flags (CF); clobbers BX, CX, DX and whatever it does
;
; ADVISORY, AND IT ENDS ONLY WHAT IT BEGAN. A package already inside a wider
; operation of its own (PixelStein's and WireFleet's entry procs) is refused
; the begin as NESTING, and then this must not end it - so the begin's CF is
; banked and asked, and a 0 total begins nothing: DX:CX = 0 is an END, and
; would end the package's. Every exit of the routine is its one `ret`
;
; `%define OP_NO_FSOP` before os88parts.inc leaves it out, and the two reads
; back on plain calls, for a package with no room for it (WireFleet, at
; APP_MAX_SIZE to the byte) - and a package so built needs no Wire level 7
; on the library's account (SPEC.md 20.12.9.6)
; -----------------------------------------------------------------------------
%ifndef OP_NO_FSOP
op_asop:
    or ax, ax
    jz .bare
    mov cx, 16
    mul cx
    xchg ax, cx                 ; DX:CX = the bytes
    call OSAPI_FS_OP            ; CF = 0: ours to end
    pushf
    call bx
    pop bx                      ; the begin's flags; the routine's CF stands
    pushf
    shr bl, 1                   ; CF = the begin was refused
    jc .kept
    xor cx, cx
    mov dx, cx
    call OSAPI_FS_OP            ; the end
.kept:
    popf
    ret
.bare:
    jmp bx
%endif                              ; OP_NO_FSOP
%endif                              ; OP_HAS_CARVE || OP_HAS_FETCH

%if OP_HAS_READ
; -----------------------------------------------------------------------------
; op_clbget - this volume's bytes per cluster, asked AT MOST ONCE
; out: CF=0 and [op_clb] filled; CF=1 = the volume would not answer
; clobbers: AX, flags
;
; OSAPI_FILE_DFREE is not free - it counts every entry in the resident FAT
; snapshot, about 105 ms on a 20MB hard disk (SPEC.md 18.4.5) - so the answer
; is cached and asked for only when something is actually going to be read.
; op_load skips it entirely for a table of nothing but scratch, and op_fetch
; is why it cannot simply live there: a package whose parts are ALL lazy has
; no carve, so nothing has asked the volume anything by the time the first
; fetch needs the alignment.
; -----------------------------------------------------------------------------
op_clbget:
    mov ax, [op_clb]
    or ax, ax
    jnz .have
    push bx
    push cx
    call OSAPI_FILE_DFREE       ; out BX = SECTORS per cluster
    jc .no
    or bx, bx
    jz .no
    mov ax, bx
    mov cl, 9
    shl ax, cl                  ; ...and this is BYTES per cluster
    mov [op_clb], ax
    pop cx
    pop bx
.have:
    clc
    ret
.no:
    pop cx
    pop bx
    stc
    ret
%endif                              ; OP_HAS_READ
%if OP_HAS_FETCH
; GATED (SPEC.md 20.12.9, 20.12.9.1): op_lazyp, op_lazyok, op_fetch and op_drop - the whole lazy surface, and the last three are public entry points a table with no lazy row THE STANDARD fetches has nothing to call. A row marked OP_SELF is one the package reads for itself, and a table whose every lazy row is one carries none of this
;
; **AND INSIDE IT, EACH KIND OF LAZY ROW PAYS FOR ITS OWN ARM.** OP_HAS_ZLAZY
; is a compressed lazy row and OP_HAS_PLAZY a plain one; a table with only one
; kind assembles that kind's arm and no test between them. The two macros
; below are the two places the arms meet.

; OP_RDLEN - AX = the bytes a fetch of row SI READS: the PACKED length on a
; compressed row and `len` on a plain one (SPEC.md 20.12.7.4)
%macro OP_RDLEN 0
  %if OP_HAS_ZLAZY && OP_HAS_PLAZY
    mov ax, [si+OP_R_LEN]
    test byte [si+OP_R_FLAG], OP_COMP
    jz %%rd
    mov ax, [si+OP_R_ZKB]
%%rd:
  %elif OP_HAS_ZLAZY
    mov ax, [si+OP_R_ZKB]
  %else
    mov ax, [si+OP_R_LEN]
  %endif
%endmacro

; OP_JPLAIN label - to `label` if row SI is PLAIN, and nothing at all unless
; the table has rows of both kinds
%macro OP_JPLAIN 1
  %if OP_HAS_ZLAZY && OP_HAS_PLAZY
    test byte [si+OP_R_FLAG], OP_COMP
    jz %1
  %endif
%endmacro

; OP_UNCLAIM - a refused fetch gives back what it took: the claim at DX, or on
; a table with an arena (SPEC.md 20.12.16) op_unclaim, which tells the two apart
%macro OP_UNCLAIM 0
  %if OP_HAS_ARENA
    call op_unclaim
  %else
    call OSAPI_MEM_FREE
  %endif
%endmacro

; -----------------------------------------------------------------------------
; op_lazyp - what the row at SI would cost to fetch, in PARAGRAPHS
; in:  SI -> the row, [op_clb] filled (op_clbget)
; out: AX = paragraphs; CF=1 = it cannot be expressed in a word
; clobbers: AX, flags
;
; The READ's share, slack included, exactly as op_claim computes the carve's:
; the read starts at the cluster at or below the part and those bytes land in
; front of it (SPEC.md 20.12.2). For a COMPRESSED row it is R plus the read of
; the PACKED length, which op_claim's arithmetic for the carve is too: the
; claim op_fetch makes, the answer op_lazyok gives, and a package pricing a
; fetch ahead of time are the one figure - Pixelstein, 1942 and WireFleet
; price theirs with it against MEMP_AVAIL.
;
; IN PARAGRAPHS since OSAPI_MEM_P (SPEC.md 50.3.7), the unit the claim is made
; in - and the figure is a whole number of sectors (the read is clusters, R
; sectors), so the granule's rounding adds nothing to it, where the KB it used
; to answer added up to half a KB a fetch. It was op_lazykb, and the NAME
; changed with the unit: a package still asking the old one fails to
; assemble, where a figure 64 times what it expected, compared against
; OSAPI_MEM_AVAIL's KB, would have refused every fetch quietly.
; -----------------------------------------------------------------------------
op_lazyp:
    push bx
    push cx
    push dx
    mov ax, [si+OP_R_OFF]       ; the part's byte offset, in 32 bits - though
    mov cl, OP_GSH              ; only the low half matters below, because the
    shl ax, cl                  ; slack is an AND with a cluster mask
    mov bx, [op_clb]
    dec bx
    and bx, ax                  ; BX = the head slack: a cluster size is a
                                ; power of two
%if OP_HAS_BIG
    call op_pkx                 ; the read in 32 bits (SPEC.md 20.12.15)...
    add ax, bx
    adc dx, 0
    mov bx, [op_clb]
    dec bx
    add ax, bx
    adc dx, 0
    not bx
    and ax, bx                  ; ...rounded to whole clusters...
    call op_gr                  ; ...in paragraphs, refused past a word
    jc .no
%else
    OP_RDLEN                    ; a COMPRESSED row reads its packed length...
    add ax, bx
    jc .no
    mov dx, [op_clb]
    dec dx
    add ax, dx
    jc .no
    not dx
    and ax, dx                  ; ...rounded to whole clusters, the slot's
    mov cl, 4                   ; other precondition: the READ, in paragraphs
    shr ax, cl
%endif
%if OP_HAS_ZLAZY
    OP_JPLAIN .para
    mov dx, ax                  ; ...and R paragraphs UP the claim, which is
    call op_zrpara              ; where it lands (SPEC.md 20.12.7.4). R + the
    add ax, dx                  ; read covers the expanded part as well: R is
    jc .no                      ; at least len - packed, so `len` from the
.para:                          ; claim's base, which is where op_fetch
                                ; expands it (88.10.4.1), ends inside it
%endif
    db 0xA8                     ; test al, imm8: CF = 0, and the stc is its
.no:                            ; operand - one tail for both answers, four
    stc                         ; bytes, which pay for op_at's null test
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; op_lazyok - could part AL be had RIGHT NOW? (SPEC.md 20.12.4)
; in:  AL = the index
; out: CF=0 it would fit; CF=1 it would not, or it is not a lazy part
; clobbers: AX, flags
;
; A QUESTION, AND A QUESTION COSTS NOTHING. It exists because SPEC.md 47 says
; grey a FACT and never a guess: a package with a lazy part behind a menu item
; must be able to grey that item BEFORE the user picks it, and the only honest
; alternative is to let them pick it and answer with a toast. It asks
; MEMP_AVAIL rather than trying the claim, for op_load's reason - a claim that
; is going to be given back is a claim somebody else could have had, and
; mem_claim sheds every purgeable cache before it refuses one (SPEC.md 50.6.2).
;
; It is a fact about THIS INSTANT and nothing more: between this and op_fetch
; the heap can move, so op_fetch refuses for itself and does not trust it.
;
; `%define OP_NO_LAZYOK` before os88parts.inc leaves it out, for a package that
; fetches but never ASKS first - a loader whose lazy part is fetched once at
; launch, where the toast op_fetch gives is the answer (SPEC.md 20.12.9.2).
; The default emits it, so every package that does not say so is unchanged.
; -----------------------------------------------------------------------------
%ifndef OP_NO_LAZYOK
op_lazyok:
    push bx
    push cx
    push dx
    push si
    xor ah, ah
    cmp al, [op_t_n]
    jae .no
    call op_row
    test byte [si+OP_R_FLAG], OP_LAZY
    jz .no
%if OP_HAS_ZLAZY
    cmp word [si+OP_R_ZKB], OP_SPENT    ; dropped and unfetchable - the packed
    je .no                              ; length is gone (SPEC.md 20.12.7.4)
%endif
    test byte [si+OP_R_FLAG], OP_FETCHED
    jnz .yes                    ; already here, and having it costs nothing
    call op_clbget
    jc .no
    call op_lazyp               ; paragraphs, the unit MEMP_AVAIL answers in
    jc .no
    push ax                     ; ...BANKED, because MEMP_AVAIL answers in
    mov bl, MEMP_AVAIL          ; TWO registers - AX the largest claim and BX
    call OSAPI_MEM_P            ; the total free - so a wanted figure left in
    pop bx                      ; BX is compared against a number that is >=
    cmp ax, bx                  ; it by construction, and this refuses every
    jb .no                      ; time the heap holds more than one free block
.yes:
    db 0xA8                     ; test al, imm8: CF = 0 over the stc (op_lazyp)
.no:
    stc
    pop si
    pop dx
    pop cx
    pop bx
    ret
%endif                              ; OP_NO_LAZYOK

; -----------------------------------------------------------------------------
; op_fetch - claim and read part AL, now (SPEC.md 20.12.4)
; in:  AL = the index of an OP_LAZY part
; out: CF=0 and op_seg answers for it; CF=1 = it could not be had, and a toast
;      has said why
; clobbers: AX, BX, CX, DX, SI, DI, ES, flags
;
; IDEMPOTENT: a part that is already here answers CF=0 having done nothing, so
; a caller that cannot remember whether it fetched need not.
;
; ONE CLAIM PER LAZY PART, and that is what lazy costs. The carve is one claim
; for every eager part because MEM_OWNER_MAX is 8 per owner word (SPEC.md 50),
; and a lazy part cannot be in it - not reading it is the whole point - so
; each one that is HERE spends a slot of that eight. op_drop gives the slot
; back, which is what makes lazy a saving rather than a postponement.
;
; UI TASK ONLY, like op_load and for the same reason: it reads a disk and
; claims memory, and SPEC.md 20.6 rule 7 forbids a worker both. A window
; callback qualifies; a worker does not.
; -----------------------------------------------------------------------------
op_fetch:
    push ds
    pop es                      ; ES is ours: every slot below that takes
                                ; ES:SI or ES:BX means OUR buffer
    xor ah, ah
    cmp al, [op_t_n]
    jae .bad
    call op_row                 ; SI -> the row, AX preserved
    test byte [si+OP_R_FLAG], OP_LAZY
    jz .bad                     ; not a lazy part: op_seg already answers for
                                ; it, so asking is a bug and not a refusal
%if OP_HAS_ZLAZY
    cmp word [si+OP_R_ZKB], OP_SPENT    ; dropped: the word that held its
    je .spent                           ; packed length is where the segment
%endif                                  ; went (SPEC.md 20.12.7.4)
    test byte [si+OP_R_FLAG], OP_FETCHED
    jz .get
    clc                         ; already here
    ret
.get:
    call op_clbget
    jc .nodisk
    call op_lazyp               ; AX = the PARAGRAPHS it wants: the slack, and
    jc .toobig                  ; for a COMPRESSED row R + the read, which is
                                ; what it holds while it expands (op_lazyp).
                                ; It was the KB of `len` plus one KB here and
                                ; nothing in op_lazyok, so the question and
                                ; the fetch disagreed - and neither covered
                                ; R plus a whole cluster of read on a volume
                                ; whose clusters are bigger than 1KB
%ifdef OP_WANT_DICT
  %if OP_HAS_BIG == 0
    %error "OP_WANT_DICT moves a fetched row down with op_bmove, which is OP_HAS_BIG's (SPEC.md 20.12.7.7)"
  %endif
    add ax, [op_dpara]          ; ...and a DICTIONARY's room under the output
    jc .toobig                  ; (SPEC.md 20.12.7.7; 0 for none)
%endif
%if OP_HAS_ARENA
    test byte [si+OP_R_FLAG], OP_ARENA
    jz .own
    ; --- AN ARENA ROW (SPEC.md 20.12.16): no claim of its own. The read and
    ; its expand's room - op_lazyp's figure, the same one - go at the arena's
    ; TOP, the arena grown to take them when it does not (op_argrow: in
    ; OP_ARQUANT steps, the exact need once more before a refusal). From
    ; here on DX is "the claim" exactly as a claim of its own would be: the
    ; part's slot as a segment (a window on kern_mega, op_at), so the read,
    ; the expand, the move down and every refusal below run unchanged
    add ax, [op_artop]
    jc .toobig
    call op_argrow
    jc .nomem                   ; refused: the arena is as it was
  %ifdef OP_ONMOVE
    xor ax, ax                  ; PINNED while the read lands in it: a window
    call op_ardecl              ; or a sum aimed at it would not move with it
  %endif
    mov ax, [op_artop]
    mov dx, [op_arena]
    mov bx, op_wb               ; (op_read and the expand use op_wa)
    call op_at                  ; AX = the slot
    xchg ax, dx
    jnc .claimed
    jmp .arnomem                ; (no window: op_at)
.own:
%endif
    push ax
    mov bl, MEMP_AVAIL          ; ASK, then claim - op_load's rule, for
    call OSAPI_MEM_P            ; op_lazyok's reason
    pop bx
    cmp ax, bx
    jb .nomem
    xchg ax, bx                 ; AX = the paragraphs, BL = MEMP_CLAIM +
    mov bx, MEMP_CONV           ; MEMP_CONV: CONVENTIONAL on every kernel
    xor cx, cx                  ; whatever the header says, as the fetch
%ifdef OP_WANT_ASSETHI          ; below adds paragraphs to the base - which
%if OP_HAS_BIG                  ; is why it was the DMA door with no
    test byte [si+OP_R_KIND], OP_KIND   ; head and not OSAPI_MEM_CLAIM. A LAZY
    jz .lodoor                  ; ASSET - `kind` is bit 0 there (20.12.15)
%else
    cmp byte [si+OP_R_KIND], OP_ASSET
    jne .lodoor                 ; A LAZY ASSET
%endif
    inc bx                      ; FROM THE CEILING, when the package asks
.lodoor:                        ; (SPEC.md 20.12.4.1): MEMP_CLAIM_HI, the
%endif                          ; verb's bit 0 being only the direction
    call OSAPI_MEM_P
    jc .nomem
%if OP_HAS_ARENA
.claimed:
%endif
    push dx                     ; ...banked across everything below

    mov ax, [si+OP_R_OFF]       ; --- where the read starts, and its slack ---
    mov dx, ax
    mov cl, OP_GSH
    shl ax, cl
    mov cl, 16 - OP_GSH
    shr dx, cl                  ; DX:AX = the part's byte offset, 32 bits
    mov bx, [op_clb]
    dec bx
    and bx, ax
    sub ax, bx
    sbb dx, 0
    mov [op_off], ax
    mov [op_off+2], dx
%if OP_HAS_BIG
    push bx                     ; the slack, which the 32-bit sum needs a
    call op_pkx                 ; register for (SPEC.md 20.12.15)
    add ax, bx
    adc dx, 0
    mov [op_want], ax           ; what op_read must see arrive, in 32 bits
    mov [op_want+2], dx
    mov bx, [op_clb]
    dec bx
    add ax, bx
    adc dx, 0
    not bx
    and ax, bx
    call op_gr                  ; in paragraphs: op_lazyp has proved it fits
    pop bx
%else
    OP_RDLEN                    ; A COMPRESSED ROW READS ITS PACKED LENGTH and
                                ; expands to OP_R_LEN below (SPEC.md 20.12.7.4)
    add ax, bx                  ; op_lazyp has already proved that neither of
    mov [op_want], ax           ; these carries, and refused if they did - and
    mov word [op_want+2], 0
                                ; THIS, before the rounding, is what op_read
                                ; must see arrive
    mov dx, [op_clb]
    dec dx
    add ax, dx
    not dx
    and ax, dx
    mov cl, 4
    shr ax, cl                  ; in paragraphs, as op_read counts
%endif
    mov [op_cap], ax

    ; THE CARVE'S READ WORDS ARE BORROWED AND PUT BACK. op_read reads
    ; [op_off] and [op_cap] into [op_rdseg], there is exactly one read in
    ; flight at a time, and a lazy fetch is that same read pointed somewhere
    ; else - which is cheaper than a second copy of the chunk loop and
    ; honester than three more words of bss that are live for one call.
    ; op_seg reads [op_base] for every EAGER filed part, so it goes back
    ; whatever happens - and [op_rdseg] with it, because on a package with a
    ; compressed part that is the base plus R and NOT the base (SPEC.md
    ; 20.12.7).
    ;
    ; **AND A COMPRESSED LAZY ROW IS READ R PARAGRAPHS UP ITS OWN CLAIM**, for
    ; that same reason one part at a time (SPEC.md 20.12.7.4): the stream has
    ; to sit ABOVE where it expands to, or the decoder's write pointer
    ; overtakes its read pointer. R is roundup512(len - packed) (op_zrpara),
    ; a multiple of 16, and `in_place_margin` is ZERO for a
    ; stream with a tail (20.13.7) - which os88pkg.py asserts on every part it
    ; writes - so R is exactly enough and no margin is reserved.
    pop dx
    push si
    push bx
    push dx
    push word [op_base]
    push word [op_rdseg]
    mov [op_base], dx
    mov word [op_rdseg], 0      ; (paragraphs past the base: op_read's unit)
%if OP_HAS_ZLAZY
    OP_JPLAIN .plainrd
    call op_zrpara              ; AX = R, in paragraphs
  %ifdef OP_WANT_DICT
    add ax, [op_dpara]          ; ...past the dictionary's room (20.12.7.7)
  %endif
    add [op_rdseg], ax
.plainrd:
%endif
%ifdef OP_NO_FSOP
    call op_read
%else
    mov ax, [op_cap]            ; ONE OPERATION for the part's 32KB takes,
    mov bx, op_read             ; [op_cap] paragraphs exactly (op_asop,
    call op_asop                ; SPEC.md 12.8.10)
%endif
    pop dx
    mov [op_rdseg], dx
    pop dx
    mov [op_base], dx
    pop dx                      ; the claim
    pop bx                      ; the slack, in bytes: a multiple of 16,
                                ; a part starting on a paragraph
    pop si                      ; the row
    jc .ioerr

%if OP_HAS_ZLAZY
    OP_JPLAIN .plain
    mov ax, bx                  ; the part's READ sits past the slack - op_seg's
    mov cl, 4                   ; arithmetic, one part at a time, in
    shr ax, cl                  ; PARAGRAPHS past the claim
    ; --- EXPAND IT ONTO ITS OWN CLAIM'S BASE (SPEC.md 20.12.7.4) -----------
    ; op_unpack's walk with one row in it: the stream is R paragraphs up and
    ; the output starts BELOW it, so the write pointer chases the read pointer
    ; and never catches it. **AND BELOW IT MEANS THE CLAIM'S BASE, not the
    ; part's place past the head slack** (SPEC.md 88.10.4.1). The read had to
    ; start on the cluster at or below the part, so the stream's own bytes are
    ; slack + R paragraphs up - and an output at the base starts slack FURTHER
    ; below them than the R that in_place_margin was measured against, which
    ; is only more room: the writer never overtakes a reader that far ahead
    ; for the reason it never overtakes one exactly R ahead. Expanding past the
    ; slack instead, which is what this did, put the part where the shrink
    ; below could not reach the bytes in front of it - a shrink only takes the
    ; TAIL - so a 32KB-cluster volume kept up to 31.5KB of dead slack for the
    ; whole session.
%ifdef OP_WANT_DICT
    mov cx, [op_dpara]          ; THE DICTIONARY (SPEC.md 20.12.7.7) to the
    add ax, cx                  ; claim's base, ahead of the decode: CX x 8
    jcxz .nodict                ; words out of the caller's far pointer, LDS
    push ds                     ; loading a selector as one; the stream is
    push si                     ; D paragraphs further up (the read put it
    mov es, dx                  ; there)
    xor di, di
    lds si, [op_dict]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    cld
    rep movsw
    pop si
    pop ds
.nodict:
%endif
    push dx                     ; THE CLAIM: .zbad's, and now the OUTPUT's
    push si                     ; the row
    push ax                     ; the part's place in the READ, past the slack
    call op_zrpara              ; AX = R in paragraphs; SI preserved
    pop di
    add di, ax                  ; DI = where the stream's own bytes were read
    mov ax, di                  ; (DX is still the claim: op_at's block, and
    call op_ata                 ; op_read has finished with op_wa)
    jc .zw                      ; (no window: op_at - the stack is .zw's)
    mov di, ax                  ; ...as a segment, through a window
%if OP_HAS_BIG
    call op_lenx                ; BX:DX = the expected output, 20 bits
    mov bx, dx
    push ax
    call op_pkx                 ; AH:CX = the packed length (SPEC.md 20.12.15)
    mov cx, ax
    mov ah, dl
    mov al, [op_table + OP_T_FMT]
    or al, OSAPI_LZ_BIG
    pop dx
%else
    mov cx, [si+OP_R_ZKB]       ; CX = the PACKED length, while it is still
    mov ax, [si+OP_R_LEN]       ; there - one more store and it is a segment
    mov dx, ax                  ; BX:DX = the 32-bit expected output, and a
    xor bx, bx                  ; part is 16 bits by os88pkg.py
    mov al, [op_table + OP_T_FMT]   ; THE FORMAT, READ BEFORE DS MOVES: one
    xor ah, ah                      ; instruction later op_table is
%endif
    pop si                          ; unreachable, which op_unpack's own
    pop es                          ; header records as the defect that
    push es                         ; refused every stream. ES = the claim
    push si
%ifdef OP_WANT_DICT
    mov si, [op_dpara]          ; (read while DS is ours)
%endif
    push ds
    mov ds, di                  ; DS:SI the stream, ES:DI the output, DI = 0
%ifdef OP_WANT_DICT
    mov di, si                  ; ...or the dictionary's length: ES:0 .. DI - 1
    shl di, 1                   ; is the dictionary (SPEC.md 20.13.3)
    shl di, 1
    shl di, 1
    shl di, 1
    xor si, si
%else
    xor si, si                  ; being the contract (SPEC.md 20.13.3)
    xor di, di
%endif
%ifdef OP_UNPACKER              ; A FORMAT OF THE PACKAGE'S OWN (20.12.7.8):
  %if OP_HAS_BIG
    %error "OP_UNPACKER takes a 16-bit length: no OP_BIG row (SPEC.md 20.12.7.8)"
  %endif
  %if OP_HAS_CARVE
    %error "OP_UNPACKER is op_fetch's: every row lazy (SPEC.md 20.12.7.8)"
  %endif
    call OP_UNPACKER            ; near, our DS above its return address
%else
    call OSAPI_DECOMP
%endif
    pop ds                      ; ...and none of these three touches CF
.zw:
    pop si                      ; the row
    pop dx                      ; the claim
    jc .zbad
%ifdef OP_WANT_DICT
    cmp word [op_dpara], 0      ; A DICTIONARY'S ROOM (SPEC.md 20.12.7.7):
    je .nodmv                   ; KEPT under the row when the heap can spare
    push si                     ; it - the claim cut to D + len first, so the
    push dx                     ; read's room is free when the heap is asked
    call op_lenx
    call op_gr                  ; AX = len in paragraphs
    add ax, [op_dpara]
    pop dx
    push dx
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P            ; (a shrink: always in place)
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; AX = the largest free run, asked
    pop dx
    pop si
    cmp ax, [op_dneed]
    jae .nodmv                  ; it holds what the caller needs: kept
    mov ax, [op_dpara]          ; ...else THE ROW DOWN ONTO THE BASE, over
    mov word [op_dpara], 0      ; the dictionary: op_bmove's forward copy,
                                ; safe down over the overlap
    push dx                     ; the claim, kept across the copy
    push dx                     ; SOURCE: the claim, the dictionary up it
    push ax
    push dx                     ; DESTINATION: the claim, its base
    xor ax, ax
    push ax
    call op_bmove
    pop dx
    jc .zbad                    ; (no window: op_at - and the claim goes)
.nodmv:
%endif
    ; THE SHADOW (SPEC.md 20.12.7.4.1): the packed length, one store before
    ; the segment takes its word, into the row's own shadow - op_drop's to
    ; put back, so a dropped part is a never-fetched one and not a spent one
    mov bx, si
    sub bx, op_table + OP_T_ROWS
    shr bx, 1
    shr bx, 1                   ; the row x 2: rows are 8 bytes, shadows 2
    mov cx, [si+OP_R_ZKB]
    mov [op_zshadow + bx], cx
  %if OP_HAS_PLAZY
    jmp short .keep
  %endif
%endif
%if OP_HAS_PLAZY
.plain:
    ; --- A PLAIN ROW IS MOVED DOWN ONTO ITS CLAIM'S BASE (SPEC.md 20.12.7.4.4)
    ; The read began on the cluster at or below the part, so its bytes are
    ; the head slack up the claim - up to 31.5KB on a 32KB-cluster hard disk -
    ; and a shrink only takes the TAIL. It is the compressed arm's lesson
    ; (88.10.4.1) without a decoder: one forward copy DOWN, safe over the
    ; overlap because the writer is always below the reader, and then the
    ; same shrink. On a floppy of 512-byte clusters the slack is the part's
    ; place in its sector (SPEC.md 20.12.2), up to 496 bytes - and only a part
    ; on a sector boundary is the one shift and a branch.
    mov ax, bx
    mov cl, 4
    shr ax, cl                  ; AX = the slack in paragraphs
    jz .keep                    ; ...none: the part is at the base already
%if OP_HAS_BIG
    push dx                     ; the claim, kept across the copy
    push dx                     ; SOURCE: the claim, the slack up it
    push ax
    push dx                     ; DESTINATION: the claim, its base
    xor ax, ax
    push ax
    call op_bmove               ; OP_CHUNK at a time (SPEC.md 20.12.15)
    pop dx
    jc .ioerr
%else
    mov es, dx                  ; ES:DI the claim's base...
    push dx
    call op_ata                 ; AX = the slack's paragraphs up the claim
    pop dx
    jc .ioerr                   ; (no window: op_at - and the claim goes)
    mov cx, [si+OP_R_LEN]       ; read BEFORE DS moves
    push ds
    push si
    mov ds, ax                  ; ...DS:SI the part where the read left it
    xor si, si
    xor di, di
    cld
    shr cx, 1
    rep movsw
    adc cx, cx                  ; the odd byte, out of SHR's carry - which
    rep movsb                   ; REP MOVSW does not touch
    pop si
    pop ds
%endif                              ; OP_HAS_BIG
%endif
.keep:
%if OP_HAS_ARENA
    test byte [si+OP_R_FLAG], OP_ARENA
    jnz .arkeep
%endif
    ; --- AND KEEP THE PART AND NOTHING ELSE (SPEC.md 88.10.4.1, 20.12.7.4.4)
    ; The claim is op_lazyp's: the read rounded to whole clusters (and for a
    ; compressed row R under it, room for the stream to sit above its output)
    ; - on a 32KB-cluster volume, mostly cluster. Moved or expanded, the part
    ; is `len` bytes from the claim's base and nothing else, which is never
    ; more than the claim, and it keeps that to the GRANULE (OSAPI_MEM_P's
    ; MEMP_REGROW). A shrink always succeeds IN PLACE (SPEC.md 50.3.1),
    ; so the base banked below is the claim's and op_drop frees it as it
    ; stands. CF is not read: a refused shrink leaves the claim as it was,
    ; which is only the cost it had before.
    push dx                     ; the claim, which IS the part's base now
%if OP_HAS_BIG
    call op_lenx                ; `len` in PARAGRAPHS, 20 bits (20.12.15)
    call op_gr
  %ifdef OP_WANT_DICT
    add ax, [op_dpara]          ; ...and a dictionary's room kept under it
  %endif
    pop dx                      ; ...which both write DX: the claim back,
    push dx                     ; still banked for the row
%else
    mov ax, [si+OP_R_LEN]
    add ax, 15                  ; `len` in PARAGRAPHS, rounded up - the RCR
    rcr ax, 1                   ; takes the carry back in, so a part near 64KB
    mov cl, 3                   ; keeps its 17th bit - and the kernel rounds
    shr ax, cl                  ; that to the GRANULE, where the KB door
%endif
    mov bl, MEMP_REGROW         ; rounded it to a KB: up to half a KB of
    call OSAPI_MEM_P            ; every fetched part back (SPEC.md 50.3.7). DX
    pop ax                      ; = the claim, and a shrink keeps it there
%ifdef OP_WANT_HIFETCH
    call op_hilift              ; ...or a claim above 1MB (KERN-MEGA-PLAN 14.48)
%endif
    or byte [si+OP_R_FLAG], OP_FETCHED  ; ...and the flag is what SAYS so
    mov [si+OP_R_ZKB], ax       ; THE ROW IS WHERE A FETCHED PART LIVES
    clc
    ret
%if OP_HAS_ARENA
%if SEG_SUBC - 2 != SEG_SUB || OP_SEG != 0 || OP_ASSET != 1
  %error "op_fetch's arena arm takes SEG_SUBC - 2 x the row's kind"
%endif
.arkeep:
    ; --- AN ARENA ROW KEEPS ITS PLACE AT THE TOP (SPEC.md 20.12.16) --------
    ; Expanded or moved down onto its slot's base like any part, it banks the
    ; slot as its segment: the arena plus its paragraphs on every real-mode
    ; kernel, and on kern_mega a SUB selector based there (SEG_SUBC's pair
    ; for an OP_SEG row, so op_cseg's code half is DX - 8 as for any claim),
    ; reaching the part's own paragraphs - the same selector each time the
    ; same slot is asked, rebased by the kernel when the arena moves and
    ; freed by it when the arena gives the slot back (SPEC.md 50.6.11)
    call op_lenp
    xchg ax, cx                 ; CX = its paragraphs, the SUB's reach
    mov ax, [op_artop]          ; AX = where it sits
    mov dx, [op_arena]
    mov bl, [si+OP_R_KIND]
    add bl, bl
    neg bl
    add bl, SEG_SUBC            ; SEG_SUBC for code, SEG_SUB for data
    call OSAPI_SEG              ; DX = the part's segment or selector
    jc .arnomem                 ; (no LDT entry: kern_mega)
    add [op_artop], cx
    or byte [si+OP_R_FLAG], OP_FETCHED
    mov [si+OP_R_ZKB], dx
    call op_arback              ; the arena fitted to its parts again
    clc
    ret
.arnomem:
    call op_arback              ; ...and on a refusal, to what it held
    jmp .nomem
%endif

.ioerr:
    OP_UNCLAIM                  ; DX is still the claim, and a fetch that
    mov si, op_s_read           ; failed must leave nothing behind
    jmp op_say
%if OP_HAS_ZLAZY
.zbad:
    OP_UNCLAIM                  ; ...and the same for a stream that would not
    mov si, op_s_zbad           ; expand, which leaves the row at 0 and so
    jmp op_say                  ; re-fetchable: nothing was banked in it
.spent:
    mov si, op_s_spent          ; dropped and gone: a REFUSAL and not a silent
    jmp op_say                  ; read of nothing (SPEC.md 20.12.7.4)
%endif
.bad:
    mov si, op_s_lazy
    jmp op_say
.nodisk:
    mov si, op_s_disk
    jmp op_say
.toobig:
    mov si, op_s_big
    jmp op_say
.nomem:
    mov si, op_s_mem
    jmp op_say

%ifdef OP_WANT_HIFETCH
; -----------------------------------------------------------------------------
; op_hilift - a fetched part out of conventional memory (KERN-MEGA-PLAN 14.48)
; in:  AX = its claim (OSAPI_MEM_P's, so conventional on every kernel), SI ->
;      its row
; out: AX = where the part is now: an ordinary OSAPI_MEM_CLAIM it was copied
;      into, when that claim is ABOVE 1MB - kern_mega, a package whose header
;      says OS88_HIGHMEM and a pool with room - with the first one freed; AX
;      unchanged everywhere else, which is every real-mode kernel
; clobbers: BX, CX, DX, DI, flags
;
; op_fetch reads and expands in a conventional claim because both are paragraph
; arithmetic on the claim (R up it, the slack down it); this moves the result
; afterwards, so that arithmetic never meets a selector. It is a copy of the
; part's own bytes and nothing else - `len`, the shrink's figure - and it costs
; a moment of the part twice over, which is why it is opt-in:
; `%define OP_WANT_HIFETCH` before os88parts.inc, and a package that does not
; is byte-identical. Only a package that keeps its lazy parts for long, and
; meets OS88_HIGHMEM's contract for them, should ask.
; -----------------------------------------------------------------------------
op_hilift:
    push ax
    call OSAPI_CPU_INFO         ; AX only
    test ah, CPU_F_PM
    pop ax
    jz .out                     ; real mode: no claim is above 1MB
    push ax
%if OP_HAS_BIG
    call op_lenx
    call op_gr
%else
    mov ax, [si+OP_R_LEN]
    add ax, 15
    rcr ax, 1
    mov cl, 3
    shr ax, cl
%endif                          ; AX = the part's paragraphs: a plain claim,
                                ; no MEMP_CONV, so the pool's block above 1MB
                                ; (SPEC.md 50.3.7)
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P            ; DX = a claim, and is it ABOVE 1MB? Every
    pop ax                      ; claim is a selector there (MC7), so its
    jc .out                     ; linear base says
    push ax
    push dx
    mov bl, SEG_LIN
    call OSAPI_SEG              ; DX:AX = its base
    cmp dx, 0x10
    pop dx
    pop ax
    jb .back
%if OP_HAS_BIG
    push ax                     ; THE OLD CLAIM, and the copy is op_bmove's
    push dx                     ; ...the new one
    push ax                     ; SOURCE: the old claim's base
    xor cx, cx
    push cx
    push dx                     ; DESTINATION: the new one's
    push cx
    call op_bmove               ; (ES ends on DS: the caller's ES is not ours
    pop dx                      ;  to keep - op_fetch clobbers it)
    pop ax
    jc .back                    ; no window: the part stays in the old claim
                                ; (AX) and the NEW one (DX) goes back
%else
    push si
    push ds
    mov cx, [si+OP_R_LEN]       ; read BEFORE DS moves
    mov es, dx                  ; ES STAYS ON THE NEW CLAIM (op_fetch clobbers
    mov ds, ax                  ; it): restoring it put it back on the OLD
    xor si, si                  ; one, which the free below releases - and an
    xor di, di                  ; X cell restores the caller's ES on the way
    cld                         ; out, so under kern_mega every lift cost a
    shr cx, 1                   ; #GP fixup (tests/pxsmega.py's launch,
    rep movsw                   ; 0060:0513 = api_x.done's pop es)
    adc cx, cx
    rep movsb
    pop ds
    pop si
%endif
    xchg ax, dx                 ; AX = the new claim, DX = the old one...
.back:
    call OSAPI_MEM_FREE         ; ...which goes back (or the conventional
.out:                           ; second claim does, and AX stays)
    ret
%endif                              ; OP_WANT_HIFETCH

; -----------------------------------------------------------------------------
; op_drop - give part AL back (SPEC.md 20.12.4)
; in:  AL = the index of an OP_LAZY part
; out: nothing; op_seg answers 0 for it again. Every register preserved.
;
; THIS IS WHAT MAKES LAZY A SAVING. A part that is only ever fetched is a cost
; deferred, not avoided - the claim slot and the KB are both still spent for
; the life of the instance. Dropping is one call and no disk, and a later
; op_fetch reads it again.
;
; Dropping something that is not here, or is not lazy, is a no-op rather than
; an error: a caller unwinding does not have to know how far it got.
;
; THE BANKED WORD IS THE CLAIM'S BASE ON EVERY ROW, so it is freed as it
; stands: op_fetch expands a compressed row onto its claim's base (SPEC.md
; 88.10.4.1) and moves a plain one down onto it (20.12.7.4.4). A plain row's
; word used to be the part's place PAST the head slack, which this ran the
; slack arithmetic backwards to free.
; -----------------------------------------------------------------------------
op_drop:
    push ax
%if OP_HAS_ZLAZY
    push bx
%endif
    push dx
    push si
    push es
    push ds
    pop es
    xor ah, ah
    cmp al, [op_t_n]
    jae .out
    call op_row
    test byte [si+OP_R_FLAG], OP_LAZY
    jz .out
    mov dx, [si+OP_R_ZKB]
%if OP_HAS_ZLAZY
    test byte [si+OP_R_FLAG], OP_FETCHED
    jz .out                     ; NOT HERE, and the flag is what says so: on
                                ; an OP_COMP row zkb is the PACKED LENGTH until
                                ; the fetch and again after a drop (out of the
                                ; shadow, SPEC.md 20.12.7.4.1, or OP_SPENT),
                                ; never zero, so `zkb != 0` spent an unfetched
                                ; part and freed its length as a segment - the
                                ; no-op promised above was op_fetch's old
                                ; question asked here (os88parts.inc OP_FETCHED)
%else
    or dx, dx                   ; ...and on a table with no compressed lazy
    jz .out                     ; row the word and the flag always agree, so
                                ; the two bytes shorter question is asked
%endif
    and byte [si+OP_R_FLAG], ~OP_FETCHED & 0xFF  ; not here any more
    xor ax, ax
%if OP_HAS_ZLAZY
    ; **A COMPRESSED ROW IS SPENT, NOT EMPTY** (SPEC.md 20.12.7.4): the packed
    ; length it would need to be read again is the very word the segment went
    ; into, so 0 would have op_fetch read a stream of NOTHING and answer CF=0
    ; over a claim of rubble - UNLESS IT HAS A SHADOW (SPEC.md 20.12.7.4.1),
    ; which a fetched row always has: the packed length op_fetch kept goes
    ; back, and the row is a never-fetched one again. BX is free: the frame
    ; restores it.
    OP_JPLAIN .clear
    mov bx, si
    sub bx, op_table + OP_T_ROWS
    shr bx, 1
    shr bx, 1
    mov ax, [op_zshadow + bx]
    or ax, ax
    jnz .clear
    mov ax, OP_SPENT
.clear:
%endif
    mov [si+OP_R_ZKB], ax       ; CLEARED FIRST: op_seg must never answer a
                                ; segment that is on its way back to the heap
%if OP_HAS_ARENA
    test byte [si+OP_R_FLAG], OP_ARENA
    jz .free
    call op_ardrop              ; its room back to the arena (20.12.16)
    jmp short .out
.free:
%endif
    call OSAPI_MEM_FREE
.out:
    pop es
    pop si
    pop dx
%if OP_HAS_ZLAZY
    pop bx
%endif
    pop ax
    ret

%if OP_HAS_ARENA
; =============================================================================
; THE ARENA (SPEC.md 20.12.16) - one claim for a package's SMALL lazy parts.
; Assembled for a table with an OP_ARENA row alone, so every other package is
; byte for byte what it was. A fetched OP_ARENA row sits at [op_artop] inside
; [op_arena] and banks the part's SEGMENT in its zkb word like any lazy row -
; the arena plus its offset on a real-mode kernel, a SUB selector on kern_mega
; - so op_seg, op_cseg and the package's own use of a part are unchanged. The
; arena GROWS by MEMP_REGROW, which extends in place when it can and MOVES the
; block when it must, the kernel copying the bytes: on a real-mode kernel every
; banked word is then shifted by the distance (op_arshift); on kern_mega the
; claim's selector stays and the kernel rebases each SUB with it, so the
; distance is 0 and nothing is shifted. It SHRINKS the same way, which never
; moves (SPEC.md 50.3.1), and is freed when nothing is left in it.
; =============================================================================

; -----------------------------------------------------------------------------
; op_areserve - grow the arena AHEAD (SPEC.md 20.12.16)
; in:  AX = paragraphs past [op_artop] the package is about to fetch into -
;      the sum of their paras(len) plus one fetch's room (op_lazyp's slack)
; out: CF=0 the arena holds op_artop + AX, which is its floor until the next
;      drop: a fetch fits it back no lower. CF=1 refused, nothing changed -
;      each fetch then grows it for itself, and refuses for itself. Under
;      OP_ARFORCE's byte (a harness) nothing is done, AX = 0 included, and
;      CF=0: no caller reads CF, and the fetches grow the arena themselves
; clobbers: AX, flags
;
; AX = 0 fits the arena to its parts, which is how a batch gives back the last
; fetch's room once it is done.
; -----------------------------------------------------------------------------
op_areserve:
  %ifdef OP_ARFORCE
    cmp byte [OP_ARFORCE], 0    ; HARNESS: no reservation, so the batch's
    jne .no                     ; fetches grow the arena themselves - and the
  %endif                        ; first claimed it at the ceiling (op_arset)
    add ax, [op_artop]
    jc .no
    cmp [op_arsz], ax
    jae .fl                     ; held already
    push ax
    call op_arset               ; EXACT: what was asked is what is wanted
    pop ax
    jc .no
.fl:
    mov [op_arres], ax
    call op_arfit
    clc
.no:
    ret

  %ifdef OP_WANT_ARQUERY
; -----------------------------------------------------------------------------
; op_arquery - AX = the arena's paragraphs, BX = [op_artop], the paragraph
; past its highest part. Both 0 with no arena. Clobbers nothing else. Opt-in,
; `%define OP_WANT_ARQUERY`, for OP_WANT_CSEG's reason: what decides it is a
; call the package makes (a harness reads the two words by name instead)
; -----------------------------------------------------------------------------
op_arquery:
    mov ax, [op_arsz]
    mov bx, [op_artop]
    ret
  %endif

; op_argrow - the arena to hold AX paragraphs: grown to the next OP_ARQUANT
; step and, refused, to AX exactly (ARTFUL's at_agrow rule, SPEC.md 46.6.3).
; out: CF=0 it does; CF=1 refused and nothing changed. AX kept on CF=0
op_argrow:
    cmp [op_arsz], ax
    jae .ok                     ; held already (CF=0)
    push ax
    add ax, OP_ARQUANT - 1
    jc .x                       ; (a step past 64K: the exact need)
    and ax, -OP_ARQUANT
    call op_arset
    jnc .y
.x:
    pop ax                      ; refused: the exact need, its CF the answer
    push ax
    call op_arset
.y:
    pop ax
.ok:
    ret

; op_arset - the arena regrown to AX paragraphs, or claimed when there is none:
; conventional on every kernel (MEMP_CONV), as a part a far call enters must be
; (SPEC.md 50.2.1). A grow that MOVED the block shifts every banked word by the
; distance (op_arshift) - on kern_mega the selector stays and the distance is
; 0. out: CF=1 refused, nothing changed; AX = the paragraphs granted.
; Preserves BX, CX, DX
op_arset:
    push bx
    push cx
    push dx
    mov dx, [op_arena]
    mov bl, MEMP_REGROW
    or dx, dx
    jnz .go
    mov bx, MEMP_CONV           ; none: MEMP_CLAIM + MEMP_CONV, no head
  %ifdef OP_ARFORCE
    cmp byte [OP_ARFORCE], 0    ; HARNESS: from the CEILING (the verb's bit 0),
    je .lo                      ; with a claim right above it, so the next
    inc bx                      ; growth cannot extend it in place and MOVES
.lo:                            ; it (bounce-bonanza's 142.25.13, bz_arforce)
  %endif
    xor cx, cx
.go:
    call OSAPI_MEM_P            ; DX = its base NOW, AX = what was granted
    jc .out
    mov [op_arsz], ax
    mov ax, dx
    xchg ax, [op_arena]         ; AX = where it was, 0 for a new claim
  %ifdef OP_ONMOVE
    or ax, ax
    jnz .was
    mov ax, op_armv             ; a new arena is movable, through its proc
    call op_ardecl
    jmp short .ok
.was:
  %endif
    sub dx, ax                  ; DX = how far it moved: 0 extended in place,
    jz .out                     ; shrunk, or kern_mega's kept selector (CF=0)
    call op_arshift
.ok:
    clc
.out:
    pop dx
    pop cx
    pop bx
    ret

; op_arshift - DX paragraphs added to every FETCHED arena row's banked word: the
; arena moved by DX on a real-mode kernel. Preserves every register
op_arshift:
    push ax
    push si
    mov si, op_table + OP_T_ROWS
    mov al, [op_t_n]
.r:
    mov ah, [si+OP_R_FLAG]
    and ah, OP_FETCHED | OP_ARENA
    cmp ah, OP_FETCHED | OP_ARENA
    jne .n
    add [si+OP_R_ZKB], dx
.n:
    add si, OP_ROW
    dec al
    jnz .r
    pop si
    pop ax
    ret

; op_unclaim - a refused fetch's OP_UNCLAIM: row SI's own claim DX freed, or
; for an arena row the arena fitted back to what it held. Clobbers AX, flags
op_unclaim:
    test byte [si+OP_R_FLAG], OP_ARENA
    jnz op_arback
    call OSAPI_MEM_FREE         ; (a cell is CALLED, never jumped to: the
    ret                         ; door is a `call` macro, os88api.inc)
; op_arback - op_fetch is done with the arena: declared movable again (under
; OP_ONMOVE) and fitted (op_arfit, below). Clobbers AX, flags
op_arback:
  %ifdef OP_ONMOVE
    mov ax, op_armv
    call op_ardecl
  %endif
; op_arfit - the arena fitted to its parts: [op_artop] rounded up to the next
; OP_ARQUANT step, never under the floor [op_arres] - a SHRINK, in place - and
; FREED when that is nothing. Clobbers AX, flags
op_arfit:
    mov ax, [op_artop]
    add ax, OP_ARQUANT - 1      ; (an arena is under 64KB: no carry)
    and ax, -OP_ARQUANT
    cmp ax, [op_arres]
    jae .t
    mov ax, [op_arres]
.t:
    or ax, ax
    jz .free
    cmp ax, [op_arsz]
    jb op_arset                 ; less than it holds: shrunk
    ret
.free:
    push dx
    xor dx, dx
    mov [op_arsz], dx
    xchg dx, [op_arena]
    or dx, dx
    jz .none
    call OSAPI_MEM_FREE
.none:
    pop dx
    ret

; op_ardrop - op_drop's arena arm: any reservation ended, [op_artop] found
; again as the highest end of a part still fetched (op_arreal - a hole under
; it stays until the parts above it go), and the arena fitted. Clobbers AX,
; DX, SI, flags
op_ardrop:
    push bx
    push cx
    mov word [op_arres], 0
    xor cx, cx                  ; CX = the highest end, a real-mode paragraph
    mov si, op_table + OP_T_ROWS
    mov bh, [op_t_n]
.r:
    mov al, [si+OP_R_FLAG]
    and al, OP_FETCHED | OP_ARENA
    cmp al, OP_FETCHED | OP_ARENA
    jne .n
    mov dx, [si+OP_R_ZKB]
    call op_arreal              ; DX = where it starts...
    call op_lenp
    add ax, dx                  ; ...and AX where it ends
    cmp ax, cx
    jbe .n
    xchg ax, cx
.n:
    add si, OP_ROW
    dec bh
    jnz .r
    jcxz .z                     ; nothing: the arena goes
    mov dx, [op_arena]
    call op_arreal
    sub cx, dx                  ; ...as paragraphs past the arena
.z:
    mov [op_artop], cx
    call op_arfit
    pop cx
    pop bx
    ret

; op_arreal - DX = a segment or selector -> the real-mode paragraph at its base
; (OSAPI_SEG's SEG_REAL: every real-mode kernel answers DX itself, kern_mega
; the paragraph of a conventional base, which an arena always is). BL clobbered
op_arreal:
    mov bl, SEG_REAL
    call OSAPI_SEG
    ret

; op_lenp - AX = row SI's `len` in paragraphs, rounded up (the RCR keeps a
; part near 64KB its 17th bit). Clobbers flags
op_lenp:
    mov ax, [si+OP_R_LEN]
    add ax, 15
    rcr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    ret

  %ifdef OP_ONMOVE
; op_ardecl - OSAPI_MEM_MOVABLE on the arena with AX = the proc (0 pins it).
; Preserves every register but flags
op_ardecl:
    push dx
    mov dx, [op_arena]
    call OSAPI_MEM_MOVABLE
    pop dx
    ret
; op_armv - the arena's relocation proc (SPEC.md 66.3): BX = was, DX = now. The
; standard's half - the base, and every banked word shifted with it - and then
; the package's OP_ONMOVE hook, BX and DX intact, which asks op_seg again for
; whatever it banked. Called on a real-mode kernel alone: kern_mega's compactor
; tells nobody (its holders hold selectors, which it rebases)
op_armv:
    mov [op_arena], dx
    push dx
    sub dx, bx
    call op_arshift
    pop dx
    jmp OP_ONMOVE
  %endif
%endif                              ; OP_HAS_ARENA
%endif                              ; OP_HAS_FETCH

; -----------------------------------------------------------------------------
; op_row - the table row for part AL (module-internal)
; in:  AL = the index; out: SI -> its row. AX preserved.
; -----------------------------------------------------------------------------
op_row:
    push ax
    xor ah, ah
    mov si, ax
    add si, si
    add si, si
    add si, si                  ; index * 8 = OP_ROW
    add si, op_table + OP_T_ROWS
    pop ax
    ret

%if OP_HAS_BIG
; GATED (SPEC.md 20.12.15): a row's lengths in 32 bits - only a table with an
; OP_BIG row (or OP_WANT_BIG, for OS88_REHOME) carries these, and every row
; reads through them there: a row without the flag has zeros in the bits

; op_lenx - DX:AX = row SI's UNPACKED length. Every other register kept
op_lenx:
    mov ax, [si+OP_R_LEN]
    mov dl, [si+OP_R_KIND]
    and dx, 0F0h                ; bits 4-7 are `len`'s 16-19 (DH is cleared
    push cx                     ; by the AND's high byte being 0)
    mov cl, 4
    shr dx, cl
    pop cx
    ret

; op_pkx - DX:AX = the bytes row SI holds ON THE DISK: the packed length on an
; OP_COMP row, `len` on a plain one. Every other register kept
op_pkx:
    test byte [si+OP_R_FLAG], OP_COMP
    jz op_lenx
    mov ax, [si+OP_R_ZKB]
    mov dl, [si+OP_R_KIND]
    and dx, 0Eh                 ; bits 1-3 are the packed length's 16-18
    shr dx, 1
    ret

; op_gr - AX = DX:AX bytes in PARAGRAPHS, rounded up; CF=1 = a megabyte or
; more, which no word of paragraphs holds. DX clobbered, the rest kept
op_gr:
    add ax, 15
    adc dx, 0
    test dx, 0FFF0h
    stc
    jnz .r
    push cx
    mov cl, 4
    shr ax, cl
    mov cl, 12
    shl dx, cl
    or ax, dx                   ; ...and OR clears CF
    pop cx
.r:
    ret
%endif

%if OP_HAS_BIG && OP_HAS_FETCH
; -----------------------------------------------------------------------------
; op_bmove - row SI's `len` bytes from one place to another, OP_CHUNK at a time
; in:  SI -> the row; pushed in this order: the SOURCE claim, its paragraphs,
;      the DESTINATION claim, its paragraphs. Returns `ret 8`.
; out: CF=0; CF=1 = op_at had no window
; clobbers: AX, BX, CX, DX, DI, ES, flags
;
; A FORWARD copy, so it is safe DOWN over an overlap (op_fetch's move-down:
; the writer is always below the reader) and across two claims (op_hilift).
; Both ends go through op_at's windows, re-aimed each piece, because a part
; past 64KB is past any one segment's reach - and under kern_mega's protected
; mode past any one selector's (SPEC.md 20.12.15)
; -----------------------------------------------------------------------------
op_bmove:
    ; STKBALANCE-NET: -4 - `ret 8` takes its four argument words off the caller's stack
    push bp
    mov bp, sp                  ; [bp+4] dst paragraphs, [bp+6] dst claim,
    call op_lenx                ; [bp+8] src paragraphs, [bp+10] src claim
.c:
    mov cx, ax
    or dx, dx
    jnz .f
    cmp ax, OP_CHUNK
    jbe .g
.f:
    mov cx, OP_CHUNK
.g:
    jcxz .ok
    sub ax, cx
    sbb dx, 0
    push dx
    push ax
    push cx
    mov ax, [bp+4]
    mov dx, [bp+6]
    mov bx, op_wb
    call op_at
    jc .e
    mov es, ax
    mov ax, [bp+8]
    mov dx, [bp+10]
    mov bx, op_wa
    call op_at
    jc .e
    pop cx
    push ds
    push si
    mov ds, ax
    xor si, si
    xor di, di
    cld
    shr cx, 1
    rep movsw
    adc cx, cx
    rep movsb
    pop si
    pop ds
    add word [bp+4], OP_CHUNK >> 4
    add word [bp+8], OP_CHUNK >> 4
    pop ax
    pop dx
    jmp short .c
.ok:
    clc
    jmp short .out
.e:
    pop cx                      ; the three words .c banked, CF = op_at's 1
    pop ax                      ; kept: POP touches no flag
    pop dx
.out:
    push ds
    pop es
    pop bp
    ret 8
%endif

%ifdef OP_ONMOVE
; -----------------------------------------------------------------------------
; op_movable / op_pin - THE PARTS' CLAIMS MAY MOVE (SPEC.md 20.12.12,
;                       docs/plans/NO-PINNING-PLAN.md A8). OPT-IN: assembled
;                       only for a package that says `%define OP_ONMOVE
;                       <hook>` before os88parts.inc, so every other package
;                       is byte for byte what it was
; in:  AL = a part whose claim is HERE - a FETCHED OP_LAZY row, which is a
;      claim of its own - or OP_CARVE for the carve every eager part is
;      arithmetic on
; out: OSAPI_MEM_MOVABLE's CF; CF=1 too when AL names no claim (an unfetched
;      or eager row, an empty carve)
; clobbers: DX, flags
;
; op_movable declares that claim with the standard's own proc and op_pin pins
; it again (OSAPI_MEM_MOVABLE AX = 0), for a stretch in which the package
; holds one of its segments across something that can claim - a file call
; into it, an fsx bracket (SPEC.md 66.2's HLock). The proc does the
; standard's half - [op_base] for the carve, the row's banked segment for a
; lazy part, so op_seg answers the new place at once - and then jumps to the
; package's OP_ONMOVE hook with BX = was and DX = now, under a relocation
; proc's own rules (SPEC.md 66.3): every segment the package BANKED from an
; op_seg answer is the hook's to put right, by asking op_seg again. A hook
; with nothing banked is a bare `ret`.
;
; WHAT THE PACKAGE ASSERTS BY CALLING IT, and nothing here can check it: no
; copy of the claim's segment survives a call that can claim, except in the
; words its hook re-reads - which for an OP_SEG part includes a CS on a
; stack, so code you far-call is declared only if no claim is ever made
; under that far call. Declare AFTER the part is in place and its segment
; banked (SPEC.md 66.3 rule 5's ordering): op_fetch does not declare for you.
; -----------------------------------------------------------------------------
OP_CARVE    equ 0FFh
op_pin:
    push ax
    push bx
    xor bx, bx                  ; the proc: none, which is the pin
    jmp short op_decl
op_movable:
    push ax
    push bx
    mov bx, op_lazymv
%if OP_HAS_CARVE
    cmp al, OP_CARVE
    jne op_decl
    mov bx, op_carvemv
%endif
op_decl:
    push si
%if OP_HAS_CARVE
    mov dx, [op_base]           ; the carve: every eager part's segment is
    cmp al, OP_CARVE            ; arithmetic on this base
    je .have
%endif
    xor ah, ah
    cmp al, [op_t_n]
    jae .no
    call op_row                 ; SI -> the row
    test byte [si+OP_R_FLAG], OP_FETCHED
    jz .no                      ; not here (or not lazy: never set there)
%if OP_HAS_ARENA
    test byte [si+OP_R_FLAG], OP_ARENA
    jnz .no                     ; in the arena: no claim of its own, and the
%endif                          ; arena declares itself (SPEC.md 20.12.16)
    mov dx, [si+OP_R_ZKB]       ; a fetched row's word IS its claim's base
.have:
    or dx, dx
    jz .no                      ; no carve: op_load made none
    xchg ax, bx                 ; AX = the proc, or 0
    call OSAPI_MEM_MOVABLE
    jmp short .out
.no:
    stc
.out:
    pop si
    pop bx
    pop ax
    ret

; op_lazymv - a FETCHED lazy part's relocation proc: the row whose banked
; segment is the one that moved takes the new one, then the package's hook.
; OP_FETCHED is set on lazy rows alone, and no two fetched rows share a base
; (each is a claim of its own), so exactly one row matches
op_lazymv:
    mov si, op_table + OP_T_ROWS
    mov cl, [op_t_n]
.row:
    test byte [si+OP_R_FLAG], OP_FETCHED
    jz .next
    cmp [si+OP_R_ZKB], bx
    jne .next
    mov [si+OP_R_ZKB], dx
.next:
    add si, OP_ROW
    dec cl
    jnz .row
    jmp OP_ONMOVE
%if OP_HAS_CARVE
; op_carvemv - the carve's relocation proc: op_seg derives every eager part
; from [op_base] (the head slack and R are offsets from it, not segments), so
; one store is the standard's whole half. [op_rdseg] is live only inside
; op_load and op_fetch, which a declared carve is past
op_carvemv:
    mov [op_base], dx
    jmp OP_ONMOVE
%endif
%endif                              ; OP_ONMOVE

%if OP_HAS_ZLAZY
; GATED (SPEC.md 20.12.9): only a table with an OP_COMP|OP_LAZY row the standard fetches reaches it

; -----------------------------------------------------------------------------
; op_zrpara - R for a compressed lazy row, in paragraphs (SPEC.md 20.12.7.4)
; in:  SI -> the row
; out: AX = roundup512(len - packed), as paragraphs
; clobbers: AX (the output), flags. SI preserved.
;
; The stream is read R paragraphs up its own claim and expands DOWN to the
; base, so the decoder's write pointer chases its read pointer and the gap it
; starts with is R.
;
; **IT IS `len - packed` AND NOT op_unpack's DIFFERENCE OF TWO ROUNDUPS**,
; which is the shape this was first written in and is wrong here.
; `in_place_margin`'s model - the one os88pkg.py asserts against every stream
; it writes - is the source sitting at the TOP of a region of exactly `len`
; bytes, which puts it `len - packed` above the output; zero margin means the
; writer never overtakes a reader THAT FAR AHEAD, and says nothing about a
; reader any closer. op_unpack rounds both terms because its two pointers walk
; row by row in whole SECTORS, and subtracting two roundups is 210 bytes SHORT
; on the DOS core - so the expansion ran off the end of its own stream and
; refused with `A part will not unpack`.
;
; **AND ROUNDED UP TO A SECTOR, not a paragraph**, because R is where a DISK
; READ lands: every disk-visible base is 512-byte aligned (CLAUDE.md), since
; the kernel splits a run at a 64KB physical page only on a sector boundary
; and int 13h answers a sector that straddles one with error 09h. Rounded to a
; paragraph it read fine wherever the destination happened not to straddle a
; page - the DOS core, by luck - and answered FERR_IO the first time a fetch
; landed across one: Pixelstein's art masters, 0x2ED90 + 9,216 bytes across
; 0x30000. Rounding the DIFFERENCE up keeps the paragraph's guarantee too -
; it is never less than `len - packed` - which rounding the two terms
; separately did not.
; -----------------------------------------------------------------------------
op_zrpara:
%if OP_HAS_BIG
    push bx                     ; the same in 32 bits (SPEC.md 20.12.15):
    push cx                     ; roundup512(len - packed), in paragraphs
    push dx
    call op_pkx
    xchg ax, cx
    mov bx, dx
    call op_lenx
    sub ax, cx
    sbb dx, bx
    add ax, 511
    adc dx, 0
    and ax, 0FE00h
    mov cl, 4
    shr ax, cl
    mov cl, 12
    shl dx, cl
    or ax, dx
    pop dx
    pop cx
    pop bx
    ret
%endif
    push cx
    mov ax, [si+OP_R_LEN]
    sub ax, [si+OP_R_ZKB]       ; os88pkg.py refuses a part that does not get
    add ax, 511                 ; smaller, so this cannot go negative, and a
    and ax, 0FE00h              ; part is at most OP_PARTMAX, so this cannot
    mov cl, 4                   ; carry
    shr ax, cl
    pop cx
    ret
%endif
%if OP_HAS_ZERO
; GATED (SPEC.md 20.12.9): op_scrub - it zeroes the scratch parts, and there are none

; -----------------------------------------------------------------------------
; op_scrub - zero every scratch part that was granted
; in:  the claim made; out: CF=0; CF=1 = op_at had no window to zero through
; clobbers: AX, BX, CX, DX, SI, DI, ES, flags
;
; NO DISK IS READ HERE and that is the whole of what a scratch part is: a
; working set DECLARED rather than claimed from the entry proc and refused
; afterwards, which is what every workaround in the tree does today
; (docs/plans/completed/O88-MULTISEG-PLAN.md 2.3).
; -----------------------------------------------------------------------------
op_scrub:
    xor bx, bx
.one:
    cmp bl, [op_t_n]
    jae .done
    mov ax, bx
    call op_row
    cmp word [si+OP_R_OFF], 0
    jne .next                   ; filed: op_read put its bytes there
    mov cx, [si+OP_R_ZKB]
    jcxz .next
    mov ax, bx
    mov byte [op_subv], OP_SUBV_RAW
    call op_seg                 ; AX = where it landed, as paragraphs into the
    mov byte [op_subv], 0       ; carve plus one; 0 = it was refused
    or ax, ax
    jz .next
    dec ax
    push bx
    push bp
    mov bp, ax                  ; BP = the paragraph being zeroed
    mov dx, cx                  ; DX = KB still to zero
.fill:
    or dx, dx
    jz .filled
    mov cx, 32                  ; 32KB A PASS, and the bound is ES:DI: a
    cmp dx, cx                  ; rep stosw cannot cross 64KB, and 600KB of
    jae .take                   ; scratch is a perfectly ordinary ask
    mov cx, dx
.take:
    sub dx, cx
    push dx
    push cx
    mov ax, bp
    call op_atb
    jc .nowin
    mov es, ax                  ; ES = BP, through a window
    pop cx
    mov ax, cx                  ; CX KB -> words, THROUGH AX: the count and
    mov cl, 9                   ; the operand cannot be the same register, and
    shl ax, cl                  ; `mov cl, 9` would overwrite the low half of
    mov cx, ax                  ; the very figure being converted
    xor di, di
    xor ax, ax
    cld
    rep stosw
    pop dx
    add bp, 0x800               ; ...and on by 32KB of paragraphs
    jmp short .fill
.filled:
    pop bp
    pop bx
.next:
    inc bx
    jmp short .one
.done:
    push ds
    pop es
    clc
    ret
.nowin:
    pop cx
    pop dx
    pop bp
    pop bx
    push ds
    pop es
    stc
    ret
%endif                              ; OP_HAS_ZERO

%if OP_HAS_CARVE || OP_HAS_FETCH
; --- refusals, in the package's own words (SPEC.md 47, 59) -------------------
; TOAST_MAX is 24 characters and a cut message reads like a bug in the thing
; it is reporting on, so these are short on purpose.
%if OP_HAS_READ
TOASTSTR op_s_big, 'Parts do not fit'
TOASTSTR op_s_mem, 'Not enough memory'
TOASTSTR op_s_disk, 'No disk to read from'
TOASTSTR op_s_read, 'Cannot read my parts'
%endif
%if OP_HAS_FETCH
TOASTSTR op_s_lazy, 'Not a fetchable part'
%endif
%if OP_HAS_COMP && (OP_HAS_CARVE || OP_HAS_ZLAZY)
TOASTSTR op_s_zbad, 'A part will not unpack'
%endif
%if OP_HAS_ZLAZY
TOASTSTR op_s_spent, 'That part was dropped' ; ...and cannot come back: a
%endif                                      ; compressed lazy row's packed
                                            ; length is where the segment went
                                            ; (SPEC.md 20.12.7.4)
%endif                              ; OP_HAS_CARVE || OP_HAS_FETCH

%if OP_HAS_READ
%include "os88rseq.inc"         ; os88_rseq: op_read's and op_xload's READ_AT,
                                ; on READ_SEQ's walk (SPEC.md 18.4.8.1)
%endif

%ifdef OP_WANT_SELF
%include "os88pself.inc"        ; op_self: ONE compressed lazy row read and
                                ; expanded by the package itself, for a fetch
                                ; op_fetch cannot make (DOS-PARTS-PLAN 1.1).
                                ; A DEFINE, for OP_WANT_READ's reason: what
                                ; decides it is the program's calls
%endif
