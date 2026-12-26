; =============================================================================
; os8088 - apps/flipper/flipper.asm - FLOPPY FLIPPER, the SPINE
;
; A vertically scrolling pinball game for the 4.77 MHz 8088
; (docs/plans/completed/FLOPPY-FLIPPER-PLAN.md). The contract is docs/FLIPPER-SPEC.md.
; Milestone E1: Event Horizon shown and scrolled by the camera on VGA, CGA
; and Hercules, the ball drawn every image. E2: the model's physics
; (ffphys.inc) and the keys - the game is played. E3: the step made cheap,
; the flippers as sprites. E4: the sound (ffsnd.inc, included here), the
; display (ffdmd.inc, in each video module), the first props.
;
; THE SPINE is the primary segment (FLIPPER-SPEC 5.1): the identity, the
; window and its callbacks, the bracket, the loop driver, every OSAPI_* call
; and every claim. Everything that runs a frame is a PART, far-called by verb
; (ffabi.inc): the engine (ffeng.asm), one video module for the card on the
; glass (ffvga.asm, ffcga.asm, ffherc.asm) and the window's (ffshell.asm). What
; a launch alone needs is here too (ffload.inc; FLIPPER-SPEC 93.3).
;
; PORTED, not written (docs/plans/completed/FLOPPY-FLIPPER-REUSE.md section 8):
;   the launch   apps/1942/front.inc n_launch: pick the display, load on the
;                desktop where a refusal can be said, run, give back.
;   the parts    apps/wirearena/wirearena.asm wa_rbind and wa_partsmv: a
;                part's header checked against the build, its data segment
;                and code selector banked, and asked for again when the carve
;                moves. CHANGED: a verb is a far call through a vector with
;                BX = the callee's data (FLIPPER-SPEC 5.2), where Wire Arena
;                builds each call on the stack.
;   the release  bzvideo.inc bz_fullscreen: the launching key is given a
;                bounded time to come up before the mode set.
;   the keys     bzgame.inc bz_exitchk: one OSAPI_KEY_MAP a frame, and the
;                BIOS's typed keys drained so its buffer never fills.
;
; In the window: Enter plays. In the game: the Shift keys (or Z, and slash
; or M) the flippers, Space or Down the plunger, the arrows nudge; 1 / 2 the
; ball at half refresh or every refresh (the start-up speed test chooses,
; FLIPPER-SPEC 101), S the fine scroll, N the sound's device (AdLib where
; there is one, speaker, off), U the music, L the display's lines, P pauses,
; H the help pages (ff_help), Esc or F leaves.
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'Flipper', ff_entry, OS88_F_ICON | OS88_F_PARTS, OS88_STACK_DEFAULT
%define OP_NO_LAZYOK            ; EVERY part is lazy (FLIPPER-SPEC 71),
%define OP_UNPACKER ff_opunz    ; and packed as the tables are (117)
%include "os88parts.inc"
    OS88_ICON16                 ; a ball over a flipper (mask, then lines)
    dw 0x0000, 0x03c0, 0x0ff0, 0x1ff8, 0x1ff8, 0x3ffc, 0x3ffc, 0x1ff8
    dw 0x1ff8, 0x0ff0, 0x03c0, 0x0000, 0x7000, 0x7f00, 0x7ff8, 0x07fe
    dw 0x0000, 0x03c0, 0x0c30, 0x1008, 0x1308, 0x2304, 0x2004, 0x1008
    dw 0x1008, 0x0c30, 0x03c0, 0x0000, 0x7000, 0x4f00, 0x70f8, 0x07fe
    OS88_ICON16_END

%include "ffabi.inc"
%include "fftab.inc"             ; (a table's code: what ffl_v_link holds it to)
%include "drivers/sound/sndpkg.inc" ; SOUND.DRV's FM door (ffsnd.inc)

; SHELL: the window's content is the shell's to size (ffshell.inc ff_shopen)
FF_PENG     equ 0               ; the parts' rows (the table below): the engine
FF_PVIDEO   equ 1               ; ...+ FFK_*
FF_NCLAIM   equ 8               ; claims a launch may hold at once
FF_SCRATCH  equ 0FE00h          ; the VGA's staging buffer: a band and the next, packed (tools/fftable.py's STAGE)
; what a launch claims at its most, KB (FLIPPER-SPEC 23's table, measured on
; the first frame, plus what is held only while it loads): the pre-check's
FF_ENGKB    equ 57              ; what the engine takes, when it is not here yet
FF_RELWAIT  equ 9               ; ticks the launching key gets to come up

; the launch's answers ([ff_err]), each a sentence in the window and a toast
FFERR_NONE  equ 0
FFERR_DISP  equ 1               ; no display here offers a mode we use
FFERR_MCGA  equ 2               ; an MCGA: no start address
FFERR_PART  equ 3               ; a part would not come (its toast said why)
FFERR_TABLE equ 4               ; the table file is missing or not ours
FFERR_MEM   equ 5
FFERR_MODE  equ 6               ; the mode or the bracket was refused
FFERR_ABI   equ 7               ; a module is not this build's
FFERR_TVER  equ 8               ; the table's code is for another engine
FFERR_SWAP  equ 9               ; the table's disk is not in the drive (85.5)

; a verb in a part: BX = its data segment, a far call through the vector the
; binding wrote (FLIPPER-SPEC 5.2)
%macro FF_ECALL 1
    mov bx, [ff_eds]
    call far [ff_ev + 4 * (%1)]
%endmacro
%macro FF_VCALL 1
    mov bx, [ff_vds]
    call far [ff_vv + 4 * (%1)]
%endmacro

