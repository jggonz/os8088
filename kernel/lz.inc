; =============================================================================
; lz.inc - decompression (docs/plans/O88-COMPRESSION-PLAN.md, SPEC.md 20.13)
;
; ONE routine, two formats, and which one a file uses is a bit in its header.
; `tools/os88lz.py` is the REFERENCE implementation and this is the copy: a
; disagreement between them is a bug in one of them and never a judgement
; call, which is what tests/unit/t_lzfmt.py and the `lzdec` row exist to keep
; true.
;
;   LZ4  byte-oriented, min match 4. 50.6 cycles an output byte, measured on a
;        4.77 MHz 8088, against a `rep movsw` floor of 13.09. The default,
;        because it is the only candidate whose ratio pays for its own decode
;        time on the target machine (plan 1). (A real package's stream is
;        shorter-symbolled than that corpus: Note Pad's measured 109.7 cycles
;        a byte at launch, filter included, and 63.8 since kernel hot-paths
;        pass 1 took the plain symbol inline - lz_lz4's banner.)
;   LZB  bit-oriented, aPLib-family: a tag BYTE carried in DL behind a guard
;        bit, byte-aligned literals and low offset byte, interlaced Elias
;        gamma for the length and the high offset byte. ~10 points better on
;        ratio and 207 cycles a byte - four times the floor (Calc's, at
;        launch: 303, and 191 since the same pass). Built because the
;        360KB disk's RUNWAY may be worth that, and only a field A/B can say
;        (plan 12.7).
;
; **EVERY STREAM ENDS IN A RAW TAIL, AND THE TAIL IS WHAT MAKES IN-PLACE
; EXPANSION NEED NO MARGIN** (SPEC.md 20.13.7). The stream is
;
;     +0  word   T, the tail's length
;     +2         the LZ symbols
;     end-T      T raw bytes - the LAST T bytes of the output, stored as they
;                are
;
; and the encoder cuts the symbols at the FIRST point where (produced -
; consumed) peaks, storing everything after it raw. Two things follow, and
; both are arithmetic rather than policy. The file gets SMALLER: the suffix
; after that peak was net-expanding by exactly the old margin, so the cut
; saves what the margin used to cost. And a decoder reading its own source
; from `U - P` above its output can never overtake it: every prefix of the
; symbols now has (produced - consumed) at most what the whole stream has,
; which is exactly the slack the placement gives it, and the tail's source
; lands ON its destination. So there is no LZ_MARGIN any more, no sliding
; window for the caller whose buffer is exactly U, and no rule refusing to
; compress a file that lands near a kilobyte boundary - all three were the
; same problem, and the old design paid for it three times.
;
; The decoder finds the tail with the same compare it already made: where it
; tested `SI` against the source's END it tests it against `SEND - T`, and
; `SI` arriving there is the tail. The fast path pays nothing for it.
;
; **BOTH ARE BOUNDS-CHECKED AND THAT IS NOT OPTIONAL** (plan 7.3). Every byte
; off a disk is hostile (SPEC.md 19) and os88pkg.py is not a gate on a foreign
; file. What the bounds buy back is an invariant this loader already has for
; free: SPEC.md 21 step 6 writes `ceil(image/512)*512 <= need` bytes, "never a
; neighbour's region", because the COUNT is arithmetic the loader did before
; the read. A decompressor breaks exactly that - the count becomes whatever
; the stream says - so the invariant stops being structural and has to become
; a runtime check.
;
; **This module is `.cold` (SPEC.md 2.6)** and its in-kernel callers -
; loader.inc and diskw.inc - are cold too, so they reach it with a near call.
; The API cell comes in through the resident thunk.
;
; **IT TOUCHES NO KERNEL DATA AT ALL**, which is unusual enough to be the
; reason the API cell is a plain OSAPI_SLOT rather than an X cell: every other
; cell needs DS = KERNEL_SEG for its own variables and therefore needs a stub
; to get at the caller's segment, where this one wants BOTH segments to be the
; caller's and has nothing of its own to address. Its locals live in a stack
; frame, which SS addresses whatever DS is doing - and there is no `.bss` here
; at all, the window that used to be having gone with the margin.
;
; **THE TWO ARMS SHARE EVERYTHING BUT THEIR SYNTAX.** A format decides how a
; length, an offset and a literal are SPELLED; what is done with them - the
; output bound, the offset bound, the copy that may cross a segment, the match
; whose source is a segment below, the tail - is one body of code below the
; arms, entered by both. The first version carried two copies of all of it.
; =============================================================================

LZ_LZ4      equ 0               ; format ids, as stored in a header's format
LZ_LZB      equ 1               ; field. Mirrored by os88lz.py's LZ4/LZB and
                                ; guarded by tests/unit/t_mirror.py
LZ_BIG      equ 0x80            ; OR'd into AL at the published door: AH:CX is
                                ; the input length (SPEC.md 20.13.3). It is
                                ; the SIGN bit because the door tests it with
                                ; `js`, and an older kernel refuses it as a
                                ; format past LZ_LZB. Mirrored by os88api.inc's
                                ; OSAPI_LZ_BIG (tests/unit/t_lzfmt.py)
%if LZ_BIG != 0x80
  %error "LZ_BIG is tested with `js`: it has to be AL's sign bit"
%endif
%include "lzfilt.inc"           ; LZ_ESC, LZ_E8 and the filter's inverse,
                                ; shared with the two stub decoders
%ifdef FPG_FEEDS
LZ_FED      equ 4               ; the frame FEEDS an owner's bar (SPEC.md
                                ; 12.8.12): set at the frame by the CELL's
                                ; entry alone, a bit no caller's AL can carry
LZ_FEEDN    equ 4096            ; ...and its source checkpoint is never further
                                ; than this: one report each 4KB of stream
%endif
LZ_FILT     equ 2               ; a filtered stream, recorded in the frame's
                                ; format byte - a bit no caller can set, AL
                                ; above LZ_LZB being refused at the door
%ifdef KERN_MEGA
LZ_HZ       equ 0x40            ; kern_mega: THE FILE LAYER'S HUGE READ, in the
                                ; same byte (MEGA-HUGE-PLAN F4, KERN-MEGA-PLAN
                                ; 14.171) - set at the entry when ES is the
                                ; output dskw_czexp named in [mega_hzes], and
                                ; no caller's AL can carry it (the door refuses
                                ; a format past LZ_LZB). With it every segment
                                ; motion below - the output's bump, a match's
                                ; window back, either source's slide - is
                                ; mega_hz*'s, which aim the three scratches by
                                ; X, the offset in the destination, so that a
                                ; bridge's cut is where X changes piece
%endif

; Which decoders this kernel carries (SPEC.md 20.13.6). **BOTH IS THE DEFAULT
; AND SHIPS**, and it needs no -D at all: `make COMPRESS=lz4` and
; `COMPRESS=lzb` are the single-format A/Bs and are the ones that name a
; symbol. That direction is deliberate and not a preference - a tool that
; re-assembles this kernel for a symbol map (tools/os88sym.py) passes no
; defines, so whatever the source does with NONE has to be what `make` builds,
; or every symbol lookup in the tree refuses a kernel that is perfectly fine.
%ifnmacro SKIPAL1 0             ; kernel.asm's skip byte, for an includer that
%macro SKIPAL1 0                ; is not the kernel (dostools/os88cz.asm):
    db 0xB0                     ; mov al, imm8 over the next byte, AL only
