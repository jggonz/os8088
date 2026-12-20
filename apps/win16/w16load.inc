; =============================================================================
; os8088 - apps/win16/w16load.inc
;
; THE NE LOADER (SPEC.md 124.3). It follows winevdm's krnl386/ne_segment.c
; (NE_LoadSegment, apply_relocations, NE_FixupSegmentPrologs) and task.c
; (the start registers), case for case, with three departures that are
; real mode's:
;
;   * every segment is FIXED, in ONE claim, at a paragraph of its own - no
;     selectors, nothing moves or is discarded (WIN16-PLAN.md D3);
;   * the whole file is read into a temporary claim first, so S2 refuses a
;     program larger than OSAPI_FILE_READ's 64KB;
;   * the relocations are checked in a first pass and applied in a second,
;     so a program with a missing import is refused before any of it is
;     touched, and the refusal can say how many are missing.
;
; tools/os88ne.py reads the same structures and is the reference for every
; offset used below.
; =============================================================================

W16_NSEGV equ 10                    ; w16l_segv's words (w16api.inc checks
%define W16_NSEGVP 10               ;   the segment equates' rows against it)

NE_FLAGS   equ 0x0C             ; the NE header, as SPEC.md 124.3 lists it
NE_AUTODATA equ 0x0E
NE_HEAP    equ 0x10
NE_STACK   equ 0x12
NE_IP      equ 0x14
NE_CS      equ 0x16
NE_SP      equ 0x18
NE_SS      equ 0x1A
NE_CSEG    equ 0x1C
NE_CMOD    equ 0x1E
NE_SEGTAB  equ 0x22
NE_MODTAB  equ 0x28
NE_IMPTAB  equ 0x2A
NE_ENTTAB  equ 0x04
NE_ENTLEN  equ 0x06
NE_ALIGN   equ 0x32
NE_NRESN   equ 0x20             ; the non-resident names' length...
NE_NRESOFF equ 0x2C             ; ...and their offset in the FILE, 32 bits
NE_EXETYP  equ 0x36

NEF_MULTI  equ 0x0002           ; ne_flags
NEF_PMODE  equ 0x0008
NEF_SELF   equ 0x0800
NEF_LINKERR equ 0x2000
NEF_LIB    equ 0x8000

NSF_DATA   equ 0x0001           ; segment flags
NSF_ITER   equ 0x0008
NSF_PRELOAD equ 0x0040
NSF_RELOC  equ 0x0100
NSF_DISCARD equ 0x1000

W16CL_BASE equ 0                ; the live table (SPEC.md 124.26.4), a segment:
W16CL_AGE  equ 2                ;   its paragraph (0 = not loaded), its age,
W16CL_FL   equ 4                ;   and W16CLF_*
W16CL_SIZE equ 6
W16CLF_DISC equ 1               ; discardable (124.26.1)
W16CLF_KEEP equ 2               ; ...but named by its number: never discarded
W16CLF_NEW  equ 4               ; ...its block taken at a launch, not yet filled
W16CLF_HOLD equ 8               ; ...loaded by a thunk, held while the segments
                                ;   its records kept are read (124.26.14; the
                                ;   real-mode arm only)
W16CLF_STAB equ 16              ; ...named by its number, on the arm: ONE selector
                                ;   for the module's life, not present while
                                ;   it is discarded (SPEC.md 124.26.12). Its own
                                ;   bit, not HOLD's: the arms are disjoint today,
                                ;   but a shared value is a trap for the next one
W16CLF_STO  equ 32              ; ...on the arm, its block is the STORE's: the
                                ;   base is a data selector there, the cell
                                ;   its code descriptor (SPEC.md 124.34.4.11)
W16CLF_CNT  equ 64              ; ...and counted in w16_cused (the program's)
%macro W16SBES 0                ; ES = segment BX/2's bytes: on the arm a store
%ifdef PKG_MEGA                 ;   block's selector while w16l_segfill fills it
    call w16l_sbes              ;   (SPEC.md 124.34.4.11)
%else
    W16SEG es, [w16_sbase + bx]
%endif
%endmacro
W16TK_SIZE equ 8                ; a thunk (124.26.2): jmp/call far, the segment,
W16TK_SEG  equ 5                ;   the entry's offset
W16TK_OFF  equ 6

; =============================================================================
; PART 5, W16P_LOAD (SPEC.md 124.18.7): the loader and the census run once a
; program, so their CODE is a part, fetched by the wake handler (w16_ldin) and
; dropped when the load returns. Their tables, strings and scratch stay in the
; image in `section .text`, read through DS, which is ours on both sides; a
; call into the image is ICALL, as the dialog part's are, and the image's own
; address in a stub's far pointer is DS, never this part's CS.
; =============================================================================
section .w16ld follows=.w16fp vstart=0 align=1
w16l_base:
    jmp short w16l_go               ; +0  tools/os88ovl.py: a short jump ...
    db 'W16LOADR'                   ; +2  ...before the cut mark
w16l_go:
; w16l_far - the image's one way in (w16_ldcall): near proc BX far-called.
; Every register and the flags pass through both ways.
w16l_far:
    call bx
    retf

; -----------------------------------------------------------------------------
; w16_load - read, check, lay out, relocate, and build the first frame
; in:  [w16_name], [w16_dir], [w16_vol]; the wake handler's context
; out: CF=0 ready to resume; CF=1 refused, [w16_l1]/[w16_l2] say why.
;      Clobbers AX, BX, CX, DX
; -----------------------------------------------------------------------------
w16_load:
    push bp
    push si
    push di
    push es
%ifdef PKG_MEGA
    xor ax, ax                      ; W16SEG0's window: segment 0 as a data
    xor cx, cx                      ;   selector, 64 KB (SEG_WIN, the same
    cwd                             ;   window at every load; SPEC.md
    mov bl, SEG_WIN                 ;   124.31.10). Refused, it stays 0 and
    call OSAPI_SEG                  ;   every access traps, as before
    jc .noseg0
    mov [w16_seg0], dx
.noseg0:
    push es                         ; the store, before the program asks for
    call w16l_tsto                  ;   a moveable block: its handles' ages
    pop es                          ;   are in it (SPEC.md 124.34.1.1)
%endif
%ifdef W16_STODBG
    mov al, 'B'
    ICALL w16_stodbg
%endif
    mov dx, [w16_dir]
    mov bl, [w16_vol]
    call OSAPI_FILE_GOTO_QM
    jnc .there
    mov si, w16_r_disk
    jmp .refuse0
.there:
    call OSAPI_FILE_DFREE           ; BX = sectors a cluster: READ_AT's unit
    jc .c512                        ;   (SPEC.md 124.10), asked once, here
    mov cl, 9
    shl bx, cl
    jnz .clus
.c512:
    mov bx, 512
.clus:
    mov [w16_clus], bx
    mov ax, W16_FCACHE * 1024       ; the cache: 8KB, or one cluster when a
    cmp bx, ax                      ;   cluster is larger (SPEC.md 124.20.1)
    jbe .csz
    mov ax, bx
.csz:
    mov [w16_csz], ax
    mov cl, 4                       ; PARAGRAPHS (SPEC.md 50.3.7): the cache
    shr ax, cl                      ; is a byte count, and the part may not
    xor cx, cx                      ; call OSAPI_MEM_P itself (SPEC.md
    mov bl, MEMP_CLAIM              ; 124.19.3)
    call OSAPI_MEM_P
    jnc .cached
    mov si, w16_r_mem
    jmp .refuse0
.cached:
    mov [w16_cseg], dx
    mov word [w16_clen], 0

    ; --- MZ, then NE ---------------------------------------------------------
    push ds
    pop es
    mov di, w16_hdr
    xor ax, ax
    xor dx, dx
    mov cx, 0x40
    call w16l_fread
    jc .notwin
    cmp word [w16_hdr], 0x5A4D      ; 'MZ'
    jne .notwin
    cmp word [w16_hdr + 0x18], 0x40 ; a new-format executable says so here
    jb .notwin
    mov ax, [w16_hdr + 0x3C]        ; e_lfanew, 32 bits (SETUP.EXE 3.1's is
    mov dx, [w16_hdr + 0x3E]        ;   230KB into the file)
    mov [w16_soff], ax
    mov [w16_soff + 2], dx
    mov di, w16_hdr
    mov cx, 0x40
    call w16l_fread
    jc .notwin
    cmp word [w16_hdr], 0x454E      ; 'NE'
    jne .notwin
    call w16l_tabend                ; AX = the tables' extent, CF=1 too far
    jc .bigtab
    mov [w16_fend], ax
    mov [w16_hpos], ax
    inc word [w16_hpos]             ; the records start word-aligned
    and word [w16_hpos], 0xFFFE
    call w16l_hclaim                ; the tables, to the paragraph
    jnc .tclaimed
    mov si, w16_r_mem
    jmp .refuse
.tclaimed:
    mov [w16_fseg], dx
    mov es, dx
    xor di, di
    mov ax, [w16_soff]
    mov dx, [w16_soff + 2]
    mov cx, [w16_fend]
    call w16l_fread
    jnc .tread
    mov si, w16_r_trunc
    jmp .refuse
.bigtab:
    mov si, w16_r_tabs
    jmp .refuse
.notwin:
    mov si, w16_r_notwin
    jmp .refuse
.tread:
    xor si, si                      ; the NE header is at the claim's 0
.isne:
    mov [w16_ne], si
    mov ax, [es:si + NE_FLAGS]
    mov di, w16_r_lib
    test ax, NEF_LIB
    jnz .flagref
    mov di, w16_r_self
    test ax, NEF_SELF
    jnz .flagref
    mov di, w16_r_linkerr
    test ax, NEF_LINKERR
    jnz .flagref
%ifndef PKG_MEGA                   ; the arm runs one (SPEC.md 124.31.4)
    mov di, w16_r_pmode
    test ax, NEF_PMODE
    jnz .flagref
%else
    mov byte [w16_lkmove], 1        ; ...and its locked blocks may move, as
%endif                              ;   any program's (SPEC.md 124.31.3)
    mov al, [es:si + NE_EXETYP]
    cmp al, 2                       ; Windows, or 0 (unknown - early linkers)
    je .exeok
    or al, al
    jz .exeok
    mov di, w16_r_os2
.flagref:
    mov si, di
    jmp .refuse
.exeok:
    mov ax, [es:si + NE_CSEG]
    or ax, ax
    jz .notwin
    cmp ax, W16_MAXSEG
    jbe .segok
    mov si, w16_r_segs
    jmp .refuse
.segok:
    mov [w16_nseg], ax
    mov ax, [es:si + NE_AUTODATA]
    or ax, ax
    jz .nodata
    cmp ax, [w16_nseg]
    jbe .dataok
.nodata:
    mov si, w16_r_nodata
    jmp .refuse
.dataok:
    cmp ax, [es:si + NE_SS]         ; the stack must be DGROUP (SPEC.md 124.2)
    jne .nodata
    mov ax, [es:si + NE_CMOD]
    cmp ax, 16
    jbe .modok
    mov si, w16_r_mods
    jmp .refuse
.modok:
    mov [w16_nmod], ax
    call w16l_opbegin               ; ONE OPERATION from here (SPEC.md 12.8.10)

    cmp byte [w16_ntk], 0           ; nothing bound yet (SPEC.md 124.19.1),
    jne .bound                      ;   unless a task runs: the table is
    call w16_bindinit               ;   every task's (124.28.2)
.bound:
    call w16_modules                ; which of the imported modules are ours,
    xor ax, ax                      ;   (a load of its own: the two folders
    mov [w16_winf], ax              ;   walked to afresh, SPEC.md 124.23.1.1)
    mov [w16_sysf], ax
    call w16l_libs                  ;   and its own libraries, loaded first
    jc .refused                     ;   (SPEC.md 124.23.1): lines written
    mov es, [w16_fseg]
    mov byte [w16_cdo], 1           ; the program's own: discardable code is
                                    ;   not laid out here (SPEC.md 124.26.1)
    call w16_layout                 ; sizes and the claim; CF=1 SI = reason
    jc .refuse
    call w16_copysegs               ; CF=1 SI = reason; ES = the tables NOW
    jc .refuse                      ;   (they grew, and may have moved)
    ICALL w16_copyres                ; the resource table, kept (SPEC.md 124.10)
    jc .refuse
    call w16l_cmake                 ; the module block (124.26.4); CF=1 SI = reason
    jc .refuse
    mov word [w16_nfix], 0
    xor al, al
    call w16_relocs                 ; pass 0: check every import (CF=1: [w16_l1/2])
    jc .refused
    ICALL w16x_mode                  ; the x87: native, emulated, or neither
    jc .refuse
    call w16l_segsup                ; the discardable ones loaded at launch
    jc .refused                     ;   (124.26.3), CF=1 lines written
    mov al, 1
    call w16_relocs                 ; pass 1: apply, in the claim's segments
    jc .refused
%ifndef PKG_MEGA
    call w16l_pend                  ; the segments it kept (124.26.14)
    jc .refused
%endif
    call w16_prologs
    call w16l_cfree                 ; the cache's work is done
    call w16_mkpsp
    call w16_frame                  ; CF=1 SI = reason
    jc .refuse
%ifndef PKG_MEGA                   ; (the arm: a 286 or better, no census)
%ifndef W16_CENSUS_ALWAYS             ; (a test build runs it on any CPU)
    cmp byte [w16_cpu186], 0        ; an 8088: the census decides
    jne .cpuok
%endif
    call w16_census                 ; CF=1: refused, lines written
    jc .refused
.cpuok:
%endif
    call w16l_keep                  ; part 5 kept for loading segments later
    jc .refuse                      ;   (124.26.3); CF=1 SI = reason
    mov es, [w16_fseg]              ; its module name, kept for
    mov si, [w16_ne]                ;   GetModuleHandle: the resident
    add si, [es:si + NE_RESTAB]     ;   names' first, 8 at most
    mov cl, [es:si]
    xor ch, ch
    cmp cx, 8
    jbe .mn
    mov cx, 8
.mn:
    mov di, w16_mname
    jcxz .mz
.mc:
    inc si
    mov al, [es:si]
    mov [di], al
    inc di
    loop .mc
.mz:
    mov byte [di], 0
    mov dx, [w16_fseg]              ; the file is no longer needed
    call OSAPI_MEM_FREE
    mov word [w16_fseg], 0
    mov byte [w16_cdo], 0
    mov al, [w16_cur]               ; the task's record (SPEC.md 124.28.1)
    mov ah, W16K_SIZE
    mul ah
    mov bx, ax
    mov ax, [w16_dgroup]
    mov [w16_task + bx + W16K_H], ax
    mov byte [w16_task + bx + W16K_ST], W16KS_RUN
    mov al, [w16_pgblk]              ; a claim (0) or a block (1) (124.28.5)
    mov [w16_task + bx + W16K_FL], al
    inc byte [w16_ntk]
    clc
    jmp short .out

.refuse0:                           ; SI = a line-1 reason, before any claim
.refuse:
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
.refused:
    mov byte [w16_cdo], 0
    call w16l_cfree
    mov dx, [w16_fseg]
    or dx, dx
    jz .nof
    call OSAPI_MEM_FREE
    mov word [w16_fseg], 0
.nof:
    mov dx, [w16_pseg]
    or dx, dx
    jz .nop
    call w16l_pfree
    mov word [w16_pseg], 0
.nop:
    stc
.out:
    pop es
    pop di
    pop si
    pop bp
    ret

; w16l_pclaim - AX = PARAGRAPHS: the program's segments' claim (w16_lay1)
; -> DX, CX = the paragraphs granted; CF=1 none. The first program's and the
; second task's are claims of WIN16's own; a later one's, or one whose claim is
; refused, is a block of the global heap (SPEC.md 124.28.5). [w16_pgblk] says
; which was given (1 = a block). Both in paragraphs (SPEC.md 50.3.7).
; Clobbers AX.
w16l_pclaim:
    mov byte [w16_pgblk], 0
%ifdef PKG_MEGA
    cmp byte [w16_ntk], 2           ; two tasks hold a claim at most
%else
    cmp byte [w16_ntk], 1           ; kern_big: the first's alone (124.28.5)
%endif
    jae .blk
    mov cx, ax
    W16VCLAIM                       ; AX = the paragraphs GRANTED (the
    jnc .got                        ;   arm: entered in the map, 124.31.3)
    cmp byte [w16_ntk], 0
    jne .try                        ; a later task goes on to a block
    stc                             ; the first program: refused (the cmp
    ret                             ;   above cleared CF)
.got:
    xchg ax, cx
    ret
.try:
    mov ax, cx
.blk:
    mov byte [w16_pgblk], 1
    mov cx, ax                      ; a heap block is what it was asked for
    ICALL w16_kclaimp
    ret

; w16l_pfree - DX = what w16l_pclaim gave: given back
w16l_pfree:
    cmp byte [w16_pgblk], 0
    jne .blk
    W16VFREE
    ret
.blk:
    ICALL w16_kfree
    ret

; -----------------------------------------------------------------------------
; w16_layout - every segment's size and paragraph, then the ONE claim
; in:  ES = the file, [w16_ne]; out: CF=0 [w16_pseg], [w16_sbase], [w16_slen],
;      [w16_dgroup], [w16_dgsize], [w16_psp], [w16_ptop]; CF=1 SI = reason
; DGROUP is minalloc + stack + heap (Wine's NE_CreateSegment), and must fit
; 64KB because SS = DS = it. It is laid out at the WHOLE 64KB when the arena
; has room, so the local heap can grow to its end, and at that size alone
; when not (SPEC.md 124.9): a segment here never moves, so DGROUP cannot be
; grown later the way Windows grew it.
; -----------------------------------------------------------------------------
w16_layout:
    mov byte [w16_dgfull], 1
    call w16_lay1
    jnc .out
    cmp si, w16_r_mem
    jne .no
    cmp byte [w16_dgfull], 0
    je .no
    mov byte [w16_dgfull], 0        ; the size the program asked for, then
    call w16_lay1
    ret
.no:
    stc
.out:
    ret

w16_lay1:
    push bp
    mov si, [w16_ne]
    mov di, si
    add di, [es:si + NE_SEGTAB]     ; DI -> the segment table
    xor bp, bp                      ; BP = paragraphs so far
    xor bx, bx                      ; BX = segment index * 2
.seg:
    mov ax, [es:di + 2]             ; length in the file (0 = 64KB with data)
    mov dx, [es:di + 6]             ; minalloc (0 = 64KB)
    test word [es:di + 4], NSF_ITER
    jz .noiter
    mov si, w16_r_iter
    pop bp
    stc
    ret
.noiter:
    ; size = max(length, minalloc) as a 17-bit DX:AX, 0 meaning 64KB in each
    xor cx, cx                      ; CX = the high bit
    or dx, dx
    jnz .minset
    inc cx                          ; minalloc 0: 64KB
.minset:
    mov ax, dx
    cmp word [es:di], 0             ; no data in the file: minalloc alone
    je .sized
    cmp word [es:di + 2], 0
    jne .len16
    xor ax, ax                      ; length 0 with data: 64KB
    mov cx, 1
    jmp short .sized
.len16:
    or cx, cx
    jnz .sized                      ; minalloc is already 64KB
    cmp [es:di + 2], ax
    jbe .sized
    mov ax, [es:di + 2]
.sized:
    ; DGROUP? add the stack and the heap
    mov si, [w16_ne]
    mov dx, bx
    shr dx, 1
    inc dx
    cmp dx, [es:si + NE_AUTODATA]
    jne .notdg
    add ax, [es:si + NE_STACK]
    adc cx, 0
    mov [w16_lbase], ax             ; the heap starts here (CX=1: refused below)
    add ax, [es:si + NE_HEAP]
    adc cx, 0
    cmp cx, 1                       ; more than 64KB
    ja .dgbig
    jb .dgok
    or ax, ax
    jz .dgok                        ; exactly 64KB
.dgbig:
    mov si, w16_r_dgbig
    pop bp
    stc
    ret
.dgok:
    cmp byte [w16_dgfull], 0
    je .dgset
    xor ax, ax                      ; the whole 64KB, the heap's to grow into
    mov cx, 1
.dgset:
    mov [w16_dgsize], ax            ; 0 = 64KB
.notdg:
    mov [w16_slen + bx], ax         ; 0 = 64KB
    mov word [w16_sbase + bx], 0
    call w16l_isdisc                ; discardable code: a block of the global
    jc .nextseg                     ;   heap when it is loaded (124.26.3)
    mov [w16_sbase + bx], bp        ; RELATIVE until the claim is made
    ; paragraphs = ceil(CX:AX / 16)
    add ax, 15
    adc cx, 0
    shr cx, 1
    rcr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1                       ; (CX is 0 after one shift)
    add bp, ax
    jc .huge                        ; a megabyte of segments
.nextseg:
    add di, 8
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .seg
    mov [w16_psp], bp               ; then the PSP-shaped block, 16 paragraphs
    add bp, W16_PSPP                ;   (the discard sweep finds the table
    jc .huge
    mov [w16_rtab], bp              ; then the kept resource table (w16res.inc)
                                    ;   after it: w16_gdiscard, 124.34.4.22)
    ICALL w16_rlayout
    add bp, ax
    jc .huge
    mov ax, bp                      ; PARAGRAPHS (SPEC.md 50.3.7): the image
    call w16l_pclaim                ;   pays the heap's granule, not a whole
    jnc .got                        ;   KB. CX = the paragraphs GRANTED
.huge:
    mov si, w16_r_mem
    pop bp
    stc
    ret
.got:
    mov [w16_pseg], dx
    mov ax, cx                      ; the top: base + what was granted
    add ax, dx
    mov [w16_ptop], ax
    ; zero the claim, 4KB at a time (BSS, the heap and the stack are zero)
    push es
    mov cx, bp                      ; paragraphs used
    mov bx, dx
.zero:
    W16SEG es, bx
    xor di, di
    xor ax, ax
    mov dx, cx
    cmp dx, 0x100
    jbe .last
    mov dx, 0x100
.last:
    push cx
    mov cx, dx
    shl cx, 1
    shl cx, 1
    shl cx, 1                       ; words = paragraphs * 8
    cld
    rep stosw
    pop cx
    add bx, dx
    sub cx, dx
    jnz .zero
    pop es
    ; absolute paragraphs
    mov dx, [w16_pseg]
    xor bx, bx
.abs:
    call w16l_isdisc                ; (not loaded: 0 stays)
    jc .absn
    add [w16_sbase + bx], dx
.absn:
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .abs
    add [w16_psp], dx
    add [w16_rtab], dx
    mov si, [w16_ne]
    mov bx, [es:si + NE_AUTODATA]
    dec bx
    shl bx, 1
    mov ax, [w16_sbase + bx]
%ifdef PKG_MEGA
    push cx                         ; the program's: a selector (124.31.3)
    mov cx, [w16_dgsize]
    call w16l_preach
    xor bl, bl
    ICALL w16_psel
    pop cx
%endif
    mov [w16_dgroup], ax
    pop bp
    clc
    ret

; -----------------------------------------------------------------------------
; w16_copysegs - each segment's bytes out of the file into its place, and its
; relocation records onto the end of the tables (SPEC.md 124.20.1)
; in:  ES = the tables; out: CF=1 SI = reason; ES = the tables, which grew and
;      may have MOVED ([w16_fseg] is current either way)
; -----------------------------------------------------------------------------
w16_copysegs:
    push bp
%ifdef PKG_MEGA
    mov word [w16l_dmax], 0         ; none left in the file yet (W16_RTDEF)
%endif
    mov di, [w16_ne]
    add di, [es:di + NE_SEGTAB]     ; DI = the segment table's offset in ES
    xor bx, bx
.seg:
    mov word [w16_rtoff + bx], 0
    mov ax, [es:di]                 ; sector
    or ax, ax
    jz .next                        ; nothing in the file: all zero
    call w16l_secoff                ; DX:AX = its offset in the file
    mov [w16_soff], ax
    mov [w16_soff + 2], dx
    mov cx, [es:di + 2]             ; length, 0 = 64KB
    call w16l_isdisc                ; discardable: its bytes are read when it
    jc .recs                        ;   is loaded (124.26.3), its records now
    push es
    push di
    W16SEG es, [w16_sbase + bx]
    xor di, di
    jcxz .whole
    call w16l_fread
    jmp short .copied
.whole:
    mov cx, 0x8000                  ; 64KB is two halves: CX cannot say it
    call w16l_fread
    jc .copied
    mov ax, [w16_soff]
    mov dx, [w16_soff + 2]
    add ax, 0x8000
    adc dx, 0
    mov di, 0x8000
    mov cx, 0x8000
    call w16l_fread
.copied:
    pop di
    pop es
    jc .trunc
.recs:
    mov es, [w16_fseg]
    test word [es:di + 4], NSF_RELOC
    jz .next
    mov ax, [w16_soff]              ; the records follow the bytes
    mov dx, [w16_soff + 2]
    mov cx, [es:di + 2]
    add ax, cx
    adc dx, 0
    or cx, cx
    jnz .roff
    inc dx                          ; after 64KB
.roff:
    mov [w16_soff], ax
    mov [w16_soff + 2], dx
    push es
    push di
    push ds
    pop es
    mov di, w16_hdr                 ; the count, first
    mov cx, 2
    call w16l_fread
    pop di
    pop es
    jc .trunc
%ifdef PKG_MEGA
    call w16l_isdisc                ; a discardable segment's records stay in
    jc .defer                       ;   the file, read again for the check
%endif                              ;   pass and when it loads: the map's room
                                    ;   (W16_RTDEF, SPEC.md 124.20.1)
    mov ax, [w16_hdr]
    cmp ax, 0x1FFE                  ; more than any 64KB could hold
    ja .big
    mov cl, 3
    shl ax, cl
    add ax, 2                       ; AX = the count and the records
    mov cx, ax
    add ax, [w16_hpos]
    jc .big
    cmp ax, 0xFFF0
    ja .big
    call w16l_hgrow                 ; to AX bytes; ES = the tables, CF=1 none
    jc .mem
    push di
    mov di, [w16_hpos]
    mov [w16_rtoff + bx], di
    add [w16_hpos], cx
    mov ax, [w16_soff]
    mov dx, [w16_soff + 2]
    call w16l_fread
    pop di
    jc .trunc
.next:
    add di, 8
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .seg
    mov es, [w16_fseg]
    pop bp
    clc
    ret
.trunc:
    mov si, w16_r_trunc
    jmp short .fail
%ifdef PKG_MEGA
.defer:
    mov ax, [w16_hdr]               ; the most of them sizes the module
    cmp ax, [w16l_dmax]             ;   block's room (w16l_cmake)
    jbe .dmax
    mov [w16l_dmax], ax
.dmax:
    mov word [w16_rtoff + bx], W16_RTDEF
    jmp .next
%endif
.big:
    mov si, w16_r_tabs
    jmp short .fail
.mem:
    mov si, w16_r_mem
.fail:
    mov es, [w16_fseg]
    pop bp
    stc
    ret

%ifdef PKG_MEGA
; w16l_drecs - the check pass's records of a segment w16_copysegs left in the
; file (W16_RTDEF, SPEC.md 124.20.1): its count and records read into the
; module block's relocation room, as w16l_segfill reads them. in: ES = the
; tables, DI -> the segment's row. out: CF=0 ES = the module block, SI -> the
; count word; CF=1 the file ended first. Keeps BX, DI.
w16l_drecs:
    push ax
    push cx
    push dx
    mov ax, [es:di]                 ; its bytes, and then its records
    call w16l_secoff
    mov cx, [es:di + 2]
    add ax, cx
    adc dx, 0
    or cx, cx
    jnz .at
    inc dx                          ; after 64KB
.at:
    push di
    W16SEG es, [w16_cmb]
    mov di, [w16_crel]
    push dx
    push ax
    mov cx, 2
    call w16l_fread
    pop ax
    pop dx
    jc .out
    mov cx, [es:di]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    jz .out                         ; (CF=0)
    add ax, 2
    adc dx, 0
    add di, 2
    call w16l_fread
.out:
    pop di
    mov si, [w16_crel]
    pop dx
    pop cx
    pop ax
    ret
%endif

; w16l_secoff - AX = a sector -> DX:AX = sector << ne_align (ES = the tables)
w16l_secoff:
    push cx
    push si
    mov si, [w16_ne]
    mov cl, [es:si + NE_ALIGN]
    or cl, cl
    jnz .al
    mov cl, 9
.al:
    and cl, 15
    xor dx, dx
.sh:
    shl ax, 1
    rcl dx, 1
    dec cl
    jnz .sh
    pop si
    pop cx
    ret

; w16l_opbegin - begin the load's ONE file operation (SPEC.md 12.8.10), sized
; from what a load really reads: every segment with bytes in the file that is
; not discardable code - those are read when first called, under no bar
; (SPEC.md 124.26.3) - and, on the first program, the SMALLEST System font's
; packed length, which w16_facein fetches before w16_wake ends it. A later
; task's load ends at its own w16_ldin call (w16task.inc). The tables already
; read and a library's segments are not in it: an under-estimate, which
; clamps full early, where the whole file would be an over-estimate that
; never fills. Refused (a wider operation open), the transfers report as
; always. in: ES = the tables, [w16_ne], [w16_nseg]. Keeps all
w16l_opbegin:
    push ax
    push bx
    push cx
    push dx
    push di
    mov al, [w16_cdo]
    push ax
    mov byte [w16_cdo], 1           ; the program's own: isdisc answers
    mov di, [w16_ne]
    add di, [es:di + NE_SEGTAB]
    xor bx, bx
    xor cx, cx                      ; DX:CX = the bytes
    xor dx, dx
.seg:
    cmp word [es:di], 0             ; nothing in the file
    je .next
    call w16l_isdisc
    jc .next
    mov ax, [es:di + 2]             ; length, 0 = 64KB
    add cx, ax
    adc dx, 0
    or ax, ax
    jnz .next
    inc dx
.next:
    add di, 8
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .seg
    cmp byte [w16_ntk], 0           ; the first program: and its face
    jne .go
    add cx, [op_table + OP_T_ROWS + W16P_SYS08 * OP_ROW + OP_R_ZKB]
    adc dx, 0
.go:
    mov ax, cx
    or ax, dx
    jz .none                        ; DX:CX = 0 would be an END
    call OSAPI_FS_OP
.none:
    pop ax
    mov [w16_cdo], al
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16l_b2p - AX = bytes -> AX = paragraphs, rounded up (to 1000h for FFF1h
; and over: the add's carry is the quotient's bit 12). Keeps all but AX and
; the flags
w16l_b2p:
    add ax, 15
    rcr ax, 1                       ; (the carry is bit 16)
    shr ax, 1
    shr ax, 1
    shr ax, 1
    ret

; w16l_hclaim - AX = the tables' bytes: claimed in PARAGRAPHS (SPEC.md
; 50.3.7) -> DX, [w16_htp] = the paragraphs granted; CF=1 none. Keeps all
; but AX, CX, DX
w16l_hclaim:
    call w16l_b2p
    push bx
    xor cx, cx                      ; no page-safe head
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P                ; AX = the paragraphs GRANTED
    pop bx
    mov [w16_htp], ax
    ret

; w16l_hgrow - make the tables' claim hold AX bytes. out: CF=0 ES = it (and
; [w16_fseg]); CF=1 no memory. Keeps all but ES.
w16l_hgrow:
    push ax
    push bx
    push cx
    push dx
    call w16l_b2p                   ; AX = paragraphs (SPEC.md 50.3.7)
    cmp ax, [w16_htp]
    jbe .fits
    mov dx, [w16_fseg]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P                ; DX = its base now, AX = granted
    jc .out
    mov [w16_fseg], dx
    mov [w16_htp], ax
