; =============================================================================
; os8088 - desk.inc (SPEC.md 26)
;
; The desktop's ITEMS: the volumes (detected here at boot), the service item a
; driver registers (SPEC.md 26.7) and, on kern_big, the shortcuts desksc.inc
; keeps (26.8) - all of them ZONES in one grid of CELLS (SPEC.md 26.9), drawn,
; hit, selected, highlighted, damaged and opened by the one set of routines
; below. A cell is DESK_CW wide and [desk_zstep] tall; cell 0 is the top of the
; rightmost column, [vid_desk_zx], and cells run down a column and then to the
; next column on the LEFT. [desk_zslot] says which cell each zone is in.
;
; The picture box is 32 rows (VGA, Hercules) or DESK_IH_S on the CGA, where
; the pixels are 2.4:1 tall and a drive is its 14-row picture (SPEC.md 26.4);
; [desk_zh1] is that box, SPEC.md 26.5's gap and the label band, minus one.
;
; The zones are drawn by the damage pass under the caller's gfx lock
; (wm_paint_dmg, and wm_paint_all through it: after the desktop fill, before
; any window - SPEC.md 11.91.6/11.91.7). desk_click runs with NO lock
; held and takes gfx_lock/gfx_unlock itself around the zones it redraws.
; =============================================================================

; The grid hangs off the RIGHT edge of the screen: [vid_desk_zx] = the band's
; right edge - DESK_ZXOFF is cell 0's left, set where the band is (viddet.inc,
; dock.inc, dockmod.inc), so a right-hand dock moves the grid with it.
;
; ONE CELL, PER KERNEL (SPEC.md 26.9). kern_small has drives and nothing else,
; so its cell is the drive zone it always was - 32 wide on a 44 pitch, 56 from
; the edge - and it draws exactly what it drew. kern_big's cell is a shortcut's
; caption wide (twelve glyphs, SPEC.md 26.8.2), and a drive's picture sits in
; the middle of it.
%ifdef KERN_SMALL
DESK_CW     equ 32              ; the cell's width
DESK_PX     equ 44              ; ...its pitch, leftwards (DESK_COLW)
DESK_ZXOFF  equ 56              ; ...cell 0's left, off the band's right edge
DESK_IH_S   equ 14              ; the CGA's picture box: a drive's
%else
DESK_CW     equ 96
DESK_PX     equ 102             ; 6 columns at 640 and 7 at Hercules's 720:
                                ; a widest caption's rect (96 + 2 x 2) still
                                ; clears its neighbour's by 2 (SPEC.md 26.9.1)
DESK_ZXOFF  equ 100             ; the caption's overhang and two clear px
DESK_IH_S   equ 16              ; ...and a shortcut's 16 rows on kern_big, so
                                ; a link's picture fits above its caption
%endif
DESK_PICX   equ (DESK_CW - DESK_ZW) / 2     ; a drive's picture in its cell
%ifdef OS88_SHORTCUTS
; THE PICTURE COLUMN IS ON THE BYTE GRID (SPEC.md 26.9.9): the centred x
; rounded to the nearest multiple of 8, so it moves at most 4 px and every
; picture whose x is the column's - a volume's, the Wire's, a shortcut's - is
; whole band bytes. DESK_PX is 102, so the centred x alone is on the grid one
; column in four. %1 = a cell's left in, the column's left out; %2 its low byte
%macro DESKPIC 2
    add %1, DESK_PICX + 4
    and %2, 0F8h
%endmacro
%if DESK_PICX & 7
  %error "desk_caprect takes DESKPIC's offset as 4 - ((left + 4) AND 7), which needs DESK_PICX on the byte grid"
%endif
%endif

; --- the two tables (SPEC.md 26.9.2) ------------------------------------------
; [desk_zslot] is the cell a zone is SHOWN in, [desk_zpin] (kern_big) the cell
; it is PLACED in - remembered while it is not shown, a wish until granted.
; A cell is a whole byte, so DSL_NONE is "no cell" in both and DESK_CMAX, the
; most cells a screen may have, is the one number that bounds the grid. It
; was 63, six bits of a byte that also held a placed bit and a gone bit, and a
; 1024x768 VESA desktop has 120 cells: everything past the 63rd - all but the
; right-hand 600 px - could not be dropped on.
DSL_NONE    equ 0xFF            ; no cell: not shown / not placed
%ifdef KERN_SMALL
DESK_CMAX   equ 64              ; its volumes take the first cells, in order
%else
DESK_CMAX   equ 255             ; every byte but DSL_NONE
%endif
%if DESK_CMAX > DSL_NONE
  %error "desk: DESK_CMAX must leave DSL_NONE outside the grid"
%endif
; THE WIDEST SCREEN THERE IS MUST FIT (SPEC.md 26.9.1). The cells a screen
; has are DESK_GRID's arithmetic below with no dock in the way: columns from
; the right edge at DESK_PX, rows at DESK_ZSTEP under DESK_ZY0. A geometry
; whose grid is bigger than DESK_CMAX still works - the cells past the cap are
; simply not offered - but that is the defect this check exists for, so
; raising vxabi.inc's VXG_WMAX/VXG_HMAX (VESA.DRV's widest) past what fits
; fails HERE.
%macro DESK_FITS 2
  %if ((%1 - DESK_ZXOFF) / DESK_PX + 1) * ((%2 - DESK_ZY0 - 32 - DESK_ZGAP - DESK_LBLH) / DESK_ZSTEP + 1) > DESK_CMAX
    %error "desk: a %1 x %2 screen has more cells than DESK_CMAX - widen the cell (SPEC.md 26.9.1)"
  %endif
%endmacro

DESK_ZW     equ 32              ; hit zone width (zx .. zx+31) - the icon's
                                ; own width now. It was 48, because the label
                                ; was 'Disk A' and six 8px glyphs are exactly
                                ; 48; SPEC.md 26.4 made it 'A:' and the zone
                                ; is the picture again
DESK_ZOVER  equ 2               ; label overhang each side
DESK_ZY0    equ 32              ; first zone top
DESK_LBLH   equ 12              ; the label band: 2px gap + 8px text + 2px gap
DESK_ZGAP   equ 2               ; desktop between the icon's cell and the
                                ; label's white rect (SPEC.md 26.5). It was 0,
                                ; which read as a band under the icon while
                                ; the caption filled the zone and reads as
                                ; PART OF THE DISKETTE now that it hugs: the
                                ; floppy's last row is a solid black edge, so
                                ; the white rect touched it
DESK_ZGAP_S equ 1               ; ...and on the CGA, whose pixels are 2.4:1
                                ; tall - 26.4's argument about the icon
DESK_ZSTEP  equ 60              ; zone pitch with the 32-row icon...
DESK_ZSTEP_S equ 34             ; ...and with SPEC.md 26.4's 14-row one
DESK_COLW   equ 44              ; column-to-column pitch, leftwards: the zone
                                ; plus its overhang plus one clear glyph cell,
                                ; which is what stops two columns' captions
                                ; reading as one run of text
DESK_DBLT   equ 9               ; double-click window, ticks
%ifndef KERN_SMALL                  ; (DESK_FITS, above: the widest screens)
DESK_FITS 720, 348              ; Hercules, the widest adapter in the kernel
  %ifdef VID_EXT
DESK_FITS VXG_WMAX, VXG_HMAX    ; ...and the widest VESA.DRV will choose
  %endif
%endif

; --- the ZONE INDICES (SPEC.md 26.9) ------------------------------------------
; 0 .. DVOL_MAX-1 are the volumes, DESK_SVZ the service item a DRIVER registers
; (SPEC.md 26.7), and DESK_SC0 .. DESK_NZ-1 the shortcuts (26.8). The volumes
; and the service item FLOW; a shortcut, and anything the user dragged, is
; PLACED.
;
; The service item's picture is the DRIVER's: the kernel holds a caption, a
; launch file, a package name, a class and a verb, and calls the driver back to
; draw the glyph. Most XTs have no network card and a machine without one must
; not pay for a feature it cannot use, so there is no glyph in this kernel and
; nothing here spells the word Wire. kern_small has no driver that would
; register one, so the species is kern_big's.
%ifndef KERN_SMALL
DESK_SVZ    equ DVOL_MAX        ; the service item's index
DESK_SC0    equ DVOL_MAX + 1    ; the first shortcut's
SC_MAX      equ 15              ; ...and how many: 8 + 1 + 15 = 24 items, the
                                ; cells of the smallest screens (SPEC.md 26.9)
DESK_NZ     equ DESK_SC0 + SC_MAX
SC_PICX     equ DESK_PICX + DESK_ZW - 16    ; a shortcut's picture: the RIGHT
                                ; half of the picture column, its badge one
                                ; clear column left of it (SPEC.md 26.8.3), so
                                ; the selection's column covers both

; --- the record a driver registers (SPEC.md 26.7) ----------------------------
; Read out of the driver's segment ONCE, at registration, into the .bss cells
; at the foot of this file. The alternative - keeping seg:off and reading the
; strings far at every use - needs a kernel buffer at each site anyway, because
; font_run and ld_run_name both take an SI relative to DS and SS is not DS
; here (SPEC.md 1): a caption staged on the stack is unreachable by either.
DSV_R_CAP   equ 0               ; 12: the caption, NUL (<= 11 chars)
DSV_R_FILE  equ 12              ; 13: the 8.3 file it launches, NUL
DSV_R_CLS   equ 25              ;  1: the driver's DRVC_* class
DSV_R_VERB  equ 26              ;  1: the verb the kernel calls to PAINT it
DSV_R_NAME  equ 27              ; 12: the package's header name, NUL - what
                                ;     makes the zone a singleton (SPEC.md 26.7)
DSV_R_CELL  equ 39              ;  1: the cell it would like, 0xFF = the
                                ;     first free one after the volumes
                                ;     (OSAPI_DESK_ITEM, SPEC.md 26.9)
DSV_R_SIZE  equ 40
DSV_CAPMAX  equ 12              ; the four field widths, named because the copy
DSV_FILEMAX equ 13              ; and the .bss cells must agree
DSV_NAMEMAX equ 12
%else
DESK_NZ     equ DVOL_MAX
%endif

; -----------------------------------------------------------------------------
; desk_init - count floppy drives from the int 11h equipment word: if bit 0
;             is set, drives = ((AX >> 6) & 3) + 1, else 0. Rows 0 and 1 get
;             a zone flag; anything past them gets a volume ROW of its own
;             (SPEC.md 18.98). Initializes all module state (.bss is not
;             auto-zeroed).
; ins:  none
; outs: none (all registers preserved)

section .ovl                  ; the boot overlay (SPEC.md 2.5): counting the
                                ; volumes and laying their zones out happens
                                ; once, before the first paint. desk_reflow
                                ; places them, and it and the painters are
                                ; resident
; -----------------------------------------------------------------------------
desk_init:
    push ax
    push bx
    push cx
    push dx
    push di
    push es
    push ds                     ; THE TABLES start as "nothing" in every
    pop es                      ; zone (SPEC.md 26.9): .bss is zero, and 0
    mov di, desk_zslot          ; is cell 0. Here, in the boot overlay, it
    mov cx, DESK_ZTAB           ; costs no resident byte. [desk_zpin] is
    mov al, DSL_NONE            ; the next DESK_NZ (kern_big)
    cld
    rep stosb
    pop es
    pop di
    int 0x11                    ; AX = BIOS equipment word
    test al, 0x01               ; bit 0: any floppy drives at all?
    jz .none
    mov cl, 6
    shr ax, cl
    and al, 3                   ; 0..3 = 1..4 drives - AL, so AH keeps the
    inc ax                      ; equipment word's high byte (nothing reads it)
    mov dh, al                  ; ...and no clamp: it was 2, because the two
                                ; on the 5.25" adapter's external connector
                                ; had no volume row to be given (SPEC.md
                                ; 18.98). The COUNT is all the machine can
                                ; tell us and all it needs to: drive selects
                                ; are ordered, so 3 means 0,1,2 and there is
                                ; no drive 3 without a drive 2 to answer for
                                ;
                                ; DH and not AH: dsk_flop_add below ANSWERS in
                                ; AX, so a count kept there survives exactly
                                ; one call - which registered drive 2, lost
                                ; the count to 0, and left drive 3 with no row
    jmp .flags
.none:
    BLOBMARK 51                  ; 51: SPEC.md 57.5's equipment word says this
                                ; machine has NO FLOPPY DRIVES, so no volume
                                ; gets a zone and the desktop has no icons.
                                ; On an XT that claim is the SW1 DIP switches
                                ; read back through the 8255 - a statement
                                ; about what somebody SET, and on a machine
                                ; with a hard-disk controller's option ROM in
                                ; it, about what that ROM left behind
    xor dh, dh
.flags:
    mov [fdd_dbg_eqp], dh       ; what int 11h CLAIMED, banked before anything
                                ; contests it (SPEC.md 57.5)
