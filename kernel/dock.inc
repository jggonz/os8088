; =============================================================================
; os8088 - dock.inc
;
; The dock strip (SPEC.md 30): a taskbar along the bottom of the screen with
; one tile per RUNNING instance (I_STATE = 1, SPEC.md 29), built-in or
; package. Tile position i belongs to instance-table record i - a stable
; mapping with holes, so quitting one instance never moves another's tile.
;
; A tile carries TWO independent states, and they are drawn as two different
; kinds of mark on purpose. Minimized (I_FLAGS bit0) inverts the tile's
; interior - the app is not on screen at all. ACTIVE - the instance that owns
; the frontmost visible window - doubles the tile's border instead. They are
; mutually exclusive in practice (a minimized window is not visible, so it
; cannot be frontmost) but nothing depends on that, and a heavier border
; survives the 1bpp reduction (SPEC.md 39.4) where a second colour would not.
; Clicking a tile does whatever its own mark says is not true yet (SPEC.md
; 30.4): a minimized one restores, an ACTIVE one minimizes, any other comes
; to the front.
;
; dock_paint runs inside the damage pass right after the zones (wm_paint_dmg,
; and wm_paint_all through it), under the caller's gfx lock - windows paint over the dock exactly like they cover
; the desktop icons (SPEC.md 26/30). dock_click is called by the UI task
; with no lock held, only after wm_hit declined the click, and takes the
; lock itself around wm calls.
;
; **It is called on every window operation and usually has nothing to do.**
; Raising a window, showing one, dragging one - each of those repaints the
; chrome because the chrome MIGHT have changed, and most of the time the only
; thing that did is which tile wears the active mark. So each tile carries a
; key (db_key, DOCK.DRV's dkx_key: its icon in the high bits,
; live/minimized/active in bits 0..2) and a tile whose key still matches
; what was drawn is left alone. A focus change costs two tiles; nothing changing costs no pixels at all, and
; dock_paint says so in CF, which is what lets wm_dock_under skip putting the
; windows back.
;
; **And a tile whose MARK moved is not redrawn either** (SPEC.md 30.3). A
; focus change is the commonest thing that happens here and it used to erase
; two tiles to white and rebuild them - fill, frame, masked icon blit, marks -
; to move one 1px rectangle, which on a 4.77MHz machine is the double-draw
; flash of PERFORMANCE.md Part 1 in the strip the user is looking at while
; they switch applications. Both marks are their own inverse, so old XOR new
; says what moved and the answer is one gfx_xor_rect or one gfx_xor_fill. The
; ICON IS NEVER TOUCHED unless the icon changed.
;
; The strip's own rule and white field are only redrawn when the damage span
; says so, and the one thing that fills it is somebody having drawn OVER the
; strip:
; wm_paint_all's dither, and wm_paint_dmg's when the damage reaches it - which
; is how "a window that was covering the dock moved away" gets its redraw.
; That restore is bounded to the DAMAGED SPAN (dock_force_x), and so is the
; clearing of the keys: a window closing in one corner used to repaint 640px
; of rule and field - nearly all of it white over white, where nothing had
; changed and nothing could have - and rebuild every tile on the strip.
; =============================================================================

; --- geometry (SPEC.md 30) ----------------------------------------------------
DOCK_H      equ 24              ; strip height: 1px black rule + 23 white
                                ; rows, pinned to the BOTTOM of whatever
                                ; screen the adapter gave us. The top row and
                                ; the tile top row therefore move with it and
                                ; live in [vid_dock_y0] / [dock_c0]
                                ; (SPEC.md 39.2) - 456/459 on VGA, 324/327 on
                                ; Hercules, 176/179 on CGA.
DOCK_TILE_W equ 24
DOCK_TILE_H equ 20
DOCK_X0     equ 8               ; first tile's left edge
DOCK_STEP   equ 28              ; tile + 4px gap; 8 + 12*28 = 344 < 640

; --- ...and on a SIDE of the screen (SPEC.md 30.5) ----------------------------
; The bottom numbers above were the whole geometry until the strip could stand
; on an edge; dock_geom turns [dock_cfg] into words, and it is the only reader
; of any of these.
DOCK_SW     equ 32              ; a side strip's width: a 24px tile, a 4px
                                ; margin either side, the rule and a column
DOCK_SX     equ 4               ; tile left, in from the strip's own left
DOCK_SY0    equ 4               ; first tile's top, down from MBAR_H
DOCK_SSTEP  equ 24              ; tile + 4px gap, top to bottom

DOCK_P_BOTTOM equ 0             ; [dock_cfg] bits 0..1: the edge
DOCK_P_LEFT   equ 1
DOCK_P_RIGHT  equ 2
DOCK_P_MASK   equ 3
DOCK_F_AUTO   equ 4             ; ...and bit 2: the strip hides (SPEC.md 30.6)

DOCK_HOVER_T  equ 5             ; ticks on the line before it opens: 0.27 s
DOCK_LEAVE_T  equ 14            ; ticks off the strip before it closes: 0.77 s

; --- the tile key's low three bits (SPEC.md 30.3) ----------------------------
; The MARKS live here and nothing else does, so old XOR new says exactly what
; moved: a key whose difference is confined to these bits is a tile whose
; ICON did not change, and the marks are both their own inverse.
DOCK_K_LIVE equ 1               ; ...so a live tile's key is never 0
DOCK_K_MINI equ 2               ; the interior inverts
DOCK_K_ACT  equ 4               ; the border doubles
DOCK_K_MARKS equ DOCK_K_MINI | DOCK_K_ACT
DOCK_K_ID   equ 0FFFFh & ~DOCK_K_MARKS  ; everything that is NOT a mark

DOCK_CTX_W  equ 56              ; ...and its WIDTH, for a right-hand strip:
                                ; menu_widest('Close') + 16. The same cheap
                                ; copy as DOCK_CTX_H below and for its reason
DOCK_CTX_N  equ 1               ; items in dock_ctx_items (SPEC.md 30.2)
DOCK_CTX_H  equ DOCK_CTX_N * MENU_ITEM_H + 2
                                ; ...and the height menu_popup will give them:
                                ; count*16 plus the two frame rows. A copy of
                                ; that arithmetic, and a deliberately cheap
                                ; one - it decides only where the menu is
                                ; ANCHORED, and menu_popup shifts and floors
                                ; the result anyway (SPEC.md 12.4), so drift
                                ; costs a few pixels of placement and can
                                ; never put a menu off the screen. Anchoring
                                ; at the press point instead would drop the
                                ; menu ON the strip, over the very tile it is
                                ; asking about

; THE SETTING (SPEC.md 30.5): the edge in bits 0..1, Auto-hide in bit 2.
; Initialised .text data and not .bss: SYSTEM.CFG's 'DK' record is stored
; straight into it by drv_cfg_unpack, and its default has to be right on a
; machine with no settings file at all - and across a warm boot, which keeps
; the old kernel's .bss. dock_geom is its one reader.
%ifdef DOCK_OPT
dock_cfg:   db DOCK_P_BOTTOM
%endif

