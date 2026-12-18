; =============================================================================
; os8088 - apps/win16/win16.asm
;
; WIN16 (SPEC.md 124): a Windows 3.x program in an os8088 window. A Windows
; program is 8086 machine code for the processor already running, and Windows
; 1.x-3.0 ran such programs in real mode, so this package emulates no CPU: it
; loads the NE image, points the program's imports at code of its own, and
; runs it as a COROUTINE of the UI task (SPEC.md 124.2) - the program has the
; machine from a resume until it next waits, which is Windows 3.x's own
; cooperative contract.
;
; Launched with a document: DOS.O88 owns .EXE (SPEC.md 96.1) and hands an NE
; file to WIN16.O88 through OSAPI_PKG_START's document arm (SPEC.md 124.3).
; Launched empty, it says how to use it.
;
; S2 (docs/plans/WIN16-PLAN.md) is LOAD OR REFUSE: the loader (w16load.inc),
; the gate and the coroutine (w16core.inc), DOS's int 21h as the MS C runtime
; calls it (w16i21.inc), and the first KERNEL and USER functions (w16api.inc).
;
; LICENCE: apps/win16/ is GPL-2.0-or-later (SPEC.md 124.1, WIN16-PLAN.md D7):
; the loader follows winevdm's krnl386/ne_segment.c and task.c, which are
; Wine's (LGPL-2.1-or-later) and winevdm's (GPL-2). See COPYING.
; =============================================================================

%include "os88api.inc"
%include "doscall.inc"              ; where the DOS core goes (SPEC.md 124.21.1)
%include "win16/w16dos.inc"         ; ...and WIN16's host above it
%include "win16/w16join.inc"        ; the join box's layout (SPEC.md 124.28.12)

%ifdef PKG_MEGA                     ; the arm's image and its own plain claims
    OS88_HEADER 'WIN16', w16_entry, OS88_F_ICON | OS88_F_PARTS, OS88_HIGH | OS88_HIGHMEM
%else                               ;   may go above 1 MB (SPEC.md 124.31.3);
    OS88_HEADER 'WIN16', w16_entry, OS88_F_ICON | OS88_F_PARTS
%endif                              ;   the program's memory stays below it

; --- the icon (SPEC.md 20.2, 124.18.3): a window with a title bar and the
; four-pane flag in it, 1bpp, the same on every adapter. It is the dock's tile
; for every program WIN16 runs, and the Disk window's for WIN16.O88; the
; program's own icons are §124.18.4's, drawn inside its window
    OS88_ICON16
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF
    dw 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0xFFFF, 0x0000, 0x0000
    dw 0xFFFF, 0xFFFF, 0x8001, 0x8001, 0x9EF1, 0x9EF1, 0x9EF1, 0x8001
    dw 0x9EF1, 0x9EF1, 0x9EF1, 0x8001, 0x8001, 0xFFFF, 0x0000, 0x0000
    OS88_ICON16_END

; --- the join box (SPEC.md 124.28.12, w16join.inc): pinned after the icon,
; where DOS.O88 finds it in a running instance and leaves a desktop launch
w16_jbox:
    dw W16J_SIG
    db W16J_V1
w16_jok:  db 0                      ; 1 while a program runs: a join is taken
w16_jwin: dw 0                      ; our window, for DOS's OSAPI_WM_WAKE
w16_jreq: db 0                      ; 1: a locator waits in w16_jdoc
    db 0
w16_jdoc: times 16 db 0
%if w16_jbox - $$ != W16J_AT || $ - w16_jbox != W16J_SIZE
 %error "the join box is not where w16join.inc pins it"
%endif

; --- the states -------------------------------------------------------------
W16S_IDLE    equ 0              ; launched empty
W16S_LOAD    equ 1              ; a document is waiting for the wake handler
W16S_REFUSED equ 2              ; [w16_l1]/[w16_l2] say why, and it stays up
W16S_RUN     equ 3              ; the program is running (or waiting)
W16S_ENDED   equ 4              ; it called int 21h AH=4Ch; the window closes

W16_MAXSEG   equ 253            ; segments a program may have: NE's own limit,
                                ; a byte with 0FEh/0FFh taken (SPEC.md 124.20.2;
                                ; Windows Help 3.1 has 102). 10 bytes a segment
W16_RTDEF    equ 1              ; w16_rtoff: records left in the file (kern_mega,
                                ;   SPEC.md 124.20.1); real offsets are even
W16_FCACHE   equ 8              ; the loader's cluster cache, KB (124.20.1)

; --- sizes the bss below is cut from (w16user.inc, w16gdi.inc) ---------------
W16_MAXCLS   equ 64             ; classes: the class block's first records,
                                ;   and what it grows by when they are used
                                ;   (SPEC.md 124.25.18.1; VB 3.0 registers
                                ;   ~26, File Manager 3.0 9, SPEC.md 124.27)
W16_CLSCAP   equ 255            ; ...up to this: an index is W16W_CLS's byte,
                                ;   0FFh "none"
W16_MAXWND   equ 80             ; windows: a dialog's controls are windows
                                ;   (WinMine's Preferences is 20, the PIF
                                ;   Editor's Advanced 54 beside 23 open)
W16_QLEN     equ 32             ; posted messages (a power of two)
W16_MAXTMR   equ 4              ; timers
W16Q_NWIN    equ 16             ; selectors a program may make (124.31.6)
W16Q_NDOS    equ 4              ; GlobalDOSAlloc's blocks at once (124.31.3)
W16C_SIZE    equ 32             ; a class record...
W16C_STRIDE  equ 33             ; ...and its task byte: a record in the class
                                ;   block (SPEC.md 124.25.18.1)
W16W_SIZE    equ 104            ; a window record
W16_MAXTASK  equ 4              ; Windows programs in one instance, its
                                ;   tasks (SPEC.md 124.28.1)
W16K_H       equ 0              ; a task: its handle (its DGROUP), the
W16K_CTX     equ 2              ;   context block it is parked in (0 while
W16K_ST      equ 4              ;   it is the current one), its W16KS_*,
W16K_FL      equ 5              ;   1 when its segments are a block of the
W16K_SIZE    equ 6              ;   global heap rather than a claim
W16KS_FREE   equ 0
W16KS_RUN    equ 1
W16KS_NEW    equ 2              ; loaded, its first run owed
W16_PSPP     equ 16             ; a program's PSP-shaped block, paragraphs:
                                ;   its resource table follows it (w16_lay1,
                                ;   w16_gdiscard, SPEC.md 124.34.4.22)
W16_MAXTOP   equ 4              ; top-level windows in os8088 windows of
                                ;   their own (dialogs, SPEC.md 124.8)
W16_TTLSZ    equ 50
W16D_SBUF    equ 256            ; the dialog part's text buffer
W16D_NBUF    equ 16             ; ...and its number's             ; ...each one's title buffer: its os8088
                                ;   window, then up to 47 characters
W16T_SIZE    equ 14             ; a timer record
MSG_SIZE     equ 18             ; a Windows MSG
W16_NSCAN    equ 0x59           ; scan codes with a virtual key
W16_NPTS     equ 32             ; LineTo's point buffer
W16_TXTMAX   equ 80             ; TextOut's longest run
W16_DTMAX    equ 255            ; DrawText's longest string (w16draw.inc)
%ifdef PKG_MEGA                 ; brushes, pens and regions made at once, and
W16_NOBJ     equ 52             ;   bitmaps (SPEC.md 124.15.2): the arm's are
W16_NBMP     equ 42             ;   WordPerfect's, 48 and 38 live at its splash
%else                           ;   (124.34.4.7), paid for by the names' move to
W16_NOBJ     equ 16
W16_NBMP     equ 16
%endif
W16_NPAL     equ 4              ; logical palettes made at once (124.25.8)
W16_NMDC     equ 8              ; memory DCs at once: Paintbrush's text tool
                                ;   holds five (SPEC.md 124.25.7)
W16_DCMAX    equ 3              ; window DCs open under the current one
W16_SVMAX    equ 2              ; SaveDC's states at once (SPEC.md 124.22.11)
W16_NFMAX    equ 4              ; messages SetFocus/EnableWindow send on return:
                                ;   two of their own after an outer call's two
                                ;   (a WM_KILLFOCUS handler's SetFocus, 124.25.20)
W16_NFSZ     equ 10             ; ...each one [w16_sm_*]: window, message, wParam, lParam
W16S_QN      equ 32             ; SOUND's queue, in notes (SPEC.md 124.15.1:
W16S_QE      equ 6              ;   Windows' 192 bytes), and a note's bytes
W16_BS       equ 96             ; the text band's stride: 720 px, the guard,
                                ;   the spill, to even
W16_GBUF     equ W16_BS * 20    ; the band (20 rows: a menu item is the
                                ;   System font's rows + 2), and
                                ;   SetDIBitsToDevice's 4bpp block, never
                                ;   both at once
W16_RRMAX    equ 127            ; RoundRect's largest corner radius: (2 r)^2
                                ;   is a word in w16_rrtable
%ifndef W16_NMISS               ; (a trace build may trade it for its ring)
W16_NMISS    equ 64             ; different imports WIN16 lacks a program may
%endif                          ;   import before the load refuses it
%ifdef PKG_MEGA                 ; THE ARM'S NAMES ARE A BLOCK OF THE STORE, one
%ifndef W16_TRACE               ;   a task (SPEC.md 124.34.1.8); a trace build
%define W16_MSTO                ;   keeps them in bss, for tools/w16trace.py
%endif
%endif
%ifdef PKG_MEGA
W16_MTXT     equ 16             ; ...and each one's name, "USER.287" (the
%else                           ;   arm's 16 pay for its 64 more bind slots
W16_MTXT     equ 24             ;   below: a longer name, a by-name import's,
%endif                          ;   is cut, SPEC.md 124.12)
%ifndef W16_NBIND                  ; bind slots: the distinct imports a program
%ifdef PKG_MEGA                 ;   may bind, each a stub (SPEC.md 124.19.1).
W16_NBIND    equ 448            ;   Paintbrush 3.1's 270 is the most measured
%else                           ;   in real mode; WordPerfect 5.2 for Windows
W16_NBIND    equ 384            ;   with its six shared-code DLLs binds about
%endif                          ;   410 in one instance (kern_mega)
%endif
W16_STUBSZ   equ 4              ; a stub's bytes: w16_stubs + 4 * slot
W16_NATOM    equ 16             ; atoms at most, clipboard formats among them
                                ;   (w16mdi.inc, SPEC.md 124.25.10)
W16_NPROP    equ 32             ; window properties at once (w16mdi.inc,
                                ;   SPEC.md 124.25.13)
W16_NPNMAX   equ 18             ; GetProcAddress's names at most (w16api.inc)
W16_NFIXED   equ 15             ; ...slots 0-7 are the image's own:
W16_CTLROW   equ 0              ;   a control's window procedure,
W16_CBROW    equ 1              ;   the callee's way back (SPEC.md 124.2.2),
W16_X87ROW   equ 2              ;   the emulator's missing instruction,
W16_DDPROW   equ 3              ;   DefDlgProc, a dialog class's procedure,
W16_LMROW    equ 4              ;   the libraries' LibMain (124.23.4),
W16_SLROW    equ 5              ;   a discarded segment's thunk (124.26.2),
W16_CWROW    equ 6              ;   and CreateWindow and DestroyWindow, which
W16_DWROW    equ 7              ;   MDICLIENT calls back through (124.27.2)
W16_CTLK     equ 7              ; ...and slots 8-14, a control CLASS's entry:
                                ;   W16_CTLK + its W16Q_ kind (124.25.18)
W16_NLIB     equ 16             ; a program's own libraries loaded at once
                                ;   (8 until WordPerfect 5.2, SPEC.md 124.34.1.3)
W16_LDEPTH   equ 4              ; ...and how deep one may import another
W16L_NAME    equ 0              ; a library's record (SPEC.md 124.23.2): its
W16L_FILE    equ 8              ;   module name, its 8.3 file name, its count
W16L_COUNT   equ 21             ;   (0 = a free record), hInstance, its code
W16L_HINST   equ 22             ;   block, its module block, ne_heap and
W16L_CODE    equ 24             ;   whether LibMain is owed a call
W16L_MREC    equ 26
W16L_HEAP    equ 28
W16L_OWED    equ 30
W16L_SIZE    equ 32
W16LM_NSEG   equ 0              ; its module block's header: segments, the
W16LM_ENT    equ 2              ;   entry table's offset and length, the
W16LM_ENTN   equ 4              ;   resident names', the non-resident names'
W16LM_RES    equ 6              ;   offset and length, ne_csip, the records
W16LM_NRES   equ 8              ;   of the libraries it imports (0FFh none),
W16LM_NRESN  equ 10             ;   then each segment's paragraph
W16LM_IP     equ 12
W16LM_CS     equ 14
W16LM_LIBS   equ 16
W16LM_RTAB   equ 32             ; its resource table: paragraphs into the
W16LM_RTLEN  equ 34             ;   block, and bytes (0 = none, 124.23.6)
W16LM_CD     equ 36             ; its discardable code (124.26.11): the six
W16LM_DIR    equ 48             ;   words w16_cmb..w16_cnord, the folder and
W16LM_VOL    equ 50             ;   volume its file is in, and its thunks'
W16LM_TCS    equ 52             ;   code segment (0 = no module block)
W16LM_SEGS   equ 54             ; each segment's paragraph (0 discardable)
W16M_LIB     equ 0x80           ; [w16_modid]: ORed with a library's record
W16_LSVSZ    equ 104            ; ...one module's loader state, saved (w16load.inc)
W16B_SIZE    equ 4              ; a slot: the argument bytes, the part, the
W16B_ARGB    equ 0              ;   handler's offset in it
W16B_DRAW    equ 0x40           ; ...ORed into W16B_ARGB: the handler draws on
                                ;   the DC it is given (SPEC.md 124.35.1). A
                                ;   count is 0 to 32, or InitTask's -2 (FEh),
                                ;   so a row draws when bit 6 is set and bit 7
                                ;   is not, and w16_argb strips it
W16B_PART    equ 1
W16B_PROC    equ 2
W16B_MISS    equ 0x7F           ; W16B_PART: an import WIN16 lacks, PROC its
                                ;   name's slot in w16_mtxt
W16B_NORET   equ 0x80           ; ...ORed in: it never returns (the census)
W16B_DCF     equ 0x40           ; ...ORed in: a text call, in the face of the
                                ;   DC's font (SPEC.md 124.24.4)
W16B_RES     equ 0x10           ; ...ORed in: a resource call, whose first
                                ;   argument names the module (SPEC.md 124.23.6)
W16B_MDC     equ 0x20           ; ...ORed in: a call on a DC, which may be a
                                ;   memory DC's (SPEC.md 124.25.3)
HWND_BROADCAST equ 0xFFFF        ; SendMessage's and PostMessage's: every
                                ;   top-level window (SPEC.md 124.28.6)
%ifdef PKG_MEGA
W16_NARENA   equ 6              ; global heap arenas at once (w16mem.inc,
                                ;   SPEC.md 124.25.1, 124.31.1): the arm's
                                ;   two more are what the MAP has left, in
                                ;   the pool's claims (SPEC.md 124.34.1.6)
%else
W16_NARENA   equ 4
%endif
W16_NGH      equ 256            ; moveable global handles
W16_MDEPTH   equ 4              ; popups open at once (w16menu.inc)
W16_MLAB     equ 64             ; ...a menu label's characters, and an
W16_MACC     equ 24             ;   accelerator text's
MP_SIZE      equ 16             ; ...an open popup's record

; --- the parts (SPEC.md 20.12, 124.7.1): the System font, one face a display
W16P_SYS16   equ 0              ; VGA
W16P_SYS12   equ 1              ; EGA and Hercules
W16P_SYS08   equ 2              ; CGA
W16P_DLG     equ 3              ; THE LIBRARY PART (SPEC.md 124.19): the
W16P_LIB     equ W16P_DLG       ;   dialog manager and controls (124.13) and
                                ;   the handlers moved out of the image -
                                ;   code, far-called both ways
W16P_FPU     equ 4              ; the 8087 emulator (SPEC.md 124.5.1): code,
                                ;   reached by the program's int 34h-3Dh
W16P_LOAD    equ 5              ; the loader and the census (SPEC.md 124.18.7):
                                ;   code, far-called once a program
W16P_ICONS   equ 6              ; WIN16's own system icons (SPEC.md 124.18.4):
                                ;   tools/w16icon.py's, from apps/win16/icons/
W16P_DCORE   equ 7              ; WIN16'S DOS (SPEC.md 124.21.1): the DOS
W16P_DHOST   equ 8              ;   core DOS.O88 ships, and the host part above
                                ;   it, copied into one claim at first use
W16P_SYS     equ 9              ; THE SYSTEM-LIBRARY PART (SPEC.md 124.24.1):
                                ;   COMMDLG, SHELL, LZEXPAND, VER - fetched at
                                ;   their first call, kept until the program ends
W16P_TSK     equ 10             ; THE TASK PART (SPEC.md 124.28.13): MDI and
                                ;   tasks, the system-library part's shape,
                                ;   fetched only by a program that has them
W16P_RARE    equ 11             ; THE RARE PART (SPEC.md 124.25.16): the home of
                                ;   an import few programs call, part 10's
                                ;   shape - Arc, Pie and TrackPopupMenu

; --- the dialog part's two directions (SPEC.md 124.13). DS = ours on both
; sides of either, so a vector is one word written and one far call, and a
; nested call reads its own vector before anything can write the next.
%macro DCALL 1                  ; image -> part: %1 is a part routine that
    mov word [w16_pfv], %1      ;   ends in retf
    call far [w16_pfv]
%endmacro
%macro ICALL 1                  ; part -> image: %1 is an image routine that
    mov word [w16_ifn], %1      ;   ends in ret, near-called by w16_ibgate
    call far [w16_ibv]
%endmacro
%macro LCALL 1                  ; image -> library part (SPEC.md 124.19.2):
    mov word [w16_lfn], %1      ;   %1 is a NEAR routine there, ending in
    call w16_lcall              ;   ret, near-called by w16_lbgate. The part
%endmacro                       ;   is fetched first if it is not here
%macro LJMP 1                   ; LCALL then ret, as a tail call: the far
    mov word [w16_lfn], %1      ;   half's own ret is the caller's (SJMP and
    jmp w16_lcall               ;   TJMP the same for parts 9 and 10)
%endmacro
%macro LCONT 1                  ; in the library part: %1 is a CONTINUATION
section .text                   ;   (SPEC.md 124.2.2) that is a NEAR routine,
%1_c:                           ;   handed out as %1_c - its trampoline in the
    LJMP %1                     ;   image, which w16_cbdone's `jmp si` can
                                ;   reach (SPEC.md 124.19.3)
section .w16dlg
%1:
%endmacro
%macro W16LIB 1                 ; in the library part: %1 is a HANDLER that
%define w16lib_%1 1             ;   a row names, near, ending in ret - the
%1:                             ;   row's part says so (SPEC.md 124.19.1)
%endmacro
; --- the system-library part's (SPEC.md 124.24.1), the library part's shape
%macro SCALL 1                  ; image -> system-library part: %1 is a NEAR
    mov word [w16_sfn], %1      ;   routine there, ending in ret, near-called
    call w16_scall              ;   by w16s_gate; fetched first if not here
%endmacro
%macro SJMP 1
    mov word [w16_sfn], %1
    jmp w16_scall
%endmacro
%macro SLCALL 1                 ; system-library part -> library part: the
    mov word [w16_lfn], %1      ;   image's LCALL half, through ICALL
    ICALL w16_lcall
%endmacro
%macro SCONT 1                  ; in the system-library part: %1 is a
section .text                   ;   CONTINUATION, handed out as %1_c, its
%1_c:                           ;   trampoline in the image (LCONT's shape)
    SJMP %1
section .w16sys
%1:
%endmacro
%macro W16SYS 1                 ; in the system-library part: %1 is a HANDLER
%define w16sys_%1 1             ;   a row names, near, ending in ret
%1:
%endmacro
; --- the task part's (SPEC.md 124.28.13), the same three in its section
%macro TCALL 1                  ; image -> task part: %1 is a NEAR routine
    mov word [w16_tfn], %1      ;   there, ending in ret, near-called by
    call w16_tcall              ;   w16k_gate; fetched first if not here
%endmacro
%macro TJMP 1
    mov word [w16_tfn], %1
    jmp w16_tcall
%endmacro
%macro TCONT 1                  ; in the task part: %1 is a CONTINUATION,
section .text                   ;   handed out as %1_c (SCONT's shape)
%1_c:
    TJMP %1
section .w16tsk
%1:
%endmacro
%macro W16TSK 1                 ; in the task part: %1 is a HANDLER a row
%define w16tsk_%1 1             ;   names, near, ending in ret
%1:
%endmacro
; --- the rare part's (SPEC.md 124.25.16): a handler only; nothing in the image
; calls into it by macro, so there is no RCALL
%macro W16RARE 1                ; in the rare part: %1 is a HANDLER a row
%define w16rare_%1 1            ;   names, near, ending in ret
%1:
%endmacro
%macro DCONT 1                  ; in the part: %1 is a CONTINUATION
section .text                   ;   (SPEC.md 124.2.2), which the gate enters
%1_c:                           ;   with a near jump in OUR segment - so SI
    call w16_dlgin              ;   names its trampoline %1_c, and %1 ends in
    DCALL %1                    ;   retf. The part is fetched again if it was
    ret                         ;   dropped while the call it waits on ran
section .w16dlg
%1:
%endmacro

; --- bss (SPEC.md 21 step 5: zeroed by the loader) ---------------------------
%assign W16B 0
%macro W16BSS 2                 ; after the parts standard's OP_BSS (os88parts.inc)
%1 equ os88_image_end + OP_BSS + W16B
%assign W16B W16B + (%2)
%endmacro
%include "win16/w16pm.inc"      ; the kern_mega arm's memory (124.31.3)
    W16BSS w16_win, 2           ; our window
    W16BSS w16_gsum, 2          ; GetFreeSpace's running sum (w16mem.inc)
    W16BSS w16_state, 1         ; W16S_*
    W16BSS w16_locked, 2        ; 1 = the callback that resumed holds the lock
                                ;   (a word: saved and put back whole)
    W16BSS w16_name, 14         ; the program's 8.3 name, NUL-terminated
    W16BSS w16_mname, 10        ; ...and its module name, the resident
                                ;   names' first (GetModuleHandle)
    W16BSS w16_dir, 2           ; ...the folder it is in
    W16BSS w16_vol, 1           ; ...and the volume
    W16BSS w16_l1, 48           ; the two lines the window shows
    W16BSS w16_l2, 48
    W16BSS w16_fseg, 2          ; the NE header and its tables, then every
                                ;   segment's relocations (SPEC.md 124.20.1;
                                ;   freed before the run)
    W16BSS w16_hpos, 2          ; ...the bytes of it in use
    W16BSS w16_htp, 2           ; ...and the paragraphs claimed
    W16BSS w16_rtoff, 2 * W16_MAXSEG    ; each segment's relocations in it
    W16BSS w16_cseg, 2          ; the cluster cache's claim (0 = none)
    W16BSS w16_csz, 2           ; ...its bytes
    W16BSS w16_cbase, 4         ; ...the file offset it holds
    W16BSS w16_clen, 2          ; ...and the bytes of it valid
    W16BSS w16_soff, 4          ; a segment's offset in the file
    W16BSS w16_hdr, 64          ; the MZ header, then the NE header
    W16BSS w16_pseg, 2          ; the program's ONE claim
    W16BSS w16_ne, 2            ; the NE header's offset in [w16_fseg]: 0
    W16BSS w16_nseg, 2          ; segments
    W16BSS w16_fend, 2          ; the NE tables' extent from the header, = the
                                ;   tables' last valid offset + 1: a task's own,
                                ;   which its later segment loads walk
                                ;   (SPEC.md 124.34.4.15)
    W16BSS w16_sbase, 2 * W16_MAXSEG    ; each segment's paragraph
    W16BSS w16_slen, 2 * W16_MAXSEG     ; ...and its size in bytes (0 = 64KB)
    W16BSS w16_dgroup, 2        ; DGROUP's paragraph, which is hInstance
    W16BSS w16_dgsize, 2        ; ...its size in bytes (0 = 64KB)
    W16BSS w16_lbase, 2         ; ...where its local heap starts: past the
                                ;   static data and the stack (SPEC.md 124.9)
    W16BSS w16_dgfull, 1        ; 1 = lay DGROUP out at 64KB (w16_layout)
    W16BSS w16_psp, 2           ; the PSP-shaped block's paragraph
    W16BSS w16_ptop, 2          ; the paragraph past the claim
    W16BSS w16_nmod, 2          ; the program's module-reference count
    W16BSS w16_modid, 2 * 16    ; ...each one's W16M_* (0xFF = not ours)
%ifdef PKG_MEGA
    W16BSS w16_lkmove, 1        ; 1: a locked block may move (124.31.3), for
                                ;   every program; 0 for a heap grow's call
%endif
    W16BSS w16_cpu186, 1        ; 1 = this CPU runs 186 code (SPEC.md 124.3)
    W16BSS w16_libs, W16_NLIB * W16L_SIZE ; the program's own libraries (124.23)
    W16BSS w16_lsave, W16_LDEPTH * W16_LSVSZ ; ...a module's loader state while
    W16BSS w16_ldep, 1          ;   a library it imports loads, and how deep
    W16BSS w16_lmsv, 6          ; LibMain's chain: the start BX, CX and ES
    W16BSS w16_lmi, 2           ; ...the record it is at
    W16BSS w16_winf, 2          ; WIN16's Windows directory's cluster and its
    W16BSS w16_sysf, 2          ;   system directory's: 0 = not yet walked to,
                                ;   0FFFFh none (w16l_gofold, SPEC.md 124.23.1.1)
    W16BSS w16_rfp, 2           ; the resources' file: 0 the program's, else
    W16BSS w16_rown, 2          ;   a library's, and its blocks' GH_OWNER bits
                                ;   (w16n_rset, SPEC.md 124.23.6)
    W16BSS w16_lltgt, 1         ; LoadLibrary's library, while its imports'
                                ;   LibMains run (w16k_llrun)
    W16BSS w16_lmdi, 2          ; the registers w16_lmtramp enters a library
    W16BSS w16_lmcx, 2          ;   with (SPEC.md 124.23.4)
    W16BSS w16_lmsi, 2
    W16BSS w16_lmes, 2
    W16BSS w16_lmds, 2
    W16BSS w16_lmfar, 4
    W16BSS w16_lname, 14        ; LoadLibrary's 8.3 name
    W16BSS w16_cmb, 2           ; the module block (SPEC.md 124.26.4), 0 = none:
                                ;   the NE tables at its 0, then the relocation
    W16BSS w16_crel, 2          ;   room at this offset,
    W16BSS w16_clive, 2         ;   the live table's paragraph,
    W16BSS w16_cthk, 2          ;   the thunks' paragraph (one an ordinal)
    W16BSS w16_cnseg, 2         ; ...the program's segments, and its ordinals,
    W16BSS w16_cnord, 2         ;   kept apart from a library's load
    W16BSS w16_cdo, 1           ; 1 = the program's own segments are being
                                ;   laid out or loaded: discardable ones count
    W16BSS w16_pone, 2          ; w16_prologs: only this segment's index * 2
                                ;   + 1 (0 = all)
    W16BSS w16_ldk, 2           ; part 5, kept for loading segments (124.26.3)
    W16BSS w16_lkv, 4           ; ...far-called through this (w16_ldcall)
%ifdef PKG_MEGA
    W16BSS w16_tsto, 2          ; the thunk store's claim, 0 none (w16load.inc,
    W16BSS w16_tspar, 2         ;   SPEC.md 124.26.14), and its paragraphs
%endif
    W16BSS w16_stop, 2          ; the top of the program's stack: the scan's end
    W16BSS w16_cbud, 2          ; the code's budget and its use, paragraphs
    W16BSS w16_cused, 2         ;   (SPEC.md 124.26.6)
    W16BSS w16_cnload, 2        ; segments loaded and discarded while the
    W16BSS w16_cndrop, 2        ;   program runs, counted (row win16write)
    W16BSS w16_thax, 2          ; AX and DX a thunk was entered with (124.26.2)
    W16BSS w16_thdx, 2
%ifdef PKG_MEGA
    W16BSS w16_npsel, 2         ; the not-present selector w16_npent was entered
                                ;   with, 0 = none (SPEC.md 124.26.12)
    W16BSS w16_nplod, 1         ; w16l_npload's: bit 0 = a #NP's segment is
                                ;   being loaded, bit 1 = on WIN16's own
                                ;   stack, so no code goes (w16l_nplow); bit
                                ;   2 = room for an arena (w16l_codeoldh)
    W16BSS w16_fsto, 2          ; the store segment w16l_segfill fills, index
                                ;   * 2 + 1, 0 none (SPEC.md 124.34.4.11)
%endif
%ifndef PKG_MEGA
    W16BSS w16_cbm, 2 * W16_MAXSEG      ; the census: each code segment's bitmap
    W16BSS w16_clast, 2 * W16_MAXSEG    ; ...and its last offset (w16cens.inc)
%endif
    ; --- the coroutine (w16core.inc) ---
    W16BSS w16_hss, 2           ; the UI task's SS (LOW_SEG) ...
    W16BSS w16_hsp, 2           ; ...and its SP at the resume
    W16BSS w16_hflags, 2        ; ...and its FLAGS, for the way back
    W16BSS w16_pss, 2           ; the program's SS:SP while it waits
    W16BSS w16_psp_, 2
    W16BSS w16_rax, 2           ; the register bank the epilogue loads
    W16BSS w16_rdx, 2
    W16BSS w16_rbx, 2
    W16BSS w16_rcx, 2
    W16BSS w16_res, 2
    W16BSS w16_rsi, 2           ; ...and SI/DI, written into the frame when
    W16BSS w16_rdi, 2           ;   [w16_rflags] says so (InitTask)
    W16BSS w16_rflags, 1
    W16BSS w16_pend, 1          ; 1 = the handler is waiting: yield
    W16BSS w16_nargb, 2         ; bytes the finishing call pops (-2: InitTask)
    W16BSS w16_idx, 2           ; the bind slot the gate is serving
    W16BSS w16_old21, 4         ; the vector int 21h had before the resume
    W16BSS w16_old2f, 4         ; ...and int 2Fh, the multiplex (124.2.1)
    W16BSS w16_cdvol, 1         ; the CD's volume + 1, 0 = none: 15xxh (124.33.3)
    W16BSS w16_go1, 1           ; 1 = the first run is the tick's (124.31.8)
    W16BSS w16_ldq, 1           ; 1 = the load's wake was deferred (124.31.8)
%ifdef PKG_MEGA
    W16BSS w16_old31, 4         ; ...and int 31h, DPMI's (124.31.6)
    W16BSS w16q_wins, 2 * W16Q_NWIN ; the selectors the program made (124.31.6)
    W16BSS w16q_dosb, 2 * W16Q_NDOS ; GlobalDOSAlloc's claims (124.31.3)
    W16BSS w16_i31ss, 2         ; ...the program's stack while it runs on
    W16BSS w16_i31sp, 2         ;   the UI task's
    W16BSS w16mm_bsel, 2         ; MMSYSTEM's mmio, one call at a time
    W16BSS w16mm_boff, 2         ;   (124.32.2): the program's end of a move,
    W16BSS w16mm_rem, 4          ;   what is left of it and what moved,
    W16BSS w16mm_done, 4
    W16BSS w16mm_ck4, 4          ;   the FOURCCs Descend looks for,
    W16BSS w16mm_ckt, 4
    W16BSS w16mm_lim, 4          ;   its parent's end (mmioOpen's name),
    W16BSS w16mm_ock, 4          ;   and the program's MMCKINFO
    W16BSS w16mm_last, 4        ; timeGetTime's last answer (124.32.1)
    W16BSS w16mm_wo, 2          ; the HWAVEOUT open, 0 none (124.32.3),
    W16BSS w16mm_wq, 2          ;   and 1 while a block of it is queued
    W16BSS w16mm_mci, 2         ; MCI's block, 0 none yet (124.32.4)
    W16BSS w16mm_wi, 2          ; the HWAVEIN open, 0 none (124.32.5)
    W16BSS w16mm_tev, 2         ; the calls' block, 0 none yet (124.32.6)
    W16BSS w16mm_mo, 2          ; the HMIDIOUT open, 0 none (124.32.7)
%endif
    W16BSS w16_vecs, 5 * 8      ; int 21h AH=25h's vectors: number, far ptr
    ; --- S16: the DOS (SPEC.md 124.21) ---
    W16BSS w16_dhseg, 2         ; the DOS's block, 0 = not fetched yet
    W16BSS w16_dhtmp, 2         ; ...while it is being made
%ifdef PKG_MEGA
    W16BSS w16_dhsel, 2         ; ...the arm: its data selector, for the
                                ;   forward on the program's stack
%endif
    W16BSS w16_dhwkb, 2         ; ...and its read window's KB, in the same block
    W16BSS w16_dhent, 4         ; the far entry: W16DH_I21 (or _INIT)
    W16BSS w16_i21ss, 2         ; the program's stack, across a fetch
    W16BSS w16_i21sp, 2
    W16BSS w16f_style, 2        ; OpenFile's wStyle
    W16BSS w16f_ofs, 4          ; ...its OFSTRUCT
    W16BSS w16f_num, 2          ; GetTempFileName: where the digits go
    W16BSS w16f_unq, 2          ; ...and the number
    W16BSS w16_dces, 2          ; the ES the DOS's last call answered
    W16BSS w16_xerr, 2          ; the DOS's last error, for AH=59h
    W16BSS w16f_ddl, 2          ; DlgDirList's wFiletype
    W16BSS w16f_spec, 2         ; ...the file part it searches with
    W16BSS w16f_odta, 4         ; ...the program's DTA, while it uses its own
    W16BSS w16f_dta, 44         ; ...which is this one
    W16BSS w16f_item, 144       ; ...and one item's text
    W16BSS w16f_name, 128       ; a name as the program gave it
    W16BSS w16f_path, 144       ; ...and as a full path
    W16BSS w16_exit, 1          ; AH=4Ch's AL
    W16BSS w16_mbtext, 64       ; MessageBox's text, one line, in OUR segment
    W16BSS w16_scratch, 16
    ; --- calls into the program (w16core.inc, SPEC.md 124.2.2) ---
    W16BSS w16_cbax, 2          ; the callee's answer, DX:AX
    W16BSS w16_cbdx, 2
    W16BSS w16_cbgo, 1          ; 1 = the gate enters the callee
    ; --- USER (w16user.inc, SPEC.md 124.8) ---
    W16BSS w16_inget, 1         ; 1 = waiting in GetMessage
    W16BSS w16_inpeek, 1        ; 1 = ...in a PeekMessage, for the wake
    W16BSS w16_mvcx, 2          ; MoveWindow's size and window
    W16BSS w16_mvcy, 2
    W16BSS w16_mvhwnd, 2
    W16BSS w16_inpaint, 1       ; 1 = resumed inside our W_PAINT
    W16BSS w16_ltook, 1         ; 1 = w16_lock took the gfx lock
    W16BSS w16_top, 1           ; the top-level window's slot + 1, 0 = none
    W16BSS w16_erase, 1
    W16BSS w16_take, 1
    W16BSS w16_titleptr, 2      ; what our title is when no alert is up
    W16BSS w16_mdimax, 1        ; 1 once an MDI child has been maximized: a top-level
                                ;   window's title may then carry its text (124.34.8)
    W16BSS w16_wtitle, 48       ; ...the program window's text
    W16BSS w16_namebuf, 16      ; a class name, folded
    W16BSS w16_cwargs, 2        ; CreateWindow's arguments, on its stack
    W16BSS w16_cwslot, 2
    W16BSS w16_clsseg, 2        ; the class block's segment, 0 = none yet
    W16BSS w16_clsend, 2        ;   ...its records' end, records x W16C_STRIDE
                                ;   (SPEC.md 124.25.18.1), and the one record
    W16BSS w16_ccb, W16C_STRIDE  ;   copied out of it, w16_clsget's
    W16BSS w16_cbi, 1           ;   ...and its index
    W16BSS w16_wnd, W16_MAXWND * W16W_SIZE
    W16BSS w16_q, W16_QLEN * MSG_SIZE
    W16BSS w16_qhead, 1
    W16BSS w16_qcount, 1
    W16BSS w16_quit, 1          ; 1 = PostQuitMessage was called
    W16BSS w16_quitcode, 2
    W16BSS w16_tmr, W16_MAXTMR * W16T_SIZE
    W16BSS w16_tproc, 4         ; the TimerProc DispatchMessage calls
    W16BSS w16_msg, MSG_SIZE    ; the message being delivered
    W16BSS w16_mx, 2            ; the last pointer position, screen
    W16BSS w16_my, 2
    W16BSS w16_kascii, W16_NSCAN    ; each scan code's last ASCII
    W16BSS w16_capture, 2
    W16BSS w16_car, 16          ; the caret (w16car.inc, SPEC.md 124.22.9)
    W16BSS w16_sbtrk, 2         ; a scroll bar's press (SPEC.md 124.22.1):
    W16BSS w16_sbbar, 1         ;   its window, 0 none; SB_HORZ or SB_VERT;
    W16BSS w16_sbcode, 1        ;   the SB_* it sends; the tick it repeats at;
    W16BSS w16_sbdue, 2         ;   the thumb's position as it is dragged and
    W16BSS w16_sbdpos, 2        ;   the press's offset inside the thumb
    W16BSS w16_sbgrab, 2
    W16BSS w16_sbg, 16          ; a bar's geometry, w16_sbgeom's (w16sb.inc)
    W16BSS w16_sm_hwnd, 2       ; the message being sent or posted
    W16BSS w16_sm_msg, 2
    W16BSS w16_sm_wp, 2
    W16BSS w16_sm_lp, 4
    W16BSS w16_dmg, 8           ; W_PAINT's damage, screen, inclusive
    ; --- GDI (w16gdi.inc) ---
    W16BSS w16_dcon, 1          ; 1 = a DC is open (w16_dcdep more under it)
    W16BSS w16_dctook, 1        ; 1 = the DC took the gfx lock
    W16BSS w16_dcclip, 1        ; 1 = ...and armed the kernel's clip
    W16BSS w16_dcpkd, 1         ; 1 = the open DC gave the lock and clip back
    W16BSS w16_dcre, 1          ;   while the program waited (SPEC.md 124.25.5)
    W16BSS w16_dcdep, 1         ; DCs open UNDER the current one (SPEC.md
    W16BSS w16_gcol, 1          ;   124.20.4: a GetDC inside a GetDC)
    W16BSS w16_objk, W16_NOBJ   ; each made object's W16K_*, 0 = free
    W16BSS w16_objc, W16_NOBJ   ; ...and its colour
    W16BSS w16_objw, W16_NOBJ   ; ...and a pen's width, 80h = PS_INSIDEFRAME
    W16BSS w16_lw, 1            ; the pen's width as a line is drawn
    W16BSS w16_lmaj, 1          ; ...and 1 = the line is x-major
    W16BSS w16_rwide, 1         ; RoundRect's pen width, when over one
    W16BSS w16_rrin2, W16_RRMAX ; ...the outer shape's insets for it,
    W16BSS w16_rro, 10          ;   its box (l, t, r, b) and ry, and the
    W16BSS w16_rri, 10          ;   inner one's (SPEC.md 124.25.7)
    ; --- one DC's state, saved whole when another opens over it ---
    W16BSS w16_dchide, 1        ; 1 = nothing of the window is visible
    W16BSS w16_dcpaint, 1
    W16BSS w16_dcwnd, 2
    W16BSS w16_ox, 2            ; the client's origin, screen
    W16BSS w16_oy, 2
    W16BSS w16_cl, 2            ; WIN16's clip, screen, inclusive
    W16BSS w16_ct, 2
    W16BSS w16_cr, 2
    W16BSS w16_cb, 2
    W16BSS w16_prc, 8           ; rcPaint, client
    W16BSS w16_pen, 2
    W16BSS w16_brush, 2
    W16BSS w16_font, 2
    W16BSS w16_curx, 2
    W16BSS w16_cury, 2
    W16BSS w16_rop, 1           ; SetROP2's mode
    W16BSS w16_tcol, 1          ; the text colour, and its COLORREF
    W16BSS w16_trgb, 4
    W16BSS w16_brgb, 4          ; SetBkColor's COLORREF (w16_tpap its colour)
    W16BSS w16_bkmode, 1        ; SetBkMode's
    W16BSS w16_tal, 1           ; SetTextAlign's
    W16BSS w16_tpap, 1          ; text's paper colour (w16_txtdraw)
    W16BSS w16_brorg, 4         ; SetBrushOrg's
    W16BSS w16_mm, 2            ; SetMapMode's, drawn as MM_TEXT (SPEC.md 124.22.13)
    W16BSS w16_vorg, 4          ; SetViewportOrg's: w16_ox/w16_oy moved by it
    W16BSS w16_wext, 4          ; SetWindowExt's, kept and answered
    W16BSS w16_vext, 4          ; SetViewportExt's, kept and answered
    W16BSS w16_worg, 4          ; SetWindowOrg's: w16_ox/w16_oy moved back by
    W16BSS w16_pfmode, 1        ; SetPolyFillMode's, kept (SPEC.md 124.23.9)
    W16BSS w16_sbmode, 1        ; SetStretchBltMode's, kept
    W16BSS w16_bcl, 2           ; the clip as the DC was made, which
    W16BSS w16_bct, 2           ;   SelectClipRgn cuts (SPEC.md 124.25.6)
    W16BSS w16_bcr, 2
    W16BSS w16_bcb, 2
                                ;   it, as MM_TEXT's scale is 1 (124.22.16)
W16_DCSZ equ os88_image_end + OP_BSS + W16B - w16_dchide
    W16BSS w16_dcstk, W16_DCMAX * W16_DCSZ ; the DCs open under it, innermost
                                ;   last
    W16BSS w16m_st, W16_NMDC * W16_DCSZ ; each memory DC's state (SPEC.md
                                ;   124.25.3)
    W16BSS w16_mdsave, W16_DCSZ ; ...the open DC's, while a memory DC's is
    W16BSS w16_mdslot, 2        ; ...that memory DC's slot
    W16BSS w16_mdsvon, 1        ; ...and [w16_dcon] before it
    W16BSS w16_odseg, 2         ; own DCs (SPEC.md 124.25.11): their records'
                                ;   block, 0 before the first
    W16BSS w16_odcur, 1         ; ...the open DC's slot + 1, 0 not an own DC
    W16BSS w16_odson, 1         ; ...1 = the shared DC is under it
    W16BSS w16_bph, 2           ; the hDC BeginPaint answers
    W16BSS w16_mtgt, 1          ; 1 = drawing goes into its bitmap
    W16BSS w16_mmono, 1         ; ...which is 1 = made 1bpp
    W16BSS w16_mbm, 2           ; ...the bitmap's slot * 2
    W16BSS w16_pgn, 2           ; Polygon's fill (w16sys.inc, SPEC.md
    W16BSS w16_pgp, 4           ;   124.25.4): the points, how many and where
    W16BSS w16_pgy, 2           ; ...the row, and the one after the last
    W16BSS w16_pgy1, 2
    W16BSS w16_pgxa, 2          ; ...the edge looked at
    W16BSS w16_pgya, 2
    W16BSS w16_pgxb, 2
    W16BSS w16_pgyb, 2
    W16BSS w16_pgdir, 1         ; ...its direction
    W16BSS w16_pgs, 2           ; ...the run's first column
    W16BSS w16_orgn, W16_NOBJ * 8 ; each region's rectangle (w16rgn.inc)
    W16BSS w16_gdstart, 2       ; GetDIBits': the first scan, how many
    W16BSS w16_gdnum, 2
    W16BSS w16_gdbits, 4        ; ...where they go
    W16BSS w16_gdslot, 2        ; ...the bitmap's slot * 2
    W16BSS w16_gdseg, 2         ; ...and the segment its row lies in
    W16BSS w16_gdstr, 2         ; ...a scan's bytes
    W16BSS w16_gdbpp, 1         ; ...and bits a pixel
    W16BSS w16_fsh, 1           ; FloodFill: 2, ExtFloodFill 0 (w16rgn.inc)
    W16BSS w16_fmode, 1         ; ExtFloodFill's: its type, the colour it
    W16BSS w16_fcol, 1          ;   reads, the brush's it paints
    W16BSS w16_ffill, 1
    W16BSS w16_fsp, 2           ; ...its stack's top, in w16_gbuf
    W16BSS w16_fy, 2            ; ...the run being filled
    W16BSS w16_fxl, 2
    W16BSS w16_fxr, 2
    W16BSS w16_fbm, 2           ; ...a memory DC's bitmap, slot * 2
    W16BSS w16_fbx, 2           ; ...the window's read-back (w16r_snap): the
    W16BSS w16_fby, 2           ;   device point at its 0, 0, its mask's
    W16BSS w16_fmseg, 2         ;   segment and bytes a row
    W16BSS w16_fstr, 2
    W16BSS w16_fwin, 1          ; ...1: there is one
    W16BSS w16m_x, 2            ; the bitmap primitives' scratch (w16bmp.inc)
    W16BSS w16m_n, 2
    W16BSS w16m_ink, 1
    W16BSS w16m_pap, 1
