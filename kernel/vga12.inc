; =============================================================================
; os8088 - vga12.inc
;
; VGA mode 12h (640x480x16, planar) primitives, region save/restore, and the
; global drawing mutex. Everything here programs the Graphics Controller
; (index 0x3CE / data 0x3CF) and Sequencer (0x3C4/0x3C5) directly - both
; byte-identical on an EGA, which runs this same code in mode 10h at 350
; rows ([vid_mono] = 0, SPEC.md 39.24). The width and stride are 640/80 on
; both, and the planar row steps are ROW_BYTES; every clip reads the live
; screen ([vid_cw]/[vid_ch], or [vid_cwm1]/[vid_chm1] in gfx_rect_setup).
;
; Conventions (SPEC.md 1, 5, 7):
;   - Solid fills use Set/Reset (GC0 = color, GC1 = 0Fh) with the Bit Mask
;     (GC8) for partial edge bytes; a read of the target byte loads the
;     latches before every masked write.
;   - XOR ops use ALU function = XOR (GC3 = 18h) with Set/Reset color 0Fh,
;     and EVERY target byte is read immediately before it is written -
;     including full interior bytes - because the ALU XORs against the latch
;     contents. rep stosb is only used for the interior of replace-mode
;     fills, where the latches are irrelevant.
;   - Every routine clips to the live screen, 0..[vid_cwm1] / 0..[vid_chm1],
;     and leaves the GC/Sequencer in the default state on return: Set/Reset
;     enable = 0, Bit Mask = FF, function = replace, rotate 0, Map Mask = 0Fh,
;     Read Map = 0, mode 0.
;   - Drawing routines run with the gfx lock held (SPEC.md 1.6), so the
;     module-private scratch variables below need no interrupt guard: the
;     mouse ISR never draws while the lock is set.
; =============================================================================

VGA_GC      equ 0x3CE           ; Graphics Controller index port (data +1)
VGA_SEQ     equ 0x3C4           ; Sequencer index port (data +1)

gfx_mono1       dw 0            ; THE WINDOW BEING DRAWN HAS DECLARED ITS
                                ; CONTENT TWO COLOURS (SPEC.md 11.96.17.1), so
                                ; font_run's planar prologue stipples a
                                ; disabled run instead of leaving it solid
                                ; CDGRAY, and gfx_pen_dis rounds the pen to
                                ; black (font_ink, the 1bpp renderer's, never
                                ; sees a VGA). Set by
                                ; wm_pkgcall (stacked, so a repaint pass that
                                ; calls several windows' callbacks answers
                                ; WHOSE) and by wm_clip_set (for a background
                                ; painter, which reaches no dispatcher);
                                ; cleared by gfx_unlock, which is [gfx_dis]'s
                                ; lifetime and for its reason. .text with a
                                ; real initialiser: -f bin zeroes nothing.
                                ; A WORD, and only its low byte is ever
                                ; written: wm_pkgcall banks it with `push
                                ; word`, which would read - and its `pop
                                ; word` would WRITE - the neighbouring byte
                                ; if this were a `db`

; --- gfx_blit1's PEN (SPEC.md 5.4.2.2) --------------------------------------
; A SET bit in a band takes the ink, a CLEAR bit the paper. The default pair
; IS the resting framebuffer state - Map Mask 0Fh with Set/Reset disabled puts
; one CPU byte in all four planes, so a set bit is colour 15 and a clear one 0
; - which is why the default costs nothing and is what every caller written
; before this got. gfx_unlock puts it back, exactly as it does [gfx_dis]:
; a pen is valid for one lock hold and no longer.
;
; ON A 1bpp ADAPTER IT IS NOT READ AT ALL. A band there already means lit and
; unlit, which is the whole of what one plane can say, so the pen has nothing
; to add and is ignored rather than refused - a refusal would blank the shape
; on two adapters of three for a caller who set a pen the third one wanted.
;
; ...UNLESS THE CALLER SAYS ITS BAND IS NOT IN SCREEN POLARITY (SPEC.md
; 5.9.3.1). band.inc composes ink-as-set-bits or paper-as-set-bits, whichever
; the display it was composed for wants, and on an EXTENDED DESKTOP the band
; meets both a 1bpp display and a colour one - so one storage cannot be right
; for both and the storage becomes a DECLARATION instead. The 1bpp arm then
; answers the one question a single plane CAN be asked: which way up the bits
; are. It is 0 for every other caller and dies with the pen, so the paragraph
; above is untouched for a package.
%ifdef KERN_BIG                 ; THE PEN IS VGA's AND NOT kern_big's PER SE:
                                ; SPEC.md 5.4.2.2's Set/Reset arithmetic is the
                                ; only reader, GFX_VGA is defined exactly when
                                ; KERN_BIG is, and gfx_blit1_x's .pvga arm is
                                ; the one path that loads the pair. The BODY
                                ; ships on both builds since SPEC.md 5.4.2.5.1
                                ; - this comment said "kern_small's gfx_blit1
                                ; is stc/ret" for a cycle after that stopped
                                ; being true, and a package was left off the
                                ; small floppies on the strength of it
                                ; (SPEC.md 24.5.5)
gfx_b1ink       db CWHITE
gfx_b1pap       db CBLACK
%if gfx_b1pap - gfx_b1ink != 1
  %error "gfx_b1ink/gfx_b1pap must stay adjacent: gfx_blit1_x's .pvga reads the pair in one word load, and band_emit_x writes it in one word store"
%endif
%ifdef BANDCOMP
gfx_b1adp       db 0            ; 0 = the band is in SCREEN polarity, 1 = a set
                                ;     bit is the pen's ink, 2 = a set bit is its
                                ;     paper and the emit may turn the band over
                                ;     to suit the display (SPEC.md 5.9.3.1).
                                ;     band_pen_x is the ONLY writer of a
                                ;     non-zero value in the tree, so a kernel
                                ;     built without the composer carries
                                ;     neither this byte nor the arms of .pen
                                ;     that read it
%endif
%endif

; --- THEME (SPEC.md 76) -----------------------------------------------------
; [thm_kind] is the SETTING; the semantic bytes below are what it MEANS, copied
; whole from thm_tab at the switch so every chrome site is a load and never a
; branch. The content of a window is not themed in any of them - only the
; desktop, the menu bar, the dock and a window's own chrome.
;
; It was TWO bytes while there were two themes, and Color is what made the
; distinctions real: a title bar that is blue when focused and grey when not
; needs a second pair, and a desktop that is neither a dither nor black needs
; a colour rather than a flag. THE LIVE BLOCK AND THE TABLE ROW ARE THE SAME
; TEN BYTES IN THE SAME ORDER, so the switch is one `rep movsw` and there is
; no per-field copy to fall out of step with the table.
THM_BRIGHT  equ 0
THM_DARK    equ 1
THM_COLOR   equ 2
THM_WIN     equ 3               ; Windows (SPEC.md 76.14): the palette below
                                ; AND WIN95.DRV, which redraws the chrome
THM_WINMONO equ 3               ; ...its 1bpp ROW. Not a kind: thm_set picks
                                ; it for THM_WIN on a 1bpp primary, so the
                                ; setting stays 3 whatever the adapter
%ifdef KERN_BIG
THM_NKIND   equ 4
%else
THM_NKIND   equ 2               ; NO COLOR ON kern_small (SPEC.md 76.12.3):
%endif                          ; the 128KB machine's kernel does not get to
                                ; spend a step on a theme it would have to
                                ; reduce to Bright anyway
THM_DITHER  equ 0xFF            ; [thm_deskc]: lay SPEC.md 26's 50% dither
                                ; rather than a solid colour
%ifdef THEMEDARK                ; make THEMEDARK=1 (Dark) or =2 (Color): the
thm_kind        db THEMEDARK    ; A/B, and the only way to see a theme before
%else                           ; the Control Panel has been clicked
thm_kind        db THM_BRIGHT
%endif
                                ; [thm_kind] IS IN BOTH BUILDS even though
                                ; kern_small has no theme: SYSTEM.CFG's 'TH'
                                ; key is two bytes on both, so a user's choice
                                ; round-trips untouched through a small kernel
                                ; instead of being reset by booting one
                                ; (SPEC.md 76.13)
thm_cstrp       db 0            ; Color's title style (SPEC.md 76.14.13): bit 0
                                ; stripes, bit 1 the 95 buttons, bit 2 the
                                ; Windows style. IN BOTH BUILDS for [thm_kind]'s
                                ; reason one line up. Which PRESET Color shows
                                ; is not a byte here at all: it is the Color
                                ; row itself (thm_tab below, 76.14.14)
%ifdef OS88_THEME
; ...and the live block. ADJACENT AND IN THIS ORDER: thm_pair reads the first
; two as one word, and thm_set copies the row over the lot.
thm_bgc         db CWHITE       ; chrome background: the field a caption sits on
thm_inkc        db CBLACK       ; chrome ink: the caption, the rules, the boxes
thm_disc        db CDGRAY       ; ...and DISABLED chrome ink (SPEC.md 76.6)
thm_tbgc        db CWHITE       ; the ACTIVE title bar's ground...
thm_tinkc       db CBLACK       ; ...and its ink. Equal to the pair above in
                                ; both 1bpp themes, which is what keeps them
                                ; byte-identical to the kernel that had one
thm_deskc       db THM_DITHER   ; the desktop's ground, or THM_DITHER
thm_strp        db 1            ; 1 = the active title carries SPEC.md 11's
                                ; pinstripes; 0 = it is a solid bar
thm_ibgc        db CWHITE       ; the INACTIVE title bar's ground and ink
thm_iinkc       db CBLACK       ; (SPEC.md 76.14.14) - the chrome pair in
                                ; every row but Color's presets
thm_xorm        db 0x0F         ; what an open menu's highlight bar is XORed
                                ; with (SPEC.md 76.14.14): 0Fh is the dark-grey
                                ; bar, and a preset may name another
thm_live_end:

; bg ink dis tbg tink desk stripes ibg iink xor - and the Color row is the one
; a PRESET is installed into (SPEC.md 76.14.14): THMPAL.DRV copies a row of
; drivers/thmpal/thmrows.inc over it and SYSTEM.CFG's 'TP' restores it, so the
; kernel carries one Color row and no preset table. Windows wears it too on a
; colour adapter - the style changes the shape of the chrome, not its colours
%include "drivers/thmpal/thmrows.inc"   ; equ and a macro: no bytes here
THM_ROW_BYTES equ 10
%if thm_live_end - thm_bgc != THM_ROW_BYTES
  %error "theme live block must match the semantic table row"
%endif
thm_tab:
    db CWHITE, CBLACK, CDGRAY, CWHITE, CBLACK, THM_DITHER, 1, CWHITE, CBLACK, 0x0F ; Bright
    db CBLACK, CWHITE, CLGRAY, CBLACK, CWHITE, CBLACK,     1, CBLACK, CWHITE, 0x0F ; Dark
%ifdef KERN_BIG
    db CLGRAY, CBLACK, CDGRAY, CBLUE,  CWHITE, CTEAL,      0, CLGRAY, CBLACK, 0x0F ; Color
    db CWHITE, CBLACK, CDGRAY, CBLACK, CWHITE, THM_DITHER, 0, CWHITE, CBLACK, 0x0F ; Windows
                                ; on 1bpp: Bright's DITHERED desktop, the
                                ; owner's pick (76.14.6) - the black bar reads
%if ($ - thm_tab) / THM_ROW_BYTES != THM_WINMONO + 1
  %error "thm_tab: Bright, Dark, Color, then Windows-on-1bpp at THM_WINMONO"
%endif
THM_CROW equ thm_tab + THM_COLOR * THM_ROW_BYTES    ; the row a preset lands in
%if THM_PRESET_ROWB != THM_ROW_BYTES
  %error "drivers/thmpal/thmrows.inc's rows must be thm_tab's (SPEC.md 76.14.14)"
%endif
%endif

%endif

%if VGABUF_PARA
; SK_KERN as THIS machine reports it (osapi_sys_kb, SPEC.md 20.9): KERN_KB,
; less SK_VGAB_KB on a machine with no VGA (SPEC.md 39.22). mem_init_x stores
; it once, at the moment [vid_avail] is final - the answer never changes after
; it, which is mem_floor_ax's argument - and osapi_sys_kb_x reads it where it
; tested the bit on every call: kernel size pass 12, -8 bytes.
;
; A BYTE, AND HERE, ON PURPOSE. Every hot primitive from gfx_color on - the
; blits, font_run, both mouse ISRs, sch_isr and sch_switch - had come to sit
; an ODD distance from where pass 12 found them (the theme row's pad went,
; -1), and on a 16-bit bus a word fetch at an odd address is two cycles; this
; byte puts them all back on their old parity. The `cbw` it costs in `.cold`
; does the same for dsk_xfer and the FAT walk. Zero bytes net against a word
; in memory.inc's data (PERFORMANCE.md Part 7; docs/plans/completed/ksp12/xfile.md)
vga_skkern      db KERN_KB          ; (kernel.asm's guard 7: under 128, 256 on kern_mega)
%endif

gfx_color       db CBLACK       ; current drawing color for every solid op.
                                ; IT LIVES HERE, not up beside gfx_mono1,
                                ; because the pen setters write it and the
                                ; two bytes below it TOGETHER - see the
                                ; adjacency guard under gfx_disink
gfx_dis         db 0            ; 1 = what is being drawn is a DISABLED
                                ; control (SPEC.md 47). It is a FLAG and not
                                ; a colour because the renderer has to do
                                ; something a colour cannot express: on a
                                ; mono adapter font_ink masks the glyph to a
                                ; checkerboard, which is the only way a
                                ; disabled STRING is distinguishable from a
                                ; live one at 1bpp. Keying that off CDGRAY
                                ; instead would catch every other use of the
                                ; colour - Minesweeper's digit 8 came out
                                ; looking like a menu item you cannot pick -
                                ; and would make "never use this colour for
                                ; anything else" a rule the tree has to keep
                                ; by hand. Set it through gfx_pen_* and it
                                ; cannot disagree with gfx_color.
                                ; Initialized data, NOT .bss (a choice:
                                ; .bss arrives zero), and gfx_unlock clears it for the
                                ; reason it clears the clip region: it is
                                ; valid for exactly one lock hold.
gfx_disink      db CBLACK       ; ...and WHICH DIRECTION a disabled GLYPH
                                ; stipples in on a 1bpp adapter (SPEC.md
                                ; 76.6.1). The flag above buys the
                                ; checkerboard; this says what it is laid on,
                                ; and it is the setting pen's own LIVE ink -
                                ; black for the content pair, [thm_inkc] for
                                ; the chrome's. Without it font_ink's
                                ; reduction sent every disabled pen to black
                                ; (they are all middle greys, and a grey is
                                ; not 0xFF), so a greyed caption and a
                                ; MENU_DIS separator were a black stipple on
                                ; Dark's black chrome - drawn, correct in the
                                ; framebuffer, and invisible.
                                ;
                                ; Initialized data and NOT .bss, for
                                ; [gfx_dis]'s reason one line up: nothing
                                ; zeroes .bss, and CBLACK is the answer for
                                ; every caller that never touches it.
%if gfx_dis - gfx_color != 1 || gfx_disink - gfx_dis != 1
  %error "gfx_color/gfx_dis/gfx_disink must stay adjacent: gfx_pen_live and gfx_pen_dis each set a PAIR of them in one word store"
%endif
; THE EDGE MASKS, AND THE GC INDEX THAT ALWAYS GOES WITH THEM. Every site
; that uses one does `mov ah,[mask] / mov al,8 / out dx,ax` - the Bit Mask
; register's index is 8 and never anything else - so the literal lives in
; front of the mask and the pair is ONE word load. That is 3 bytes and 4
; clocks a site, in the hot fills, and it is CLAUDE.md's prefetch-floor case:
; `mov ax,[m]` is the 3-byte accumulator form.
;
; In .text rather than .bss for the same reason gfx_dis is: -f bin initialises
; .text, so the two 8s are real bytes in the image. gfx_rect_setup writes both
; masks as BYTES and softgfx.inc reads them as bytes; nothing addresses the
; pair from the other end.
;
; THE MASKS ARE SHARED AND THEIR PACKING IS VGA'S, which is why they carry a
; gfx_ name and live in the VGA file rather than beside the body that writes
; them. gfx_rect_setup moved to softgfx.inc because nothing in it touches this
; card (see there); these four bytes did not follow it, because splitting the
; pair to move two of them costs every VGA fill 3 bytes and 4 clocks a site -
; the whole point of the interleave - and a name in the right file is not
; worth that. The 8s are the only VGA-specific part and they are two bytes;
; docs/plans/MONO-RECLAIM-PLAN.md 1.1 carries the trade.
; ...and on a kernel with no VGA in it (kern_small, SPEC.md 39.27) there is
; no pair to keep, so the 8s are not assembled there (kernel size pass 13).
%ifdef GFX_VGA
vga_m8l         db 8
%endif
gfx_lmsk        db 0            ; rect: left edge bit mask
%ifdef GFX_VGA
vga_m8r         db 8
%endif
gfx_rmsk        db 0            ; rect: right edge bit mask
%ifdef GFX_VGA
%if gfx_lmsk - vga_m8l != 1 || gfx_rmsk - vga_m8r != 1
  %error "vga_m8l/gfx_lmsk and vga_m8r/gfx_rmsk must stay adjacent: the fills load each pair as one word"
%endif
%endif
gfx_pat         dw 0            ; gfx_fill_pat: near ptr to 8 row bytes,
                                ; set by the caller before every call
gfx_lock_flag   db 0            ; drawing mutex (SPEC.md 7); **strictly 0 or 1
                                ; and never a count** - toast_now reads this
                                ; byte and the next AS ONE WORD (`cmp word
                                ; [gfx_lock_flag], 1` = held, and held by task
                                ; 0), and that test dies SILENTLY if this ever
                                ; becomes a depth. The writers: gfx_lock and
                                ; gfx_unlock (one word store each, with the
                                ; owner), sched.inc's KFZ strip (forced 0,
                                ; then the banked value back) and, on
                                ; kern_mega, mega.inc's fault and strip paths
                                ; - grep `gfx_lock_flag]` before adding one.
                                ; Initialized data and NOT .bss - not because
                                ; .bss is unzeroed (it arrives zeroed, SPEC.md
                                ; 2.6) but because gfx_lock_own below cannot
                                ; live there at all, and the two must stay
                                ; together.
gfx_lock_own    db 0xFF         ; ...and WHICH task holds it ([sch_cur] at the
                                ; take, 0xFF = nobody). toast_now's whole test
                                ; (SPEC.md 59.4): the flag alone says somebody
                                ; holds it, never that the CALLER does.
                                ; **KEEP IT IMMEDIATELY AFTER THE FLAG**, which
                                ; is what makes that test one word read.
%if gfx_lock_own - gfx_lock_flag != 1
  %error "toast_now reads gfx_lock_flag and gfx_lock_own as ONE WORD (`cmp word [gfx_lock_flag], 1` = held by task 0). Separate them and it silently stops firing."
%endif
gfx_lock_want   db 0            ; SPEC.md 7.3: SOMEBODY IS BLOCKED ON IT. Set by
                                ; a waiter on its way to task_yield, spent by
                                ; the last owner's next acquire. Initialized
                                ; data for gfx_lock_flag's reason.
gfx_lock_last   db 0xFF         ; ...and who took it last, which gfx_lock_own
                                ; cannot say: gfx_unlock stamps 0xFF over it,
                                ; and 7.3's whole question is about a task
                                ; that has ALREADY let go.

; -----------------------------------------------------------------------------
; GFXAUDIT (make GFXAUDIT=1) - WHO DRAWS WITH THE LOCK FREE?
;
; SPEC.md 7 says two things that only hold together: "every task-level drawing
; burst is wrapped in gfx_lock/gfx_unlock", and "the mouse ISR moves the cursor
; when the lock is free AND cur_level >= 0". So a primitive that runs with
; [gfx_lock_flag] clear is drawing WHILE IRQ4 may be drawing the arrow - the
; two share the VGA's registers, gfx_rect_setup's statics and the framebuffer,
; and cur_draw's own header says it wants "default GC state on entry".
;
; This counts those calls and remembers WHERE THEY CAME FROM: the return
; address at the audited entry is the drawing call site itself, because every
; hook below sits above the first push of a public routine. Read it with
; tools/os88sym.py and os88marty read.
;
; It is a DIAGNOSTIC and never ships - it costs a call, a compare and a return
; at every primitive in the machine.
; -----------------------------------------------------------------------------
%ifdef GFXAUDIT
GFXAUD_N    equ 12              ; distinct call sites remembered

gfx_aud_tot times 2 db 0        ; unlocked primitive calls, all sites
gfx_aud_ra  times GFXAUD_N*2 db 0   ; ...each site's return address
gfx_aud_cnt times GFXAUD_N*2 db 0   ; ...and how many from it
gfx_aud_dep db 0                ; rect primitives IN FLIGHT right now
gfx_aud_mv  times 2 db 0        ; ISR cursor MOVES, the control for the row
                                ; below: a zero collision count means nothing
                                ; unless the arrow was being drawn at all
gfx_aud_gate times 2 db 0       ; ISR draws with the progress widget UP, which
                                ; SPEC.md 12.8.4 makes unreachable: THE GATE
gfx_aud_bank times 2 db 0       ; ...and screen READS taken with the arrow still
                                ; ON THE GLASS, which is SPEC.md 11.101.2's:
                                ; every gfx_save is a save-under, and one that
                                ; banks the cursor stores it as somebody's
                                ; window content for the rest of the session
gfx_aud_def times 2 db 0        ; ...and the deferrals that make a zero above
                                ; mean something
gfx_aud_race times 2 db 0       ; ...and the times IRQ4 drew the arrow inside
                                ; one with the lock free, which is the
                                ; COLLISION rather than the exposure

gfx_aud:                        ; the BRACKETED hook: GFXCLIP's, which has a
    inc byte [gfx_aud_dep]      ; gfx_aud_end to match it, so the depth is a
                                ; real count of rect primitives in flight -
                                ; whoever holds the lock, because the ISR's own
                                ; test is the flag and this is the other half
                                ; of the question
gfx_aud_site:                   ; ...and the bare one, for the whole-shape
    pushf                       ; entries that have no end to pair with: it
    push ax                     ; counts the site and touches no depth, or the
    push bx                     ; leak would read as a permanent collision
    push cx
    push si
    cmp byte [gfx_lock_flag], 0
    jne .out                    ; held by SOMEBODY is this audit's whole bar:
                                ; the ISR's test is the same flag, so a held
                                ; lock is a cursor that cannot move
    mov bx, sp                  ; SS is LOW_SEG (SPEC.md 1), so this needs the
    mov ax, [ss:bx+12]          ; override: 5 words banked, then our own return
    inc word [gfx_aud_tot]      ; address, then the call site's
    mov si, gfx_aud_ra
    mov cx, GFXAUD_N
.scan:
    cmp [si], ax
    je .hit
    cmp word [si], 0
    je .new
    add si, 2
    loop .scan
    jmp short .out              ; table full: the total still counts it
.new:
    mov [si], ax
.hit:
    sub si, gfx_aud_ra
    add si, gfx_aud_cnt
    inc word [si]
.out:
    pop si
    pop cx
    pop bx
    pop ax
    popf
    ret

gfx_aud_end:                    ; the primitive's answer is in the flags on
    pushf                       ; this path (gfx_scroll's CF), so they survive
    dec byte [gfx_aud_dep]
    popf
    ret

%macro GFXAUDIT_HOOK 0
    call gfx_aud_site
%endmacro
%else
%macro GFXAUDIT_HOOK 0
%endmacro
%endif

; CURLOG - one cursor event into mouse.inc's ring (GFXAUDIT only). DEFINED HERE
; and not beside the ring itself, because vga12.inc is %included BEFORE
; mouse.inc and a macro has to exist before it is used - the label it calls
; does not.
%macro CURLOG 1
%ifdef GFXAUDIT
    push ax
    push si
    mov al, %1
    call cur_logput
    pop si
    pop ax
%endif
%endmacro

; -----------------------------------------------------------------------------
; CLIPQ - "is a clip region armed?", asked the way every region-aware primitive
;         asks it: ZF = 1 no, ZF = 0 yes (SPEC.md 11.3, 30.6.1)
;
; It was `cmp word [wm_clip_n], 0` at every site, and on kern_small it still
; is: that kernel has no hidden dock (SPEC.md 30.5). On kern_big an OPEN hidden
; dock makes the answer "yes" even with nothing armed: the strip is over every
; window and the desktop, so a primitive about to draw unclipped arms the
; desktop minus the strip first (gfx_hole_arm) and takes its clipped path. The
; checks live in one helper; each site pays a call/return instead of its own
; inline copy.
; -----------------------------------------------------------------------------
%ifdef DOCK_OPT
%macro CLIPQ 0
    call gfx_clip_query
%endmacro
%macro CLIPQF 0
    call KERNEL_SEG:cw_gfx_clip_query
%endmacro

; Shared by primitive entries and font paths. Preserve every register and
; return ZF = 1 only when drawing may take the unregioned path.
gfx_clip_query:
    cmp word [wm_clip_n], 0
    jne .out
    cmp word [gfx_hole], 0
    je .out
    jmp gfx_hole_arm
.out:
    ret
%else
%macro CLIPQ 0
    cmp word [wm_clip_n], 0
%endmacro
%macro CLIPQF 0
    cmp word [wm_clip_n], 0
%endmacro
%endif

; -----------------------------------------------------------------------------
; GFXCLIP - the clip hook, at a public rect entry (SPEC.md 11.3)
;
; Placed at the PUBLIC entry, above the [vid_mono] dispatch, so one hook covers
; the VRAM path, VGA and both mono adapters at once - on a 1bpp adapter the
; software renderer IS the direct path (SPEC.md 39.5), and a hook below the
; dispatch would work on VGA and silently do nothing on Hercules.
;
; CLIPQ chooses the path. Armed, gfx_clip_run re-enters the raw body once per
; visible fragment; otherwise the cursor hide is spent here.
; -----------------------------------------------------------------------------
%macro GFXCLIP 1                ; entry %1, falling into its body %1_d
%ifdef GFXAUDIT
%1:
    call gfx_aud                ; make GFXAUDIT=1: is the lock even held, and
    CLIPQ                       ; is IRQ4 inside this call? The tail jump below
    jne %%aclipped              ; becomes a CALL so the body has an end to
    CURUNLAZY                   ; count from - one stack word deeper than the
    call %1_d                   ; kernel that ships, which is what a diagnostic
    jmp gfx_aud_end             ; build is allowed to be
%%aclipped:
    mov word [gfx_cl_fn], %1_d
    call gfx_clip_run
    jmp gfx_aud_end
%else
%1:
    CLIPQ                       ; clipped background draw? (SPEC.md 11.3)
    jne %1_cl                   ; ...to the arm GFXCLIP_ARM put ABOVE this
    CURUNLAZY                   ; UNCLIPPED: this may write any pixel on the
%endif                          ; screen, so a deferred hide is owed (7.1.4) -
%endmacro                       ; and FALLS INTO %1_d, the next line

; GFXCLIP_ARM - the clipped arm of entry %1, placed ABOVE the entry (size pass
; 9) so that the unclipped path - every foreground draw in the machine - falls
; through into its body instead of jumping over this: 3 bytes an entry and the
; 15 cycles of that jump. Within short reach of GFXCLIP's `jne`.
; ...and GFXDISP's multi-display arm with it, for the same reason one hook
; down: the ONE-display machine is the one that falls through, so its `jbe`
; over this arm (16 clocks taken) became a `ja` to it (4 not taken).
%macro GFXCLIP_ARM 1
%ifndef GFXAUDIT
%1_cl:
    mov word [gfx_cl_fn], %1_d  ; the body, named where gfx_clip_run reads it,
    jmp gfx_clip_run            ; and a TAIL jump: no DI to bank around a call,
%endif                          ; no store of it inside (size pass 9: ~50
                                ; clocks off every clipped rect primitive)
%ifdef KERN_BIG
%1_raw_dsp:                     ; ...and the nested case (an outer hook already
    mov word [gfx_dfn], %1_raw  ; translated it) is gfx_disp_run's first test,
    jmp gfx_disp_run            ; not a second compare in GFXDISP: written once
                                ; rather than four times, and paid only on an
                                ; extended desktop. A tail jump, as above
%endif
%endmacro

; -----------------------------------------------------------------------------
; GFXDISP - the display hook, immediately BELOW a rect entry's GFXCLIP
;           (SPEC.md 39.14.1)
;
;                    GFXCLIP_ARM gfx_fill     ; the two RARE arms, above
;                    GFXCLIP gfx_fill         ; gfx_fill: clip, VIRTUAL space
;   gfx_fill_d:      GFXDISP gfx_fill_raw     ; split by display, then translate
;   gfx_fill_raw:    ...
;
; BELOW GFXCLIP AND NOT ABOVE IT, which is the correctness argument rather
; than a preference: wm_clip_tab holds VIRTUAL rects, so the clip has to be
; applied before anything is translated. Above, gfx_clip_run would be handed
; display-local coordinates to compare against virtual fragments - which is
; right on display 0, where the two are the same numbers, and silently wrong
; everywhere else. The dual-display plan said "above"; it was written before
; the clip's coordinate space had been thought about.
;
; ONE DISPLAY COSTS A COMPARE AND AN UNTAKEN BRANCH, then falls straight
; through into the body - the bargain [vid_mono] and [wm_clip_n] already make
; (it was a TAKEN one over the arm until size pass 9 moved the arm above the
; entry). On kern_small it expands to nothing at all.
;
; [gfx_dnest] is what lets this compose with 39.14.2's whole-shape hooks: a
; font_run that has already translated falls back to gfx_fill + font_str, and
; a translated caller reaching a hooked callee would translate twice.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; NOVGA_ARM - the no-VGA arm of an entry whose VGA body is FALLEN INTO
;
; SPEC.md 39.27.5. Four entries in this file are reached by fall-through from a
; GFXDISP or a plain label above them, and GFXDISP EXPANDS TO NOTHING on
; kern_small - so on that build the entry lands on whatever the assembler put
; next. An `equ` to the software twin is the obvious way to write the no-VGA
; arm and it is WRONG for exactly that reason: an `equ` emits no code, so the
; fall-through goes past it into the following routine. It assembles, it boots,
; and gfx_fill_gray runs osapi_gfx_fill_pat's body.
;
; So the arm is a LABEL AND A JUMP, and the %if is what stops the next person
; turning it back into an `equ`: an arm that emits nothing fails the build.
; -----------------------------------------------------------------------------
%macro NOVGA_ARM 2
%1:
    jmp %2
%%armend:
 %if %%armend - %1 < 2
  %error "the no-VGA arm of %1 emits no code - the entry above FALLS THROUGH to it (SPEC.md 39.27.5)"
 %endif
%endmacro

%macro GFXDISP 1
%ifdef KERN_BIG
    cmp byte [vid_ndisp], 1
    ja %1_dsp                   ; more than one display: GFXCLIP_ARM's second
%endif                          ; arm. One display: the rect is already local,
%endmacro                       ; and this falls into the raw body

%ifdef KERN_BIG
; .text with real initialisers: -f bin zeroes nothing, and every drawing call
; in the machine reads these - including the first, before anything has run.
gfx_dnest   db 0                ; whole-shape hooks in effect (SPEC.md 39.14.2)
EXT_BCUT    equ 13              ; gfx_blit4's cut is EXTD.DRV's entry 13 (kernel
                                ; size pass 13; extmod.inc's header asserts it;
                                ; defined with NOBLITCUT too, the slot refusing)
EXT_B1CUT   equ 14              ; ...and gfx_blit1's ROW cut, entry 14 (SPEC.md
                                ; 39.14.7.3)
EXT_SCUT    equ 15              ; ...and gfx_scroll's COLUMN cut, entry 15
                                ; (SPEC.md 39.14.7.4)
%ifndef NOBLITCUT
gfx_blit_fd db 0                ; SPEC.md 39.14.7.2: 0 = gfx_blit4 resolves its
                                ; own display, d+1 = this call is one HALF of a
                                ; cut and the display is NAMED.
                                ;
                                ; .text WITH A REAL INITIALISER, not .bss, for
                                ; vid_ndisp's reason two files along: -f bin
                                ; zeroes nothing, and this is the one byte of
                                ; gfx_blit4's block that is READ BEFORE IT IS
                                ; WRITTEN - the gate sits above every store in
                                ; the routine. In .bss it would be the load's
                                ; 0 (SPEC.md 10); stated here, because a
                                ; stale non-zero is a display INDEX handed
                                ; to vid_ctx_act that indexes past a two-record
                                ; array. gfx_blit_hk and gfx_blit_fst may stay
                                ; in .bss because each call writes them first
%endif
gfx_dr      times 4 dw 0        ; gfx_disp_run's banked virtual rect
gfx_dfn     dw 0                ; ...and the raw body it is re-entering
%if gfx_dfn - gfx_dr != 8
  %error "gfx_dfn must follow gfx_dr's four words: gfx_disp_run banks the rect off SI and calls the body as [si+8]"
%endif

; -----------------------------------------------------------------------------
; gfx_disp_run - internal: run a rect primitive once per DISPLAY it touches
; in:       AX = x1, BX = y1, CX = x2, DX = y2 in VIRTUAL coordinates,
;           [gfx_dfn] = near ptr to the raw body (the entry below that
;           primitive's GFXDISP); more than one display exists. Entered by a
;           TAIL JUMP from GFXCLIP_ARM's second arm. If a whole-shape hook IS
;           nested ([gfx_dnest] != 0, so the rect is already local) the body
;           is entered ONCE, straight, by a tail jump through [gfx_dfn]
; out:      -
; clobbers: flags
;
; gfx_clip_run's shape, with a GEOMETRY attached to each rect instead of only
; a rect: intersect with the display, translate the survivor into the
; display's own coordinates, activate it, draw. A fragment landing in no
; display is drawn by nobody and there is no test for it anywhere - which is
; the whole reason the DEAD ZONE (SPEC.md 39.2.1) costs nothing.
;
; The state is module scratch for gfx_clip_run's reason: the raw bodies
; preserve everything, there is nothing left to spare, and this only ever runs
; with the gfx lock held.
;
; IT DOES NOT RESTORE THE DISPLAY (SPEC.md 39.14.3): the last one drawn on
; stays current until gfx_unlock, so a window's repaint pays ONE swap and not
; two per primitive. That is safe because the cursor brackets itself (39.15.2)
; - cur_unlazy runs at the top of GFXCLIP, above all of this, and would
; otherwise erase the arrow through whatever display happened to be live.
; -----------------------------------------------------------------------------
gfx_disp_run:
    cmp byte [gfx_dnest], 0
    jne .nest                   ; GFXDISP's second test, moved here
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov si, gfx_dr              ; SI = the banked rect for the whole walk: the
    mov [si], ax                ; clamps read it [si+n], three bytes a compare
    mov [si+2], bx              ; where a direct address is four, and
    mov [si+4], cx              ; gfx_dfn (the arm stored it) is [si+8]
    mov [si+6], dx
    xor bp, bp                  ; BP = the display index - a register and not
.disp:                          ; [si] as it was, now that SI is the rect. The
    mov ax, bp                  ; raw bodies and vid_ctx_act keep both
    call vid_ctx_rect           ; AX..DX = this display's virtual rect, DI = ctx
    call gfx_rect_isectcf       ; ...cut to the banked rect at SI, which is in
    jc .next                    ; WCR order: nothing of it on this display.
                                ; It was these eight compares written out
                                ; (size pass 10: -33, and ~40 clocks a display
                                ; a primitive, on an extended desktop only)
    sub ax, [di+VID_CTX_VX]     ; ...and into the display's own coordinates
    sub cx, [di+VID_CTX_VX]
    sub bx, [di+VID_CTX_VY]
    sub dx, [di+VID_CTX_VY]
    xchg ax, bp                 ; activate it (vid_ctx_act keeps DI, SI, BP
    call vid_ctx_act            ; and AX): AL = the index, and both back after
    xchg ax, bp                 ; (kernel size pass 20, -2, a push/pop fewer)
    call word [si+8]            ; [gfx_dfn]: the raw body keeps every register
.next:
    inc bp
    mov ax, bp                  ; (AX is the next pass's `mov ax, bp` anyway)
    cmp al, [vid_ndisp]
    jb .disp
    jmp kret_bp                 ; the ladder: an extended desktop's +15 cycles
                                ; (kret_bp's own pop, where `pop bp / jmp
                                ; kret_di` was a byte more for the same two
                                ; instructions - kernel size pass 21)
.nest:
    jmp word [gfx_dfn]          ; nested: one straight entry, whose own `ret`
                                ; is the primitive's (GFXCLIP_ARM tail-jumped)

; -----------------------------------------------------------------------------
; gfx_disp_enter / gfx_disp_leave - the WHOLE-SHAPE hook (SPEC.md 39.14.2)
;
; in:       AX = x, BX = y - the shape's ANCHOR, in virtual coordinates
; out:      that display is current; AX/BX are its own coordinates;
;           [vid_ox]/[vid_oy] is the origin subtracted, for a caller with more
;           coordinates of its own to move
; clobbers: flags (the GFXDLEAVE macro banks them, because a leave sits at the
;           end of routines whose answer is in CF).
;
; For font_char, font_run, ico_core, gfx_scroll, gfx_save/restore and
; gfx_line, none of which can be cut into rect fragments: they clip per whole
; cell, per whole shape or per pixel. So the shape goes ENTIRELY onto the
; display holding its anchor and is cut at that display's edge exactly as it
; is cut at a screen edge today - 39.14.2's decision, and 39.14.3's rule for
; the cursor applied to everything else with the same shape.
;
; THE NESTING COUNT IS WHAT MAKES IT COMPOSE. font_run's fallback path is
; gfx_fill + font_str and gfx_line's axis-aligned cases are gfx_hline/vline:
; a translated caller reaching a hooked callee would translate twice. It is a
; COUNT and not a flag because gfx_disp_leave has to know which call owes the
; restore.
; -----------------------------------------------------------------------------
gfx_disp_enter:
    inc byte [gfx_dnest]
    cmp byte [gfx_dnest], 1
    jne gfx_dent_out            ; nested: an outer hook owns the translation
                                ; (gfx_disp_enter_n's `ret`, below: its own was
                                ; one byte too many - kernel size pass 18)
    push ax                     ; vid_disp_of ANSWERS in AL, so x is banked
    call vid_disp_of            ; AL = the display holding (AX, BX); it cannot
    jmp short gfx_dent_act      ; fail - the dead zone answers with the primary

; ...and the same enter with the display NAMED rather than resolved, for
; SPEC.md 39.14.7.2's cut. DL = the display index.
;
; IT IS NOT gfx_disp_enter WITH A DIFFERENT ANCHOR, and that is the whole
; reason it exists: vid_disp_of answers with the PRIMARY for a point no
; display covers (39.2.1), so a half whose top-left corner sits in the dead
; zone - above the second monitor's first row, which on the RIGHT layout is
; every y under MBAR_H (39.19.3) - would be entered on display 0, drawn at an
; x that display does not have, and clipped away entire. The rows the second
; display DOES hold would go with it. The cut already knows which display each
; half belongs to, because it computed the seam from that display's record.
gfx_disp_enter_n:
    inc byte [gfx_dnest]
    cmp byte [gfx_dnest], 1
    jne gfx_dent_out            ; nested: an outer hook owns the translation
    push ax
    mov al, dl
gfx_dent_act:
    call vid_ctx_act
    pop ax
    sub ax, [vid_ox]
    sub bx, [vid_oy]
gfx_dent_out:
    ret

gfx_disp_enter_cd:
    xchg ax, cx                 ; the same, with the anchor in CX/DX - and
    xchg bx, dx                 ; nested it writes back what it was handed,
    call gfx_disp_enter         ; because gfx_disp_enter left AX/BX alone. It
    xchg ax, cx                 ; keeps CX/DX, so the swap back restores the
    xchg bx, dx                 ; caller's AX/BX (size pass 9: exchanges, not
    ret                         ; four moves and a push/pop pair)

; -----------------------------------------------------------------------------
; gfx_denter / gfx_denter_rect / gfx_dleave - what GFXDENTER, GFXDORG and
; GFXDLEAVE used to expand INTO at every site (SPEC.md 39.14.2)
;
; The three macros were 10, 15 and 13 bytes at 7, 5 and 11 sites. Every
; GFXDENTER/GFXDORG site is a WHOLE-SHAPE primitive - gfx_line, gfx_blit4,
; gfx_blitp, gfx_xor_rect, gfx_save, gfx_restore, gfx_scroll - whose own
; arrival is hundreds of microseconds, so a near call+ret at 43 clocks is
; under half a percent of any of them. font_char's and font_run's leaves stay
; INLINE, for the reason the macro banner gives: a glyph cell is ~1ms and 11us
; is 1.2% of every character in the system.
;
; gfx_denter_rect does NOT call gfx_denter - it inlines the two instructions.
; That is +7 bytes once and removes a nested call from all five rect sites,
; which is the whole of what the conversion would otherwise have cost them.
; The one-display skip is shared: on a machine with one card [gfx_dnest] never
; leaves 0, so GFXDORG's own `cmp/jne` would have skipped anyway.
;
; gfx_denter ITSELF IS GONE (size pass 10). Its last two callers, gfx_blit4's
; and gfx_blitp's hooks, each sit under their own `cmp byte [vid_ndisp], 1 /
; jbe` - so its one-display test had already been answered at both, and they
; call gfx_disp_enter straight. 11 bytes and a call a hooked blit.
; -----------------------------------------------------------------------------
gfx_denter_rect:
    cmp byte [vid_ndisp], 1
    jbe .one
    call gfx_disp_enter
    cmp byte [gfx_dnest], 1     ; gated on the nest count being exactly 1, not
    jne .one                    ; on non-zero: nested, an OUTER hook did the
    sub cx, [vid_ox]            ; translation and [vid_ox] is that hook's
    sub dx, [vid_oy]            ; origin, so subtracting it again would move
.one:                           ; the shape twice
    ret

gfx_dleave:
    pushf                       ; the FLAGS, because more than one of these
    cmp byte [vid_ndisp], 1     ; routines answers in CF and a leave is the
    jbe .one                    ; last thing before its `ret` - and `dec`
    dec byte [gfx_dnest]        ; sets them
.one:
    popf
    ret

%endif

; GFXDENTER (gone with gfx_denter) / GFXDLEAVE - with their one-display test
; inlined so a single-card machine pays a compare rather than a near call. font_char
; is the reason: SPEC.md 6.1.1 prices a glyph cell at ~1ms on the target and
; a call/ret at ~11us, which is 1.2% of every character in the system for a
; branch that is never taken on any machine but one.

; ...and the RECT spelling: the enter above plus what GFXDORG used to be, for
; a routine holding a rect rather than a point. The enter translated the
; anchor; this translates the far corner in CX/DX. Every GFXDORG site in the
; tree was `GFXDENTER` / `GFXDORG cx, dx` on consecutive lines, so the pair is
; one call and GFXDORG no longer exists on its own.
%macro GFXDENTERR 0
%ifdef KERN_BIG
    call gfx_denter_rect
%endif
%endmacro

; ...and the CX/DX spelling, for font_char and font_run_x - where AL is the
; character and AX cannot be touched - and for the icon wrappers.
%macro GFXDENTERCD 0
%ifdef KERN_BIG
    cmp byte [vid_ndisp], 1
    jbe %%one
    call gfx_disp_enter_cd
%%one:
%endif
%endmacro

; ...and GFXDLEAVE is only the count coming down, because NOTHING RESTORES
; THE DISPLAY any more (SPEC.md 39.14.3): the last one drawn on stays current
; until gfx_unlock, so a burst of primitives in one place pays one swap
; instead of one per call. It banks the FLAGS, because more than one of these
; routines answers in CF and a leave is the last thing before its `ret`, and
; `dec` sets them.
%macro GFXDLEAVE 0
%ifdef KERN_BIG
    call gfx_dleave
%endif
%endmacro

; ...and the INLINE spelling, for font_char and font_run_x alone. The banner
; above is the reason: a glyph cell is ~1ms on the target and a call/ret is
; ~11us, which is 1.2% of every character in the system for a branch no
; single-card machine ever takes.
%macro GFXDLEAVEI 0
%ifdef KERN_BIG
    pushf
    cmp byte [vid_ndisp], 1
    jbe %%one
    dec byte [gfx_dnest]
%%one:
    popf
%endif
%endmacro

; -----------------------------------------------------------------------------
; gfx_rect_isect - AX/BX/CX/DX intersected with the rect at DS:SI
; in:       AX = x1, BX = y1, CX = x2, DX = y2 (inclusive); SI = a four-word
;           block laid out x1, y1, x2, y2 - the WCR_* order, which every rect
;           in the window manager and every clip rect here already uses
; out:      the same four registers, clipped. Flags are `cmp dx, [si+6]`'s,
;           which is what the open-coded copies left too
; clobbers: nothing else
;
; SIGNED compares, and they have to be: wm_paint_dmg's clamp takes screen
; coordinates negative.
;
; **THE RECT IS ADDRESSED THROUGH DS**, so a rect this serves may never move
; to `.lowbss`. All of them are `.text` or `.bss` today.
;
; It is HERE, in the lowest layer, rather than in wm.inc: this file is
; %included first, so the five sites up there are backward references and a
; gfx_* primitive is not left forward near-calling a wm_* helper. Eight blocks
; of these four compares existed - five intersections and, with the store form
; below, three unions - and every one of them already did `mov si, <rect>`
; first, which is why sharing this pays: the marshalling does not grow.
; -----------------------------------------------------------------------------
gfx_rect_isect:
    cmp ax, [si]
    jge .a
    mov ax, [si]
.a:
    cmp bx, [si+2]
    jge .b
    mov bx, [si+2]
.b:
    cmp cx, [si+4]
    jle .c
    mov cx, [si+4]
.c:
    cmp dx, [si+6]
    jle .d
    mov dx, [si+6]
.d:
    ret

; -----------------------------------------------------------------------------
; gfx_rect_hit - does AX/BX/CX/DX OVERLAP the rect at DS:SI?
; in:       AX = x1, BX = y1, CX = x2, DX = y2 (inclusive); SI = the same
;           four-word WCR_* block gfx_rect_isect takes
; out:      CF = 1 they overlap, CF = 0 they do not
; clobbers: nothing at all - not even the four inputs
;
; gfx_rect_isect's missing sibling. gfx_rect_isectcf answers the same question
; but CLIPS on the way, so using it here would cost four pushes and four pops
; and lose more than the compares are worth; this one only compares.
;
; SIGNED, for gfx_rect_isect's reason: wm_paint_dmg's clamp takes screen
; coordinates negative.
; -----------------------------------------------------------------------------
gfx_rect_hit:
    cmp ax, [si+4]
    jg gfx_rect_clc
    cmp cx, [si]
    jl gfx_rect_clc
    cmp bx, [si+6]
    jg gfx_rect_clc
    cmp dx, [si+2]
    jl gfx_rect_clc
gfx_rect_stc:                   ; (size pass 10: the two routines' answers are
    stc                         ; one `stc`/`ret` and one `clc`/`ret` between
    ret                         ; them, each reached by the other's branches)

; -----------------------------------------------------------------------------
; gfx_rect_isectcf - gfx_rect_isect, and CF = 1 if the answer is EMPTY
; in/out:   as above, plus CF = 1 -> x1 > x2 or y1 > y2, i.e. nothing left
; clobbers: nothing else
; -----------------------------------------------------------------------------
gfx_rect_isectcf:
    call gfx_rect_isect
    cmp ax, cx
    jg gfx_rect_stc
    cmp bx, dx
    jg gfx_rect_stc
gfx_rect_clc:
    clc
    ret

; -----------------------------------------------------------------------------
; gfx_clip_run - internal: run a rect primitive once per visible fragment
; in:       AX = x1, BX = y1, CX = x2, DX = y2, [gfx_cl_fn] = near ptr to the
;           raw body (the entry just below that primitive's GFXCLIP); clip is
;           armed. Entered by a TAIL JUMP from GFXCLIP_ARM, so its `ret` is the
;           primitive's
; out:      -
; clobbers: flags
;
; The loop's state lives in module scratch rather than registers because the
; raw bodies preserve everything and there is nothing left to spare anyway.
; That is safe for the same reason vga12's rect scratch is: this only ever
; runs with the gfx lock held, and no clipped primitive calls another.
; -----------------------------------------------------------------------------
gfx_clip_run:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
%ifdef KERN_BIG
    cmp byte [gfx_dnest], 0     ; SPEC.md 39.14.4: a nested call from inside a
    je .virt                    ; whole-shape hook arrives in DISPLAY
    add ax, [vid_ox]            ; coordinates, and wm_clip_tab is virtual. The
    add cx, [vid_ox]            ; fragments go back below, one subtraction
    add bx, [vid_oy]            ; each, because the raw body wants them local
    add dx, [vid_oy]
.virt:
%endif
    mov [gfx_cl_x1], ax
    mov [gfx_cl_y1], bx
    mov [gfx_cl_x2], cx
    mov [gfx_cl_y2], dx
    mov si, wm_clip_tab
    mov di, [wm_clip_n]
.frag:
    mov ax, [gfx_cl_x1]         ; the primitive's own rect, clipped to the
    mov bx, [gfx_cl_y1]         ; fragment AT SI - an intersection is
    mov cx, [gfx_cl_x2]         ; symmetric, so the cursor IS the helper's
    mov dx, [gfx_cl_y2]         ; block and needs no push, swap and pop
    call gfx_rect_isectcf       ; (size pass 10: -1, ~25 clocks a fragment)
    jc .next                    ; nothing of this fragment is inside
%ifdef KERN_BIG
    cmp byte [gfx_dnest], 0     ; ...and the fragment back into the display the
    je .lv                      ; body is going to draw on. The loop re-reads
    sub ax, [vid_ox]            ; gfx_cl_* below, which stayed virtual, so
    sub cx, [vid_ox]            ; there is nothing to undo
    sub bx, [vid_oy]
    sub dx, [vid_oy]
.lv:
%endif
    call word [gfx_cl_fn]
.next:
    add si, WCR_SZ
    dec di
    jnz .frag
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

%ifdef GFX_VGA
; -----------------------------------------------------------------------------
; vga_gc_reset - internal: restore the GC default state (SPEC.md 1.7)
; in:       -
; out:      GC1 = 0, GC3 = 0, GC8 = FF
; clobbers: flags only
; -----------------------------------------------------------------------------
vga_gc_reset:
    push ax
    push dx
    mov dx, VGA_GC
    mov ax, 0x0001              ; GC1: Set/Reset enable off
    out dx, ax
    mov ax, 0x0003              ; GC3: rotate 0, function = replace
    out dx, ax
    mov ax, 0xFF08              ; GC8: Bit Mask = all bits
    out dx, ax
    pop dx
    pop ax
    ret
%endif

; -----------------------------------------------------------------------------
; SPEC.md 5.4.1's one-shot: the pair tables are derived from gfx_inktab, so
; they are built at run time rather than assembled - and the flag lives HERE,
; in .text with a real initialiser, because -f bin zeroes no .bss and this is
; read by the first blit the machine ever draws.
gfx_pairbuilt db 0

; ...and the planar decoder's own (SPEC.md 5.4.1.3), for the same reason: the
; 512-byte pair-to-plane table is DERIVED and lives in .lowbss, which -f bin
; leaves as whatever the last boot wrote there.
%ifdef GFX_PLANE
vga_p4built db 0
%if vga_p4built - gfx_pairbuilt != 1
  %error "gfx_pairbuilt/vga_p4built must stay adjacent, pair first: sw_pairbuild and vga_p4build each set one and clear the other (the tables are a UNION in .lowbss) in ONE word store"
%endif
%endif

; (gfx_pixel, the preserving pixel, is gone: its two callers were
; OSAPI_GFX_PIXEL and gfx_points' slow arm, and both enter gfx_pixel_n above
; gfx_fill now - SPEC.md 5.7.3)

; -----------------------------------------------------------------------------
; gfx_hline - horizontal line in [gfx_color], inclusive endpoints
; in:       AX = x1, BX = x2, DX = y  (x1 <= x2)
; out:      -
; clobbers: flags
;
; A 1-row solid rect: gfx_fill clips and adapter-dispatches itself.
; (The former dedicated VRAM loop was retired for the code budget -
; gfx_fill produces identical pixels for one row.)
; -----------------------------------------------------------------------------
gfx_hline:
    push cx
    mov cx, bx                  ; rect (x1,y)-(x2,y)
    mov bx, dx
    call gfx_fill
    mov bx, cx                  ; gfx_fill keeps every register, so CX comes
    pop cx                      ; back as x2 - the caller's BX - and the push
gfx_hl_ret:                     ; (gfx_points' empty call returns HERE, a
    ret                         ; `jcxz` away - kernel size pass 21) and the
                                ; pop of BX are a `mov` (same 12 bytes,
                                ; ~24 clocks off every hline: kernel hot-paths
                                ; pass 1, gfxcall-2)

; (SPEC.md 5.6's four line slots had a shared `stc / ret` body here, named
; gfx_line, gfx_linit, gfx_lstep and gfx_lstepv, after SPEC.md 5.12.7 retired
; the family. Kernel size pass 4 deleted the CELLS and gfx_linit's slot went
; to OSAPI_DSK_CACHE, so nothing named the four labels any more and the body
; was two bytes nothing could reach. Kernel size pass 21 took it out.)

; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; SPEC.md 5.6.9.5: THE NAMES THE LOOP ASKS THE DISPLAY IN
;
; gfx_points runs in VIRTUAL coordinates, so everything it compares a point
; against has to be virtual too. On kern_big those are four words resolved once
; a pass; on kern_small THERE IS NO SECOND DISPLAY AND NO [vid_ox] IN THE
; ASSEMBLY AT ALL, so the same names are `%define`d onto the words that already
; hold the answer and that build gets the identical code with no scratch, no
; setup and no bytes. That is the whole reason this is a define and not a
; variable: a one-card machine may not pay for a question it cannot be asked.
; -----------------------------------------------------------------------------
%ifdef KERN_BIG
; --- the ACTIVE display's virtual rect, inclusive, and the row table biased
; --- so that a VIRTUAL y indexes it. Lock-held scratch, resolved per pass.
%define gfx_ls_d1   vid_ox          ; ...and these two are the origin ITSELF, so
%define gfx_ls_d3   vid_oy          ; they are named rather than copied
; gfx_ls_d2, gfx_ls_d4, gfx_pt_rmax ([vid_rowmax] + oy), gfx_pt_rtab
; (vid_rowtab - 2*oy), gfx_pt_kx (ox >> 3, exact: an origin is a multiple of 8)
; and gfx_pt_f are members of THE PRIMITIVE UNION at the foot of this file
; (size pass 9) - gfx_points' .pass rewrites them at every call.
; gfx_pt_f is ONE BYTE, not three. PT_OOB is set by gfx_ls_box, PT_2ND by the
; tail below, and "did THIS call hook?" is not stored at all - [gfx_dnest]
; answers it, because the gate refuses to hook unless it found that byte zero,
; so a non-zero one at the tail is this call's own and nobody else's.
PT_OOB      equ 1               ; a point some OTHER display holds was seen
PT_2ND      equ 2               ; ...and the second pass has been spent
%macro GFXPT_RTAB 0
    mov bx, [cs:gfx_pt_rtab]
%endmacro
%else
; gfx_ls_d1 and gfx_ls_d3 are ZERO here and are not words at all: gfx_ls_box
; writes and clamps against a register 0 (kernel size pass 20 - gfx_ls_zero,
; the word that held it, went with its three readers)
%define gfx_ls_d2   vid_cwm1
%define gfx_ls_d4   vid_chm1
%define gfx_pt_rmax vid_rowmax
%macro GFXPT_RTAB 0
    mov bx, vid_rowtab          ; one display, so the table is never biased
%endmacro
%endif

; GFXPT_LOOP - gfx_points' inner loop, expanded once per INK CLASS
; %1: 1 = ink (set the bit), 2 = paper (clear it), 3 = dither
;
; SPEC.md 5.6.9.3. Three copies of one loop rather than one loop with two tests
; in it, and the reason is measured: on this path an 8088 spends **17.15 cycles
; an INSTRUCTION** (PERFORMANCE.md Set 143), so the currency is instructions
; removed and not clocks saved, and a branch per point costs what a memory
; operand costs.
;
; THE HOT PATH IS STRAIGHT AND THE COLD PATHS ARE OUT OF IT - the clip-rect
; miss and the row past the row table both live after `loop`, which is what
; keeps the body inside `loop`'s rel8 reach as well as what keeps it readable.
; A point that stays in the resolved rect executes no jump but the loop's own.
;
; On entry to the loop and throughout it: DS = the CALLER's array, ES = the
; framebuffer, BP = the array cursor, CX = the count. Every kernel word is
; reached `cs:` and every table `ss:`, so the loop touches no segment register
; at all - which is two loads a point that used to be there.
; -----------------------------------------------------------------------------
%macro GFXPT_LOOP 1
%%each:
    mov si, [ds:bp]             ; --- the point, out of the caller's segment,
    mov dx, [ds:bp+2]           ;     and VIRTUAL all the way down (5.6.9.5)
    add bp, 4
    cmp si, [cs:gfx_ls_bx1]     ; --- still inside the resolved rect?
    jl %%miss
    cmp si, [cs:gfx_ls_bx2]
    jg %%miss
    cmp dx, [cs:gfx_ls_by1]
    jl %%miss
    cmp dx, [cs:gfx_ls_by2]
    jg %%miss
%%have:
    cmp dx, [cs:gfx_pt_rmax]    ; --- the row base: gfx_rowbase's fast path,
    jae %%calc                  ; INLINE. [gfx_pt_rmax] is [vid_rowmax] with
    mov di, dx                  ; the display's OY added, so the bound is
    add di, di                  ; asked in the same space as the point
    mov di, [ss:bx+di]          ; BX = vid_rowtab - 2*oy, resolved once a pass
%%row:                          ; (5.6.9.5) - so a virtual y indexes the
    mov ax, si                  ; display's own table for free, and this is
    sar ax, 1                   ; TWO BYTES SHORTER than the disp16 it
    sar ax, 1                   ; replaces
    sar ax, 1                   ; --- the byte: x >> 3, ARITHMETIC because a
%ifdef KERN_BIG                 ; point left of the clip has x < 0 here
    sub ax, [cs:gfx_pt_kx]      ; ...less the display's own OX >> 3, which is
%endif                          ; exact because an origin is a multiple of 8.
    add di, ax                  ; NOT on kern_small: one display, and no
                                ; [vid_ox] in that assembly at all
%if %1 == 3 || %1 == 0
    mov ax, si                  ; DITHER: lit where (x+y) is even - and the
    xor ax, dx                  ; parity is taken BEFORE si is masked below
    and al, 1
    dec al                      ; 00 or FF
    and si, 7
    mov ah, [cs:si + gfx_bitset]    ; the mask - in AH, not BL: BX is the row
%if %1 == 0                         ; table's base now and may not be touched
    cmp byte [cs:gfx_ln_ink], 1     ; ONE LOOP: kern_small asks the class per
    je %%solid                      ; POINT and keeps the general commit
    mov al, [cs:gfx_ln_ink]         ; ...not a dither, so the CLASS ITSELF is
                                    ; the mask: FF ink, 00 paper. It was
                                    ; `mov al, 0xFF`, which is right for ink
                                    ; and draws PAPER AS INK - so on the one
                                    ; build that takes this loop no app-side
                                    ; erase erased (SPEC.md 5.6.9.3.1)
%%solid:
%endif
    and al, ah
    not ah
    and ah, [es:di]
    or  ah, al
    mov [es:di], ah
%else
    and si, 7                   ; SI is dead after this - the next point
    mov al, [cs:si + gfx_bitset]    ; reloads it - so it indexes the table
%if %1 == 2                     ; itself and BX stays the row table's base.
    not al                      ; PAPER
    and [es:di], al
%else
    or [es:di], al              ; INK - and these two are why the class is a
%endif                          ; loop and not a test
%endif
%%next:
    loop %%each
    jmp %%done

    ; --- the cold paths, deliberately AFTER the loop ------------------------
%%calc:
    call gfx_pt_row             ; a row past the table's end (SPEC.md 39.3.1)
    jmp %%row
%%miss:
%ifdef KERN_BIG
    call gfx_pt_miss            ; THE THREE LOOPS SHARE IT (size pass 9): CF = 0
    jnc %%have                  ; and the box holds the point, or CF = 1 and it
                                ; is skipped. A miss is a clip-list walk, once a
                                ; call - and since .pass resolves the FIRST
                                ; point's box itself, not even that
%else
    KSEGR ax                    ; gfx_ls_box reads the clip table through DS,
    mov ds, ax                  ; so put the kernel's back - by RELOAD, and
    call gfx_ls_box             ; through no wrapper, because a wrapper is two
    mov ds, [gfx_pt_cseg]       ; more words of the caller's slice. AX is dead
                                ; here: nothing writes it until `%%row`
    GFXPT_RTAB                  ; ...and gfx_ls_box spends BX on the clip
                                ; table's cursor, so the base comes back here
                                ; the rect that holds it, if any - and an EMPTY
    cmp si, [cs:gfx_ls_bx1]     ; box if none does, which skips the point and
    jl %%skip                   ; leaves the next one to re-resolve
    cmp si, [cs:gfx_ls_bx2]
    jg %%skip
    cmp dx, [cs:gfx_ls_by1]
    jl %%skip
    cmp dx, [cs:gfx_ls_by2]
    jle %%have
%endif
%%skip:
    dec cx                      ; not `loop`: the reach from out here is not
    jnz %%each                  ; rel8's to give, and this path is taken once
                                ; a call rather than once a point. In reach on
%%done:                         ; kern_big (-2 a loop, kernel size pass 21);
                                ; nasm's own `jz $+5 / jmp near` on kern_small,
                                ; the bytes that were written here
%endmacro

%ifdef KERN_BIG
; -----------------------------------------------------------------------------
; gfx_pt_miss - GFXPT_LOOP's miss arm, ONE copy for kern_big's three loops
; (size pass 9: 69 bytes). Re-resolve the box for the point (SI, DX) and say
; whether it holds it.
; in:  SI = x, DX = y (virtual), DS = the caller's array segment
; out: CF = 0 inside the box, CF = 1 outside (the point is skipped); BX = the
;      row table again; DS = the array's again; AX spent
;
; gfx_ls_box reads the clip table through DS, so the kernel's goes back - by
; RELOAD - and it spends BX on the clip table's cursor, so the base comes back
; here. An EMPTY box comes back if no rect holds the point, which skips it and
; leaves the next one to re-resolve. ONE stack word deeper than the inline arm
; it replaces, at a point the slice-class gate (t_stkclass) still walks.
; -----------------------------------------------------------------------------
gfx_pt_miss:
    KSEGR ax
    mov ds, ax
    call gfx_ls_box
    mov ds, [gfx_pt_cseg]
    GFXPT_RTAB
    cmp si, [cs:gfx_ls_bx1]
    jl .out
    cmp si, [cs:gfx_ls_bx2]
    jg .out
    cmp dx, [cs:gfx_ls_by1]
    jl .out
    cmp dx, [cs:gfx_ls_by2]
    jg .out
    clc
    ret
.out:
    stc
    ret

%endif
%ifdef KERN_SMALL
    nop                         ; PARITY, never executed (both kernels end a
                                ; `ret` above). Kernel size pass 21 took an odd
                                ; 9 from here to gfx_blit4 on kern_small - the
                                ; dead line stub's 2 above, gfx_points' empty
                                ; test (3) and its ink reload (3) below, and the
                                ; nop that stood here for gfx_points' hide - so
                                ; this byte keeps gfx_blit4 and every hot routine
                                ; after it at their parity (t_hotpar). kern_big
                                ; takes an even 10 over the same span, its
                                ; gfx_disp_run's `kret_bp` above being the tenth,
                                ; and needs no pad
%endif

; -----------------------------------------------------------------------------
; gfx_points - draw a set of pixels the CALLER computed (SPEC.md 5.6.9)
; in:       ES:SI = CX records of two words each, x then y; CX = how many
;           (0 legal, does nothing); [gfx_color] = the ink; the lock held
; out:      nothing; preserves every register
;
; gfx_line answered "draw this line" and 5.6.7's walk "draw the next N pixels
; of it"; this answers "draw THESE pixels", and since 5.12.7 took the other two
; out it is the whole of that family - every app-side walker in the tree
; commits through it (5.12.5), so what a point costs is what a figure costs.
;
; **THE CALLER'S ARRAY IS IN DS AND THE FRAMEBUFFER IN ES**, both set once, so
; the loop loads no segment register per point. That is why every kernel word
; below is reached `cs:`: `.bss` and `.text` share the kernel's segment, and
; `vid_rowtab` is `ss:` as it always was. The two helpers that DO want DS -
; gfx_ls_box and gfx_rowbase_calc's frame - have wrappers that set it, and both
; are off the hot path.
; -----------------------------------------------------------------------------
gfx_points:
    jcxz gfx_hl_ret             ; nothing to draw is answered BEFORE anything
                                ; is pushed and before the arrow comes down -
                                ; no pixel is written, so no hide is owed -
                                ; through gfx_hline's `ret`, the nearest one
                                ; above (`.out` is past a rel8's reach). It
                                ; was `or / jnz .work / ret`: three bytes more,
                                ; and the drawing call paid a taken jump (16
                                ; clocks) where it now pays a jcxz not taken
                                ; (6). The empty call leaves the CALLER's
                                ; flags rather than `or cx, cx`'s, which no
                                ; contract names (SPEC.md 5.6.9: out nothing)
.work:
    call fnt_unlazy             ; UNARMED this may write any pixel on the
                                ; screen and the deferred hide is owed; ARMED,
                                ; gfx_ls_box confines every point to the
                                ; region, which wm_clip_set already asked
                                ; cur_lazyck about - a glyph's contract, so
                                ; the glyph's test (SPEC.md 7.1.4). Spent
                                ; unconditionally it hid an arrow parked on
                                ; the OTHER display of an extended desktop on
                                ; every explosion a game drew (tests/
                                ; dispmcfs.py). Owed HERE, above everything
                                ; that reads state the arrow's removal could
                                ; change
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es                     ; ...and NOT `push ds`. The loop gives DS away
                                ; (see the header) and takes it back by RELOAD
                                ; at `.out` - four bytes of code against two of
                                ; the CALLER'S STACK, which is the scarce one:
                                ; an OSAPI_* call runs on its caller's slice,
                                ; and the thinnest in the tree has 44 bytes
                                ; spare (docs/FIELD-NOTES.md 42)
%ifdef GFX_VGA                  ; GFX_VGA is defined exactly when KERN_BIG is
    mov byte [gfx_pt_f], 0      ; (kernel.asm:445), so ONE gate covers both a
    cmp byte [vid_mono], 0      ; planar adapter - which is gfx_pixel's work
                                ; either way - and a second display, which
    je .slow                    ; SPEC.md 5.6.9.5 answers by RUNNING rather
                                ; than by measuring. Neither test survives
                                ; kern_small's assembly, so that build gets
                                ; (ONE byte asks "1bpp?": vid_depth_set is the
                                ; only writer of the vid_mono/vid_planes pair
                                ; and stores 0101h or 0400h, so mono IS one
                                ; plane - the planes test that followed this
                                ; went in size pass 9)
    cmp byte [vid_ndisp], 1     ; the fast arm alone and `.slow` is a branch
    jbe .pass                   ; nothing can take (5.6.4.5's shape one
    cmp byte [gfx_dnest], 0     ; routine along)
    jne .slow                   ; an OUTER whole-shape hook already chose a
                                ; display and translated for it, so `.slow`
                                ; is what it wants - gfx_blit4's own gate
    mov ax, [es:si]             ; HOOK THE DISPLAY THE FIRST POINT IS ON. Not
    mov bx, [es:si+2]           ; a bounding box: see 5.6.9.5 - the pass
    call vid_disp_of            ; REPORTS a point another card holds, and a
    mov dl, al                  ; straddling array is the only one that pays
.hook:
    call gfx_disp_enter_n       ; DL names it, so the DEAD ZONE cannot send
                                ; this to the primary by mistake (39.14.7.2)

    ; --- SPEC.md 39.14.6: AND NOW ASK THE DISPLAY WE ACTUALLY ENTERED -------
    ; The two tests at the gate ran before `vid_disp_of` was called, so they
    ; describe whichever display the LAST primitive left current (39.14.3
    ; restores none on purpose). The hook above enters the display the first
    ; point is on, and `.done`'s second pass enters the OTHER card outright -
    ; neither of which need be 1bpp. `.pass` then loads ES from THAT display's
    ; [vid_rseg], which on a VGA primary is 0, and runs the one-bit inline
    ; loop into segment 0: the IVT, the BIOS data area and this kernel's own
    ; .text from 0x0600. vga_xor_rect_vram's banner is the same defect in
    ; sw_col, with the same ending - "the machine rebooted or froze".
    cmp byte [vid_mono], 0      ; (1bpp IS one plane - see the gate above)
    jne .pass
.unhook:
    call gfx_dleave             ; give the hook back and draw it a point at a
                                ; time - gfx_pixel resolves each point's own
                                ; display, which is what this call wanted
                                ; anyway. A second pass re-draws the first
                                ; card's points, in the same [gfx_color]: the
                                ; cost is real and the picture is identical

    ; SPEC.md 5.6.9.2: one gfx_pixel a point - it clips, resolves the display
    ; and draws on a planar adapter itself. It sits HERE, between the gates and
    ; the body, because every conditional jump on an 8086 is rel8 and the fast
    ; loop is longer than one reaches; the way back out is a near jmp, which
    ; has no such limit. gfx_ls_box's own comment is this trap one file up.
.slow:
    mov bp, si
    mov si, cx                  ; the count moves out of CX: gfx_pixel takes
.sp:                            ; its x THERE, which is gfx_lstep_slow's idiom.
    mov cx, [es:bp]             ; ES stays the ARRAY's throughout: gfx_pixel
                                ; is a public primitive and keeps it, so it is
                                ; neither banked nor reloaded a point (size
                                ; pass 9)
    mov dx, [es:bp+2]
    add bp, 4
    call gfx_pixel_n            ; AX and BX are this loop's to lose (the
                                ; prologue banked them): the non-preserving
                                ; pixel, ~80 clocks a point under the old
                                ; push/pop wrapper (SPEC.md 5.7.3)
    dec si
    jnz .sp
    jmp .out
%endif
.pass:
    push si                     ; A PASS MAY RUN TWICE (SPEC.md 5.6.9.5), so
    push cx                     ; the array and the count are banked across it
%ifdef KERN_BIG
    ; --- SPEC.md 5.6.9.5: the ACTIVE display, in the space the loop asks its
    ; questions in. Once a PASS, never per point. It was gfx_pt_resolve, with
    ; this one call, until kernel size pass 17 wrote it here: AX and BX are
    ; both dead at this point (the ink load below writes AL, gfx_ls_box
    ; spends BX), so its AX bank, call and ret went (-6)
    mov bx, [vid_ox]            ; Each origin is read ONCE into BX and every
    mov ax, [vid_cwm1]          ; store is AX's short form (size pass 10)
    add ax, bx
    mov [gfx_ls_d2], ax
    mov [gfx_ls_bx2], ax        ; ...and the UNARMED box is the display, so it
    mov [gfx_ls_bx1], bx        ; is written here once a pass: gfx_ls_box's no-
                                ; region arm used to copy all four at every
                                ; call (size pass 10)
    sar bx, 1                   ; ...its BYTE column, which is exact: a
    sar bx, 1                   ; display origin is a multiple of 8 (39.19.3
    sar bx, 1                   ; puts it at the primary's own width)
    mov [gfx_pt_kx], bx
    mov bx, [vid_oy]
    mov [gfx_ls_by1], bx
    mov ax, [vid_chm1]
    add ax, bx
    mov [gfx_ls_d4], ax
    mov [gfx_ls_by2], ax
    mov ax, [vid_rowmax]
    add ax, bx
    mov [gfx_pt_rmax], ax
    mov ax, vid_rowtab
    sub ax, bx
    sub ax, bx
    mov [gfx_pt_rtab], ax
    and byte [gfx_pt_f], ~PT_OOB & 0xFF     ; ...and nothing off it seen yet
%endif
    ; --- EVERYTHING THE LOOP NEEDS, resolved once, while DS is still ours ---
    mov al, [gfx_color]         ; [gfx_ln_ink] = 00 paper / FF ink / 01
    call gfx_ink                ; dither: [gfx_color] resolved to the 1bpp
    mov [gfx_ln_ink], al        ; class once. This was gfx_ls_ink, its one
                                ; call (kernel size pass 16, -4)
    mov bp, si                  ; SPEC.md 5.6.9.1: the box is RESOLVED for the
    mov dx, [es:bp+2]           ; FIRST point here, while DS is still ours, so
    mov si, [es:bp]             ; it cannot match whatever the last caller left
    call gfx_ls_box             ; - and the first point is an ordinary hit
                                ; rather than a guaranteed trip down the miss
                                ; arm (size pass 9: it was an EMPTY box stored
                                ; here, which forced that trip on every call).
                                ; gfx_ls_box keeps AX, CX and DI and spends BX,
                                ; which GFXPT_RTAB below reloads - so AL is
                                ; STILL the class here, banked in a register
                                ; across the two segment loads below. (It was
                                ; reloaded from [gfx_ln_ink] here: three bytes
                                ; and a memory read a call, kernel size pass
                                ; 21)
    mov [gfx_pt_cseg], es       ; ...and the array's segment, which the miss
    mov dx, es                  ; path reloads DS from
    mov bx, [vid_rseg]          ; BX = the framebuffer's
    mov ds, dx                  ; --- and from here DS is the CALLER's, so
    mov es, bx                  ;     every kernel word is `cs:`
    GFXPT_RTAB                  ; ...and BX is the ROW TABLE's base from here
                                ; to the end of the loop (SPEC.md 5.6.9.5)
%ifdef KERN_SMALL
    ; --- ONE LOOP, and it is a DECISION rather than a build falling out of a
    ; gate. The three-way split below is 257 bytes for 92 cycles a point
    ; (PERFORMANCE.md Set 143.3.2), and 257 resident bytes are worth more on
    ; the machine that has 128KB than 92 cycles are.
    GFXPT_LOOP 0
%else
    ; THE CLASS IS DISPATCHED ONCE A CALL. It used to open with `je .ink` over
    ; two whole loop expansions, which nasm assembles to five bytes (`75 03 /
    ; E9 xx xx`, the jump-around-a-near-jmp an 8086 needs past rel8). Since
    ; size pass 9 shared the loops' miss arm (gfx_pt_miss) each expansion is
    ; short enough that, with the ink loop FIRST, every conditional reaches.
    cmp al, 0xFF
    jne .notink                 ; INK FIRST (size pass 9): every branch here is
    GFXPT_LOOP 1                ; now short but one, and the classes pay 4 (ink,
    jmp .done                   ; 15 less than it did), 20 (dither, the same)
.notink:                        ; and 32 (paper, the same) clocks to reach their
    or al, al                   ; loop. The one NEAR jump is this `jmp .done`
    jz .paper                   ; above, over two expansions
    GFXPT_LOOP 3
    jmp .done
.paper:
    GFXPT_LOOP 2
%endif
.done:
    KSEGR ax                    ; DS back, by reload rather than by pop: kernel
    mov ds, ax                  ; code always runs DS = CS = KERNEL_SEG, so
    mov es, [gfx_pt_cseg]       ; there is nothing to remember - and ES back to
    pop cx                      ; the ARRAY, which a second pass re-reads
    pop si
%ifdef GFX_VGA
    ; --- SPEC.md 5.6.9.5: DID ANY POINT BELONG TO THE OTHER CARD? -----------
    ; The pass drew every point this display holds and skipped the rest, and
    ; gfx_ls_box set [gfx_pt_oob] if any of the skipped ones was off the
    ; DISPLAY rather than merely outside the clip. So a straddling array runs
    ; twice - once per card, each on the inline loop - and an array that fits
    ; one display, which is very nearly all of them, runs ONCE and paid
    ; nothing to find that out. VID_NDISP_MAX is 2, so `xor dl, 1` is the
    ; other card and one extra pass is all there can ever be.
    cmp byte [gfx_dnest], 0     ; ...and THAT is whether this call hooked: the
    je .out                     ; gate refused unless it found this zero
    call gfx_dleave
    test byte [gfx_pt_f], PT_OOB
    jz .out
    test byte [gfx_pt_f], PT_2ND
    jnz .out
    or byte [gfx_pt_f], PT_2ND
    mov dl, [vid_cur]
    xor dl, 1
    jmp .hook
%endif
.out:
    jmp kret_es                 ; THE LEAVE IS NOT HERE - `.done` owns it,
                                ; because only a pass can know whether another
                                ; one follows - AND NEITHER IS DS: every way in
                                ; has it back already. `.done` reloads it
                                ; before any jump here, and `.slow` never gave
                                ; it away (gfx_pixel is called with the
                                ; kernel's). The second `KSEGR ax / mov ds, ax`
                                ; that stood here went (kernel size pass 18,
                                ; -4). The shared ladder (size pass 10): eight
                                ; pops and the ret, once a CALL and not a point

; --- the two wrappers the cold paths go through -----------------------------
; Both exist because the loop has given DS away. gfx_ls_box reaches the clip
; table through it and gfx_rowbase_calc clobbers the loop's own CX and DX, so
; each is wrapped once here rather than guarded inside the loop.

; gfx_pt_row - DI = the row base for the row in DX, for a row past the row
; table's end. gfx_rowbase_calc is all `cs:` so it needs no DS, but it answers
; in AX and clobbers CX and DX - which are this loop's counter and its y.
; Preserves every register but DI.
gfx_pt_row:
    push cx                     ; ...and NOT AX: it is the answer, and nothing
    push dx                     ; in the loop reads it until `%%row` writes it
    mov ax, dx
%ifdef KERN_BIG
    ; SPEC.md 5.6.9.5: DX IS VIRTUAL and gfx_rowbase_calc wants the display's
    ; own y. `cs:`, because the loop has given DS away to the caller's array.
    ;
    ; THIS PATH IS THE WHOLE SECONDARY DISPLAY and not the rare row past the
    ; table's end: SPEC.md 39.3.1 has vid_ctx_act CLEAR [vid_rowmax] when a
    ; non-primary display is activated, because vid_rowtab is one array holding
    ; the primary's addressing and the two adapters disagree about every row
    ; but 0 and 1. So on display 1 the bound is oy and every point arrives
    ; here. Missing the subtraction drew the whole of a secondary-display array
    ; at the wrong rows - which reads as the card drawing NOTHING, because the
    ; rows it computed were off the end of its own aperture.
    sub ax, [cs:vid_oy]
%endif
    call gfx_rowbase_calc
    mov di, ax
    pop dx
    pop cx
    ret

; --- the bit a pixel is ------------------------------------------------------
; Read `cs:` (see the header). A table because the shift this replaces is
; 8+4n clocks and wants CL, and CL is the loop counter's. (gfx_bitclr, the
; seven it is not, stood beside it with no reader since the loops became one
; per ink class - the paper loop inverts the set mask it already has.)
gfx_bitset: db 0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01


; gfx_ls_addr IS GONE (SPEC.md 5.6.9.3). It resolved one point's byte
; and bit and was a call inside gfx_points' loop; the loop does it
; inline now, and gfx_points was its ONLY caller once 5.12.7 took the
; walk family out - so what would have been duplication is a move.

; gfx_ls_box - the clip rect containing (SI,DX), into gfx_ls_bx1..by2. With
; the region disarmed that is the screen; with no rect containing the point
; it is an EMPTY box, so the caller skips the pixel and re-resolves at the
; next one. Preserves every register.
gfx_ls_box:
    push ax                     ; (no DI bank, kernel size pass 17, -2: nothing
    push cx                     ; here writes DI, and CLIPQ's gfx_clip_query
    CLIPQ                       ; keeps every register)
    ; NO REGION: the box is the ACTIVE DISPLAY's own extent, in VIRTUAL space
    ; (SPEC.md 5.6.9.5) - which on display 0, and on every one-card machine,
    ; is the screen exactly as it always was.
%ifdef KERN_BIG
    je .oobck                   ; ...and on kern_big gfx_points' .pass has ALREADY
                                ; written it, at this pass's head (size pass
                                ; 10: once a pass rather than at every call
                                ; here). Nothing can have moved it since: a
                                ; region's presence cannot change inside one
                                ; gfx_points call - the hidden dock's hole is
                                ; armed by the FIRST CLIPQ that sees it and
                                ; stays armed - so an unarmed call follows only
                                ; unarmed ones, none of which writes the box
%else
    jne .armed
    xor ax, ax                  ; gfx_ls_d1 and d3 are 0 on this build: a
    mov [gfx_ls_bx1], ax        ; register zero, not a load of a zero word
    mov [gfx_ls_by1], ax        ; (kernel size pass 20, -4 and faster)
    mov ax, [gfx_ls_d2]
    mov [gfx_ls_bx2], ax
    mov ax, [gfx_ls_d4]
    mov [gfx_ls_by2], ax
    jmp short .oobck
%endif
.armed:
    ; SPEC.md 5.6.9.5: THE POINT IS VIRTUAL AND SO IS wm_clip_tab, so the scan
    ; is a straight compare and the survivor needs no translating back. That
    ; is 39.14.9 UNDONE at the other end - it copied the point into
    ; gfx_ls_vx/vy, added the origin, scanned, and then put the rect through
    ; gfx_ls_lx/ly to bring it home, all because the walk it served ran in the
    ; display's own coordinates. The loop runs in virtual ones now, so the two
    ; helpers, the two scratch words and both conversions are gone.
    mov bx, wm_clip_tab
    mov cx, [wm_clip_n]
.scan:
    cmp si, [bx + WCR_X1]
    jl .next
    cmp si, [bx + WCR_X2]
    jg .next
    cmp dx, [bx + WCR_Y1]
    jl .next
    cmp dx, [bx + WCR_Y2]
    jg .next
    ; ...INTERSECTED WITH THE DISPLAY, and that is the one thing the clamp was
    ; always for: a clip rect may span the seam, and a box reaching past this
    ; card's last column would have the loop addressing off the end of its own
    ; framebuffer. gfx_ls_d1..d4 is the display's virtual rect, resolved once
    ; a pass - on a one-card machine it is 0,0,vid_cwm1,vid_chm1 and the four
    ; clamps below are what the old code's two gfx_ls_lx calls and two
    ; cwm1/chm1 compares already cost.
    mov ax, [bx + WCR_X1]
%ifdef KERN_BIG
    cmp ax, [gfx_ls_d1]
    jge .x1ok
    mov ax, [gfx_ls_d1]
%else
    or ax, ax                   ; gfx_ls_d1 is 0 here: max(AX, 0) as a sign test
    jns .x1ok                  ; (kernel size pass 20, -3 and no load)
    xor ax, ax
%endif
.x1ok:
    mov [gfx_ls_bx1], ax
    mov ax, [bx + WCR_X2]
    cmp ax, [gfx_ls_d2]
    jle .x2ok
    mov ax, [gfx_ls_d2]
.x2ok:
    mov [gfx_ls_bx2], ax
    mov ax, [bx + WCR_Y1]
%ifdef KERN_BIG
    cmp ax, [gfx_ls_d3]
    jge .y1ok
    mov ax, [gfx_ls_d3]
%else
    or ax, ax                   ; gfx_ls_d3 is 0 here: max(AX, 0) as a sign test
    jns .y1ok                  ; (kernel size pass 20, -3 and no load)
    xor ax, ax
%endif
.y1ok:
    mov [gfx_ls_by1], ax
    mov ax, [bx + WCR_Y2]
    cmp ax, [gfx_ls_d4]
    jle .y2ok
    mov ax, [gfx_ls_d4]
.y2ok:
    mov [gfx_ls_by2], ax
    jmp short .oobck
.next:
    add bx, WCR_SZ
    loop .scan
    mov ax, 1                   ; nothing holds it: an empty box, so every
    mov [gfx_ls_bx1], ax        ; later pixel re-resolves rather than
    mov [gfx_ls_by1], ax        ; inheriting a stale rect - and no OOB either,
    dec ax                      ; the point being CLIPPED and not off-display.
    mov [gfx_ls_bx2], ax        ; AX is banked at the entry, so the four
    mov [gfx_ls_by2], ax        ; stores take the accumulator forms
%ifdef GFX_VGA                  ; (without the multi-display test below .oobck
    jmp short .out              ; IS .out, and the jump is not assembled)
%endif
.oobck:
%ifdef GFX_VGA
    ; SPEC.md 5.6.9.5: IS THE POINT OFF THIS DISPLAY ALTOGETHER? The box above
    ; is the clip rect cut to the display, so "outside the box" is two things
    ; at once and only one of them wants a second pass. This asks the display
    ; DIRECTLY - a point some other card holds - which is what gfx_points
    ; re-runs for, and a point merely clipped away must NOT set it or an
    ; ordinary damage repaint would pay a whole extra pass.
    cmp byte [vid_ndisp], 1
    jbe .out                    ; one display: nothing can be off it
    cmp si, [gfx_ls_d1]
    jl .oob
    cmp si, [gfx_ls_d2]
    jg .oob
    cmp dx, [gfx_ls_d3]
    jl .oob
    cmp dx, [gfx_ls_d4]
    jle .out
.oob:
    or byte [gfx_pt_f], PT_OOB
%endif
.out:
    pop cx
    pop ax
    ret



%ifndef VID_EXT
; gfx_blit4's EMPTY-BLOCK exit (below): its `jz`s reach this backward in two
; bytes, where .out, 700 bytes down, needs the five-byte jump-over form - and
; a jump-over is 16 clocks on the path that does NOT jump, which is every
; non-empty blit. The empty block pays a jmp more instead
vga_b4out:
    jmp gfx_blit4.out
%endif

; -----------------------------------------------------------------------------
; SPEC.md 5.6's LINE FAMILY WAS HERE, and SPEC.md 5.12.7 took it out.
;
; gfx_line, gfx_line_raw, gfx_line_mono, gfx_line_fast, gfx_line_runs,
; gfx_lf_wide3, gfx_lm_pre and gfx_line_flush - the arbitrary-angle line, its
; 1bpp and 4bpp renderers, 5.6.4.1's interval walk and 5.6.6's dilation - are
; all gone, with 5.6.7's resumable walk (gfx_linit / gfx_lstep / gfx_lstepv).
; Every caller in the tree draws its own now, through apps/os88gfx.inc, and
; commits with gfx_points or gfx_blit1.
;
; WHAT STAYED, and it is the interesting half: gfx_points still needs the
; clip rect a point falls in, its byte and bit, the ink class and the second
; display's translation - which is 5.12.5's point seen from the kernel side.
; gfx_ls_box is still a routine; the ink class, the byte and bit and the
; translation are inline in gfx_points now. The per-call concerns did not
; move into the apps, so the code that answers them did not either.
; -----------------------------------------------------------------------------

; -----------------------------------------------------------------------------
; gfx_blit4 - draw a block of packed 4bpp pixels (SPEC.md 5.4/42)
;
; in:       ES:SI = source, packed 4 bits per pixel, 2 pixels per byte, the
;                   HIGH nibble leftmost - the layout apps/paint's canvas
;                   already uses, and the one a 16-colour BMP row uses
;           BP    = source stride in bytes (one row to the next)
;           AX    = destination x, BX = destination y (screen coords)
;           CX    = width in pixels (> 0), DX = height in rows (> 0)
; out:      nothing; every register preserved. [gfx_color] is UNSPECIFIED
;           afterwards: a run path leaves the last run's colour in it, the
;           two row decoders the caller's.
; clobbers: nothing else (flags)
;
; What this is, and what it deliberately is not. It draws each row with one
; of three writers - runs (a gfx_hline each, or vga_blit_span straight into
; the planes), the 1bpp pair decoder (SPEC.md 5.4.1.1) or the planar
; transpose (5.4.1.3) - chosen per call and, on VGA, per row. The run path
; is the same thing apps/paint's pt_blit
; did in the package, and therefore the same pixels - but from INSIDE the
; kernel. That is the whole win and it is a large one: since packages own a
; segment (SPEC.md 20.1) every gfx call from one is a FAR call, so a canvas
; repaint that cost N far calls plus N run scans now costs ONE call and a
; near loop. The run path also works on every adapter and inside a clip
; region without one line of adapter-specific code, because gfx_fill
; already does; the two row decoders are adapter-specific and are used
; only on screen, with no region in the way.
;
; **The run scan compares BYTES, not pixels, and that is the whole speed of
; the SCAN.** A run of colour c is a run of bytes equal to c|c<<4, so
; `repe scasb` walks it two pixels at a time at about 15 clocks a byte -
; roughly seven and a half clocks a pixel. The odd ends are handled by hand:
; the first pixel when the run starts on a low nibble, the last when it ends
; on a high one.
;
; The first version of this routine decoded every pixel individually instead
; - read the byte, test the parity, `shr al, cl` by four, compare, branch -
; and that is 75 to 90 clocks a pixel on an 8086, because a 4-bit shift by CL
; alone is 24 of them. It kept the SHAPE of the optimisation (one call per
; run) and threw away the optimisation. Those two cycle counts are still
; WRITTEN DOWN rather than measured, and the "quarter of a second to over
; two" figure this comment used to give for a 448x280 repaint was derived
; from them; the ratio is the point and the absolute numbers are not
; measurements. What HAS since been measured on the target machine is more
; important than either, and it is below.
;
; **What a blit actually costs, measured on a 4.77MHz 8088 (PERFORMANCE.md
; Part 9): `runs x 0.5 ms`.** Each coalesced run is one gfx_hline, and a
; drawing call on this machine has a ~756us FIXED cost - far call, lock, clip
; test, dispatch, gfx_rowbase - before it draws a pixel. Three routes agree:
; a 64-run solid blit is 441us a call, a 1,024-run striped one 548us, and
; GFX_HLINE 8px through the API 765us. So the pixel count barely enters the
; price at all and **how FLAT the source is decides it**: the same 4,096
; pixels cost 28.2 ms solid and 561 ms in 4-pixel stripes, a 20x spread with
; no pixel of difference. A caller that wants a blit to be cheap makes its
; art flat; a caller that must draw detail should expect ~0.5 ms per colour
; change per row, and budget accordingly.
;
; A plane-parallel VGA fast path (build a byte-per-8-pixels mask per plane
; and write it through the Map Mask) would beat this on detailed pictures and
; lose to it on flat ones, and it would need its own 1bpp
; twins. It has since been taken - vga_blit_prow (SPEC.md 5.4.1.3) below, and
; sw_blit_row (5.4.1.1) for 1bpp - and docs/plans/completed/PAINT-NOTES.md
; records why it was not the first one.
;
; Colour reduction on a 1bpp adapter is the pair tables' (sw_pairbuild builds
; them from gfx_inktab), or gfx_fill's per run for a block off the screen in
; x (SPEC.md 39.4) - so a 16-colour picture reads as black/dither/white there
; exactly as the rest of the UI does.
;
; ...and a DISPLAY SPLIT is THREE cases now, not one, and the paragraph that
; used to sit here got its own cost wrong twice (SPEC.md 39.14.7.1):
;
;   - the block FITS one display -> the whole-shape hook, and 5.4.1's fast
;     path exactly as a one-card machine has it (39.14.7.1);
;   - it STRADDLES and the seam can be cut -> two halves, each hooked to its
;     own display and each on its own fast path (39.14.7.2). Measured at
;     44.56x against the case below, PERFORMANCE.md Set 112;
;   - it straddles and the cut is refused - an ODD number of pixels left of
;     the seam, which no source pointer can express two pixels to a byte -
;     -> the destination stays VIRTUAL and each run splits itself through
;     gfx_fill's own GFXDISP, which is 39.14.7's mechanism and is what
;     NOBLITCUT=1 restores for all three.
;
; The last of those is not "a slower way of writing a run": it is 5.4.1's
; fast path given up on the WHOLE block, every run of it paying a gfx_fill's
; own arrival. That is why the first two exist. On every one-card machine
; none of it costs anything at all, because the gate short-circuits on
; [vid_ndisp] two instructions in.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; gfx_blitd - OSAPI_GFX_BLITD (SPEC.md 120.7): a package's block AT THE
;             DISPLAY'S DEPTH, or its DAC entries - the driver's whole, and
;             nothing of the kernel's but the cursor hide. ES:SI = pixels, BP
;             = the stride, AX/BX = x/y, CX/DX = w/h; CX = 0 is the palette
;             form. out CF = 1 refused: a display that is not packed, a
;             kernel without the hook, or the driver's own refusal
; -----------------------------------------------------------------------------
gfx_blitd:
%ifdef VID_EXT
    cmp byte [vid_ndisp], 1     ; TWO DISPLAYS (SPEC.md 120.22): the packed one
    ja .two                     ; may be display 1, and [vid_planes] is the
                                ; display drawn LAST - asked at .go instead,
                                ; of the display the block is on
    cmp byte [vid_planes], 4    ; a packed display (vidext.inc's VIDEXT)
    jbe .no
.two:
    call cur_unlazy             ; off the clip list (SPEC.md 11.3): 7.1.4
    jcxz .go                    ; the palette form has no rectangle
    CLIPQ                       ; A REGION IS ARMED: WALK IT (SPEC.md 120.11.3),
    je .go                      ; every fragment a blit of its own with the
    call COLD_SEG:gfx_bdwalk    ; region disarmed - gfx_blit4's walk (5.4.1.5).
    jnc .done                   ; walked (CF = 1: nested in an outer hook, not)
                                ; NOTHING BANKED ROUND IT: .frags keeps AX..DI
                                ; (its head's six pushes, .pcout's pops), a
                                ; piece keeps BP and ES (gfx_bdpiece's
                                ; api_gfx_blitd keeps all), and gfx_bdwalk's
                                ; own two writes are memory - so every register
                                ; comes back as it went, walked or nested. The
                                ; eight pushes and pops that stood here were
                                ; gfx_blit4's habit (size pass vsp1: -18)
.go:
    cmp byte [vid_ndisp], 1     ; one display: packed, asked at the top - the
    jbe .gtest                  ; driver's (the one emission of the selector)
    jcxz .gpal                  ; --- two displays (SPEC.md 120.22) ---------
    call gfx_disp_enter         ; the block's anchor: its display current and
    call .gtest                 ; AX/BX that display's own - a whole shape,
    jmp gfx_dleave              ; gfx_blit4's hook; the leave keeps CF
.gpal:                          ; the palette form has no anchor: the DAC is
    push ax                     ; the packed display's, which is display 1
    mov al, [vid_ctx + VID_CTX_SZ + VID_CTX_KIND]   ; when it is the VESA one
    sub al, VID_VESA            ; (a Hercules primary's) and display 0
    cmp al, 1                   ; otherwise: CF = 1 exactly when AL was VESA
    sbb al, al
    neg al                      ; AL = 1 or 0
    call vid_ctx_act
    pop ax
.gtest:
    cmp byte [vid_planes], 4    ; that display packed? (the Hercules is not)
    jbe .no
    VXCALL VX_BLITD             ; the driver's, and back here with its CF
.done:
    ret
    db 0                        ; PARITY, never executed: every hot routine
                                ; after this keeps its entry parity
                                ; (t_hotpar.py)
%endif
.no:                            ; ...and THE refusal (CF = 1, nothing else
    stc                         ; touched) for the slots a build has no body
    ret                         ; for: gfx_blitp without the planar decoder
                                ; and gfx_spans on kern_small name it rather
                                ; than carry a `stc / ret` each (kernel size
                                ; pass 21: -4 on kern_small)

%ifdef VID_EXT
; gfx_blit4's EMPTY-BLOCK exit (below): its `jz`s reach this backward in two
; bytes, where .out, 700 bytes down, needs the five-byte jump-over form - and
; a jump-over is 16 clocks on the path that does NOT jump, which is every
; non-empty blit. The empty block pays a jmp more instead. RIGHT ABOVE the
; entry on a kernel with gfx_blitd's body, since SPEC.md 120.22 grew it past
; a rel8 of the old place (kept there on kern_small, byte for byte)
vga_b4out:
    jmp gfx_blit4.out
%endif

gfx_blit4:
    KFZ 25                      ; a packed-4bpp block (SPEC.md 5.4)
    call cur_unlazy              ; off the clip list (SPEC.md 11.3): 7.1.4
                                ; ...but NOT off the display split HERE: the
                                ; hook is taken below, just above .hkdone,
                                ; when the block fits one display (SPEC.md
                                ; 39.14.7.1), and a straddle is cut at the
                                ; seam (39.14.7.2). Only a cut the seam
                                ; refuses keeps the destination VIRTUAL, each
                                ; coalesced run splitting itself through
                                ; gfx_fill's own GFXDISP.
                                ; Nested (gfx_dnest != 0) the runs take
                                ; GFXDISP's local path, which is what an
                                ; outer whole-shape hook wants.
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
%ifdef KERN_BIG
    mov word [gfx_blit_fst], 0  ; BEFORE the two guards below, or a call that
                                ; draws nothing inherits the last one's answer
                                ; and .out resets a VGA that was never armed -
                                ; AND gfx_blit_hk with it, one word, for the
                                ; same reason: .done reads it too, and it was
                                ; cleared only past the guards, so an empty
                                ; blit on an extended desktop could inherit a
                                ; hooked one's YES and bring down a nest it
                                ; never put up (found in size pass 9, which
                                ; made the byte a union member and so made the
                                ; stale value ANY primitive's)
%else
    mov byte [gfx_blit_fst], 0  ; BEFORE the two guards below, or a call that
                                ; draws nothing inherits the last one's answer
                                ; and .out resets a VGA that was never armed
%endif
%ifdef GFX_PLANE
    mov byte [gfx_blit_pok], 0  ; ...and the same for SPEC.md 5.4.1.3's, which
                                ; is armed ONLY down the .vga branch and read
                                ; on every run of every path. A clipped blit
                                ; goes straight to .slow and never passes the
                                ; arming, so without this it inherits the last
                                ; call's YES and hands a row to a decoder that
                                ; does not clip - which is the picture drawn
                                ; over the window on top of it
%endif
    or cx, cx                   ; an empty block leaves through the stub
    jz vga_b4out                ; ABOVE the entry: a short jz there is 4
    or dx, dx                   ; clocks not taken, where the five-byte form
    jz vga_b4out                ; .out needs is 16 - on every non-empty blit

%ifdef KERN_BIG
    ; --- A REGION IS ARMED: WALK IT (SPEC.md 5.4.1.5) ------------------------
    ; Every fragment the block meets is one piece, re-entering here with the
    ; region disarmed, so each takes the fast path and the display decision
    ; below as an uncovered blit would. ABOVE the hook, because wm_clip_tab is
    ; virtual and so is AX here; nested inside somebody else's hook it is not,
    ; and that case keeps 5.4.1.4's one-fragment test below
    CLIPQ
    je .nowalk
    call COLD_SEG:gfx_b4walk    ; CF = 1: nested, not walked
    jc .nowalk
.walked:
    jmp kret_bp                 ; NOT .out: the pieces leave gfx_blit_fst and
                                ; gfx_blit_hk as THEY left them, and a hook
                                ; nobody here put up must not come down
%ifndef NOBLITCUT
    ; --- the CUT and a NAMED HALF (SPEC.md 39.14.7.2), out of line HERE -----
    ; Behind the walk's own exit, which is the cut's: both are within a rel8
    ; of the two guards below that reach them (`jne .hkforce`, `jc .cut`),
    ; where at the routine's foot each was a relaxed five-byte jump whose
    ; COMMON arm - no cut, no named half - was the taken `jnz +3` (16 clocks
    ; where a short jcc not taken is 4). Kernel size pass 21: -14, and an even
    ; +14 for the run loop below, so its word operands keep their parity.
.cut:                           ; ...the CUT is EXTD.DRV's (kernel/extmod.inc's
    EXTCALL EXT_BCUT            ; ext_bcut since kernel size pass 13): a
    jnc .walked                 ; straddle exists only on an extended desktop,
    jmp short .hkdone           ; and EXTD.DRV is mounted for exactly that
                                ; long. Both halves drawn: out as a walk is.
                                ; CF = 1 is an ODD cut (or no image): 39.14.7's
                                ; path, unchanged
.hkforce:                       ; THIS call is one half: its display is named
    push dx                     ; and its teardown is its own
    mov dl, [gfx_blit_fd]
    dec dx                      ; DL = the display, fd - 1: fd is 1 or 2 here,
    call gfx_disp_enter_n       ; so nothing borrows into DH - which is banked
    pop dx                      ; round it regardless
    jmp short .hkset
%endif
.nowalk:                        ; (The walk's nested test is the walk's, in
                                ; .cold, and that is PARITY: this run loop and
                                ; all of .text after it move by an even 4.
                                ; PERFORMANCE.md Part 7)
    ; --- THE WHOLE-SHAPE HOOK, TAKEN WHEN THE BLOCK FITS ONE DISPLAY -------
    ; SPEC.md 39.14.7.1. This is the gate 39.14.7 considered and declined,
    ; and the field priced what declining it cost: a two-display machine sent
    ; EVERY blit down .slow, which is not "per-run gfx_disp_run instead of
    ; two compares" - it is giving up 5.4.1's fast path altogether, so each
    ; coalesced run became a full gfx_fill at its own ~756us arrival instead
    ; of a direct write into the framebuffer.
    ;
    ; Only AX/BX need translating: CX and DX are a WIDTH and a HEIGHT, which
    ; no display origin can move. That is why there is no GFXDORG here and
    ; why this costs one macro rather than the "second path through the
    ; routine" 39.14.7 weighed.
    ;
    ; ...AND THE STRADDLING CASE IS NO LONGER "the one that was already
    ; there", which is what this comment used to say and what 39.14.7.2 is
    ; about: it goes to .cut, which cuts the block at the seam and runs this
    ; routine once per half. Only a cut the seam REFUSES - an odd number of
    ; pixels left of it - falls through to the path that was already there.
    cmp byte [vid_ndisp], 1     ; ([gfx_blit_hk] was cleared at the top)
    jbe .hkdone                 ; one display: nothing to decide, and this is
                                ; every machine that was already fast
    cmp byte [gfx_dnest], 0
    jne .hkdone                 ; nested: an outer whole-shape hook owns the
                                ; translation and .slow is what it wants
%ifndef NOBLITCUT
    cmp byte [gfx_blit_fd], 0   ; SPEC.md 39.14.7.2: this call is one HALF of a
    jne .hkforce                ; cut, and its display is NAMED
%endif
    call vid_span_wh            ; this routine takes a width and a height
%ifdef NOBLITCUT
    jc .hkdone                  ; STRADDLING: leave the destination virtual
                                ; and let each run split itself, which is
                                ; 39.14.7's mechanism and still correct
%else
    jc .cut                     ; STRADDLING: cut it at the seam if it can be
%endif                          ; cut, and only then fall back to 39.14.7's
    call gfx_disp_enter         ; ...one display, so the block is local now -
.hkset:                         ; and straight to the enter: the `jbe` above
    mov byte [gfx_blit_hk], 1   ; already asked gfx_denter's one question.
                                ; The flag goes up AFTER the enter, so the
                                ; named half above shares this store (only
                                ; this routine reads it, at .clipfree and
                                ; .done, and the enter reads no gfx_blit_*)
.hkdone:
%endif

    mov [gfx_blit_w], cx        ; lock-held scratch, like vga12's rect block:
    mov [gfx_blit_x], ax        ; every drawing entry runs under the gfx lock
    mov [gfx_blit_h], dx        ; (SPEC.md 1 rule 6), so one copy serves
    mov [gfx_blit_sv], si       ; - and AX is the TRANSLATED x by here

    ; --- may a run go straight into the framebuffer? (SPEC.md 5.4.1) -------
    CLIPQ
%ifdef KERN_BIG
    jne .slow                   ; a region here is a NESTED call's - the walk
                                ; above took every other (SPEC.md 5.4.1.5) -
                                ; and no caller nests one: each run clips
                                ; itself, which only gfx_fill does
%else
    je .clipfree
    ; SPEC.md 5.4.1.4 - A REGION IS ARMED, BUT IS IT IN THE WAY? If the whole
    ; block lies inside ONE fragment there is nothing here to clip against and
    ; the fast path writes exactly the pixels the slow one would. 11.3.3's cull
    ; arms a region around every W_PAINT, so without this a Paint canvas gave up
    ; 5.4.1 on EVERY damage repaint and paid a whole gfx_fill per coalesced run:
    ; OS8088.GIF is one 466x110 blit and it measured 19.97 SECONDS on a 4.77MHz
    ; 8088 with a Hercules, 63's dither being a run a pixel
    push ax
    push bx
    push cx
    push dx
    add cx, ax                  ; wm_clip_t1 takes an INCLUSIVE rect where this
    dec cx                      ; routine takes a width and a height
    add dx, bx
    dec dx
    call wm_clip_t1             ; ...and NOT wm_clip_test, whose outward
    pop dx                      ; rounding under the cull is font_char's
    pop cx                      ; question and not this one (11.3.3)
    pop bx
    pop ax
    jc .slow                    ; it crosses a fragment edge: each run has to
                                ; clip itself against the region, which only
                                ; gfx_fill does
%endif
.clipfree:
%ifdef KERN_BIG
    cmp byte [vid_ndisp], 1
    jbe .dsp1                   ; one display: the fast path as it always was
    cmp byte [gfx_blit_hk], 0   ; two, and we took the hook above: the block
    je .slow                    ; is display-local and one display is current,
                                ; so the fast path is exactly right. Without
                                ; it - straddling, or nested by somebody else
                                ; - a run splits itself through gfx_fill's own
                                ; GFXDISP (SPEC.md 39.14.7)
.dsp1:
%endif
%ifdef VID_EXT
    cmp byte [vid_planes], 4    ; ONE compare for the three (SPEC.md 120.3.1):
    je .vga                     ; planar...
    ja .vx                      ; ...a packed display, the driver's (at .vx)
%elifdef GFX_VGA                ; ...and 1bpp falls through, as below
    cmp byte [vid_mono], 0
    je .vga                     ; (no test at all without a VGA in the build:
%endif                          ; [vid_mono] is 1 by construction there)
    or ax, ax                   ; 1 = THE ROW DECODER (SPEC.md 5.4.1), which
    js .slow                    ; does not clip in x: a left clip advances the
    add ax, cx                  ; source by a pixel count that may be ODD, and
    cmp ax, [vid_cw]            ; that shifts the nibble phase of every pair
    ja .slow                    ; after it. Every caller clips its own blit
    mov byte [gfx_blit_fst], 1
    cmp byte [gfx_pairbuilt], 0
    jne .slow
    call sw_pairbuild           ; once a boot, from gfx_inktab
%ifdef GFX_VGA                  ; (with no planar arm between, .slow is the
    jmp short .slow             ; next instruction and the jump is not
                                ; assembled)
%ifdef VID_EXT
.vx:                            ; a packed display (SPEC.md 120.3): the block
    VXCALL VX_BLIT4             ; is the driver's whole - the gfx_blit_* cells
    jmp .out                    ; are set, ES:SI and BP are the source - and
                                ; .out tears down nothing ([gfx_blit_fst] is
                                ; still 0) but the hook, if one was taken
%endif
.vga:
    mov byte [gfx_blit_fst], 2  ; 2 = the planar SPAN writer, whose Enable
    push ax                     ; Set/Reset is armed ONCE here and cleared at
    mov dx, VGA_GC              ; .out: only the colour and the bit mask
    mov ax, 0x0F01              ; change per run. GC1 = enable Set/Reset on
    out dx, ax                  ; all four planes, INLINE (size pass 10: it
    pop ax                      ; was vga_sr_on, a routine for this `out`
                                ; and one more). DX is dead here: the height
                                ; is banked in [gfx_blit_h], and both paths
                                ; below write DX before they read it
%ifdef GFX_PLANE
    ; --- ...and MAY A ROW GO PLANAR INSTEAD? (SPEC.md 5.4.1.3) -------------
    ; The run writer is priced per RUN and the row decoder per PIXEL, so the
    ; two are asked per row and this is what the asking needs: a threshold,
    ; and a promise that the block is on screen in x. The decoder does not
    ; clip - it owns whole byte columns - where a run clips itself in
    ; vga_blit_span, so a block hanging off either edge keeps the run path
    ; entire rather than growing a second clipper.
    or ax, ax
    js .pdone                   ; (AX is the TRANSLATED x by here). The flag is
                                ; already 0 from the entry above, so every
                                ; refusal here is a fallthrough
    mov dx, ax
    add dx, cx
    cmp dx, [vid_cw]
    ja .pdone
    cmp cx, 16
    jb .pdone                   ; under 16 is unmeasured: the run writer.
                                ; Under 64 the threshold is 0 or 1, so there
                                ; is no probe, and the budget asks DENSITY
                                ; (SPEC.md 5.4.1.6)
    push cx
    mov dx, cx
    mov cl, 5
    shr dx, cl                  ; W/32: the runs a row may spend before the
    pop cx                      ; rest of it goes to the decoder, and the
    mov [gfx_blit_thr], dx      ; length the FIRST run must reach to stay
    mov byte [gfx_blit_pok], 1
    cmp byte [vga_p4built], 0
    jne .pdone
    call vga_p4build            ; once a boot, like sw_pairbuild
.pdone:
%endif
%endif                          ; ...end of gfx_blit4's VGA arm
.slow:
.row:
    mov si, [gfx_blit_sv]       ; ES:SI = this row's first byte
    cmp byte [gfx_blit_fst], 0
    je .rowd
    cmp bx, [vid_ch]            ; UNSIGNED, so a negative y is caught too: the
    jae .jnextrow               ; row is off screen and nothing below it clips
    push ax                     ; any more
    mov ax, bx
    call gfx_rowbase            ; once a ROW, where gfx_fill did it once a RUN.
                                ; BEFORE the `xor dx, dx` below and not after:
                                ; gfx_rowbase ends in a `mul`, so it WRITES DX -
                                ; zero for every geometry this kernel has, which
                                ; is exactly the kind of luck a row cursor
                                ; should not be resting on
    mov [gfx_blit_ro], ax
    pop ax
    cmp byte [gfx_blit_fst], 1  ; the pair table below is sw_blit_row's ALONE,
    jne .rowd                   ; so the planar paths skip it (kernel hot-paths
                                ; pass 1: ~100 clocks a row, the same bytes)
    mov dx, bx                  ; ...and this row's pair table: the two pixels
    add dx, [gfx_blit_x]        ; of a pair are always opposite parities, so
    shr dx, 1                   ; (x + y) & 1 picks the table and the dither
    mov dx, gfx_pairtab0        ; then costs the loop nothing (SPEC.md 39.4).
    jnc .par                    ; CF is the parity: `mov` writes no flag, and
    mov dx, gfx_pairtab1        ; AX is the caller's x again already
.par:
    mov [gfx_blit_tb], dx
    call sw_blit_row            ; THE WHOLE ROW, no run scan at all
.jnextrow:
    jmp .nextrow                ; (near: the scan below is longer than 127)
.rowd:
    xor dx, dx                  ; DX = the pixel the next run starts at
%ifdef GFX_PLANE
    mov [gfx_blit_rn], dx       ; ...and no run of this row is priced yet
%endif
.run:
    ; --- the run's colour, and the byte a matching PAIR would hold ---------
    mov di, dx
    shr di, 1
    add di, si
    mov al, [es:di]
    mov cl, 4                   ; (ABOVE the branch, so the pair shift below
    test dl, 1                  ; finds it too - one `mov cl, 4` on both
    jnz .lo                     ; paths where the even one paid two)
    shr al, cl                  ; an even pixel is the HIGH nibble
.lo:
    and al, 0Fh
    mov [gfx_blit_c], al
    mov ah, al
    shl ah, cl
    or ah, al
    mov [gfx_blit_pb], ah

    ; --- walk it two pixels at a time -------------------------------------
    mov cx, dx
    test cl, 1
    jz .aligned
    inc cx                      ; an odd start: the pair scan begins at the
.aligned:                       ; next pixel, and this one is already in
    mov [gfx_blit_e], cx
    mov ax, [gfx_blit_w]
    sub ax, cx
    jbe .tail                   ; nothing left to scan in pairs
    shr ax, 1                   ; whole pairs remaining in the row
    jz .tail
    mov di, cx
    shr di, 1
    add di, si                  ; ES:DI = the first pair byte
    mov [gfx_blit_s0], di       ; SI belongs to the row, so the scan's origin
    mov cx, ax                  ; is parked in memory
    mov al, [gfx_blit_pb]
    cld
    repe scasb
    mov ax, di                  ; `mov` leaves scasb's ZF alone, and the
    je .have                    ; branch has to read it before anything else
    dec ax                      ; does. A MISMATCH sits at DI-1, so it is not
.have:                          ; part of the run; every byte matched is DI.
    sub ax, [gfx_blit_s0]       ; One `sub` for both (size pass 9: -6 bytes,
                                ; and each path one jump cheaper)
    add ax, ax                  ; bytes matched -> pixels
    add [gfx_blit_e], ax
.tail:
    mov cx, [gfx_blit_e]        ; the odd final nibble, by hand
    cmp cx, [gfx_blit_w]
    jae .emit
    mov di, cx
    shr di, 1
    add di, si
    mov al, [es:di]
    test cl, 1
    jnz .tlo
    mov cl, 4
    shr al, cl
.tlo:
    and al, 0Fh
    cmp al, [gfx_blit_c]
    jne .emit
    inc word [gfx_blit_e]       ; it matches too
.emit:
%ifdef GFX_PLANE
    ; --- IS THIS ROW STILL WORTH A RUN? (SPEC.md 5.4.1.3) ------------------
    ; Two questions and ONE threshold, read twice. The first run's LENGTH is
    ; the probe: a row that opens with a long run is flat and the span writer
    ; is ~16x cheaper on it, and a row that opens on a single pixel is a
    ; dither and every run after it will be one too. Then the run COUNT is a
    ; budget, because a row can be both - flat down its left half and noisy
    ; across the rest - and the scan has already said so without one extra
    ; compare.
    ;
    ; The length is computed for the FIRST run only. On every run after it the
    ; count answers, and this is the hottest loop in the primitive: what a
    ; flat row pays for the hybrid is these five instructions, and it is 5%
    ; (Set 107).
    cmp byte [gfx_blit_pok], 0
    je .emitrun
    mov di, [gfx_blit_rn]
    or di, di
    jnz .ebudget
    mov ax, [gfx_blit_e]
    sub ax, dx                  ; the first run's length, against the same
    cmp ax, [gfx_blit_thr]      ; threshold the count is measured by
    jb .eplanar                 ; it opens on detail: the row is the decoder's
.emitrun:
    inc word [gfx_blit_rn]
%endif
    mov di, [gfx_blit_x]
    add di, dx                  ; DI = the run's first x, on screen
    mov ah, [gfx_blit_c]
    mov dx, [gfx_blit_e]        ; DX = one past its last pixel, row-relative
%ifdef GFX_VGA
    cmp byte [gfx_blit_fst], 2  ; (which is where the next run starts) 2 = the
    je .emitv                   ; planar span writer; 0 = gfx_fill as it always
%endif                          ; was. 1 never gets here - the decoder above
    call gfx_blit_run           ; draws the whole row and skips the scan.
%ifdef GFX_VGA                  ; Without a VGA, 2 is unreachable and the fork
    jmp short .emitd            ; is not a branch, it is the only arm
.emitv:
    call vga_blit_span
%endif
.emitd:
    cmp dx, [gfx_blit_w]
    jb .run
%ifdef GFX_PLANE
    jmp short .nextrow
    nop                         ; PARITY: never executed. The density test's
                                ; third-run guard below is 5 bytes, and this
                                ; keeps all of .text after it at an even shift
                                ; (PERFORMANCE.md Part 7)

    ; --- ...and the handover, out of line because a flat row never takes it
    ; The point is rounded DOWN to an even pixel: the decoder takes source
    ; PAIRS, and the pixel that redraws is redrawn in the colour it holds.
.ebudget:
    cmp di, [gfx_blit_thr]
    jb .emitrun                 ; the row has spent its runs: the rest of it
    cmp word [gfx_blit_w], 64   ; is the decoder's, from this one - WIDE. A
    jae .eplanar                ; NARROW row asks how DENSE its runs were
    cmp di, 3                   ; (SPEC.md 5.4.1.6), and only from its FOURTH
    jb .emitrun                 ; run, so two short ones opening a flat row
    shl di, 1                   ; (an outline and a highlight) stay runs. DX,
    shl di, 1                   ; the pixels spent, under 4 x DI - 3, DI the
    sub di, 3                   ; runs before this one, hands the rest over -
    cmp dx, di                  ; so a dither goes at its fourth
    jae .emitrun
.eplanar:
    mov ax, dx
    and al, 0xFE
    mov di, ax
    shr di, 1
    add di, si                  ; ES:DI = that pixel's source byte
    mov cx, [gfx_blit_w]
    sub cx, ax
    add ax, [gfx_blit_x]        ; AX = its x, CX = the pixels left in the row
    push si
    mov si, di
    call vga_blit_prow
    pop si
%endif
.nextrow:
    add [gfx_blit_sv], bp       ; next source row (one read-modify-write,
                                ; where a load, an add and a store were: AX is
                                ; not live here - .row banks it before using
                                ; it and every run path has spent it)
    inc bx                      ; next destination row
    dec word [gfx_blit_h]
    jnz .row
.out:
%ifdef GFX_VGA
    cmp byte [gfx_blit_fst], 2  ; the planar writer left Enable Set/Reset on
    jne .done                   ; for the whole call (SPEC.md 5.4.1)
    call vga_gc_reset
%endif
.done:
%ifdef KERN_BIG
    cmp byte [gfx_blit_hk], 0   ; ...and the nest comes down only if this call
    je .nohk                    ; put it up: the two guards above can reach
    GFXDLEAVE                   ; .out without ever having taken the hook
.nohk:
%endif
.pops:
    jmp kret_bp
                                ; (The CUT and the named half were HERE, at the
                                ; foot, with a PARITY nop of kernel size pass
                                ; 13's after them: they sit behind the walk's
                                ; exit at the top now, kernel size pass 21. The
                                ; nop went with them - the move is an even -14,
                                ; so everything after this routine keeps its
                                ; parity without it)
%ifdef COLD_SLIDE
; ===== THE VGA RUNG, from here to gfx_blit_run (docs/plans/MOVABLE-COLD-PLAN.md
; 2): the span writer, the planar decoder and gfx_blitp's body are code only a
; VGA or an EGA runs, so on kern_big they live in `.vga` - inside KERNEL_SEG's
; window, so every call here is the near call it always was - and a machine
; with neither card slides `.cold` over them at boot. Every way in from
; outside the rung is in tests/vgarefs.txt with the test that guards it.
section .vga
%endif
%ifdef GFX_VGA

; -----------------------------------------------------------------------------
; vga_blit_span - gfx_blit_run's direct twin on VGA (SPEC.md 5.4.1)
; in:  DI = the run's first x, DX = one past its last pixel (row-relative),
;      AH = its colour, [gfx_blit_x] = the block's left edge, [gfx_blit_ro] =
;      the row's base byte, GC1 already armed by gfx_blit4, ES = the CALLER's
;      source segment, DF clear
; out: nothing; BX, DX, SI, BP and ES preserved - AX, CX and DI are NOT
;      (kernel hot-paths pass 1): its one caller, gfx_blit4's run loop,
;      reloads all three at .run before it reads them, so banking them cost
;      three push/pop pairs, ~80 clocks, on EVERY coalesced run
;
; sw_blit_span's planar half, and the same argument: gfx_hline is a gfx_fill and
; a gfx_fill is SPEC.md 5.7's per-call floor before a byte is written, per RUN.
;
; What a run costs here instead is TWO to FOUR `out`s and as many writes. The
; four planes take their data from Set/Reset rather than from the CPU byte, so
; a run is one colour write (GC0) and then the same masked-byte shape the 1bpp
; writer has - which is why the interior can be a `rep stosb` of a byte whose
; VALUE is irrelevant, exactly as gfx_fill's own interior is.
;
; Enable Set/Reset (GC1) is NOT written here: it does not change between runs,
; and hoisting it is the difference between two `out`s a run and three.
; -----------------------------------------------------------------------------
vga_blit_span:
    push bx
    push dx
    push si
    push es
    mov al, ah                  ; the documented contract: gfx_blit4 leaves
    mov [gfx_color], al         ; [gfx_color] holding the last colour drawn
    mov ax, di                  ; AX = x1
    mov cx, [gfx_blit_x]
    add cx, dx
    dec cx                      ; CX = x2, the last pixel drawn
    or ax, ax                   ; x1 < 0 -> 0
    jns .x1ok
    xor ax, ax
.x1ok:
    cmp cx, [vid_cw]            ; x2 past the last column -> the last column
    jl .x2ok
    mov cx, [vid_cwm1]
.x2ok:
    cmp cx, ax
    jl .out                     ; entirely off the screen (or an empty run)
    mov si, ax                  ; BH = left edge mask, BL = right, by table
    and si, 7
    mov bh, [si + gfx_lmtab]
    mov si, cx
    and si, 7
    mov bl, [si + gfx_rmtab]
    shr cx, 1                   ; CX = right byte column
    shr cx, 1
    shr cx, 1
    shr ax, 1                   ; AX = left byte column
    shr ax, 1
    shr ax, 1
    mov di, [gfx_blit_ro]
    add di, ax                  ; DI = the run's first byte
    sub cx, ax
    mov si, cx                  ; SI = byte span; 0 = inside one byte
    mov dx, VGA_GC
    mov ah, [gfx_color]
    xor al, al                  ; GC0: Set/Reset = this run's colour
    out dx, ax
    VSEG ax, VGA_SEG
    mov es, ax                  ; ...and only NOW is ES not the source
    or si, si
    jnz .multi
    mov ah, bh                  ; one byte: the two edges are one mask
    and ah, bl
    mov al, 8
    out dx, ax
    xchg [es:di], al            ; the read loads the latches; the write is what
                                ; the ALU and the bit mask act on
    jmp short .out
.multi:
    mov ah, bh                  ; --- the left edge byte
    mov al, 8
    out dx, ax
    xchg [es:di], al            ; latch load and masked write in ONE instruction
    inc di
    dec si
    jz .right
    mov ax, 0xFF08              ; --- whole bytes: latches irrelevant, and the
    out dx, ax                  ; CPU byte with them - Set/Reset supplies all
    mov cx, si                  ; four planes, so AL's value does not matter
    rep stosb
.right:
    mov ah, bl                  ; --- and the right edge byte
    mov al, 8
    out dx, ax
    xchg [es:di], al            ; latch load and masked write in ONE instruction
.out:
    pop es
    pop si
    pop dx
    pop bx
    ret
%endif                          ; ...end of the VGA span writer

%ifdef GFX_PLANE
; -----------------------------------------------------------------------------
; THE PLANAR ROW DECODER (SPEC.md 5.4.1.3) - packed 4bpp into four VGA planes
;
; vga_blit_span above is the run path and it is the RIGHT one for flat art: a
; run of any length is two `out`s and a masked write, so a row that is one
; colour costs one of them. What it cannot do is detail. A run is ~1,800
; cycles on a 4.77MHz 8088 whatever it covers (PERFORMANCE.md Set 107), so a
; row of 466 alternating pixels is 466 of them - and os8088.gif, whose
; background is SPEC.md 63's 50% dither, is exactly that picture: 18,978 runs
; over 51,260 pixels, 34.1M cycles, SEVEN SECONDS for one canvas.
;
; This is the other half, and it is what SPEC.md 5.4's banner has called "a
; worthwhile future optimisation" since the primitive was written. It costs
; the SAME whatever is in the row - one write per plane per eight pixels -
; because it never asks what colour anything is. The 1bpp adapters have had
; their version of this since 5.4.1 (sw_blit_row, softgfx.inc); VGA was the
; odd one out, and only because four planes are four times the transpose.
;
; **THE TRANSPOSE IS THE WHOLE COST AND A TABLE IS WHAT MAKES IT AFFORDABLE.**
; A source byte is two pixels, so it contributes exactly two bits to each of
; the four planes - and which two depends on nothing but the byte. vga_p4tab
; answers all four at once: entry b holds, in nibble k, plane k's pair of
; bits. Two entries shifted together fill four pixels of each nibble, two
; more fill the other four, and the eight bits of one plane's byte are then
; one nibble of each half - which `rol reg, 4` and two masks assemble. Twenty
; instructions per eight pixels, no branch, no colour compare, ~65 cycles a
; pixel against the run path's ~1,800 a RUN.
;
; **WHY THERE IS A HYBRID HERE AND NOT ON 1bpp**, which is the question
; softgfx.inc's banner answers the other way. The crossover is where a row's
; runs cost what its pixels do: on 1bpp that is 1.84 runs a row (Set 43) and
; nothing anyone waits on is below it, so that decoder took the row outright.
; Here the transpose is four planes deep and the run is a direct write rather
; than a gfx_hline, and the two moves land it at ~16 runs a row - which is
; above Paint's BLANK canvas at one run a row, above ArtfulType's line of
; text, above Solitaire's card backs. Taking the row outright would cost a
; blank 448x280 canvas 1.66 s where it costs 111 ms. So the row is priced
; rather than assumed, and gfx_blit4's scanner does the pricing for free: the
; first run's LENGTH is the probe, and a row that starts flat and turns noisy
; is caught by a run BUDGET that hands the rest of the row over here.
;
; **THE SOURCE POINTER IS BIASED BACKWARDS, ON PURPOSE.** The destination
; byte grid is fixed by x and the source pair grid by the pixels, and the two
; align only when x is even. Rather than a second inner loop for the other
; case, the decode starts `p >> 1` bytes EARLIER than the first pixel and the
; leading junk is masked off by the same left-edge mask the block needed
; anyway - so one loop serves every phase. The bytes it reads before the row
; are inside the caller's segment and their pixels never reach the screen.
; When x is ODD that leaves the whole row one bit to the left, and a `rcr`
; chain over the four plane rows puts it back: 9 bytes of code for what a
; straddling-pair variant would have cost 195, and ~39% of a row - which is
; the one number here worth improving and 5.4.1.1 says how.
;
; THREE SEGMENTS, exactly as sw_blit_row has: the source is the CALLER's (ES
; on entry and left there through the decode), the table is .lowbss and read
; ss:, the four plane rows are .vgabuf and DS becomes VGABUF_SEG for them
; (SPEC.md 39.22) - so every .lowbss word in between needs ss: - and the
; framebuffer is ES for the write pass alone. Nothing may read a
; [gfx_blit_*] word after DS moves.
; -----------------------------------------------------------------------------
VGA_PB      equ 84              ; bytes per plane row: 640/8 = 80, and four
                                ; spare so a block ending on a byte boundary
                                ; can still decode the group after it

; -----------------------------------------------------------------------------
; vga_p4build - fill vga_p4tab from nothing but arithmetic (SPEC.md 5.4.1.3)
; out: vga_p4tab built, [vga_p4built] = 1; every register preserved
;
; Once a boot, ~30,000 clocks, behind a flag in .text for gfx_pairbuilt's
; reason. Entry b, nibble k = (bit k of b's HIGH nibble) << 1 | (bit k of its
; low one): the high nibble is the LEFT pixel and takes the more significant
; of the pair, which is what makes `(T[b0] << 2) | T[b1]` come out in reading
; order.
; -----------------------------------------------------------------------------
vga_p4build:
    push ax
    push bx
    push cx
    push dx
    push si
    mov cl, 4                   ; (constant for the whole table)
    xor bx, bx
.byte:
    mov al, bl                  ; AL = b: the LEFT pixel in the top nibble
    mov ah, bl
    shl ah, cl                  ; AH = b << 4: the RIGHT pixel there
    mov dx, 1                   ; a SENTINEL bit, not data: four nibbles
.pl:                            ; shift it to bit 16, so the fourth pass's
    shl dx, 1                   ; last `rcl` is the first to carry it out -
    shl dx, 1                   ; the loop's whole count (CF = 0 before it:
    shl al, 1                   ; the bits it shifts out of bit 15 are the
    rcl dx, 1                   ; zeros above the sentinel). Each pass is
    shl ah, 1                   ; dx = dx << 4 | left << 1 | right, plane 3
    rcl dx, 1                   ; first, so the shifts carry it up. Kernel
    jnc .pl                     ; size pass 21: -10 against the test-and-or
                                ; body, the same table (a model of all 256)
    mov si, bx
    shl si, 1
    mov [ss:si + vga_p4tab], dx ; .lowbss: a UNION with the pair tables
                                ; (SPEC.md 39.22.1), reached through SS
    inc bl                      ; 256 entries: BL wraps to 0 after 255,
    jnz .byte                   ; and BH stays the 0 the head set
    mov word [gfx_pairbuilt], 0x0100 ; vga_p4built = 1, and gfx_pairbuilt =
                                ; 0: its tables are what this just overwrote
                                ; (the pair is adjacent, the %error above)
    jmp kret_si                 ; the shared ladder (SPEC.md 15.1.2): built
                                ; once a mode, so the jump costs nothing

; -----------------------------------------------------------------------------
; vga_blit_prow - the rest of ONE ROW, transposed into the four planes
; in:  ES:SI = the source byte holding the first pixel - an EVEN pixel index
;              inside the row, so it is that byte's HIGH nibble
;      AX    = that pixel's destination x, on screen (gfx_blit4 has proved the
;              whole block is, which is why this does not clip in x)
;      CX    = pixels to draw (> 0), BX = ignored
;      [gfx_blit_ro] = the row's first framebuffer byte
; out: nothing; every register preserved, DS and ES included. Leaves Enable
;      Set/Reset and the Map Mask as gfx_blit4 armed them, so a following run
;      needs no re-arming.
; -----------------------------------------------------------------------------
vga_blit_prow:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es

    mov bx, ax                  ; --- the two edge masks and the byte span
    add bx, cx
    dec bx                      ; BX = the last pixel's x
    mov di, bx                  ; ...and CX is spent from here, so it can
    mov cl, 3                   ; carry the shift count for both columns
    shr di, cl                  ; DI = its byte column
    and bx, 7
    mov bl, [bx + gfx_rmtab]
    mov [ss:vga_pr_rm], bl
    mov bx, ax
    and bx, 7
    mov bp, bx                  ; BP = p, the destination phase
    mov bl, [bx + gfx_lmtab]
    mov [ss:vga_pr_lm], bl

    mov dx, ax
    shr dx, cl                  ; DX = the first byte's column
    sub di, dx
    inc di
    mov [ss:vga_pr_n], di       ; DI = bytes across
    add dx, [gfx_blit_ro]
    mov [ss:vga_pr_o], dx       ; ...starting here in the framebuffer

    mov bx, bp
    shr bx, 1
    sub si, bx                  ; the decode starts p >> 1 bytes EARLY
    and bp, 1
    mov [ss:vga_pr_sh], bp      ; an odd x is one bit left until the rcr pass

    call vga_gc_reset           ; the CPU byte supplies the plane here, so
                                ; Set/Reset comes OFF for the whole of this
                                ; row - and back on at the end, because the
                                ; next row may be a run's again

%ifdef KERN_MEGA
    mov ax, [mega_vbsel]        ; ovlchk: DS = VGABUF_SEG
                                ; ...a selector over it once the switch has
                                ; moved it past the identity map (mega_vbaimf)
.segld:
%elifdef COLD_SLIDE              ; (annotated once, on the arm above)
    mov ax, [rom_vgabw]
                                ; ...out of a `.text` WORD: this body is in the
                                ; VGA rung, and mem_floor_ax reads that word on
                                ; machines that dropped the rung (kernel.asm's
                                ; rom_vgabw, MOVABLE-COLD-PLAN 2)
.segld:                         ; (AX = the segment here: tests/rombig.py
%else                           ; breaks on it)
    mov ax, VGABUF_SEG          ; (the bank is annotated once, on the arm above:
vga_pr_bufw equ $ - 2           ; os88ovlchk reads source, not %ifdef)
%endif
    mov ds, ax                  ; DS = the four plane rows (the table is .lowbss, via ss:); ES is
                                ; still the caller's source. THE BARE
                                ; REFERENCE IS THE .vgabuf ONE FROM HERE TO
                                ; THE `pop ds` BELOW, and every `.lowbss` word
                                ; in between needs `ss:` - which is the whole
                                ; hazard of SPEC.md 39.22 and cost three
                                ; overrides that used to be free
    mov bp, di                  ; BP = groups to decode
    mov di, vga_pbuf
    mov cl, 4                   ; the split's rotate count, for the whole loop
.g:
    mov bl, [es:si]             ; --- four source bytes, eight pixels, four
    xor bh, bh                  ;     plane bytes, and not one compare
    shl bx, 1
    mov ax, [ss:bx + vga_p4tab]
    mov bl, [es:si+1]
    xor bh, bh
    shl bx, 1
    shl ax, 1
    shl ax, 1
    or ax, [ss:bx + vga_p4tab]     ; AX = pixels 0..3, a nibble to the plane
    mov bl, [es:si+2]
    xor bh, bh
    shl bx, 1
    mov dx, [ss:bx + vga_p4tab]
    mov bl, [es:si+3]
    xor bh, bh
    shl bx, 1
    shl dx, 1
    shl dx, 1
    or dx, [ss:bx + vga_p4tab]     ; DX = pixels 4..7
    add si, 4

    mov ch, al                  ; --- plane 0 is A's nibble 0 over B's, and
    rol al, cl                  ;     plane 1 the same one nibble up
    and al, 0xF0
    mov bl, dl
    and bl, 0x0F
    or al, bl                   ; AL = plane 0
    rol dl, cl
    and dl, 0x0F
    and ch, 0xF0
    or dl, ch                   ; DL = plane 1
    mov ch, ah
    rol ah, cl
    and ah, 0xF0
    mov bl, dh
    and bl, 0x0F
    or ah, bl                   ; AH = plane 2
    rol dh, cl
    and dh, 0x0F
    and ch, 0xF0
    or dh, ch                   ; DH = plane 3

    mov [di], al
    mov [di + VGA_PB], dl
    mov [di + VGA_PB*2], ah
    mov [di + VGA_PB*3], dh
    inc di
    dec bp
    jnz .g

    cmp word [ss:vga_pr_sh], 0  ; --- an odd x, put back one bit right. `inc`
    je .noshift                 ;     and `loop` both leave CF alone, so the
    mov si, vga_pbuf            ;     chain runs the length of a plane row
    mov bp, 4
.shp:
    mov cx, [ss:vga_pr_n]
    mov di, si
    clc
.shb:
    rcr byte [di], 1            ; in memory: 2 bytes and ~20 clocks where the
    inc di                      ; load, the rcr and the store were 6 and ~29,
    loop .shb                   ; and the carry chains through it the same
    add si, VGA_PB
    dec bp
    jnz .shp
.noshift:

    mov word [ss:vga_pr_ps], VGA_PB
    mov bp, vga_pbuf
    call vga_prow_emit          ; --- and out, four Map Masks and four rows

    mov dx, VGA_SEQ             ; --- and hand the card back as it was found
    mov ax, 0x0F02              ; (Map Mask all four)...
    out dx, ax
    mov dl, VGA_GC & 0xFF       ; ...and Enable Set/Reset back on, for the run
    mov ax, 0x0F01              ; path's next row: the SEQ and GC ports share
    out dx, ax                  ; their high byte, and AX and DX are dead
    pop es
    pop ds                      ; ovlchk: DS restored
    jmp kret_bp
%endif
section .text

; -----------------------------------------------------------------------------
; gfx_blitp - a block that is ALREADY FRAMEBUFFER BYTES, copied to the screen
;             (SPEC.md 5.4.3)
;
; in:       ES:SI = plane 0's first row of the block. The other three planes
;                   follow at DI-byte intervals from it
;           DI    = that plane step (plane 0 to plane 1, and so on)
;           BP    = the row stride WITHIN a plane
;           AX    = destination x - A MULTIPLE OF 8 - BX = destination y
;           CX    = width in pixels (> 0), DX = height in rows (> 0)
; out:      CF = 0 drawn; CF = 1 refused and nothing was drawn. Every register
;           preserved, DS and ES included.
;
; THE OTHER END OF SPEC.md 5.4. gfx_blit4 takes PIXELS and works out what the
; card wants; this takes what the card wants and does nothing but put it
; there. It is gfx_blit1 (5.4.2) with four planes instead of one, and it is
; gfx_restore (5.8) without the rect having had to come off this screen
; first - which is the whole of what it adds, because a canvas is not a
; save-under and nothing ever saved it.
;
; **WHAT IT COSTS IS THE BYTES AND NOTHING ELSE**: one `rep movsb` per plane
; per row, plus a masked byte where the block's right edge lands mid-byte.
; That is the same traffic gfx_scroll and gfx_restore move for the same area,
; and it is the floor a 16-colour blit has on this card - four planes of one
; bit each is what 4bpp IS here.
;
; What it does NOT do is a caller's arithmetic. It refuses, rather than
; approximating, in five cases:
;
;   - a 1bpp adapter (39.5). Four planes is not a thing a Hercules has, and a
;     block built for one means nothing there. A caller that wants both keeps
;     its pixels in 4bpp and calls gfx_blit4, which is what the 1bpp decoder
;     (5.4.1.1) is for and is already flat in run density.
;   - an x off the byte grid. The whole point is that no bit moves; an
;     unaligned x means every byte of every row shifts, which is a pass over
;     the data and is exactly the cost this exists to remove. 5.4.3 is where
;     a caller is told to align instead - and for a WINDOW that is free,
;     because 11.94 already puts the content origin on a multiple of 8.
;   - a block off either side of the screen in x, for 5.4.1's reason: a left
;     clip is a shift.
;   - an armed clip region (11.3), which each byte would have to test itself
;     against - and only gfx_fill does that.
;   - a block straddling two displays (39.14.7). One display it can take,
;     through the same whole-shape hook gfx_blit4 uses.
;
; A refusal is not an error and a caller must READ it: it means "draw this
; the way you did before", and the way you did before still works.
;
; Rows off the screen in y are SKIPPED rather than refused - that costs one
; compare a row and no caller has to clamp.
; -----------------------------------------------------------------------------
%ifndef GFX_PLANE
gfx_blitp   equ gfx_blitd.no    ; no planar decoder, no body: the shared
%else                           ; refusal (see the arm below)
gfx_blitp:
%endif
%ifdef COLD_SLIDE
%ifdef GFX_PLANE
    test byte [vid_avail], VID_A_VGA | VID_A_EGA ; THE DOOR (MOVABLE-COLD-PLAN
    jnz .vga                    ; 2): the body is in the VGA rung, and a
    stc                         ; machine with neither card has dropped it -
    ret                         ; and would refuse below anyway, having no
.vga:                           ; display with four planes. A VGA machine pays
    jmp gfx_blitp_v             ; a test and a jump, ~6 us on a 4.77 MHz 8088
; ...and the far call the body makes into `.cold`, which the rung may not name:
; a word in `.vga` naming COLD_SEG is one the slide's list does not hold, and
; tools/os88cfx.py refuses the build over it (MOVABLE-COLD-PLAN 2)
gfx_bpwalk_t:
    call COLD_SEG:gfx_bpwalk
    ret
section .vga
gfx_blitp_v:
%endif
%endif
%ifndef GFX_PLANE
                                ; A SLOT THAT EXISTS IN ONE BUILD AND NOT
                                ; ANOTHER IS WORSE THAN A REFUSAL (the debug
                                ; registry's banner in kernel.asm says why), so
                                ; the cell is here in every kernel and kern_small
                                ; answers it the way a 1bpp adapter does: no,
                                ; draw it the way you did before. Its `stc /
                                ; ret` is gfx_blitd's, named by the equ above
                                ; (kernel size pass 21: -2 here)
%else
    call cur_unlazy             ; off the clip list (SPEC.md 11.3): 7.1.4
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es

    mov byte [gfx_bp_hk], 0     ; **BEFORE THE GUARDS, NOT AFTER THEM.** This
                                ; word is what the teardown reads to decide
                                ; whether to bring the display nest back down,
                                ; and every refusal below reaches that teardown
                                ; - so cleared here it said "no hook" and
                                ; cleared six lines further on it said whatever
                                ; the LAST call had said. One call that took
                                ; the hook, then one that refuses on its first
                                ; line, and GFXDLEAVE ran for a hook this call
                                ; never took: [gfx_dnest] goes to 255, every
                                ; primitive after it believes it is nested, and
                                ; gfx_blit4 then treats a VIRTUAL x as a
                                ; display-local one and clips the whole canvas
                                ; away. What that looked like was a Paint
                                ; window dragged from a VGA straight onto a
                                ; mono display - no straddle on the way - with
                                ; a canvas that never drew, while the same trip
                                ; VIA a straddle was fine, because the straddle
                                ; had already converted and gfx_blitp was not
                                ; called again. gfx_blit4's own [gfx_blit_fst]
                                ; carries this warning twenty lines up; this
                                ; routine was written from it and put the line
                                ; in the wrong place
    CLIPQ                        ; ...and NOT the depth: SPEC.md 5.4.3.4 moves
    je .clipok                  ; that below the display hook
    cmp byte [wm_dmg_cull], 0   ; SPEC.md 5.4.3.3: THE CULL IS NOT A CLIP
    jne .clipok                 ; REGION. A plane byte carries eight x's, so a
                                ; real region has to be refused - but 11.3.3's
                                ; cull is armed for one W_PAINT in a pass that
                                ; redraws everything above afterwards, so
                                ; ignoring it paints redundantly and not
                                ; wrongly. Refusing on it cost Paint its four
                                ; planes for the session, because 42.13.1
                                ; reads a refusal as a fact about the MACHINE
    test di, 0x4000             ; ...UNLESS THE CALLER ASKS FOR THE REGION
    jz .no                      ; WALKED (SPEC.md 5.4.3.6, DI bit 14): every
    or di, di                   ; fragment, exactly. A probe answers for the
    js .clipok                  ; rect as it would unclipped - which is also
    or di, 0x8000               ; how THE PROBE this asks first gets past
    call gfx_blitp              ; here: every refusal, for the whole rect,
    jc .walked                  ; region aside
%ifdef COLD_SLIDE
    call gfx_bpwalk_t           ; (the rung names no `.cold` segment: its shim)
%else
    call COLD_SEG:gfx_bpwalk
%endif
.walked:
    jmp .pops                   ; PAST the hook's teardown, not to .out: this
                                ; call took no hook, and the probe and the
                                ; pieces each leave [gfx_bp_hk] as THEY left
                                ; it - 1 on an extended desktop - so .out
                                ; would bring down a nest nobody put up, and
                                ; [gfx_dnest] goes to 255 (the warning at the
                                ; store above, one call deeper)
.probe:                         ; (THE EXITS ARE UP HERE, below the one
    pop ax                      ; unconditional jump in reach of the guards:
    clc                         ; a guard's `jcc` is then two bytes and a
    jmp short .exit             ; not-taken 4 clocks, where down at .out it
.nopop:                         ; was `j<not> +3 / jmp near`, five bytes and
    pop ax                      ; 16 clocks on the path every block takes.)
.no:                            ; .probe pops the x, which .nopop pops for
    stc                         ; the same reason: the guard is INSIDE the
.exit:                          ; geometry's own push and one is outstanding
    jmp .out
.clipok:
    test al, 7
    jz .xal                     ; x off the byte grid - refused, but for a
    cmp word [gfx_bpfn], gfx_blit1_x    ; PIECE of a region walk (5.4.3.6),
    je .no                      ; whose left edge is a mask
.xal:
    and di, 0xBFFF              ; (bit 14 asked for a walk: not a step)
    or cx, cx                   ; an empty OR NEGATIVE block is refused: a
    jle .no                     ; negative width passes the x + w - 1 clip and
    or dx, dx                   ; one `rep movsb` per plane then crossed the
    jle .no                     ; whole framebuffer (PaccMan, SPEC.md 91).
    or ax, ax
    js .no
%ifdef KERN_BIG
    cmp byte [vid_ndisp], 1
    jbe .hkdone                 ; one display: every machine that was already
    cmp byte [gfx_dnest], 0     ; right
    jne .no                     ; nested: an outer hook owns the translation
    call vid_span_wh            ; SPEC.md 39.14.7.1, gfx_blit4's own gate
    jc .no                      ; STRADDLING: a plane byte carries no x, so
                                ; there is nothing here to split
    mov byte [gfx_bp_hk], 1
    call gfx_disp_enter         ; (the `jbe` above is gfx_denter's question)
.hkdone:
%endif
    ; --- ...AND ONLY NOW, HOW DEEP IS IT? (SPEC.md 5.4.3.4) ------------------
    ; BELOW the hook and not above it, which is 39.14.8's rule applied to a
    ; REFUSAL rather than to a write: [vid_mono] describes the display LAST
    ; DRAWN ON (39.14.3), and the rect handed in is virtual, so asked up there
    ; this routine answers a question about whichever card the previous
    ; primitive happened to touch. gfx_blit4 has always tested it here - below
    ; its own hook, at .dsp1 - and the two are the same routine's two ends.
    ;
    ; Both directions are wrong and neither is what a caller would guess: a
    ; VGA block entered while the mono card is current is REFUSED and Paint
    ; converts a canvas that could have kept its planes (42.13.1 prices that
    ; at 1.2 s each way), and a MONO block entered while the VGA is current
    ; PASSES - so 5.4.3.2's probe answers "yes, planes" for a 1bpp card and
    ; the caller converts to four planes it can never draw.
    ;
    ; IT IS LATENT AND IS RECORDED AS LATENT, which is the whole of what is
    ; claimed here. Measured on a VGA+MDA XT with the desktop extended, both
    ; primaries, Paint dragged wholly onto the second display: [vid_cur] was
    ; ALREADY the block's own display at entry both times - 1 with
    ; [vid_mono]=0 on the VGA and 1 with [vid_mono]=1 on the MDA - because a
    ; window's frame is drawn on its own display earlier in the same lock
    ; hold, and gfx_unlock is what bounds that to one hold. So the guard read
    ; the right card by ACCIDENT OF DRAW ORDER, and the menu save-under in
    ; 39.14.8 was safe by exactly that kind of accident until it was not.
    ; This is the same fix: safe by mechanism, and it costs code motion.
    ;
    ; OUTSIDE the %endif rather than inside it: GFX_PLANE implies KERN_BIG
    ; today, so both spellings assemble, and this one stays right if that ever
    ; stops being true.
%ifdef VID_EXT
    cmp byte [vid_planes], 4    ; FOUR PLANES OR MORE: a 1bpp display is 1 and
    jb .no                      ; refuses (SPEC.md 120.3.1) - four planes mean
                                ; nothing to it - and a packed one its depth, 8
                                ; or 16, which VESA.DRV draws by translating the
                                ; planes to pixels (VX_BLITP, SPEC.md 120.11.2,
                                ; at the hook below the probe). It was `jne`:
                                ; both refused, and Paint kept its gfx_blit4
                                ; fallback for the answer. vid_depth_set writes
                                ; the bytes together, so this is "not 1bpp" in
                                ; one compare (kernel size pass 14)
%else
    cmp byte [vid_mono], 0
    jne .no
%endif
    ; --- the geometry, once for the whole block. (The first version of this
    ; shifted with `mov cl, 3` and then popped x into CX - a count destroyed by
    ; the value it was going to shift, which made the block one byte too wide
    ; and every row of it read one byte into the next. The count is loaded
    ; here only once x has left CX for BP.)
    push ax                     ; x
    add ax, cx
    dec ax                      ; AX = the last pixel's x
    cmp ax, [vid_cw]
    jae .nopop                  ; ...off the right edge (and a wrap with it)
    or di, di                   ; **THE PROBE** (SPEC.md 5.4.3.2): bit 15 IS the
    js .probe                   ; sign bit, so the test is two bytes. Every guard
                                ; has now run and nothing has been written, so
                                ; this is the answer without the drawing. DI is
                                ; a row's worth of bytes, so bit 15 in it is a
                                ; plane step no caller can have; ES:SI and BP
                                ; are not read at all on this path, which is
                                ; the point - the caller asking has no planes
                                ; yet. It is one question Paint cannot answer
                                ; for itself: OSAPI_WM_DISPLAY names a display
                                ; and says nothing about a straddle, and
                                ; 39.16.4.2 resolves one by usable BAND rather
                                ; than by colour, so a window across a 640-wide
                                ; VGA and a 720-wide Hercules reads as the VGA
%ifdef VID_EXT
    cmp byte [vid_planes], 4    ; A PACKED DISPLAY (SPEC.md 120.11.2): every
    jbe .vgap                   ; guard and the probe have been answered, and
    pop ax                      ; nothing has touched a port - the driver
    VXCALL VX_BLITP             ; draws the planes as pixels, AX = x again,
    jmp .out                    ; CF its answer, through the common teardown
.vgap:
%endif
    mov [ss:vga_pr_ps], di      ; the plane step and the row stride, banked
    mov [ss:vga_pr_rs], bp      ; - and DI and BP are free from here
    pop bp                      ; BP = x
    push bx
    mov di, ax                  ; DI = the last pixel's x
    mov bx, ax
    and bx, 7
    mov ah, [bx + gfx_rmtab]    ; AH = the right edge's mask...
    mov bx, bp
    and bx, 7
    mov al, [bx + gfx_lmtab]    ; ...AL the left's: none where x is aligned,
                                ; which is every x but a walk's piece's
                                ; (5.4.3.6)
    mov [ss:vga_pr_lm], ax      ; both in one store (vga_pr_rm is the next
    pop bx                      ; byte, by assertion at the .lowbss)
    mov cl, 3
    shr di, cl                  ; DI = the last byte column
    shr bp, cl
    mov cx, bp                  ; CX = the first byte column, for every row
    sub di, bp
    inc di
    mov [ss:vga_pr_n], di       ; bytes across
    mov bp, es
    mov [ss:vga_pr_sg], bp      ; the caller's segment, banked: DS has to be
                                ; the kernel's for gfx_rowbase and the planes'
                                ; for the copy, once a row each
    call vga_gc_reset           ; Set/Reset off, bit mask open: the CPU byte
                                ; IS the data here (and AX, both masks, kept)
    ; --- PLANE-MAJOR, when nothing about a row needs deciding (SPEC.md
    ; 5.4.3.5). The row loop below re-reads its geometry, calls gfx_rowbase
    ; and writes a Map Mask and a Bit Mask for EVERY PLANE OF EVERY ROW:
    ; ~2,600 cycles a row on a 4.77 MHz 8088 whatever its width, against
    ; gfx_blit1's ~125. A block with no right-edge mask and wholly on the
    ; screen in y has nothing left to decide per row - its rows are
    ; [vid_stride] apart, every planar surface being ONE bank ([vid_bmask] is
    ; a 1bpp adapter's, and those were refused above) - so each plane is ONE
    ; Map Mask and a `rep movsb` a row. Anything else takes the row loop.
    inc ax                      ; NEITHER EDGE MASKED: AX = FFFFh, the one
    jnz .row                    ; value this makes zero - a masked right edge
                                ; needs the latch read, a left one (5.4.3.6)
                                ; the same
    mov ax, [vid_ch]
    sub ax, bx                  ; the rows from y to the bottom - none, or a
    jbe .row                    ; borrow, when y is off it either way...
    cmp ax, dx
    jb .row                     ; ...and fewer than the block: .row skips them
    mov ax, bx
    mov bx, dx                  ; BX = the rows, again for every plane
    push cx                     ; gfx_rowbase's calc path writes CL and DX
    call gfx_rowbase            ; (SPEC.md 5.4.3.1), and DX is spent
    pop cx
    add ax, cx
    push ax                     ; the block's first framebuffer byte
    mov bp, [vid_stride]
    sub bp, [ss:vga_pr_n]       ; BP = a row's framebuffer advance past it
    VSEG ax, VGA_SEG
    mov es, ax
    mov ds, [ss:vga_pr_sg]      ; DS:SI the caller's planes, from here on
    cld
    mov ah, 1                   ; this plane's Map Mask bit
.fpl:
    pop di
    push di
    push si
    push ax
    mov dx, VGA_SEQ
    mov al, 2
    out dx, ax                  ; SEQ2: Map Mask = this plane alone
    mov dx, bx
%ifdef KHP_VGABLITP
    mov cx, [ss:vga_pr_n]       ; the width in a register for the advance and
    mov ax, [ss:vga_pr_rs]      ; the test (-1 byte, ~8 clocks a plane, the
    sub ax, cx                  ; size pass that turned the knob on for
                                ; kern_big); AX = a row's source advance
    cmp cx, 8                   ; WIDE rows go as words, chosen once a plane
    jae .wrow1                  ; (kernel hot-paths pass 1, SPEC.md 5.4.3.7),
                                ; entered past the first row's reload
%else
    mov ax, [ss:vga_pr_rs]
    sub ax, [ss:vga_pr_n]       ; AX = a row's source advance past it
%endif
.frow:
    mov cx, [ss:vga_pr_n]
%ifdef KHP_VGABLITP
    rep movsb                   ; BYTES under 8 a row, and a word copy is
                                ; REFUSED there: the shift and the odd tail
                                ; cost a row ~30 clocks against ~9 saved a
                                ; word. Built and MEASURED on MartyPC's XT
                                ; VGA: Gorillas' animation frame (2-byte rows)
                                ; 71.7 ms words against 68.3 bytes, over
                                ; tests/gorillasmenu.py's 75 ms budget
%else
    rep movsb                   ; BYTES, and a word copy is REFUSED: on the
                                ; 8088's 8-bit bus `rep movsw` is 33 clocks a
                                ; word against 2 x 17 - one clock saved - and
                                ; the even-byte test, the shift and the odd
                                ; tail cost ~40 a ROW. Built and MEASURED on
                                ; MartyPC's XT VGA: Gorillas' animation frame
                                ; (2-byte rows) 71.7 ms words against 68.3
                                ; bytes, over tests/gorillasmenu.py's 75 ms
                                ; budget; it bought 50.9 -> 50.7 ms on 86Box's
                                ; 286-mega, and a 2-byte row loses there too
%endif
    add si, ax
    add di, bp
    dec dx
    jnz .frow
%ifdef KHP_VGABLITP
    jmp short .fpe
.wrow:                          ; ...and from 8 bytes the words win: `rep
    mov cx, [ss:vga_pr_n]       ; movsw` is 25 clocks a word against `rep
.wrow1:
    shr cx, 1                   ; movsb`'s 17 a byte, a Map Mask'd plane
    rep movsw                   ; takes a word write's two CPU bytes as they
    jnc .weven                  ; stand, and the odd byte is the carry the
    movsb                       ; shift left (no `rep` writes a flag)
.weven:
    add si, ax
    add di, bp
    dec dx
    jnz .wrow
.fpe:
%endif
    pop ax
    pop si
    add si, [ss:vga_pr_ps]
    shl ah, 1
    cmp ah, 0x10
    jb .fpl
    pop di
    KDS
                                ; the kernel's again, for the teardown
    jmp short .rowsdone
.row:
    cmp bx, [vid_ch]
    jae .next                   ; UNSIGNED, so a negative y is caught too
    push cx                     ; **gfx_rowbase HAS TWO PATHS AND ONE OF THEM
    push dx                     ; WRITES CL AND DX** (SPEC.md 5.4.3.1): below
    mov ax, bx                  ; [vid_rowmax] it is a table lookup that touches
    call gfx_rowbase            ; nothing, and above it gfx_rowbase_calc takes
    pop dx                      ; its shift count in CL and ends in a `mul`.
    pop cx                      ; This loop keeps its byte column in CX and its
    add ax, cx                  ; row count in DX, so without these two pushes
    mov [ss:vga_pr_o], ax       ; it is correct for the top 348 rows of a
                                ; 480-row screen and runs away below them -
                                ; 65,000 iterations at a byte column that is
                                ; now [vid_bshift]. Reported from the field as
                                ; a Paint window dragged low, and gfx_blit4
                                ; does not have it because it keeps its row
                                ; cursor in memory and says why. (AX is NOT
                                ; banked: it is dead across the whole loop -
                                ; nothing reads it and the emitter clobbers it)
    mov bp, si
    push bx                     ; THE EMITTER KEEPS NOTHING BUT BP AND DS, and
    push cx                     ; where it came from that was free - it was the
    push dx                     ; last thing vga_blit_prow did. Here it is
    push si                     ; inside a loop whose y, byte column, row count
    push ds                     ; and source pointer all live in what it
    mov ds, [ss:vga_pr_sg]      ; clobbers, and the first version of this
    call vga_prow_emit          ; drew 470 rows of stripes instead of 64
    pop ds
    pop si
    pop dx
    pop cx
    pop bx
.next:
    add si, [ss:vga_pr_rs]
    inc bx
    dec dx
    jnz .row
.rowsdone:
    mov dx, VGA_SEQ             ; the card back as every other primitive
    mov ax, 0x0F02              ; expects to find it (Map Mask all four,
    out dx, ax                  ; Set/Reset off, bit mask open)
    call vga_gc_reset
    clc                         ; ...and the hook, if this call took one, comes
.out:                           ; down here - after a probe exactly as it would
                                ; have done after a real block
%ifdef KERN_BIG
    pushf                       ; **THE ANSWER, CARRIED ACROSS A COMPARE THAT
                                ; WRITES CF.** This routine's whole output is
                                ; the carry, and the teardown below opens with
                                ; a `cmp` - so the `stc` above lived exactly
                                ; two instructions and every refusal returned
                                ; "drawn". The success path survived it by
                                ; luck, `cmp 0, 0` clearing CF being the same
                                ; answer `clc` had just given.
                                ;
                                ; It was invisible for a release because no
                                ; refusal is reachable on a one-display VGA:
                                ; the adapter is not 1bpp, 42.13 aligns the x,
                                ; and there is no seam. The EXTENDED DESKTOP
                                ; has all three (SPEC.md 39.14.7.1), and what
                                ; it looked like there was a canvas that drew
                                ; nothing at all on the far monitor - Paint
                                ; was told it had been drawn, so 42.13.1's
                                ; fallback never ran.
    cmp byte [gfx_bp_hk], 0     ; ...and the nest comes down only if this call
    je .nohk                    ; put it up. GFXDLEAVE keeps the flags itself
    GFXDLEAVE
.nohk:
    popf
%endif
.pops:
    pop es
    pop ds
    jmp kret_bp
%endif

%ifdef GFX_PLANE
; -----------------------------------------------------------------------------
; vga_prow_emit - ONE ROW's four plane bytes into the framebuffer
; in:  DS:BP = plane 0's bytes for this row, [vga_pr_ps] = the step from one
;      plane's bytes to the next, and the row's geometry in [vga_pr_lm] /
;      [vga_pr_rm] / [vga_pr_n] / [vga_pr_o]
; out: ES = VGA_SEG; AX, BX, CX, DX, SI, DI ALL CLOBBERED, BP and DS preserved
;      - and a caller that loops over rows has to bank its own, which is the
;      one thing about this contract that has already cost a session
;
; Split out of vga_blit_prow when SPEC.md 5.4.3 arrived, because it is the
; whole of what that primitive does and none of what the decoder does. **Its
; geometry is read `ss:` and that is the point**: it is .lowbss either way, SS
; IS LOW_SEG for all kernel code (SPEC.md 1), and reading it through SS leaves
; DS free to be whoever owns the PLANES - the decoder's own buffers on one
; caller and a package's canvas on the other. Five prefix bytes buys the
; primitive its whole body.
;
; Set/Reset is OFF and the bit mask is the caller's business: both are armed
; once per CALL above rather than per row.
; -----------------------------------------------------------------------------
vga_prow_emit:
    push bp
    cld                         ; `lodsb`, `stosb` and `rep movsb` all read DF
                                ; and NEITHER caller owes it: gfx_blit4 clears
                                ; it for its own `repe scasb`, which is luck
                                ; rather than a contract, and gfx_blitp did not
                                ; clear it at all
    VSEG ax, VGA_SEG
    mov es, ax
    mov bh, 1                   ; BH = the plane's Map Mask bit
.pl:
    mov dx, VGA_SEQ
    mov al, 2
    mov ah, bh
    out dx, ax                  ; SEQ2: Map Mask = this plane alone
    mov si, bp
    mov di, [ss:vga_pr_o]
    mov cx, [ss:vga_pr_n]
    mov dx, VGA_GC
    mov ah, [ss:vga_pr_lm]
    cmp cx, 1
    ja .pf
    and ah, [ss:vga_pr_rm]      ; one byte across: the edges are one mask
.pf:
    ; --- BOTH EDGES WHOLE? then there are no edges (SPEC.md 5.4.3)
    ; A masked byte is a port write, a VRAM READ to load the latches and a
    ; VRAM write, and this path spends two of them per plane per row for
    ; bytes that are entirely the caller's anyway. Measured, that masking is
    ; ~124 us of the ~140 a narrow row costs (PERFORMANCE.md Set 108), so a
    ; caller that aligns its left edge - which is 11.94's free for a window -
    ; and keeps its width on the byte grid gets one `out` and one `rep movsb`
    ; for the whole row instead of three and three.
    cmp ah, 0xFF
    jne .pedge
    cmp byte [ss:vga_pr_rm], 0xFF
    jne .pedge
    mov ax, 0xFF08
    out dx, ax
    rep movsb
    jmp short .pnext
.pedge:
    mov al, 8
    out dx, ax
    lodsb
    mov ah, [es:di]             ; the read loads the latches; the write is what
    stosb                       ; the bit mask acts on
    dec cx
    jz .pnext
    dec cx
    jz .plast
    mov ax, 0xFF08              ; the interior: every bit ours, so the latches
    out dx, ax                  ; and the read with them are not needed
    rep movsb
.plast:
    mov ah, [ss:vga_pr_rm]
    mov al, 8
    out dx, ax
    lodsb
    mov ah, [es:di]
    stosb
.pnext:
    add bp, [ss:vga_pr_ps]
    shl bh, 1
    cmp bh, 0x10
    jb .pl
    pop bp
    ret
%endif
section .text                   ; ===== the end of the VGA rung's first run

; -----------------------------------------------------------------------------
; gfx_blit_run - emit one coalesced run (module-internal to gfx_blit4)
; in:  DI = run start x, DX = one past the run's last pixel (row-relative),
;      AH = colour, BX = y, [gfx_blit_x] = the block's left edge
; out: nothing (AX/BX/CX/DX/SI/DI/BP preserved)
; -----------------------------------------------------------------------------
gfx_blit_run:
    push ax
    push bx
    push cx
    push dx
%ifdef KERN_SMALL
    mov al, ah                  ; (kern_small keeps the two-instruction form: its
    mov [gfx_color], al         ; one byte more keeps font_run's measured parity)
%else
    mov [gfx_color], ah         ; AH's own store, a byte under `mov al, ah` and
%endif                          ; AL's short form (kernel size pass 18, -1;
                                ; ~4 clocks a run less on an 8088's fetch)
    mov ax, di                  ; x1 = the run's start
    mov cx, [gfx_blit_x]
    add cx, dx
    dec cx                      ; x2 = the last pixel drawn
    cmp ax, cx
    ja .out                     ; empty run (cannot happen; cheap to guard)
    mov dx, bx                  ; gfx_hline wants y in DX
    mov bx, cx
    call gfx_hline              ; clips, dispatches and reduces for us
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret



; -----------------------------------------------------------------------------
; gfx_vline - vertical line in [gfx_color], inclusive endpoints
; in:       AX = x, BX = y1, DX = y2  (y1 <= y2)
; out:      -
; clobbers: flags
;
; A 1-column solid rect via gfx_fill (which clips and adapter-
; dispatches itself). vga_vline_core used to live above this for
; gfx_xor_rect's verticals; gfx_xor_strips draws them as fills now.
; -----------------------------------------------------------------------------
gfx_vline:
    push cx                     ; the kernel's own, preserving: the package's
    call gfx_vline_n            ; cell enters gfx_vline_n itself, and this is
    pop cx                      ; that plus the one register it spends - the
    ret                         ; same instructions as before, two bytes less

%ifdef GFX_VGA
; vga_solid_rect's two rare arms, placed ABOVE gfx_fill so the common path
; falls straight through (backward short jumps reach them; nasm refuses one
; that does not): the XOR arm's ALU function and 0Fh Set/Reset value - which
; is all vga_set_xor added to vga_set_color, and it had no other caller - and
; the clipped-away exit, which pays a near jmp to reach .done.
%macro VGA_SR_STUBS 0            ; (written once, expanded HERE or, with the
vga_sr_xor:
    mov ax, 0x1803              ; GC3: rotate 0, function = XOR
    out dx, ax
    mov ah, [vga_xorm]          ; ...and the Set/Reset value is the mask -
                                ; 0Fh, all planes, but for a themed menu bar
%ifdef COLD_SLIDE
    jmp short vga_solid_rect_v.arm
vga_sr_dq:
    jmp vga_solid_rect_v.done
%else
    jmp short vga_solid_rect.arm
vga_sr_dq:
    jmp vga_solid_rect.done
%endif
%endmacro                       ; body in the VGA rung, there - still above the
%ifndef COLD_SLIDE               ; entry, the body's locals taking its name)
    VGA_SR_STUBS
%endif
%endif

; -----------------------------------------------------------------------------
; gfx_fill - solid rectangle in [gfx_color], inclusive corners
; in:       AX = x1, BX = y1, CX = x2, DX = y2
; out:      -
; clobbers: flags
; -----------------------------------------------------------------------------
    GFXCLIP_ARM gfx_fill
; -----------------------------------------------------------------------------
; gfx_pixel_n / gfx_hline_n / gfx_vline_n - the LINE CELLS' entries
;           (SPEC.md 5.7.3): OSAPI_GFX_PIXEL, _HLINE and _VLINE land here
; in:       pixel CX = x, DX = y; hline AX = x1, BX = x2, DX = y; vline AX = x,
;           BX = y1, DX = y2 - each a 1-pixel solid rect for gfx_fill
; out:      -
; clobbers: pixel AX, BX; hline BX, CX; vline CX (the cells' contract says
;           AX..DX, which leaves the kernel room); flags
;
; The preserving gfx_hline and gfx_vline banked the registers they turned
; into a rect and CALLED gfx_fill: a push/pop pair or two and a call/ret
; around the one instruction pair that is the work. A package's line now
; JUMPS into the fill with its registers spent - ~80 clocks off a pixel, ~65
; off an hline and ~55 off a vline on the 8088, PREDICTED from the
; instruction tables (PERFORMANCE.md Part 2), of a ~2,300-clock call. The
; kernel's own callers keep the preserving pair: gfx_hline unchanged,
; gfx_vline a wrapper round gfx_vline_n, which FALLS INTO gfx_fill.
; -----------------------------------------------------------------------------
gfx_pixel_n:
    mov ax, cx                  ; a pixel is a 1x1 solid rect: CX/DX already
    mov bx, dx                  ; hold x2/y2
    jmp short gfx_fill
gfx_hline_n:
    mov cx, bx                  ; rect (x1,y)-(x2,y)
    mov bx, dx
    jmp short gfx_fill
gfx_vline_n:
    mov cx, ax                  ; rect (x,y1)-(x,y2), and into gfx_fill
    GFXCLIP gfx_fill
gfx_fill_d:
    GFXDISP gfx_fill_raw
gfx_fill_raw:
%ifndef GFX_VGA
    jmp sw_fill                 ; NO VGA IN THIS BUILD: the software renderer is
                                ; not a branch, it is the only renderer there is.
                                ; The `jmp` and not an `equ` because the FALL
                                ; THROUGH below is what a VGA build takes, and
                                ; there is nothing here to fall into any more
%else
    VXMONO sw_fill              ; 1bpp? then the software renderer IS
                                ; the renderer - and the flag store is BELOW
    mov byte [vga_xorm], 0      ; this jump, so the 1bpp arm is byte-identical
                                ; (and `mov` writes no flag: vga_solid_rect's
                                ; VIDEXTF reads the compare's)

; -----------------------------------------------------------------------------
; vga_solid_rect - the VGA rect body, for gfx_fill_raw AND gfx_xor_fill_raw
;
; in:  AX/BX/CX/DX = the rect; [vga_xorm] = 0 replace, else XOR with it
;
; The two differed in exactly two places: how the GC is armed, and
; whether the interior is `rep stosb` or a byte-at-a-time read-then-write
; (the XOR ALU needs fresh latches per byte). The seven pushes, gfx_rect_setup,
; the `jc`, the ES/DX setup, BOTH masked edge column loops, the span tests, the
; 0FF08h interior mask, vga_gc_reset and the seven pops were the same 138 and
; 155 bytes twice.
;
; THE EDGE LOOPS SHARE VERBATIM, which is the fact that makes this a merge and
; not a rewrite: with Set/Reset enabled on all four planes the CPU byte is
; IGNORED, so `mov al,[es:di] / mov [es:di],al` means the same thing in both
; modes - a latch load and a masked write-back.
;
; PERFORMANCE (SPEC.md 5.7.1, PERFORMANCE.md Set 93.1): this adds one flag
; store and two compares to the VGA arm of the most-called drawing routine in
; the system - about 50 clocks against a 2,405-cycle floor, +2.1%, PREDICTED.
; The 1bpp arm pays nothing.
; -----------------------------------------------------------------------------
vga_solid_rect:
    VIDEXTF VX_FILL             ; a packed display (SPEC.md 120.3): the driver
                                ; fills - or XORs, [vga_xorm] being set by
                                ; both callers above - and returns to OURS.
                                ; ENTERED WITH VXMONO's FLAGS: both callers
                                ; test the depth on the way in
%ifdef COLD_SLIDE
    jmp vga_solid_rect_v        ; THE BODY IS THE VGA RUNG'S (MOVABLE-COLD-PLAN
section .vga                    ; 2): VXMONO and VIDEXTF above are its door. A
    VGA_SR_STUBS                ; jump on VGA's busiest fill, ~15 clocks of a
vga_solid_rect_v:               ; 2,405-cycle floor, +0.6% PREDICTED
%endif
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call gfx_rect_setup
    jc vga_sr_dq                ; clipped away: out through the stub ABOVE the
                                ; entry, so the fill path pays a not-taken jc
    mov dx, VGA_GC              ; --- ARM THE GC, INLINE (kernel size pass 8):
    mov ah, [gfx_color]         ; this routine has AX and DX banked already, so
    cmp byte [vga_xorm], 0      ; the call into vga_set_color's own push/pop
    jne vga_sr_xor              ; pair was ~100 clocks of every VGA fill. XOR
.arm:                           ; takes its two extra OUTs above the entry
    xor al, al                  ; GC0: Set/Reset value (XOR: 0Fh)
    out dx, ax
    mov ax, 0x0F01              ; GC1: enable Set/Reset on all planes
    out dx, ax
    VSEG ax, VGA_SEG
    mov es, ax
    mov ax, [vga_m8l]           ; left edge column (whole rect if 1 byte
    out dx, ax                  ; wide): AL = 8, AH = the mask, one word
    mov di, [gfx_roff]
    mov si, [gfx_rrows]
%ifdef KHP_VGAEDGE
    mov cx, ROW_BYTES           ; the row step in a register for both columns:
    inc si                      ; `add di, cx` is a byte shorter than the
    shr si, 1                   ; immediate. SI = row PAIRS rounded up, CF =
    jnc .l1                     ; the count was even; an odd one enters at the
.lcol:                          ; second row, so the loop's branch is paid once
    xchg [es:di], al            ; a pair (kernel hot-paths pass 1, SPEC.md
    add di, cx                  ; 5.7.2). Load latches, and the masked write,
.l1:                            ; in ONE instruction: Set/Reset supplies all
    xchg [es:di], al            ; four planes, so the byte written (AL's old
    add di, cx                  ; value) is don't-care - font.inc's idiom
%else
.lcol:
    xchg [es:di], al            ; load latches, and the masked write, in ONE
                                ; instruction: Set/Reset supplies all four
                                ; planes, so the byte written (AL's old value)
                                ; is don't-care - font.inc's idiom
    add di, ROW_BYTES
%endif
    dec si
    jnz .lcol
    mov bx, [gfx_rspan]
    or bx, bx
    jz .reset
    mov ax, [vga_m8r]           ; right edge column
    out dx, ax
    mov di, [gfx_roff]
    add di, bx
    mov si, [gfx_rrows]
%ifdef KHP_VGAEDGE
    inc si                      ; ...the same pairs, CX still the step
    shr si, 1
    jnc .r1
%endif
.rcol:
    xchg [es:di], al            ; latch load and masked write in ONE instruction
%ifdef KHP_VGAEDGE
    add di, cx
.r1:
    xchg [es:di], al
    add di, cx
%else
    add di, ROW_BYTES
%endif
    dec si
    jnz .rcol
    dec bx                      ; interior bytes per row
    jz .reset
    mov ax, 0xFF08              ; full bytes: latches irrelevant
    out dx, ax
    mov di, [gfx_roff]
    inc di
    mov si, [gfx_rrows]
%ifdef KHP_VGAEDGE
    mov dx, cx                  ; DX = the row step LESS what the rep advances
                                ; DI by, so one add ends the row (SPEC.md
                                ; 5.7.1) - CX still holds the step the edge
                                ; columns used (-1 byte, -2 clocks)
%else
    mov dx, ROW_BYTES           ; DX = the row step LESS what the rep advances
%endif
    sub dx, bx                  ; DI by, so one add ends the row (SPEC.md 5.7.1)
    cmp byte [vga_xorm], 0
    jne .xrow
%ifdef KHP_VGAFILL
    shr bx, 1                   ; WORDS (kernel hot-paths pass 1, SPEC.md
    jc .orow                    ; 5.7.2): `rep stosw` is 14 clocks a word on
.irow:                          ; an 8088 against `rep stosb`'s 10 a byte,
    mov cx, bx                  ; and Set/Reset answers both bytes of one. The
    rep stosw                   ; odd byte is the LOOP's, chosen once, not a
    add di, dx                  ; per-row test - so a 1-byte interior is a
    dec si                      ; rep of nothing and a `stosb`, and costs
    jnz .irow                   ; what it did
    jmp short .reset
.orow:
%else
.irow:
%endif
    mov cx, bx
%ifdef KHP_VGAFILL
    rep stosw
    stosb
%else
    rep stosb
%endif
    add di, dx
    dec si
%ifdef KHP_VGAFILL
    jnz .orow
%else
    jnz .irow
%endif
    jmp short .reset
.xrow:                          ; XOR: every interior byte read before write,
    xchg ax, si                 ; because the ALU works off the latches - and
    push ds                     ; `rep movsb` OVER ITSELF is exactly that: each
    push es                     ; iteration reads DS:SI = the byte (the latch
    pop ds                      ; load) and writes ES:DI = the same byte, whose
.xr:                            ; CPU value Set/Reset ignores. 17 clocks a byte
    mov si, di                  ; where `mov al,[es:di] / stosb / loop` was
    mov cx, bx                  ; ~45 (kernel hot-paths pass 1, SPEC.md 5).
    rep movsb                   ; AX counts the rows: its value is spent
    add di, dx
    dec ax
    jnz .xr
    pop ds
.reset:
    call vga_gc_reset
.done:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
section .text
%endif

; =============================================================================
; SPEC.md 5.10 - gfx_spans: a RUN OF SCAN LINES, one call
;
; Every rect primitive above pays its fixed cost per RECT, and SPEC.md 5.7 is
; the account of why that cost is what it is. Measured on the 8088 for an 8x8
; brush dab on a Hercules, gfx_fill entry to sw_rect.done, ISR-free intervals
; only:
;
;   the wrapper (clip test, display test, [vid_mono], the push set)     381
;   gfx_rect_setup                                                    1,236
;   sw_plane_op - the rows themselves                                 3,197
;                                                                     -----
;                                                                     5,305 cyc
;
; So BATCHING ALONE BUYS ALMOST NOTHING: a primitive that loops the existing
; per-rect machinery hoists 381 cycles of 5,305, which is 7%, and that is
; PERFORMANCE.md Set 88's trap exactly - removing calls without beating them.
; What it has to beat is the 1,236 and the row loop, and the only way is to
; stop DRAWING THE SAME ROW REPEATEDLY. A 45-degree brush chord is 8 dabs of
; 8x8 = 64 row-writes for a shape that is 15 rows; emitted as its 15 spans
; with one setup between them it is 15.
;
; Hence the shape of this call, and each part of it is load-bearing:
;
;   CONSECUTIVE ROWS. Row n is y+n, so the framebuffer base steps by
;   gfx_nextrow's three instructions instead of gfx_rowbase's lookup, and the
;   y clip is done ONCE for the whole run rather than per row.
;
;   ONE INTERVAL A ROW. x1 > x2 is an empty row, which costs the step and
;   nothing else. A caller with two intervals on one row makes two calls.
;
;   IT REFUSES. An armed clip region (SPEC.md 11.3) and a second display
;   (39.14) both want the run re-cut per fragment, which is the whole of
;   gfx_clip_run and gfx_disp_run again; kern_small has no body at all. All
;   three answer CF = 1 having drawn NOTHING, and the caller falls back to a
;   gfx_fill a row - gfx_blitp's contract (5.4.3) and for its reason.
;
; It is not Paint's primitive. A span list per consecutive scan line is what
; every polygon rasteriser produces, and this is the call that draws one.
; -----------------------------------------------------------------------------
; gfx_spans - fill CX consecutive scan lines from y, one x interval each
; in:       AX = y of the FIRST span
;           ES:SI = CX records of two words each: x1 then x2, both INCLUSIVE
;           CX = rows; [gfx_color] = the ink; the gfx lock held
; out:      CF = 0 drawn. CF = 1 REFUSED, and nothing was drawn
; clobbers: flags
; -----------------------------------------------------------------------------
%ifndef KERN_BIG
gfx_spans   equ gfx_blitd.no    ; kern_small carries the slot and no body,
                                ; gfx_blit1's precedent (SPEC.md 5.4.2): the
                                ; refusal is gfx_blitd's `stc / ret` (kernel
                                ; size pass 21: -2 here)
%else
gfx_spans:
    CLIPQ                        ; an armed region, or...
    jne .no
    cmp byte [vid_ndisp], 1     ; ...a second display: both re-cut the run,
    ja .no                      ; and the caller's gfx_fill loop does it right
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov [gfx_sp_seg], es
    jcxz .nil                   ; the three early exits go through .nil: every
    or ax, ax                   ; conditional jump on an 8086 is rel8 and
    jns .top                    ; .done is past the row loops
    neg ax                      ; y < 0: drop that many LEADING spans, which
    sub cx, ax                  ; is the whole of this run's top clip - none
    jbe .nil                    ; left if -y >= CX (a borrow, or exactly 0)
    shl ax, 1
    shl ax, 1                   ; four bytes a record
    add si, ax
    xor ax, ax
.top:
    mov bx, [vid_ch]            ; ...and the bottom clip is a row COUNT, once:
    sub bx, ax                  ; the rows from y down, none if y is at or
    jbe .nil                    ; past the bottom
    cmp bx, cx
    jae .rows
    mov cx, bx
.rows:                          ; THE CLIP IS DONE IN REGISTERS and the three
    mov [gfx_sp_si], si         ; cells are written once, here: it read and
    mov [gfx_sp_n], cx          ; wrote [gfx_sp_si] and [gfx_sp_n] through
    mov [gfx_sp_y], ax          ; memory on each clip (kernel size pass 21:
                                ; -20 with the exits and the PARITY byte
                                ; below, and fewer clocks on every path - an
                                ; even 20, so the row loops and everything
                                ; after them keep their parity). SI and CX
                                ; are spent - the
                                ; call banked both, and nothing from here on
                                ; reads either before gfx_sp_next loads it
    call gfx_rowbase            ; the ONE row base this call computes
    mov [gfx_sp_row], ax
    CURUNLAZY                   ; unclipped, so this may write any pixel on
%ifndef GFX_VGA
    jmp sw_spans                ; no VGA: softgfx.inc's row loop is the loop
.nil:
    jmp .done
.no:                            ; (the refusal in short reach of the two
    stc                         ; guards at the door, not below the loops)
    ret
%else
%ifdef VID_EXT
    cmp byte [vid_planes], 4    ; the screen and a hide is owed (7.1.4)
    jb sw_spans                 ; 1bpp: softgfx.inc's row loop, then .done
    je .vga                     ; planar; and a PACKED display (SPEC.md
    mov ax, [gfx_sp_y]          ; 120.3.1) is the driver's: AX = the first
    VXCALL VX_SPANS             ; row, clipped, and the gfx_sp_* cells the
.nil:                           ; list. (The row base above is computed for
    jmp short .done             ; it and not used - a packed display reads no
                                ; row - which is the price of one compare
                                ; deciding all three, kernel size pass 14.)
                                ; Its `jmp` is .nil's too: the early exits
                                ; are in a rel8 of it, and .done of IT
.no:                            ; (...and the refusal, in short reach of the
    stc                         ; two guards at the door, not below the loops.
    ret                         ; The PARITY byte that stood here went with
                                ; the clip's even 20, kernel size pass 21)
%else
    cmp byte [vid_mono], 0      ; the screen and a hide is owed (7.1.4)
    je .vga                     ; (was `jne sw_spans`, relaxed to these same
    jmp sw_spans                ; five bytes: 1bpp is softgfx.inc's row loop)
.nil:
    jmp .done
.no:                            ; (the refusal in short reach of the two
    stc                         ; guards at the door, not below the loops)
    ret
%endif
.vga:
    mov dx, VGA_GC              ; THE LIST'S, not the row's - four OUTs and a
    mov ah, [gfx_color]         ; GC reset hoisted out of every span but one.
    xor al, al                  ; GC0: Set/Reset value. INLINE: this routine
    out dx, ax                  ; banked AX and DX itself, and it was the last
    mov ax, 0x0F01              ; caller of vga_set_color, whose own push/pop
    out dx, ax                  ; pair was all the call bought. GC1: enable
    VSEG ax, VGA_SEG
    mov [gfx_sp_fb], ax         ; gfx_sp_next puts ES back to this
    mov es, ax
.vrow:
    call gfx_sp_next            ; AH/AL = the masks, BX = span, DI = the byte
    jc .vnext
    mov cl, al                  ; bank the right mask: AL is about to be 8
    mov dx, VGA_GC
    mov al, 8
    out dx, ax                  ; GC8 = left edge (the row if 1 byte wide)
    xchg [es:di], al            ; load latches
    or bx, bx
    jz .vnext
    mov ah, cl                  ; right edge column
    mov al, 8
    out dx, ax
    add di, bx
    xchg [es:di], al            ; latch load and masked write in ONE instruction
    dec bx                      ; interior bytes
    jz .vnext
    mov ax, 0xFF08              ; full bytes: latches irrelevant, and Set/Reset
    out dx, ax                  ; is armed so the CPU byte is ignored
    sub di, bx                  ; DI is on the right edge: step back over the
    mov cx, bx                  ; interior rather than reload the left byte
    rep stosb
.vnext:
    dec word [gfx_sp_n]
    jnz .vrow
    call vga_gc_reset
%endif
.done:
    clc                         ; (pops write no flag: the ladder keeps CF)
    jmp kret_es                 ; the shared ladder, once a span LIST

; -----------------------------------------------------------------------------
; gfx_sp_next - internal: the next span record, ready to write
; in:       [gfx_sp_seg]:[gfx_sp_si] = the list, [gfx_sp_row] = the row it names
; out:      CF = 1 the row is EMPTY; otherwise AH = the left edge's mask, AL =
;           the right edge's, BX = right byte - left byte, DI = the framebuffer
;           offset of the left byte. ES = the framebuffer either way, and the
;           row is stepped either way.
; clobbers: cx, dx, si, bp, flags
;
; This is gfx_rect_setup minus the two things a RUN already knows - the row is
; one row, and its base is the last one stepped rather than gfx_rowbase's
; lookup and multiply - and minus the scratch. **IT ANSWERS IN REGISTERS AND
; THAT IS THE POINT**: writing [gfx_lmsk]/[gfx_rmsk]/[gfx_rspan]/[gfx_roff] for a
; row writer three instructions away to read back is four stores and six loads
; a span, and on an 8088 a word through memory costs what a masked framebuffer
; byte costs. Both writers take the same four registers, so neither carries a
; second copy of the clip or the mask lookups.
;
; The three `shr` are not a missed `mov cl, 3`: a variable shift is 8 clocks
; plus 4 a bit and needs CX freed around it, and CX is carrying both masks
; here. Three of them are six bytes and six clocks (SPEC.md 5.7 rule 3).
; -----------------------------------------------------------------------------
gfx_sp_next:
    mov bp, [gfx_sp_row]        ; BP = THIS row's base; the word steps to the
    mov ax, bp                  ; next, gfx_nextrow inlined (SPEC.md 5.7 r6)
    add ax, [vid_rowadd]        ; ...WITHOUT its `cs:`. gfx_nextrow has callers
    test ax, [vid_wrapbit]      ; whose DS is a framebuffer; this one's is the
    jz .nw                      ; kernel's, as the [gfx_sp_*] reads beside it
    add ax, [vid_wrapfix]       ; say (kernel size pass 21: -3, and ~8 clocks
.nw:                            ; a span). The odd 3 is paired with thm_desk's
                                ; PARITY byte below
    mov [gfx_sp_row], ax
    mov es, [gfx_sp_seg]
    mov si, [gfx_sp_si]
    add word [gfx_sp_si], 4
    mov ax, [es:si]             ; x1
    mov dx, [es:si+2]           ; x2
    mov es, [gfx_sp_fb]         ; ...and ES BACK TO THE FRAMEBUFFER. The list
                                ; is the CALLER's segment (SPEC.md 20.3's X
                                ; cell) and the row loops write through ES, so
                                ; leaving it here writes the picture into the
                                ; package's own image - which reads as memory
                                ; corruption and not as a wrong segment
                                ; register, because the bytes really are ours
                                ; (SPEC.md 77.10's shape, one layer down)
    or ax, ax                   ; x1 < 0 -> 0
    jns .x1
    xor ax, ax
.x1:
    cmp dx, [vid_cw]            ; x2 past the last column -> the last column
    jl .x2
    mov dx, [vid_cwm1]
.x2:
    cmp dx, ax
    jl .empty
    mov bx, ax                  ; left mask = FF >> (x1 & 7)
    and bx, 7
    mov ch, [bx + gfx_lmtab]
    mov bx, dx                  ; right mask = FF << (7 - (x2 & 7))
    and bx, 7
    mov cl, [bx + gfx_rmtab]
    mov bx, dx
    shr bx, 1
    shr bx, 1
    shr bx, 1                   ; BX = right byte column
    shr ax, 1
    shr ax, 1
    shr ax, 1                   ; AX = left byte column
    sub bx, ax
    jnz .wide
    and ch, cl                  ; one byte holds both edges
.wide:
    add ax, bp
    mov di, ax                  ; DI = the left byte
    mov ax, cx                  ; AH = left mask, AL = right mask
    clc
    ret
.empty:
    stc
    ret
%endif

; -----------------------------------------------------------------------------
; gfx_fill_gray - 50% dither: (x+y) even = white, odd = black (desktop)
;
; Ignores [gfx_color]. Bytes start on even x, so the pattern byte depends
; only on row parity: 0AAh on even rows, 55h on odd. With Set/Reset off and
; Map Mask 0Fh the CPU byte lands in all four planes, giving color 15/0
; per bit directly.
; in:       AX = x1, BX = y1, CX = x2, DX = y2
; out:      -
; clobbers: flags
;
; THE VGA BODY BELOW IS DELIBERATELY ITS OWN, and it looks like 139 bytes of
; duplication because it nearly is: gfx_fill_pat_raw's VGA body is this one
; with the row byte read out of a table where this toggles `not bh`, so with
; the eight bytes AA 55 AA 55 AA 55 AA 55 they are the same function. That
; merge was taken and MEASURED: gfxbench GFX_FILL_GRAY 64x64 on MartyPC VGA
; went 4,266.31 -> 5,685.53 us, +33.27% for 139 bytes, and it was reverted.
; UI_GRAY is os88ui_sbar's trough, so the bill lands on every scrollbar in
; every package and on every C package through os88thunk.asm. Do not re-derive
; it: docs/plans/LAST-DROP-BYTES.md 7.6 carries the numbers and the flip condition.
; -----------------------------------------------------------------------------
    GFXCLIP_ARM gfx_fill_gray
    GFXCLIP gfx_fill_gray
gfx_fill_gray_d:
    GFXDISP gfx_fill_gray_raw
%ifndef GFX_VGA
    NOVGA_ARM gfx_fill_gray_raw, sw_fill_gray
%else                           ; renderer is not a branch - it is the
gfx_fill_gray_raw:                              ; only renderer gfx_fill_gray has
    VIDEXTM VX_GRAY, sw_fill_gray ; 1bpp? then the software renderer IS
                                ; ...and a packed display's (SPEC.md 120.3)
%ifdef COLD_SLIDE
    jmp gfx_fill_gray_raw_v ; the body is the VGA rung's (MOVABLE-COLD-PLAN
section .vga                    ; 2): VIDEXTM above is its door, and on a
    nop                         ; PARITY, never executed (kernel hot-paths
                                ; pass 1, kernel-hotpaths-lean): vga-4's +3 in
                                ; vga_solid_rect_v above put this body and the
                                ; save/restore pair at an odd shift. With the
                                ; four VGA knobs on (kern_big since 2026-11-10)
                                ; and their size pass's -8 above, it still
                                ; keeps the three where t_hotpar pins them
%endif
gfx_fill_gray_raw_v:            ; (named on EVERY build - in .text without the
                                ; rung - so gfx_fill_pat's exits below name
                                ; this body's teardown in one spelling, which
                                ; is the one tools/stkbalance.py can follow)
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call gfx_rect_setup
%ifdef COLD_SLIDE                ; clipped away: out through vga_solid_rect's
    jc vga_solid_rect_v.done    ; .done, the same seven pops in the same
%else                           ; order a few bytes above, which a SHORT jc
    jc vga_solid_rect.done      ; reaches - this body's own is 142 bytes on,
%endif                          ; a `jnc +3 / jmp near` pair that every fill
                                ; that draws paid as a TAKEN jump (-3 bytes,
                                ; -12 clocks a gray fill)
    mov bl, 0xAA                ; pattern for the top clipped row
    test byte [gfx_ry1], 1
    jz .parity
    mov bl, 0x55
.parity:
    VSEG ax, VGA_SEG
    mov es, ax
    mov dx, VGA_GC
    mov ax, [vga_m8l]           ; left edge column: AL = 8, AH = the mask
    out dx, ax
    mov di, [gfx_roff]
    mov si, [gfx_rrows]
    mov bh, bl
.lcol:
    mov al, bh                  ; the dither byte, then ONE xchg: the read
    xchg [es:di], al            ; loads the latches, the write is masked
    not bh                      ; AA <-> 55 each row
    add di, ROW_BYTES
    dec si
    jnz .lcol
    mov cx, [gfx_rspan]
    or cx, cx
    jz .reset
    mov ax, [vga_m8r]           ; right edge column
    out dx, ax
    mov di, [gfx_roff]
    add di, cx
    mov si, [gfx_rrows]
    mov bh, bl
.rcol:
    mov al, bh
    xchg [es:di], al            ; latch load, then the dither byte
    not bh
    add di, ROW_BYTES
    dec si
    jnz .rcol
    dec cx                      ; interior bytes per row
    jz .reset
    mov ax, 0xFF08              ; full bytes: latches irrelevant
    out dx, ax
    mov di, [gfx_roff]
    inc di
    mov si, [gfx_rrows]
    mov ah, bl                  ; the row pattern moves to AH so BX can carry
    mov bx, cx                  ; the count the rep destroys, and DX the row
    mov dx, ROW_BYTES           ; step less that count (SPEC.md 5.7.1)
    sub dx, bx
%ifdef KHP_VGAFILL
    mov al, ah                  ; WORDS, vga_solid_rect's shape (SPEC.md
    shr bx, 1                   ; 5.7.2): a row is ONE dither byte, so AL =
    jc .orow                    ; AH is the word, and the odd byte is the
.irow:                          ; loop's, chosen once. AX is the word for
    mov cx, bx                  ; good: `not ax` turns both halves a row,
    rep stosw                   ; where a `mov al, ah` a row copied it back
    add di, dx                  ; (the size pass that turned the knob on
    not ax                      ; for kern_big: -2 bytes, 8 cycles a row)
    dec si
    jnz .irow
    jmp short .reset
.orow:
    mov cx, bx
    rep stosw
    stosb
    add di, dx
    not ax
    dec si
    jnz .orow
%else
.irow:
    mov al, ah
    mov cx, bx
    rep stosb
    add di, dx
    not ah
    dec si
    jnz .irow
%endif
.reset:                         ; its OWN teardown, and not vga_solid_rect's
    call vga_gc_reset           ; through a jump (-5) as gfx_fill_pat's is:
.done:                          ; MEASURED at +0.29% on gfxbench's 64x64 gray
    pop es                      ; fill on VGA, and this is the common fill -
    pop di                      ; the desktop and every scrollbar trough
    pop si                      ; (size pass 10)
    pop dx
    pop cx
    pop bx
    pop ax
    ret
section .text
%endif

; -----------------------------------------------------------------------------
; gfx_fill_pat - 8x8 dither pattern fill, screen-aligned (SPEC.md 5)
;
; Row y takes the byte [gfx_pat][y & 7]; bit set = white (15), clear =
; black (0), bit 7 the leftmost pixel of each screen byte. Ignores
; [gfx_color] and, like gfx_fill_gray, writes only colors 0/15, so it
; is a pattern rather than a solid colour. Same masked-edge scheme as
; gfx_fill_gray, with the row byte fetched from the table instead of the
; AA/55 toggle. The 8 pattern bytes are staged into gfx_patbuf first:
; [bp+bx] is not an 8086 addressing mode, but [gfx_patbuf+bx] is (and the
; bb twin shares the staging).
; in:       AX = x1, BX = y1, CX = x2, DX = y2; [gfx_pat] = pattern ptr
; out:      -
; clobbers: flags
;
; Clipped like the other rect fills, and it re-enters per fragment for free
; because the pattern is SCREEN-aligned: the row byte is [gfx_ry1] & 7 off a
; table staged from [gfx_pat] on every call, so a fragment starting at any y
; picks the same byte the whole rect would have. It was the one rect
; primitive without the hook, and the Task Manager's memory map is drawn
; almost entirely out of it - the claim bands, the buffer texture and each
; package's region pattern - so a map redrawn behind another window painted
; its full width straight across whatever was on top. The kernel's own band
; stopped at the right place, because gfx_fill_gray had the hook, which is
; what made it look like the map was drawing the wrong SHAPE rather than in
; the wrong PLACE.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; osapi_gfx_fill_pat - API slot 0x0134's X body (SPEC.md 20.9)
; in:  AX/BX/CX/DX = the rect, ES:SI = the caller's 8 pattern bytes
; out: nothing; SI preserved
;
; The eight bytes are staged into the kernel's own segment first, the
; dsk_get_dir idiom (SPEC.md 2.1), because gfx_pat_stage reads [gfx_pat]
; through DS and DS is KERNEL_SEG by the time it runs. [gfx_pat] is a NEAR
; pointer and always was; giving it a segment would put one on every kernel
; caller of a primitive that is drawn per fragment.
; -----------------------------------------------------------------------------
    GFXCLIP_ARM gfx_fill_pat    ; gfx_fill_pat's clipped arm sits HERE, above
                                ; the slot that falls into the entry, because
                                ; nothing may sit between the two
osapi_gfx_fill_pat:
    push ax
    push cx
    push si
    push di
    mov di, gfx_patbuf          ; ...straight into the STAGING buffer, which
    mov [gfx_pat], di           ; is what api_pat was for: gfx_pat_stage below
    mov cx, 8                   ; then copies the eight bytes onto themselves
                                ; (SI = DI, harmless), and api_pat's 8 bytes of
                                ; .bss go (size pass 9). Nothing else writes
                                ; gfx_patbuf, and the one kernel caller of
                                ; gfx_fill_pat (files.inc) names its own.
                                ; [gfx_pat] is published from DI BEFORE the
                                ; copy rather than as an immediate after it:
                                ; one register store (kernel size pass 18, -2),
                                ; and the lock is held, so nothing reads it in
                                ; between
.copy:
    es lodsb                    ; ES:SI, and SI walks itself (DF = 0, SPEC.md
    mov [di], al                ; 1 - gfx_pat_stage's movsw below leans on
    inc di                      ; the same contract in the same call)
    loop .copy
    pop di
    pop si
    pop cx
    pop ax
                                ; ...AND FALLS THROUGH into gfx_fill_pat, whose
                                ; ret is this routine's.  It was `call
                                ; gfx_fill_pat / ret`, four bytes to reach the
                                ; label on the next line.  NOTHING MAY BE
                                ; INSERTED BETWEEN THESE TWO LABELS
    GFXCLIP gfx_fill_pat
gfx_fill_pat_d:
    GFXDISP gfx_fill_pat_raw
%ifndef GFX_VGA
    NOVGA_ARM gfx_fill_pat_raw, sw_fill_pat
%else                           ; renderer is not a branch - it is the
gfx_fill_pat_raw:                              ; only renderer gfx_fill_pat has
    VIDEXTM VX_PAT, sw_fill_pat ; 1bpp? then the software renderer IS
                                ; ...and a packed display's (SPEC.md 120.3):
                                ; the eight bytes at [gfx_pat], unstaged
%ifdef COLD_SLIDE
    jmp gfx_fill_pat_raw_v ; the body is the VGA rung's (MOVABLE-COLD-PLAN
section .vga                    ; 2): VIDEXTM above is its door, and on a
gfx_fill_pat_raw_v:      ; machine with neither card never falls here
%endif
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call gfx_rect_setup
    jc gfx_fill_gray_raw_v.done ; (the teardown is gfx_fill_gray's, above:
                                ; this one's frame, and in a rel8's reach of
                                ; this jump on every build - of all three ways
                                ; out on the rung)
    call gfx_pat_stage          ; gfx_patbuf <- the 8 bytes at [gfx_pat]
    VSEG ax, VGA_SEG
    mov es, ax
    mov dx, VGA_GC
    mov ax, [vga_m8l]           ; left edge column: AL = 8, AH = the mask
    out dx, ax
    mov di, [gfx_roff]
    call .col
    mov cx, [gfx_rspan]
    or cx, cx
%ifdef COLD_SLIDE
    jz gfx_fill_gray_raw_v.reset
%else
    jz .reset
%endif
    mov ax, [vga_m8r]           ; right edge column
    out dx, ax
    mov di, [gfx_roff]
    add di, cx
    call .col
    dec cx                      ; interior bytes per row
%ifdef COLD_SLIDE
    jz gfx_fill_gray_raw_v.reset
%else
    jz .reset
%endif
    mov ax, 0xFF08              ; full bytes: latches irrelevant
    out dx, ax
    mov di, [gfx_roff]
    inc di
    mov si, [gfx_rrows]
    mov dx, cx                  ; DX = the count, which the rep destroys; BX is
    mov bx, [gfx_ry1]            ; the pattern row and BP is not ours to spend,
    and bx, 7                   ; so the row start is unwound (SPEC.md 5.7.1)
.irow:
    mov al, [gfx_patbuf+bx]
    mov cx, dx
    rep stosb
    sub di, dx
    add di, ROW_BYTES
    inc bx
    and bx, 7
    dec si
    jnz .irow
%ifdef COLD_SLIDE                ; ...and out through gfx_fill_gray's OWN
    jmp short gfx_fill_gray_raw_v.reset ; teardown: the same eleven bytes as
                                ; vga_solid_rect's (vga_gc_reset, then the
                                ; seven pops of this frame) and, on the rung,
                                ; the one in a rel8's reach - the two `jz`
                                ; above and the `jc` at the top go straight
                                ; there, where each was a short jump to a
                                ; three-byte `jmp` stub here (two stubs, 6
                                ; bytes, for this 2 - kernel size pass 21, and
                                ; 15 clocks off each early exit). Without the
                                ; rung (kern_mega) the bodies are .text's and
                                ; the reach is not there, so the stubs stay
%else
.reset:                         ; ...the same teardown through a stub (its
    jmp gfx_fill_gray_raw_v.reset ; `.done` twin went: the `jc` above reaches
%endif                          ; gray's own on this build too)

; ...and ONE masked edge column of [gfx_rrows] rows at ES:DI, the Bit Mask
; already set - the left and the right were this loop written out twice (size
; pass 10). A near call and ret twice a FILL, never per row: this is the rare
; fill (the Task Manager's map, files.inc's one band), and gfx_fill_gray, the
; common one, keeps its columns inline. Clobbers AH, BX, SI, DI; CX and DX
; survive, which is what the caller's span test and its port need
.col:
    mov si, [gfx_rrows]
    mov bx, [gfx_ry1]
    and bx, 7
.crow:
    mov ah, [gfx_patbuf+bx]     ; row byte first: the masked write must
    xchg [es:di], ah            ; follow the latch load immediately
    inc bx
    and bx, 7
    add di, ROW_BYTES
    dec si
    jnz .crow
    ret
section .text
%endif

; -----------------------------------------------------------------------------
; gfx_xor_rect - 1px outline rectangle, XOR 0Fh (drag outline)
;
; Self-inverting: drawing it twice restores the screen. Each edge pixel is
; touched exactly once - the verticals skip the corner rows, and degenerate
; rects (x1=x2 and/or y1=y2) collapse to a single line/pixel rather than
; XORing anything twice.
; in:       AX = x1, BX = y1, CX = x2, DX = y2  (x1<=x2, y1<=y2)
; out:      -
; clobbers: flags
; -----------------------------------------------------------------------------
gfx_xor_rect:
    CLIPQ                        ; clipped background draw? (SPEC.md 11.3)
    jne gfx_xor_rect_clip       ; an OUTLINE is not the intersection of its
                                ; bounding rect with anything - clipping it
                                ; that way would draw edges through the
                                ; middle of it, so it decomposes first
                                ; (...and each strip meets GFXCLIP, whose
                                ; clipped branch owes no hide: wm_clip_set
                                ; already asked cur_lazyck - 7.1.4)
                                ; UNCLIPPED, it FALLS INTO the VRAM entry's
                                ; own hide (7.1.4/7.1.5): it was its own
                                ; `call cur_unlazy` and a `jmp short` over
                                ; the identical call (size pass 10)
vga_xor_rect_vram:
    call cur_unlazy              ; the drag outline bypasses the clip
                                ; (SPEC.md 11.3): 7.1.4. VRAM body under its
                                ; own name, which the transient overlays call
                                ; direct - so it owes the hide on its own
                                ; account

; SPEC.md 39.14.6: THE DISPLAY HOOK GOES ABOVE THE [vid_mono] DISPATCH, and
; the reason is the same one SPEC.md 11.3 gives for the clip hook - except
; that here getting it the wrong way round does not merely fail to draw.
; `[vid_mono]` is not a property of the MACHINE on a two-card desktop, it is a
; property of the display the renderer is pointed at, and only GFXDENTER
; points it. Tested first, it answers about whichever display the LAST
; primitive happened to leave current (39.14.3 deliberately does not restore
; one), so a rect on the VGA dispatched while the Hercules was still active
; chose the SOFTWARE renderer - and then GFXDENTER switched the live block to
; the VGA underneath it, where [vid_rseg] is 0. sw_col then wrote through
; ES:DI = 0960:8FC1, which is COLD_SEG:45C1: the file manager's own code.
; Measured, one click on a Disk window with a straddling window over it left
; 34 differing runs in .cold at a stride of 80 - a scan line - and what it
; overwrote next ran: a `call far` became `cbw`, DS went to 0, fm_layout's
; stores landed 0x600 low across ui_rebootq, and the machine rebooted or
; froze (docs/plans/completed/DUAL-DISPLAY-VGA.md 8(11), docs/FIELD-NOTES.md).
;
; It is whole-shape rather than split, for gfx_blit4's reason: an outline is
; not the intersection of its bounding rect with anything (see the clipped
; path below), and the four strips it decomposes into - either renderer's -
; are already inside the nest by the time they are drawn. The frame is OUT
; HERE, where gfx_line and gfx_scroll keep theirs: the hook translates AX/BX
; and GFXDORG CX/DX and nothing puts them back (39.14.2), so without it a
; primitive whose contract is `out: -` answers DISPLAY-LOCAL coordinates.
gfx_xor_rect_d:
    push ax
    push bx
    push cx
    push dx
    push bp
    mov bp, gfx_xor_fill_raw    ; already inside the display hook and past the
                                ; clip, so the strips take the RAW entry
    GFXDENTERR
    call gfx_xor_strips
    GFXDLEAVE
.pops:                          ; (softgfx.inc's sw_xfer leaves through here:
    pop bp                      ; the same five registers, once a save or a
    jmp kret_dx                 ; restore rather than once a primitive). The
                                ; ladder's DX rung pops the other four
                                ; (kernel size pass 17, -2: once an outline,
                                ; a save or a restore, ~15 clocks)

; -----------------------------------------------------------------------------
; gfx_xor_strips - AN OUTLINE AS FOUR FILLED STRIPS, once (SPEC.md 5)
; in:       AX = x1, BX = y1, CX = x2, DX = y2; BP = the FILL to draw each
;           strip with
; out:      -
; clobbers: flags. Every register including BP comes back the caller's.
;
; This decomposition was written out THREE times - here, in gfx_xor_rect_raw
; (VGA, through hand-rolled vga_xor_hline and vga_vline_core, all three now
; deleted), and in softgfx.inc's sw_xor_rect (deleted with them). gfx_frame was a FOURTH of the same rectangle with
; overlapping corners, which in replace mode draws the identical pixels: the
; top and bottom strips are full width, so they cover the corners the
; verticals used to draw twice. The degenerate cases are the same three tests
; in all four.
;
; Each pixel is touched exactly ONCE, which is what keeps the XOR forms
; self-inverting.
;
; BP CARRIES THE FILL, and it survives every callee: gfx_fill and gfx_xor_fill
; document "clobbers: flags";
; vga_solid_rect names no BP at all; gfx_clip_run, gfx_disp_run,
; gfx_rect_setup and vga_gc_reset name none either (and the inline GC arms
; that replaced vga_set_color and vga_set_xor touch AX/DX only); sw_rect
; brackets push bp/pop bp around sw_plane_op, whose own header declares it
; clobbers BP; and cur_unlazy's cursor_hide pushes it.
; gfx_fill_pat_raw's "BP is not ours to spend" is the same invariant from the
; other side.
;
; The three heads: gfx_xor_rect_d passes gfx_xor_fill_raw (already hooked and
; past the clip), gfx_xor_rect's clipped arm passes the PUBLIC gfx_xor_fill so
; each strip meets GFXCLIP itself (SPEC.md 11.3 - an OUTLINE is not the
; intersection of its bounding rect with anything), and gfx_frame passes
; gfx_fill.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; gfx_frame - 1px outline rectangle in [gfx_color]
; in:       AX = x1, BX = y1, CX = x2, DX = y2  (x1<=x2, y1<=y2)
; out:      -
; clobbers: flags
;
; The THIRD head, and the clipped one below shares ITS tail (size pass 10: it
; was the same five instructions a screen up the file). The frame FALLS
; THROUGH and the clipped XOR outline - the rare one - pays the jump: the
; other way round measured +0.19% on gfxbench's VGA GFX_FRAME 64x64.
; -----------------------------------------------------------------------------
gfx_frame:
    push bp                     ; the SAME four strips gfx_xor_rect draws, and
    mov bp, gfx_fill            ; the same pixels this drew with two hlines and
%ifdef KHP_FRAME
                                ; two vlines: the strips' top and bottom are
                                ; full width, so they cover the corners the
                                ; verticals used to draw twice
%ifndef GFXAUDIT
    ; --- GFXCLIP's QUESTIONS ASKED ONCE A FRAME, not once a strip (kernel
    ; hot-paths pass 1, gfxcall-3). The unclipped head of gfx_fill is CLIPQ,
    ; the cursor hide and GFXDISP's display count, ~245 clocks on the target,
    ; and the four strips asked all three four times over a state none of
    ; them can change: a strip writes no region, no hole and no display, and
    ; a spent hide stays spent. So an unclipped frame on one display asks
    ; here and hands the strips the RAW body below GFXDISP - exactly where
    ; gfx_fill's own unclipped path lands. A region (or the open dock's
    ; hole, which CLIPQ arms as one) or a second display keeps the public
    ; entry per strip, which is the old path to the instruction: the clip
    ; is per rect and a strip can straddle a seam, so neither can be asked
    ; for the outline as a whole. GFXAUDIT keeps the old path too, so its
    ; counts stay per primitive.
    CLIPQ
    jne .go
%ifdef KERN_BIG
    cmp byte [vid_ndisp], 1
    ja .go
%endif
    CURUNLAZY
    mov bp, gfx_fill_raw
%endif
.go:
    call gfx_xor_strips
    pop bp
    ret
%ifdef KERN_BIG
%ifndef GFXAUDIT
    nop                         ; PARITY, never executed: the head above is
%endif                          ; odd on kern_big, and every hot routine after
%endif                          ; it keeps its measured parity
%else
.go:                            ; two vlines: the strips' top and bottom are
    call gfx_xor_strips         ; full width, so they cover the corners the
    pop bp                      ; verticals used to draw twice. Four calls
    ret                         ; either way, and gfx_fill is one wrapper
                                ; frame shallower than gfx_hline/gfx_vline
%endif

gfx_xor_rect_clip:              ; the clipped head: each strip meets GFXCLIP
    push bp
    mov bp, gfx_xor_fill
    jmp short gfx_frame.go

gfx_xor_strips:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov si, bx                  ; SI = y1, DI = y2
    mov di, dx
    mov dx, si
    call bp                     ; top row
    cmp di, si
    je .out                     ; y1 = y2: one line, done
    mov bx, di
    mov dx, di
    call bp                     ; bottom row
    mov bx, si                  ; verticals span y1+1 .. y2-1
    inc bx
    mov dx, di
    dec dx
    cmp dx, bx
    jl .out                     ; only two rows: no vertical part
    push cx
    mov cx, ax
    call bp                     ; left column
    pop cx
    cmp cx, ax
    je .out                     ; x1 = x2: one column, done
    mov ax, cx
    call bp                     ; right column
.out:
    jmp kret_di

; -----------------------------------------------------------------------------
; gfx_xor_fill - filled rectangle, XOR 0Fh (menu highlight)
;
; Every byte read-before-write; no rep stosb anywhere (SPEC.md 5).
; in:       AX = x1, BX = y1, CX = x2, DX = y2
; out:      -
; clobbers: flags
; -----------------------------------------------------------------------------
    GFXCLIP_ARM gfx_xor_fill
    GFXCLIP gfx_xor_fill
gfx_xor_fill_d:
    GFXDISP gfx_xor_fill_raw
gfx_xor_fill_raw:
%ifndef GFX_VGA
    jmp sw_xor_fill
vga_xor_fill_vram:              ; ...and this one keeps its cur_unlazy: it is
    call cur_unlazy             ; entered DIRECTLY by menu.inc and kernel.asm's
    jmp sw_xor_fill             ; thunk, which have not hidden the arrow (7.1.4)
%else
    cmp byte [vid_mono], 0      ; 1bpp? then the software renderer IS
    jne sw_xor_fill
    push ax
    mov al, 0x0F                ; every XOR fill but the menu's inverts
    jmp short vga_xor_fill_vram.arm
vga_xor_fill_vram:
    push ax
%ifdef OS88_THEME
    mov al, [menu_xorm]         ; ...and the open menu's bar is XORed with
%else                           ; its theme's mask (SPEC.md 76.14.14), taken
    mov al, 0x0F                ; once at the drop so on and off agree
%endif
.arm:
    call cur_unlazy              ; ...and the menu highlights with it. VRAM
                                ; body under its own name (see
                                ; vga_xor_rect_vram). The re-test below is
                                ; NOT redundant: this label is entered
                                ; directly by menu.inc, so it owes its own
                                ; adapter check
    VXMONO .sw                  ; ...whose flags vga_solid_rect's VIDEXTF
    mov [vga_xorm], al          ; reads: the MASK, never 0 - the body is
    pop ax                      ; gfx_fill_raw's, which is the same 155 bytes
    jmp vga_solid_rect          ; with two differences
.sw:
    pop ax                      ; 1bpp inverts: there is no colour to XOR in
    jmp sw_xor_fill
%endif

; -----------------------------------------------------------------------------
; gfx_save - copy a screen region to a buffer, plane by plane
;
; x1 is rounded down and x2 up to byte boundaries internally. Buffer layout:
; all plane-0 rows, then plane 1, plane 2, plane 3 (rows top to bottom,
; ((x2/8)-(x1/8)+1) bytes each). Uses Read Map Select (GC4) per plane.
; in:       AX = x1, BX = y1, CX = x2, DX = y2, ES:DI = buffer
; out:      DI advanced past the data (unchanged if the clipped rect is
;           empty); ES preserved
; clobbers: flags
;
; Dispatches to sw_save on a 1bpp adapter (SPEC.md 39.5). vga_save_vram is
%ifdef KHP_VGASAVE
; the VRAM body under its own name. The mouse cursor called it directly out of
; IRQ4 until kernel hot-paths pass 1 gave the planar pointer its own walks
; (mouse.inc's cur_saveu/cur_restoreu); gfx_save is its only caller now.
%else
; the VRAM body under its own name: the mouse cursor's save-under calls it
; directly, without cur_unlazy.
%endif
; -----------------------------------------------------------------------------
gfx_save:
    GFXAUDIT_HOOK
    call cur_unlazy              ; the menu save-under READS the screen, so
                                ; the arrow must not be in what it banks
%ifdef GFXAUDIT
    cmp byte [cur_level], 0     ; ...AND THAT IS AN INVARIANT, not a hope
    jl gfx_bank_ok              ; (SPEC.md 11.101.2): the line above only
    inc word [gfx_aud_bank]     ; spends a hide a LOCK HOLD promised, so an
gfx_bank_ok:                    ; unlocked caller banks the arrow and nothing
%endif                          ; says so until the cache is used
    push ax                     ; the rect is banked around the hook, which
    push bx                     ; translates it and never puts it back - DI is
    push cx                     ; NOT, because DI advancing is this routine's
    push dx                     ; documented answer
    GFXDENTERR                  ; ...and it reads it off ONE CARD (SPEC.md
                                ; 39.14.8): a save is pixels, and pixels live
    call vga_save_vram          ; on a card rather than in a coordinate space,
gfx_sr_tail:                    ; (gfx_restore's tail too - size pass 10)
    GFXDLEAVE                   ; so this is whole-shape like gfx_scroll and
%ifdef GFX_VGA                  ; (a planar kernel's alone: kern_small has no
    mov word [vga_pn], VGA_PN_FOUR ; plane to arm, and nothing there reads the
%endif                          ; pair - kernel size pass 13) ...and a
                                ; ONE-PLANE arm is spent (11.96.17)
    jmp kret_dx                 ; NOT split like a blit's runs. The caller owes
                                ; the straddle test - wm_su_take asks
                                ; vid_span_one - because a cut save and a cut
                                ; restore agree with each other and leave the
                                ; rest of the rect stale.
                                ;
%ifdef KHP_VGASAVE
                                ; BELOW the hook: the body was once reached
                                ; directly by the CURSOR out of IRQ4, which
                                ; must not take it (39.15.2). The pointer has
                                ; its own walks since kernel hot-paths pass 1,
                                ; and the hook stays out here regardless.
%else
                                ; BELOW the hook and reached directly by the
                                ; CURSOR out of IRQ4, which must not take it:
                                ; the arrow brackets itself (39.15.2), and a
                                ; hook here would translate a rect that
                                ; cur_geom has already resolved.
%endif
%ifndef GFX_VGA
    NOVGA_ARM vga_save_vram, sw_save
%else                           ; renderer is not a branch - it is the
vga_save_vram:                              ; only renderer gfx_save has
    VIDEXTM VX_SAVE, sw_save    ; on mono the framebuffer IS the renderer's
                                ; (without KHP_VGASAVE this is also the
                                ; cursor's save-under, from inside IRQ4)
                                ; target, so one "plane" of sw_xfer is it
                                ; ...and a packed display's save is the
                                ; driver's, in [vga_pn]'s terms (SPEC.md 120.4)
%ifdef COLD_SLIDE
    jmp vga_save_vram_v    ; the body is the VGA rung's (MOVABLE-COLD-PLAN
section .vga                    ; 2): VIDEXTM above is its door, and on a
vga_save_vram_v:         ; machine with neither card never falls here
%endif
    push ax
    push bx
    push cx
    push dx
    push si
    push bp
    call gfx_rect_setup
    jc .done
    mov bl, [vga_pn]            ; BL = the planes the caller armed, BH = this
    xor bh, bh                  ; one: a register pair where a .bss byte was
.plane:                         ; three memory operands a plane (size pass 9)
    mov dx, VGA_GC
    mov ah, bh
    mov al, 4                   ; GC4: Read Map Select
    out dx, ax
    mov si, [gfx_roff]
    mov dx, [gfx_rrows]
    mov bp, [gfx_rspan]
    inc bp                      ; bp = bytes per row
%ifdef KHP_VGASAVE
    mov ax, ROW_BYTES           ; AX = the VRAM step past them, ONCE a plane:
    sub ax, bp                  ; it was an add and a sub every row
%endif
    push ds
%ifdef KHP_VGASAVE
    VSEG cx, VGA_SEG
    mov ds, cx                  ; movs source = VRAM
    ; --- WORDS, and two loops chosen once a plane (kernel hot-paths pass 1,
    ; SPEC.md 5.8.1). `rep movsw` is 25 clocks a word on an 8088 against
    ; `rep movsb`'s 17 a byte, and a read in read mode 0 loads the latches
    ; and answers the Read Map's plane whatever its width. Splitting the odd
    ; byte off by LOOP rather than by a per-row `jnc` is what makes the word
    ; form win at every width. The buffer DI advances contiguously as it
    ; always did
    shr bp, 1                   ; BP = words a row, CF = an odd byte as well
    jc .odd
.even:
%else
    VSEG ax, VGA_SEG
    mov ds, ax                  ; movsb source = VRAM
.row:
%endif
    mov cx, bp
%ifdef KHP_VGASAVE
    rep movsw
    add si, ax
%else
    rep movsb                   ; buffer DI advances contiguously
    add si, ROW_BYTES
    sub si, bp
%endif
    dec dx
%ifdef KHP_VGASAVE
    jnz .even
    jmp short .pend
.odd:
    mov cx, bp
    rep movsw                   ; (no words at all for a one-byte row: the
    movsb                       ; rep then runs no iteration)
    add si, ax
    dec dx
    jnz .odd
.pend:
%else
    jnz .row
%endif
    pop ds
    inc bh
    cmp bh, bl                  ; ...as many planes as the caller armed
    jb .plane
    mov dx, VGA_GC
    mov ax, 0x0004              ; GC4 back to plane 0 (default)
    out dx, ax
.done:
    pop bp
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
section .text
%endif

; -----------------------------------------------------------------------------
; --- the SUB-RECT restore (SPEC.md 5.8) --------------------------------------
;
; Three words that make gfx_restore put back PART of a buffer instead of all of
; it. They are in .text with real initialisers, not .bss: `-f bin` zeroes
%ifdef KHP_VGASAVE
; nothing, and the first restore can come long before anything arms these
; (the cur_sptr trap, SPEC.md 7.1.2: the cursor's restore was that first one
; until kernel hot-paths pass 1 gave the planar pointer its own walks, and
; softgfx.inc's sw_xfer still reads them on every mono restore).
%else
; nothing, and the mouse cursor reaches vga_restore_vram on the machine's first
; pointer move, long before anything arms these (the cur_sptr trap, SPEC.md
; 7.1.2).
%endif
;
; ALL THREE ARE 0 AT REST, which is what makes the whole feature additive: the
; two restore bodies read them unconditionally and a zero skip is the walk they
%ifdef KHP_VGASAVE
; had, so the menu save-under is byte-identical.
%else
; had, so the cursor's own path and the menu save-under are byte-identical.
%endif
; --- SPEC.md 11.96.17's ONE-PLANE save and restore --------------------------
;
; A window whose content is only colour 0 and colour 15 has four IDENTICAL
; planes, so one plane is the whole of it. Reading it back is one pass of GC4
; = 0 instead of four; putting it back is one pass with SEQ2 Map Mask = 0Fh,
; because with Set/Reset disabled that lands one CPU byte in all four planes -
; the resting framebuffer state gfx_blit1's default pen already ships on
; (SPEC.md 5.4.2.2). A quarter of the buffer and a quarter of the writes.
;
; 4 and 1 AT REST, which is gfx_sub_*'s discipline below and for its reason:
; the two bodies read them unconditionally and the resting pair IS the walk
%ifdef KHP_VGASAVE
; they had. gfx_save and gfx_restore put them back, so an arm is good for
; exactly ONE call.
%else
; they had, so the cursor's own path is byte-identical. gfx_save and
; gfx_restore put them back, so an arm is good for exactly ONE call.
%endif
;
%ifdef KHP_VGASAVE
; THE POINTER CANNOT MEET AN ARM ANY MORE. cur_saveu and cur_restoreu used to
; reach vga_save_vram and vga_restore_vram DIRECTLY out of IRQ4, below the
; disarm, and had to bank and clear the pair themselves (SPEC.md 11.96.17).
; Since kernel hot-paths pass 1 the planar pointer has its own walks, which
; read neither [vga_pn] nor [gfx_sub_*] - so neither a one-plane arm nor an
; armed sub-rect can be consumed by a mouse packet landing between the arm
; and the gfx_restore it was meant for.
%else
; THAT IS NOT WHAT KEEPS IT OFF THE POINTER, and this comment said it was.
; cur_saveu and cur_restoreu reach vga_save_vram and vga_restore_vram DIRECTLY
; out of IRQ4 - and gfx_save and gfx_restore call cur_unlazy at their TOP,
; above their own disarm, so the arrow was hidden and put back with a live
; one-plane arm every time a window that promised OSAPI_SAVEU_1BPP was banked.
; The pair is banked and cleared by those two routines now, at the one point
; both cursor paths pass through (SPEC.md 11.96.17).
%endif
;
; The restore's loop needs no terminator of its own: seeded with 0Fh it does
; one pass and `add al, al` gives 1Eh, which fails `cmp al, 0x10`.
%ifdef GFX_VGA                  ; ...ALL OF IT a planar kernel's: kern_small's
                                ; only readers were the VGA save and restore
                                ; bodies and the planar cursor, none of which
                                ; it assembles (kernel size pass 13)
vga_pn      db 4                ; planes a SAVE walks: 4, or 1 for one plane
vga_pm      db 1                ; ...and the Map Mask a RESTORE starts on: the
                                ; single-plane bit 1, or 0Fh to broadcast
%if vga_pm - vga_pn != 1
%ifdef KHP_VGASAVE
  %error "vga_pn/vga_pm must stay adjacent, pn first: gfx_1bpp_on and the save and restore tail store the pair as one word"
%else
  %error "vga_pn/vga_pm must stay adjacent, pn first: gfx_1bpp_on/off store the pair as one word, and cur_saveu/cur_restoreu bank it with push/pop word"
%endif
%endif

; gfx_1bpp_on - arm the next gfx_save/gfx_restore for ONE plane. Preserves
; every register and the flags: ONE word store, the pair being adjacent (the
; %error above). Its inverse, gfx_1bpp_off, had one caller - gfx_sr_tail - and
; is that store written there since kernel size pass 17 (-4), as cur_rect
; already wrote it
gfx_1bpp_on:
    mov word [vga_pn], 0x0F01
    ret
VGA_PN_FOUR equ 0x0104          ; [vga_pn] = 4 planes, [vga_pm] = Map Mask 1 -
                                ; also stored inline by mouse.inc's cur_rect
%endif
                                ; (kern_small's PARITY `db 0` of kernel size
                                ; pass 13 stood here - the pair and
                                ; gfx_1bpp_on/off above being an odd 19 there
                                ; - and went in kernel size pass 21 with the
                                ; 3-byte `cmp si, 0` kern_small kept in
                                ; gfx_scroll below for the same reason: two
                                ; odd bytes, so the software renderer and
                                ; font_char keep their parity, and what lies
                                ; between - these three words to gfx_scroll's
                                ; head - is at an odd shift on a build whose
                                ; machine has an 8-bit bus)
gfx_sub_st  dw 0                ; buffer offset of the sub-rect's first byte
gfx_sub_rs  dw 0                ; ...bytes to step the BUFFER past each row
gfx_sub_ps  dw 0                ; ...and past each plane

; -----------------------------------------------------------------------------
; gfx_sub_arm - arm the next gfx_restore to put back only part of its buffer
; in:  AX = x1, BX = y1, CX = x2, DX = y2 - the sub-rect wanted; SI -> the four
;      words (x1, y1, x2, y2) the buffer was SAVED over
; out: CF = 0, armed; CF = 1 = refused and nothing armed, so the caller's
;      gfx_restore puts the whole buffer back - which is always correct, only
;      dearer. Preserves every register.
;
; gfx_save's buffer is plane-major, `full_row` bytes per row, x1 rounded down
; and x2 up (SPEC.md 5), so a sub-rect is three numbers: where its first byte
; is, how far past the end of each row its next row starts, and the same past
; each plane. The SCREEN side needs nothing at all - gfx_rect_setup recomputes
; the geometry from whatever rect it is handed, so the caller passes the
; sub-rect and it lands in the right place.
;
; IT REFUSES RATHER THAN CLAMPS a sub-rect that is not inside the saved one:
; clamping would silently restore something the caller did not ask for, and
; every refusal has a correct fallback one branch away.
; -----------------------------------------------------------------------------
gfx_sub_arm:
    call kent_bp                ; = push ax/bx/cx/dx/si/di/bp: per restore,
                                ; never per row (kernel size pass 20, -4)
    cmp ax, [si]                ; inside the saved rect on all four sides, or
    jl .no                      ; the arithmetic below indexes outside the
    cmp bx, [si+2]              ; buffer - which is a claim of a few KB, so it
    jl .no                      ; would be somebody else's memory
    cmp cx, [si+4]
    jg .no
    cmp dx, [si+6]
    jg .no
    cmp ax, cx                  ; ...and not degenerate
    jg .no
    cmp bx, dx
    jg .no

    ; EVERY TERM IS DERIVED IN REGISTERS (size pass 10), and the rows FIRST
    ; (kernel size pass 20, -13 with the bank above): the rows need no shift,
    ; so BX and DX are spent on them before CL becomes the count (an 8086
    ; shifts by 1 or by CL), and nothing is parked on the stack.
    sub bx, [si+2]              ; BX = the sub-rect's first row as an offset
                                ; into the buffer
    neg dx                      ; DX = the saved rows this rect does NOT
    add dx, [si+6]              ; cover: (S2.y2 - y2) + (y1 - S2.y1), which is
    add dx, bx                  ; the saved height less sub_rows
    mov bp, cx                  ; BP = S.x2, so CL is free for the count
    mov cl, 3
    shr ax, cl                  ; AX = S.x1's byte column
    shr bp, cl
    sub bp, ax                  ; BP = sub_row - 1, the bytes moved per row
    mov di, [si+4]              ; DI = full_row - 1, the buffer's bytes per
    shr di, cl                  ; row; SI = the saved rect's own left byte
    mov si, [si]                ; column
    shr si, cl
    sub ax, si                  ; AX = the sub-rect's byte column within a
    sub di, si                  ; buffer row
    xchg ax, si                 ; (SI = it)
    mov ax, di                  ; row_skip: what the row loop must step past
    sub ax, bp                  ; after each rep movsb - full_row - sub_row,
    mov [gfx_sub_rs], ax        ; which the two "- 1"s leave alone
    inc di                      ; DI = full_row
    xchg ax, dx                 ; plane_skip: the uncovered rows, one whole
    mul di                      ; buffer row each
    mov [gfx_sub_ps], ax
    xchg ax, bx                 ; start = the first row x full_row + the
    mul di                      ; column. No overflow to worry about: wm_su_kb
    add ax, si                  ; has already refused a buffer bigger than one
    mov [gfx_sub_st], ax        ; segment, so every offset in it fits a word
    CLC_OR_STC .no              ; (kernel size pass 15: its one caller reads
.out:                           ; CF alone)
    jmp kret_bp

; -----------------------------------------------------------------------------
; gfx_sub_off - back to restoring whole buffers
; Called by both restore bodies on their way out, so a caller CANNOT leave one
; armed: the safe value is the one a forgetful caller inherits, which is
; wm_dmg_dk's rule (SPEC.md 11.91). Clobbers AX and the flags, which both
; callers have already finished with: each pops AX straight after - the VGA
; body's own run, softgfx.inc's sw_xfer through gfx_xor_rect_d.pops - so the
; bank it carried was dead (kernel hot-paths pass 1, size: -2, ~27 clocks a
; restore faster).
; -----------------------------------------------------------------------------
gfx_sub_off:
    xor ax, ax
    mov [gfx_sub_st], ax
    mov [gfx_sub_rs], ax
    mov [gfx_sub_ps], ax
    ret

; -----------------------------------------------------------------------------
; gfx_restore - write a gfx_save buffer back to the screen
;
; Same rounding and buffer layout as gfx_save. Writes through the Sequencer
; Map Mask one plane at a time with Set/Reset off and Bit Mask FF, so the
; CPU bytes land verbatim and the latches are irrelevant.
; in:       AX = x1, BX = y1, CX = x2, DX = y2, ES:SI = buffer
; out:      SI advanced past the data (unchanged if the clipped rect is
;           empty); ES preserved
; clobbers: flags
;
; Dispatches to sw_restore on a 1bpp adapter (SPEC.md 39.5);
%ifdef KHP_VGASAVE
; vga_restore_vram is the VRAM body under its own name, gfx_restore its only
; caller (see gfx_save).
%else
; vga_restore_vram is the VRAM body for the cursor path (see gfx_save).
%endif
; -----------------------------------------------------------------------------
gfx_restore:
    GFXAUDIT_HOOK
    call cur_unlazy              ; ...and writes it back, unclipped
    push ax                     ; same frame as gfx_save's, and SI is outside
    push bx                     ; it for the same reason: SI advancing is what
    push cx                     ; this routine answers
    push dx
    GFXDENTERR                  ; ...onto the card it came off (SPEC.md
                                ; 39.14.8) - gfx_save's twin, and it has to be
    call vga_restore_vram       ; the same hook or a rect banked on one display
    jmp gfx_sr_tail             ; could be put back on the other - and the
                                ; leave, the ONE-PLANE arm spent (11.96.17)
                                ; and the four pops are gfx_save's, word for
                                ; word: one taken jump a restore (size pass 10)
%ifndef GFX_VGA
    NOVGA_ARM vga_restore_vram, sw_restore
%else                           ; renderer is not a branch - it is the
vga_restore_vram:                              ; only renderer gfx_restore has
    VIDEXTM VX_RESTORE, sw_restore ; see vga_save_vram
                                ; ...and the driver's, [gfx_sub_*] honoured
%ifdef COLD_SLIDE
    jmp vga_restore_vram_v ; the body is the VGA rung's (MOVABLE-COLD-PLAN
section .vga                    ; 2): VIDEXTM above is its door, and on a
vga_restore_vram_v:      ; machine with neither card never falls here
%endif
    push ax
    push bx
    push cx
    push dx
    push di
    push bp
    call gfx_rect_setup
    jc .done
    add si, [gfx_sub_st]        ; the SUB-RECT restore (SPEC.md 5.8), and 0 at
                                ; rest: DS is still KERNEL_SEG out here, so
                                ; this one needs no override
    mov bl, [vga_pm]            ; plane mask bit, 1/2/4/8 - or 0Fh, which is
                                ; ONE pass into all four (SPEC.md 11.96.17).
                                ; In BL, which nothing below touches, and not
                                ; in a .bss byte (size pass 9)
.plane:
    mov dx, VGA_SEQ
    mov ah, bl
    mov al, 2                   ; SEQ2: Map Mask = this plane only
    out dx, ax
%ifdef KHP_VGASAVE
    push bx                     ; the plane bit rides the stack for the rows:
    mov di, [gfx_roff]          ; every register is spent in them
%else
    mov di, [gfx_roff]
%endif
    mov dx, [gfx_rrows]
%ifdef KHP_VGASAVE
    mov bx, [gfx_rspan]
    inc bx                      ; BX = bytes per row
    mov ax, ROW_BYTES           ; AX = the VRAM step past them, and BP the
    sub ax, bx                  ; BUFFER's - 0 but for a sub-rect (SPEC.md
    mov bp, [gfx_sub_rs]        ; 5.8) - both ONCE a plane, read while DS is
    push ds                     ; still KERNEL_SEG: they were an add, a sub
    push es                     ; and a CS-overridden memory add every row
%else
    mov bp, [gfx_rspan]
    inc bp                      ; bp = bytes per row
    push ds
%endif
    push es
%ifdef KHP_VGASAVE
    pop ds                      ; movs source = caller's buffer
    VSEG cx, VGA_SEG
    mov es, cx                  ; movs dest = VRAM
    ; --- WORDS, two loops chosen once a plane: vga_save_vram's shape and
    ; reason exactly (SPEC.md 5.8.1). With Set/Reset off and the Bit Mask FF
    ; a word write lands both CPU bytes verbatim through the Map Mask
    shr bx, 1                   ; BX = words a row, CF = an odd byte as well
    jc .odd
.even:
    mov cx, bx
    rep movsw
    add si, bp
    add di, ax
%else
    push es
    pop ds                      ; movsb source = caller's buffer
    VSEG ax, VGA_SEG
    mov es, ax                  ; movsb dest = VRAM
.row:
    mov cx, bp
    rep movsb
    add si, [cs:gfx_sub_rs]     ; CS: IS MANDATORY - DS is the BUFFER in here
    add di, ROW_BYTES
    sub di, bp
%endif
    dec dx
%ifdef KHP_VGASAVE
    jnz .even
    jmp short .pend
.odd:
    mov cx, bx
    rep movsw
    movsb
    add si, bp
    add di, ax
    dec dx
    jnz .odd
.pend:
%else
    jnz .row
%endif
    pop es
    pop ds
%ifdef KHP_VGASAVE
    pop bx
%endif
    add si, [gfx_sub_ps]        ; ...and past the rows this rect does not cover
                                ; (DS is KERNEL_SEG again by here)
    shl bl, 1                   ; next plane bit
    cmp bl, 0x10
    jb .plane
    mov dx, VGA_SEQ
    mov ax, 0x0F02              ; SEQ2: Map Mask back to all planes
    out dx, ax
.done:
    call gfx_sub_off            ; a sub-rect is ONE restore (SPEC.md 5.8)
    pop bp
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret
section .text
%endif

; -----------------------------------------------------------------------------
; gfx_pen_live / gfx_pen_dis / gfx_pen_cf - the enabled and disabled pens
;
; in:       gfx_pen_cf only: CF = 0 live, CF = 1 disabled - which is the shape
;           EVERY greying predicate in the tree already answers in, so a call
;           site is `call <ok-test>` then `call gfx_pen_cf` and nothing else
; out:      nothing
; clobbers: nothing (flags)
;
; SPEC.md 47 makes a disabled control two things at once - the CDGRAY pen and
; the [gfx_dis] flag - and these exist so no call site can set one without the
; other. That is not hypothetical tidiness: the bug this whole section came
; out of was a row whose LABEL was greyed and whose GLYPH was not, and "two
; halves of one control disagreeing" is the failure mode the flag would
; otherwise invite a second time.
;
; gfx_pen_live returns the pen to CBLACK, which is what every site in the tree
; wants back. A site that needs some other colour afterwards sets it itself -
; but it must still come through here, or the flag stays armed and the next
; string on this lock hold draws dithered.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; thm_bg / thm_ink - set the pen to the chrome's background / ink (SPEC.md 76)
; in:  -   out: [gfx_color]   clobbers: nothing (flags preserved)
;
; A near call is THREE bytes where `mov byte [gfx_color], CWHITE` is five, so
; the substitution pays for these two routines several times over. Flags are
; preserved because several chrome sites set the pen between a CF-setting call
; and the branch that reads it (wm_draw_title's wm_flush, SPEC.md 11.95.2).
; -----------------------------------------------------------------------------
%ifndef OS88_THEME              ; NO THEME HERE (SPEC.md 76.13): the pens keep
thm_bg:                         ; their names and become CONSTANTS, so every
    mov byte [gfx_color], CWHITE; chrome site in the kernel is untouched - and
    ret                         ; a 3-byte call is still shorter than the
thm_ink:                        ; 5-byte immediate store it replaced, so the
    mov byte [gfx_color], CBLACK; small build comes out AHEAD of the tree that
    ret                         ; never had a theme. Flags survive: neither
%else                           ; instruction writes any
thm_bg:                         ; ...and none of these do either: MOV, PUSH,
    push ax                     ; POP and JMP write no flag, so the pushf/popf
    mov al, [thm_bgc]           ; pair each of the four used to carry bought
    jmp short thm_pen           ; nothing. Four doors and one tail
thm_ink:
    push ax
    mov al, [thm_inkc]
    jmp short thm_pen

; ...and the ACTIVE TITLE BAR's pair (SPEC.md 76.12). Equal to the two above in
; both 1bpp themes, so a build that only ever had one pair draws the same
; pixels; under Color they are white-on-blue, which is the whole of what makes
; focus visible at a glance.
thm_tbg:
    push ax
    mov al, [thm_tbgc]
    jmp short thm_pen
thm_tink:
    push ax
    mov al, [thm_tinkc]
%ifdef KERN_BIG
    jmp short thm_pen

; wm_tpen_bg / wm_tpen_ink - a title bar's ground / ink (SPEC.md 76.12): the
; ACTIVE pair when DI is the front window BP, its INACTIVE pair when it is not
; (kernel/wm.inc says why). in: DI, BP; out: [gfx_color]; clobbers flags,
; as the routine it replaced did. Here and not in wm.inc (kernel size pass
; 13) so the focus test reaches the ACTIVE pen's own door, thm_tbg/thm_tink,
; with a short `je`, and the inactive pen is written inline: the two inactive
; doors thm_ibg/thm_iink had no other caller. Both arms are fewer clocks than
; the near `jmp` to a door each took from wm.inc.
wm_tpen_bg:
    cmp di, bp
    je thm_tbg
    push ax
    mov al, [thm_ibgc]
    jmp short thm_pen
wm_tpen_ink:
    cmp di, bp
    je thm_tink
    push ax
    mov al, [thm_iinkc]         ; ...and falls into thm_pen
%endif
thm_pen:
    mov [gfx_color], al
    pop ax
    ret
%endif

%ifndef OS88_THEME              ; ...and with no theme the ACTIVE pair IS the
thm_tbg     equ thm_bg          ; chrome pair, aliased rather than %ifdef'd at
thm_tink    equ thm_ink         ; each of wm_draw_title's six sites - which is
%endif                          ; where a divergence would rot (SPEC.md 76.13)

; thm_pair - AL = chrome ink, AH = chrome background, for font_run
; thm_rpair - the INVERSE pair (SPEC.md 59's toast strip)
; The three theme bytes are declared ADJACENT for this: [thm_bgc] read as a
; WORD is already the inverse pair, so thm_rpair is one instruction and
; thm_pair is that plus an xchg.
%ifndef OS88_THEME
thm_pair:
    mov ax, (CWHITE << 8) | CBLACK  ; AL = ink, AH = background
    ret
thm_rpair:
    mov ax, (CBLACK << 8) | CWHITE
    ret
%else
thm_pair:
    mov ax, [thm_bgc]
    xchg al, ah
    ret
thm_rpair:
    mov ax, [thm_bgc]
thm_ret:                        ; (thm_desk's `jnc` lands here, SPEC.md 136.5)
    ret
%endif

; thm_desk - lay the desktop's ground over AX,BX..CX,DX (SPEC.md 76.2)
; Bright is SPEC.md 26's 50% dither; Dark is solid black. gfx_fill_gray is a
; CLIPPED primitive and so is gfx_fill, so wm_dmg_gray's region arithmetic is
; unchanged either way. A wallpaper (SPEC.md 136.5) is laid in front of both.
; out (kern_big's builds): CF = 1 a wallpaper was laid, CF = 0 the theme's
;      ground - OSAPI_GFX_DESK's answer (SPEC.md 136.5.1); every register kept
%ifndef OS88_THEME             ; SPEC.md 26's dither is the only ground this
%define thm_desk gfx_fill_gray  ; build has, so thm_desk IS gfx_fill_gray and
%define cw_thm_desk cw_gfx_fill_gray    ; its far shim is that one's: no jmp
%else                           ; to reach it and no second shim (kernel.asm)
thm_desk:
%ifdef OS88_WALL                ; THE WALLPAPER'S DOOR (SPEC.md 136.5), and
    stc                         ; the whole of its resident drawing code:
wl_near:                        ; WALL.DRV's one slot, CF = 1 "lay the ground".
    call far [WLFP]             ; Unloaded it is mod_gone, CF = 1, and the
    cmc                         ; theme's ground follows. Loaded, the module
    jc thm_ret                  ; runs the kernel's own clip and display walks
                                ; with [gfx_cl_fn] / [gfx_dfn] = wl_near, so
                                ; each fragment re-enters it through the call
                                ; above and leaves through the `jc` - no second
                                ; door, no flag byte. The `cmc` is
                                ; OSAPI_GFX_DESK's answer (the lead's D4): CF =
                                ; 1 a wallpaper was laid, 0 the theme's ground
%endif
    push ax
    mov al, [thm_deskc]
    cmp al, THM_DITHER
    je .dither
    mov [gfx_color], al
    pop ax
%ifdef OS88_WALL
    call gfx_fill               ; (neither body promises a carry, and D4's
.clc:                           ; contract is CF = 0 here)
    clc
    ret
.dither:
    pop ax
    call gfx_fill_gray
    jmp short .clc
%else
    jmp gfx_fill
.dither:
    pop ax
    jmp gfx_fill_gray
%endif
%endif

%ifdef OS88_THEME
; thm_set and api_thm_set_x are .cold (SPEC.md 76.14.14.1), and
; textually AFTER gfx_blit1's cold block below, because gfx_blit1_x must stay
; the segment's first byte. NOTHING of the set path is left in .text: the
; cell at 0x046D jumps straight to the cold body (kernel size pass 13), and
; THMPAL.DRV's file name is staged by CTRL.DRV, the one code that loads it
; (kernel/ctrl.inc, cp_thmv_open)
                                ; (The `db 0x90` PARITY byte of kernel size
                                ; pass 13 that stood here went in kernel size
                                ; pass 21, paired with gfx_sp_next's odd 3
                                ; above: every .text routine after this point
                                ; - font_run, both mouse ISRs, sch_switch -
                                ; keeps its parity. What sits between the two,
                                ; gfx_sp_next's step down to thm_desk, is at
                                ; an odd shift: none of it is pinned)
%endif

; THESE TWO ARE CONTENT PENS AND THE THEME DOES NOT REACH THEM (SPEC.md 76.6).
; Every caller but one draws inside a WINDOW - the Control Panel's pages, the
; Standard File dialog, os88ui.inc's shared controls, and every package
; through OSAPI_GFX_PEN - and a window's content is white in both themes. The
; one caller that is chrome is the pull-down menu, and it has its own pair
; below rather than bending these: themed here, the Control Panel's radios
; and every package's greyed caption go white on white and vanish.
; -----------------------------------------------------------------------------
; OSAPI_GFX_BLIT1_PEN - set the pen the NEXT gfx_blit1 emits with (SPEC.md 5.4.2.2)
; in:       AL = ink (what a SET band bit becomes), AH = paper (a CLEAR one)
; out:      nothing
; clobbers: nothing (flags)
;
; Not an argument to gfx_blit1 because that call has no register left - every
; one of the nine carries geometry - and not a persistent setting because
; gfx_unlock clears it. A caller sets it inside the lock hold it draws in,
; which is the same lifetime gfx_pen_cf publishes for [gfx_dis].
;
; THE CELL IS THE ROUTINE (SPEC.md 20.3's inline cell): `mov [cs:gfx_b1ink],
; ax / retf`, one word store into the adjacent pair. The pen is kern_big's
; alone (the declarations at the top of this file say why), so kern_small's
; cell sets nothing. Only BAND=1 keeps a body, because its composer's
; polarity byte is a third store the five-byte cell has no room for: a
; PACKAGE's band is in screen polarity by SPEC.md 5.4.2.2, and only band.inc's
; composer sets that flag, and only for its own emit. The cell's near `jmp`
; lands here on the caller's FAR frame and with the CALLER's DS, so this ends
; in `retf` and reaches both bytes through CS.
; -----------------------------------------------------------------------------
%ifdef BANDCOMP
gfx_blit1_pen:
    mov [cs:gfx_b1ink], ax      ; AL = ink, AH = paper
    mov byte [cs:gfx_b1adp], 0
    retf
%endif

gfx_pen_cf:
    jc gfx_pen_dis
gfx_pen_live:
    mov word [gfx_color], CBLACK | (0 << 8)   ; ...and [gfx_dis] with it
    ret
gfx_pen_dis:
    mov byte [gfx_color], CDGRAY
    cmp byte [gfx_mono1], 0         ; ...AND CDGRAY IS COLOUR 8, which a
    je .grey                        ; one-plane cache cannot carry - so for a
    mov byte [gfx_color], CBLACK    ; window that declared two colours the pen
.grey:                              ; rounds the way a 1bpp adapter's already
                                    ; does (SPEC.md 11.96.17.1). It reaches
                                    ; the FRAME and every solid fill a greyed
                                    ; control draws.
                                    ;
                                    ; THIS WAS WITHDRAWN ONCE AND IS BACK. On
                                    ; its own it made a greyed caption
                                    ; pixel-identical to a live one, because
                                    ; font_char sends a VGA to its .vram path
                                    ; where there is no dither to carry 47
                                    ; rule 1's signal. What changed is
                                    ; os88ui_btn: its caption is an opaque RUN
                                    ; now wherever the interior is filled, and
                                    ; font_run lays the checkerboard on every
                                    ; adapter. The stipple carries the signal,
                                    ; so the colour no longer has to
    mov word [gfx_dis], 1 | (CBLACK << 8)   ; ...and [gfx_disink] with it:
    ret                             ; content is white in both themes, so a
                                    ; greyed caption stipples in black

; ...and the CHROME's pair, for menu_drop's items (SPEC.md 76.6). Same shape,
; same [gfx_dis] contract - only the two colours come from the theme, so on
; Bright they are byte-for-byte what the pair above does - which is why the
; unthemed build simply ALIASES them to it (SPEC.md 76.13).
%ifndef OS88_THEME
thm_pen_live    equ gfx_pen_live
thm_pen_dis     equ gfx_pen_dis
%else
thm_pen_live:                   ; the flag down, then thm_ink's own door for
    mov byte [gfx_dis], 0       ; the pen (kernel size pass 15: -4 against the
    jmp thm_ink                 ; one word store into the adjacent pair). MOV
                                ; and JMP write no flag, so neither routine
                                ; touches the caller's
thm_pen_dis:
    push ax
    mov ax, [thm_inkc]          ; CDGRAY on white is a legible grey and on
    mov [gfx_disink], al        ; black is very nearly nothing, so Dark takes
    mov al, ah                  ; CLGRAY. That is the VGA answer; on 1bpp the
    mov ah, 1                   ; flag buys a checkerboard and [gfx_disink]
    mov [gfx_color], ax         ; says what it is laid ON - this surface's own
    pop ax                      ; live ink, so black on Bright and white on
    ret                         ; Dark (SPEC.md 76.6.1). ONE load for the
                                ; pair: thm_disc is the byte after thm_inkc
                                ; (the %if below; kernel size pass 18, -1)
%if thm_disc - thm_inkc != 1
  %error "thm_pen_dis loads thm_inkc and thm_disc as one word"
%endif
%endif

; -----------------------------------------------------------------------------
; gfx_lock - acquire the drawing mutex, then PROMISE the hide (SPEC.md 7.1.4)
;
; Spins with task_yield while another task holds it, so background tasks
; keep running. Task-level only - never call from an ISR. Non-reentrant:
; re-acquiring from the holder deadlocks.
; in:       -
; out:      -
; clobbers: flags (IF = 1 on return)
; -----------------------------------------------------------------------------

gfx_lock:
.retry:
    cli
    cmp byte [gfx_lock_flag], 0
    je .free
    mov byte [gfx_lock_want], 1 ; SPEC.md 7.3: say so BEFORE the sti, inside
                                ; the cli window that read the flag - a store
                                ; after it can land behind the very unlock it
                                ; was meant to be seen by
.block:
    sti
%ifdef OS88_COMPACT
%ifndef NOPARKLK
    call inst_park_lk           ; BLOCKED HERE HOLDS NOTHING, if the package
%endif                          ; said so (SPEC.md 66.5.4) - which is what
%endif                          ; lets the compactor reach a DRAWING worker's
    call task_yield             ; claims at all. make HEAPPARKLK=0 is the A/B,
%ifdef OS88_COMPACT             ; and kern_small has no compactor to reach them
%ifndef NOPARKLK
    call inst_park_unlk
%endif
%endif
    jmp .retry

.free:                          ; the flag is clear - but SPEC.md 7.3 asks one
    push ax                     ; more question first. The save and the
    mov al, [sch_cur]           ; [sch_cur] read are .take's, made one step
    cmp byte [gfx_lock_want], 0 ; early and shared, so the fast path pays a
    je .take                    ; compare and a branch and nothing else
    cmp al, [gfx_lock_last]     ; somebody IS blocked. Am I the task that just
    jne .take                   ; let go? Then taking it again here IS the
    pop ax                      ; starvation: a worker that unlocks and
    mov byte [gfx_lock_want], 0 ; re-locks inside one slice wins every race
    jmp short .block            ; against a waiter that has to be SCHEDULED
                                ; before it can even look. The debt is one
                                ; scheduling window and it is spent HERE, so
                                ; the same task cannot starve a waiter twice
                                ; running
.take:
    mov [gfx_lock_last], al     ; AX is saved and AL = [sch_cur] already;
    mov ah, al                  ; this one outlives the hold (SPEC 7.3) - and
    mov al, 1                   ; the flag and the owner go in ONE word store
    mov [gfx_lock_flag], ax     ; (the pair is adjacent: toast_now's %error),
                                ; inside the cli window, so they can never
                                ; disagree (kernel size pass 17, -1)
    mov [cur_lazy], al          ; PROMISE the hide (SPEC.md 7.1.4) - AL is
                                ; the 1 just stored, and the promise now lands
                                ; inside the same cli window as the flag
                                ; (kernel size pass 20, -2 and 4 clocks)
    pop ax
    sti                         ; - the ISR
    CURLOG 'L'
    ret                         ; will not move the arrow while the flag is
                                ; set, so it is frozen where it is until
                                ; something is about to draw over it

; -----------------------------------------------------------------------------
; gfx_unlock - put the cursor back, then release the mutex (SPEC.md 7.1.4): a
;              show if the hide was spent, cur_lazyend's catch-up move if not
;
; Order is binding: cursor_show redraws at the latest mouse position while we
; still own the screen; only then may the ISR draw again.
;
; The clip region dies here too (SPEC.md 11.3 rule 1). Making it die with
; the lock hold is what stops a leaked region from silently truncating the
; next painter - and it is what keeps the drag outline and the menu
; highlights unclipped without any of them knowing the region exists. The
; DISPLAY CONTEXT dies with it, for the same reason (SPEC.md 39.14.3).
; in:       -
; out:      -
; clobbers: flags
; -----------------------------------------------------------------------------
gfx_unlock:
    CURLOG 'U'
    push ax                     ; ONE SAVE FOR THE WHOLE ROUTINE: AX = 0 is
                                ; the value half the stores below write, and
                                ; the two calls that used to bracket their
                                ; own push/pop (vid_ctx_act's AL, the clock's
                                ; banked shape) spend it under this one
%ifdef KERN_BIG
    cmp byte [dws_hold], 0      ; A HELD STREAM ENDS WITH THE HOLD (SPEC.md
    je .nohold                  ; 18.4.9): this is every way the user can reach
    cmp byte [sch_cur], 0       ; the drive, dsk_batch's own argument below. The
    jne .nohold                 ; UI task's unlock only - a worker's may not
    cmp word [dws_keep], 0x0101 ; (touch the disk, 20.6 rule 7.) A KEPT hold
    je .nohold                  ; inside a WAKE is the one that stays (SPEC.md
                                ; 18.4.9.3) - and a bank of its FAT edits, a
                                ; callback having hopped off its volume, has
                                ; cleared [dws_keep] (dws_hswap)
    call COLD_SEG:dwsf_commit   ; - and first,
.nohold:                        ; while the widget and the lock are still ours.
                                ; The [dws_hold] filter STAYS although
                                ; dws_commit tests the byte itself: without it
                                ; every UI-task unlock pays the far round trip,
                                ; ~160 cycles, and gfxbench's UNLOCK+LOCK row
                                ; is exactly that pair
%endif
    xor ax, ax
    mov [wm_clip_n], ax
%ifdef KERN_BIG
    mov word [gfx_b1ink], CBLACK*256 + CWHITE ; ...and so does gfx_blit1's pen
%ifdef BANDCOMP                 ; (SPEC.md 5.4.2.2), for the same reason one line
    mov [gfx_b1adp], al         ; down - ONE store, the pair being adjacent
%endif                          ; (the %error at its declaration) - and the
                                ; composer's polarity declaration with it
                                ; (SPEC.md 5.9.3.1): it is part of the pen and
                                ; has exactly the pen's lifetime
%endif
    mov [gfx_mono1], al         ; ...and so does whose content this was
                                ; (SPEC.md 11.96.17.1)
    mov [gfx_dis], al           ; the disabled pen dies with the lock, for the
                                ; clip region's reason (SPEC.md 11.3/47): a
                                ; site that forgets gfx_pen_live cannot leak
                                ; dithered text into whatever draws next
    mov [dsk_batch], al         ; ANY UNLOCKING OF THE USER INTERFACE ENDS A
                                ; BATCH (SPEC.md 18.9.3). One store, and it is
                                ; the whole safety argument: a caller cannot
                                ; leave a bracket open across a moment when the
                                ; user could reach the drive, because every way
                                ; out of a locked run of kernel code - return,
                                ; failure, a question, a swap prompt - comes
                                ; through here. HERE rather than after the
                                ; release so it can store AL: nothing below
                                ; reads it (fpg_finish and the pointer draw),
                                ; the held stream above has already committed
                                ; inside the batch it was written under, and
                                ; ending it a few instructions early is the
                                ; conservative direction
%ifdef KERN_BIG
    call vid_ctx_act            ; ...and so does the DISPLAY CONTEXT (SPEC.md
                                ; 39.14.3), AL = 0 already. Nothing in 39.14
                                ; restores it any more - the last display
                                ; drawn on stays current, so a repaint pays one
                                ; swap instead of two per primitive - and this
                                ; is what bounds that to one lock hold,
                                ; exactly as the stores above bound theirs. It
                                ; is a compare and a branch when nothing moved
%endif
    call fpg_finish             ; ANY UNLOCKING OF THE USER INTERFACE TAKES
                                ; SPEC.md 12.8'S PROGRESS WIDGET DOWN
                                ; (SPEC.md 12.8.3), and it is dsk_batch's
                                ; argument above in the other direction: the
                                ; freeze the widget reports IS this hold, so
                                ; the hold is its extent and no caller can
                                ; leave it on the bar - not by forgetting a
                                ; bracket, not by returning early, not by a
                                ; file operation that failed.
                                ;
                                ; HERE, and not below with the release: it
                                ; DRAWS, so it has to run while we still own
                                ; the screen and the arrow is still down - and
                                ; after the clip region above, or the fills
                                ; that give the bed back would be cut by
                                ; whatever region the hold happened to leave
                                ; armed. It is a compare and a return on the
                                ; unlocks that saw no file work, which is
                                ; nearly all of them
    cmp byte [cur_shape], CUR_BUSYSH ; **AND THE CLOCK DIES WITH THE HOLD**
    jne .nowait                      ; (SPEC.md 7.5) - fpg_finish's argument
    mov al, [cur_shprev]             ; above applied to the pointer's picture:
    call cur_shape_set               ; the hold IS the busy, so the hold is the
.nowait:                             ; extent and no caller can leave one on
                                     ; the screen. HERE, above the test below,
                                     ; because cur_shape_set spends the promised
                                     ; hide - which is what sends that test to
                                     ; cursor_show and draws the picture back.
                                     ; THE BANKED SHAPE, not the arrow plus a
                                     ; [cur_shchk] post: over a window that
                                     ; named one, that is arrow-then-crosshair
                                     ; a pass later (SPEC.md 7.5.2). And no
                                     ; post at all - every pointer move and
                                     ; every window change already makes one.
                                     ; ONE COMPARE against a byte that already
                                     ; exists, on the unlocks that never saw one
    cmp [cur_lazy], ah          ; was the hide ever spent? (SPEC.md 7.1.4)
                                ; AH is still the `xor ax, ax`'s 0: every
                                ; call since keeps AX, and cur_shape_set's
                                ; argument is AL (kernel size pass 17, -1)
    jne .never                  ; no: the arrow never left the screen, so
    call cursor_show            ; showing it would bank itself as background
    jmp short .rel
.never:
    CURLOG 'e'                  ; the promise SURVIVED: no show is owed
    call cur_lazyend            ; ...but the ISR could not move it all hold
.rel:
    mov word [gfx_lock_flag], 0xFF00 ; owner 0xFF and flag 0 in ONE store (the
                                ; pair is adjacent - the %error at their
                                ; declaration). It used to be two, owner first,
                                ; so that a task switch between them could not
                                ; show flag-free with a stale owner named; one
                                ; instruction has no between
    pop ax
    ret

; -----------------------------------------------------------------------------
%ifdef GFX_VGA
; GFX_SCROLL_PLANAR - gfx_scroll's planar copy, written ONCE: expanded inline in
; gfx_scroll where `.cold` cannot slide, and as gfx_scroll_v in the VGA rung
; where it can (MOVABLE-COLD-PLAN 2). Its locals are whichever routine holds it
%macro GFX_SCROLL_PLANAR 0
    mov dx, 0x03CE              ; VRAM, via the latches
    mov ax, 0x0105              ; GC5: write mode 1 - a movsb read fills the
    out dx, ax                  ; latches, the write stores all four planes
    VSEG ax, VGA_SEG
    mov es, ax
    ; --- THE LINEAR COPY, INLINE (size pass 10): it was vgas_lincopy, whose
    ; only caller this is. No DS bank: every row puts DS back to CS, which is
    ; what it was on entry - kernel code runs with DS = CS (size pass 9). Its
    ; row countdown is [vgas_rows] itself, which nothing reads after the copy
    ; (it was copied into a vgas_left first, for no reader)
%ifdef SCROLL_ROWBASE           ; the reference form: two muls a row (SPEC 5.5.1)
    mov bx, [vgas_ydst]
.lr:
    mov ax, bx
    add ax, [vgas_sdy]
    mul word [vid_stride]       ; AX = src row * stride (DX:AX, DX = 0)
    add ax, [vgas_col]
    mov si, ax
    mov ax, bx
    mul word [vid_stride]
    add ax, [vgas_col]
    mov di, ax
    mov cx, [vgas_nb]
    push es
    pop ds                      ; DS = ES = the target for the movs
    cld
    rep movsb
    KDS
    add bx, [vgas_step]
    dec word [vgas_rows]
    jnz .lr
%else
    ; --- SPEC.md 5.5.1: the row address ADVANCES, so derive it once ----------
    ; A linear framebuffer has one bank, so rowbase(y) is y * stride and the
    ; two ends of the copy are a CONSTANT dy * stride apart - for any dy, with
    ; no alignment precondition anywhere. Both products are taken here instead
    ; of twice a row.
    mov ax, [vgas_ydst]
    mul word [vid_stride]
    add ax, [vgas_col]
    mov di, ax                  ; DI = the destination cursor
    mov ax, [vgas_sdy]          ; the delta, ONCE. `mul` is unsigned and sdy is
    mul word [vid_stride]       ; signed, and that is fine: only the low word
    mov dx, ax                  ; is used, and a product mod 65536 does not
                                ; care which sign the operand was read as -
                                ; the same reason DI itself may wrap
    mov bx, [vid_stride]        ; BX = the per-row step, in the walk's own
    cmp word [vgas_step], 0     ; direction (down: bottom-up, so backwards)
    jg .lfwd
    neg bx
.lfwd:
    sub bx, [vgas_nb]           ; ...LESS what the rep movsb will already have
                                ; added to DI. SPEC.md 5.7.1's rule, and the
                                ; A/B caught its absence: a string op advances
                                ; its pointer, and the reference form never had
                                ; to care because it recomputed DI every row.
                                ; Folded into the increment, so it is free
    cld                         ; nothing in the loop touches DF
.lr:
    mov si, di
    add si, dx
    mov cx, [vgas_nb]
    push es
    pop ds                      ; DS = ES = the target for the movs
    rep movsb
    KDS
    add di, bx
    dec word [vgas_rows]
    jnz .lr
%endif
    mov dx, 0x03CE
    mov ax, 0x0005              ; write mode back to 0 (SPEC.md 1 rule 7)
    out dx, ax
%endmacro
%endif

; -----------------------------------------------------------------------------
; gfx_scroll - vertical scroll blit (SPEC.md 5.5; OSAPI_GFX_SCROLL)
;
; in:       AX = x1, BX = y1, CX = x2, DX = y2 (inclusive, absolute screen
;           coords), SI = dy SIGNED: positive moves the rect's content UP dy
;           rows, negative down. Caller holds the gfx lock - which is what
;           makes the blit cursor-safe: the cursor is hidden under it.
; out:      CF=0 done; the |dy| vacated rows keep UNSPECIFIED content and
;           the caller repaints them. CF=1 refused, nothing moved: x1/(x2+1)
;           not multiples of 8, empty/inverted rect, |dy| = 0 or >= height,
;           rect off the live screen, or an armed clip region that does not
;           contain the whole rect (whole-shape clipping, the font_char/
;           ico_core class - a blit cannot be cut per pixel; the caller
;           falls back to a full repaint, which clips per strip).
; clobbers: nothing (registers preserved; CF is the answer)
;
; Two backends, one contract (SPEC.md 39):
;   VGA direct   - GC write mode 1: each movsb moves 8 pixels across all
;                  four planes through the latches; mode restored after
;                  (SPEC.md 1 rule 7).
;   mono         - rep movsb a row: with dy a whole number of banks the
;                  destination base is derived once and the rows walk
;                  with gfx_nextrow (SPEC.md 5.5.1), else two gfx_rowbase
;                  a row - immune to the banked layouts by construction.
; -----------------------------------------------------------------------------
gfx_scroll:
%ifdef KERN_BIG                 ; ...and a refusal is offered to the column-
    call gfx_scroll_1           ; seam CUT (SPEC.md 39.14.7.4): two scrolls,
    jnc .r                      ; one per card, or CF = 1 with every register
    EXTCALL EXT_SCUT            ; kept and the refusal stands. Ungated: on one
.r: ret                         ; display it is mod_gone, on the repaint path
%endif                          ; (kern_small: no second display, and the
gfx_scroll_1:                   ; entry falls straight into the body)
    GFXAUDIT_HOOK
    call cur_unlazy              ; off the clip list (SPEC.md 11.3): 7.1.4
    call kent_di                ; the same six words (kernel size pass 15)
    push es                     ; ...and ES, which every backend loads with
                                ; the framebuffer: "registers preserved" is
                                ; SPEC.md 5.5's contract, and vgas_bankcopy's
                                ; `mov es, [vid_rseg]` broke it for a caller
                                ; holding ES (the audit's ES finding)
    GFXDENTERR                  ; a blit cannot take a sub-rect (SPEC.md 11.3),
                                ; so it goes onto the display holding its top
                                ; left - and the two edge tests below then
                                ; REFUSE a rect that reaches past that display,
                                ; which is 39.14.2's straddle rule for free
    test al, 7                  ; byte-column granularity on every adapter
    jnz .no                     ; (the LOW byte is all the test reads, and the
    mov di, cx                  ; 8-bit form is a byte shorter - size pass 9)
    inc di
    test di, 7
    jnz .no
    cmp ax, cx
    ja .no
    cmp bx, dx
    ja .no
    cmp cx, [vid_cw]
    jae .no                     ; also catches a "negative" x1 via x1 <= x2
    cmp dx, [vid_ch]
    jae .no
    or si, si
    jz .no
    mov di, si                  ; DI = |dy|
    jns .pos
    neg di
.pos:
    neg di                      ; DI = rows to copy = height - |dy|, formed
    add di, dx                  ; ONCE: none left (|dy| >= height) is the
    sub di, bx                  ; refusal, on the `inc`'s own flags (kernel
    inc di                      ; size pass 20: it was a compare against the
    jle .no                     ; height here and the same sum again below,
    mov [vgas_rows], di         ; -6). Stored before the clip test - scratch
                                ; under the gfx lock that nothing reads on a
                                ; refusal
    call wm_clip_test           ; whole-shape clip (SPEC.md 11.3): CF=1 =
    jc .no                      ; armed and not wholly inside one fragment
    mov [vgas_sdy], si
    push cx
    mov cl, 3
    shr ax, cl
    mov [vgas_col], ax           ; left byte column
    pop ax                      ; AX = x2 (and CL is still the 3 above:
    inc ax                      ; CX went to the stack and came back in AX)
    shr ax, cl
    sub ax, [vgas_col]
    mov [vgas_nb], ax            ; bytes per row
    mov [vgas_ydst], bx          ; up: dest rows y1..y2-|dy|, walked top-down
    mov ax, 1                   ; (source below destination - forward-safe)
    or si, si                   ; SI is still dy, which is [vgas_sdy] (kernel
    jns .up                     ; size pass 17: the memory compare went, and
    mov [vgas_ydst], dx          ; the step is built in AX and stored once, -7;
                                ; kern_small's 3-byte `cmp si, 0` went in
                                ; kernel size pass 21 with the PARITY byte
                                ; above gfx_sub_st)
    neg ax                      ; down: dest rows y1+|dy|..y2, walked
.up:                            ; bottom-up (source above destination)
    mov [vgas_step], ax
    jmp short .disp
.no:                            ; (the refusal HERE, in short reach of every
    stc                         ; guard above it: two-byte `jcc`s and 4-clock
    jmp short .out              ; not-takens, where the five-byte ones were 16)
.disp:
%ifdef VID_EXT
    cmp byte [vid_planes], 4    ; ONE compare for the three: 1bpp, packed
    jb .mono                    ; (.vx, beside it), and planar falls through
    ja .vx
%elifdef GFX_VGA
    cmp byte [vid_planes], 1
    je .mono
%endif
%ifdef GFX_VGA
%ifdef COLD_SLIDE
    jmp gfx_scroll_v            ; THE PLANAR COPY IS THE VGA RUNG'S (MOVABLE-
%else                           ; COLD-PLAN 2), after this routine: the compare
    GFX_SCROLL_PLANAR
    jmp short .ok
%endif                          ; above is its door
%endif
%ifdef VID_EXT
.vx:                            ; a packed display (SPEC.md 120.3.1): the six
    VXCALL VX_SCROLL            ; vgas_* cells say what moves where
    jmp short .ok               ; (the PARITY pad that stood here went with
%endif                          ; the odd -7 above, kernel size pass 17)
.mono:
    call vgas_bankcopy           ; the framebuffer IS [vid_rseg] (SPEC.md 39)
.ok:
    clc
.out:
    GFXDLEAVE                   ; ...and it banks CF, which is this routine's
    pop es                      ; (pop writes no flag: CF is still the answer)
    jmp kret_di

%ifdef COLD_SLIDE
section .vga
; gfx_scroll_v - gfx_scroll's planar copy, in the VGA rung (MOVABLE-COLD-PLAN 2):
; entered from gfx_scroll's [vid_planes] = 4 arm with the vgas_* geometry set,
; and back to its .ok - GFX_SCROLL_PLANAR, the one body both builds expand
gfx_scroll_v:
    GFX_SCROLL_PLANAR
    jmp gfx_scroll_1.ok         ; (the body under the cut's wrapper, 39.14.7.4)
section .text
%endif

; -----------------------------------------------------------------------------
; vgas_bankcopy - the mono twin: per-row copies through gfx_rowbase, which
; absorbs the Hercules/CGA bank interleave (SPEC.md 39.2)
; in:       the vgas_* geometry; target = [vid_rseg]
; clobbers: AX/BX/CX/DX/SI/DI, flags
; -----------------------------------------------------------------------------
vgas_bankcopy:                  ; (no DS bank, for the linear copy's reason)
    mov es, [vid_rseg]
    mov bx, [vgas_ydst]         ; ([vgas_rows] IS the countdown: nothing reads
                                ; it after the copy - size pass 10)
%ifndef SCROLL_ROWBASE
    ; --- SPEC.md 5.5.1: a whole number of BANKS makes the delta constant -----
    ; rowbase(y) is banktab[y & bmask] + (y >> bshift) * stride, so the two ends
    ; of the copy are a constant apart exactly when dy leaves the bank field
    ; alone - dy a multiple of 2 on CGA and of 4 on Hercules. Then the quotients
    ; differ by dy >> bshift and nothing else, and the destination can walk with
    ; gfx_nextrow instead of being recomputed. The test costs two instructions
    ; on the path that cannot use it.
    mov ax, [vgas_sdy]
    and ax, [vid_bmask]         ; a negative dy is fine: two's complement keeps
    jnz .gen                    ; the low bits' residue
%ifdef KHP_MONOSCROLL
    ; --- ...AND THEN THE COPY IS WALKED A BANK AT A TIME (SPEC.md 39.33) -----
    ; With dy a whole number of banks, a destination row and its source are
    ; in the SAME bank, so every row of bank phase j - destination rows
    ; ydst + j*step, + B*step, ... - is [vid_stride] from the last: the row
    ; step is one register add with no wrap test, and the bytes go a WORD at a
    ; time. Each phase is its own direction-safe walk (up copies top-down
    ; from below, down bottom-up from above), and two phases touch different
    ; banks, so the order between them cannot matter.
%else
    mov ax, bx
    call gfx_rowbase            ; the destination base, ONCE
    add ax, [vgas_col]
    mov di, ax
%endif
    mov ax, [vgas_sdy]          ; delta = (dy >> bshift) * stride, signed - SAR
    mov cl, [vid_bshift]        ; because dy may be negative and the shift has
    sar ax, cl                  ; to floor; exact, because dy is a multiple of
    mul word [vid_stride]       ; the bank count (mul's low word again)
%ifdef KHP_MONOSCROLL
    mov dx, ax                  ; DX = source - destination, the whole copy
    mov ax, [vid_stride]
    cmp word [vgas_step], 0
    jge .dpos
    neg ax                      ; down walks each bank bottom-up
.dpos:
    sub ax, [vgas_nb]
    mov [vgas_rstep], ax        ; one row along the bank, less the copy's own
    xor ax, ax                  ; advance (SPEC.md 5.7.1)
    mov [vgas_ph], ax
    push bp
.ph:
    mov ax, [vgas_ph]
    cmp ax, [vid_bmask]
    ja .wend                    ; B phases at most...
    mov bp, [vgas_rows]
    sub bp, ax
    jle .wend                   ; ...and fewer when the copy has fewer rows
    dec bp
    shr bp, cl                  ; BP = ((rows - 1 - j) >> bshift) + 1 (CL is
    inc bp                      ; still [vid_bshift]: nothing below writes it)
    push dx
    push cx
    imul word [vgas_step]       ; j * step, +-j: once a phase (DX is banked)
    add ax, [vgas_ydst]         ; AX = this phase's first destination row
    call gfx_rowbase            ; (AX, CX and DX are its)
    pop cx
    pop dx
    add ax, [vgas_col]
    mov di, ax
    mov ax, [vgas_nb]
    mov bx, [vgas_rstep]
    push es
    pop ds
.wrow:
%else
    mov dx, ax                  ; (no `cld` here or in .gen's row loop: DF = 0
    push bp                     ; is SPEC.md 1's on entry - kernel size pass 17)                     ; ONE loop for both directions: the row step is
    mov bp, gfx_nextrow         ; a routine in BP, `call bp` being two bytes
    cmp word [vgas_step], 0     ; and a cycle cheaper than the `call rel16` it
    jge .rstep                  ; replaces - up walks the destination DOWN the
    mov bp, gfx_prevrow         ; screen, down walks it bottom-up
.rstep:
.rup:
%endif
    mov si, di
    add si, dx
%ifdef KHP_MONOSCROLL
    mov cx, ax                  ; `rep movsw` is 12.5 clocks a byte on an
    shr cx, 1                   ; 8088 where `rep movsb` is 17, and the odd
    rep movsw                   ; byte is CX = CF and one more rep, with no
    adc cx, cx                  ; branch (string ops leave the shr's CF alone)
%else
    mov cx, [vgas_nb]
    push es
    pop ds
%endif
    rep movsb
%ifdef KHP_MONOSCROLL
    add di, bx
    dec bp
    jnz .wrow
%endif
    KDS
%ifdef KHP_MONOSCROLL
    mov cl, [vid_bshift]
    inc word [vgas_ph]
    jmp short .ph
.wend:
%else
    sub di, [vgas_nb]           ; back to the row's own byte: rep movsb left DI
                                ; nb past it, and the advance below is
                                ; column-preserving, so it has to start from
                                ; the column it is preserving (SPEC.md 5.7.1)
    call bp                     ; gfx_nextrow/gfx_prevrow: DI and flags only,
    dec word [vgas_rows]        ; and CS-relative reads, so it is safe
    jnz .rup                    ; whatever DS was left at
%endif
    pop bp
%ifdef KHP_MONOSCROLL
    ret
%else
    ret                         ; (.out is a bare `ret` since size pass 9)
%endif
%endif
.gen:                           ; the general form: one rowbase per END per row
.r:
    mov ax, bx
    add ax, [vgas_sdy]
    call gfx_rowbase            ; AX = the src row's start (CS-relative
    add ax, [vgas_col]           ; parameter reads - DS-safe, SPEC.md 39.2)
    mov si, ax
    mov ax, bx
    call gfx_rowbase
    add ax, [vgas_col]
    mov di, ax
    mov cx, [vgas_nb]
    push es
    pop ds
    rep movsb
    KDS
    add bx, [vgas_step]
    dec word [vgas_rows]
    jnz .r
.out:
    ret

section .bss

; --- THE PRIMITIVE UNION (size pass 9) -------------------------------------
; Five working sets that are each the scratch of ONE top-level primitive -
; gfx_blit4, gfx_points, gfx_scroll, gfx_spans and gfx_blit1's pen - laid over
; the same bytes, and a sixth, cur_move_mono's, in mouse.inc (see there). THE LIFETIMES CANNOT MEET, and that is a property of the call
; graph rather than a hope, the same argument gfx_blit1's fragment walk makes
; for borrowing gfx_cl_* below:
;
; * every one of them runs under the gfx lock (SPEC.md 1 rule 6), so two tasks
;   are never in two of them at once;
; * none of the five reaches another. What they call is gfx_rowbase and its
;   row steppers, cur_unlazy/cur_lazyrect, the display hooks, wm_clip_t1 /
;   wm_clip_test / wm_clip_rows, gfx_blitp through the planar walk, and the
;   RECT primitives (gfx_blit4's runs and gfx_points' slow path are gfx_fill),
;   whose scratch is gfx_cl_*, gfx_dr and the rect block - none of it here;
; * the one thing that draws WITHOUT the lock is the mouse ISR, and the cursor
;   draws only when no primitive is mid-flight: the lock free, or held by the
;   task that is parked inside int 13h. Its own members (mv_*, cur_move_mono's)
;   ARE in the union for exactly that reason - mouse.inc at `absolute gfx_u`;
; * every member is WRITTEN BY ITS OWN PRIMITIVE BEFORE IT IS READ, on every
;   path - which is what a union needs and .bss's zero never gave anything
;   here. The members that DO lean on a value surviving between calls are kept
;   OUT: gfx_bpfn (gfx_blit1_x except inside a walk), gfx_b1hm (zero except
;   inside .offg's head column) and gfx_bp_hk (set by gfx_blitp around a walk
;   that re-enters gfx_blitp).
;
; gfx_blit4's set is the largest on both kernels, so it is laid down for real
; and the other four are overlaid on it with `absolute`, each guarded to fit.
gfx_u:
gfx_blit_x:  resw 1             ; gfx_blit4's row cursor (SPEC.md 5.4):
gfx_blit_w:  resw 1             ; destination left, width, rows left and the
gfx_blit_h:  resw 1             ; current source row's base. Lock-held
gfx_blit_sv: resw 1             ; scratch, like the rect block below.
gfx_blit_e:  resw 1             ; ...and the run scanner's state: one past the
gfx_blit_s0: resw 1             ; run's last pixel, where `repe scasb` began,
gfx_blit_c:  resb 1             ; the run's colour, and the byte a matching
gfx_blit_pb: resb 1             ; PAIR of that colour holds (c | c<<4)
gfx_blit_ro: resw 1             ; SPEC.md 5.4.1's direct paths: this row's base
gfx_blit_tb: resw 1             ; byte, its pair table, and which path is armed
gfx_blit_fst:resb 1             ; (0 = gfx_fill, 1 = the decoder, 2 = VGA spans)
%ifdef KERN_BIG
gfx_blit_hk: resb 1             ; did THIS call take the whole-shape display
                                ; hook? (SPEC.md 39.14.7.1) - .out must not
                                ; bring a nest down that it never put up, and
                                ; the two early guards can reach it
%if gfx_blit_hk - gfx_blit_fst != 1
  %error "gfx_blit_fst/gfx_blit_hk must stay adjacent, fst first: gfx_blit4 clears both with one word store"
%endif
%endif
%ifdef GFX_PLANE
gfx_blit_rn: resw 1             ; SPEC.md 5.4.1.3's pricing: runs emitted in
gfx_blit_thr:resw 1             ; this row, and the count that ends the run
gfx_blit_pok:resb 1             ; path - which is also the first run's minimum
                                ; length. 0 = this call cannot go planar at all
%endif
gfx_u_blt:
%ifdef KERN_BIG                 ; ...and never smaller than the largest of the
GFX_U_FLOOR equ 22              ; OTHER sets, which is laid down below it and
%else                           ; cannot size this block: gfx_points' 22 bytes
GFX_U_FLOOR equ 20              ; on kern_big. On kern_small the largest is
%endif                          ; gfx_scroll's 16 - cur_move_mono's set is 12
%if gfx_u_blt - gfx_u < GFX_U_FLOOR ; since kernel hot-paths pass 1, where it
    resb GFX_U_FLOOR - (gfx_u_blt - gfx_u) ; was 20 - so its 20 is gfx_blit4's
%endif                          ; 19 and ONE byte that is a .bss PARITY pad
                                ; now: 16 would move every .bss word after it
                                ; ([ticks], the scheduler's) to an odd address
                                ; (docs/plans/khp1/size.md). It binds on a knob
                                ; build that thins gfx_blit4's set (NOPLANE=1
                                ; drops five planar bytes); every overlay is
                                ; guarded
gfx_u_end:

absolute gfx_u                  ; gfx_points (SPEC.md 5.6.9)
gfx_ln_ink      resb 1          ; gfx_ls_ink's answer: gfx_ink's 00 / FF / 01.
                                ; ALL that is left of gfx_line's working set
                                ; (SPEC.md 5.12.7) - gfx_points is the one
                                ; reader now
gfx_ls_bx1      resw 1          ; the clip rect the walk is inside, re-resolved
gfx_ls_by1      resw 1          ; only when a pixel steps out of it - a step is
gfx_ls_bx2      resw 1          ; a handful of pixels, so this is one list walk
gfx_ls_by2      resw 1          ; per CALL in every case that matters
; gfx_ls_vx / gfx_ls_vy ARE GONE (SPEC.md 5.6.9.5). They held the point in
; virtual space while gfx_ls_box scanned wm_clip_tab with it, because the walk
; they served ran in the DISPLAY's coordinates. The loop is virtual now, so the
; point already is: the copy, the two adds and both words go with it.
gfx_pt_cseg     resw 1          ; SPEC.md 5.6.9: gfx_points' array segment.
                                ; ES is the framebuffer inside its loop, so
                                ; the caller's cannot stay there

%ifdef KERN_BIG
gfx_ls_d2   resw 1              ; the box's right and bottom edges in VIRTUAL
gfx_ls_d4   resw 1              ; space (gfx_ls_d1/d3 are vid_ox/vid_oy), and
gfx_pt_rmax resw 1              ; gfx_points' rebased row table: all five
gfx_pt_rtab resw 1              ; recomputed at every call's .pass, so a union
gfx_pt_kx   resw 1              ; member like the rest
gfx_pt_f    resb 1
%endif
gfx_u_pts:
%if gfx_u_pts - gfx_u > gfx_u_end - gfx_u
  %error "gfx_points' working set no longer fits the primitive union - gfx_blit4's is laid down for real and must stay the largest"
%endif

absolute gfx_u                  ; gfx_scroll (SPEC.md 5.5)
vgas_col         resw 1          ; gfx_scroll (SPEC.md 5.5): left byte column
vgas_nb          resw 1          ;   bytes per row
vgas_sdy         resw 1          ;   signed dy (positive = content up)
vgas_ydst        resw 1          ;   first destination row
vgas_step        resw 1          ;   +1 (up: top-down) / -1 (down: bottom-up)
vgas_rows        resw 1          ;   rows to copy = height - |dy|, and the
                                 ;   copy's own countdown (one pass, so the
                                 ;   copy it used to be counted down in, a
                                 ;   vgas_left, had no reader - size pass 10)
%ifdef KHP_MONOSCROLL
vgas_rstep       resw 1          ; SPEC.md 39.33's walk: the in-bank row step
vgas_ph          resw 1          ;   ...and the bank phase it is on (after the
                                 ;   six words VXB_SCROLL reads in order)
%endif
gfx_u_scr:
%if gfx_u_scr - gfx_u > gfx_u_end - gfx_u
  %error "gfx_scroll's working set no longer fits the primitive union"
%endif

%ifdef KERN_BIG
absolute gfx_u                  ; gfx_spans (SPEC.md 5.10)
gfx_sp_seg      resw 1          ; SPEC.md 5.10 - gfx_spans' walk: the CALLER's
gfx_sp_si       resw 1          ; segment and cursor into the span list, the
gfx_sp_n        resw 1          ; rows left, and the row the next one names.
gfx_sp_row      resw 1          ; It is memory and not registers because
gfx_sp_y        resw 1          ; the row writers keep nothing across a call
gfx_sp_fb       resw 1          ; ...and the framebuffer ES is put back to
gfx_u_spn:
%if gfx_u_spn - gfx_u > gfx_u_end - gfx_u
  %error "gfx_spans' working set no longer fits the primitive union"
%endif
%endif

; --- gfx_blit1's PEN, resolved once a band (SPEC.md 5.4.2.2) ----------------
; KERNEL_SEG's .bss, not COLD_SEG's: gfx_blit1_x reads all four while DS is
; still ours, above the point the emit spends it on the caller's band.
%ifdef KERN_BIG                 ; gfx_blit1_x is the only reader, and it is
absolute gfx_u
                                ; kern_big's (SPEC.md 5.4.2.5)
gfx_b1act        resb 1          ; 1 = the pen is not the default, so the two
                                 ;     GC writes below are owed - and owed
                                 ;     back, which is why this is a flag and
                                 ;     not just a pair of values
gfx_b1inv        resb 1          ; 1 = the varying planes want ~band. Rides to
                                 ;     the emit in DL; see there
gfx_b1g0         resw 1          ; the GC0 write: Set/Reset = the constant
gfx_b1g1         resw 1          ; planes' colour, and GC1 = which they are
gfx_b1sq         resw 1          ; SPEC.md 5.4.2.2.1's SPLIT, and read only when
                                 ; [gfx_b1act] is 2: the SEQ write pass 1 arms,
                                 ; AL = 2 (the Map Mask index) and AH = C|A
gfx_b1b          resb 1          ; ...and pass 2's Map Mask, B alone. It rides
                                 ; to the emit in BL, because DS spends the
                                 ; emit on the caller's band and the second
                                 ; pass is decided after it
%if gfx_b1inv - gfx_b1act != 1
  %error "gfx_b1act/gfx_b1inv must stay adjacent: gfx_blit1_x clears both in one word store"
%endif
gfx_u_pen:
%if gfx_u_pen - gfx_u > gfx_u_end - gfx_u
  %error "gfx_blit1's pen no longer fits the primitive union"
%endif
%endif

section .text
%ifdef KERN_BIG
gfx_bpfn:    dw gfx_blit1_x     ; the fragment walk's piece (5.4.3.6):
                                ; gfx_blit1_x, and gfx_bppiece only while a
                                ; planar walk runs, gfx_b4piece only while a
                                ; packed one does (5.4.1.5). INITIALISED, and in
                                ; .text for it: it was a .bss word whose zero
                                ; meant gfx_blit1_x by an assertion that the
                                ; routine was .cold's first byte - which
                                ; stopped being offset 0 when `.cold`'s
                                ; offsets began at 0x10 (kernel.asm's
                                ; COLD_VSTART), and a call to CS:0000 is
                                ; FFFF:0000 from the HMA: the BIOS's reset
                                ; vector. Two bytes moved, none spent
%endif
section .bss                    ; ...and back to plain .bss for the rest
%ifdef GFX_PLANE
gfx_bp_hk:   resb 1             ; ...and did THIS gfx_blitp take the whole-shape
                                ; display hook? (SPEC.md 5.4.3) - the exit must
                                ; not bring a nest down that it never put up,
                                ; and every refusal above reaches that exit
%endif

%ifdef GFX_VGA                  ; (a VGA body's: kern_small has none to read
                                ; it - kernel size pass 13)
vga_xorm        resb 1          ; vga_solid_rect: 0 = replace, else XOR with it. The
                                ; ONE difference between gfx_fill_raw's VGA
                                ; body and gfx_xor_fill_raw's, and both heads
                                ; write it before the body reads it, so .bss's
                                ; guaranteed zero is not being relied on
%endif
gfx_cl_x1       resw 1          ; gfx_clip_run: the primitive's own rect,
gfx_cl_y1       resw 1          ; held while the raw body runs per fragment
gfx_cl_x2       resw 1
gfx_cl_y2       resw 1
gfx_cl_fn       resw 1          ; ...and the raw body's near pointer
; gfx_blit1_x's fragment walk (SPEC.md 5.4.2.7) borrows all five: the band's
; own rect in the same WCR order - but with x2 and y2 EXCLUSIVE, one past it -
; addressed off one pointer as gfx_rect_isect addresses its block, and its
; first byte in gfx_cl_fn. The LIFETIMES CANNOT MEET. The walk
; runs each piece with the region disarmed (wm_clip_n = 0, and on kern_big
; the dock hole with it), so nothing under it can reach gfx_clip_run; and
; gfx_clip_run's bodies are the rect primitives' raw ones, none of which blits
; a band. Five words of .bss that were gfx_bfx/bfy/bfx2/bfy2/bfsi
%if gfx_cl_fn - gfx_cl_x1 != 8
  %error "gfx_cl_x1..y2 must stay WCR-ordered with gfx_cl_fn next: gfx_blit1_x's fragment walk reads the band's first byte at [gfx_cl_x1+8]"
%endif

%ifdef KERN_BIG
gfx_b1hm         resb 1          ; nonzero: the TAIL byte's mask instead of the
                                 ; one CX & 7 makes (SPEC.md 5.4.2.5) - so a
                                 ; band under 8 px wide is ONE byte under ANY
                                 ; mask. .offg's head column is the one
                                 ; writer, and it sets and clears it
%endif

; -----------------------------------------------------------------------------
section .cold                   ; gfx_blit1's body, and its far entry below it
                                ; ...AND ON kern_small TOO since SPEC.md
                                ; 5.4.2.5's decision was reversed: the pen,
                                ; the second display and the VGA ports are
                                ; each %ifdef'd out below, which is what makes
                                ; the small body a fraction of this one
; =============================================================================
; gfx_blit1_x - a composed 1bpp band, straight into the framebuffer (SPEC.md
;               5.4.2). BOTH kernels: kern_small's body - without the
;               two-display, VGA and pen arms, and refusing an x off the
;               byte grid - was refused in SPEC.md 5.4.2.5 and shipped by
;               5.4.2.5.1's reversal (the section banner above).
;
; in:       ES:SI = the band, BP = its stride in bytes per row, AX = x (a
;           multiple of 8, SIGNED), BX = y (SIGNED), CX = width in pixels (a
;           multiple of 8), DX = rows (1..255); the gfx lock held
; out:      CF = 0 drawn or clipped exactly, CF = 1 refused and nothing drawn
; clobbers: NOTHING - every register, ES and BP included
;
; The whole routine is the arriving. The caller has already decided what every
; bit is, so there is no colour to reduce, no plane to select and no glyph to
; look up: what is left is a rep movsb a row. SPEC.md 5.4.2 is the contract and
; the reasoning; this is the order of operations it pins, in the order it pins
; them - refuse, resolve the display, clip, resolve the PEN, emit. The pen is
; LAST because it is a question about the display and not about the arguments
; (SPEC.md 5.4.2.4), and at the door no display has been resolved yet.
;
; The band step, the row step and the row count are pushed and read BP-relative
; because BP addresses SS (SPEC.md 1) and DS spends the emit pointed at the
; CALLER's band. This body's CS is COLD_SEG, so sw_xfer's [cs:vid_rowadd] idiom
; does not transfer either - the frame is the way to reach a geometry word once
; DS has moved.
;
; THAT RULE COVERS THE EXIT TOO, and it did not: the nest count came down at
; `.done`, which is ABOVE `pop ds`, so `cmp byte [vid_ndisp]` and `dec byte
; [gfx_dnest]` both addressed the CALLER's segment. The read decided the write
; - a package whose image happens to hold anything above 1 at vid_ndisp's
; offset fell through the guard - and the write then decremented one byte of
; that package's own IMAGE, once per blit. Nothing in the kernel or the package
; is checking, so it is silent until the rotted byte is CODE the package
; executes: Word (SPEC.md 68.13) hit it at 0x1698, the head of wd_rflush's
; leading-gap fill, which only a face taller than the 8x8 cell ever runs.
; SPEC.md 5.4.2.1 is the account.
; =============================================================================
gfx_blit1_x:
    jcxz .refuse
    dec dx                      ; rows 1..255, a band taller than
    cmp dx, 0FFh                ; wm_clip_rows' own byte answer can express
    inc dx                      ; (SPEC.md 11.3.2) refused with none: DX - 1
    jae .refuse                 ; below 255 is both at once, and `inc` keeps
                                ; the carry. FIRST, so an x off the grid is
                                ; refused on the same terms as one on it
    test al, 7                  ; an x off the byte grid: on kern_big the band
    jz .argok                   ; is cut at it exactly (SPEC.md 5.4.2.8, .offg
%ifndef KERN_BIG                ; below); on kern_small a caller error, not a
.refuse:                        ; shape to clip. A WIDTH off it is honoured
    stc                         ; since SPEC.md 5.4.2.5: the last partial byte
    ret                         ; column is merged under a mask, one RMW a row
%else
; --- AN x OFF THE BYTE GRID (SPEC.md 5.4.2.8): the band's first byte is the
; byte column holding x, and its first x & 7 pixels are not drawn. Under a
; region the fragment walk cuts it, every piece arriving here disarmed; with
; none, the head byte column goes down alone - one pixel wide, which is
; 5.4.2.5's tail byte and only it, under gfx_b1hm's exact mask - and then the
; rest from the next byte, on the grid. Every register preserved, CF = 0.
; (No such band reaches here under the damage cull or inside a whole-shape
; hook, the two cases 5.4.2.7 keeps on the row answer: a piece comes back
; disarmed, and desk.inc's caption is neither.)
.offg:
    CLIPQF
    je .head
    jmp .frags
.head:
    push ax
    push cx
    push si
    push di
    mov di, cx                  ; DI = the width...
    mov cx, ax
    and cx, 7                   ; CL = x & 7
    sub ax, cx                  ; AX = the head byte column, on the grid
    add di, cx                  ; DI = the band's extent from it
    mov ch, 0FFh
    shr ch, cl                  ; CH = the pixels from x on
    cmp di, 8
    jae .hm
    xchg cx, di                 ; ...and it ENDS in this byte: CL = where
    mov ch, 0FFh
    shr ch, cl
    not ch                      ; CH = the pixels before that
    xchg cx, di
    and cx, di
    mov di, 8
.hm:
    mov [gfx_b1hm], ch
    mov cx, 1
    call gfx_blit1_x            ; the head (preserves everything)
    mov byte [gfx_b1hm], 0
    sub di, 8                   ; DI = what is left past it
    jle .hout
    add ax, 8
    inc si
    mov cx, di
    call gfx_blit1_x
.hout:
    pop di
    pop si
    pop cx
    pop ax
    clc
    ret
.refuse:                        ; HERE and not at the end, so the ladder is
    stc                         ; short jumps: 38 clocks a blit where the
    ret                         ; five-byte `jcc`s cost 77
%endif
.argok:

%ifdef GFX_VGA                  ; SPEC.md 5.4.2.5: no VGA in this build, so no PEN
    mov word [gfx_b1act], 0     ; SPEC.md 5.4.2.2's two flags, and BOTH in one
%endif
                                ; store - they are adjacent by assertion below,
                                ; and this is the path EVERY band takes
                                ; (SPEC.md 6.1.10's own trick on wm_clip_r0: 5
                                ; bytes against 10, and an 8088 pays 4.34
                                ; clocks per instruction BYTE). What they will
                                ; SAY is .pen's answer, a long way below: the
                                ; pen is resolved on the display this band is
                                ; going to and not at the door (SPEC.md
                                ; 5.4.2.4). Cleared here rather than there so
                                ; that a band clipped away entirely - which
                                ; never reaches .pen - cannot leave .done
                                ; tearing down ports nobody armed

    cmp byte [cur_lazy], 0          ; THE DEFERRED HIDE, ASKED ABOUT THIS BAND
    je .lazyok                      ; AND NOT ABOUT THE SCREEN (SPEC.md
%ifdef KERN_BIG                     ; 7.1.4.5). It used to be an unconditional
    push cx                         ; cur_unlazy under the true but useless
    push dx                         ; comment that a blit "may write any pixel
    add cx, ax                      ; on the screen": this one may write
    dec cx                          ; exactly AX,BX..AX+CX-1,BX+DX-1, and it is
    add dx, bx                      ; the caller who decided that. Owed HERE,
    dec dx                          ; above the two questions below, so nothing
    call KERNEL_SEG:cw_cur_lazyrect ; that answers them can be read stale
    pop dx                          ; afterwards - and in the VIRTUAL space
    pop cx                          ; [cur_drawn_x] is in, which is why it is
%else                               ; above the display resolution too.
    call KERNEL_SEG:cw_cur_unlazy   ; KERN_BIG'S ALONE: 5.4.2.5 gave kern_small
%endif                              ; this path and 39.27.4 puts that build on
.lazyok:                            ; a DIET, so it keeps the whole-screen hide

    ; --- resolve the display BEFORE anything meets a screen extent (39.14.8)
%ifdef KERN_BIG                  ; SPEC.md 5.4.2.5: no second display in this build
    cmp byte [vid_ndisp], 1
    jbe .spanok
    cmp byte [gfx_dnest], 0
    jne .spanok                 ; an outer whole-shape hook already chose one
    call KERNEL_SEG:cw_vid_span_wh  ; the band's rect, still VIRTUAL
    jc .scq                     ; it crosses a seam: per band column, each
%endif
.spanok:                        ; resolving its own display (SPEC.md 39.14.6)

    ; --- ...and the clip region, in the same VIRTUAL space wm_clip_tab is in
    CLIPQF                  
    je .clipok
%ifdef KERN_BIG
    cmp cx, 8                   ; A BAND WIDER THAN A COLUMN (SPEC.md 5.4.2.7):
    jbe .rows                   ; every fragment it meets, exactly - but not
    cmp byte [wm_dmg_cull], 0   ; under the damage cull, which draws a shape
    jne .rows                   ; whole or not at all (11.3.3), nor inside a
    cmp byte [gfx_dnest], 1     ; whole-shape hook, whose rect is a display's
    jae .rows                   ; and not the region's virtual space
    jmp .frags
.scq:                           ; ...but a ROW seam first (SPEC.md 39.14.7.3):
    EXTCALL EXT_B1CUT           ; on the Below layout every column of the band
    jnc .okq                    ; crosses it too and would be DROPPED - CF = 1
.pcq:                           ; is Right, no crossing row, or no image
    jmp .percol                 ; (two exits in short reach of the guards on
.okq:                           ; either side, below the one unconditional
    clc                         ; jump there is: a `jcc` of two bytes, not
    ret                         ; five)
.rows:
%endif
    push cx
    push dx
    add cx, ax
    dec cx
    add dx, bx
    dec dx
    call KERNEL_SEG:cw_wm_clip_rows
    pop dx
    pop cx
%ifdef KERN_BIG
    jc .pcq                     ; a VERTICAL cut: wm_clip_rows refuses a
                                ; part-width row, so the columns ask singly -
    cmp cx, 8                   ; on kern_small. 11.3.4 made its test OVERLAP
    ja .clipok                  ; here, and a band cannot take its column
    cmp byte [wm_clip_cm], 0FFh ; mask: ONE column the winner covers only in
    jne .okq                    ; part is drawn not at all, rather than whole
%else                           ; over whatever cut it (5.4.2.7)
    jc .percol
%endif
.clipok:

    push es                     ; from here the caller's registers are banked
    push ds                     ; and the body is free with all nine
    push bp
    push si
    push di
    push dx
    push cx
    push bx
    push ax

    CLIPQF                  
    je .rowsall
    push ax                     ; x, which this block spends AX to compute
%ifdef GFX_VGA
    xor ax, ax                  ; skip the rows the region cut off the top:
    or al, [wm_clip_r0]         ; a row OFFSET is the same number in either
%else                           ; coordinate space, which is why this may be
    mov al, [wm_clip_r0]        ; applied before the translation below. (A
    xor ah, ah                  ; planar kernel zero-extends with the `xor`
    or ax, ax                   ; FIRST and lets the `or` set ZF, -1, paired
%endif                          ; with the pen test's -1 below so the row loops
    jz .r0z                     ; keep their parity; kern_small has no pen
                                ; and keeps the old three - kernel size pass
                                ; 17)
    add bx, ax
    mul bp                      ; ...and the band skips r0 whole strides
    add si, ax                  ; DX is NOT banked around the multiply: .r0z
                                ; overwrites both halves of it one line down
.r0z:
    pop ax
    mov dl, [wm_clip_rn]        ; DX = the rows one fragment can offer, built
    xor dh, dh                  ; where it is wanted rather than through AX
.rowsall:

%ifdef KERN_BIG                  ; SPEC.md 5.4.2.5: no second display in this build
    cmp byte [vid_ndisp], 1
    jbe .noenter
    call KERNEL_SEG:cw_gfx_disp_enter   ; AX/BX become this display's own
%endif
.noenter:

    ; --- clip to THAT display's extent. A negative x or y is the ordinary
    ; case here and not an error: a window dragged half off the left edge has
    ; its content at one, and whole 8-pixel columns simply drop.
    or ax, ax
    jns .xleft
    add cx, ax                  ; CX loses the columns left of the screen
    jle .none
    push ax
    neg ax
    shr ax, 1                   ; three single shifts: 6 clocks against the
    shr ax, 1                   ; 20 an 8088 charges for a shift by CL
    shr ax, 1
    add si, ax                  ; ...and the band starts that many bytes in
    pop ax
    xor ax, ax
.xleft:
    cmp ax, [vid_cw]
    jae .none
    mov di, ax
    add di, cx
    cmp di, [vid_cw]            ; vid_cw is 640 or 720, both multiples of 8,
    jbe .xright                 ; so the truncation stays on the byte grid
    mov cx, [vid_cw]
    sub cx, ax
.xright:
    or bx, bx
    jns .ytop
    add dx, bx
    jle .none
    push ax
    mov ax, bx
    neg ax
    push dx
    mul bp                      ; the band skips |y| whole strides
    add si, ax
    pop dx
    pop ax
    xor bx, bx
    jmp short .ytop             ; (off the top is the rare arm, so it pays
.none:                          ; two bytes and a jump to put .none in SHORT
    jmp .done                   ; reach of all four clips: clipped away
.ytop:                          ; entirely is drawn, and nothing drawn - CF = 0
    cmp bx, [vid_ch]            ; either way)
    jae .none
    mov di, bx
    add di, dx
    cmp di, [vid_ch]
    jbe .ybot
    mov dx, [vid_ch]
    sub dx, bx
.ybot:
%ifdef VID_EXT
    cmp byte [vid_planes], 4    ; a packed display (SPEC.md 120.3.1): the band
    jbe .vxplanar                ; is clipped and local, the pen and the head
    call KERNEL_SEG:vx_b1       ; mask are in the cells, and the driver puts
    jmp .done                   ; it down. BEFORE .pen, whose port program
                                ; would be wrong for a packed mode; .done tears
                                ; down nothing ([gfx_b1act] is 0). The hook is
                                ; 5 + 2 + 5 + 3 = 15 bytes. (A PARITY nop
.vxplanar:                      ; made it sixteen until kernel size pass 21:
%endif                          ; the row base below takes x back off the frame
                                ; for a byte less, so this hook's odd 15 and
                                ; that odd -1 leave the row loops and .cold's
                                ; dsk_* where tests/unit/t_hotpar.py pins them)

%ifdef GFX_VGA                  ; SPEC.md 5.4.2.5: no VGA in this build, so no PEN
    call .pen                   ; SPEC.md 5.4.2.4: THE PEN, now that there IS a
%endif
                                ; display under this band - [vid_mono],
                                ; [vid_seg] and [vid_cw] all mean something
                                ; here and none of them did at the door. It
                                ; cannot refuse (SPEC.md 5.4.2.2.1)

    ; --- the frame the row loop reads, and then DS leaves KERNEL_SEG --------
    mov di, cx
    shr di, 1
    shr di, 1
    shr di, 1                   ; DI = WHOLE bytes per row: what rep moves
    push si                     ; [bp+16] SPEC.md 5.4.2.2.1's TWO STARTS: the
    push ax                     ; [bp+14] band's first byte and its first
                                ; framebuffer byte, which the second pass
                                ; begins again from and neither of which is
                                ; recoverable from where the first one leaves
                                ; them - SI advances by a stride a row and DI
                                ; by a rowadd plus whatever the wrap fix
                                ; added. AX is a PLACEHOLDER: DI is not
                                ; computed until forty lines below, and the
                                ; frame's offsets are fixed by the pushes
    push dx                     ; [bp+12] rows remaining
    push di                     ; [bp+10] whole bytes per row
    sub bp, di                  ; BP = the band's step, less what rep moved
    and cx, 7                   ; CX = the pixels past the last whole byte
    jz .notail                  ; (SPEC.md 5.4.2.5); CH is 0 = no tail mask
    dec bp                      ; ...one more byte the row reads, by hand
    mov ch, 0FFh                ; CH = the tail's HIGH bits: 1 px = 80h, 7 =
    shr ch, cl                  ; FEh. ~(0FFh >> t) is 0FFh << (8 - t) for
    not ch                      ; every t of 1..7, and it needs neither the
                                ; negate nor the add: CL already holds the
                                ; tail, and only CH is read back ([bp+7])
%ifdef KERN_BIG
    cmp byte [gfx_b1hm], 0      ; ...or .offg's head column (SPEC.md
    je .notail                  ; 5.4.2.8). DS is still ours
    mov ch, [gfx_b1hm]
%endif
.notail:
    push bp                     ; [bp+8]  the band's step
    push cx                     ; [bp+6]  the tail mask, in its HIGH byte
    push word [vid_rowadd]      ; [bp+4]  gfx_nextrow, inlined (Part 9 Set 3)
    push word [vid_wrapbit]     ; [bp+2]
    push word [vid_wrapfix]     ; [bp+0]
    mov bp, sp

%ifdef VID_EXT
    mov ax, bx
    call KERNEL_SEG:cw_gfx_rowbase  ; AX = rowbase(y); it clobbers CX and DX
    mov cx, [bp+14]             ; ...so x comes back off the frame, where it
    shr cx, 1                   ; is the placeholder until the store below:
    shr cx, 1                   ; a byte under `mov cx, ax` and a push/pop
    shr cx, 1                   ; pair round the call, and ~8 clocks a band
                                ; fewer (kernel size pass 21; the hook's
                                ; PARITY nop above went with it)
%else
    mov cx, ax                  ; AX is still x, and x is a multiple of 8
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov ax, bx
    push cx
    call KERNEL_SEG:cw_gfx_rowbase  ; AX = rowbase(y); it clobbers CX and DX
    pop cx
%endif
    add ax, cx
    mov di, ax                  ; DI = the band's first framebuffer byte
    mov [bp+14], di             ; ...and the placeholder above becomes it
    mov bh, [bp+7]              ; BH = the tail mask (SPEC.md 5.4.2.5), off the
                                ; frame (SS): 0 = the row ends on the byte grid.
                                ; BH and not BL, which the split below claims -
                                ; and BX is free of y only from here, `mov ax,
                                ; bx` above being its last reader
    xor bl, bl                  ; BL = pass 2's Map Mask, 0 = there is no
                                ; pass 2 - and it must say so on the path that
                                ; never asks
%ifdef GFX_VGA                  ; SPEC.md 5.4.2.5: no VGA in this build, so no PEN
    cmp [gfx_b1act], bl         ; SPEC.md 5.4.2.2's pen (BL is the `xor`'s 0
                                ; two lines up - kernel size pass 17, -1): the
                                ; ports are the
    je .penres                  ; BAND's, issued once, and DS is still ours
    mov dx, VGA_GC              ; here - the emit below spends it on the
    mov ax, [gfx_b1g0]          ; caller's band
    out dx, ax                  ; GC0 Set/Reset = the constant planes' colour
    mov ax, [gfx_b1g1]
    out dx, ax                  ; GC1 Enable Set/Reset = C
    cmp byte [gfx_b1act], 2     ; ...and SPEC.md 5.4.2.2.1's SPLIT arms the Map
    jne .penres                 ; Mask on top of them: pass 1 writes C and A
    mov dx, VGA_SEQ
    mov ax, [gfx_b1sq]
    out dx, ax
    mov bl, [gfx_b1b]           ; ...and pass 2 the B planes, at .emitted
    mov dh, [bp+12]             ; DH = the rows, which the loop below counts
                                ; down to zero and the second pass needs back.
                                ; A band is at most 255 rows (the refusal at
                                ; the door), so one byte holds it
%endif
.penres:
    mov ax, [vid_seg]           ; the UNIFORM cell, and NOT vid_rseg, which is
    mov cx, es                  ; 0 on VGA (viddet.inc:115) - and already the
%ifdef GFX_VGA
    cmp byte [gfx_b1inv], 0     ; ...and WHICH LOOP, asked while DS is still
                                ; ours - the answer rides in the FLAGS over
                                ; the segment loads and the `cld`, none of
                                ; which writes one. `cs:` does not reach it -
                                ; this body's CS is COLD_SEG and the flag is
                                ; KERNEL_SEG's
    mov dl, [vid_mono]          ; ...and DL = 0 is a PLANAR display, which
                                ; merges a tail byte through the Bit Mask and
                                ; not by the CPU (SPEC.md 5.4.2.9). [vid_mono]
                                ; is the RESOLVED display's here. DL is free
                                ; in both emit loops (DH is the split pass's
                                ; row count), so the per-row test is `or dl,
                                ; dl` and not a byte of the SS frame: 4 bytes
                                ; and ~19 clocks a tail row less, twice
                                ; (kernel size pass 12)
%endif                          ; (...and without a VGA there is no pen, so
                                ; never the complemented loop: kern_small
                                ; carries neither the question nor the loop -
                                ; it was `xor dl, dl` and `or dl, dl` round a
                                ; `jnz` that could not be taken, and 55 bytes
                                ; of loop behind it. Kernel size pass 21)
                                ; The segment goes through CX rather than BX
                                ; because BX now carries the split across the
                                ; whole emit
    mov es, ax                  ; resolved display's, the enter above having
    mov ds, cx                  ; run first (SPEC.md 39.12)
    cld
%ifdef GFX_VGA
    jnz .rowi
%endif

    ; --- THE FAST PATH: a band that needs none of the row loop's bookkeeping
    ; The loop below is general and reads FIVE SS-relative operands out of the
    ; frame every row, because DS is spent on the CALLER'S BAND and every
    ; register carries geometry. On an 8088 a `[bp+disp]` word read is ~22
    ; clocks, so those five are ~110 of a ~300-clock row whose PAYLOAD is ~100.
    ;
    ; A band with no tail mask, no split and a stride equal to its own row
    ; width needs none of it: the framebuffer step, the wrap bit and the row
    ; counter all fit the registers the tail and the split are not using, the
    ; band pointer advances by the move itself, and the wrap FIX rides on the
    ; stack because it is read on one row in four at the worst and never on a
    ; linear surface. The `jnc`/`movsb` pair goes too - a stride is odd or even
    ; for the whole band, so the tail byte is decided ONCE.
    ;
    ; SPEC.md 5.4.2.6 IS THE CONTRACT and carries the whole account. Measured
    ; on a 4.77 MHz 8088 (docs/reports/TITHE-BAND-2026-09-21.md): a 56x56 band
    ; goes 4,794 -> 3,133 us and Set 77's own 128x128 row 13,483 -> 9,169. The
    ; setup is ~31 us and it saves ~30 a row, so one row is a wash and
    ; everything taller wins.
    ;
    ; IT IS A SPRITE'S PATH AND NOT TEXT'S. A composed text line carries a
    ; spare byte column for the last glyph's spill (SPEC.md 5.4.2), so its
    ; stride is its width plus one and it takes the general loop - which is
    ; why the band step's test is the LAST of the four: it is the one that
    ; fails.
    or bx, bx                   ; BH a tail mask, which the general loop
    jnz .row                    ; merges, or BL SPEC.md 5.4.2.2.1's split -
                                ; two passes, the second re-entering through
                                ; the frame. Either one: the general loop
    cmp word [bp+8], 0          ; a stride wider than the row: the band has to
    je .fast                    ; be stepped, and there is no register left.
                                ; NEAR on kern_big - the two bodies sit below
                                ; `.none`, so that no jump the general path
                                ; already had has to grow to make room for
                                ; them - where nasm writes it `jne $+5 / jmp
                                ; near`, the bytes that stood here; SHORT on
                                ; kern_small, where `.fast` is in reach (kernel
                                ; size pass 21, -2 there, and both ways faster)
.row:
    mov cx, [bp+10]
    push di
    shr cx, 1                   ; WORDS: `rep movsw` is 12.5 clocks a byte on
    rep movsw                   ; an 8088 against `rep movsb`'s 17, and the
    jnc .even                   ; carry out of the shift is the odd byte. A
    movsb                       ; string op writes no flag and neither does
.even:                          ; `rep`, so it survives the move (SPEC.md
    or bh, bh                   ; 5.4.2). No segment override on a rep: an
    jz .whole                   ; 8086 loses the prefix to an interrupt (5.7)
    lodsb                       ; SPEC.md 5.4.2.5: THE TAIL BYTE, merged under
%ifdef GFX_VGA
    or dl, dl                   ; ...through the Bit Mask on a PLANAR display
    jz .vtail                   ; (SPEC.md 5.4.2.9)
%endif
    xor al, [es:di]             ; its mask - dest ^= (src ^ dest) & mask, one
    and al, bh                  ; read and one write of the framebuffer byte,
    xor [es:di], al             ; and the bits past the width untouched
.whole:
    pop di
    add si, [bp+8]
    add di, [bp+4]
    test di, [bp+2]
    jz .nowrap
    add di, [bp+0]
.nowrap:
    dec word [bp+12]
    jnz .row
%ifdef GFX_VGA
    jmp short .emitted          ; (without a VGA the loop falls into it)
.vtail:
    call .vmask                 ; AL = the band's byte, under BH's bits
    jmp short .whole
; .vmask - AL = a band byte: write it to [ES:DI] under the mask in BH, on a
; PLANAR display (SPEC.md 5.4.2.9). The CPU merge above reads back ONE plane
; (the Read Map's) and writes the answer to all of them, so every pixel it
; meant to leave alone took plane 0's bit on every plane - exact over black
; and white and nothing else: navy came back light grey. The Bit Mask takes
; those pixels from the LATCHES instead, which hold all four planes, and the
; Set/Reset the pen armed (5.4.2.2) still answers for its constant planes.
; DX is banked: the split pass keeps its row count in DH. AX is spent, and
; so is CL, which holds the byte across the port write - the same two bytes
; as a `push ax` / `pop ax` pair and 25 clocks a tail row fewer: both loops
; have just run their CX down to ZERO (`rep movsw` and `loop .iword`) and
; reload it at the next row. HERE, behind .row's own `jmp short .emitted`,
; so it costs no jump of its own (kernel size pass 12)
.vmask:
    push dx
    mov cl, al                  ; CL = the band's byte
    mov dx, VGA_GC
    mov al, 8                   ; GC8 = Bit Mask
    mov ah, bh
    out dx, ax
    xchg [es:di], cl            ; the read loads the latches and the write is
                                ; what the Bit Mask acts on - vga_solid_rect's
                                ; idiom, one instruction where `mov ah,
                                ; [es:di]` and `mov [es:di], al` were two
    mov ax, 0xFF08              ; Bit Mask back to every bit
    out dx, ax
    pop dx
    ret

    ; --- ...and the same rows COMPLEMENTED (SPEC.md 5.4.2.2) ----------------
    ; The pen's varying planes want ~band rather than band - black ink on white
    ; paper is the case, and it is the commonest one text has. `rep movsw`
    ; cannot invert, so this is the hand loop: 34 clocks a word against the
    ; rep's 25. It is a SECOND loop and not a mask folded into the first,
    ; because folding it would charge every existing caller 36% for a case
    ; none of them uses - Word, cword and os88type all emit with the default
    ; pen (SPEC.md 6.3).
.rowi:
    mov cx, [bp+10]
    push di
    shr cx, 1                   ; CF = an ODD bytes-per-row, and it survives
    jcxz .iodd                  ; everything below: jcxz, lodsw, stosw, loop
.iword:                         ; and NOT all leave the flags alone
    lodsw
    not ax
    stosw
    loop .iword
.iodd:
    ; The trailing byte of an odd row, done LAST. It used to be done first,
    ; with SI and DI saved around it and RESTORED - and restoring SI is a bug
    ; (SPEC.md 5.4.2.3): the word loop then advanced SI by only bytes-1, so
    ; `add si, [bp+6]` left it one byte short and EVERY LATER ROW read the
    ; band one byte early. It is latent unless a caller emits an odd
    ; bytes-per-row band through the COMPLEMENTED pen, which is black ink on
    ; white paper - and until band.inc's chunked title bar (SPEC.md 11.96)
    ; every band in the tree was a whole number of words wide.
    jnc .idone
    lodsb
    not al
    stosb
.idone:
    or bh, bh                   ; ...and the tail, complemented (5.4.2.5)
    jz .iwhole
    lodsb
    not al
%ifdef GFX_VGA
    or dl, dl                   ; (SPEC.md 5.4.2.9, as above)
    jnz .icpu
    call .vmask
    jmp short .iwhole
.icpu:
%endif
    xor al, [es:di]
    and al, bh
    xor [es:di], al
.iwhole:
    pop di
    add si, [bp+8]
    add di, [bp+4]
    test di, [bp+2]
    jz .inowrap
    add di, [bp+0]
.inowrap:
    dec word [bp+12]
    jnz .rowi
%endif                          ; GFX_VGA: .vtail, .vmask and .rowi

.emitted:
    ; --- SPEC.md 5.4.2.2.1's SECOND PASS, and it changes ONE port -------------
    ; The band is emitted again, complemented, with the Map Mask moved from
    ; C|A to B. Set/Reset stays exactly as pass 1 armed it: every plane of B
    ; is a VARYING plane, so Enable Set/Reset is 0 for all of them and what it
    ; holds for the others cannot reach a plane the Map Mask has turned off.
    ; DS is the caller's band here and ES the framebuffer, which is what the
    ; complemented loop wants - so nothing is restored and nothing re-derived.
%ifdef GFX_VGA                  ; SPEC.md 5.4.2.5: no VGA in this build, so no PEN
    or bl, bl
    jz .noswap
    mov ah, bl                  ; ...and BL says it ONCE: the loop below comes
    xor bl, bl                  ; back here and must not go round again
    mov al, 2
    push dx
    mov dx, VGA_SEQ
    out dx, ax
    pop dx
    mov si, [bp+16]             ; both starts, banked at the frame's head
    mov di, [bp+14]
    mov [bp+12], dh             ; the rows again - the high byte is the zero
    jmp short .rowi             ; the first pass counted down to
%endif
.noswap:
    lea sp, [bp+18]             ; the frame's 18 bytes, in one instruction
                                ; where `mov sp, bp / add sp, 18` was two: -2,
                                ; and 3 bytes to fetch where 5 were (kernel
                                ; size pass 11; tools/stkbalance.py reads it
                                ; as that pair, tests/unit/t_stkbalance.py)
.done:
    pop ax
    pop bx
    pop cx
    pop dx
    pop di
    pop si
    pop bp
    pop ds                      ; DS IS KERNEL_SEG AGAIN, AND NOT ONE BYTE
    pop es                      ; SOONER: the emit above spends it on the
                                ; CALLER's band, so the two bytes below have to
                                ; wait for this pop. They did not, and both of
                                ; them landed in the CALLER'S IMAGE - see below.
%ifdef GFX_VGA                  ; SPEC.md 5.4.2.5: no VGA in this build, so no PEN
    cmp byte [gfx_b1act], 0     ; SPEC.md 5.4.2.2: vga12.inc's standing contract
    je .nopen                   ; is that every routine leaves Enable Set/Reset
    push ax                     ; = 0. GC0 is not part of that resting state
    push dx                     ; and the Bit Mask was never touched, so the
    mov dx, VGA_GC              ; teardown is one `out` - unless SPEC.md
    mov ax, 0x0001              ; 5.4.2.2.1's SPLIT moved the Map Mask, which
    out dx, ax                  ; the resting state pins at 0Fh (SPEC.md 5's
    cmp byte [gfx_b1act], 2     ; opening) and which the split leaves holding B
    jne .nomm
    mov dx, VGA_SEQ
    mov ax, 0x0F02
    out dx, ax
.nomm:
    pop dx
    pop ax
    mov byte [gfx_b1act], 0
%endif
.nopen:
%ifdef KERN_BIG                  ; SPEC.md 5.4.2.5: no second display in this build
    cmp byte [vid_ndisp], 1
    jbe .noleave
    dec byte [gfx_dnest]        ; ...and NOTHING restores the display
%endif
.noleave:                       ; (SPEC.md 39.14.3)
    clc
    ret
%ifndef GFX_VGA
    nop                         ; PARITY, never executed (kernel size pass 21):
                                ; the complemented loop and its test went out
                                ; of this build above, an odd 63, and this
                                ; keeps .fast's loops and .cold's dsk_* after
                                ; them where t_hotpar pins them
%endif

    ; --- ...and the fast path's two bodies (see the note above) -------------
    ; BP stops being the frame pointer here, and nothing needs it back: SP is
    ; the frame's base on the way in (every row loop is balanced), so the
    ; exit unwinds by ADDING to SP rather than through BP, and `.done` pops
    ; the caller's BP with the rest. The wrap fix rides on the stack because
    ; an 8086 has no SP-relative addressing, so the only way to reach a stack
    ; word without a register is a pop/push pair, and the only place that is
    ; affordable is a branch taken one row in four.
.fast:
    mov bx, [bp+4]              ; BX = the framebuffer's row step
    mov ax, [bp+2]              ; AX = the bank-wrap bit - ZERO on a linear
                                ; surface, so the test below can never fire
                                ; there and costs three clocks
    mov dx, [bp+12]             ; DX = rows, counted down in a register
    push word [bp+0]            ; the wrap fix, at [SP]
    mov bp, [bp+10]             ; whole bytes a row - the frame's last read...
    shr bp, 1                   ; BP = WORDS, and CF = an odd bytes-per-row
    jc .fodd
.feven:
    mov cx, bp
    push di
    rep movsw
    pop di
    add di, bx
    test di, ax
    jz .fe1
    pop cx                      ; the wrap fix, and CX is free here: `rep`
    add di, cx                  ; left it zero
    push cx
.fe1:
    dec dx
    jnz .feven
    jmp short .fend
.fodd:
    mov cx, bp
    push di
    rep movsw
    movsb                       ; ...decided once, outside the loop
    pop di
    add di, bx
    test di, ax
    jz .fo1
    pop cx
    add di, cx
    push cx
.fo1:
    dec dx
    jnz .fodd
.fend:
    add sp, 20                  ; drop the wrap fix and the frame's 18 - what
    jmp .done                   ; `.noswap` does through BP - and on to `.done`
                                ; **PAST `.emitted`, AND NOT THROUGH IT.** BX
                                ; carried the row step through the loop above,
                                ; and `.emitted` reads BL as SPEC.md
                                ; 5.4.2.2.1's split flag: a row step of 80
                                ; left BL = 80, which re-entered the
                                ; complemented loop with `mov [bp+12], dh`
                                ; setting the row count from the step's high
                                ; byte - zero, which `dec word` turns into
                                ; 65,535 rows, and the machine did not come
                                ; back. This band has no second pass by the
                                ; test that got it here, so what `.emitted`
                                ; would decide is already known, and `.done`
                                ; puts the caller's BX back off the stack


    ; --- per 8-pixel band column, untranslated (SPEC.md 5.4.2 step 4) -------
    ; Each column re-enters this routine and resolves its own display and its
    ; own row range, which is font_run's per-cell answer one granularity
    ; coarser. A column that is refused a second time is a column that cannot
    ; be drawn - it is skipped, and the caller never letters the row twice.
.percol:
    cmp cx, 8
    jbe .okquiet                ; already one column: this is that skip
    push ax
    push cx
    push si
    push di
    mov di, cx                  ; DI = pixels left to place
.pcol:
    mov cx, 8
    cmp di, cx
    jae .pc8
    mov cx, di                  ; ...the last of them a TAIL column (5.4.2.5)
.pc8:
    call gfx_blit1_x            ; NOTHING is banked around this: the routine's
                                ; contract is that it clobbers no register at
                                ; all, and every one of its four exits honours
                                ; it - the door refusals are above the banking
                                ; pushes, .done unwinds all nine (SPEC.md
                                ; 5.4.2.2.1 having lifted the pen's own
                                ; refusal, so .penref is gone with it), and
                                ; .okquiet unwinds .percol's own
                                ; four. BX and DX were already live across this
                                ; call unbanked, which is the same claim
    add ax, 8
    inc si
    sub di, 8
    ja .pcol                    ; more than one column was left: go round
.pcout:                         ; (.frags leaves through here too)
    pop di
    pop si
    pop cx
    pop ax
.okquiet:
    clc
    ret

%ifdef KERN_BIG
; --- SPEC.md 5.4.2.7: a band under a region, EVERY fragment it meets. Each
; intersection is EXACT - its left edge off the byte grid is the head mask
; .offg puts down (5.4.2.8), its right edge a tail mask (5.4.2.5) - and it is
; blitted with the region disarmed, since the piece is inside it already.
; wm_clip_rows answers ONE fragment, the tallest, and 11.3.4 made that answer
; overlap rather than containment: a band took the winner's rows at its full
; width and drew straight over the window that cut it (a Live video under a
; Disk window, VIDEO-PLAN 15). The band's own x may be off the grid too: its
; bytes count from the byte column that x is in
.frags:
    push ax                     ; .percol's four, in its order, so the walk
    push cx                     ; leaves through its epilogue at .pcout...
    push si
    push di
    push bx                     ; ...and the two it does not bank, above them
    push dx
    add cx, ax                  ; (x2 and y2 EXCLUSIVE, one past the band: the
    add dx, bx                  ; cut below wants min(x2s) + 1 anyway)
    mov [gfx_cl_x1], ax         ; the band's rect, in WCR order,
    mov [gfx_cl_y1], bx         ; in gfx_clip_run's own scratch (see its .bss
    mov [gfx_cl_x2], cx         ; for why the two cannot meet), so the walk
    mov [gfx_cl_y2], dx         ; reads it off one pointer in 2- and 3-byte
    mov [gfx_cl_fn], si         ; operands - and the band's first byte
    xor cx, cx
%ifdef DOCK_OPT
    xchg cx, [gfx_hole]         ; (a hidden dock's hole would re-arm a region
    push cx                     ; the moment wm_clip_n reads 0)
    xor cx, cx
%endif
    xchg cx, [wm_clip_n]        ; DISARMED, each piece being exact already,
    push cx                     ; and CX = the fragments
    mov di, wm_clip_tab
.fr:
    push cx
    push di
    mov si, gfx_cl_x1           ; the band's rect, and the fragment's cut to
    mov ax, [di+WCR_X1]         ; it - SIGNED, like gfx_rect_isect. AX =
    cmp ax, [si]                ; max(x1s), EXACT: a piece off the byte grid
    jge .fx1                    ; is a head mask (5.4.2.8) for a band, and
    mov ax, [si]                ; vga_prow_emit's own for planes
.fx1:
    mov cx, [di+WCR_X2]         ; ...CX = min(x2s) + 1, EXACT: a right edge
    inc cx                      ; off the grid is a tail mask (5.4.2.5), the
    cmp cx, [si+4]              ; piece's x being on it. Flooring this lost
    jle .fx2                    ; the band's own tail column in a fragment
    mov cx, [si+4]              ; that held all of it, and up to 7 columns
.fx2:                           ; left of every window that cut the band
    sub cx, ax                  ; ...and CX = the piece's width
    jle .fnext
    mov bx, [di+WCR_Y1]         ; BX = max(y1s)
    cmp bx, [si+2]
    jge .fy1
    mov bx, [si+2]
.fy1:
    mov dx, [di+WCR_Y2]         ; DX = min(y2s) + 1...
    inc dx
    cmp dx, [si+6]
    jle .fy2
    mov dx, [si+6]
.fy2:
    sub dx, bx                  ; ...less y1: its rows
    jle .fnext
    push ax
    push dx
    mov ax, bx                  ; DI = the rows above it in strides, from the
    sub ax, [si+2]              ; band's first byte (gfx_cl_fn) - which a
    mul bp                      ; packed piece (5.4.1.5) takes as it stands
    add ax, [si+8]
    mov di, ax                  ; (not `xchg`, a byte shorter: what follows -
    pop dx                      ; the pen, every band's emit - stays EVEN)
    pop ax
    mov si, [si]                ; ...and SI = the band's byte there: the
    and si, 0FFF8h              ; columns left of it in bytes, from the byte
    neg si                      ; column the band's x is in (SI was gfx_cl_x1)
    add si, ax
    shr si, 1
    shr si, 1
    shr si, 1
    add si, di
    call word [gfx_bpfn]        ; gfx_blit1_x, a planar piece's gfx_bppiece
                                ; (5.4.3.6) or a packed one's gfx_b4piece
                                ; (5.4.1.5): no test
.fnext:
    pop di
    pop cx
    add di, WCR_SZ
    loop .fr
    pop word [wm_clip_n]
%ifdef DOCK_OPT
    pop word [gfx_hole]
%endif
    pop dx
    pop bx
    jmp .pcout
%endif

%ifdef GFX_VGA                  ; SPEC.md 5.4.2.5: no VGA in this build, so no PEN
    ; --- SPEC.md 5.4.2.2: THE PEN, asked ON THE RESOLVED DISPLAY -----------
    ; A set band bit takes the ink and a clear one the paper. Which planes VARY
    ; across the band and which are CONSTANT is a question the BAND answers
    ; once, not the byte - SPEC.md 6.1.10's grouping, one level up from a glyph
    ; row:
    ;     A = ink & ~paper   the planes that want the band byte as it stands
    ;     B = ~ink & paper   ...and the planes that want its complement
    ;     C = ~(ink ^ paper) the planes both agree on - Set/Reset's job
    ; With GC1 = C, GC0 = ink and the Bit Mask left at FF, one CPU byte gives C
    ; its constant and hands A|B the data, and the Bit Mask being FF is what
    ; removes the latch read. A or B empty is one pass; BOTH non-empty is
    ; SPEC.md 5.4.2.2.1's Map Mask SPLIT - two passes, [gfx_b1act] = 2 - and
    ; was the fourth refusal until then. There is one answer and no flag.
    ;
    ; IT USED TO SIT AT THE TOP, beside the argument refusals, and SPEC.md
    ; 5.4.2.4 is what that cost: `[vid_mono]` is a fact about a DISPLAY on a
    ; two-card desktop and not about the machine (SPEC.md 39.14.6), so up there
    ; it was answered off whichever display was left current by whatever drew
    ; last. A straddling band re-enters this routine PER 8-PIXEL COLUMN, each
    ; column asking again - so the first column on the far monitor inherited
    ; the near one's answer and was right by accident, and every column after
    ; it was inverted. That is a title bar drawn half one way up and half the
    ; other, splitting one byte INTO the second screen rather than at the seam.
    ;
    ; in:  the display resolved and current; DS = KERNEL_SEG
    ; out: resolved into [gfx_b1act]/[gfx_b1inv]/[gfx_b1g0]/[gfx_b1g1] and,
    ;      for a split, [gfx_b1sq]/[gfx_b1b]. It cannot refuse (SPEC.md
    ;      5.4.2.2.1) and sets no flag: the call site tests none. AX and BX
    ;      preserved.
.pen:
    push ax
    push bx
    cmp byte [vid_mono], 0
%ifndef BANDCOMP
    jne .pdone                  ; 1bpp with no composer in the build: a set bit
                                ; is a lit pixel, nothing declares a polarity
                                ; and the pen has nothing left to say
%else
    je .pvga

    ; --- 1bpp: a set bit is a LIT pixel and a pen has no colour to add
    ; (SPEC.md 5.4.2.2) - but WHICH WAY UP the band is stored is the composer's
    ; answer, and on an extended desktop it cannot be the machine's (SPEC.md
    ; 5.9.3.1). band.inc declares it in [gfx_b1adp]: 1 = a set bit is the ink,
    ; 2 = a set bit is the paper, 0 = the band is in SCREEN polarity already,
    ; which is every package and a compare and a fallthrough for them.
    ;
    ; The two lines below are band_pen_x's OWN decision, moved to where the
    ; display is known, and they reproduce it exactly: it stores paper-as-set
    ; when - and only when - the ink is not the lit colour, so a band that
    ; landed on the depth it was composed for wants no turn at all. That is
    ; what makes this cost a one-card machine nothing: `d XOR pol` is 0 on
    ; every band such a machine composes, mono and VGA alike.
    cmp byte [gfx_b1adp], 0
    je .pdone
    mov bl, [gfx_b1ink]         ; gfx_inktab (SPEC.md 39.4): FFh = this colour
    and bl, 15                  ; lights the pixel; 00h and the 01h dither class
    xor bh, bh                  ; are both UNLIT to a band, which cannot dither
    mov bl, [bx + gfx_inktab]
    cmp bl, 0FFh
    mov bl, 0                   ; BL = "the ink is DARK" - and a `mov` writes no
    je .ppol                    ; flag, so the compare above still stands here
    mov bl, 1
.ppol:
    cmp byte [gfx_b1adp], 2     ; ...against the way up the band is STORED: a
    jne .pturn                  ; band holding paper-as-set is already the
    xor bl, 1                   ; answer to a dark ink
.pturn:
    or bl, bl
    jz .pdone                   ; the set bits are the lit ones: it stands
    mov byte [gfx_b1inv], 1     ; ...and when they are not, the emit turns it
    jmp short .pdone            ; over - the complemented loop and nothing else
%endif

.pvga:
    mov ax, [gfx_b1ink]         ; AL = ink, AH = paper: ONE word load, off the
                                ; adjacency asserted beside the declarations
%ifdef BANDCOMP
    cmp byte [gfx_b1adp], 2     ; the band holds PAPER-as-set (SPEC.md 5.9.3.1),
    jne .pv0                    ; and the grouping below is phrased in terms of
    xchg al, ah                 ; what a SET bit means - so for that band the
.pv0:                           ; pair that describes it is the other way round
%endif
    and ax, 0x0F0F
    cmp ax, (CBLACK << 8) | CWHITE
    je .pdone                   ; the default IS the resting state: no ports
    mov bl, al
    xor bl, ah                  ; BL = the planes the two differ on
    mov bh, al
    and bh, bl                  ; BH = A
    and ah, bl                  ; AH = B
    or bh, bh
    jz .peninv                  ; A empty: every varying plane wants ~band
    or ah, ah
    jz .pen1                    ; B empty: they want the band as it stands

    ; --- BOTH non-empty: SPEC.md 5.4.2.2.1's MAP MASK SPLIT -------------------
    ; This was the FOURTH REFUSAL and it is not one any more. A and B want
    ; opposite things of the same CPU byte, so no single pass can serve both -
    ; but the Map Mask can hand each set a pass of its own, and the constant
    ; planes ride pass 1 for nothing. Pass 1 writes C|A with the band as it
    ; stands, pass 2 writes B complemented, and the two together cover all
    ; four planes exactly once because C, A and B partition them.
    ;
    ; Set/Reset is armed ONCE, for both passes: pass 2's Map Mask is B, and no
    ; plane of B is in C, so Enable Set/Reset has nothing to say about the
    ; planes that pass writes. Only the Map Mask moves between them.
    mov [gfx_b1b], ah           ; pass 2's Map Mask, and the flag the emit
                                ; reads in BL to know there IS a second pass
    mov ah, bl
    not ah
    and ah, 0x0F                ; AH = C, the planes the two colours agree on
    or ah, bh                   ; ...and pass 1 writes those and A together
    mov [gfx_b1sq+1], ah
    mov byte [gfx_b1sq], 2      ; SEQ index 2 IS the Map Mask
    mov bh, 2                   ; ...and [gfx_b1act] says SPLIT, not just PEN
    jmp short .penset
.peninv:
    mov byte [gfx_b1inv], 1
.pen1:
    mov bh, 1                   ; one pass: the ports below and nothing else
.penset:
    mov [gfx_b1act], bh
    not bl
    and bl, 0x0F                ; BL = C, the planes Set/Reset answers for
    mov ah, al                  ; ...with the INK's bits: on those planes the
    mov al, 0                   ; two colours agree, so either would do
    mov [gfx_b1g0], ax          ; GC0 = Set/Reset value
    mov ah, bl
    mov al, 1
    mov [gfx_b1g1], ax          ; GC1 = Enable Set/Reset = C
.pdone:
    pop bx
    pop ax
    ret                         ; ...and NO `clc`: SPEC.md 5.4.2.2.1 lifted the
                                ; fourth refusal, so this has exactly one
                                ; answer now and the caller stopped testing.
                                ; The unwind that answer used to need - nine
                                ; banked registers and the nest count, undone
                                ; below the pushes - went with it
%endif

; -----------------------------------------------------------------------------
; The far entry (SPEC.md 2.6): kernel.asm's resident thunk far-calls this, and
; this near-calls the body above.
; -----------------------------------------------------------------------------
gbz_gfx_blit1:        call gfx_blit1_x
                  retf

%ifdef KERN_BIG
%ifdef GFX_PLANE
; -----------------------------------------------------------------------------
; gfx_bpwalk - gfx_blitp under a region, when the caller asks (SPEC.md
;              5.4.3.6, DI bit 14): every fragment the rect meets, EXACTLY -
;              each intersection drawn by gfx_blitp with the region
;              disarmed, a piece's left edge off the byte grid being a mask
;              (vga_prow_emit's own). 5.4.2.7's walk, which since 5.4.2.8
;              trims a band's left edge no more than a plane's. gfx_blitp has
;              already PROBED the rect, region aside, so nothing refuses here
; in:  gfx_blitp's arguments, DI bits 14 and 15 either way; DS = KERNEL_SEG
; out: CF = 0. Far. CLOBBERS every register but DS: its one caller is
;      gfx_blitp, whose epilogue restores them all
; -----------------------------------------------------------------------------
gfx_bpwalk:
    and di, 0x3FFF              ; the plane step, which .frags banks where
    mov word [gfx_bpfn], gfx_bppiece    ; each piece reads it back
    jmp short gfx_walk
%endif
; gfx_b4walk - gfx_blit4 under a region (SPEC.md 5.4.1.5): the same walk, each
; piece a gfx_blit4 of its own with the region disarmed. in: gfx_blit4's
; arguments; DS = KERNEL_SEG. out: CF = 0 walked - and its one caller leaves
; through kret_bp, so what it clobbers does not matter - or CF = 1 NESTED in an
; outer hook, whose x is display-local where wm_clip_tab is virtual, and
; nothing was touched
%ifdef VID_EXT                  ; (the walk's only caller is gfx_blitd's packed arm)
gfx_bdwalk:                     ; ...and gfx_blitd's (SPEC.md 120.11.3), the
    mov word [gfx_bpfn], gfx_bdpiece    ; same walk with gfx_bdpiece for its
    jmp short gfx_b4walk.nest   ; piece, and the same nesting test
%endif
gfx_b4walk:
    mov word [gfx_bpfn], gfx_b4piece    ; THE PIECE FIRST, then the test, so
.nest:                          ; both entries share it and its refusal: a
    cmp byte [gfx_dnest], 0     ; NESTED call (CF = 1, not walked) puts
    stc                         ; [gfx_bpfn] back on its way out, as the walk
    jne gfx_walk.back           ; does. Nothing reads the word between: no
                                ; walk is running when either entry is called
                                ; (a piece's region is disarmed, so it never
                                ; reaches one) and an ISR draws no blit
                                ; (size pass vsp1, -8)
gfx_walk:
    call gfx_blit1_x.frags      ; (CF = 0: drawn)
.back:
    mov word [gfx_bpfn], gfx_blit1_x    ; ...and back; `mov` keeps CF
    retf

%ifdef GFX_PLANE
; gfx_bppiece - one piece of that walk: gfx_blitp, its plane step read back
; out of the frame .frags banked it in - the caller's DI, fourth of the six
; the walk pushes. Clobbers DI, which .fnext restores
%ifdef DOCK_OPT
GFX_BPSTEP  equ 14              ; ret, di, cx, clip_n, hole, dx, bx, then di
%else
GFX_BPSTEP  equ 12              ; ret, di, cx, clip_n, dx, bx, then di
%endif
gfx_bppiece:
    mov di, sp
    mov di, [ss:di + GFX_BPSTEP]
    call KERNEL_SEG:api_gfx_blitp
    ret
%endif

%ifdef VID_EXT
; gfx_bdpiece - one piece of gfx_blitd's walk (SPEC.md 120.11.3). AX/BX/CX/DX
; = the piece, BP = the stride, ES = the source, DI = the source's row at the
; piece's y: the column is the pixels into the block, at the display's depth
; in bytes (8 or 16). The piece is a gfx_blitd of its own, the region being
; disarmed. Clobbers SI, which .frags allows
gfx_bdpiece:
    mov si, ax
    sub si, [gfx_cl_x1]
    cmp byte [vx_bpp], 8        ; the DRIVER's depth, not [vid_planes]: on two
                                ; displays that is the one drawn last, which
                                ; may be a Hercules primary's (SPEC.md 120.22)
    je .b8
    add si, si
.b8:
    add si, di
    call KERNEL_SEG:api_gfx_blitd
    ret
    nop                         ; PARITY, never executed (t_hotpar.py)
%endif

; gfx_b4piece - one piece of gfx_blit4's walk (SPEC.md 5.4.1.5). AX/BX/CX/DX
; = the piece, BP = the stride, ES = the source, DI = the source's row at the
; piece's y (.frags' SI counts 1bpp bytes, so the column is found again here
; at two pixels a byte). A piece an ODD pixel into the block starts on a LOW
; nibble, which no source pointer can say (39.14.7.2 refuses the same cut at a
; seam): that column goes alone, a vline per run of one colour down it, and the
; rest from the next pixel, even again - a gfx_blit4 of no width if that was
; all of it, which is the empty block's own exit. Clobbers all but BP, ES and
; DS, which .frags allows
gfx_b4piece:
    mov si, ax
    sub si, [gfx_cl_x1]
    shr si, 1                   ; pixels into the block -> bytes, CF = odd
    pushf
    add si, di
    popf
    jnc .even
    push bx
    push cx
    push dx
    push si
    mov di, dx                  ; DI = rows left in the column
.crun:
    mov cl, [es:si]
    and cl, 0Fh                 ; the run's colour, the LOW nibble
    mov [gfx_color], cl
    mov dx, bx
    dec dx
.clen:
    inc dx                      ; DX = its last row so far
    add si, bp
    dec di
    jz .cemit
    mov ch, [es:si]
    and ch, 0Fh
    cmp ch, cl
    je .clen
.cemit:
    mov cx, ax                  ; a 1-px FILL, not the vline CELL: the line
    call KERNEL_SEG:cw_gfx_fill ; cells clobber AX..DX (SPEC.md 5.7.3) and
                                ; the loop keeps x in AX and the run in DX;
                                ; CX is dead until .crun reloads it
    mov bx, dx
    inc bx                      ; the next run's first row
    or di, di
    jnz .crun
    pop si
    pop dx
    pop cx
    pop bx
    inc ax                      ; ...and the piece from the next pixel
    inc si
    dec cx
.even:
    call KERNEL_SEG:api_gfx_blit4
    ret
%endif
                                ; (the body's %ifdef KERN_BIG is gone: SPEC.md 5.4.2.5)

; --- the theme's set path (SPEC.md 76.14.14.1): .cold, and after gfx_blit1_x,
; so the fragment walk's zero offset stays the segment's first byte ---------
%ifdef OS88_THEME
section .cold
; thm_set - adopt AL as the theme and resolve the pens
; in:  AL = a THM_* kind (anything out of range is Bright)
; out: CF = 0 adopted as asked; CF = 1 it was REFUSED and something else stood
;      instead - Windows whose WIN95.DRV could not be mounted (SPEC.md
;      76.14.1). [thm_kind] always says what is live
; clobbers: nothing else
;
; ALL OF IT IS `.cold` (SPEC.md 76.14.14.1), with api_thm_set_x below (and
; the panel close's reap, drv_cp_closed_x's tail): a theme change, a preset, a panel close and a boot are
; human cadence, and the three were 223 bytes of `.text` that kern_big's image
; rung could not hold beside Sticky App v2's desk layer. A FAR body: every caller
; far-calls COLD_SEG:thm_set - kmain_o, the settings reader, CTRL.DRV,
; vid_switch and api_thm_set_x - so it ends in `retf` and the 4-byte cw_thm_set
; shim went with the move. It keeps its NAME, not an `_x`, because the boot
; ladder (tools/os88ladder.py) and tests/colorpresets_qemu.py both name it.
;
; THE ADAPTER IS ASKED ONCE (kernel size pass 13). It was asked three times -
; for the kind, again for the refusal's fallback and again for the row - and
; every answer after the first was the first one: BH holds it from here on
; (0 on a colour primary, FFh on 1bpp), and BL is the ROW from the same
; ladder that settles the kind, so nothing after thf_apply re-derives either.
; Only OS88_THEME assembles this, which is kern_big's alone: the kern_small
; arms it used to carry were never assembled anywhere.
%if THM_WINMONO != THM_WIN
  %error "thm_set: a 1bpp Windows row is the kind itself - BL = AL on that arm"
%endif
thm_set:
    call kentc_bp               ; KENT: push ax..bp - the ladder's own order,
    push es                     ; so the way out is kretfc_es
    cmp al, THM_NKIND           ; a byte from a future version, or from a
    jb .known                   ; settings disk this kernel does not know
    xor al, al
.known:
    cmp al, THM_COLOR
    jne .ready
    test byte [thm_cstrp], 4    ; restore the selected Color title-bar style
    jz .ready
    mov al, THM_WIN
.ready:
    mov ah, [vid_kind]          ; COLOUR IS A FACT ABOUT THE ADAPTER, and it is
    dec ah                      ; refused HERE rather than at the two callers
    cmp ah, VID_MCGA - 1        ; (an MCGA is 1bpp, SPEC.md 39.35: folded
    jne .notmcga                ; onto HERC's 0 before the compare that
    sub ah, VID_MCGA - 1         ; answers, since `dec` takes it to 4). SUB
                                ; and not `mov ah, 0`: three bytes, so the
                                ; arm is EVEN and the hot .cold routines
                                ; after it keep their parity (t_hotpar)
.notmcga:
    cmp ah, 2                   ; (SPEC.md 76.12.1). The test is the DEPTH of
    sbb bh, bh                  ; the PRIMARY: VID_VGA and VID_EGA are the two
                                ; 4-plane kinds, HERC and CGA are 1bpp - and
                                ; `dec` maps VGA -> FF, HERC -> 0, CGA -> 1,
                                ; EGA -> 2, so ONE unsigned compare answers
                                ; both, and BH = FFh on 1bpp. It is NOT
                                ; [vid_mono]: on a two-card desktop that byte
                                ; names the display LAST DRAWN ON (SPEC.md
                                ; 39.14.3, 5.4.2.4)
    mov bl, al                  ; BL = the TABLE ROW: the kind, for Bright and
    cmp al, THM_COLOR           ; Dark everywhere
    jb .apply
    mov bl, THM_COLOR           ; a colour primary: Color, and Windows, which
    or bh, bh                   ; wears the Color row and its preset (76.14.13)
    jz .apply
    cmp al, THM_WIN             ; 1bpp: WINDOWS IS NOT REFUSED THERE (SPEC.md
    je .mono                    ; 76.14.6) - the buttons, the X and the menus
    xor ax, ax                  ; mean the same thing on a Hercules, so it takes
.mono:                          ; its own black-and-white row (THM_WINMONO).
    mov bl, al                  ; Color is refused, and falls back to Bright -
                                ; ONE `mov bl, al` for both, below the fork
                                ; (kernel size pass 17, -2)
.apply:
    COLDCALL thf_apply          ; AL = the kind: WIN95.DRV mounted and hooked
    jnc .live                   ; for THM_WIN, unhooked and dropped otherwise
    and byte [thm_cstrp], 0FBh  ; REFUSED (SPEC.md 76.14.1) - and only Windows
    mov al, bh                  ; can be: the chrome stays the kernel's, so the
    not al                      ; nearest palette that needs no module stands -
    and al, THM_COLOR           ; Color on a colour adapter, Bright on 1bpp -
    mov bl, al                  ; and [thm_kind] says so, which is what the
    stc                         ; Control Panel's radios read back. The
.live:                          ; unavailable Windows style is not saved either
    pushf                       ; ...the caller's answer, kept past the copy
    mov [thm_kind], al
    xchg ax, bx                 ; AL = the row, BL = the kind
    mov ah, THM_ROW_BYTES       ; byte MUL: AX only
    mul ah
    add ax, thm_tab
    xchg ax, si
    push ds                     ; ONE copy, so the live block cannot fall out
    pop es                      ; of step with the table field by field
    mov di, thm_bgc
    mov cx, THM_ROW_BYTES / 2   ; one copy of the semantic role block
    cld
    rep movsw
    cmp bl, THM_COLOR
    jne .stripes_done
    mov al, [thm_cstrp]
    and al, 1
    mov [thm_strp], al          ; Color only; Bright/Dark retain their rows
.stripes_done:
    mov word [menu_bdirty], 0x0101  ; THE TWO DIFFING PAINTERS CANNOT SEE
                                ; THIS (SPEC.md 76.7): menu_force's own answer,
                                ; written here rather than far-called for -
                                ; dock_init's precedent - and [menu_bovr] with
                                ; it, the adjacent byte menu_force asserts
    mov bp, dock_force          ; ...and dock_force through cw_mem_disp's
    call ct_cw_mem_disp         ; `call bp / retf` (BP is banked): menu_bcell
                                ; is a record of
                                ; CHARACTERS and a dock tile's key is its icon
                                ; plus its marks - a theme change moves
                                ; NEITHER, so composing IS the diff finds no
                                ; difference and the bar and the strip keep
                                ; the colours they had. wm_paint_all does not
                                ; cover it: it calls both painters and both
                                ; are gated
    popf                        ; CF: what .apply decided. pop writes no flag
    jmp kretfc_es

; api_thm_set_x - OSAPI_THM_SET's body (SPEC.md 76.14.14): thm_set, and then
; the repaint and the settings write a Control Panel click would have owed.
; thm_set alone is what boot and the panel call - they post for themselves.
; THE CELL JUMPS HERE (SPEC.md 20.3, kernel size pass 13): 0x046D is
; `push ds / push cs / pop ds / jmp COLD_SEG:api_thm_set_x`, eight bytes, so
; the caller's DS is the word under the far return and this pops it - the
; 6-byte resident api_thm_set thunk the cell used to near-call is gone
api_thm_set_x:
    ; STKBALANCE-NET: -1 - pops the caller's DS, which its cell (OSAPI_FJCELL) pushed
    push bx
    mov bl, [thm_kind]
    COLDCALL thm_set             ; (.cold to .cold: ROM-PLAN 3.2)
    pushf                        ; ...its CF is the caller's answer (Windows
    cmp bl, [thm_kind]           ; whose module could not be mounted)
    je .same
    push bp                      ; A NEW KIND, SET FROM OUTSIDE THE PANEL: the
    mov bp, wm_su_drop_all       ; Control Panel's Theme page draws from
    call ct_cw_mem_disp          ; (cw_mem_disp's `call bp / retf`: the 4-byte
    pop bp                       ; cw_wm_su_drop_all shim went, kernel size
.same:                           ; pass 13)
                                 ; [thm_kind], and a panel behind another
                                 ; window is repainted from its bank, not its
                                 ; W_PAINT (SPEC.md 11.96.4) - so the bank
                                 ; would show the old kind. Only on a CHANGE of
                                 ; kind: a preset preview keeps every bank
    mov word [cp_dirty], 0x0101  ; cp_repost's own two bytes (kernel/ctrl.inc),
    inc byte [ui_post]           ; poked directly rather than called: this may
                                 ; run with CTRL.DRV not loaded at all, which is
                                 ; blank.inc's ss_post_x's own precedent for the
                                 ; identical store - a call into ctrl.inc's own
                                 ; code would not be safe here, a write to its
                                 ; two RESIDENT bytes is
    popf
    pop bx
    pop ds                       ; the cell's push: the caller's DS
    retf

; --- the Customize window: a window with no instance behind it (SPEC.md
; 76.14), blank.inc's ss_row/ss_open/ss_reap_x pattern one more time, for
; THMPAL.DRV instead of SAVER.DRV ---------------------------------------
THMV_OPEN    equ 0               ; SI = Color row, DI = 'TP', DX = thm_cstrp
THMV_BUSY    equ 1               ; CF = window still owns callbacks
THMV_CLOSE   equ 2               ; destroy child before parent frees image
THMV_ABI_VER equ 4               ; private header word +10, checked on open

; (thmv_reap_x, the Customize window's reap, is the tail of driver.inc's
; drv_cp_closed_x since kernel size pass 13: the panel's close is the one
; place every close passes, and that routine runs immediately before it with
; every register already banked. cp_thmv_open's refusal spells the same two
; calls in CTRL.DRV.)
%endif

section .lowbss                 ; LOW_SEG (SPEC.md 2.1), and not .bss for
                                ; vid_rowtab's reason: 848 bytes in the image
                                ; rung would cross a step AND spend
                                ; KERN_CODE_MAX, which is the guard nobody can
                                ; raise. Here it costs neither - the low rung
                                ; had 1,258 bytes standing - and it costs
                                ; one `ss:` prefix a read to REACH: SS is
                                ; LOW_SEG in all kernel code, where DS is the
                                ; caller's source in sw_blit_row and VGABUF_SEG
                                ; in the planar decoder (SPEC.md 5.4.1.3)
gfx_pairtab0 resb 256           ; SPEC.md 5.4.1.1's pair tables, built once from
gfx_pairtab1 resb 256           ; gfx_inktab by sw_pairbuild - and here rather
                                ; than in .bss for 39.3.1's reason, which came
                                ; due when 5.4.1.3 below spent the segment: 512
                                ; bytes is the largest pair of objects the
                                ; kernel's own 64KB was carrying for this
                                ; primitive, they are read `ss xlat` where they
                                ; were read `cs xlat` - the same one prefix
                                ; byte, sw_blit_row having moved DS already -
                                ; and the move is KERN_BUDGET-NEUTRAL: the
                                ; image rung gives back exactly the step the
                                ; low rung takes
%ifdef GFX_PLANE
vga_p4tab    equ gfx_pairtab0   ; **A UNION** (SPEC.md 39.22.1): the decode
                                ; table is 256 words over BOTH pair tables.
                                ; They serve different adapters, each builder
                                ; clears the other's built flag, and both
                                ; flags are tested at every gfx_blit4 under
                                ; the gfx lock - so a clobbered table is
                                ; rebuilt before it is read. It costs the
                                ; decoder an `ss:` on its four table loads
                                ; per eight pixels, measured at +1.9-2.6%
section .vgabuf                 ; ...AND THE PLANE ROWS ARE NOT .lowbss's
                                ; (SPEC.md 39.22): they are the only bytes in
                                ; the kernel a machine with no VGA has no use
                                ; for, and `.vgabuf` is a rung of its own at
                                ; the TOP of the kernel so that mem_init can
                                ; put the heap floor under them. Reached
                                ; through VGABUF_SEG, which the decoder banks
                                ; into DS exactly where it used to bank
                                ; LOW_SEG - one word, because the table was
                                ; already read through a segment register.
vga_pbuf    resb VGA_PB*4       ; one plane row apiece, filled then blitted
section .lowbss                 ; ...and the SCRATCH stays here, because
                                ; vga_prow_emit reads it through SS while DS
                                ; is the caller's planes
vga_pr_lm   resb 1              ; the row's edge masks, byte span, first
vga_pr_rm   resb 1              ; framebuffer byte and odd-x flag - banked
vga_pr_n    resw 1              ; HERE and not in .bss because DS is NEVER
vga_pr_o    resw 1              ; KERNEL_SEG from the decode onwards - it is
vga_pr_sh   resw 1              ; VGABUF_SEG in the decoder and the caller's
                                ; planes in gfx_blitp - so a [gfx_blit_*] word
                                ; is unreachable from either and SS reaches
                                ; these from both. Three of them are read
                                ; `ss:` INSIDE the decoder's bank, which is
                                ; the hazard SPEC.md 39.22 introduced
vga_pr_rs   resw 1              ; gfx_blitp's row stride and the caller's
vga_pr_sg   resw 1              ; segment, banked because DS is the kernel's
                                ; for gfx_rowbase and the planes' for the copy
vga_pr_ps   resw 1              ; ...and the step from one plane's row bytes to
                                ; the next, which is the decoder's buffer
                                ; spacing on one caller and a canvas's on the
                                ; other (SPEC.md 5.4.3)
%if vga_pr_rm - vga_pr_lm != 1
  %error "vga_pr_lm and vga_pr_rm must stay adjacent, lm first: gfx_blitp stores both edges with one word from AX"
%endif
%endif

section .text
