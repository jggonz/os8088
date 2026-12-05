; =============================================================================
; os8088 - apps/video/vcold.inc
;
; THE kern_mega ARM's COLD PART (SPEC.md 98.3.24.1): part 3 of the arm's
; VIDEO.O88, apps/video/vcold.asm - code moved out of the image because a part
; is not counted against APP_MAX_SIZE and the arm's diag builds had outgrown
; it. It is a LINKED part, PiXEL's shape (SPEC.md 106.20): it reads and writes
; the player's own variables through DS, by the names tools/os88plink.py takes
; out of the player's map, and it reaches the player's routines back through
; the player's trampoline (vp_ptramp). video.asm's stubs far-call it:
;
;   +0 VK_SIG    dw VK_SIGVAL
;   +2 VK_IMG    dw the player's image size it was linked against: the player
;                refuses a part from another build rather than run it
;   +4 VK_NVEC   db VK_N
;   +6 VK_VEC    dw a near offset a vector, far-called with the part's CODE
;                alias for CS (in protected mode) and DS = the player's data,
;                every register its routine's contract:
;      VK_RDOOR  vp_rdoor   (98.3.24's door)
;      VK_RPOST  vp_rpost   (...and what it owes after OSAPI_FSX_RUN)
;      VK_RLINE  vp_rline   (the info card's ninth line)
;      VK_PRBEG  vp_prbeg   (VP_DIAG: the profile's claim, 98.3.22.3)
;      VK_PREND  vp_prend   (VP_DIAG: the profile written)
;      VK_RQGET  vp_rqget   (VP_RQ: the bracket's reflection counts)
;      VK_RPREP  vp_rprep   (the door PREPARED, SPEC.md 53.2.3.1)
;      VK_DEEPQ  vp_deepq   (the Preview at depth, SPEC.md 120.23: may this
;      VK_V8DEEP vp_v8deep   poster be the indexes, make it, and put it up -
;      VK_PDRAW  vp_pdraw    three routines of apps/video/vcold.asm whose
;                            stubs in the image far-call them)
; A vector a build does not carry is 0, and its stub is not assembled.
;
; THE SHIPPED PLAYER carries the same part as ITS part 1 (VP_CPART in
; video.asm): vectors VK_V8DEEP, VK_PDRAW and the three MCGA ones, fetched
; the first time a 16bpp VESA poster or an MCGA's copy needs it - never at
; launch - and the rest of the table 0 (SPEC.md 120.23.1)
; =============================================================================
VK_SIGVAL   equ 0x4356              ; 'VC'
VK_SIG      equ 0
VK_IMG      equ 2
VK_NVEC     equ 4
VK_VEC      equ 6
VK_RDOOR    equ 0
VK_RPOST    equ 1
VK_RLINE    equ 2
VK_PRBEG    equ 3
VK_PREND    equ 4
VK_RQGET    equ 5
VK_RPREP    equ 6
VK_DEEPQ    equ 7
VK_V8DEEP   equ 8
VK_PDRAW    equ 9
VK_MBLIT    equ 10                  ; THE SHIPPED PLAYER'S part (120.23.1): the
VK_MORG     equ 11                  ; MCGA's copy of the shadow's band into
VK_MDAC     equ 12                  ; mode 13h (39.35.6), its origin and its
                                    ; screen and DAC (vp_mblit, vp_morg,
                                    ; vp_mdac: assembled where VP_MCGA is)
VK_MCCH     equ 13                  ; ...and its mode choice and its note:
VK_MCNOTE   equ 14                  ; the words are the part's (vp_mbuf)
VK_N        equ 15