; -----------------------------------------------------------------------------
; ff_entry - the package's entry proc: SI is the kernel's (the file's name),
; so the parts standard first (SPEC.md 20.12)
; -----------------------------------------------------------------------------
ff_entry:
    push es
    call op_load                ; the carve: the engine
    pop es
    jc .out                     ; (a toast has said why)
    mov di, ff_kmap             ; the key map, armed - and refused by
    call OSAPI_KEY_MAP          ; kern_small, which this game refuses in turn
    jc .small
    call ff_shopen              ; SHELL: the window's part, the tables, the
    jc .out                     ; settings, the window's size (ffshell.inc)
    mov si, ff_tpl
    call OSAPI_WM_CREATE
    jc .out
    OS88_REGION_MOVABLE ff_ret  ; no word of ours names our own region
    mov [ff_win], bx
    mov ax, 1                   ; SHELL: the picture, as soon as the window is up
    call OSAPI_WM_TIMER         ; (ff_ontimer)
    clc
.out:
    ret
.small:
    mov si, ff_t_small
    push es
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
    pop es
    stc
ff_ret:
    ret

; -----------------------------------------------------------------------------
; ff_engine - THE ENGINE, every table's (FLIPPER-SPEC 85). Fetched by the first
; launch and kept. CF = 1: it would not come, or it is not this build's
; ([ff_err])
; -----------------------------------------------------------------------------
ff_engine:
    cmp byte [ff_eng], 0
    jne .here
    mov byte [ff_err], FFERR_PART
    mov al, FF_PENG
    call op_fetch
    jc .r
    mov al, FF_PENG
    call ff_psum
    jc .drop
    mov byte [ff_eng], 1
.here:
    mov byte [ff_err], FFERR_ABI
    push es
    mov ax, FF_PENG | ('E' << 8)
    mov cl, FFE_NVERB
    mov di, ff_ev
    call ff_bind
    jc .out
    mov [ff_eds], bx
    mov es, bx
    mov ax, [es:FFE_TABP]
    mov [ff_etab], ax
    mov ax, [es:FFE_KMAPP]
    mov [ff_ekmap], ax
    clc
.out:
    pop es
    jnc .r
.drop:
    mov byte [ff_eng], 0
    mov al, FF_PENG
    call op_drop
    stc
.r:
    ret

; -----------------------------------------------------------------------------
; ff_ksamp - THE KEY SAMPLER (FLIPPER-SPEC 27), PROTECTED MODE'S: in real mode
; ff_key9 below has every press and this is never called ([FFL_KCB] 0). A FAR
; proc the engine calls from its waits and between its long stretches of work,
; BX = our data segment: the map as it is NOW (OSAPI_KEY_MAP, SPEC.md 9.7.3 - a copy, about
; 650 clocks; the engine itself calls no kernel slot), and the two Shifts'
; bits OR-ed into [ff_klat] for the next frame's keys. A Shift types nothing,
; so this is the only way a Shift tap shorter than a frame is seen; no FSX
; rate hook could do it (a hook may call nothing in the kernel, SPEC.md
; 53.2.2, and the map is not ours to point at). Keeps every register
; -----------------------------------------------------------------------------
FF_KS_LSHIFT equ 2Ah            ; make codes (SPEC.md 9.7)
FF_KS_RSHIFT equ 36h
FF_KS_H     equ 23h
ff_ksamp:
    push ds
    push ax
    push di
    pushf
    mov ds, bx
    mov di, ff_kmap             ; (the launch's 16 bytes: nobody's since)
    call OSAPI_KEY_MAP
    mov al, [ff_kmap + (FF_KS_LSHIFT >> 3)]
    and al, 1 << (FF_KS_LSHIFT & 7)
    or [ff_klat], al
    mov al, [ff_kmap + (FF_KS_RSHIFT >> 3)]
    and al, 1 << (FF_KS_RSHIFT & 7)
    or [ff_klat + 1], al
    popf
    pop di
    pop ax
    pop ds
    retf

; -----------------------------------------------------------------------------
; ff_key9 - int 09h, OURS WHILE THE GAME RUNS (SPEC.md 53.1.1 lets a bracket have
; the vector; FLIPPER-SPEC 100): the kernel's and the BIOS's handlers first, then
; the BIOS's own two Shift bits. One that has just gone down is a press, in
; [ff_klat] for the next frame however soon it comes up. No port is read: what is
; at 60h is theirs. REAL MODE ONLY (ff_hook9), so CS is our data segment too
; -----------------------------------------------------------------------------
KB_SHIFTS   equ 0417h           ; the BIOS's flags: bit 0 the right one, 1 the left
ff_key9:
    pushf
    call far [cs:ff_old9]
    push ax
    push ds
    xor ax, ax
    mov ds, ax
    mov al, [KB_SHIFTS]
    push cs
    pop ds
    mov ah, al
    xchg al, [ff_kshf]
    not al
    and al, ah                  ; AL = what went down
    test al, 2
    jz .nl
    or byte [ff_klat], 1 << (FF_KS_LSHIFT & 7)
.nl:
    test al, 1
    jz .nr
    or byte [ff_klat + 1], 1 << (FF_KS_RSHIFT & 7)
.nr:
    pop ds
    pop ax
    iret

; ff_hook9 - the vector taken, unless the sampler is in use (protected mode: the
; processor does not look at the vectors there). ff_unhook9 - and given back, if it
; was. Both clobber AX, BX
ff_hook9:
    cmp word [ff_link + FFL_KCB], 0
    jne .r
    push es
    xor bx, bx
    mov es, bx
    mov al, [es:KB_SHIFTS]      ; (one held now has had its press)
    mov [ff_kshf], al
    mov ax, ff_key9
    mov bx, cs
    pushf
    cli
    xchg ax, [es:9 * 4]
    xchg bx, [es:9 * 4 + 2]
    mov [ff_old9], ax
    mov [ff_old9 + 2], bx
    popf
    pop es
.r:
    ret

ff_unhook9:
    mov bx, [ff_old9 + 2]
    or bx, bx                   ; (a vector's segment is never 0)
    jz .r
    push es
    xor ax, ax
    mov es, ax
    mov ax, [ff_old9]
    pushf
    cli
    mov [es:9 * 4], ax          ; (the old one is ff_key9's until the vector is not)
    mov [es:9 * 4 + 2], bx
    popf
    pop es
    mov word [ff_old9 + 2], 0
.r:
    ret

; -----------------------------------------------------------------------------
; ff_bind - AL = a part's row, AH = its kind letter, CL = the verbs this
; build expects, DI = their vectors (a dword each). The header checked
; (FLIPPER-SPEC 5.3), the vectors written through the part's CODE selector.
; -> CF = 0, BX = its data segment. Clobbers AX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
ff_bind:
    push es
    mov [ff_brow], al
    mov dx, ax
    call ff_pseg
    mov bx, ax
    or bx, bx
    jz .bad
    mov es, bx
    cmp word [es:FFM_MAGIC], 'FF'
    jne .bad
    cmp byte [es:FFM_MAGIC + 2], 'M'
    jne .bad
    cmp [es:FFM_KIND], dh
    jne .bad
    cmp byte [es:FFM_ABI], FF_ABI
    jne .bad
    cmp [es:FFM_NVERB], cl
    jne .bad
    call OSAPI_CPU_INFO         ; its CODE selector (op_cseg's own way: a claim's
    mov dx, bx                  ; pair)
    OS88_CODESEL dx, ah
    xor ch, ch
    mov si, FFM_VERB
.v:
    mov ax, [es:si]
    mov [di], ax
    mov [di + 2], dx
    inc si
    inc si
    add di, 4
    loop .v
    clc
    jmp short .out
.bad:
    stc
.out:
    pop es
    ret

; --- the window -----------------------------------------------------------------
; SHELL: the window is the shell's (FLIPPER-SPEC 57). Its callbacks - ff_paint,
; ff_onkey, ff_onclick, ff_ondrag, ff_onup, ff_about - are thunks into the
; shell part, and what the spine does for it (the tables, the settings, the
; play) is in ffshell.inc
%include "ffshell.inc"
%include "ffkeep.inc"           ; "Reload tables" (FLIPPER-SPEC 85.5)
%include "ffsums.inc"           ; ff_psums: each part's words added (tools/ffsize.py)

; -----------------------------------------------------------------------------
; ff_pick - the display the window is on, and the card the game runs on there:
; [ff_card], [ff_mode], [ff_fsdisp]. CF = 1 and [ff_err]
; -----------------------------------------------------------------------------
ff_pick:
    mov byte [ff_err], FFERR_DISP
    mov bx, [ff_win]
    mov dx, (1 << FSXM_MODEX) | (1 << FSXM_CGA320) | (1 << FSXM_HERC)
    call fsxw_pick              ; AX = the modes, DL = the kind, CH = display
    jc .r
    mov [ff_fsdisp], ch
    mov byte [ff_err], FFERR_MCGA
    cmp dl, VID_MCGA
    stc
    je .r
    mov byte [ff_ega], 0        ; (an EGA runs the CGA's module: FLIPPER-SPEC 97.6)
    cmp dl, VID_EGA
    jne .nega
    inc byte [ff_ega]
.nega:
    mov bx, FFK_VGA | (FSXM_MODEX << 8)
    test ax, 1 << FSXM_MODEX
    jnz .card
    mov bx, FFK_CGA | (FSXM_CGA320 << 8)
    test ax, 1 << FSXM_CGA320
    jnz .card
    mov bx, FFK_HERC | (FSXM_HERC << 8)
.card:
    mov [ff_card], bx           ; (and ff_mode, the byte after it)
    clc
.r:
    ret

; ff_memory - what a launch of the selected table still has to claim, against
; what the heap can deliver (MEMP_AVAIL's total: every claim here is under
; 64KB, so the total is what binds): AX = needs, BX = has, KB. The engine and
; the video module count only while they are not here; the shell's own claim
; counts as free, for a launch that wants it takes it (ff_claimp). CF = 1: it
; does not fit
ff_memory:
    mov bl, MEMP_AVAIL
    call OSAPI_MEM_P            ; BX = the total, paragraphs
    mov cl, 6
    shr bx, cl                  ; ...KB
    cmp byte [ff_shin], 0
    je .w
    mov ax, [ff_wds]
    call ff_partkb
    add bx, ax
.w:
    mov ax, [ff_kpar]           ; (and so is what "Reload tables" keeps: ff_kshed)
    shr ax, cl
    add bx, ax
    mov al, [ff_card]
    call ff_wants
    cmp bx, ax                  ; (has, needs)
    ret

; ff_wants - AL = a card: AX = KB, what a launch of the selected table has still to claim
; on it. Keeps the rest
ff_wants:
    push bx
    push si
    xor ah, ah
    mov si, ax
    mov al, [ff_need + si]
    shl ax, 1
    cmp byte [ff_eng], 0
    jne .v
    add ax, FF_ENGKB
.v:
    cmp byte [ff_fetched], 0
    je .c
    mov bx, ax
    mov ax, [ff_vds]
    call ff_partkb
    sub bx, ax
    xchg ax, bx
.c:
    pop si
    pop bx
    ret

; ff_partkb - AX = a part's segment -> its KB, whole ones
ff_partkb:
    push es
    mov es, ax
    mov al, [es:FFM_SIZE + 1]
    pop es
    shr al, 1
    shr al, 1
    xor ah, ah
    ret

; -----------------------------------------------------------------------------
; ff_launch - the display, the loads a refusal can be said for, the bracket,
; and everything given back (n_launch's order). [ff_err] = the answer
; -----------------------------------------------------------------------------
ff_launch:
    call ff_pick
    jc .say
    ; THE MEMORY, ASKED BEFORE THE DISK IS TOUCHED (FLIPPER-SPEC 23; the SDK's
    ; rule: refusing after ten seconds of motor is not refusing), and the
    ; refusal says both figures
    call ff_memory
    pushf
    mov di, ff_e5 + 6
    call .dec3
    xchg ax, bx
    cmp ax, 999
    jbe .m1
    mov ax, 999
.m1:
    mov di, ff_e5 + 31
    call .dec3
    popf
    jae .mem
    mov byte [ff_err], FFERR_MEM
    jmp .say
.dec3:                          ; AX (under 1000) in three figures at DI
    push ax
    push bx
    mov bl, 10
    div bl                      ; AL = tens and hundreds, AH = units
    add ah, '0'
    mov [di + 2], ah
    xor ah, ah
    div bl
    add ah, '0'
    mov [di + 1], ah
    add al, '0'
    cmp al, '0'
    jne .d1
    mov al, ' '
.d1:
    mov [di], al
    pop bx
    pop ax
    ret
.mem:
    mov byte [ff_err], FFERR_NONE
..@ff_t_load0:
    call ff_pstart              ; "Loading", and the bar's ground
    call ff_load
    jnc .up
    cmp byte [ff_err], FFERR_MEM ; there is enough, by ff_memory, and it lies in pieces:
    stc                         ; everything given back, the video module too, and once
    jne .up                     ; more
    cmp byte [ff_moved], 0      ; (but the module, where another disk may be in and it
    je .all                     ; is not kept: it could not be had again)
    cmp byte [ff_krow + FFKR_ROW], 0
    jne .all
    call ff_unclaim
    jmp short .two
.all:
    call ff_unload
.two:
    call ff_load
.up:
    mov byte [ff_pon], 0
    jc .back
    mov ax, ff_main
    mov bx, [ff_win]
    xor cl, cl
    mov ch, [ff_fsdisp]
    call OSAPI_FSX_RUN
    jnc .back
    mov byte [ff_err], FFERR_MODE
.back:
..@ff_t_over:                   ; (a second try unloads as well: this is the end)
    call ff_unload
    cmp byte [ff_err], FFERR_TABLE ; (a head that stood ready may be an older file's:
    jne .say                    ; the next Play reads it afresh)
    mov byte [ff_tabin], 0
.say:
    mov bl, [ff_err]
    or bl, bl
    jz .r
    cmp bl, FFERR_PART          ; (the parts standard has said its own)
    je .r
    xor bh, bh
    shl bx, 1
    mov si, [ff_toasts + bx]
    push ds
    pop es
    xor cx, cx
    call OSAPI_TOAST
.r:
    ret

; -----------------------------------------------------------------------------
; WHAT A LAUNCH WANTS THAT THE WINDOW CAN HAVE READY (FLIPPER-SPEC 93.4): the
; engine, the card's video module, and the table's head with its code linked
; behind the engine. Each is a step of its own and does nothing when its work
; is done: ff_ontimer (ffshell.inc) takes one at a time while the player
; looks at the window, and ff_load all that are left. CF = 1 and [ff_err]
; -----------------------------------------------------------------------------
ff_video:
    mov byte [ff_err], FFERR_PART
    mov al, [ff_card]
    cmp byte [ff_fetched], 0
    je .get
    cmp al, [ff_vcard]
    je .here
    call ff_dropvid             ; (the window is on another card's display now)
    mov al, [ff_card]
.get:
    mov [ff_vcard], al
    add al, FF_PVIDEO
.fetch:
    push ax
    call ff_fetch
    pop ax
    jnc .got
    cmp word [ff_kc], 0         ; (a kept one wants memory and no more: the shell's)
    stc
    je .r
    call ff_dropshell
    jnc .fetch
    ret
.got:
    mov byte [ff_fetched], 1
    call ff_psum
    jnc .here
    call ff_dropvid
    stc
    ret
.here:
    mov byte [ff_err], FFERR_ABI
    mov al, [ff_card]
    add al, FF_PVIDEO
    mov ah, 'V'
    mov cl, FFV_NVERB
    mov di, ff_vv
    push ds                     ; (op_fetch left ES its own)
    pop es
    call ff_bind
    jc .r
    mov [ff_vds], bx
.r:
    ret

ff_dropvid:
    cmp byte [ff_fetched], 0
    je .r
    mov byte [ff_fetched], 0
    mov al, [ff_vcard]
    add al, FF_PVIDEO
    call ff_drop
.r:
    ret

; ff_table - the selected table's head and code, into the engine's room and
; linked. [ff_tabin] = its record's number + 1 (ff_shtid) while they stand there as
; they were linked: a game takes that away (ff_main), for it writes among them, and
; so does a press of "Reload tables"
ff_table:
    call ff_shtid
    cmp al, [ff_tabin]
    jne .read
    mov al, [ff_card]           ; (and a head is kept as one card reads it)
    cmp al, [ff_tabcard]
    jne .read
    clc
    ret
.bad:
    call ff_unclaim             ; (the code's claim: no other stands yet)
    stc
    ret
.read:
    mov byte [ff_tabin], 0
    mov ax, 0FFFFh              ; no read yet: the first one seeks
    mov [ff_next], ax
    mov [ff_next + 2], ax
    ; --- the table's head: one read, into the engine's own segment ----------
    mov byte [ff_err], FFERR_TABLE
    mov ah, [ff_need + 3]       ; the head and, straight behind it, the table's
    or ah, ah                   ; code: ONE READ, as long as the window has seen
    jz .hdef                    ; this file say (FFT_NEED)
    cmp ah, FFE_TABSZ / 1024
    jbe .hlen
.hdef:
    mov ah, FFE_HEADSZ / 1024
.hlen:
    xor al, al
    shl ax, 1
    shl ax, 1
    mov si, ax
    xor ax, ax
    xor cx, cx
    mov dx, [ff_eds]            ; (over the last table's code)
    mov bx, [ff_etab]
    call ff_readat
    jc .bad
    mov [ff_hgot], ax
    mov cx, ax
    mov es, [ff_eds]
    mov si, [ff_etab]
    mov [ff_ehead], si
    call ffl_v_check
    jc .bad
    mov cx, dx                  ; (the header and the directory: their words add
    mov dx, es                  ; up to 0, pressed or not: FLIPPER-SPEC 85.5)
    mov bx, si
    xor ax, ax
    call ff_sum1
    jc .bad
    ; --- the table's own code (FLIPPER-SPEC 85), linked to this engine --------
    mov al, FFC_CODE
    xor dl, dl
    call ff_getchunk
    jc .bad
    push dx
    mov es, [ff_eds]
    mov si, [ff_etab]
    ; ...and behind it in that chunk what the head's inline entries speak of: to
    ; its place behind the directory (FLIPPER-SPEC 102)
    mov cx, [ff_ent + FFD_ULEN]
    mov bx, [ff_ent + FFD_A]
    sub cx, bx
    jb .bads
    mov di, [es:si + FFT_HEADLEN]
    sub di, cx
    jb .bads
    add di, si
    push si
    push ds
    mov ds, dx
    mov si, bx
    cld
    rep movsb
    pop ds
    pop si
    mov al, [ff_card]           ; what this card reads of the head, to the far
    call ffl_v_head             ; end of the room; the code to its beginning
    jnc .linked
.bads:
    pop dx
    jmp .bad
.linked:
    pop dx
    mov [ff_ehead], si
    push dx
    mov es, dx
    push si
    call ff_shtid
    pop si
    mov cx, [ff_ent + FFD_A]
    mov bl, al
    mov dx, [ff_eds]
    mov byte [ff_err], FFERR_TVER
    push bx
    call ffl_v_link
    pop bx
    pop dx
    pushf
    push bx
    call ff_dropclaim
    pop bx
    popf
    jc .r
    mov [ff_tabin], bl
    mov al, [ff_card]
    mov [ff_tabcard], al
    clc
.r:
    ret

; -----------------------------------------------------------------------------
; ff_load - on the desktop: what the window had not ready, the claims, and the
; groups of chunks (ff_groups) that live in RAM. CF = 1 and [ff_err]
; -----------------------------------------------------------------------------
ff_load:
    push ds
    pop es
    mov di, ff_link
    mov cx, FFL_SIZE / 2
    xor ax, ax
    rep stosw
    mov di, ff_claims
    mov cx, FF_NCLAIM
    rep stosw
    mov [ff_scr], ax
    mov [ff_hp2], ax
    call ff_still               ; (a table made ready: is its disk in the drive yet?)
    call ff_engine
    jc .no
    call ff_video
    jc .no
    call ff_table
    jnc .ready
.no:
    jmp .fail
.ready:
    push ds
    pop es
    mov ax, [ff_vv + 2]
    mov [ff_link + FFL_VCS], ax
    mov ax, [ff_vds]
    mov [ff_link + FFL_VDS], ax
    mov si, ff_vv               ; the video verbs' offsets, for the engine
    mov di, ff_link + FFL_VVERB
    mov cx, FFV_NVERB
.vo:
    lodsw
    stosw
    lodsw
    loop .vo
    mov ax, [ff_eds]
    mov [ff_link + FFL_EDS], ax
    mov word [ff_link + FFL_KCB], ff_ksamp ; the key sampler, for the engine's
    mov [ff_link + FFL_SCS], cs ; waits (FLIPPER-SPEC 27)
    mov [ff_link + FFL_SDS], ds
    mov ax, cs                  ; REAL MODE - our code and our data are one segment -
    mov dx, ds                  ; has int 09h instead (ff_key9), and no sampler
    cmp ax, dx
    jne .samp
    mov word [ff_link + FFL_KCB], 0
.samp:
    mov word [ff_klat], 0
    mov word [ff_khand], 0
    mov ax, 0FFFFh              ; (the first read seeks)
    mov [ff_next], ax
    mov [ff_next + 2], ax
    call ff_ptotal              ; (the bar's whole length, off the directory)
    call ff_hfind               ; (its help pages: where, for H)
    mov byte [ff_err], FFERR_TABLE
    mov ax, [ff_ehead]
    mov [ff_link + FFL_HEAD], ax
    mov si, ff_inl              ; where the inline chunks are, in that segment
.inl:
    lodsw                       ; AL = the chunk, AH = its link word
    or al, al
    jz .links
    cmp al, FFC_PAL             ; (the VGA's alone)
    jne .i1
    cmp byte [ff_card], FFK_VGA
    jne .inl
.i1:
    push si
    mov bl, ah
    xor bh, bh
    lea di, [bx + ff_link]
    xor dl, dl
    call ff_find
    pop si
    jc .fail
    mov ax, [ff_ent + FFD_OFF]
    add ax, [ff_ehead]
    mov [di], ax
    jmp short .inl
.links:
    mov byte [ff_free], 1
.fit:                           ; what is kept is given up FIRST, if it must be: later it
    call ff_memory              ; would leave its hole among the table's claims
    mov dx, [ff_kpar]
    mov cl, 6
    shr dx, cl
    sub bx, dx
    cmp bx, ax
    jae .fits
    call ff_kshed
    jnc .fit
.fits:
    call ff_claimall
    jc .fail
    mov dx, [ff_link + FFL_MAP0]
    call ff_sndsegs             ; (the sound rides the first map)
    jc .fail
    mov word [ff_gi], 0
    mov byte [ff_inbr], 0
    call ff_groups
    jc .fail
    cmp byte [ff_card], FFK_VGA
    je .ok
    call ff_image
.ok:
    mov byte [ff_err], FFERR_NONE
    mov byte [ff_free], 0       ; (CF = 0)
    clc
    ret
.fail:
    mov byte [ff_free], 0
    stc
    ret
ff_inl:
    db FFC_DESC, FFL_DESC, FFC_POLE, FFL_POLE, FFC_PATH, FFL_PATH
    db FFC_KONST, FFL_KONST     ; the model's numbers for this card's rate
    db FFC_PROPS, FFL_PROPS, FFC_TRIG, FFL_TRIG
    db FFC_FLIP, FFL_FLIP       ; the flippers' poses: where, how big
    db FFC_SFX, FFL_SFX         ; an event's effect (FLIPPER-SPEC 14)
    db FFC_SCENES, FFL_TEXT     ; the display's words
    db FFC_MUSIC, FFL_MUS       ; where the bank and the songs are
    db FFC_PAL, FFL_PAL
    dw 0

; -----------------------------------------------------------------------------
; ff_claimall - every claim whose size the directory says, before a chunk is
; read (the ball's, ff_ball, wait for its frames' height). An owner may hold
; EIGHT (SPEC.md 50), the engine, the video module and the shell among them:
;       all        the first map (with the sound), and the STAGING buffer (ff_scr,
;                  [ff_scrb] bytes): where a group is read. On the ring cards
;                  it IS the first map's, whose chunk is the last read
;                  (FLIPPER-SPEC 102.4); the VGA's goes back when its bands
;                  are in VRAM
;       the ring cards  the picture (the Hercules: its first band)
;       Hercules   the picture's second band with the clips behind it, the
;                  second map; two for the ball, the poses behind the second
;       the others the clips with the second map behind them, or, that not
;                  fitting 64KB, a CGA's poses; what is left over by itself
; CF = 1 and [ff_err]
; -----------------------------------------------------------------------------
ff_claimall:
    cmp byte [ff_card], FFK_HERC
    jne .keep
    call ff_dropshell           ; (its eight are its own. A ninth asked for and
.keep:                          ; refused empties the kernel's caches first)
    mov ax, FF_SCRATCH
    cmp byte [ff_card], FFK_VGA
    je .scr
    mov ax, FFC_ART
    call ff_ulen
    add ax, 1024                ; (NOT WANTED BY THE PICTURE: Event Horizon's on a Hercules
    call ff_claimb              ; is 46.8KB, and the hole the desktop's cache leaves in a
    jc .r0                      ; launch after 640K's is 47: in it, it had the last claim,
    mov [ff_link + FFL_IMG0], dx ; 62.5, go without, and the launch began again)
    mov ax, FFC_COLL
    call ff_ulen
    add ax, 1024 + 511          ; (the chunk and a read's last cluster, whole
    and ax, 0FE00h              ; sectors: a page's end cuts a read clean)
.scr:
    mov [ff_scrb], ax
    call ff_claimb
    jc .r0
    mov [ff_scr], dx
    cmp byte [ff_card], FFK_VGA
    jne .map0
    mov ax, FFC_COLL
    call ff_ulen
    call ff_claimb
    jc .r0
.map0:
    mov [ff_link + FFL_MAP0], dx
    mov word [ff_link + FFL_CLIPO], 0FFFFh
    mov ax, FFC_SCENES | 0100h
    call ff_ulen
    mov cx, ax                  ; CX = the clips (0: a table with none)
    jcxz .nc
    mov word [ff_link + FFL_CLIPO], 0
.nc:
    cmp byte [ff_card], FFK_HERC
    jne .two
    mov ax, FFC_ART | 0100h     ; the Hercules: its second band, whole
    call ff_ulen                ; paragraphs (80 bytes a line), then the clips
    mov [ff_hlen], ax
    test al, 15
    jnz .bad
    call .behind                ; DX = the claim, BX = the segment behind
    jc .r0
    mov [ff_hp2], dx
    jcxz .map1
    mov [ff_link + FFL_CLIPS], bx
    jmp short .map1
.r0:
    ret
.bad:
    mov byte [ff_err], FFERR_TABLE
    stc
    ret
.two:
    jcxz .map1
    push cx
    mov ax, FFC_COLL | 0100h
    call ff_ulen
    pop cx
    xchg ax, cx                 ; AX = the clips, CX = what goes behind them
    push ax
    call .behind
    pop ax
    jnc .cm
    cmp byte [ff_card], FFK_CGA
    jne .clips
    push ax
    mov ax, FFC_ART | 0100h
    call ff_ulen
    mov cx, ax
    pop ax
    push ax
    call .behind
    pop ax
    jc .clips
    mov [ff_link + FFL_CLIPS], dx
    mov [ff_link + FFL_POSE], bx
    jmp short .map1
.cm:
    mov [ff_link + FFL_CLIPS], dx
    mov [ff_link + FFL_MAP1], bx
    jmp short .rest
.clips:
    call ff_claimb
    jc .r0
    mov [ff_link + FFL_CLIPS], dx
.map1:
    mov ax, FFC_COLL | 0100h
    call ff_ulen
    call ff_claimb
    jc .r0
    mov [ff_link + FFL_MAP1], dx
.rest:
    cmp byte [ff_card], FFK_CGA
    jb .vga
    ja .ok
    cmp word [ff_link + FFL_POSE], 0
    jne .ok
    mov ax, FFC_ART | 0100h
    call ff_ulen
    or ax, ax
    jz .ok
    call ff_claimb
    jc .r
    mov [ff_link + FFL_POSE], dx
.ok:
    clc
.r:
    ret
.vga:
    mov ax, FFC_BALL
    call ff_ulen
    call ff_claimb
    jc .r
    mov [ff_link + FFL_BALL0], dx
    mov ax, FFC_BALL | 0100h    ; (a table's second ball: FLIPPER-SPEC 83)
    call ff_ulen
    or ax, ax
    jz .ok
    call ff_claimb
    jc .r
    mov [ff_link + FFL_BALL1], dx
    clc
    ret
; AX bytes and, behind them from the next paragraph on, CX: one claim. -> DX its
; segment, BX a segment over the second (OSAPI_SEG, SEG_SUB: nothing here adds to
; a segment). CF = 1: over 64KB together, or refused. Keeps CX
.behind:
    add ax, 15
    jc .br
    and al, 0F0h
    push ax
    add ax, cx
    jc .bp
    cmp ax, 0FFE0h
    cmc
    jc .bp
    push cx
    call ff_claimb
    pop cx
    jc .bp
    pop ax
    push dx
    push cx
    mov cl, 4
    shr ax, cl
    xor cx, cx
    mov bl, SEG_SUB
    call OSAPI_SEG
    mov bx, dx
    pop cx
    pop dx
    ret
.bp:
    pop ax
    stc
.br:
    ret

; ff_ulen - AL = a chunk id, AH = which: AX = its unpacked bytes, 0 when this
; card has none. Clobbers DX, SI
ff_ulen:
    push cx
    mov dl, ah
    call ff_find
    mov ax, [ff_ent + FFD_ULEN]
    jnc .r
    xor ax, ax
.r:
    pop cx
    ret

; ff_claimb - AX bytes, ff_claimp - AX paragraphs: a claim of this launch, DX.
; THE SHELL'S PART STAYS THROUGH A GAME WHERE IT CAN (FLIPPER-SPEC 93.5): a
; refusal - the heap's or the eighth claim's - takes it and asks again. CF = 1
; and [ff_err]. Clobbers AX, BX, CX
ff_claimb:
    add ax, 15
    mov cl, 4
    rcr ax, 1
    dec cl
    shr ax, cl
ff_claimp:
    push ax
    mov cx, ax
    mov ax, ff_slide            ; (what stands in the way may make room: below)
    call ff_loosen
    xchg ax, cx
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    pushf
    xor ax, ax
    call ff_loosen
    popf
    pop ax
    jnc .got
    call ff_dropshell
    jnc ff_claimp
    push si
    call ff_kshed
    pop si
    jnc ff_claimp
    mov byte [ff_err], FFERR_MEM
    ret
.got:
    call ff_addclaim
    mov byte [ff_err], FFERR_TABLE
    clc
    ret

; WHAT FITS, PLAYS. The engine and the video module stand where the desktop left them,
; with holes round them that add up to a claim and are none: a launch with 78KB free was
; refused 57. While ff_load claims, and at no other time, they may move (SPEC.md 66: the
; heap slides what may move together before it refuses): nobody has their segments yet
; but the words here - the engine is handed the link block, and the module its own, in
; the bracket.
; ff_loosen - AX = ff_slide, or 0 to pin them again. Keeps every register
ff_loosen:
    cmp byte [ff_free], 0
    je .r
    push dx
    mov dx, [ff_eds]
    call OSAPI_MEM_MOVABLE
    mov dx, [ff_vds]
    call OSAPI_MEM_MOVABLE
    pop dx
.r:
    ret

; ff_slide - the heap moved the claim at BX to DX: every word that names it. (In protected
; mode a claim's selector stays: the two are one, and this changes nothing)
ff_slide:
    push ax
    push cx
    push si
    push di
    cmp [ff_kc], bx             ; (the kept streams lie behind the module)
    jne .w
    mov ax, dx
    sub ax, bx
    add [ff_kcs], ax
.w:
    cmp [ff_vds], bx            ; (and help's room in the module, found before the claims:
    jne .h                      ; the pages were unpacked over the game where it had been)
    mov ax, dx
    sub ax, bx
    add [ff_hseg], ax
.h:
    mov si, .list
.n:
    lodsw
    or ax, ax
    jz .done
    xchg di, ax
    lodsb
    cbw
    xchg cx, ax                 ; CX = how many, four bytes apart
.v:
    cmp [di], bx
    jne .no
    mov [di], dx
.no:
    add di, 4
    loop .v
    jmp short .n
.done:
    pop di
    pop si
    pop cx
    pop ax
    ret
.list:
    dw ff_eds
    db 1
    dw ff_vds
    db 1
    dw ff_kc
    db 1
    dw ff_krow + FFKR_SEG
    db 1
    dw ff_ev + 2
    db FFE_NVERB
    dw ff_vv + 2
    db FFV_NVERB
    dw ff_link + FFL_EDS
    db 1
    dw ff_link + FFL_VCS
    db 1
    dw ff_link + FFL_VDS
    db 1
%assign FFS_I 0                 ; (and the parts' standard's own: the engine's row and the
%rep FF_PSHELL                  ; modules')
    dw op_table + OP_T_ROWS + FFS_I * OP_ROW + OP_R_ZKB
    db 1
 %assign FFS_I FFS_I + 1
%endrep
    dw 0

; ff_dropshell - the shell's part given back. CF = 1: it was not here. Keeps AX
ff_dropshell:
    cmp byte [ff_shin], 0
    stc
    je .r
    push ax
    mov byte [ff_shin], 0
    mov byte [ff_shon], 0
    mov al, FF_PSHELL
    call ff_drop
    push ds
    pop es
    pop ax
    clc
.r:
    ret

; -----------------------------------------------------------------------------
; THE CHUNKS, A GROUP AT A TIME (FLIPPER-SPEC 93.2). A read off a floppy costs a
; turn of the disk whatever it brings, and a turn more for every nine sectors:
; so chunks this card reads one after another, that lie in the file with nothing
; between them, up to one whose entry says FFDF_GROUP, are ONE read, to the end of the staging buffer, and each is
; unpacked from there - into its own claim, or, the ring cards' first map, the
; VGA's bands and what is TURNED (ffl_turn), down to the buffer's own front.
; tools/fftable.py packs the
; groups and holds each to the two rules that makes: the group fits the
; buffer, and what an unpacked chunk covers is no chunk still to come.
; ff_groups - from the directory's entry [ff_gi] on. On the desktop ([ff_inbr] 0)
; it stops before a group with a band for VRAM; the bracket goes on from there
; (ff_vgaart). CF = 1 and [ff_err]
; -----------------------------------------------------------------------------
FF_PIECE    equ 18432           ; two cylinders of a 360KB disk: the bar moves
ff_groups:
    mov si, [ff_gi]
    call ff_gnext
    jnc .group
    clc
    ret
.group:
    mov byte [ff_err], FFERR_TABLE
    mov ax, [ff_ent + FFD_OFF]
    mov dx, [ff_ent + FFD_OFF + 2]
    mov bx, ax
    and bx, 1023                ; BX = the group's bytes, from its first
    sub ax, bx                  ; cluster's beginning; DX:AX where it ends
    mov [ff_goff], ax
    mov [ff_goff + 2], dx
    add ax, bx
    mov word [ff_front], 0      ; (and [ff_gcnt])
.scan:
    cmp ax, [ff_ent + FFD_OFF]
    jne .scanned
    cmp dx, [ff_ent + FFD_OFF + 2]
    jne .scanned
    cmp byte [ff_inbr], 0
    jne .in
    cmp byte [ff_card], FFK_VGA
    jne .in
    cmp byte [ff_ent + FFD_ID], FFC_ART
    je .later
.in:
    inc byte [ff_gcnt]
    call .isfront
    add bx, [ff_ent + FFD_PLEN]
    jc .bad
    add ax, [ff_ent + FFD_PLEN]
    adc dx, 0
    push ax
    push bx
    push dx
    call ff_gnext
    pop dx
    pop bx
    pop ax
    jc .scanned
    test byte [ff_ent + FFD_FLAGS], FFDF_GROUP
    jz .scan
.scanned:
    add bx, 1023
    jc .bad
    and bx, 0FC00h
    mov ax, [ff_scrb]
    sub ax, bx
    jc .bad                     ; (the buffer cannot hold it)
    cmp byte [ff_front], 0      ; A PAGE'S END (64KB) IN THE BUFFER cuts a read in two,
    jne .placed                 ; and the second waits a turn of the disk. A group that
    mov dx, [ff_scr]            ; is unpacked elsewhere, every chunk of it, may lie
    mov cl, 4                   ; anywhere in the buffer: at its front, where that is
    shl dx, cl                  ; clear of it. (On kern_mega a selector says nothing of
    neg dx                      ; the page: then it lies in one place or the other)
    cmp dx, ax                  ; DX = from the buffer's front to the page's end
    jbe .placed
    cmp dx, bx
    jb .placed
    xor ax, ax
.placed:
    mov [ff_gbase], ax
    ; the read, in pieces that end where a cylinder does in a file laid from
    ; one's beginning, as make flipperdisk's 360KB disks have it
    mov di, ax                  ; DI = where in the buffer
    mov ax, [ff_goff]
    mov dx, [ff_goff + 2]
    mov cx, FF_PIECE
    cmp dx, cx                  ; (no file is so long: the division would fault)
    jb .div
    jmp .bad
.div:
    div cx
    sub cx, dx                  ; CX = to the next such place
    mov ax, [ff_goff]
    mov dx, [ff_goff + 2]
    mov si, bx                  ; SI = bytes to come
.piece:
    cmp cx, si
    jbe .p1
    mov cx, si
.p1:
    push ax
    push dx
    push si
    push di
    push cx
    mov si, cx
    mov cx, dx
    mov bx, di
    mov dx, [ff_scr]
    call ff_readat              ; -> AX = the bytes
    pop cx
    pop di
    pop si
    jc .p9
    cmp ax, cx
.p9:
    pop dx
    pop ax
    jc .bad
    add ax, cx
    adc dx, 0
    add di, cx
    sub si, cx
    mov cx, FF_PIECE
    jnz .piece
    ; ...and each chunk of it to its place
    mov si, [ff_gi]
.chunk:
    sub byte [ff_gcnt], 1
    jc .all
    call ff_gnext
    mov ax, [ff_ent + FFD_OFF]
    sub ax, [ff_goff]
    mov [ff_gi], si             ; (where the next look begins)
    push si
    add ax, [ff_gbase]
    call ff_put
    pop si
    jnc .chunk
.bad:
    stc
    ret
.all:
    jmp ff_groups
.later:
    clc
    ret
.isfront:                       ; ff_ent's chunk is unpacked at the buffer's front: what
    push ax                     ; is turned, the VGA's bands, a ring card's first map
    test byte [ff_ent + FFD_FLAGS], FFDF_LIST
    jnz .fr
    mov al, FFC_ART
    cmp byte [ff_card], FFK_VGA
    je .fc
    mov al, FFC_COLL
    cmp byte [ff_ent + FFD_SEQ], 0
    jne .fn
.fc:
    cmp al, [ff_ent + FFD_ID]
    jne .fn
.fr:
    mov byte [ff_front], 1
.fn:
    pop ax
    ret

; ff_gnext - SI = how far into the directory: the next entry from there that is
; a launch's to read, copied to ff_ent, SI on past it. CF = 1: none
ff_gnext:
    mov es, [ff_eds]
    mov di, [ff_ehead]
    mov ax, FFD_SIZE
    mul word [es:di + FFT_NCHUNK]
    mov cx, ax
    lea bx, [di + FFT_DIR]
.l:
    cmp si, cx
    jae .none
    mov ax, [es:bx + si + FFD_ID]
    test byte [es:bx + si + FFD_FLAGS], FFDF_INLINE
    jnz .n
    cmp al, FFC_CODE
    je .n
    cmp al, FFC_HELP
    je .n
    cmp al, FFC_SHOT
    je .n
    cmp ah, [ff_card]
    je .got
    cmp ah, FFK_ALL
    je .got
.n:
    add si, FFD_SIZE
    jmp short .l
.none:
    push ds
    pop es
    stc
    ret
.got:
    push si
    add si, bx
    mov di, ff_ent
    mov cx, FFD_SIZE / 2
    push ds
    push es
    pop ds
    pop es                      ; (ES = ours from here)
    rep movsw
    push es
    pop ds
    pop si
    add si, FFD_SIZE
    clc
    ret

; ff_put - ff_ent's chunk, packed at AX in the staging buffer, unpacked to where
; it lives, and what follows from its being there. CF = 1 and [ff_err]
ff_put:
    push ax
    mov al, [ff_ent + FFD_ID]
    mov ah, [ff_ent + FFD_SEQ]
    mov si, ff_dest
.f:
    cmp byte [si], 0
    je .none
    cmp [si], ax
    jne .fn
    mov bl, [ff_card]
    cmp [si + 2], bl
    je .f1
    cmp byte [si + 2], FFK_ALL
    je .f1
.fn:
    add si, 5
    jmp short .f
.none:
    pop ax
    stc
    ret
.f1:
    mov bx, [si + 3]
    mov dx, [bx]                ; DX = its segment
    pop si                      ; SI = where it is packed
    or dx, dx
    jz .bad
    mov ax, [ff_ent + FFD_ULEN]
    mov cx, [ff_scrb]
    cmp bx, ff_scr              ; (what goes into a buffer that is not of its
    je .fit                     ; own size)
    mov cx, [ff_hlen]
    cmp bx, ff_hp2
    jne .fits
.fit:
    cmp cx, ax
    jb .bad
.fits:
    push dx
    mov cl, [ff_ent + FFD_FLAGS]
    and cx, FFDF_LIST
    jz .here
    add ax, cx                  ; A TURNED CHUNK goes to the buffer's front first,
    mov dx, [ff_scr]            ; with its list
    cmp [ff_scrb], ax
    jb .badp
.here:
    push dx                     ; what was read is what the table's tool wrote, once
    push ax                     ; a press may have changed the disk (ff_sum)
    mov dx, [ff_scr]
    mov bx, si
    mov cx, [ff_ent + FFD_PLEN]
    mov ax, [ff_ent + FFD_SUM]
    call ff_sum
    pop ax
    pop dx
    jc .badp
    mov es, dx
    mov cx, [ff_ent + FFD_PLEN]
    xor di, di
    test byte [ff_ent + FFD_FLAGS], FFDF_PACKED
    jz .raw
    mov dx, ax
    mov bp, [ff_scr]
    call ff_unz
    jmp short .un
.raw:
    push ds
    mov ds, [ff_scr]            ; stored as it is: moved down
    cld
    rep movsb
    pop ds
    clc
.un:
    pop dx                      ; DX = where it lives
    jc .r
    mov al, [ff_ent + FFD_FLAGS]
    and ax, FFDF_LIST
    jz .lies
    push dx
    push ds
    mov es, dx
    mov cx, [ff_ent + FFD_ULEN]
    mov ds, [ff_scr]
    call ffl_turn
    pop ds
    pop dx
    jc .bad
.lies:
    push ds
    pop es
    mov al, [ff_ent + FFD_ID]
    cmp byte [ff_card], FFK_VGA
    jne .ring
    cmp al, FFC_ART
    jne .ok
    jmp ff_band
.ring:
    cmp al, FFC_BALL
    jne .ok
    jmp ff_ball
.ok:
    clc
.r:
    ret
.badp:
    pop dx
.bad:
    stc
    ret
; (id, which, card, the word its segment is in: the first that fits is it)
%macro FF_DEST 4
    db %1, %2, %3
    dw %4
%endmacro
ff_dest:
    FF_DEST FFC_SCENES, 1, FFK_ALL, ff_link + FFL_CLIPS
    FF_DEST FFC_COLL, 0, FFK_ALL, ff_link + FFL_MAP0
    FF_DEST FFC_COLL, 1, FFK_ALL, ff_link + FFL_MAP1
    FF_DEST FFC_BALL, 0, FFK_VGA, ff_link + FFL_BALL0
    FF_DEST FFC_BALL, 1, FFK_VGA, ff_link + FFL_BALL1
    FF_DEST FFC_BALL, 0, FFK_CGA, ff_link + FFL_IMG0 ; the raw frames: where the
    FF_DEST FFC_BALL, 0, FFK_HERC, ff_hp2    ; picture, its second band, will be
    FF_DEST FFC_ART, 0, FFK_VGA, ff_scr
    FF_DEST FFC_ART, 0, FFK_ALL, ff_link + FFL_IMG0
    FF_DEST FFC_ART, 1, FFK_HERC, ff_hp2
    FF_DEST FFC_ART, 1, FFK_CGA, ff_link + FFL_POSE
    FF_DEST FFC_ART, 2, FFK_HERC, ff_link + FFL_POSE
%assign FF_DI 1
%rep 7
    FF_DEST FFC_ART, FF_DI, FFK_VGA, ff_scr
%assign FF_DI FF_DI + 1
%endrep
    db 0

; ff_band - a band of the VGA's picture is at the staging buffer's front: dealt
; to the planes, and shown. CF = 0
ff_band:
    mov ax, [ff_ent + FFD_A]    ; the band's first line: 80 addresses a line
    mov cx, 80
    mul cx
    mov di, ax
    mov cx, [ff_ent + FFD_ULEN] ; four planes
    shr cx, 1
    shr cx, 1
    mov es, [ff_scr]
    mov ax, [ff_fsi + FSI_SEG]
..@ff_t_up0:
    call ffl_v_upload
..@ff_t_up1:
    inc byte [ff_nband]
    mov ax, [ff_ent + FFD_A]    ; THE PLAYER WATCHES IT COME (FLIPPER-SPEC 20):
    add ax, [ff_ent + FFD_B]    ; each band of the table shown as it lands,
    mov es, [ff_eds]            ; its last line at the glass's foot - the
    mov bx, [ff_ehead]          ; fourth, which ends at the table's height,
    cmp ax, [es:bx + FFT_H]     ; leaves the view the game starts on
    ja .no
    sub ax, 200
    jnc .peek
    xor ax, ax
.peek:
    FF_VCALL FFV_PEEK
.no:
    push ds
    pop es
    clc
    ret

; ff_ball - a ring card's raw ball frames are at DX: shifted four ways into a
; claim or two. THE POSE STORE RIDES THE BLUR FRAMES' CLAIM (FLIPPER-SPEC 31)
; where the table has it as a band of its own that holds no line (FFC_ART #2:
; the Hercules, whose launch holds all eight claims): that claim is made the
; store's size bigger, and [FFL_POSE] is a segment over its tail. CF = 1 and
; [ff_err]
ff_ball:
    mov [ff_raw], dx
    mov es, dx
    call ffl_v_bsize            ; AX, DX = the two segments' paragraphs
    jc .r
    mov [ff_bpar], dx
    push ax
    xor ax, ax
    or dx, dx
    jz .nor
    mov ax, FFC_ART | 0200h
    call ff_ulen
    add ax, 15
    mov cl, 4
    shr ax, cl
.nor:
    mov [ff_ppar], ax
    pop ax
    call ff_claimp
    jc .r
    mov [ff_link + FFL_BALL0], dx
    mov [ff_link + FFL_BALL1], dx
    xor cx, cx
    mov ax, [ff_bpar]
    or ax, ax
    jz .shift
    add ax, [ff_ppar]
    call ff_claimp
    jc .r
    mov [ff_link + FFL_BALL1], dx
    mov cx, dx
.shift:
    mov es, [ff_raw]
    mov dx, [ff_link + FFL_BALL0]
..@ff_t_shift0:
    call ffl_v_shift
..@ff_t_shift1:
    cmp word [ff_ppar], 0
    je .ok
    mov dx, [ff_link + FFL_BALL1]
    mov ax, [ff_bpar]
    xor cx, cx
    mov bl, SEG_SUB
    call OSAPI_SEG              ; DX = a segment over the claim's tail
    jc .r
    mov [ff_link + FFL_POSE], dx
.ok:
    clc
.r:
    push ds
    pop es
    ret

; ff_image - the ring cards: every chunk is in; the picture's segments and the
; line its bands part on, as the engine and the module read them
ff_image:
    mov dx, [ff_link + FFL_IMG0]
    mov [ff_link + FFL_IMG1], dx
    mov word [ff_link + FFL_SPLIT], 0FFFFh
    mov ax, FFC_ART | 0100h
    call ff_ulen
    or ax, ax
    jz .r
    mov ax, [ff_ent + FFD_A]
    mov [ff_link + FFL_SPLIT], ax
    mov dx, [ff_hp2]
    or dx, dx                   ; (the CGA's second band holds no line: it IS
    jnz .i1                     ; the pose store)
    mov dx, [ff_link + FFL_POSE]
.i1:
    mov [ff_link + FFL_IMG1], dx
.r:
    ret

; ff_unload - everything a launch took: its claims, the video module
ff_unload:
    call ff_unclaim
    jmp ff_dropvid

; ff_unclaim - the claims in the launch's list, given back
ff_unclaim:
    mov si, ff_claims
    mov cx, FF_NCLAIM
.c:
    lodsw
    or ax, ax
    jz .n
    mov dx, ax
    call OSAPI_MEM_FREE
    mov word [si - 2], 0
.n:
    loop .c
    ret

; ff_addclaim - DX = a claim of this launch, remembered for ff_unload.
; Preserves every register
ff_addclaim:
    push bx
    mov bx, ff_claims
.l:
    cmp word [bx], 0
    je .put
    inc bx
    inc bx
    cmp bx, ff_claims + 2 * FF_NCLAIM
    jb .l
    pop bx                      ; (the list is sized for the worst card)
    ret
.put:
    mov [bx], dx
    pop bx
    ret

; ff_dropclaim - DX = a claim of this launch, freed now. Clobbers AX, BX
ff_dropclaim:
    mov bx, ff_claims
.l:
    cmp [bx], dx
    je .free
    inc bx
    inc bx
    cmp bx, ff_claims + 2 * FF_NCLAIM
    jb .l
    ret
.free:
    mov word [bx], 0
    call OSAPI_MEM_FREE
    ret

; ff_find - AL = a chunk id, DL = which of several, for this launch's card:
; its directory entry copied to ff_ent. CF = 1: the table has none
ff_find:
    push es
    push si
    push di
    mov ah, [ff_card]
    mov es, [ff_eds]
    mov si, [ff_ehead]
    call ffl_v_find
    jc .r
    push ds
    push es
    pop ds
    pop es
    mov si, di
    mov di, ff_ent
    mov cx, FFD_SIZE / 2
    rep movsw
    push es
    pop ds
    clc
.r:
    pop di
    pop si
    pop es
    ret

; -----------------------------------------------------------------------------
; ff_getchunk - AL = a chunk id, DL = which: a claim of its unpacked size
; and a cluster of slack, the chunk read and unpacked into it.
; -> CF = 0, DX = the segment (the chunk from offset 0), ff_ent its entry.
; CF = 1 and [ff_err]
; -----------------------------------------------------------------------------
ff_gcret:
    ret
ff_getchunk:
    mov byte [ff_err], FFERR_TABLE
    call ff_find
    jc ff_gcret
    mov byte [ff_err], FFERR_MEM
    mov ax, [ff_ent + FFD_ULEN]
    add ax, 1024 + 15
    jc ff_gcret
    mov cl, 4
    shr ax, cl
    call ff_claimp              ; (keeps AX)
    jc ff_gcret
    mov cl, 4
    shl ax, cl                  ; AX = the claim's bytes
    ; falls into ff_rdchunk

; -----------------------------------------------------------------------------
; ff_rdchunk - the chunk whose entry is ff_ent, into the buffer at DX:0 of AX
; bytes (its unpacked size and 1,024 at least): read to the buffer's top and
; unpacked DOWN to offset 0 (FLIPPER-SPEC 6.3; a stream needs no margin, 117.1). A read is whole clusters and the chunk may begin inside one:
; what lies before it is read and stepped over. -> CF = 0, DX kept. No toast: it runs
; inside the bracket too. Clobbers AX, BX, CX, SI, DI
; -----------------------------------------------------------------------------
ff_rdchunk:
    push es
    mov bx, [ff_ent + FFD_OFF]
    and bx, 1023
    mov cx, [ff_ent + FFD_PLEN]
    add cx, bx
    jc .bad
    add cx, 1023
    jc .bad
    and cx, 0FC00h
    sub ax, cx
    jc .bad                     ; (the buffer cannot hold the read)
    add bx, ax                  ; BX = where the chunk's first byte comes
    push bx
    push dx
    call ff_had                 ; (the table's code: with the head, already)
    jnc .in
    call ff_read
    jc .in
    mov cx, [ff_ent + FFD_OFF]
    and cx, 1023
    sub ax, cx                  ; (the chunk's own)
.in:
    pop dx
    pop bx
    jc .bad
    cmp ax, [ff_ent + FFD_PLEN]
    jb .bad
    mov cx, [ff_ent + FFD_PLEN]
    mov ax, [ff_ent + FFD_SUM]
    mov di, ff_sum              ; (after "Reload tables": what was read is what the
    cmp byte [ff_ent + FFD_ID], FFC_CODE ; table's tool wrote. A table's CODE always: it
    jne .sum                    ; is linked, and run)
    mov di, ff_sum1
.sum:
    call di
    jc .bad
    push dx
    mov cx, [ff_ent + FFD_PLEN]
    mov si, bx
    mov es, dx
    xor di, di
    test byte [ff_ent + FFD_FLAGS], FFDF_PACKED
    jz .raw
    mov bp, dx
    mov dx, [ff_ent + FFD_ULEN]
    call ff_unz
    pop dx
    jc .bad
    jmp short .ok
.raw:
    push ds
    mov ds, dx                  ; stored as it is: moved down
    cld
    rep movsb
    pop ds
    pop dx
.ok:
    clc
    pop es
.r:
    ret
.bad:
    stc
    pop es
    ret

; ff_unz - fpk_unpack, and IN A LAUNCH the clock on the disk's motor stands while it unpacks (FLIPPER-SPEC
; 117.8): a group of chunks takes longer than the two seconds the BIOS lets the motor turn, and the next
; read would wait for its start, a second on an XT of 1986. The BIOS's count (0040:0040) is put as
; high as it goes and then back to what it was, so the disk is no longer taken for the same one
; than the time that is not unpacking (SPEC.md 18.9.1). A launch asks for no disk. Not for a
; disk that cannot be changed, nor where no motor turns, nor in protected mode. Keeps BP
ff_unz:
    push bp
    push es
    xor ax, ax                  ; AX = the count as it was: 0, it is left alone
    cmp [ff_lnch], al
    je .go
    cmp [ff_fixed], al
    jne .go
    mov ax, cs                  ; (real mode: our code and our data are one segment)
    mov bx, ds
    cmp ax, bx
    mov ax, 0
    jne .go
    mov bx, 40h
    mov es, bx
    pushf
    cli
    test byte [es:bx - 1], 0Fh  ; 0040:003F: a motor turns,
    jz .off
    mov al, [es:bx]             ; and how long it may yet
    or al, al
    jz .off
    mov byte [es:bx], 0FFh
.off:
    popf
.go:
    pop es
    push ax
..@ff_t_decomp0:
    call fpk_unpack
..@ff_t_decomp1:
    pop ax                      ; (CF is the unpacker's)
    pushf
    or al, al
    jz .r
    push es
    mov bx, 40h
    mov es, bx
    mov [es:bx], al
    pop es
.r:
    popf
    pop bp
    ret

; ff_opunz - op_fetch's: DX bytes at ES:DI of the CX at DS:SI, our DS above the return
; address. Changes DS, which op_fetch has kept
ff_opunz:
    push bp
    mov bp, sp
    mov ax, ds
    mov ds, [bp + 4]
    mov bp, ax
    call ff_unz
    pop bp
    ret

; ff_had - ff_ent is the table's code and came with the head's read ([ff_hgot]
; bytes, still where they were read): moved to DX:BX. -> CF = 0, AX = its bytes;
; CF = 1: it is to be read. Clobbers CX, SI, DI
ff_had:
    cmp byte [ff_ent + FFD_ID], FFC_CODE
    jne .no
    cmp word [ff_ent + FFD_OFF + 2], 0
    jne .no
    mov si, [ff_ent + FFD_OFF]
    mov cx, [ff_ent + FFD_PLEN]
    mov ax, si
    add ax, cx
    jc .no
    cmp ax, [ff_hgot]
    ja .no
    mov ax, cx
    push es
    push ds
    mov es, dx
    mov di, bx
    add si, [ff_etab]
    mov ds, [ff_eds]
    cld
    rep movsb
    pop ds
    pop es
    clc
    ret
.no:
    stc
    ret

; -----------------------------------------------------------------------------
; ff_read - ff_ent's bytes off the table file to DX:BX, and before them what its first
; cluster has before it; ff_readat - SI bytes of it from CX:AX. In whole clusters (OSAPI_FILE_READ_SEQ, SPEC.md 18.4.8). The
; groups of a card lie in the order a launch reads them, so the cursor runs on
; from one to the next. A read that does not follow the last MOVES the cursor
; (SPEC.md 18.4.8.2: a cluster back, where two groups share one, or any way on),
; where a new one would look the file up in its directory again, 0.3 s of a floppy;
; [ff_next] = -1 is a new file. -> CF = 0, AX = the bytes delivered. Clobbers BX, CX, DX, SI, DI
; -----------------------------------------------------------------------------
ff_read:
    mov ax, [ff_ent + FFD_OFF]
    mov si, ax
    and si, 1023
    sub ax, si
    sub bx, si
    mov cx, [ff_ent + FFD_OFF + 2]
    add si, [ff_ent + FFD_PLEN]
FFR_IDX     equ 4               ; (the cursor's word that says it can be moved)
ff_readat:
    push es
    push ds
    pop es
    cmp ax, [ff_next]
    jne .seek
    cmp cx, [ff_next + 2]
    je .go
.seek:
    cmp word [ff_next + 2], 0FFFFh
    je .new
    cmp word [ff_cur + FFR_IDX], 0 ; (0: a kernel that only knows the next)
    jne .move
.new:
    push ax
    push cx
    mov di, ff_cur
    mov cx, FSEQ_SIZE / 2
    xor ax, ax
    cld
    rep stosw
    pop cx
    pop ax
.move:
    mov [ff_cur + FSEQ_OFF], ax
    mov [ff_cur + FSEQ_OFF + 2], cx
.go:
    add si, 1023
    and si, 0FC00h
    mov [ff_rdn], si
    add ax, si                  ; where the next read begins, if it follows
    adc cx, 0
    mov [ff_next], ax
    mov [ff_next + 2], cx
    mov cx, si
    mov si, ff_fname
    mov di, ff_cur
..@ff_t_read0:
    call OSAPI_FILE_READ_SEQ    ; DX:BX the buffer, ES:DI the cursor
..@ff_t_read1:
    pop es
    jc .r
    call ff_prog                ; (the bar: preserves everything)
    or dx, dx
    jz .r                       ; (CF = 0)
    mov ax, 0FFFFh
    clc
.r:
    ret

; -----------------------------------------------------------------------------
; THE LOAD'S BAR (FLIPPER-SPEC 20). A launch reads 70KB to 170KB off a floppy
; and unpacks it: 13 to 20 seconds in which the desktop used to show nothing.
; In the window: "Loading the table..." where an answer is said, and under it
; a bar that grows as the reads come back - by the bytes read of those this
; card reads on the desktop, summed off the directory (ff_ptotal). Each read draws only the part of the bar it adds. (The pointer's
; clock, OSAPI_CUR_BUSY, is for a hold of the graphics lock; a launch holds
; none.) On the VGA the picture's bands arrive inside the bracket, where the
; table itself is the bar (FFV_PEEK).
; -----------------------------------------------------------------------------
FF_BARH     equ 6               ; SHELL: the bar is on the window's status line
                                ; ([ff_barx], [ff_bary], [ff_barw]: ff_shload)
ff_pstart:
    xor ax, ax
    mov [ff_ptot], ax
    mov [ff_pdone], ax
    mov [ff_px], ax
    mov byte [ff_pon], 1
    mov bx, [ff_win]
    call OSAPI_WM_CLIP_SET
    jc .r
    mov bx, [ff_win]
    call OSAPI_WM_CONTENT
    mov [ff_wx], ax
    mov [ff_wy], dx
    call ff_shload              ; SHELL: the message and the bar's ground
.r:
    ret

; ff_ptotal - [ff_ptot] = what this card's launch reads on the desktop after the
; head, in 256 bytes; [ff_pdone] = 0. The VGA's picture comes in the bracket,
; and its ball with it. Clobbers AX, BX, CX, DX, SI, DI
ff_ptotal:
    xor si, si
    mov [ff_ptot], si
    mov [ff_pdone], si
.e:
    call ff_gnext
    jc .r
    cmp byte [ff_card], FFK_VGA
    jne .cnt
    cmp byte [ff_ent + FFD_ID], FFC_ART
    je .e
    cmp byte [ff_ent + FFD_ID], FFC_BALL
    je .e
.cnt:
    mov al, [ff_ent + FFD_PLEN + 1]
    xor ah, ah
    add [ff_ptot], ax
    jmp short .e
.r:
    ret

; ff_prog - a read has come back ([ff_rdn] bytes): the bar grows. Preserves
; everything, flags too
ff_prog:
    pushf
    cmp byte [ff_pon], 0
    je .x
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov al, [ff_rdn + 1]
    xor ah, ah
    add ax, [ff_pdone]
    mov [ff_pdone], ax
    mov cx, [ff_ptot]
    jcxz .out
    cmp ax, cx
    jbe .in
    mov ax, cx
.in:
    mov dx, [ff_barw]           ; SHELL
    mul dx
    div cx                      ; AX = the bar's pixels by now
    cmp ax, [ff_px]
    jbe .out
    push ax
    mov bx, [ff_win]
    call OSAPI_WM_CLIP_SET
    jc .hid
    mov al, CBLACK
    call OSAPI_SET_COLOR
    pop cx                      ; CX = the new end
    push cx
    mov ax, [ff_px]
    add ax, [ff_wx]
    add ax, [ff_barx]           ; SHELL (these four)
    add cx, [ff_wx]
    add cx, [ff_barx]
    dec cx
    mov bx, [ff_wy]
    add bx, [ff_bary]
    mov dx, bx
    add dx, FF_BARH - 1
    call OSAPI_GFX_FILL
.hid:
    pop word [ff_px]
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.x:
    popf
    ret

; =============================================================================
; ff_main - the bracket (SPEC.md 53): DS = CS = ours, SI = the window,
; ES = KERNEL_SEG. The mode, the modules' start, the VGA's upload, then the
; loop: one FFE_FRAME a displayed frame until it says leave
; =============================================================================
ff_main:
    push es
    cld
    mov cx, FF_RELWAIT          ; Enter comes up before the mode set can lose
.rel:                           ; its break (bounded: the map is advice)
    mov al, KSC_ENTER
    call OSAPI_KEY_DOWN
    jnc .mode
    mov al, FSXW_TICK
    call OSAPI_FSX_WAIT
    loop .rel
.mode:
    push ds
    pop es
    mov byte [ff_err], FFERR_MODE
    mov al, [ff_mode]
    mov di, ff_fsi
    call OSAPI_FSX_MODE
    jnc .m1
    jmp .out
.m1:
    mov ax, [ff_fsi + FSI_SEG]
    mov [ff_link + FFL_VSEG], ax
    mov ax, [ff_set]            ; (AH: the options, FFYO_*)
    mov dl, [ff_ega]
    mov [ff_link + FFL_EGA], dl
    or dl, dl
    jz .nega
    and al, ~FFS_FINE & 0FFh    ; (its R5 is not a 6845's)
.nega:
    mov [ff_link + FFL_SET], ax
    mov byte [ff_err], FFERR_ABI
    mov di, ff_link
    FF_VCALL FFV_INIT
    jnc .m2
    jmp .out
.m2:
    cmp byte [ff_card], FFK_VGA
    jne .start
    mov byte [ff_err], FFERR_TABLE
    call ff_vgaart              ; the table, into VRAM, a band at a time
    pushf
    mov dx, [ff_scr]            ; (the staging buffer's work is done: its 64KB
    call ff_dropclaim           ; go back for the game's length - a mem slot is
    popf                        ; legal in a bracket, SPEC.md 53.7, and a free
    jnc .start                  ; moves nothing)
    jmp .done
.start:
    mov byte [ff_err], FFERR_NONE
    mov byte [ff_tabin], 0      ; (a game writes among the table's code)
    mov ah, 0                   ; SHELL: the best scores it is to beat
    call ff_shthree
    push ds
    pop es
    mov di, ff_link
    FF_ECALL FFE_INIT           ; AX = the first top line, CL = the song
    mov [ff_muscur], cl         ; the sound opens with (FLIPPER-SPEC 68)
    FF_VCALL FFV_SHOW
    call ff_shdline             ; SHELL: the display's lines, as the options say
    mov byte [ff_paused], 0
    call ff_sndopen
    call ff_hook9
..@ff_t_loaded:
.frame:
..@ff_t_frame:
    push ds                     ; the frame's keys, straight into the engine
    mov di, [ff_ekmap]
    mov ds, [ff_eds]
    call OSAPI_KEY_MAP
    pop ds
    xor ax, ax                  ; ...with a Shift that was seen down since the
    xchg ax, [ff_klat]          ; last frame's (ff_ksamp): a tap shorter than
    mov bx, [ff_khand]          ; a frame is one frame of the key, as a typed
    not bx                      ; key's is (FLIPPER-SPEC 22, 27). ONLY a Shift
    and ax, bx                  ; the engine was not handed last frame: one
    push ds                     ; held then and let go since has had its
    mov di, [ff_ekmap]          ; press, and a frame more of it would join it
    mov ds, [ff_eds]            ; to the next tap
    or [di + (FF_KS_LSHIFT >> 3)], al
    or [di + (FF_KS_RSHIFT >> 3)], ah
    mov al, [di + (FF_KS_LSHIFT >> 3)]
    mov ah, [di + (FF_KS_RSHIFT >> 3)]
    pop ds
    and ax, ((1 << (FF_KS_RSHIFT & 7)) << 8) | (1 << (FF_KS_LSHIFT & 7))
    mov [ff_khand], ax
.drain:
    mov ah, 1                   ; the BIOS's buffer emptied, so it never fills
    int 16h                     ; and beeps - and Esc or F TYPED leaves, for a
    jz .go                      ; tap too short to be down when the map is
    xor ah, ah                  ; read (bz_exitchk reads both ways too)
    int 16h
    ; A TAP SHORTER THAN A FRAME (FLIPPER-SPEC 22): the map is the keys held
    ; at one instant, so a key pressed and let go between two frames was
    ; never in it - a flipper that did not flip. A typed key is its press,
    ; whenever it came: its scancode is set in this frame's copy of the map,
    ; and the engine sees one frame of it. (A Shift types nothing: those two
    ; are only ever the map's.)
    push ax
    call ff_kbit
    pop dx                      ; (DL = the character, DH the scancode)
    call ff_fresh               ; (a press, whatever the map has: H's, and a
    jnc .old                    ; key's that help left masked)
    not al
    and [ff_hmask + bx], al
    not al
    cmp dh, FF_KS_H
    jne .old
    mov byte [ff_hprev], 0
.old:
    test [ff_hmask + bx], al    ; (pressed under help and not up since: its
    jnz .drain                  ; repeats are nobody's either - ff_help)
    cmp dl, 27
    je .done
    push ds
    mov di, [ff_ekmap]
    mov ds, [ff_eds]
    or [di + bx], al
    pop ds
    mov al, dl
    or al, 20h
    cmp al, 'f'
    jne .drain
    call ff_named               ; (a letter, when a name is asked for)
    jnc .drain
    jmp .done
.go:
    cmp word [ff_hent + FFD_ULEN], 0 ; H: THE HELP PAGES (FLIPPER-SPEC 66),
    je .nohelp                  ; where the table has them
    call ff_hkey
    jnc .nohelp
    call ff_named               ; (...and so is H)
    jnc .nohelp
    call ff_help
    jmp .frame
.nohelp:
    call ff_place               ; DL, DH, AX: what the music plays, and where it is
    FF_ECALL FFE_FRAME          ; AL = FFX_*, BL/BH an effect, DX:CX the period
..@ff_t_heard:
    mov [fs_fit], ah
    push ax
    cmp bl, 0FFh                ; THE SOUND, once a frame and AFTER its work
    je .nofx                    ; (FLIPPER-SPEC 14): the effect the frame's
    push dx                     ; events chose, what they do to the music,
    push cx                     ; then the sequencer's sub-ticks for the time
    mov ax, bx                  ; the frame took
    mov dl, ah                  ; (its strength rides over its priority)
    and dx, 00F8h
    shr dl, 1
    and ah, 7
..@ff_t_sfx:
    call fs_sfx
    pop cx
    pop dx
.nofx:
    cmp si, 0FFFFh
    je .nomus
    call ff_music
.nomus:
    mov ax, di                  ; (an effect that waits; a song that stands)
    cmp al, 0FFh
    je .nolate
    call fs_after
.nolate:
    or ah, ah
    jz .nohang
    push dx
    mov dl, ah
    xor dh, dh
    call fs_hang
    pop dx
.nohang:
    mov ax, cx
..@ff_t_snd0:
    call fs_frame
..@ff_t_snd1:
    pop ax
    or al, al
    jnz .code
    jmp .frame
.code:
    cmp al, FFX_SND
    jne .c2
    call fs_close               ; N: the AdLib (where there is one), the
    mov al, [fs_mode]           ; speaker, off
    inc al
    cmp al, FS_M_FX
    jne .s1
    mov al, FS_M_OFF
.s1:
    cmp al, FS_M_OFF
    jbe .s2
    mov al, FS_M_AUTO
.s2:
    mov [fs_mode], al
    call ff_sndopen
    cmp byte [ff_paused], 0     ; (under a pause the new device is silent too: it was
    je .s3                      ; opened afresh, and knows of none)
    call fs_pause
.s3:
    jmp .frame
.c2:
    cmp al, FFX_PAUSE           ; P: silent at once, everything where it is
    jne .c3                     ; (FLIPPER-SPEC 21; ffsnd.inc fs_pause)
    mov byte [ff_paused], 1
..@ff_t_pause0:
    call fs_pause
..@ff_t_pause1:
    jmp .frame
.c3:
    cmp al, FFX_RESUME
    jne .c4
    mov byte [ff_paused], 0
    call fs_resume
    jmp .frame
.c4:
    cmp al, FFX_NEW             ; a new game: the table's song from its top
    jne .c5
    call ff_sndsong
    jmp .frame
.c5:
    cmp al, FFX_MUS
    jne .done
    xor byte [ff_nomus], 1      ; U: the music, back with the song wanted
    call ff_sndwant
    jmp .frame
.done:
    call ff_unhook9
    call fs_close
    FF_VCALL FFV_DONE
.out:
    call ff_shback              ; SHELL: the face as it will be, before the
    pop es                      ; kernel puts the desktop back and paints it
    ret

; ff_kbit - AH = a scancode: AL = its bit in the key map's byte BX. Clobbers
; CL
ff_kbit:
    mov bl, ah
    and bx, 7Fh
    mov cl, bl
    and cl, 7
    mov al, 1
    shl al, cl
    mov cl, 3
    shr bx, cl
    ret

; ff_named - CF = 0: the display asks for a name, or is about to, and a key is a letter
; (FLIPPER-SPEC 95.3). Keeps every register
ff_named:
    push es
    push bx
    mov es, [ff_eds]
    mov bx, [es:FFE_HSP]
    cmp byte [es:bx + FFE_HSLEN], 2
    pop bx
    pop es
    ret

; ff_fresh - a key has been typed: CF = 1 when it is a PRESS WHATEVER THE KEY
; MAP SAYS. The map is advice (SPEC.md 9.7): a key whose break was lost reads
; as down, so its next press is no edge in it. But a key that is held types
; again within half a second and then ten times a second, so a code after
; FF_SILENT ticks with none typed is a finger's. (A Shift types nothing: one
; whose break was lost comes right when it is next pressed and let go.)
; [ff_htick] = the last typed code's tick. Keeps every register
FF_SILENT   equ 14              ; 0.77 s; the XT's first repeat is at 0.5
ff_fresh:
    push ax
    push cx
    push dx
    call OSAPI_GET_TICKS
    mov cx, ax
    xchg ax, [ff_htick]
    sub cx, ax
    cmp cx, FF_SILENT
    cmc                         ; CF = 1: that long, or longer
    pop dx
    pop cx
    pop ax
    ret

; =============================================================================
; THE HELP PAGES (FLIPPER-SPEC 66): H, from a game in any state or attract. A
; loop of the spine's own between two frames - the engine is not called while
; it runs, so nothing of the game moves - and the video module draws
; (FFV_HELP, ffhelp.inc). The chunk is read into the module's room, which it
; can make again; the VGA alone takes a claim, for as long as help is open.
; =============================================================================
; ff_hfind - at a launch, the head in: [ff_hent] = the table's help pages'
; directory entry (FFD_ULEN 0: none), and a segment over the module's room.
; Clobbers AX, BX, CX, DX, SI, DI
ff_hfind:
    push es
    xor ax, ax
    mov [ff_hent + FFD_ULEN], ax
    mov [ff_hpage], al
    mov [ff_hprev], al
    push ds
    pop es
    mov di, ff_hmask
    mov cx, 8
    rep stosw
    mov al, FFC_HELP
    xor dl, dl
    call ff_find
    jc .r
    mov es, [ff_vds]
    mov ax, [es:FFM_HROOM]
    mov cx, [es:FFM_HROOM + 2]
    mov [ff_hroom], cx
    sub cx, FFH_TAIL
    cmp [ff_ent + FFD_ULEN], cx
    ja .r                       ; (more than the room takes: no help)
    mov cl, 4
    shr ax, cl
    mov cx, [ff_hroom]
    shr cx, 1
    shr cx, 1
    shr cx, 1
    shr cx, 1
    mov dx, [ff_vds]
    mov bl, SEG_SUB
    call OSAPI_SEG
    jc .r
    mov [ff_hseg], dx
    mov si, ff_ent
    mov di, ff_hent
    push ds
    pop es
    mov cx, FFD_SIZE / 2
    rep movsw
.r:
    pop es
    ret

; ff_hkey - the frame's map, before the engine has it: a key that went down
; under help is taken out until it has come up ([ff_hmask]). -> CF = 1: H went
; down. Clobbers AX, BX, DX, DI
ff_hkey:
    push es
    mov es, [ff_eds]
    mov di, [ff_ekmap]
    cmp byte [ff_hmon], 0
    je .h
    xor bx, bx
    xor dx, dx
.m:
    mov al, [es:di + bx]
    and al, [ff_hmask + bx]
    mov [ff_hmask + bx], al
    or dl, al
    not al
    and [es:di + bx], al
    inc bx
    cmp bl, 16
    jb .m
    mov [ff_hmon], dl
.h:
    mov al, [es:di + (FF_KS_H >> 3)]
    pop es
    and al, 1 << (FF_KS_H & 7)
    mov ah, al
    xchg al, [ff_hprev]
    not al
    and al, ah
    jz .r                       ; (CF = 0)
    stc
.r:
    ret

; ff_help - help is open until H or Esc. Clobbers everything but DS, ES
ff_help:
    push es
    push ds
    pop es
    mov di, ff_kmap             ; the keys down now: a page is not turned by
    call OSAPI_KEY_MAP          ; one of them, and one held right through is
    mov si, ff_kmap             ; the game's still
    mov di, ff_hopen
    mov cx, 8
    rep movsw
    call ff_hread
    mov al, [fs_paus]           ; (P had it paused: it stays so)
    push ax
    call fs_pause
    mov word [ff_hclm], 0
    cmp byte [ff_card], FFK_VGA
    jne .rd
    mov ax, (FFH_VGAB + 15) / 16
.ask:
    push ax
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P
    pop ax
    jnc .got
    call ff_dropshell           ; (SHELL: its part, if it stayed, is worth less)
    jnc .ask
    mov al, FFEN_MEM
    jmp .no
.got:
    mov [ff_hclm], dx
.rd:
    call OSAPI_FILE_HERE        ; IS IT STILL OUR DISK? Standing where we stand
    call OSAPI_FILE_GOTO_QM     ; asks, when the drive's motor has stopped: a
    jc .bad                     ; read by itself would take the clusters it
    push ds                     ; knows off whatever disk is there, and keep
    pop es                      ; them (SPEC.md 18.9.1.1)
    mov si, ff_hent
    mov di, ff_ent
    mov cx, FFD_SIZE / 2
    rep movsw
    mov dx, [ff_hseg]
    mov ax, [ff_hroom]
    mov word [ff_next + 2], 0FFFFh ; (by its name)
    call ff_rdchunk
    jc .bad
    test byte [ff_set + 1], FFYO_KEYS2
    jz .set1
    call ff_hset2
.set1:
    call OSAPI_FONT_GLYPHS      ; DX:SI = 32 to 126, eight bytes each
    mov es, [ff_hseg]
    mov di, [ff_hroom]
    sub di, FFH_GLYB
    mov cx, FFH_GLYB / 2
    push ds
    mov ds, dx
    rep movsw
    pop ds
    mov ah, FFHV_OPEN
    mov dx, [ff_hclm]
    FF_VCALL FFV_HELP
    jc .bad
    mov [ff_hn], al
.page:
    mov al, [ff_hpage]
    cmp al, [ff_hn]
    jb .p1
    xor al, al
    mov [ff_hpage], al
.p1:
    mov ah, FFHV_PAGE
    FF_VCALL FFV_HELP
    call ff_fresh               ; (what a held key typed while the disk was
                                ; read or the page drawn is not after a silence)
.wait:
..@ff_t_hwait:
    mov ah, FFHV_TICK
    FF_VCALL FFV_HELP
    call ff_hread               ; AX = the keys that went down
    test ax, FF_HK_SHUT
    jnz .shut
    test ax, FF_HK_NEXT
    jnz .next
    test ax, FF_HK_PREV
    jz .wait
    dec byte [ff_hpage]
    jns .page
    mov al, [ff_hn]
    dec ax
    mov [ff_hpage], al
    jmp short .page
.next:
    inc byte [ff_hpage]
    jmp short .page
.shut:
    mov ah, FFHV_SHUT
    FF_VCALL FFV_HELP
    xor bx, bx                  ; the keys down now that were not as help
    xor dx, dx                  ; opened are nobody's until they are up
.m:
    mov al, [ff_hopen + bx]
    not al
    or al, [ff_hmask + bx]      ; (nor one the last help left that is still down)
    and al, [ff_kmap + bx]
    mov [ff_hmask + bx], al
    or dl, al
    inc bx
    cmp bl, 16
    jb .m
    mov [ff_hmon], dl
    call .free
    jmp short .out
.bad:                           ; the room has been read into: its map again
    mov ah, FFHV_MEND
    FF_VCALL FFV_HELP
    call .free
    mov al, FFEN_DISK
.no:                            ; the display says why, about three seconds
    mov ah, 100
    mov es, [ff_eds]
    mov bx, [es:FFE_NOTEP]
    mov [es:bx], ax
.out:
    call ff_fresh               ; (nor what it typed while help was shut)
    mov word [ff_klat], 0
    pop ax
    or al, al
    jnz .r
    call fs_resume
.r:
    pop es
    ret
.free:
    mov dx, [ff_hclm]
    or dx, dx
    jz .f
    call OSAPI_MEM_FREE
.f:
    ret

; ff_hset2 - the help pages just read name the flippers' keys: they are the other set
; (FLIPPER-SPEC 95.5; every table's page has these words). ES:0 = the chunk is read
; there. Clobbers all but DS, ES
ff_hset2:
    push es
    mov es, [ff_hseg]
    mov bx, ff_hwords
    xor ch, ch
.w:
    mov cl, [bx]                ; so many letters, and as many in their place
    inc bx
    jcxz .r
    xor di, di
.f:
    push cx
    push di
    mov si, bx
    repe cmpsb
    pop di
    pop cx
    je .got
    inc di
    cmp di, [ff_hent + FFD_ULEN]
    jb .f
    jmp short .n
.got:
    push cx
    mov si, bx
    add si, cx
    rep movsb
    pop cx
.n:
    add bx, cx
    add bx, cx
    jmp short .w
.r:
    pop es
    ret
ff_hwords:
    db 10, 'Shift or Z', 'Shift or ', FFHG_LEFT
    db 13, 'Shift, / or M', 'Shift or ', FFHG_RIGHT, '   '
    db 5, FFHG_LEFT, ' ', FFHG_RIGHT, ' ', FFHG_UP, 'Z / ', FFHG_UP
    db 0

; ff_hread - the map and the typed keys: AX = help's own keys that have gone
; down since the last look, a bit each in ff_hkeys's order. [ff_kmap] is left
; as the map with the typed keys in it. Clobbers BX, CX, DX, SI, DI; ES = DS
FF_HK_PREV  equ 0007h           ; ff_hkeys's bits
FF_HK_NEXT  equ 0078h
FF_HK_SHUT  equ 0180h
FF_HK_N     equ 9
ff_hread:
    push ds
    pop es
    mov di, ff_kmap
    call OSAPI_KEY_MAP
    mov byte [ff_hfr], 0
.d:
    mov ah, 1
    int 16h
    jz .k
    xor ah, ah
    int 16h
    call ff_kbit
    or [ff_kmap + bx], al
    call ff_fresh
    jnc .d
    mov [ff_hfr], ah
    jmp short .d
.k:
    mov si, ff_hkeys + FF_HK_N - 1
    xor dx, dx
    xor di, di                  ; DI = the one that is a press by ff_fresh
    std
.l:
    lodsb
    mov ah, al
    shl di, 1
    cmp al, [ff_hfr]
    jne .o
    inc di
.o:
    call ff_kbit
    and al, [ff_kmap + bx]
    neg al                      ; CF = it is down
    rcl dx, 1
    cmp si, ff_hkeys
    jae .l
    cld
    not di
    and [ff_hk], di
    mov ax, dx
    xchg ax, [ff_hk]
    not ax
    and ax, dx
    ret
ff_hkeys:   db 4Bh, FF_KS_LSHIFT, 2Ch       ; left, Left Shift, Z: back
            db 4Dh, FF_KS_RSHIFT, 35h, 32h  ; right, Right Shift, slash, M: on
            db FF_KS_H, 01h                 ; H, Esc: shut
%if $ - ff_hkeys != FF_HK_N
 %error "FF_HK_N is ff_hkeys's length"
%endif

; -----------------------------------------------------------------------------
; THE SOUND (FLIPPER-SPEC 14; apps/flipper/ffsnd.inc is the module, included
; below). The bank and the songs are in the first collision map's claim, after
; the map; a segment over each is asked of OSAPI_SEG (SEG_SUB) at the launch,
; so nothing here adds to a segment and they go with the claim.
; -----------------------------------------------------------------------------
; ff_sndsegs - DX = that claim: [ff_bank], [ff_song]. CF = 1: refused.
; Preserves DX
ff_sndsegs:
    push dx
    push es
    mov es, [ff_eds]
    mov si, [ff_link + FFL_MUS] ; ES:SI = FFC_MUSIC
    mov ax, [es:si + FFU_BANK]
    mov cx, [es:si + FFU_BANKP]
    push si
    push es
    push dx
    mov bl, SEG_SUB
    call OSAPI_SEG
    mov ax, dx
    pop dx
    pop es
    pop si
    jc .r
    mov [ff_bank], ax
    mov word [ff_plseg], 0
    xor di, di                  ; every song the chunk has room for: a
.s:                             ; segment each (0: it was left out)
    cmp di, [es:si + FFU_NSONG]
    jae .play
    cmp di, FFU_MAXSONG
    jae .play
    mov bx, di
    shl bx, 1
    mov word [ff_songs + bx], 0
    shl bx, 1
    mov ax, [es:si + bx + FFU_SONG]
    mov cx, [es:si + bx + FFU_SONG + 2]
    jcxz .n
    push si
    push di
    push es
    push dx
    mov bl, SEG_SUB
    call OSAPI_SEG
    mov ax, dx
    pop dx
    pop es
    pop di
    pop si
    jc .r
    mov bx, di
    shl bx, 1
    mov [ff_songs + bx], ax
.n:
    inc di
    jmp short .s
.play:
    mov bx, [es:si + FFU_PLAY]
    mov [ff_play], bl
    shl bx, 1
    mov ax, [ff_songs + bx]
    mov [ff_song], ax
    clc
.r:
    pop es
    pop dx
    ret

; ff_music - SI = the frame's music (FFE_FRAME; FLIPPER-SPEC 28): low a song
; to play ONCE over whatever plays (a sting), high THE SONG THE GAME'S STATE
; WANTS - a mode's, the Singularity's, the attract loop, or the table's own.
; When that is not the song last asked for ([ff_muscur]) the music is cut to
; it at the next bar: away from the table's song HELD, so the way back is
; where it left off; from one cut-in to another not held (one held song: the
; music agent's INTERFACE.md); and back by fs_back. A sting and a cut in one
; frame are the sting, then the cut. A song the table left out is the table's
; own. Nothing when the music is off. Preserves all but AX, BX
ff_music:
    cmp byte [ff_nomus], 0
    jne .off
    push dx
    mov bx, si
    cmp bl, FFUC_NONE
    je .want
    cmp bl, FFU_MAXSONG
    jae .want
    xor bh, bh
    shl bx, 1
    mov dx, [ff_songs + bx]
    or dx, dx
    jz .want
    call fs_sting
.want:
    mov bx, si
    mov bl, bh
    cmp bl, FFU_MAXSONG
    jae .own
    xor bh, bh
    shl bx, 1
    mov dx, [ff_songs + bx]
    shr bx, 1
    or dx, dx
    jnz .have
    mov bl, [ff_play]
    mov dx, [ff_song]
.have:
    cmp bl, [ff_muscur]
    je .out
    mov [ff_muscur], bl
    cmp bl, [ff_play]
    jne .to
    cmp byte [ff_cutin], 0
    je .out
    mov byte [ff_cutin], 0
    mov al, FSC_BAR
    call fs_back
    jmp short .out
.to:
    mov al, FSC_BAR
    cmp byte [ff_cutin], 0
    jne .go
    or al, FSC_HOLD
.go:
    mov byte [ff_cutin], 1
.cut:
    call fs_cut
.out:
    pop dx
.r:
    ret
.own:                           ; A TABLE'S OWN CUT (FFUC_CUT), or no opinion
    cmp bl, FFUC_NONE
    je .out
    xor al, al
    test bl, FFUC_NOW
    jnz .o1
    cmp byte [fs_stg], 0        ; (a sting plays: it is what comes after it)
    je .o1
    mov al, FSC_BAR
.o1:
    and bx, FFUC_STOP
    xor dx, dx
    cmp bl, FFU_MAXSONG
    jae .cut                    ; (silence)
    mov [ff_muscur], bl
    shl bx, 1
    mov dx, [ff_songs + bx]
    jmp short .cut
.off:                           ; (the music off: what the state wants is
    mov bx, si                  ; still kept, for U and N to open with)
    cmp bh, FFUC_NONE
    je .r
    and bh, FFUC_STOP
    cmp bh, FFU_MAXSONG
    jae .r
    mov [ff_muscur], bh
    ret

; ff_place - WHAT IS HEARD, for FFE_FRAME: DL = the song that plays (its number, as the
; table has them), FFUC_NONE none or a sting over it, 0FEh there is no music; DH its fitting;
; AL = its order row, AH = the row of that. Clobbers BX
ff_place:
    mov dl, 0FEh
    cmp byte [ff_nomus], 0
    jne .r
    cmp word [ff_bank], 0
    je .r
    mov dl, FFUC_NONE
    cmp byte [fs_live], 0
    je .r
    cmp byte [fs_stg], 0
    jne .r
    mov ax, [fs_mseg]
    cmp ax, [ff_plseg]          ; (looked for when it is another)
    je .have
    mov [ff_plseg], ax
    xor bx, bx
.s:
    cmp ax, [ff_songs + bx]
    je .f
    inc bx
    inc bx
    cmp bl, 2 * FFU_MAXSONG
    jb .s
.f:
    shr bx, 1
    mov [ff_plno], bl
.have:
    mov dl, [ff_plno]
    mov dh, [fs_fitn]
    mov al, [fs_ord]
    mov ah, [fs_row]
.r:
    ret

; ff_sndopen - the device [fs_mode] asks for, and the song wanted now
; ([ff_muscur]: at a launch the engine's answer, after N the one playing).
; Inside the bracket
ff_sndopen:
    mov ax, [ff_bank]
    call fs_open
    jmp short ff_sndwant

; ff_sndsong - the table's song from its top (a new game)
ff_sndsong:
    push dx
    mov dl, [ff_play]
    mov [ff_muscur], dl
    pop dx

; ff_sndwant - the song [ff_muscur] from its top, or none ([ff_nomus]). One
; that is not the table's own is a cut away with the table's song held at its
; top, so ff_music's way back finds it; one the table left out is the table's.
; Preserves all but AX
ff_sndwant:
    push bx
    push dx
    mov byte [ff_cutin], 0
    mov bl, [ff_muscur]
    cmp bl, [ff_play]
    je .tab
    cmp bl, FFU_MAXSONG
    jae .tab
    xor bh, bh
    shl bx, 1
    mov dx, [ff_songs + bx]
    or dx, dx
    jz .tab
    mov byte [ff_cutin], 1
    mov ax, [ff_song]
    mov [fs_hseg], ax
    mov byte [fs_hord], 0
    jmp short .play
.tab:
    mov bl, [ff_play]
    mov [ff_muscur], bl
    mov dx, [ff_song]
.play:
    cmp byte [ff_nomus], 0
    je .s
    xor dx, dx
.s:
    call fs_song
    pop dx
    pop bx
    ret

%include "ffsnd.inc"

; ff_vgaart - the groups the desktop left: the VGA's ball and every band of the
; table, unpacked at the staging buffer's front and dealt to the planes
; (ff_band). CF = 1: one would not come, or there was no band
ff_vgaart:
    mov byte [ff_nband], 0
    mov byte [ff_inbr], 1
    call ff_groups
    jc .r
    cmp byte [ff_nband], 1      ; (none at all is a bad table)
.r:
    ret

%include "ffunz.inc"            ; fpk_unpack
%include "ffload.inc"           ; ffl_*: the directory, the shifts, the upload, the link

; --- data -----------------------------------------------------------------------
ff_fname:   times 13 db 0       ; SHELL: the selected table's (ff_shfname): 8.3 and its 0
ff_ldmsg:   db 'Loading the table...', 0 ; SHELL: on the status line
ff_ptot:    dw 0                ; the bar: clusters to read, read, its pixels
ff_pdone:   dw 0
ff_px:      dw 0
ff_pon:     db 0, 0
ff_tpl:                         ; SHELL: placed and sized by ff_shopen
    dw 16, 24, FFSH_CW + 2, FFSH_HT + TITLE_H + 2
    dw ff_ttl, ff_cls
    OS88_CLASS ff_cls, WF_OWNBG, PAINT, ff_paint, ONKEY, ff_onkey, ONCLICK, ff_onclick, \
               ABOUT, ff_about, ONMOUSEUP, ff_onup, ONDRAG, ff_ondrag, \
               ONTIMER, ff_ontimer, ONCLOSE, ff_onclose
ff_ttl:     db 'Floppy Flipper', 0
ff_errs:    dw ff_e0, ff_e1, ff_e2, ff_e3, ff_e4, ff_e5, ff_e6, ff_e7, ff_e8, ff_e9
ff_e0:      db '                                    ', 0
ff_e1:      db 'No display here can run it.         ', 0
ff_e2:      db 'An MCGA cannot scroll the table.    ', 0
ff_e3:      db 'A part of the game would not load.  ', 0
ff_e4:      db 'Table damaged, or its disk changed. ', 0 ; SHELL
ff_e5:      db 'Needs 000K of free memory: has 000K.', 0
ff_need:    db 0, 0, 0, 0       ; what the selected table's launch claims by card,
                                ; in 2KB, and its first read, KB (FFT_NEED:
                                ; ff_shpic)
ff_eng:     db 0                ; the engine is here
%if FFK_VGA != 0 || FFK_CGA != 1 || FFK_HERC != 2
 %error "ff_need is indexed by FFK_*"
%endif
ff_e6:      db 'The display mode was refused.       ', 0
ff_e7:      db 'A module does not match this build. ', 0
ff_e8:      db 'This table wants another version.   ', 0
ff_e9:      db "The table's disk is not in the drive", 0
%if $ - ff_e9 != ff_e9 - ff_e8 || ff_e5 - ff_e4 != ff_e9 - ff_e8
 %error "the sentences are of one length"
%endif
ff_toasts:  dw 0, ff_t_disp, ff_t_mcga, 0, ff_t_table, ff_t_mem, ff_t_mode, ff_t_abi, ff_t_tver, 0
    TOASTSTR ff_t_tver, 'Table: other version'
    TOASTSTR ff_t_small, 'Needs the full kernel'
    TOASTSTR ff_t_disp, 'No display can run this'
    TOASTSTR ff_t_mcga, 'MCGA cannot scroll it'
    TOASTSTR ff_t_table, 'Table file not usable'   ; SHELL
    TOASTSTR ff_t_mem, 'Not enough memory'
    TOASTSTR ff_t_mode, 'The mode was refused'
    TOASTSTR ff_t_abi, 'A module does not match'

    OS88_PARTS_BEGIN 5
      OS88_PART OP_SEG, OP_LAZY | OP_COMP   ; 0 build/flipper/ffeng.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP   ; 1 ffvga.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP   ; 2 ffcga.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP   ; 3 ffherc.bin
      OS88_PART OP_SEG, OP_LAZY | OP_COMP   ; 4 ffshell.bin (SHELL)
    OS88_PARTS_END

; SHELL: os88ui.inc is the shell part's now (the About card went with it)
%include "os88fsxw.inc"         ; fsxw_pick (SPEC.md 53.1.2.1)
%include "os88data.inc"         ; SHELL: od_read, od_write (SPEC.md 19.9.1)
%if FS_M_AUTO != 0 || FS_M_SPK != 1 || FS_M_OFF != 3
 %error "SHELL: ffshell.asm's ffw_sndmap is ffsnd.inc's FS_M_*"
%endif

; --- bss: the parts standard's first, then ours ---------------------------------
%assign FF_NBSS OP_BSS
%macro FFVAR 2
    %1 equ os88_image_end + FF_NBSS
    %assign FF_NBSS FF_NBSS + (%2)
%endmacro
FFVAR fpk_room, FPK_ROOM        ; fpk_unpack's tables (ffunz.inc), which looks for them here
FFVAR ff_win, 2
FFVAR ff_wx, 2
FFVAR ff_wy, 2
FFVAR ff_eds, 2                 ; the engine: its data segment...
FFVAR ff_ehead, 2               ; ...its head buffer and key map, in it
FFVAR ff_hgot, 2                ; ...the bytes of the file that are in that room
FFVAR ff_etab, 2                ; ...and the room it keeps for a table: its offset
FFVAR ff_ekmap, 2
FFVAR ff_vds, 2                 ; the video module's data segment
FFVAR ff_ev, 4 * FFE_NVERB      ; the verbs' far vectors
FFVAR ff_vv, 4 * FFV_NVERB
FFVAR ff_link, FFL_SIZE         ; the link block (FLIPPER-SPEC 5.7)
FFVAR ff_claims, 2 * FF_NCLAIM
FFVAR ff_scr, 2                 ; the staging buffer: its segment...
FFVAR ff_scrb, 2                ; ...and bytes
FFVAR ff_gi, 2                  ; the groups (ff_groups): how far into the directory,
FFVAR ff_goff, 4                ; where in the file this one begins,
FFVAR ff_gbase, 2               ; where in the buffer,
FFVAR ff_rdn, 2                 ; the last read's bytes
FFVAR ff_front, 1               ; a chunk of this group is unpacked at the buffer's front
FFVAR ff_gcnt, 1                ; ...and how many it has (after ff_front: zeroed with it)
FFVAR ff_raw, 2
FFVAR ff_bpar, 2                ; the blur frames' paragraphs (0: with the roll)
FFVAR ff_ppar, 2                ; ...and the pose store's behind them (0: none)
FFVAR ff_next, 4                ; where the table's next read would follow
FFVAR ff_ent, FFD_SIZE          ; a directory entry
FFVAR ff_hent, FFD_SIZE         ; HELP (ff_help): its chunk's directory entry
FFVAR ff_hseg, 2                ; ...a segment over the module's room...
FFVAR ff_hroom, 2               ; ...the room's bytes
FFVAR ff_hclm, 2                ; ...the VGA's claim, while help is open
FFVAR ff_hk, 2                  ; ...its keys, as ff_hread last saw them
FFVAR ff_htick, 2               ; the last typed code's tick (ff_fresh)
FFVAR ff_hfr, 1                 ; a scancode that is a press by it, this look
FFVAR ff_hopen, 16              ; ...the map as help opened
FFVAR ff_hmask, 16              ; ...keys that are nobody's until they are up
FFVAR ff_hmon, 1                ; (there is one)
FFVAR ff_hprev, 1               ; H, last frame
FFVAR ff_hpage, 1               ; the page it was last shut on
FFVAR ff_hn, 1                  ; its pages
FFVAR ff_hp2, 2                 ; the Hercules's picture's second claim,
FFVAR ff_hlen, 2                ; with its clips behind it; its band's bytes
FFVAR ff_cur, FSEQ_SIZE         ; the table file's read cursor
FFVAR ff_fsi, FSI_SIZE
FFVAR ff_kmap, 16
FFVAR ff_klat, 2                ; a Shift seen down since the last frame: left, right
FFVAR ff_old9, 4                ; int 09h's vector as it was (its segment 0: not ours)
FFVAR ff_kshf, 1                ; the BIOS's Shift bits, at the last key
FFVAR ff_khand, 2               ; ...and the Shifts the engine was handed last frame
FFVAR ff_ega, 1                 ; the display is an EGA (ff_pick)
FFVAR ff_card, 1                ; FFK_*...
FFVAR ff_mode, 1                ; ...and its FSXM_* (adjacent: one store)
FFVAR ff_fetched, 1             ; the video module is here...
FFVAR ff_vcard, 1               ; ...for this card
FFVAR ff_tabin, 1               ; the table whose code is linked, ready: + 1 (ff_table)
FFVAR ff_tabcard, 1             ; ...for this card
FFVAR ff_free, 1                ; ff_load is claiming: ff_loosen
FFVAR ff_inbr, 1                ; ff_groups is in the bracket
FFVAR ff_nband, 1               ; bands of the VGA's picture that have come
FFVAR ff_fsdisp, 1
FFVAR ff_err, 1
FFVAR ff_set, 2
FFVAR ff_brow, 1
FFVAR ff_nomus, 1               ; the music is off (U)
FFVAR ff_paused, 1              ; P has the game paused, whatever device is open (N)
FFVAR ff_cutin, 1               ; the music is cut away from the main song
FFVAR ff_play, 1                ; the table's song, its number...
FFVAR ff_plno, 1                ; the song heard: its number (ff_place)...
FFVAR ff_plseg, 2               ; ...looked for when this, its segment, is another
FFVAR ff_muscur, 1              ; ...and the song last asked for (ff_music)
FFVAR ff_songs, 2 * FFU_MAXSONG ; a segment over each song (0: left out)
FFVAR ff_kc, 2                  ; "RELOAD TABLES" (ffkeep.inc): the claim, 0 none
FFVAR ff_kcs, 2                 ; ...and a segment over the kept bytes, in it
FFVAR ff_kpar, 2                ; ...their paragraphs
FFVAR ff_krow, 2 * 8            ; ...a kept row: FFKR_*
FFVAR ff_kpos, 2
FFVAR ff_hdir, 2                ; the game's folder,
FFVAR ff_hdrv, 1                ; its drive,
FFVAR ff_fixed, 1               ; whose disk cannot be changed,
FFVAR ff_oclu, 2                ; the game's own file: its first cluster
FFVAR ff_osize, 4               ; ...and size
FFVAR ff_cfgsum, 2              ; the settings' file as last read or written
FFVAR ff_tdir, 2                ; the listed tables' folder
FFVAR ff_lnch, 1                ; ff_launch is on: what is free is not all there will be
FFVAR ff_moved, 1               ; a press was made: every use of the drive asks
FFVAR ff_doubt, 1               ; one of its reads met another disk (ff_still)
FFVAR ff_bg, 1                  ; ff_ontimer is reading: every read is added up
FFVAR ff_asked, 1               ; a close was refused already
FFVAR ff_wds, 2                 ; SHELL: the shell part's data segment...
FFVAR ff_wbuf, 2                ; ...its buffer, in it...
FFVAR ff_wv, 4 * FFSH_NVERB     ; ...and its verbs' far vectors
FFVAR ff_barx, 2                ; SHELL: the load's bar, in the content
FFVAR ff_bary, 2
FFVAR ff_barw, 2
FFVAR ff_stem, 8                ; SHELL: a table's file stem
FFVAR ff_fnd, OSAPI_FIND_SZ     ; SHELL: a directory entry found
FFVAR ff_sh, FFSB_SIZE          ; SHELL: the shell's block (ffabi.inc FFSB_*)
FFVAR ff_bank, 2                ; the sound's bank and the table's song: a
FFVAR ff_song, 2                ; segment over each (ff_sndsegs)
%define FSVAR FFVAR
    FS_VARS
    align 2, db 0
    OS88_BSS FF_NBSS
    OS88_IMAGE_END