%ifndef W16_TRN                    ; the trace ring's entries, a power of two:
%ifdef PKG_MEGA                    ;   what each arm holds with room to spare
W16_TRN equ 64                     ;   (SPEC.md 124.17.4): kern_mega's is
%else                              ;   APP_MAX_SIZE's leftover, the real-mode
W16_TRN equ 256                    ;   arm's its one data segment. Raise it
%endif                             ;   with W16DEFS='-DW16_TRACE -DW16_TRN=n'
%endif                             ;   while the build still packs
%ifdef W16_TRACE                   ; a debugging knob: the last W16_TRN gate
    W16BSS w16_trn, 2           ;   calls, each as its BIND SLOT, and int 21h
    W16BSS w16_trc, 2 * W16_TRN ;   calls as 80h:AH, which tools/w16trace.py
%endif                             ;   names from w16_bind (SPEC.md 124.17.4)
    W16BSS w16_ckhm, 2          ; int 21h 2Ch's anchor: the kernel's hour:minute
    W16BSS w16_cks, 1           ; ...second
    W16BSS w16_ckt, 2           ; ...and the BIOS tick it was seen at
    W16BSS w16_rgb, 4
    W16BSS w16_lx1, 2
    W16BSS w16_ly1, 2
    W16BSS w16_ldx, 2
    W16BSS w16_ldy, 2
    W16BSS w16_lsx, 2
    W16BSS w16_lsy, 2
    W16BSS w16_npts, 2
    W16BSS w16_pts, W16_NPTS * 4
    W16BSS w16_rl, 2
    W16BSS w16_rt, 2
    W16BSS w16_rr, 2
    W16BSS w16_rb, 2
    W16BSS w16_tx, 2
    W16BSS w16_ty, 2
    W16BSS w16_txt, W16_TXTMAX + 2
    W16BSS w16_tt, 22           ; TabbedTextOut's walk (w16acc.inc): the
                                ;   string, the count left, the pen, the
                                ;   tab origin, the default stop, the stops,
                                ;   their count and whether it draws
    ; --- S4: the display, the face, text, RoundRect, DIBs ---
    W16BSS w16_disp, 1          ; the window's VID_* kind (VESA reads as VGA)
    W16BSS w16_mono, 1          ; 1 = a 1bpp display
    W16BSS w16_scrw, 2          ; ...its size
    W16BSS w16_scrh, 2
    W16BSS w16_capn, 2          ; SM_CYCAPTION - 1: what CreateWindow takes off
    W16BSS w16_home, 2          ; the folder WIN16.O88 is in, and its volume
    W16BSS w16_homev, 1
    W16BSS w16_face, 2          ; the CURRENT face's segment, 0 = none: the
                                ;   System font's, or the dialog face's while
                                ;   a control of a DS_SETFONT dialog runs
    W16BSS w16_sface, 2         ; the System font's (the part's start), and
    W16BSS w16_dface, 2         ;   the dialog face after it (124.22.17)
    W16BSS w16_rface, 2         ;   the regular dialog face after that, and
    W16BSS w16_cface, 2         ;   Courier after it (124.34.9), and
    W16BSS w16_tface, 2         ;   Terminal (124.35.2): the four are
                                ;   W16_HFDLG, W16_HFDLR, W16_HFCOU, W16_HFTRM's
    W16BSS w16d_dfon, 1         ; 1 while a DS_SETFONT dialog is made
    W16BSS w16_thalf, 1         ; 1: text's ink halved on 1bpp (grey text)
    W16BSS w16d_dfsv, 2         ; ...and the face before it
    W16BSS w16_fpart, 1         ; ...1 = its block is in the heap
    W16BSS w16_tn, 2            ; TextOut's characters
    W16BSS w16_tnb, 2           ; ...the band's bytes a row
    W16BSS w16_tb0, 2           ; ...the screen x of its bit 0
    W16BSS w16_r0, 2            ; ...the glyph rows drawn
    W16BSS w16_r1, 2
    W16BSS w16_gbpr, 2          ; ...a glyph's bytes a row (the word's high
                                ;   byte stays 0)
    W16BSS w16_son, 1           ; w16_span's growing rectangle: 1 = one is
    W16BSS w16_sx1, 2           ;   open, and its corners
    W16BSS w16_sx2, 2
    W16BSS w16_sy1, 2
    W16BSS w16_sy2, 2
    W16BSS w16_rrx, 2           ; RoundRect's radii, its pen, its insets
    W16BSS w16_rry, 2
    W16BSS w16_rpen, 1
    W16BSS w16_rrin, W16_RRMAX
    W16BSS w16_dres, 2          ; SetDIBitsToDevice: the rows drawn
    W16BSS w16_dwid, 2          ; ...the DIB's width, height, depth, palette
    W16BSS w16_dhgt, 2          ;   entry size and row stride
    W16BSS w16_dbpp, 1
    W16BSS w16_dpal, 2
    W16BSS w16_dpalc, 2         ; ...DIB_PAL_COLORS: the palette's block, or 0
    W16BSS w16_pals, 2 * W16_NPAL ; each made palette's fixed block, 0 = free
    W16BSS w16_selpal, 2        ; the palette SelectPalette chose, or 0
    W16BSS w16_dstride, 2
    W16BSS w16_dx0, 2           ; ...the destination's top left, screen
    W16BSS w16_dy0, 2
    W16BSS w16_dsx, 2           ; ...the source column at its left, and row
    W16BSS w16_dtop, 2          ;   at its top (bottom up)
    W16BSS w16_dstart, 2        ; ...the rows lpBits holds
    W16BSS w16_dlines, 2
    W16BSS w16_dbits, 4
    W16BSS w16_dvw, 2           ; ...the visible width, its 4bpp bytes, the
    W16BSS w16_d4s, 2           ;   rows a block holds and the block's top
    W16BSS w16_dband, 2
    W16BSS w16_dby, 2
    W16BSS w16_dmap, 16         ; ...its palette, as os8088 colours
    W16BSS w16_gbuf, W16_GBUF
    ; --- S5: ending, memory, resources, menus ---
    W16BSS w16_nmiss, 2         ; the missing imports bound (SPEC.md 124.12)
    W16BSS w16_missi, 2         ; ...the one called
    W16BSS w16_endmsg, 1        ; 1 = it ended with [w16_l1]/[w16_l2] to show
%ifdef W16_MSTO
    W16BSS w16_mtxs, 2          ; the names' block of the store (124.34.1.8)
%else
    W16BSS w16_mtxt, W16_NMISS * W16_MTXT
%endif
    W16BSS w16_heap, 2          ; ne_heap: InitTask's local heap
    W16BSS w16_arena, 2 * W16_NARENA    ; the global heap (w16mem.inc)
    W16BSS w16_arenae, 2 * W16_NARENA
    W16BSS w16_ghseg, 2 * W16_NGH
    W16BSS w16_ghf, 2 * W16_NGH
%ifndef PKG_MEGA
    W16BSS w16_ghage, 2 * W16_NGH ; a moveable handle's last use (w16_gtouch)
%else
    W16BSS w16_ghasel, 2        ; ...the arm's: a selector to that table in
