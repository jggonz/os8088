; =============================================================================
; os8088 - apps/video/vcold.asm
;
; THE kern_mega ARM's COLD PART (SPEC.md 98.3.24.1): part 3 of the arm's
; VIDEO.O88 - apps/video/vcold.inc is its header and its contract. Everything
; here ran in the player's image until the arm's diag builds outgrew
; APP_MAX_SIZE (MEGA-VIDEO-REALMODE-PLAN W5): the real-mode bracket's door and
; its afterword, the info card's ninth line and its names, and with VP_DIAG
; the profile's two ends (apps/video/vprof.inc, which the shipped player
; still expands in place) and with VP_RQ the bracket's reflection counts. It
; is cold code by choice - once a play at most, on the desktop or at a
; bracket's edge - so a far call and a trampoline are nothing against it.
;
; DS IS THE PLAYER'S throughout: every variable named below is the player's,
; at the offset tools/os88plink.py read out of the map its assembly wrote
; ($(MEGAAPPDIR)/vclink.inc), and the part writes nothing through its own CS,
; which is a read-only code alias under protected mode. Its own tables (the
; reasons' names) are read through CS. A player routine is reached through
; VPC - [vp_ptgt] the routine, then the player's vp_ptramp, far - and the
; player's CS, where a routine wants it, is [vp_ptfp + 2].
;
; Assembled with the player's own defines ($(VPDEF) -DPKG_MEGA): a diag
; player's part carries the profile, a plain one's does not.
; =============================================================================
    cpu 8086
    bits 16
    org 0

%include "os88api.inc"
%include "video/vcold.inc"
%ifdef PKG_MEGA
 %ifdef VP_DIAG
%define VP_RQ                       ; (the arm's diag: video.asm's own rule)
 %endif
%else
%define VP_MCGA                     ; (video.asm's own rule: the shipped
%endif                              ; player's MCGA copy is this part's)
%include "vclink.inc"               ; (GENERATED: the player's names)

;@data:PKG_MEGA vp_rasked vp_pm vp_lsess vp_livem vp_xems vp_xbank vp_einp
;@data:PKG_MEGA vp_xip vp_snd vp_v2 vp_lysplt vp_lybkb vp_rlst vp_rlst_bank
;@data:PKG_MEGA vp_rwhy vp_xbase vp_xrun vp_nkeys vp_skscr vp_kekb vp_audio vp_nosnd
;@data:PKG_MEGA vp_aseg vp_spkpwm vp_rlbuf vp_name vp_rran vp_rpic vp_rxo
;@data:PKG_MEGA VP_SPK VP_RL vp_rbkb vp_main vp_win
;@call:PKG_MEGA os88real_prep vp_mclaim vp_scaps vp_fxget vp_ringkb vp_mfree vp_bset
;@call:PKG_MEGA vp_fxbind vp_sesspic vp_fmt
;@data:VP_DIAG+PKG_MEGA vp_prseg vp_prn vp_prnl vp_prbd vp_prna vp_frames vp_pr61
;@data:VP_DIAG+PKG_MEGA vp_pitdiv vp_pitper0 vp_flip vp_lbk vp_late vp_ditab
;@data:VP_DIAG+PKG_MEGA vp_ditab_end vp_ring vp_rclm vp_prfn VP_PRMAX VP_PRH VP_DIL
;@data:VP_DIAG+PKG_MEGA VP_DIN VP_RLMAX
;@call:VP_DIAG+PKG_MEGA vp_mmov
;@data:VP_RDTIME+PKG_MEGA vp_prlp
;@data vp_pdeep vp_pixfmt vp_ps vp_thn vp_layout vp_kshd vp_pseg vp_pwb vp_ph
;@data vp_rs vp_mxseg vp_pbw vp_ppx vp_p8seg vp_qseg vp_qbw vp_v4ax vp_v4by
;@data vp_v4cw vp_v4rl vp_v4buf vp_d565 LAY_MODEX PF_VGA8 vp_ptgt vp_ptfp
;@data:!PKG_MEGA VP_MXPL vp_dy0 vp_dy1 vm_y vm_n vp_vseg vp_mps vp_shseg
;@data:!PKG_MEGA vp_plsp vp_mcga vp_mx200 vp_mtb vp_wb vp_h vp_std16 LAY_C160
;@data:!PKG_MEGA PF_C160 vp_mbuf vp_s_nocol vp_flive vp_planar vp_flip vp_caps
;@data:!PKG_MEGA FSXM_VGA13
;@data vp_resid vp_shadow
;@call:PKG_MEGA vp_wdisp vp_plset
;@data:VP_DIAG+PKG_MEGA vp_rqd

; VPC - a call to the PLAYER's routine %1, every register and flag its own
%macro VPC 1
    mov word [vp_ptgt], PC_%1
    call far [vp_ptfp]
%endmacro
%define VPR_CALL VPC
%macro VPR_CS 0
    mov ax, [vp_ptfp + 2]           ; (the player's CS, not ours)
%endmacro

    dw VK_SIGVAL                    ; +0
    dw VK_LINKIMG                   ; +2 the player this part was linked to
    db VK_N                         ; +4
    db 0
%ifdef PKG_MEGA
    dw vc_rdoor                     ; +6 VK_RDOOR
    dw vc_rpost                     ;    VK_RPOST
    dw vc_rline                     ;    VK_RLINE
 %ifdef VP_DIAG
    dw vc_prbeg                     ;    VK_PRBEG
    dw vc_prend                     ;    VK_PREND
 %else
    dw 0, 0
 %endif
 %ifdef VP_RQ
    dw vc_rqget                     ;    VK_RQGET
 %else
    dw 0
 %endif
    dw vc_rprep                     ;    VK_RPREP
    dw vc_deepq                     ;    VK_DEEPQ
%else
    dw 0, 0, 0, 0, 0, 0, 0, 0       ; +6 the arm's eight: not the shipped part's
%endif
    dw vc_v8deep                    ;    VK_V8DEEP
    dw vc_pdraw                     ;    VK_PDRAW
%ifdef VP_MCGA
    dw vc_mblit                     ;    VK_MBLIT (39.35.6)
    dw vc_morg                      ;    VK_MORG
    dw vc_mdac                      ;    VK_MDAC
    dw vc_mcch                      ;    VK_MCCH
    dw vc_mcnote                    ;    VK_MCNOTE
%else
    dw 0, 0, 0, 0, 0
%endif

; the vectors: each a near routine below, far-called
%ifdef PKG_MEGA
vc_rdoor:
    call vp_rdoor
    retf
vc_rpost:
    call vp_rpost
    retf
vc_rline:
    call vp_rline
    retf
vc_rprep:
    call vp_rprep
    retf
vc_deepq:
    call vp_deepq
    retf
%endif
vc_v8deep:
    call vp_v8deep
    retf
vc_pdraw:
    call vp_pdraw
    retf
%ifdef VP_MCGA
vc_mblit:
    call vp_mblit
    retf
vc_morg:
    call vp_morg
    retf
vc_mdac:
    call vp_mdac
    retf
vc_mcch:
    call vp_mcch
    retf
vc_mcnote:
    call vp_mcnote
    retf
%endif
%ifdef PKG_MEGA
%ifdef VP_DIAG
vc_prbeg:
    call vp_prbeg
    retf
vc_prend:
    call vp_prend
    retf
%endif
%ifdef VP_RQ
vc_rqget:
    call vp_rqget
    retf
%endif
%endif                              ; (PKG_MEGA)
%ifdef PKG_MEGA                     ; THE ARM'S bracket routines:

VPR_LIVE    equ 0x11                ; the player's reasons, [vp_rwhy] (the
VPR_SPK     equ 0x12                ; kernel's are FSXR_*, 1-9)
VPR_V2      equ 0x13
VPR_RES     equ 0x14
VPR_SPLIT   equ 0x15
VPR_MOVED   equ 0x16
VPR_CLAIM   equ 0x17
VPR_SHAD    equ 0x18

; vp_rdoor - OSAPI_FSX_RUN's door: CL |= FSXF_REAL, BP = the list and SI = 0
; when real mode serves this play - its two claims taken and its words
; banked (os88real_prep) - else [vp_rwhy] the reason it does not, and CL,
; BP as they came. Every other register kept
vp_rdoor:
    mov byte [vp_rasked], 0
    cmp byte [vp_pm], 0
    jne .k
    ret                             ; (a real-mode kernel: as shipped)
.k:
    push ax
    push bx
    push dx
    push si
    push di
    mov al, VPR_LIVE                ; LIVE (98.3.10): selector runs on the
    cmp byte [vp_lsess], 0          ; desktop, protected mode by ruling
    jne .pm
    cmp byte [vp_livem], 0
    jne .pm
    mov al, VPR_RES                 ; RESIDENT: its cursors are offsets in
    cmp byte [vp_resid], 0          ; protected mode, segments in real
    jne .pm
    cmp byte [vp_xems], 0           ; XMS READ IN PLACE (5.3 ruling 1), the
    jne .nb                         ; bank's or the hold's, as protected
    mov ah, [vp_xbank]              ; mode decided it: under the speaker,
    or ah, [vp_einp]                ; a version 2 file or the shadow, real
    or ah, [vp_xip]                 ; mode's borrow would hold interrupts
    jz .nb                          ; off through decoders with no yield
    mov al, VPR_SPK                 ; site, and its rules copy instead
    cmp byte [vp_snd], VP_SPK
    je .pm
    mov al, VPR_V2
    cmp byte [vp_v2], 0
    jne .pm
    mov al, VPR_SHAD
    cmp byte [vp_shadow], 0
    jne .pm
.nb:
    mov al, VPR_MOVED               ; a block not where its token names: real
    call vp_xmoved                  ; mode reads it at the token's address
    jc .pm
    mov al, VPR_SPLIT               ; THE LAYER's split (98.1.9.2), owed: it
    cmp byte [vp_lysplt], 0         ; claims and frees XMS on verdicts taken
    jne .ns                         ; inside, which real mode refuses
    cmp word [vp_lybkb], 0
    je .ns
    cmp byte [vp_xems], 0
    je .pm
.ns:
    call vp_rclaims                 ; what the bracket cannot claim (the
                                    ; sound ahead's lead is staged already,
                                    ; where vp_spos read it - 98.1.8.2)
    mov si, vp_rlst                 ; ...and every word a real segment
    mov di, vp_rlst_bank
    VPC os88real_prep
    mov al, VPR_CLAIM
    jc .pmf
    call vp_rmklist                 ; BP = the list
    or cl, FSXF_REAL
    mov byte [vp_rasked], 1
    pop di
    pop si
    xor si, si                      ; (FSXR_REAL in)
    jmp short .o
.pmf:
    call vp_rgive
.pm:
    mov [vp_rwhy], al
    pop di
    pop si
.o:
    pop dx
    pop bx
    pop ax
    ret

; vp_xmoved - CF=1: the hold's or bank's XMS block is not at its token (the
; pool moved it), so real mode, which reads at the token, may not have it.
; Every register kept
vp_xmoved:
    cmp byte [vp_xems], 0
    jne .no
    push ax
    push bx
    push dx
    mov ax, [vp_xbase]
    or ax, [vp_xbase + 2]
    jz .ok                          ; (no block: CF=0 from the or)
    mov dx, [vp_xrun]
    or dx, dx
    stc
    jz .o                           ; (no run to ask: moved, for all we know)
    mov bl, SEG_LIN
    call OSAPI_SEG                  ; DX:AX = where it is now
    jc .o
    cmp ax, [vp_xbase]
    jne .mv
    cmp dx, [vp_xbase + 2]
    je .ok
.mv:
    stc
    jmp short .o
.ok:
    clc
.o:
    pop dx
    pop bx
    pop ax
    ret
.no:
    clc
    ret

; vp_rclaims - the two claims a real-mode bracket cannot make, at its door: a
; seek's key-entry scratch, and the sound's ring when none is held (Unmute in
; the full screen) - with the speaker's shaper part where the speaker would
; shape. Each is what the bracket's own claim would have been; none is an
; error. Every register kept
vp_rclaims:
    push ax
    push bx
    push cx
    push dx
    cmp word [vp_nkeys], 0
    je .snd
    cmp word [vp_skscr], 0
    jne .snd
    mov ax, [vp_kekb]
    VPC vp_mclaim
    jc .snd
    mov [vp_skscr], dx
.snd:
    cmp byte [vp_audio], 0
    je .o
    cmp byte [vp_nosnd], 0
    jne .o
    cmp word [vp_aseg], 0
    jne .o
    VPC vp_scaps
    test ax, SND_CAP_PCM_BG
    jz .spk
    mov ax, (VP_RL / 1024 + 1) * 64 ; a card's: vp_sndprep's .hw, and
    mov cx, ax                      ; conventional as it is there (the
    mov bl, MEMP_CLAIM_HI + MEMP_CONV           ; paragraph door with a head)
    call OSAPI_MEM_P
    jc .o
    jmp short .got
.spk:
    cmp byte [vp_spkpwm], 0         ; the speaker's: its shaper part first
    jne .sp1                        ; (a card's clip, 98.3.15.2)
    VPC vp_fxget
    jc .o
.sp1:
    VPC vp_ringkb
    VPC vp_mclaim
    jc .o
.got:
    mov [vp_aseg], dx               ; held with [vp_snd] 0: no sound yet
.o:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; vp_rgive - after the bracket: the door's scratch given back, and the sound's
; ring if the play went out silent (muted inside, or never unmuted). Every
; register kept
vp_rgive:
    push dx
    xor dx, dx
    xchg dx, [vp_skscr]
    or dx, dx
    jz .s
    VPC vp_mfree
.s:
    cmp byte [vp_snd], 0
    jne .o
    xor dx, dx
    xchg dx, [vp_aseg]
    or dx, dx
    jz .o
    VPC vp_mfree
.o:
    pop dx
    ret

; vp_rprep - kern_mega in protected mode: the real-mode bracket's door
; PREPARED with the list a play would hand it (OSAPI_FSX_RUN FSXF_PREP,
; SPEC.md 53.2.3.1, KERN-MEGA-PLAN 14.180) - every driver it carries
; brought down out of the pool, so the bank has their KB as kern_big's XMS
; has, and [vp_rbkb] the conventional KB the door will still claim; FFFFh
; when it is refused (a kern_mega before 14.180, or no window yet). Every
; register kept
vp_rprep:
    push ax
    push bx
    push cx
    push si
    push bp
    mov word [vp_rbkb], 0xFFFF
    call vp_rmklist                 ; BP = the list
    mov ax, vp_main
    mov bx, [vp_win]
    mov cx, FSXF_REAL | FSXF_PREP
    xor si, si
    call OSAPI_FSX_RUN
    jc .o
    mov [vp_rbkb], ax
.o:
    pop bp
    pop si
    pop cx
    pop bx
    pop ax
    ret

; vp_rmklist - BP = the FSXL_ list (SPEC.md 53.2.3): the file, HDD.DRV, the
; card when the play may sound through one, EMS for an EMS bank. Every other
; register kept
vp_rmklist:
    push ax
    push cx
    push si
    push di
    push es
    push ds
    pop es
    cld
    mov di, vp_rlbuf
    mov al, FSXL_FILE
    stosb
    mov si, vp_name                 ; the name TO ITS NUL and no further
    mov cx, 13                      ; (SPEC.md 98.3.24): the list's next
.nm:                                ; entry starts after it, and a 13-byte
    lodsb                           ; copy put a short name's padding there
    stosb                           ; - a 0, FSXL_END, so DRVC_SOUND was
    or al, al                       ; never read and the bracket played
    loopnz .nm                      ; silent (KERN-MEGA-PLAN 14.132)
    mov ax, FSXL_DRV | DRVC_DISK << 8
    stosw
    cmp byte [vp_xems], 0
    je .ne
    mov ax, FSXL_DRV | DRVC_EMS << 8
    stosw
.ne:
    cmp byte [vp_audio], 0
    je .e
    cmp byte [vp_nosnd], 0
    jne .e
    push di
    VPC vp_scaps
    pop di
    test ax, SND_CAP_PCM_BG
    jz .e
    mov ax, FSXL_DRV | DRVC_SOUND << 8
    stosw
.e:
    mov al, FSXL_END
    stosb
    mov bp, vp_rlbuf
    pop es
    pop di
    pop si
    pop cx
    pop ax
    ret

; vp_rpost - right after OSAPI_FSX_RUN, protected mode again, flags kept: the
; kernel's answer onto the card, and what the bracket owed undone - the block
; decoder's pointers made again on its selector, the frame put in the box,
; the door's claims given back. A REFUSED OSAPI_FSX_RUN (CF = 1) answers
; nothing in SI - it is the door's 0 still, which reads "Real mode" - so the
; card's line is none ([vp_rwhy] = FFh). Every register kept
vp_rpost:
    pushf
    push ax
    mov ax, si                      ; (mov keeps CF: the bracket's answer)
    jnc .a
    mov al, 0xFF                    ; refused: no bracket ran, no line
.a:
    cmp byte [vp_rasked], 0
    je .oa
    mov [vp_rwhy], al               ; (0: it ran in real mode)
    cmp byte [vp_rran], 0
    je .f
    mov byte [vp_rran], 0
    VPC vp_bset
    VPC vp_fxbind                  ; (the shaper's, on its selectors again)
    cmp byte [vp_rpic], 0
    je .f
    mov byte [vp_rpic], 0
    VPC vp_sesspic                 ; THE FRAME IN THE BOX (98.3.7), which
    VPC vp_fmt                     ; the bracket could not claim or draw
.f:
    call vp_rxgive                  ; (the XMS let go of inside)
    call vp_rgive
.oa:
    pop ax
    popf
    ret


; vp_rxgive - vp_rpost's: every block a real-mode bracket owed, freed.
; Every register kept
vp_rxgive:
    push ax
    push bx
    push cx
    push dx
    mov bx, vp_rxo
.l:
    xor ax, ax
    xor dx, dx
    xchg ax, [bx]
    xchg dx, [bx + 2]
    mov cx, ax
    or cx, dx
    jz .z
    call OSAPI_XMEM_FREE
.z:
    add bx, 4
    cmp bx, vp_rxo + 8
    jb .l
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; vp_rline - the info card's ninth line (98.3.24): which bracket the last play
; took, and why not real mode. DI = the line. Every register kept
vp_rline:
    cmp byte [vp_rwhy], 0xFF
    je .r
    push ax
    push bx
    push si
    mov si, vp_s_rreal
    mov al, [vp_rwhy]
    or al, al
    jz .p
    mov si, vp_s_rpm
    call vc_puts
    mov bl, al
    xor bh, bh
    sub bl, 0x11
    jae .own                        ; the player's
    add bl, 0x11 + VPR_NOWN - 1     ; ...or the kernel's, after them
.own:
    cmp bl, VPR_NALL
    jae .x
    shl bx, 1
    mov si, [cs:vp_rwhys + bx]
.p:
    call vc_puts
.x:
    pop si
    pop bx
    pop ax
.r:
    ret


; vc_puts - vp_puts with the string in OUR segment: CS:SI -> [DI] (ES = the
; player's), up to its NUL or the line's (vp_putc). SI past it
vc_puts:
    push ax
.l:
    mov al, [cs:si]
    inc si
    or al, al
    jz .out
    cmp byte [di], 0
    je .l
    stosb
    jmp short .l
.out:
    pop ax
    ret

vp_s_rreal:   db 'Real mode', 0
vp_s_rpm:     db 'Protected: ', 0
VPR_NOWN      equ 8                     ; vp_rwhys: VPR_LIVE.. first, then
VPR_NALL      equ VPR_NOWN + 9          ; FSXR_KEEP..FSXR_DROOM
vp_rwhys:     dw vp_s_rw11, vp_s_rw12, vp_s_rw13, vp_s_rw14, vp_s_rw15
              dw vp_s_rw16, vp_s_rw17, vp_s_rw18
              dw vp_s_rk1, vp_s_rk2, vp_s_rk3, vp_s_rk4, vp_s_rk5, vp_s_rk6
              dw vp_s_rk7, vp_s_rk8, vp_s_rk5
vp_s_rw11:    db 'Live', 0
vp_s_rw12:    db 'speaker, in place', 0
vp_s_rw13:    db 'v2, in place', 0
vp_s_rw14:    db 'resident', 0
vp_s_rw15:    db 'layer split', 0
vp_s_rw16:    db 'bank moved', 0
vp_s_rw17:    db 'claim above 1MB', 0
vp_s_rw18:    db 'shadow, in place', 0
vp_s_rk1:     db 'a worker kept', 0
vp_s_rk2:     db "a driver's worker", 0
vp_s_rk3:     db 'extended desktop', 0
vp_s_rk4:     db 'a serial lease', 0
vp_s_rk5:     db 'no low memory', 0
vp_s_rk6:     db 'its volume', 0
vp_s_rk7:     db 'fragmented', 0
vp_s_rk8:     db 'a driver', 0

%ifdef VP_DIAG
%include "video/vprof.inc"
    VPROF_BEG
    VPROF_END

; vp_prlin - AX = a segment or, in protected mode, a selector: AX = its
; linear address in paragraphs, the low 16 bits of it (the trailer's
; arithmetic is mod 4 KB and within a claim, so a wrap above 1MB costs it
; nothing). A selector SEG_LIN refuses, or 0, is left as it is. Every other
; register kept
vp_prlin:
    cmp byte [vp_pm], 0
    je .r
    or ax, ax
    jz .r
    push bx
    push cx
    push dx
    push ax
    mov dx, ax
    mov bl, SEG_LIN
    call OSAPI_SEG                  ; DX:AX = the linear address
    pop bx                          ; (BX = as it was)
    jnc .ok
    xchg ax, bx                     ; refused: as it was
    jmp short .o
.ok:
    mov cl, 4
    shr ax, cl
    mov cl, 12
    shl dx, cl
    or ax, dx
.o:
    pop dx
    pop cx
    pop bx
.r:
    ret
%endif

%endif                              ; (PKG_MEGA)

; =============================================================================
; THE PREVIEW AT DEPTH (SPEC.md 120.23, 120.23.1): the poster at 16bpp. The
; arm's part carries all three routines (it has 93 bytes of APP_MAX_SIZE left);
; the shipped player asks the question itself (vp_deepq: it is what keeps a
; machine that is not a 16bpp VESA desktop from fetching this part) and the
; part holds the two that make and put up the picture. Every word they write
; goes through ES, a claim's selector; the part stores nothing through its own
; CS
; =============================================================================
%ifdef PKG_MEGA
; vp_deepq - [vp_pdeep] 1 when this VGA8 poster can be made at depth (the
; picture at its own size, no stored desktop posters, the window's display
; a 16bpp VESA one), else 0. Spends AX, CX, DX; BX kept
vp_deepq:
    mov byte [vp_pdeep], 0
    cmp byte [vp_pixfmt], PF_VGA8
    jne .ret
    cmp word [vp_ps], 1
    jne .ret
    cmp word [vp_thn], 0
    jne .ret
    push bx
    mov bx, [vp_win]
    VPC vp_wdisp                    ; (OSAPI_WM_DISPLAY: DL = kind, DH = depth)
    pop bx
    cmp dl, VID_VESA
    jne .ret
    cmp dh, 16
    jne .ret
    mov byte [vp_pdeep], 1
.ret:
    ret

%endif
; vp_v8deep - the VGA8 canvas in [vp_kshd] as bytes, dense, into [vp_pseg]:
; output row y is canvas row y >> [vp_rs], [vp_pwb] x 8 pixels. LIN320's rows
; are copied; Mode X's four planes (selectors, vp_plset) interleaved. Sets
; vp_pbw and vp_ppx and answers AX = [vp_ph]; the rest kept
vp_v8deep:
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    push es
    mov es, [vp_pseg]
    xor di, di
    cld
    cmp byte [vp_layout], LAY_MODEX
    jne .l
%ifdef PKG_MEGA
    push es
    mov es, [vp_kshd]
    mov di, vp_mxseg
    VPC vp_plset                    ; (the four planes' segments, or selectors)
    pop es
    xor di, di
%else
    mov ax, [vp_kshd]               ; the planes: VP_MXPL paragraphs apart
    mov bx, vp_mxseg
    mov cx, 4
.ps:
    mov [bx], ax
    add ax, VP_MXPL
    inc bx
    inc bx
    loop .ps
%endif
.l:
    xor dx, dx                      ; DX = the output row
.row:
    cmp dx, [vp_ph]
    jae .done
    mov ax, dx
    mov cl, [vp_rs]
    shr ax, cl                      ; AX = the canvas row
    mov bp, [vp_pwb]
    shl bp, 1
    shl bp, 1
    shl bp, 1                       ; BP = the row's pixels
    push dx
    cmp byte [vp_layout], LAY_MODEX
    je .mx
    mov cx, 320
    mul cx
    mov si, ax
    mov cx, bp
    shr cx, 1
    push ds
    mov ds, [vp_kshd]
    rep movsw
    pop ds
    jmp short .nx
.mx:
    mov cx, 80
    mul cx
    xor bx, bx                      ; BX = the plane's place in vp_mxseg
.pl:
    push bx
    push di
    mov si, ax
    mov cx, bp
    shr cx, 1
    shr cx, 1
    mov bx, [vp_mxseg + bx]
    push ds
    mov ds, bx
.pp:
    movsb
    add di, 3
    loop .pp
    pop ds
    pop di
    inc di                          ; (plane k: pixels 4j + k)
    pop bx
    add bx, 2
    cmp bx, 8
    jb .pl
    add di, bp                      ; (DI is at the row's start + 4)
    sub di, 4
.nx:
    pop dx
    inc dx
    jmp .row
.done:
    mov ax, [vp_pwb]
    mov cl, 3
    shl ax, cl
    mov [vp_pbw], ax
    mov [vp_ppx], ax
    pop es
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    mov ax, [vp_ph]
    ret

; vp_pdraw - the poster at depth, [vp_qseg]:0 at [vp_qbw] bytes a row: AX =
; x, BX = y, CX = width, DX = rows. Each row through the palette's 565 words
; (built here from the claim [vp_p8seg]) into vp_v4buf and up with one
; OSAPI_GFX_BLITD, the window's clip walked. CF=1 the display refused. Keeps
; AX, BX, CX, DX; the rest is spent
vp_pdraw:
    push ax
    push bx
    push cx
    push dx
    mov [vp_v4ax], ax
    mov [vp_v4by], bx
    mov [vp_v4cw], cx
    mov [vp_v4rl], dx
    push ds
    pop es
    mov di, vp_d565
    mov ds, [vp_p8seg]
    xor si, si
    mov bp, 256
.t:
    xor ah, ah                      ; (r & 3Eh) << 10 | g << 5 | b >> 1
    lodsb
    and al, 0x3E
    mov cl, 10
    shl ax, cl
    mov dx, ax
    lodsb
    xor ah, ah
    mov cl, 5
    shl ax, cl
    or dx, ax
    lodsb
    shr al, 1
    or dl, al
    mov ax, dx
    stosw
    dec bp
    jnz .t
    push es
    pop ds                          ; (DS = the player's again)
    xor si, si
.row:
    cmp word [vp_v4rl], 0
    je .ok
    mov cx, [vp_v4cw]
    mov di, vp_v4buf
    push si
    push ds
    mov ds, [vp_qseg]
.px:
    lodsb
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov ax, [es:bx + vp_d565]
    stosw
    loop .px
    pop ds
    mov si, vp_v4buf
    mov cx, [vp_v4cw]
    mov bp, cx
    shl bp, 1
    mov ax, [vp_v4ax]
    mov bx, [vp_v4by]
    mov dx, 1
    call OSAPI_GFX_BLITD
    pop si
    jc .no
    inc word [vp_v4by]
    dec word [vp_v4rl]
    add si, [vp_qbw]
    jmp .row
.ok:
    clc
.no:
    pop dx
    pop cx
    pop bx
    pop ax
    ret


%ifdef VP_MCGA
; =============================================================================
; AN MCGA'S COPY (SPEC.md 39.35.6, 120.23.1): the shadow's band [vp_dy0,
; vp_dy1), in the FILE's layout, onto mode 13h's linear 320 x 200 - C160's
; cells 2 x 2, Mode X's four planes interleaved with every sixth row dropped
; (a 320 x 200 one 1:1). The decode is the shadow's own; only this is new. It
; was in the player's image until the player had 7 bytes of APP_MAX_SIZE
; left: the player's three stubs (vp_mblit, vp_morg, vp_mdac) far-call it.
; A band is one far call, not one a row
; =============================================================================
; vp_mcch - the choice of the copy, which vp_canp1's .mc asks once the part is
; here: the card has mode 13h (FSXM_VGA13) and the file is one page, not row
; doubled, and (Mode X) not resident or Live - else CF=1 and AX = the reason,
; in vp_mbuf, or vp_s_nocol where the card has no mode 13h. CF=0: [vp_mcga]
; and [vp_shadow] set. Keeps the registers it does not answer in
vp_mcch:
    test byte [vp_caps], 1 << FSXM_VGA13
    jz .nocol
    mov si, vc_s_flip
    cmp byte [vp_flip], 0           ; (one page: no flipped file)
    jne .say
    mov si, vc_s_rs
    cmp byte [vp_rs], 0             ; (no CRTC row doubling)
    jne .say
    cmp byte [vp_planar], 0         ; C160: the shadow it always had
    je .ok
    mov si, vc_s_res                ; Mode X: four planes in RAM, which a
    mov al, [vp_flive]              ; resident or Live canvas is not
    or al, [vp_resid]
    jnz .say
.ok:
    mov byte [vp_mcga], 1
    mov byte [vp_shadow], 1
    clc
    ret
.nocol:
    mov ax, vp_s_nocol
    stc
    ret
.say:
    call vc_cpmsg
    stc
    ret

; vp_mcnote - AX = what the copy is, in vp_mbuf (CF=0)
vp_mcnote:
    mov si, vc_s_c16
    cmp byte [vp_layout], LAY_C160
    je .s
    mov si, vc_s_mx
.s:
    call vc_cpmsg
    clc
    ret

; vc_cpmsg - SI = a NUL-ended line of ours: copied to the player's vp_mbuf (its
; room, 40 bytes, is 3 over the longest), AX = vp_mbuf. Flags spent
vc_cpmsg:
    push si
    push di
    push es
    push ds
    pop es                          ; ES = the player's
    mov di, vp_mbuf
    push ds
    push cs
    pop ds                          ; DS = ours: the text is code-side
.l:
    lodsb
    stosb
    or al, al
    jnz .l
    pop ds
    pop es
    pop di
    pop si
    mov ax, vp_mbuf
    ret

vc_s_c16:   db 'CGA colour: via 256 colours', 0
vc_s_mx:    db 'Mode X: via 320 x 200', 0
vc_s_flip:  db 'Needs two pages: not an MCGA', 0
vc_s_rs:    db 'Row doubling: needs a VGA', 0
vc_s_res:   db '256 colours: not as a resident file', 0

; vp_mblit - the dirty band onto the glass; the band empty again
vp_mblit:
    mov ax, [vp_dy0]
    mov cx, [vp_dy1]
    sub cx, ax
    jbe .d
    mov [vm_y], ax
    mov [vm_n], cx
    mov es, [vp_vseg]
    cld
    mov ax, [vp_shseg]              ; plane k's segment: the sums
    mov bx, vp_mps
    mov cx, [vp_plsp]
    mov dx, 4
.ps:
    mov [bx], ax
    add ax, cx
    inc bx
    inc bx
    dec dx
    jnz .ps
.r:
    mov bx, [vm_y]
    cmp byte [vp_layout], LAY_C160
    je .c
    mov ax, bx                      ; MODEX: the output row, y less y / 6,
    cmp byte [vp_mx200], 0          ; and none for the sixth of each six
    jne .o
    xor dx, dx
    mov cx, 6
    div cx
    cmp dx, 5
    je .n
    sub bx, ax                      ; (BX = the output row)
    mov ax, bx
    mov bx, [vm_y]
.o:
    mov cx, 320
    mul cx
    add ax, [vp_mtb]
    mov di, ax
    mov ax, 80
    mul bx
    mov si, ax
    call vp_mrowx
    jmp short .n
.c:                                 ; C160: output rows 2y and 2y + 1
    mov ax, 640
    mul bx
    add ax, [vp_mtb]
    mov di, ax
    mov ax, 80
    mul bx
    mov si, ax
    call vp_mrowc
.n:
    inc word [vm_y]
    dec word [vm_n]
    jnz .r
.d:
    mov word [vp_dy0], 0xFFFF       ; the band is empty again (vp_blit's .d)
    mov word [vp_dy1], 0
    ret

; vp_mrowx - one Mode X canvas row: SI = its byte in a plane, DI = the 13h
; offset of its first pixel. Plane k's byte j is pixel 4j + k, so each plane
; is a pass that moves a byte and steps the target by four. Every register
; spent but ES
vp_mrowx:
    xor bx, bx
.p:
    push si
    push di
    mov ax, bx
    shr ax, 1
    add di, ax                      ; (plane k: pixels 4j + k)
    mov cx, [vp_wb]
    shr cx, 1                       ; (a canvas is a multiple of 8 pixels:
    jcxz .nx                        ; an even number of plane bytes - and a
    push ds                         ; hostile header's 1 is none)
    mov ax, [vp_mps+bx]             ; plane k's image
    mov ds, ax
.b:
    movsb
    add di, 3
    movsb
    add di, 3
    loop .b
    pop ds
.nx:
    pop di
    pop si
    inc bx
    inc bx
    cmp bx, 8
    jb .p
    ret

; vp_mrowc - one C160 canvas row: SI = its byte in the packed image, DI = the
; 13h offset of the first of its two output rows. A byte is two pixels, the
; left the high nibble (98.1.3.3), each shown twice across and down: four
; output bytes in each of two rows
vp_mrowc:
    mov cx, [vp_wb]
    push ds
    mov ds, [vp_shseg]
    xor bh, bh
.b:
    lodsb
    mov bl, al
    and bl, 15
    shl bx, 1
    mov dx, [cs:vp_m16 + bx]        ; the right pixel, twice
    mov bl, al
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shr bl, 1
    shl bx, 1
    mov ax, [cs:vp_m16 + bx]        ; the left
    mov [es:di], ax
    mov [es:di + 2], dx
    mov [es:di + 320], ax
    mov [es:di + 322], dx
    add di, 4
    loop .b
    pop ds
    ret

; vp_morg - the canvas's first 13h pixel, centred ([vp_mtb]): C160 is 4 x 2
; output pixels a byte and row, Mode X's 4 x 1 less its sixth rows. A no-op
; but for the MCGA's copy
vp_morg:
    cmp byte [vp_mcga], 0
    je .r
    push ax
    push cx
    push dx
    mov cx, [vp_h]
    cmp byte [vp_layout], LAY_C160
    jne .mx
    shl cx, 1                       ; C160: every row twice
    jmp short .y
.mx:
    cmp byte [vp_mx200], 0
    jne .y
    mov ax, cx
    xor dx, dx
    mov cx, 6
    div cx
    mov cx, [vp_h]
    sub cx, ax                      ; (every sixth gone)
.y:
    mov ax, 200
    sub ax, cx
    shr ax, 1
    mov cx, 320
    mul cx
    mov cx, [vp_wb]
    shl cx, 1
    mov dx, 160
    sub dx, cx                      ; x0 = 160 - 2 wb: the bytes' 4 pixels
    add ax, dx
    mov [vp_mtb], ax
    pop dx
    pop cx
    pop ax
.r:
    ret

; vp_mdac - the MCGA's copy once the bracket has set the mode: the screen
; black (the mode is set without the clear, and the desktop's 38 KB are in
; the 64 KB the copy leaves bare round a canvas), and C160's sixteen into the
; DAC's first sixteen (the BIOS's own are the CGA's, but the card is told). A
; Mode X file's 256 are vp_dac's. Preserves all
vp_mdac:
    cmp byte [vp_mcga], 0
    je .r
    push ax
    push cx
    push dx
    push si
    push di
    push es
    mov es, [vp_vseg]
    xor di, di
    xor ax, ax
    mov cx, 32000
    cld
    rep stosw
    pop es
    pop di
    cmp byte [vp_pixfmt], PF_C160
    jne .e
    mov dx, 0x3C8
    xor al, al
    out dx, al
    inc dx
    mov si, vp_std16
    mov cx, 48
.l:
    lodsb
    out dx, al
    loop .l
.e:
    pop si
    pop dx
    pop cx
    pop ax
.r:
    ret

vp_m16:                             ; a nibble, twice: a pixel two across
    dw 0x0000, 0x0101, 0x0202, 0x0303, 0x0404, 0x0505, 0x0606, 0x0707
    dw 0x0808, 0x0909, 0x0A0A, 0x0B0B, 0x0C0C, 0x0D0D, 0x0E0E, 0x0F0F
%endif

%ifdef VP_RQ
; vp_rqget - DI -> 4 words: 0040:00F0's, through a window in protected mode.
; Every register kept
vp_rqget:
    push ax
    push bx
    push cx
    push dx
    push si
    push ds
    push es
    mov dx, 0x004F
    mov cx, 8
    xor ax, ax
    mov bl, SEG_WIN
    call OSAPI_SEG                  ; DX = it (the paragraph in real mode)
    jc .z
    push dx
    push ds
    pop es
    mov ds, dx
    xor si, si
    mov cx, 4
    cld
    rep movsw
    pop dx
    push es
    pop ds
    cmp byte [vp_pm], 0
    je .r
    push ds
    pop es                          ; (ES off it: SEG_FREE's pop es)
    mov bl, SEG_FREE
    call OSAPI_SEG
    jmp short .r
.z:
    xor ax, ax
    mov cx, 4
    push ds
    pop es
    cld
    rep stosw
.r:
    pop es
    pop ds
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif
