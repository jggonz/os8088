; =============================================================================
; assoc.inc - file type associations (SPEC.md 54)
;
; An extension names a PROGRAM, and the program owns the glyph. Two tables
; rather than one flat row, because BMP and GIF both mean Paint and a flat
; table would cache Paint's glyph twice:
;
;   assoc_stem[i]   8 bytes   the app's 8.3 stem, space-padded ('.O88' implied)
;   assoc_glyph[i]  8 bytes   its icon reduced to 8x8, one byte a row
;   assoc_ext[j]    4 bytes   3 extension bytes + the app index it names
;
; Every stride is a power of two on purpose: an 8086 has no `shl reg, imm`
; past 1, so a shift through CL is far cheaper than the `mul` an odd stride
; would force - and the harvest does this lookup once per listed file.
;
; NO TABLE CARRIES A FLAGS BYTE. "Slot free" is stem[0] / ext[0] == 0 - a
; sanitized display name's bytes are 0x21..0x7E and can never be 0 (SPEC.md
; 19.1) - and "glyph unresolved" is the eight bytes ORing to zero, which is
; exactly the all-zero sentinel fm_draw_icon16 already reads on disk_icons.
;
; ALL OF IT LIVES IN .text, not .bss: -f bin zeroes nothing, so initialised
; data is in the image and is writable at runtime (the ui_tm_cwd / dsk_fatw0 /
; fdlg_win idiom). The build-time defaults ARE the table, and a runtime
; registration writes over a row - one copy of the data, no init code, and
; "take over an existing one" needs no special case.
; =============================================================================
;
; KERN_BIG ONLY (SPEC.md 54.0). The gate is HERE rather than around
; kernel.asm's %include for tools/kernsize.py's reason, which that line
; records: a whole file behind one %ifdef reports as a zero row instead of
; vanishing, and the per-module pass keeps assembling.
%ifdef OS88_ASSOC

ASSOC_NAPP   equ 16             ; app slots - 19 resident bytes each (stem,
                                ; glyph, cluster, volume)
ASSOC_NEXT   equ 32             ; extension slots - 4 each. Both were 12 and
                                ; 24, and NOTHING FREES A SLOT in a session, so
                                ; a machine that met more than 7 declaring
                                ; programs past the five built-ins dropped the
                                ; rest silently: office360 with apps360 wanted
                                ; 9, a full hard-disk install 11 and 20 new
                                ; extensions. 16/32 is that install's 11 and
                                ; 20 past the built-ins, at 112 resident bytes;
                                ; the 32/64 a full ASSOC.DAT could declare was
                                ; 560 and refused (SPEC.md 54.2)
ASSOC_STICKY equ 0x80           ; ext slot bit 7: claimed by a RUNTIME
                                ; registration, so a header declaration
                                ; (SPEC.md 54.5) may not take it back
ASSOC_IX     equ 0x7F           ; ...and the index under it
ASSOC_FIND   equ 0xEF           ; [assoc_dapp]: an extension nothing here
                                ; claims, posted for assoc_run to go and ask
                                ; every volume about (SPEC.md 54.4.3). 0xFF
                                ; is "nothing posted", and a slot is < NAPP.
                                ; BELOW ASSOC_FLUSH, with the slots, so that
                                ; "a document is pending" is one compare
                                ; (SPEC.md 54.7.6.3) - it was 0xFE
ASCF_FULL    equ 1              ; OSAPI_ASSOC_FLUSH's AL (SPEC.md 54.5): read
                                ; every package the old file does not hold
ASCF_HOLD    equ 2              ; ...with ASCF_NOFLUSH: ACQUIRE - load the
                                ; writer and keep it until a release
ASCF_NOFLUSH equ 4              ; ...flush nothing: acquire (with HOLD) or
                                ; RELEASE (without), and nothing else
ASSOC_FLUSH  equ 0xF0           ; [assoc_dapp]: 0xF0 + a volume = flush that
                                ; volume's ASSOC.DAT (SPEC.md 54.7.6). DVOL_MAX
                                ; is 8, so 0xF0..0xF7, and nothing else at or
                                ; above 0xF0 is ever posted but 0xFF
ASSOC_DECLMAX equ 5             ; extensions one header block can declare
                                ; (SPEC.md 54.6) - the block is 16 bytes: a
                                ; count and five 3-byte extensions

; The document page: the 16x16 body every document icon is built on, and the
; second icon in this kernel that is not harvested off a disk (dsk_folder_ico
; is the other). A dog-eared page with its top-right corner cut, whose white
; interior holds an 8x8 inset at x=4..11, y=5..12 - one pixel clear of the
; border on every side. 16 mask words (the white underlay, so the page reads
; on the desktop dither) then 16 data words, bit 15 = leftmost.
;
; GENERATED, not stored (SPEC.md 54.3): 24 of the 32 words are one of two
; constants, so the image carries the SEVEN irregular ones and assoc_compose
; lays the frame down as two runs off this seed and two runs of a constant.
; 14 bytes of .text against 64, for 25 of .cold.
;
;   mask   3FE0 3FF0 3FF8         then 13 x ASSOC_PGMASK
;   data   3FE0 2030 2028 203C    then 11 x ASSOC_PGBODY   then ASSOC_PGMASK
assoc_pg_seed:
    dw 0x3FE0, 0x3FF0, 0x3FF8           ; the cut corner, in the mask...
    dw 0x3FE0, 0x2030, 0x2028, 0x203C   ; ...and the dog-ear, in the body

ASSOC_PGMASK equ 0x3FFC         ; a full-width row: both side edges, ink
ASSOC_PGBODY equ 0x2004         ; ...and the same row with a white interior

ASSOC_INSET  equ 32 + 2*5       ; the first inset row's word in the body:
                                ; past the 16 mask words, then data row 5
ASSOC_INSHL  equ 4              ; ...and x=4 is bit 11, so a glyph byte's
                                ; bit 7 lands there with one shift by 4

; --- the app slots: stems, then glyphs -------------------------------------
assoc_stem:
    db 'PAINT   '
    db 'NOTEPAD '
    db 'TRACKER '
    db 'ARTFUL  '
    db 'DOS     '                ; SPEC.md 96: the handler for .COM, .EXE and
                                 ; .LNK (96.21),
                                 ; and it has to be a BUILT-IN rather than a
                                 ; declaration on the disk - see assoc_ext
    db 'WIN16   '                ; SPEC.md 124.3: a program with NO extension
                                 ; of its own - DOS.O88 hands it an NE .EXE by
                                 ; name through OSAPI_PKG_START's document arm,
                                 ; which finds a program by its stem here. Its
                                 ; documents are on somebody else's disk, DOS's
                                 ; reason exactly. Past ASSOC_NDEF, so it is
                                 ; looked for as a declared program is (root,
                                 ; the volume's cache, APPS, GAMES) and has no
                                 ; baked glyph: it opens nothing by extension.
                                 ; The row was padding, so it costs no byte
    times (ASSOC_NAPP - 6) * 8 db 0

; The four defaults' glyphs are BAKED AT BUILD TIME by tools/os88mini.py out
; of each package's own .o88, so the kernel ships knowing what its own
; applications look like and a document icon costs no disk read on the first
; boot of any machine. Generated and never hand-pasted: pasted bytes go stale
; in silence when an app's icon changes, where the make dependency cannot.
assoc_glyph:
%include "associco.inc"
    times (ASSOC_NAPP - 5) * 8 db 0
%if assoc_glyph - assoc_stem != ASSOC_NAPP * 8
  %error "assoc_locate finds a stem as assoc_glyph_di's answer less a fixed distance: both tables are 8 bytes a slot"
%endif

; --- the extension slots ---------------------------------------------------
assoc_ext:
    db 'BMP', 0                 ; -> PAINT
    db 'GIF', 0                 ; -> PAINT
    db 'TXT', 1                 ; -> NOTEPAD
    db 'MOD', 2                 ; -> TRACKER
    db 'MD ', 3                 ; -> ARTFUL
    db 'COM', 4                 ; -> DOS (SPEC.md 96)
    db 'EXE', 4                 ; -> DOS
    db 'LNK', 4                 ; -> DOS: a SHORTCUT (SPEC.md 96.21), and
                                ; built in for the same reason as the two
                                ; above and more so - a shortcut's whole point
                                ; is that it sits where the USER put it
    times (ASSOC_NEXT - 8) * 4 db 0

; WHY .COM AND .EXE ARE BUILT IN rather than declared in DOS.O88's own header
; the way TRACKER declares .MOD (SPEC.md 54.6). A declaration is harvested at
; a FULL mount, and the boot mount is a quiet one - disk.inc says `asc_use_x`
; IS DELIBERATELY NOT CALLED there - so a declared association is not known
; until the user has opened a Disk window on the volume the PROGRAM is on.
; That is invisible for every other handler, because a document and its
; program ride the SAME disk: the apps floppy carries BEVERLY.MOD and
; TRACKER.O88 together, so mounting it teaches the machine both at once.
;
; DOS is the first handler whose documents are on somebody ELSE's disk - a
; floppy of .COM files, with DOS.O88 back on the system disk - and that is
; exactly the case the harvest cannot reach. **.LNK JOINED THEM AND HIT THE
; IDENTICAL WALL**, which is worth recording because the second time cost a
; debugging session the first had already paid for: a shortcut declared and
; not built in opened as `Bad package` on the floppy it was saved to, and the
; symptom was indistinguishable from a writer that had emitted rubbish.
; Measured: with DOS declared and
; not built in, a double-click on B:\FOO.COM answers `Bad package`, and the
; SAME double-click works after opening A: once, because that full mount is
; what finally read A:'s ASSOC.DAT.
;
; It costs NO kernel bytes: both tables are `times`-filled to ASSOC_NAPP and
; ASSOC_NEXT already, so a row that was padding becomes a row that is used.


; --- per-app side arrays ---------------------------------------------------
; Parallel rather than inside the slot, so the 8-byte strides survive. The
; hint is a place to LOOK and never an answer: a cluster means nothing on a
; disk that has been swapped, so the open path re-checks the name on arrival.
assoc_clus:  times ASSOC_NAPP dw 0     ; the directory it was last SEEN in
%ifdef OS88_FAT32
assoc_cluh:  times ASSOC_NAPP dw 0     ; ...its high word (19.12.3)
%endif
assoc_drv:   times ASSOC_NAPP db 0xFF  ; ...on which volume (0xFF = never seen)
; ...and the one part of a default that cannot be a cluster, because no
; cluster is knowable at build time: its FOLDER. It was a sixteen-byte table,
; assoc_dfold, that nothing ever wrote - 1 (APPS) for the five built-ins and 0
; for every declared slot - so assoc_tryvol asks the slot number instead
; (kernel size pass 13). The built-ins are slots 0..ASSOC_NDEF-1, which the
; stem table above lays down in that order.
ASSOC_NDEF   equ 5              ; the built-in defaults, every one in APPS

section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own, so it costs KERN_CODE_MAX
                                ; nothing. DS is still KERNEL_SEG, so every data
                                ; reference below is unchanged - but the DATA is
                                ; not, and stays in .text at every toggle here.
                                ; Nothing in this module runs faster than a
                                ; double-click, and its heaviest callees
                                ; (loader.inc, files.inc, diskw.inc) are cold
                                ; too, so those calls are NEAR from here

; -----------------------------------------------------------------------------
; assoc_stage - CX bytes of ES:SI into the kernel at DI (SPEC.md 20.2's
;               staging idiom, written once)
; in:  ES:SI -> the source, DI -> the kernel destination, CX = the count
; out: SI and DI past the copy, CX = 0, AL = the last byte copied
;
; CX MUST NOT BE 0 ON ENTRY - the body ends in `loop`, so a zero count copies
; 65,536 bytes. Every caller passes a literal: 3 for an extension, 8 for a
; stem, and 16 for the whole of OSAPI_PKG_START's document locator (SPEC.md
; 21.5.3.3), which the three cells it lands in are laid out to be.
;
; IT DOES NOT FOLD CASE and must not: that 16-byte caller's last three bytes
; are a directory cluster WORD and a volume BYTE, and a cluster of 0x6C6C
; would quietly become 0x4C4C. Everything else reaching here is already
; uppercase, being FAT-derived or a declared block.
; -----------------------------------------------------------------------------
; assoc_stage8: the same, with the `mov cx, 8` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
assoc_stage8:
    mov cx, 8
assoc_stage:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    loop assoc_stage
    ret

; -----------------------------------------------------------------------------
; asc_inkck - is this run of words ENTIRELY ZERO? (module internal)
; in:  ES:SI -> the words, CX = how many (never 0 - the body ends in `loop`)
; out: ZF = 1 = every word was zero; SI preserved
; clobbers: AX, CX (CX = 0), flags
;
; SPEC.md 54.2's UNRESOLVED SENTINEL and SPEC.md 54.7.3's ICONLESS one are the
; same question asked of different lengths - four words of a glyph, sixteen of
; an icon's data plane - and it was written out three times: in
; assoc_glyph_take, in asc_body_glyph and again in the absorb, where the third
; copy reads the same sixteen words as the second. `pop` writes no flag, so
; the answer survives the unwind.
; -----------------------------------------------------------------------------
asc_inkck:
    push si                     ; SI alone (kernel size pass 18, -3): all three
    xor ax, ax                  ; callers reload or never read AX and CX - the
.w:                             ; glyph take and the row take load their next
    or ax, [es:si]              ; CX themselves, assoc_reduce opens on the
    inc si                      ; ladder - and SI is what each reads next
    inc si
    loop .w
    or ax, ax
    pop si
    ret

; -----------------------------------------------------------------------------
; assoc_glyph_di - where an app slot's 8x8 glyph lives (SPEC.md 54.3)
; in:  BL = the app slot (BH is zeroed here, so BL alone is enough)
; out: DI -> its eight glyph bytes, and CF = 0: a slot is < ASSOC_NAPP, so
;      the product leaves AH 0 (MUL's CF) and the add lands inside the table
;      (asserted below) - assoc_app_new's ret reads it (kernel size pass 21).
;      AX, BX and CX preserved; ZF and the rest are not
; -----------------------------------------------------------------------------
assoc_glyph_di:
    push ax
    mov al, 8                   ; slot * 8 by the BYTE multiply, which reads
    mul bl                      ; BL alone and writes AX alone - no BH to zero
    add ax, assoc_glyph         ; and no shift count to bank (kernel size
    xchg di, ax                 ; pass 10, -5)
    pop ax
    ret
%if ASSOC_NAPP * 8 > 255
  %error "assoc_glyph_di answers CF = 0 out of a byte product: slot * 8 must fit AL"
%endif

; -----------------------------------------------------------------------------
; assoc_hint_here - this app slot was just SEEN here (SPEC.md 54.4.2 rung 1)
; in:  BL = the app slot, BH = 0
; out: CF = 0 - the `shl` of a slot below 8000h, which assoc_locate's .known
;      answers with (kernel size pass 21). BX preserved; AX clobbered, which
;      every caller already spent
;
; The hint is [disk_drive] and [dsk_cwd] - the volume and directory that are
; CURRENT at the moment of the call - so it is only ever correct where the
; program was actually found or read.
; -----------------------------------------------------------------------------
assoc_hint_here:
    push bx
    mov al, [disk_drive]
    mov [assoc_drv+bx], al
    shl bx, 1
    mov ax, [dsk_cwd]
    mov [assoc_clus+bx], ax
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]         ; ...whole (SPEC.md 19.12.3)
    mov [assoc_cluh+bx], ax
%endif
    pop bx
    ret