%endif                          ;   the store's header, 0 none (124.34.1.1)
    W16BSS w16_gclock, 2        ; ...counted in uses
    W16BSS w16_gnproc, 4        ; GlobalNotify's procedure, or 0 (w16sys.inc)
    W16BSS w16_envp, 2          ; GetDOSEnvironment's block, the task's own
                                ;   (w16_ctxtab): its data paragraph (124.25.21)
    W16BSS w16_gflg, 1
    W16BSS w16_gdisc, 1
    W16BSS w16_gnp, 2
    W16BSS w16_gold, 2
    W16BSS w16_lflg, 1
    W16BSS w16_lh, 2
    W16BSS w16_clus, 2          ; the program's volume's cluster, bytes
    W16BSS w16_rtab, 2          ; the kept resource table (w16res.inc)
    W16BSS w16_rtlen, 2
    W16BSS w16_rtk, 2           ; FindResource's keys and strings
    W16BSS w16_rnk, 2
    W16BSS w16_rtyp, 4          ; ...the strings', far (w16_rkey)
    W16BSS w16_rnam, 4
    W16BSS w16_rlen, 2          ; w16_rread's resource and span
    W16BSS w16_rpre, 2
    W16BSS w16_roff, 4
    W16BSS w16_rspanb, 4
    W16BSS w16_rh, 2
    W16BSS w16_rdat, 2
    W16BSS w16_rback, 2
    W16BSS w16_rbackv, 1
    W16BSS w16_rdst, 4          ; LoadString's buffer, its size, its ID
    W16BSS w16_rmax, 2
    W16BSS w16_rsid, 2
    ; --- S5: menus and accelerators (w16menu.inc) ---
    W16BSS w16_mseg, 2          ; the USER heap's segment (the arm: its selector), and its handle
    W16BSS w16_mhh, 2
    W16BSS w16_mstr, 4          ; an item's string, far
    W16BSS w16_mtp, 2           ; a template being parsed
    W16BSS w16_mtps, 2
    W16BSS w16_mlab, W16_MLAB + 2   ; an item's label, prepared
    W16BSS w16_mlabn, 2
    W16BSS w16_macc, W16_MACC + 2   ; ...its accelerator text
    W16BSS w16_maccn, 2
    W16BSS w16_mmn, 1           ; ...its mnemonic's index, and the letter
    W16BSS w16_mmch, 1
    W16BSS w16_mhelp, 1
    W16BSS w16_mslm, 2          ; the item WM_MENUSELECT last named: its menu,
    W16BSS w16_mshk, 1          ; the hook was called: the send is next
    W16BSS w16_msw, 2           ; the pending message's wParam, lParam
    W16BSS w16_msl, 4
    W16BSS w16_msli, 1          ;   its index + 1 (0: none)
    W16BSS w16_mpn, 1           ; the WM_PAINTs this selection pumped
    W16BSS w16_mosw, 2          ; the popups' os8088 window, 0: w16_win's
    W16BSS w16_maccr, 1         ; ...its accelerator is right-aligned ('\a')
    W16BSS w16_mlw, 2           ; layout: the width, a line's height
    W16BSS w16_mlh, 2
    W16BSS w16_msys, 2          ; GetSystemMenu's
    W16BSS w16_mclip, 1         ; w16_mgon: the clip armed, the lock taken
    W16BSS w16_mtook, 1
    W16BSS w16_mcx0, 2          ; ...the content's origin
    W16BSS w16_mcy0, 2
    W16BSS w16_mbh, 2           ; the band's rows, ink and paper
    W16BSS w16_mink, 1
    W16BSS w16_mpap, 1
    W16BSS w16_mbfb, 2
    W16BSS w16_mblb, 2
    W16BSS w16_mpidx, 1         ; w16_mpitem's item, the selection, places
    W16BSS w16_mpsel, 1
    W16BSS w16_mpcl, 2
    W16BSS w16_mpct, 2
    W16BSS w16_mx0, 2           ; a popup's frame on the screen
    W16BSS w16_my0, 2
    W16BSS w16_mx1, 2
    W16BSS w16_my1, 2
    W16BSS w16_mrec, 2
    W16BSS w16_mpl, W16_MDEPTH * MP_SIZE    ; the open popups
    W16BSS w16_mlev, 1          ; ...how many
    W16BSS w16_mtrk, 1          ; 1 = the menu loop runs
    W16BSS w16_mkbd, 1          ; ...entered from the keyboard, with this
    W16BSS w16_mkch, 1
    W16BSS w16_mbsel, 1         ; ...the title selected, 0FFh none
    W16BSS w16_mstale, 1        ; ...a W_PAINT came: the banks are stale
    W16BSS w16_meat, 1          ; 1 = this press is the menu's
    W16BSS w16_inwp, 1          ; 1 = inside w16_ppaint
    W16BSS w16_mhbar, 2         ; ...the bar, the window
    W16BSS w16_mhwnd, 2
    W16BSS w16_midx, 2          ; ...the DefWindowProc it waits in
    W16BSS w16_mnargb, 2
    W16BSS w16_mpsp, 2
    W16BSS w16_mnmenu, 2        ; the popup to open next, its place, where
    W16BSS w16_mnpos, 2
    W16BSS w16_mnx, 2
    W16BSS w16_mny, 2
    W16BSS w16_mptx, 2          ; the press that began it, screen
    W16BSS w16_mpty, 2
    W16BSS w16_mhl, 1           ; w16_mhit's
    W16BSS w16_mhx, 2
    W16BSS w16_mhy, 2
    W16BSS w16_ahwnd, 2         ; TranslateAccelerator's
    W16BSS w16_aacc, 2
    W16BSS w16_acmd, 2
    W16BSS w16_asub, 2
    W16BSS w16_apos, 2
    W16BSS w16_arec, 2
    W16BSS w16_ahm, 2
    W16BSS w16_kmods, W16_NSCAN ; each scan code's shift state when pressed
    W16BSS w16_ksync, 1         ; the key message last read: its w16_kmods
    W16BSS w16_closeq, 1        ; 1 = a WM_CLOSE of ours is not taken yet
    W16BSS w16_ctop, 2          ; w16_ppaint: the client's top, screen
    ; --- S6: the dialog part (w16dlg.inc, SPEC.md 124.13) ---
    W16BSS w16_dseg, 2          ; its segment, 0 = not fetched
    ; --- S9: floating point (w16x87.inc, SPEC.md 124.5) ---
    W16BSS w16_fpm, 1           ; W16FP_*: none, the emulator, the coprocessor
    W16BSS w16_nfix, 2          ; pass 0: OS fixups and __FPMATH imports
    W16BSS w16_fpseg, 2         ; the emulator part's segment, 0 = not here
%ifdef PKG_MEGA
    W16BSS w16x_fcs, 2          ; ...the arm: its copy's code selector