%endmacro
%endif
%ifndef LZ_HAVE_LZ4
  %ifndef LZ_HAVE_LZB
    %define LZ_HAVE_LZ4         ; neither asked for: BOTH, and the dispatch
    %define LZ_HAVE_LZB         ; between them, which is what ships
  %endif
%endif

section .cold

; -----------------------------------------------------------------------------
; lz_decomp_x - expand one compressed block
;
; in:  DS:SI = the compressed bytes, T word first
;      ES:DI = the destination. ES:0 .. DI-1 is a PRESET DICTIONARY (SPEC.md
;              20.13.3, 20.12.7.7): the offset bound below is against DI, so it
;              reads "no match may reach back below ES:0" - "no further than we
;              have produced" when DI = 0, which is every caller but the
;              dictionary's, and those DI bytes behind the first one written
;              otherwise. A FILTERED stream is decoded with DI = 0 (the
;              inverse below runs over ES:0 .. the end).
;      CX    = compressed bytes, 1..0xFFFF - and AH:CX, 24 bits, when AL
;              bit 7 is set (SPEC.md 20.13.3). Without the bit AH is NOT an
;              input: this is the published cell's door, and a caller written
;              before the input could cross never had to say anything in it
;      BX:DX = the EXACT expected output length, 32 bits (not a capacity:
;              every caller knows it - the loader from `image`, a part from its
;              table row, a file from its own header - and a stream that
;              produces a different number is a corrupt one)
;      AL    = LZ_LZ4 or LZ_LZB, | 0x80 for the 24-bit length
; out: CF=0 and ES:DI is one past the last byte written. CF=1 = refused, and
;      nothing past the declared length was written.
; clobbers: AX BX CX DX SI DI and the flags. DS and ES come back the caller's.
;
; lz_decomp_big - the same, with AH:CX = the compressed bytes, 24 bits
;      (SPEC.md 20.14.5.1) and no bit 7. The kernel's own file read is its
;      one caller.
; -----------------------------------------------------------------------------
; **BOTH SIDES CROSS 64KB NOW, AND THE HOT PATH PAYS FOR NEITHER** (SPEC.md
; 20.14.5, 20.14.5.1). The output has to: BEVERLY.MOD is 116,085 bytes, and
; splitting the stream into segment-sized blocks would have cost 18,766 of the
; 42,169 bytes compression saves it, because a MOD's sample data matches back
; tens of KB into itself.
;
; The INPUT used to stop at one segment, because the tail bound is the hottest
; compare here and it is a 16-bit offset. It still is. What changed is what the
; bound MEANS: LZ_F_TSI is a CHECKPOINT - the tail's offset from the current DS
; when the tail is within 32KB of it, and LZ_CHK when it is not - and SI
; reaching it goes to the arm's end path, which was already out of line. There
; lz_at moves DS up 32KB, re-arms the checkpoint, and sends the arm back round
; if the tail is still ahead. So a 100KB stream takes that detour three times
; and a 20KB one takes it only at its tail, exactly where it used to stop.
;
; The frame carries the tail as K:R - K the 32KB slides still to go before the
; tail is in reach, R its offset once it is - which is the 24-bit offset from
; DS shifted once at the entry, and is what makes a slide a `dec` and the
; re-arm one compare (SPEC.md 20.14.5.1).

; **AND LZ4 CROSSES TOO, IN 16KB PIECES** (SPEC.md 20.14.5.2). Its literal
; runs go through lz_copy, whose slow arm bumps DS by 64KB when SI wraps, and a
; bump there would leave the checkpoint describing a segment nobody is reading.
; So no legitimate run is allowed to wrap: a run under 16KB fits the 32KB
; budget above the checkpoint, and a longer one - which can only arrive through
; the extension bytes, so a short run never meets the test - is copied 16KB at a
; time with lz_at between the pieces. A run past 0xFFFF cannot be counted in CX
; at all, and os88lz refuses to write one (SPEC.md 20.14.5.3).
;
; The locals are PUSHED rather than carved with `sub sp`, and the frame is
; unwound with one `lea sp, [bp+N]` rather than `mov sp, bp` - `lea` writes no
; flag, so the answer's CF rides through it (it was `add sp` between `lahf` and
; `sahf` until kernel size pass 21) - so the routine is balanced on every path
; and tools/stkbalance.py, which reads that `lea` as `add sp, N`, can walk it.
LZ_F_TSI    equ 0               ; the frame, once BP is set: the source
                                ; checkpoint, the ONLY source bound the arms
                                ; test - R when K is 0, LZ_CHK when it is not...
LZ_F_BUMP   equ 2               ; ...nonzero once the destination has crossed
                                ; a 64KB boundary, which is exactly the moment
                                ; "produced" passes what a 16-bit match offset
                                ; can reach - so the offset bound stops being a
                                ; compare at all (SPEC.md 20.14.5)...
LZ_F_R      equ 4               ; ...R, the tail's offset once it is in reach...
LZ_F_FMT    equ 6               ; ...the format, with LZ_FILT if the stream
LZ_F_K      equ 7               ; was filtered, and K, a BYTE: 32KB slides
                                ; to go...
LZ_F_T      equ 8               ; ...the tail's length...
LZ_F_REM    equ 10              ; ...and the output bytes still to produce, 32
%ifdef KHP_LZ
LZ_F_REMH   equ 12              ; bits...
LZ_F_D0     equ 14              ; ...and LZ4'S FAST PATH's (lz_lz4, lz_arm):
                                ; DI when REM was last exact. Between two
                                ; syncs REM is LAZY - what was produced since
                                ; is DI - D0, which no copy in the fast path
                                ; can wrap, every one that would going the
                                ; slow way round (kernel hot-paths pass 1)
LZ_F_SIZE   equ 16              ; the whole frame, for the unwind
%ifdef FPG_FEEDS
LZ_F_PSI    equ 16              ; ABOVE it, pushed at the entry before the
                                ; header is read: the source offset the
                                ; last report reached (SPEC.md 12.8.12) -
                                ; a FED frame's only, and dropped by .ret
%endif
%if LZ_F_SIZE != 16
  %error "lz_decomp_big unwinds the frame with a literal `lea sp, [bp+16]` (tools/stkbalance.py reads it)"
%endif
%else
LZ_F_REMH   equ 12              ; bits
%ifdef FPG_FEEDS
LZ_F_PSI    equ 14              ; ABOVE the seven words, as above
%endif
%endif

LZ_CHK      equ 0x8000          ; the checkpoint while the tail is further:
                                ; SI is under 32KB after every slide, so the
                                ; 32KB above it is the most one stretch between
                                ; two tests may read. An LZB symbol reads ten
                                ; bytes at most, a legitimate LZ4 run never
                                ; passes its own tail, and a hostile stream
                                ; that reads further reads - it never writes

lz_decomp_x:
    test al, al                 ; the published door: AL bit 7 says AH is the
    js .big                     ; input's high byte (an older kernel refuses
    cbw                         ; the bit as an unknown format); without it,