%ifndef NO_FDDPROBE
    ; ...and on a 5150 that claim is the SW1 DIP switches read back through the
    ; 8255, which is a statement about what somebody SET. Ask the drive
    ; (SPEC.md 18.97). Only when the word claims the second drive - a machine
    ; claiming one is uncontested and pays this compare - and only ever about
    ; unit 1, because unit 0 is where the kernel just came from.
    ;
    ; **THE COUNT IS IN DH AND THIS BLOCK USED TO READ AH.** 18.98 moved it,
    ; because dsk_flop_add below answers in AX; the two changes met at the
    ; merge and git took both without a conflict. What that produced assembles
    ; and boots: the mask was `and ax, 3` then, so AH was 0, the registry
    ; published 0, the `cmp` never let the probe run at all, and the retire
    ; path wrote a count nothing read - a probe silently switched off and a
    ; freed row that could still be given a zone. Read DH, and both features
    ; are themselves again. The mask is `and al, 3` now, which is a byte
    ; shorter AND fails louder: AH carries the equipment word's serial/parallel
    ; counts, so anyone who reads it again gets nonsense rather than a quiet 0.
    cmp dh, 2
    jb .probed
    push ax
    mov al, 1                   ; UNIT 1 - and this line is 18.98's, because
                                ; the probe took no argument when it was
                                ; written and this call site set nothing. Made
                                ; to read AL, it inherited whatever was there:
                                ; the drive COUNT, so a two-drive machine
                                ; probed unit 2 and a four-drive one asked
                                ; about unit 4, whose DOR select is `4 & 3` -
                                ; unit 0, the drive the kernel just booted off
    call dsk_fdd_probe          ; preserves BX, CX, DX and ES, so the count
    mov cl, al                  ; is safe across it; the verdict comes out of
    pop ax                      ; AX's way because the probe answers in AL
    or cl, cl
    jnz .probed                 ; present, or not PROVEN absent - either way it
                                ; keeps its zone (18.97: the two errors are not
                                ; symmetric). Absent: the row goes - BUT ONLY
                                ; IF THE CLAIM WAS A DEFAULT (SPEC.md 18.97.2).
                                ;
                                ; 18.97 contests unit 1 because on a 5150 the
                                ; equipment word is the SW1 DIP SWITCHES: two
                                ; drives is the factory position, it is wrong
                                ; on most 5150s, and nobody ever looked. That
                                ; is a default worth disproving. An AT-class
                                ; machine takes the same count out of CMOS
                                ; SETUP, where it is a deliberate assertion by
                                ; whoever configured the machine - which is
                                ; 18.98.1's own reasoning for TRUSTING a claim
                                ; of three or four drives, and it applies here
                                ; with the same force.
                                ;
                                ; It has to, because the discriminator is known
                                ; to be wrong on real drives: 18.98.1's IBM
                                ; 4865 is present, powered, mounting and
                                ; reading under int 13h at the very moment it
                                ; answers TRK0 clear before AND after a
                                ; recalibrate - the exact signature that
                                ; retires a drive here. A probe that cannot
                                ; distinguish "no drive" from "a drive that
                                ; will not report TRK0" may only be let near a
                                ; claim that was nobody's decision.
    cmp byte [cpu_tier], CPU_8086   ; tier 0 = 8086/8088 = DIP switches. Read
    jne .keepb                      ; through DS: cpu_tier is .text with a real
                                    ; initialiser and cpu_detect ran at kmain
                                    ; long before desk_init (SPEC.md 41.1)
    call dsk_fdd_retire         ; **AND THE COUNT DOES NOT.** This was
                                ; `mov dh, 1` - correct while two was the most
                                ; a machine could claim, and wrong the moment
                                ; 18.98 made units 2 and 3 reachable: it
                                ; truncates the loop below, so a machine
                                ; claiming three or four drives with no unit 1
                                ; never asks about the external pair at all.
                                ; That is not a corner - it is one internal
                                ; drive plus a 4865 on the 37-pin connector,
                                ; which is the field machine with the thing
                                ; 18.98 was written for plugged into it.
                                ; .zloop below reads the ROW instead.
    jmp short .probed
.keepb:
    mov byte [fdd_dbg_u+FDU_VRD], 1 ; and the block does not get to say the row
                                    ; went when it stayed (SPEC.md 57.5): the
                                    ; probe wrote its own finding into VRD on
                                    ; the way out, and the DECISION is made
                                    ; here. `probe stop` still carries what the
                                    ; probe concluded, which is the row
                                    ; sysbench already tells the reader to read
                                    ; FIRST - so a field report says "the probe
                                    ; called it absent and the row was kept"
                                    ; in the two bytes it already had
.probed:
%endif
    ; A floppy the machine does not have gets no zone - but its VOLUME ROW
    ; stays live, because [disk_drive] may still name it and a mount of an
    ; absent drive is an ordinary failed mount (SPEC.md 18.3). That is still
    ; right for a drive nothing DISPROVED - a claim of one drive is no evidence
    ; about unit 1, and retiring a row on no evidence is what 18.97 forbids.
    xor cl, cl
.zloop:
    mov bl, cl
    mov bp, dsk_vol_slot_x      ; FAR: window -> cold, no .text thunk - through
    call COLD_SEG:wm_cbd        ; wm_cbd (BP: kmain_o, desk_init's one caller,
                                ; holds nothing in it). It clobbers
    xor al, al                  ; "BX (the output), flags", so AL is free
    cmp byte [bx+DV_KIND], DVK_FREE
    je .zskip                   ; the probe retired it - do not hand it back.
                                ; This is what lets the count above stay the
                                ; CLAIM: the zone is a fact about the ROW now,
                                ; and only the row is taken away
    cmp cl, dh
    jae .zskip
    inc ax
.zskip:
    mov [bx+DV_FLAGS], al       ; the value is BUILT and stored once - the
                                ; same byte at the same point in the loop
    inc cl
    cmp cl, 2
    jb .zloop

    ; --- and the EXTERNAL pair, which needs a ROW and not just a flag -------
    ; Units 2 and 3 have no row in dsk_vtab to turn on: rows 0 and 1 are the
    ; internal drives and everything above them is free for whoever asks first
    ; (SPEC.md 18.98). HERE, and not beside dsk_boot_from in kmain, precisely
    ; so that a hard-disk boot has already taken row 2 - which is what leaves
    ; the boot partition at C: and puts the externals after it.
    mov cl, 2
.eloop:
    cmp cl, dh
    jae .edone                  ; the machine does not claim this many drives,
                                ; so it gets no row and therefore no zone -
                                ; there is nothing here to hide afterwards
%ifndef NO_FDDPROBE
    ; ...and they are ASKED but not JUDGED (SPEC.md 18.98.1). The probe runs
    ; for its published state - 57.5's ST3/ST0 for this unit is the only way
    ; anybody can see what an external drive answered - and the ROW is made
    ; whatever it says.
    ;
    ; **The switches are contested for unit 1 and TRUSTED for units 2 and 3**,
    ; and the asymmetry is about what the setting MEANS. Two drives is the
    ; factory position on essentially every 5150 and is wrong on most of them,
    ; so unit 1's claim is a default worth disproving. Nobody sets SW1 to
    ; claim three or four by accident: that is a deliberate assertion about
    ; hardware somebody went and wired to the 37-pin connector, and 18.96.2's
    ; rule applies - trust the assertion. The costs are not symmetric either:
    ; a phantom C: is one wasted click, a hidden real drive is the drive the
    ; operator just installed.
    ;
    ; It is not hypothetical. The field 5150's 4865 answers ST3 = 22 with
    ; TRK0 clear before AND after a recalibrate - ST0 = 72, the 765's own
    ; Equipment Check - while DOS reads the same drive perfectly. Whatever
    ; that is, the probe cannot see past it, and 18.97's "every failure keeps
    ; the drive" is the rule that should have governed.
    mov al, cl
    call dsk_fdd_probe          ; preserves BX, CX, DX and ES: CL and the
%endif                          ; count in DH both survive it. AL is IGNORED
    mov al, cl
    OVLCALL dsk_flop_add_x      ; window -> window: both bodies are `.ovl`,
                                ; so the far call names FAT_SEG itself and the
                                ; `.text` thunk it used to bounce through is
                                ; gone (kernel size pass 5, -6 resident)
.eskip:
    inc cl
    cmp cl, 4
    jb .eloop
.edone:

    ; --- which KIND of diskette each floppy drive takes (SPEC.md 26.4.1) ----
    ; A 5.25" drive gets the 5.25" picture and a 3.5" one keeps the one it has
    ; always had. Asked of the DRIVE through int 13h AH=08h - the question
    ; dskw_fmt_probe_x and DOS's own FORMAT ask - and never of the medium,
    ; which is not there at boot and would not settle it if it were: a 720KB
    ; disk goes in a 1.2MB drive. Every row, not just the zones shown, so a
    ; drive the probe kept stays right if a zone is given to it later.
    xor cl, cl
.kloop:
    mov bl, cl
    mov bp, dsk_vol_slot_x      ; FAR: window -> cold; BX = the row
    call COLD_SEG:wm_cbd
    cmp byte [bx+DV_KIND], DVK_BIOS
    jne .knext                  ; a driver's volume, or a free row
    mov dl, [bx+DV_UNIT]
    test dl, 0x80
    jnz .knext                  ; a BIOS HARD disk (a boot partition)
    push bx
    push cx
    push di
    push bp                     ; AH=08h spends BX, CX, DX, DI and ES, and
    push es                     ; some BIOSes BP as well
    mov ah, 0x08
    int 0x13
    mov al, DVF_525 | DVF_GUESS ; **A ROM THAT WILL NOT ANSWER IS PROBABLY A
    jc .kset                    ; 5.25" MACHINE** - dskw_fmt_probe_x's
                                ; inference and for its reason: AH=08h for
                                ; floppies came with the AT, and so did most
                                ; drives that are not a 5.25". Neither GLaBIOS
                                ; nor the 1982 IBM ROM answers it, and a 5150
                                ; is exactly the machine that should draw this
                                ; picture. PROBABLY, because an XT can be
                                ; fitted with a 3.5" drive and GLaBIOS still
                                ; refuses (measured, os8088_xt_vga_144) - so
                                ; the guess is MARKED and the first mount of
                                ; the drive corrects it from the medium
                                ; (desk_learn_x). The boot drive's first mount
                                ; is drv_boot's, before the first paint.
                                ;
                                ; Otherwise decided on the drive's own
                                ; GEOMETRY and not on BL's CMOS type, which an
                                ; XT-class ROM that answers at all may leave
                                ; as anything: 15 sectors is the 1.2MB drive,
                                ; 9 over 40 cylinders the 360KB one, and every
                                ; other answer - 9/80, 18/80, 36/80, or a zero
                                ; from a ROM with nothing to say - keeps the
                                ; 3.5" picture it had before this existed
    and cl, 0x3F                ; CL = sectors per track
    cmp cl, 15
    je .kset
    cmp cl, 9
    jne .k35
    cmp ch, 40                  ; CH = the last cylinder, low 8 bits
    jb .kset
.k35:
    xor al, al
.kset:
    pop es
    pop bp
    pop di
    pop cx
    pop bx
    or [bx+DV_FLAGS], al
.knext:
    inc cl
    cmp cl, DVOL_MAX
    jb .kloop

                                ; (the grid's shape and the first reflow
                                ; are kmain_o's next call, bvw_rowcalc - it
                                ; was this routine's last far call into a
                                ; resident body nothing resident ever called:
                                ; kernel size pass 15)

    xor ax, ax                  ; AX is popped two lines down, so it is free
    mov [desk_clkt], ax
    dec ax
    mov [desk_sel], al          ; 0xFF = no selection
    pop dx
    pop cx
    pop bx
    pop ax
    retf                        ; FAR, and the shim that used to own this
                                ; return is deleted (SPEC.md 2.6.1, 2.5.2):
                                ; kmain names this body directly through
                                ; SPLGATE1 and nothing near-calls it

section .cold                   ; cold code (SPEC.md 2.6): resident, but in a
                                ; segment of its own. Drive zones and the
                                ; desktop dither: drawn on a mount, a volume
                                ; going away and a desktop click, never in a
                                ; loop. This module has no data at all, so
                                ; there is no toggle in it (rule 1)

; -----------------------------------------------------------------------------
; desk_rowcalc - the grid's shape for this screen, then a reflow (SPEC.md 26.9)
;
; in:       [vid_dock_y0], [vid_desk_zx], [vid_kind]
; out:      [desk_zh1], [desk_zstep], [desk_pico], [desk_rows], on kern_big
;           [desk_ncell] - and every item placed in it by desk_reflow
; clobbers: flags
;
; 7 on VGA, 5 on Hercules, 4 on CGA - and at least one, always: a screen with
; no room for a single drive icon is not one this OS boots. It was inline in
; desk_init, which is boot-overlay code and therefore dead by the time the
; Control Panel can change the adapter under it (SPEC.md 39.11.2).
;
; WRITTEN ONCE AND EXPANDED WHERE ITS CALLERS ARE (kernel size pass 15): it
; was `desk_rowcalc_x`, a resident `.cold` far body, and nothing resident ever
; called it. Its callers are the BOOT - kmain_o (which runs it right after
; desk_init returns, where desk_init used to far-call it as its last step from
; the overlay, and again after drv_boot), the boot's bvs_switch and
; bdk_reflow - and CTRL.DRV: Set Primary's vid_switch, the Dock page's
; dock_reflow and the arrangement row. So it is `bvw_rowcalc` in `.boot3`
; (driver.inc on kern_big, below on kern_small; the blob's until BOOT3-PLAN
; wave 4) and `wm_rowcalc` in CTRL.DRV
; (below), named for the WM_REFIT prefix VSW_SWITCH and DOCK_APPLY already
; carry. %2 is the image's hop into a near `.cold` routine (BSWC, KSWC). On
; kern_small desk_reflow and desk_live are written in as well: there the
; reflow had no other caller (no driver, no shortcut, no service item adds a
; volume after the boot), so all three leave resident together.
;
; THE BLOB HAD NINE BYTES on kern_big and kern_emu, so there the boot's copy
; of the GEOMETRY (DESK_GRID) is `cfx_grid`, in `.boot3` past b3_live (boot3.inc
; - transient, like the slide beside it, and past the RAM `.vgabuf` shares
; with it), and bvw_rowcalc is a call to it and the reflow - `push cs` + a
; near call (B3CALL) since BOOT3-PLAN wave 4 put bvw_rowcalc in `.boot3` too,
; on every KERN_BIG kernel, kern_mega's included. kern_small's DESK_ROWCALC
; bvw (below) is the whole copy.
; -----------------------------------------------------------------------------
%macro DESK_GRID 0             ; the geometry: AX, BX, CX, DX, SI, flags
    ; --- which ICON, and therefore how tall a zone is (SPEC.md 26.4) --------
    ; The CGA's pixels are 2.4:1 tall, so the 32-row diskette renders as a
    ; stretched column there and costs 60 rows of pitch for it. The 14-row
    ; pair is square on that adapter AND doubles the column: 144 usable rows
    ; over a 34-row pitch is 4 zones where 60 was 2.
    ;
    ; [vid_kind] and not [vid_h], because the question is the PIXEL ASPECT
    ; and that is a property of the adapter's mode rather than of how many
    ; rows it has. It is re-asked here rather than at boot because this
    ; routine is what vid_switch re-runs (SPEC.md 39.11.2), so a machine
    ; moved from its CGA to its Hercules gets the tall pair back for free.
    ; The icon height and SPEC.md 26.5's gap are not stored: [desk_zh1] is
    ; the only thing anything ever read them for, so the sum is the arm's
    ; constant and the two words are gone. It is MINUS ONE because every
    ; reader wants it that way. The gap is inside the zone rather than beside
    ; it, so the erase, the damage growth and the XOR highlight - all of which
    ; derive from [desk_zh1] - cover it for free, and [desk_zstep] does not
    ; move: a zone still fits its pitch (45 of 60, 26 of 34).
    ;
    ; The PICTURES are one pointer and not three: [desk_pico] names the
    ; height's row of desk_ico32/desk_ico14, and desk_draw_zone indexes it.
    ; Three stores of three immediates per arm were 30 bytes of this routine
    ; for what two constant tables and one store say in 10 (SPEC.md 26.4.1).
    mov ax, 32 + DESK_ZGAP + DESK_LBLH - 1
    mov bx, DESK_ZSTEP
    mov si, desk_ico32
