; =============================================================================
; os8088 - wallmod.inc
;
; DESKTOP WALLPAPER (SPEC.md 136): WALL.DRV, the on-demand module that lays a
; tiled picture as the desktop's ground. Prefix `wl_`.
;
; THE RESIDENT HALF IS NOT HERE, and that is the design rather than an
; omission: it is `thm_desk`'s third arm and `gfx_wall`'s clipped frame in
; vga12.inc (SPEC.md 136.5), one `mod_tab` row in mod.inc, the boot's one
; `mod_need` in kernel.asm's `.boot3` and the gate in ctrl.inc. Everything that
; knows what a tile IS - the file, its checks, the planes, the renderers - is
; this image, read into a heap claim while a wallpaper is shown and dropped
; when None is chosen.
;
; THE DOOR IS THE MODULE'S OWN SLOT. gfx_wall's raw body is `call far
; [WLFP + WLE_RECT*4]`: a slot block is already the far-pointer table WIN95.DRV
; keeps a `thv` for, and mod_check arms it, mod_disarm points it at mod_gone
; (CF = 1, draws nothing), and kern_mega converts it on every path the module
; can take (mega_mods_fix, mod_hi, mod_hiboot). So nothing here stores this
; image's own segment anywhere in the kernel.
;
; THE RENDERERS ARE CHOSEN PER PIECE from [vid_planes] (SPEC.md 136.6), which
; vid_ctx_act / vid_depth_set publish for the display being drawn: 4 planar,
; 1 one bit a pixel, 8 or 16 the VESA depth. A second display, an adapter
; switch and a VESA attach therefore need no state of their own here.
;
; DS = KERNEL_SEG on every entry (SPEC.md 2.8): kernel variables are plain
; references. This image's own bytes are READ through CS (kern_mega's code
; alias is readable) and WRITTEN through its data segment - PUSH_CSDATA into
; ES or DS, which is `push cs` on every build but kern_mega.
;
; kern_big, kern_emu and kern_mega (OS88_WALL). kern_small assembles none of
; it: no theme, no thm_desk of its own, no SYSTEM.CFG (SPEC.md 136.1).
; =============================================================================
; [CSEG x] carries NO prefix in this file on kern_mega (kern_mega size pass
; 3): a CSDO or a CSDO_ON run has DS = the image already, which is a non-BP
; operand's default, so kernel.asm's `ds:` was a 3Eh byte spent at every site.
; Its one need is a BP base, which would fall to SS - this file has none, and
; tests/unit/t_cswrite.py refuses one under this override. kernel.asm's
; definition comes back at the foot of the file.
%ifdef KERN_MEGA
 %xdefine WLM_CSEGK CSEG
 %define CSEG
%endif