; -----------------------------------------------------------------------------
; dock_init - reset module scratch
; in:  nothing
; out: nothing (all registers preserved)
; -----------------------------------------------------------------------------
; IN THE BOOT OVERLAY (SPEC.md 2.5.3 - the WINDOW half, which is what OVLCALL
; reaches; 2.5.2 is `.boot2`), docs/plans/LAST-DROP-BYTES.md row 15. One caller,
; kmain (its `OVLCALL dock_init`).
;
; It has NO outbound call at all now, which is what it costs `.text`: it used
; to ask cw_dock_force for "the whole strip is owed", and dock_force's answer
; is two words this can simply write - so the 4-byte `.text` shim goes with it
; and kmain's comment about "one outbound call left" becomes true of menu_init
; alone.
;
; **The dock_ck clearing loop is gone too, and it is not an assumption.**
; `.bss` arrives ZEROED (SPEC.md 2.6: it is `nobits`, so what lands on it is
; the image's own inter-section padding, which `-f bin` zero-fills;
; tests/unit/t_bsssentinel.py states the rule) - and independently of that,
; the damage span written here is 0..[vid_pwm1], so the first dock_paint that
; is not a fullscreen early-out enters `.full` and `.zap` clears EVERY key
; before `.scan` reads one: tile i spans 8+28i .. 8+28i+23, so the lefts are
; 8..316 and the rights 31..339, and every one of the twelve passes both
; bounds. [vid_pwm1] is live here - vid_init is kmain MARK 7 and this is
; between MARK 21 and 22.
section .ovl
dock_init:
    push ax
    mov word [dock_dx1], 0      ; THE WHOLE STRIP is owed - dock_force's own
    mov ax, [vid_pwm1]          ; answer, written here rather than called for.
    mov [dock_dx2], ax          ; The BOTTOM strip's span on both kernels: a
                                ; saved placement asks for DOCK.DRV only once
                                ; the system volume is mounted (SPEC.md 30.5),
                                ; which is after this
    mov ax, 07FFFh              ; ...and nothing has been PAINTED yet (SPEC.md
    mov [dock_px1], ax          ; 30.3.3) - the empty bounding box, which is
    inc ax                      ; 07FFFh..08000h and refuses every rect
    mov [dock_px2], ax
    pop ax
    retf                        ; FAR: kmain reaches this through SPLGATE1
section .text

%ifdef DOCK_OPT
; Optional advanced operations are reached through ONE TABLE AND NO
; DISPATCHER. Each operation is a four-byte far indirect jump through its own
; slot of dkv: KERNEL_SEG:<basic body> on a machine with no DOCK.DRV, this
; image's segment and body while one is mounted. It is a JUMP, so the
; caller's own near return address is never touched, no register is banked
; and nothing is pushed - the basic Dock runs at the stack depth it always
; had, and the whole mechanism costs it one indirect far jump.
;
; **THE MODULE OWNS BOTH HALVES OF THE TABLE.** It writes its own offsets in
; on the way (dkx_hook) and the kernel's back out on the way out
; (dkx_unhook), because it is assembled with this kernel and knows them. That
; is what deletes the two things the index-in-BP router cost: a resident
; second copy of the basic addresses, and a per-operation trampoline to carry
; an index the module no longer needs.
;
; A SLOT'S BASIC BODY IS THE WHOLE GUARD. Five operations exist only while a
; module is mounted (a hidden strip's tick, an open hole); their slots rest on
; dkb_ret/dkb_clc, so the kernel-side `cmp [dock_auto]` / `cmp [gfx_hole]`
; tests that used to stand in front of them - and which dkx_pass, dkx_hole_sub
; and dkx_hole_win each make again for themselves - are gone.
DKI_GEOM      equ 0             ; ...and the DKI_* are BYTE OFFSETS into dkv
DKI_BAND      equ 4
DKI_FORCE     equ 8
DKI_PAINT     equ 12
DKI_PX_HIT    equ 16
DKI_CLICK     equ 20
DKI_RCLICK    equ 24
DKI_SLOT_RECT equ 28
DKI_FORCE_R   equ 32
DKI_DROP      equ 36
DKI_PASS      equ 40
DKI_HOLE_ARM  equ 44
DKI_HOLE_SUB  equ 48
DKI_HOLE_WIN  equ 52
DKI_N         equ 14
DK_NENT       equ 2             ; DOCK.DRV's mod_fp entries: hook, unhook

%macro DKCALL 1
    jmp far [dkv + %1]
%endmacro

                                ; entry 0 is dkx_hook and entry 1 dkx_unhook
                                ; (SPEC.md 30.5), used by the runtime Dock page
                                ; and the initial setting at boot -
                                ; mod_disarm rests both on mod_gone,
                                ; so calling one with nothing mounted refuses

dkb_geom:
    cmp word [spl_fseg], 0      ; the boot's copy while `.boot3` lives (kmain
    je .panel                   ; zeroes this one store before mem_unblob_x)
    call B3_SEG:ovl_dock_geom   ; ...a constant segment since BOOT3-PLAN wave
    ret                         ; 4: SPLGATE1's 9 bytes were the blob's way
.panel:
    call far [CPFP + CPE_DOCK_GEOM*4]
    ret

; Basic setup is disposable, just like the settings decoder. No Dock module
; is required. The hidden/live geometry is identical in this configuration, so
; this writes the LIVE block directly and there is no whole-strip block to
; copy it from: the strip's own rect, the along axis, the tile pitch, the cap
; and the packing table are all DOCK.DRV's and are not in this kernel at all
; (SPEC.md 30.5). That is what took this body from six pushes and a rep movsw
; to one push, and it is instantiated TWICE - the boot overlay's copy and the
; Control Panel's - so each byte here is two.
%macro DOCK_GEOM 2             ; %2: the image's hop into `.text`
%1 %+ _geom:
    push ax
    xor ax, ax
    mov [dock_side], al
    mov [dock_up], al
    mov [gfx_hole], ax
    mov [wm_clip_n], ax
    mov [dock_lx1], ax
    mov ax, [vid_pwm1]
    mov [dock_lx2], ax
    mov ax, [vid_phm1]
    mov [dock_ly2], ax
    mov [dock_fc2], ax
    mov [dock_lc2], ax
    sub ax, DOCK_H-1
    mov [dock_ly1], ax
    mov [dock_rc], ax
    mov [dock_lc1], ax
    inc ax
    mov [dock_fc1], ax
    inc ax                      ; (two incs, a byte under `add ax, 2` in
    inc ax                      ; each of the two images - kernel size pass 19)
    mov [dock_c0], ax
    mov word [dock_thk], DOCK_H
    %2 dock_band                ; (each image's own hop: no resident shim -
    pop ax                      ; kernel size pass 14)
    ret