; -----------------------------------------------------------------------------
; assoc_ext_of - the extension of a staged display name (SPEC.md 54.2)
; in:  SI -> a NUL-padded 16-byte display name (the SPEC.md 19.1 staged shape)
; out: CF=0 and DI -> 3 space-padded extension bytes in assoc_extb;
;      CF=1 = the name carries no extension
; clobbers: DI (the output), CF
;
; Uppercase-exact throughout, matching SPEC.md 19.1's own "O88" rule and for
; the same reason: foreign OSes uppercase short names on write, and a name
; that reaches here has already been sanitized to 0x21..0x7E.
; -----------------------------------------------------------------------------
assoc_ext_of:
    push ax
    push cx
    push dx
    push si
    xor dx, dx                  ; DX = the byte after the LAST dot, 0 = none
    mov cx, 16                  ; seen
    cld
.scan:
    lodsb                       ; ...which is SI itself, lodsb having already
    or al, al                   ; stepped past the dot - so no `inc`
    jz .dot
    cmp al, '.'
    jne .next
    mov dx, si
.next:
    loop .scan
.dot:
    or dx, dx
    jz .none
    mov si, dx
    mov di, assoc_extb          ; a short extension pads itself, so a two-
    mov cx, 3                   ; letter 'MD' matches a declared 'MD '. The
    call assoc_padcpy           ; copy may stop at a dot too, and there is
                                ; none: this is past the LAST one
    CLC_OR_STC .none            ; CF = 0 staged, or (.none) CF = 1
    pop si
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; assoc_stem_of - the 8.3 STEM of a staged display name (SPEC.md 54.2)
; in:  SI -> the NUL-padded display name
; out: DI -> 8 space-padded bytes in assoc_stemb (always succeeds)
; clobbers: DI (the output), flags
; -----------------------------------------------------------------------------
assoc_stem_of:
    push ax
    push cx
    mov di, assoc_stemb
    mov cx, 8
    call assoc_padcpy
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; assoc_padcpy - up to CX bytes of a display name at SI into DI, stopping at a
;                NUL or a dot, the rest of the CX padded with spaces
; in:  SI -> the source, DI -> the field, CX = its width (never 0)
; out: the field written; SI AND DI PRESERVED
; clobbers: AL, CX, flags
;
; The body assoc_stem_of and assoc_ext_of share (kernel size pass 5): a stem
; stops at the dot and an extension, taken from past the LAST dot, never meets
; one - so one copier answers both, and the extension's own pre-pad and copy
; loop went with it.
; -----------------------------------------------------------------------------
assoc_padcpy:
    push si
    push di
.copy:                          ; the copy first, then the PAD over what is
    lodsb                       ; left of the SAME counter - one walk, not two
    or al, al                   ; (lodsb, kernel size pass 18, -2: the SI it
    jz .pad                     ; steps past a stopping byte is the banked
    cmp al, '.'                 ; one's to restore)
    je .pad
    mov [di], al
    inc di
    loop .copy
    jmp short .done             ; exactly full: `loop` falls through at CX = 0
.pad:                           ; and entering .pad there would pad 65,536
    mov byte [di], ' '          ; bytes
    inc di
    loop .pad
.done:
    pop di
    pop si
    ret

; -----------------------------------------------------------------------------
; assoc_find - the app an extension names (SPEC.md 54.2)
; in:  SI -> 3 extension bytes
; out: CF=0 and AL = app slot index, BX -> the matched row; CF=1 = no
;      association, and BX IS UNDEFINED (the corrupt-index refusal at .hit
;      aborts the scan with BX on a row that matched the extension)
; clobbers: AX and BX (both outputs), CF
;
; BX is an output because assoc_ext_row used to be a second walk of this same
; table, run immediately after a successful call to re-find the row this one
; had already found. Every caller that wants the row takes it from here; the
; two published entries (assoc_docicon, assoc_post) bank BX themselves so
; their "everything else preserved" contracts still hold.
; -----------------------------------------------------------------------------
assoc_find:
    push cx
    push dx
    mov bx, assoc_ext
    mov cx, (ASSOC_NEXT << 8) | 3
    mov dx, 4
    call assoc_scan             ; the key off SI, the row in BX
    jc .out
    mov al, [bx+3]
    and al, ASSOC_IX
    cmp al, ASSOC_NAPP          ; a corrupt index names no app: CF=1 is below,
    cmc                         ; so the complement is the refusal
.out:
    pop dx
    pop cx
    ret

; -----------------------------------------------------------------------------
; assoc_scan - the first IN-USE row of a table whose first CL bytes are SI's
; in:  SI -> the key, BX -> the table, CL = the key length, CH = the rows,
;      DX = the row stride
; out: CF=0 with BX -> the row and AL = its index; CF=1 = none (BX past the
;      table)
; clobbers: AX, BX (the outputs), flags. CX comes back as it came WITHOUT a
;           bank: the one write to it, `xor ch, ch`, is inside the row's own
;           push/pop (kernel hot-paths pass 1, size: -2)
;
; assoc_find's walk of the extension rows and assoc_app_of's of the stems were
; the same loop at two widths and two strides (kernel size pass 5). "In use"
; is the first byte non-zero - SPEC.md 54's NO FLAGS BYTE rule - and a free
; row never matches, whatever the key.
; -----------------------------------------------------------------------------
assoc_scan:
    push di
    push es                     ; ES = DS ONCE, not once a row (kernel
    push ds                     ; hot-paths pass 1): the key and the row are
    pop es                      ; both the kernel's, and nothing in the walk
    cld                         ; touches ES - the same bytes, out of the loop
    xor ax, ax                  ; AL = the row index
.row:
    cmp byte [bx], 0
    je .next                    ; a free slot never matches
    push cx
    push si
    mov di, bx
    xor ch, ch
    repe cmpsb                  ; CL >= 1 bytes, so ZF = 1 and CF = 0 exactly
    pop si                      ; when all CL matched (kernel size pass 10,
    pop cx                      ; -5); `pop` writes no flag
    je .out
.next:
    add bx, dx
    inc ax
    cmp al, ch
    jb .row
    stc
.out:
    pop es
    pop di
    ret

; -----------------------------------------------------------------------------
; assoc_slot_of - the app slot that claims a staged display name's EXTENSION
; in:  SI -> a NUL-padded 16-byte display name (the SPEC.md 19.1 staged shape)
; out: CF=0 and AL = app slot index, BX -> the matched row; CF=1 = the name
;      carries no extension, or nothing claims it
; clobbers: AX and BX (both outputs), DI, CF.  SI IS PRESERVED
;
; assoc_ext_of and then assoc_find, which is one question - *what opens this?*
; - and was written out THREE times: assoc_docicon_x, assoc_post_x and
; ld_pkg_byname's .byext arm, the last two banking SI round it by hand. The
; extension buffer is the only thing that stands between the two calls, so
; naming the pair costs nothing and the shuffle comes out of every caller.
;
; `pop` writes no flag, so the CF assoc_find answered rides through it.
; -----------------------------------------------------------------------------
assoc_slot_of:
    call assoc_ext_of           ; DI -> assoc_extb
    jc .no
    push si
    mov si, di
    call assoc_find             ; AL = the app slot, BX the row
    pop si
.no:
    ret

; -----------------------------------------------------------------------------
; assoc_app_of - the app slot a stem names
; in:  SI -> 8 stem bytes
; out: CF=0 and AL = slot index; CF=1 = this stem is in no slot
; clobbers: AX (output), CF
; -----------------------------------------------------------------------------
; assoc_app_di: the same, with the `mov si, di` its callers
; spelt at the call (kernel size pass 14: it falls into the body)
assoc_app_di:
    mov si, di
assoc_app_of:
    push bx
    push cx
    push dx
    mov bx, assoc_stem
    mov cx, (ASSOC_NAPP << 8) | 8
    mov dx, 8
    call assoc_scan
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; assoc_reduce - a 16x16 icon's DATA plane -> the 8x8 glyph (SPEC.md 54.3)
; in:  ES:SI -> 16 data words (bit 15 = leftmost), DI -> 8 bytes in the
;      kernel segment
; out: nothing (all registers preserved)
;
; MAJORITY of each 2x2 block: it lights if two or more of its four source
; pixels are ink. OR-of-4 turns a typical 40%-ink icon into a near-solid blob
; and point-sampling drops every one-pixel stroke; majority is the one that
; keeps a silhouette at 8x8 on a 1bpp adapter. Byte-identical to reduce8() in
; tools/os88mini.py, which bakes the shipped glyphs - the two MUST agree, or a
; default and a harvested icon for the same program would not match.
;
; ES rather than DS because the source is usually LOW_SEG (the harvest's
; sector buffer), which SPEC.md 2.1 forbids reaching through DS.
; -----------------------------------------------------------------------------
assoc_reduce:
    call kentc_di               ; KENT: push ax..di





    mov ch, 8                   ; output rows left
.row:
    mov ax, [es:si]             ; the two source rows this one reduces
    mov dx, [es:si+2]
    mov cl, 8                   ; output columns left; BL, the output byte,
.col:                           ; is built MSB first by the rcl below and all
    mov bh, -2                  ; eight bits are ours by the end, so it starts
    shl ax, 1                   ; as anything. BH = how many of the four are
    adc bh, 0                   ; ink, LESS TWO...
    shl ax, 1
    adc bh, 0
    shl dx, 1
    adc bh, 0
    shl dx, 1
    adc bh, 0
    cmp bh, 0x80                ; ...so it is 0..2 (CF = 1, lit) for two or
    rcl bl, 1                   ; more and 0xFE/0xFF (CF = 0) for fewer, and
    dec cl                      ; the carry IS the bit (kernel size pass 10,
    jnz .col                    ; -7)
    mov [di], bl
    inc di
    add si, 4                   ; two source rows per output row
    dec ch
    jnz .row
    jmp kretc_di

; -----------------------------------------------------------------------------
; assoc_glyph_take - a SHIPPED glyph into a slot, unless it is blank
;                    (SPEC.md 54.3.2)
; in:  ES:SI -> eight glyph bytes, DI -> the slot's eight in the kernel
; out: ZF=0 = copied; ZF=1 = they were all zero and nothing was written (all
;      registers preserved). ZF and not CF (kernel size pass 21, -2: the `stc` and the `clc`):
;      asc_inkck's ZF is the blank answer as it stands, and the copy ends in
;      assoc_stage's `inc di`, which cannot reach 0 - DI is past a glyph in
;      .text
;
; All-zero is the UNRESOLVED sentinel (54.2) on both sides: in an image the
; tool refuses it, and in a cache row it is how a package that ships no glyph
; says so - so the caller reduces the icon instead. Two loops rather than one
; copy-and-OR, because a zero copied over a glyph another volume already
; resolved would un-resolve it (54.7.3's rule).
; -----------------------------------------------------------------------------
assoc_glyph_take:
    call kentc_di
    mov cx, 4                   ; NEITHER LOOP IS THIS ROUTINE'S OWN: the
    call asc_inkck              ; blank test is asc_inkck above and the copy
    jz .out                     ; is SPEC.md 20.2's staging idiom, which is
    call assoc_stage8           ; ES:SI -> DS:DI and exactly what a glyph in a
                                ; cache row, a store row or an image needs.
                                ; Both advance SI and this routine banks it
.out:                           ; anyway. (`pop`s keep the ZF either way.)
    jmp kretc_di

; -----------------------------------------------------------------------------
; assoc_img_glyph - a slot's glyph out of a package IMAGE (SPEC.md 54.3.2)
; in:  ES:SI -> the image's header (a first sector in LOW_SEG, or a package's
;      own segment at 0), DI -> the slot's eight glyph bytes
; out: nothing (all registers preserved)
;
; The block the package SHIPS when its flags say so, else the icon's data
; plane REDUCED (54.3). Both image-shaped writers - the harvest and a runtime
; claim - come through here, so they cannot disagree. The tool requires the
; icon and the association block in front of the glyph, which is what fixes
; it at LD_H_GLYPH; a foreign file that sets the bit without them wears eight
; bytes of its own code, which is a wrong picture and nothing worse.
; -----------------------------------------------------------------------------
assoc_img_glyph:
    push si
    test byte [es:si+LD_H_FLAGS], LD_HF_GLYPH
    jz .reduce
    add si, LD_H_GLYPH
    call assoc_glyph_take
    jnz .out                    ; ZF = 0: copied
    pop si                      ; blank after all: as if it shipped none - the
    push si                     ; header off our own frame (kernel size pass
.reduce:                        ; 21, -1 against a `sub si, imm8`)
    add si, LD_HDR_SIZE + 32    ; the DATA plane of the embedded icon
    call assoc_reduce
.out:
    pop si
    ret

; assoc_compose - a document icon for one app slot (SPEC.md 54.3) - is written
; in disk.inc's dsk_docpass, its one caller, since kernel size pass 21 (-10:
; its call, frame and the DI it banked).
;
; assoc_docicon - a document icon for one directory entry (SPEC.md 54.3) - is
; written in disk.inc's dsk_docpass, its one caller, since kernel size pass 14;
; dsk_ico's tenancy rule, which it was the home of, went with it.

section .text                   ; DATA, so back to the kernel segment
                                ; (SPEC.md 2.6 rule 1)
assoc_docslot: db 0xFF          ; the slot assoc_docicon last composed from
section .cold

; -----------------------------------------------------------------------------
; assoc_note_app - record where a program is, what it looks like, and what it
;                  DECLARES
; in:  SI -> its staged 32-byte entry; ES = LOW_SEG with dsk_secbuf holding
;      its first sector, header validated as a v3 .o88 WITH an icon
; out: nothing (all registers preserved)
;
; Called from the harvest for every package it reads, so browsing the folder
; a program lives in teaches the OS its location and its glyph at no extra
; I/O - the read already happened.
;
; THE DECLARATION (SPEC.md 54.6) is the block after the header, and after the
; icon when there is one: a count byte and up to five 3-byte extensions. The
; harvest ALREADY READ this sector - so a folder holding a program and its
; documents teaches the OS the extension, the glyph and the location in one
; existing read. The program still has to be SEEN; it no longer has to be
; run. A declaration may NOT take an extension a runtime registration claimed
; (ASSOC_STICKY) - assoc_point's rule: it arrives on every mount of the folder,
; so without that guard it would silently undo the user's own choice every
; time they browsed. It was assoc_declare, a routine of its own with its own
; frame and this one caller, until kernel size pass 5.
; -----------------------------------------------------------------------------
assoc_note_app_x:
    call kentc_di               ; KENT: push ax..di
    mov dh, [assoc_hflags]      ; DH = the header's flags, banked once: every
                                ; callee below preserves DX
    call assoc_stem_of          ; DI -> assoc_stemb. The entry in SI is not
    call assoc_app_di           ; wanted again, and the ladder restores it
    jnc .haveslot
    test dh, 2                  ; no slot yet - but a package that DECLARES
    jz .out                     ; extensions is asking for one (SPEC.md 54.6)
    call assoc_app_new          ; (assoc_stemb still holds its stem)
    jc .out                     ; the table is full: nothing to record
.haveslot:
    mov dl, al                  ; DL = the app slot from here down
    test dh, 2
    jz .nodecl
    mov si, dsk_secbuf + 32     ; the block: after the header, and after the
    test dh, 1                  ; icon when there is one
    jz .based
    add si, 64
.based:
    mov cl, [es:si]             ; the count
    cmp cl, ASSOC_DECLMAX
    ja .nodecl                  ; a corrupt count declares nothing
    xor ch, ch
    jcxz .nodecl
    inc si
.one:
    push cx
    call assoc_ext_take         ; ...and the table being full drops the rest
    pop cx
    loop .one