.fits:
    mov es, [w16_fseg]
    clc
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16l_tabend - the NE header in [w16_hdr]: AX = how far its tables reach
; from it, CF=1 past 64KB. Each table's offset is a word from the header;
; the imported names have no length and run to the entry table (SPEC.md
; 124.20.1), so they are taken to end where the farthest other table does.
w16l_tabend:
    push bx
    push cx
    mov ax, [w16_hdr + NE_CSEG]     ; segments: 8 bytes each
    mov cl, 3
    shl ax, cl
    jc .far
    add ax, [w16_hdr + NE_SEGTAB]
    jc .far
    mov bx, [w16_hdr + NE_CMOD]     ; modules: a word each
    shl bx, 1
    jc .far
    add bx, [w16_hdr + NE_MODTAB]
    jc .far
    call .max
    mov bx, [w16_hdr + NE_ENTTAB]
    add bx, [w16_hdr + NE_ENTLEN]
    jc .far
    call .max
    mov bx, [w16_hdr + NE_RSRCTAB]
    call .max
    mov bx, [w16_hdr + NE_RESTAB]
    call .max
    mov bx, [w16_hdr + NE_IMPTAB]
    inc bx
    jz .far
    call .max
    cmp ax, 0x40                    ; at least the header itself
    jae .ok
    mov ax, 0x40
.ok:
    cmp ax, 0xF000                  ; room for the relocations behind them
    ja .far
    clc
    jmp short .out
.far:
    stc
.out:
    pop cx
    pop bx
    ret
.max:
    cmp bx, ax
    jbe .m
    mov ax, bx
.m:
    ret

; -----------------------------------------------------------------------------
; w16l_fread - CX bytes (1-65535) at file offset DX:AX to ES:DI, through the
; cluster cache (SPEC.md 124.20.1). The program's folder is current.
; out: CF=1 the file ended first or would not read. Keeps all but AX, CX, DX
; (and the bytes at ES:DI).
; -----------------------------------------------------------------------------
w16l_fread:
    push bx
    push si
    push di
    push bp
    cld
.loop:
    jcxz .done
    call .hit                       ; BX = the offset in the cache, CF=1 miss
    jnc .copy
    call .fill
    jc .err
    call .hit
    jc .err                         ; past what the file holds
.copy:
    mov bp, [w16_clen]
    sub bp, bx                      ; BP = what the cache has from there
    cmp bp, cx
    jbe .n
    mov bp, cx
.n:
    push cx
    push ds
    mov si, bx
    mov cx, bp
    mov ds, [w16_cseg]
    rep movsb
    pop ds
    pop cx
    add ax, bp
    adc dx, 0
    sub cx, bp
    jmp short .loop
.done:
    clc
    jmp short .out
.err:
    stc
.out:
    pop bp
    pop di
    pop si
    pop bx
    ret
; .hit - DX:AX inside the cache? BX = its offset there, CF=0; else CF=1
.hit:
    push dx
    mov bx, ax
    sub bx, [w16_cbase]
    sbb dx, [w16_cbase + 2]
    jnz .no                         ; below it, or 64KB and more past it
    cmp bx, [w16_clen]
    jae .no
    pop dx
    clc
    ret
.no:
    pop dx
    stc
    ret
; .fill - the cache from the cluster holding DX:AX. CF=1 a read error
.fill:
    push ax
    push cx
    push dx
    push es
    push di
    mov bx, [w16_clus]
    dec bx
    not bx
    and ax, bx
    mov [w16_cbase], ax
    mov [w16_cbase + 2], dx
    mov word [w16_clen], 0
    mov es, [w16_cseg]
    xor bx, bx
    mov cx, [w16_csz]
    mov si, w16_name
    call OSAPI_FILE_READ_AT         ; DX:AX = the bytes delivered
    jc .ferr
    or dx, dx
    jz .f16
    mov ax, [w16_csz]
.f16:
    mov [w16_clen], ax
    clc
.ferr:
    pop di
    pop es
    pop dx
    pop cx
    pop ax
    ret

; w16l_cfree - the cache, given back. Keeps all.
w16l_cfree:
    push dx
    xor dx, dx
    xchg dx, [w16_cseg]
    or dx, dx
    jz .none
    call OSAPI_MEM_FREE
.none:
    pop dx
    ret

; -----------------------------------------------------------------------------
; w16_modules - [w16_modid]: each imported module's W16M_*, or 0xFF
; in:  ES = the file
; -----------------------------------------------------------------------------
w16_modules:
    push si
    push di
    xor bx, bx
.mod:
    cmp bx, [w16_nmod]
    jae .done
    call w16_modname                ; ES:SI -> the pascal name
    call w16_modfind                ; AL = W16M_* or 0xFF
    mov [w16_modid + bx], al
    inc bx
    jmp short .mod
.done:
    pop di
    pop si
    ret

; w16_modname - ES:SI -> module BX's pascal name in the imported-names table
w16_modname:
    push ax
    push bx
    mov si, [w16_ne]
    mov ax, [es:si + NE_IMPTAB]
    add ax, si
    shl bx, 1
    add bx, si
    add bx, [es:si + NE_MODTAB]
    mov si, [es:bx]
    add si, ax
    pop bx
    pop ax
    ret

; w16_modfind - ES:SI = a pascal name; out AL = its W16M_* or 0xFF
w16_modfind:
    push bx
    push cx
    push di
    mov di, w16_modnames
    xor bx, bx
.try:
    mov cl, [di]
    or cl, cl
    jz .none
    cmp cl, [es:si]
    jne .skip
    push si
    push di
    xor ch, ch
.cmp:
    inc si
    inc di
    mov al, [es:si]
    cmp al, 'a'
    jb .up
    cmp al, 'z'
    ja .up
    sub al, 0x20
.up:
    cmp al, [di]
    jne .ne
    loop .cmp
    pop di
    pop si
    mov al, bl
    jmp short .out
.ne:
    pop di
    pop si
.skip:
    mov cl, [di]
    xor ch, ch
    add di, cx
    inc di
    inc bx
    jmp short .try
.none:
    mov al, 0xFF
.out:
    pop di
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; w16_relocs - every segment's relocation records
; in:  AL = 0 check (count what is missing), 1 apply, 2 SEED the census
;      (w16cens.inc: every internal far pointer and offset names code);
;      ES = the file
; out: CF=1 refused: [w16_l1]/[w16_l2] written
; -----------------------------------------------------------------------------
w16_relocs:
    push bp
    push si
    push di
    mov [w16_rpass], al
    mov si, [w16_ne]
    mov di, si
    add di, [es:si + NE_SEGTAB]
    xor bx, bx                      ; BX = segment index * 2
.seg:
    test word [es:di + 4], NSF_RELOC
    jz .nextseg
    cmp byte [w16_rpass], 1         ; applying: a discardable segment's own are
    jne .recs                       ;   applied as it is loaded (124.26.3)
    call w16l_isdisc
    jc .nextseg
.recs:
    mov si, [w16_rtoff + bx]        ; read with the segment (SPEC.md 124.20.1)
    or si, si
    jz .nextseg
%ifdef PKG_MEGA
    push es
    cmp si, W16_RTDEF               ; left in the file: read into the module
    jne .kept                       ;   block's room, whose tables are the
    call w16l_drecs                 ;   file's at the same offsets, so ES:DI
    jc .dtrunc                      ;   is still this segment's row
.kept:
%endif
    mov cx, [es:si]                 ; the record count
    add si, 2
    jcxz .segdone
.rec:
    push cx
    call w16_reloc1                 ; ES:SI -> the record, BX = the segment
    pop cx
    jc .rfail
    add si, 8
    loop .rec
.segdone:
%ifdef PKG_MEGA
    pop es
%endif
.nextseg:
    add di, 8
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .seg
    jmp short .ok                   ; a missing import is bound, not refused
.rfail:
%ifdef PKG_MEGA
    pop es
%endif
.fail:
    stc
    jmp short .out
%ifdef PKG_MEGA
.dtrunc:
    pop es
%endif
.trunc:
    mov si, w16_r_trunc
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
    stc
    jmp short .out
.ok:
    clc
.out:
    pop di
    pop si
    pop bp
    ret

; -----------------------------------------------------------------------------
; w16_reloc1 - one record (winevdm's apply_relocations, one iteration)
; in:  ES:SI -> {addr type, kind, offset, target1, target2}; BX = segment * 2;
;      [w16_rpass]. out: CF=1 a refusal written (pass 1 only - pass 0 counts)
; -----------------------------------------------------------------------------
w16_reloc1:
    push bx
    push si
    push di
    mov [w16_rseg], bx
    mov al, [es:si + 1]
    and al, 3
    cmp al, 3                       ; an OS fixup: the x87's (SPEC.md 124.5)
    jne .notos
    cmp byte [w16_rpass], 1
    je .osfix
    ja .os0
    inc word [w16_nfix]             ; pass 0 counts them
.os0:
    jmp .ok
.osfix:
    mov di, [es:si + 2]             ; one site, patched for this machine
    mov cl, [es:si + 4]
    push es
    mov bx, [w16_rseg]
    W16SBES
    ICALL w16x_osfix
    pop es
    jmp .ok
.notos:
    cmp al, 0
    je .internal
    mov dx, [es:si + 4]             ; target1 = the module, 1-based
    dec dx
    cmp dx, [w16_nmod]
    jae .missing
    mov di, dx
    mov dl, [w16_modid + di]
    cmp dl, 0xFF
    je .missing
    test dl, W16M_LIB               ; a library's: its own address (124.23.3)
    jnz .lib
    cmp al, 2                       ; by name: the few names we know
    jne .byord
    call w16_byname                 ;   (w16_bynm) as the ordinals they are
    jc .missing
    jmp short .named
.byord:
    mov ax, [es:si + 6]             ; the ordinal
.named:
    call w16_findexp                ; DL = module, AX = ordinal -> AX = row
    jc .missing
    cmp ax, W16_D3ROW               ; DOS3Call: int 21h itself, no gate
    jne .nd3                        ;   (SPEC.md 124.15.3)
    mov ax, w16k_dos3call
    W16ICS dx                       ; the image's segment (this part's CS is not)
    jmp .apply
.nd3:
    cmp ax, W16_FPROW               ; __FPMATH: the emulator's, or ours
    jne .nfp
    cmp byte [w16_rpass], 0
    jne .fpbind
    inc word [w16_nfix]
    jmp .ok
.fpbind:
    xor ax, ax
%ifdef PKG_MEGA
    mov dx, [w16x_fcs]              ; the copy's code half (w16x87.inc)
%else
    mov dx, [w16_fpseg]
%endif
    cmp byte [w16_fpm], W16FP_EMU
    je .apply
    mov ax, w16x_fpmath
    W16ICS dx                       ; the image's segment (this part's CS is not)
    jmp .apply
.nfp:
    cmp ax, W16_WFROW               ; __WINFLAGS: a constant, its value
    jne .ahinc
    ICALL w16k_getwinflags           ; AX (DX = 0)
    jmp .apply
.ahinc:
    mov dx, ax                      ; the segment equates: their paragraphs
    sub dx, W16_SEGROW              ;   (SPEC.md 124.27.1)
    cmp dx, W16_NSEGV
    jae .ahi
    push di
    mov di, dx
    shl di, 1
    mov dx, [cs:w16l_segv + di]
    pop di
%ifdef PKG_MEGA
    push ax                         ; the arm: a 64 KB window over it
    push bx                         ;   (SEG_WIN; SPEC.md 124.31.6), the
    push cx                         ;   same one at every fixup
    xor ax, ax
    xor cx, cx
    mov bl, SEG_WIN
    call OSAPI_SEG                  ; DX = the window
    pop cx
    pop bx
    pop ax
%endif
    jmp short .equate
.ahi:
%ifdef PKG_MEGA
    mov dx, 8                       ; __AHINCR and __AHSHIFT: a selector's
    cmp ax, W16_AHROW               ;   step (SPEC.md 124.31.6)
    je .equate
    mov dx, 3
%else
    mov dx, 0x1000                  ; __AHINCR and __AHSHIFT: their values
    cmp ax, W16_AHROW               ;   (SPEC.md 124.20.3)
    je .equate
    mov dx, 12
%endif
    cmp ax, W16_AHROW + 1
    jne .stub
.equate:
    mov ax, dx
    xor dx, dx
    jmp .apply
.stub:
    call w16_bindrow                ; the row's slot (SPEC.md 124.19.1)
    jc .nbind
    mov dx, ax                      ; the stub: our CS : w16_stubs + slot * 4
    shl ax, 1
    shl ax, 1
    add ax, w16_stubs
    W16ICS dx                       ; the image's segment (this part's CS is not)
    jmp .apply
.nbind:
    pop di
    pop si
    pop bx
    mov si, w16_r_nbind
    jmp .refusal
.lib:
    cmp byte [w16_rpass], 1         ; pass 0 checks nothing (bound, or bound
    jne .ok                         ;   missing), and pass 2 seeds nothing
    mov bl, dl
    and bl, ~W16M_LIB & 0xFF
    xor cl, cl                      ; by ordinal: CL = 0, AX = it
    mov al, [es:si + 1]             ; the kind, again
    and al, 3
    cmp al, 2
    mov ax, [es:si + 6]             ; (mov keeps the flags)
    jne .libord
    mov di, [w16_ne]                ; by name: the imported-names table
    add ax, [es:di + NE_IMPTAB]
    add ax, di
    mov di, ax
    mov cl, [es:di]
    inc di
    or cl, cl
    jz .missing
.libord:
    ICALL w16_libproc               ; -> DX:AX, CF=1 not exported. A library's
    jnc .apply                      ;   discardable code is a thunk, and a
                                    ;   segment or an offset alone takes the
                                    ;   thunk's half (SPEC.md 124.34.4.16)
.missing:                           ; SPEC.md 124.12: bound to a stub that
    cmp byte [w16_rpass], 1         ;   ends the program, naming it, if it is
    jne .ok                         ;   ever CALLED
    mov ax, [es:si + 4]
    mov [w16_mmod], ax
    mov ax, [es:si + 6]
    mov [w16_mord], ax
    mov al, [es:si + 1]
    and al, 3
    mov [w16_mkind], al
    call w16_missbind               ; -> DX:AX = the stub; CF=1 the table is full
    jnc .apply
    pop di
    pop si
    pop bx
    mov si, w16_r_toomany
.refusal:
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
    stc
    ret
.internal:
    mov al, [es:si + 4]             ; target1's low byte: a segment, or 0xFF
    cmp al, 0xFF
    jne .fixed
    mov ax, [es:si + 6]             ; a movable entry: its ordinal
    call w16_entrypt                ; -> DX = segment number, AX = offset
    jc .bad
    test byte [es:NE_FLAGS], NEF_PMODE ; a call: through the thunk when the
    jnz .ownseg                     ;   segment is discardable (124.26.2);
                                    ;   a protected-mode-only program's,
                                    ;   any type, the segment's own, kept
                                    ;   (124.26.2.1)
    call w16l_tothk
    jc .apply
    jmp short .seg
.fixed:
    xor ah, ah
    mov dx, ax
    mov ax, [es:si + 6]
%ifndef PKG_MEGA
    call w16l_c3                    ; CL = 0 as before, 1 applied through
    cmp cl, 1                       ;   thunks, 2 no memory (SPEC.md
    jb .ownseg                      ;   124.26.14)
    ja .c3mem
    jmp .ok
.c3mem:
    pop di
    pop si
    pop bx
    mov si, w16_r_mem
    jmp .refusal
%endif
.ownseg:
    call w16l_keepck                ; a discardable one named so: kept (124.26.1)
.seg:
    or dx, dx
    jz .bad
    cmp dx, [w16_nseg]
    ja .bad
    cmp byte [w16_rpass], 2         ; the census's seeds: os88ne.py takes
    jne .segaddr                    ; RA_FARPTR (3) and RA_OFFSET (5)
    mov cl, [es:si]
    and cl, 0x7F
    cmp cl, 3
    je .seedit
    cmp cl, 5
    jne .ok
.seedit:
%ifndef PKG_MEGA
    call w16c_seed                  ; DX = the segment number, AX = offset
%endif
    jmp short .ok
.segaddr:
    mov di, dx
    dec di
    shl di, 1
    mov dx, [w16_sbase + di]
%ifdef PKG_MEGA
    push ax                         ; the segment's selector (124.31.4)
    push bx
    mov bx, di
    mov ax, dx
    call w16l_ssel
    mov dx, ax
    pop bx
    pop ax
%endif
.apply:                             ; DX:AX = the target
    cmp byte [w16_rpass], 1         ; only pass 1 writes
    jne .ok
    mov cl, [es:si]                 ; the address type
    and cl, 0x7F
    mov di, [es:si + 2]             ; the first site
    mov ch, [es:si + 1]
    push es
    mov bx, [w16_rseg]
    W16SBES
    ICALL w16_inrange                ; the FIRST site must be in the segment
    jc .applied
    test ch, 4                      ; additive: that one site, added
    jz .chain
    call w16_site
    jmp short .applied
.chain:                             ; a chain: each site holds the next, read
    mov bp, 0x4000                  ; BEFORE it is written; 0xFFFF ends it,
.link:                              ; and so - silently, as in winevdm - does
    mov bx, [es:di]                 ; a next site outside the segment. BP
    call w16_site                   ; bounds a chain that loops
    jc .applied
    cmp bx, di
    je .chained
    mov di, bx
    cmp di, 0xFFFF
    je .chained
    ICALL w16_inrange
    jc .chained
    dec bp
    jnz .link
.chained:
    clc
.applied:
    pop es
    jc .bad
.ok:
    clc
    pop di
    pop si
    pop bx
    ret
.bad:
    pop di
    pop si
    pop bx
    mov si, w16_r_reloc
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
    stc
    ret