.big:                           ; under 64KB as it was (AL < 80h: cbw is mov ah, 0)
    and al, ~LZ_BIG & 0xFF
lz_decomp_big:
    push ds                     ; both segments are the caller's and both come
    push bp                     ; back: the match copies below swap DS to ES
%ifdef FPG_FEEDS
    push si                     ; LZ_F_PSI: the stream's first byte, so the
%endif                          ; reports add up to AH:CX, header and all
    cld
%ifdef KERN_MEGA
    push ax                     ; kern_mega: an OUTPUT in a pool selector - an
    mov ax, es                  ; OS88_HIGHMEM claim or an OS88_HIGH region,
    test al, 4                  ; 64KB at most and with no segment beyond it -
    jz .esok                    ; takes 64KB at most. More is refused here
    cmp ax, MEGA_LDT_FREE0 * 8  ; rather than bumped onto conventional memory
    jb .esok                    ; at 0FFF0h, which is what lz_dbump would make
    cmp bx, 1                   ; of the selector (KERN-MEGA-PLAN 13.6)
    jb .esok
    ja .esbig
    or dx, dx
    jz .esok
.esbig:                         ; ...BUT ONLY ABOVE 1MB: an LDT selector over
    call COLD_SEG:mega_s2segc   ; CONVENTIONAL memory has a segment, and
    inc ax                      ; lz_dbump bumps it as one - a parts carve or
    jnz .esok                   ; a fetch past 64KB, which is always
    pop ax                      ; conventional (SPEC.md 20.12.15). 0xFFFF,
    jmp .early                  ; no segment, is the refusal; (near: the
                                ; huge read's test below)
.esok:
    pop ax
%endif
    cmp al, LZ_LZB
    ja .early                   ; neither format (the dispatch below is left
                                ; one of two, and needs no refusal of its own
                                ; in the build that carries both)
%ifdef KERN_MEGA
    cmp byte [ss:mega_pm], 0    ; THE FILE LAYER'S HUGE READ (LZ_HZ above):
    je .nhz                     ; ES is the output it named, and the name is
    mov bp, es                  ; spent here, so one decode has it. BP is
    cmp bp, [ss:mega_hzes]      ; scratch until the frame. ES is MEGA_SEL_ODD,
    jne .nhz                    ; a GDT scratch, so the 64KB test above
    mov word [ss:mega_hzes], 0  ; passed it as it passes the segment arm's
    or al, LZ_HZ
.nhz:
%endif
    mov bp, cx                  ; AH:BP = the length (BP is scratch until the
    add bp, si                  ; frame: .early pops the caller's back)...
    adc ah, 0                   ; ...and now the stream's END, from DS:0
    xchg ax, cx                 ; (AL the format and AH the end's high byte,
    lodsw                       ; out of lodsw's way) T: how much of the
    cmp ax, LZ_ESC              ; output is stored raw - unless it is the
    jne .noesc                  ; FILTER'S ESCAPE (SPEC.md 20.13.9, and
    test bx, bx                 ; only under 64KB of output, as every
    jnz .noesc                  ; filtered stream is - 20.13.9.4): then
    inc cx                      ; the format byte remembers it - CL is 0 or
    inc cx                      ; 1, so +2 is | LZ_FILT and a byte under the
    lodsw                       ; `or` - and the real T is the next word,
.noesc:                         ; everything below the plain stream's, SI
                                ; two bytes on
    xchg ax, cx                 ; ...T in CX
    sub bp, cx
    sbb ah, 0                   ; AH:BP = where the tail BEGINS
    jc .early                   ; a tail longer than the stream
    jnz .far
    cmp bp, si
    jb .early                   ; ...or one that begins inside its own T word
.far:
%ifdef KHP_LZ
    push di                     ; LZ_F_D0 = DI, which lz_lz4's lz_arm sets
                                ; again and lz_lzb never reads
%endif
    push bx                     ; LZ_F_REMH: the expected output, high...
    push dx                     ; LZ_F_REM: ...and low
    push cx                     ; LZ_F_T
    shl bp, 1                   ; the tail's 24 bits, shifted once: AH = K,
    rcl ah, 1                   ; the 32KB slides to go (under 1MB of input,
    shr bp, 1                   ; so a byte), and BP = R, the rest
    push ax                     ; LZ_F_K, in the high byte
    push bp                     ; LZ_F_R
    xor bp, bp                  ; (BP is spent: R is on the stack, and DI may
                                ; be a dictionary's length, not 0)
    push bp                     ; LZ_F_BUMP = 0 - nothing has crossed yet
    push bp                     ; LZ_F_TSI = 0, so the first symbol goes
    mov bp, sp                  ; straight to lz_at and the checkpoint is armed
                                ; there. AL is the format, and BP the frame -
                                ; SS, not DS, which is its point
%ifdef FPG_FEEDS
    cmp word [bp+LZ_F_PSI+6], lzf_decompc.r ; THE CELL'S decode (its own far
    jne .nf                     ; entry: the kernel's never feed) may FEED -
    or byte [bp+LZ_F_FMT], LZ_FED ; until its first report, at the first
.nf:                            ; symbol, finds none live (lz_at)
%endif
    ; EVERY BUILD CHECKS AL, including the single-format ones. The cell exists
    ; in both kernels and is never %ifdef'd - SPEC.md 20.8 rule 4: a slot that
    ; is present in one build and absent in another is an ABI that depends on a
    ; knob - so a build that does not carry a format must REFUSE it rather than
    ; run the one it does have on it. The first version fell through.
    test al, LZ_LZB             ; (a BIT, because LZ_FILT may sit beside it)
%ifdef LZ_HAVE_LZB
  %ifdef LZ_HAVE_LZ4
    jnz .lzb
    call lz_lz4
    jmp short .out
.lzb:
  %else
    jz .refuse                  ; ...the one this build does not carry
  %endif
    call lz_lzb
%else
    jnz .refuse                 ; ...the one this build does not carry
    call lz_lz4
%endif
%ifndef LZ_HAVE_LZ4
  %define LZ_ONE_FORMAT
%endif
%ifndef LZ_HAVE_LZB
  %define LZ_ONE_FORMAT
%endif
%ifdef LZ_ONE_FORMAT
    jmp short .out
.refuse:
    stc
%endif
.out:
    ; THE FILTER'S INVERSE (SPEC.md 20.13.9), over the whole output once the
    ; stream is out - which is what makes it safe in place: nothing reads the
    ; packed bytes any more. Every `E8` at a position p with two bytes after
    ; it is a near call whose operand the encoder made ABSOLUTE, `rel + p +
    ; 3`; this takes `p + 3` back off, which with SCASW's DI one past the
    ; operand is `sub [es:di-2], di`, and steps over the operand as the
    ; encoder did. `repne scasb` is the scan, which is why it is E8 alone:
    ; one byte value is the one an 8088 can look for at 15 cycles a byte.
    ; The output is under 64KB by the encoder's rule, so ES:0 is its start;
    ; a hostile stream that crossed a segment and set the escape has its
    ; LAST segment rewritten, which is wrong bytes inside its own output and
    ; nothing outside it.
    jc .fin                     ; refused: nothing to undo
%ifdef FPG_FEEDS
    test byte [bp+LZ_F_FMT], LZ_FED
    jz .nr
    mov ax, [bp+LZ_F_T]         ; the raw tail, the last bytes not reported:
    call KERNEL_SEG:fpg_lzfeed  ; lz_at's last report reached its start
.nr:                            ; (CF = 0 kept: fpg_lzfeed keeps the flags
%endif                          ; but ZF, and `test` cleared CF)
    test byte [bp+LZ_F_FMT], LZ_FILT
    jz .fin
    LZ_UNE8                     ; (lzfilt.inc)
    clc                         ; ...whose last compare leaves CF anything
.fin:
%ifdef KHP_LZ
    lea sp, [bp+16]             ; drop the eight locals, and NO flag moves:
                                ; the CF the arm answered rides through. BP
                                ; is the frame on every way here - .out reads
                                ; it, and every arm's exit re-derives it
                                ; (lz_fsync) - so this is SP's own value plus
                                ; the frame, where `lahf / add sp, 16 / sahf`
                                ; carried the flags round the `add`: two
                                ; bytes and ~8 clocks less (kernel size pass
                                ; 21). A literal: tools/stkbalance.py reads
                                ; `lea sp, [bp+N]` as `add sp, N`, and
                                ; LZ_F_SIZE is asserted equal to it
%else
    lea sp, [bp+14]             ; drop the seven locals, the same way: BP is
                                ; never moved by this arm's bodies at all
                                ; (a literal: tools/stkbalance.py reads it)
%endif
    SKIPAL1                     ; mov al, imm8 over the stc: no flag written,
.early:                         ; and AX is this routine's to clobber (pass 15)                         ; refused before the frame was built
    stc
.ret:
%ifdef FPG_FEEDS
    pop bp                      ; LZ_F_PSI, dropped (pop leaves the flags)
%endif
    pop bp
    pop ds
    ret

; -----------------------------------------------------------------------------
; lz_at - the source reached its checkpoint: slide DS up and re-arm it
;         (module internal; both arms' end paths, and between the pieces
;         of a long LZ4 literal run, which ignores the flags)
; out: the flags of `cmp si, [bp+LZ_F_TSI]` against the re-armed checkpoint -
;      BELOW = more symbols, EQUAL = the tail, ABOVE = the stream ran past its
;      own tail
; clobbers: AX, SI and DS (the same address, slid), flags - AX is dead at all
;      three callers
;
; The slide is a FIXED 32KB while SI is in the top half, and SI is under 32KB
; after one, so it is never taken twice. A slide with K already 0 is a stream
; past its own tail and needs no branch of its own: K goes to 255, the tail is
; never reached, and the stream runs out of declared output first, which
; lz_take refuses.
; -----------------------------------------------------------------------------
lz_at:
%ifdef FPG_FEEDS
    test byte [bp+LZ_F_FMT], LZ_FED
    jz .nf                      ; a FED frame reports the source since the
    mov ax, si                  ; last checkpoint, before any slide - both
    sub ax, [bp+LZ_F_PSI]       ; offsets from the same DS (SPEC.md 12.8.12)
    call KERNEL_SEG:fpg_lzfeed  ; ZF = 1: no operation feeds, so this
    jnz .nf                     ; frame reports no more and its checkpoint
    and byte [bp+LZ_F_FMT], ~LZ_FED & 0FFh ; stays where it always was
.nf:
%endif
    or si, si
    jns .arm                    ; SI in the low half: nothing to slide
    and si, 0x7FFF
    mov ax, ds
%ifdef KERN_MEGA
    push dx                     ; kern_mega: in protected mode EVERY selector
    mov dx, 0x0800              ; slides by its descriptor, not by arithmetic
    call lz_slide               ; (the sum in real mode; by X in a huge read)
    pop dx
%else
    add ax, 0x0800              ; 32KB is 2,048 paragraphs
%endif
    mov ds, ax
    dec byte [bp+LZ_F_K]
.arm:
    mov ax, LZ_CHK
    cmp byte [bp+LZ_F_K], 0
    jne .set                    ; the tail is 32KB or more away...
    mov ax, [bp+LZ_F_R]         ; ...or here: its own offset, exactly
.set:
%ifdef FPG_FEEDS
    test byte [bp+LZ_F_FMT], LZ_FED
    jz .nc
    mov [bp+LZ_F_PSI], si       ; reported to here; and the checkpoint no
    push si                     ; further than LZ_FEEDN on (SI < 8000h after
    add si, LZ_FEEDN            ; any slide, so the sum cannot wrap). The
    cmp ax, si                  ; tail, when nearer, stays the checkpoint:
    jb .ck                      ; EQUAL still means the tail and nothing else
    xchg ax, si
.ck:
    pop si
.nc:
%endif
    mov [bp+LZ_F_TSI], ax
    cmp si, ax
    ret

; -----------------------------------------------------------------------------
; lz_take - claim CX bytes of the declared output (module-internal)
; out: CF=1 = there are not that many left, and nothing has been written
; clobbers: the flags only
;
; The 32-bit form of what used to be `DI + CX against the end`, and it replaces
; that test rather than adding to it: the end cannot be an offset once the
; output crosses a segment, so what is tracked is what is LEFT.
; -----------------------------------------------------------------------------
lz_take:
    sub [bp+LZ_F_REM], cx
    sbb word [bp+LZ_F_REMH], 0
    ret                         ; CF is the answer, and `ret` leaves it alone

; -----------------------------------------------------------------------------
; lz_copy - CX bytes from DS:SI to ES:DI, which lz_take has already claimed
;           (module-internal)
; out: CX = 0, SI/DI advanced, and ES or DS bumped if the copy left its segment
; clobbers: AX, CX, SI, DI, DS, ES, flags
;
; The fast path is the two carries and a `rep movsb`; a copy that would leave
; either segment goes byte by byte through lz_cross instead, which is ONCE PER
; 64KB OF OUTPUT and so is not worth an instruction of the fast path. It is
; every copy the arms make: a literal run, a match, the tail.
; -----------------------------------------------------------------------------
lz_copy:
    mov ax, di
    add ax, cx
    jc lz_cross                 ; the destination would wrap...
    mov ax, si
    add ax, cx
    jc lz_cross                 ; ...or the source would
    rep movsb
    ret

; lz_cross - the same copy, a byte at a time, bumping a segment as its offset
;            wraps (module-internal; lz_copy's slow arm)
;
; A byte loop and not the four-way minimum it used to be: the straddling
; symbol is one symbol per 64KB of output, so what this costs is a few
; hundred cycles once per segment against sixty bytes of kernel for ever.
lz_cross:
    jcxz .done
.b:
    movsb
    or di, di
    jnz .nod
    call lz_dbump               ; the destination landed exactly on the
.nod:                           ; boundary
    or si, si
    jnz .nos
    mov ax, ds                  ; ...and so did the source: 64KB on is 4,096
%ifdef KERN_MEGA
    push dx                     ; paragraphs (a descriptor's, in protected
    mov dx, 0x1000              ; mode: mega_slidec)
    call lz_slide
    pop dx
%else
    add ax, 0x1000              ; paragraphs
%endif
    mov ds, ax
.nos:
    loop .b
.done:
    ret

; lz_dbump - the destination has crossed into the next segment (module
;            internal; lz_cross and LZB's literal share it)
; clobbers: AX
lz_dbump:
    mov ax, es
%ifdef KERN_MEGA
    test byte [bp+LZ_F_FMT], LZ_HZ
    jz .seg                     ; a huge read: the next 64KB of X, aimed by
    call mega_hzbump            ; its map (mega_hzbump)
    jmp short .set
.seg:
    call COLD_SEG:mega_s2segc   ; kern_mega: ES is a selector - the segment it
    inc ax                      ; stands for, 64KB on, and a selector for THAT,
    jz .stay                    ; which may be the scratch one (mega.inc). A
    add ax, 0x1000 - 1          ; base above 1MB has no segment and keeps ES:
                                ; (0FFFFh by `inc / jz`, the +1 folded into
                                ; the add: size pass vsp1, -1)
    call COLD_SEG:mega_oddsegc  ; the entry let exactly 64KB in, and its last
.set:
    mov es, ax                  ; byte is what wraps DI here
.stay:
    inc byte [bp+LZ_F_BUMP]
    ret
%else
    add ax, 0x1000
%endif
    mov es, ax
    inc byte [bp+LZ_F_BUMP]     ; ...and the match-offset bound stops being a
    ret                         ; compare from here on (LZ_F_BUMP): a count of
                                ; 64KB boundaries, which cannot reach 256

%ifdef KERN_MEGA
; lz_slide / lz_back / lz_bkaim - kern_mega's three segment motions, asked of
; mega_slidec / mega_backf / mega_bkaimf as they always were, or of mega_hz*'s
; when the frame says LZ_HZ (MEGA-HUGE-PLAN F4). AX = the selector (DX the
; paragraphs, for the slide) -> AX = the one to load; BP = the frame
lz_slide:
    test byte [bp+LZ_F_FMT], LZ_HZ
    jnz .hz
    call COLD_SEG:mega_slidec
    ret
.hz:
    jmp mega_hzslide
lz_back:
    test byte [bp+LZ_F_FMT], LZ_HZ
    jnz .hz
    call COLD_SEG:mega_backf
    ret
.hz:
    jmp mega_hzback
lz_bkaim:
    test byte [bp+LZ_F_FMT], LZ_HZ
    jnz .hz
    call COLD_SEG:mega_bkaimf
    ret
.hz:
    jmp mega_hzbkaim
%endif

; -----------------------------------------------------------------------------
; lz_match - copy a match of CX bytes from AX bytes back (module-internal)
; in:  AX = the offset, CX = the length; neither yet checked
; out: CF=0 done; CF=1 refused - a zero offset, one reaching below the
;      caller's buffer, or a length past the declared output
; clobbers: AX, CX, flags
;
; A match reads what has already been written, so DS becomes ES for the copy -
; and the borrow out of `DI - offset` says the source is one segment DOWN,
; where SI has already wrapped to exactly the right offset (SPEC.md 20.14.5).
; -----------------------------------------------------------------------------
lz_match:
    or ax, ax
    jz .bad                     ; offset 0 would copy from itself for ever
    cmp ax, di
    jbe .inrange                ; ...and one past what we have produced would
                                ; read BELOW the region base, which
                                ; mem_claim_hi makes a resident package's code
                                ; (SPEC.md 50.3). Once the output has crossed
    cmp word [bp+LZ_F_BUMP], 0  ; 64KB, DI is no longer that count and the
    je .bad                     ; flag is - and every 16-bit offset is inside
.inrange:                       ; the output by construction
    call lz_take
    jc .bad
    push si
    push ds
    mov si, di
    sub si, ax
    push es
    pop ds
    jnc .go                     ; `pop` leaves the flags alone
    mov ax, ds                  ; 64KB back is exactly 4,096 paragraphs, so
%ifdef KERN_MEGA                ; the wrapped SI needs no arithmetic of its own
    call lz_back                ; (a third scratch in protected mode)
%else
    sub ax, 0x1000
%endif
    mov ds, ax
.go:
%ifdef KERN_MEGA
    mov ax, ds                  ; kern_mega: a source on the ODD scratch
    cmp ax, MEGA_SEL_ODD        ; (which the output's bump re-aims) or one
    je .bk                      ; that will slide (which would re-aim SLD,
    mov ax, si                  ; the INPUT this match has on the stack) is
    add ax, cx                  ; read through MEGA_SEL_BACK instead, which
    jnc .go2                    ; nothing else moves (mega_bkaimf)
    mov ax, ds
.bk:
    call lz_bkaim
    mov ds, ax
.go2:
%endif
    call lz_copy                ; ...which leaves CF clear on every path: the
    pop ds                      ; two carries it tests are the last flags it
    pop si                      ; writes, and neither can be set here
    ret
.bad:
    stc
    ret

%ifdef LZ_HAVE_LZ4
; -----------------------------------------------------------------------------
; lz_lz4 - the LZ4 block format, bounded on both pointers.
%ifdef KHP_LZ
;
; **THE PLAIN SYMBOL IS ONE STRAIGHT LINE, AND ITS BOUNDS ARE THE SAME ONES**
; (kernel hot-paths pass 1). Every check lz_take, lz_copy and lz_match make
; is made here, in the same order, against the same quantities - but inline,
; where they were six near calls a symbol (lz_take twice, lz_copy twice,
; lz_len, lz_match), each read-modify-writing a 32-bit count on the stack.
; MEASURED on MartyPC's 5150: Note Pad's 1,252 symbols cost ~1,040 cycles of
; overhead each, and the decode was 405 ms of its launch.
;
; On an 8088 a straight line like this is BUS-bound - four cycles a byte of
; code, and eight a word of data - so what it keeps in registers is chosen
; to take memory operands out of it: BP is the source CHECKPOINT (the frame
; is two bytes above SP throughout - the arm pushes nothing it does not pop
; - and lz_fsync finds it for the slow paths), DX is the BUDGET, BL the
; token's match nibble, and CH is 0 at
; every token
; (a `rep movsb` ends with CX = 0, and so does lz_copy), so a length is
; `mov cl, ...` with no extension.
;
; What makes the inline take ONE subtract is the budget, lz_arm's
; min(REM, FFFFh - DI): "CX more bytes fit what was declared AND stay in this
; segment" is exactly CX <= DX, and the count itself is not touched - lz_sync
; settles it from DI before anything that reads it. A take the budget refuses
; goes the old way round, through lz_take, lz_copy and lz_match, which are
; unchanged - they refuse it there, or carry it across the segment - and
; lz_arm re-derives the budget after each. So every refusal is the one the
; old code made at the same symbol, and every byte written is the same byte.
;
; Neither pointer can wrap in a fast copy. The DESTINATION by the carry test.
; The SOURCE of a literal because SI is under the checkpoint <= 32KB at the
; token, a literal run here is under 16KB (.litx sends a longer one round in
; pieces), and a token's extension bytes are under 70: under 49KB in all. The
; source of a match because it is DI - offset with no borrow, under DI. And
; with no wrap there is no segment bump or slide, which is what makes the
; inline match right on kern_mega too: lz_match's MEGA_SEL_BACK detour is for
; a copy that bumps the ODD scratch or slides its source, and this one does
; neither.
%endif
%ifdef KHP_LZ
;
; **KHP_LZ's END PATH AND THE TAIL ARE ABOVE THE ENTRY** (lz_l4end, kernel
; size pass 21), so that one falls into the other. Below the loop the end path
; was out of a byte's reach of both its jumps - `jae .end` at the top of every
; token, which NASM spelt `jb $+5 / jmp near` and so paid a TAKEN jump (16
; clocks) on every token that was not the end, and its own `jb .fast` back -
; and the LZB arm's `jmp lz_tail` was already near. Up here the token's test is
; a short `jae` NOT taken (4 clocks), both jumps are two bytes, the refusal is
; lz_match's `stc / ret` beside it, and the end falls into the tail: -6 bytes,
; ~12 clocks a token faster. The other arm keeps its end and its tail BELOW
; the loop, where the LZB arm's `jmp lz_tail` is two bytes: the tail is written
; twice, once for each arm, and exactly one of the two is assembled.
; -----------------------------------------------------------------------------
lz_l4end:
    call lz_fsync               ; REM exact: lz_tail reads it, and a checkpoint
                                ; re-arms the budget from it
    call lz_at                  ; a CHECKPOINT, or the tail (SPEC.md 20.14.5.1)
    jb lz_lz4.fast              ; ...more source beyond it: go round
    jne lz_match.bad            ; SI is PAST the tail: a length ran off the end
                                ; ...and SI AT it falls into lz_tail, BP the
                                ; frame, which lz_decomp_big reads
; lz_tail, KHP_LZ's copy: the other arm's, below lz_lz4, is the one documented
lz_tail:
    mov cx, [bp+LZ_F_T]
    call lz_take
    jc .out                     ; ...with CF already the answer
    call lz_copy
    mov ax, [bp+LZ_F_REM]       ; a stream that ends short of the image is a
    or ax, [bp+LZ_F_REMH]       ; truncated file, not a package - and `neg`
    neg ax                      ; sets CF exactly when what is left is not 0
.out:
    ret

%endif                          ; KHP_LZ (and its copy of lz_tail)
%endif                          ; LZ_HAVE_LZ4

%ifdef LZ_HAVE_LZ4
; -----------------------------------------------------------------------------
lz_lz4:
%ifdef KHP_LZ
    xor cx, cx                  ; CH = 0, the loop's invariant
    call lz_arm                 ; DX = the budget (D0 = DI)
.fast:
    mov bp, [bp+LZ_F_TSI]       ; BP = the checkpoint, until a slow path
%endif
.seq:
%ifdef KHP_LZ
    cmp si, bp                  ; the symbols end where the tail begins, and a
    jae lz_l4end                ; stream that ran PAST that point is refused -
%else
    cmp si, [bp+LZ_F_TSI]       ; the symbols end where the tail begins, and a
    jae .end                    ; stream that ran PAST that point is refused -
%endif
%ifdef KHP_LZ
                                ; lz_at's own compare says which, below
%else
                                ; the compare's own flags say which, below
%endif
    lodsb                       ; the token: literal length in the high nibble,
%ifdef KHP_LZ
    mov bl, al                  ; match length - 4 in the low one
    and bl, 0x0F
%else
    mov dl, al                  ; match length - 4 in the low one
%endif
    mov cl, 4
    shr al, cl
%ifdef KHP_LZ
    mov cl, al                  ; CX = the literal run (CH = 0)
    cmp al, 15                  ; a run of 16KB or more can only arrive
    je .litx                    ; through the extension bytes, so that is
                                ; where it is caught, and a short one pays
.lit:                           ; nothing. THE TAKE, inline, off the budget -
    sub dx, cx                  ; which CX = 0 always passes, moving nothing
    jb .lslow                   ; ...past what was declared, or past the
    rep movsb                   ; segment's end: lz_take and lz_copy decide
%else
    cbw                         ; lz_len's body, inline for the literal: a run
    mov cx, ax                  ; of 16KB or more can only arrive through the
    cmp al, 15                  ; extension bytes, so that is where it is
    je .litx                    ; caught, and a short run pays nothing
.lit:
    jcxz .nolit
    call lz_take                ; the literals may not run past what was
    jc .bad                     ; declared, and this is where that is decided
    call lz_copy
%endif
.nolit:
    lodsw                       ; the match offset...
%ifdef KHP_LZ
    mov cl, bl                  ; ...its length (CH = 0 again, after the rep)
    cmp cl, 15
    je .mx
.mlen:
%else
    mov bx, ax
    mov al, dl
    and al, 0x0F
    call lz_len                 ; ...its length...
%endif
    add cx, 4
%ifdef KHP_LZ
    dec ax                      ; ...and lz_match's checks, in its order: a
    cmp ax, di                  ; ZERO offset wraps to FFFFh here and one
    jae .mslow                  ; reaching below DI is past it, and both go to
                                ; lz_match, which refuses or reaches down a
    sub dx, cx                  ; segment as it always did; then the take,
    jb .mslow                   ; which lz_match refuses or crosses
    push ds
    xchg ax, si                 ; AX = the source's place, SI = offset - 1
    neg si
    add si, di
    dec si                      ; SI = DI - offset, with no borrow: AX < DI
    push es
    pop ds                      ; a match reads what has already been written
    rep movsb
    pop ds
    xchg ax, si
    jmp short .seq
.mx:
    xchg ax, bx                 ; AL = 15 for lz_len (BL is spent), whose
    call lz_len                 ; cbw is the AH = 0 .x wants
    xchg ax, bx                 ; ...and the offset back
    jmp short .mlen
.mslow:                         ; THE OLD WAY ROUND, with REM settled first
    inc ax                      ; the offset itself
    call lz_fsync
    call lz_match
    jc .bad
.rearm:
    call lz_arm                 ; ...and the budget again from where DI landed
    jmp short .fast
.lslow:
    call lz_fsync
    call lz_take
    jc .bad
    call lz_copy
.lrearm:
    call lz_arm
    mov bp, [bp+LZ_F_TSI]
    jmp short .nolit
%else
    mov ax, bx
    call lz_match               ; ...and the copy, bounded on both
    jnc .seq
%endif
.bad:                           ; CF = 1 on every way in: each is a `jc`, or
    ret                         ; the fall from lz_match's - the CF = 0
                                ; refusal past the tail goes to lz_match's own
                                ; `stc / ret` (kernel size pass 21, -1)
.litx:
%ifdef KHP_LZ
    call lz_len                 ; AL = 15: lz_len's cbw, then the extension
%else                           ; bytes as .x reads them
    call lz_len.x               ; the extension bytes, as lz_len reads them
%endif
    cmp ch, 0x40
    jb .lit                     ; under 16KB: the 32KB budget above the
%ifdef KHP_LZ
    call lz_fsync               ; checkpoint covers it. Over: claimed whole,
                                ; then copied 16KB at a time with the source
    call lz_take                ; slid between pieces, so SI never wraps
    jc .bad
    mov dx, cx                  ; (DX is the budget's: .lrearm re-derives it)
%else
    call lz_take                ; checkpoint covers it. Over: claimed whole,
    jc .bad                     ; then copied 16KB at a time with the source
    mov bx, cx                  ; slid between pieces, so SI never wraps
%endif
.piece:
    mov cx, 0x4000
%ifdef KHP_LZ
    cmp dx, cx
%else
    cmp bx, cx
%endif
    jae .full
%ifdef KHP_LZ
    mov cx, dx
%else
    mov cx, bx
%endif
.full:
%ifdef KHP_LZ
    sub dx, cx
%else
    sub bx, cx
%endif
    call lz_copy
    call lz_at                  ; slide DS if SI reached the top half, re-arm
%ifdef KHP_LZ
    or dx, dx
%else
    or bx, bx
%endif
    jnz .piece
%ifdef KHP_LZ
    jmp short .lrearm
%else
    jmp short .nolit
%endif
%ifndef KHP_LZ                 ; (KHP_LZ's is lz_l4end, above the entry)
.end:
    call lz_at                  ; a CHECKPOINT, or the tail (SPEC.md 20.14.5.1)
    jb .seq                     ; ...more source beyond it: go round
    jne lz_match.bad            ; SI is PAST the tail: a length ran off the end
                                ; (lz_match's `stc / ret`, in reach, so this
                                ; arm's .bad is a bare `ret` - pass 21, -1)
                                ; ...and SI AT it falls into lz_tail below
%endif
%endif                          ; LZ_HAVE_LZ4

; KHP_LZ's arm has its copy of lz_tail above lz_lz4 - unless it carries no LZ4
; arm at all, when this one is the only one
%ifdef KHP_LZ
 %ifndef LZ_HAVE_LZ4
  %define LZ_TAIL_HERE
 %endif
%else
 %define LZ_TAIL_HERE
%endif
%ifdef LZ_TAIL_HERE
; -----------------------------------------------------------------------------
; lz_tail - the raw tail, and the end of the stream (module-internal; the LZ4
;           arm falls into it and the LZB arm jumps, both with SI = LZ_F_TSI,
;           so its `ret` is the arm's)
; out: CF=0 = the stream produced exactly the declared length; CF=1 = a tail
;      past the declared output, or a stream that ended short of it
;
; The copy is `rep movsb` from the source's tail onto the output's - which in
; place is a copy of bytes onto themselves, the source having been placed
; exactly there (the module banner), and anywhere else a forward copy from
; higher to lower. Either way it is a bounded copy and nothing special. TWO
; COPIES, ONE ASSEMBLED (kernel size pass 21): KHP_LZ's sits under lz_l4end
; above lz_lz4, so its end falls into it; this one is where the other arm's
; end falls into it and the LZB arm's `jmp` is two bytes. Change both.
; -----------------------------------------------------------------------------
lz_tail:
    mov cx, [bp+LZ_F_T]
    call lz_take
    jc .out                     ; ...with CF already the answer
    call lz_copy
    mov ax, [bp+LZ_F_REM]       ; a stream that ends short of the image is a
    or ax, [bp+LZ_F_REMH]       ; truncated file, not a package - and `neg`
    neg ax                      ; sets CF exactly when what is left is not 0
.out:
    ret
%endif                          ; LZ_TAIL_HERE

%ifdef LZ_HAVE_LZ4
; lz_len - a token nibble AL, extended 255 at a time while it says 15 (module
;          internal; a match's nibble comes through here, and the literal's
;          enters at .x with CX and AH already set - lz_lz4's .litx. With
;          KHP_LZ both of lz_lz4's calls are a nibble of 15 with CX = 15
;          already, so they enter at the TOP and the body is `cbw` and .x)
; out: CX = the length
; clobbers: AX, CX
lz_len:
    cbw                         ; AH = 0: AL is a nibble, so its sign is 0 -
%ifndef KHP_LZ
    mov cx, ax                  ; one byte and a clock under `xor ah, ah`
    cmp al, 15
    jne .done
%endif                          ; KHP_LZ: both calls are a 15, CX = 15 set
.x:                             ; and the `cbw` here is theirs (size pass 18)
    lodsb                       ; AH stays 0: `lodsb` loads AL alone
    add cx, ax
    jc .sat                     ; past a word: no encoder writes one, and an
    cmp al, 255                 ; all-0xFF window would spin here for ever -
    je .x                       ; `lodsb` wraps SI and never slides DS, which
.done:                          ; the 24-bit door (bit 7) made reachable
    ret
.sat:
    sbb cx, cx                  ; CF=1: CX = 0xFFFF, the longest legal length,
    ret                         ; and lz_take bounds what follows
%endif

%ifdef LZ_HAVE_LZB
; -----------------------------------------------------------------------------
; lz_lzb - the bit-oriented format, bounded on both pointers.
;
; The tag byte lives in DL with a GUARD bit below it, so DL reaching zero is
; the refill signal and no register is spent on a counter - which matters,
%ifdef KHP_LZ
; because every register a bit reader holds is one `rep movsb` wants. A bit
; is `add dl, dl`, CF the bit; when that leaves DL zero the guard has gone
; out and the next byte comes in as `mov dl, [si] / inc si / adc dl, dl` -
; `inc` leaves CF alone, by design, so the guard shifted out above becomes
; the new low bit and CF is the byte's top bit.
;
; **THE BYTE PATH IS THE BUDGET'S, AS LZ4's IS** (kernel hot-paths pass 1):
; BP the checkpoint, BX the budget, a literal `sub bx, 1 / jb / movsb`, and a
; match inline with lz_match's checks in its order - lz_lz4's banner is the
; account, and the slow paths are the same ones. The refills are out of line:
; seven bits in eight do not refill, and on an 8088 the jump the old `jnz`
; took every time is 16 cycles where an untaken `jz` is 4.
%else
; because every register a bit reader holds is one `rep movsb` wants.
%endif
; -----------------------------------------------------------------------------
%ifndef KHP_LZ
%macro LZ_GETBIT 0
    add dl, dl
    jnz %%ok
    mov dl, [si]
    inc si                      ; `inc` leaves CF alone, by design, so the
    adc dl, dl                  ; guard shifted out above becomes the new low
%%ok:                           ; bit and CF is the byte's top bit
%endmacro

%endif
lz_lzb:
%ifdef KHP_LZ
    call lz_arm                 ; the budget (D0 = DI), as lz_lz4 has it -
    mov bx, dx                  ; but in BX, because DL is the tag byte
%endif
    mov dl, 0x80                ; the guard alone: the first read refills
%ifdef KHP_LZ
.fast:
    mov bp, [bp+LZ_F_TSI]       ; BP = the checkpoint, until a slow path
%endif
.loop:
%ifdef KHP_LZ
    cmp si, bp                  ; the tail bound, as LZ4's `.seq` reads it
%else
    cmp si, [bp+LZ_F_TSI]       ; the tail bound, as LZ4's `.seq` reads it
%endif
    jae .end
%ifdef KHP_LZ
    add dl, dl                  ; a bit, its refill out of line (above)
    jz .refill
.bit:
    jc .match
    sub bx, 1                   ; ONE LITERAL BYTE, off the budget (kernel
    jb .lslow                   ; hot-paths pass 1: lz_lz4's banner) - and
    movsb                       ; this is the path a byte of LZB is made of
    jmp short .loop
.match:
%else
    LZ_GETBIT
    jnc .lit
%endif
    call .gamma                 ; the match length
    mov cx, ax
    call .gamma                 ; (offset >> 8) + 2
    dec ax
    dec ax
    mov ah, al
    lodsb                       ; ...and its low byte: AX is the offset
%ifdef KHP_LZ
    dec ax                      ; lz_match's checks, in its order, inline as
    cmp ax, di                  ; lz_lz4 makes them: offset 0 wraps to FFFFh,
    jae .mslow                  ; one reaching below DI is past it,
    sub bx, cx                  ; and then the take
    jb .mslow
    push ds
    xchg ax, si                 ; AX = the source's place, SI = offset - 1
    neg si
    add si, di
    dec si                      ; SI = DI - offset, with no borrow
    push es
    pop ds                      ; a match reads what has already been written
    rep movsb
    pop ds
    xchg ax, si
    jmp short .loop
.mslow:                         ; THE OLD WAY ROUND, REM settled first. BL
    inc ax                      ; carries the tag across lz_sync and lz_arm,
    call .sync                  ; which spend DX, and the budget comes back
    call lz_match               ; into BX with the tag into DL in one xchg
    jc .bad
.rearm:
    call lz_arm
    xchg bx, dx
    jmp short .fast
.lslow:                         ; ...and THE ONE LITERAL BYTE the budget
    call .sync                  ; refused, the old way round too: lz_take
    mov cx, 1                   ; with CX = 1, then lz_copy, whose lz_cross
    call lz_take                ; is the `movsb` and the boundary's lz_dbump
    jc .bad                     ; this spelled out (SI cannot wrap at a
    call lz_copy                ; literal: it is under the checkpoint). Once
    jmp short .rearm            ; a segment, so the calls cost nothing a
                                ; user can see (kernel size pass 18). CX and
                                ; AX are free: a match loads both
.refill:
    mov dl, [si]
    inc si                      ; `inc` leaves CF alone: the guard shifted
    adc dl, dl                  ; out above becomes the new low bit, and CF
    jmp short .bit              ; is the byte's top bit
.bad:
    stc
    ret
%else
    call lz_match
    jnc .loop
.bad:
    stc
    ret
.lit:
    sub word [bp+LZ_F_REM], 1   ; lz_take's body, inline, for the one byte a
    sbb word [bp+LZ_F_REMH], 0  ; literal is here - LZB has no literal RUNS,
    jc .bad                     ; and this is the path 207 cycles a byte is
    movsb                       ; made of
    or di, di
    jnz .loop
    call lz_dbump               ; ...and one byte can land on the boundary too
    jmp short .loop
%endif
.end:
%ifdef KHP_LZ
    call .sync                  ; REM exact, for lz_tail
%endif
    call lz_at                  ; the checkpoint, as LZ4's `.end` reads it
%ifdef KHP_LZ
    jb .rearm
%else
    jb .loop
%endif
    jne .bad
%ifdef KHP_LZ
    jmp lz_tail                 ; ...with BP the frame
%else
    jmp lz_tail
%endif

.gamma:                         ; AX = the value, which is always >= 2
    mov ax, 1
.g:
%ifdef KHP_LZ
    add dl, dl                  ; two bits a round, each refill out of line
    jz .gr1
.g1:
%else
    LZ_GETBIT
%endif
    adc ax, ax
    jc .gsat                    ; a gamma past a word: lz_len's .sat, for the
%ifdef KHP_LZ
    add dl, dl                  ; same all-ones window
    jz .gr2
.g2:
%else
    LZ_GETBIT                   ; same all-ones window
%endif
    jc .g
    ret
%ifdef KHP_LZ
.gr1:
    mov dl, [si]
    inc si
    adc dl, dl
    jmp short .g1
.gr2:
    mov dl, [si]
    inc si
    adc dl, dl
    jmp short .g2
%endif
.gsat:
    sbb ax, ax                  ; CF=1: AX = 0xFFFF
    ret
%ifdef KHP_LZ
.sync:                          ; the tag into BL, then BP the frame and REM
    mov bl, dl                  ; settled: FALLS INTO lz_fsync, whose block
                                ; follows this arm for that (kernel size pass
                                ; 18)
%endif
%endif

%ifdef KHP_LZ

; -----------------------------------------------------------------------------
; lz_fsync - lz_sync with BP = the frame, for an arm's slow path
; lz_sync - settle the fast path's lazy count: REM -= DI - D0, then lz_arm
; lz_arm  - D0 = DI, and DX = the BUDGET: how many bytes may be written from
;           DI before either REM runs out or DI would leave its segment -
;           min(REM, FFFFh - DI) (module-internal: an arm's entry, its
;           slow paths and its end)
; in:  BP = the FRAME (an arm holds the checkpoint in BP between them)
; out: DX = the budget. clobbers: DX (the output), flags - nothing else, so
;      AX can carry a match offset and BL the token across them
;
; Valid only while nothing since D0 has wrapped DI, which is the fast path's
; whole contract (lz_lz4's banner): sync BEFORE a slow copy, which may wrap,
; and arm AFTER it - never sync after, or the copy lz_take already counted is
; counted twice. The count cannot go below zero: every take was within the
; budget, which is never more than REM.
; -----------------------------------------------------------------------------
lz_fsync:                       ; THE SLOW PATHS' WAY IN (kernel size pass 18):
    mov bp, sp                  ; an arm's slow path calls here with BP the
    add bp, 4                   ; checkpoint and the frame four bytes up - this
                                ; call's return on top of the arm's - and falls
                                ; into lz_sync. lz_lz4 calls it as it stands;
                                ; lz_lzb's .sync, just above, banks the tag and
                                ; falls in. AFTER the arms so that it can, and
                                ; so that lz_lz4 and lz_lzb sit at an even shift
lz_sync:
    mov dx, di
    sub dx, [bp+LZ_F_D0]
    sub [bp+LZ_F_REM], dx
    sbb word [bp+LZ_F_REMH], 0
lz_arm:
    mov [bp+LZ_F_D0], di
    mov dx, di
    not dx                      ; FFFFh - DI: the bytes to the segment's end
    cmp word [bp+LZ_F_REMH], 0
    jne .set                    ; 64KB or more still to come: that, then
    cmp [bp+LZ_F_REM], dx
    ja .set                     ; ...and so if REM runs past it from here
    mov dx, [bp+LZ_F_REM]       ; ...else what was declared is the bound
.set:
    ret

%endif

; -----------------------------------------------------------------------------
; lzf_decomp - the FAR entry, for the API cell (SPEC.md 2.6.1: a far entry ends
; in `retf` and is never near-called, so the two forms are two symbols).
; Everything in `.cold` reaches lz_decomp_x with a near call instead. `retf`
; leaves the flags alone, so the CF below is the answer.
; -----------------------------------------------------------------------------
lzf_decomp:             call lz_decomp_x
                    retf
%ifdef FPG_FEEDS
; lzf_decompc - THE CELL's far entry (OSAPI_DECOMP): the same, and the one
; decode whose frame may feed an owner's bar - lz_decomp_big knows it by this
; return address (SPEC.md 12.8.12)
lzf_decompc:            call lz_decomp_x
.r:                     retf
%endif

section .text