.nodecl:
    mov bl, dl
    xor bh, bh
    call assoc_hint_here        ; where it was seen...
    test dh, 1                  ; ...and what it looks like, IF it ships an
    jz .out                     ; icon at all - an iconless package leaves
    call assoc_glyph_di         ; the glyph unresolved and its documents draw
    mov si, dsk_secbuf          ; the bare page, which is honest. SI = the
                                ; image's header, in the sector buffer
    call assoc_img_glyph        ; shipped or reduced (SPEC.md 54.3.2); ES =
                                ; LOW_SEG, per SPEC.md 2.1
.out:
    jmp kretc_di

; -----------------------------------------------------------------------------
; assoc_ext_take - one extension off a disk, pointed at an app slot
; in:  ES:SI -> 3 extension bytes, DL = the app slot
; out: SI past the three bytes
; clobbers: AX, BX, CX, DI, flags - DX preserved
;
; A header declaration (assoc_note_app) and a cached row (asc_merge_ext) were
; the same six steps written twice: stage the three bytes (everything below
; reads through DS), refuse a blank one - it names nothing - and point it
; under assoc_point's rule, which a runtime claim outranks.
; -----------------------------------------------------------------------------
assoc_ext_take:
    mov di, assoc_extb
    mov cx, 3
    call assoc_stage            ; ...and SI is left past the extension
    push si
    mov si, assoc_extb
    cmp byte [si], ' '          ; a blank extension names nothing
    jbe .no
.point:                         ; ASSOC_POINT, inlined (size pass 9 - this was
                                ; its one caller; its header below says why
                                ; each arm is what it is)
    call assoc_find             ; already claimed?  BX = that row
    jc .fresh
    mov al, [bx+3]              ; a STICKY row, or one already this program's
    xor al, dl                  ; (nothing any window drew is wrong), is left
    jle .no                     ; alone: DL is a slot, < 80h, so the XOR is 0
    jmp short .set              ; for the same program and has bit 7 for a
                                ; sticky one - and `xor` clears OF, so `jle`
                                ; is exactly those two (kernel size pass 21,
                                ; -4: a `test`, a `cmp` and a jump)
.fresh:
    call assoc_ext_new
    jc .no
.set:
    mov [bx+3], dl              ; ...pointed here, sticky bit CLEAR
    mov ax, [dsk_dseg]          ; ...and every Disk window re-resolves its
    call fmv_icostale_but       ; document icons on its next focus BUT the
.no:                            ; one this mount is filling, whose pass 4b
    pop si                      ; is still to run (it clobbers SI, and the pop
    ret                         ; is what puts it back)

section .bss
assoc_hflags: resb 1            ; the header flags of the package the harvest
                                ; is looking at, banked because dsk_get_dir
                                ; re-stages the directory entry over dsk_ent
assoc_extb:  resb 3             ; one staged extension (assoc_ext_of)
assoc_stemb: resb 8             ; one staged stem (assoc_stem_of)
%if assoc_stemb - assoc_extb != 3
  %error "osapi_assoc_set stages its extension and its stem as ONE 11-byte copy into assoc_extb"
%endif
section .text

; The pending document open. In .text with a real initialiser, not .bss: -f
; bin zeroes nothing and ui.inc reads this on the machine's very first idle
; pass, before anything has written it (the fdlg_win precedent).
assoc_dapp:  db 0xFF            ; the app slot to open it with, 0xFF = none
assoc_argp:  db 0               ; 1 = a document is waiting to be claimed by
                                ; the next OSAPI_ARG_FILE (SPEC.md 54.5)

section .cold                   ; ...and back to cold code

; =============================================================================
; The open path (SPEC.md 54.4) - double-clicking a document
; =============================================================================

; -----------------------------------------------------------------------------
; assoc_post - a document double-click, from under the gfx lock
; in:  SI -> the staged type-0 entry, DI = the poster's state block
; out: CF=0 = posted (ui.inc will run it once the lock drops); CF=1 = this
;      name has no extension at all, so the caller does what it always did
; clobbers: CF (everything else preserved)
;
; **AN EXTENSION NOTHING CLAIMS IS POSTED TOO**, as ASSOC_FIND (SPEC.md
; 54.4.3): the question it needs answered is a disk question and this runs
; under the gfx lock, so assoc_run asks it - every live volume's ASSOC.DAT, in
; the order the program search already asks them. Only a name with no
; extension, which nothing can ever claim, still goes the package route.
;
; The document's LOCATION is deliberately not banked here. [dsk_cwd] is one
; global shared by every Disk window, and the window that posted this may not
; be the one currently mounted - so assoc_run reads the poster's own
; FS_DRV/FS_CWD instead (SPEC.md 54.9.1). That used to be a fmv_sync, a FULL
; mount, and all it was ever wanted for was those two words.
; -----------------------------------------------------------------------------
assoc_post_x:
    call kentc_di               ; KENT: push ax..di - the shared ladder, which
                                ; replaced five pushes and two epilogues that
                                ; popped the entry back three times
    mov dx, di                  ; the poster: DX is the one register neither
                                ; lookup nor fm_ncpy touches
    call assoc_slot_of          ; AL = the app slot (SI preserved: the entry
    jnc .known                  ; is wanted again for the name copy below)
    call assoc_ext_of           ; ...or nothing here claims it: an extension
    jc .out                     ; is worth a search (54.4.3), no extension
    mov al, ASSOC_FIND          ; is not
.known:
    mov [assoc_dapp], al
    inc byte [ui_post]          ; ...and SAY SO once (SPEC.md 13.13)
    mov [assoc_pwin], dx        ; ONLY on this arm: a nameless entry must not
                                ; repoint a post still waiting for assoc_run
    mov di, assoc_doc           ; stage the document's own name - files.inc's
    mov cx, 12                  ; bounded, always-terminated copy (SPEC.md 4),
    call fm_ncpy                ; into a 13-byte buffer with CX = 12
    clc
.out:
    jmp kretc_di                ; (pops touch no flag: CF is the answer)

; -----------------------------------------------------------------------------
; assoc_fname - build '<STEM>.O88' for the app slot in AL (SPEC.md 54.2)
; in:  AL = app slot
; out: assoc_fnb holds the NUL name
; clobbers: AH, BX, CX, SI, DI, flags - AL IS PRESERVED, the one register its
;      one caller (assoc_locate, which banks the rest) reads straight after
;
; The stem is space-padded to 8, so the copy stops at the first space rather
; than counting - a stem cannot contain one. It was three routines -
; assoc_fname, assoc_fnat and assoc_stemcpy, each banking what the next
; already banked - for a name that had two builders: this and the 'Needs'
; toast, which since kernel size pass 5 is printed straight out of assoc_fnb
; (assoc_pnbuf is the six bytes in front of it).
;
; INLINED at the head of assoc_locate, its one caller, since size pass 9 -
; which already derives BX = the slot, so the stem pointer is built in SI and
; BX survives the copy instead of being re-derived after it.
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; assoc_go - stand at (DL, AX) to look a name up (SPEC.md 54.4.2.1)
; in:  DL = volume, AX = directory cluster (0 = the root)
; out: CF=0 = standing there; CF=1 = not reachable
; clobbers: AX, CF
;
; **dsk_goto AND NOT dsk_chdir_q**, which is the whole of the first half. A
; locate walks FOLDERS of one volume - the document's, then that volume's root,
; then its APPS - and dsk_chdir_q answers every one of those moves with a
; remount, which on a floppy is the boot sector read again: one int 13h, ~400
; ms on the target machine, to learn that the disk the motor is still turning
; is still the disk. dsk_goto is the package path's quiet stand (SPEC.md
; 18.9.1.1): inside a mounted volume whose medium cannot have changed it is a
; WORD, and anything else is the same dsk_chdir_q as before.
;
; **AND A VOLUME WHOSE MOUNT FAILED IS NOT ASKED AGAIN IN THIS LOCATE**, which
; is the second. An empty floppy drive is a live volume row - dsk_vol_row_x
; cannot skip it - and its failure is the BIOS's retries, seconds on a 4.77MHz
; machine. assoc_tryvol asks each volume twice (its root, then APPS through
; the root again) and rung 1's hint can name a drive the sweep then visits, so
; one empty drive cost its retries two and three times over. [assoc_dead] is
; one bit a volume, cleared by assoc_locate; FERR_NODISK is dsk_goto's answer
; for a failed MOUNT only, so a hint's out-of-range cluster (FERR_IO) does not
; condemn the volume it names. DVOL_MAX is 8 on kern_big, which is exactly a
; byte; disk.inc asserts it, being where DVOL_MAX is defined.
; -----------------------------------------------------------------------------
assoc_go:
    push bx
    push cx
    mov cl, dl
    mov ch, 1
    shl ch, cl                  ; CH = this volume's bit
    test [assoc_dead], ch
    jnz .stc
    mov bx, ax
    mov al, dl                  ; dsk_goto takes AL = volume, BX = cluster
    call dsk_goto
    jnc .out
    cmp ax, FERR_NODISK
    jne .stc
    or [assoc_dead], ch
.stc:
    stc
.out:
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; assoc_try - is the program in THIS directory? (one rung of SPEC.md 54.4)
; in:  DL = volume, AX = directory cluster (0 = the root)
; out: CF=0 = yes, with that volume+directory CURRENT; CF=1 = not here (and
;      the mount may have failed, which is the same answer to the caller)
; clobbers: CF only - AX IS NOT AN OUTPUT and is restored across both exits.
;      It used to be documented as the directory index; assoc_locate's own
;      header forty lines below already said so, and two headers disagreeing
;      about one routine is worse than either being wrong alone
;
; The name is re-checked on arrival every single time, which is what makes a
; cluster HINT safe: a cluster means nothing on a disk that has been swapped,
; so the hint is only ever a place to look.
; -----------------------------------------------------------------------------
; assoc_try_ix: the same, with the `shl bx, 1 / mov ax, [assoc_clus+bx]` its
; callers spelt at the call (kernel size pass 14: it falls into the body)
assoc_try_ix:
    shl bx, 1
%ifdef OS88_FAT32
    mov ax, [assoc_cluh+bx]     ; AX:[dsk_ch], the high word through AX
    mov [dsk_ch], ax
%endif
    mov ax, [assoc_clus+bx]
assoc_try:
    call kentc_di               ; KENT: push ax..di
    call assoc_go               ; QUIET (SPEC.md 18.9): the question here is
    jc .out                     ; whether a FILE is in this directory, and
                                ; dskw_stat walks the directory sectors to
                                ; answer it. A listing would be a scan, a sort
                                ; and one icon-harvest read per file, bought
                                ; entirely for an INDEX nobody needs now that
                                ; the loader takes a name (SPEC.md 21.4)
    mov si, assoc_fnb
    call dskw_stat_x              ; ...and since 18.4.3 it costs no re-read
.out:                           ; ...whose CF IS this routine's answer: both
    jmp kretc_di

; -----------------------------------------------------------------------------
; assoc_tryfold - the same, one folder down from a volume's root
; in:  DL = volume, BL = 1 = APPS, 2 = GAMES - never 0: assoc_tryvol, its
;      one caller, sends a folderless program to BOTH and never to neither,
;      so the `or bl, bl / jz` that stood here was unreachable (size pass 5)
; out: as assoc_try
; clobbers: AX, BX, SI, CF - SI is assoc_sweep's proc's to spend (its one
;      caller is assoc_tryvol, whose one caller is the sweep: kernel size pass
;      21, -2); CX and DX are the sweep's and kept
; -----------------------------------------------------------------------------
assoc_tryfold:
    push cx
    push dx
    mov si, assoc_s_apps
    dec bl                      ; (BL is spent: dskw_stat answers in BX)
    jz .named
    add si, assoc_s_games - assoc_s_apps
.named:
    push si
    xor ax, ax                  ; the volume's root first
%ifdef OS88_FAT32
    mov [dsk_ch], ax
%endif
    call assoc_go               ; quiet, for assoc_try's reason
    pop si
    jc .no
    call dskw_stat_x              ; AL = attribute, BX = the FOLDER's own first
    jc .no                      ; cluster - no listing, no index and no staged
                                ; entry, where this used to want all three
    test al, 0x10               ; ...and it must actually be a folder
    jz .no
    mov ax, bx
    pop dx                      ; the volume, which dskw_stat clobbered (it
    push dx                     ; answers DX:CX = size) - peeked back off our
                                ; own frame rather than kept in a spare
                                ; register, because there is not one
    call assoc_try              ; ...and its CF is this routine's answer too
    SKIPDL1                     ; over the stc, DL being popped (pass 16)
.no:
    stc
.out:
    pop dx
    pop cx
    ret

; -----------------------------------------------------------------------------
; assoc_tryvol - one whole volume: its root, what ITS OWN ASSOC.DAT says, then
;                the folder a default names (rungs 3 to 5 of SPEC.md 54.4.2)
; in:  DL = volume, DI = the app slot
; out: as assoc_try
; clobbers: AX, BX, SI, CF - assoc_sweep's proc contract, its one way in
;      (CX, DX and BP kept: nothing here writes DX, and assoc_tryfold keeps
;      CX). It banked BX and DX, and assoc_tryfold SI, for nobody - kernel
;      size pass 21, -6 with that one
;
; **THE VOLUME'S OWN ASSOC.DAT IS ASKED HERE, not only after a find** (SPEC.md
; 54.4.2.3). The hint rung 1 reads is ONE location, seeded by whichever
; ASSOC.DAT was read last - an installed machine's C:, say, naming a
; C:\APPS\VIDEO.O88 that has since been deleted - and asc_use_x ran only at
; .found, on a volume the program had already been found on. So the apps
; disk in B:, whose own cache names B:\APPS\VIDEO.O88, was asked for its
; root and nothing else, and the open toasted `Needs VIDEO.O88` (the owner's
; report). Seeding here repoints the hint at THIS volume if its cache knows
; the program, and the name is re-checked on arrival as every rung's is. It is
; a compare on a volume already loaded, and one short read otherwise.
;
; **AND A PROGRAM WITH NO BUILT-IN FOLDER IS LOOKED FOR IN APPS AND GAMES**,
; for a disk with no cache at all. Only the five built-ins (ASSOC_NDEF) have
; a folder of their own, APPS; every DECLARED program (54.6) had none, which
; used to mean nothing to try and left a declared program one folder down
; unfindable anywhere but through a hint.
; -----------------------------------------------------------------------------
assoc_tryvol:
    xor ax, ax
%ifdef OS88_FAT32
    mov [dsk_ch], ax
%endif
    call assoc_try              ; the volume's root - and AX is still 0 after
    jnc .out                    ; it, assoc_try restoring AX on both exits
%ifdef OS88_FAT32
    mov [dsk_ch], ax            ; (but not [dsk_ch]: the stat set it)
%endif
    call assoc_go               ; standing on it - a word, being where the
                                ; root's miss left us - or it would not mount
    jc .fold
    call asc_use_x              ; ITS cache seeds the hints (54.7.1)...
    mov bx, di
    cmp [assoc_drv+bx], dl      ; ...and if it knows this program, the place
    jne .fold                   ; it names
    call assoc_try_ix
    jnc .out
.fold:
    mov bl, 1                   ; ...then APPS, which is a built-in's own
    call assoc_tryfold          ; folder and a declared program's first
    jnc .out
    cmp di, ASSOC_NDEF          ; a built-in looks nowhere else: CF = 1 is
    jb .out                     ; the miss, AX the folder's answer
    mov bl, 2                   ; ...and a declared one tries GAMES too
    jmp short assoc_tryfold     ; (its CF and AX are the answer: a tail call,
.out:                           ; size pass vsp1) - the CF both rungs answer in
    ret