%endmacro
B3SECT
; BDKGO - `.boot3`'s KGO_PAIR hop (driver.inc's BSWK, which is defined after
; this file): ovl_dock_geom runs from dkb_geom's far call while `.boot3`
; lives (the blob's, through spl_gate, until BOOT3-PLAN wave 4), long after
; the splash's first tick, so cw_kretf is aboard
%macro BDKGO 1
    call b3_kgo
    dw %1
%endmacro
ovl_dock_geom:
    call ovd_geom
    retf
DOCK_GEOM ovd, BDKGO
section .text

; Fullscreen return has no settings module and never reads a disk.
dkb_band:
    push ax
    xor ax, ax                  ; a register store is a byte shorter than the
    mov [vid_band_x0], ax       ; immediate one, and AX is about to be reloaded
    mov ax, [vid_pw]
    mov [vid_band_xe], ax
    sub ax, DESK_ZXOFF          ; cell 0 (SPEC.md 26.9)
    mov [vid_desk_zx], ax
    mov ax, [vid_ph]
    sub ax, DOCK_H
    mov [vid_dock_y0], ax
    pop ax
    ret

; -----------------------------------------------------------------------------
; dock_apply - the SETTING moved: geometry, drive column, windows, strip
; in:  [dock_cfg] already written; gfx lock held by the caller, or at boot
; out: CF = 1 advanced module unavailable, basic fallback applied; registers
;      preserved. THE CALLER OWES THE REPAINT, which
;      is vid_switch's own contract: the Control Panel posts [cp_dirty]
;
; SPEC.md 30.5. wm_refit moves every window back inside the new band, and the
; raise caches go because a window that did not move can have had the strip
; stand up or lie down behind it.
; -----------------------------------------------------------------------------
; DOCK_APPLY %1, %2, %3, %4 - %1_apply and %1_reflow, written once (KSW_SECT,
; kernel.asm): CTRL.DRV's `dock` (the Dock page) and the boot blob's `bdk`
; (drv_boot's SYSTEM.CFG reader), %2/%3 the hops a resident `.text`/`.cold`
; callee is reached through, %4 the prefix of the wm_refit it calls. %1_apply
; is FAR (both callers `push cs / call`); %1_reflow is its near half
%macro DOCK_APPLY 4
%1 %+ _apply:
    push ax
    mov al, MOD_DOCK
    test byte [dock_cfg], DOCK_P_MASK | DOCK_F_AUTO
    jz .basic
    %3 mod_need
    jc .fell
    call far [DKFP]            ; dkx_hook: the image takes dkv over, and CF=0
    jmp short .apply
.fell:
    mov byte [dock_cfg], DOCK_P_BOTTOM ; live controls describe the fallback
    jmp short .apply           ; ...carrying mod_need's CF = 1 to the caller
.basic:
    call far [DKFP+4]          ; dkx_unhook: forget an open strip, then dkv
                               ; back to the kernel's own bodies, BEFORE the
                               ; claim goes. With nothing mounted this is
                               ; mod_gone's refusal, which is exactly right
                               ; and is why it needs no test - and is what
                               ; deleted the cw_dock_drop shim with it
    %3 mod_drop                ; no callback executing: settings owns gfx lock
    clc
.apply:
    pushf                     ; retain failure for CP; boot gets basic fallback
    call %1 %+ _reflow
    popf
    pop ax
    retf
%1 %+ _reflow:                  ; the far half it had in `.text` until kernel
    %2 dock_geom                ; size pass 13 (docs/plans/completed/ksp13/
    call %4 %+ _rowcalc         ; dispsw.md): one entry, not five shims
    call %4 %+ _refit
    %2 wm_su_drop_all
    %2 dock_force
    ret
%endmacro
section .modu                   ; the Dock page's (KSW_SECT, kernel.asm)
DOCK_APPLY dock, KSWK, KSWC, wm
section .text


dock_geom:      DKCALL DKI_GEOM
dock_band:      DKCALL DKI_BAND
dock_force:     DKCALL DKI_FORCE
dock_paint:     DKCALL DKI_PAINT
dock_px_hit:    DKCALL DKI_PX_HIT
dock_click:     DKCALL DKI_CLICK
dock_rclick:    DKCALL DKI_RCLICK
dock_slot_rect: DKCALL DKI_SLOT_RECT
dock_force_r:   DKCALL DKI_FORCE_R
dock_drop:      DKCALL DKI_DROP
gfx_hole_arm:   DKCALL DKI_HOLE_ARM

dock_pass:      DKCALL DKI_PASS
dock_hole_win:  DKCALL DKI_HOLE_WIN
dock_hole_sub:  DKCALL DKI_HOLE_SUB

; THE TABLE, at rest: every slot the kernel's own body, in this segment.
; dkx_unhook carries this same list and writes it back, so the only copy of
; it that is RESIDENT is the one being used. A far pointer rather than a near
; one because the mounted half is in another segment and `jmp far [mem]` is
; the one instruction that reaches either without a register, a push or a
; test - the 28 bytes of repeated KERNEL_SEG are what that buys.
dkv:
    dw dkb_geom,     KERNEL_SEG ; DKI_GEOM
    dw dkb_band,     KERNEL_SEG ; DKI_BAND
    dw db_force,     KERNEL_SEG ; DKI_FORCE
    dw db_paint,     KERNEL_SEG ; DKI_PAINT
    dw db_px_hit,    KERNEL_SEG ; DKI_PX_HIT
    dw db_click,     KERNEL_SEG ; DKI_CLICK
    dw db_rclick,    KERNEL_SEG ; DKI_RCLICK
    dw db_tile_rect, KERNEL_SEG ; DKI_SLOT_RECT
    dw dkb_force_r,  KERNEL_SEG ; DKI_FORCE_R
    dw dkb_ret,      KERNEL_SEG ; DKI_DROP - nothing to forget with no module
    dw dkb_ret,      KERNEL_SEG ; DKI_PASS - no strip hides without one
    dw dkb_ret,      KERNEL_SEG ; DKI_HOLE_ARM
    dw dkb_clc,      KERNEL_SEG ; DKI_HOLE_SUB - CF = 0: no hole, no overflow
    dw dkb_clc,      KERNEL_SEG ; DKI_HOLE_WIN - CF = 0: no window is under it
%if ($ - dkv) != DKI_N * 4 || DKI_HOLE_WIN + 4 != DKI_N * 4
  %error "dkv and the DKI_* offsets disagree"
%endif

dkb_clc:
    clc
dkb_ret:
    ret

dkb_force_r:
    call dock_live_hit
    jc db_force_x
    ret

; Shared rectangle queries need only the published geometry, even in basic mode.
dock_live_hit:                  ; dock_lx1..ly2 IS a WCR_* x1,y1,x2,y2 block
    push si
    mov si, dock_lx1
    call gfx_rect_hit
    pop si
    ret

dock_px_rect:
    mov ax, [dock_px1]
    mov cx, [dock_px2]
    mov bx, [dock_lc1]
    mov dx, [dock_lc2]
dock_swap_side:
    cmp byte [dock_side], DOCK_P_BOTTOM
    je .out
    xchg ax, bx
    xchg cx, dx
.out:
    ret


%else
; kern_small: no placement, no auto-hide and no DOCK.DRV (SPEC.md 30.5), so
; the basic renderer IS the Dock and its entry points are these names.
dock_force     equ db_force
dock_force_x   equ db_force_x
dock_paint     equ db_paint
dock_px_hit    equ db_px_hit
dock_click     equ db_click
dock_rclick    equ db_rclick
dock_tile_rect equ db_tile_rect
%endif

; Basic bottom Dock: independent of DOCK.DRV.
db_force:
    push ax                     ; THE WHOLE STRIP is db_force_x's span with
    push cx                     ; AX = 0 and CX = the last column, so this
    xor ax, ax                  ; enters that routine BELOW its own prologue
    mov cx, [vid_pwm1]          ; and lets its `.out` pop the pair we pushed.
%ifdef KERN_BIG                 ; (kern_small: the jump, for its .text parity)
    db 0xA9                     ; test ax, imm16: its immediate IS db_force_x's
%else
    jmp db_force_x.body
%endif
                                ; two pushes, so this falls into `.body` (no
                                ; flag is read there before a cmp writes one).
                                ; A REAL COUPLING, asserted below rather than
                                ; trusted: it was a `jmp` (kernel size pass 15)

db_force_x:
    push ax
    push cx
.body:
%if db_force_x.body - db_force_x != 2
  %error "db_force steps over db_force_x's two pushes with test ax, imm16: they must be the two bytes before .body (kernel size pass 15)"
%endif                          ; db_force enters HERE - see there
%ifdef REDRAWFULL
    xor ax, ax                  ; REFERENCE BUILD: every damage is the whole
    mov cx, [vid_pwm1]           ; strip, the behaviour this replaced
%endif
%ifdef KERN_BIG
    ; --- THE STRIP IS THE PRIMARY'S, AND SO IS ITS DAMAGE (SPEC.md 39.19.5) -
    ; The span comes from a CALLER - wm_paint_dmg hands over the damage a drag
    ; made - and that damage is in VIRTUAL coordinates, so on an extended
    ; desktop it runs straight past the primary's last column. db_paint then
    ; drew its rule and white field at [vid_dock_y0] across it, and the
    ; primary's dock ROW is inside the secondary's extent, so a full-width
    ; white band appeared across the second monitor on every drag. db_force
    ; already clamped; this is the entry that did not, and clamping HERE is
    ; what makes it true of every caller rather than of the ones that
    ; remembered. The second monitor carries no menu bar (39.19.3) and it
    ; carries no dock either.
    cmp cx, [vid_pwm1]
    jbe .xok
    mov cx, [vid_pwm1]
.xok:
    cmp ax, cx
    ja .out                     ; wholly past the primary: nothing to restore.
                                ; STAYS INSIDE THE %ifdef - it is unreachable
                                ; without the clamp above it, the one caller
                                ; passing x1 <= x2 by construction
                                ; (wm_paint_dmg), and kern_small pays 4 bytes
                                ; for a test it cannot fail
%endif
    cmp ax, [dock_dx1]          ; SIGNED, because empty is 07FFFh..08000h -
    jge .u2                     ; db_px_add's own compares, on the other span
    mov [dock_dx1], ax
.u2:
    cmp cx, [dock_dx2]
    jle .out
    mov [dock_dx2], cx
.out:
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; db_paint - bring the strip up to date: the rule and white field when the
;              damage span says they are owed, then every tile whose key moved
; in:  nothing (caller holds the gfx lock)
; out: CF = 1 if any pixel was drawn, CF = 0 if the strip was already right.
;      All registers preserved; [gfx_color] restored.
; -----------------------------------------------------------------------------
db_paint:
    call wm_fs_vis              ; a visible fullscreen window is OVER the strip
    jnc .go                     ; (SPEC.md 11.2). Same reasoning as
    call db_force             ; menu_draw_bar's guard: whether the dock is on
    clc                         ; screen is a fact about the screen - and while
    ret                         ; one is up our pixels are being destroyed, so
                                ; the whole strip is owed when it goes. That is
                                ; how wm_paint_all stopped needing db_force:
                                ; its dither no longer reaches us (SPEC 30.3.2)
                                ; and this is the only other thing that can.
                                ; CF = 0, "nothing was drawn", which is what
                                ; wm_dock_under needs to hear
.go:
    call kent_di                ; = push ax/bx/cx/dx/si/di. SI is spent -
                                ; the forced span's bound in `.zap`, then the
                                ; count of what drew (.scan1/.scan0) - and
                                ; ax..di is the shared epilogue ladder's own
                                ; run, which is what kret_di wants

    mov al, [gfx_color]         ; byte-only read: gfx_lock_flag lives next
    push ax                     ; door. ON THE STACK, not in .bss, and that
                                ; rests on db_paint having EXACTLY ONE EXIT
                                ; below `.go` - the pen's `pop` and kret_di's
                                ; six at the bottom. The wm_fs_vis refusal
                                ; returns ABOVE this, and the CF answer is set
                                ; between the two. A second
                                ; early return added below here leaks a word
                                ; onto the UI task's stack on every db_paint,
                                ; which is a slow death nothing in the tree
                                ; would report. See the matching `pop ax`.
    mov ax, 07FFFh              ; ...and nothing of the strip is painted YET
    mov cx, 08000h              ; (SPEC.md 30.3.3): [dock_px1]/[dock_px2] are
    mov [dock_px1], ax          ; (the same two registers carry the sentinel
    mov [dock_px2], cx          ; into `.full`'s exchange: wm_top and
                                ; inst_win_owner preserve both - kernel size
                                ; pass 9, five bytes and two immediates fewer)
                                ; this pass's answer, not the last one's, and
                                ; EMPTY is the inverted bounding box 07FFFh..
                                ; 08000h so that db_px_hit's signed compares
                                ; refuse every rect rather than accepting all
                                ; of them - the same idiom wm_dmg_bands uses.
                                ; Inlined: db_px_add and db_px_tile grow
                                ; this pair and had one caller each, but this
                                ; had ONE caller in the whole tree

    call wm_top                 ; who owns the frontmost visible window? Its
    xor di, di                  ; tile gets the active mark (0 = nobody), and
    or bx, bx                   ; every tile's key depends on it, so it is
    jz .noact                   ; resolved before the first one is tested.
    call inst_win_owner         ; DI = its instance record, or 0 - and the
.noact:                         ; `or bx,bx` guard must stay, because
    mov [dock_act], di          ; inst_of_win compares I_WIN against BX and
                                ; BX = 0 would match a live instance with no
                                ; window. ONE store, both ways round

.full:                          ; somebody drew over us: the rule and field
                                ; they covered, and the tiles they reached.
                                ; THE SPAN IS SPENT HERE, at the top, where
                                ; [dock_full]'s clear used to be - a db_force
                                ; arriving mid-paint then unions onto the fresh
                                ; sentinel and re-arms the NEXT pass, where a
                                ; reset at the BOTTOM would union into the live
                                ; span and be wiped by it: a lost repaint.
                                ;
                                ; The exchange is BRACKETED because two words
                                ; are two instructions: with only one of them
                                ; reset, a force unioning in has its other end
                                ; overwritten by our second store and the pair
                                ; comes out empty either way round - the same
                                ; lost repaint through a window one instruction
                                ; wide instead of a whole paint. Three bytes
                                ; make it a construction rather than a smaller
                                ; argument; the gfx lock is believed to close
                                ; the window as well, and this does not depend
                                ; on believing it. `pushf`/`popf`, never
                                ; `cli`/`sti` - the caller's IF is its own.
                                ; AX:CX = 07FFFh:08000h still, from above
    pushf
    cli
    xchg ax, [dock_dx1]
    xchg cx, [dock_dx2]
    popf
    cmp ax, cx                  ; empty (x1 > x2) is "nothing drew over us"
    jg .scan0                   ; ...and SI, the count of what DID draw, is
                                ; set at .scan1/.scan0 below: 1 for this
                                ; span, 0 without one (kernel size pass 21)
    call db_px_add            ; ...over exactly this span, and it is the
                                ; span a window has to overlap to be damaged
                                ; by it (SPEC.md 30.3.3)

    ; FOUR REGISTER CONTRACTS CARRY THE NEXT TWELVE LINES, and they are
    ; named here because the day one of them is loosened this reads as a
    ; drawing bug rather than as what it is. AX and CX still hold
    ; [dock_dx1]/[dock_dx2] from the call above; DX comes back from gfx_hline
    ; still holding [vid_dock_y0]. The four:
    ;   db_px_add   "every register preserved"          (its header above)
    ;   thm_ink/thm_bg "clobbers: nothing (flags preserved)" (vga12.inc)
    ;   gfx_hline     "clobbers: flags"                   (vga12.inc)
    ;   gfx_fill      "clobbers: flags"                   (vga12.inc)
    ; Four memory reads off this path, and it is the [dock_full] path - the
    ; one somebody drawing over the strip takes.
    call thm_ink
    mov bx, cx                  ; the rule, over the damaged span only
    mov dx, [vid_dock_y0]
    call gfx_hline

    call thm_bg
    mov bx, dx                  ; ...and the white field under it, down to
    inc bx                      ; the last row. DX is gfx_hline's own y, given
    mov dx, [vid_phm1]          ; back untouched
    call gfx_fill

    mov dx, ax                  ; ...and the tiles it actually covered: a
    mov si, cx                  ; tile outside the damage still has its
                                ; pixels, so its key is still the truth.
                                ; DX/SI = the SPAN, in registers, because the
                                ; xchg above has already put the sentinel back
                                ; in [dock_dx1]/[dock_dx2] - AX and CX have
                                ; carried it since `.full` (db_px_add is
                                ; "every register preserved", gfx_hline and
                                ; gfx_fill are "clobbers: flags"). Net zero
                                ; bytes and two register compares an iteration
                                ; instead of two memory ones: the two `mov`s
                                ; here cost exactly the four the body saves
    mov ax, DOCK_X0
    mov di, dock_ck
    mov cx, INST_MAX
.zap:
    mov bx, ax
    add bx, DOCK_TILE_W-1
    cmp bx, dx
    jb .znext                   ; wholly left of the damage
    cmp ax, si
    ja .scan1                   ; wholly right of it - AND SO IS EVERY TILE
                                ; AFTER IT, because AX walks left to right by
                                ; DOCK_STEP. Free: the same 2-byte `ja`, and
                                ; it skips up to eleven passes of this body on
                                ; the commonest damage shape (SPEC.md 30.3.1's
                                ; own example, a window closing in one corner)
    and word [di], 0            ; (`and`: a byte under `mov`, and the add
.znext:                         ; below writes the flags - kernel size pass 16)
    add ax, DOCK_STEP
    inc di
    inc di
    loop .zap

.scan1:                         ; WHAT DREW, COUNTED IN SI: the span is spent
    mov si, 1                   ; (it was the zap's bound), and SI is touched
    SKIPF2                      ; by nothing in the tile walk below - so the
.scan0:                         ; count that was [dock_drew], a .bss byte with
    xor si, si                  ; a 5-byte store, two 4-byte `inc`s and a
                                ; 5-byte compare, is a register (kernel size
                                ; pass 21, -10). SKIPF2 is test ax, imm16 over
                                ; the `xor`: flags only. kent_di banked SI
.scan:
    mov di, inst_tab            ; one tile per live record, stable slots
    mov bx, dock_ck             ; ...and ITS KEY BESIDE IT: BX walks the side
                                ; table rather than indexing it, which spends
                                ; no shift and no 16-bit displacement per
                                ; iteration. BX costs no new push (db_paint
                                ; already banks it) and every callee in this
                                ; loop preserves it - db_key touches only AX,
                                ; db_erase_tile and db_draw_tile bank bx
                                ; and leave through kret_dx / kret_di, and
                                ; the three bodies written in below (the span,
                                ; the ring, the body) bank it themselves
    xor cx, cx                  ; CX = instance index
.tile:
    call db_key               ; AX = what this tile should look like, or 0
    mov dx, [bx]                ; for no tile at all (SPEC.md 29.2 rule 3)
    cmp ax, dx
    je .next                    ; already drawn that way
    mov [bx], ax
    inc si                      ; ...and something drew (at most 1 + INST_MAX)
    push ax                     ; db_px_tile, written in (kernel size pass 16,
    push bx                     ; -2): this tile's columns join the painted
    push cx                     ; span, wherever it stands - a tile outside the
    push dx                     ; forced span still puts pixels down, so the
    call db_tile_rect           ; span is the UNION of the two (SPEC.md
    call db_px_add              ; 30.3.3). All four banked: db_tile_rect eats
    pop dx                      ; BX and DX, and DX carries the OLD key across
    pop cx                      ; the `xor dx, ax` below; CX is the index, AX
    pop bx                      ; the key, and db_px_add reads AX and CX only
    pop ax

    xor ax, dx                  ; AX = what MOVED (SPEC.md 30.3), DX = the key
                                ; it WAS. The diff lives in the ACCUMULATOR
                                ; because `test ax,imm16` is 3 bytes where
                                ; `test dx,imm16` is 4, and `test al,imm8` 2
                                ; where `test dl,imm8` is 3 - three sites
%ifdef REDRAWFULL
    jmp short .rebuild          ; REFERENCE BUILD: erase and rebuild any tile
%endif                          ; that changed at all, the behaviour this
                                ; replaced
    test ax, DOCK_K_ID
    jnz .rebuild                ; the icon changed, or the tile came or went

    test al, DOCK_K_ACT         ; --- only the marks moved: the ICON IS NOT
    jz .mini                    ; TOUCHED, and neither is the frame or the
                                ; white around them. Both marks are their own
                                ; inverse, so putting one on and taking it off
                                ; are the same operation - which is the whole
                                ; reason the erase existed.
    push ax                     ; THE RING (db_xor_ring until kernel size pass
    push bx                     ; 16, written in with the body below: -9): the
    push cx                     ; active mark, the inner frame. AX, BX and CX
    call db_mark_rect           ; banked - the diff is tested again at .mini -
    call gfx_xor_rect           ; and DX not: the old key is dead on this path
    pop cx
    pop bx
    pop ax
.mini:
    test al, DOCK_K_MINI
    jz .next
    push bx                     ; THE BODY: the minimized mark, the whole
    push cx                     ; interior. AX and DX are dead from here to
    call db_mark_rect           ; .tile's reload
    call gfx_xor_fill
    pop cx
    pop bx
    jmp short .next

.rebuild:
    call db_erase_tile        ; a new icon is not a superset of the old one,
                                ; so this one does start from white. It
                                ; preserves AX itself (push ax .. kret_dx), so
                                ; the bracket that used to be here was dead
    cmp ax, dx                  ; new == diff XOR old, so "new == 0" is
    je .next                    ; "diff == old": the tile went away, and
                                ; erased is all it needed
    call db_draw_tile         ; in: CX = index, DI = record
.next:
    add di, I_RECSZ
    inc bx
    inc bx
    inc cx
    cmp cx, INST_MAX
    jb .tile

    pop ax                      ; the pen, saved at `.go` - see there for the
    mov [gfx_color], al         ; one-exit invariant this rests on. AH is dead
                                ; (AX itself is popped by the rung below).
    neg si                      ; THE CF ANSWER BEFORE THE POPS - `pop` spends
                                ; no flag, which twenty other sites in this
                                ; kernel already depend on (font.inc:629
                                ; writes the property down, and disk.inc:5725
                                ; puts a FAR CALL between the `clc` and its
                                ; rung). `neg` sets CF exactly when its
                                ; operand is non-zero, so CF is "something
                                ; drew" - the `cmp x, 1 / cmc` this was
    jmp kret_di                 ; pops di, si, dx, cx, bx, ax: `.go`'s push run

; -----------------------------------------------------------------------------
; db_px_add  - grow the painted span to cover x AX..CX as well (inclusive)
; (db_px_tile, its tile's columns, is written into db_paint's one call site)
; out: nothing; every register preserved (db_px_add spends flags, which no
;      caller of it needs)
;
; SPEC.md 30.3.3. [dock_px1]/[dock_px2] is what db_paint PUT PIXELS ON in
; the pass that has just run, which is not [dock_dx1]/[dock_dx2]: that pair is
; what somebody drew OVER US and is only half the answer, because a tile whose
; key moved is repainted wherever it stands, damage or no damage.
;
; **Empty is 0x7FFF..0x8000**, so an untouched span refuses every rect through
; db_px_hit's signed compares rather than accepting all of them - the same
; empty-bounding-box idiom wm_dmg_bands uses, and now the damage span's too
; (see db_force_x). There is no dock_px_none: emptying the span is two
; immediate stores and it had exactly ONE caller in the tree, so it is written
; out at the top of db_paint where the reason for it is.
; -----------------------------------------------------------------------------
db_px_add:
    cmp ax, [dock_px1]
    jge .x2
    mov [dock_px1], ax
.x2:
    cmp cx, [dock_px2]
    jle .out
    mov [dock_px2], cx
.out:
    ret


; -----------------------------------------------------------------------------
; db_px_hit - does this rect overlap the strip db_paint just painted?
; in:  AX = x1, BX = y1, CX = x2, DX = y2 - inclusive, VIRTUAL coordinates
; out: CF = 1 = the strip was drawn under it, so it owes a redraw;
;      all registers preserved
;
; SPEC.md 30.3.3. wm_dmg_wins asked `y + h >= [vid_dock_y0]` and marked the
; window on that alone, which is wrong in two directions at once and both of
; them cost a whole window repaint, W_PAINT included.
;
;   - The strip is painted over a SPAN (30.3.1) and the test had no x in it,
;     so a window over one end of the strip was redrawn because something
;     moved at the other end.
;   - The strip is the PRIMARY's and this rect is virtual (39.19.5), so on an
;     extended desktop a window on the second monitor - which has no dock at
;     all - was marked for reaching the primary's dock ROW. That is the
;     expensive one: a window across the seam can hold no raise cache
;     (39.14.8), so its redraw is a full W_PAINT rather than a ~10 ms blit.
;
; So it is an ordinary rect overlap against the strip that was drawn: the
; painted span in x, and [vid_dock_y0]..[vid_phm1] in y, the primary sitting
; at the virtual origin by construction (39.16). A one-display machine reads
; [vid_phm1] = [vid_hm1] and the y half is exactly what it always was.
; -----------------------------------------------------------------------------
db_px_hit:
%ifdef REDRAWFULL
    cmp dx, [vid_dock_y0]       ; THE REFERENCE BUILD (SPEC.md 30.3.3): every
    jge .yes                    ; window whose rect reaches the strip's rows,
    clc                         ; anywhere on the desktop, as this asked before
    ret                         ; the span and the primary's own bounds
.yes:
    stc
    ret
%else
    cmp ax, [dock_px2]
    jg .no
    cmp cx, [dock_px1]
    jl .no
    cmp bx, [vid_phm1]
    jg .no                      ; below the primary altogether: a second
                                ; monitor stacked under it carries no strip
    cmp dx, [vid_dock_y0]       ; THE LAST TEST IS THE ANSWER: CF = 1 says the
    cmc                         ; rect's y2 is above the rule, so `cmc` leaves
    ret                         ; CF = "it reaches the strip". The other three
                                ; stay SIGNED and must: [dock_px1]/[dock_px2]
                                ; carry the 07FFFh/08000h empty sentinel. This
                                ; one is a window's y2 out of wm_win_rect
                                ; ([si+W_Y] + [si+W_H], at or below the menu
                                ; bar with a positive height) against
                                ; [vid_dock_y0], which is 176..456 - so
                                ; signed-less and unsigned-below agree over
                                ; every reachable input, and a negative y2
                                ; could only ever cost a wasted repaint
                                ; (SPEC.md 30.3.3's safe direction)
.no:
    clc
    ret
%endif

; -----------------------------------------------------------------------------
; db_key - what tile i should look like, in one word
; in:  CX = instance index, DI = its record
; out: AX = the key, 0 = this slot has no tile
; clobbers: AX (the output) and flags - which is strictly LESS than it used to
;           (it banked BX and CX for two scratch values it no longer needs), so
;           no caller can be surprised. There is one caller.
;
; Everything db_draw_tile reads: the icon it blits, and the two bits that
; decide the marks around it. The icon pointer is rotated rather than added so
; that its high bits reach the low end of the word, which spreads the identity
; over the whole word instead of leaving it in the high bits alone.
;
; **That rotation is NOT what makes a freed-and-refilled slot safe, and the
; sentence that used to say so was wrong**: every package's I_ICON is
; I_ICO_PKG or 0 (loader step 9's one store), so two different PACKAGES in one slot
; key identically whatever the rotation does. What actually protects the case
; is SPEC.md 30's own guarantee - every dock-state transition rides a wm_show,
; wm_front, wm_hide or wm_destroy repaint and all four call db_paint
; unconditionally, so the slot goes to key 0 and back, and the intermediate
; paint is the redraw.
;
; **The marks own bits 0..2 and the identity owns the rest** (SPEC.md 30.3).
; The rotation used to XOR the icon's top three bits straight into the mark
; bits, which is fine for "did anything change" and useless for "what
; changed" - so those three are FOLDED into the high byte instead of landing
; on top of the marks. Nothing is lost and one thing is gained: old XOR new
; now names the difference, and a key of 0 means 'no tile' by construction
; rather than by the bump this used to need.
; -----------------------------------------------------------------------------
db_key:
%ifdef KERN_BIG
%if I_STATE != 0 || I_FLAGS != 1
  %error "db_key reads I_STATE and I_FLAGS as ONE word at the record's start"
%endif
    mov ax, [di]                ; AL = I_STATE, AH = I_FLAGS: live only -
    and ah, IF_DESK             ; dying and free records have no tile
    dec ax                      ; (SPEC.md 29.2 rule 3) - and nor does a DESK
    jnz .none                   ; instance (SPEC.md 30, 11.103). 1 exactly
                                ; when it is live and no widget, so the DEC
                                ; answers both: two bytes under two tests
                                ; (kernel size pass 13)
%else
    xor ax, ax
    cmp byte [di+I_STATE], 1    ; live only - dying and free records have no
    jne .out                    ; tile (SPEC.md 29.2 rule 3)
%endif
    mov ax, [di+I_ICON]
    rol ax, 1                   ; x3 - the pointer's high bits reach the low
    rol ax, 1                   ; end. THREE 1-BIT ROTATES: 6 bytes against
    rol ax, 1                   ; `mov cl,3` + `rol ax,cl` + the push/pop of
                                ; CX they need, which is also 6 - and 6 clocks
                                ; against 20 on an 8088
    xor ah, al                  ; the WHOLE low byte folds up, not just its
                                ; bottom three - so no BL and no push bx. The
                                ; five extra bits fold into a byte that is
                                ; pure identity, which changes the hash's
                                ; spread and not its meaning: over all 65,536
                                ; I_ICON values x the four mark combinations
                                ; the collision CLASSES are bit-for-bit the
                                ; old ones (8,192 distinct keys, max class 8),
                                ; so a tile the old code noticed as changed is
                                ; noticed by this one and vice versa
    and al, (DOCK_K_ID & ~DOCK_K_LIVE) & 0FFh
    inc ax                      ; = or al, DOCK_K_LIVE: bit 0 is clear after
                                ; the AND, so this cannot carry out of AL
    test byte [di+I_FLAGS], 1
    jz .nomini
    or al, DOCK_K_MINI          ; minimized: the interior inverts
.nomini:
    cmp di, [dock_act]
    jne .out
    or al, DOCK_K_ACT           ; active: the border doubles
.out:
    ret
%ifdef KERN_BIG
.none:
    xor ax, ax                  ; AX = 0 is "no tile"
    ret
%endif

; -----------------------------------------------------------------------------
; db_tile_x - tile i's left edge
; in:  CX = instance index
; out: AX = x
; clobbers: BX (flags)
; -----------------------------------------------------------------------------
db_tile_x:
    mov ax, cx                  ; tile left = DOCK_X0 + index*DOCK_STEP
    mov bl, DOCK_STEP           ; (28 is not a power of two: multiply)
    mul bl                      ; AX = AL*BL - index <= 11, fits AL
    add ax, DOCK_X0
    ret

; -----------------------------------------------------------------------------
; db_tile_rect - tile i's rect: db_erase_tile's own fill, db_px_tile's
;                  span, and SPEC.md 11.99's minimize zoom
; in:  CX = instance index
; out: AX/BX/CX/DX = x1,y1,x2,y2 inclusive
; clobbers: the outputs and flags
;
; Lifted out of db_erase_tile rather than open-coded a second time, for
; db_hit's reason (SPEC.md 30.2): where a tile IS has one answer here, not
; one per caller that can drift from the others.  It was `%ifdef WM_ANIM`
; while the zoom was its only caller and db_erase_tile kept the copy it had
; been lifted from - so the file carried the routine AND the thing it
; replaced.  It is unconditional now: kern_small pays 4 bytes for a routine
; its zoom never calls, and kern_big saves 14.
; -----------------------------------------------------------------------------
db_tile_rect:
    call db_tile_x            ; AX = tile left
db_rect_ax:                   ; ...and the arithmetic ALONE, for a caller
                                ; that already holds the left edge in AX -
                                ; db_draw_tile's frame, and db_mark_ax
                                ; below. desk.inc's desk_zone_rect /
                                ; desk_rect_ax is the same shape one module
                                ; along (a different section, so nothing
                                ; merges - only the idiom is shared). Costs
                                ; nothing: a second entry point, not a
                                ; routine, and the body below has no NASM
                                ; local for this label to re-parent
    mov cx, ax
    add cx, DOCK_TILE_W-1
%ifdef DOCK_OPT
    mov bx, [dock_c0]
%else
    mov bx, [vid_dock_ty0]
%endif
    lea dx, [bx+DOCK_TILE_H-1]  ; (flags are clobbered by contract: pass 21,
    ret                         ; -2)

; -----------------------------------------------------------------------------
; db_erase_tile - white out tile i's rect
; in:  CX = instance index; gfx lock held by the caller
; out: nothing (all registers preserved)
;
; A tile is redrawn from white because its marks are not nested: going from
; active to plain has to remove the inner frame, and going from minimized to
; plain has to un-invert an interior that a second XOR would only re-invert
; if the tile had not also been redrawn underneath it.
; -----------------------------------------------------------------------------
db_erase_tile:
    push ax
    push bx
    push cx
    push dx
    call db_tile_rect         ; AX/BX/CX/DX = the whole tile
    jmp wm_grow_erase.fill      ; ...and wm_grow_erase's own last three lines:
                                ; the ground pen, the fill, the same four pops
                                ; (kernel size pass 14, -6)

; -----------------------------------------------------------------------------
; db_xor_ring - toggle tile CX's ACTIVE mark   (the inner frame)
; db_xor_body - toggle tile CX's MINIMIZED mark (the whole interior)
; BOTH WRITTEN INTO db_paint's tile loop, their one caller each (kernel size
; pass 16); what follows is why the two XORs are sound.
; in:  CX = instance index; gfx lock held by the caller
; out: nothing (all registers preserved)
;
; Both are exactly the rect db_draw_tile draws that mark in, and both are
; XOR, so they compose in either order and each undoes itself (SPEC.md 30.3).
;
; The ring is sound because the inner frame's four edges never touch the icon
; - the body is 16x16 at +4,+2 inside a 24x20 tile, clearing the frame by 2px
; and 1px - so every pixel it writes is plain background, white normally and
; black under an inverted interior. XOR is right in both cases, which is why
; the minimized state needs no branch here.
; -----------------------------------------------------------------------------

; db_mark_rect - the tile interior both marks live in
; in:  CX = instance index
; out: AX = x1, BX = y1, CX = x2, DX = y2
db_mark_rect:
    call db_tile_x            ; AX = tile left (clobbers BX)
db_mark_ax:                   ; ...and the same rect from a caller ALREADY
                                ; holding the tile's left edge in AX, which is
                                ; db_draw_tile's two inner rects. No NASM
                                ; local in the body below, so nothing is
                                ; re-parented by the label.
    call db_rect_ax           ; THE MARK RECT IS THE TILE RECT INSET 1px on
    inc ax                      ; every side: (L+1, T+1, L+22, T+18) either
    inc bx                      ; way, and it was written out from scratch
    dec cx                      ; here rather than derived
    dec dx
    ret

; -----------------------------------------------------------------------------
; db_draw_tile - one tile: frame + icon (+ XOR invert when minimized)
; in:  CX = instance index, DI = instance record (I_STATE = 1); gfx lock
;      held by the caller
; out: nothing (all registers preserved; module internal)
; -----------------------------------------------------------------------------
db_draw_tile:
    call kent_di                ; = push ax/bx/cx/dx/si/di: DI is not spent
                                ; here, and banked so the exit is the shared
                                ; ladder's whole run (kernel size pass 21, -2;
                                ; a tile REDRAW - its key moved - ~40 cycles
                                ; against a frame and a masked icon blit)

    call db_tile_x
    mov si, ax                  ; SI = tile left for the duration

    call thm_ink                ; "clobbers: nothing (flags preserved)", so AX
    call db_rect_ax           ; is STILL the tile left here: the 1px tile
    call gfx_frame              ; frame IS the tile rect, and gfx_frame is
                                ; "clobbers: flags", so the rect survives it

    mov cx, ax                  ; icon at (left+4, top+2): 16x16 body, off the
    add cx, 4                   ; rect's own x1/y1, which gfx_frame gave back
    lea dx, [bx+2]              ; (a byte under `mov dx, bx / inc / inc`, and
    push si                     ; no flag below is read: kernel size pass 18)
    call inst_icon_ptr          ; SI -> 64 bytes in OUR segment, staged if
    jnc .icon                   ; this instance's body lives in LOW_SEG
    mov si, ico_app16 + 2       ; generic fallback: skip the library
.icon:                          ; record's 2-byte header (SPEC.md 25/30)
    call icon_draw16
    pop si

    cmp di, [dock_act]          ; active: a second frame just inside the
    jne .mini                   ; first, which reads as a heavier border and
    call thm_ink                ; costs no colour (SPEC.md 39.4). The icon
    mov ax, si                  ; body is at +4,+2 and 16x16, so it clears
    call db_mark_ax           ; both new edges by 2px and 1px
    call gfx_frame

.mini:
    test byte [di+I_FLAGS], 1   ; minimized: invert the tile interior
    jz .done
    mov ax, si
    call db_mark_ax
    call gfx_xor_fill

.done:
    jmp kret_di

; -----------------------------------------------------------------------------
; db_hit - which tile is under a point? (SPEC.md 30/30.2)
; in:  CX = x, DX = y (absolute)
; out: CF = 1 the point is not in the strip at all;
;      CF = 0 the strip owns it, and DI = the LIVE instance record under the
;      pointer - or DI = 0 for the bare strip, the gap between two tiles, a
;      slot past the last, and an empty or dying one.
; clobbers: AX, DI (DI the output)
;
; Lifted whole out of db_click when the right button wanted the same find
; (SPEC.md 30.2). Factored rather than copied because "which records have a
; tile" is one question - SPEC.md 29.2 rule 3 - and a second copy of the
; answer is a second place for a dying record to be offered a menu.
; -----------------------------------------------------------------------------
db_hit:
    push bx
    cmp dx, [vid_dock_y0]
%ifdef DOCK_OPT
    jb .miss
    cmp dx, [vid_phm1]
    ja .miss
    cmp cx, [vid_pwm1]
    ja .miss                   ; another display never owns a Dock tile
%else
    jb .out                    ; kern_small has one display (SPEC.md 39.19)
%endif

    xor di, di                  ; in the strip, no tile yet
    mov ax, cx
    sub ax, DOCK_X0             ; left of the first tile: the `sub`'s borrow
    jb .in                      ; IS the unsigned compare (kernel size pass
                                ; 18: the `cmp cx` was 3 bytes; AX is a
                                ; clobber, and .in sets CF itself)
    mov bl, DOCK_STEP           ; slot = (x - DOCK_X0) / DOCK_STEP
    div bl                      ; AL = slot, AH = within-slot x
    cmp ah, DOCK_TILE_W         ; in the gap between tiles?
    jae .in
    cmp al, INST_MAX            ; past the last slot?
    jae .in
    call inst_ptr               ; DI = record (in: AL = index; AX survives)
%ifdef KERN_BIG
    call db_key                 ; AX = 0: no tile - empty, dying or a DESK
    or ax, ax                   ; instance (SPEC.md 30). "Which records have
    jnz .in                     ; a tile" is ONE question (SPEC.md 29.2 rule
                                ; 3), and db_key already asks all of it -
                                ; three bytes under asking it again here
                                ; (kernel size pass 13). AX is not an output
                                ; (kernel size pass 17: nothing read the slot)
%else
    cmp byte [di+I_STATE], 1
    je .in                      ; live: DI is the answer
%endif
    xor di, di                  ; empty or dying: no tile here
.in:
%ifdef DOCK_OPT
    SKIPF1                      ; CF = 0 over .miss's stc - test al, imm8 reads
.miss:                          ; AL and writes no register - and both into the
    stc                         ; ONE exit (kernel size pass 16, -2)
%else
    clc                         ; ...and falls into the exit the miss jumps to
%endif
.out:
    pop bx
    ret

; -----------------------------------------------------------------------------
; db_click - hit-test a click against the strip (SPEC.md 30)
; in:  CX = x, DX = y (absolute); NO lock held (takes it internally)
; out: CF = 1 the click was consumed (anywhere in the strip, tile or not),
;      CF = 0 not in the dock. All registers preserved.
;
; **The tile is a TOGGLE** (SPEC.md 30.4): the click does whatever the tile's
; own mark says is not currently true. Minimized (inverted interior) ->
; inst_restore; ACTIVE (doubled border - this instance owns the frontmost
; visible window) -> inst_minimize; anything else -> wm_front. The active
; tile used to call wm_front on a window that was already frontmost, which
; repaints no window at all (SPEC.md 11.90) - a click that consumed itself
; and did nothing.
;
; Two things about the active test. It asks wm_top HERE rather than reading
; [dock_act], which is db_paint's scratch and valid only inside the paint
; that resolved it - the retired dialog's fdlg_sel_bar rule about
; [fdlg_shown] (SPEC.md 30.4) in another module. And it compares WINDOWS
; where db_key compares records: inst_bind_win is the only writer of I_WIN
; and of wm_owner and writes both together, so wm_top == [di+I_WIN] and
; inst_win_owner(wm_top) == di cannot disagree - this is the same predicate
; the tile's own mark is drawn from, taken the cheaper way round.
;
; A window hidden WITHOUT being minimized is never wm_top's answer (it counts
; visible windows only), so it still takes the wm_front path exactly as
; before.
; -----------------------------------------------------------------------------
db_click:
    call kent_di                ; AX..DI, though DX and SI are not spent here:
                                ; the frame db_rclick shares the tail below
                                ; with, kret_di's (kernel size pass 17: five
                                ; pushes and `pop di / jmp kret_dx` were -3)

    call db_hit               ; DI = the live instance under the pointer
    jc .miss
    or di, di
    jz .consumed                ; bare strip, gap or dead slot: consumed no-op

    call gfx_lock               ; ONE bracket for all three commands, and the
                                ; I_FLAGS read is now INSIDE it - which is
                                ; where a read of a record the lock protects
                                ; belongs. gfx_lock is "clobbers: flags" and
                                ; preserves DI, which the restore arm below
                                ; already relied on
    test byte [di+I_FLAGS], 1
    jz .front
    call inst_restore           ; minimized: restore (clears bit0, wm_show).
    jmp short .fdone            ; in: DI = record; lock held