%endif
    W16BSS w16x_new, 40         ; its ten vectors, int 34h..3Dh
    W16BSS w16x_old, 44         ; the machine's 34h..3Dh and 2
    W16BSS w16x_hand, 4         ; the runtime's handler (__FPMATH 3), native
    W16BSS w16x_q, 1            ; a code int 2 kept for int 3Dh
    W16BSS w16x_kept, 2         ; __FPMATH 8's exceptions
    W16BSS w16x_ref, 2          ; __FPMATH 0/2's count
    W16BSS w16x_sw, 2           ; the coprocessor's words, read
    W16BSS w16x_cw, 2
    W16BSS w16x_cw2, 2
    W16BSS w16x_env, 14         ; fnstenv's, and fistp's dword
    W16BSS w16d_menu, 4         ; a dialog template's menu (w16d_ownwin)
    W16BSS w16_clpopen, 1       ; the clipboard: open (SPEC.md 124.16.1)
    W16BSS w16_clpown, 2        ; ...by this window
    W16BSS w16_clph, 2          ; ...GetClipboardData's block, which it owns
    W16BSS w16_scase, 1         ; lstrcmp: 1 case decides a tie
    W16BSS w16_cursor, 2        ; SetCursor's, answered by the next
    W16BSS w16_curcnt, 2        ; ShowCursor's count
    W16BSS w16_pfv, 4           ; DCALL's vector: a routine in it, its segment
    W16BSS w16_ibv, 4           ; ICALL's: w16_ibgate and our CS
    W16BSS w16_ifn, 2           ; ...and the image routine w16_ibgate calls
    W16BSS w16_lbv, 4           ; LCALL's: w16_lbgate and the library part's
    W16BSS w16_lfn, 2           ;   segment, and the routine it calls
    W16BSS w16_sseg, 2          ; the system-library part's segment, 0 = not
    W16BSS w16_sbv, 4           ;   fetched; SCALL's vector (w16s_gate) and
    W16BSS w16_sfn, 2           ;   the routine it calls (SPEC.md 124.24.1)
    W16BSS w16_tseg, 2          ; the task part's, in the same layout - the
    W16BSS w16_tbv, 4           ;   segment, TCALL's vector (w16k_gate) and
    W16BSS w16_tfn, 2           ;   the routine (SPEC.md 124.28.13)
    W16BSS w16_xseg, 2          ; the rare part's, the same layout again: the
    W16BSS w16_xbv, 4           ;   three blocks are 8 bytes apart, which
    W16BSS w16_xfn, 2           ;   w16_ptin and the dispatch rely on (124.25.16)
    W16BSS w16_cderr, 2         ; CommDlgExtendedError's answer (124.24.3)
    W16BSS w16_ofnwin, 2        ; the file dialog a GetOpenFileName waits on,
                                ;   0 = none (SPEC.md 124.24.2)
    W16BSS w16_chst, 4          ; the CHOOSEFONT or CHOOSECOLOR a dialog fills
    W16BSS w16_chk, 1           ;   ...and which: 0 font, 1 colour (124.24.4)
    W16BSS w16_shdoc, 16        ; a ShellExecute's document, posted to the
    W16BSS w16_shq, 1           ;   wake (OSAPI_PKG_START's locator), and 1
                                ;   while one waits (SPEC.md 124.24.10)
    ; --- S14: the bind table (SPEC.md 124.19.1) ---
    W16BSS w16_nbind, 2         ; slots given out
    W16BSS w16_cbview, 2        ; SetClipboardViewer's window, 0 none
    W16BSS w16_cbnow, 18        ; os8088's clipboard: its length, first 16 bytes
    W16BSS w16_cbseen, 18       ; ...as the viewer was last told it
    W16BSS w16_bmi, 12          ; CreateBitmapIndirect's BITMAP, as CreateBitmap's args
    W16BSS w16_cbchg, 1         ; ...the clipboard changed since it was opened
    W16BSS w16_pnslot, 2 * W16_NPNMAX ; ...GetProcAddress's names', 0 none yet
    W16BSS w16_bind, W16B_SIZE * W16_NBIND
    ; --- S6: the window tree (w16wnd.inc, SPEC.md 124.8) ---
    W16BSS w16_focus, 2         ; the window with the keyboard focus, 0 none
    ; --- S17: focus notifications sent from SetFocus (SPEC.md 124.22.6),
    ; and the focus and enable messages for a program's procedure (124.25.20)
    W16BSS w16_nfdefer, 1       ; 1: inside a program's SetFocus/EnableWindow
    W16BSS w16_nfn, 1           ; the messages it raised
    W16BSS w16_nfi, 1           ; ...and the next one to send
    W16BSS w16_nfq, W16_NFSZ * W16_NFMAX ; each [w16_sm_*] as it was queued
    ; --- S17: SaveDC's states (SPEC.md 124.22.11) ---
    W16BSS w16_svn, 1           ; how many are saved
    W16BSS w16_svdc, W16_SVMAX * W16_DCSZ
    ; --- w16draw.inc (SPEC.md 124.20.4) ---
    W16BSS w16_dtr, 8           ; DrawText's rectangle (IntersectRect's,
                                ;   FrameRect's scratch too)
    W16BSS w16_dtfmt, 2         ; ...its DT_* flags
    W16BSS w16_dtn, 2           ; ...the characters kept
    W16BSS w16_dth, 2           ; ...the height drawn so far
    W16BSS w16_dtw, 2           ; ...the widest line
    W16BSS w16_dtfh, 2          ; ...the font's height
    W16BSS w16_dty, 2           ; ...the next line's y, client
    W16BSS w16_dtclip, 8        ; ...the DC's clip, banked
    W16BSS w16_dtdraw, 1        ; ...1 = drawing, not DT_CALCRECT
    W16BSS w16_dtc, 2           ; ...one character measured
    W16BSS w16_dtbuf, W16_DTMAX + 1     ; ...the string, its prefixes out
    W16BSS w16_ddx, 2           ; LineDDA's point
    W16BSS w16_ddy, 2
    W16BSS w16_ddxa, 2          ; ...its steps, +1 or -1
    W16BSS w16_ddya, 2
    W16BSS w16_dderr, 2         ; ...Bresenham's error and its two adds
    W16BSS w16_ddea, 2
    W16BSS w16_ddeb, 2
    W16BSS w16_ddcnt, 2         ; ...the points still to call
    W16BSS w16_ddmaj, 1         ; ...1 = x is the major axis
    W16BSS w16_ddfn, 4          ; ...the callback
    W16BSS w16_ddat, 4          ; ...and its lpData
    W16BSS w16_kl, 2            ; w16_wclip's answer, screen, inclusive
    W16BSS w16_kt, 2
    W16BSS w16_kr, 2
    W16BSS w16_kb, 2
    W16BSS w16_hx, 2            ; w16_hittest's point, and the level's
    W16BSS w16_hy, 2            ;   client origin and HWND
    W16BSS w16_hox, 2
    W16BSS w16_hoy, 2
    W16BSS w16_hpar, 2
    W16BSS w16_ivb, 2           ; w16_invaltree's child border
    W16BSS w16_fdx, 2           ; os8088's frame round a content box
    W16BSS w16_fdy, 2
    W16BSS w16_fox, 2
    W16BSS w16_foy, 2
    W16BSS w16_nwx, 2           ; w16_newosw's client, screen
    W16BSS w16_nwy, 2
    W16BSS w16_nwcx, 2
    W16BSS w16_nwcy, 2
    W16BSS w16_otpl, WT_SIZE    ; ...and its os8088 window template
    W16BSS w16_ttab, W16_MAXTOP * W16_TTLSZ ; second windows' titles
    W16BSS w16_pfosw, 2         ; the os8088 window being painted (w16_ppaint)
    W16BSS w16_inmodal, 1       ; the innermost modal dialog's slot + 1
    W16BSS w16_sysm, 1          ; nonzero: a system-modal box may be up (124.34.6)
    W16BSS w16_seq, 2           ; the next window's W16W_SEQ
    W16BSS w16_mdion, 1         ; 1 = an MDICLIENT was made (SPEC.md 124.27)
    W16BSS w16i_aold, 2         ; MDI activation's chain: the child leaving,
    W16BSS w16i_acli, 2         ;   and the client (w16mdi.inc)
    W16BSS w16_inprog, 1        ; 1 = between a resume and its return
    ; --- the dialog part's (w16dlg.inc): it has no bss of its own
    W16BSS w16d_sbuf, W16D_SBUF ; a control's text, as drawn
    W16BSS w16d_pbuf, 32        ; a picture, copied into our segment
    W16BSS w16d_nbuf, W16D_NBUF ; SetDlgItemInt's / GetDlgItemInt's digits
    W16BSS w16d_func, 4         ; the dialog being made: its procedure
    W16BSS w16d_param, 4        ;   ...WM_INITDIALOG's lParam
    W16BSS w16d_dsty, 4         ;   ...its style
    W16BSS w16d_cls, 4          ;   ...its class, far
    W16BSS w16d_ul, 2
    W16BSS w16d_mcnt, 2
    W16BSS w16d_mcw, 2
    W16BSS w16d_ulx, 2
    W16BSS w16d_n, 2
    W16BSS w16d_sty, 2
    W16BSS w16d_l, 2
    W16BSS w16d_t, 2
    W16BSS w16d_r, 2
    W16BSS w16d_b, 2
    W16BSS w16d_w, 2
    W16BSS w16d_h, 2
    W16BSS w16d_rec, 2
    W16BSS w16d_il, 2
    W16BSS w16d_it, 2
    W16BSS w16d_ir, 2
    W16BSS w16d_ib, 2
    W16BSS w16d_lb, 2
    W16BSS w16d_sh, 2
    W16BSS w16d_pic, 2
    W16BSS w16d_bh, 2
    W16BSS w16d_by, 2
    W16BSS w16d_bxx, 2
    W16BSS w16d_e0, 2
    W16BSS w16d_e1, 2
    W16BSS w16d_bar, 1          ; w16sb.inc's: the bar being drawn, whether
    W16BSS w16d_sbonly, 1       ;   only its thumb moved, the window's
    W16BSS w16d_wl, 2           ;   rectangle on the screen
    W16BSS w16d_wt, 2
    W16BSS w16d_wr, 2
    W16BSS w16d_wb, 2
    W16BSS w16e_wtab, 256       ; w16edml.inc's: the System font's advances,
    W16BSS w16e_wface, 2        ;   the face they are of, a tab stop, a row,
    W16BSS w16e_tabw, 2         ;   the text's offset in its segment
    W16BSS w16e_rowh, 2
    W16BSS w16e_base, 2
    W16BSS w16e_ww, 2           ; ...word wrap's width, 0 none (124.22.3)
    W16BSS w16e_lst, 2          ; ...w16e_wline's line
    W16BSS w16e_y, 2            ; ...painting: the line's top, the selection
    W16BSS w16e_s0, 2           ;   shown, the line's start and end, the
    W16BSS w16e_s1, 2           ;   view's left, the pen, the next box's left
    W16BSS w16e_ls, 2           ;   and whether the run is selected
    W16BSS w16e_le, 2
    W16BSS w16e_xo, 2
    W16BSS w16e_x, 2
    W16BSS w16e_bx0, 2
    W16BSS w16e_rsel, 1
    W16BSS w16e_ext, 1          ; ...the caret carries the selection
    W16BSS w16e_noundo, 1       ; ...w16e_repl: keep no step; a typed key
    W16BSS w16e_typing, 1
    W16BSS w16e_src, 4          ;   what goes in, and how much
    W16BSS w16e_cnt, 2
    W16BSS w16e_a, 2            ;   the selection it replaces
    W16BSS w16e_b, 2
    W16BSS w16e_nlen, 2         ;   the length after it
    W16BSS w16e_als, 2          ;   the first changed line's start and index
    W16BSS w16e_aln, 2
    W16BSS w16e_dlf, 2          ;   the line feeds that went and came
    W16BSS w16e_ilf, 2
    W16BSS w16e_ch, 2           ; ...a typed character, or CR LF
    W16BSS w16e_ublk, 2         ; ...EM_UNDO's step, taken off the record
    W16BSS w16_srl, 2           ; ScrollWindow's rectangle, client
    W16BSS w16_srt, 2
    W16BSS w16_srr, 2
    W16BSS w16_srb, 2
    W16BSS w16d_hdlg, 2
    W16BSS w16d_frec, 2
    W16BSS w16d_code, 2
    W16BSS w16d_mch, 2
    W16BSS w16d_dlg, 2
    W16BSS w16d_tseg, 2
    W16BSS w16d_tp, 2
    W16BSS w16d_rent, 2
    W16BSS w16d_par, 2
    W16BSS w16d_modal, 2
    W16BSS w16d_cnt, 2
    W16BSS w16d_tabq, 2
    W16BSS w16d_mbt, 2
    W16BSS w16d_mbk, 2
    W16BSS w16d_mbn, 2
    W16BSS w16d_mbrw, 2
    W16BSS w16d_mbd, 2
    W16BSS w16d_mbh, 2
    W16BSS w16d_mtw, 2
    W16BSS w16d_mtl, 2
    W16BSS w16d_mth, 2
    W16BSS w16d_icon, 2         ; an SS_ICON static's icon, or a message
                                ;   box's (SPEC.md 124.18.4); 0 none
    W16BSS w16d_tx, 2           ; a message box's text: where it starts
    W16BSS w16d_ty, 2
    W16BSS w16d_mby, 2          ; ...and its buttons' top
%assign W16CWA W16B
    W16BSS w16_cwkind, 1        ; w16_mkwnd's arguments (SPEC.md 124.8)
    W16BSS w16_cwcls, 1
    W16BSS w16_cwproc, 4
    W16BSS w16_cwhbr, 2
    W16BSS w16_cwstyle, 4
    W16BSS w16_cwx, 2
    W16BSS w16_cwy, 2
    W16BSS w16_cwcx, 2
    W16BSS w16_cwcy, 2
    W16BSS w16_cwpar, 2
    W16BSS w16_cwid, 2
    W16BSS w16_cwtext, 4
%assign W16_CWSZ W16B - W16CWA  ; [w16_cwkind] to here: w16combo.inc copies it
    W16BSS w16_odq, 64      ; w16combo.inc's (SPEC.md 124.22.14):
    W16BSS w16_odn, 1           ;   owner-drawn items owed, and how many
    W16BSS w16_odctx, 1         ; ...the one being sent: who asked,
    W16BSS w16_odact, 1         ;   its action, state and CtlType, its
    W16BSS w16_odst, 1          ;   item, rcItem, data, owner, ID and HWND
    W16BSS w16_odtype, 1
    W16BSS w16_odi, 2
    W16BSS w16_odrc, 8
    W16BSS w16_oddata, 4
    W16BSS w16_odown, 2
    W16BSS w16_odid, 2
    W16BSS w16_odhw, 2
    W16BSS w16_cbdl, 2          ; a dropped combo box list's HWND, 0 none,
    W16BSS w16_cbdr, 8          ;   and its rectangle on the screen
    W16BSS w16_widx, 2          ; the import waiting in Get/PeekMessage
    W16BSS w16_mirec, 2         ; WM_MEASUREITEM's control, and its item
    W16BSS w16_mii, 2
    W16BSS w16d_cwsv, W16_CWSZ  ; a combo box's caller's [w16_cw*]
    W16BSS w16_hooks, 24        ; W16_HKMAX hooks: a type, its procedure
    W16BSS w16_hkord, 8         ;   when each was set, the last in front
    W16BSS w16_hkseq, 2
    W16BSS w16_mvx, 2           ; MoveWindow's place, and SWP_NOSIZE/NOMOVE
    W16BSS w16_mvy, 2
    W16BSS w16_mvfl, 1
    W16BSS w16_bmpp, 2          ; w16_bmp's picture
    W16BSS w16_bxl, 2           ; w16_tbox's box, screen, inclusive
    W16BSS w16_bxt, 2
    W16BSS w16_bxr, 2
    W16BSS w16_bxb, 2
    ; --- profiles (SPEC.md 124.14, w16prof.inc) ---------------------------------
    W16BSS w16pf_tab, 104       ; W16PF_N rows of W16PF_SZ (4 x 26)
    W16BSS w16pf_clock, 1       ; the use stamp's clock
    W16BSS w16pf_row, 2         ; the row being worked on
    W16BSS w16pf_end, 2         ;   and its length
    W16BSS w16pf_nm, 13         ; the file's 8.3 name, zero-filled
    W16BSS w16pf_path, 1        ;   1 = it was named with a drive or folder
    W16BSS w16pf_app, 256       ; the section, the key and the value, as the
    W16BSS w16pf_key, 256       ;   program passed them (W16PF_STR)
    W16BSS w16pf_val, 256
    W16BSS w16pf_ins, 784       ; text being composed for the file
    W16BSS w16pf_def, 2         ; GetProfileInt's default
    W16BSS w16pf_fr, 2          ; the frame (a far pointer: these two stay
    W16BSS w16pf_frs, 2         ;   together)
    W16BSS w16pf_dst, 4         ; the program's buffer
    W16BSS w16pf_dn, 2          ;   its size
    W16BSS w16pf_cnt, 2         ;   bytes written to it
    W16BSS w16pf_cut, 1         ;   1 = a list was cut
    W16BSS w16pf_nokey, 1       ; the write's NULLs
    W16BSS w16pf_noval, 1
    W16BSS w16pf_hdrp, 2        ; the section found: its header line, its
    W16BSS w16pf_body, 2        ;   first line, its end and where a new key
    W16BSS w16pf_send, 2        ;   goes
    W16BSS w16pf_last, 2
    W16BSS w16pf_kln, 2         ; the key line found: its start, the key,
    W16BSS w16pf_ks, 2          ;   the key's end, the value, the text's end
    W16BSS w16pf_ke, 2          ;   and the next line
    W16BSS w16pf_kend, 2
    W16BSS w16pf_vs, 2
    W16BSS w16pf_ve, 2
    W16BSS w16pf_lend, 2
    W16BSS w16pf_lnx, 2
    W16BSS w16pf_sp, 2          ; a splice: where, deleted, inserted
    W16BSS w16pf_sd, 2
    W16BSS w16pf_si, 2
    W16BSS w16pf_kb, 2          ;   and a grown claim's KB
    W16BSS w16pf_cs, 2          ; w16pf_cpy's copy, for w16pf_strim
    ; --- wsprintf (w16fmt.inc) ----------------------------------------------
    W16BSS w16w_out, 4          ; the output, the format and the arguments:
    W16BSS w16w_fmt, 4          ;   far pointers that move as they are used
    W16BSS w16w_arg, 4
    W16BSS w16w_sp, 4           ; a %s argument
    W16BSS w16w_cnt, 2          ; characters written
    W16BSS w16w_wid, 2          ; the field: its width, its precision
    W16BSS w16w_prec, 2         ;   (FFFFh = none) and its text's length
    W16BSS w16w_n, 2
    W16BSS w16w_base, 2         ; 10 or 16
    W16BSS w16w_left, 1         ; the flags: '-', '#', 'l', the pad
    W16BSS w16w_alt, 1
    W16BSS w16w_long, 1
    W16BSS w16w_pad, 1
    W16BSS w16w_neg, 1          ; 1 = a signed type, and 1 = it is below 0
    W16BSS w16w_minus, 1
    W16BSS w16w_hexa, 1         ; 'a' - 10 or 'A' - 10
    W16BSS w16w_tch, 1          ; the type's letter
    W16BSS w16w_buf, 12         ; a number's digits, built backwards
    ; --- SOUND (w16snd.inc, SPEC.md 124.15.1)
    W16BSS w16s_q, W16S_QN * W16S_QE    ; the queue: Hz, sounding units, units
    W16BSS w16s_qh, 2           ; ...its head, tail and count
    W16BSS w16s_qt, 2
    W16BSS w16s_qn, 2
    W16BSS w16s_due, 2          ; the tick the next note starts at
    W16BSS w16s_frac, 2         ; ...and the 1/2000 of a tick carried
    W16BSS w16s_until, 2        ; the tick our last tone ends at
    W16BSS w16s_rnd, 2          ; 1000 or 2000: w16s_tick's rounding
    W16BSS w16s_on, 1           ; OpenSound has it
    W16BSS w16s_play, 1         ; StartSound has started the queue
    W16BSS w16s_sounding, 1     ; a tone of ours may still be sounding
    W16BSS w16s_tempo, 1        ; SetVoiceAccent's
    W16BSS w16s_mode, 1
    W16BSS w16s_pitch, 1
    ; --- bitmaps and memory DCs (w16bmp.inc, SPEC.md 124.15.2)
    W16BSS w16b_seg, 2 * W16_NBMP       ; each bitmap's claim, 0 = free
    W16BSS w16b_w, 2 * W16_NBMP         ; ...its width and height
    W16BSS w16b_h, 2 * W16_NBMP
    W16BSS w16b_str, 2 * W16_NBMP       ; ...its 4bpp bytes a row
    W16BSS w16b_sel, 2 * W16_NBMP       ; ...1 = a memory DC holds it
    W16BSS w16b_mono, 2 * W16_NBMP      ; ...1 = made 1 plane, 1 bit a pixel;
                                        ;   its high byte 1 = its bits a claim of their own
    W16BSS w16m_bmp, 2 * W16_NMDC       ; each memory DC's bitmap
    W16BSS w16m_on, W16_NMDC            ; ...1 = it exists
    W16BSS w16b_rec, 14         ; GetObject's BITMAP
    W16BSS w16b_bm, 2           ; the blit's: the bitmap's slot * 2
    W16BSS w16b_src, 2          ; ...the source DC
    W16BSS w16b_x, 2            ; ...the destination, client
    W16BSS w16b_y, 2
    W16BSS w16b_cx, 2
    W16BSS w16b_cy, 2
    W16BSS w16b_xs, 2           ; ...the source
    W16BSS w16b_ys, 2
    W16BSS w16b_cxs, 2
    W16BSS w16b_cys, 2
    W16BSS w16b_dx0, 2          ; ...the destination's corner, screen, uncut
    W16BSS w16b_dy0, 2
    W16BSS w16b_sx, 2           ; ...the source column, the cut corner's
    W16BSS w16b_sy, 2
    W16BSS w16b_ty, 2                   ; a tiled source's rows (124.25.17):
    W16BSS w16b_tdy, 2                  ;   the next one, and where it lands
    W16BSS w16b_sx0, 2          ; ...the DDA's first column and error
    W16BSS w16b_err0, 2
    W16BSS w16b_err, 2
    W16BSS w16b_n, 2            ; ...pixels a row (bytes a row, filling)
    W16BSS w16b_ow, 2           ; ...the band's stride
    W16BSS w16b_band, 2         ; ...rows a band
    W16BSS w16b_by, 2           ; ...the band's first screen row
    W16BSS w16b_rs, 2           ; LoadBitmap's resource, its data segment
    W16BSS w16b_dbm, 2          ; a blit INTO a memory DC: its bitmap * 2
    W16BSS w16b_dfc, 1          ; ...a fill's colour, or W16_XOR to invert
    W16BSS w16b_fpat, 1         ; ...and in both halves of a byte
    W16BSS w16b_mbr, 2          ; ...the memory DC's brush
    W16BSS w16b_kl, 2           ; ...and its clip (SPEC.md 124.25.6)
    W16BSS w16b_kt, 2
    W16BSS w16b_kr, 2
    W16BSS w16b_kb, 2
    W16BSS w16b_ropb, 1         ; ...a source ROP's index byte
    W16BSS w16b_ropp, 1         ; ...and the solid brush it is under
    W16BSS w16b_brop, 1         ; 1 = w16_bm2bm combines through w16_ropt
    W16BSS w16_ropt, 256        ; ...its answer, source * 16 + screen
    W16BSS w16x_rec, 66         ; TRANSPARENT text: a chunk's ICON_DRAW
    W16BSS w16x_nib, 8          ; ...and as colours
    W16BSS w16x_l, 2            ; ...the run's columns
    W16BSS w16x_r, 2
    W16BSS w16x_r0, 2           ; ...the record's first band row
    W16BSS w16x_n, 2            ; ...its rows
    W16BSS w16x_b, 2            ; ...the chunk's band byte
    W16BSS w16x_c, 2            ; ...its first screen column
    W16BSS w16x_i, 2            ; ...a cut chunk's row
    W16BSS w16x_ink, 1          ; ...the ink
    W16BSS w16b_pl, 1           ; ...the screen's planes, read from it (a packed display's DH, 8 or 16)
    W16BSS w16b_bw, 2           ; ...the screen bytes a row a plane
    W16BSS w16b_sxs, 2          ; ...the screen rect read, inclusive
    W16BSS w16b_sxe, 2
    ; --- icons (SPEC.md 124.18.4, w16ico.inc)
    W16BSS w16_icseg, 2         ; part 6's segment, 0 = not here
    W16BSS w16_icx, 2           ; w16_icodraw: where, screen
    W16BSS w16_icy, 2
    W16BSS w16_icw, 2           ; ...the image's width and height
    W16BSS w16_ich, 2
    W16BSS w16_icbpp, 1         ; ...its bits a pixel
    W16BSS w16_icmap, 16        ; ...its colours, each the nearest of ours
    W16BSS w16_icxp, 2          ; ...where its colours' rows and its mask's
    W16BSS w16_icxs, 2          ;   rows start, and their strides
    W16BSS w16_icap, 2
    W16BSS w16_icas, 2
    W16BSS w16_icrc, 1          ; ...the run being gathered: its colour
    W16BSS w16_icrs, 2          ;   (W16_NOCOL none) and its first column
    W16BSS w16_icgnd, 1         ; ...what a see-through pixel is: W16_NOCOL,
                                ;   or a static's ground colour
    ; --- FindWindow (SPEC.md 124.15.3)
    W16BSS w16_fwt, 4           ; the title asked for, far
    W16BSS w16_fwcls, 1         ; 1 = a class was asked for
    ; --- S21: tasks (w16task.inc, SPEC.md 124.28)
    W16BSS w16_show, 1          ; nCmdShow XOR SW_SHOWNORMAL (a task's)
    W16BSS w16_task, W16_MAXTASK * W16K_SIZE
    W16BSS w16_tname, 14        ; another task's 8.3 name (w16_modof)
    W16BSS w16_cur, 1           ; the current task's index
    W16BSS w16_pgblk, 1         ; 1: the segments being loaded are a heap block
%ifdef PKG_MEGA
    W16BSS w16_lseg, 2          ; the stack lent kern_mega (w16_lend), 0 none
%endif
    W16BSS w16_ntk, 1           ; the tasks the table holds
    W16BSS w16_ddeup, 1         ; 1: Program Manager's DDE server has a window,
                                ;   so w16_post's word compare sends every post
                                ;   to w16t_post, which runs one to it there
                                ;   (SPEC.md 124.33.2). Next to w16_ntk on purpose
    W16BSS w16_wtask, W16_MAXWND ; each window's task, index + 1 (124.28.3)
    OS88_BSS OP_BSS + W16B
W16_BSS_SIZE equ W16B

; =============================================================================
; w16_entry - package entry point (SPEC.md 20.2)
; in:  DS = ours, ES = KERNEL_SEG, gfx lock NOT held
; out: BX = window ptr, CF clear; CF set = abort
; =============================================================================
w16_entry:
    push es
    call op_load                    ; FIRST (os88parts.inc rule 1): our file's
    pop es                          ;   name, which the faces are read out of;
                                    ;   every row is lazy, so it cannot refuse
    call w16_pmcheck                ; SPEC.md 124.1, D6: real mode only
    jnc .real
    ret                             ; CF=1: the launch is torn down
.real:
    push si
    push di
    call OSAPI_FILE_HERE            ; the folder WIN16.O88 was launched from,
    mov [w16_home], dx              ;   banked before anything navigates
    mov [w16_homev], bl
    mov word [w16_capn], 19         ; VGA's, until the display is read
    mov word [w16_ibv], w16_ibgate  ; the dialog part's way back (SPEC.md
    mov [w16_ibv + 2], cs           ;   124.13)
    mov si, w16_tpl
    call OSAPI_WM_CREATE            ; BX = window ptr
    jc .out
    mov [w16_win], bx
    mov [w16_jwin], bx
    mov ax, 0x0100 | KBDV_RAW        ; SPEC.md 9.16.1: keep the guest keyboard
    call OSAPI_KEYBOARD             ; contract independently of I_NAME,
                                    ; which w16_ownname changes below.
    mov word [w16_titleptr], w16_name
    call w16_cputest                ; [w16_cpu186]: once, before anything runs
    push es                         ; the CD's volume, for int 2Fh 15xxh (124.33.3)
    xor di, di
    mov bx, DRVC_CD * 256 + 1       ; CDV_DRIVE (cdpkg.inc, which real mode has no part to include)
    call OSAPI_DRV_CALL
    pop es
    jc .nocd
    inc dl                          ; DL = FFh, no volume registered (a full
    mov [w16_cdvol], dl             ;   table, 119.4): 0, none, as no driver
.nocd:
    call OSAPI_ARG_FILE             ; CF=1: launched empty
    jc .idle
    mov [w16_dir], dx
    mov [w16_vol], bl
    mov di, w16_name                ; copy the name out of KERNEL_SEG before
    mov cx, 13                      ; the next call can move it