%ifdef OS88_SHORTCUTS
    mov cx, 32 - 16             ; a link's 16-row picture, bottom-aligned on
%endif                          ; the drives' 32-row box...
    cmp byte [vid_kind], VID_CGA
    jne %%set
    mov ax, DESK_IH_S + DESK_ZGAP_S + DESK_LBLH - 1
    mov bx, DESK_ZSTEP_S
    mov si, desk_ico14
%ifdef OS88_SHORTCUTS
    xor cx, cx                  ; ...and at the TOP of the CGA's DESK_IH_S =
%endif                          ; 16, which is the link's own height
%%set:
    mov [desk_zh1], ax
    mov [desk_zstep], bx
    mov [desk_pico], si
%ifdef OS88_SHORTCUTS
    mov [desk_lky], cx
%endif

    ; ROWS: the first, and then every whole PITCH that fits below it. The
    ; last row needs its own [desk_zh1]+1 rows and not a pitch - it was
    ; (dock - DESK_ZY0) / pitch, which left Hercules a whole row of room
    ; above its dock unused (324: 4 rows where 5 fit, SPEC.md 26.9.1)
    neg ax                      ; AX = [desk_zh1] still, from .set
    add ax, [vid_dock_y0]
    sub ax, DESK_ZY0 + 1        ; AX = room below the first row
    xor dx, dx                  ; BX still holds the pitch - nothing between
    div bx                      ; .set and here writes it
    inc ax                      ; ...and the first row itself
    mov [desk_rows], ax

%ifndef KERN_SMALL
    ; --- ...and how many CELLS that is (SPEC.md 26.9) ------------------------
    ; Columns from cell 0's left to the band's left edge, at DESK_PX each,
    ; capped at DESK_CMAX - which DESK_FITS holds above every screen this
    ; kernel can show, so the cap is a guard and never a shape. An item whose
    ; cell is past the new count is shown in the first free one and KEEPS its
    ; own [desk_zpin], to have back on a screen that has it (desk_reflow).
    mov cx, ax                  ; CX = rows
    mov ax, [vid_desk_zx]
%ifdef DOCK_OPT
    sub ax, [vid_band_x0]       ; a left dock takes its columns
%endif
    xor dx, dx
    mov bx, DESK_PX
    div bx
    inc ax                      ; AX = columns
    mul cx
    cmp ax, DESK_CMAX           ; DSL_NONE is never a cell (desk_reflow)
    jbe %%nc
    mov al, DESK_CMAX
%%nc:
    mov [desk_ncell], al
%endif
%endmacro
%macro DESK_ROWCALC 2
%1 %+ _rowcalc:
    push ax
    push bx
    push cx
    push dx
    push si
%ifdef KERN_SMALL
    push di
%endif
    DESK_GRID
%ifdef KERN_SMALL
    ; --- desk_reflow, kern_small's: every live volume, in index order, gets
    ; the next cell - SPEC.md 26.1's ordinal flow with the answer written
    ; down - and desk_live written in: a volume is live while its row carries
    ; the desktop flag
    xor di, di
    xor cx, cx                  ; CL = the next cell
%%c:
    mov dl, [di+desk_zslot]
    mov bx, di
    %2 dsk_vol_slot_x
    test byte [bx+DV_FLAGS], 1
    mov al, 0xFF
    jz %%cset
    mov al, cl
    inc cx
%%cset:
    mov [di+desk_zslot], al
    cmp al, dl                  ; (desk_cmark passes over DSL_NONE)
    je %%n
    %2 desk_cmark
    mov al, dl
    %2 desk_cmark
%%n:
    inc di
    cmp di, DESK_NZ
    jb %%c
    pop di
%else
    %2 desk_reflow
%endif
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endmacro
section .modu                   ; CTRL.DRV's copy (KSW_SECT, kernel.asm)
DESK_ROWCALC wm, KSWC
%ifdef KERN_SMALL
B3SECT                          ; ...and kern_small's boot copy, through a hop
%macro BDRC 1                   ; of its own (kern_big's is driver.inc's
    call bvw_cgo                ; BSWC, beside its other boot expansions, and
    dw %1                       ; kern_small has no drv_boot to carry them).
%endmacro                       ; `.boot3` with kmain_o, its one caller,
DESK_ROWCALC bvw, BDRC          ; since BOOT3-PLAN wave 4 - the blob's before
KGO_PAIR bvw                    ; ovlchk: B3 hand-down - the far return's CS (`mov [bp+10], cs`), spent by the hop's own retf before the call it builds returns
%endif
section .cold

; =============================================================================
; THE SLOT GRID (SPEC.md 26.9) - one grid, one table, one placement rule
; =============================================================================
;
; Every desktop item - a volume, the driver's service item, a shortcut - is a
; ZONE INDEX, and [desk_zslot] holds one byte per zone saying which CELL of one
; grid it sits in. That byte is the whole answer to "where is it and is it
; shown"; nothing walks the volume table to find a position any more.
;
;   [desk_zslot]  the cell it is SHOWN in, 0..[desk_ncell]-1, or DSL_NONE
;   [desk_zpin]   kern_big: the cell it is PLACED in - the user put it there
;                 (a shortcut always is) - or DSL_NONE, it FLOWS. While the
;                 item is not shown it is a REMEMBERED cell: an unmounted
;                 drive's, or the one an OSAPI_DESK_ITEM caller asked for,
;                 which it gets back when it is live and the cell is free.
;                 Shown and placed, the two bytes are the same cell
;   [desk_zold]   kern_big: desk_reflow's own - every [desk_zslot] as the
;                 pass found it, so it posts exactly the cells that moved
;
; Two whole bytes, where it was one byte of six cell bits, a PLACED bit and a
; GONE bit: 63 cells, and a 1024x768 VESA desktop has 120 (SPEC.md 26.9.1).
;
; Cells are numbered column-major from the TOP-RIGHT: down a column, then the
; next column to the LEFT - SPEC.md 26.1's flow - so "the first free cell" is
; where today's next drive lands, and with nothing placed every drive is
; exactly where it always was.

; -----------------------------------------------------------------------------
; desk_zs - zone AL's cell
; in:  AL = zone index
; out: CF = 0 shown, AL = its cell; CF = 1 not shown
; clobbers: AL, flags
; -----------------------------------------------------------------------------
desk_zs:
    push bx
    mov bx, desk_zslot          ; [desk_zslot + AL], AL a zone index below
    xlatb                       ; DESK_NZ (kernel size pass 18, -4, and
    pop bx                      ; fewer clocks)
    cmp al, DSL_NONE            ; CF = 1 below it, a cell: complemented, CF =
    cmc                         ; 1 is "not shown" and AL is the cell else
    ret

; -----------------------------------------------------------------------------
; desk_live - does zone BL want a cell? (SPEC.md 26.9)
; in:  BL = zone index
; out: ZF = 0 it does, ZF = 1 it does not
; clobbers: BX, flags
;
; The one question asked PER KIND, and only by the placement: a volume is live
; while its row carries the desktop flag (SPEC.md 26.1), the service item while
; a driver has one registered (26.7), a shortcut while its claim row is in use
; (26.8.1) and does not carry the Sticky App mark (110.2). RESIDENT, because it is on
; the reflow's and the paint's path, and neither may touch a disk.
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL              ; (kern_small's is written into its one
desk_live:                      ; caller, DESK_ROWCALC: kernel size pass 15)
    cmp bl, DESK_SVZ
    je .svc
  %ifdef OS88_SHORTCUTS
    ja .link
  %endif
    call dsk_vol_slot_x
    test byte [bx+DV_FLAGS], 1
    ret
.svc:
    cmp word [desk_svc_seg], 0  ; ZF = 1: no driver has one
    ret
  %ifdef OS88_SHORTCUTS
.link:
    push ax
    push es
    mov al, bl
    call sc_row                 ; CF = 1: no claim, past it, or a free row
    jc .ld
    mov al, [es:bx+SC_R_STIK]   ; ...or a Sticky App ROW (SPEC.md 110.2): a
    xor al, SC_STIK             ; remembered widget, never live, so never in a
    cmp al, 1                   ; cell and never painted or hit. 0 exactly
.ld:                            ; when it is one, and `cmp al, 1` borrows
                                ; only from 0: CF = 1 dead (a byte under the
                                ; stc/je/clc it was, kernel size pass 13)
    sbb al, al                  ; 0xFF dead, 0 live...
    inc al                      ; ...0 dead (ZF = 1), 1 live (ZF = 0) - AL,
                                ; not AX: ZF off a word is AH's to spoil
    pop es                      ; and neither pop writes a flag
    pop ax
    ret
  %endif
%endif

%ifndef KERN_SMALL
; -----------------------------------------------------------------------------
; desk_owner - which zone is SHOWN in cell AL?
; in:  AL = a cell
; out: CF = 0 one is, AH = its zone; CF = 1 the cell is free
; clobbers: AH, flags
; -----------------------------------------------------------------------------
desk_owner:
    push bx
    push cx
    mov bx, desk_zslot          ; AL is a cell, never DSL_NONE: every caller
    mov cx, DESK_NZ             ; holds it below [desk_ncell]
.o:
    cmp [bx], al
    je .hit                     ; equal: CF = 0
    inc bx
    loop .o
    stc
    jmp short .out
.hit:
    mov ah, DESK_NZ             ; the zone is how far along the count is:
    sub ah, cl                  ; CL <= DESK_NZ, so CF stays 0
.out:
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; desk_free - the first cell nothing is shown in
; out: CF = 0 AL = the cell; CF = 1 every cell on this screen is taken
; clobbers: AX, flags
; -----------------------------------------------------------------------------
desk_free:
    xor ax, ax
.s:
    cmp al, [desk_ncell]
    cmc                         ; CF = 1 once past the last cell
    jc .ret
    call desk_owner             ; CF = 1 free...
    cmc                         ; ...so CF = 0 is the answer
    jnc .ret
    inc ax
    jmp short .s
.ret:
    ret

%endif

; -----------------------------------------------------------------------------
; desk_cmark - cell AL owes a repaint: post it (SPEC.md 26.9)
; in:  AL = a cell
; out: nothing (all registers preserved)
;
; A volume comes and goes with the gfx lock possibly HELD (a driver adds one
; from a Control Panel click), so nothing here draws: it sets the cell's bit
; and posts [desk_zdirty], and ui_task's idle pass hands the set to
; desk_zones_paint - SPEC.md 26.3's deferral, with CELLS where it had a
; high-water mark of ordinals.
; -----------------------------------------------------------------------------
desk_cmark:
    cmp al, DESK_CMAX           ; DSL_NONE, and anything past the grid, is no
    jae .no                     ; cell: [desk_cdirty] has a bit for each cell
    push ax                     ; and none past them (SPEC.md 26.9.4)
    push bx
    call desk_cbit
    or [bx+desk_cdirty], ah
    mov al, 1
    mov [desk_zdirty], al
    mov [ui_post], al           ; ...and SAY SO once (SPEC.md 13.13)
    pop bx
    pop ax
.no:
    ret

; desk_cbit - cell AL's bit in [desk_cdirty]: BX = the byte, AH = the mask.
; Clobbers AH, BX.
desk_cbit:
    push cx
    mov ah, 0                   ; a cell is a whole byte: zero-extended, not
    mov bx, ax                  ; cbw's sign (and AH is a clobber)
    mov cl, bl
    and cl, 7
    mov ah, 1
    shl ah, cl
    mov cl, 3
    shr bx, cl
    pop cx
    ret