; -----------------------------------------------------------------------------
; assoc_tryext - does THIS volume's ASSOC.DAT claim the document's extension?
; in:  DL = volume; [assoc_doc] = the document's name
; out: CF=0 and AL = the app slot; CF=1 = not here (or it would not mount)
; clobbers: AX, BX, SI, DI, CF - assoc_sweep's contract, CX/DX/BP preserved
;
; assoc_tryvol's own first two moves - stand on the root, asc_use its cache,
; which merges every extension the volume's packages declare (54.7) - and
; then the double-click's own question again. A volume already loaded is a
; compare (the asc_vol stamp), so the document's own volume costs nothing.
; -----------------------------------------------------------------------------
assoc_tryext:
    xor ax, ax
%ifdef OS88_FAT32
    mov [dsk_ch], ax
%endif
    call assoc_go               ; the volume's root
    jc .out
    call asc_use_x
    mov si, assoc_doc
    jmp assoc_slot_of
.out:
    ret

; -----------------------------------------------------------------------------
; assoc_sweep - ask every live volume one question, the document's own first
;               and then cheapest medium first (SPEC.md 54.4.2, 54.4.2.2)
; in:  BP = the question: a near proc taking DL = the volume (and whatever DI
;      the caller set: assoc_tryvol's is the app slot, which the walk keeps),
;      answering CF=0 = stop here, and preserving CX, DX and BP; [assoc_ddrv]
;      = the document's volume
; out: CF=0 = a volume answered, with whatever the proc left in AX/BX/DI;
;      CF=1 = none did
; clobbers: AX, BX, CX, DX, CF (and whatever the proc does)
;
; assoc_locate's own loop, lifted out whole so the unknown-extension search
; (54.4.3) walks the volumes in exactly the order the program search does and
; is not a second copy of it. The order is what a question COSTS, so both
; questions want it for the same reason.
; -----------------------------------------------------------------------------
assoc_sweep:
    mov dl, [assoc_ddrv]
    call bp                     ; its own volume first: already mounted, and
    jnc .out                    ; skipped below so nothing is visited twice
    mov ch, 2                   ; ...then the rest in THREE PASSES (SPEC.md
.pass:                          ; 54.4.2.2), cheapest medium first. CH = 2:
    xor cl, cl                  ; a fixed disk, a driver's volume, a RAM disk
.vol:                           ; - milliseconds a question, and on an
    mov dl, cl                  ; installed machine where every program is.
    cmp dl, 2                   ; CH = 1: the floppies, a second of spin-up
    jae .ord                    ; each on an AT. CH = 0: the CABLE, slowest of
    xor dl, 1                   ; all and quite possibly a floppy at its far
.ord:                           ; end. CL counts; DL is the VOLUME, 0 and 1
    cmp dl, [assoc_ddrv]        ; swapped: B: BEFORE A:, because on the
    je .volnext                 ; machine this runs on A: is the system disk
    call dsk_vol_row_dl         ; and B: the apps disk
                                ; a FREE row is skipped for the TIME, not for
    jc .volnext                 ; correctness: mounting one fails anyway, but
                                ; that failure is the BIOS's retries and on a
                                ; 4.77MHz machine those are seconds
    mov al, 1                   ; AL = the row's pass: 1 until shown otherwise
    mov ah, [bx+DV_KIND]
    test ah, ah                 ; DVK_BIOS, which is 0 (disk.inc, included
    jne .two                    ; after this file, so no %if can pin it here:
                                ; kernel size pass 20, -1 - with .rfno's -3
                                ; below, an EVEN -4: dsk_xfer and its hot
                                ; neighbours sit behind this in .cold,
                                ; t_hotpar)
    test byte [bx+DV_UNIT], 0x80 ; dsk_media_ok's test, for its reason: the
    jz .kind                    ; KIND says the transport, the UNIT the medium
.two:                           ; ONE `inc` for both 2s, and a BIOS fixed disk
    inc ax                      ; is not DVK_FILE, so the test below passes it
                                ; through: a fixed disk or a driver's volume: 2 ...
%ifdef OS88_REDIR
    cmp ah, DVK_FILE
    jne .kind
    mov al, [bx+DV_CLASS]       ; THIS ROW's class (SPEC.md 62.9.19): two
    push es                     ; file classes, and only one of them is memory
    push di                     ; ...and DI, which is NOT this loop's: it is
                                ; assoc_tryvol's INPUT, the app slot, and the
                                ; sweep handed every volume after a redirected
                                ; one the table's offset instead - which
                                ; assoc_locate's .known then wrote the hint
                                ; through, at assoc_drv/assoc_clus plus that
                                ; offset (DEFECT, kernel size pass 21: +2)
    call drv_cls_svc_x          ; CLSCF: a DVK_FILE row's class is a published one - dsk_vol_add derives the kind FROM the class, 5 or 8, and drv_release drops a class's rows with it
    mov al, [es:di+DSV_CAPS]    ; ...read in place (kernel size pass 19), and
    and al, FSCAP_LOCAL         ; the PASS is the bit: 2 for a redirected one
    shl al, 1                   ; whose reads are MEMORY (62.9.2.2), 0 for any
    pop di                      ; other, which is the cable. FSCAP_LOCAL is 1:
    pop es                      ; driver.inc says so
%endif
.kind:
    cmp al, ch
    jne .volnext                ; ...not this pass's
    call bp                     ; DL = the volume; preserves CX, DX and BP
    jnc .out
.volnext:
    inc cl
    cmp cl, DVOL_MAX
    jb .vol
    dec ch                      ; 2, 1, 0, and -1 is every volume asked
    jns .pass
    stc
.out:
    ret

; -----------------------------------------------------------------------------
; assoc_locate - find the program, four rungs (SPEC.md 54.4.2)
; in:  AL = app slot; [assoc_ddrv]/[assoc_dclus] = where the document lives
; out: CF=0 = found, with its volume+directory CURRENT; CF=1 = not found on
;      any volume that would mount
; clobbers: AX, BP (the sweep's question), CF
;
; AX is NOT an output. It used to be documented as the program's directory
; index and never was one - assoc_try restores AX across its own frame, and
; SPEC.md 21.4 removed the last consumer when ld_run_name started resolving
; by name - which is what frees .found to spend it on the hint.
; -----------------------------------------------------------------------------
assoc_locate:
    call kentc_di               ; AX is a clobber, so the ladder may restore it
    cbw                         ; assoc_fname, inlined: assoc_fnb =
    xchg bx, ax                 ; '<STEM>.O88', the stem space-padded to 8 so
                                ; (BX = the slot, < ASSOC_NAPP: nothing reads
                                ; AX again before assoc_try_ix loads it -
                                ; kernel size pass 17, -2)
    call assoc_glyph_di         ; the copy stops at the first space. The stem
    lea si, [di + assoc_stem - assoc_glyph] ; table has the glyph table's
    mov di, assoc_fnb           ; stride, 8 a slot, so the glyph's address is
                                ; the stem's at a fixed distance (kernel size
                                ; pass 10, -3)
    mov cx, 8
.fnl:
    lodsb                       ; (AL, and lodsb: AX is dead here, see above -
    cmp al, ' '                 ; kernel size pass 18, -3)
    je .fno
    mov [di], al
    inc di
    loop .fnl
.fno:
    mov word [di], '.O'
    mov word [di+2], '88'
    mov [di+4], ch              ; the NUL: CX counted down from 8 and stops at
    mov di, bx                  ; 0..8, so CH is 0 either way out of the loop
                                ; (size pass vsp1, -1). DI = the slot, wanted
                                ; after the shifts

    ; --- rung 1: the hint, if this program has ever been seen -------------
    mov dl, [assoc_drv+bx]
    cmp dl, 0xFF
    je .rung2
    call assoc_try_ix
    jnc .found

    ; --- rung 2: the document's own directory -----------------------------
.rung2:
%ifdef OS88_FAT32
    mov ax, [assoc_dcluh]
    mov [dsk_ch], ax
%endif
    mov dl, [assoc_ddrv]
    mov ax, [assoc_dclus]
    call assoc_try
    jnc .found

    ; --- rungs 3 and 4: the root, then the folder a default names, on EVERY
    ; LIVE VOLUME - the document's own first (SPEC.md 54.4.2). This was the
    ; document's volume and then `xor dl, 1`, "A: <-> B:, the only other
    ; floppy there is" - true when it was written and false since SPEC.md 52,
    ; where [disk_drive] is a VOLUME INDEX and a disk driver mounts one per
    ; partition. A document on E: swept volumes 4 and 5 and never looked at
    ; the floppies at all, which is where every shipped program lives.
    mov bp, assoc_tryvol        ; ...asked of every volume by the one sweep
    call assoc_sweep            ; the unknown-extension search shares (54.4.3)
    jc .out
.found:
    call asc_use_x                ; the volume that ANSWERED (SPEC.md 54.7.2):
                                ; seed EVERY association on it, not just the
                                ; one we came for. assoc_try navigates with
                                ; dsk_chdir_q and asc_use hangs off the
                                ; harvest, which a quiet mount skips - so
                                ; nothing else on this path would ever load
                                ; this disk's ASSOC.DAT, and the next document
                                ; of a DIFFERENT type swept all over again.
                                ; ~2 int 13h calls, once per volume: the
                                ; asc_vol stamp makes every later call a
                                ; compare. Safe from a subdirectory (we are
                                ; standing in B:\APPS) because asc_root_find
                                ; walks the ROOT directly rather than through
                                ; dskw_stat, which is what it was written for
    mov bx, di                  ; BX = DI = the slot, so [bx+di] is its word
    mov al, [disk_drive]        ; DID THIS VOLUME'S CACHE KNOW? (SPEC.md
    cmp al, [assoc_drv+bx]      ; 54.7.6.1) The seed above wrote what the file
    jne .learn                  ; says; where the program really is differs
    mov dx, [assoc_clus+bx+di]  ; when the file never had it, or had it
    cmp dx, [dsk_cwd]           ; somewhere else - both worth writing back,
%ifdef OS88_FAT32
    jne .learn
    mov dx, [assoc_cluh+bx+di]
    cmp dx, [dsk_cwd+2]
%endif
    je .known                   ; and a search is quiet mounts, so no harvest