; --- the numbers, OUTSIDE the gate: constants cost no byte, and the Control
; --- Panel's pages name the reasons symbolically (SPEC.md 136.4.1) ----------
WL_NENT     equ 1               ; ONE entry (SPEC.md 136.5): CF = 1 lay the
                                ; ground over AX..DX (thm_desk's call), CF = 0
                                ; a WLV_* verb in AL - and a re-entry from the
                                ; kernel's clip or display walk is told apart
                                ; by wl_phase, not by the carry
WLV_QUERY   equ 0               ; CPG_WALL's AL, passed straight through
WLV_CHOOSE  equ 1
WLV_NONE    equ 2
WLV_BOOT    equ 3               ; the boot's: SYSTEM\APPDATA\DESKWALL.WAL -
                                ; NOT renumbered past the gate's 3..5 below:
                                ; .boot3 assembles it as an immediate, and a
                                ; new number is a changed byte in every
                                ; wallpaper kernel's image (SPEC.md 136.12.2)
WLV_HERE    equ 4               ; CPG_WALL's WLG_HERE: a bare name, here
WLV_MEM     equ 5               ; ...and WLG_MEM: ES:SI, CX bytes of a .WAL
WLG_HERE    equ 3               ; CPG_WALL's AL (SPEC.md 136.12.2): the gate
WLG_MEM     equ 4               ; maps these two to WLV_HERE/WLV_MEM with an
WLG_BROWSE  equ 5               ; `inc`; BROWSE is the gate's own (CTRL.DRV)
DRVC_WALL   equ 0xFE            ; OSAPI_DRV_USE's DRVU_UP with this "class" is
                                ; the package door to WLG_MEM (136.12.4): no
                                ; drv_tab row can answer it (DRVC_MAX < it).
                                ; apps/os88api.inc publishes the same number
WLR_MOD     equ 1               ; WALL.DRV missing, refused, or no heap
WLR_FILE    equ 2               ; the file or a folder on its path not read
WLR_BAD     equ 3               ; not a SPEC.md 136.2 .WAL
WLR_SAVE    equ 4               ; DESKWALL.WAL could not be written
WLR_OP      equ 5               ; an AL past WLG_BROWSE at the gate
WL_HDR      equ 20              ; SPEC.md 136.2's header
WL_PAL      equ 32              ; SPEC.md 120.25: flags bit 0's 16 RGB565 words
%define WL_DEPTH               ; ...laid at 16bpp (SPEC.md 120.25)
WL_FMAX     equ WL_HDR + 64 * 64 / 2 + 64 * 64 / 8  ; 2,580: the largest file - a
                                ; palette file is held to it too (SPEC.md 120.25)

%ifdef OS88_WALL

; WLK / WLC - far-call a near kernel routine in `.text` / `.cold` from this
; image, through its own KGO_PAIR hop (kernel.asm, expanded at the foot)
%macro WLK 1
    call wl_kgo
    dw %1
%endmacro
%macro WLC 1
    call wl_cgo
    dw %1
%endmacro

; WL_ES - ES = this image's data segment (PUSH_CSDATA / pop es). On kern_mega
; that is a far call (six bytes and the pop) at every site, so there the seven
; sites share ONE near door, wl_ces: 3 bytes each and 8 for the door (SPEC.md
; 120.25's byte account). Every other build keeps `push cs / pop es`
%ifdef KERN_MEGA
%macro WL_ES 0
    call wl_ces
%endmacro
%else
%macro WL_ES 0
    push cs
    pop es
%endmacro
%endif

; =============================================================================
; WALL.DRV - the module image
; =============================================================================
section .modg
modg_hdr:
    dw 0x384F                   ; MOD_H_MAGIC
    db MOD_VER, MOD_WALL        ; MOD_H_VER, MOD_H_ID
    dw BUILD_NUM, MOD_STAMP     ; MOD_H_BUILD, MOD_H_STAMP (SPEC.md 2.8.2)
    dw modg_end, WL_NENT        ; MOD_H_IMG, MOD_H_NENT
    dw MODG_BSS                 ; MOD_H_SCR: the whole bss tail - KEPT at its
                                ; drop, the tile zeroed with it (2.8.3)
    dw wl_ent

; --- the image's own state: its bss, zeros in its file (MODB_TAIL) ----------
; Valid while wl_ch is not 0, which wl_take sets last and the unhook clears; a re-adopted image is all zeros again, and every verb that shows a
; wallpaper reads one first.
section .modgb
WL_RS       equ 9               ; a stored row: 8 bytes and byte 0 again (below)
WL_PS       equ 64 * WL_RS      ; one plane: 64 rows
wl_pl:      resb 4 * WL_PS      ; the colour tile as PLANES: plane p's row r at
                                ; p*WL_PS + r*9, its 8 bytes replicated to 64
                                ; pixels (so a column's phase is `& 7` and a
                                ; tile narrower than 64 costs nothing per byte)
                                ; and then byte 0 AGAIN: a WORD read at any
                                ; phase 0..7 is the row's next two bytes, the
                                ; wrap included, so a compiled row (wl_jit)
                                ; never splits one
wl_mo:      resb WL_PS          ; ...and the mono tile, the same 9-byte rows
wl_scr:     resb WL_FMAX        ; a file as READ: a choice lands here and is
                                ; checked before anything shown is touched; the
                                ; VESA renderer's row while drawing (wl_vesa),
wl_code     equ wl_scr          ; ...and the other renderers' COMPILED ROW
                                ; (wl_jit). All three are gfx-lock-held and none
                                ; outlives its verb or its piece, so they share
%if (wl_scr - wl_pl) & 15
  %error "wallmod: wl_scr must sit on a paragraph - a packed .WAL expands only there"
%endif
wl_name:    resb 8              ; the shown tile's display name (SPEC.md 136.2)
%ifdef WL_DEPTH
wl_pal:     resb WL_PAL         ; the file's palette (SPEC.md 120.25), valid
wl_hp:      resb 1              ; ...when this is 1; wl_take sets both
%endif
wl_ch:      resw 1              ; rows in wl_pl (1..64; 0 = nothing loaded)
wl_mh:      resw 1              ; ...and in wl_mo
wl_vol:     resb 1              ; the volume a path is being walked on
wl_rot:     resb 1              ; wl_pl's rows are stored rotated LEFT by this
wl_mrot:    resb 1              ; many bits; wl_mo's by this (wl_turn)
            resb 1
; one piece's geometry, for wl_jit and wl_pass (lock-held scratch)
wl_tb:      resw 1              ; this pass's tile: row 0's first byte
wl_th:      resw 1              ; ...its rows
wl_r0:      resw 1              ; the piece's first tile row
wl_k0:      resw 1              ; the left byte's tile byte (0..7)
wl_rows:    resw 1              ; gfx_rect_setup's answers, copied while DS
wl_span:    resw 1              ; is still the kernel's
wl_roff:    resw 1
wl_lm:      resb 1
wl_rm:      resb 1
wl_radd:    resw 1              ; gfx_nextrow's three (SPEC.md 39.3)
wl_wbit:    resw 1
wl_wfix:    resw 1
wl_jx:      resb 3              ; wl_jint: the word DX, CX and SI hold
wl_np:      resb 1              ; wl_jit: the planes a row lays (1 or 4)
wl_jlr:     resb 2              ; ...whether it has a left / a right edge
wl_jn:      resw 1              ; ...the whole bytes between them
wl_pd:      resw 1              ; ...this plane's offset from a row's BX
wl_jrow:    resw 1              ; ...where the row starts (the loop's target)
wl_jh:      resb 1              ; ...1: DX = 3C4h, AL = 2 held across the row
wl_cm:      resb 1              ; wl_take: the colour tile's width - 1
            resb 1
wl_cr:      resw 1              ; ...and the rows it has left to convert
wl_phase:   resb 1              ; 0 = idle; 1 = inside gfx_clip_run (a call is
                                ; a VIRTUAL fragment); 2 = inside gfx_disp_run
                                ; (a call is a display-local piece)
            resb 1              ; (wl_split banks the phase as a word)
section .modg


; =============================================================================
; wl_ent - WALL.DRV's one entry (SPEC.md 136.5), entered FAR, DS = KERNEL
;
;   phase 0, CF = 1   thm_desk: lay the ground over AX..DX (VIRTUAL, as the
;                     desk's damage pass hands it). out CF = 0 laid; CF = 1
;                     no wallpaper is loaded - thm_desk lays the theme's
;   phase 0, CF = 0   a verb: AL = WLV_* (wl_cmd)
;   phase 1 or 2      a re-entry through wl_near (vga12.inc, the instruction
;                     in thm_desk that made the first call) from the kernel's
;                     own gfx_clip_run / gfx_disp_run: one fragment or one
;                     piece. out CF = 0, so thm_desk's `cmc / jc` is its
;                     `ret` (CF = 1 back to a walk that reads no carry)
;
; THE CLIP REGION AND THE DISPLAY CUT ARE THE KERNEL'S OWN WALKS (SPEC.md
; 11.3, 39.14), not copies: this image arms [gfx_cl_fn] / [gfx_dfn] with
; wl_near and far-calls the runners, exactly as a GFXCLIP / GFXDISP frame
; tail-jumps to them - so the only resident code the wallpaper has is the
; door itself.
; =============================================================================
wl_ent:
    jc .c1
    cmp byte [cs:wl_phase], 0
    jne .frag
    jmp wl_cmd
.c1:
    cmp byte [cs:wl_phase], 0
    jne .frag                   ; a re-entry: a fragment or a piece
    cmp word [cs:wl_ch], 0      ; thm_desk's call (wl_gnd)...
    jne .frag
    stc                         ; ...with nothing loaded: the theme's ground
    retf
.frag:                          ; ONE save for the three ways on (size pass
    push ax                     ; vsp1: wl_gnd had a copy of its own)
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push ds
    push es
    cmp byte [cs:wl_phase], 1
    jb wl_gnd                   ; phase 0: thm_desk's call, a tile loaded
    jne .piece
    call wl_split               ; a clip fragment: virtual, so split it
    jmp short wl_pall
.piece:
    call wl_piece               ; a display's piece: local, lay it
; wl_pall - every register back, CF = 0, and the far return: wl_ent's and
; wl_gnd's one tail (kern_mega size pass 3)
wl_pall:
    pop es
    pop ds
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    retf

; wl_gnd - thm_desk's call: the GFXCLIP frame's work (SPEC.md 136.5), a tile
; loaded and every register saved by wl_ent
wl_gnd:
    xchg si, ax
    mov al, [thm_deskc]         ; SPEC.md 11.103.9: [gfx_color] is left the
    cmp al, THM_DITHER          ; theme's ground colour whichever arm ran
    je .pen
    mov [gfx_color], al
.pen:
    xchg ax, si
%ifdef DOCK_OPT
    WLK gfx_clip_query          ; CLIPQ: ZF = 0 a region (or the open hidden
%else                           ; dock's hole, which it arms) - the hop keeps
    cmp word [wm_clip_n], 0     ; the flags both ways
%endif
    jne .clip
    cmp byte [cur_lazy], 0      ; CURUNLAZY: unclipped, so a deferred hide is
    je .split                   ; owed (SPEC.md 7.1.4)
    WLK cur_unlazy
.split:
    call wl_split
    jmp short wl_pall
.clip:
    CSDO mov byte [CSEG wl_phase], 1
    mov word [gfx_cl_fn], wl_near
    WLK gfx_clip_run            ; ...which re-enters wl_ent per fragment
    CSDO mov byte [CSEG wl_phase], 0
    jmp short wl_pall

; wl_split - AX..DX VIRTUAL (or already local under a whole-shape hook,
; [gfx_dnest], which gfx_disp_run answers itself): one display draws it
; straight, two are gfx_disp_run's walk. Clobbers everything, DS and ES too
; (wl_piece's tail); both callers have saved them all
wl_split:
    cmp byte [vid_ndisp], 1
    jbe wl_piece                ; one display: virtual IS local (origin 0)
.multi:
    mov bp, [cs:wl_phase]       ; (a byte; the high half is put back whole)
    CSDO mov byte [CSEG wl_phase], 2
    mov word [gfx_dfn], wl_near
    WLK gfx_disp_run            ; ...which re-enters wl_ent per display
    CSDO mov [CSEG wl_phase], bp
    ret

; =============================================================================
; wl_piece - lay one piece of the desktop's ground (SPEC.md 136.6)
; in:  AX = x1, BX = y1, CX = x2, DX = y2, DISPLAY-LOCAL and inclusive,
;      clipped to the region and the display; the gfx lock held; DS = KERNEL
; out: nothing. Clobbers every register, DS and ES: its two ways in (wl_ent's
;      .piece, wl_split's one-display tail - reached from wl_ent and wl_gnd)
;      have each saved all of them already (kern_mega size pass 3)
;
; The tile's pixel at VIRTUAL (x, y) is tile[y mod H][x mod W], so the piece
; is phased with [vid_ox]/[vid_oy] added back and laying it in fragments is
; pixel-identical to laying it whole - the property thm_desk's dither has.
; =============================================================================
wl_piece:
%ifdef VID_EXT                  ; (NOVIDEXT=1 has no packed display and no vx_ep)
    cmp byte [vid_planes], 4    ; (a tile is loaded: wl_gnd asked)
    ja wl_vesa                  ; 8 or 16: a packed display (SPEC.md 120)
%endif
    push ax                     ; x1, for the column phase
    WLK gfx_rect_setup          ; CF = 1: empty. The rows, the first byte,
    pop ax                      ; the span and the two edge masks
    jnc .go
    ret
.go:
    WL_ES                       ; ES = this image while the piece's geometry
                                ; is copied out of the kernel's scratch
    mov cl, 3
    mov si, [vid_ox]            ; the display's origin on the VIRTUAL desktop:
    mov bp, si                  ; the tile's phase is the absolute pixel's
    and bp, 7                   ; BP = the bit rotation the tile must carry
    shr si, cl
    shr ax, cl                  ; the left byte, as gfx_rect_setup found it
    add si, ax
    and si, 7
    mov [es:wl_k0], si          ; ...and its byte in a (turned) tile row
    mov bx, [gfx_ry1]
    add bx, [vid_oy]            ; BX = the first row, absolute
    cld
    mov si, gfx_rrows           ; the rows, the span, the offset...
    mov di, wl_rows
    movsw
    movsw
    movsw
    mov al, [gfx_lmsk]          ; ...the two masks (the combined one for a
    stosb                       ; one-byte piece)...
    mov al, [gfx_rmsk]
    stosb
    mov si, vid_rowadd          ; ...and gfx_nextrow's step (SPEC.md 39.3):
    movsw                       ; 80 and no wrap on a planar display, the
    movsw                       ; banks on CGA and Hercules
    movsw
%if gfx_rspan - gfx_rrows != 2 || gfx_roff - gfx_rspan != 2 || vid_wrapbit - vid_rowadd != 2 || vid_wrapfix - vid_wrapbit != 2
  %error "wl_piece copies gfx_rrows..gfx_roff and vid_rowadd..vid_wrapfix as runs"
%endif
%if wl_span - wl_rows != 2 || wl_roff - wl_span != 2 || wl_lm - wl_roff != 2 || wl_rm - wl_lm != 1 || wl_radd - wl_rm != 1 || wl_wbit - wl_radd != 2 || wl_wfix - wl_wbit != 2
  %error "wl_piece stores wl_rows..wl_wfix as one run"
%endif
    mov cl, [vid_planes]        ; CL = 1 or 4
    mov dx, [vid_rseg]          ; the 1bpp framebuffer (SPEC.md 39.3)...
    cmp cl, 1
    je .seg
%ifdef KERN_MEGA
    mov dx, [k_vsa]             ; ...or the planar one: kern_mega's selector
%else                           ; over A000h (VSEG's word), or A000h itself
    mov dx, VGA_SEG
%endif
.seg:
    push es
    pop ds                      ; DS = this image from here (ES still is too)
    push bx
    push cx
    push dx
    call wl_jit                 ; the piece's row, compiled into wl_code
    pop dx
    pop cx
    pop bx
    mov es, dx                  ; ES = the framebuffer
    cmp cl, 1
    je .mono
    ; --- planar: ONE pass, every row laying its four planes (wl_jit) ----------
    mov ax, bp
    mov di, wl_rot
    mov si, wl_pl
    mov cx, 64 * 4              ; every row of every plane
    call wl_turn
    mov ax, [wl_ch]
    call wl_row0                ; wl_r0, wl_th
    mov word [wl_tb], wl_pl
    call wl_pass                ; (the compiled row sets the Map Mask and the
    mov dx, 0x3C4               ; Read Map for each plane it lays)
    mov ax, 0x0F02              ; every plane again, as every body assumes
    out dx, ax
    mov dx, VGA_GC
    mov ax, 0x0004              ; ...and plane 0 read, the reset state
    out dx, ax
    ret
.mono:
    mov ax, bp
    mov di, wl_mrot
    mov si, wl_mo
    mov cx, 64
    call wl_turn
    mov ax, [wl_mh]
    call wl_row0
    mov word [wl_tb], wl_mo
    jmp wl_pass                 ; (its ret is the piece's)

; wl_row0 - AX = the tile's rows, BX = the piece's first row (absolute):
; wl_th = AX, wl_r0 = BX mod AX. DS = the image. Clobbers AX, DX
wl_row0:
    mov [wl_th], ax
    xchg ax, bx
    xor dx, dx
    div bx                      ; (1..64: wl_ch / wl_mh are never 0 here)
    xchg ax, bx                 ; BX back
    mov [wl_r0], dx
    ret

; -----------------------------------------------------------------------------
; wl_turn - keep a tile's rows rotated LEFT by the display's sub-byte phase
; in:  AL = the rotation wanted (0..7), DI -> its rotation byte, SI -> the
;      rows, CX = how many 9-byte rows (WL_RS); DS = the image
; clobbers: AX, CX, DX
;
; A display whose origin is a multiple of 8 - every arrangement the machine
; offers (SPEC.md 39.19) - never gets past the first compare. Anything else
; turns the store once, in place, and keeps it turned: stored bit p of a row
; is the tile's bit (p + rotation) mod 64, so a screen byte is still ONE
; stored byte and the inner loops never shift. Each row's ninth byte is its
; first again, so it is copied after every turn.
; -----------------------------------------------------------------------------
wl_turn:
    mov ah, al
    sub al, [di]
    and al, 7
    jz .r
    mov [di], ah
    push bx
.pass:                          ; one bit left, every row, AL times
    push cx
    push si
.row:
    mov dl, [si]
    shl dl, 1                   ; CF = the row's leftmost bit, which wraps
    mov bx, 7                   ; into the rightmost
.b:
    rcl byte [si+bx], 1
    dec bx
    jns .b
    mov dl, [si]
    mov [si+8], dl              ; byte 0 again
    add si, WL_RS
    loop .row
    pop si
    pop cx
    dec al
    jnz .pass
    pop bx
.r:
    ret

; -----------------------------------------------------------------------------
; wl_pass - a piece: wl_code, in bands
; in:  DS = the image, ES = the framebuffer; wl_tb/wl_th the tile (plane 0's
;      or the mono one's), wl_r0 its first row, wl_rows/wl_roff the piece;
;      wl_code compiled for it
; clobbers: AX, BX, CX, DX, SI, DI, BP
;
; The compiled row steps BX one stored row a screen row and never looks for
; the tile's last: a band is the rows before the tile wraps, so the wrap is
; paid once a band (every 64 rows at most) and not once a row.
; -----------------------------------------------------------------------------
wl_pass:
    mov ax, [wl_r0]
    mov bx, ax
    mov cl, 3
    shl bx, cl
    add bx, ax                  ; r0 * 9
    add bx, [wl_tb]             ; BX = the first row's stored bytes
    mov dx, [wl_th]
    sub dx, ax                  ; DX = rows before the tile wraps
    mov di, [wl_roff]
    mov cx, [wl_rows]
.band:
    mov bp, dx
    cmp bp, cx
    jbe .n
    mov bp, cx
.n:
    sub cx, bp
    push cx
    mov ax, wl_code             ; (through a register: the bss is not .modg
    call ax                     ; to os88ovlchk) BP rows; out BP = 0, BX and
    pop cx                      ; DI past them
    jcxz .r
    mov bx, [wl_tb]             ; the tile's row 0 again
    mov dx, [wl_th]
    jmp short .band
.r:
    ret

; -----------------------------------------------------------------------------
; wl_jit - compile the piece's row into wl_code (SPEC.md 136.6)
; in:  DS = ES = the image; CL = the planes a row lays (1, or 4 planar);
;      wl_k0, wl_span, wl_lm, wl_rm, wl_radd, wl_wbit, wl_wfix the piece's
; out: wl_code. clobbers: AX, BX, CX, DX, SI, DI
;
; The emitted loop is entered with DS = the image, ES = the framebuffer,
; BX = the band's first stored row (plane 0's on a planar display), DI = its
; first screen byte, BP = its rows, and is, for one row, exactly:
;
;   for each plane p (once on a 1bpp display):
;     [ planar ]      mov dx,3C4h / mov ax,(1<<p)<<8|2 / out dx,ax  - Map Mask
;                     (or `mov ah,1<<p / out dx,ax`, DX and AL loaded once
;                     above the loop, when nothing in the row touches them)
;     [ an edge ]     mov dx,3CEh / mov ax,p<<8|4 / out dx,ax - Read Map,
;                     only when the row has an edge to read-modify-write
;     [ left edge ]   mov al,[bx+P+k] / xor al,[es:di] / and al,LM /
;                     xor [es:di],al / inc di          - only when LM < FFh
;     [ interior  ]   wl_jint's: moves or stores, no loop, no test
;     [ right edge]   as the left, RM                  - only when RM < FFh
;     [ not last  ]   sub di, bytes                    - back to the row's start
;   add di, radd - bytes          (gfx_nextrow, SPEC.md 39.3: the row's start
;   [test di,wbit / jz / add di,wfix]   + radd, then the wrap only where a bank
;                                        can wrap)
;   add bx, 9 / dec bp / jnz row  (or jz +3 / jmp near when out of reach)
;
; P is the plane's offset, p * WL_PS, folded into every displacement.
;
; Every decision a row used to make - which edges, how many bytes, where the
; tile row wraps, whether this display has banks - is made HERE, once a
; piece, so a row is only its moves (PERFORMANCE.md rule 1's per-call terms:
; the per-ROW term was ~1,200 clocks a plane and is now the bytes and ~50).
; The bytes between the edges are each one store, whatever the picture.
;
; THE FOUR PLANES ARE LAID A ROW AT A TIME, not a whole piece at a time
; (CLAUDE.md rule 2): between a byte's first plane and its last the screen
; shows a colour that is neither the old nor the new one, and four passes
; over a whole piece held every pixel of it in that state for the piece's
; whole duration - visible as a flash of wrong colours on a large expose.
; A row's four planes are done in ~1 ms at the widest. The price, measured
; on the 5150 at 64x64: 11,565 us against 11,145 for a pass a plane - four
; Map Mask OUTs a row (two ISA cycles each) against three row steps saved
; (SPEC.md 136.6.1).
; -----------------------------------------------------------------------------
wl_jit:
    push bp
    mov [wl_np], cl
    mov di, wl_code
    mov bx, [wl_span]           ; BX = right byte - left byte
    mov cx, bx
    inc cx                      ; CX = the row's bytes
    xor ax, ax                  ; AL = a left edge, AH = a right one
    cmp byte [wl_lm], 0xFF      ; (both edges' mask, when the piece is one
    je .nol                     ; byte)
    inc ax
    dec cx
.nol:
    or bx, bx
    jz .nor                     ; one byte: its mask was the left one
    cmp byte [wl_rm], 0xFF
    je .nor
    inc ah
    dec cx
.nor:
    mov [wl_jlr], ax
    mov [wl_jn], cx
    ; HOISTED SELECT: a planar row with no edge and 2..17 whole bytes (lea and
    ; movs) touches neither DX nor AX, so the Map Mask's port and index are
    ; loaded once, above the loop, and a plane's select is `mov ah / out`
    mov byte [wl_jh], 0
    cmp byte [wl_np], 4
    jne .noh
    or ax, ax
    jnz .noh
    cmp cx, 2
    jb .noh
    cmp cx, 18
    jae .noh
    mov al, 0xBA                ; mov dx, 3C4h
    stosb
    mov ax, 0x3C4
    stosw
    mov ax, 0x02B0              ; mov al, 2
    stosw
    inc byte [wl_jh]
.noh:
    mov [wl_jrow], di
    xor bp, bp                  ; BP = the plane
.plane:
    cmp byte [wl_np], 1
    je .body
    cmp byte [wl_jh], 0
    je .full
    mov al, 0xB4                ; mov ah, 1 << p
    stosb
    mov cx, bp
    mov al, 1
    shl al, cl
    mov ah, 0xEF                ; out dx, ax
    stosw
    jmp short .body
.full:
    mov al, 0xBA                ; mov dx, 3C4h
    stosb
    mov ax, 0x3C4
    stosw
    mov al, 0xB8                ; mov ax, (1 << p) << 8 | 2: Map Mask
    stosb
    mov cx, bp
    mov ax, 0x0102
    shl ah, cl
    stosw
    mov al, 0xEF                ; out dx, ax
    stosb
    cmp word [wl_jlr], 0
    je .body                    ; no edge: nothing is read
    mov al, 0xBA                ; mov dx, 3CEh
    stosb
    mov ax, VGA_GC
    stosw
    mov al, 0xB8                ; mov ax, p << 8 | 4: Read Map Select
    stosb
    mov ax, bp
    xchg al, ah
    mov al, 4
    stosw
    mov al, 0xEF                ; out dx, ax
    stosb
.body:
    mov ax, WL_PS
    mul bp
    mov [wl_pd], ax             ; P: this plane's rows from plane 0's
    mov dl, [wl_k0]             ; DL = the next byte's place in a stored row
    cmp byte [wl_jlr], 0
    je .l
    mov al, [wl_lm]
    call wl_jedge
.l:
    mov cx, [wl_jn]
    call wl_jint                ; the bytes between
    cmp byte [wl_jlr+1], 0
    je .r
    mov al, [wl_rm]
    call wl_jedge
.r:
    inc bp
    mov ax, bp
    cmp al, [wl_np]
    jae .step
    mov ax, 0xEF83              ; sub di, bytes: the next plane's row
    stosw
    mov ax, [wl_span]
    inc ax
    stosb
    jmp .plane
.step:
    mov ax, 0xC781              ; add di, imm16
    stosw
    mov ax, [wl_radd]
    sub ax, [wl_span]
    dec ax                      ; ...radd less the bytes the row laid
    stosw
    mov ax, [wl_wbit]
    or ax, ax
    jz .nb                      ; a planar display: no bank to wrap
    xchg si, ax
    mov ax, 0xC7F7              ; test di, wbit
    stosw
    xchg ax, si
    stosw
    mov ax, 0x0474              ; jz +4
    stosw
    mov ax, 0xC781              ; add di, wfix
    stosw
    mov ax, [wl_wfix]
    stosw
.nb:
    mov ax, 0xC383              ; add bx, WL_RS
    stosw
    mov ax, 0x4D00 | WL_RS      ; ...dec bp
    stosw
    mov ax, [wl_jrow]
    dec ax
    dec ax
    sub ax, di                  ; the rel8 a jnz here would carry
    cmp ax, -128
    jl .far
    mov ah, al
    mov al, 0x75                ; jnz row
    stosw
    jmp short .ret
.far:
    xchg si, ax                 ; (SI is free: wl_jedge's)
    mov ax, 0x0374              ; jz +3 (past the jmp: the band is done)
    stosw
    mov al, 0xE9                ; jmp near row: the rel8's distance less the
    stosb                       ; three bytes it now starts past
    lea ax, [si-3]
    stosw
.ret:
    mov al, 0xC3                ; ret
    stosb
; THE LONGEST ROW: planar, 80 bytes, both edges - four times 14 of OUTs, two
; edges of 13, four loads of 4, 39 words at 2 and 3 back; then 14 of step.
; Hercules' 90 is one plane: 26 + 16 + 88 + 2 + 24. wl_scr holds either.
%if WL_FMAX < 4 * (14 + 2 * 13 + 16 + 39 * 2 + 3) + 14
  %error "wallmod: wl_code (in wl_scr) is shorter than a row compiles to"
%endif
    pop bp
    ret

; wl_jdisp - emit the disp16 [wl_pd] + DL. Clobbers AX
wl_jdisp:
    mov al, dl
    xor ah, ah
    add ax, [wl_pd]
    stosw
    ret

; wl_jedge - emit an edge byte: AL = its mask, DL = its stored byte (moved on
; one, & 7), at ES:DI (moved past). Clobbers SI, AX
wl_jedge:
    push cx
    push ax
    mov si, wl_t_edge
    mov cx, wl_t_edge_n
    rep movsb
    pop ax
    mov [di - 5], al            ; and al, mask
    sub di, wl_t_edge_n - 2
    call wl_jdisp               ; mov al, [bx+P+k]
    add di, wl_t_edge_n - 4
    inc dx
    and dl, 7
    pop cx
    ret

wl_t_edge:
    db 0x8A, 0x87, 0, 0         ; mov al, [bx+P+k]
    db 0x26, 0x32, 0x05         ; xor al, [es:di]
    db 0x24, 0                  ; and al, mask
    db 0x26, 0x30, 0x05         ; xor [es:di], al
    db 0x47                     ; inc di
wl_t_edge_n equ $ - wl_t_edge

; -----------------------------------------------------------------------------
; wl_jint - emit CX whole bytes from stored byte DL (moved on CX, & 7) of the
; plane at [wl_pd], at ES:DI. Clobbers AX, BX, CX, SI
;
; Three shapes, by count, and each byte is ONE transfer:
;   1         mov al,[bx+P+k] / stosb
;   2..17     lea si,[bx+P+k] and `movsw`s (a `movsb` for an odd one): the
;             9-byte row lets a word start at any byte up to 7, so SI goes
;             back 8 only when it reaches 8 - once a period, if at all.
;             26 clocks a word, and no setup beyond the lea
;   18 and up the row's four words loaded ONCE into AX, DX, CX and SI, then
;             a `stosw` a word (an `xchg ax, reg` first when another register
;             holds the one due): ~19 clocks a word, past 4 loads of 21
; -----------------------------------------------------------------------------
wl_jint:
    jcxz .r
    cmp cx, 1
    jne .multi
    mov ax, 0x878A              ; mov al, [bx+P+k] / stosb
    stosw
    call wl_jdisp
    mov al, 0xAA
    stosb
    inc dx
    and dl, 7
.r:
    ret
.multi:
    cmp cx, 18
    jae .regs
    mov ax, 0xB78D              ; lea si, [bx+P+k]
    stosw
    call wl_jdisp
.mw:                            ; DL = SI's place in the 9-byte row
    cmp cx, 2
    jb .mb
    cmp dl, 8
    jb .w
    call .back
.w:
    mov al, 0xA5                ; movsw
    stosb
    add dl, 2
    dec cx
    dec cx
    jmp short .mw
.mb:
    jcxz .md
    cmp dl, 9
    jb .b
    call .back
.b:
    mov al, 0xA4                ; movsb
    stosb
    inc dx
.md:
    and dl, 7
    ret
.back:                          ; sub si, 8
    mov ax, 0xEE83
    stosw
    mov al, 8
    stosb
    sub dl, 8
    ret
.regs:
    push dx                     ; the four loads: word j at place DL + 2j
    mov si, wl_t_ld
    mov bx, 4
.ld:
    lodsw                       ; ovlchk: lods DS = the image (wl_piece's)
    stosw                       ; 8B, modrm
    call wl_jdisp               ; disp16
    add dl, 2
    and dl, 7
    dec bx
    jnz .ld
    pop dx
    mov word [wl_jx], 0x0201    ; DX holds word 1, CX word 2, SI word 3,
    mov byte [wl_jx+2], 3       ; and BL = AX's: word 0
    push cx                     ; (the bytes, for the phase at the end)
    mov si, cx
    shr si, 1                   ; SI = the words
    xor bx, bx                  ; BH = the word due (0..3), BL = AX's
.st:
    call .want
    mov al, 0xAB                ; stosw
    stosb
    inc bh
    and bh, 3
    dec si
    jnz .st
    pop cx
    test cl, 1
    jz .rd
    call .want                  ; the odd byte: the low half of the next word
    mov al, 0xAA                ; stosb
    stosb
.rd:
    add dl, cl
    and dl, 7
    ret
; .want - emit the `xchg ax, reg` that brings word BH into AX, if one must
.want:
    cmp bh, bl
    je .wr
    push si
    xor si, si
.wf:
    cmp [wl_jx+si], bh
    je .wx
    inc si
    jmp short .wf
.wx:
    mov [wl_jx+si], bl          ; that register now holds AX's word
    mov bl, bh
    mov al, [cs:wl_t_xchg+si]
    stosb
    pop si
.wr:
    ret

wl_t_ld:    db 0x8B, 0x87, 0x8B, 0x97, 0x8B, 0x8F, 0x8B, 0xB7
                                ; mov ax / dx / cx / si, [bx+disp16]
wl_t_xchg:  db 0x92, 0x91, 0x96 ; xchg ax, dx / cx / si
%ifdef VID_EXT                  ; (NOVIDEXT=1: no packed display, no wl_vesa)
; -----------------------------------------------------------------------------
; wl_vesa - a piece on a packed display (SPEC.md 136.6, 120.3)
; in:  AX..DX the piece; DS = KERNEL_SEG. clobbers: everything but DS
;
; A row at a time: the tile row gathered out of the planes into 64 packed
; 4bpp pixels, turned to the piece's phase, copied out to the piece's width
; and laid with VESA.DRV's own VX_BLIT4 selector - the driver maps every
; index through its own palette at 8 or 16 bpp, so nothing here knows the
; depth and VX_ABI_VER does not move.
; -----------------------------------------------------------------------------
wl_vesa:
    sub cx, ax
    inc cx                      ; CX = the width
    sub dx, bx
    inc dx                      ; DX = the rows
    mov [gfx_blit_x], ax        ; gfx_blit4's block, lock-held scratch: one
    mov [gfx_blit_w], cx        ; row at a time from the image's row buffer
    mov word [gfx_blit_h], 1
    mov word [gfx_blit_sv], wl_scr + 32
    add ax, [vid_ox]
    sub al, [cs:wl_rot]         ; (wl_pl is stored turned: wl_turn)
    and ax, 63
    xchg si, ax                 ; SI = the first pixel's column in the tile
    push dx
    mov ax, bx
    add ax, [vid_oy]
    xor dx, dx
    div word [cs:wl_ch]
    mov bp, dx                  ; BP = its tile row
    pop dx
    inc cx
    shr cx, 1                   ; CX = bytes a row
    WL_ES                       ; ES = the image: the row and the source
.row:
    push cx
    push dx
    push si
%ifdef WL_DEPTH
    cmp byte [vid_planes], 16   ; a 16bpp display and a file with a palette:
    jne .b4                     ; its own colours (SPEC.md 120.25). 8bpp and
    cmp byte [cs:wl_hp], 0      ; a file with none keep the EGA sixteen
    jne .dp
.b4:
%endif
    call wl_vrow
    push bp
    mov bp, cx                  ; the stride (one row: never stepped)
    call far [vx_ep]            ; VX_BLIT4: BX = y, the block, ES:[sv]
    db VX_BLIT4 | VX_CONT
    pop bp
.rn:
    pop si
    pop dx
    pop cx
    inc bx
    inc bp
    cmp bp, [cs:wl_ch]
    jb .tr
    xor bp, bp
.tr:
    dec dx
    jnz .row
    ret
%ifdef WL_DEPTH
.dp:
    call wl_vdrow
    jmp .rn

; wl_vdrow - one row in the file's palette (SPEC.md 120.25): BX = y, BP = the
; tile row, SI = the first pixel's column, [gfx_blit_x]/[gfx_blit_w] the piece.
; wl_vrow's 64 packed pixels, each nibble looked up in wl_pal to 64 RGB565
; words at ES:wl_scr+64, that period replicated to the width by one overlapping
; forward `rep movsw` (the tile is replicated to 64 pixels whatever `cw` is),
; and one VX_BLITD. Clobbers AX, CX, DX, SI, DI
wl_vdrow:
    push bx
    mov cx, 32
    call wl_vrow
    mov si, wl_scr + 32
    mov di, wl_scr + 64
                                ; CX = 32 still (wl_vrow keeps it): the whole
                                ; period, which it built whole anyway
    xor bh, bh
.ex:
    es lodsb                    ; two pixels, the high nibble leftmost
    aam 16                      ; AH = the left, AL = the right
    mov bl, ah
    add bl, bl
    mov dx, [cs:wl_pal + bx]
    mov bl, al
    add bl, bl
    mov ax, [cs:wl_pal + bx]
    xchg ax, dx
    stosw
    xchg ax, dx
    stosw
    loop .ex
    mov cx, [gfx_blit_w]
    push cx
    cmp cx, 64
    jbe .go
    sub cx, 64                  ; the rest is the period again
    mov si, wl_scr + 64
    push ds
    push es
    pop ds
    rep movsw                   ; (DF = 0: the stosw above ran on it)
    pop ds
.go:
    pop cx                      ; the width
    pop bx
    mov ax, [gfx_blit_x]
    mov dx, 1
    mov si, wl_scr + 64
    push bp
    mov bp, cx
    add bp, bp                  ; the stride (one row: never stepped)
    call far [vx_ep]            ; VX_BLITD: ES:SI, BP, AX/BX, CX/DX
    db VX_BLITD | VX_CONT
    pop bp
    ret

%endif

; wl_vrow - tile row BP as CX packed bytes from pixel SI at ES:wl_scr+32,
; through 32 bytes of the whole row at ES:wl_scr. Clobbers AX, DX, SI, DI
wl_vrow:
    push bx
    push cx
    push si
    mov bx, bp
    mov cl, 3
    shl bx, cl
    add bx, bp                  ; the row * WL_RS
    add bx, wl_pl               ; CS:BX = the row's plane 0 byte 0
    mov di, wl_scr
    mov cx, 8
.byte:
    push cx
    push bx
    mov dl, [cs:bx]             ; the four planes' bytes: eight pixels
    mov dh, [cs:bx+WL_PS]
    mov al, [cs:bx+2*WL_PS]
    mov ah, [cs:bx+3*WL_PS]
    xchg bx, ax                 ; BL = plane 2, BH = plane 3
    mov cx, 4
.px:                            ; two pixels, leftmost first, each four bits
    shl bh, 1                   ; with plane 3 the highest: eight bits
    rcl al, 1                   ; through AL, which shift its old ones out,
    shl bl, 1                   ; so the first pixel is the high nibble
    rcl al, 1                   ; (SPEC.md 5.4)
    shl dh, 1
    rcl al, 1
    shl dl, 1
    rcl al, 1
    shl bh, 1
    rcl al, 1
    shl bl, 1
    rcl al, 1
    shl dh, 1
    rcl al, 1
    shl dl, 1
    rcl al, 1
    stosb
    loop .px
    pop bx
    inc bx
    pop cx
    loop .byte
    pop si
    shr si, 1                   ; SI = the byte; CF = an odd first pixel
    jnc .even
    mov dx, 4                   ; ...so the row turns one pixel left first
.turn:
    mov al, [es:wl_scr]
    shl al, 1
    mov bx, 31
.tb:
    rcl byte [es:wl_scr+bx], 1
    dec bx
    jns .tb
    dec dx
    jnz .turn
.even:
    pop cx
    push cx
    mov di, wl_scr + 32
.cp:
    mov al, [es:wl_scr+si]
    stosb
    inc si
    and si, 31
    loop .cp
    pop cx
    pop bx
    ret
%endif ; VID_EXT

; =============================================================================
; WLE_CMD - the verbs (SPEC.md 136.5): AL = WLV_*
; in:  AL; WLV_CHOOSE's SI = a NUL path in the kernel segment; DS = KERNEL
; out: CF and AL as SPEC.md 136.4.1's table (QUERY's SI too); AH spent;
;      every other register kept
; The caller holds the gfx lock or is the boot.
; =============================================================================
wl_cmd:
    cmp al, WLV_MEM
    ja .op
    push bx
    push cx
    push dx
    push di
    push bp
    push es
    cbw                         ; (AL <= WLV_MEM; no verb reads AX in)
    add ax, ax
    xchg bx, ax
    call [cs:bx+wl_vt]
    pop es
    pop bp
    pop di
    pop dx
    pop cx
    pop bx
    retf
.op:
    mov al, WLR_OP
    stc
    retf

wl_vt:
    dw wl_query, wl_choose, wl_none, wl_boot, wl_here, wl_mem

; WLV_QUERY - AL = 1 shown (a tile is loaded: wl_ch), SI = cp_sbuf holding
; its name with the spaces cut; AL = 0 none
wl_query:
    xor al, al
    cmp word [cs:wl_ch], 0
    je .r                       ; (CF = 0: equal)
    mov bx, 8
.c:
    dec bx
    mov al, [cs:wl_name+bx]
    mov [cp_sbuf+bx], al
    jnz .c
    mov bx, 8
.t:
    cmp byte [cp_sbuf+bx-1], ' '
    jne .e
    dec bx
    jnz .t
.e:
    mov byte [cp_sbuf+bx], 0
    mov si, cp_sbuf
    mov al, 1
    clc
.r:
    ret

; WLV_NONE - unhook: the ground is the theme's from the next rect on (wl_gnd
; answers CF = 1 with no tile), and the caller drops the image
wl_none:
    xor ax, ax                  ; (CF = 0)
    CSDO mov [CSEG wl_ch], ax
    ret

; WLV_BOOT - SYSTEM\APPDATA\DESKWALL.WAL off the boot volume, and hook it
wl_boot:
    push si
    call wl_dstage
    mov al, 1                   ; rooted at the boot volume
    call wl_read
    jc .x
    call wl_take
.x:
    pop si
    ret

; WLV_CHOOSE - the file at SI: read, checked, written to DESKWALL.WAL, and
; only then shown. Any refusal leaves what was shown (SPEC.md 136.4.1)
wl_choose:
    xor al, al                  ; the path says where it is
.rd:
    push si
    call wl_read
.got:
    jc .x
    call wl_dstage
    call wl_save
    jc .x
    call wl_take
.x:
    pop si
    mov ah, [cs:wl_ch]          ; AH = 0: nothing shown now either (the gate
    ret                         ; drops the image); `mov` keeps CF

; WLV_HERE - CHOOSE with no walk (SPEC.md 136.12.2): SI = a bare name in the
; folder the machine stands in - a Browse answer, whose folder the Standard
; File dialog left current (SPEC.md 38.7 step 7)
wl_here:
    mov al, 2                   ; wl_walk: here
    jmp short wl_choose.rd

; WLV_MEM - CHOOSE from memory (SPEC.md 136.12.2, the DRVC_WALL door):
; ES:SI = a whole .WAL in any segment, CX = its length. A length past
; WL_FMAX is WLR_BAD before a byte is copied; then wl_check and CHOOSE's tail
wl_mem:
    push si
    xor dx, dx
    mov ax, cx                  ; DX:AX = the bytes, wl_check's input
    cmp cx, WL_FMAX
    jbe .cp
    inc dx                      ; past WL_FMAX: DX != 0, wl_check's own
    jmp short .chk              ; WLR_BAD, before a byte is copied
.cp:
    push ds
    push es
    WL_ES                       ; ES = this image's data...
    pop ds                      ; ...DS = the caller's buffer
    mov di, wl_scr
    cld
    rep movsb
    pop ds
.chk:
    call wl_check
    jmp short wl_choose.got

; wl_dstage - SI = cp_sbuf holding the active file's path from the boot root
; (CP_SBUF is 28: the path and its NUL, exactly). Clobbers AX, BX
wl_dstage:
    xor bx, bx
.c:
    mov al, [cs:wl_dpath+bx]
    mov [cp_sbuf+bx], al
    inc bx
    or al, al
    jnz .c
    mov si, cp_sbuf
    ret

wl_dpath:   db 'SYSTEM\APPDATA\DESKWALL.WAL', 0
%if ($ - wl_dpath) > CP_SBUF
  %error "wallmod: the active wallpaper's path outgrew cp_sbuf"
%endif

; -----------------------------------------------------------------------------
; wl_read - read the .WAL at SI into wl_scr and check it (SPEC.md 136.2)
; in:  SI = the path (kernel segment, writable: wl_walk cuts it in place and
;      mends it), AL = 1 rooted at the boot volume / 0 the path says / 2 a
;      bare name in the current folder (WLV_HERE)
; out: CF = 0 a good file; CF = 1, AL = WLR_FILE/WLR_BAD
; clobbers: AX, BX, CX, DX, SI, DI, ES
; -----------------------------------------------------------------------------
wl_read:
    WLC drv_vol_bank            ; the user's volume, put back on every exit
    call wl_walk                ; SI = the file's name, standing in its folder
    jc .nf
    WL_ES
    mov bx, wl_scr
    mov cx, WL_FMAX             ; a bigger file is FERR_BIG before any data
    xor dx, dx                  ; is read (SPEC.md 18.4); a packed one comes
    call COLD_SEG:dwf_dskw_read ; through expanded (20.13.5)
    jnc .ok
    cmp ax, FERR_BIG            ; LONGER THAN ANY .WAL is not one: WLR_BAD,
    jne .nf                     ; the answer wl_check gives a wrong length
    mov dl, 1                   ; (SPEC.md 136.12.3: Browse offers anything
.ok:                            ; that is not a picture as a .WAL) - DX != 0
    call wl_check               ; is wl_check's own first refusal
    jmp short wl_back
.nf:
    mov al, WLR_FILE
; wl_bback - AL = a WLR_*: the user's volume back, CF = 1. wl_back - the
; volume back, every register and the flags kept (drv_vol_back's own rule):
; wl_read's and wl_save's one tail (size pass vsp1)
wl_bback:
    stc
wl_back:
    WLC drv_vol_back
    ret

; wl_save - wl_scr as the file at SI, from the boot root: ALWAYS WL_FMAX
; bytes (the tile, then wl_check's zeros), and IN PLACE when the file is
; there already (SPEC.md 136.4.1's save rule). dskw_write_at over a file
; that owns the bytes walks its chain and allocates nothing, so a second
; choice needs no free cluster - a replace allocates the new chain BEFORE it
; frees the old (SPEC.md 18.4), and the 360KB system disk has no room for
; two (136.10.3). Any refusal there - no file yet, or an older, shorter one
; whose clusters do not cover WL_FMAX - takes the whole-file write
; out: CF = 1, AL = WLR_SAVE: no SYSTEM\APPDATA, or the write refused
wl_save:
    WLC drv_vol_bank
    mov al, 1
    call wl_walk
    jc .no
    WL_ES
    mov bx, wl_scr
    mov cx, WL_FMAX
    xor ax, ax                  ; DX:AX = offset 0
    xor dx, dx
    call COLD_SEG:dwf_dskw_write_at ; IN PLACE: no cluster allocated
    jnc wl_back
    xor dx, dx
    call COLD_SEG:dwf_dskw_write    ; ...or created, UNPACKED: the reader
    jnc wl_back                     ; takes either
.no:
    mov al, WLR_SAVE
    jmp short wl_bback

; -----------------------------------------------------------------------------
; wl_walk - stand in the folder a path names; SI = its last component
; in:  SI = the path (kernel segment, writable); AL = 1: SI is relative to the
;      BOOT volume's root (the active file's own path). AL = 0, CPG_WALL's
;      forms (SPEC.md 136.4.1): `X:\...` from volume X's root, `\...` from
;      the boot root, and a BARE 8.3 name is a built-in - the boot volume's
;      SYSTEM\WALLPAPR\ (the lead's D3: a full built-in path is 30 bytes and
;      cp_sbuf is 28)
; out: CF = 0, SI -> the file's name; CF = 1 a folder or the volume refused
; clobbers: AX, BX, CX, DX, DI
;
; Each `\` is cut to a NUL for the stat and mended at once, so the caller's
; string is whole again whatever happens. A folder is a name whose attribute
; says so and whose cluster is not the root's; the move is dsk_goto's quiet
; one (no listing), as the Sticky Apps menu walks into STIKAPPS\.
; -----------------------------------------------------------------------------
wl_walk:
    cmp al, 1
    ja .r                       ; 2: HERE - already standing in its folder
    je .boot                    ; (CF = 0 out of the `ja`)
    cmp byte [si+1], ':'
    je .drive
    cmp byte [si], '\'
    je .root
    mov di, si                  ; BARE: no `\` anywhere, and an 8.3's length
.scan:
    mov al, [di]
    cmp al, '\'
    je .bad
    inc di
    or al, al
    jnz .scan
    sub di, si
    cmp di, 13
    ja .bad                     ; (12 characters and the NUL)
    call .home                  ; the boot volume's root...
    jc .r
    push si                     ; ...then SYSTEM\, then WALLPAPR\, each staged
    mov si, wl_s_sys            ; into cp_sbuf's tail - a dskw_* name is read
    call wl_cd                  ; through DS, and the caller's bare name sits
    jc .pop                     ; in the head (13 bytes at most)
    mov si, wl_s_wp
    call wl_cd
.pop:
    pop si
    ret
.root:
    inc si
.boot:
    call .home
    jc .r
    jmp short .comp
.drive:
    mov al, [si]
    and al, 0xDF                ; upper case
    sub al, 'A'
    cmp al, 26
    jae .bad
    cmp byte [si+2], '\'
    jne .bad
    add si, 3
    call .sv                    ; wl_vol = this drive
    xor bx, bx                  ; its root
    CLU_HI0R bx
    call COLD_SEG:dskf_dsk_goto
    jc .r
.comp:
    mov di, si
.f:
    mov al, [di]
    or al, al
    jz .last
    cmp al, '\'
    je .dir
    inc di
    jmp short .f
.dir:
    mov byte [di], 0
    call wl_cd0                 ; this component, in place
    mov byte [di], '\'          ; (a `mov`: wl_cd0's CF stands)
    jc .r
    lea si, [di+1]
    jmp short .comp
.last:
    cmp di, si
    je .bad                     ; a path ending in `\` names no file
    clc
.r:
    ret
.bad:
    stc
    ret
; .home - the boot volume's root, quietly; wl_vol = it. CF = 1 no disk
.home:
    WLC drv_mounted
    jc .hr
    mov al, [dsk_bootvol]
.sv:
    CSDO mov [CSEG wl_vol], al  ; (one store for both: a far call on kern_mega)
.hr:
    ret

; wl_cd - CS:SI = a folder's NUL name in this image: staged at cp_sbuf+15
; (kernel DS, clear of a bare name in cp_sbuf's head) and entered as wl_cd0.
; wl_cd0 - DS:SI = a folder's NUL name: stand in it, on volume [wl_vol].
; out: CF = 1 no such folder (or a file of that name), or the move refused.
; clobbers: AX, BX, CX, DX (wl_cd: SI too)
wl_cd:
    push di
    mov di, cp_sbuf + 15
    cld
.c:
    cs lodsb
    mov [di], al
    inc di
    or al, al
    jnz .c
    pop di
    mov si, cp_sbuf + 15
wl_cd0:
    call COLD_SEG:dwf_dskw_stat ; AL = attribute, BX = its first cluster
    jc .r
    test al, 0x10
    jz .no                      ; a FILE of that name is not the folder
%ifdef OS88_FAT32
    mov ax, bx                  ; BX:[dsk_ch], the stat's cluster (19.12.3)
    or ax, [dsk_ch]             ; CLU_TAX as one OR
                                ; (AX is 0 on .no as it was, and AL is
                                ; reloaded: kern_mega size pass 3, -5)
%else
    or bx, bx
%endif
    jz .no                      ; ...nor is the root, by any name
    mov al, [cs:wl_vol]
    call COLD_SEG:dskf_dsk_goto
.r:
    ret
.no:
    stc
    ret

wl_s_sys:   db 'SYSTEM', 0      ; the built-ins' folder (SPEC.md 136.3)
wl_s_wp:    db 'WALLPAPR', 0
%if CP_SBUF < 15 + 9
  %error "wallmod: wl_cd stages a folder name in cp_sbuf's tail"
%endif

; -----------------------------------------------------------------------------
; wl_check - is wl_scr a SPEC.md 136.2 file? Every field, and its length.
; in:  DX:AX = the bytes read (WL_FMAX at most: every caller bounds it). out:
;      CF = 0 good, wl_scr zero-padded to WL_FMAX past the tile; CF = 1,
;      AL = WLR_BAD. clobbers: AX, BX, CX, DX, SI, DI, ES (SI: every caller
;      sets or restores it after - wl_choose's tail, wl_boot's pop)
; -----------------------------------------------------------------------------
wl_check:
    or dx, dx
    jnz .bad
    cmp ax, WL_HDR
    jb .bad
    push ds
    WL_ES                       ; ES = this image for the rest of the check
    push es                     ; (the zero fill at the end), and DS too: the
    pop ds                      ; reads unprefixed (size pass vsp1)
    mov dx, ax                  ; DX = the bytes read, held to the compare
                                ; below (nothing between touches DX)
    mov si, wl_scr              ; SI = the file, every field off it
    cmp word [si], 'WA'
    jne .badp
    cmp word [si+2], 'LP'
    jne .badp
    mov ax, [si+4]              ; version 1; flags 0, or 1 = a palette follows
    cmp al, 1                   ; the mono tile (SPEC.md 120.25)
    jne .badp
    cmp ah, 1
    ja .badp
    cmp word [si+18], 0         ; reserved
    jne .badp
    mov bx, [si+6]              ; BL = cw, BH = ch
    call .dim
    jc .badp
    mov al, bl
    mul bh
    shr ax, 1
    xchg cx, ax                 ; CX = the colour tile's bytes
    mov bx, [si+8]              ; BL = mw, BH = mh
    call .dim
    jc .badp
    mov al, bl
    mul bh
    shr ax, 1
    shr ax, 1
    shr ax, 1                   ; ...and the mono tile's
    add ax, cx
    add ax, WL_HDR
    cmp byte [si+5], 0
    je .np
    add ax, WL_PAL              ; ...and the palette's 16 words (SPEC.md 120.25)
.np:
    cmp ax, dx
    ja .badp                    ; SHORTER than the header's sum. Longer is
    xchg di, ax                 ; padding (SPEC.md 136.2): DESKWALL.WAL is
    mov bx, 7                   ; always WL_FMAX bytes (wl_save)
.n:
    mov al, [si+10+bx]          ; the name: printable ASCII
    cmp al, 0x20
    jb .badp
    cmp al, 0x7E
    ja .badp
    dec bx
    jns .n
    mov cx, wl_scr + WL_FMAX    ; ZEROED from the tile's end to WL_FMAX, so
    add di, si                  ; the fixed-size active copy wl_save writes
    sub cx, di                  ; is the same bytes whatever was read before
    xor al, al
    cld
    rep stosb                   ; (CX = 0 for a full-size tile)
    clc
    pop ds
    ret
.badp:
    pop ds
.bad:
    mov al, WLR_BAD
    stc
    ret
; BL = a width (8, 16, 32 or 64), BH = a height (1..64): CF = 1 otherwise.
; Clobbers AL
.dim:
    mov al, bh
    dec ax
    cmp al, 63                  ; 1..64 as one unsigned window (0 wraps)
    ja .no
    test bl, 0x87               ; a width: no bit outside 08h..40h...
    jnz .no
    mov al, bl
    dec ax
    test al, bl                 ; ...and at most one of them...
    jnz .no
    cmp bl, 8                   ; ...and not none: CF = 1 for 0 alone
    ret
.no:
    stc
    ret

; -----------------------------------------------------------------------------
; wl_take - show the checked file in wl_scr: its name, the colour tile as four
; planes, the mono tile, both replicated to 64 pixels; wl_ch last
; clobbers: AX, BX, CX, DX, SI, DI, BP, ES. DS is kept: it is the IMAGE's in
; here (DS = ES, every read and write unprefixed - size pass vsp1), the kernel's
; again at the ret
; -----------------------------------------------------------------------------
wl_take:
    push ds
    WL_ES
    push es
    pop ds                      ; DS = ES = this image
    xor ax, ax
    mov [wl_ch], ax             ; nothing draws from a half-built tile (the
                                ; lock is held; this is the statement of it)
    mov [wl_rot], ax            ; wl_rot and wl_mrot: stored unturned
%if wl_mrot - wl_rot != 1
  %error "wl_take zeroes wl_rot and wl_mrot as one word"
%endif
    mov si, wl_scr + 10
    mov di, wl_name
    mov cx, 8
    cld
    rep movsb
    ; --- the colour tile -> wl_pl -------------------------------------------
    mov ax, [wl_scr+6]          ; AL = cw, AH = ch
    dec ax                      ; (cw >= 8: AH stands)
    mov [wl_cm], al             ; cw - 1: the column mask
    mov al, ah
    cbw                         ; (ch <= 64)
    mov [wl_cr], ax
    mov si, wl_scr + WL_HDR     ; SI = a colour row
    mov di, wl_pl
.crow:
    xor bp, bp                  ; BP = the pixel, 0..63
.cpx:
    mov bx, bp
    and bl, [wl_cm]             ; its column in the tile
    shr bx, 1                   ; its byte; CF = the low nibble
    mov al, [si+bx]
    jc .lo
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
.lo:
    shr al, 1                   ; the four planes' bits, into four bytes
    rcl dl, 1                   ; that fill leftmost-first
    shr al, 1
    rcl dh, 1
    shr al, 1
    rcl cl, 1
    shr al, 1
    rcl ch, 1
    inc bp
    test bp, 7
    jnz .cpx
    mov bx, bp
    dec bx
    shr bx, 1
    shr bx, 1
    shr bx, 1                   ; BX = the byte those eight pixels made
    mov [di+bx], dl
    mov [di+bx+WL_PS], dh
    mov [di+bx+2*WL_PS], cl
    mov [di+bx+3*WL_PS], ch
    cmp bp, 64
    jb .cpx
    mov bx, di                  ; each plane's row: byte 0 again at byte 8
.pad:
    mov al, [bx]
    mov [bx+8], al
    add bx, WL_PS
    cmp bx, wl_pl + 4 * WL_PS
    jb .pad
    add di, WL_RS
    mov al, [wl_cm]
    cbw                         ; (cw - 1 <= 63)
    inc ax
    shr ax, 1
    add si, ax                  ; the next colour row: cw / 2 bytes on
    dec word [wl_cr]
    jnz .crow
    ; --- the mono tile -> wl_mo (SI is its first byte now) -------------------
    mov dl, [wl_scr+8]
    shr dl, 1
    shr dl, 1
    shr dl, 1                   ; DL = its bytes a row: 1, 2, 4 or 8
    mov dh, dl
    dec dh                      ; DH = their mask
    mov al, [wl_scr+9]
    cbw                         ; (mh <= 64)
    mov [wl_mh], ax
    xchg cx, ax                 ; CX = its rows
    mov di, wl_mo
.mrow:
    xor bx, bx
.mb:
    push bx
    and bl, dh
    mov al, [si+bx]
    pop bx
    mov [di+bx], al
    inc bx
    cmp bx, 8
    jb .mb
    mov al, [di]                ; byte 0 again at byte 8
    mov [di+8], al
    add di, WL_RS
    mov al, dl
    cbw                         ; (DL <= 8)
    add si, ax
    loop .mrow
%ifdef WL_DEPTH
    mov di, wl_pal              ; the palette: SI is just past the mono tile
    mov cl, WL_PAL / 2          ; (flags 0: the zeros wl_check laid, unread;
    rep movsw                   ; CH = 0 out of the loop above)
    mov al, [wl_scr+5]
    mov [wl_hp], al             ; flags bit 0: this wallpaper has its own colours
%endif
    mov al, [wl_scr+7]
    cbw
    mov [wl_ch], ax             ; ...and every ground rect from here is ours
    mov al, 1
    pop ds
    clc
    ret

; KGO_PAIR's hop for this image (kernel.asm): wl_kgo / wl_cgo
KGO_PAIR wl
%ifdef KERN_MEGA
wl_ces:                         ; WL_ES's door: ES = the image's data segment.
    push cs                     ; mega_csdata turns the CS word under its own
    call KERNEL_SEG:mega_csdata ; return into the data half and keeps every
    pop es                      ; register and the flags
    ret
%endif

section .text
%endif ; OS88_WALL
%ifdef KERN_MEGA                ; kernel.asm's [CSEG x] again (the head's
 %xdefine CSEG WLM_CSEGK        ; override)
%endif