; -----------------------------------------------------------------------------
; desk_reflow - pack every FLOWING item into the first free cells (SPEC.md 26.9)
; in:  the tables, and each kind's liveness
; out: nothing (all registers preserved); every cell that changed is posted
;
; It knows NOTHING about what was added or removed - only which zones are live
; - so it is the whole of "a volume came", "a volume went", "the Wire came",
; "a shortcut was moved or removed" and "the screen changed shape". Two passes,
; and the order is the design:
;
;   1. every item lets go of its cell UNLESS it is placed, live and shown in
;      its own [desk_zpin] cell; a flowing one always does, and so does one
;      DISPLACED - shown somewhere else because its cell was taken or this
;      screen has not got it - so it tries its own cell again first;
;   2. every live item not shown, IN INDEX ORDER, takes a cell: its
;      [desk_zpin] if this screen has it and it is free, else the first free
;      one. Index order is volumes, then the service item, then shortcuts, so
;      the Wire is after the drives whichever driver loaded first. A shortcut
;      with no cell of its own is PLACED wherever it lands.
;
; [desk_zpin] IS NEVER FORGOTTEN HERE (SPEC.md 26.9.3). A placed item whose
; cell this screen has not got is shown in the first free one and keeps its
; own, so a layout made on a 1024x768 VESA desktop survives the boot's first
; pass - run on the VGA's 42 cells, before VESA.DRV switches the display -
; and any trip through a smaller screen. Only the user (a drag, a remove) and
; OSAPI_DESK_ITEM write it.
;
; THE PAINT IS A DIFF. Pass 1 copies every [desk_zslot] into [desk_zold], and
; pass 2 posts the old cell and the new one of each zone whose two differ - so
; an item that went nowhere costs nothing, however many passes ran.
;
; A WISH IS A PLACED CELL NOT YET SHOWN. OSAPI_DESK_ITEM writes the cell its
; caller asked for into [desk_zpin], and pass 2 gives it that cell if it can
; and the first free one if it cannot - so "the slot you ask for, or the first
; available" is this routine and nothing new. A wish of DSL_NONE flows.
;
; NOTHING HAPPENS UNTIL [desk_ready]. The boot reads SYSTEM.CFG - the placed
; cells - and then the drivers add their volumes one at a time; a pass run
; between the two would show a placed hard disk's cell bare because its volume
; had not arrived yet. kmain sets the byte once everything is in and runs the
; first pass itself.
; -----------------------------------------------------------------------------
%ifndef KERN_SMALL              ; (kern_small's - one pass, every live volume
                                ; in index order to the next cell - is written
                                ; into its one caller, DESK_ROWCALC: kernel
                                ; size pass 15)