; w16_byname - an import by NAME, as the ordinal it is (SPEC.md 124.5.2:
; CALC 3.00 imports WIN87EM's __FPMATH so). in: DL = the module, ES:SI -> the
; record, ES = the file; out: AX = the ordinal, CF=1 not a name in w16_bynm
w16_byname:
    push bx
    push cx
    push si
    push di
    mov bx, [w16_ne]
    mov ax, [es:bx + NE_IMPTAB]
    add ax, bx
    jc .no
    add ax, [es:si + 6]             ; target2: the name's offset in the table
    jc .no
    mov si, ax
    inc ax
    jz .no
    cmp ax, [w16_fend]
    jae .no
    mov cl, [es:si]                 ; the whole name inside the file
    xor ch, ch
    add ax, cx
    jc .no
    cmp ax, [w16_fend]
    ja .no
    mov di, w16_bynm
.t:
    mov al, [di]
    cmp al, 0xFF
    je .no
    cmp al, dl
    jne .skip
    mov cl, [di + 3]
    cmp cl, [es:si]
    jne .skip
    xor ch, ch
    xor bx, bx
.c:
    mov al, [di + 4 + bx]
    cmp al, [es:si + 1 + bx]
    jne .skip
    inc bx
    loop .c
    mov ax, [di + 1]
    clc
    jmp short .out
.skip:
    mov cl, [di + 3]
    xor ch, ch
    add di, cx
    add di, 4
    jmp short .t
.no:
    stc
.out:
    pop di
    pop si
    pop cx
    pop bx
    ret

; the segment equates' values, in their rows' order (W16_SEGROW, w16api.inc):
; __ROMBIOS, __0000H, __0040H, __A000H, __B000H, __B800H, __C000H, __D000H,
; __E000H, __F000H
w16l_segv:                          ; (W16_NSEGV words, the file's head)
    dw 0xF000, 0x0000, 0x0040, 0xA000, 0xB000, 0xB800, 0xC000, 0xD000
    dw 0xE000, 0xF000

section .text                       ; (w16_inrange is w16x87.inc's too)
w16_bynm:                           ; module, ordinal, the name (pascal)
    db W16M_WIN87EM
    dw 1
    db 8, '__FPMATH'
    db W16M_GDI                     ; WPCSHAR1.DLL's by name (SPEC.md 124.34.2)
    dw 45
    db 12, 'SELECTOBJECT'
    db 0xFF

; w16_inrange - CF=1 if a WORD at DI is not inside segment [w16_rseg]
w16_inrange:
    push bx
    mov bx, [w16_rseg]
    mov bx, [w16_slen + bx]
    or bx, bx
    jz .big                         ; 64KB: any offset but the very last
    dec bx
    cmp di, bx                      ; DI + 2 <= length
    jae .out                        ; (CF=0 here would be wrong: jae is CF=0)
    pop bx
    clc
    ret
.big:
    cmp di, 0xFFFF
    je .out
    pop bx
    clc
    ret
.out:
    pop bx
    stc
    ret

section .w16ld
%ifdef PKG_MEGA
; w16l_ssel - the arm's selector for one of the program's segments (SPEC.md
; 124.31.4): AX = its paragraph ([w16_sbase + BX]), BX = its index * 2, ES =
; the tables -> AX = SEG_SUBC's code half for a code segment, a data selector
; for a data one, each reaching [w16_slen + BX]; a LIBRARY's DGROUP its
; block's handle descriptor, odd, the value its hInstance and its prologs'
; DS are (SPEC.md 124.25.23). Keeps every other register.
w16l_ssel:
    push dx
    mov dx, bx                      ; its number: a stable selector first
    shr dx, 1                       ;   (SPEC.md 124.26.12)
    inc dx
    call w16l_stabget               ; CF=0: AX = it
    jnc .stabp
    push cx
    push si
    mov si, [w16_ne]
    cmp dx, [es:si + NE_AUTODATA]
    jne .notdg
    test byte [es:si + NE_FLAGS + 1], NEF_LIB >> 8
    jz .notdg
    ICALL w16_pblk                  ; a library's DGROUP is a global block
    jmp short .dgp
.notdg:
    add si, [es:si + NE_SEGTAB]
    shl bx, 1
    shl bx, 1
    mov cl, 1
    test word [es:si + bx + 4], NSF_DATA
    jz .code
    xor cl, cl
.code:
    shr bx, 1
    shr bx, 1
    ICALL w16_ssel
.dgp:
    pop si
    pop cx
.stabp:
    pop dx
    ret

; w16l_thkcs - DX = the thunks' paragraph -> DX = the module block's code
; half there, which a program far-calls a thunk through. Keeps the rest.
w16l_thkcs:
    or dx, dx                       ; (no thunks: none)
    jz .ret
    push ax
    push bx
    push cx
    xor ax, ax                      ; DX = the thunks' selector (w16l_tnew):
    xor cx, cx                      ;   the pair based there, its code half
    mov bl, SEG_SUBC
    call OSAPI_SEG
    jc .no
    sub dx, 8
.no:
    pop cx
    pop bx
    pop ax
.ret:
    ret

; w16l_preach - CX = bytes (0 = 64KB) -> CX = paragraphs that reach them, 0
; meaning 64KB (w16_psel's). Keeps every other register.
w16l_preach:
    add cx, 15
    jc .all
    shr cx, 1
    shr cx, 1
    shr cx, 1
    shr cx, 1
    ret
.all:
    xor cx, cx
    ret
%endif
; w16_site - write DX:AX at ES:DI by address type CL; CH bit 2 = additive.
; out CF=1 an address type WIN16 does not know
w16_site:
    test ch, 4
    jnz .add
    cmp cl, 0                       ; low byte
    je .lob
    cmp cl, 2                       ; segment
    je .sel
    cmp cl, 3                       ; far pointer
    je .far
    cmp cl, 5                       ; offset
    je .off
.bad:
    stc
    ret
.lob:
    mov [es:di], al
    clc
    ret
.sel:
    mov [es:di], dx
    clc
    ret
.far:
    call w16_site4                  ; four bytes, where w16_inrange checked
    jc .bad                         ;   the first two
    mov [es:di], ax
    jmp short .far2
.off:
    mov [es:di], ax
    clc
    ret
.add:
    cmp cl, 0
    je .alob
    cmp cl, 2
    je .asel
    cmp cl, 3
    je .afar
    cmp cl, 5
    jne .bad
    add [es:di], ax
    clc
    ret
.alob:
    add [es:di], al
    clc
    ret
.asel:
    cmp word [es:di], 0             ; Borland's additive selector at zero
    jne .aok
    mov [es:di], dx
.aok:
    clc
    ret
.afar:
    call w16_site4
    jc .bad
    add [es:di], ax
.far2:
    mov [es:di + 2], dx
    clc
    ret

; w16_site4 - CF=1 if a far pointer at DI runs past segment [w16_rseg]:
; DI <= length - 4, 0 (64KB) giving FFFC. A segment shorter than 4 bytes is
; a paragraph of its claim, so its far pointer still lands in its own padding.
w16_site4:
    push bx
    mov bx, [w16_rseg]
    mov bx, [w16_slen + bx]
    sub bx, 4
    cmp bx, di
    pop bx
    ret

; -----------------------------------------------------------------------------
; w16_entrypt - entry ordinal AX -> DX = segment number, AX = offset
; out: CF=1 no such entry, or a constant. ES = the file. The entry table is
; bundles: a count, an indicator (0 = skip that many ordinals, 0xFF =
; movable, 6 bytes an entry: flags, int 3Fh, segment, offset; 0xFE = a
; constant; else the fixed segment, 3 bytes an entry: flags, offset).
; -----------------------------------------------------------------------------
w16_entrypt:
    push bx
    push cx
    push si
    push di
    push bp
    mov si, [w16_ne]
    mov bx, si
    add si, [es:bx + NE_ENTTAB]
    mov bx, ax                      ; BX = the ordinal wanted
    mov cx, 1                       ; CX = this bundle's first ordinal
.bundle:
    xor ax, ax
    mov al, [es:si]                 ; AX = count
    or al, al
    jz .none
    mov dl, [es:si + 1]             ; DL = indicator
    add si, 2
    or dl, dl
    jnz .live
    add cx, ax
    jmp short .bundle
.live:
    mov di, 3
    cmp dl, 0xFF
    jne .size
    mov di, 6
.size:
    mov bp, bx
    sub bp, cx                      ; the index in this bundle
    jb .none
    cmp bp, ax
    jb .here
    add cx, ax                      ; past it: skip count * size bytes
    push dx
    mul di
    pop dx
    add si, ax
    jmp short .bundle
.here:
    mov ax, bp
    push dx
    mul di
    pop dx
    add si, ax                      ; SI -> the entry
    cmp dl, 0xFF
    je .movable
    cmp dl, 0xFE
    je .none                        ; a constant names no code
    mov ax, [es:si + 1]             ; fixed: flags, offset; the segment is DL
    xor dh, dh
    jmp short .got
.movable:
    mov dl, [es:si + 3]
    xor dh, dh
    mov ax, [es:si + 4]
.got:
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    clc
    ret
.none:
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    stc
    ret

; -----------------------------------------------------------------------------
; w16_prologs - patch the exported prologs (winevdm's NE_FixupSegmentPrologs)
; in:  ES = the file
; An exported far function compiled for Windows begins `push ds / pop ax /
; nop` (1E 58 90) or `mov ax, ds / nop` (8C D8 90), then `inc bp / push bp /
; mov bp, sp / push ds / mov ds, ax`. Windows' loader rewrote the first three
; bytes to `mov ax, DGROUP` where the entry is flagged as shared data, and to
; NOPs in a program with instance data, whose MakeProcInstance thunk then
; set AX. Each start here is its own copy (124.28.1) and MakeProcInstance
; makes no thunk, so a program's exports get its DGROUP too: a library may
; call one straight through a far pointer (SPEC.md 124.34.4.15).
; -----------------------------------------------------------------------------
w16_prologs:
    push si
    push di
    push bp
    mov si, [w16_ne]
    mov bx, si
    add si, [es:bx + NE_ENTTAB]
.bundle:
    mov ax, si                      ; the count and the indicator inside the
    inc ax                          ;   file, as w16c_ents bounds them
    cmp ax, [w16_fend]
    jae .done
    xor cx, cx
    mov cl, [es:si]                 ; count
    jcxz .done
    mov dl, [es:si + 1]             ; indicator
    add si, 2
    or dl, dl
    jz .bundle                      ; skipped ordinals carry no entries
    cmp dl, 0xFE
    jne .entries
    mov ax, 3                       ; constants: 3 bytes each, nothing to do
    mul cx
    add si, ax
    jc .done
    jmp short .bundle
.entries:
    mov ax, 3                       ; the whole entry inside the file: a
    cmp dl, 0xFF                    ; fixed one is 3 bytes, a movable 6
    jne .sz
    mov al, 6
.sz:
    add ax, si
    jc .done
    cmp ax, [w16_fend]
    ja .done
    mov al, [es:si]                 ; flags
    cmp dl, 0xFF
    je .mov
    mov bl, dl                      ; fixed: the indicator is the segment
    mov di, [es:si + 1]
    add si, 3
    jmp short .one
.mov:
    mov bl, [es:si + 3]
    mov di, [es:si + 4]
    add si, 6
.one:
    call w16_prolog1                ; AL = flags, BL = segment, DI = offset
    loop .entries
    jmp short .bundle
.done:
    pop bp
    pop di
    pop si
    ret

; w16_prolog1 - one entry: AL = its flags, BL = its segment number, DI = offset
w16_prolog1:
    push ax
    push bx
    push dx
    push si
    push es
    xor bh, bh
    or bl, bl
    jz .out
    cmp bx, [w16_nseg]
    ja .out
    dec bx
    shl bx, 1
    mov [w16_rseg], bx
    push ax
    push es
    mov si, [w16_ne]                ; code segments only
    mov dx, si
    add dx, [es:si + NE_SEGTAB]
    mov si, bx
    shl si, 1
    shl si, 1
    add si, dx
    test word [es:si + 4], NSF_DATA
    pop es
    pop ax                          ; (pop keeps the flags)
    jnz .out
    cmp word [w16_pone], 0          ; one segment's only (124.26.3): its
    je .anyseg                      ;   index * 2 + 1
    push bx
    inc bx
    cmp bx, [w16_pone]
    pop bx
    jne .out
.anyseg:
    cmp word [w16_sbase + bx], 0    ; not loaded
    je .out
    mov si, [w16_ne]
    mov dx, [es:si + NE_FLAGS]
    W16SBES
    push di
    inc di                          ; three bytes must fit
    ICALL w16_inrange
    pop di
    jc .out
    cmp byte [es:di + 2], 0x90
    jne .out
    cmp word [es:di], 0x581E        ; push ds / pop ax
    jne .movds
    mov word [es:di], 0xD88C        ; -> mov ax, ds
.movds:
    cmp word [es:di], 0xD88C
    jne .out
    test al, 2                      ; shared data: mov ax, DGROUP
    jnz .dg
    test dx, NEF_MULTI              ; instance data and exported: this copy's
    jz .out                         ;   DGROUP too, as MakeProcInstance's
    test al, 1                      ;   thunk gave it (SPEC.md 124.34.4.15)
    jz .out
.dg:
    mov byte [es:di], 0xB8
    mov bx, [w16_dgroup]
    mov [es:di + 1], bx
.out:
    pop es
    pop si
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; w16_mkpsp - the PSP-shaped block the program's ES points at (SPEC.md 124.3)
; -----------------------------------------------------------------------------
w16_mkpsp:
    push es
    W16SEG es, [w16_psp]
    mov word [es:0], 0x20CD         ; int 20h
    mov ax, [w16_ptop]
    mov [es:2], ax                  ; the paragraph past the program
    mov word [es:0x2C], 0           ; no environment until GetDOSEnvironment
                                    ;   makes one (SPEC.md 124.25.21)
    mov byte [es:0x80], 0           ; an empty command tail
    mov byte [es:0x81], 0           ; (lpCmdLine is the text: InitTask)
    pop es
    ret

; -----------------------------------------------------------------------------
; w16_frame - the first frame: a resume that "finishes" a call into the entry
; in:  ES = the file; out: CF=1 SI = reason
; The start registers are Wine's TASK_CallToStart: BX = the stack size, CX =
; the heap size, DI = hInstance, SI = hPrevInstance (0), ES = the PSP, DS =
; SS = DGROUP, and SP from the header or just past the static data and the
; stack (NE_InitProcess).
; -----------------------------------------------------------------------------
w16_frame:
    push di
    mov si, [w16_ne]
    mov bx, [es:si + NE_CS]
    or bx, bx
    jz .bad
    cmp bx, [w16_nseg]
    ja .bad
    dec bx
    shl bx, 1
    mov ax, [w16_sbase + bx]
%ifdef PKG_MEGA
    call w16l_ssel                  ; its code selector (124.31.4)
%endif
    mov [w16_scratch], ax           ; the entry's CS
    mov ax, [es:si + NE_SP]
    or ax, ax
    jnz .spck
    mov ax, [w16_lbase]             ; static data + stack: the heap's start
    jmp short .sp
.spck:
    mov dx, [w16_dgsize]            ; the header's SP must be inside DGROUP:
    dec dx                          ;   SP - 1 <= size - 1, 0 (64KB) being
    dec ax                          ;   FFFF on both sides
    cmp ax, dx
    ja .bad
    inc ax
.sp:
    and al, 0xFE
    or ax, ax
    jnz .sp2
    mov ax, 0xFFFE                  ; a full 64KB DGROUP
.sp2:
    mov [w16_stop], ax              ; the top of its stack (SPEC.md 124.26.5)
    sub ax, W16F_ARGS
    jb .bad
    mov di, ax
    mov [w16_psp_], ax
    mov ax, [w16_dgroup]
    mov [w16_pss], ax
    mov bx, [es:si + NE_IP]
    mov cx, [es:si + NE_STACK]
    mov dx, [es:si + NE_HEAP]
    mov [w16_heap], dx
    push es
    mov es, ax
    mov [es:di + W16F_DI], ax       ; hInstance = the DGROUP paragraph
    mov word [es:di + W16F_SI], 0   ; hPrevInstance: every instance is first
    mov [es:di + W16F_DS], ax
    mov word [es:di + W16F_BP], 0
    mov [es:di + W16F_IP], bx
    mov ax, [w16_scratch]
    mov [es:di + W16F_CS], ax
    pop es
    mov [w16_rbx], cx
    mov [w16_rcx], dx
    W16PSP                          ; the program's ES
    mov [w16_res], ax
    mov word [w16_nargb], 0
    mov byte [w16_rflags], 0
    call w16l_lmfirst               ; LibMain owed: a stub before the entry
    pop di
    clc
    ret
.bad:
    pop di
    mov si, w16_r_entry
    stc
    ret

; w16l_lmfirst - a library owed its LibMain (SPEC.md 124.23.4): the first
; frame moved down four bytes, so the entry's IP:CS lies above it, and its
; return pointed at W16_LMROW's stub - the "call" the entry seems to make
; first. Keeps every register.
w16l_lmfirst:
    push ax
    push cx
    push si
    push di
    push es
    mov si, w16_libs
    mov cx, W16_NLIB
.find:
    cmp byte [si + W16L_COUNT], 0
    je .next
    cmp byte [si + W16L_OWED], 0
    jne .owed
.next:
    add si, W16L_SIZE
    loop .find
    jmp short .out
.owed:
    mov es, [w16_pss]
    mov si, [w16_psp_]
    lea di, [si - 4]
    mov [w16_psp_], di
    mov cx, 6                       ; DI SI DS BP: the IP and CS stay above
.mv:
    mov ax, [es:si]
    mov [es:di], ax
    inc si
    inc si
    inc di
    inc di
    loop .mv
    mov di, [w16_psp_]
    mov word [es:di + W16F_IP], w16_stubs + W16_STUBSZ * W16_LMROW
%ifdef PKG_MEGA
    W16ICS ax
    mov [es:di + W16F_CS], ax
%else
    mov [es:di + W16F_CS], ds
%endif
.out:
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; w16_missbind - an import WIN16 does not provide (SPEC.md 124.12): its name,
; "USER.287" or "COMMDLG.GETOPENFILENAME", into the next free slot of
; w16_mtxt unless a slot already holds it, and that slot's stub
; in:  [w16_mmod] (1-based), [w16_mord], [w16_mkind]; ES = the file
; out: DX:AX = the stub (the image's segment); CF=1 W16_NMISS are already taken
; -----------------------------------------------------------------------------
w16_missbind:
    push bx
    push cx
    push si
    push di
    mov di, w16_mbtext              ; the name, composed (at most 50), then cut
    mov bx, [w16_mmod]
    dec bx
    cmp bx, [w16_nmod]
    jae .nomod
    call w16_modname                ; ES:SI -> pascal
    call w16_pcopy
    jmp short .dot
.nomod:
    mov byte [di], '?'
    inc di
.dot:
    mov byte [di], '.'
    inc di
    cmp byte [w16_mkind], 2
    jne .ord
    mov si, [w16_ne]                ; by name: the imported-names table
    mov ax, [es:si + NE_IMPTAB]
    add ax, si
    add ax, [w16_mord]
    mov si, ax
    call w16_pcopy
    jmp short .named
.ord:
    mov ax, [w16_mord]
    ICALL w16_putdec
.named:
    mov byte [di], 0
    mov byte [w16_mbtext + W16_MTXT - 1], 0
%ifdef W16_MSTO
    push es                         ; the names are a block of the store,
    call w16l_mtxget                ;   made now if this is the first
    jc .full
%define W16MX es:
%else
%define W16MX
%endif
    xor bx, bx                      ; BX = the slot
.find:
    cmp bx, [w16_nmiss]
    jae .new
    mov si, w16_mbtext              ; the same name: the same stub
    ICALL w16_mslot                  ; DI -> slot BX's text
.cmp:
    mov al, [si]
    cmp al, [W16MX di]
    jne .next
    inc si
    inc di
    or al, al
    jnz .cmp
    jmp short .stub
.next:
    inc bx
    jmp short .find
.new:
    cmp bx, W16_NMISS
    jae .full
    inc word [w16_nmiss]
    mov si, w16_mbtext
    ICALL w16_mslot
%ifdef W16_MSTO
.cp:
    lodsb                           ; (ES:DI: w16_strcpy writes through DS)
    stosb
    or al, al
    jnz .cp
%else
    ICALL w16_strcpy
%endif
.stub:                              ; name slot BX's bind slot (124.19.1):
    mov di, bx                      ;   given out on its first import
    shl di, 1
    mov ax, [cs:w16l_missslot + di]
    or ax, ax
    jnz .bound
    mov ax, [w16_nbind]
    cmp ax, W16_NBIND
    jae .full
    inc word [w16_nbind]
    mov [cs:w16l_missslot + di], ax
    mov di, ax
    shl di, 1
    shl di, 1
    mov byte [w16_bind + di + W16B_ARGB], 0
    mov byte [w16_bind + di + W16B_PART], W16B_MISS
    mov [w16_bind + di + W16B_PROC], bx
.bound:
    mov dx, ax                      ; the stub: our CS : w16_stubs + slot * 4
    shl ax, 1
    shl ax, 1
    add ax, w16_stubs
    W16ICS dx                       ; the image's segment (this part's CS is not)
    clc
    jmp short .out
.full:
    stc
.out:
%ifdef W16_MSTO
    pop es
%endif
    pop di
    pop si
    pop cx
    pop bx
    ret

%ifdef W16_MSTO
; w16l_mtxget - ES = the task's missing-import names (SPEC.md 124.34.1.8),
; the block of the store made zeroed at the first ask. CF=1 no memory. Keeps
; the rest.
w16l_mtxget:
    push ax
    push dx
    mov dx, [w16_mtxs]
    or dx, dx
    jnz .have
    mov ax, W16_NMISS * W16_MTXT
    call w16l_tnew                  ; DX = its selector, zeroed
    jc .out
    mov [w16_mtxs], dx
.have:
    mov es, dx                      ; (CF = 0: OR, or the carry w16l_tnew left)
    clc
.out:
    pop dx
    pop ax
    ret

; w16l_mtxfree - the task's names given back, [w16_nmiss] = 0 (the task's
; end, w16l_endall). Keeps all.
;
; A TRACE BUILD KEEPS THE BLOCK (-DW16_TRACE, SPEC.md 124.17.4): a missing
; import ENDS the program, so its names would be given back before
; tools/w16trace.py could read the slot the ring names - the post-mortem the
; trace exists for. Only the count goes to 0, so the next program in the
; instance writes its names from slot 0 into the same block
; (w16l_mtxget's [w16_mtxs] <> 0 arm), and the block goes back with WIN16's
; arena at the instance's end.
w16l_mtxfree:
%ifdef W16_TRACE
    mov word [w16_nmiss], 0
%else
    push dx
    xor dx, dx
    xchg dx, [w16_mtxs]
    mov [w16_nmiss], dx
    call w16l_tfree                 ; (0: none)
    pop dx
%endif
    ret
%endif

%ifdef PKG_MEGA
; w16l_endall - the LAST program has ended (w16_freeprog, SPEC.md 124.34.1.7):
; what its libraries and its own module hold in the store given back, as
; each one's end gives it back - the library records and their thunks, code
; and module blocks (w16l_mdrop), then the program's module block, its stable
; selectors, thunks and loaded code (w16l_cfreeall) - and the task's names
; (w16l_mtxfree). Before the records are cleared and the arenas go. The kept
; copy of this part is the image's to free, last. Keeps all.
w16l_endall:
    push cx
    push si
    mov si, w16_libs
    mov cx, W16_NLIB
.lib:
    cmp byte [si + W16L_COUNT], 0   ; (0 = a free record: its MREC is stale)
    je .ln
    call w16l_mdrop
    mov byte [si + W16L_COUNT], 0
.ln:
    add si, W16L_SIZE
    loop .lib
    call w16l_cfreeall              ; (no module block: nothing done)
%ifdef W16_MSTO
    call w16l_mtxfree
%endif
    pop si
    pop cx
    ret
%endif

section .text                       ; (w16api.inc's too)
; w16_mslot - DI -> missing-import slot BX's text (W16_MTXT bytes each); on the
; arm an OFFSET in the block [w16_mtxs] (SPEC.md 124.34.1.8), read as ES:DI
w16_mslot:
    push ax
    mov ax, bx
%if W16_MTXT == 16
    shl ax, 1
    shl ax, 1
    shl ax, 1
    shl ax, 1                       ; * 16
%elif W16_MTXT == 24
    shl ax, 1
    add ax, bx                      ; * 3
    shl ax, 1
    shl ax, 1
    shl ax, 1                       ; * 24
%else
  %error "w16_mslot: W16_MTXT is 16 or 24"
%endif
%ifndef W16_MSTO
    add ax, w16_mtxt
%endif
    mov di, ax                      ; (the arm's: the offset in w16_mtxs's block)
    pop ax
    ret

section .w16ld
; w16_pcopy - ES:SI pascal string -> DI (at most 24 characters), DI past it
w16_pcopy:
    push cx
    xor cx, cx
    mov cl, [es:si]
    cmp cx, 24
    jbe .n
    mov cx, 24
.n:
    jcxz .z
.c:
    inc si
    mov al, [es:si]
    mov [di], al
    inc di
    loop .c
.z:
    mov byte [di], 0
    pop cx
    ret


; -----------------------------------------------------------------------------
; w16_findexp - DL = module, AX = ordinal -> AX = the row; CF=1 not ours.
; The rows are this part's own (SPEC.md 124.19.1), read through CS.
; -----------------------------------------------------------------------------
w16_findexp:
    push bx
    xor bx, bx                      ; BX = the row
.row:
    cmp bx, W16_NX
    jae .none
    cmp [cs:w16x_mod + bx], dl      ; XSEC-OK: read through cs:
    jne .next
    cmp [cs:w16x_ordl + bx], al     ; XSEC-OK: read through cs:
    jne .next
    cmp [cs:w16x_ordh + bx], ah     ; XSEC-OK: read through cs:
    je .hit
.next:
    inc bx
    jmp short .row
.hit:
    xchg ax, bx                     ; (CF = 0 from the CMP)
    pop bx
    ret
.none:
    pop bx
    stc
    ret

; -----------------------------------------------------------------------------
; w16_bindinit - a fresh bind table (SPEC.md 124.19.1): the image's four
; slots written, nothing of a program's bound yet. Keeps every register.
; -----------------------------------------------------------------------------
w16_bindinit:
    push ax
    push cx
    push si
    push di
    push es
    W16CSEG es
    mov di, w16l_rowslot            ; XSEC-OK: written through ES = CS
    mov cx, W16_NX + W16_NMISS      ;   (w16l_missslot follows it)
    xor ax, ax
    rep stosw
    mov word [cs:w16l_rowslot + 2 * W16_XDDP], W16_DDPROW
    push ds
    pop es
    mov si, w16_fixed               ; XSEC-OK: read through cs:
    mov di, w16_bind
    mov cx, W16B_SIZE * W16_NFIXED
.c:
    cs lodsb
    stosb
    loop .c
    mov word [w16_nbind], W16_NFIXED
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; w16_bindrow - AX = an export row -> AX = its bind slot, given out and
; written on the row's first import, or one already bound to the same handler
; by an earlier load. CF=1 every slot is taken. Keeps the rest.
; -----------------------------------------------------------------------------
w16_bindrow:
    push bx
    push cx
    push dx
    push si
    mov bx, ax
    shl bx, 1
    mov dx, [cs:w16l_rowslot + bx]  ; (0 is the image's own slot, never a row's)
    or dx, dx
    jnz .have
    mov si, ax                      ; SI = the row (its index in every column)
    mov ax, [cs:w16x_proc + bx]     ; XSEC-OK: read through cs: (AX = the handler)
    push bx                         ; a slot another task's load bound to
    mov bx, 4 * W16_NFIXED          ;   the same handler serves this row as
    mov dx, W16_NFIXED              ;   well: a fresh copy of the loader
.same:                              ;   knows no rows (SPEC.md 124.19.1)
    cmp dx, [w16_nbind]
    jae .new
    mov cl, [cs:w16x_argb + si]     ; XSEC-OK: read through cs:
    cmp [w16_bind + bx + W16B_ARGB], cl
    jne .next
    mov cl, [cs:w16x_part + si]     ; XSEC-OK: read through cs:
    cmp [w16_bind + bx + W16B_PART], cl
    jne .next
    cmp [w16_bind + bx + W16B_PROC], ax
    je .found
.next:
    add bx, W16B_SIZE
    inc dx
    jmp short .same
.found:
    pop bx
    mov [cs:w16l_rowslot + bx], dx
    jmp short .have
.new:
    pop bx
    mov dx, [w16_nbind]
    cmp dx, W16_NBIND
    jae .full
    inc word [w16_nbind]
    mov [cs:w16l_rowslot + bx], dx
    mov bx, dx
    shl bx, 1
    shl bx, 1
    mov [w16_bind + bx + W16B_PROC], ax
    mov al, [cs:w16x_argb + si]     ; XSEC-OK: read through cs:
    mov [w16_bind + bx + W16B_ARGB], al
    mov al, [cs:w16x_part + si]     ; XSEC-OK: read through cs:
    mov [w16_bind + bx + W16B_PART], al
.have:
    mov ax, dx
    clc
    jmp short .out
.full:
    stc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; =============================================================================
; A PROGRAM'S OWN LIBRARIES (SPEC.md 124.23). A module WIN16 does not provide
; is <NAME>.DLL in the program's folder, loaded here before the module that
; imports it is laid out: its segments in the global heap, its imports bound,
; its prologs patched, its census taken, and what later calls read kept in a
; module block. The importer's loader state is saved around it (w16l_push).
; =============================================================================

; w16l_libs - each module of [w16_modid] that is not WIN16's, as a library:
; [w16_modid] becomes W16M_LIB + its record, or stays 0FFh when its file is
; not there. ES = the tables. out: CF=1 refused, [w16_l1]/[w16_l2] written
w16l_libs:
    push bx
    push si
    xor bx, bx
.mod:
    cmp bx, [w16_nmod]
    jae .done
    cmp byte [w16_modid + bx], 0xFF
    jne .next
    mov es, [w16_fseg]
    call w16_modname                ; ES:SI -> its pascal name
    call w16l_need                  ; AL = the record, 0FFh none; CF=1 refused
    jc .out
    cmp al, 0xFF
    je .next
    or al, W16M_LIB
    mov [w16_modid + bx], al
.next:
    inc bx
    jmp short .mod
.done:
    clc
.out:
    mov es, [w16_fseg]
    pop si
    pop bx
    ret

; w16l_need - ES:SI = a module's pascal name: a library already loaded (its
; count raised), or its file loaded now. out: CF=0 AL = the record or 0FFh
; (no such file); CF=1 refused, the lines written. Keeps the rest.
w16l_need:
    push cx
    push si
    push di
    mov di, w16_lname               ; the file: up to 8 of it, then .DLL
    mov cl, [es:si]
    xor ch, ch
    cmp cx, 8
    jbe .n
    mov cx, 8
.n:
    jcxz .ext
.c:
    inc si
    mov al, [es:si]
    cmp al, 'a'
    jb .u
    cmp al, 'z'
    ja .u
    sub al, 0x20
.u:
    mov [di], al
    inc di
    loop .c
.ext:
    mov word [di], '.D'
    mov word [di + 2], 'LL'
    mov byte [di + 4], 0
    ICALL w16_libfind               ; AL = the record, CF=1 none loaded
    jc .load
    clc
    jmp short .out
.load:
    call w16l_ldlib
.out:
    pop di
    pop si
    pop cx
    ret

; w16l_ldlib - [w16_lname]'s library: in the folder that is current (the
; program's, or the importer's for a library of a library), else in WIN16's
; Windows directory, else in its system directory, else - a library's library
; whose importer was found elsewhere - in the program's own folder (SPEC.md
; 124.23.1.1), each by w16l_ldlib1. The folder stood in is put back. out and
; clobbers as w16l_ldlib1's (GOTO_QM's CX, SI and DI banked: a program on a
; redirected volume, a CD-ROM title, is the driver's to clobber them)
w16l_ldlib:
    call w16l_ldlib1
    jc .r                           ; refused: the folder decided
    cmp al, 0xFF                    ; found: CF=0 and ZF=0 after the CMC (the
    cmc                             ;   CMP borrows for any record below
    jne .r                          ;   0FFh, which CF=1 would call refused)
    push cx
    push bx
    push dx
    push si
    push di
    call OSAPI_FILE_HERE            ; the first look's folder, to come back to
    push dx
    push bx
    mov bx, w16_winf
    mov cx, W16L_WINDEPTH
    call w16l_gofold
    jc .sys
    call w16l_ldlib1
    jc .rest
    cmp al, 0xFF
    cmc
    jne .rest
.sys:
    mov bx, w16_sysf
    mov cx, W16L_SYSDEPTH
    call w16l_gofold
    jc .prog
    call w16l_ldlib1
    jc .rest
    cmp al, 0xFF
    cmc
    jne .rest
.prog:
    pop bx                          ; the first look's folder: the program's
    pop dx                          ;   own, unless this is a library's
    push dx                         ;   library whose importer was elsewhere
    push bx
    cmp dx, [w16_dir]
    jne .there
    cmp bl, [w16_vol]
    je .none
.there:
    mov dx, [w16_dir]
    mov bl, [w16_vol]
    call OSAPI_FILE_GOTO_QM
    jc .none
    call w16l_ldlib1
    jmp short .rest
.none:
    mov al, 0xFF
    clc
.rest:
    pushf                           ; (the answer kept while the folder
    pop cx                          ;   goes back: AX, the flags in CX)
    pop bx
    pop dx
    push cx
    push ax
    call OSAPI_FILE_GOTO_QM
    pop ax
    popf
    pop di
    pop si
    pop dx
    pop bx
    pop cx
.r:
    ret

; THE TWO FOLDERS' NAMES, in one place: how many folders below
; SYSTEM\APPDATA on WIN16's volume each is. The Windows directory is WIN16
; (the first name, w16pf_s_dir); the system directory is SYSTEM under it
; (the second, od_s_system), as Windows has C:\WINDOWS and C:\WINDOWS\SYSTEM
W16L_WINDEPTH equ 1
W16L_SYSDEPTH equ 2

; w16l_gofold - stand in a folder on WIN16's volume: BX = the word that keeps
; its first cluster (0 not walked to yet, 0FFFFh there is none), CX = its
; depth (above). Walked the first time in a load (od_enter, od_dive) and kept
; for the rest of it, so a second miss is a lookup and not a walk; one that is
; not there is kept as absent and costs nothing again in that load. Each load
; clears both words (w16l_load, w16l_rtlib): a setup creates the folder while
; WIN16 runs. CF=1 there is none and the folder stood in
; is unchanged. Keeps all but the flags
w16l_gofold:
    push ax
    push bx
    push dx
    push si
    mov dx, [bx]
    cmp dx, 0xFFFF
    je .none
    or dx, dx
    jnz .go
    push bx
    ICALL od_enter                  ; SYSTEM\APPDATA, WIN16's volume
    jc .eout
    mov si, w16pf_s_dir             ; ...WIN16
    ICALL od_dive
    jc .fail
    cmp cx, 2
    jb .got
    mov si, od_s_system             ; ...SYSTEM
    ICALL od_dive
    jc .fail
.got:
    pop bx
    mov [bx], dx
    ICALL od_back
    jmp short .go
.fail:
    pop bx
    mov word [bx], 0xFFFF
    ICALL od_back
.none:
    stc
    jmp short .out
.eout:
    pop bx
    stc
    jmp short .out
.go:
    mov bl, [w16_homev]
    call OSAPI_FILE_GOTO_QM
.out:
    pop si
    pop dx
    pop bx
    pop ax
    ret

; w16l_ldlib1 - [w16_lname]'s library, loaded (SPEC.md 124.23). The folder
; is current and the cluster cache claimed. out: CF=0 AL = its record, or
; 0FFh no such file; CF=1 refused with the lines written (line 2 the
; library's file). Clobbers AX; keeps the rest.
w16l_ldlib1:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    cmp byte [w16_ldep], W16_LDEPTH
    jb .deep
    mov si, w16_r_ldeep
    jmp .refuse0
.deep:
    call w16l_push                  ; the importer's state, aside
    mov byte [w16_cdo], 0           ; its code discardable but where the
%ifndef PKG_MEGA                    ;   census loads it all anyway: an 8088
%ifdef W16_CENSUS_ALWAYS            ;   (SPEC.md 124.26.11)
    jmp short .cdo
%else
    cmp byte [w16_cpu186], 0
    je .cdo
%endif
%endif
    inc byte [w16_cdo]
.cdo:
    mov si, w16_lname
    mov di, w16_name
    ICALL w16_strcpy
    mov word [w16_fseg], 0
    mov word [w16l_code], 0
    mov word [w16_dgroup], 0
    push ds
    pop es
    mov di, w16_hdr                 ; MZ, then NE (w16_load's own checks)
    xor ax, ax
    xor dx, dx
    mov cx, 0x40
    call w16l_fread
    jnc .mz
    call w16l_pop                   ; no such file: its imports bind missing
    mov al, 0xFF
    clc
    jmp .ret
.mz:
    cmp word [w16_hdr], 0x5A4D
    jne .notwin
    cmp word [w16_hdr + 0x18], 0x40
    jb .notwin
    mov ax, [w16_hdr + 0x3C]
    mov dx, [w16_hdr + 0x3E]
    mov [w16_soff], ax
    mov [w16_soff + 2], dx
    mov di, w16_hdr
    mov cx, 0x40
    call w16l_fread
    jc .notwin
    cmp word [w16_hdr], 0x454E
    jne .notwin
    call w16l_tabend
    jnc .tabs
    mov si, w16_r_tabs
    jmp .refuse
.notwin:
    mov si, w16_r_notlib
    jmp .refuse
.tabs:
    mov [w16_fend], ax
    mov [w16_hpos], ax
    inc word [w16_hpos]
    and word [w16_hpos], 0xFFFE
    call w16l_hclaim                ; the tables, to the paragraph
    jnc .tclaimed
    mov si, w16_r_mem
    jmp .refuse
.tclaimed:
    mov [w16_fseg], dx
    mov es, dx
    xor di, di
    mov ax, [w16_soff]
    mov dx, [w16_soff + 2]
    mov cx, [w16_fend]
    call w16l_fread
    jnc .tread
    mov si, w16_r_trunc
    jmp .refuse
.tread:
    xor si, si
    mov [w16_ne], si
    mov ax, [es:si + NE_FLAGS]
    mov di, w16_r_notlib
    test ax, NEF_LIB
    jz .flagref
    mov di, w16_r_self
    test ax, NEF_SELF
    jnz .flagref
    mov di, w16_r_linkerr
    test ax, NEF_LINKERR
    jnz .flagref
%ifndef PKG_MEGA                   ; the arm runs one (SPEC.md 124.31.4)
    mov di, w16_r_pmode
    test ax, NEF_PMODE
    jnz .flagref
%endif
    mov al, [es:si + NE_EXETYP]
    cmp al, 2
    je .exeok
    or al, al
    jz .exeok
    mov di, w16_r_os2
.flagref:
    mov si, di
    jmp .refuse
.exeok:
    mov ax, [es:si + NE_CSEG]       ; a library may have no segment at all
    cmp ax, W16_MAXSEG              ;   (a resource library's)
    jbe .segok
    mov si, w16_r_segs
    jmp .refuse
.segok:
    mov [w16_nseg], ax
    mov ax, [es:si + NE_AUTODATA]   ; ...or no DGROUP
    cmp ax, [w16_nseg]
    jbe .dataok
    mov si, w16_r_nodata
    jmp .refuse
.dataok:
    mov ax, [es:si + NE_CMOD]
    cmp ax, 16
    jbe .modok
    mov si, w16_r_mods
    jmp .refuse
.modok:
    mov [w16_nmod], ax
    call w16_modules
    mov es, [w16_fseg]
    call w16l_laylib                ; CF=1 SI = reason
    jc .refuse
    call w16_copysegs
    jc .refuse
    call w16l_cmake                 ; its module block, if it has discardable
    jc .refuse                      ;   code (SPEC.md 124.26.11)
    call w16l_mrec                  ; registered BEFORE its libraries load, so
    jc .refuse                      ;   one that imports it back finds it, as
    mov [w16l_lrec], al             ;   Windows' module table did (124.23.2)
    call w16l_stash                 ; its segment tables, aside meanwhile
    jc .refmem
    call w16l_libs                  ; ITS libraries
    jc .refusedr
    call w16l_unstash
    call w16l_relibs                ; ...named in its module block now
    mov es, [w16_fseg]
    mov word [w16_nfix], 0
    xor al, al
    call w16_relocs
    jc .refusedr
    cmp word [w16_nfix], 0          ; floating point: decided once, by the
    je .nofp                        ;   first module that has any (124.5)
    ICALL w16x_mode
    jc .refuser
.nofp:
    call w16l_segsup                ; its discardable code loaded at launch
    jc .refusedr                    ;   (124.26.3), CF=1 lines written
    mov al, 1
    call w16_relocs
    jc .refusedr
%ifndef PKG_MEGA
    call w16l_pend                  ; the segments it kept (124.26.14)
    jc .refusedr
%endif
    call w16_prologs
%ifndef PKG_MEGA
%ifndef W16_CENSUS_ALWAYS
    cmp byte [w16_cpu186], 0
    jne .cpuok
%endif
    call w16_census
    jc .refusedr
.cpuok:
%endif
    mov al, [w16l_lrec]
    push ax
    mov dx, [w16_fseg]
    call OSAPI_MEM_FREE
    call w16l_pop
    pop ax
    clc
    jmp short .ret
.refuse0:
    mov di, w16_l1                  ; (nothing pushed: the importer's name)
    ICALL w16_strcpy
    mov si, w16_lname
    mov di, w16_l2
    ICALL w16_strcpy
    stc
    jmp short .ret
.refmem:
    mov si, w16_r_mem
.refuser:
    call w16l_unreg                 ; registered: its record and block go too
.refuse:
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
    jmp short .refused
.refusedr:
    call w16l_unreg
.refused:
    call w16l_undo                  ; its blocks and its tables back
    call w16l_pop
    stc
.ret:
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; w16l_rtlib - [w16_lname]'s library loaded while the program runs
; (LoadLibrary, SPEC.md 124.23.5), by w16_ldlibin's w16_ldcall: the program's
; folder made current and the cluster cache claimed for it, the user's folder
; put back after. out: as w16l_ldlib's
w16l_rtlib:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov word [cs:w16l_rowslot + 2 * W16_XDDP], W16_DDPROW ; XSEC-OK: (a fresh part)
    call OSAPI_FILE_HERE
    push dx
    push bx
    mov dx, [w16_dir]
    mov bl, [w16_vol]
    call OSAPI_FILE_GOTO_QM
    jc .fail
    mov ax, [w16_csz]
    mov cl, 4                       ; paragraphs, OSAPI_MEM_P's own (see
    shr ax, cl                      ; w16_load's)
    xor cx, cx
    push bx
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    pop bx
    jc .fail
    mov [w16_cseg], dx
    mov word [w16_clen], 0
    xor ax, ax                      ; a load of its own: the two folders
    mov [w16_winf], ax              ;   walked to afresh (SPEC.md 124.23.1.1)
    mov [w16_sysf], ax
    call w16l_pathlib               ; a full path: its folder first
    jc .ld
    cmp al, 0xFF
    jne .okp
    call w16l_ldlib
    jc .ld
    cmp al, 0xFF
    jne .okp
    pop bx                          ; a bare name nowhere else: the folder
    pop dx                          ;   the program stood in
    push dx
    push bx
    call w16l_cwdlib
    jmp short .ld
.okp:
    clc
.ld:
    pushf
    jc .nokeep
    push si                         ; its discardable code loads through
    call w16l_keep                  ;   the kept part (124.26.11); without
    pop si                          ;   it, each load fetches the part
.nokeep:
    call w16l_cfree
    popf
    jmp short .back
.fail:
    stc
.back:
    pop bx
    pop dx
    pushf
    push ax
    call OSAPI_FILE_GOTO_QM
    pop ax
    popf
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; w16l_cwdlib - a LoadLibrary of a BARE name (no drive, no folder) that the
; program's folder, the Windows directory and the system directory do not
; hold, looked for in the folder the program STOOD IN when it called
; (SPEC.md 124.23.1.1): Windows' current directory and its first place, which
; WIN16 tries last so that no program that already loads pays for it.
; WordPerfect for Windows' WPWIN.EXE moves to its shared-code folder (int 21h
; 3Bh) and loads WPCSHAR1.DLL ... by bare name; their own libraries are then
; looked for beside them, as a library's library is. in: DX:BL = that folder
; (w16l_rtlib's OSAPI_FILE_HERE). out: as w16l_ldlib1's. Clobbers SI; the
; folder is left current (w16l_rtlib puts the user's back)
w16l_cwdlib:
    cld
    mov si, w16f_path
.bare:
    lodsb
    cmp al, ':'
    je .none
    cmp al, '\'
    je .none
    cmp al, '/'
    je .none
    or al, al
    jnz .bare
    cmp dx, [w16_dir]               ; the program's own: looked in already
    jne .go
    cmp bl, [w16_vol]
    je .none
.go:
    call OSAPI_FILE_GOTO_QM
    jc .none
    jmp w16l_ldlib1
.none:
    mov al, 0xFF
    clc
    ret

; w16l_pathlib - a LoadLibrary's FULL PATH tried first (SPEC.md 124.25.22):
; [w16f_path] is the name as the program gave it (LoadLibrary's scan keeps
; it). Only "X:\DIR\...\NAME" - a drive, then a folder from the root - is a
; path; anything else answers none, and so does a name the scan cut at 142
; characters (its last folder would be part of a name). The folder is walked
; from the root of volume X (A = 0) a name at a time, as the libraries' own
; folders are (od_dive: no "." or ".." - such a path answers none), and
; [w16_lname]'s library looked for there by w16l_ldlib1. The
; folder stood in is put back. out: as w16l_ldlib1's: CF=0 AL = its record or
; 0FFh (none, for any reason); CF=1 refused
w16l_pathlib:
    push bx
    push cx
    push dx
    push si
    push di
    mov si, w16f_path
.up:                                ; upper case, / as \ (the cut is by
    mov al, [si]                    ;   name and the folders are FAT's)
    or al, al
    jz .upd
    cmp al, '/'
    jne .nsl
    mov al, '\'
.nsl:
    cmp al, 'a'
    jb .st
    cmp al, 'z'
    ja .st
    sub al, 'a' - 'A'
.st:
    mov [si], al
    inc si
    jmp short .up
.upd:
    cmp si, w16f_path + 142         ; LoadLibrary's scan cut it: no path,
    jae .cut                        ;   or a folder above the one it named
    mov si, w16f_path
    mov al, [si]
    sub al, 'A'
    cmp al, 26
    jae .nopath
    cmp byte [si + 1], ':'
    jne .nopath
    cmp byte [si + 2], '\'
    jne .nopath
    mov [od_tdrv], al               ; od_dive's volume
    call OSAPI_FILE_HERE            ; the folder to come back to
    push dx
    push bx
    mov bl, [od_tdrv]
    xor dx, dx                      ; the root
    ICALL od_qm
    jc .gone
    add si, 3
.next:
    mov di, si
.sc:
    mov al, [di]
    or al, al
    jz .leaf
    cmp al, '\'
    je .comp
    inc di
    jmp short .sc
.comp:
    mov byte [di], 0
    push di
    ICALL od_dive
    pop di
    mov byte [di], '\'
    jc .gone
    inc di
    mov si, di
    jmp short .next
.leaf:
    call w16l_ldlib1
    jmp short .back
.gone:
    mov al, 0xFF
    clc
.back:
    pushf
    pop cx                          ; (the answer kept while the folder
    pop bx                          ;   goes back: AX, the flags in CX)
    pop dx
    push cx
    push ax
    ICALL od_qm
    pop ax
    popf
    jmp short .ret
.cut:
.nopath:
    mov al, 0xFF
    clc
.ret:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; w16l_undo - a library refused part way: its tables, code and DGROUP given
; back, and its module block. Keeps all.
w16l_undo:
    push ax
    push dx
    call w16l_cfreeall              ; its module block and loaded code
    xor dx, dx
    xchg dx, [w16_fseg]
    or dx, dx
    jz .t
    call OSAPI_MEM_FREE
.t:
    xor ax, ax
    xchg ax, [w16l_code]
    or ax, ax
    jz .c
    ICALL w16_gfreeh
.c:
    xor ax, ax
    xchg ax, [w16_dgroup]
    or ax, ax
    jz .d
%ifdef PKG_MEGA
    ICALL w16_pin                   ; (a selector by now, or still WIN16's)
%endif
    ICALL w16_gfreeh
.d:
    pop dx
    pop ax
    ret

; -----------------------------------------------------------------------------
; w16l_laylib - a library's segments into the global heap (SPEC.md 124.23.2):
; DGROUP a block of its own (minalloc + stack + heap), every other segment
; one block, each at a paragraph of its own. in: ES = the tables
; out: [w16_sbase], [w16_slen], [w16_dgroup] (0 = none), [w16l_code];
; CF=1 SI = reason
; -----------------------------------------------------------------------------
w16l_laylib:
    push bp
    mov si, [w16_ne]
    mov di, si
    add di, [es:si + NE_SEGTAB]
    xor bp, bp                      ; BP = the code block's paragraphs
    xor bx, bx
    mov word [w16l_dgb], 0
    mov word [w16l_dgb + 2], 0
.seg:
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jae .sized
    test word [es:di + 4], NSF_ITER
    jz .noiter
    mov si, w16_r_iter
    jmp .fail
.noiter:
    xor cx, cx                      ; CX:AX = max(length, minalloc), w16_lay1's
    mov dx, [es:di + 6]
    or dx, dx
    jnz .minset
    inc cx
.minset:
    mov ax, dx
    cmp word [es:di], 0
    je .one
    cmp word [es:di + 2], 0
    jne .len16
    xor ax, ax
    mov cx, 1
    jmp short .one
.len16:
    or cx, cx
    jnz .one
    cmp [es:di + 2], ax
    jbe .one
    mov ax, [es:di + 2]
.one:
    mov si, [w16_ne]
    mov dx, bx
    shr dx, 1
    inc dx
    cmp dx, [es:si + NE_AUTODATA]
    jne .code
    add ax, [es:si + NE_STACK]      ; DGROUP: its stack (0 in a library) and
    adc cx, 0                       ;   its local heap
    cmp word [es:si + NE_HEAP], 0
    je .noheap
    add ax, [es:si + NE_HEAP]
    adc cx, 0
    add ax, W16_LHROOM              ; ...and the room Windows let it grow
    adc cx, 0                       ;   into (SPEC.md 124.25.2)
.noheap:
    cmp cx, 1
    ja .dgbig
    jb .dgok
    or ax, ax
    jz .dgok
.dgbig:
    mov si, w16_r_dgbig
    jmp .fail
.dgok:
    mov [w16_slen + bx], ax
    mov [w16l_dgb], ax
    mov [w16l_dgb + 2], cx
    mov word [w16_sbase + bx], 0xFFFF   ; placed below
    jmp short .nextseg
.code:
    mov [w16_slen + bx], ax
    call w16l_isdisc                ; discardable: no room, loaded as the
    jc .nextseg                     ;   program's are (SPEC.md 124.26.11)
    mov [w16_sbase + bx], bp        ; relative, until the block is made
    add ax, 15
    adc cx, 0
    shr cx, 1
    rcr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add bp, ax
    jc .mem
.nextseg:
    add di, 8
    inc bx
    inc bx
    jmp .seg
.sized:
    or bp, bp                       ; the code block
    jz .nocode
    cmp bp, 0xFE00
    jae .mem
    mov ax, bp
    xor dx, dx
    mov cx, 4
.p2b:
    shl ax, 1
    rcl dx, 1
    loop .p2b
    mov cl, GMEM_ZEROINIT
    ICALL w16_gnew                  ; AX = the handle, DX = the segment
    or ax, ax
    jz .mem
    mov [w16l_code], dx
.nocode:
    mov ax, [w16l_dgb]
    mov dx, [w16l_dgb + 2]
    mov cx, ax
    or cx, dx
    jz .nodg
    mov cl, GMEM_ZEROINIT
    ICALL w16_gnew
    or ax, ax
    jz .mem
    mov [w16_dgroup], dx
    mov ax, [w16l_dgb]
    mov [w16_dgsize], ax
.nodg:
    xor bx, bx                      ; absolute paragraphs
.abs:
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jae .done
    mov ax, [w16_dgroup]
    cmp word [w16_sbase + bx], 0xFFFF
    je .put
    xor ax, ax                      ; (a discardable one: 0, not loaded)
    call w16l_isdisc
    jc .put
    mov ax, [w16_sbase + bx]
    add ax, [w16l_code]
.put:
    mov [w16_sbase + bx], ax
    inc bx
    inc bx
    jmp short .abs
.done:
%ifdef PKG_MEGA
    mov ax, [w16_dgroup]            ; a library's DGROUP: its block's selector,
    or ax, ax                       ;   as GlobalLock answers it (124.31.3)
    jz .nodsel
    ICALL w16_pblk
    mov [w16_dgroup], ax
.nodsel:
%endif
    pop bp
    clc
    ret
.mem:
    mov si, w16_r_mem
.fail:
    pop bp
    stc
    ret

; -----------------------------------------------------------------------------
; w16l_mrec - the library loaded: its module block made and its record
; written (SPEC.md 124.23.2). in: ES = the tables. out: CF=0 AL = the
; record; CF=1 SI = reason. Keeps the rest but ES.
; -----------------------------------------------------------------------------
w16l_mrec:
    push bx
    push cx
    push dx
    push di
    push bp
    mov si, w16_libs                ; a free record
    xor bp, bp
.free:
    cmp byte [si + W16L_COUNT], 0
    je .rec
    add si, W16L_SIZE
    inc bp
    cmp bp, W16_NLIB
    jb .free
    mov si, w16_r_nlib
    jmp .fail
.rec:
    mov [w16l_rp], si
    push es                         ; the record, cleared before it is filled
    push ds
    pop es
    mov di, si
    mov cx, W16L_SIZE / 2
    xor ax, ax
    cld
    rep stosw
    pop es
    mov bx, [w16_ne]                ; what the block copies, measured first
    mov ax, [es:bx + NE_ENTTAB]
    add ax, bx
    mov [w16l_entp], ax
    mov ax, [es:bx + NE_ENTLEN]
    mov [w16l_entn], ax
    mov ax, [es:bx + NE_NRESN]
    mov [w16l_nresn], ax
    mov ax, [es:bx + NE_IP]
    mov [w16l_ip], ax
    mov ax, [es:bx + NE_CS]
    mov [w16l_cs], ax
    mov di, bx                      ; the resident names, walked to their 0
    add di, [es:bx + NE_RESTAB]
    mov [w16l_resp], di
.rw:
    cmp di, [w16_fend]
    jae .rwe
    mov al, [es:di]
    or al, al
    jz .rwe
    xor ah, ah
    add di, ax
    add di, 3
    jmp short .rw
.rwe:
    inc di                          ; its 0, kept
    sub di, [w16l_resp]
    mov [w16l_resn], di
    ICALL w16_rlayout               ; its resource table's bytes (124.23.6):
    cmp word [w16_rtlen], 0x1000    ;   a block's GH_OWNER names an entry in
    jbe .rtok                       ;   12 bits, so a larger one is not kept
    mov word [w16_rtlen], 0
.rtok:
    mov ax, [w16_nseg]              ; header, segments, entries, names
    shl ax, 1
    add ax, W16LM_SEGS
    add ax, [w16l_entn]
    jc .mem
    add ax, di
    jc .mem
    add ax, [w16l_nresn]
    jc .mem
    add ax, 15                      ; ...then the resource table, on a
    jc .mem                         ;   paragraph of its own
    and al, 0xF0
    push ax
    add ax, [w16_rtlen]
    pop cx
    jc .mem
    xor dx, dx
%ifdef PKG_MEGA
    mov ax, [w16_rtlen]             ; THE ARM (SPEC.md 124.34.1.5): the
    or ax, ax                       ;   resource table is a block of the
    jnz .rtb                        ;   heap of its own - its paragraph in
    cmp [w16_dgroup], ax            ;   W16LM_RTAB, as w16_rtab is - and
    jne .rtn                        ;   the rest is a block of the store,
    inc ax                          ;   outside the map. No DGROUP: the
.rtb:                               ;   table's block is its hInstance, so
    push cx                         ;   it has one, a byte at least
    xor cl, cl
    ICALL w16_gnew                  ; DX = its paragraph
    pop cx
    or ax, ax
    jz .mem
.rtn:
    mov ax, cx                      ; the record's bytes, paragraphs whole
    push dx
    call w16l_tnew                  ; DX = a selector there, zeroed
    pop ax                          ; AX = the table's block (0 none)
    jnc .rtk
    ICALL w16_gfreeh
    jmp .mem
.rtk:
    mov si, [w16l_rp]
    mov [si + W16L_MREC], dx
    mov es, dx                      ; ES = the record from here
    mov [es:W16LM_RTAB], ax
%else
    push cx
    mov cl, GMEM_ZEROINIT
    ICALL w16_gnew
    pop cx
    or ax, ax
    jz .mem
    mov si, [w16l_rp]
    mov [si + W16L_MREC], dx
    W16SEG es, dx                      ; ES = the block from here
    shr cx, 1
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov [es:W16LM_RTAB], cx
%endif
    mov ax, [w16_rtlen]
    mov [es:W16LM_RTLEN], ax
    mov ax, [w16_nseg]
    mov [es:W16LM_NSEG], ax
    mov ax, [w16l_ip]
    mov [es:W16LM_IP], ax
    mov ax, [w16l_cs]
    mov [es:W16LM_CS], ax
    call w16l_mlibs                 ; (none yet: w16l_relibs, after them)
    push bx                         ; its discardable code (124.26.11): the
    push dx                         ;   six words, where its file is, and
    mov si, w16_cmb                 ;   its thunks' code segment
    mov di, W16LM_CD
    mov cx, 6
    cld
    rep movsw
    call OSAPI_FILE_HERE            ; DX = the folder, BL = the volume
    mov [es:W16LM_DIR], dx
    mov [es:W16LM_VOL], bl
    xor dx, dx
    cmp word [w16_cmb], 0
    je .notcs
    mov dx, [w16_cthk]
%ifdef PKG_MEGA
    call w16l_thkcs
%endif
.notcs:
    mov [es:W16LM_TCS], dx
    pop dx
    pop bx
    mov di, W16LM_SEGS              ; each segment's paragraph
    mov si, w16_sbase
    mov cx, [w16_nseg]
    cld
%ifdef PKG_MEGA
    push bx                         ; ...as the program names it: DGROUP's
    mov bx, [w16_dgroup]            ;   selector, a code segment's code half
    mov ax, bx                      ;   (SPEC.md 124.31.4)
    or ax, ax
    jz .sgo
    ICALL w16_pvirt
.sgo:
    xchg ax, bx                     ; AX = the selector, BX = its paragraph
.sone:
    jcxz .sdone
    cmp [si], bx
    je .sput
    push ax
    push cx
    mov ax, [si]
    or ax, ax                       ; (a discardable one: 0, 124.26.11)
    jz .szero
    mov cl, 1
    ICALL w16_ssel
.szero:
    stosw
    pop cx
    pop ax
    jmp short .snext
.sput:
    stosw
.snext:
    inc si
    inc si
    dec cx
    jmp short .sone
.sdone:
    pop bx
%else
    rep movsw
%endif
    mov [es:W16LM_ENT], di          ; the entry table
    mov ax, [w16l_entn]
    mov [es:W16LM_ENTN], ax
    mov si, [w16l_entp]
    mov cx, ax
    call w16l_tcopy
    mov [es:W16LM_RES], di          ; the resident names
    mov si, [w16l_resp]
    mov cx, [w16l_resn]
    call w16l_tcopy
    mov cx, [w16l_nresn]            ; the non-resident ones, out of the file
    mov [es:W16LM_NRESN], cx
    mov [es:W16LM_NRES], di
    jcxz .rdone
    push es
    mov es, [w16_fseg]
    mov bx, [w16_ne]
    mov ax, [es:bx + NE_NRESOFF]
    mov dx, [es:bx + NE_NRESOFF + 2]
    pop es
    call w16l_fread
    jnc .rdone
    mov word [es:W16LM_NRESN], 0    ; unreadable: by ordinal still works
.rdone:
    cmp word [es:W16LM_RTLEN], 0    ; the resource table, its cache words
    je .nort                        ;   cleared (w16_copyres): [w16_rtab] is
%ifndef PKG_MEGA                    ;   the program's, saved by w16l_push
    mov si, [w16l_rp]
%endif
    mov ax, [es:W16LM_RTAB]         ; paragraphs into the block (the arm:
%ifndef PKG_MEGA                    ;   the table's own block's, 124.34.1.5)
    add ax, [si + W16L_MREC]
%endif
    mov [w16_rtab], ax
    push es
    mov es, [w16_fseg]
    ICALL w16_copyres
    pop es
    jnc .nort
    mov word [es:W16LM_RTLEN], 0    ; past the file: no resources
.nort:
    mov si, [w16l_rp]               ; the record
    mov es, [w16_fseg]              ; its name: the resident names' first
    mov bx, [w16l_resp]
    mov cl, [es:bx]
    xor ch, ch
    cmp cx, 8
    jbe .nm
    mov cx, 8
.nm:
    jcxz .named
    mov di, si
.nc:
    inc bx
    mov al, [es:bx]
    mov [di + W16L_NAME], al
    inc di
    loop .nc
.named:
    push si
    lea di, [si + W16L_FILE]
    mov si, w16_name
    ICALL w16_strcpy
    pop si
    mov byte [si + W16L_COUNT], 1
    mov ax, [w16_dgroup]
    or ax, ax
    jnz .hi
%ifdef PKG_MEGA
    push es                         ; no DGROUP: its resource table's block
    mov es, [si + W16L_MREC]        ;   is its handle (124.34.1.5), the
    mov ax, [es:W16LM_RTAB]         ;   program's selector (124.31.3)
    pop es
    ICALL w16_pblk
%else
    mov ax, [si + W16L_MREC]        ; no DGROUP: the module block is its handle
%endif
.hi:
    mov [si + W16L_HINST], ax
    mov ax, [w16l_code]
    mov [si + W16L_CODE], ax
    mov bx, [w16_ne]
    mov ax, [es:bx + NE_HEAP]
    mov [si + W16L_HEAP], ax
    cmp word [w16l_cs], 0
    je .noinit
    mov byte [si + W16L_OWED], 1
.noinit:
    mov ax, bp                      ; AL = the record
    pop bp
    pop di
    pop dx
    pop cx
    pop bx
    clc
    ret
.mem:
    mov si, w16_r_mem
.fail:
    pop bp
    pop di
    pop dx
    pop cx
    pop bx
    stc
    ret

; w16l_mlibs - the libraries a library imports, by record, into its module
; block at ES (0FFh: none, or not a library). Keeps all.
w16l_mlibs:
    push ax
    push bx
    xor bx, bx
.lib:
    mov al, 0xFF
    cmp bx, [w16_nmod]
    jae .lput
    mov al, [w16_modid + bx]
    test al, W16M_LIB
    jz .lnone
    and al, ~W16M_LIB & 0xFF
    jmp short .lput
.lnone:
    mov al, 0xFF
.lput:
    mov [es:W16LM_LIBS + bx], al
    inc bx
    cmp bx, 16
    jb .lib
    pop bx
    pop ax
    ret

; w16l_lrecp - SI = the record of the library being loaded ([w16l_lrec]).
; Keeps the rest.
w16l_lrecp:
    push ax
    mov al, [w16l_lrec]
    mov ah, W16L_SIZE
    mul ah
    add ax, w16_libs
    mov si, ax
    pop ax
    ret

; w16l_relibs - its libraries loaded: their records into its module block.
; Keeps all.
w16l_relibs:
    push si
    push es
    call w16l_lrecp
    W16SSEG es, [si + W16L_MREC]
    call w16l_mlibs
    pop es
    pop si
    ret

; w16l_unreg - a library refused after w16l_mrec registered it: its record
; free again and its module block given back. One that imported it back
; while it loaded keeps a count on nothing; the load that asked fails.
; Keeps all.
w16l_unreg:
    push ax
    push si
    call w16l_lrecp
    mov byte [si + W16L_COUNT], 0
    xor ax, ax
    xchg ax, [si + W16L_MREC]
    or ax, ax
    jz .out
%ifdef PKG_MEGA
    call w16l_mrfree                ; (the store's, and its table's block)
%else
    ICALL w16_gfreeh
%endif
.out:
    pop si
    pop ax
    ret

; w16l_stash / w16l_unstash - its segment tables ([w16_sbase], [w16_slen],
; [w16_rtoff], [w16_nseg] of each) aside at the end of its own tables while
; its libraries load - each library's load lays its own out in them - and
; back. w16l_stash: CF=1 no memory; ES = the tables. Keep the rest.
w16l_stash:
    push ax
    push cx
    push si
    push di
    mov cx, [w16_nseg]
    shl cx, 1
    mov ax, [w16_hpos]
    mov [w16l_stoff], ax
    add ax, cx
    jc .out
    add ax, cx
    jc .out
    add ax, cx
    jc .out
    call w16l_hgrow
    jc .out
    mov [w16_hpos], ax
    mov di, [w16l_stoff]
    cld
    mov si, w16_sbase
    push cx
    rep movsb
    pop cx
    mov si, w16_slen
    push cx
    rep movsb
    pop cx
    mov si, w16_rtoff
    rep movsb
    clc
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret

w16l_unstash:
    push ax
    push cx
    push si
    push di
    push es
    push ds
    mov cx, [w16_nseg]
    shl cx, 1
    mov si, [w16l_stoff]
    mov ax, [w16_fseg]
    push ds
    pop es
    mov ds, ax
    cld
    mov di, w16_sbase
    push cx
    rep movsb
    pop cx
    mov di, w16_slen
    push cx
    rep movsb
    pop cx
    mov di, w16_rtoff
    rep movsb
    pop ds
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; w16l_tcopy - CX bytes from the tables at SI to ES:DI, DI past them.
; Keeps the rest but SI.
w16l_tcopy:
    jcxz .out
    push ds
    mov ds, [w16_fseg]
    cld
    rep movsb
    pop ds
.out:
    ret

; -----------------------------------------------------------------------------
; w16l_push / w16l_pop - one module's loader state, aside while a library it
; imports loads, and back (SPEC.md 124.23.1). The cluster cache is shared and
; forgotten at each. Keep every register.
; -----------------------------------------------------------------------------
w16l_push:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov al, [w16_ldep]
    inc byte [w16_ldep]
    mov ah, W16_LSVSZ
    mul ah
    add ax, w16_lsave
    mov di, ax
    mov bx, w16l_svtab              ; XSEC-OK: read through cs:
.item:
    mov si, [cs:bx]
    or si, si
    jz .done
    mov cx, [cs:bx + 2]
    cld
    rep movsb
    add bx, 4
    jmp short .item
.done:
    mov word [w16_clen], 0
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

w16l_pop:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    push ds
    pop es
    dec byte [w16_ldep]
    mov al, [w16_ldep]
    mov ah, W16_LSVSZ
    mul ah
    add ax, w16_lsave
    mov si, ax
    mov bx, w16l_svtab              ; XSEC-OK: read through cs:
.item:
    mov di, [cs:bx]
    or di, di
    jz .done
    mov cx, [cs:bx + 2]
    cld
    rep movsb
    add bx, 4
    jmp short .item
.done:
    mov word [w16_clen], 0
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

w16l_svtab:                         ; what one module's load holds, address
    dw w16_fseg, 2,  w16_hpos, 2,  w16_htp, 2,  w16_ne, 2,  w16_nseg, 2
    dw w16_nmod, 2,  w16_modid, 32,  w16_fend, 2,  w16_name, 14
    dw w16_dgroup, 2,  w16_dgsize, 2,  w16_lbase, 2,  w16_pseg, 2
    dw w16_psp, 2,  w16_ptop, 2,  w16_dgfull, 1,  w16_rtab, 2
    dw w16_rtlen, 2,  w16_heap, 2,  w16_nfix, 2,  w16_soff, 4
    dw w16l_code, 2,  w16l_lrec, 1,  w16l_stoff, 2
    dw w16_cmb, 13                  ; its module block's six words and w16_cdo
    dw 0                            ;   (SPEC.md 124.26.11)
%assign w16l_svn 2+2+2+2+2 + 2+32+2+14 + 2+2+2+2 + 2+2+1+2 + 2+2+2+4 + 2+1+2 + 13
%if w16_cdo - w16_cmb != 12
  %error "w16l_svtab saves w16_cmb..w16_cdo as one range"
%endif
%if w16l_svn > W16_LSVSZ
  %error "w16l_svtab holds more than W16_LSVSZ"
%endif

; =============================================================================
; DISCARDABLE CODE (SPEC.md 124.26). A program's discardable code segments are
; blocks of the global heap, reached through one thunk an entry, loaded at
; launch or when a thunk is first hit, and discarded when memory is short
; unless a word of the program's live stack names them. What a later load
; needs is in the module block: the NE tables, room for one segment's
; relocation records, the live table and the thunks.
; =============================================================================

; w16l_isdisc - BX = a segment's index * 2: CF=1 a discardable code segment
; of the module being loaded (SPEC.md 124.26.1, 124.26.11). ES = the tables.
; Keeps all.
w16l_isdisc:
    cmp byte [w16_cdo], 0           ; not counted: every one is fixed
    je .no
    push ax
    push si
    mov si, [w16_ne]
    test word [es:si + NE_FLAGS], NEF_LIB
    jz .prog
    mov ax, bx                      ; a library's entry point's is fixed
    shr ax, 1                       ;   (SPEC.md 124.26.11)
    inc ax
    cmp ax, [es:si + NE_CS]
    je .not
.prog:
    mov ax, [es:si + NE_SEGTAB]
    add si, ax
    add si, bx
    add si, bx
    add si, bx
    add si, bx                      ; + index * 8
    mov ax, [es:si + 4]
    test ax, NSF_DATA | NSF_ITER
    jnz .not
    test ax, NSF_DISCARD
    jz .not
    cmp word [es:si], 0             ; bytes in the file
    je .not
    cmp word [es:si + 2], 0         ; under 64 KB, both
    je .not
    cmp word [es:si + 6], 0
    je .not
    pop si
    pop ax
    stc
    ret
.not:
    pop si
    pop ax
.no:
    clc
    ret

; w16l_lent - DX = a segment's number: ES:SI -> its live entry; CF=1 none (no
; module block, or out of range). Keeps the rest.
w16l_lent:
    cmp word [w16_cmb], 0
    je .none
    or dx, dx
    jz .none
    cmp dx, [w16_cnseg]
    ja .none
    mov si, dx
    dec si
    shl si, 1
    add si, dx
    dec si                          ; (DX - 1) * 3 ...
    shl si, 1                       ; ...* 2 = * W16CL_SIZE
    W16SEG es, [w16_clive]
    clc
    ret
.none:
    stc
    ret

; w16l_isdlive - DX = a segment's number: CF=1 a discardable one, by the live
; table. Keeps all.
w16l_isdlive:
    push si
    push es
    call w16l_lent
    jc .no
    test byte [es:si + W16CL_FL], W16CLF_DISC
    jz .no
    pop es
    pop si
    stc
    ret
.no:
    pop es
    pop si
    clc
    ret

; w16l_tothk - in w16_reloc1: DX = the segment a moveable entry is in. One
; that is discardable, while the program's relocations are applied, is reached
; through its thunk (SPEC.md 124.26.2): CF=1 and DX:AX = the thunk. ES:SI ->
; the record. Keeps the rest.
w16l_tothk:
    cmp byte [w16_cdo], 0
    je .no
    cmp byte [w16_rpass], 1
    jne .no
    call w16l_isdlive
    jnc .no
    mov ax, [es:si + 6]             ; the ordinal: thunk (ordinal - 1) * 8
    dec ax
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov dx, [w16_cthk]
%ifdef PKG_MEGA
    call w16l_thkcs                 ; the thunks' code half (124.31.4)
%endif
    stc
    ret
.no:
    clc
    ret

; w16l_keepck - in w16_reloc1's check pass: DX = a segment named by its NUMBER
; from segment [w16_rseg]. A discardable one named so from another segment is
; kept: loaded at launch and never discarded (SPEC.md 124.26.1). A library's
; is kept when it names itself, too: that number escapes as a callback, a
; dialog procedure handed to CreateDialog (124.26.11). Keeps all.
w16l_keepck:
    cmp byte [w16_cdo], 0
    je .out
    cmp byte [w16_rpass], 0
    jne .out
    call w16l_isdlive
    jnc .out
%ifndef PKG_MEGA
    call w16l_c3ok                  ; a far call's perhaps: decided at the
    jc .out                         ;   apply pass (SPEC.md 124.26.14)
%endif
    push ax
    mov ax, [w16_rseg]
    shr ax, 1
    inc ax
    cmp ax, dx
    pop ax
    jne .keep
    push si                         ; itself: a program's is applied again
    mov si, [w16_ne]                ;   at each load, a library's kept
    test word [es:si + NE_FLAGS], NEF_LIB
    pop si
    jz .out
.keep:
    push si
    push es
    call w16l_lent
%ifdef PKG_MEGA
    or byte [es:si + W16CL_FL], W16CLF_STAB ; (a stable selector, 124.26.12)
%else
    or byte [es:si + W16CL_FL], W16CLF_KEEP
%endif
    pop es
    pop si
.out:
    ret

; w16l_nord - ES = the tables: AX = how many ordinals the entry table has.
; Keeps the rest.
w16l_nord:
    push cx
    push si
    mov si, [w16_ne]
    add si, [es:si + NE_ENTTAB]
    xor ax, ax
.bundle:
    xor cx, cx
    mov cl, [es:si]
    jcxz .done
    add ax, cx
    cmp byte [es:si + 1], 0         ; skipped ordinals: no entries
    je .next
    cmp byte [es:si + 1], 0xFF
    jne .three
    shl cx, 1                       ; moveable: 6 bytes an entry
.three:
    add si, cx                      ; fixed and constant: 3
    add si, cx
    add si, cx
.next:
    add si, 2
    jmp short .bundle
.done:
    pop si
    pop cx
    ret

; -----------------------------------------------------------------------------
; w16l_cmake - the module block (SPEC.md 124.26.4), when the program or a
; library (124.26.11) has a discardable segment: the tables copied, the live
; table and the thunks written, its six words in w16_cmb..w16_cnord (0 none). in: ES = the tables, every segment's records read (w16_copysegs);
; out: CF=1 SI = reason. Keeps ES.
; -----------------------------------------------------------------------------
w16l_cmake:
    push ax
    push bx
    push cx
    push dx
    push di
    push bp
    push es
    push ds
    pop es
    mov di, w16_cmb                 ; the six words, none yet
    mov cx, 6
    xor ax, ax
    cld
    rep stosw
    pop es
    mov di, [w16_ne]                ; a library's load leaves the program's
    test word [es:di + NE_FLAGS], NEF_LIB ; budget alone (124.26.11)
    jnz .nobud
    mov word [w16_cused], 0
%ifdef W16_CODEKB
    mov word [w16_cbud], W16_CODEKB * 64    ; a test's budget (124.26.6)
%else
    mov word [w16_cbud], 0xFFFF
%endif
.nobud:
    xor bx, bx                      ; BX = index * 2
%ifdef PKG_MEGA
    mov bp, [w16l_dmax]             ; BP = the most records a discardable
%else                               ;   segment has (those left in the file
    xor bp, bp                      ;   counted as they were read past);
%endif
    xor dx, dx                      ;   DX = how many there are
.count:
    call w16l_isdisc
    jnc .cnext
    inc dx
    mov si, [w16_rtoff + bx]
    or si, si
    jz .cnext
%ifdef PKG_MEGA
    cmp si, W16_RTDEF
    je .cnext
%endif
    mov ax, [es:si]
    cmp ax, bp
    jbe .cnext
    mov bp, ax
.cnext:
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .count
    or dx, dx
    jnz .some
    jmp .ok                         ; nothing discardable: no block
.some:
    call w16l_nord
%ifndef PKG_MEGA
    push ax                         ; + the far calls' thunks, if the
    call w16l_cpool                 ;   records could use any (124.26.14)
    pop cx
    add ax, cx
%endif
    mov [w16_cnord], ax
    mov ax, [w16_nseg]
    mov [w16_cnseg], ax
    mov ax, [w16_fend]              ; the tables, word-aligned, then the room
    inc ax
    and al, 0xFE
    mov [w16_crel], ax
    mov cx, bp
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add ax, cx
    jc .big
    add ax, 2 + 15                  ; its count word; the live table on a
    jc .big                         ;   paragraph
    and al, 0xF0
    mov bx, ax                      ; BX = the live table's offset
    mov cx, [w16_nseg]
    mov dx, cx
    shl cx, 1
    add cx, dx
    shl cx, 1                       ; * W16CL_SIZE
%ifdef PKG_MEGA
    add cx, dx                      ; ...and a selector cell a segment
    add cx, dx                      ;   (SPEC.md 124.26.12)
%endif
    add ax, cx
    add ax, 15
    jc .big
    and al, 0xF0
    mov di, ax                      ; DI = the thunks'
%ifndef PKG_MEGA                    ; (kern_mega's are a block of their own
    mov cx, [w16_cnord]             ;   outside the map: w16l_tnew)
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add ax, cx
    jc .big
%endif
    call w16l_b2p                   ; PARAGRAPHS (SPEC.md 50.3.7)
    ICALL w16_kclaimp               ; DX = the block
    jnc .have
    mov si, w16_r_mem
    jmp short .fail
.big:
    mov si, w16_r_tabs
.fail:
    stc
    jmp short .out
.have:
    mov [w16_cmb], dx
    mov cl, 4
    mov ax, bx
    shr ax, cl
    add ax, dx
    mov [w16_clive], ax
%ifdef PKG_MEGA
    mov ax, [w16_cnord]             ; the thunks: a block of their own, its
    shl ax, 1                       ;   selector (SPEC.md 124.26.14)
    shl ax, 1
    shl ax, 1
    call w16l_tnew                  ; DX = its selector, zeroed
    jnc .thk
    xor dx, dx
    xchg dx, [w16_cmb]
    ICALL w16_kfree
    mov si, w16_r_mem
    jmp .fail
.thk:
    mov [w16_cthk], dx
    mov dx, [w16_cmb]
%else
    mov ax, di
    shr ax, cl
    add ax, dx
    mov [w16_cthk], ax
%endif
    push es                         ; the live table and the thunks, zeroed
    W16SEG es, dx
%ifdef PKG_MEGA
    mov cx, di                      ; (the live table alone)
%else
    mov cx, [w16_cnord]
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add cx, di
%endif
    sub cx, bx
    mov di, bx
    xor al, al
    cld
    rep stosb
    pop es
    mov cx, [w16_fend]              ; the tables, as they were read
    push ds
    push es
    push es
%ifdef PKG_MEGA
    W16SEG es, dx                   ; (DS still ours for the thunk)
%endif
    pop ds
%ifndef PKG_MEGA
    mov es, dx
%endif
    xor si, si
    xor di, di
    rep movsb
    pop es
    pop ds
    call w16l_lfill
    call w16l_tinit
.ok:
    clc
.out:
    pop bp
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16l_lfill - the live table from the layout: each segment's paragraph in
; the claim (0 for a discardable one) and whether it is discardable. ES = the
; tables. Keeps all.
w16l_lfill:
    push ax
    push bx
    push dx
    push di
    xor bx, bx
    xor di, di
.seg:
    mov ax, [w16_sbase + bx]
    xor dl, dl
    call w16l_isdisc
    jnc .flags
    mov dl, W16CLF_DISC
.flags:
    push es
    W16SEG es, [w16_clive]
    mov [es:di + W16CL_BASE], ax
    mov [es:di + W16CL_FL], dl
    pop es
    add di, W16CL_SIZE
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .seg
    pop di
    pop dx
    pop bx
    pop ax
    ret

; w16l_tinit - a thunk for every entry in a discardable segment, pointing at
; w16_thkhit (SPEC.md 124.26.2): a moveable one's, and a FIXED bundle's too,
; whose indicator is the segment's number - MSCUISTF.DLL exports all 22 of
; its entries so, from discardable segments (124.26.11). ES = the tables.
; Keeps all.
w16l_tinit:
    push ax
    push cx
    push dx
    push si
    push di
    mov si, [w16_ne]
    add si, [es:si + NE_ENTTAB]
    xor di, di                      ; DI = the bundle's first thunk
.bundle:
    xor cx, cx
    mov cl, [es:si]
    jcxz .done
    mov dl, [es:si + 1]
    add si, 2
    cmp dl, 0xFF
    je .entry
    or dl, dl                       ; skipped ordinals: no entries
    jnz .fixed
    mov ax, cx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add di, ax
    jmp short .bundle
.fixed:                             ; a fixed bundle: flags, offset, its
    cmp dl, 0xFE                    ;   segment the indicator (a constant's
    je .fnext                       ;   0FEh names none)
    xor dh, dh
    call w16l_isdlive
    jnc .fnext
    mov ax, [es:si + 1]             ; its offset
    call w16l_thk1
.fnext:
    add si, 3
    add di, W16TK_SIZE
    loop .fixed
    jmp short .bundle
.entry:
    mov dl, [es:si + 3]             ; its segment
    xor dh, dh
    call w16l_isdlive
    jnc .next
    mov ax, [es:si + 4]             ; its offset
    call w16l_thk1
.next:
    add si, 6
    add di, W16TK_SIZE
    loop .entry
    jmp short .bundle
.done:
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    ret

; w16l_thk1 - thunk DI of the module block: segment DL's entry at offset AX,
; calling w16_thkhit until the segment is loaded. Keeps all.
w16l_thk1:
    push es
    W16THK es
    mov byte [es:di], 0x9A          ; call far w16_thkhit
    mov word [es:di + 1], w16_thkhit
%ifdef PKG_MEGA
    push ax
    W16ICS ax
    mov [es:di + 3], ax             ; (the image's code half)
    pop ax
%else
    mov [es:di + 3], ds             ; (the image's segment)
%endif
    mov [es:di + W16TK_SEG], dl
    mov [es:di + W16TK_OFF], ax
    pop es
    ret

; w16l_thkset - AX = a segment's number, DX = its paragraph, or 0: each of its
; thunks jumps to it, or calls w16_thkhit (SPEC.md 124.26.2). Keeps all.
w16l_thkset:
    push cx
    push di
    push es
%ifdef PKG_MEGA
    or dx, dx                       ; the segment's code selector, which each
    jz .sel                         ;   thunk's jmp far names (124.31.4): its
    push ax                         ;   stable one when it has one (124.26.12)
    push dx
    mov dx, ax
    call w16l_stabget               ; AX = the selector (CF=0)
    pop dx
    jnc .have
    mov ax, dx
    mov cl, 1
    ICALL w16_ssel
.have:
    mov dx, ax
    pop ax
.sel:
%endif
    W16THK es
    xor di, di
    mov cx, [w16_cnord]
    jcxz .out
.thunk:
    cmp byte [es:di], 0             ; no thunk at this ordinal
    je .next
    cmp [es:di + W16TK_SEG], al
    jne .next
    or dx, dx
    jz .gone
    mov byte [es:di], 0xEA          ; jmp far the entry
    push word [es:di + W16TK_OFF]
    pop word [es:di + 1]
    mov [es:di + 3], dx
    jmp short .next
.gone:
    mov byte [es:di], 0x9A          ; call far w16_thkhit
    mov word [es:di + 1], w16_thkhit
%ifdef PKG_MEGA
    push ax
    W16ICS ax
    mov [es:di + 3], ax
    pop ax
%else
    mov [es:di + 3], ds
%endif
.next:
    add di, W16TK_SIZE
    loop .thunk
.out:
    pop es
    pop di
    pop cx
    ret


%ifndef PKG_MEGA
; =============================================================================
; FAR CALLS THROUGH THUNKS (SPEC.md 124.26.14). A record that names a
; discardable segment by number, whose every site is a CALL FAR / JMP FAR with
; the offset a literal before it, is given per-target thunks in the module
; block's thunk table, so the segment stays discardable. Anything else keeps
; the segment, as 124.26.1 always did, but when the record is applied and not
; at launch.
; =============================================================================

; w16l_cpool - ES = the tables: AX = how many thunks to add to the table for
; far calls (0 none), from the records that could be ones (w16l_c3ok). The
; sites are not in memory yet: only the records are counted. Keeps the rest.
w16l_cpool:
    push bx
    push cx
    push dx
    push si
    xor ax, ax
    xor bx, bx                      ; BX = the source's index * 2
.src:
    mov [w16_rseg], bx
    mov si, [w16_rtoff + bx]
    or si, si
    jz .nsrc
    mov cx, [es:si]
    add si, 2
    jcxz .nsrc
.rec:
    test byte [es:si + 1], 3        ; internal, by number
    jnz .nrec
    mov dl, [es:si + 4]
    cmp dl, 0xFF
    je .nrec
    xor dh, dh
    call w16l_c3ok
    adc ax, 0
.nrec:
    add si, 8
    loop .rec
.nsrc:
    inc bx
    inc bx
    mov dx, bx
    shr dx, 1
    cmp dx, [w16_nseg]
    jb .src
    shl ax, 1                       ; two a record, 16 to 512
    jz .out
    cmp ax, 16
    jae .big
    mov ax, 16
.big:
    cmp ax, 512
    jbe .out
    mov ax, 512
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; w16l_c3ok - ES:SI -> an internal record naming segment DX by number, from
; segment [w16_rseg]; ES = the tables. CF=1 it may be a far call's (SPEC.md
; 124.26.14): a selector, not additive, to a discardable segment other than
; the source. Keeps all.
w16l_c3ok:
    push ax
    push bx
    mov al, [es:si]
    and al, 0x7F
    cmp al, 2
    jne .no
    test byte [es:si + 1], 4
    jnz .no
    mov bx, dx
    dec bx
    shl bx, 1
    cmp bx, [w16_rseg]
    je .no
    call w16l_isdisc                ; CF=1 a discardable one
    jmp short .out
.no:
    clc
.out:
    pop bx
    pop ax
    ret

; w16l_c3 - in w16_reloc1's apply pass, a record naming segment DX by number,
; ES:SI = the record, ES = the tables. out: CL = 0 as before (DX, AX as in);
; 1 every site was a far call and has been given its thunk: the record is
; applied; 2 no memory for the segment it had to keep. A record with a site
; that is not proved keeps the segment: flagged, and a block taken if it has
; none, which w16l_pend fills. Keeps the rest.
w16l_c3:
    xor cl, cl
    cmp byte [w16_rpass], 1
    jne .ret
    call w16l_c3ok
    jnc .ret
    push bx
    push si
    push di
    push bp
    mov bp, dx                      ; BP = the target
    push es
    push si
    call w16l_lent
    test byte [es:si + W16CL_FL], W16CLF_KEEP
    pop si
    pop es
    jnz .keep                       ; kept already (a block if it lost one)
    mov bx, [w16_rseg]
    call w16l_segtab                ; ES:DI -> the source's row
    test word [es:di + 4], NSF_DATA ; a data segment's site is no call
    jnz .keep
    mov bx, bp
    dec bx
    shl bx, 1
    call w16l_segtab
    mov bx, ax                      ; BX = the target's size
    mov di, [es:si + 2]             ; the first site
    push es                         ; the tables
    mov si, [w16_rseg]
    W16SEG es, [w16_sbase + si]     ; the source's bytes
    ICALL w16_inrange               ; a first site outside it is the apply
    jc .nope                        ;   pass's refusal, as before
    xor dl, dl                      ; every site checked, then the thunks
.walk:                              ;   made, then written: a record that
    push di                         ;   fails makes none, and one whose
    call w16l_c3walk                ;   thunks are made cannot fail
    pop di
    jc .nope
    inc dx
    cmp dl, 3
    jb .walk
    pop es
    mov cl, 1
    jmp short .pop
.nope:
    pop es
.keep:                              ; ES = the tables
    mov dx, bp
    push es
    call w16l_lent
    or byte [es:si + W16CL_FL], W16CLF_KEEP
    cmp word [es:si + W16CL_BASE], 0
    pop es
    jne .norm                       ; loaded: its paragraph stands
    call w16l_segalloc              ; a block now, its content after
    mov cl, 2
    jc .pop
.norm:
    mov dx, bp
    xor cl, cl
.pop:
    pop bp
    pop di
    pop si
    pop bx
    mov ax, [es:si + 6]
.ret:
    ret

; (w16l_c3's chain walk: ES = the source's bytes, DI = the first site, BX =
; the target's size, BP = its number, DL = 0 check, 1 make the thunks, 2 write
; them. CF=1 a site is no far call, or the table is full. Keeps all but SI,
; DI, CX, AX.)
w16l_c3walk:
    mov si, 0x4000                  ; bounds a chain that loops
.site:
    ICALL w16_inrange               ; a site outside ends the chain, as the
    jc .ok                          ;   apply pass's does
    cmp di, 3
    jb .bad
    mov al, [es:di - 3]
    cmp al, 0x9A                    ; CALL FAR
    je .call
    cmp al, 0xEA                    ; JMP FAR
    jne .bad
.call:
    mov cx, [es:di - 2]             ; the offset, a literal: inside the target
    cmp cx, bx
    jae .bad
    mov ax, [es:di]                 ; the chain's next site, read first
    or dl, dl
    jz .next
    push dx
    push di
    mov dx, bp
    call w16l_xfind                 ; the pair's thunk
    mov cx, di
    pop di
    pop dx
    jc .bad                         ; the table is full
    cmp dl, 2
    jne .next
    mov [es:di - 2], cx             ; the site: the thunk
    push word [w16_cthk]
    pop word [es:di]
.next:
    cmp ax, di
    je .ok
    mov di, ax
    cmp di, 0xFFFF
    je .ok
    dec si
    jnz .site
.ok:
    clc
    ret
.bad:
    stc
    ret

; w16l_xfind - DX = a segment's number, CX = an offset in it: the thunk for
; the pair, the first free one made if there is none (calling w16_thkhit, or
; jumping if the segment is loaded). Any thunk of the pair will do, an
; entry's among them, and a free one is any an ordinal has no use for.
; out: CF=0 DI = its offset in the thunks; CF=1 none is free. Keeps the rest.
w16l_xfind:
    push ax
    push bx
    push es
    W16SEG es, [w16_cthk]
    mov bx, [w16_cnord]
    shl bx, 1
    shl bx, 1
    shl bx, 1
    mov ax, 0xFFFF                  ; AX = the first free one, none yet
    xor di, di
.scan:
    cmp di, bx
    jae .new
    cmp byte [es:di], 0
    je .free
    cmp [es:di + W16TK_SEG], dl
    jne .next
    cmp [es:di + W16TK_OFF], cx
    je .found
    jmp short .next
.free:
    cmp ax, 0xFFFF
    jne .next
    mov ax, di
.next:
    add di, W16TK_SIZE
    jmp short .scan
.new:
    mov di, ax
    inc ax
    stc
    jz .out                         ; none free
    mov ax, cx
    call w16l_thk1                  ; not loaded: calls w16_thkhit
    push si
    push es
    call w16l_lent                  ; the segment loaded now?
    mov ax, [es:si + W16CL_BASE]
    pop es
    pop si
    or ax, ax
    jz .found
    mov byte [es:di], 0xEA          ; jmp far the entry
    mov [es:di + 1], cx
    mov [es:di + 3], ax
.found:
    clc
.out:
    pop es
    pop bx
    pop ax
    ret

; w16l_pend - the segments a record kept while it was applied (flagged, a block
; taken, not yet filled: W16CLF_NEW with a paragraph) read now. Their records
; and the room they use are free, since the segment being applied is done.
; CF=1 refused, the lines written; every block still unfilled is given back
; then. Keeps all.
w16l_pend:
    push ax
    push dx
    push si
    push es
    xor al, al                      ; AL = 1 once one has failed
.again:
    xor dx, dx
.seg:
    inc dx
    cmp dx, [w16_nseg]
    ja .done
    call w16l_isdlive
    jnc .seg
    call w16l_lent
    test byte [es:si + W16CL_FL], W16CLF_NEW
    jz .seg
    cmp word [es:si + W16CL_BASE], 0
    je .seg
    or al, al
    jnz .drop
    W16SEG es, [w16_cmb]
    call w16l_segfill
    jnc .again
    inc ax                          ; refused: this one and the rest go back
.drop:
    call w16l_segdrop
    jmp short .seg
.done:
    shr al, 1                       ; CF = refused
    pop es
    pop si
    pop dx
    pop ax
    ret
%endif

; w16l_segtab - BX = a segment's index * 2: ES:DI -> its row of the segment
; table, and AX = its size, the larger of its length and minalloc (both under
; 64 KB for a discardable one). ES = the tables. Keeps the rest.
w16l_segtab:
    mov di, [w16_ne]
    add di, [es:di + NE_SEGTAB]
    add di, bx
    add di, bx
    add di, bx
    add di, bx
    mov ax, [es:di + 2]
    cmp ax, [es:di + 6]
    jae .ret
    mov ax, [es:di + 6]
.ret:
    ret

; -----------------------------------------------------------------------------
; w16l_segalloc - a block for discardable segment DX, from the top of an arena
; (SPEC.md 124.26.3): its paragraph in the live table and [w16_sbase], its
; size in [w16_slen], its age new. ES = the tables. out: CF=1 no memory, and
; nothing changed. Keeps all.
; -----------------------------------------------------------------------------
w16l_segalloc:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov bx, dx
    dec bx
    shl bx, 1
    call w16l_segtab                ; AX = its size
    mov [w16_slen + bx], ax
%ifdef PKG_MEGA
    call w16l_cstore                ; the arm: the store first (124.34.4.11)
    jnc .out
%endif
    mov si, [w16_ne]                ; a library's: its record + 1 in the
    test word [es:si + NE_FLAGS], NEF_LIB ; owner's high byte (124.26.11)
    jz .own
    mov dh, [w16l_lrec]
    inc dh
.own:
    push dx
    xor dx, dx
    mov cl, W16G_HIGH
%ifdef PKG_MEGA
    test byte [w16_nplod], 2        ; WIN16's own stack faulted: no code goes
    jz .hi                          ;   to make this room (124.26.12)
    or cl, W16G_NOCODE
.hi:
%endif
    ICALL w16_gnew                  ; AX = the handle: its segment, as DX
    pop cx                          ; CX = its number, CH its owner's
    or ax, ax
    jz .none
    mov [w16_sbase + bx], dx
    dec ax
    W16SEG es, ax                      ; its header: code, and which
    or byte [es:GH_FLAGS], GHF_CODE
    mov [es:GH_OWNER], cx
    or ch, ch                       ; the budget is the program's code's
    jnz .nobud
    mov ax, [es:GH_SIZE]
    add [w16_cused], ax
.nobud:
    xor ch, ch
    xchg dx, cx                     ; DX = the number, CX = the paragraph
    call w16l_lent
    mov [es:si + W16CL_BASE], cx
    or byte [es:si + W16CL_FL], W16CLF_NEW ; not to go before it is filled
    inc word [w16_gclock]
    mov ax, [w16_gclock]
    mov [es:si + W16CL_AGE], ax
    clc
    jmp short .out
.none:
    stc
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

%ifdef PKG_MEGA
; -----------------------------------------------------------------------------
; w16l_cstore - w16l_segalloc on the arm (SPEC.md 124.34.4.11): discardable
; segment DX's block from the STORE, outside the map, the least recently used
; code of any module discarded until one fits (w16l_codeold, its stack scans).
; Its base (live entry and [w16_sbase]) is the block's data selector, flagged
; W16CLF_STO; a segment with no stable selector is given a handle descriptor
; over the block in its cell, code and not present until it is filled. AX =
; its size, BX = its index * 2, ES = the tables. CF=1 none: the arena's path
; then, as before. Keeps all.
; -----------------------------------------------------------------------------
w16l_cstore:
    push ax
    push bx
    push cx
    push dx
    push si
    push bp
    push es
    mov bp, dx                      ; BP = its number
    mov si, [w16_ne]                ; CH = 1 the program's (the budget's)
    xor ch, ch
    test word [es:si + NE_FLAGS], NEF_LIB
    jnz .lib
    inc ch
.lib:
    call w16l_paras                 ; AX = its paragraphs
    push ax
.try:
    pop ax
    push ax
    call w16l_tnews                 ; DX = a data selector there, zeroed
    jnc .got
    test byte [w16_nplod], 2        ; WIN16's own stack faulted: no code goes
    jnz .none
    push dx
    mov dx, 0xFFFF
    call w16l_codeold               ; one segment out, any module's
    pop dx
    jnc .try
.none:
    pop ax
    stc
    jmp short .out
.got:
    mov [w16_sbase + bx], dx
    mov dx, bp
    call w16l_scell                 ; ES:SI' -> its cell
    push si
    mov si, [es:si]
    or si, si
    pop si
    jnz .cell                       ; a stable one: w16l_segfill aims it
    push si
    push es
    mov si, [w16_sbase + bx]
    push cx
    mov cx, [w16_slen + bx]
    xor ax, ax
    xor dx, dx
    push bx
    mov bl, SEG_HND
    call OSAPI_SEG                  ; DX = a handle descriptor over it
    jc .nodesc
    mov cx, 2                       ; code, not present
    mov bl, SEG_TYPE
    call OSAPI_SEG
    clc
.nodesc:
    pop bx
    pop cx
    pop es
    pop si
    jc .undo
    mov [es:si], dx
.cell:
    mov dx, bp
    call w16l_lent
    mov ax, [w16_sbase + bx]
    mov [es:si + W16CL_BASE], ax
    or byte [es:si + W16CL_FL], W16CLF_STO | W16CLF_NEW
    pop ax                          ; its paragraphs
    or ch, ch
    jz .nobud
    or byte [es:si + W16CL_FL], W16CLF_CNT
    add [w16_cused], ax
.nobud:
    inc word [w16_gclock]
    mov ax, [w16_gclock]
    mov [es:si + W16CL_AGE], ax
    clc
    jmp short .out
.undo:
    pop ax
    xor dx, dx
    xchg dx, [w16_sbase + bx]
    call w16l_tfree
    stc
.out:
    pop es
    pop bp
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16l_paras - AX = bytes (0 = 64 KB) -> AX = the paragraphs they take.
; Keeps the rest.
w16l_paras:
    add ax, 15
    rcr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    jnz .r
    mov ax, 0x1000
.r:
    ret

; w16l_codeoldh - w16l_codeold for room in an ARENA (w16_gdold): a store
; segment's going gives none, so none of them is taken (124.34.4.11).
w16l_codeoldh:
    or byte [w16_nplod], 4
    call w16l_codeold
    pushf
    and byte [w16_nplod], ~4 & 0xFF
    popf
    ret

; w16l_sbes - BX = a segment's index * 2: ES = its bytes, through the store
; block's selector for any segment the live table marks W16CLF_STO (not
; only the one w16l_segfill is filling: w16_prolog1 reads every loaded
; segment here, SPEC.md 124.34.4.21), else its virtual paragraph. Keeps all.
w16l_sbes:
    push dx
    push si
    mov dx, bx                      ; its number
    shr dx, 1
    inc dx
    call w16l_lent                  ; ES:SI = its live entry
    jc .v
    test byte [es:si + W16CL_FL], W16CLF_STO
    jz .v                           ; a store segment's base is a selector, at
    pop si                          ;   any time: the prologs of every loaded
    pop dx                          ;   one (w16_prolog1) read it here too
    mov es, [w16_sbase + bx]
    ret
.v:
    pop si
    pop dx
    W16SEG es, [w16_sbase + bx]
    ret
%endif

; -----------------------------------------------------------------------------
; w16l_segfill - discardable segment DX's block filled (SPEC.md 124.26.3): its
; bytes read and the rest zeroed, its relocation records read into the module
; block and applied, its exported prologs patched and its thunks pointed at
; it. [w16_sbase] must be every segment's paragraph. The cluster cache is
; [w16_cseg]. out: CF=1 refused, [w16_l1]/[w16_l2] say why. Keeps all.
; -----------------------------------------------------------------------------
w16l_segfill:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov bp, dx                      ; BP = its number
    mov bx, dx
    dec bx
    shl bx, 1                       ; BX = index * 2
%ifdef PKG_MEGA
    call w16l_lent                  ; a store block's: [w16_fsto] names it
    test byte [es:si + W16CL_FL], W16CLF_STO ;   while it fills (124.34.4.11)
    jz .vp
    lea ax, [bx + 1]
    mov [w16_fsto], ax
.vp:
%endif
    W16SEG es, [w16_cmb]
    call w16l_segtab                ; ES:DI -> its row
    mov ax, [es:di]
    call w16l_secoff                ; DX:AX = its bytes in the file
    mov cx, [es:di + 2]             ; its length
    add ax, cx
    adc dx, 0
    mov [w16_soff], ax              ; ...and where its records are
    mov [w16_soff + 2], dx
    sub ax, cx
    sbb dx, 0
    push di
    push es
    W16SBES
    xor di, di
    call w16l_fread
    mov cx, [w16_slen + bx]
    pop es
    pop si                          ; SI -> its row
    jc .trunc
    push es                         ; the rest of it zeroed
    mov di, [es:si + 2]
    sub cx, di
    W16SBES
    xor al, al
    cld
    rep stosb
    pop es
    test word [es:si + 4], NSF_RELOC
    jz .prolog
    mov ax, [w16_soff]              ; the count, then the records
    mov dx, [w16_soff + 2]
    mov di, [w16_crel]
    mov cx, 2
    call w16l_fread
    jc .trunc
    mov cx, [es:di]
    push cx
    shl cx, 1
    shl cx, 1
    shl cx, 1
    jz .read
    mov ax, di                      ; the room, sized at launch for the most
    add ax, 2                       ;   a discardable segment has
    add ax, cx
    jc .toomany
    mov dx, [w16_clive]
    sub dx, [w16_cmb]
    push cx
    mov cl, 4
    shl dx, cl
    pop cx
    cmp ax, dx
    ja .toomany
    mov ax, [w16_soff]
    mov dx, [w16_soff + 2]
    add ax, 2
    adc dx, 0
    add di, 2
    call w16l_fread
.read:
    pop cx                          ; the count
    jc .trunc
    mov si, [w16_crel]
    add si, 2
    push word [w16_rpass]
    mov byte [w16_rpass], 1
.rec:
    jcxz .applied
    push cx
    push bp
    call w16_reloc1                 ; CF=1: a refusal, written (keeps no BP)
    pop bp
    pop cx
    jc .rfail
    add si, 8
    loop .rec
.applied:
    pop word [w16_rpass]
.prolog:
    mov ax, bx                      ; its exported prologs only
    inc ax
    mov [w16_pone], ax
    push bx
    call w16_prologs                ; (which keeps no BX)
    pop bx
    mov word [w16_pone], 0
    mov ax, bp                      ; its thunks, at it
    mov dx, [w16_sbase + bx]
%ifdef PKG_MEGA
    push dx                         ; its stable selector aimed at it and
    push cx                         ;   present (124.26.12)
    mov cx, [w16_slen + bx]
    mov ax, dx
    mov dx, bp
    call w16l_stabaim
    mov cx, 1
    call w16l_stabtype
    pop cx
    pop dx
    mov ax, bp
%endif
    call w16l_thkset
    mov dx, bp                      ; filled: it may go now
    call w16l_lent
    and byte [es:si + W16CL_FL], ~W16CLF_NEW
    clc
    jmp short .out
.rfail:
    pop word [w16_rpass]
    stc
    jmp short .out
.toomany:
    pop cx
.trunc:
    mov si, w16_r_trunc
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
    stc
.out:
%ifdef PKG_MEGA
    mov word [w16_fsto], 0          ; (mov keeps the flags)
%endif
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; w16l_segsup - the discardable segments loaded at launch (SPEC.md 124.26.3):
; the entry point's, every PRELOAD and every kept one - all of them on a CPU
; the census decides for. A block for each first, then each filled, so a kept
; segment's paragraph is there for every relocation that names it. A PRELOAD
; one that does not fit waits for its first call. ES = the tables.
; out: CF=1 refused, [w16_l1]/[w16_l2] written. Keeps ES.
; -----------------------------------------------------------------------------
w16l_segsup:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    cmp word [w16_cmb], 0
    jne .some
    jmp .ok
.some:
%ifdef PKG_MEGA
    call w16l_stabmk                ; their stable selectors (124.26.12)
%endif
    mov cl, 1                       ; CL = 1: every one (the census)
%ifndef W16_CENSUS_ALWAYS
    cmp byte [w16_cpu186], 0
    je .blocks
    xor cl, cl
%endif
.blocks:
    xor bx, bx
.alloc:
    mov dx, bx
    shr dx, 1
    inc dx                          ; DX = its number
    call w16l_isdlive
    jnc .anext
    or cl, cl
    jnz .must
    push es
    push si
    call w16l_lent
    test byte [es:si + W16CL_FL], W16CLF_KEEP
    pop si
    pop es
    jnz .must
    mov si, [w16_ne]
    cmp dx, [es:si + NE_CS]         ; the entry point's
    je .must
    cmp byte [w16_ntk], 0           ; a later task: PRELOAD waits too, for
    jne .anext                      ;   its code can free only its own (124.28.5)
    call w16l_segtab
    test word [es:di + 4], NSF_PRELOAD
    jz .anext
    call w16l_segalloc              ; a PRELOAD one if it fits
    jmp short .anext
.must:
    call w16l_segalloc
    jc .nomem
.anext:
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .alloc
    xor bx, bx                      ; then each one that has a block, filled
.fill:
    mov dx, bx
    shr dx, 1
    inc dx
    call w16l_isdlive
    jnc .fnext
    cmp word [w16_sbase + bx], 0
    je .fnext
    call w16l_segfill
    jc .out
.fnext:
    inc bx
    inc bx
    mov ax, bx
    shr ax, 1
    cmp ax, [w16_nseg]
    jb .fill
.ok:
    clc
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.nomem:
    mov si, w16_r_mem
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
    stc
    jmp short .out

%ifdef PKG_MEGA
; =============================================================================
; STABLE SELECTORS (SPEC.md 124.26.12). A discardable segment the program or a
; library names by its number has ONE selector for the module's life, a handle
; descriptor in a cell after the live table: not present while the segment is
; discarded, present over its block while it is loaded.
; =============================================================================

; w16l_scell - DX = a segment's number: ES:SI -> its selector cell; CF=1 none.
; Keeps the rest.
w16l_scell:
    call w16l_lent
    jc .ret
    push ax
    mov si, [w16_cnseg]             ; the cells follow the live table
    mov ax, si
    shl si, 1
    add si, ax
    shl si, 1                       ; * W16CL_SIZE
    mov ax, dx
    dec ax
    shl ax, 1
    add si, ax
    pop ax
    clc
.ret:
    ret

; w16l_stabget - DX = a segment's number: CF=0 AX = its stable selector; CF=1
; it has none (AX kept). Keeps the rest.
w16l_stabget:
    push es
    push si
    call w16l_lent
    jc .no
    test byte [es:si + W16CL_FL], W16CLF_STAB | W16CLF_STO
    jz .no                          ; (a store segment's cell: its code
    call w16l_scell                 ;   descriptor, 124.34.4.11)
    mov si, [es:si]
    or si, si
    jz .no
    mov ax, si
    pop si
    pop es
    clc
    ret
.no:
    pop si
    pop es
    stc
    ret

; w16l_stabmk - every segment the check pass marked STAB: its handle
; descriptor made over the module block, limit 0, not present. One that cannot
; be had is KEPT instead, loaded at launch (the arm degrades to 124.26.11).
; Keeps all.
w16l_stabmk:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    mov dx, 1
.n:
    call w16l_lent
    jc .out
    test byte [es:si + W16CL_FL], W16CLF_STAB
    jz .next
    call w16l_scell
    cmp word [es:si], 0
    jne .next
    push es
    push si
    push dx
    mov ax, [w16_cmb]
    ICALL w16_vfind                 ; SI = the claim's row, DX = paragraphs in
    jc .bad
    mov ax, dx
    mov si, [si + W16V_SEL]
    xor dx, dx
    mov cx, 1                       ; limit 0
    mov bl, SEG_HND
    call OSAPI_SEG                  ; DX = the handle descriptor
    jc .bad
    mov cx, 2                       ; code, not present
    mov bl, SEG_TYPE
    call OSAPI_SEG
    mov ax, dx
    pop dx
    pop si
    pop es
    mov [es:si], ax
    jmp short .next
.bad:
    pop dx
    pop si
    pop es
    call w16l_lent
    and byte [es:si + W16CL_FL], ~W16CLF_STAB & 0xFF
    or byte [es:si + W16CL_FL], W16CLF_KEEP
.next:
    inc dx
    jmp short .n
.out:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16l_stabaim - DX = a segment's number, AX = a virtual paragraph (0: the
; module block), CX = bytes (0 = 64 KB): its stable selector re-aimed there.
; CF=0 also when it has none. Keeps all.
w16l_stabaim:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov di, ax
    call w16l_stabget
    jc .ok
    mov bx, ax                      ; BX = the selector
    mov ax, di
    or ax, ax
    jz .mb
    call w16l_lent                  ; a store block: AX is its selector
    test byte [es:si + W16CL_FL], W16CLF_STO ; (124.34.4.11)
    jz .blk
    mov si, ax
    xor ax, ax
    jmp short .hnd
.mb:
    mov ax, [w16_cmb]
.blk:
    ICALL w16_vfind                 ; keeps CX
    jc .ret
    mov ax, dx
    mov si, [si + W16V_SEL]
.hnd:
    mov dx, bx
    mov bl, SEG_HND
    call OSAPI_SEG
    jmp short .ret
.ok:
    clc
.ret:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16l_stabtype - DX = a segment's number, CX = 1 present / 2 not: its stable
; selector's type set (SEG_TYPE). Keeps all.
w16l_stabtype:
    push ax
    push bx
    push dx
    call w16l_stabget
    jc .ok
    mov dx, ax
    mov bl, SEG_TYPE
    call OSAPI_SEG
    jmp short .ret
.ok:
    clc
.ret:
    pop dx
    pop bx
    pop ax
    ret

; w16l_park - DX = a loaded segment's number: not present first, then off its
; block onto the module block, so an arena's free cannot take the descriptor.
; Keeps all.
w16l_park:
    push cx
    push ax
    mov cx, 2
    call w16l_stabtype
    xor ax, ax
    mov cx, 1
    call w16l_stabaim
    pop ax
    pop cx
    ret

; w16l_stabfree - the module in place: every descriptor in its cells given
; back (the module's end). Keeps all.
w16l_stabfree:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov dx, 1
.n:
    call w16l_scell
    jc .out
    mov di, dx
    xor dx, dx
    xchg dx, [es:si]
    or dx, dx
    jz .skip
    xor si, si
    mov bl, SEG_HND
    call OSAPI_SEG
.skip:
    mov dx, di
    inc dx
    jmp short .n
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16l_csel - ES:DI = a live entry of the module in place (loaded): AX = the
; code selector a stack names it by. Keeps the rest.
w16l_csel:
    push dx
    push si
    mov ax, di
    xor dx, dx
    mov si, W16CL_SIZE
    div si
    inc ax
    mov dx, ax                      ; DX = its number
    call w16l_stabget
    jnc .out
    mov ax, [es:di + W16CL_BASE]
    push cx
    mov cl, 1
    ICALL w16_ssel
    pop cx
.out:
    pop si
    pop dx
    ret

; w16l_dxsel - w16l_segin1's answer in DX = a paragraph, AX = its number (CF
; as it left): DX = the code selector. Keeps all else.
w16l_dxsel:
    jc .r
    push ax
    xchg ax, dx
    call w16l_stabget
    jnc .got
    push cx
    mov cl, 1
    ICALL w16_ssel
    pop cx
.got:
    mov dx, ax
    pop ax
    clc
.r:
    ret

; w16l_npfind - DX = a not-present selector (the error code's): AX = the number
; of the segment it is the stable selector of, BX = 0 the program's / a
; library's record; CF=1 none. Keeps the rest.
w16l_npfind:
    push cx
    push si
    push es
    and dx, 0xFFFC
    xor bx, bx
.mod:
    call w16l_cdx
    cmp word [w16_cmb], 0
    je .next
    W16SEG es, [w16_clive]
    mov cx, [w16_cnseg]
    mov si, cx
    shl si, 1
    add si, cx
    shl si, 1                       ; the first cell
.c:
    mov ax, [es:si]
    and ax, 0xFFFC
    cmp ax, dx
    je .found
    add si, 2
    loop .c
.next:
    call w16l_cdx
    call w16l_nextmod
    jnc .mod
    stc
    jmp short .out
.found:
    mov ax, [w16_cnseg]
    sub ax, cx
    inc ax
    call w16l_cdx
    clc
.out:
    pop es
    pop si
    pop cx
    ret

; w16l_npload - AX = the not-present selector a #NP named: its segment loaded
; (SPEC.md 124.26.12), the program's or a library's. CF=1 not, the lines
; written. [w16_nplod] is set for its length. Keeps all but AX.
w16l_npload:
    push bx
    push dx
    push si
    push di
    test byte [w16_nplod], 1        ; one at a time: a second is refused
    jnz .bad                        ;   (the owner's loading flag)
    or byte [w16_nplod], 1
    mov dx, ax
    pushf                           ; (one cli window: an IRQ between the two
    cli                             ;   OCW3s would read the ISR for its IRR)
    mov al, 0x0B                    ; the PIC's in-service register: a hardware
    out 0x20, al                    ;   interrupt handler is running, and no
    in al, 0x20                     ;   program's code runs in one, so this is
    mov ah, al                      ;   not the program's fault to repair
    mov al, 0x0A                    ; (its IRR again, as everyone else reads it)
    out 0x20, al
    popf
    or ah, ah
    jnz .bad
    call w16l_npfind                ; AX = its number, BX = whose
    jc .bad
    call w16l_segbx                 ; (DX is spent)
    jmp short .out
.bad:
    mov si, w16_r_code
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
    stc
.out:
    pushf                           ; (the answer's carry: the `and` clears it)
    and byte [w16_nplod], ~1 & 0xFF
    popf
    pop di
    pop si
    pop dx
    pop bx
    ret

; w16l_nplow - w16l_npload for a #NP on WIN16's own stack (w16_npent's second
; arm): no code is discarded to make the room. Keeps all but AX.
w16l_nplow:
    or byte [w16_nplod], 2
    call w16l_npload
    pushf
    and byte [w16_nplod], ~2 & 0xFF
    popf
    ret
%endif

; -----------------------------------------------------------------------------
; w16l_segin - discardable segment AX of the module whose thunks are at code
; segment DX loaded while the program runs (SPEC.md 124.26.3), for
; w16_segld: the program's, or a library's (124.26.11), whose segment is
; loaded with the program's loader state set aside and its own in place.
; out: CF=0 DX = its paragraph; CF=1 not loaded, [w16_l1]/[w16_l2] say why.
; Keeps all but DX.
; -----------------------------------------------------------------------------
w16l_segin:
    push bx
    call w16l_whose                 ; BX = 0 the program's, else a record
    call w16l_segbx
    pop bx
    ret

; w16l_segbx - w16l_segin's load once the module is known: BX = 0 the
; program's, else a library's record, AX = the segment's number
w16l_segbx:
    or bx, bx
    jnz .lib
%ifdef PKG_MEGA
    call w16l_segin1
    jmp w16l_dxsel                  ; DX = its code selector, not its paragraph
%else
    jmp w16l_segin1
%endif
.lib:
    push cx
    mov cx, [w16_dir]               ; the program's folder: the library's
    push cx                         ;   own stands in for it
    mov cl, [w16_vol]
    push cx
    call w16l_push
    call w16l_libin
    call w16l_segin1
%ifdef PKG_MEGA
    call w16l_dxsel                 ; (its six words are in place)
%endif
    pushf
    call w16l_pop
    popf
    pop cx
    mov [w16_vol], cl
    pop cx
    mov [w16_dir], cx
    pop cx
    ret

; w16l_whose - DX = the code segment a thunk was called through -> BX = 0
; the program's thunks (or no module's), else the record of the library
; whose they are (SPEC.md 124.26.11). Keeps the rest.
w16l_whose:
    push ax
    push es
    mov ax, dx
    xor bx, bx
%ifdef PKG_MEGA
    push dx                         ; the code half the program's thunks are
    mov dx, [w16_cthk]              ;   called through (w16l_thkcs), and each
    call w16l_thkcs                 ;   library's (W16LM_TCS): selectors all
    cmp dx, ax
    pop dx
    jne .lib
    cmp word [w16_cthk], 0
    jne .out
%else
    cmp ax, [w16_cthk]
    je .out
%endif
.lib:
    call w16l_nextmod
    jc .out                         ; (BX = 0)
    W16SSEG es, [bx + W16L_MREC]
%ifdef PKG_MEGA
    cmp ax, [es:W16LM_TCS]
%else
    cmp ax, [es:W16LM_CD + 6]       ; its w16_cthk
%endif
    jne .lib
.out:
    pop es
    pop ax
    ret

; w16l_libin - BX = a library's record: in the program's place, what
; loading one of its segments reads - its six words, its file's name and
; folder, its DGROUP, its record and its module references (SPEC.md
; 124.26.11). Keeps all.
w16l_libin:
    push ax
    push cx
    push si
    push di
    push es
    W16SSEG es, [bx + W16L_MREC]
    mov si, W16LM_CD
    mov di, w16_cmb
    mov cx, 6
.c:
    mov ax, [es:si]
    mov [di], ax
    inc si
    inc si
    inc di
    inc di
    loop .c
    mov ax, [w16_crel]              ; the tables' extent, which the entry and
    mov [w16_fend], ax              ;   name walks are bounded by (w16_crel:
                                    ;   their copy's length, made even)
    mov ax, [es:W16LM_DIR]
    mov [w16_dir], ax
    mov al, [es:W16LM_VOL]
    mov [w16_vol], al
    lea si, [bx + W16L_FILE]
    mov di, w16_name
    ICALL w16_strcpy
    mov ax, [bx + W16L_HINST]
    mov [w16_dgroup], ax
    mov ax, bx
    sub ax, w16_libs
    mov cl, 5                       ; / W16L_SIZE
    shr ax, cl
    mov [w16l_lrec], al
    W16SEG es, [w16_cmb]            ; its NE tables, at the block's 0
    mov word [w16_ne], 0
    mov ax, [es:NE_CMOD]
    mov [w16_nmod], ax
    push bx
    call w16_modules
    pop bx
    push bx                         ; ...and those that are libraries, as
    W16SSEG es, [bx + W16L_MREC]    ;   its load bound them (w16l_mlibs)
    xor bx, bx
.lib:
    cmp bx, [w16_nmod]
    jae .libs
    mov al, [es:W16LM_LIBS + bx]
    cmp al, 0xFF
    je .lnext
    or al, W16M_LIB
    mov [w16_modid + bx], al
.lnext:
    inc bx
    jmp short .lib
.libs:
    pop bx
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; w16l_segin1 - w16l_segin's load, of the module whose six words are in
; place: its folder made current and a cluster cache taken for it, the
; budget kept (124.26.6), a block, and it filled. out: CF=0 DX = its
; paragraph; CF=1 not loaded, [w16_l1]/[w16_l2] say why. Keeps all but DX.
; -----------------------------------------------------------------------------
w16l_segin1:
    push ax
    push bx
    push cx
    push si
    push di
    push bp
    push es
    mov dx, ax
    call w16l_lent                  ; ES:SI -> its live entry
    jc .bad
    mov ax, [es:si + W16CL_BASE]
    or ax, ax
    jz .load
    mov dx, ax                      ; already here
    clc
    jmp .ret
.bad:
    mov si, w16_r_reloc
    jmp .lines
.load:
    mov bp, dx                      ; BP = its number
    mov byte [w16_cdo], 1
    mov word [w16_ne], 0
    mov cx, [w16_cnseg]             ; the program's, whatever a library's
    mov [w16_nseg], cx              ;   load left in the loader's scratch
    xor bx, bx
    xor si, si
.sbase:
    mov ax, [es:si + W16CL_BASE]
    mov [w16_sbase + bx], ax
    add si, W16CL_SIZE
    inc bx
    inc bx
    loop .sbase
    call OSAPI_FILE_HERE            ; where the user is, to be put back
    push dx
    push bx
    mov dx, [w16_dir]
    mov bl, [w16_vol]
    call OSAPI_FILE_GOTO_QM
    mov si, w16_r_disk
    jc .back
    W16SEG es, [w16_cmb]
    mov bx, bp
    dec bx
    shl bx, 1
    call w16l_segtab                ; AX = its size
    add ax, 15
    mov cl, 4
    shr ax, cl
    inc ax                          ; AX = the paragraphs its block will take
.budget:                            ; the least recently used ones not in
    mov cx, [w16_cused]             ;   use, out until it fits (124.26.6)
    add cx, ax
    jc .over
    cmp cx, [w16_cbud]
    jbe .fits
.over:
%ifdef PKG_MEGA
    test byte [w16_nplod], 2
    jnz .fits
%endif
    mov dx, 0xFFFF
    call w16l_codeold
    jnc .budget
.fits:
    mov dx, bp                      ; its block first: the cluster cache is
    call w16l_segalloc              ;   for a moment, and smaller will do
    mov si, w16_r_code
    jc .back
    call w16l_segkeep               ; not discarded for its own cache
    push word [w16_csz]
    mov ax, [w16_csz]
.claim:
    push ax                         ; the cluster cache, a block of WIN16's:
    call w16l_b2p                   ;   W16_FCACHE KB, or one cluster when
    ICALL w16_kclaimp               ;   that cannot be had (124.26.3)
    pop ax
    jnc .cached
    cmp ax, [w16_clus]
    je .nocache
    mov ax, [w16_clus]
    mov [w16_csz], ax
    jmp short .claim
.nocache:
    pop word [w16_csz]
    mov dx, bp
    call w16l_segkeep
    call w16l_segdrop
    mov si, w16_r_code
    jmp short .back
.cached:
    W16TOSEL dx                     ; (w16_cseg holds a selector: 124.31.3)
    mov [w16_cseg], dx
    mov word [w16_clen], 0
    mov dx, bp
    call w16l_segkeep
    W16SEG es, [w16_cmb]
    call w16l_segfill
%ifndef PKG_MEGA
    jc .nopend                      ; what it kept (124.26.14), read with it
    call w16l_lent                  ;   held: their records may need room,
    or byte [es:si + W16CL_FL], W16CLF_HOLD ; and it is filled, not yet on
    call w16l_pend                  ;   any stack, and what w16_segld jumps
    pushf                           ;   to; CF as the fill's
    and byte [es:si + W16CL_FL], ~W16CLF_HOLD
    popf
.nopend:
%endif
    pop word [w16_csz]              ; (the flags kept)
    mov si, 1                       ; SI = 1: refused, the lines written
    jc .drop
    xor si, si                      ; SI = 0: loaded
    inc word [w16_cnload]
    jmp short .uncache
.drop:
    call w16l_segdrop
.uncache:
    xor dx, dx
    xchg dx, [w16_cseg]
    W16TOVIRT dx
    ICALL w16_kfree
.back:
    pop bx                          ; the user's folder back
    pop dx
    call OSAPI_FILE_GOTO_QM
    mov byte [w16_cdo], 0
    cmp si, 1
    ja .lines                       ; SI = line 1
    je .failed
    mov dx, bp
    call w16l_lent
    mov dx, [es:si + W16CL_BASE]
    clc
    jmp short .ret
.lines:                             ; SI = line 1, the program's name line 2
    mov di, w16_l1
    ICALL w16_strcpy
    mov si, w16_name
    mov di, w16_l2
    ICALL w16_strcpy
.failed:
    stc
.ret:
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; w16l_segdrop - discardable segment DX's block given back and its thunks
; pointed at w16_thkhit: it is not loaded. Keeps all.
w16l_segdrop:
    push ax
    push bx
    push si
    push es
    mov ax, dx
    push dx
    xor dx, dx
    call w16l_thkset
    pop dx
    call w16l_lent
%ifdef PKG_MEGA
    cmp word [es:si + W16CL_BASE], 0
    je .nopark
    test byte [es:si + W16CL_FL], W16CLF_STAB
    jnz .park
    test byte [es:si + W16CL_FL], W16CLF_STO
    jz .nopark
    push dx                         ; a store segment's own descriptor goes
    call w16l_scell                 ;   with its block (124.34.4.11)
    xor dx, dx
    xchg dx, [es:si]
    or dx, dx
    jz .nodesc
    xor si, si
    mov bl, SEG_HND
    call OSAPI_SEG
.nodesc:
    pop dx
    call w16l_lent
    jmp short .nopark
.park:
    call w16l_park                  ; not present, off its block (124.26.12)
.nopark:
%endif
    xor ax, ax
    xchg ax, [es:si + W16CL_BASE]
    or ax, ax
    jz .out
%ifdef PKG_MEGA
    test byte [es:si + W16CL_FL], W16CLF_STO
    jz .arena
    push dx
    test byte [es:si + W16CL_FL], W16CLF_CNT
    jz .nobud
    push ax                         ; the budget's paragraphs back
    push di
    push es
    mov bx, dx                      ; (its NE row, the tables at the module
    dec bx                          ;   block's 0 whatever load is under way)
    shl bx, 1
    shl bx, 1
    shl bx, 1
    W16SEG es, [w16_cmb]
    mov di, [es:NE_SEGTAB]
    mov ax, [es:di + bx + 2]
    cmp ax, [es:di + bx + 6]
    jae .len
    mov ax, [es:di + bx + 6]
.len:
    call w16l_paras
    sub [w16_cused], ax
    pop es
    pop di
    pop ax
.nobud:
    and byte [es:si + W16CL_FL], ~(W16CLF_STO | W16CLF_CNT) & 0xFF
    mov dx, ax
    call w16l_tfree                 ; the store's block back
    pop dx
    jmp short .out
.arena:
%endif
    dec ax                          ; its header
    W16SEG es, ax
    cmp byte [es:GH_OWNER + 1], 0   ; the budget is the program's code's
    jne .free                       ;   (SPEC.md 124.26.11)
    mov bx, [es:GH_SIZE]
    sub [w16_cused], bx
.free:
    ICALL w16_gfreeblk
.out:
    pop es
    pop si
    pop bx
    pop ax
    ret

; w16l_segkeep - discardable segment DX's W16CLF_KEEP flipped: set while its
; block is new and its cluster cache is claimed, which may discard code
; (w16l_codeold passes a kept one over), clear again after. Keeps all.
w16l_segkeep:
    push si
    push es
    call w16l_lent
    xor byte [es:si + W16CL_FL], W16CLF_KEEP
    pop es
    pop si
    ret

; w16l_cfreeall - the module block of the module whose six words are in
; w16_cmb..w16_cnord given back, with every discardable segment of it that
; is loaded: a library's end, or its load refused (SPEC.md 124.26.11).
; [w16_cmb] = 0 after. Keeps all.
w16l_cfreeall:
    push dx
    cmp word [w16_cmb], 0
    je .out
    mov dx, [w16_cnseg]
.seg:
    call w16l_isdlive               ; each discardable one: its block, if it
    jnc .next                       ;   has one, and its thunks
    call w16l_segdrop
.next:
    dec dx
    jnz .seg
%ifdef PKG_MEGA
    call w16l_stabfree              ; and the descriptors (124.26.12)
    call w16l_tfreec                ; and its thunks' block
%endif
    xor dx, dx
    xchg dx, [w16_cmb]
    ICALL w16_kfree
.out:
    pop dx
    ret

; w16l_libfree - SI = a library's record, at its end (w16l_drop): its module
; block and its loaded discardable code given back (SPEC.md 124.26.11).
; Keeps all.
w16l_libfree:
    push bx
    mov bx, si
    call w16l_cdx
    call w16l_cfreeall
    call w16l_cdx                   ; (its six words 0 now)
    pop bx
    ret

; -----------------------------------------------------------------------------

%ifdef PKG_MEGA
; -----------------------------------------------------------------------------
; THE STORE (kern_mega, SPEC.md 124.31.3, 124.34.1): WIN16's own blocks that
; need no paragraph arithmetic - a module's thunks (eight bytes an entry
; ordinal, 124.26.14), the parts it keeps (w16_pkeeps) and each task's DOS
; (w16_dosup) - are carved from one plain claim of WIN16's outside the map,
; so the 1,012 KB of virtual paragraphs is the program's: WordPerfect 5.2's
; program and six libraries have 12,700 ordinals, 100 KB, and the kept parts
; and three tasks' DOS another 180 KB. Its first W16TS_HDR paragraphs are a
; table of the blocks carved from it; a block starts on 512 bytes (a DOS's
; window is read into), and is answered as a data selector based in it. The
; store is claimed at its first ask and GROWS (MEMP_REGROW, its selectors
; following it) to W16TS_MAXP; a block that fits nowhere, or no store at
; all, is a block of the global heap with the same kind of value, a
; selector. Every holder keeps the selector: it is never handed to W16SEG.
; -----------------------------------------------------------------------------
W16TS_N     equ 128                 ; blocks in the store at once (its code
                                    ;   segments among them, 124.34.4.11)
W16TS_HDR   equ W16TS_N * 4 / 16    ; ...its table's paragraphs: a block's
                                    ;   first paragraph and paragraphs
W16TS_AGE   equ 32                  ; ...then the moveable handles' ages
                                    ;   (w16_ghasel, a word a handle)
W16TS_A0    equ 64                  ; ...and the first block, on 512 bytes
W16TS_KB    equ 192                 ; the store asked for, then half
W16TS_MAXP  equ 0xF000              ; ...and grown to this at most (paragraphs:
                                    ;   960 KB, its code too, 124.34.4.11)
%if W16TS_HDR > W16TS_AGE || W16TS_AGE + 2 * W16_NGH / 16 > W16TS_A0 || W16TS_A0 % 32
  %error "the store's header: its table, then the ages, then a 512-byte block"
%endif

; w16l_tnew - AX = bytes (not 0): a block of the store -> CF=0 DX = a data
; selector based at it, zeroed; CF=1 none. Keeps the rest. w16l_tnewp - the
; same, AX = PARAGRAPHS (not 0).
w16l_tnew:
    push ax
    add ax, 15
    rcr ax, 1                       ; paragraphs (the carry kept)
    shr ax, 1
    shr ax, 1
    shr ax, 1
    call w16l_tnewp
    pop ax
    ret
w16l_tnews:                         ; the store only, never the heap: a
    push bp                         ;   code segment (124.34.4.11)
    mov bp, 1
    jmp short w16l_tnewp.in
w16l_tnewp:
    push bp
    xor bp, bp
.in:
    push ax
    push bx
    push cx
    push si
    push di
    push es
    mov cx, ax                      ; CX = its paragraphs
    call w16l_tsto                  ; ES = the store's table; CF=1 none
    jc .heap
.first:
    mov bx, W16TS_A0                ; BX = a candidate, past the header
.cand:
    add bx, 31                      ; ...on 512 bytes
    jc .grow
    and bl, 0xE0
    mov dx, bx
    add dx, cx
    jc .grow
    cmp dx, [w16_tspar]
    ja .grow                        ; past the store's end
    xor si, si                      ; overlaps a block?
.ov:
    cmp word [es:si + 2], 0
    je .ovn
    mov ax, [es:si]
    cmp ax, dx                      ; it starts at or past the candidate's end
    jae .ovn
    add ax, [es:si + 2]
    cmp ax, bx                      ; ...or ends at or before its start
    jbe .ovn
    mov bx, ax                      ; overlaps: the next candidate, its end
    jmp short .cand
.ovn:
    add si, 4
    cmp si, W16TS_N * 4
    jb .ov
    xor si, si                      ; it fits: a free row
.row:
    cmp word [es:si + 2], 0
    je .take
    add si, 4
    cmp si, W16TS_N * 4
    jb .row
    jmp short .heap
.grow:
    call w16l_tgrow                 ; ES = the table again; CF=1 it cannot
    jnc .first
    jmp short .heap
.take:
    mov ax, bx
    mov dx, [w16_tsto]
    push cx
    mov bl, SEG_SUB
    call OSAPI_SEG                  ; DX = a selector based at AX
    pop cx
    jc .heap
    mov [es:si], ax
    mov [es:si + 2], cx
    jmp short .zero
.heap:
    or bp, bp                       ; (w16l_tnews: none)
    stc
    jnz .out
    mov ax, cx                      ; in the global heap: its paragraphs
    ICALL w16_kclaimp               ; DX = the block (virtual)
    jc .out
    mov ax, dx
    push cx
    xor cx, cx
    xor bl, bl
    ICALL w16_psel                  ; AX = a data selector there
    pop cx
    jnc .hsel
    ICALL w16_kfree
    stc
    jmp short .out
.hsel:
    mov dx, ax
.zero:
    mov es, dx
    xor di, di
    xor ax, ax
    shl cx, 1
    shl cx, 1
    shl cx, 1                       ; words
    cld
    rep stosw
    clc
.out:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    pop bp
    ret

; w16l_tgrow - CX = paragraphs a block needs: the store grown by them and
; 64 KB more, to W16TS_MAXP at most -> CF=0 ES = its table (the claim may
; have moved, and its selectors with it); CF=1 not grown. Keeps the rest.
w16l_tgrow:
    push ax
    push bx
    push dx
    mov ax, [w16_tspar]
    add ax, cx
    jc .cap
    add ax, 0x1000
    jc .cap
    cmp ax, W16TS_MAXP
    jbe .ask
.cap:
    mov ax, W16TS_MAXP
.ask:
    cmp ax, [w16_tspar]
    jbe .no
    push ax
    mov dx, [w16_tsto]
    mov bl, MEMP_REGROW
    call OSAPI_MEM_P                ; DX = the claim NOW
    pop ax
    jc .no
    mov [w16_tsto], dx
    mov [w16_tspar], ax
    mov es, dx
    clc
    jmp short .out
.no:
    stc
.out:
    pop dx
    pop bx
    pop ax
    ret

; w16l_tsto - ES = the store's table, the store claimed the first time it is
; asked for: W16TS_KB, else half. CF=1 none. Keeps the rest.
w16l_tsto:
    push ax
    push bx
    push cx
    push di
    cmp word [w16_tsto], 0
    jne .have
    mov ax, W16TS_KB
.try:
    push ax
    mov bx, HUGE_NOBRIDGE           ; one run of memory, as the map's claims
    call OSAPI_MEM_HUGE             ; DX = its first selector, AX = KB
    pop cx
    jnc .got
    mov ax, cx
    shr ax, 1
    cmp ax, 32
    jae .try
    stc
    jmp short .out
.got:
    mov cl, 6
    shl ax, cl
    mov [w16_tspar], ax
    mov [w16_tsto], dx
    mov es, dx
    xor di, di                      ; the table and the ages, empty
    xor ax, ax
    mov cx, W16TS_A0 * 8
    cld
    rep stosw
    mov ax, W16TS_AGE               ; the ages' selector (w16_gtouch)
    mov cx, 2 * W16_NGH / 16
    mov bl, SEG_SUB
    call OSAPI_SEG
    jc .have
    mov [w16_ghasel], dx
.have:
    mov es, [w16_tsto]
    clc
.out:
    pop di
    pop cx
    pop bx
    pop ax
    ret

; w16l_tfreec - the thunk block [w16_cthk] given back, [w16_cthk] = 0.
; w16l_tfree - DX = a block w16l_tnew gave: given back. Keep all
w16l_tfreec:
    push dx
    xor dx, dx
    xchg dx, [w16_cthk]
    call w16l_tfree
    pop dx
    ret
w16l_tfree:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    or dx, dx
    jz .out
    cmp word [w16_tsto], 0
    je .heap
    push dx
    mov bl, SEG_LIN
    call OSAPI_SEG                  ; DX:AX = its linear base
    mov cx, ax
    mov bx, dx
    mov dx, [w16_tsto]
    push bx
    mov bl, SEG_LIN
    call OSAPI_SEG                  ; ...and the store's
    pop bx
    sub cx, ax
    sbb bx, dx                      ; BX:CX = bytes in
    pop dx
    jb .heap
    cmp bx, 0x10
    jae .heap                       ; past a megabyte: not the store's
    mov ax, cx                      ; paragraphs in
    mov cl, 4
    shr ax, cl
    mov cl, 12
    shl bx, cl
    or ax, bx
    mov es, [w16_tsto]
    xor si, si
.row:
    cmp word [es:si + 2], 0
    je .rn
    cmp [es:si], ax
    jne .rn
    mov word [es:si + 2], 0         ; its row free (its selector goes with
    jmp short .out                  ;   the store: SEG_SUB, SPEC.md 50.6.11)
.rn:
    add si, 4
    cmp si, W16TS_N * 4
    jb .row
.heap:
    mov ax, dx                      ; a block of the global heap
    ICALL w16_pvirt
    jc .out
    mov dx, ax
    ICALL w16_kfree
.out:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16l_mdrop - SI -> a library's record, its count 0 (w16l_drop, part 3's,
; through w16_ldcall): its discardable code (w16l_libfree), its code block,
; its DGROUP and its module record given back. Keeps all.
w16l_mdrop:
    push ax
    push es
    mov es, [si + W16L_MREC]
    cmp word [es:W16LM_CD], 0       ; its discardable code, and its module
    je .ncd                         ;   block (SPEC.md 124.26.11)
    call w16l_libfree
.ncd:
    mov ax, [si + W16L_CODE]
    ICALL w16_gfreeh                ; (0: none, nothing done)
    mov ax, [si + W16L_HINST]
    ICALL w16_pin                   ; (the program's selector: 124.31.3)
    cmp ax, [es:W16LM_RTAB]         ; no DGROUP: hInstance is the table's
    je .nd                          ;   block, which goes with the record
    ICALL w16_gfreeh
.nd:
    mov ax, es
    call w16l_mrfree
    pop es
    pop ax
    ret

; w16l_mrfree - AX = a library's module record, a block of the STORE (SPEC.md
; 124.34.1.5): it and its resource table's block (W16LM_RTAB) given back.
; Keeps all.
w16l_mrfree:
    push ax
    push dx
    push es
    mov dx, ax
    mov es, ax
    mov ax, [es:W16LM_RTAB]
    ICALL w16_gfreeh                ; (0: none, nothing done)
    call w16l_tfree
    pop es
    pop dx
    pop ax
    ret
%endif


; w16l_codeold - DX = an age: the least recently used discardable code
; segment older than it, the program's or a library's, that no live stack
; names, discarded (SPEC.md 124.26.5, 124.26.11). One that is named is in
; use: it is aged as new and the next is tried. A program's is named by its
; own stack; a library's by any task's. CF=1 none went. Keeps all.
; -----------------------------------------------------------------------------
w16l_codeold:
    push ax
    push bx
    push cx
    push si
    push di
    push bp
    push es
    mov cx, 2 * W16_MAXSEG          ; at most so many are found in use
.try:
    mov di, 0xFFFF                  ; DI = the oldest's entry, BP its age,
    mov bp, dx                      ;   SI its module (0 the program's, else
    mov si, di                      ;   a library's record; FFFFh none)
    xor bx, bx                      ; BX = the module looked at
.mod:
    call w16l_cdx                   ; its six words in place...
    call w16l_oldest
    call w16l_cdx                   ; ...and back (the flags kept)
    jnc .nmod
    mov si, bx
.nmod:
    call w16l_nextmod
    jnc .mod
    cmp si, 0xFFFF
    je .none
    mov bx, si
    call w16l_cdx                   ; the oldest's module, in place
    W16SEG es, [w16_clive]
    call w16l_ulenset               ; what a return offset into it can be
    mov ax, [es:di + W16CL_BASE]
%ifdef PKG_MEGA
    call w16l_csel                  ; the stack names its code selector
%endif                              ;   (124.31.4), its stable one (124.26.12)
    call w16l_inuse
    je .used
    or bx, bx                       ; a library's: any task's stack
    jz .drop
    call w16l_pkuse
    jne .drop
.used:
    inc word [w16_gclock]           ; in use: new, and the next one
    mov ax, [w16_gclock]
    mov [es:di + W16CL_AGE], ax
    call w16l_cdx
    loop .try
.none:
    stc
    jmp short .out
.drop:
    push dx
    push bx
    mov ax, di                      ; its number: the entry / 6 + 1
    xor dx, dx
    mov bx, W16CL_SIZE
    div bx
    inc ax
    mov dx, ax
    call w16l_segdrop
    inc word [w16_cndrop]
    pop bx
    pop dx
    call w16l_cdx
    clc
.out:
    pop es
    pop bp
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; w16l_oldest - in the module whose six words are in place: a loaded
; discardable segment, neither kept nor new, older than BP. CF=1 the oldest
; of them: DI = its live entry, BP = its age. CF=0 none, DI and BP kept.
; Keeps the rest.
w16l_oldest:
    push ax
    push cx
    push si
    push es
    xor ah, ah                      ; AH = 1 once one is found
    cmp word [w16_cmb], 0
    je .out
    W16SEG es, [w16_clive]
    xor si, si
    mov cx, [w16_cnseg]
%ifdef PKG_MEGA
    push dx                         ; DL = what passes one over: the store's
    mov dl, W16CLF_DISC | W16CLF_KEEP | W16CLF_NEW ; too when the room is an
    test byte [w16_nplod], 4        ;   arena's (w16l_codeoldh, 124.34.4.11)
    jz .seg
    or dl, W16CLF_STO
%endif
.seg:
    mov al, [es:si + W16CL_FL]
%ifdef PKG_MEGA
    and al, dl
%else
    and al, W16CLF_DISC | W16CLF_KEEP | W16CLF_NEW | W16CLF_HOLD
%endif
    cmp al, W16CLF_DISC
    jne .next
    cmp word [es:si + W16CL_BASE], 0
    je .next
    cmp [es:si + W16CL_AGE], bp
    jae .next
    mov bp, [es:si + W16CL_AGE]
    mov di, si
    mov ah, 1
.next:
    add si, W16CL_SIZE
    loop .seg
%ifdef PKG_MEGA
    pop dx
%endif
.out:
    shr ah, 1                       ; CF = found
    pop es
    pop si
    pop cx
    pop ax
    ret

; w16l_cdx - BX = a library's record: its module block's six words
; exchanged with w16_cmb..w16_cnord, so the routines that work on "the"
; module work on it; again puts them back. BX = 0: the program's, in place
; already. Keeps every register and the flags (SPEC.md 124.26.11).
w16l_cdx:
    pushf
    or bx, bx
    jz .out
    push ax
    push cx
    push si
    push es
    W16SSEG es, [bx + W16L_MREC]
    mov si, W16LM_CD
    mov cx, 6
.x:
    mov ax, [es:si]
    xchg ax, [si + w16_cmb - W16LM_CD]
    mov [es:si], ax
    inc si
    inc si
    loop .x
    pop es
    pop si
    pop cx
    pop ax
.out:
    popf
    ret

; w16l_nextmod - BX = 0 or a library's record -> BX = the next record whose
; library has a module block, CF=0; CF=1 none, BX = 0. Keeps the rest.
w16l_nextmod:
    push es
    or bx, bx
    jnz .adv
    mov bx, w16_libs - W16L_SIZE
.adv:
    add bx, W16L_SIZE
    cmp bx, w16_libs + W16_NLIB * W16L_SIZE
    jae .none
    cmp byte [bx + W16L_COUNT], 0
    je .adv
    W16SSEG es, [bx + W16L_MREC]
    cmp word [es:W16LM_CD], 0
    je .adv
    clc
    pop es
    ret
.none:
    xor bx, bx
    stc
    pop es
    ret

; w16l_pkuse - AX = what a stack would hold for a library's segment: ZF=1 a
; PARKED task's live stack returns into it (w16l_scanw), or a parked task has no stack
; yet (SPEC.md 124.26.11, 124.28.2: its stack words read in its context
; block). Keeps all.
w16l_pkuse:
    push bx
    push cx
    push dx
    push di
    push es
    mov bx, w16_task
    mov dx, W16_MAXTASK
.t:
    cmp byte [bx + W16K_ST], W16KS_FREE
    je .n
    cmp word [bx + W16K_CTX], 0     ; the current task's: scanned already
    je .n
    mov es, [bx + W16K_CTX]
    mov cx, [es:w16_stop_bo]
    or cx, cx
    jz .out                         ; no stack yet: in use (ZF=1)
    mov di, [es:w16_pss_bo + w16_psp_ - w16_pss]
    mov es, [es:w16_pss_bo]
    sub cx, di
    jbe .n
    shr cx, 1
    jz .n
    call w16l_scanw
    je .out
.n:
    add bx, W16K_SIZE
    dec dx
    jnz .t
    inc dx                          ; ZF=0: none names it
.out:
    pop es
    pop di
    pop dx
    pop cx
    pop bx
    ret

; w16l_scanw - ES:DI = a live stack's words, CX of them, AX = a segment:
; ZF=1 one of them is a far return address into it, the segment with the
; word below it an offset inside [w16l_ulen] (SPEC.md 124.26.5). Any word
; equal to it was the test before: a saved BP or an offset that happened to
; equal a selector held in-use code at a time Mozart's last bitmap needed
; the run it split. Clobbers CX, DI.
w16l_scanw:
    cld
.s:
    repne scasw
    jne .out                        ; none (ZF=0)
    push ax
    mov ax, [es:di - 4]             ; the return offset: 1 up to the length
    dec ax
    cmp ax, [w16l_ulen]
    pop ax
    jb .hit
    jcxz .none
    jmp short .s
.none:
    or sp, sp                       ; ZF=0
    ret
.hit:
    cmp ax, ax                      ; ZF=1
.out:
    ret

; w16l_ulenset - ES:DI = a live entry of the module in place: [w16l_ulen]
; = its segment's length, from the NE segment table (0 = 64KB). Keeps all.
w16l_ulenset:
    push ax
    push dx
    push si
    push es
    mov ax, di
    xor dx, dx
    mov si, W16CL_SIZE
    div si                          ; AX = the segment's index
    W16SEG es, [w16_cmb]            ; its NE tables, at the block's 0
    mov si, [es:NE_SEGTAB]
    shl ax, 1
    shl ax, 1
    shl ax, 1
    add si, ax
    mov ax, [es:si + 6]             ; its allocation (0 = 64KB)
    dec ax
    mov [w16l_ulen], ax             ; less one, as the scan compares
    pop es
    pop si
    pop dx
    pop ax
    ret

; w16l_inuse - AX = a paragraph: ZF=1 the program's live stack returns into
; it (w16l_scanw), from the waiting call's frame to the top (SPEC.md
; 124.26.5) - or the
; program has no stack yet: its own launch, which uses every segment it
; loads, so none of them goes for the next (124.26.3). Keeps all.
w16l_inuse:
    push cx
    push di
    push es
    cmp word [w16_stop], 0
    je .out
%ifdef PKG_MEGA
    cmp ax, [w16_res]               ; the program's ES and DS as the gate
    je .out                         ;   banked them: a 286 keeps their bases,
    mov es, [w16_pss]               ;   so a discard under one reads freed
    mov di, [w16_psp_]              ;   memory silently (124.26.12)
    cmp ax, [es:di + W16F_DS]
    je .out
    push ss                         ; ...and every segment register WIN16's own
    pop es                          ;   frames pushed (w16_gnew's ES, which is
    mov di, sp                      ;   the caller's): made not present there,
    mov cx, [w16_hsp]               ;   its pop is a #NP, and an interrupt's
    add cx, 10                      ;   pop of a register still holding it is
    sub cx, di                      ;   a #NP in the KERNEL, which is fatal.
    jbe .host                       ;   SP up to the host frame w16_resume
    shr cx, 1                       ;   pushed (its five words), exact words
    cld
    repne scasw
    je .out
.host:
%endif
    mov es, [w16_pss]
    mov di, [w16_psp_]
    mov cx, [w16_stop]
    sub cx, di
    jbe .no
    shr cx, 1
    jz .no
    call w16l_scanw
    jmp short .out
.no:
    xor cx, cx
    inc cx                          ; ZF = 0
.out:
    pop es
    pop di
    pop cx
    ret

; -----------------------------------------------------------------------------
; w16l_keep - part 5 kept when the program has discardable code (SPEC.md
; 124.26.3): copied into a block of the global heap with the bind table it
; built, where w16_ldcall far-calls it from now on. out: CF=1 SI = reason
; -----------------------------------------------------------------------------
w16l_keep:
    cmp word [w16_ldk], 0           ; one copy serves every task (124.28.2)
    jne .ok
    cmp word [w16_cmb], 0
    jne .need
    push bx                         ; ...or a library has a module block
    xor bx, bx                      ;   (SPEC.md 124.26.11)
    call w16l_nextmod
    pop bx
    jc .ok
.need:
    push ax
    push cx
    push dx
    push di
    push es
    mov ax, (w16l_end - w16l_base + 15) / 16  ; PARAGRAPHS (SPEC.md 50.3.7)
%ifdef PKG_MEGA
    call w16l_tnewp                 ; the arm's store, a selector (124.34.1)
    jc .mem
    mov es, dx
%else
    ICALL w16_kclaimp
    jc .mem
    W16SEG es, dx
%endif
    xor si, si
    xor di, di
    mov cx, (w16l_end - w16l_base + 1) / 2
    push ds
    push cs                         ; XSEC-OK: this part's own bytes, read
    pop ds
    cld
    rep movsw
    pop ds
    mov [w16_ldk], dx
    clc
    jmp short .out
.mem:
    mov si, w16_r_mem
    stc
.out:
    pop es
    pop di
    pop dx
    pop cx
    pop ax
    ret
.ok:
    clc
    ret

section .text
; --- the loader's own bss, beside the package's -----------------------------
; (declared here, in the image, rather than in w16_* bss: they are scratch
; for one load and a few bytes)
w16l_ulen:  dw 0                    ; w16l_scanw's bound, less one
w16l_code:  dw 0                    ; a library's code block (w16l_laylib)
w16l_dgb:   dd 0                    ; ...its DGROUP's bytes
w16l_rp:    dw 0                    ; ...its record, being written
w16l_lrec:  db 0                    ; ...its record, once registered
w16l_stoff: dw 0                    ; ...its segment tables, aside (stash)
w16l_entp:  dw 0                    ; ...its entry table and names, measured
w16l_entn:  dw 0
w16l_resp:  dw 0
w16l_resn:  dw 0
w16l_nresn: dw 0
w16l_ip:    dw 0                    ; ...and ne_csip
w16l_cs:    dw 0
w16_rpass:  db 0
w16_mkind:  db 0
%ifdef PKG_MEGA
w16l_dmax:  dw 0                    ; the most records of a segment left in
                                    ;   the file (W16_RTDEF)
%endif
w16_rseg:   dw 0
w16_mmod:   dw 0
w16_mord:   dw 0

; --- refusals: line 1 (line 2 is the file name unless said) -----------------
w16_r_disk:    db 'Cannot reach the disk it is on.', 0
w16_r_read:    db 'Cannot read the file.', 0
w16_r_notwin:  db 'This is not a Windows program.', 0
w16_r_tabs:    db 'Its tables are larger than WIN16 can read.', 0
w16_r_mem:     db 'Not enough memory to load it.', 0
w16_r_code:    db 'Not enough memory for its code.', 0
w16_r_lib:     db 'A Windows library, not a program.', 0
w16_r_self:    db 'It loads itself: not supported.', 0
w16_r_linkerr: db 'Its linker reported errors.', 0
%ifndef PKG_MEGA
w16_r_pmode:   db 'It needs protected mode.', 0
%endif
w16_r_os2:     db 'An OS/2 or later program.', 0
w16_r_segs:    db 'Too many segments.', 0
w16_r_nodata:  db 'It has no usable data segment.', 0
w16_r_mods:    db 'It imports too many modules.', 0
w16_r_iter:    db 'An iterated segment: not supported.', 0
w16_r_dgbig:   db 'Its data segment is over 64KB.', 0
w16_r_trunc:   db 'The file is damaged.', 0
w16_r_reloc:   db 'A relocation WIN16 cannot apply.', 0
w16_r_entry:   db 'Its entry point is not in it.', 0
w16_r_toomany: db 'It calls too much WIN16 lacks.', 0
w16_r_nbind:   db 'Imports more than WIN16 can bind (384).', 0
w16_r_notlib:  db 'Not a Windows library.', 0
w16_r_ldeep:   db 'Its libraries import too deeply.', 0
w16_r_nlib:    db 'It needs more libraries than WIN16 holds (16).', 0