.cp:
    mov al, [es:si]
    mov [di], al
    inc si
    inc di
    or al, al
    loopnz .cp
    mov byte [di], 0
    call w16_ownname                ; the instance is named after it
    mov si, w16_name
    mov di, w16_l1
    call w16_strcpy
    mov si, w16_s_loading
    mov di, w16_l2
    call w16_strcpy
    mov byte [w16_state], W16S_LOAD
    mov bx, [w16_win]
    mov ax, w16_name                ; the title is the program's file name
    call OSAPI_WM_TITLE             ; (hidden yet, so it draws nothing)
    call OSAPI_WM_WAKE              ; ...and load it from the wake handler,
    jmp short .ok                   ;   the one callback without the gfx lock
.idle:
    call w16_idlelines
.ok:
    mov bx, [w16_win]
    clc
.out:
    pop di
    pop si
    ret

%ifdef PKG_MEGA
; -----------------------------------------------------------------------------
; w16_lend - the stack a program's BIOS call runs on (SPEC.md 124.31.2): its
; own is above 1MB, where real mode cannot reach, so kern_mega is lent 1 KB
; below it (SEG_LEND), claimed once and kept until the instance ends, whose
; teardown takes the loan back. Asked again before every run of the program
; (w16_dcunpark, which w16_resume and w16_resumecb both call first), because
; the last lender's is the one used and another WIN16 may have lent since, and
; a program runs from a key or timer callback as well as from a wake
; (w16_mkick, w16_after). The #NP handler is registered there for the same
; reason. Keeps every register
; -----------------------------------------------------------------------------
w16_lend:
    push ax
    push bx
    push cx
    push dx
    push si
    mov cx, 3                       ; w16_npent as the #NP handler (SEG_TYPE,
    mov si, w16_npent               ;   SPEC.md 124.26.12), first and whatever
    W16ICS dx                       ;   the loan's answer
    mov bl, SEG_TYPE
    call OSAPI_SEG
    mov dx, [w16_lseg]
    or dx, dx
    jnz .have
    mov ax, 1 * 64
    xor cx, cx
    mov bl, MEMP_CONV
    call OSAPI_MEM_P            ; DX = its selector, below 1MB
    jc .out
    mov ax, dx
    mov bl, SEG_REAL
    call OSAPI_SEG                  ; DX = its paragraph
    jc .out
    mov [w16_lseg], dx
.have:
    mov cx, 1024                    ; the top: the whole KB
    mov bl, SEG_LEND
    call OSAPI_SEG
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
%endif

; =============================================================================
; w16_wake - the OSAPI_WM_ONWAKE handler (SPEC.md 74.1)
; in:  SI = our window, UI task, gfx lock NOT held
;
; A wake is a kick and a stale one is possible, so the state moves before the
; work: a second wake finds W16S_RUN or W16S_REFUSED and does nothing.
; =============================================================================
w16_wake:
    mov byte [w16_locked], 0        ; (no lock: w16_peekwake runs on this)
    cmp byte [w16_jreq], 0          ; a desktop launch DOS left us, first
    je .nojn                        ;   (SPEC.md 124.28.12)
    TCALL w16t_join
.nojn:
    cmp byte [w16_shq], 0           ; a ShellExecute's launch, first: this is
    je .nosh                        ;   where the lock is free (124.24.10)
    TCALL w16t_shrun
.nosh:
    cmp byte [w16_state], W16S_ENDED ; it ended inside a W_PAINT (w16_ppaint)
    je w16_endnow                   ;   or a w16_after posted this (124.8.3)
    cmp byte [w16_inpeek], 0
    jne w16_peekwake                ; a PeekMessage that found nothing
    cmp byte [w16_state], W16S_RUN
    je .kick
    cmp byte [w16_state], W16S_LOAD
    jne .out
    cmp byte [w16_ldq], 0           ; the first wake defers to the ring's:
    jne .load                       ;   a document's handover calls this
    inc byte [w16_ldq]              ;   from inside the launch (an \AUTOSTRT
    mov bx, [w16_win]               ;   link's record and all), too deep on
    call OSAPI_WM_WAKE              ;   task 0's stack for the load's read
    jnc .out                        ;   (SPEC.md 124.31.8)
.load:
    mov byte [w16_state], W16S_RUN
    call w16_ldin                   ; CF=1: refused, [w16_l1]/[w16_l2] say why
    jc .end
    call w16_facein                 ; the System font for this display
.end:
    pushf                           ; w16_load's one operation over (SPEC.md
    xor cx, cx                      ;   12.8.10): an end we do not own is
    mov dx, cx                      ;   refused, so a load refused before its
    call OSAPI_FS_OP                ;   begin needs no flag
    popf
    jnc .run
.refused:
    mov byte [w16_state], W16S_REFUSED
    call w16_freeprog               ; a face that failed leaves a loaded image
    call w16_repaint
    ret
.run:
    mov byte [w16_jok], 1           ; a desktop launch may join us now
    mov si, w16_s_running
    mov di, w16_l2
    call w16_strcpy
    call w16_repaint
    mov byte [w16_go1], 1           ; the first instruction from the tick,
    jmp w16_tarm                    ;   not here (SPEC.md 124.31.8)
.out:
    ret
.kick:
    mov byte [w16_locked], 0        ; whatever the program waits for, if it
    call w16_kick                   ;   is here now
    jmp short w16_after

; -----------------------------------------------------------------------------
; w16_after - what every resume's caller does when the resume comes back
; in:  anything a callback has; out: nothing
; The program is waiting (nothing to do) or it has ended, and an ended
; program takes its window with it, as a Windows program's did.
; THE LAST TASK'S END IS FINISHED FROM THE WAKE (SPEC.md 124.8.3): giving the
; program back drops the parts, and a caller may be one - the menu code
; (w16_mhpost) and the task part (w16t_serve) reach here by ICALL, and
; w16_ibgate's retf would return into the dropped part. So it only posts a
; wake, and w16_wake, with nothing but the UI task's dispatch under it, comes
; back to w16_endnow. w16_close gives it back too, should the user's close
; come first. Several tasks: one ends here (w16t_end drops no part).
; -----------------------------------------------------------------------------
w16_after:
    cmp byte [w16_state], W16S_ENDED
    jne w16_endnow.trim
    cmp byte [w16_ntk], 2
    jae w16_endnow.many
    jmp w16_wakeme
w16_endnow:                         ; the wake's: it has ended, freed now
    cmp byte [w16_ntk], 2           ; one of several: it alone ends, and
    jb .last                        ;   the rest go on (SPEC.md 124.28.7)
.many:
    TCALL w16t_end
    jmp short .trim
.last:
    cmp byte [w16_endmsg], 0
    jne w16_endshow
    call w16_freeprog               ; the program's memory, now: the close is
    mov bx, [w16_win]               ;   deferred to the next UI pass
    call OSAPI_WM_CLOSE
    ret
.trim:                              ; the library part stays until the
    cmp byte [w16_ntk], 2           ;   program ends (SPEC.md 124.19.2);
    jb .one                         ;   the other tasks take their turns
    TCALL w16t_turns                ;   (SPEC.md 124.28.4)
.one:
    ret

; w16_cbin - SI = the os8088 window a callback is about: with several tasks,
; the one it is a window of made current (w16t_cbin), unless a run is under
; way. Keeps every register
w16_cbin:
    cmp byte [w16_ntk], 2
    jb .r
    cmp byte [w16_inprog], 0
    jne .r
    TCALL w16t_cbin
.r:
    ret

; w16_afterl - w16_after from a callback that holds the gfx lock: marked
; held while it runs, so its clean-up does not ask for the lock again
w16_afterl:
    push word [w16_locked]
    mov byte [w16_locked], 1
    call w16_after
    pop word [w16_locked]
    ret

; w16_endshow - the program has ended with something to say (SPEC.md 124.12:
; an import it called that WIN16 lacks): its windows, memory and face go, and
; WIN16's window stays, its own again, with [w16_l1]/[w16_l2]
w16_endshow:
    mov byte [w16_endmsg], 0
    mov bx, w16_wnd
    mov cx, W16_MAXWND
.w:
    test byte [bx + W16W_FLAGS], W16WF_USED
    jz .wn
    push cx
    call w16_wndfree
    pop cx
.wn:
    add bx, W16W_SIZE
    loop .w
    mov byte [w16_qcount], 0
    call w16_freeprog
    mov byte [w16_state], W16S_REFUSED
    mov bx, [w16_win]
    mov ax, w16_name
    call OSAPI_WM_TITLE
    call OSAPI_WM_GEOM              ; CX/DX = the content now
    mov ax, KERNEL_SEG
    mov es, ax
    mov ax, [es:bx + W_W]           ; the frame's cost, onto ours
    sub ax, cx
    mov si, [es:bx + W_H]
    sub si, dx
    mov cx, W16_W
    add cx, ax
    mov dx, W16_H
    add dx, si
    call OSAPI_WM_RESIZE            ; (it repaints everything)
    ret

; w16_freeprog - give back the program's claim, its global heap, the face
; and the dialog part, once
w16_freeprog:
    mov byte [w16_jok], 0           ; nothing runs to join (124.28.12)
    cmp word [w16_dseg], 0          ; the library part's own (SPEC.md
    je .nolib                       ;   124.19.3): a program that never fetched
    LCALL w16pf_endprog             ;   it opened no profile, played no note,
    LCALL w16s_endprog              ;   made no bitmap and loaded no icon.
    LCALL w16_bmend                 ;   Profiles written (124.14), sound
    LCALL w16_icend                 ;   stopped (124.15.1), bitmaps freed
.nolib:                             ;   (124.15.2), icons dropped (124.18.4)
    call w16_killwins               ; its second windows, which are ours
    mov byte [w16_inmodal], 0
    mov word [w16_focus], 0
    mov word [w16_capture], 0
    mov word [w16_cbdl], 0          ; no list down, nothing owed (124.22.14)
    mov byte [w16_odn], 0
%ifdef PKG_MEGA
    cmp word [w16_tsto], 0          ; what the libraries and the program hold in
    je .nostore                     ;   the store back, before their records
    push bx                         ;   are cleared (124.34.1.7)
    mov bx, w16l_endall             ; XSEC-OK: part 5's, w16_ldcall calls it there
    call w16_ldcall
    pop bx
.nostore:
%endif
    push di                         ; no hooks (124.22.16)
    push es
    push ds
    pop es
    mov di, w16_hooks
    mov cx, (24 + 8 + 2) / 2
    xor ax, ax
    cld
    rep stosw
    mov di, w16_libs                ; no libraries (124.23): their blocks
    mov cx, W16_NLIB * W16L_SIZE / 2 ;  go with the arenas below
    rep stosw
    mov [w16_ldep], al
    pop es
    pop di
    call w16_dlgout
%ifdef PKG_MEGA
    cmp word [w16mm_wo], 0          ; waveOut's stream closed (124.32.3),
    jne .wo                         ;   MCI's block forgotten (124.32.4),
    cmp word [w16mm_wi], 0          ;   waveIn's ring let go (124.32.5)
    jne .wo
    cmp word [w16mm_tev], 0         ;   the calls' block forgotten (124.32.6)
    jne .wo
    cmp word [w16mm_mo], 0          ;   midiOut's interface given back
    jne .wo                         ;   (124.32.7)
    cmp word [w16mm_mci], 0
    je .nowo
.wo:
    SCALL w16mm_wend
.nowo:
%endif
    call w16_ptdrop                 ; ...and the system-library, task and rare
                                    ;   parts (124.24.1, 124.28.13, 124.25.16)
    call w16x_end                   ; its floating point (SPEC.md 124.5)
    call w16_dosend                 ; its files closed, the DOS freed (124.21)
%ifdef PKG_MEGA
    mov dx, [w16_ldk]               ; the kept copy of part 5 last, by itself
    or dx, dx                       ;   (it frees its own row and returns
    jz .nok                         ;   through the selector, 124.34.1.7)
    push bx
    mov bx, w16l_tfree              ; XSEC-OK: part 5's, w16_ldcall calls it there
    call w16_ldcall
    pop bx
    mov word [w16_ldk], 0
.nok:
%endif
    call w16_gfreeall
    mov word [w16_rtlen], 0
    push ax
    xor ax, ax                      ; the USER heap went with the arenas,
    mov [w16_mseg], ax
    mov [w16_clsseg], ax            ;   and the class block (124.25.18.1)
    mov [w16_clsend], ax
    mov [w16_msys], ax
    mov [w16_mtrk], al
    mov [w16_mlev], al
    mov [w16_closeq], al
    pop ax
    mov dx, [w16_pseg]              ; its segments: a claim given back, a
    or dx, dx                       ;   block gone with the arenas above
    jz .face                        ;   (W16K_FL, SPEC.md 124.28.5)
    push ax
    push bx
    mov al, [w16_cur]
    mov ah, W16K_SIZE
    mul ah                          ; (8-bit: DX kept)
    xchg ax, bx
    cmp byte [w16_task + bx + W16K_FL], 0
    pop bx
    pop ax
    jne .pblk
    W16VFREE
.pblk:
    mov word [w16_pseg], 0
.face:
    cmp byte [w16_fpart], 0         ; its block went with the arenas
    je .out
    mov byte [w16_fpart], 0
    mov word [w16_face], 0
    mov word [w16_sface], 0
    mov word [w16_dface], 0         ; (the other two are read only while
                                    ;   this is not 0)
.out:
%ifdef W16_STODBG
    mov al, 'E'
    call w16_stodbg
%endif
    ret
%ifdef W16_STODBG
; w16_stodbg - a DEBUG build's probe (not shipped, W16DEFS=-DW16_STODBG): AL, the
; store's rows in use and their paragraphs, then each row's start and size,
; as hex to port E9h (QEMU -debugcon). Keeps all.
w16_stodbg:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    mov dx, 0xE9
    out dx, al
    cmp word [w16_tsto], 0
    je .nl
    mov es, [w16_tsto]
    xor si, si
    xor bx, bx
    xor cx, cx
.r:
    cmp word [es:si + 2], 0
    je .n
    inc bx
    add cx, [es:si + 2]
.n:
    add si, 4
    cmp si, W16TS_N * 4
    jb .r
    mov al, ' '
    out dx, al
    mov ax, bx
    call .hex
    mov al, ' '
    out dx, al
    mov ax, cx
    call .hex
    xor si, si
.l:
    cmp word [es:si + 2], 0
    je .ln
    mov al, ' '
    out dx, al
    mov ax, [es:si]
    call .hex
    mov al, ':'
    out dx, al
    mov ax, [es:si + 2]
    call .hex
.ln:
    add si, 4
    cmp si, W16TS_N * 4
    jb .l
.nl:
    mov al, 10
    out dx, al
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret
.hex:
    mov cx, 4
.h:
    rol ax, 1
    rol ax, 1
    rol ax, 1
    rol ax, 1
    push ax
    and al, 15
    add al, '0'
    cmp al, '9'
    jbe .d
    add al, 7
.d:
    out dx, al
    pop ax
    loop .h
    ret
%endif