.learn:                         ; ever saw this. (DX is .out's to restore)
    call asc_post               ; AL = the volume, still; BX survives it
.known:
    call assoc_hint_here        ; ...then the AUTHORITATIVE hint for the one
                                ; program we actually located - AFTER the seed
                                ; on purpose, so a stale cached cluster for
                                ; THIS program loses to where it really is.
                                ; Its CF = 0 is the answer: the `shl` of a
.out:                           ; slot, which its header now promises (it was
    jmp kretc_di                ; a `clc` - kernel size pass 21, -1)

; -----------------------------------------------------------------------------
; assoc_run - open the pending document (SPEC.md 54.4)
; in:  [assoc_dapp] != 0xFF; UI task, NO lock held
; out: nothing (all registers preserved)
;
; Structured like loader_run and ui_tm_open together: bank where the document
; lives, go and find the program, load it, and put the volume back where the
; user was. Where it lives comes off the POSTER's state block and not from a
; mount (SPEC.md 54.9.1). The document is handed to the package by PULL - it
; asks with OSAPI_ARG_FILE - so nothing here has to be standing in the
; document's directory when the entry proc runs.
; -----------------------------------------------------------------------------
assoc_run_x:
    call kentc_bp               ; KENT: push ax..bp






    push es

    mov al, 0xFF
    xchg al, [assoc_dapp]       ; consume before running, not after (one
    push ax                     ; xchg - kernel size pass 21, -2)
    cmp al, ASSOC_FLUSH         ; NOT A DOCUMENT AT ALL (SPEC.md 54.7.6.3): a
    jb .doc                     ; harvest or a search learned something this
    and ax, 7                   ; volume's ASSOC.DAT does not hold. DL = the
    xchg ax, dx                 ; volume, AL = 0 incremental (DX is the
    xor ax, ax                  ; KENT frame's to restore). Silent either
    call asc_flush              ; way - nothing the user asked for failed
    jmp .out
.doc:

    mov di, [assoc_pwin]
    inc di                      ; ASSOC_PWBANK: OSAPI_PKG_START's document,
    jz .banked                  ;   whose locator is banked already
    dec di
    jz .curvol
    call fmv_here               ; the poster's OWN folder, read straight off
                                ; its state block. This was a fmv_sync - a
    jmp short .located          ; FULL mount - and all it was ever wanted for
                                ; was these two words, which fmv_sync itself
                                ; takes from exactly here (SPEC.md 54.9.1).
                                ; Nothing downstream needs the globals to be
                                ; this folder: assoc_locate navigates itself,
                                ; assoc_back comes back to what is banked
                                ; here, and every Disk window paints from
                                ; its own cache (SPEC.md 22.1)
.curvol:
%ifdef OS88_FAT32
    mov ax, [dsk_cwd+2]         ; DX:[dsk_ch], as fmv_here answers
    mov [dsk_ch], ax
%endif
    mov dx, [dsk_cwd]           ; no poster and no locator, so the
    mov al, [disk_drive]        ; volume the machine is on IS the home
.located:
    cbw                         ; ...banked once, whichever rung answered,
    mov [assoc_ddrv], ax        ; and AH = 0 into assoc_dead, the byte after
                                ; (a volume is < DVOL_MAX, so `cbw` is the
                                ; zero - one byte, and what keeps dsk_xfer
                                ; behind this on an EVEN shift, t_hotpar):
    mov [assoc_dclus], dx       ; every volume may be asked, once (assoc_go) -
%ifdef OS88_FAT32
    mov ax, [dsk_ch]            ; (AX: .home's lnk_is reads none, and the
    mov [assoc_dcluh], ax       ; `pop ax` below is the rung's)
%endif
                                ; ONCE A RUN and not once a locate, so an
                                ; empty drive the search below found empty is
                                ; not asked again by the locate after it
    jmp short .home
.banked:                        ; A PROGRAM'S OWN REQUEST (21.5.3.3): the
    mov [assoc_dead], di        ;   locator it handed over says where, and
    mov [assoc_pwin], di        ;   no window posted it (DI = 0). A POSTED
                                ;   one (21.5.4) runs after the caller has
                                ;   unwound, standing anywhere by then. The
                                ;   locator is banked ALREADY, so only what
                                ;   .located's word store did beside it is
                                ;   done here: assoc_dead cleared - and the
                                ;   word's high byte is [assoc_pwin]'s low,
                                ;   which the store after it writes whole
                                ;   (kernel size pass 18: -3)
.home:
%ifdef OS88_SHORTCUTS
    call lnk_is                 ; A LINK opens what it names, and no program
    jne .notlnk                 ; at all (SPEC.md 26.10.3): every door to a
    call lnk_open               ; document arrives here, so this is all of
    jnc .lnk                    ; them. CF = 1 is a .LNK that is not ours -
.notlnk:                        ; DOS's (SPEC.md 96.21) - and it goes
%endif                          ; on to its association like any document

    pop ax
    cmp al, ASSOC_FIND          ; an extension nothing here claimed (54.4.3):
    jne .known                  ; ask each volume's own ASSOC.DAT, in the
.sweep:                         ; (.resweep's way back in, below)
    mov bp, assoc_tryext        ; program search's order, until one names a
    call assoc_sweep            ; program for it - AL = that slot
    jc .noassoc
.known:
    push ax
    call assoc_locate           ; AX = the program's index, and we are in its
    jc .nofile                  ; directory

    mov bx, [assoc_pwin]
    mov [ld_pwin], bx
    mov byte [ld_painted], 0
    mov byte [assoc_argp], 1    ; armed ACROSS the load and disarmed after,
    mov si, assoc_fnb           ; '<STEM>.O88' - assoc_locate left us in its
    call ld_run_name_x            ; directory and the name is what it matched
                                ; on, so no listing and no index (21.4)
    mov byte [assoc_argp], 0    ; a package launched later, by any route, must
                                ; never inherit this document
    cmp byte [assoc_dapp], ASSOC_FLUSH ; THE ENTRY PROC POSTED ANOTHER
    jb .fwd                     ; PROGRAM for this document (SPEC.md 21.5.4)
                                ; and refused: a hand-on, not a failure - no
                                ; toast, and no repaint, the posted launch
                                ; being the next thing on the glass. BELOW
                                ; ASSOC_FLUSH, NOT `!= 0xFF`: a FLUSH posted
                                ; since the consume is no hand-on - and
                                ; assoc_locate's own .learn posts one, on
                                ; THIS run, whenever the volume's cache did
                                ; not know where the program is (54.7.6.1),
                                ; which skipped the handover and opened the
                                ; program EMPTY (SPEC.md 21.5.4.1)
    call ld_say_status          ; record the verdict and SAY it (SPEC.md
                                ; 59/22.9) - loader.inc's, `.cold` like this,
                                ; so the call is near, and it preserves every
                                ; register because toast_say does
    push ds
    pop es                      ; ld_run_body's failure exits leave ES adrift
    call assoc_back             ; the user's volume FIRST, then the window
    cmp byte [ld_painted], 0    ; no window, so no document to hand over -
    je .out                     ; and no repaint either: a failed load drew
                                ; nothing, a refusing entry proc's windows
                                ; went through wm_destroy's damage pass, and
                                ; the poster's own window was never written
                                ; on by this load at all (SPEC.md 22.17.1)
.handover:                      ; ...and the DOCUMENT is a second phase, now
                                ; that there is something to look at while it
                                ; loads (SPEC.md 54.10) - ASSOC_HANDOVER,
                                ; written at its one call site (size pass 9)
    mov di, [ld_rec]            ; the record .reg published, and I_WIN is the
    or di, di                   ; window the entry proc answered with
    jz .out
    mov si, [di+I_WIN]
    or si, si
    jz .out
    mov bp, wm_wake_call        ; assoc_run's second phase (SPEC.md 54.10): the
    call ct_cw_mem_disp         ; launched window is on the glass, so the
.lnk:                           ; package may now spend the document it was
    jmp short .out              ; handed - and a LINK's way out (SPEC.md
                                ; 26.10.3), its slot word the one .out pops
.fwd:                           ; the hand-on (21.5.4): the user's volume
    call assoc_back             ; back, and nothing said. The post stands in
    jmp short .out              ; [assoc_dapp] for ui_task's next pass
.noassoc:
    push ax                     ; the word .out pops
    call assoc_back             ; no volume knows it: the package route's own
    mov al, LD_EBAD             ; verdict ('Load failed'), which is what this
    call ld_say_status          ; double-click answered before the search
    jmp short .out              ; ...and, like that route's failed load, owes
                                ; the screen nothing (SPEC.md 22.17.1)
.nofile:
    ; THE PROGRAM THIS EXTENSION NAMES IS NOWHERE (SPEC.md 54.4.2.4). Once a
    ; run, before saying so: it may have been DELETED, with another package
    ; that declares the same extension standing beside it - and ASSOC.DAT
    ; keeps one owner an extension, so no cache names the other. A FULL
    ; rebuild of the volume it was last seen on reads every package's header,
    ; and the re-absorb re-points the extension at whoever declares it now.
    ; The second miss falls through to the toast with assoc_fnb rebuilt by
    ; the locate that missed, so a refused flush cannot leave it naming
    ; ASSOC.DAT. Bit 7 of [assoc_dead] is the once: volumes are 0..5 there
    test byte [assoc_dead], 0x80
    jnz .needs
    pop ax                      ; the slot the extension named...
    push ax
    call assoc_ownex            ; ONLY FOR THE EXTENSION'S OWN PROGRAM
    jc .needs                   ; (54.4.2.4) - AL the slot still
    or byte [assoc_dead], 0x80
    cbw                         ; (a slot is < ASSOC_NAPP: AH = 0. One byte
    mov bx, ax                  ; under `xor ah, ah`, which is what keeps
                                ; this addition EVEN - dsk_xfer and its hot
                                ; neighbours sit behind it in .cold, and
                                ; t_hotpar pins their parity)
    mov dl, [assoc_drv+bx]      ; ...and where that program was last seen,
    cmp dl, 0xFF                ; or the document's own volume when it never
    jne .rebuild                ; was
    mov dl, [assoc_ddrv]
.rebuild:
    mov al, ASCF_FULL
    call asc_flush              ; CF = 1 is not an end: the sweep below
    mov byte [asc_vol], 0xFF    ; re-absorbs whichever file is there, written
                                ; or not ("the same bytes write nothing")
    mov si, assoc_doc
    call assoc_slot_of          ; BX = the extension's row - a runtime claim
    jc .resweep                 ; whose program is gone protects nothing, so
    and byte [bx+3], ASSOC_IX   ; the merge may take it back
.resweep:
    pop ax                      ; ...and the sweep above, AL = the slot some
    jmp .sweep                  ; volume names now: the same three lines and
                                ; the same `jc .noassoc` / `.known` after them
                                ; were written out here again (kernel size
                                ; pass 18, -8)
.needs:
    call assoc_back
    mov si, assoc_pnbuf         ; 'Needs TRACKER.O88', because "Program not
    push ds                     ; found" alone leaves the user with no way to
    pop es                      ; know WHICH program a document wanted - which
    xor cx, cx                  ; is exactly the report that found this
    KDOOR toast_show              ; (SPEC.md 54.4.1). A TOAST since size pass
                                ; 4, as every other failed launch is; ES and
                                ; CX come back through kretfc_es. The name is
                                ; assoc_fnb AS assoc_locate LEFT IT - built
                                ; for this very slot and not rebuilt since -
                                ; so the toast is the six bytes in front of it
                                ; and nothing is composed here (size pass 5)
.out:
    pop ax                      ; the extra word this routine banked itself...
    jmp kretfc_es               ; ...and then the canonical eight (kernel.asm)

; -----------------------------------------------------------------------------
; assoc_handover - the window is up; tell the package to spend its document
; in:  the load succeeded ([ld_painted] != 0), so [ld_rec] is the instance
;      ld_run_body published and its I_WIN is the window wm_show just drew;
;      the UI task, gfx lock NOT held
; out: nothing
; clobbers: EVERYTHING. It is called from ONE place, in assoc_run_x, where the
;      next instruction is `jmp short .out` - so no register is live across it.
;      A SECOND CALLER, OR MOVING THIS CALL, MAKES THAT FALSE. "One caller
;      which banks everything at entry" is NOT the invariant and would not be
;      enough: a caller can bank at entry and still hold a live value in a
;      register at the call site.
;
; **THE SECOND PHASE OF A DOCUMENT LAUNCH** (SPEC.md 54.10). The first is the
; PROGRAM: locate it, read it, run its entry proc, show its window. Everything
; a package used to do with the document happened inside that - in the entry
; proc, or in the first W_PAINT, which is inside wm_show's repaint - so the
; machine was frozen at the disk with the desktop half redrawn and the
; application not on the glass at all. A double-click on a picture bought
; several seconds of a screen that had nothing on it but the file-activity
; widget, and PERFORMANCE.md's "a redraw is priced in calls" has nothing to
; say about it: the cost is one int 13h at a time and the defect is that
; nobody can see anything while it is paid.
;
; So the document waits for HERE: wm_show has drawn the new window and every
; other window with it, assoc_back has put the user's volume back, and this
; runs on the UI task with no lock held - which is exactly the environment
; SPEC.md 74.1 gives a W_ONWAKE handler. The package's own handler is
; therefore what is called, with nothing delivered: the pending flag it set
; from OSAPI_ARG_FILE in its entry proc is what tells it this wake is the
; document's, and a package that installs no handler is the machine it was
; before this existed.
;
; It is a CALL and not an OSAPI_WM_WAKE post, deliberately. A post can be
; refused (a full ring), and a refusal here loses the document silently -
; where the whole of what the ring buys, ordering against the mouse, is
; already settled by standing at this instruction.
; -----------------------------------------------------------------------------
; (THE CODE IS assoc_run_x's .handover since size pass 9, its one caller.)

; assoc_ownex - CF=0 when the extension of assoc_doc names the slot its
; caller banked on top of its stack (assoc_run_x's .nofile, which pops it
; later). One OSAPI_PKG_START NAMED (21.5.3) is not the extension's to
; replace: DOS names WIN16 for an .EXE, the sweep answered DOS, and DOS
; forwarded again, a DOS a round on the UI stack until it overflowed
; (SPEC.md 54.4.2.4). Out of line so the short jumps across .nofile stay
; short - inline, two of them became five-byte pairs.
; in:  AL = the slot the caller banked (its `pop ax / push ax`)
; out: CF as above, AX as it came in. Clobbers BX, SI, DI
assoc_ownex:
    push ax
    mov si, assoc_doc
    call assoc_slot_of          ; AL = the extension's slot
    pop bx                      ; BL = the caller's (POP keeps CF)
    jc .r
    xor al, bl                  ; 0 when they are equal (CF = 0)...
    add al, 0FFh                ; ...and CF = 1 from any other (kernel size
.r:                             ; pass 20, -1 - which took the parity pad
    xchg ax, bx                 ; that stood after the `ret` with it: dsk_xfer
    ret                         ; and its hot neighbours behind this in .cold
                                ; stay at an even shift, t_hotpar)
                                ; AX = the caller's again (XCHG keeps CF)

; assoc_back - put the user's volume back where the document is. A failed
; remount leaves that volume mount-failed at its root with the write gate
; shut, which is survivable and is exactly ui_tm_back's contract.
;
; clobbers AX and BX. Two callers, both in assoc_run_x, and NEITHER is
; followed by the epilogue - so this one is argued site by site rather than by
; assoc_handover's rule: AX and BX are dead at both. After the first, the only
; instructions before .out are `cmp byte [ld_painted],0` and a call to
; assoc_handover (no register inputs), or nothing. After the second, `pop ax`
; kills AX before any read, and assoc_progname takes AL and preserves
; everything; BX is unread throughout.
;
; dsk_goto and not dsk_chdir_q, for assoc_go's reason: when the program was
; found on the document's own volume, coming back is a folder move inside a
; volume that is still spinning, and that is a word rather than a remount.
assoc_back:
%ifdef OS88_FAT32
    mov ax, [assoc_dcluh]       ; BX:[dsk_ch], dsk_goto's
    mov [dsk_ch], ax
%endif
    mov bx, [assoc_dclus]
    mov al, [assoc_ddrv]
    jmp dsk_goto                ; QUIET (SPEC.md 18.9/54.9): this restores the
                                ; volume so the app can READ ITS DOCUMENT, and
                                ; a read resolves by NAME through dskw_find's
                                ; directory walk - it never touches the global
                                ; listing. The scan, the sort and one icon
                                ; harvest per file were bought for nothing.
                                ; A TAIL CALL: its ret is this routine's, and
                                ; filecp.inc's `.cold` is this file's, so near

section .text                   ; DATA, so back to the kernel segment: cold
                                ; code addresses its data through DS, which is
                                ; still KERNEL_SEG (SPEC.md 2.6 rule 1)
assoc_s_apps:   db 'APPS', 0
assoc_s_games:  db 'GAMES', 0

; The toast for a document whose program was not found (SPEC.md 54.4.1):
; 'Needs', and NOT 'not on this disk' - the kernel looked where
; assoc_locate's rungs look (SPEC.md 54.4.2) and no further, so the program
; may well be on another disk, or on this one somewhere the association does
; not know. What is TRUE is that this document needs that program.
;
; assoc_fnb IS THE TAIL OF THE TOAST, and that is why it is in .text beside a
; literal rather than in .bss: '<STEM>.O88' is exactly what the toast names
; and assoc_locate has always just built it, so the message is these six
; bytes read on into the name. It was assoc_progname writing a second copy
; of the same name into a 13-byte tail of its own (kernel size pass 5).
; 6 + 12 + 1 = 19 bytes, inside a toast's TOAST_MAX of 24.
TOASTRUN assoc_pnbuf
                db 'Needs '
assoc_fnb:      times 13 db 0   ; '<STEM>.O88', built by assoc_fname
TOASTEND

section .bss
; **THESE THREE CELLS ARE THE PUBLISHED LOCATOR, IN ITS OWN ORDER** (SPEC.md
; 21.5.3): 13 NUL name bytes, the directory WORD, the volume BYTE - which is
; exactly what osapi_arg_file answers with and exactly what OSAPI_PKG_START is
; handed. They are ONE 16-byte block with `equ` names rather than three `resb`
; lines because assoc_fnb used to sit in the MIDDLE of them, and a block
; cannot have a line inserted into it: ld_pkg_byname copies the locator in a
; single assoc_stage of 16 (SPEC.md 21.5.3.3) and that is legal only while
; this holds.
%ifdef OS88_FAT32
assoc_dcluh: resw 1             ; assoc_dclus's HIGH word (19.12.3): every
                                ; writer of the one writes the other
%endif
assoc_dblk:  resb 16            ; the locator, one block
assoc_doc    equ assoc_dblk     ; 13: the pending document's 8.3 name
assoc_dclus  equ assoc_dblk+13  ; ...and where it lives: directory cluster
assoc_ddrv   equ assoc_dblk+15  ; ...and volume
assoc_dead:  resb 1             ; volumes whose mount failed in this locate,
                                ; one bit each (assoc_go). The byte after
                                ; assoc_ddrv: assoc_run_x clears it as the
                                ; high half of that store
%if assoc_dead - assoc_ddrv != 1
  %error "assoc_run_x stores assoc_ddrv and clears assoc_dead as one word"
%endif
ASSOC_PWBANK equ 0xFFFF         ; [assoc_pwin]: no window, the locator banked
%if ASSOC_PWBANK != 0xFFFF
  %error "ld_pkg_byname stores ASSOC_PWBANK as `dec ax` of a zero, and assoc_run_x tests it with `inc di`"
%endif
assoc_pwin:  resw 1             ; the posting Disk window's STATE BLOCK, not
                                ; its window record - FS_DRV/FS_CWD are read
                                ; off it (SPEC.md 54.9.1), as ld_pwin is
%if assoc_pwin - assoc_dead != 1
  %error "assoc_run_x's .banked clears assoc_dead by a word whose high byte is assoc_pwin's"
%endif
section .cold                   ; ...and back to cold code

; =============================================================================
; The API surface (SPEC.md 54.5)
; =============================================================================

; -----------------------------------------------------------------------------
; osapi_arg_file - the document this instance was launched to open (0x02E8)
; in:  nothing
; out: CF=1 = no document; CF=0 with SI -> its NUL 8.3 name IN THE KERNEL
;      SEGMENT (ES is already KERNEL_SEG on entry to a package proc, SPEC.md
;      20.2), DX = the directory cluster it lives in and BL = its volume -
;      the same pair OSAPI_FILE_HERE answers and OSAPI_FILE_GOTO takes
; clobbers: SI, DX, BL (the outputs), CF
;
; READ-AND-CLEAR, and that is the whole of why a second instance cannot
; inherit a document: the first proc to ask gets it and the word is spent.
;
; PULL rather than push, because ld_run_body reads the program's image out of
; the PROGRAM's directory and far-calls its entry as one unit - so the kernel
; cannot be standing in the document's directory when that entry runs. Handing
; over the locator instead moves the one dsk_chdir to where it can happen, and
; the app spends it with slots it already had.
; -----------------------------------------------------------------------------
osapi_arg_file_x:
    shr byte [assoc_argp], 1    ; READ AND CLEAR in one: [assoc_argp] is only
    cmc                         ; ever 0 or 1, so CF = the armed bit and the
    jc .none                    ; byte is spent - and armed answers CF=0,
    mov si, assoc_doc           ; which no `mov` below disturbs. An empty
    mov dx, [assoc_dclus]       ; launch - the ordinary case - still leaves
%ifdef OS88_FAT32
    cmp word [assoc_dcluh], 0   ; THE 0FFFFh RULE (SPEC.md 19.12.8): a folder
    je .near                    ; this word cannot name is 0FFFFh, never its
    mov dx, 0xFFFF              ; low half (cmp/je/mov leave CF = 0)
.near:
%endif
    mov bl, [assoc_ddrv]        ; SI, DX and BL exactly as they came: every
.none:                          ; package that takes a document asks here
    retf

; -----------------------------------------------------------------------------
; osapi_assoc_set - claim an extension for a program (0x02F0, an X stub)
; in:  ES:SI -> 3 extension bytes then 8 stem bytes, both space-padded
; out: CF=1 = the tables are full and nothing was stored
; clobbers: CF
;
; The caller supplies its own file stem because the kernel cannot: I_NAME
; holds the 16-byte HEADER name ('SOLITAIRE'), not the 8.3 file name
; ('SOLITAIR'), and nothing in the instance record says where a package was
; loaded from. OS88_ASSOC in the SDK makes it one line.
;
; There is deliberately NO ownership model - "take over an existing one" was
; the ask, so a matching extension is repointed. Registering grants nothing:
; the worst outcome is that the wrong program opens a file.
;
; It sets the STICKY bit, which is what stops a package's header declaration
; (SPEC.md 54.6) quietly taking the extension back on the next mount of its
; folder.
; -----------------------------------------------------------------------------
osapi_assoc_set_x:
    call kentc_di               ; KENT: push ax..di





    mov di, assoc_extb          ; stage both halves into the kernel, the
    mov cx, 3 + 8               ; dsk_get_dir idiom - everything below reads
    call assoc_stage            ; through DS. ONE copy: assoc_stemb follows
                                ; assoc_extb in .bss, which is asserted there

    mov si, assoc_stemb         ; the app slot: reuse this program's own if
    call assoc_app_get          ; it already has one, so a program claiming
    jc .full                    ; four extensions takes one slot and not four
    mov dl, al                  ; DL = the app slot from here down
    mov si, assoc_extb
    call assoc_find             ; already claimed by someone?  BX = that row
    jnc .point                  ; and AL = the slot it names, sticky or not
    call assoc_ext_new          ; BX = a free row, with the extension in it
    jc .full
    mov al, 0xFF                ; ...which names no slot: a new extension is
.point:                         ; news, whatever DL is
    mov [bx+3], dl              ; a runtime claim outranks a declaration
    or byte [bx+3], ASSOC_STICKY
    cmp al, dl                  ; ZF = the same program again - declared,
    pushf                       ; cached or claimed before - which is no news
                                ; ASSOC_SELF_GLYPH, inlined (its one caller;
                                ; size pass 9): DL = slot, take the caller's
                                ; own icon. BX, SI and DI are kentc_di's to
                                ; restore, so the body banks nothing
    cmp word [es:0], 0x384F     ; 'O','8' - a package header, not a stray
    jne .sgno
    test byte [es:3], 1         ; the embedded-icon flag (SPEC.md 20.2)
    jz .sgno
    mov bl, dl
    call assoc_glyph_di
    xor si, si                  ; the image's header, at 0 of its own segment
    call assoc_img_glyph        ; shipped or reduced (SPEC.md 54.3.2)
.sgno:
    popf                        ; ...and if the answer CHANGED, every Disk
    je .same                    ; window's document icons are stale (SPEC.md
    call fmv_icostale           ; 54.3.3) - assoc_point's rule, which this
.same:                          ; claim does not go through. No mount is
    clc                         ; running here, so none is left out
.full:
.out:
    jmp kretfc_di

; -----------------------------------------------------------------------------
; assoc_point - point one extension at one app slot (SPEC.md 54.6's rule) -
; now the local label assoc_ext_take.point, written once at its one caller
; in:  SI -> 3 ext bytes, DL = the app slot
; out: nothing (BX = the row, and AX and CF are assoc_find's or
;      assoc_ext_new's - no caller reads either)
;
; A DECLARATION and a CACHED row are both outranked by a runtime registration
; (ASSOC_STICKY), and a full table drops the extension silently - which is
; what both callers already did, spelled out twice.
;
; osapi_assoc_set is deliberately NOT folded in: it SETS the sticky bit and
; skips the sticky test, which is the whole difference between a runtime claim
; and a declaration.
;
; **A NEW ANSWER MAKES EVERY DISK WINDOW'S DOCUMENT ICONS STALE** (SPEC.md
; 54.3.3), so it says so - fmv_icostale, the shed's own repair, which costs a
; window its references and never its listing. A document's icon is decided
; ONCE, at its window's mount (dsk_docpass), so a window listed before its
; extension was known drew the bare mark for good: the owner's F:, listed
; before C:'s ASSOC.DAT had been read, showed none on its .V88s while a
; double-click on them found VIDEO.O88. The same slot again is no news, and
; costs nothing. Clobbers AX, CX, SI and the flags on that arm, which both
; callers bank or no longer need.
;
; **EXCEPT THE WINDOW BEING FILLED.** A declaration or a cached row arrives
; inside a mount (`disk_mount_x`'s harvest), before pass 4b decides the
; documents' icons for the listing `[dsk_dseg]` names - so that window is
; right already, and marking it cost a repair and a second paint of the same
; pixels. Outside a mount `[dsk_dseg]` is 0, which only leaves out a window
; with no store, and such a window draws no icons at all.
; -----------------------------------------------------------------------------
; THE CODE IS assoc_ext_take's .point (size pass 9), its one caller.

; assoc_ext_new - claim a free extension row. in: SI -> 3 ext bytes;
; out: CF=0 and BX = the row with the extension written in; CF=1 = full;
; clobbers CX (kernel size pass 18, -3: its two callers are assoc_ext_take,
; which spends CX itself, and osapi_assoc_set_x's ladder, which reads none)
assoc_ext_new:
    mov bx, assoc_ext
    mov cx, ASSOC_NEXT
.row:
    cmp byte [bx], 0
    je .take
    add bx, 4
    loop .row
    stc
    ret
.take:
    push di                     ; disk.inc's counted copy (SPEC.md 4), which
    mov di, bx                  ; walks DI - and this routine does not
    mov cx, 3                   ; otherwise touch it
    call dsk_ncopy              ; ...and keeps the flags: CF = 0 is the `je`
    pop di                      ; that got here (kernel size pass 21, -1)
    ret

; assoc_app_new - claim a free app slot for the stem in assoc_stemb.
; out: CF=0 and AL = the slot (AH = 0), its stem written and its glyph
;      cleared; CF=1 = every slot is taken
;
; A FREE SLOT'S SIDE STATE IS ALREADY ITS BUILD-TIME ONE, which is why only
; the glyph is cleared (kernel size pass 5). No slot is ever freed - nothing
; writes a stem's first byte back to 0 - and assoc_drv and assoc_clus are
; written only for a slot a lookup FOUND, which a free one
; never is (assoc_scan skips it). The glyph is the exception worth its nine
; bytes: osapi_assoc_set takes the caller's icon into whatever slot
; assoc_app_get handed back, and a caller passing a stem whose first byte is
; 0 gets a slot that still reads as free - so the next program to take it
; must not wear that picture.
assoc_app_new:
    push bx
    push cx
    push si
    push di
    mov bx, assoc_stem
    xor ax, ax                  ; AL = the slot
.row:
    cmp byte [bx], 0
    je .take
    add bx, 8
    inc ax
    cmp al, ASSOC_NAPP
    jb .row
    stc                         ; every slot is taken
    jmp short .out
.take:
    mov si, assoc_stemb
    mov di, bx
    call dsk_ncopy8             ; disk.inc's counted copy (SPEC.md 4), which
    mov bl, al                  ; preserves every register - CX is still 8
    call assoc_glyph_di         ; for the glyph below
.zap:
    mov [di], ah                ; AH is 0: AL counted the slots up from
    inc di                      ; `xor ax, ax`, and assoc_glyph_di keeps AX
    loop .zap                   ; ...and its CF = 0, which neither `inc` nor
.out:                           ; `loop` writes (kernel size pass 21, -1)
    pop di
    pop si
    pop cx
    pop bx
    ret

; assoc_app_get - the app slot a stem names, CREATING one if it has none
; in:  SI -> 8 stem bytes (and assoc_stemb holds them, which assoc_app_new
;      requires - at all three call sites SI IS assoc_stemb)
; out: CF=0 and AL = the slot; CF=1 = every slot is taken
; clobbers: AX (the output), CF - which is both callees' contract unchanged
;
; asc_seed deliberately does NOT come here: it calls assoc_app_of alone, for
; the reason its own comment gives - twelve kernel slots against a thirty-two
; row cache, so seeding must never spend a slot on a program the user has not
; met.  That is the one distinction this entry point must not erase.
assoc_app_get:
    call assoc_app_of
    jc assoc_app_new            ; (a tail jump: its CF is the answer)
    ret

; assoc_self_glyph - reduce the CALLING package's own embedded icon into an
; app slot. in: DL = the slot, ES = the caller's segment (the X stub put it
; there). Does nothing if the caller ships no icon - the document then draws
; the bare page, which is honest.
; (Written at its one call site, osapi_assoc_set, since size pass 9.)

; (asc_use_out, the near jump asc_use_x's early refusal shared here, is gone:
; that refusal reaches .rfno, the trampoline inside the routine - kernel size
; pass 18, -3.)

; =============================================================================
; ASSOC.DAT - the volume's icon and association cache (SPEC.md 54.7)
;
; The mount reads the first sector of EVERY package in a directory to harvest
; its icon, and mechanism D of docs/plans/completed/DISK-PERF-PLAN.md is the measurement that
; makes this worth having: opening APPS/ costs 20 sectors, EIGHT of which are
; those reads, and it is paid again on every re-entry. Sixteen rows of 80
; bytes is ONE file - three sectors, read once per volume per session - in
; place of one scattered read per package per mount.
;
; ONE SHARED BUFFER, not one per volume. DVOL_MAX is 6, so per-volume would be
; up to 12KB of heap and on the 128KB floor that is over a fifth of everything
; above the kernel. SPEC.md 18.8.1 made the same call for the FAT window and
; escalated to per-volume for a stated reason - a COPY alternates between two
; volumes - and that reason does not transfer: a copy never consults this
; cache, because dskw_find and fcp_scan walk directory sectors themselves and
; dsk_chdir_q skips the harvest outright (18.9). It is read only on a FULL
; mount, which is a user navigating.
;
; Three tiers, each degrading into the next (the SPEC.md 50 rule): the claim
; held and holding this volume = 0 reads; a REFUSED claim = the old behaviour,
; because a miss is what an empty cache answers to everything; no ASSOC.DAT at
; all = likewise. Nothing here can fail in a way the harvest notices.
; =============================================================================

ASC_HDR      equ 16             ; magic 6 + version + napp + next + 7 reserved
ASC_ROW      equ 88             ; a VERSION 2 row: stem 8 + size 2 + cluster 2
                                ; + 4 reserved + a 64-byte icon + the 8-byte
                                ; document glyph (SPEC.md 54.3.2)
                                ; VERSION 2 IS THE ONLY ONE READ (SPEC.md
                                ; 54.3.2): the 80-byte version 1 row, which
                                ; had no glyph column, was dropped in kernel
                                ; size pass 5 and a v1 file is now a cold
                                ; cache, exactly as an absent one is
ASC_VER      equ 2              ; ...compared as the byte after the magic
ASC_ROWGLY   equ 80             ; the glyph's offset inside a row. All zero
                                ; = the package ships none: reduce its icon
ASC_ROWCLUS  equ 10             ; the DIRECTORY the program lives in (0 = root),
                                ; taken out of the six bytes the row already
                                ; reserved - so SPEC.md 54.7.1's seeding costs
                                ; the file not one byte
ASC_ROWICO   equ 16             ; ...the icon's offset inside a row
ASC_NAPP     equ 90             ; was 55 (32, and 16 before that): an
ASC_NEXT     equ 64             ; install of everything not retired put ~64
ASC_KB       equ 8              ; packages on ONE hard-disk volume. 90*88 +
                                ; 16 + 64*4 = 8,192 bytes, the most that fits
                                ; 8KB with room for 64 extensions. ASC_KB is
                                ; now the LARGEST file and not every reader's
                                ; claim: asc_use claims the file's own size
                                ; (SPEC.md 54.7.7); the flush's work claim
                                ; (ascw.inc) is the one still sized from it
; ...and that sum is now checked rather than kept up to date by hand. The ext
; rows are FOUR bytes, not ASC_ROW: asc_merge_ext walks them with `add di, 4`,
; which is the one number here that a reader is likely to get wrong, ASC_ROW
; being the app row's stride two lines above. The counts are bounded at load
; (asc_use caps [asc_n] at ASC_NAPP and [asc_ne] at ASC_NEXT), so this is what
; keeps every offset those caps allow inside the claim asc_use asks for.
%if ASC_HDR + ASC_NAPP * ASC_ROW + ASC_NEXT * 4 > ASC_KB * 1024
  %error "the association cache no longer fits its own claim: asc_use claims ASC_KB and mem_claim does not clear the block, so a row past the end is parsed out of whatever the heap handed out last"
%endif
%if ASC_ROW > 255 || ASC_NAPP > 255 || (((ASC_NAPP + ASC_NEXT) * ASC_ROW) + ASC_HDR) > 0xFFFF
  %error "asc_merge_ext uses the 8-BIT `mul bl` twice so DX survives (DL carries the slot): both operands must fit a byte, and the whole cache must fit one segment"
%endif

; -----------------------------------------------------------------------------
; asc_use - make the cache describe THIS volume (SPEC.md 54.7)
; in:  [disk_drive] = the volume being mounted; the BPB and FAT window are
;      loaded, so the root is readable
; out: nothing (all registers preserved). [asc_n] = 0 means "no cache", which
;      every lookup below answers as a miss
;
; Called once at the top of the harvest. A volume already loaded costs one
; compare; anything else reloads, and a failure is REMEMBERED (the volume is
; still stamped) so a disk with no ASSOC.DAT is not searched again on every
; directory change.
; -----------------------------------------------------------------------------
asc_use_x:
    call kentc_di               ; KENT: push ax..di





    push es
    mov al, [disk_drive]
    cmp al, [asc_vol]
    jne .load
    cmp byte [ico_n], 0         ; ...AND THE STORE STILL HOLDS IT (SPEC.md
    jne .rfno                   ; 54.7.4). The stamp used to mean "the claim
                                ; holds this volume's cache" and the claim was
                                ; ours to keep; it means "this volume's bodies
                                ; are in the STORE" now, and the store is
                                ; PURGEABLE - so a shed can empty it while the
                                ; stamp still vouches for it, after which every
                                ; package on the volume goes back to a sector
                                ; read apiece (~400 ms of int 13h each on the
                                ; target machine) against one three-sector
                                ; re-read. Here and not on the shed's own path
                                ; because mem_shed_one's whole protocol is that
                                ; the holder's existing refusal is the notice
                                ; (SPEC.md 50.6), and this IS that refusal
.load:
    mov [asc_vol], al
    xor ax, ax
    mov [asc_n], ax             ; ...and it holds nothing until proven.
                                ; NO CLAIM YET: it is sized from the file
                                ; (SPEC.md 54.7.7), so the root walk comes
                                ; first. [asc_seg] is 0 here - every exit
                                ; below frees it - so a refusal before the
                                ; claim leaves .out nothing to give back
    ; --- ASSOC.DAT in the volume's ROOT: AX = its first cluster and DX =
    ; its size in sectors, or .out. This was asc_root_find (its notes are
    ; below), whose one caller this is - inline since size pass 9, and
    ; without its five-register frame: everything it walked with is this
    ; routine's scratch, banked by the KENT and by the `push es` above.
    push ss                     ; ES = LOW_SEG: dsk_secbuf is .lowbss (SPEC.md
    pop es                      ; 2.1), which is exactly what SS names
                                ; AX = 0 = the root, still: .load's zero
                                ; (kernel size pass 21, -2)
    call dsk_dirw_start_x
.rfsec:
    call dsk_dirw_get_x         ; either failure is "no cache here" (19.2.1)
    jc .rfno
    mov di, dsk_secbuf
    mov cx, 512/32
.rfent:
    mov al, [es:di]
    or al, al
    jz .rfno                    ; 0x00 ends the directory entirely
    cmp al, 0xE5
    je .rfnext
    push cx
    push di
    mov si, asc_s_name
    mov cx, 11
    cld
    repe cmpsb                  ; the dskw_cmp idiom; pop leaves ZF alone
    pop di
    pop cx
    jne .rfnext
    mov ax, [es:di+26]          ; FstClusLO
    cmp word [es:di+30], 0      ; size HIGH word: without this a 66,048-byte
    jne .rfno                   ; ASSOC.DAT presents as one sector and the
                                ; fit test below is answered about a file
                                ; sixty-four kilobytes smaller than the one on
                                ; the disk. A cache this big is a hostile file
                                ; either way, so it is refused rather than
                                ; truncated
    mov dx, [es:di+28]          ; size low word -> sectors
    add dx, 511
    mov cl, 9
    shr dx, cl                  ; a shift by a non-zero CL sets ZF on its
    jnz .rffound                ; result, so it IS the `or dx, dx` (-2)
.rfno:                          ; (a trampoline too: .out is out of short
    jmp .out                    ; reach of every refusal above the .parse
                                ; check, the cache's parse being written in
                                ; at .parse - kernel size pass 18 - so they all
                                ; land here, and the first is short again)
.rfnext:
    add di, 32
    loop .rfent
    jmp short .rfsec
.rffound:
    cmp dx, ASC_KB*2            ; ...and it must FIT (SPEC.md 54.7.1). Every
    ja .rfno                    ; byte off a disk is hostile (SPEC.md 18.2):
                                ; ASC_KB is the LARGEST file this build
                                ; writes, and anything past it is refused
                                ; rather than read
    xchg ax, si                 ; SI = the first cluster
    mov ax, dx                  ; THE CLAIM IS THE FILE'S SIZE (SPEC.md
    mov cl, 5                   ; 54.7.7), not the largest a file may be: a
    shl ax, cl                  ; disk of a few programs reads a 1KB cache
                                ; into 1KB - in PARAGRAPHS now, the sectors
                                ; exactly, where a KB door paid 512 bytes for
                                ; an odd count (SPEC.md 50.2.1). DX <=
                                ; ASC_KB*2, so AX >= 32
    mov cx, dx                  ; CX = the sectors dsk_read_chain is about to
                                ; fill - the ONLY bound on what the rows below
                                ; may say. HELD IN REGISTERS, not pushed:
                                ; mem_claim keeps every register but DX,
                                ; mem_movable all of them, so a refusal needs
                                ; no frame to unwind (kernel size pass 15)
    mov bx, MEM_K_ASC
    call mem_claimp_x
    jc .rfno                    ; refused: tier 2, every lookup misses
    mov [asc_seg], dx
.claimed:                       ; (tests/megakclaim.py stops here: DX = the
                                ; claim, on kern_mega above 1MB, 50.6.14)
    mov es, dx                  ; ES:BX = the claim for the read
    mov ax, asc_reloc           ; ...and MOVABLE (SPEC.md 66.5.6), a
    call mem_movable_x          ; WITHIN-CALL requirement: dsk_read_chain
                                ; reaches the sector cache's own claims and
                                ; those can compact (SPEC.md 18.95). BX is
                                ; still MEM_K_ASC, mem_claim preserving it
    xchg ax, si                 ; the cluster back for the read...
    mov dx, cx                  ; ...and the sectors, which dsk_read_chain
    xor bx, bx                  ; keeps (it clobbers AL alone)
    call dsk_read_chain_x         ; ES:BX = the claim
    jc .rfno
    mov es, [asc_seg]
    mov si, asc_s_magic         ; 'OS88AC' AND THE VERSION BYTE - the
    xor di, di                  ; dskw_cmp idiom (diskw.inc): cmpsb is DS:SI
    mov cx, 7                   ; against ES:DI, and ES is already the claim.
    cld                         ; Version 2 is the only one understood
    repe cmpsb                  ; (SPEC.md 54.3.2), so the version is the
    jne .rfno                    ; seventh byte of the magic and anything else
                                ; - version 1 included - is the 'no cache'
                                ; answer: asc_drop at .out, the volume still
                                ; stamped, the harvest reading headers
    mov ax, [es:7]              ; AL = the app rows, AH = the association
    cmp al, ASC_NAPP            ; rows - both bounded against this build's
    ja .rfno                    ; arrays, which keeps every derived offset
    cmp ah, ASC_NEXT            ; inside the claim
    ja .rfno
    mov [asc_n], al             ; BYTE stores, and the words stay honest:
    mov [asc_ne], ah            ; .load zeroed [asc_n] and nothing ever writes
                                ; [asc_ne]'s high byte but a zero

                                ; THE COUNTS MUST FIT THE BYTES WE ACTUALLY
                                ; READ. The caps above bound them against this
                                ; build's arrays, which keeps every derived
                                ; offset inside the claim - but mem_claim does
                                ; not clear the block, so a 512-byte file
                                ; declaring 32 apps and 24 extensions had
                                ; asc_merge_ext and asc_seed parsing ~2,160
                                ; bytes dsk_read_chain never wrote: uninitialised
                                ; RAM on the first mount and the PREVIOUS
                                ; disk's ASSOC.DAT on every one after it. That
                                ; is a cache claiming to know things about a
                                ; volume it has never seen (SPEC.md 18.2 - every
                                ; byte off a disk is hostile, and so is every
                                ; byte a disk merely implied)
    mov bl, ah                  ; the extension rows, four bytes each...
    mov cl, ASC_ROW
    mul cl                      ; AX = the app rows' bytes: napp <= ASC_NAPP, so
                                ; <= 7,920, and the 8-bit multiply cannot
                                ; touch DX
    xor bh, bh
    shl bx, 1
    shl bx, 1
    add bx, ax                  ; BX = what the header says the file contains,
    mov ax, dx                  ; less its header. DX = sectors, and at most
    mov cl, 9                   ; ASC_KB*2 = 16 of them, so this cannot
    shl ax, cl                  ; overflow: AX = what the file actually is
    sub ax, ASC_HDR
    cmp bx, ax
    ja .rfno                    ; the clean "no cache" answer - asc_drop at
                                ; .out zeroes both counts, and every lookup
                                ; already answers an empty cache with a miss.
                                ; Through .rfno's `jmp .out`, BACK and short:
                                ; .out is past a short jump's reach and NASM
                                ; had relaxed this to five bytes (kernel
                                ; size pass 20, -3)
.parse:
    ; THE DECLARATIONS THIS VOLUME KNOWS ABOUT, then WHERE each of them is
    ; (SPEC.md 54.7.1), what it LOOKS like (54.7.3) and its BODY into the
    ; machine-wide store (54.7.4), which is the last thing in this file
    ; anything above still wanted. Once per volume SWITCH, not per mount - the
    ; compare at the top is the gate - so the reduce is paid where a floppy is
    ; already turning.
    ;
    ; THREE ROUTINES, WRITTEN HERE (kernel size pass 18, -25): asc_merge_ext
    ; and asc_seed were this site's two calls and asc_row_take was asc_seed's
    ; one, each a whole ladder frame for a caller whose own ladder already
    ; banks every register and whose .out reads none. Each one's header is
    ; above its part. ES = [asc_seg] here, as all three were entered.
    ;
    ; asc_merge_ext - take the cached association rows (SPEC.md 54.7)
    ; in:  ES = [asc_seg], [asc_n]/[asc_ne] set
    ; out: nothing (all registers preserved)
    ;
    ; A cache HIT skips the package's header read, and the header is where a
    ; declaration lives (54.6) - so without this, warming the cache would silently
    ; cost every declaration on the disk. The rows are merged with the same rule a
    ; declaration has: a runtime claim (ASSOC_STICKY) outranks them.
    mov cx, [asc_ne]
    jcxz .seed
    mov ax, [asc_n]             ; the ext rows begin past the app rows - the
    mov bl, ASC_ROW             ; accumulator form and the same 8-bit multiply
    mul bl
    add ax, ASC_HDR
    mov di, ax
.mrow:
    push cx
    mov al, [es:di+3]           ; the app row it names
    cmp al, [asc_n]
    jae .mnext
    ; THE KERNEL APP SLOT FOR THAT CACHE ROW, created if the stem is new
    ; (CF = 1: the kernel's table is full). It was asc_slot_of, written at
    ; its one call - kernel size pass 14: CX, SI and BX are dead here, so
    ; only the row pointer is banked
    push di
    mov bl, ASC_ROW             ; the 8-BIT form: `mul bl` reads AL and BL
    mul bl                      ; only, so AH needs no clearing and DX SURVIVES.
    add ax, ASC_HDR             ; The row index is < ASC_NAPP, so AL*88 <=
    mov si, ax                  ; 4,752 and the product cannot leave AX.
                                ; ES:SI = the row
    call asc_stem_in            ; stage its stem into the kernel
    call assoc_app_get          ; AL = the slot; a full table leaves AL alone
    pop di                      ; and CF set (a pop writes no flag)
    jc .mnext
    mov dl, al
    mov si, di                  ; the row is the SOURCE, and the row pointer
    push di                     ; is banked across the take
    call assoc_ext_take         ; a runtime claim outranks a cached one
    pop di
.mnext:
    pop cx
    add di, 4
    loop .mrow
.seed:
    ; asc_seed - teach the hints where this whole DISK's programs are, what they
    ;            look like, and put their BODIES in the store
    ;            (SPEC.md 54.7.1 / 54.7.3 / 54.7.4)
    ; in:  ES = [asc_seg], [asc_n] rows valid, [disk_drive] = this volume
    ; out: nothing (all registers preserved)
    ;
    ; **ONE WALK OF THE ROWS, not two.** `asc_use` called this and then
    ; `asc_absorb`, two loops over the same table at the same stride from the same
    ; base, back to back, each with its own frame and row pointer. `asc_row_take`
    ; below is the absorb's body and this loop calls it; the two halves never read
    ; what the other writes, so the interleave is free.
    ;
    ; A row records everything assoc_note_app records - the location AND the
    ; glyph - and this took only the first half of it, which is SPEC.md 54.7.3.
    ;
    ; The harvest is per DIRECTORY - assoc_note_app fires once per type-1 entry of
    ; the one directory being listed - so browsing B: root taught the machine
    ; nothing, because every program on the shipped apps disk is one folder down
    ; (SPEC.md 19.2). ASSOC.DAT already covers the whole VOLUME, so one root mount
    ; can answer for all of it, and the only thing the row was missing was where.
    ;
    ; assoc_app_of and NOT asc_merge_ext's assoc_app_get: find, never create. A slot only matters if
    ; some extension points at it, and the kernel's table is 12 rows against a disk
    ; that can hold 32 - creating one per package would evict the associations this
    ; exists to serve. Run AFTER asc_merge_ext so a DECLARING package (54.6) has
    ; already been given its slot and is found here like any other.
    ;
    ; A wrong hint costs one wasted mount and never a wrong file: assoc_try
    ; re-checks the NAME on arrival and falls through to the remaining rungs
    ; (SPEC.md 54.4.2). That is what makes a cache safe to seed from at all.
    ;
    ; asc_row_take - ONE row's body into the machine-wide store (SPEC.md 54.7.4)
    ; in:  ES:SI -> the row
    ; out: nothing (all registers preserved)
    ;
    ; **IT WAS A SECOND WALK OF THE SAME TABLE.** `asc_use` called `asc_seed` and
    ; then `asc_absorb`, two loops over `[asc_n]` rows at `ASC_ROW` from
    ; `ASC_HDR`, back to back, with a whole frame and a row pointer each. They
    ; are one walk now and this is its second half; the ordering is safe because
    ; neither half reads what the other writes - the seed puts a row's glyph in
    ; `assoc_glyph` and this puts the row's own bytes in the store.
    ;
    ; **THE CLAIM IS STILL MADE BEFORE THE WALK** and that is load-bearing, not
    ; tidiness: `mem_claim` compacts on its refusal path, the cache's claim is
    ; movable, and this walk holds a row OFFSET against the segment a compaction
    ; moves. `asc_seed` makes it once with no row pointer live; a refusal then
    ; stays made, because this routine reads `[ico_seg]` rather than asking
    ; `ico_need` again per row - which would retry the claim, and compact,
    ; exactly where it must not.
    ;
    ; An all-zero data plane is the ICONLESS sentinel (`asc_body_glyph` reads the
    ; same sixteen words the same way) and spending a row on it would buy the
    ; generic icon a miss that already draws it.
    mov cx, [asc_n]
    jcxz .out
    call ico_need               ; **THE STORE'S CLAIM, BEFORE THE WALK** (SPEC.md
    mov es, [asc_seg]           ; 54.7.4): `mem_claim` COMPACTS, and this loop
                                ; holds a row OFFSET against a segment a
                                ; compaction moves - so the one call that can
                                ; claim is made with no row pointer live. Its
                                ; carry is deliberately not tested: a refused
                                ; store still has to be SEEDED, and
                                ; `asc_row_take` reads [ico_seg] itself rather
                                ; than retrying the claim per row. `ico_need`
                                ; answers ES = the STORE, so the cache's own
                                ; segment goes straight back
    mov si, ASC_HDR             ; ES:SI walks the app rows
.srow:
    push cx
    push si
    ; ...THE BODY FIRST, and unconditionally: this walk skips a row with no
    ; association slot and the store must not (SPEC.md 54.7.4). It was
    ; asc_row_take, written here (its reasoning is above)
    cmp word [ico_seg], 0       ; NO STORE, so nothing to absorb into - and
    je .taken                   ; asking `ico_need` again would RETRY the
                                ; claim, which compacts, under a walk holding
                                ; a row offset. The caller made that call once
                                ; with nothing live; this is how a refusal
                                ; stays made
    mov di, si                  ; the ROW, banked: ico_key_stem wants SI on
    add si, ASC_ROWICO + 32     ; the stem and the sentinel test wants the
    mov cx, 16                  ; body's DATA plane
    call asc_inkck
    jz .taken
    mov dx, [es:di+8]           ; the size, and the stem beside it, are the two
    mov si, di                  ; halves of the key the LISTING will ask with
    call ico_key_stem
    mov dx, [asc_seg]           ; ...and the body, out of the claim it is
    lea bx, [di+ASC_ROWICO]     ; still sitting in (lea: kernel size pass 18)
    call ico_add                ; a hit is idempotent, so a package on two
    jc .taken                   ; mounted volumes takes one row
    lea si, [di+ASC_ROWGLY]     ; ...and the row's glyph goes WITH the body
                                ; (all zero = ships none, which the store
    mov dx, [asc_seg]           ; keeps as the unresolved sentinel), which
    call ico_glyph_put          ; is what lets a later hit answer as well as
.taken:                         ; the seed did (54.7.4)
    pop si                      ; the row again: the take spent SI
    push si
    call asc_stem_in            ; stage the stem: assoc_app_of reads through DS
    pop di                      ; the row start, banked on the frame above and
    push di                     ; wanted in DI (assoc_app_of clobbers SI)
    call assoc_app_of           ; AL = the slot, CF=1 = this program has no
    jc .snext                   ; association, so there is nothing to point
    cbw                         ; BX = the slot (< ASSOC_NAPP); AX is loaded
    xchg bx, ax                 ; below (kernel size pass 17, -2)
    mov dl, [disk_drive]
    mov [assoc_drv+bx], dl
    mov ax, [es:di+ASC_ROWCLUS]
    mov si, bx                  ; [assoc_clus + 2*slot] through BX+SI: SI is
    mov [assoc_clus+bx+si], ax  ; reloaded below (kernel size pass 18, -2)
%ifdef OS88_FAT32
    mov word [assoc_cluh+bx+si], 0  ; a row is a WORD: a FAT32 volume keeps no
%endif                          ; cache (19.12.9), and a stale hint is a miss
    ; ...and WHAT IT LOOKS LIKE (SPEC.md 54.7.3). The row carries the whole
    ; 64-byte body - and, in every cache read now, the glyph the package SHIPS
    ; (54.3.2) - so the glyph costs no read either; without it a DECLARED
    ; extension (54.6) resolved to a slot whose glyph was still the
    ; unresolved sentinel, so its documents drew assoc_compose's BARE PAGE
    ; until the folder the program lives in had been browsed. Every program
    ; on the shipped apps disk is one folder down (19.2) and the documents
    ; are in MEDIA/, so that was every .HTM and .TEX on the disk.
    lea si, [di+ASC_ROWICO]     ; the cached body (BX is still the slot: the
                                ; word index is BX+SI's)
    call asc_gly_pair           ; ES = [asc_seg], per this routine's contract
.snext:
    pop si
    pop cx
    add si, ASC_ROW
    loop .srow
.out:                           ; THE CLAIM IS A FILE BUFFER (SPEC.md 54.7.4):
    xor ax, ax                  ; give it back - ASC_DROP, inlined (its one
    mov [asc_n], ax             ; caller, size pass 9; AX, BX and DX are
    mov [asc_ne], ax            ; kentc_di's to restore). Idempotent, and it
    xchg ax, [asc_seg]          ; has to be: the refused claim, the bad magic,
    xchg ax, dx                 ; an unknown version, the short file and the
    or dx, dx                   ; "already this volume" compare all arrive
    jz .dropped                 ; here as well as a clean load. The segment
    mov bx, MEM_K_ASC           ; word goes BEFORE the free, asc_reloc's header
    call mem_free_x             ; being why, and the counts with it - ALWAYS
                                ; now, the word read and zeroed by one xchg
                                ; (kernel size pass 18, -2): with no claim
                                ; they are 0 already, because the free is the
                                ; only way a claim ends and .load zeroes
                                ; [asc_n] before one is made
.dropped:
    pop es
    jmp kretc_di



; -----------------------------------------------------------------------------
; asc_drop - give the file buffer back: written at asc_use_x's .out, its one
; caller, since size pass 9.

; -----------------------------------------------------------------------------
; asc_root_find - ASSOC.DAT in the volume's ROOT (INLINE in asc_use_x)
; out: CF=0 with AX = its first cluster and DX = its size in sectors;
;      CF=1 = absent or unreadable
; clobbers: AX, DX (outputs), CF
;
; The ROOT specifically, and walked here rather than through dskw_stat, which
; resolves in the CURRENT directory - and a mount may be landing in a
; subdirectory, which is exactly when this runs.
; -----------------------------------------------------------------------------
; (the code is inline in asc_use_x above, size pass 9)


; asc_stem_in - a cache row's stem at ES:SI into assoc_stemb, and SI -> it
; there (the kernel lookups read through DS). Clobbers AL, CX and DI. The
; seed's walk and asc_slot_of each spelled it out (kernel size pass 5).
asc_stem_in:
    mov di, assoc_stemb
    call assoc_stage8
    mov si, assoc_stemb
    ret

; -----------------------------------------------------------------------------
; asc_gly_pair - a slot's glyph out of a BODY with the SHIPPED eight behind it
; in:  ES:SI -> the 64-byte icon body, BL = the slot, BH = 0
; out: nothing (all registers preserved)
;
; **ONE WALKER FOR TWO STORES.** The shipped glyph, else the body reduced
; (SPEC.md 54.3.2) - and that ladder was written twice, here for an ASSOC.DAT
; row and again in asc_take for SPEC.md 25.9's store row, whose own comment
; said *"asc_row_glyph one routine along does exactly this out of a CACHE
; row"* (asc_row_glyph itself went with ASSOC.DAT version 1, whose rows had
; no glyph column: every cache row is this pair now, and asc_seed calls it). It is the same code because it is the same layout: ASC_ROWGLY -
; ASC_ROWICO and ICO_R_GLYPH - ICO_R_BODY are both 64, which disk.inc asserts
; at the point both constants exist.
;
; Getting it wrong is not a missing icon but a WORSE one: the reduction of a
; CRT icon is an empty block, so an arm that reduced where a glyph was shipped
; would DOWNGRADE a slot the seed had already resolved.
; -----------------------------------------------------------------------------
asc_gly_pair:
    call kentc_di
    call assoc_glyph_di         ; DI -> the slot's glyph
    add si, ASC_ROWGLY - ASC_ROWICO
    call assoc_glyph_take
    jnz .out                    ; ZF = 0: the shipped eight were taken
    ; ...REDUCED INSTEAD (SPEC.md 54.7.3), out of the body's DATA plane. This
    ; was asc_body_glyph, split out so a store hit could reach it; the store
    ; hit comes through this walker now (asc_take), so it had one caller and
    ; is inline (size pass 9). A STORE row carries no glyph column, so for it
    ; the reduce is the whole of what is there - and one body of code either
    ; way is what stops a seeded glyph and a hit's disagreeing about what the
    ; ICONLESS sentinel is.
    sub si, ASC_ROWGLY - ASC_ROWICO - 32    ; -> body + 32, the DATA plane
    mov cx, 16
    call asc_inkck              ; an all-zero body is the ICONLESS sentinel:
    jz .out                     ; leave the glyph alone rather than blanking
    call assoc_reduce           ; one another volume resolved
.out:
    jmp kretc_di

; -----------------------------------------------------------------------------
; asc_take - spend a store hit: the program's location and its glyph
; in:  AL = the store row holding its body, SI -> the staged directory entry
; out: nothing (all registers preserved)
;
; WHAT THE SLOW PATH WOULD HAVE DONE, minus the sector read. A package reached
; through .h_read runs assoc_note_app, which records where it is, merges what
; it declares and takes its icon into its slot's glyph; a package whose body
; is already in the store never reads that sector, so this is the half of it
; that does not need one. The DECLARATION half genuinely does - it lives in
; the header - and is not lost: it was merged the first time this package was
; harvested, or by asc_merge_ext out of ASSOC.DAT, and assoc_ext is resident.
;
; The location comes from the DIRECTORY ENTRY and not from any cache, which is
; what makes a hit safe on a disk that has been swapped: the body is keyed on
; (name, size) and says nothing about where anything is.
;
; IT WAS `asc_lookup` AND `asc_take`, AND THE LOOKUP HAS GONE UNGATED. It read
; the volume's ASSOC.DAT claim for an offset into it; there is no claim to read
; now (SPEC.md 54.7.4), so the question "is this package's body already in RAM"
; is the store's and is asked by ico_have in disk.inc - on both kernels,
; because the store is on both and kern_small's harvest was reading a sector
; per package for a body it already had.
; -----------------------------------------------------------------------------
asc_take_x:
    call kentc_bp
    push es
    push ax
    call assoc_stem_of          ; and assoc_app_of in AL, so it cannot stay
    call assoc_app_di           ; where it is
                                ; AL = the slot, CF=1 = no association, so
    pop cx                      ; there is nothing to point at the glyph.
                                ; OF and not GET: a store hit is EVERY package
                                ; a listing shows, and creating here spent a
                                ; permanent slot on MINES, CALC and INSTALL -
                                ; sixteen of them gone after a few folders,
                                ; and the next DECLARING program (REALDMG)
                                ; got none, so its documents read `Load
                                ; failed` (SPEC.md 54.2.2). A declaring
                                ; package already has its slot: asc_merge_ext
                                ; made it, or assoc_note_app did on a miss
    jc .done
    cbw                         ; BX = the slot (< ASSOC_NAPP); AX is
    xchg bx, ax                 ; assoc_hint_here's to clobber (pass 17, -2)
    call assoc_hint_here        ; ...it is HERE (SPEC.md 54.4.2 rung 1)
    mov al, cl
    call ico_body               ; ES:DI -> the 64-byte body, with the eight
    jc .done                    ; bytes the package SHIPS behind it. THE STORE
    mov si, di                  ; ROW IS THE CACHE ROW'S LAYOUT, so the shipped
    call asc_gly_pair           ; glyph and its reduce fallback are one walker
.done:                          ; (SPEC.md 54.3.2) and not a second copy here
    jmp kretc_es

; -----------------------------------------------------------------------------
; asc_post - post a flush of volume AL's ASSOC.DAT (SPEC.md 54.7.6.3)
; in:  AL = the volume
; out: nothing
; clobbers: AL and the flags - neither caller reads AL after it
;
; The two triggers' one door. NOTHING for a volume whose last flush the disk
; refused this session ([asc_wno]: one attempt, not one per folder), NOTHING
; for a volume the association cache is not keyed to (a redirected volume's
; harvest skips asc_use_x, so [asc_vol] is elsewhere - SPEC.md 62.9.2.2), and
; NOTHING over a pending DOCUMENT: every value below ASSOC_FLUSH is one, and
; losing a double-click to housekeeping would be a visible defect where losing
; a flush costs the next boot one post.
; -----------------------------------------------------------------------------
asc_post:
    cmp al, [asc_wno]
    je .out
    cmp al, [asc_vol]
    jne .out
    cmp byte [assoc_dapp], ASSOC_FLUSH
    jb .out
    or al, ASSOC_FLUSH
    mov [assoc_dapp], al
    inc byte [ui_post]          ; ...and SAY SO once (SPEC.md 13.13)
.out:
    ret

; -----------------------------------------------------------------------------
; asc_learn - the harvest TOOK a store row: this volume's file lacks it
;             (SPEC.md 54.7.6.1, 54.7.6.2)
; in:  AL = the row ico_put just took (never ICO_R_NONE); dsk_secbuf (LOW_SEG)
;      holds the package's header with its ICON PRESENT - this is the harvest's
;      icon arm - and [assoc_hflags] its flags
; out: nothing. AX, DX, BP and ES preserved; BX, CX, SI and DI are NOT - its
;      one caller, the harvest, holds nothing in them across the call (it
;      reloads SI, and BX, CX and DI are set afresh before each read)
;
; Posts the flush, and keeps the header's association block in the store's
; claim tail when the package declares, because that block is the one thing
; a row needs that the store does not hold - and the flush must not read the
; package a second time for it. Verbatim: the flush applies SPEC.md 54.6's
; usability test when it reads the record.
; -----------------------------------------------------------------------------
asc_learn:
    push ax
    push es
    mov bl, al                  ; BL = the row
    mov al, [disk_drive]
    call asc_post
    test byte [assoc_hflags], 2 ; declares?
    jz .out
    mov al, [ico_capn]
    cmp al, ICO_CAP_MAX
    jae .out                    ; full: the flush reads this one's header
    inc byte [ico_capn]
    mov es, [ico_seg]           ; live: ico_put has just answered a row
    mov ah, ICO_CAP_RSZ
    mul ah                      ; AL < ICO_CAP_MAX: the record's offset
                                ; ...and the capture HEADS the claim
                                ; (ICO_CAP = 0, SPEC.md 25.9.6), so it is the
                                ; offset with nothing added
    xchg di, ax
    mov al, bl
    stosb                       ; the row, then its block
    mov si, dsk_secbuf + 96     ; header 32 + icon 64: the block's offset
    mov cx, 8                   ; when the icon is present (SPEC.md 54.6)
.cp:
    ss lodsw                    ; dsk_secbuf is .lowbss and SS is LOW_SEG
    stosw                       ; (SPEC.md 2.1); DF = 0 is SPEC.md 1 rule 3.
    loop .cp                    ; A loop and not `rep ss movsw`: two prefixes
                                ; on a string op is the 8086's lost-prefix
                                ; resume after an interrupt
.out:
    pop es
    pop ax
    ret

; =============================================================================
; Far entries (SPEC.md 2.6): the resident thunks in kernel.asm far-call these,
; and these near-call the bodies above - so every routine here keeps its
; ordinary near `ret`.
; =============================================================================

section .text                   ; DATA, so back to the kernel segment
asc_s_magic: db 'OS88AC', ASC_VER ; the cache's magic (SPEC.md 54.7) and the
                                ; ONE version understood: asc_use compares all
                                ; seven, so a version 1 cache is refused as a
                                ; bad magic is (54.3.2, kernel size pass 5)
asc_s_name: db 'ASSOC   DAT'    ; the RAW 8.3 form: this walks directory
                                ; sectors, not display names

; In .text with real initialisers, NOT .bss - the dsk_fatw0 precedent, and for
; the same reason: -f bin zeroes nothing, asc_use runs at the machine's very
; first mount, and garbage here is not a wrong answer but a live one. A stale
; asc_seg would have the harvest reading icons out of whatever segment those
; bytes name, and a stale asc_vol would tell the first mount its cache is
; already loaded.
; asc_reloc - the compactor moved the cache (SPEC.md 66.2). ONE WORD: every
; reader loads ES from [asc_seg] immediately before a short in-memory burst,
; and the only disk read that targets the cache is the one that FILLS it,
; which dsk_xfer pins for the duration (SPEC.md 66.3 rule 5). On kern_mega;
; everywhere else [asc_seg] is a mem_rr_tab ROW (memory.inc, kernel size pass
; 14) and this name is the walk's `ret` - exact, because asc_use's one exit
; zeroes the word BEFORE it frees the claim, which lives one call.
%ifdef KERN_MEGA
asc_reloc:
    cmp bx, [asc_seg]
    jne .out
    mov [asc_seg], dx
.out:
    ret
%else
asc_reloc   equ mem_rr_none
%endif

                                ; (asc_seg, the claim, is memory.inc's
                                ; mem_rr_lone: kernel size pass 15)
asc_n:    dw 0                  ; app rows in it, 0 = no usable cache
asc_ne:   dw 0                  ; ...and association rows
asc_vol:  db 0xFF               ; whose cache it holds, 0xFF = nobody's
asc_hold: db 0                  ; non-zero = a caller HOLDS the writer
                                ; (ASCF_HOLD): fm_fmt_drop leaves FORMAT.DRV
                                ; loaded, so an installer that replaces it on
                                ; the boot volume still flushes with the copy
                                ; that matches this kernel (SPEC.md 54.7.6.4)
asc_wno:  db 0xFF               ; the volume whose last flush the disk REFUSED
                                ; this session (write-protected, full): no
                                ; more posts for it (SPEC.md 54.7.6.4)

%endif                          ; OS88_ASSOC - SPEC.md 54.0

section .text                   ; SECTION DISCIPLINE (CLAUDE.md's hard rules):
                                ; the file must leave .text selected on BOTH
                                ; arms, and the gated-out arm switches section
                                ; nowhere - so this is the one line that has
                                ; to sit outside the %ifdef