desk_reflow:
    cmp byte [desk_ready], 0
    je desk_free.ret            ; a `ret` in short reach (desk_free's own) -
    call kentc_di               ; this one's was five bytes off the far end
    xor di, di                  ; --- 1: let go -----------------------------
.a:
    mov al, [di+desk_zslot]
    mov [di+desk_zold], al      ; (the paint's memory)
    cmp al, [desk_ncell]        ; a cell this screen has not got - and NOT
    jae .rel                    ; SHOWN, DSL_NONE being past every
                                ; [desk_ncell] (<= DESK_CMAX): .rel stores the
                                ; DSL_NONE it already holds (kernel size pass
                                ; 21, -4: its own compare)
    cmp al, [di+desk_zpin]
    jne .rel                    ; flowing (DSL_NONE), or displaced
    mov bx, di
    call desk_live
    jz .rel                     ; placed and gone: bare, [desk_zpin] kept
    call desk_owner             ; placed, live and home: it stays - unless
    mov bx, di                  ; an EARLIER item is in that cell, which only
    cmp ah, bl                  ; a damaged SYSTEM.CFG can say: then it is a
    je .an                      ; wish again, placed in pass 2 (desk_owner
.rel:                           ; answers the lowest zone, so never a later)
    mov byte [di+desk_zslot], DSL_NONE
.an:
    inc di
    cmp di, DESK_NZ
    jb .a
    xor di, di                  ; --- 2: place, in index order ---------------
.c:
    cmp byte [di+desk_zslot], DSL_NONE
    jne .post                   ; shown: placed, home, and staying
    mov bx, di
    call desk_live
    jz .post                    ; dead: not shown, [desk_zpin] as it is
    mov al, [di+desk_zpin]      ; live and PLACED: its own cell back, if this
    cmp al, [desk_ncell]        ; screen has it and nothing else is in it -
    jae .first                  ; which is also what a wish is. DSL_NONE is
    call desk_owner             ; past every [desk_ncell] (<= DESK_CMAX), so
    jc .take                    ; a flowing item goes to .first here
.first:
    call desk_free              ; ...else the first free one, the cell of its
    jc .post                    ; own kept (none free: it is not shown)
%ifdef OS88_SHORTCUTS
    cmp di, DESK_SC0            ; a SHORTCUT with no cell of its own is
    jb .take                    ; placed wherever it lands
    cmp byte [di+desk_zpin], DSL_NONE
    jne .take
    mov [di+desk_zpin], al
%endif
.take:
    mov [di+desk_zslot], al
.post:
    mov al, [di+desk_zold]      ; --- ...and post what moved: the cell it was
    mov ah, [di+desk_zslot]     ; shown in and the cell it is, when the two
    cmp al, ah                  ; differ (desk_cmark passes over DSL_NONE)
    je .cn
    call desk_cmark
    mov al, ah
    call desk_cmark
.cn:
    inc di
    cmp di, DESK_NZ
    jb .c
    jmp kretc_di

%endif


; -----------------------------------------------------------------------------
; desk_zones_paint - spend the posted cells (SPEC.md 26.9)
; in:  the gfx lock HELD; [desk_cdirty]
; out: nothing (all registers preserved)
;
; One wm_paint_dmg (SPEC.md 11.91) per cell that changed: the dither clipped to
; that cell, whatever is shown in it, and only the windows that overlap it. A
; mount at the end of a column is one cell. Nothing between two columns is
; ever painted, so SPEC.md 26.3's phantom column cannot come back. No window
; moved, so the pass is told it uncovered nothing and promotes nobody (SPEC.md
; 11.91.6) - on kern_big that leaves a window over the cell untouched, the
; cell being drawn only where it shows.
; -----------------------------------------------------------------------------
desk_zones_paint_x:
    call kentc_di
%if DESK_CMAX == 255
    mov si, -256                ; kern_big: SI's LOW BYTE is the cell, and the
                                ; loop ends where SI reaches 0 - an `inc` and a
                                ; `js` for the 16-bit compare 255 cannot make
                                ; short (kernel size pass 21, -3). Cell 255 is
                                ; DSL_NONE, which desk_cmark never marks, and
                                ; its bit is the last of [desk_cdirty]'s 32
                                ; bytes, so walking it costs one bit test at
                                ; most. desk_cbit and desk_cell_xy both read
                                ; AL alone (each zero-extends it)
%else
    xor si, si
%endif
.c:
    mov ax, si
    call desk_cbit
    cmp [bx+desk_cdirty], bh    ; BH = 0: a cell's byte is cell / 8, below 32
    jne .bit                    ; (kernel size pass 21: -1 against the imm8)
    or si, 7                    ; a clean BYTE: past its eight cells at once,
    jmp short .n                ; so DESK_CMAX's 255 cost 32 compares idle
.bit:
    test [bx+desk_cdirty], ah
    jz .n
    xor [bx+desk_cdirty], ah    ; ...known SET, so xor clears exactly it (kernel
                                ; size pass 16: -2 against `not` and `and`)
    mov ax, si
    call desk_cell_rect
    mov word [wm_dmg_stwin], 1  ; NOTHING WAS UNCOVERED - no window moved
    mov word [wm_dmg_st1+4], 8000h ; (SPEC.md 11.91.6): 11.91.2's vacated
                                ; rect, armed EMPTY (x2 = -32768 meets no rect)
                                ; for a "moved window" at 1, which is none.
                                ; Every window over the cell is then owed only
                                ; what the clipped cell and the dither reached
                                ; - on BOTH kernels: where kern_small draws a
                                ; zone whole, [wm_dmg_zb] owes those windows
    mov byte [wm_dmg_npro], 1   ; ...and so nothing was PROMOTED: the front
                                ; window is the one it was. Both kernels
    KDOOR wm_paint_dmg
.n:
    inc si
%if DESK_CMAX == 255
    js .c                       ; ...through cell 255, which nothing marks
%else
    cmp si, DESK_CMAX           ; ...and DSL_NONE is never painted
    jb .c
%endif
    jmp kretfc_di

; =============================================================================
; GEOMETRY - one cell, for every kind
; =============================================================================

; -----------------------------------------------------------------------------
; desk_cell_xy - cell AL's origin (SPEC.md 26.9)
; in:  AL = a cell
; out: AX = its left column, DX = its top row
; clobbers: AX, DX (the outputs), flags
; -----------------------------------------------------------------------------
desk_cell_xy:
    push bx
    mov ah, 0                   ; AL is a CELL, a whole byte: zero-extended
    cwd                         ; (AX < 8000h: DX = 0)
    div word [desk_rows]        ; AX = column, DX = row within it
    xchg ax, dx                 ; AL = the row, DX = the column
    mul byte [desk_zstep]       ; BYTE multiplies, so DX rides through the
    add ax, DESK_ZY0            ; first and CX is never touched (kernel size
    xchg ax, dx                 ; pass 21, -5, and faster): a row is below
    mov bl, DESK_PX             ; [desk_rows] and a pitch below 256, and a
    mul bl                      ; column is a cell over at least one row - so
    mov bx, [vid_desk_zx]       ; each operand is a byte and each product a
    sub bx, ax                  ; word. Columns run LEFTWARDS from the right
    xchg ax, bx                 ; edge
    pop bx
    ret
%if DESK_PX > 255 || DESK_ZSTEP > 255 || DESK_ZSTEP_S > 255
  %error "desk_cell_xy multiplies by the pitch and the step as BYTES"
%endif


; -----------------------------------------------------------------------------
; desk_zone_xy - a SHOWN zone's cell origin
; in:  AL = zone index
; out: CF = 0, AX = left, DX = top; CF = 1 not shown (AX, DX undefined)
; clobbers: AX, DX, flags
; -----------------------------------------------------------------------------
desk_zone_xy:
    call desk_zs
    jnc desk_cell_xy
    ret

; -----------------------------------------------------------------------------
; desk_zone_rect - one zone's DRAWN rect; desk_cell_rect the same for a cell
; in:  AL = a shown zone / a cell
; out: AX = x1, BX = y1, CX = x2, DX = y2 (inclusive)
; clobbers: the four outputs
;
; The cell plus the caption's overhang each side: what the refill erases, what
; the damage covers and what a click hits.
; -----------------------------------------------------------------------------
desk_zone_rect:
    call desk_zone_xy
    jmp short desk_rect_ax
desk_cell_rect:
    call desk_cell_xy
desk_rect_ax:                   ; ...and the arithmetic alone, for a caller
    mov bx, dx                  ; already holding the origin
    add dx, [desk_zh1]
    mov cx, ax
    add cx, DESK_CW + DESK_ZOVER - 1
    sub ax, DESK_ZOVER
    ret

; -----------------------------------------------------------------------------
; desk_caprect - a zone's caption and the white rect that HUGS it (SPEC.md 26.4)
; in:  AL = a shown zone
; out: AX = x1, BX = y1, CX = x2, DX = y2 of the white rect; ES:SI -> the
;      caption. The pen is (AX + DESK_ZOVER, BX + 2).
; clobbers: AX, BX, CX, DX, SI, ES (the outputs), flags
;
; THE CAPTION first, in line (it was desk_zone_label, a routine with this one
; caller - kernel size pass 14: its AX/BX bank was this routine's own, -8). A
; volume's row names itself or is derived as 'A:' (SPEC.md 26.4); the service
; item's was copied in at registration (26.7); a shortcut's is read IN PLACE,
; out of its claim row (26.8.1) - which is why the answer is a far pointer,
; and why every reader of it takes ES:SI.
;
; Measured at paint for every kind, centred UNDER THE PICTURE. One routine
; draws it and one highlight inverts it, so the two cannot disagree about
; where it is.
;
; Under the picture and not in the cell, because the picture is not in the
; cell's middle: DESKPIC puts the column on the byte grid (SPEC.md 26.9.9),
; up to 4 px off centre, and a caption centred on the cell then sat that far
; to one side of its icon - `CD-ROM` 3 px left of its disc. So the pen moves
; by what the picture moved, and is then held inside the cell: the refill
; that erases a cell erases the cell and no more, so a wide shortcut caption
; cannot follow its picture past an edge.
; -----------------------------------------------------------------------------
desk_caprect:
    push bp
    push ax                     ; (AL is spent by the letter below)
    push ds
    pop es
%ifndef KERN_SMALL
    cmp al, DESK_SVZ
    jb .vol
    mov si, desk_svc_cap
  %ifdef OS88_SHORTCUTS
    je .lbl
    call sc_row                 ; ES:BX = the record
    lea si, [bx+SC_R_CAP]
  %endif
    jmp short .lbl
.vol:
%endif
    mov bl, al
    call dsk_vol_slot_x
    lea si, [bx+DV_LBL]
    cmp byte [si], 0
    jne .lbl                    ; the row named itself
    mov si, desk_lbl_gen        ; the DRIVE LETTER, built in place (SPEC.md
    add al, 'A'                 ; 26.4) - 'A:', as every other surface in this
    mov [si], al                ; OS writes a drive
.lbl:                           ; ES:SI -> the caption
    mov bp, font_width_x
    call ct_cw_mem_disp         ; AX = its width
%ifdef OS88_SHORTCUTS
    ; The picture column is DESKPIC's: the cell's left + DESK_PICX + 4, down
    ; to a multiple of 8, so it sits 4 - ((left + 4) AND 7) px off the cell's
    ; middle (-3..+4) - DESK_PICX being a multiple of 8 itself (asserted
    ; above). That and the centring's own +4 are one term: CX starts as the
    ; centred offset PLUS 4, and the pen is CX less (left + 4) AND 7. BP is
    ; the scratch, banked at entry for font_width_x (kernel size pass 14:
    ; this was DESKPIC on a DX banked for it, 7 bytes more)
    xchg ax, bx                 ; BX = the width
    cmp bx, DESK_CW
    jbe .fit
    mov bx, DESK_CW             ; wider than the cell: keep the rect inside
.fit:                           ; what the refill erases (the pen pins below)
    mov cx, DESK_CW + 8
    sub cx, bx
%else
    mov bx, ax
    mov cx, DESK_CW
    sub cx, bx
    jns .fits
    xor cx, cx                  ; wider than the cell: pin it to the left and
    mov bx, DESK_CW             ; keep the rect inside what the refill erases
.fits:
%endif
    shr cx, 1                   ; CX = the pen's offset in the cell (+ 4 on
    pop ax                      ; kern_big)
    call desk_zone_xy           ; AX = cell left, DX = cell top
%ifdef OS88_SHORTCUTS
    mov bp, ax
    add bp, 4
    and bp, 7
    sub cx, bp                  ; the pen follows the picture
    jns .lo
    xor cx, cx                  ; ...but not past the cell's left
.lo:
    mov bp, DESK_CW
    sub bp, bx                  ; BP = the last pen offset the cell holds
    cmp cx, bp
    jle .hi
    mov cx, bp                  ; ...nor past its right
.hi:
%endif
    add ax, cx                  ; AX = the pen
    lea cx, [bx+DESK_ZOVER-1]
    add cx, ax                  ; x2
    sub ax, DESK_ZOVER          ; x1
    add dx, [desk_zh1]          ; y2 is the cell's bottom...
    mov bx, dx
    sub bx, DESK_LBLH - 1       ; ...and y1 the label band's top
    pop bp
    ret

; =============================================================================
; DRAWING - one routine, three picture sources
; =============================================================================

; -----------------------------------------------------------------------------
; desk_paint_mask - draw the zones desk_dmg_zones collected into [desk_dmgm];
;              AX (wm.inc's "any" word) is not read. Lock held. On kern_big
;              wm_dmg_gray has already drawn them into its region and emptied
;              the mask (desk_zones_r, SPEC.md 11.91.6), so what is left here
;              is drawn whole and its box grown (below). All
;              registers preserved. (desk_paint, every zone whole, was the
;              layered wm_paint_all's, and went with it: SPEC.md 11.91.7.)
; -----------------------------------------------------------------------------
desk_paint_mask_x:
    push ax
%ifdef KERN_BIG                 ; kern_small's loop spends AX and CX alone -
    push bx                     ; desk_draw_zone keeps every register - so it
%endif                          ; banks those two and pops its own (kernel
    push cx                     ; size pass 21, -2 there)
%ifdef KERN_BIG
    push dx
%endif
    xor cx, cx
.next:
%if DESK_NZ > 16
    shl word [desk_dmgm], 1     ; zone CL's bit, top of the dword first:
    rcl word [desk_dmgm+2], 1   ; desk_dmg_zones rotated zone 0 in LAST
%else
    shl word [desk_dmgm], 1     ; ...of the WORD, on a kernel with 16 zones
%endif                          ; or fewer (kern_small's four: size pass 20)
    jnc .skip
    mov al, cl
    call desk_draw_zone         ; a zone not shown draws nothing
%ifdef KERN_BIG
    ; ...and on kern_big, what desk_zones_r left in the mask - a touched zone
    ; wm_dmg_gray could not draw into its region (an overflow: every ground,
    ; Color's and a wallpaper's included, goes into it since the owner's
    ; D16) - is drawn WHOLE, so its box is grown and every window over
    ; it is owed a repaint (11.91's per-window test): the old answer, kept
    ; for those. (desk_zone_whole, written at its one call: kernel size pass
    ; 20. desk_draw_zone keeps AL, the zone desk_zone_rect reads.)
    push cx                     ; the zone counter: the rect takes CX
    call desk_zone_rect
    call KERNEL_SEG:cw_wm_dmg_zadd
    pop cx
%endif
.skip:
    inc cx
    cmp cl, DESK_NZ
    jb .next
%ifdef KERN_BIG
    jmp kretfc_dx
%else
    pop cx
    pop ax
    retf
%endif

; -----------------------------------------------------------------------------
; desk_dmg_zones - which zones does the damage rect touch?
; in:  [wm_dmg_*] (wm.inc); [wm_dmg_zb] EMPTY; caller holds the gfx lock
; out: [desk_dmgm] = the zones, for desk_paint_mask. kern_small: a zone the
;      pass reveals NONE of is left out (SPEC.md 11.91.6), and [wm_dmg_zb] =
;      the box of the rest (a zone is redrawn whole, so a window over one has
;      to be marked too - per window, by wm_dmg_wins); on kern_big
;      desk_zone_clip makes both decisions at the draw. The DAMAGE is not
;      grown: folded in, it damaged every window the box reached rather than
;      the ones over a zone (SPEC.md 11.91). AX clobbered - and on
;      kern_small SI, wm_zone_r's: its one caller there is wm_paint_dmg, whose
;      next read of SI follows its own write (.promote) - everything else
;      preserved.
;
; THE MASK IS A DWORD now, zone z at bit 31-z: shortcuts and drives share one
; index space (SPEC.md 26.9) and it is 24 zones on kern_big. Rotated in from
; the LAST zone to the first, so nothing has to be zeroed - the low bits are
; never read.
; -----------------------------------------------------------------------------
%if DESK_NZ > 32
  %error "desk: the zone mask is ONE DWORD - a zone past bit 31 would silently stop being repainted by every damage-driven path"
%endif
desk_dmg_zones_x:
    push bx
    push cx
    push dx
    push di
    mov di, DESK_NZ
.zone:
    dec di
    mov ax, di
    call desk_zs
    cmc
    jnc .r                      ; not shown: shift in a 0
    call desk_cell_rect
    call KERNEL_SEG:cw_wm_dmg_hit   ; CF = 1: it touches the damage
%ifdef KERN_SMALL
    jnc .r
    push ax
    push bx
    push cx
    push dx
    call KERNEL_SEG:cw_wm_zone_r    ; ...but is any of it REVEALED? It spends
    pop dx                      ; SI too, which this routine's one kern_small
                                ; caller (wm_paint_dmg) writes before it next
                                ; reads it (kernel size pass 21, -2). `pop`
                                ; writes no flag
    pop cx
    pop bx
    pop ax
    jc .grow                    ; overflowed: say yes
    jz .r                       ; wholly under frames: CF = 0, not drawn
.grow:
    call KERNEL_SEG:cw_wm_dmg_zadd  ; drawn whole: the zones' box grows to it
    stc
%endif
.r:
%if DESK_NZ > 16
    rcr word [desk_dmgm+2], 1
    rcr word [desk_dmgm], 1
%else
    rcr word [desk_dmgm], 1     ; (one word holds them all: desk_paint_mask)
%endif
    or di, di
    jnz .zone
    pop di
    pop dx
    pop cx
    pop bx
    retf

; -----------------------------------------------------------------------------
; desk_click - desktop hit test, called by ui.inc when wm_hit found no window
;              under an EVT_MDOWN. NO lock held. An item: select it, and a
;              second click within DESK_DBLT ticks opens it; on kern_big a
;              press that then travels FM_DRAGMIN px MOVES it, whatever it
;              is (SPEC.md 26.9). Bare desktop: clear the selection.
; ins:  CX = x, DX = y. outs: none (all registers preserved)
; -----------------------------------------------------------------------------
desk_click_x:
    call kentc_bp
    call desk_hit               ; AL = the zone, or 0xFF and CF on a miss
    jc .sel
    call desk_select            ; CF = 1: the second click of a double
    jnc .drag
    call desk_open
    jmp short .out
.sel:
    call desk_select            ; a miss clears the selection
%ifdef OS88_SHORTCUTS           ; (without them .drag IS .out, and .sel falls
    jmp short .out              ; in: kernel size pass 21, -2 on kern_small)
.drag:
    mov cx, di                  ; the press that selected it is the press that
    mov dx, si                  ; drags it: fm_drag's own four pixels, waited
    call ct_cw_gfx_lock         ; out with the lock free inside the wait
    call fm_dgwait              ; CF = 1: let go where it was pressed - a click
    jc .u
    mov al, [desk_sel]          ; past them the gesture is CTRL.DRV's, which
    mov ah, SC_OP_MOVE          ; has to load to write SYSTEM.CFG anyway
    call sc_modcall
.u:
    call ct_cw_gfx_unlock
%else
.drag:
%endif
.out:
    jmp kretfc_bp

; -----------------------------------------------------------------------------
; desk_hit - the zone whose drawn rect holds a point
; in:  CX, DX = the point
; out: CF = 0 AL = the zone; CF = 1 AL = 0xFF, none. DI, SI = the point
; clobbers: AX, BX, CX, DX, BP
; -----------------------------------------------------------------------------
desk_hit:
    mov di, cx
    mov si, dx
    mov bp, DESK_NZ
.n:
    dec bp
    js .miss
    mov ax, bp
    call desk_zone_xy
    jc .n                       ; not shown
    call desk_rect_ax
    cmp di, ax
    jb .n
    cmp di, cx
    ja .n
    cmp si, bx
    jb .n
    cmp dx, si                  ; the last compare leaves CF = 0 on a hit
    jb .n
    SKIPF1                      ; ...and test al, imm8 over .miss's stc keeps
.miss:                          ; it so, into the ONE tail (kernel size pass
    stc                         ; 16, -1)
    xchg ax, bp                 ; AL = the zone; on a miss AX = 0xFFFF
    ret

; -----------------------------------------------------------------------------
; desk_select - make AL the desktop's selection (0xFF = none); the ONE writer
;               of [desk_sel]
; in:  AL; NO lock held
; out: CF = 1 AL was ALREADY the selection and this is its second click
;      within DESK_DBLT ticks - a double-click; CF = 0 otherwise
; clobbers: AH, BX, flags
;
; The click's birth tick (EV_C) is stamped on every call, so a slow second
; click restarts the window. On kern_small the store is INSIDE the lock hold,
; because desk_zone_redraw's partial case FLIPS the highlight rather than
; redrawing it (SPEC.md 26.2); kern_big repaints the two CELLS, there and
; then, by the path a mount takes (desk_zones_paint) - drawn once and only
; where they show, so a flip has nothing left to save (SPEC.md 26.9.9). It
; also keeps Locator's File > Remove Shortcut current - live while a shortcut is the selection, greyed otherwise
; - so the menu and the right-click's popup, which IS that item, cannot
; disagree. Its greyed twin is ONE byte before it, so live is a carry added.
; -----------------------------------------------------------------------------
desk_select:
    mov bx, [ui_click_t]
    sub bx, [desk_clkt]         ; BX = ticks since the last click, wrap-safe
    add [desk_clkt], bx         ; ...and the stamp is now this click's
    mov ah, [desk_sel]
    cmp ah, al
    jne .chg
    cmp bx, DESK_DBLT           ; the same one: CF = 1 inside the window
    ret
.chg:
    call ct_cw_gfx_lock
    mov [desk_sel], al
%ifdef OS88_SHORTCUTS
    push ax
    sub al, DESK_SC0
    cmp al, SC_MAX              ; CF = 1: a shortcut
    mov ax, sc_s_remx
    adc ax, 0
    mov [menu_items_file+2], ax
    pop ax
%endif
    xchg al, ah
    call .one                   ; the old one loses it...
    xchg al, ah
    call .one                   ; ...and the new one gains it
%ifdef OS88_SHORTCUTS
    COLDCALL desk_zones_paint_x
%endif
    call ct_cw_gfx_unlock
    clc
.r:
    ret
.one:
    cmp al, 0xFF
    je .r
%ifdef OS88_SHORTCUTS
    push ax
    call desk_zs                ; its cell, posted...
    jc .o
    call desk_cmark
.o:
    pop ax
    ret
%else
    jmp desk_zone_redraw
%endif

; -----------------------------------------------------------------------------
; desk_unsel_x - the FOCUS left the desktop: nothing on it stays selected
;                (SPEC.md 26.9.5)
; in:  nothing. out: nothing; every register and the flags preserved.
; FAR, from menu_activate - the one place every focus change passes (a click,
; a raise, a window that opens, the window under a closed one) - which draws
; nothing and takes no lock. So neither does this: it forgets the selection
; and POSTS the item's cell, and ui_task's desk_zones_paint repaints that
; cell whole without the highlight. A repaint and not desk_zone_redraw's
; flip: no XOR is outstanding, so there is no pairing to keep.
; -----------------------------------------------------------------------------
desk_unsel_x:
    pushf
    push ax
    mov al, 0xFF
    xchg al, [desk_sel]
%ifdef OS88_SHORTCUTS
    mov word [menu_items_file+2], sc_s_remx ; ...so Remove Shortcut greys,
                                ; desk_select's other half - and harmlessly
                                ; again when nothing was selected, which
                                ; already left it there
    call desk_select.one        ; 0xFF = nothing was selected; else its cell
                                ; (if shown) owes a repaint - .one's body, a
                                ; copy of which stood here (kernel size pass 9)
%else
    cmp al, 0xFF
    je .o                       ; nothing was selected
    call desk_zs                ; AL = its cell; CF = 1 not shown
    jc .o
    call desk_cmark
.o:
%endif
    pop ax
    popf
    retf

; -----------------------------------------------------------------------------
; desk_open - a double-click, or Enter, on zone AL: deselect, then dispatch
; in:  AL = a zone; NO lock held. out: nothing; clobbers AX, BX, flags
; -----------------------------------------------------------------------------
desk_open:
    push ax
    mov al, 0xFF
    call desk_select
    pop ax
%ifdef OS88_SHORTCUTS
    cmp al, DESK_SVZ
    je .svc
    jb .vol                     ; ...the shortcuts last, so neither branch to
    jmp sc_open                 ; a far label is a 5-byte inverted pair - the
.vol:                           ; `jae sc_open` this was is (kernel size pass
                                ; 9). A shortcut opens BY NAME (SPEC.md 26.8.5)
%elifndef KERN_SMALL
    cmp al, DESK_SVZ
    je .svc
%endif
    jmp files_open_drive_x      ; AL = drive; locks internally (SPEC.md 22)
%ifndef KERN_SMALL
.svc:
    call KERNEL_SEG:cw_ui_svc_open  ; front it, or run it out of SYSTEM/
    ret                             ; (SPEC.md 28.3.2)
%endif

%ifndef OS88_SHORTCUTS
; -----------------------------------------------------------------------------
; desk_zone_redraw - flip one zone's SELECTION outside wm_paint_all
; in:  AL = zone index, whose selection state has just changed; caller holds
;      the gfx lock
; out: nothing; preserves all registers
;
; The zone may be overlapped by a visible window and the gfx_* primitives clip
; to the SCREEN, so the region arithmetic (SPEC.md 11.3) decides, four ways:
;
;   overflow    - more than 16 fragments: the full repaint stays as last resort
;   covered     - not one pixel of the zone is on screen: draw NOTHING
;   clear air   - the whole rect is inside one fragment: redraw it unclipped
;   partial     - flip only the highlight; gfx_xor_fill clips per fragment
;
; The partial case is why the caller must have changed [desk_sel] under the
; same lock hold: XOR is exact only against pixels that still carry the
; previous state (SPEC.md 26.2). A zone that is not shown any more - its item
; went away while it was selected - has nothing on the glass to flip.
; -----------------------------------------------------------------------------
desk_zone_redraw:
    push ax
    push bx
    push cx
    push dx
    push ax                     ; the zone, for the draw below
    call desk_zone_xy           ; (desk_zone_rect's two halves, so its CF -
    jc .nonep                   ; not shown: nothing to flip - is asked with
    call desk_rect_ax           ; no bank round it: kernel size pass 21, -2)
    call KERNEL_SEG:wm_clip_rect
    jc .full
    jz .nonep
    call ct_cw_wm_clip_test
    pop ax                      ; `pop` writes no flags: clip_test's CF crosses
    jc .part
    call KERNEL_SEG:cw_wm_clip_clear
    call desk_draw_zone
    jmp short .done
.part:
    call desk_zone_hilite
    jmp short .done
.full:
    pop ax
    KDOOR wm_paint_all
    jmp short .done
.nonep:
    pop ax
.done:
    jmp kretc_dx

; -----------------------------------------------------------------------------
; desk_zone_hilite - XOR one zone's SELECTION (self-inverse: applies and
;                    removes). Caller holds the gfx lock; a clip region may be
;                    armed. In AL = zone; clobbers AX, BX, CX, DX.
;
; ONE SHAPE FOR EVERY KIND on kern_big: the picture column and the caption's
; rect. Inverting a whole 96-wide cell would read as a hole in the desktop
; (SPEC.md 26.8.2), and the picture column is where every kind's picture is.
; -----------------------------------------------------------------------------
desk_zone_hilite:
    call desk_zone_xy           ; kern_small: the drive's column, top to bottom
    mov bx, dx                  ; - picture, gap and label band - which is
    mov cx, ax                  ; what a drive always inverted. A cell there IS
    add cx, DESK_ZW - 1         ; the column, so this is the whole zone
    add dx, [desk_zh1]
    jmp ct_cw_gfx_xor_fill      ; the NEAR trampoline, so a tail jump is safe
%endif

; -----------------------------------------------------------------------------
; desk_draw_zone - repaint one zone from scratch: the desktop ground (its
;                  dither is pixel-parity, so it meets the surroundings), the
;                  picture, the caption, and the highlight when selected.
; ins:  AL = zone index; caller holds the gfx lock; a region may be armed
; outs: none (all registers preserved; [gfx_color] restored)
;
; THREE PICTURE SOURCES and one of everything else (SPEC.md 26.9):
;   KERNEL  a volume: one of [desk_pico]'s run records (SPEC.md 25.7)
;   DRIVER  the service item: the driver paints it (26.7)
;   CACHE   a shortcut: its stored 16x16 body, and the badge beside it (26.8.3)
; -----------------------------------------------------------------------------
%ifdef OS88_SHORTCUTS
; EVERY PIXEL ONCE (SPEC.md 26.9.9): the ground goes ROUND the picture column
; and the caption, never under them, and each of those two is composed in RAM
; and put down by ONE gfx_blit1 - which is exact against any region armed,
; however many fragments it has and wherever their edges fall (5.4.2.7,
; 5.4.2.8). So a cell drawn into wm_dmg_gray's region (desk_zones_r) is drawn
; only where it shows, in one call per piece and with no pass of its own per
; fragment.
desk_draw_zone:
    call kentc_bp               ; AX..BP, and ES below: kretc_es's frame
    push es                     ; (kernel size pass 17: eight pushes were -4)
    mov ah, [gfx_color]         ; read ABOVE cw_thm_desk, which writes it
    push ax
    push word [gfx_b1ink]       ; THE PEN, banked and put to rest: desk_col and
    mov word [gfx_b1ink], CBLACK*256 + CWHITE   ; desk_cap emit with
                                ; gfx_blit1, and the pen lives as long as the
                                ; LOCK HOLD (SPEC.md 5.4.2.2) - a package's
                                ; callback that set one and then repainted,
                                ; or a drag's hold after a package's paint,
                                ; drew every cell in that package's colours
    mov [desk_zdrv], al
    call desk_zone_xy
    jc .done                    ; not shown: nothing to draw
    mov [desk_zx], ax
    mov [desk_zy], dx
    call desk_colr              ; the ground beside the picture column...
    call desk_g2
    mov al, [desk_zdrv]
    call desk_caprect           ; ...and beside the caption
    call desk_g2
    call desk_col
    call desk_cap
.done:
    pop word [gfx_b1ink]
    pop ax
    mov [gfx_color], ah
    jmp kretc_es                ; ES, BP and DI, then the rest

; desk_colr - zone [desk_zdrv]'s PICTURE COLUMN: AX..CX its 32 columns, on the
; byte grid (DESKPIC), BX..DX the picture box and the gap under it - every row
; above the caption's band
desk_colr:
    mov ax, [desk_zx]
    DESKPIC ax, al
    mov cx, ax
    add cx, DESK_ZW - 1
    mov bx, [desk_zy]
    lea dx, [bx-DESK_LBLH]      ; DX = the same sum (kernel size pass 21, -2;
    add dx, [desk_zh1]          ; no caller reads the flags)
    ret

; desk_g2 - the ground in rows BX..DX of the cell, either side of AX..CX
desk_g2:
    push cx
    mov cx, ax
    dec cx
    mov ax, [desk_zx]
    sub ax, DESK_ZOVER
    call desk_gfill
    pop ax
    inc ax
    mov cx, [desk_zx]
    add cx, DESK_CW + DESK_ZOVER - 1
desk_gfill:                     ; ...and AX,BX..CX,DX alone, if not empty
    cmp ax, cx
    jg .no
    call KERNEL_SEG:cw_thm_desk
.no:
    ret

; desk_bpat - the ground as a band says it: BH an even row's byte, BL what an
; odd row XORs it with (gfx_fill_gray's phase is the ABSOLUTE row's, and every
; band here starts on the byte grid, so an even x). CF = 1: Color's teal, a
; third colour a 1bpp band cannot say. Clobbers BX.
desk_bpat:
    mov bx, 0AAFFh              ; SPEC.md 26's dither...
%ifdef OS88_THEME
%ifdef OS88_WALL
    cmp word [WLFP], mod_gone   ; ...unless a WALLPAPER is the ground (SPEC.md
    jne .col                    ; 136.5 item 1): WALL.DRV's slot is armed only
%endif                          ; while it is held, and a band cannot say a
                                ; tile - so Color's path, thm_desk under each
                                ; icon (still cut out of the damage region by
                                ; desk_zones_r, as on every ground)
    cmp byte [thm_deskc], THM_DITHER
    je .ok                      ; (equal: CF = 0)
    xor bx, bx                  ; ...or Dark's black
    cmp byte [thm_deskc], CBLACK
    je .ok
.col:
    stc
.ok:
%endif
    ret

; desk_col - the picture column: composed in ico_band - the ground, the
; picture (every icon entry lands there while [ico_bnd] is set, the Wire
; driver's OSAPI_ICON_DRAW included) and the selection, which is the band
; inverted, exactly desk_zone_hilite's XOR - and put down by one blit. Color
; draws it the way it always did. Clobbers AX..DI, BP, ES.
desk_col:
    call desk_colr
    mov [ico_bx0], ax
    mov [ico_by0], bx
    sub dx, bx
    inc dx
    mov [ico_bh], dx
    mov cx, dx
    mov dx, bx
    call desk_bpat
    jc .scr
    push ds
    pop es
    mov di, ico_band
.row:
    mov al, bh
    test dl, 1
    jz .ev
    xor al, bl
.ev:
    mov ah, al
    stosw                       ; ICO_BSTR = 4
    stosw
    inc dx
    loop .row
    inc byte [ico_bnd]
    call desk_pic
    dec byte [ico_bnd]
    mov si, ico_band
    mov dx, [ico_bh]
    call desk_issel
    jne .put
    mov di, si
    mov cx, dx
.inv:
    not word [di]
    not word [di+2]
    add di, ICO_BSTR
    loop .inv
.put:
    push ds
    pop es
    mov bp, ICO_BSTR
    mov ax, [ico_bx0]
    mov bx, [ico_by0]
    mov cx, ICO_BSTR * 8
    jmp gfx_blit1_x
.scr:
    call desk_colr              ; Color: its ground, the picture over it...
    call KERNEL_SEG:cw_thm_desk
    call desk_pic
    call desk_issel
    jne desk_ret
    call desk_colr              ; ...and its selection the way it always was
    jmp ct_cw_gfx_xor_fill

; desk_issel - ZF = 1 when the zone being drawn ([desk_zdrv]) is the selected
; one; clobbers AL. The three sites were one compare written three times
; (kernel size pass 9), and its `ret` is desk_col's as well
desk_issel:
    mov al, [desk_sel]
    cmp al, [desk_zdrv]
desk_ret:
    ret
%if ICO_BSTR != 4 || ICO_BSTR * 8 != DESK_ZW
  %error "ico_band is the 32-wide column: desk_col lays a row as two stosw and inverts it as two words"
%endif
%if ICO_BROWS != 32 + DESK_ZGAP
  %error "ico_band's rows are the tallest picture box plus DESK_ZGAP (icons.inc's ICO_BROWS)"
%endif

; desk_pic - the zone's picture at [desk_zx]/[desk_zy], into ico_band or onto
; the glass as [ico_bnd] says. Clobbers AX, BX, CX, DX, SI, DI, BP, ES.
desk_pic:
    mov cx, [desk_zx]
    mov dx, [desk_zy]
    DESKPIC cx, cl              ; the 32-wide picture, in the cell's middle
    mov bl, [desk_zdrv]
    cmp bl, DESK_SC0
    jae .link
    mov si, [desk_pico]         ; [diskette, 5.25", hard disk] at this height
    cmp bl, DESK_SVZ
    je .svcico
    ; A REDIRECTED VOLUME WHOSE DRIVER SAYS FSCAP_ICON DRAWS ITS OWN PICTURE
    ; (SPEC.md 26.4.2): the CD-ROM's disc, not a hard disk. .svcico's call,
    ; keyed on the VOLUME: the class off its row (the driver the FSV verbs
    ; reach), that class's copied DSV_CAPS, and its door's DRV_ICONV - whose
    ; answer is the CF, and drv_pkg_call refuses (CF = 1) for a class no
    ; driver publishes, so a driver that went away leaves the kernel's own
    ; icon rather than nothing. CF = 1 everywhere else - every floppy, every
    ; hard disk, a file driver without the bit - is the kernel's to draw.
    ; Written here, at its one call (kernel size pass 14: it was desk_drvico,
    ; and AX and DI are this routine's to clobber - its two calls are both
    ; desk_col's, which clobbers AX..DI - so only BL is banked)
    push bx
    call dsk_vol_slot_x         ; BX = the row
    jc .kern
    cmp byte [bx+DV_KIND], DVK_FILE
    stc
    jne .kern                   ; only a file class's DSV_CAPS means FSCAP_*
    mov al, [bx+DV_CLASS]
    call drv_cls_svc_x          ; CLSCF: ES:DI = its table, in place. ES is
    jc .kern                    ; this routine's to clobber, and the X cell
    test byte [es:di+DSV_CAPS], FSCAP_ICON ; below makes it our DS first
    stc                         ; (api_x)
    jz .kern
    mov bh, al
    mov bl, DRV_ICONV
    call KERNEL_SEG:cw_drv_pkg_call ; the driver's answer is the CF
.kern:
    pop bx                      ; (a pop writes no flag)
    jnc desk_ret                ; drawn
    call dsk_vol_fixed_x        ; the MEDIUM, not the transport (SPEC.md 18.7.2)
    jc .icon
    or al, al
    jz .flop
    add si, byte 4
    jmp short .icon
.svcico:                        ; THE DRIVER DRAWS IT (SPEC.md 26.7): no glyph
                                ; in here, so a machine with no network card
                                ; carries none. drv_pkg_call refuses (CF = 1)
    mov bx, [desk_svc_cls]      ; when no such driver is published, so one
    xchg bl, bh                 ; that went away draws nothing. (The class
                                ; and the verb are adjacent in the record's
                                ; own order, so one word and a swap give
                                ; BH = class, BL = verb: -2.) ES = our DS
                                ; is the X cell's own first act (api_x), and
                                ; it gives ES back after - nothing here reads
                                ; it: desk_cap's caption rect reloads it
    call KERNEL_SEG:cw_drv_pkg_call
    ret
.link:                          ; THE CACHE: the stored picture, drawn
    mov al, bl                  ; straight out of the claim - the record
    call sc_row                 ; carries an icon header in front of its body
    lea si, [bx+SC_R_HDR]       ; (SPEC.md 26.8.1), so the two ARE a record
    push cx                     ; for icon_draw_x, which reads ES:SI
    add cx, SC_PICX - DESK_PICX
    add dx, [desk_lky]          ; bottom-aligned on a drive's picture box, so
    mov bp, icon_draw_x         ; a row of mixed items lines up
    call ct_cw_mem_disp
    pop cx                      ; ...and the badge BESIDE it (SPEC.md 26.8.3),
    add dx, 16 - 10             ; drawn from the column's own left: its rows
    mov si, sc_bdg              ; are stored five pixels in, so it is on the
    call KERNEL_SEG:cw_icon_draw ; byte grid like every other picture here
    ret
.flop:
    call dsk_vol_slot_x         ; the KIND of diskette (SPEC.md 26.4.1):
    mov al, [bx+DV_FLAGS]       ; DVF_525 is 2, the table's second word
    and ax, DVF_525
    add si, ax
.icon:
    mov si, [si]
    call KERNEL_SEG:cw_icon_draw_ix
    ret

; -----------------------------------------------------------------------------
; ico_band_x - icons.inc's ico_draw_common while a cell composes: the record
;              into ico_band instead of onto the glass (SPEC.md 26.9.9)
; in:  CX = x, DX = y (screen), SI -> the body (mask rows, then data rows),
;      [ico_ww], [ico_h]; the band armed
; out: nothing; clobbers AX..DI, BP and [ico_h] (ico_draw_common's entry saved
;      every register, and every entry sets [ico_h] afresh)
;
; The screen pass's rule, in RAM: the mask lays white and the data black over
; it. EVERY PICTURE HERE IS ON THE BYTE GRID - the column is (DESKPIC), a
; volume's and the Wire's pictures are at its x and x + 16, a link's at + 16
; and its badge at + 0 (desksc.inc) - so a word is two band bytes as it
; stands, and an x off the grid is floored to it. A record any part of which
; is outside the band's columns is dropped whole, and so is any row outside
; its rows: nothing a cell draws is, and the test is what makes that a
; property rather than a hope.
; -----------------------------------------------------------------------------
ico_band_x:
    mov al, [ico_h]             ; <= 32
    mul byte [ico_ww]
    shl ax, 1
    mov bp, ax                  ; BP = a data word's distance from its mask's
    sub cx, [ico_bx0]
    shr cx, 1
    shr cx, 1
    shr cx, 1                   ; CX = its byte in the band (left of it: huge)
    mov ax, [ico_ww]
    shl ax, 1
    add ax, cx
    cmp ax, ICO_BSTR
    ja .out
    sub dx, [ico_by0]           ; DX = the record's top row in the band
.row:
    cmp dx, [ico_bh]            ; unsigned: above the band is huge
    jae .next
    mov di, dx
    shl di, 1
    shl di, 1                   ; ICO_BSTR = 4
    add di, cx
    add di, ico_band
    push si
    mov bh, [ico_ww]
.w:
    mov ax, [si]                ; the mask, set...
    xchg al, ah
    or [di], ax
    mov ax, [ds:si+bp]          ; ...and the data over it, cleared
    xchg al, ah
    not ax
    and [di], ax
    inc si
    inc si
    inc di
    inc di
    dec bh
    jnz .w
    pop si
.next:
    mov ax, [ico_ww]
    shl ax, 1
    add si, ax
    inc dx
    dec word [ico_h]
    jnz .row
.out:
    retf

; -----------------------------------------------------------------------------
; desk_cap - the caption's rect, composed in ico_ibuf - free here, the picture
;            being on the glass - and put down by one blit at the rect's own x,
;            whatever its byte phase (5.4.2.8). Its ground is the rect's colour,
;            white or (selected) black, and each glyph row is XORed onto it:
;            the glyphs are a pitch apart, so none meets another, and the ink is
;            the ground's complement either way - which is exactly what
;            desk_zone_hilite's XOR makes of it. Clobbers AX..DI, BP, ES.
; -----------------------------------------------------------------------------
desk_cap:
    mov al, [desk_zdrv]
    call desk_caprect           ; AX..DX the rect, ES:SI the caption
    push ax
    push bx
    sub cx, ax
    inc cx
    push cx                     ; the rect's x, y and width, for the blit
    and ax, 7
    add ax, DESK_ZOVER
    xchg ax, bp                 ; BP = the pen, in bits from the band's start
    call desk_issel
    mov ax, 0FFFFh              ; white...
    jne .g
    inc ax                      ; ...or black, selected (a WORD: kernel size
.g:                             ; pass 21, -1 against `mov ah, al`)
    push es
    push ds
    pop es
    mov di, ico_ibuf
    mov cx, DESK_TBSTR * DESK_LBLH / 2
    rep stosw
    pop es
.ch:
    es lodsb
    or al, al
    jz .put
    sub al, FONT_FIRST
    cmp al, FONT_LAST - FONT_FIRST
    ja .nx                      ; outside the face: the ground
    cbw
    mov cl, 3
    shl ax, cl
    add ax, [font_base]         ; the face wherever it is (SPEC.md 6):
    push si                     ; [font_seg]:[font_base] is glyph FONT_FIRST
    push es
    mov es, [font_seg]
    xchg ax, si                 ; ES:SI -> the glyph's eight rows
    mov di, bp
    shr di, cl                  ; (CL is still 3)
    add di, ico_ibuf + 2 * DESK_TBSTR   ; under the two-row margin
    mov cx, bp
    and cx, 7
    mov ch, 8
.gr:
    mov ah, [es:si]             ; a row, bit 7 leftmost...
    xor al, al
    shr ax, cl                  ; ...at the pen's phase, across two bytes
    xor [di], ah
    xor [di+1], al
    inc si
    add di, DESK_TBSTR
    dec ch
    jnz .gr
    pop es
    pop si
.nx:
    add bp, 8
    jmp short .ch
.put:
    push ds
    pop es
    pop cx
    pop bx
    pop ax
    mov si, ico_ibuf
    mov bp, DESK_TBSTR
    mov dx, DESK_LBLH
    jmp gfx_blit1_x
DESK_TBSTR  equ 14              ; the widest rect, 100 px, off the byte grid.
                                ; No caption is wider than twelve glyphs - a
                                ; link's SC_CAPMAX, a label's eleven - so the
                                ; last glyph's second byte is the band's 14th
%if DESK_TBSTR * DESK_LBLH > ICO_IBUF_SZ
  %error "desk_cap composes its caption in ico_ibuf"
%endif

; -----------------------------------------------------------------------------
; desk_zones_r - draw every zone [desk_dmgm] marks INTO wm_dmg_gray's region
; (SPEC.md 11.91.6), taking each one's rect out of it as it goes, so the
; dither then lays the ground round them and never under. The region is the
; damage minus every window's frame and drop-shadow L, so a cell is drawn
; exactly where it shows and marks no window; one nothing of which is revealed
; is not drawn at all. Far, from wm_dmg_gray.
; out: CF = 0 and the mask emptied but for a zone that would not fit (below),
;      on every ground - the dither, Dark, Color and a wallpaper alike (the
;      last two through desk_col's thm_desk path). CF = 1 is never answered
;      any more (the region cannot overflow here: below), and wm_dmg_gray's
;      `jc` after the call is kept only as a guard.
;
; A zone whose subtraction would OVERFLOW the region is counted first and not
; drawn: it stays in the mask, for desk_paint_mask to draw whole over the
; ground, and the region stays intact for the rest. An
; overflow here took wm_dmg_gray's `.whole` - every cell already drawn dithered
; over and drawn again, and every window in the damage repainted on top of the
; dither - and a cell column of five did it on an ordinary drag. The count is
; a BOUND on wm_clip_subr's peak (each overlapped fragment split once, into at
; most the pieces counted, and nothing it appends overlapping the zone), so a
; zone it passes cannot overflow wm_clip_add, and the subtraction's CF is not
; read. The same walk answers "is any of it revealed?" (DH, the fragments it
; overlaps), which was a wm_clip_walk of its own.
; -----------------------------------------------------------------------------
desk_zones_r_x:
    call kentc_bp               ; EVERY GROUND, ONE PATH: Color's teal and a
                                ; wallpaper's tile go into the region as the
                                ; dither does - a band cannot say them, so
                                ; desk_col lays them with thm_desk under the
                                ; picture, every primitive clipped to the
                                ; region - and the zone is cut out. There was
                                ; a bail here for both (desk_bpat's CF = 1):
                                ; the damage's ground then covered every
                                ; touched zone and desk_paint_mask drew it
                                ; whole again at the END, windows over it
                                ; with it (deskbench CGA full-screen exit
                                ; under a wallpaper: 47,757 transient pixels
                                ; against the dither's 6,657). The owner's
                                ; D16, 2026-11-30: -5 bytes. ...but on those
                                ; two grounds only a cell in ONE fragment
                                ; (D18, at the draw below)
    mov di, 33                  ; THE MASK IS A 33-BIT RING with CF: each
    mov si, wm_cl_ox1           ; step rotates the last zone's verdict in at
    mov al, -1                  ; bit 0 and the next zone's bit out of bit
.n:                             ; 31, and 33 steps put every bit back where
    clc                         ; it was - each zone's replaced by its
.k:                             ; verdict, CF = 1 still owed. Bits past
    rcl word [desk_dmgm], 1     ; DESK_NZ are nobody's (desk_dmg_zones) and
    rcl word [desk_dmgm+2], 1   ; go back 0. AL = the zone whose bit is now
    inc ax                      ; in CF (AH is nobody's); INC and DEC keep CF
    dec di
    jnz .z
.clr:
    clc                         ; (CF = 0)
    jmp kretfc_bp
.z:
    jnc .n                      ; not owed
    cmp al, DESK_NZ
    jae .n                      ; past the zones
    mov cx, [wm_clip_n]
    jcxz .n                     ; nothing left uncovered: it shows nowhere
    push ax
    push cx
    call desk_zone_rect
    mov [si], ax                ; wm_cl_ox1..oy2, wm_clip_subr's, below:
    mov [si+2], bx              ; nothing a cell draws builds a region
    mov [si+4], cx
    mov [si+6], dx
    pop cx
    mov dx, cx                  ; DL = the most the region can grow to, DH
    mov bx, wm_clip_tab         ; = how many fragments the zone overlaps.
.f:                             ; wm_clip_split puts a piece for each side
    push bx                     ; an overlapped fragment reaches past it,
    push si                     ; where the fragment was. X, then Y: BX and
    mov bp, 0xFF                ; SI each two bytes on
.ax:
    mov ax, [bx+WCR_X2]         ; (o.x1 .. o.y2 = [si] .. [si+6])
    cmp ax, [si]
    jl .fk
    cmp ax, [si+4]
    jle .f1
    inc bp                      ; a piece right (below),
.f1:
    mov ax, [bx+WCR_X1]
    cmp ax, [si+4]
    jg .fk
    cmp ax, [si]
    jge .f2
    inc bp                      ; left (above)
.f2:
    inc bx
    inc bx
    inc si
    inc si
    xor bp, 0x8000              ; bit 15: the Y pass is to come
    js .ax
    cmp bp, 0x100               ; overlapped: DH + 1, and DL + the pieces
    adc dx, bp                  ; less the one it replaces - but + 0 for
.fk:                            ; none: it shrinks, maybe not before the
    pop si                      ; others grow it, and a bound counts only
    pop bx                      ; growth
    add bx, WCR_SZ
    loop .f
    pop ax
    or dh, dh
    jz .nn                      ; no fragment: drawn nowhere, takes nothing
    cmp dl, WM_CLIP_MAX + 1
    cmc
    jc .kk                      ; it would not fit: still owed, drawn whole
    call desk_bpat              ; a ground a band cannot say (a wallpaper,
    jnc .dz                     ; Color): its picture is drawn WHOLE or not
    push ax                     ; at all (ico_core's wm_clip_test), so the
    call desk_zone_rect         ; cell goes into the region only if it lies
    call ct_cw_wm_clip_test     ; in ONE fragment - else it stays owed, for
    pop ax                      ; desk_paint_mask to draw whole (the owner's
    jc .kk                      ; D18, SPEC.md 26.9.9: QA-14, +18 .cold)
.dz:
    call desk_draw_zone
    mov bp, wm_clip_subr
    call ct_cw_mem_disp         ; CF = 0: the count above is its bound
.nn:
    clc                         ; drawn, or shown nowhere: owed no more
.kk:
    jmp .k

%else
desk_draw_zone:
    call kentc_bp               ; AX..BP for kretc_es's shape (nothing here
    push es                     ; spends DI) - kernel size pass 17, -4
    mov ah, [gfx_color]         ; read ABOVE cw_thm_desk, which under
    push ax                     ; OS88_THEME writes [gfx_color] itself
    mov [desk_zdrv], al
    call desk_zone_xy
    jc .done                    ; not shown: nothing to draw
    push dx                     ; the cell's origin, ON THE STACK across the
    push ax                     ; ground: [desk_zx]/[desk_zy] are kern_big's
                                ; desk_col and desk_pic's, and here nothing
                                ; else read them (kernel size pass 21, -11
                                ; and 4 bytes of kern_small's .bss)
    call desk_rect_ax
    call KERNEL_SEG:cw_thm_desk ; the ground under the cell and the overhang
    pop cx                      ; CX = the left, DX = the top: the picture's
    pop dx
    mov bl, [desk_zdrv]
    mov si, [desk_pico]         ; [diskette, 5.25", hard disk] at this height
    call dsk_vol_fixed_x        ; the MEDIUM, not the transport (SPEC.md 18.7.2)
    jc .icon
    or al, al
    jz .flop
    add si, byte 4
    jmp short .icon
.flop:
    call dsk_vol_slot_x         ; the KIND of diskette (SPEC.md 26.4.1):
    mov al, [bx+DV_FLAGS]       ; DVF_525 is 2, the table's second word
    and ax, DVF_525
    add si, ax
.icon:
    mov si, [si]
    call KERNEL_SEG:cw_icon_draw_ix
    mov al, [desk_zdrv]         ; --- the caption, in a white rect that hugs
    call desk_caprect           ; it (SPEC.md 26.4), drawn as one opaque run
    mov byte [gfx_color], CWHITE    ; (26.6)
    call ct_cw_gfx_fill
    mov cx, ax
    add cx, DESK_ZOVER
    lea dx, [bx+2]
    mov ax, (CWHITE << 8) | CBLACK
    mov bp, font_run_x
    call ct_cw_mem_disp
    mov al, [desk_sel]
    cmp al, [desk_zdrv]
    jne .done
    call desk_zone_hilite
.done:
    pop ax
    mov [gfx_color], ah
    jmp kretc_es                ; ES, BP, DI (banked for this) and the rest
%endif

; (desk_learn_x, a floppy's drive KIND off the medium (SPEC.md 26.4.1), is
; written in disk.inc's disk_mount_x, its one caller, since kernel size pass
; 21: -8.)

%ifndef KERN_SMALL
; -----------------------------------------------------------------------------
; osapi_desk_item - a door cell: put an ITEM on the desktop, or take one off
;                   (SPEC.md 26.9)
; in:  AL = 1 add / 0 remove; ES = the caller's segment (an X cell)
;      add, from a DRIVER:  ES:SI -> a DSV_R_SIZE service record (SPEC.md
;                           26.7), whose +39 is the cell it would like
;      add, from a PACKAGE: ES:SI -> an SC_REC link record (SPEC.md 26.8.1),
;                           whose +1 is the cell it would like
;      remove: a driver its own service item; a package the link ES:SI ->
;               the record it added, found by volume and path (a Sticky App
;               record by its path's final component) - no zone (C10)
;      0xFF as the cell is "the first free one". A package calls this from a
;      window callback - the UI task, the gfx lock held - and never from a
;      worker: a link is PERSISTED, which writes SYSTEM.CFG (SPEC.md 20.6 r7)
; out: CF = 0 done, AL = the item's zone (an add); CF = 1 refused
; clobbers: AX (the output), flags
;
; ONE DOOR, TWO CALLERS, decided by who is calling and not by a field, which
; is osapi_vol_fence's question: the caller's segment is a published driver's
; or it is not.
;
; A DRIVER gets the SERVICE item: ONE of them, transient - it goes with the
; driver - and drawn by the driver, because a picture in here is a picture
; every machine carries and most have no network card (SPEC.md 26.7). The
; strings are COPIED here at registration: font_run and ld_run_name take an
; SI relative to DS, and SS is not DS (SPEC.md 1), so each site would need a
; kernel buffer anyway. The cell it asks for is taken if the user has not
; placed the item somewhere already and the cell is free; else it flows.
;
; A PACKAGE gets a LINK - a shortcut in all but who made it: CTRL.DRV copies
; the caller's record into a row, distrusting every byte of it, places it in
; the cell it asked for or the first free one, and writes SYSTEM.CFG. That is
; the drag-out-of-a-Disk-window's own door, so it needs the system disk for
; exactly the reason a drag does (SPEC.md 26.8.7).
; -----------------------------------------------------------------------------
osapi_desk_item_x:
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call osapi_vol_fence        ; ES = the caller's; CF=1 = not a driver
    jc .pkg
    or al, al
    jz .withdraw

    ; --- a driver adds its service item ------------------------------------
    cmp word [desk_svc_seg], 0
    jne .no                     ; ONE of it
    mov ax, es                  ; the driver's segment, kept across the copy
    push ds
    push ds
    pop es                      ; ES = KERNEL_SEG, the destination...
    mov ds, ax                  ; ...and DS = the driver's, the source
    mov di, desk_svc_rec
    mov cx, DSV_R_SIZE
    cld
    rep movsb
    pop ds                      ; DS = KERNEL_SEG again, and ES already is
    mov [desk_svc_seg], ax      ; ...which is what makes the item exist
    mov byte [desk_svc_cap + DSV_CAPMAX - 1], 0
                                ; THE CAPTION IS TERMINATED HERE and not
                                ; trusted to be: it is drawn on EVERY desktop
                                ; repaint, and without a NUL font_run letters
                                ; the rest of .bss across the screen for ever
    mov al, [desk_svc_cell]     ; THE CELL IT ASKED FOR, as a wish the
    cmp byte [desk_zpin + DESK_SVZ], DSL_NONE   ; reflow grants if it can -
    jne .flow                   ; unless the user placed it already
    mov [desk_zpin + DESK_SVZ], al  ; (SYSTEM.CFG's cell wins). DSL_NONE
                                ; stays DSL_NONE: it flows
.flow:
    call desk_reflow
    mov al, DESK_SVZ
    jmp short .ok

    ; --- a driver withdraws it ---------------------------------------------
.withdraw:
    mov bx, es
    cmp bx, [desk_svc_seg]
    jne .no                     ; not yours, or there is none
    and word [desk_svc_seg], 0  ; (`and`: a byte under `mov`, flags dead -
    call desk_reflow            ; kernel size pass 16)            ; its cell is posted, and what flows after it
    jmp short .ok               ; packs up into it

    ; --- a package: a LINK, CTRL.DRV's (SPEC.md 26.8.7) ----------------------
.pkg:
    mov dx, es                  ; DX:CX = the caller's record, which survives
    mov cx, si                  ; the module's load where ES:SI would not
    or al, al
    mov ax, (SC_OP_ADD << 8) | 0xFF ; AL = 0xFF unless the module answers a
    jnz .pgo                    ; zone - and one that cannot be read answers
    mov ah, SC_OP_PDEL          ; nothing, having said why. A REMOVE is THE
.pgo:                           ; RECORD ALONE, DX:CX (ABI-BREAK-LIST C10,
    call sc_modcall             ; kernel size pass 19): CTRL.DRV finds the row
    cmp al, 0xFF                ; by it - a zone is reused, and renumbered at
    je .no                      ; boot, so it named nothing the record did not.
                                ; ONE TEST FOR BOTH VERBS (kernel size pass 21,
                                ; -10): an add answers its zone or 0xFF, and
                                ; sc_m_pdel 0 (removed, out of sc_m_del) or
                                ; 0xFF - a refusal, or no disk to read the
                                ; module from, which leaves the 0xFF going in.
                                ; 0 was never the refusal: a Sticky App closed
                                ; with its row stranded when it was
.ok:
    CLC_OR_STC .no              ; (kernel size pass 15: OSAPI_DESK_ITEM's
.out:                           ; answer is CF)
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    retf
%endif
; ...and kern_small's is a LABEL on driver.inc's `stc / retf` stub block. The
; CELL is in both kernels because a slot that exists in one build and not
; another is an ABI that depends on a knob (SPEC.md 20.8 rule 4, wm_noanim's
; precedent); no driver on that kernel can register a zone, so the body is the
; refusal, and it was a second copy of two bytes (kernel size pass 11)

section .text                   ; DATA, so back to the kernel segment (SPEC.md
                                ; 2.6 rule 1). These labels carry NO COLON,
                                ; which is why a scan keyed on `name:` missed
                                ; them and moved the lot into .cold - where DS
                                ; still names KERNEL_SEG, so desk_pico read as
                                ; garbage and the comment below came true
desk_lbl_gen db "A:", 0         ; scratch for desk_caprect's derived caption:
                                ; a volume with no label of its own is named
                                ; from its index, in place

; --- what the ADAPTER decides (SPEC.md 26.4) ---------------------------------
; Set by desk_rowcalc, which is also what vid_switch re-runs, so these follow
; the machine being moved between its two cards. In .text with real
; initialisers and not .bss, for the reason every boot-reachable table here
; is: -f bin zeroes nothing, and a zero [desk_pico] draws the interrupt
; vector table as an icon.
desk_zh1    dw 32 + DESK_ZGAP + DESK_LBLH - 1   ; ...the zone's, MINUS ONE:
                                ; every reader wants the inclusive bottom
desk_zstep  dw DESK_ZSTEP       ; zone-to-zone pitch
desk_pico   dw desk_ico32       ; -> the pictures at that height, below
%ifdef OS88_SHORTCUTS
desk_lky    dw 32 - 16          ; a shortcut's picture row in its cell: 16 on
                                ; the 32-row box, 0 on the CGA (desk_rowcalc)
%endif

; --- the pictures, per height (SPEC.md 26.4.1) - constants, never written ----
; desk_draw_zone indexes a row with DVF_525 (2) for the 5.25" diskette and 4
; for a fixed volume, so the ORDER is load-bearing and asserted
desk_ico32  dw ico_disk32, ico_f525_32, ico_hdd32
desk_ico14  dw ico_disk14, ico_f525_14, ico_hdd14
%if DVF_525 != 2
  %error "desk_draw_zone indexes desk_ico32/14 with DVF_525 as a byte offset - it must be 2, the table's second word"
%endif

section .cold                   ; ...and back to cold code for the far entries

; =============================================================================
; Far entries (SPEC.md 2.6): the resident thunks in kernel.asm far-call these,
; and these near-call the bodies above.
; =============================================================================
; -----------------------------------------------------------------------------
section .bss
desk_rows    resw 1             ; zones that fit in one column above the dock
                                ; (SPEC.md 26.9.1) - 7 on VGA, 5 on
                                ; Hercules, 4 on CGA
%ifndef KERN_SMALL
desk_ready   resb 1             ; 0 until kmain has everything in: no reflow
desk_ncell   resb 1             ; cells on this screen, <= DESK_CMAX
%endif
desk_zdirty  resb 1             ; 1 = [desk_cdirty] holds cells that owe a
                                ; repaint (SPEC.md 26.9), posted - 0 or 1
                                ; ONLY: ui_task tests it with `shr`
desk_cdirty  resb (DESK_CMAX + 7) / 8   ; ...one bit a cell
desk_zslot   resb DESK_NZ       ; THE TABLE: the cell each zone is SHOWN in
                                ; (SPEC.md 26.9.2)...
%ifndef KERN_SMALL
desk_zpin    resb DESK_NZ       ; ...the cell it is PLACED in - adjacent, so
                                ; desk_init's one fill of DSL_NONE is both...
desk_zold    resb DESK_NZ       ; ...and desk_reflow's copy of the first
DESK_ZTAB    equ 2 * DESK_NZ
%else
DESK_ZTAB    equ DESK_NZ
%endif
%if DESK_NZ > 16
desk_dmgm    resw 2             ; desk_dmg_zones -> desk_paint_mask, a dword
%else
desk_dmgm    resw 1             ; ...a word, with 16 zones or fewer
%endif
desk_sel     resb 1             ; selected ZONE index, 0xFF = none
desk_clkt    resw 1             ; click birth tick (EV_C) of the last zone click
%ifdef OS88_SHORTCUTS
desk_zy      resw 1             ; desk_draw_zone: current zone top
desk_zx      resw 1             ; ...and its left column (SPEC.md 26.1) -
%endif                          ; kern_big's: kern_small's keeps both on its
                                ; stack (kernel size pass 21)
%ifndef KERN_SMALL
; --- the SERVICE zone a driver registered (SPEC.md 26.7) ---------------------
; The record's three strings are COPIED here at registration rather than read
; far at every use: font_run and ld_run_name both take an SI relative to DS,
; and SS is not DS on this system (SPEC.md 1), so a caption staged on the
; stack is unreachable by either and each site would need a kernel buffer of
; its own anyway. [desk_svc_seg] is the registering driver's segment and 0 is
; "no zone": one compare in desk_live (its .svc arm) is the whole of what a
; machine with no such driver pays at runtime.
desk_svc_seg  resw 1            ; the driver that registered, 0 = none
desk_svc_rec:                   ; ...and the record itself, IN THE RECORD'S
desk_svc_cap  resb DSV_CAPMAX   ; OWN ORDER, so the copy is one `rep movsb`
desk_svc_file resb DSV_FILEMAX  ; the 8.3 file it launches out of SYSTEM/
desk_svc_cls  resb 1            ; its DRVC_* class...
desk_svc_vrb  resb 1            ; ...and the verb that paints the icon - the
                                ; byte after it, which desk_pic's .svcico
                                ; reads as one word
desk_svc_name resb DSV_NAMEMAX  ; the package's header name - the singleton
desk_svc_cell resb 1            ; the cell it asked for (SPEC.md 26.9)
%if ($ - desk_svc_rec) != DSV_R_SIZE
  %error "the .bss mirror and the registered record must be the same shape: osapi_desk_svc copies DSV_R_SIZE bytes into it with one rep movsb"
%endif
%endif
desk_zdrv    resb 1             ; desk_draw_zone: current ZONE index - a
                                ; BYTE, because DESK_NZ bounds it (24; 4 on
                                ; kern_small) and every reader wants AL or
                                ; BL. The saved [gfx_color] that used to sit
                                ; here is on the routine's own stack now
section .text