.front:
    mov cx, [di+I_WIN]          ; visible: front it - or minimize it, if it is
    jcxz .fdone                 ; already the front one (SPEC.md 30.4). CX is
                                ; free (the click x is on the stack) and holds
                                ; the window across wm_top, which answers in BX
    call wm_top                 ; BX = the frontmost VISIBLE window, or 0
    cmp bx, cx
    mov bx, cx                  ; mov does not touch flags: BX = our window for
    je .fmin                    ; whichever of the two calls is taken
    call wm_front               ; in: BX
    jmp short .fdone
.fmin:
    call inst_minimize          ; in: BX; sets I_FLAGS bit0 and wm_hides, so
                                ; the tile inverts (SPEC.md 30.3) and the
                                ; repaint is 11.91's over the vacated frame
.fdone:
    call gfx_unlock

.consumed:                      ; --- THE SHARED TAIL. db_rclick jumps in
    stc                         ; HERE and at `.miss`, and both open on
    SKIPAL1                     ; `call kent_di` - which is now this label's
.miss:                          ; CONTRACT, enforced by nothing but the
    clc                         ; comment at both ends. SKIPAL1 is mov al,
.out:                           ; imm8 over the clc - CF stays 1, and AL is
    jmp kret_di                 ; the ladder's to put back (kernel size pass 16)

