; =============================================================================
; os8088 - apps/regulus/rrnavq.inc - NAV's EQUATES: the NAV block's place in
; STATE, NAV's derived scratch (NP_*), the block's flags, the report block's
; layout. %included by NAV (rrnav.asm, slot M2) and by its SCREENS (rrscr.asm,
; slot M3) - two modules that share what they know of STATE as SOURCE, never
; as a call (REGULUS-SPEC 3, 17.21)
; =============================================================================

; --- STATE ------------------------------------------------------------------
NV          equ RRST_NAV        ; the NAV block (rrnav NAV_BLOCK)
SY          equ RRST_SYS        ; the system record (rrnav system_bytes)
SYP         equ SY + 16         ; its POIs, 16 bytes each
NP          equ RRST_NPRIV      ; NAV's DERIVED scratch: outside every CRC
NP_TAG      equ NP + 0          ; dw 'NP': the direction tables are for NP_P
NP_P        equ NP + 2          ; 3 dw
NP_BTAG     equ NP + 8          ; dw 'AB': an area build is running for NP_BP
NP_BP       equ NP_P            ; 3 dw (the tables' P: TAG and BTAG never both)
NP_PD       equ NP + 10         ; 3 dw: the candidate being placed, as nudged
NP_PN       equ NP + 21         ; db its passes left; 0: none being placed
NP_BSTG     equ NP + 16         ; db the next POI to sky; 0FEh placing; 0FFh done
NP_BPIN     equ NP + 17         ; db the pinned (and near) POI, 0FFh none
NP_NC       equ NP + 18         ; db candidates
NP_CI       equ NP + 19         ; db the next to place
NP_NK       equ NP + 20         ; db kept
NP_OWN      equ NP + 22         ; dw this module's segment (the verb's DS)
NP_CAND     equ NP + 24         ; 16 db: the candidates, sorted
NP_KEPT     equ NP + 40         ; 4 x 10: the items as they are placed
NP_TRUE     equ NP + 80         ; 16 x 10: each POI's TRUE sky: d, L, t
NP_DISP     equ NP + 240        ; 16 x 6: its DISPLAYED direction
NP_HAS      equ NP + 336        ; 16 db: 1 it has a direction (0: HERE)
NP_TD       equ NP + 352        ; 16 dw: a candidate's drawn tangent; the key
NP_V        equ NP + 384        ; scratch vectors, 3 dw each
NP_U        equ NP + 390
NP_D        equ NP + 396
NP_R        equ NP + 402
NP_JRR      equ NP + 408        ; db the jump sky's round robin
NP_PAR      equ NP + 409        ; db the tick's parity (the destination's turn)
NP_FPREV    equ NP + 410        ; dw the ease at the last jump packet (MOVE)
NP_RF       equ NP + 412        ; db a refusal for the frame to say (RF_*)
NP_EVT      equ NP + 413        ; db 1: INTERCEPTED for the frame to say
NP_NSER     equ NP + 414        ; db NAV's note serial (80h..FFh)
NP_NQ       equ NP + 415        ; db 1: the note being put is one SAID AGAIN (no tone)
NP_NKEY     equ NP + 416        ; dw what the note shows (0: none)
NP_NT0      equ NP + 418        ; dw the tick a timed note began
NP_TXT      equ NP + 420        ; 20 bytes: the note being made
NP_W1       equ NP + 440        ; scratch words
NP_W2       equ NP + 442
NP_W3       equ NP + 444
NP_W4       equ NP + 446
NP_OUT      equ NP + 448        ; dw the word out
NP_ROSE     equ NP + 450        ; db the keys that rose
NP_EFF0     equ NP + 451        ; db the overlay in effect at the tick's start
NP_AP       equ NP + 452        ; dw the autopilot's bits, 0FFFFh none
NP_FX16     equ NP + 454        ; dw x 2: R3D's projection (rrgeom.inc)
NP_FY16     equ NP + 456
NP_VW       equ NP + 458        ; dw the view
NP_VH       equ NP + 460
NP_NM       equ NP + 462        ; db markers made
NP_MK       equ NP + 464        ; 6 x 8: the marker list (RRSNM_* layout)
%if NP_MK + 48 > NP + RRNP_MAX
 %error "rrnav: NAV's derived scratch outgrew RRST_NPRIV"
%endif