; -----------------------------------------------------------------------------
; w16_onresize - W_ONRESIZE (SPEC.md 11.98, 124.7.2): the content box changed,
; and a drag across a display seam is one of the ways it does. The display
; state is read AGAIN - [w16_mono] decides every opaque text run's polarity,
; and GetDeviceCaps answers from [w16_disp] and [w16_scrw]/[w16_scrh] - and
; the full repaint that follows (the kernel's, this must not draw) uses it.
; The System font stays the one fetched at launch: a part is a file read, and
; this runs with the lock held.
; in: SI = our window, lock held; preserves everything
; -----------------------------------------------------------------------------
w16_onresize:
    push ax
    push bx
    push cx
    push dx
    push si
    call w16_dispinit
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; w16_facein - read the display the window is on and fetch the System font
; Windows showed there (SPEC.md 124.7): a part of WIN16.O88, read from the
; folder it was launched from. CF=1: refused, with the reason in [w16_l2].
; UI task, no lock (the wake handler).
; -----------------------------------------------------------------------------
w16_facein:
    call w16_dispinit
    call w16_facepart               ; AL = the part
    push ax
    call OSAPI_FILE_HERE            ; where the user is, to be put back
    push dx
    push bx
    mov dx, [w16_home]
    mov bl, [w16_homev]
    call OSAPI_FILE_GOTO_QM         ; quietly, as w16_load stands in a folder
    pop bx
    pop dx
    pop ax
    push dx
    push bx
    push ax
    call w16_pkeep                  ; in the heap, not a claim (124.25.1)
    pop bx                          ; (the part, spent)
    pop bx
    pop dx
    pushf
    push ax
    call OSAPI_FILE_GOTO_QM
    pop ax
    popf
    jc .no
    mov byte [w16_fpart], 1
    mov [w16_face], ax
    mov [w16_sface], ax
    push es
    push bx
    push dx
    W16SEG es, ax                   ; the System face's header says where the
    xor bx, bx                      ;   dialog face (124.22.17), the regular
.nf:                                ;   one and Courier (124.34.9) are: the
    mov dx, [es:W16F_NXT + bx]      ;   paragraphs from its own start
    add dx, ax
    mov [w16_dface + bx], dx
    inc bx
    inc bx
    cmp bx, 8
    jb .nf
    mov al, [es:W16F_ROWS]
    pop dx
    pop bx
    pop es
    xor ah, ah
    add ax, 3
    mov [w16_capn], ax              ; SM_CYCAPTION - 1: rows + 3
    clc
    ret
.no:
    mov si, w16_s_noface
    mov di, w16_l2
    call w16_strcpy
    stc
    ret

; -----------------------------------------------------------------------------
; w16_kclaim - AX = KB: a fixed block of WIN16's own in the global heap, in
; place of an OSAPI_MEM_CLAIM (SPEC.md 124.25.1). An owner holds at most eight
; claims (SPEC.md 50), and the program, the library part and the arenas are
; WIN16's long-lived ones; what WIN16 keeps besides goes in the arenas with
; the program's blocks. It starts on 512 bytes, as a claim does: a profile is
; read straight into one, and every disk-visible base is aligned (an int 13h
; across 64 KB fails). The block's own handle is the word in the paragraph
; before it. out: CF=0 DX = the segment; CF=1 none. Keeps all but DX.
;
; w16_kclaimp - the same, AX = PARAGRAPHS (SPEC.md 50.3.7): a size that is a
; byte count - the program's image, the NE tables, the library part - pays
; the global heap's paragraph and not a whole KB. One body, the unit the
; multiplier.
; -----------------------------------------------------------------------------
w16_kclaimp:
    push ax
    push cx
    push es
    mov cx, 16
    jmp short w16_kcl
w16_kclaim:
    push ax
    push cx
    push es
    mov cx, 1024
w16_kcl:
    mul cx                          ; DX:AX = bytes, and 512 to align in
    add ax, 512
    adc dx, 0
    xor cl, cl                      ; GMEM_FIXED: the handle is the segment
    call w16_gnew
    or ax, ax
    jz .no
    add dx, 32                      ; at least a paragraph in, then down to
    and dx, 0xFFE0                  ;   512 bytes
    dec dx
    W16SEG es, dx
    mov [es:0], ax                  ; the handle, before it
    inc dx
    clc
    jmp short .out
.no:
    stc
.out:
    pop es
    pop cx
    pop ax
    ret

; w16_kfree - DX = a w16_kclaim block (or a w16_pkeep part): freed. Keeps all
w16_kfree:
    push ax
    push es
    dec dx
    W16SEG es, dx
    inc dx
    mov ax, [es:0]
    call w16_gfreeh
    pop es
    pop ax
    ret

%ifdef PKG_MEGA
; w16_sfree - DX = a block of the store (w16_pkeeps, w16l_tnew): given back.
; Keeps all. W16SFREE is it on kern_mega and w16_kfree in real mode.
w16_sfree:
    push bx
    mov bx, w16l_tfree              ; XSEC-OK: part 5's, w16_ldcall calls it there
    call w16_ldcall
    pop bx
    ret
%endif

; -----------------------------------------------------------------------------
; w16_pkeep - part AL into a w16_kclaim block (SPEC.md 124.25.1): fetched,
; copied and dropped, as w16_dhcopy puts the DOS in place, so the part costs a
; claim only while it is read. out: CF=0 AX = the block's segment, the part at
; offset 0; CF=1 not had (op_fetch has said why, or the heap is full). Keeps
; every other register. w16_kfree frees it.
;
; w16_pkeeps - the same into a block of the STORE outside the kern_mega map
; (w16l_tnew, SPEC.md 124.34.1): AX = a SELECTOR there, which is never handed
; to W16SEG, and W16SFREE frees it. In real mode it is w16_pkeep.
; -----------------------------------------------------------------------------
%ifdef PKG_MEGA
w16_pkeeps:
    stc
    jmp short w16_pk
%else
w16_pkeeps equ w16_pkeep
%endif
w16_pkeep:
%ifdef PKG_MEGA
    clc
w16_pk:
%endif
    push bx
    push cx
    push dx
    push si
    push di
    push es
%ifdef PKG_MEGA
    sbb bh, bh                      ; BH = FFh: the store's
%endif
    mov bl, al
    call op_row                     ; SI -> its row: the unpacked length
    mov cx, [si + OP_R_LEN]
%ifdef PKG_MEGA
    or bh, bh
    jz .heap
    mov ax, cx
    push bx
    mov bx, w16l_tnew               ; XSEC-OK: part 5's, w16_ldcall calls it there
    call w16_ldcall                 ; DX = a selector
    pop bx
    jmp short .had
.heap:
%endif
    mov ax, cx
    add ax, 1023
    rcr ax, 1                       ; KB, the carry kept (a 64 KB part)
    shr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    shr ax, 1
    call w16_kclaim                 ; first, so a full heap reads nothing
%ifdef PKG_MEGA
.had:
%endif
    jc .out
    mov di, dx                      ; DI = the block
    mov al, bl
    call w16_pfetch                 ; AX = the part
    jc .nopart
    push ds
%ifdef PKG_MEGA
    or bh, bh
    jz .vseg
    mov es, di                      ; (the store's: a selector already)
    jmp short .sel
.vseg:
    W16SEG es, di
.sel:
%else
    W16SEG es, di
%endif
    mov ds, ax                      ; (a part claim's selector, as it is)
    xor si, si
    push di
    xor di, di
    add cx, 1                       ; words, a 65,535-byte part's carry kept
    rcr cx, 1
    cld
    rep movsw
    pop di
    pop ds
    mov al, bl
    call op_drop
    mov ax, di
    clc
    jmp short .out
.nopart:
    mov dx, di
%ifdef PKG_MEGA
    or bh, bh
    jz .hfree
    call w16_sfree
    stc
    jmp short .out
.hfree:
%endif
    call w16_kfree
    stc
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; w16_pfetch - part AL, fetched from WIN16's own folder (SPEC.md 20.12):
; out CF=0 and AX = its segment; CF=1 it could not be, and op_fetch has said
; why. Keeps every other register.
; -----------------------------------------------------------------------------
w16_pfetch:
    push cx                         ; (op_fetch and the file calls keep none
    push si                         ;   of these four: an SLCALL that fetched
    push di                         ;   the library part arrived without its
    push es                         ;   ES:SI, SPEC.md 124.24.4)
    push bx
    push dx
    push ax
    call OSAPI_FILE_HERE            ; where the user is, to be put back
    push dx
    push bx
    mov dx, [w16_home]
    mov bl, [w16_homev]
    call OSAPI_FILE_GOTO_QM
    mov bx, sp
    mov al, [ss:bx + 4]             ; the part
    call op_fetch                   ; claims, reads, expands; a toast if not
    pop bx
    pop dx
    pushf
    call OSAPI_FILE_GOTO_QM
    popf
    pop ax
    jc .out
    call op_seg                     ; AX = it
.out:
    pop dx
    pop bx
    pop es
    pop di
    pop si
    pop cx
    ret

; -----------------------------------------------------------------------------
; w16_ldin - the load, from part 5 (SPEC.md 124.18.7): fetched, far-called,
; and dropped whatever w16_load answered - a program with discardable code
; keeps a copy of it (SPEC.md 124.26.3). Its contract is w16_load's: CF=1
; refused, with [w16_l1]/[w16_l2] saying why.
; -----------------------------------------------------------------------------
w16_ldin:
    mov byte [w16_l1], 0
    mov bx, w16_load                ; XSEC-OK: part 5's, w16_ldcall calls it there
    call w16_ldcall
    jnc .out
    cmp byte [w16_l1], 0            ; refused, saying why
    jne .no
    mov si, w16_name                ; part 5 itself could not be read
    mov di, w16_l1
    call w16_strcpy
    mov si, w16_s_noload
    mov di, w16_l2
    call w16_strcpy
.no:
    stc
.out:
    ret

; -----------------------------------------------------------------------------
; w16_ldcall - near proc BX of part 5, the loader, far-called (SPEC.md
; 124.26.3): in the copy the program keeps when it has one, else in part 5
; fetched for the call and dropped after it. Registers and flags pass both
; ways, as ICALL's; CF=1 with nothing called when part 5 could not be read.
; -----------------------------------------------------------------------------
w16_ldcall:
    mov word [w16_lkv], w16l_far    ; XSEC-OK: a far vector into part 5
    cmp word [w16_ldk], 0
    je .fetch
    push ax
    mov ax, [w16_ldk]
%ifdef PKG_MEGA
    call w16_pcode                  ; the kept copy's code half (124.31.5)
%endif
    mov [w16_lkv + 2], ax
    pop ax
    call far [w16_lkv]
    ret
.fetch:
    push ax
    mov al, W16P_LOAD
    call w16_pfetch
    jc .no
%ifdef PKG_MEGA
    push es
    mov es, ax
    W16PMDS l, es
    pop es
    sub ax, 8                       ; a part claim's code half (124.31.5)
%endif
    mov [w16_lkv + 2], ax
    pop ax
    call far [w16_lkv]
    pushf
    push ax
    mov al, W16P_LOAD
    call op_drop
    pop ax
    popf
    ret
.no:
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; w16_dlgin - the library part (SPEC.md 124.13, 124.19), fetched from WIN16's
; own folder if it is not here. CF=1: it could not be, and op_fetch has said why.
; Keeps every register.
; -----------------------------------------------------------------------------
w16_dlgin:
    cmp word [w16_dseg], 0
    je .fetch
    clc
    ret
.fetch:
    push ax
    push bx
    push dx
    mov al, W16P_DLG
    call w16_pfetch
    jc .out
    mov [w16_dseg], ax
%ifdef PKG_MEGA
    push es
    mov es, ax
    W16PMDS d, es
    pop es
    sub ax, 8                       ; a part claim's code half (124.31.5)
%endif
    mov [w16_pfv + 2], ax
    mov [w16_lbv + 2], ax           ; LCALL's and the gate's (SPEC.md 124.19.2)
    mov word [w16_lbv], w16_lbgate
    clc
.out:
    pop dx
    pop bx
    pop ax
    ret

; w16_dlgout - drop the dialog part if it is here. Keeps every register.
w16_dlgout:
    cmp word [w16_dseg], 0
    je .out
    push ax
    mov al, W16P_DLG
    call op_drop
    mov word [w16_dseg], 0
    pop ax
.out:
    ret

; -----------------------------------------------------------------------------
; The system parts, 9 (system-library, SPEC.md 124.24.1), 10 (task, 124.28.13)
; and 11 (rare, 124.25.16), fetched from WIN16's own folder if they are not
; here. Their bss is one layout - the segment, the vector, the routine - three
; blocks of 8 bytes in a row from w16_sseg, so a part's block is
; w16_sseg + (part - 9) * 8 and one fetch (w16_ptin) and one drop
; (w16_ptdrop) serve all three.
;
; w16_ptin - AL = the part, SI = its block: fetch it if it is not here. CF=1:
; it could not be, and op_fetch has said why. Keeps every register but the
; flags. w16_sysin and w16_tskin are the image's entries, keeping SI too.
; -----------------------------------------------------------------------------
w16_tskin:
    push ax
    mov al, W16P_TSK
    push si
    mov si, w16_tseg
    jmp short w16_ptin1
w16_sysin:
    push ax
    mov al, W16P_SYS
    push si
    mov si, w16_sseg
w16_ptin1:
    ; STKBALANCE-OK: the shared tail of w16_tskin and w16_sysin, entered
    ; with their AX and SI pushed, which it pops
    call w16_ptin
    pop si
    pop ax
    ret
w16_ptin:
    push ax
    cmp word [si], 0                ;   (CF=0 when it is here)
    jne .out
    call w16_pkeeps                 ; in the heap, not a claim (124.25.1);
    jc .out                         ;   the arm's store (124.34.1)
    mov [si], ax
%ifdef PKG_MEGA
    push es
    mov es, ax                      ; (a selector)
    W16PMDS s, es                   ; the part told WIN16's data selector,
                                    ;   at W16S_MYDS in all three parts' headers
    call w16_pcode                  ; the copy's code half (124.31.5)
    push ax                         ; ...and told that half's DATA half, at
    add ax, 8                       ;   W16S_SELF, which its CSDO stores
    mov [es:W16S_SELF], ax          ;   through (w16pm.inc): no completed #GP
    pop ax                          ;   a store into its own bytes
    pop es
%endif
    mov [si + 4], ax                ; the vector's segment...
    mov word [si + 2], W16S_GATE    ; ...and its gate, at one offset in all
.out:
    pop ax
    ret
%if w16_sbv - w16_sseg != 2 || w16_tbv - w16_tseg != 2 || w16_xbv - w16_xseg != 2
  %error "w16_ptin: a part's vector is not after its segment"
%endif
%if w16_tseg - w16_sseg != 8 || w16_xseg - w16_tseg != 8
  %error "w16_ptin: the parts' blocks are not 8 bytes apart"
%endif

; w16_ptdrop - give back the three system parts, in order. Keeps every register.
w16_ptdrop:
    push si
    mov si, w16_sseg
.l:
    push dx
    xor dx, dx
    xchg dx, [si]
    or dx, dx
    jz .n
    W16SFREE
.n:
    pop dx
    add si, 8
    cmp si, w16_sseg + 3 * 8
    jb .l
    pop si
    ret

; w16_scall - SCALL's far half: [w16_sfn] near-called in the system-library
; part, fetched first; w16_tcall TCALL's, [w16_tfn] in the task part.
; Registers and flags pass both ways; CF=1 with nothing called if the part
; could not be read.
w16_scall:
    call w16_sysin
    jc .out
    call far [w16_sbv]
.out:
    ret
w16_tcall:
    call w16_tskin
    jc .out
    call far [w16_tbv]
.out:
    ret

; w16_ibgate - the dialog part's one way back into the image: a far call
; here near-calls [w16_ifn] (ICALL). CS = DS = ours. Every register and the
; flags pass through both ways.
w16_ibgate:
    call [cs:w16_ifn]
    retf

; -----------------------------------------------------------------------------
; w16_onclose - the close negotiator (SPEC.md 75.1)
; in:  SI = our window, gfx lock held; out: CF=0 the close goes ahead
; A program with a window is asked, as Windows asks it: WM_CLOSE, and the
; close is refused until the program has ended (w16_close, SPEC.md 124.8).
; One without a window is all on its own stack and in its own claim, which
; the kernel frees with the instance; int 21h is never ours between resumes
; (SPEC.md 124.2.1). The kernel holds the gfx lock for us, so it is marked
; held throughout: a program that ends in here frees its windows, and that
; must not ask for the lock again.
; -----------------------------------------------------------------------------
w16_onclose:
    call w16_cbin                   ; its task first (SPEC.md 124.28.4)
    push word [w16_locked]
    mov byte [w16_locked], 1
    call w16_close
    pop word [w16_locked]           ; (CF, the answer, is kept)
    ret

; =============================================================================
; The window: two lines on white
; =============================================================================
W16_W   equ 320
W16_H   equ 64

; w16_paint - W_PAINT; in: SI = window, lock held; preserves everything.
; Once the program has a window, the window is the program's (w16_ppaint).
w16_paint:
    call w16_cbin                   ; its task first (SPEC.md 124.28.4)
    call w16_cbpeek
    cmp byte [w16_top], 0
    je .lines
    jmp w16_ppaint
.lines:
    push ax
    push bx
    push cx
    push dx
    push si
    mov bx, si
    call OSAPI_WM_CONTENT           ; AX = left, DX = top
    mov cx, ax
    add cx, 8
    add dx, 10
    mov si, w16_l1
    mov ax, (CWHITE << 8) | CBLACK
    call OSAPI_FONT_RUN
    add dx, 14
    mov si, w16_l2
    call OSAPI_FONT_RUN
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16_cbpeek - a clipboard viewer is told WM_DRAWCLIPBOARD when os8088's
; clipboard is not what it was at the last look: its length and its first
; 16 bytes. os8088's clipboard tells no one when another program changes
; it, and a window being brought up is painted, which is when a viewer is
; looked at (SPEC.md 124.22.13). Preserves everything.
w16_cbpeek:
    cmp word [w16_cbview], 0
    je .ret
    push ax
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov di, w16_cbnow
    mov cx, 8
    xor ax, ax
    cld
    rep stosw
    mov di, w16_cbnow + 2           ; its length, then its first 16 bytes
    mov cx, 16
    call OSAPI_CLIP_GET
    mov [w16_cbnow], ax
    mov si, w16_cbnow
    mov di, w16_cbseen
    mov cx, 9
    repe cmpsw
    je .same
    mov si, w16_cbnow
    mov di, w16_cbseen
    mov cx, 9
    rep movsw
    push word [w16_sm_hwnd]         ; the message being made is put back:
    push word [w16_sm_msg]          ;   this is a paint, between two of them
    push word [w16_sm_wp]
    push word [w16_sm_lp]
    push word [w16_sm_lp + 2]
    mov ax, [w16_cbview]
    mov [w16_sm_hwnd], ax
    mov word [w16_sm_msg], WM_DRAWCLIPBOARD
    xor ax, ax
    mov [w16_sm_wp], ax
    mov [w16_sm_lp], ax
    mov [w16_sm_lp + 2], ax
    call w16_post
    pop word [w16_sm_lp + 2]
    pop word [w16_sm_lp]
    pop word [w16_sm_wp]
    pop word [w16_sm_msg]
    pop word [w16_sm_hwnd]
.same:
    pop es
    pop di
    pop si
    pop cx
    pop ax
.ret:
    ret

; w16_repaint - the content, under a lock WE take (a wake has none). DOS.O88's
; dos_repaint shape. Preserves everything.
w16_repaint:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp byte [w16_locked], 0
    jne .held
    call OSAPI_GFX_LOCK
.held:
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov bx, [w16_win]
    call OSAPI_WM_CONTENT
    push ax
    push dx
    mov bx, [w16_win]
    call OSAPI_WM_GEOM              ; CX = width, DX = height
    pop bx
    pop ax
    jc .nofill
    add cx, ax
    dec cx
    add dx, bx
    dec dx
    call OSAPI_GFX_FILL
.nofill:
    mov si, [w16_win]
    call w16_paint
    cmp byte [w16_locked], 0
    jne .out
    call OSAPI_GFX_UNLOCK
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; Small helpers
; =============================================================================

; w16_strcpy - SI -> DI, NUL included; out: DI at the NUL; SI past it
w16_strcpy:
    push ax
.l:
    lodsb
    mov [di], al
    or al, al
    jz .z
    inc di
    jmp short .l
.z:
    pop ax
    ret

; w16_ownname - the program's stem into OUR header's name (SPEC.md 20.2 +16,
; 124.18.3): the loader copies that field into I_NAME after this entry proc
; returns, so the Task Manager, the dock and the menu bar call the instance
; WINMINE rather than WIN16. The field is 16 bytes, NUL-padded. Keeps every
; register.
w16_ownname:
    push ax
    push cx
    push si
    push di
    mov si, w16_name
    mov di, 16
    mov cx, 16
.c:
    lodsb
    cmp al, '.'
    jne .k
    xor al, al                      ; the stem ends at the dot
.k:
    or al, al
    jnz .w
    dec si                          ; NUL: pad from here on
.w:
    mov [di], al
    inc di
    loop .c
    pop di
    pop si
    pop cx
    pop ax
    ret

; w16_pmcheck - CF=1 under protected mode, having said so (SPEC.md 124.1, D6)
; Its own routine so that w16_entry, which loads the idle lines, is not a
; toasting procedure to tests/unit/t_toast.py. Not os88mega.inc's refusal:
; its words send the user to a MEGA apps disk, and WIN16 has no arm there.
; THE ARM (PKG_MEGA, SPEC.md 124.31) refuses the other way: it is built for
; selectors, and a real-mode kernel's segment is not one.
w16_pmcheck:
    push ax
    call OSAPI_CPU_INFO             ; AH = CPU_F_*
    test ah, CPU_F_PM
%ifdef PKG_MEGA
    jnz .real
%else
    jz .real
%endif
    push cx
    push si
    push es
    push ds
    pop es
    mov si, w16_s_pm
    xor cx, cx
    call OSAPI_TOAST
    pop es
    pop si
    pop cx
    pop ax
    stc
    ret
.real:
    pop ax
    clc
    ret

; w16_idlelines - the window's two lines when it was opened with no program.
; Window text, never a toast - its own routine for w16_pmcheck's reason.
w16_idlelines:
    mov si, w16_s_idle1
    mov di, w16_l1
    call w16_strcpy
    mov si, w16_s_idle2
    mov di, w16_l2
    jmp w16_strcpy

; w16_putdec - AX as decimal at DI, NUL-terminated; out: DI at the NUL
w16_putdec:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in CX
    push ax
    push bx
    push cx
    push dx
    mov bx, 10
    xor cx, cx
.div:
    xor dx, dx
    div bx
    push dx
    inc cx
    or ax, ax
    jnz .div
.put:
    pop ax
    add al, '0'
    mov [di], al
    inc di
    loop .put
    mov byte [di], 0
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; w16_cputest - does this CPU run 186 code? (SPEC.md 124.3)
; out: [w16_cpu186]; preserves everything but the flags
; 6Ah is `push imm8` on a 186 and a V20, and an alias of `jp rel8` on an
; 8088 and an 8086. With PF clear, the jump is not taken and the operand is a
; zero displacement anyway, so either way the next instruction runs: the one
; difference is whether SP moved. That is the exact question the loader has.
w16_cputest:
    push ax
    push bx
    call OSAPI_CPU_INFO
    mov byte [w16_cpu186], 1
    cmp al, CPU_8086
    jne .out                        ; a 286 or a 386 runs everything
    mov al, 1
    or al, al                       ; one bit set: odd parity, PF = 0
    mov bx, sp
    db 0x6A, 0x00                   ; push 0 / jp $+2
    cmp bx, sp
    je .no
    inc sp                          ; the 186's pushed word
    inc sp
    jmp short .out
.no:
    mov byte [w16_cpu186], 0
.out:
    pop bx
    pop ax
    ret

%include "win16/w16core.inc"
%include "win16/w16load.inc"
%include "win16/w16i21.inc"
%include "win16/w16api.inc"
%include "win16/w16mem.inc"
%include "win16/w16res.inc"
%include "win16/w16user.inc"
%include "win16/w16wnd.inc"
%include "win16/w16menu.inc"
%include "win16/w16gdi.inc"
%ifndef PKG_MEGA                   ; the census decides only for an 8088, and
%include "win16/w16cens.inc"        ;   kern_mega runs on a 286 or better
%include "win16/w16optab.inc"       ;   (SPEC.md 124.31.1): not in the arm
%endif
%include "win16/w16dlg.inc"     ; part 3's code, and its trampolines here
%include "win16/w16prof.inc"    ; WIN.INI and private profiles
%include "win16/w16fmt.inc"     ; wsprintf, wvsprintf (the library part's)
%include "win16/w16snd.inc"     ; SOUND's voice queue (SPEC.md 124.15.1)
%include "win16/w16bmp.inc"     ; bitmaps and memory DCs (SPEC.md 124.15.2)
%include "win16/w16clip.inc"    ; the clipboard, strings (SPEC.md 124.16)
%include "win16/w16acc.inc"     ; what CLOCK and REVERSI call (SPEC.md 124.17)
%include "win16/w16ico.inc"     ; icons (SPEC.md 124.18.4)
%include "win16/w16draw.inc"    ; what Solitaire calls (SPEC.md 124.20.4)
%include "win16/w16sys.inc"     ; what the Control Panel calls (SPEC.md 124.20.5)
%include "win16/w16odc.inc"     ; own DCs (SPEC.md 124.25.11)
%include "win16/w16file.inc"    ; files, through DOS.O88's core (SPEC.md 124.21)
%include "win16/w16sb.inc"      ; scroll bars and ScrollWindow (SPEC.md 124.22)
%include "win16/w16car.inc"     ; the caret (SPEC.md 124.22.9)
%include "win16/w16edml.inc"    ; the multi-line EDIT (SPEC.md 124.22.3)
%include "win16/w16combo.inc"   ; COMBOBOX, owner-drawn items (124.22.14)
%include "win16/w16x87.inc"     ; floating point, and part 4 (SPEC.md 124.5)
%include "win16/w16syslib.inc"  ; COMMDLG, SHELL...: part 9 (SPEC.md 124.24)
%include "win16/w16gsp.inc"     ; GlobalCompact, GetFreeSpace: stubs + part 9
%ifdef PKG_MEGA
%include "win16/w16sel.inc"     ; the selector functions: part 9 (124.31.6)
%include "win16/w16i31.inc"     ; DPMI 0.9, a subset: part 9 too (124.31.6)
%include "win16/w16mm.inc"      ; MMSYSTEM, part 9 too (124.32)
%include "win16/w16mci.inc"     ; ...and its MCI (124.32.4)
%endif
%include "win16/w16lzver.inc"   ; LZEXPAND and VER, part 9 too (124.24.8-9)
%include "win16/w16rgn.inc"     ; Paintbrush's GDI, part 9 too (124.25.6)
%include "win16/w16w31.inc"     ; Windows 3.1's programs' calls: part 9 (124.33)
%include "win16/w16font.inc"    ; CreateFont's faces: part 9 (124.34.9)
%include "win16/w16wpgdi.inc"   ; WordPerfect's GDI: part 9 (124.34.2)
%include "win16/w16wpusr.inc"   ; WordPerfect's USER/KEYBOARD/spooler calls: part 9 (124.34.3)
%include "win16/w16wpwin.inc"   ; what WordPerfect needs beyond its imports: part 9 (124.34.4)
%include "win16/w16wpfoc.inc"   ; a shown window takes the focus from another task: part 9 (124.34.5)
%include "win16/w16wpkey.inc"   ; WordPerfect's input path: folded keys, filtered PeekMessage: part 9 (124.34.4.18-19)
%include "win16/w16ctlc.inc"    ; a dialog's WM_CTLCOLOR answers: part 9 (124.34.11)
%include "win16/w16hole.inc"    ; a WS_CLIPCHILDREN window's child is a hole: part 9 (124.35.1)
%include "win16/w16mdi.inc"     ; MDI, File and Program Manager: part 10 (124.27)
%include "win16/w16task.inc"    ; several programs in one instance: part 10 (124.28)
%include "win16/w16progm.inc"   ; Program Manager's DDE server: part 10 (124.33.2)
%include "win16/w16rare.inc"    ; Arc, Pie, TrackPopupMenu: part 11 (124.25.16)

; --- the export rows and the fixed slots, in the loader part (SPEC.md
; 124.19.1). Emitted HERE, after every handler is defined, because a row's
; part is whether its handler was declared W16LIB - which nasm can only know
; once the library part's files have been read.
section .w16ld
; The rows are COLUMNS (SPEC.md 124.19.1): each field of every row, then the
; next field - the ordinal as its low bytes then its high bytes, the handler
; (a label, so not split) as words: the same facts as rows of seven bytes,
; which lz4 packed some 1,350 bytes worse. A row is its index in every
; column (w16x_*), twice it in w16x_proc.
%assign k 0
%rep W16NX
  %ifdef w16lib_%[w16x_p_%[k]]
    %assign w16pt W16P_LIB
  %elifdef w16sys_%[w16x_p_%[k]]
    %assign w16pt W16P_SYS
  %elifdef w16tsk_%[w16x_p_%[k]]
    %assign w16pt W16P_TSK
  %elifdef w16rare_%[w16x_p_%[k]]
    %assign w16pt W16P_RARE
  %else
    %assign w16pt 0
  %endif
  %if w16x_m_%[k] = W16M_KERNEL
    %if w16x_o_%[k] = 1 || w16x_o_%[k] = 137
      %assign w16pt w16pt | W16B_NORET  ; FatalExit, FatalAppExit
    %endif
  %endif
  %ifdef w16dcf_%[w16x_p_%[k]]
    %assign w16pt w16pt | W16B_DCF
  %endif
  %ifdef w16res_%[w16x_p_%[k]]
    %assign w16pt w16pt | W16B_RES
  %endif
  %ifdef w16mdc_%[w16x_p_%[k]]
    %assign w16pt w16pt | W16B_MDC
  %endif
  %assign w16x_t_%[k] w16pt
  %ifdef w16draw_%[w16x_p_%[k]]
    %assign w16x_a_%[k] w16x_a_%[k] | W16B_DRAW
  %endif
%assign k k + 1
%endrep
%macro W16XCOL 3                ; label, field (w16x_<field>_k), shift
%1:
  %assign k 0
  %rep W16NX
    db (w16x_%2_%[k] >> %3) & 0FFh
    %assign k k + 1
  %endrep
%endmacro
w16_exports:
    W16XCOL w16x_mod, m, 0
    W16XCOL w16x_ordl, o, 0
    W16XCOL w16x_ordh, o, 8
    W16XCOL w16x_argb, a, 0
    W16XCOL w16x_part, t, 0
w16x_proc:                      ; (a handler is a label: a word column)
%assign k 0
%rep W16NX
    dw w16x_p_%[k]
  %assign k k + 1
%endrep
%ifdef PKG_MEGA
    W16PM_PART l, none              ; part 5's W16SEG thunks (124.31.3), before
%endif                              ;   w16l_end: the kept copy runs them
; GetProcAddress's names (w16api.inc's W16PROCNAME): each its module and
; ordinal, its export row's binding in w16_bind's layout, then the name as a
; pascal string; 0FFh ends them. The library part's, read through cs:
section .w16dlg
w16_pnames:
%if W16NPN > W16_NPNMAX
  %error "W16PROCNAME: more names than W16_NPNMAX"
%endif
%assign j 0
%rep W16NPN
  %assign w16f -1
  %assign k 0
  %rep W16NX
    %if w16x_m_%[k] = w16pn_m_%[j] && w16x_o_%[k] = w16pn_o_%[j]
      %assign w16f k
    %endif
    %assign k k + 1
  %endrep
  %if w16f < 0
    %error "W16PROCNAME: no export row for that module and ordinal"
  %endif
    db w16pn_m_%[j]
    dw w16pn_o_%[j]
    db w16x_a_%[w16f]
  %ifdef w16lib_%[w16x_p_%[w16f]]
    %assign w16pt W16P_LIB
  %elifdef w16sys_%[w16x_p_%[w16f]]
    %assign w16pt W16P_SYS
  %elifdef w16tsk_%[w16x_p_%[w16f]]
    %assign w16pt W16P_TSK
  %elifdef w16rare_%[w16x_p_%[w16f]]
    %assign w16pt W16P_RARE
  %else
    %assign w16pt 0
  %endif
  %ifdef w16dcf_%[w16x_p_%[w16f]]
    %assign w16pt w16pt | W16B_DCF
  %endif
  %ifdef w16res_%[w16x_p_%[w16f]]
    %assign w16pt w16pt | W16B_RES
  %endif
  %ifdef w16mdc_%[w16x_p_%[w16f]]
    %assign w16pt w16pt | W16B_MDC
  %endif
    db w16pt
    dw w16x_p_%[w16f]
  %xdefine w16pns w16pn_s_%[j]
  %strlen w16pnl w16pns
    db w16pnl, w16pns
%assign j j + 1
%endrep
    db 0xFF
w16_pnames_end:                 ; t_w16wrap skips [w16_pnames, here): data, not code
section .w16ld
w16_fixed:                      ; W16_NFIXED slots, in w16_bind's own layout
%assign k 0
%rep W16NF
    db w16f_a_%[k]
  %ifdef w16lib_%[w16f_p_%[k]]
    db W16P_LIB
  %elifdef w16sys_%[w16f_p_%[k]]
    db W16P_SYS                 ; (w16_ctlkrow, SPEC.md 124.25.18)
  %else
    db 0
  %endif
    dw w16f_p_%[k]
%assign k k + 1
%endrep
w16l_rowslot:  times W16NX dw 0     ; the bind slot each row has, 0 = none yet
w16l_missslot: times W16_NMISS dw 0 ; ...and each missing name's
w16l_end:                           ; part 5's size: the kept copy's (124.26.3)
%ifdef PKG_MEGA                     ; each section's W16SEG thunks (124.31.3),
section .w16dlg                     ;   after its last use (part 5's are
    W16PM_PART d, none              ;   above, inside its kept copy)
section .w16fp
    W16PM_PART f, none
section .w16sys
    W16PM_PART s, hdr
section .w16tsk
    W16PM_PART q, hdr
section .w16rare
    W16PM_PART r, hdr
section .text
    W16PM_IMAGE
    W16PM_PART t, cs
%endif
section .text
%define OD_TVOL w16_homev       ; SYSTEM\APPDATA on WIN16.O88's own volume
%include "os88data.inc"

; --- the window template (SPEC.md 11) ----------------------------------------
w16_tpl:
    dw 160, 120, W16_W, W16_H
    dw w16_title, w16_tpl_cls
; its CLASS (SPEC.md 11.104): every handler, and the flags it is born with
    OS88_CLASS w16_tpl_cls, 0, PAINT, w16_paint, ONKEY, w16_onkey, \
               ONCLICK, w16_onclick, ONWAKE, w16_wake, ONCLOSE, w16_onclose, \
               ONMOUSEUP, w16_onup, ONRCLICK, w16_onrclick, \
               ONTIMER, w16_ontimer, ONDRAG, w16_ondrag, \
               ONRESIZE, w16_onresize
; ...and every OWNED window's (w16wnd.inc's w16_oopen builds the template in
; w16_otpl): W_PAINT paints every pixel, and a dialog does not zoom open
; (SPEC.md 11.99.2.1)
    OS88_CLASS w16_ocls, WF_OWNBG | WF_NOANIM, PAINT, w16_paint, \
               ONKEY, w16_onkey, ONCLICK, w16_onclick, ONCLOSE, w16_onclose, \
               ONMOUSEUP, w16_onup, ONRCLICK, w16_onrclick, ONDRAG, w16_ondrag

w16_title:      db 'WIN16', 0
%ifdef PKG_MEGA
TOASTSTR w16_s_pm, 'WIN16 needs kern_mega'
%else
TOASTSTR w16_s_pm, 'WIN16 needs real mode'
%endif
w16_s_idle1:    db 'WIN16 runs Windows 3.x programs.', 0
w16_s_idle2:    db 'Double-click one in a Disk window.', 0
w16_s_loading:  db 'Loading...', 0
w16_s_running:  db 'Running', 0
w16_s_noface:   db 'Its System font could not be read.', 0
w16_s_noload:   db 'WIN16.O88 could not be read.', 0

; --- the alert (SPEC.md 75.3): MessageBox's face until S6 --------------------
%define OS88UI_ALERT 1
%define OS88UI_BANKPL                ; w16_mpsave's planes (SPEC.md 5.3.1)
%define OS88UI_AEXTRA           ; OK / Cancel (MB_OKCANCEL)
%define OS88UI_NOGLYPH
%include "os88ui.inc"

; --- the parts (SPEC.md 20.12, 124.7.1): the System font, one face a display,
; each fetched for the display the program's window is on and dropped when it
; ends. tools/w16font.py builds them from apps/win16/fonts/
%include "os88parts.inc"
    OS88_PARTS_BEGIN 12
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; W16P_SYS16: sys16.txt
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; W16P_SYS12: sys12.txt
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; W16P_SYS08: sys08.txt
      OS88_PART OP_SEG, OP_LAZY | OP_COMP     ; W16P_DLG: section .w16dlg
      OS88_PART OP_SEG, OP_LAZY | OP_COMP     ; W16P_FPU: section .w16fp
      OS88_PART OP_SEG, OP_LAZY | OP_COMP     ; W16P_LOAD: section .w16ld
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; W16P_ICONS: apps/win16/icons/
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; W16P_DCORE: build/doscore.bin
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP   ; W16P_DHOST: w16dosh.asm
      OS88_PART OP_SEG, OP_LAZY | OP_COMP     ; W16P_SYS: section .w16sys
      OS88_PART OP_SEG, OP_LAZY | OP_COMP     ; W16P_TSK: section .w16tsk
      OS88_PART OP_SEG, OP_LAZY | OP_COMP     ; W16P_RARE: section .w16rare
    OS88_PARTS_END

    OS88_IMAGE_END