; -----------------------------------------------------------------------------
; db_rclick - right-press on the strip: a tile's context menu (SPEC.md 30.2)
; in:  CX = x, DX = y (absolute); NO lock held (takes it internally)
; out: CF = 1 the press was consumed (anywhere in the strip, tile or not),
;      CF = 0 not in the dock. All registers preserved.
;
; One item, 'Close': the close box of SPEC.md 13 reached from the dock, which
; is the only way to quit an application without first restoring its window
; off the strip. It is anchored at the press x and JUST ABOVE the strip
; (DOCK_CTX_H), so it does not land on the tile it is asking about - the one
; place this departs from fm_rclick, which anchors on the press outright
; because a Disk window's rows are nowhere near a screen edge. The strip's
; own background is
; consumed and drops NOTHING - a press there is neither a tile nor the
; desktop, and a menu about no application would be a menu with nothing in it.
;
; **The record's STATE does not survive the tracker; its address does.**
; menu_popup holds the button and yields (SPEC.md 12.4), so a package worker
; can reach inst_task_die and leave the record this menu is about (it is
; freed by the UI task's close pass since BR-4, after this menu). The
; pointer itself is a slot of the static inst_tab (inst_ptr is arithmetic
; and nothing else), held in DI, which menu_popup preserves - so what is
; re-tested afterwards is I_STATE = 1, before anything is done to it. (It
; banked the slot and called inst_ptr again until kernel size pass 17: the
; same address.) Nothing can refill the slot in that window - inst_alloc
; runs on the UI task, which is standing inside menu_drop - so the state
; test is sufficient and the I_WIN test after it is insurance.
;
; Unbilled, exactly like menu_track and fm_rclick (SPEC.md 13): a held
; button's dwell time is nobody's CPU cost, and the command that follows
; destroys the very record it would be charged to.
; -----------------------------------------------------------------------------
db_rclick:
    call kent_di                ; the same frame db_click has, because this
                                ; routine ENDS IN ITS TAIL

    call db_hit               ; DI = the live instance under the pointer
    jc db_click.miss
    or di, di
    jz db_click.consumed      ; bare strip: consumed, and no menu

    call gfx_lock               ; menu_popup is "clobbers: AX (the result);
    mov dx, [vid_dock_y0]       ; everything else preserved", so DI - the
    sub dx, DOCK_CTX_H          ; record - comes back as db_hit left it. The
    mov bx, dock_ctx_items      ; menu sits ABOVE the strip rather than on it:
    mov ax, DOCK_CTX_N          ; CX, the press x, is still the anchor
    call menu_popup             ; CF = 1 nothing chosen; else AL = the item,
    jc .rdone                   ; and 'Close' is the only one there is

                                ; the tracker yielded: take the record only
    cmp byte [di+I_STATE], 1    ; if it is still live (kernel size pass 17:
                                ; DI is the same slot's record, so the slot
                                ; is no longer banked and found again, -5)
    jne .rdone
    mov bx, [di+I_WIN]
    or bx, bx
    jz .rdone
    call app_close_win          ; in: BX; lock held, UI task (SPEC.md 29.4)
.rdone:
    call gfx_unlock
    jmp db_click.consumed     ; ...and out through db_click's tail, whose
                                ; five pops are this routine's five pushes

; The whole descriptor (SPEC.md 12.4/30.2): one near pointer to a NUL string,
; and the string is menu.inc's - the same bytes the app-name menu's own Close
; item draws (SPEC.md 12.7), so the two can never come to say different
; things. Kernel data, so menu_popup's [menu_dseg] = 0 is right for it.
dock_ctx_items:
    dw menu_s_appclose

; -----------------------------------------------------------------------------
section .bss

dock_dx1:   resw 1              ; the rule and the white field are owed over
dock_dx2:   resw 1              ; this x span, and no wider: the union of what
                                ; has been drawn over us since the last
                                ; dock_paint (SPEC.md 30.3). THE SPAN IS ITS
                                ; OWN FLAG - empty is 07FFFh..08000h, which is
                                ; what deleted the [dock_full] byte that used
                                ; to sit above it (see dock_force_x)
dock_drew:  resb 1              ; ...and DOCK.DRV's dkx_paint's CF: did
                                ; anything move? (db_paint counts in SI)
dock_px1:   resw 1              ; the x span dock_paint PUT PIXELS ON in the
dock_px2:   resw 1              ; pass that has just run - the forced span
                                ; above unioned with every tile it redrew, and
                                ; the question dock_px_hit answers about a
                                ; window (SPEC.md 30.3.3)
dock_act:   resw 1              ; the instance record owning the frontmost
                                ; visible window, 0 = none. Read per tile, so
                                ; it is resolved once per dock_paint
dock_ck:    resw INST_MAX       ; what each tile was last DRAWN as (db_key)

%ifdef DOCK_OPT
; --- SPEC.md 30.5/30.6: what the KERNEL reads about where the strip stands.
; The rest of the advanced geometry - the whole-strip rect, the along axis,
; the tile pitch, the cap, the packing table and the hover timer - is
; DOCK.DRV's own and lives in DOCK.DRV's image, because nothing outside that
; image ever reads one. A machine with no module mounted carries none of it.
dock_side:  resb 1              ; the EDGE in use: DOCK_P_*, [dock_cfg]'s or
                                ; the bottom when a side cannot hold the tiles
dock_up:    resb 1              ; the strip is open right now (dkx_open)
dock_c0:    resw 1              ; every tile's ACROSS coordinate - db_rect_ax
dock_thk:   resw 1              ; what the strip RESERVES - wm_dock_snap
dock_lx1:   resw 1              ; the LIVE rect: the line while hidden, and
dock_ly1:   resw 1              ; what wm_dock_clear, wm_su_owed and
dock_lx2:   resw 1              ; dock_live_hit all ask about
dock_ly2:   resw 1
dock_rc:    resw 1              ; ...its rule, across
dock_fc1:   resw 1              ; ...its field, across (fc1 > fc2: none)
dock_fc2:   resw 1
%if dock_fc2 - dock_lx1 != 12
  %error "dkx_live_set copies seven consecutive geometry words"
%endif
dock_lc1:   resw 1              ; ...and its across extent, which dock_px_rect
dock_lc2:   resw 1              ; turns the painted span into a rect with

%endif

section .text