; THE LIVE ENCOUNTER (REGULUS-SPEC 23.9; rrenc.inc): 16 bytes past the NAV
; block's CRC'd NVB_SIZE, inside RRNV_MAX - not in the checkpoint CRC, not
; saved (a CONTINUE forfeits an event in progress, 23.5.6). NAV writes it;
; SCR reads it and takes a talk it opens
NE          equ NV + 134            ; (rrnav NVB_SIZE 133, even: asserted below)
NE_STATE    equ NE + 0              ; db NES_*
NE_REC      equ NE + 1              ; db the record (the pool's index, 23.14)
NE_POI      equ NE + 2              ; db its place
NE_TRIG     equ NE + 3              ; db the record's ER_TRIG byte (its flags)
NE_LAST     equ NE + 4              ; db HERE as the arrival check last saw it
NE_NODE     equ NE + 5              ; db the talk's first node (SCR opens it)
NE_V0       equ NE + 6              ; dw the talk's V0
NE_V1       equ NE + 8              ; dw ...V1
NE_SEED     equ NE + 10             ; dw the roll's stream (scratch)
NE_I        equ NE + 12             ; db the POI being asked (scratch)
NE_CLS      equ NE + 13             ; db its place class (scratch)
NE_ODDS     equ NE + 14             ; db its odds; then the pick's x (scratch)
NE_THRU     equ NE + 15             ; db 1: arrived THROUGH it (scratch)
NE_CHK      equ NE + 16             ; 3 dw THE CHUNK (RRNV_ECHK: the spine's
                                    ; RRK_ENC): where in THE RUN'S RAM, packed,
                                    ; unpacked (23.14.4)
NE_ESEG     equ NE + 22             ; dw THE RUN'S RAM (ne_pool, RRSV_RUNRAM)
NE_PP       equ NE + 24             ; dw the walk's pool row; ne_pool's staging
NE_STAND    equ NE + 26             ; db an armed SHORT's stand-off (ne_stand)
NE_MSN      equ NE + 27             ; db (RR_ABI 137, REGULUS-SPEC 24.3) the log
                                    ; slot whose step fired, 0FFh none
NE_KILLS    equ NE + 28             ; dw RRRN_KILLS at that fire (24.6: KILL)
NE_HDIR     equ NE + 30             ; 3 dw a HELD place's FORM direction (world: the
                                    ; nose at the fire, where it stood - 23.4.3)
NE_HOLD     equ NE + 36             ; db the HELD place + 1 (0: none; ne_fire)
NE_HOST     equ NE + 37             ; db (RR_ABI 153, 23.16.2.1) 1: the fire turned a
                                    ; HOLD HOSTILE (its note HOSTILE); 0 none
NE_MPEND    equ NE + 38             ; db (REGULUS-SPEC 24.6) the entry's step: its
                                    ; slot, 0FFh none (ne_entry, ne_mfind)
NE_MPI      equ NE + 39             ; db (scratch: ne_mfind's step)
NE_MSEG     equ NE + 40             ; dw (23.20) THE MISSION SEGMENT (ne_pool, RRSV_RUNRAM's DX)
NE_KEEP     equ NE + 42             ; db (23.5.5.1, 2026-12-14) HERE + 1 whose WHERE YOU
                                    ; HAVE BEEN bit si_tick withholds: ne_entry found
                                    ; a pool record waiting there (a step that fires
                                    ; there pre-empts it: the encounter still to
                                    ; come; a record's own fire sets the bit); 0 none
                                    ; (an arrival clears it)
NE_SIZE     equ 44
NES_NONE    equ 0
NES_ARMED   equ 1                   ; a SHORT waits on the jump to NE_POI
NES_TALK    equ 2                   ; fired, no ship: SCR opens the talk at once
NES_SHIP    equ 3                   ; fired, its ship placed: C opens the talk
NET_HAILED  equ 80h                 ; (NE_TRIG bit 7, SCR's: the ship has hailed;
                                    ; ne_fire writes NE_TRIG fresh, clearing it)
NET_ATONCE  equ 10h                 ; (NE_TRIG bit 4: the record's EF_ATONCE - a
                                    ; ship's talk opens at the fire, 23.7, 24.2)

; the NAV block's flags (rrnav.py NVF_*; rrnav.inc checks each against it)
NVF_OVERLAY equ 1               ; the overlay
NVF_CONTACT equ 2               ; an enemy in contact
NVF_OFFER   equ 4               ; an interaction on offer
NVF_LONG    equ 8               ; the spool is the long one (an escape)
NVF_START   equ 16              ; the flight's first tick
NVF_TAB     equ 32              ; Tab's latch
NVF_FUEL    equ 64              ; (F1) the tanks count: a run's flight
NVF_STRAND  equ 128             ; (F1) the run is STRANDED (18.20.1: SHL ends it)
%if NVF_FUEL != RRNVF_FUEL || NVF_STRAND != RRNVF_STRAND
 %error "rrnavq: NVF_FUEL / NVF_STRAND are not rrabi.inc's RRNVF_*"
%endif

NV_NOTET    equ 110             ; ticks a refusal's or an event's note stays: 3 s

%define G(x) (rr_ctx + RRC_GEOM + (x))
%macro OWNES 0                  ; ES = this module (its tables), DS = STATE
    mov es, [NP_OWN]
%endmacro

NV_STREAK_T_CGA  equ 600        ; streaks while the destination's disc is
NV_STREAK_T_HERC equ 840        ; under this tangent (14 degrees is 1024),
NV_STREAK_T_P16  equ 950        ; by adapter (rrnav.NV_STREAK_T)

; THE REPORT BLOCK (REGULUS-SPEC 17.11): at the image's end, zeroed by the
; loader, for a host; then NAV's own bss
NVR_TICKS   equ 0               ; dw TICKs since the load
NVR_FRAMES  equ 2               ; dw FRAMEs since the load
NVR_KEYS    equ 4               ; dw keys it took from the queue
NVR_LAST    equ 6               ; dw the last of them (int 16h's AX)
NVR_INIT    equ 8               ; db 1: INIT ran
NVR_RESUME  equ 9               ; db RRDF_RESUME as INIT saw it
NVR_OVERLAY equ 10              ; db the overlay flag
NVR_PREV    equ 11              ; db last tick's key bits (the block's keys)
NVR_MODE    equ 12              ; db the mode at its last FRAME
NVR_SIZE    equ 16
