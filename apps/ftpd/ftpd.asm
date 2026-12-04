; =============================================================================
; os8088 - apps/ftpd/ftpd.asm
;
; FTPD - docs/plans/completed/NET-STACK-PLAN.md stage F, and the first thing in this system
; that makes the 5150 a SERVER rather than a client.
;
; Everything before it - the cable, Telnet, the browser, the card - had os8088
; reaching OUT. This inverts every one of those assumptions: the connection
; arrives, the far end asks the questions, and the answers come off the
; machine's own floppies. It is the answer to docs/FIELD-MACHINES.md's
; seven-step path in the other direction - a file reaches the 5150 by being
; dropped on it from a modern machine, rather than by being written to an
; image, carried, and booted.
;
; --- WHAT IT IS ---------------------------------------------------------------
; An RFC 959 server, deliberately small: one client at a time, one volume, 8.3
; names, binary transfers only. PASV and PORT both, EPSV for the clients that
; prefer it, and a UNIX-shaped LIST because that is the format every client
; parses (fd_c_syst says why that is a statement about the LISTING and not a
; claim to be Unix).
;
; --- THE ONE REAL CONSTRAINT, AND THE WHOLE SHAPE OF THIS FILE ----------------
; **A WORKER MAY NOT TOUCH A FILE** (SPEC.md 20.6 rule 7): the file slots share
; dsk_secbuf, the FAT snapshot and sch_lock, and are UI-task context only. An
; FTP server is socket-to-file BY DEFINITION, so that is not a detail here, it
; is the central design problem (docs/plans/completed/NET-STACK-PLAN.md 1.5.1).
;
; The answer is the one Frotz proved for @save (SPEC.md 61.6) and RunCPM for
; its Z80 slices (SPEC.md 74.1): **THE WORKER STAGES AND THE UI TASK COMMITS.**
;
;   worker                                    UI task (fd_wake)
;   ------                                    -----------------
;   fill fd_arg*, then [fd_req] = FR_*   -->  sees [fd_req], does the file work,
;   OSAPI_WM_WAKE                             writes fd_rst/fd_rlen,
;   poll until [fd_req] == FR_NONE       <--  clears [fd_req] LAST
;
; **[fd_req] IS THE WHOLE HANDSHAKE** and the ordering is the entire proof: the
; producer writes every argument BEFORE the flag and the consumer clears the
; flag AFTER every result, so neither ever reads a half-written answer. It is
; one byte, and a byte store is atomic on an 8086, so no lock is needed on
; either side - which matters, because the worker may not take one and the
; wake handler is the one callback that does not hold the gfx lock.
;
; OSAPI_WM_ONWAKE is what makes it possible at all: called on the UI task,
; billed to this instance, WITHOUT the gfx lock, and expressly allowed to call
; the file slots. Nothing else in the SDK is.
;
; --- EVERY BUFFER IS CLAIMED BEFORE THE WORKER EXISTS -------------------------
; OSAPI_MEM_* is not on rule 7's list either, so the staging buffer is claimed
; in fd_entry and never resized. Frotz's zi_load is the model.
;
; --- WHY A TRANSFER IS A LOOP AND NOT A STREAM --------------------------------
; The stage is bounded, so a 200KB upload is a run of stage-and-commit rather
; than one write, and the chunk is A WHOLE NUMBER OF CLUSTERS because that is
; OSAPI_FILE_APPEND's and OSAPI_FILE_READ_AT's shared precondition (SPEC.md
; 18.4.4). fd_chunk derives it from OSAPI_FILE_DFREE at the start of every
; transfer rather than baking it in - a hard-disk partition picks its cluster
; size from its capacity (SPEC.md 52.3) while a floppy is 512, and the volume
; can change under a CWD between two transfers.
;
; Every proc here is a near proc with a near `ret`: the kernel reaches a
; callback through the dispatcher in the package's own header (SPEC.md 20.1),
; and a `retf` returns into the loader's stack frame.
; =============================================================================

%include "os88api.inc"
%include "netpkg.inc"               ; ...THE DRIVER'S OWN HEADER, the same file
                                    ; drivers/ether/ether.asm includes, so the
                                    ; two ends cannot drift (SPEC.md 20.11)

    OS88_HEADER 'FTPD', fd_entry, 1, OS88_STACK_384 | OS88_HIGH | OS88_HIGHMEM
                                ; THE WORKER'S STACK, declared
                                ; rather than defaulted (SPEC.md 8.7):
                                ; MEASURED +150 after a whole
                                ; FTP session, 220 on the 5150;
                                ; fd_worker's own chain is 90
                                ; and the rest is the driver
                                ; over the 64-byte interrupt floor
                                ; that is 214, and 384 gives 1.79x
    OS88_ICON16
    ; 16 mask rows (the white underlay), then 16 of ink: a disk platter with
    ; an arrow leaving it - the machine's own storage, served outwards.
    dw 0x0000
    dw 0x0FF0
    dw 0x3FFC
    dw 0x7FFE
    dw 0x7FFE
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0x7FFE
    dw 0x7FFE
    dw 0x3FFC
    dw 0x0FF0
    dw 0x0000
    dw 0x0000
    dw 0x0000
    dw 0x0FF0
    dw 0x300C
    dw 0x4002
    dw 0x4002
    dw 0x8001
    dw 0x8181
    dw 0x83C1
    dw 0x8FF1
    dw 0x83C1
    dw 0x4181
    dw 0x4002
    dw 0x300C
    dw 0x0FF0
    dw 0x0000
    dw 0x0000
    OS88_ICON16_END

; --- geometry ----------------------------------------------------------------
FD_W        equ 400
FD_H        equ 176
FD_PAD      equ 4
FD_BTNW     equ 72
FD_BTNH     equ 14
FD_ROLBL    equ 9                   ; 'Read Only' in cells, so the Setup
                                    ; button's floor can be derived rather
                                    ; than guessed at
FD_TEXTX    equ 8                   ; **THE TEXT PEN, AND IT IS 8-ALIGNED.**
                                    ; WF_SNAP makes the content origin a
                                    ; multiple of 8 (SPEC.md 11.94), so a pen
                                    ; at origin+8 is aligned and every run here
                                    ; takes font_run's SINGLE-STORE path - the
                                    ; one that writes each cell old-to-final in
                                    ; one store, so a line is never momentarily
                                    ; blank. It was FD_PAD (4), which is 4 mod
                                    ; 8 for every window position on every
                                    ; adapter and could NEVER take that path
                                    ; (os88line.inc's own header is the same
                                    ; finding about the browser's location bar)
FD_ROWH     equ 8                   ; the log's line pitch
FD_LOGN     equ 15                  ; ...and how many lines it keeps. It was 10,
                                    ; and the SPLIT (SPEC.md 77.32/.35/.39)
                                    ; grew a transfer's record from two lines
                                    ; to five - so a STOR and the LIST after it
                                    ; pushed the RATE, which is the one line
                                    ; anybody actually wants, off the top.
                                    ;
                                    ; **FD_H IS THE FRAME AND THE LOG LIVES IN
                                    ; THE CONTENT BOX.** os88api.inc says it at
                                    ; W_H - "frame height, INCLUDES TITLE BAR"
                                    ; - so the room is FD_H - TITLE_H = 158 and
                                    ; not 176. Sixteen ran four pixels past the
                                    ; bottom border and the field saw the last
                                    ; line drawn outside the window. The gate
                                    ; below is the fix; the number is just the
                                    ; number that passes it.
FD_LOGW     equ 44                  ; characters per line, NUL included below
FD_LOGSZ    equ (FD_LOGW + 1) * FD_LOGN

; --- and the log has to FIT, which is not a thing to work out by hand --------
; fd_log_y puts row 0 at FD_PAD + FD_BTNH + 4 + FD_ROWH + 4 into the content
; box, and fd_log_row steps FD_ROWH per row from there. Anything past the box
; is drawn outside the window - clipped on a repaint, but painted over the
; desktop by the incremental path that owns its own clip (SPEC.md 77.33).
FD_LOGY     equ FD_PAD + FD_BTNH + 4 + FD_ROWH + 4
%if FD_LOGY + FD_LOGN * FD_ROWH > FD_H - TITLE_H
    %error "FD_LOGN: the log runs past the FTP window's content box"
%endif

; --- the server's own state --------------------------------------------------
FD_OFF      equ 0                   ; not serving
FD_LISTEN   equ 1                   ; port 21 is open, nobody has called
FD_CTRL     equ 2                   ; a client is connected
FD_ERR      equ 3                   ; it could not start, and [fd_msg] says why

; -----------------------------------------------------------------------------
; TWO STATES, AND THEY MUST NOT SHARE A BYTE
;
; **HOW THE DATA CONNECTION IS BEING MADE** and **WHAT IS BEING TRANSFERRED**
; are independent, and the first version of this file held them in one byte.
; The sequence a real client sends is PASV, then RETR - so `fd_c_list` set the
; byte to FX_LIST over the FX_PASV that PASV had just put there, and
; fd_data_ready then had no idea a listener was armed. It never accepted, the
; client sat on a connection nobody answered, and the transfer timed out with
; the control connection perfectly healthy and a 150 already sent.
;
; It is the shape SPEC.md 48.22.1 is about - a flag written into a field that
; already means something - and it fails the same way: silently, at the far
; end, in a state every earlier reply says is fine.
; -----------------------------------------------------------------------------
DM_NONE     equ 0                   ; no data connection is arranged
DM_PASV     equ 1                   ; a listener is armed, waiting to accept
DM_PORT     equ 2                   ; connecting out to the client's PORT
DM_UP       equ 3                   ; ...and it is connected

FX_NONE     equ 0
FX_LIST     equ 1                   ; sending a directory listing
FX_RETR     equ 2                   ; sending a file
FX_STOR     equ 3                   ; receiving a file

; --- the file requests the worker posts to the UI task -----------------------
FR_NONE     equ 0
FR_LIST     equ 1                   ; fill the stage with listing lines
FR_RDCHK    equ 2                   ; does this file exist, and how big is it?
FR_READ     equ 3                   ; a chunk at [fd_foff] into the stage
FR_WCREATE  equ 4                   ; create the file with the stage's bytes
FR_WAPPEND  equ 5                   ; ...and append the stage's bytes to it
FR_DELE     equ 6
FR_MKD      equ 7
FR_RNFR     equ 8                   ; check the source exists, bank the name
FR_RNTO     equ 9
FR_CWD      equ 10
FR_PWD      equ 11                  ; render the current path into the stage
FR_SIZE     equ 12
FR_RMD      equ 13

; --- which face the content box is showing (SPEC.md 77.12) -------------------
; A PAGE and not a flag, because there are three of them now and there will be
; more: the About panel was `[fd_abon]`, one byte meaning one thing, and the
; moment Setup arrived that byte had to answer a question it was not shaped
; for. Pages are drawn by fd_draw_all and nothing else knows they exist.
FP_LOG      equ 0                   ; the command log - the working face
FP_SETUP    equ 1                   ; the settings, backed by FTPD.CFG
FP_ABOUT    equ 2                   ; the credits

FD_CTL      equ 512                 ; the control line buffer
FD_OUT      equ 256                 ; ...and the reply being composed
FD_NAMEMAX  equ 13                  ; an 8.3 name and its NUL
FD_PATHMAX  equ 128                 ; the longest path an argument may carry
; -----------------------------------------------------------------------------
; THE STAGE IS IN OUR OWN BSS AND IT CANNOT BE A HEAP CLAIM
;
; It was one, and that is a design this door forbids: OSAPI_DRV_CALL is an **X
; STUB** - it puts the CALLING PACKAGE's segment in ES, because a socket
; verb's buffer is the package's and the driver has to be able to read it
; (kernel/driver.inc, drv_pkg_call_x). So `mov es, [claim]` before a NETV_SEND
; is simply overwritten, and the driver reads the same offset out of OUR
; IMAGE instead.
;
; It fails in the most confusing way available: a LIST answered 227, 150 and
; 226 exactly as it should, and delivered four rows of the package's own
; header and code - which reads as memory corruption rather than as a wrong
; segment register, because the bytes really are ours.
;
; A claim is still right for the FILE half (the file slots are N stubs and
; keep the caller's ES), so the alternative was a claim plus a copy at every
; socket call. In our own segment BOTH halves reach it directly, the ES/DS
; twins of every append helper disappear, and the cost is that the package's
; region is FD_STGSZ bigger - which it would have been anyway, one claim over.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; FD_WDOG_T - how long a transfer may move NOTHING before it is abandoned
;
; **A STALLED TRANSFER USED TO HOLD ITS SOCKET FOR EVER**, and that is what
; wedged the server in the field (SPEC.md 77.19): the stack has NET_SOCKS = 4
; handles in total, the listener holds one and a control connection another,
; so ONE abandoned data socket means the next session can log in and cannot
; open a data connection - LIST fails and the client is dropped, which reads
; as "the server broke" rather than "the last transfer did". Restarting the
; app cleared it, which is exactly the shape of a leak.
;
; 90 seconds at 18.2065 Hz. It is deliberately LONG: the thing being waited
; for is a 4.77MHz machine committing 8KB to an MFM disk while the peer
; retransmits, and a watchdog that fires during honest slow progress is worse
; than no watchdog at all. It only ever fires on a connection that has moved
; NOTHING for a minute and a half.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; FD_CIDLE_T - how long a CONTROL connection may say nothing at all
;
; **A CLIENT THAT VANISHES WITHOUT CLOSING HOLDS THE SERVER FOR EVER**, and
; SPEC.md 77.19.1 named this door and deliberately left it shut - "nothing in
; the field report points at it". Something does now: the gate measured a
; server taking **91 seconds** to come back after a client disappeared
; mid-transfer, which is FD_WDOG_T's ninety and not a detection. fd_ctl_poll
; only learns the peer is gone if the peer SAYS so, and a vanished one says
; nothing: the socket stays ESTABLISHED with no data on it, for ever.
;
; 120 seconds, and the number is short because this server takes ONE client
; (77.4): a dead session does not inconvenience its own owner, it locks
; everybody out. The usual 300-900s of a multi-session server would be
; reasoning from a shape this does not have. A client that is genuinely idle
; and still there sends NOOP keepalives - every one of them resets this - so
; what 120s costs a live session is nothing.
; -----------------------------------------------------------------------------
FD_RXHOLD   equ 2                   ; ticks: a STOR polls a quiet wire this long
                                    ; after its last bytes (SPEC.md 77.55)
FD_YIELD_T  equ 273                 ; ticks: 15s. How long the session holding
                                    ; the server must have been SILENT before
                                    ; a knock displaces it. Short, because the
                                    ; cost of being wrong is asymmetric: taking
                                    ; a live-but-thinking client's place costs
                                    ; it one reconnect, where refusing a real
                                    ; one locks the machine out until a
                                    ; watchdog fires two minutes later.
FD_CIDLE_T  equ 2184                ; ticks: 120s at 18.2065 Hz

FD_TXTRY    equ 64                  ; how many times fd_reply will re-offer a
                                    ; reply the wire would not take. A reply is
                                    ; tens of bytes against SK_TXCAP's 512, so
                                    ; one refusal means the wire is busy this
                                    ; instant and the next pass will do; 64
                                    ; yields is ~44ms on the target and still
                                    ; bounded against a peer that has gone.
FD_WDOG_T   equ 1638                ; ticks: 90s at 18.2065 Hz

; -----------------------------------------------------------------------------
; FD_STGSZ - the staging buffer, and THE SINGLE BIGGEST LEVER ON THROUGHPUT
;
; A power of two at least a cluster wide, so fd_setchunk's rounding always
; leaves a whole number of clusters on every volume this kernel mounts
; (SPEC.md 52.3 caps a cluster at 8KB). That is the CORRECTNESS constraint,
; and it was the only reason recorded when this was 8192.
;
; **IT IS ALSO THE NUMBER OF SEEKS A TRANSFER PAYS** (SPEC.md 77.21). One
; append is two FAT flushes plus a directory write, so the head leaves the
; data area and comes back several times PER CHUNK - and on the ST-225 the
; field reports from, a seek is ~65ms against ~10ms for a sector. The
; overhead is per APPEND and does not shrink with the chunk, so the chunk is
; what divides it: 8KB made a 126KB upload sixteen appends and about
; 7KB/s, which is 18 seconds - longer than WinSCP's 15-second control
; timeout, so it never finished. Four appends instead of sixteen is the
; whole fix.
;
; **AND IT IS ALSO HOW LONG THE DATA CONNECTION GOES SILENT** (SPEC.md
; 77.24), which is the reason it came back DOWN. The worker reads a whole
; chunk quickly and then stops reading while the UI task writes it, so the
; chunk is the length of the gap: ~1.2s at 8KB and ~4.8s at 32KB on the
; field machine. A client watching its data connection is what normally
; keeps it from timing out mid-transfer, and long silences are what break
; that - so the number that made the fewest appends made the WORST gaps,
; and the field measured the appends to be worth nothing anyway.
;
; A word still bounds it - [fd_sfill] and [fd_sout] are words, so 65536
; would be zero in one - but that ceiling is no longer the binding one.
; -----------------------------------------------------------------------------
%ifndef FD_STGSZ                     ; `make ftpspeed` builds a 32K arm
FD_STGSZ    equ 8192                ; with -DFD_STGSZ= (SPEC.md 77.50)
%endif
; --- THE SECOND STAGE IS A HEAP CLAIM, AND OPTIONAL --------------------------
; Stage 0 is `fd_stage`, in our own bss, and is always there. Stage 1 is
; `OSAPI_MEM_CLAIM`'s, taken in the entry proc, and **the server runs perfectly
; well without it** - one stage is the pre-77.41 behaviour, which worked.
;
; It used to have to be bss. `OSAPI_DRV_CALL` goes through the X stub, which
; overwrites ES with the caller's DS, so a stage anywhere else was read out of
; our own image instead (SPEC.md 77.10) - and the file API was never the
; problem, because the N stub hands ES straight through. `OSAPI_DRV_CALL_AT`
; (SPEC.md 20.11.2) is the same routine reached through the ordinary slot,
; which leaves ES alone: eight bytes of API table, and it is what lets an
; OPTIONAL 8KB stop being 8KB a small machine has to find before it can run
; the server at all.
;
; **We own the ES we pass now**, so every verb that touches a stage sets it
; explicitly and puts it back. The claim was PINNED (the default, SPEC.md 66)
; on the fear that a movable one could be relocated at a park point with the
; driver holding its segment - and the driver holds none: NETV_SEND/RECV copy
; and return, and the worker parks only at OSAPI_TASK_ALIVE with fd_step done.
; It MOVES since NO-PINNING A3 (fd_reloc, SPEC.md 77.51.1).
FD_STGKB    equ FD_STGSZ / 1024

; --- FD_WSEQF - A STOR IS A HELD, KEPT STREAM (SPEC.md 77.50) ---------------
; Every chunk used to be COMMITTED - a FAT write and the directory entry, and
; on a hard disk the head leaving the data for cylinder 0 and coming back,
; once per FD_STGSZ. That is the clicking the field heard and most of the
; time a STOR spent on a fast machine. HELD writes the data and grows an
; unlinked chain; KEPT lets the hold outlive this package's wake on a FIXED
; disk (SPEC.md 18.4.9.3), so nothing is committed until FD_CKPT has gone by,
; the transfer ends, or the user does anything at all. A crash loses at most
; the bytes since the last checkpoint - unlinked, so never a wrong file.
; `make ... FTPPLAIN=1` is the per-chunk commit back, for the A/B.
%ifdef FTPPLAIN
FD_WSEQF    equ 0
%else
FD_WSEQF    equ WSEQF_HELD | WSEQF_KEEP
%endif
FD_CKPT     equ 262144              ; bytes between checkpoints

; --- FD_BIGSZ - STOR COMMITS 32KB AT A TIME (SPEC.md 77.50.2, 77.50.3) -----
; Measured on both machines the field has. A 286, 737,280 bytes to its hard
; disk: 8KB kept 81.9 KB/s, 32KB kept 92.2 - the 32KB stage writes at the
; drive's own rate. A 5150 (86Box): kept 8KB 34.3 KB/s against the plain
; per-chunk server's 31.4-32.1, and kept 32KB measured once at 36.0. The
; 8088 had kept 8KB on two refusals (77.21, 77.24), both taken against a
; server whose commits cost a second each and neither true of the kept
; stream, so every CPU claims a 32KB stage for STOR - and RETR reads into it
; too (77.51); LIST keeps the 8KB one in our segment. A refused claim is the
; 8KB server, which works. Not
; 64KB: [fd_sfill] and the commit's CX are words. `-DFD_NOBIG` (ftpspeed's
; 8KB arms) or a bigger FD_STGSZ turns it off.
FD_BIGSZ    equ 32768
%ifdef FD_NOBIG
FD_TIER     equ 0
%elif FD_STGSZ < FD_BIGSZ
FD_TIER     equ 1
%else
FD_TIER     equ 0
%endif

; --- FD_STG2 - AND IT IS 0, BECAUSE THE MACHINE CANNOT OVERLAP THEM ---------
; **THE SECOND STAGE WORKS AND BUYS NOTHING** (SPEC.md 77.41.2). The field ran
; it: `wait` fell from 11,554ms to 198 and `pass` from 168 to 12, so the worker
; really did stop waiting for the commit - and the wall clock did not move by
; one byte per second, 30455 both ways.
;
; It cannot. `dsk_xfer` raises `[sch_lock]` across every `int 13h` (SPEC.md
; 12.8's header says so in as many words: "a file operation freezes the
; machine, and that is by design"), so while the UI task is writing, NO TASK
; RUNS. There is no concurrency for a second buffer to exploit. The disk time
; did not disappear, it moved out of `wait` - where the worker was parked with
; its bracket closed - into `net`, where the worker sits inside fd_step with
; FT_STEP open and gets frozen mid-pass.
;
; Set it to 1 and the whole path comes back, which is worth exactly as much as
; the day the disk stops holding the scheduler.
FD_STG2     equ 0
FD_CDMAX    equ 16                  ; how deep CWD can go and still come back.
                                    ; **CDUP NEEDS A STACK BECAUSE THE KERNEL
                                    ; CANNOT ANSWER IT.** OSAPI_FILE_FIND never
                                    ; reports '..': dsk_find's species filter
                                    ; drops the on-disk dot links outright, and
                                    ; the synthesized type-3 parent row is
                                    ; disk_mount's LISTING (SPEC.md 19.5), which
                                    ; is a different thing a package cannot
                                    ; reach. OSAPI_FILE_GOTO_QM takes a cluster, so
                                    ; the only way back up is to have kept the
                                    ; one we came from - which the walker that
                                    ; went down is the only thing that knows.
FD_PASVP    equ 2048                ; the passive port, plus a rotating count.
                                    ; ROTATING because a client that finishes
                                    ; one transfer and starts another leaves
                                    ; the last port in TIME_WAIT on ITS side
FD_PASVN    equ 8
; --- what on the face is behind the glass (SPEC.md 77.14) --------------------
; A BITMASK AND NOT ONE FLAG. It was `[fd_ldirty]`, so a Read Only tick - one
; 12px box - redrew the button, the status line and all ten log rows, and a
; single arriving log line redrew the whole face. Each bit is spent by the one
; routine that owns those pixels.
FDD_BTN     equ 0x01                ; the Start/Stop button
FDD_RO      equ 0x02                ; the Read Only box
FDD_STAT    equ 0x04                ; the status line
FDD_LOG     equ 0x08                ; ...and [fd_lognew] rows have arrived
FDD_MACH    equ 0x20                ; the Setup page's whole-machine tick, its
                                    ; ONE 12px box - FDD_RO is the other one on
                                    ; that page (SPEC.md 77.44)
FDD_PAGE    equ 0x10                ; ...or the whole content box, because the
                                    ; PAGE changed. It is a bit of its own and
                                    ; not "all four": leaving Setup returns to
                                    ; FP_LOG, where the incremental path would
                                    ; letter the arrived rows and leave the
                                    ; Setup page's pixels underneath them
FDD_ALL     equ 0x3F

FD_CFGSZ    equ 256                 ; FTPD.CFG, read and composed whole. It is
                                    ; a settings file and not a document: if
                                    ; it ever needs more than this, the thing
                                    ; that grew wants a file of its own

FTP_PORT    equ 21

; =============================================================================
; ENTRY
; =============================================================================
fd_entry:
    push si
    mov si, fd_tpl
    call OSAPI_WM_CREATE
    jc .out
    mov [fd_win], bx
    ; OUR REGION MAY MOVE (SPEC.md 66.6.1). Here, and not beside the
    ; worker's declaration: a package with NO worker is the case that
    ; moves most easily, and putting this at the spawn left exactly
    ; those runs declaring nothing - measured, by the row that reads
    ; MC_RLOC back out of the kernel's own table. The NOKEEP form, and
    ; ABOVE the `mov al, 1` it used to sit below: nothing here is owed
    ; the AX, DX or flags it spends (the entry proc ends in its own clc,
    ; and DX's instance index is read by nobody below).
    ;
    ; **BX IS [fd_win] FROM HERE TO THE END** and is never reloaded:
    ; every slot called below preserves every register but its outputs,
    ; and none of them outputs BX (apps size pass 2).
    OS88_REGION_MOVABLE_NOKEEP
    ; --- the SECOND STAGE, if this machine has the room (SPEC.md 77.41) ----
    ; A REFUSAL IS A NORMAL PATH (PERFORMANCE.md rule 6): [fd_stg2] stays 0,
    ; fd_handoff never flips, and the server is the single-stage one that
    ; worked before - slower on a STOR and correct in every other way. Here
    ; rather than at the first STOR because the entry proc is UI-task context
    ; and a claim from a worker is not something SPEC.md 20.6 rule 7 allows.
%if FD_STG2
    mov ax, FD_STGKB * 64
    push bx                         ; (BX is the window: the loader shows it)
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P            ; out DX = the base segment
    pop bx
    jc .nostage2
    mov [fd_stg2], dx
    mov ax, fd_reloc                ; it moves too, fd_bigseg's reason
    call OSAPI_MEM_MOVABLE
.nostage2:
%endif
    mov word [fd_bigseg], 0         ; ...and STOR's stage (77.50.2, 77.50.3)
    mov word [fd_wstg], FD_STGSZ
    mov byte [fd_ckpn], FD_CKPT / FD_STGSZ
%if FD_TIER
    mov ax, (FD_BIGSZ / 1024) * 64
    push bx
    mov bl, MEMP_CLAIM
    call OSAPI_MEM_P            ; a whole number of KB, so 512-aligned
    pop bx
    jc .nobig                       ; refused: the 8KB server, which works
    mov [fd_bigseg], dx
    mov ax, fd_reloc                ; ...AND IT MOVES (NO-PINNING A3, SPEC.md
    call OSAPI_MEM_MOVABLE          ; 77.51.1): fd_reloc's header
    mov word [fd_wstg], FD_BIGSZ
    mov byte [fd_ckpn], FD_CKPT / FD_BIGSZ
.nobig:
%endif
    mov si, fd_menus                ; SI is the entry proc's own, pushed at
    call OSAPI_MENU_SET             ; the top and popped at .out
    call fd_cfg_load                ; SYSTEM\APPDATA\FTPD.CFG, if the disk has
                                    ; one. UI-task context, which the entry
                                    ; proc is - the worker does not exist yet
    mov si, fd_l_ready
    call fd_log
    clc
.out:
    pop si
    ret

; =============================================================================
; DRAWING
;
; The window is a status line, a Start/Stop button, a Read Only check box and
; a log of the last FD_LOGN command lines. Every text element is ONE OPAQUE
; font_run (SPEC.md 6.1): the run's own background is the erase, so there is
; no fill-then-letter pair to blank a line while it is drawn and no
; granularity failure to gate against (SPEC.md 11.3).
; =============================================================================

; --- fd_layout - every rect, from the LIVE content box -----------------------
; Re-derived on every paint rather than stored, because a window can be
; resized, moved across an extended desktop's seam or find itself on an
; adapter of a different size (SPEC.md 39.7/11.98) - and a control drawn from
; a remembered rect is one the hit-test cannot find.
fd_layout:
    push ax
    push bx
    push cx
    push dx
    mov bx, si
    call OSAPI_WM_CONTENT           ; AX = left, DX = top
    mov [fd_ox], ax
    mov [fd_oy], dx
    mov bx, si
    call OSAPI_WM_GEOM              ; CX = width, DX = height - and it takes BX,
    mov [fd_cw], cx                 ; which WM_CONTENT has spent
    mov [fd_ch], dx
    ; the button, top-left
    mov ax, [fd_ox]
    add ax, FD_PAD
    mov [fd_btn], ax
    add ax, FD_BTNW - 1
    mov [fd_btn+4], ax
    mov ax, [fd_oy]
    add ax, FD_PAD
    mov [fd_btn+2], ax
    add ax, FD_BTNH - 1
    mov [fd_btn+6], ax
    ; the Read Only box, to its right
    mov ax, [fd_ox]
    add ax, FD_PAD + FD_BTNW + 8
    mov [fd_rob], ax
    add ax, 11
    mov [fd_rob+4], ax
    mov ax, [fd_oy]
    add ax, FD_PAD + 2
    mov [fd_rob+2], ax
    add ax, 11
    mov [fd_rob+6], ax
    ; --- the Setup button, RIGHT-ALIGNED in the same row -------------------
    ; Right-aligned rather than laid at a constant, because the window can be
    ; grown and the toolbar's two left-hand controls cannot: a button pinned
    ; at x=182 leaves a widening gap on its right for the rest of the
    ; session. The FLOOR is what keeps it off the Read Only label when the
    ; window is dragged the other way - the label has nowhere else to go.
    mov ax, [fd_ox]
    add ax, [fd_cw]
    sub ax, FD_PAD + 1
    mov [fd_setb+4], ax
    sub ax, FD_BTNW - 1
    mov bx, [fd_rob+4]              ; the box's right edge...
    add bx, 6 + FD_ROLBL*8 + 8      ; ...its label, and a gap
    cmp ax, bx
    jae .setbx
    mov ax, bx
.setbx:
    mov [fd_setb], ax
    add ax, FD_BTNW - 1
    cmp ax, [fd_setb+4]             ; a floor may have pushed the right edge
    jbe .setbw                      ; past where it was
    mov [fd_setb+4], ax
.setbw:
    mov ax, [fd_btn+2]              ; the same row as Start, exactly
    mov [fd_setb+2], ax
    mov ax, [fd_btn+6]
    mov [fd_setb+6], ax
    jmp fd_x4
    nop                             ; **A PARITY PAD, AND NOT DEAD CODE BY
                                    ; ACCIDENT.** Apps size pass 2 took an ODD
                                    ; number of bytes out of the cold code above
                                    ; every hot routine (os88_rseq, the worker,
                                    ; fd_step, the send/receive stages, fd_wake
                                    ; and the reads and writes), so each of them
                                    ; moved to the other parity from the one it
                                    ; has been measured at. An 8088 does not
                                    ; care; an 8086 or a 286 fetches a word, and
                                    ; a branch target at an odd address costs
                                    ; it. This byte puts all of them back

; --- fd_paint - W_PAINT: SI = window, gfx lock held --------------------------
%ifdef FTPDBG                       ; the split's clock and nothing else's
%include "os88pit.inc"              ; pit_now - the clock SPEC.md 72.15.1 built
                                    ; for the driver, shared (SPEC.md 77.32)
%endif
%include "os88rseq.inc"             ; os88_rseq - READ_AT's registers on
                                    ; READ_SEQ's walk (SPEC.md 18.4.8.1)

; =============================================================================
; THE SPLIT - where a transfer's time goes ABOVE the driver (SPEC.md 77.32)
;
; ETHER.DRV's profiler stops at the package door, and the field's first full
; measurement put FIFTY-SEVEN PERCENT of a transfer on the far side of it: the
; whole stack accounted for 43%, and nothing at all said what the other 13.5
; seconds were. Optimising inside the driver can win at most the 43%.
;
; So three brackets, on the three things this package does with the time:
;
;   FT_DISK  the file calls - READ_AT, WRITE, APPEND. The UI task's, and the
;            one thing here that turns a floppy motor
;   FT_STEP  fd_step, the worker's whole turn: every socket verb, the drain
;            loop and the poll that finds nothing
;   FT_DRAW  fd_paint and the log, which hold the gfx lock
;
; and the wall clock minus the three is the SCHEDULER - time this package was
; not running at all. It is measured the same way, with the same clock, so a
; number here and a number from netbench are in the same unit and can be
; added.
;
; ALWAYS ON, like the driver's: a bracket is ~25us against stages that are
; per-CHUNK and per-TURN, so a 300KB transfer pays a few tens of milliseconds
; out of twenty seconds. A split that needs a special build is a split the
; person with the 8088 cannot take.
; =============================================================================
FT_DISK     equ 0
FT_STEP     equ 1
FT_DRAW     equ 2
FT_DFREE    equ 6               ; ...and the two things fd_wake does BESIDES the
FT_GLASS    equ 7               ; request (SPEC.md 77.39). `wake` came back at
                                ; 11,319 against `disk` 3,592 and `draw` 33, so
                                ; 7,694ms is in this callback and outside the
                                ; handler - and these are the only two calls in
                                ; it big enough to be that. DFREE is asked on
                                ; EVERY request behind a comment claiming it
                                ; costs nothing; GLASS wraps the WHOLE of
                                ; fd_paint_now, lock and unlock included, where
                                ; FT_DRAW only ever covered the drawing inside
                                ; it - and gfx_unlock is where the kernel's
                                ; file-progress widget is TAKEN DOWN (SPEC.md
                                ; 12.8), which is the thing the field can see
                                ; happening
FT_WAKE     equ 5               ; ...AND THE WHOLE UI-TASK CALLBACK, entry to
                                ; exit (SPEC.md 77.38).
                                ; disk and draw are the two things
                                ; fd_wake was ASSUMED to spend its time on, and
                                ; three rounds of measurement rested on that
                                ; assumption. This one brackets the callback
                                ; entry to exit and settles it: `wake` minus
                                ; `disk` minus `draw` is what fd_wake does that
                                ; nobody named, and if `wake` comes out at
                                ; disk+draw then the missing time is not in
                                ; this package at all. OVERLAPS both, and is
                                ; contained in the worker's `wait`
FT_WAIT     equ 3               ; ...and the two halves of the SCHEDULER block,
FT_IDLE     equ 4               ; because "the wall minus the three" turned out
                                ; to be 43% of a transfer and naming it as
                                ; "not running" is not naming it (SPEC.md
                                ; 77.35). Each brackets one of fd_worker's two
                                ; naps: WAIT is napping with a file request out
                                ; with the UI task, IDLE is napping because the
                                ; last pass moved no bytes.
                                ;
                                ; **WAIT OVERLAPS DISK ON PURPOSE.** The UI
                                ; task is what runs during it, so `wait` is the
                                ; commit plus the handshake either side of it
                                ; and `wait - disk` is the part that is
                                ; latency rather than floppy. Nothing else
                                ; here overlaps: step + draw + wait + idle is
                                ; the wall, and what is left over is other
                                ; tasks
FT_CMAX     equ 8               ; NOT a bracket: t0s holds the open COMMIT's
                                ; start and tms the LONGEST one (SPEC.md
                                ; 77.50). A total over commits is `disk`; what
                                ; a seek-bound disk shows is the worst one
FT_N        equ 9
%ifdef FTPDBG                   ; ...and what the knob's bss costs: the two
FD_DBG      equ 1               ; pass counters (8), the gap pair and the
%else                           ; commit counters (8) and the brackets
FD_DBG      equ 0               ; (FT_N * 8). A shipping build lays out none
%endif                          ; of it - every reader is FTPDBG's

; **GATED, AND THIS REVERSES 77.32's "ALWAYS ON"** (SPEC.md 77.43). That
; decision was right while the split was finding things - "a split that needs
; a special build is a split the person with the 8088 cannot take" - and it
; found all of them: the tick, the standing, the handshake, DFREE, and the
; overlap that could not exist. A shipping FTP server does not want six lines
; of instrumentation under every transfer, and the brackets are not free
; either. `make ... FTPDBG=1` brings the whole apparatus back.
%ifdef FTPDBG
%macro FT_B 1
    push ax
    mov al, %1
    call fd_tbeg
    pop ax
%endmacro
%macro FT_E 1
    push ax
    mov al, %1
    call fd_tend
    pop ax
%endmacro
%else
%macro FT_B 1
%endmacro
%macro FT_E 1
%endmacro
%endif

; --- THE BODIES ARE THE KNOB'S TOO --------------------------------------------
; 77.43 gated the macros and the CALLS, and left fd_tbeg, fd_tend, fd_tzero,
; fd_tms_ms, its two 32-bit helpers and fd_log_split assembling into every
; shipping image with nothing reaching them but fd_tzero - which zeroed and
; stamped the brackets once per transfer for nobody to read. The gap pair in
; fd_count went with them: the `gap Ns` suffix is the knob's, so a shipping
; build no longer asks the tick on every SEND and every RECV.
%ifdef FTPDBG
; --- fd_tbeg / fd_tend - AL = a stage. Both preserve everything, flags too --
fd_tbeg:
    pushf
    push ax
    push bx
    push dx
    mov bl, al
    xor bh, bh
    shl bx, 1
    shl bx, 1
    call pit_now
    mov [fd_t0s+bx], ax
    mov [fd_t0s+bx+2], dx
    pop dx
    pop bx
    pop ax
    popf
    ret

fd_tend:
    pushf
    push ax
    push bx
    push dx
    mov bl, al
    xor bh, bh
    shl bx, 1
    shl bx, 1
    call pit_now
    sub ax, [fd_t0s+bx]
    sbb dx, [fd_t0s+bx+2]
    add [fd_tms+bx], ax
    adc [fd_tms+bx+2], dx
    pop dx
    pop bx
    pop ax
    popf
    ret

; --- fd_tzero - a transfer is one measurement, not the session's total ------
; **AND EVERY STAGE RESTARTS FROM NOW.** fd_xstart is reached from inside
; fd_step - a STOR command is parsed there - so FT_STEP's bracket is already
; OPEN around the call that got here, and the clear below just put a zero in
; its start value. Its FT_E then measures from the epoch: the first run of
; this reported `net 95223` for a one-second transfer, which is the same
; mistake ETHER.DRV's prof_start made and is fixed the same way. A stage that
; is NOT open has its stamp overwritten by its own FT_B anyway.
fd_tzero:
    push ax
    push cx
    push dx
    push di
    push es
    push ds
    pop es
    mov di, fd_t0s
    mov cx, FT_N * 8
    xor al, al
    cld
    rep stosb
    call pit_now
    mov di, fd_t0s
    mov cx, FT_N
.stamp:
    mov [di], ax
    mov [di+2], dx
    add di, 4
    loop .stamp
    pop es
    pop di
    pop dx
    pop cx
    pop ax
    ret

; --- fd_tms_ms - stage BX (already *4) -> DX:AX milliseconds ---------------
; counts * 5 / 5966 is counts / 1193.2, which is 838ns to fifteen parts per
; million - and both halves stay inside 32 bits, where `counts * 838` laps at
; 4.3 seconds (PERFORMANCE.md Part 6 rule 3)
fd_tms_ms:
    push cx
    push si
    mov ax, [fd_tms+bx]
    mov dx, [fd_tms+bx+2]
    mov cx, 5
    call fd_mul32
    mov cx, 5966
    call fd_div32
    pop si
    pop cx
    ret

; --- fd_mul32 - DX:AX *= CX (16-bit result per half, the top is discarded) --
fd_mul32:
    push bx
    push si
    mov si, dx
    mul cx                      ; DX:AX = low * CX
    mov bx, dx
    push ax
    mov ax, si
    mul cx                      ; AX = high * CX (its own overflow is a span
    add ax, bx                  ; of TWELVE MINUTES - CX is 5, so the high
                                ; half laps at 13108 ticks - and fd_tms_ms is
                                ; its only caller, under FTPDBG alone)
    mov dx, ax
    pop ax
    pop si
    pop bx
    ret

; --- fd_div32 - DX:AX /= CX -------------------------------------------------
fd_div32:
    push bx
    push si
    mov si, ax
    mov ax, dx
    xor dx, dx
    div cx
    mov bx, ax
    mov ax, si
    div cx
    mov dx, bx
    pop si
    pop bx
    ret
%endif                              ; FTPDBG: the split's bodies

; --- THE SHARED EPILOGUE LADDER ----------------------------------------------
; Most routines here push some leading run of AX BX CX DX SI DI ES, in that
; order, and end by popping it back. They `jmp` to the rung that pops what they
; pushed rather than each carrying its own copy (a clc/stc goes BEFORE the
; jump: a pop writes no flag). NOT on the transfer path: fd_send_stage,
; fd_recv_stage, fd_step, fd_wake, fd_do_read/_write and everything they call
; per pass keep their own epilogues, so the loop the KB/s is measured on does
; not gain a jump.
fd_x7:  pop es
fd_x6:  pop di
fd_x5:  pop si
fd_x4:  pop dx
fd_x3:  pop cx
fd_x2:  pop bx
        pop ax
        ret

fd_paint:
    FT_B FT_DRAW                    ; the gfx lock is held for all of this
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call fd_layout
    call fd_draw_all
    call fd_promise                 ; a full paint settles the face, so the
                                    ; window may be banked again - and this is
                                    ; where the promise comes BACK after a
                                    ; covered server withdrew it. fd_draw_all
                                    ; leaves FDD_LOG set for a line the worker
                                    ; claimed mid-paint, and the predicate
                                    ; reads that correctly (SPEC.md 77.47)
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    FT_E FT_DRAW
    ret

; --- fd_draw_all - the whole face. Lock held, fd_layout already run ----------
; -----------------------------------------------------------------------------
; fd_spend - put ONLY what changed on the glass. Lock held, fd_layout run
;
; The face is four independent things and they change on four different
; cadences: the button on a start or a stop, the box on a tick, the status
; line on a state change, and the log on every command the server answers.
; Drawing all four for any one of them is PERFORMANCE.md Part 1's redraw with
; nothing to show for it - ten opaque 44-cell runs to move a 12px checkbox.
;
; A PAGE that is not the log has none of these on it, so it is redrawn whole
; and the bits are spent unread: Setup and About cover the content box.
; -----------------------------------------------------------------------------
fd_spend:
%ifdef FTPDSLOW
    ; **THE REFERENCE BUILD** (make FTPDSLOW=1, SPEC.md 77.14). The claim these
    ; paths make is "the picture is the same, only the number of times it was
    ; drawn changed" - and a screenshot of ONE build cannot check that. This
    ; arm is the pre-optimisation behaviour: every change redraws the whole
    ; face. RAMPAGE.DRV's RPSLOW is the precedent (SPEC.md 62.9.11.1).
    call fd_draw_all
    mov byte [fd_dirty], 0
    ret
%endif
    push ax
    test byte [fd_dirty], FDD_PAGE
    jnz .page
    cmp byte [fd_page], FP_SETUP
    je .setup                       ; ...which has an incremental path of its
    cmp byte [fd_page], FP_LOG      ; own now (SPEC.md 77.44)
    jne .page
    mov al, [fd_dirty]
    test al, FDD_BTN
    jz .ro
    call fd_draw_btn
.ro:
    test al, FDD_RO
    jz .stat
    call fd_draw_ro
.stat:
    test al, FDD_STAT
    jz .log
    call fd_draw_stat
.log:
    test al, FDD_LOG
    jz .done
    call fd_draw_log_inc
.done:
    mov byte [fd_dirty], 0
    pop ax
    ret
.setup:
    ; --- THE SETUP PAGE'S TWO TICKS, and nothing else --------------------
    ; fd_setup_box is what fd_draw_setup itself uses for each one, so this is
    ; the same pixels by the same route - the rects are re-derived first
    ; because they are computed from the live content box and never stored
    ; across a paint (SPEC.md 77.44).
    mov al, [fd_dirty]
    test al, FDD_RO | FDD_MACH
    jz .sdone
    call fd_setup_rects
    test al, FDD_RO
    jz .smach
    call fd_draw_rchk
.smach:
    test al, FDD_MACH
    jz .sdone
    call fd_draw_mchk
.sdone:
    mov byte [fd_dirty], 0
    pop ax
    ret

.page:
    call fd_draw_all
    mov byte [fd_dirty], 0
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_clear_content - the content box, white. Lock held, fd_layout run
;
; **THE FILL SETS THE PEN, AND THE TWO PAGE FILLS DID NOT.** gfx_fill paints in
; [gfx_color], which is whatever the last drawing call in this lock hold left
; there - so opening Setup filled the content BLACK, and returning to the log
; face drew the button, the box, the status line and the rows on top of it and
; left everything they do not cover black for the rest of the session. It is
; SPEC.md 47 rule 2's shape in the other direction: a colour that is never set
; is not a colour, it is the previous caller's.
;
; It is called on a PAGE change and on W_PAINT and nowhere else. The
; incremental path never fills - which is the whole point of it - and W_PAINT
; already has wm_draw_win's white underneath, so the one redundant call there
; buys the page change its erase for a single drawing call.
; -----------------------------------------------------------------------------
fd_clear_content:
    push ax
    push bx
    push cx
    push dx
    mov al, CWHITE
    call OSAPI_SET_COLOR
    mov ax, [fd_ox]
    mov bx, [fd_oy]
    mov cx, ax
    add cx, [fd_cw]
    dec cx
    mov dx, bx
    add dx, [fd_ch]
    dec dx
    call OSAPI_GFX_FILL
    mov al, CBLACK                  ; ...and the pen is PUT BACK, or the next
    call OSAPI_SET_COLOR            ; caller inherits this one exactly as this
    jmp fd_x4                       ; routine inherited its bug

fd_draw_all:
    cmp byte [fd_page], FP_ABOUT
    jne .nab
    jmp fd_draw_about
.nab:
    cmp byte [fd_page], FP_SETUP
    jne .face
    jmp fd_draw_setup
.face:
    call fd_clear_content
    call fd_draw_btn
    call fd_draw_ro
    call fd_draw_setb
    call fd_draw_stat
    call fd_draw_log                ; ...which CONSUMES [fd_lognew]: a full
    mov byte [fd_dirty], 0          ; paint just put every row on the glass -
    cmp byte [fd_lognew], 0         ; except a line the worker claimed MID-
    je .fdone                       ; paint, whose count survived the consume
    or byte [fd_dirty], FDD_LOG     ; and must survive the wipe above too, or
.fdone:                             ; it waits on the glass for the NEXT line
    ret


; --- the one control's staging (SPEC.md 20.5.1.3) --------------------------
; One button at a time: this package's rects are not one contiguous group,
; so the record is pointed at whichever rect the caller staged.
fd_btlbl: dw 0
fd_btflg: dw 0
    OS88UI_BTNREC fd_btrec, 0, fd_btlbl, fd_btflg, 1

fd_draw_btn:
    push si
    push bx
    push cx
    mov si, fd_s_start
    cmp byte [fd_st], FD_OFF
    je .have
    cmp byte [fd_st], FD_ERR
    je .have
    mov si, fd_s_stop
.have:
    mov bx, fd_btn
    mov cx, FD_R_MAIN               ; **NEVER GREYED, AND IT USED TO BE.** The
                                    ; greying was on FD_ERR with a comment
                                    ; saying "no staging buffer, so there is
                                    ; nothing to start" - and the stage moved
                                    ; into bss long before this, so that fact
                                    ; stopped existing while the greying
                                    ; stayed. What it actually greyed was
                                    ; EVERY error: no network driver, no link,
                                    ; port 21 in use, and now a Root that will
                                    ; not resolve. Every one of those is
                                    ; TRANSIENT - plug the cable in, tick the
                                    ; driver, fix the Root - and a greyed
                                    ; button is a dead end you cannot retry
                                    ; from. SPEC.md 48.5's rule, and 47 rule 3
                                    ; agrees: the only honest test is Start
; --- fd_btn_draw - the body all three buttons share, entered by a JUMP --------
; in:  SI = the label, BX = the rect, CX = the FD_R_* that is this control on
;      its page, and the caller has pushed SI, BX, CX in that order - they are
;      popped here. Everything is preserved.
fd_btn_draw:
    push ax
    push di
    mov di, OS88UI_FILL
    cmp [fd_down], cx               ; ...and the PRESSED look comes from the
    jne .draw                       ; VARIABLE, so a W_PAINT arriving mid-
    or di, OS88UI_DOWN              ; gesture draws it the way it really is
.draw:                              ; (SPEC.md 13.8.2)
    mov [fd_btlbl], si          ; THE ONE CONTROL (SPEC.md 20.5.1.3): the
    mov [fd_btflg], di          ; record takes the rect, label and flags, so
    mov [fd_btrec+OS88UI_BT_RECTS], bx  ; the picture is identical
    mov bx, fd_btrec
    mov al, 1
    call os88ui_btn
    pop di
    pop ax
    pop cx
    pop bx
    pop si
    ret

; --- fd_draw_setb - the way IN, because a menu item is not a way in ----------
; The Setup page was reachable only from Server > Setup..., which is a pull-
; down nothing on the face points at. A button in the toolbar is the whole
; fix, and it is drawn only by fd_draw_all: its label never changes, so there
; is no dirty bit for it and nothing incremental to spend.
fd_draw_setb:
    push si
    push bx
    push cx
    mov si, fd_s_setup
    mov bx, fd_setb
    mov cx, FD_R_C2
    jmp short fd_btn_draw

fd_draw_ro:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov cx, [fd_rob]                ; the glyph takes a TOP-LEFT, not a rect -
    mov dx, [fd_rob+2]              ; the rect is kept for the hit-test alone
    mov al, OS88UI_GCHECK
    cmp byte [fd_ro], 0
    je .nz
    or al, OS88UI_GON
.nz:
    cmp word [fd_down], FD_R_C1
    jne .nd
    or al, OS88UI_GDOWN             ; the box black and the picture white -
.nd:                                ; os88ui_btn's down state one widget over
    xor ah, ah
    call os88ui_glyph
    mov cx, [fd_rob+4]
    add cx, 6
    mov dx, [fd_rob+2]
    add dx, 2
    mov si, fd_s_ro
    call fd_run
    jmp fd_x6

; -----------------------------------------------------------------------------
; fd_draw_done / fd_draw_rchk / fd_draw_mchk - the SETUP page's three
;
; They exist so that fd_setdown can repaint ONE control mid-gesture. Without
; them the only painter for this page was fd_draw_setup, which clears the
; whole content box and re-letters four labels, four fields and two ticks -
; forty-odd drawing calls at PERFORMANCE.md Part 2's 756us apiece, per mouse
; packet, to move one 12px box. Each of these is one call and the label it
; needs.
; -----------------------------------------------------------------------------
fd_draw_done:
    push si
    push bx
    push cx
    mov si, fd_s_done
    mov bx, fd_done
    mov cx, FD_R_MAIN               ; Done sits in Start's slot: FD_R_MAIN
    jmp fd_btn_draw

fd_draw_rchk:
    push ax
    push bx
    push si
    mov bx, fd_rchk
    mov si, fd_s_ro
    mov al, [fd_ro]
    call fd_setup_box               ; the SAME body the full page draws with,
    pop si                          ; so a pressed tick and a repainted one
    pop bx                          ; cannot disagree about what it looks like
    pop ax
    ret

fd_draw_mchk:
    push ax
    push bx
    push si
    mov bx, fd_mchk
    mov si, fd_s_mach
    mov al, [fd_mach]
    call fd_setup_box
    pop si
    pop bx
    pop ax
    ret

; --- fd_draw_stat - one opaque padded run, so it never blanks ----------------
fd_draw_stat:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call fd_stat_text
    mov cx, [fd_ox]
    add cx, FD_TEXTX
    mov dx, [fd_oy]
    add dx, FD_PAD + FD_BTNH + 4
    mov si, fd_sline
    call fd_run
    jmp fd_x6

; --- fd_stat_text - compose the status line into fd_sline, space-padded ------
; **PADDED, not fill-then-letter**: a space paints background on font_run's
; fast path, so the padding IS the erase and the line is never momentarily
; blank (SPEC.md 27.2's rule, in the place it was learned).
fd_stat_text:
    push ax
    push bx
    push cx
    push si
    push di
    mov di, fd_sline
    mov al, [fd_st]
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov si, [fd_s_state+bx]
    call fd_dcat
    cmp byte [fd_st], FD_ERR
    jne .live
    mov si, [fd_msg]
    call fd_dcat
    jmp short .pad
.live:
    cmp byte [fd_st], FD_OFF
    je .pad
    mov si, fd_s_onport
    call fd_dcat
    mov ax, FTP_PORT
    call fd_dnum
    mov si, fd_s_at
    call fd_dcat
    mov ax, [fd_pasv]               ; the OVERRIDE is what a client is told, so
    or ax, [fd_pasv+2]              ; it is what the status line has to show -
    jz .own                         ; otherwise the one machine that needs the
    call fd_pasv_str                ; setting is the one whose window disagrees
    mov si, fd_pasvs                ; with what it is sending
    call fd_dcat
    jmp short .pad
.own:
    mov si, fd_ipstr
    call fd_dcat
.pad:
    mov cx, fd_sline + FD_LOGW
.p:
    cmp di, cx
    jae .done
    mov byte [di], ' '
    inc di
    jmp short .p
.done:
    mov byte [di], 0
    pop di
    pop si
    pop cx
    pop bx
    pop ax
    ret

; --- fd_draw_log - the command log, newest at the bottom ---------------------
fd_draw_log:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov al, [fd_lognew]             ; banked BEFORE the letter loop: a row
    push ax                         ; lettered early misses a line the worker
                                    ; claims mid-paint, so only what was owed
                                    ; at ENTRY may be consumed at the end
    call fd_log_y                   ; the first row's pen, banked
    xor bx, bx                      ; BX = the display row, 0 at the top
.row:
    call fd_log_row
    inc bx
    cmp bx, FD_LOGN
    jb .row
    pop ax
    pushf
    cli
    sub [fd_lognew], al             ; consume, never clear (77.42's other door)
    jz .cz
    mov byte [fd_lognew], FD_LOGN   ; lines arrived MID-PAINT: the producer
.cz:                                ; saturates at FD_LOGN so the leftover may
    popf                            ; undercount - a whole-band redraw is the
                                    ; honest next pass, a mislabelled scroll
                                    ; is not
    jmp fd_x6

; --- fd_log_y - bank the first row's pen y in [fd_leny] ---------------------
fd_log_y:
    push ax
    mov ax, [fd_oy]
    add ax, FD_PAD + FD_BTNH + 4 + FD_ROWH + 4
    mov [fd_leny], ax               ; banked because `mul` below writes DX, so
    pop ax                          ; a y held there is gone
    ret

; --- fd_log_row - letter display row BX -------------------------------------
fd_log_row:
    push ax
    push cx
    push dx
    push si
    mov ax, bx
    call fd_logline                 ; -> AX = that row's text
    mov si, ax
    mov ax, FD_ROWH
    mul bx                          ; DX:AX - the band is tiny, so AX is it
    add ax, [fd_leny]
    mov dx, ax
    mov cx, [fd_ox]
    add cx, FD_TEXTX
    call fd_run
    pop si
    pop dx
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_draw_log_inc - the rows that ARRIVED, and nothing else (SPEC.md 77.14)
;
; The log is the busiest thing on this window - every command the server
; answers is a line - and it was ten opaque runs of 44 cells each, 440 glyph
; cells, to put ONE new line at the bottom. At PERFORMANCE.md's ~1ms a cell on
; the machine this is for, that is most of half a second per FTP command.
;
; It is a blit and one run now: OSAPI_GFX_SCROLL moves the nine rows that are
; staying and the arrived row is lettered into the space it vacated. The x
; span is 8-aligned at BOTH ends because the primitive is byte-column granular
; on every adapter and refuses otherwise - x1 is the aligned pen and the width
; is a whole number of cells, so x2+1 lands on a multiple of 8 by construction.
;
; A REFUSED SCROLL FALLS BACK to the full redraw rather than leaving the band
; half-moved: a clip region that does not wholly contain the rect refuses, and
; a covered window is exactly when that happens (SPEC.md 11.3).
; -----------------------------------------------------------------------------
fd_draw_log_inc:
    FT_B FT_DRAW                    ; the incremental log draw, which is what
                                    ; actually paints during a transfer - a full
                                    ; fd_paint almost never runs in one (77.32)
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov al, [fd_lognew]
    or al, al
    je .out                         ; nothing arrived
    cmp al, FD_LOGN
    jae .whole                      ; more than the band holds: everything on
                                    ; screen is going anyway
    xor ah, ah
    mov [fd_scrn], ax               ; the rows...
    mov bx, FD_ROWH
    mul bx                          ; DX:AX - the band is tiny, so AX is it
    mov [fd_scry], ax               ; ...and the pixels. BANKED, because the
                                    ; rect below needs DX and `mul` writes it
    call fd_log_y
    mov ax, [fd_ox]
    add ax, FD_TEXTX
    mov cx, ax
    add cx, FD_LOGW * 8 - 1         ; ...so cx+1 is a multiple of 8
    mov bx, [fd_leny]
    mov dx, bx
    add dx, FD_LOGN * FD_ROWH - 1
    mov si, [fd_scry]               ; signed dy, positive scrolls UP
    call OSAPI_GFX_SCROLL
    jc .whole                       ; refused: nothing moved, so redraw it all
    mov bx, FD_LOGN                 ; the rows it vacated ARE the ones that
    sub bx, [fd_scrn]               ; arrived
.fill:
    call fd_log_row
    inc bx
    cmp bx, FD_LOGN
    jb .fill
    mov ax, [fd_scrn]               ; CONSUME what this pass lettered, never
    pushf                           ; clear: a ~660ms letter loop is plenty of
    cli                             ; time for the worker to claim another
    sub [fd_lognew], al             ; line under cli (77.42's other door), and
    jz .cz                          ; a wipe here counted it and then erased
    mov byte [fd_lognew], FD_LOGN   ; it - one line missing from the glass.
.cz:                                ; A leftover may have SATURATED at the
    popf                            ; producer, so the next pass redraws the
                                    ; band whole rather than scrolling by a
                                    ; count that undercounts
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    FT_E FT_DRAW
    ret
.whole:
    call fd_draw_log
    jmp short .out

; --- fd_logline - in AX = a display row 0..FD_LOGN-1; out AX -> its text -----
; The log is a ring of FD_LOGN slots with [fd_lognext] the one to write, so
; display row 0 is the OLDEST, which is the slot fd_lognext points at.
fd_logline:
    push bx
    push cx
    push dx
    add al, [fd_lognext]
    xor ah, ah
    xor dx, dx
    mov cx, FD_LOGN
    div cx                          ; DX = the ring slot
    mov ax, FD_LOGW + 1
    mul dx
    add ax, fd_log_b
    pop dx
    pop cx
    pop bx
    ret

; -----------------------------------------------------------------------------
; fd_log - put a line in the ring. SI = NUL text. NO DRAWING and NO LOCK.
;
; Called from BOTH tasks - the worker logs every command it answers and the UI
; task logs what it did to the disk - so it may not draw and may not take the
; lock. [fd_dirty] is what says the glass is behind, and whoever next holds
; the lock spends it.
; -----------------------------------------------------------------------------
; --- fd_log2 - terminate the line composed at fd_outb2 (DI past its end) and
; log it. Every composed log line ends this way. Clobbers SI.
fd_log2:
    mov byte [di], 0
    mov si, fd_outb2
fd_log:
    push ax
    push cx
    push si
    push di
    ; -----------------------------------------------------------------------
    ; **THE SLOT IS CLAIMED UNDER ONE cli** (SPEC.md 77.42). This read
    ; [fd_lognext] here, wrote 44 bytes, and re-read and bumped it at the
    ; bottom - and BOTH TASKS LOG: the worker logs every command, the UI task
    ; logs a STOR's rate and split from fd_do_write. Two callers claiming the
    ; same slot both write it, one line is lost, and the ring's count moves by
    ; two - which the field saw as an FTP window missing exactly the
    ; `disk net draw` line of a STOR.
    ;
    ; It was nearly unreachable before 77.41: the worker was parked in
    ; fd_step's .waiting for the whole commit and could not log during one.
    ; The second stage is what let the two tasks run together, so a latent
    ; race became a visible one - and it stays fixed whatever FD_STG2 is.
    ; -----------------------------------------------------------------------
    pushf
    cli
    mov al, [fd_lognext]            ; AL = OURS, and nobody else's
    mov ah, al
    inc ah
    cmp ah, FD_LOGN
    jb .cl
    xor ah, ah
.cl:
    mov [fd_lognext], ah            ; ...the next caller gets a different one
    mov ah, [fd_lognew]
    cmp ah, FD_LOGN                 ; SATURATES: past a bandful, "everything on
    jae .cd                         ; screen is going" and one more changes
    inc ah                          ; nothing about that
    mov [fd_lognew], ah
.cd:
    or byte [fd_dirty], FDD_LOG
    popf
    ; ...and the COPY is OUTSIDE it: 44 bytes is far too long to hold the
    ; interrupt flag for, and once the slot is ours nobody else can touch it
    xor ah, ah
    mov cx, FD_LOGW + 1
    mul cx
    add ax, fd_log_b
    mov di, ax
    mov cx, FD_LOGW
.c:
    lodsb
    or al, al
    jz .pad
    mov [di], al
    inc di
    loop .c
    jmp short .term
.pad:
    mov byte [di], ' '
    inc di
    loop .pad
.term:
    mov byte [di], 0
    pop di
    pop si
    pop cx
    pop ax
    ret

; =============================================================================
; STRING HELPERS - all of them append at DI and leave DI past what they wrote
; =============================================================================

; --- fd_dcat - append the NUL string at SI. DI advances, no terminator -------
fd_dcat:
    push ax
.l:
    lodsb
    or al, al
    jz .out
    mov [di], al
    inc di
    jmp short .l
.out:
    pop ax
    ret

; --- fd_dcatn - fd_dcat that stops after CX bytes ----------------------------
; For a compose whose SOURCE is the wire: the cat is truncated, never trusted
; to fit (SPEC.md 77.20's collapse rule, applied to the log line). Clobbers CX.
fd_dcatn:
    push ax
.l:
    jcxz .out
    lodsb
    or al, al
    jz .out
    mov [di], al
    inc di
    dec cx
    jmp short .l
.out:
    pop ax
    ret

; --- fd_dnum - append AX as unsigned decimal ---------------------------------
fd_dnum:                            ; the 32-bit one with a zero high word:
    push dx                         ; one digit loop in the image, not two,
    xor dx, dx                      ; and every 16-bit number that used to
    call fd_dnum32                  ; zero DX and call fd_dnum32 calls this
    pop dx
    ret

; --- fd_dnum32 - append DX:AX as unsigned decimal ----------------------------
; A file's size is 32 bits and a listing has to say so.
;
; **THE DIVIDE IS THE LONG ONE AND IT HAS TO BE.** The 8086's `div bx` on a
; 32-bit DX:AX faults with a divide overflow whenever the quotient will not
; fit AX - which for a real file size over 655,350 is most of them - so the
; two-step form is not an optimisation, it is the only one that does not trap:
; divide the high half, carry its REMAINDER into the low half's dividend, and
; the pair of quotients is the 32-bit answer with the final remainder in DX.
fd_dnum32:
    ; STKBALANCE-LOOP: one digit pushed a turn and the second loop pops them; the count is in SI
    push ax
    push bx
    push cx
    push dx
    push si
    xor si, si                      ; how many digits are on the stack
    mov bx, 10
.d:
    push ax
    mov ax, dx
    xor dx, dx
    div bx                          ; AX = the high quotient, DX = its remainder
    mov cx, ax
    pop ax
    div bx                          ; ...which is the low half's high word, so
                                    ; AX = the low quotient and DX = the digit
    push dx
    inc si
    mov dx, cx                      ; the quotient, back into DX:AX
    mov cx, dx
    or  cx, ax
    jnz .d
.e:
    pop ax
    add al, '0'
    mov [di], al
    inc di
    dec si
    jnz .e
    jmp fd_x5

; --- fd_dpad - append spaces until DI reaches AX -----------------------------
fd_dpad:
    push ax
.l:
    cmp di, ax
    jae .out
    mov byte [di], ' '
    inc di
    jmp short .l
.out:
    pop ax
    ret

; =============================================================================
; THE WORKER - it owns every socket, and it never touches a disk
; =============================================================================
; --- fd_hire - the worker. CF=1 the task table refused it (SPEC.md 77.1) -----
fd_hire:
    push ax
    push bx
    cmp byte [fd_spawned], 1
    je .out
    mov ax, fd_worker
    mov bx, [fd_win]
    call OSAPI_TASK_SPAWN
    jc .no                          ; a refusal is an ORDINARY outcome (SPEC.md
    mov byte [fd_spawned], 1        ; 8), and the caller has to hear about it
    ; ...AND THE WORKER MAY BE RESTARTED (SPEC.md 66.6.2). Hiring one
    ; would otherwise pin the region for ever - task_spawn wrote our
    ; segment into that worker's frame before its first instruction:
    ; fd_step is a state machine whose state is in statics, and the restart
    ; lands at the loop TOP - before it - so a transfer resumes at the step
    ; it had reached.
    ; The kernel restarts a worker only where it PARKS, which for us is
    ; inside OSAPI_TASK_ALIVE at the top of the loop; we do not declare
    ; OSAPI_MEM_PARKSAFE, so the gfx-lock park is not in play.
    OS88_WORKER_RESTARTABLE_NOKEEP fd_worker    ; AX is popped and CF
.out:                               ; set below: nothing to keep
    pop bx
    pop ax
    clc
    ret
.no:
    pop bx
    pop ax
    stc
    ret

fd_worker:
.loop:
    mov bx, [fd_win]
    call OSAPI_TASK_ALIVE           ; the death door: may never return
    mov ax, [fd_xbytes]             ; ...the low word alone: a pass cannot move
    mov [fd_xlast], ax              ; 64KB, and a wrap that lands EXACTLY back
                                    ; on it costs one nap
    FT_B FT_STEP
    call fd_step
    FT_E FT_STEP
    ; -----------------------------------------------------------------------
    ; **A PASS THAT MOVED BYTES DOES NOT SLEEP** (SPEC.md 77.34).
    ;
    ; This was `TASK_SLEEP 1` unconditionally, and that is one pass per system
    ; tick - 55ms - for the whole of a transfer. SPEC.md 77.30 fixed the INNER
    ; loop (drain, do not sip) and left this one, so the ceiling it named came
    ; straight back: the drain ends the moment the wire is momentarily quiet,
    ; which on an ack-paced TCP stream is constantly, and the pass then sleeps
    ; through the bytes that arrive a millisecond later. The field measured
    ; 304552 bytes in 19s = 345 ticks = 883 bytes a pass, which is that ceiling
    ; and not any per-byte cost: `disk 3595 net 7624 draw 33` of 19,000ms
    ; leaves 41% of the transfer in neither the driver, the disk nor the paint.
    ;
    ; So the tick is what an IDLE server polls on, and a running transfer goes
    ; at the machine's speed. The three cases:
    ; -----------------------------------------------------------------------
%ifdef FTPDBG
    inc word [fd_npass]             ; ...and how many passes that was at all:
    jnz .pc                         ; a rate, against `step`, is the only way
    inc word [fd_npass+2]           ; to see whether a pass is cheap and often
.pc:                                ; or dear and rare
%endif
    cmp byte [fd_req], FR_NONE      ; a file request is out with the UI task
    jne .wnap                       ; (SPEC.md 77.36)
    mov ax, [fd_xbytes]
    cmp ax, [fd_xlast]
    je  .quiet                      ; nothing moved: an idle server, or a wire
                                    ; that really has gone quiet. Poll on the
                                    ; tick, which is what SPEC.md 72.18.1
                                    ; priced at 3.0% of an idle 8088
    call OSAPI_GET_TICKS            ; ...it moved: when, for .quiet's STOR hold
    mov [fd_xtick], ax
.again:
    call OSAPI_TASK_YIELD           ; ...it moved. Come straight back
    jmp .loop
.quiet:
    ; -----------------------------------------------------------------------
    ; **A SEND THAT TOOK NOTHING IS WAITING ON AN ACK, NOT IDLE** (SPEC.md
    ; 77.51). A RETR or a LIST with bytes still staged ends its pass when
    ; NETV_SEND takes 0 - the send ring is full of segments in flight - and
    ; the next pass, straight after, finds the same: no time has passed for
    ; the ACK to come back in. Napping a TICK there made every send ring's
    ; worth of a download cost 55 ms whatever the wire did, which is the same
    ; ceiling 77.34 took off the receive side, and the ACK is due in about a
    ; millisecond. So a send with bytes staged polls; only a stage with
    ; nothing in it - an idle server, or the UI task's turn - sleeps.
    ;
    ; **AND A STOR THAT JUST MOVED BYTES IS WAITING ON THE NEXT SEGMENT**
    ; (SPEC.md 77.55). A sender held to one segment per ACK - a 4096 ring
    ; leaves it 2636, then 1176 - puts its next segment on the wire the
    ; moment our ACK lands, and on 10 Mb/s that is ~1.3 ms behind it. The
    ; pass after the drain looks sooner, finds the card empty and napped a
    ; TICK: the 3c509B's capture showed the exchange at 3.2 ms a segment for
    ; the first few ms after each tick and silent for the rest, 82 KB/s. So
    ; a STOR polls until FD_RXHOLD ticks pass with nothing moved.
    ; -----------------------------------------------------------------------
    cmp byte [fd_xf], FX_STOR
    jne .nstor
    call OSAPI_GET_TICKS
    sub ax, [fd_xtick]
    cmp ax, FD_RXHOLD
    jb  .again
    jmp short .nap
.nstor:
    cmp byte [fd_xf], FX_RETR
    je  .sending
    cmp byte [fd_xf], FX_LIST
    jne .nap
.sending:
    mov ax, [fd_sout]
    cmp ax, [fd_sfill]
    jb  .again
    jmp short .nap
.wnap:
    ; -----------------------------------------------------------------------
    ; **WAITING IS NOT SLEEPING** (SPEC.md 77.36). This was TASK_SLEEP 1, and
    ; the field measured `wait 11784` against `disk 3570` on an 18-SECOND
    ; transfer: 65% of the run waiting for a commit, of which only a third
    ; was floppy. 37 chunks, so 318ms a commit against 96ms of actual write -
    ; the other 222ms was this, napping a whole tick at a time and waking to
    ; find the work had finished long ago.
    ;
    ; The tick was here to pace fd_step's .waiting re-kick, and fd_kick's own
    ; comment says that was never needed: wm_wake COALESCES per window, so at
    ; most one record is queued for us and kicking from every turn cannot fill
    ; the sixteen-record ring. ui_task ends its own pass on task_yield rather
    ; than a sleep, so the answer comes back within a scheduling round.
    ; -----------------------------------------------------------------------
    FT_B FT_WAIT
    call OSAPI_TASK_YIELD
    FT_E FT_WAIT
    jmp .loop
.nap:
    FT_B FT_IDLE
    mov ax, 1
    call OSAPI_TASK_SLEEP
    FT_E FT_IDLE
    jmp .loop

; -----------------------------------------------------------------------------
; fd_step - one turn. Never blocks, never takes the gfx lock across the wire.
; -----------------------------------------------------------------------------
fd_step:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es                          ; ES = OURS for every NETV_* buffer: the
                                    ; door is the one driver entry point handed
                                    ; the CALLER's segment (SPEC.md 20.11)
    cmp byte [fd_req], FR_NONE
    je .idlereq
    ; -----------------------------------------------------------------------
    ; A file request is out with the UI task. With ONE stage nothing else may
    ; run until it comes back, because the stage is its argument - and that is
    ; the 31% (SPEC.md 77.41). With more than one, a STOR may keep receiving:
    ; the UI task holds [fd_scb] and the worker fills [fd_sfb], and they are
    ; different buffers by construction.
    ;
    ; **ONLY A STOR, AND ONLY ITS OWN TWO REQUESTS.** Every other FR_* really
    ; does take the stage as its argument - FR_LIST fills it, FR_READ fills
    ; it, and the one-shots read fd_leaf out of a resolution that is in
    ; flight - so they wait exactly as they did.
    ; -----------------------------------------------------------------------
%if FD_STG2                         ; (FD_STG2 = 0 assembles none of this:
    cmp word [fd_stg2], 0           ; no second stage, so nowhere to put a byte
    je .waiting                     ; while they hold this one
    cmp byte [fd_xf], FX_STOR
    jne .waiting
    cmp byte [fd_req], FR_WCREATE
    je .stormore
    cmp byte [fd_req], FR_WAPPEND
    jne .waiting
.stormore:
    call fd_kick                    ; the UI task is still owed its turn
    call fd_recv_stage              ; ...and we fill the other stage meanwhile
    jmp .done
%else                               ; one stage is always theirs while a
    jmp short .waiting              ; request is out)
%endif
.idlereq:
    cmp byte [fd_st], FD_LISTEN
    je .listening
    cmp byte [fd_st], FD_CTRL
    je .serving
    jmp .done

.waiting:
    call fd_kick                    ; the wake may have been dropped when the
    jmp .done                       ; event ring was full - kick again, which
                                    ; is what its CF=1 asks for

; --- LISTEN: is anybody there? ----------------------------------------------
.listening:
    mov al, [fd_lhnd]
    mov bh, NET_CLASS
    mov bl, NETV_ACCEPT
    call OSAPI_DRV_CALL
    jc .lerr
    or ax, ax
    jz .done                        ; nobody yet, which is ORDINARY and not an
    mov si, fd_l_conn               ; error (netpkg.inc)
    call fd_session
    jmp .done
.lerr:
    cmp ax, NETE_BUSY
    je .done
    mov si, fd_e_lost
    jmp .fail

; --- CTRL: drain the control line, then push the transfer along -------------
.serving:
    call fd_cidle_check             ; ...has this client said ANYTHING lately?
    jc .drop
    call fd_second                  ; ...and is a SECOND one waiting to be told
    call fd_ctl_poll                ; this server takes one (SPEC.md 77.29)
    jc .drop
    cmp byte [fd_st], FD_CTRL       ; a QUIT inside fd_ctl_poll may have ended
    jne .done                       ; the session already
    cmp byte [fd_req], FR_NONE      ; **AND THE COMMAND JUST RUN MAY HAVE
    jne .kick                       ; POSTED ONE.** The guard at the top of
                                    ; this proc was taken BEFORE fd_ctl_poll,
                                    ; so it cannot see a request the command
                                    ; itself made - and LIST makes one.
                                    ;
                                    ; Without this, the pass that accepted the
                                    ; LIST went straight on to fd_xfer_poll,
                                    ; found the stage empty (fd_do_list runs on
                                    ; the UI TASK and had not run yet), read
                                    ; that as "the listing is finished", and
                                    ; closed the data connection with a 226.
                                    ; The client saw a perfect exchange - 227,
                                    ; 150, an empty stream, 226 - and reported
                                    ; an empty directory on a disk with four
                                    ; files on it
    call fd_xfer_poll
    jmp short .done
.kick:
    call fd_kick
    jmp short .done
.drop:
    call fd_bye
    jmp short .done
.fail:
    mov [fd_msg], si
    mov byte [fd_st], FD_ERR
    call fd_shutdown
    or byte [fd_dirty], FDD_BTN | FDD_STAT
.done:
    call fd_flush_glass
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- fd_fillp / fd_commp - a stage index to DX:AX (SPEC.md 77.41) -----------
; out: DX:AX = the buffer, far. Every other register preserved.
;
; Stage 0 is ours and stage 1 is the claim, so this is a far pair rather than
; an offset - and BOTH are 512-aligned, which int 13h requires of anything it
; touches (CLAUDE.md): fd_stage is aligned by FD_SOFF's rounding and a heap
; claim's base is aligned by the kernel's own guard.
%if FD_STG2
fd_fillp:
    mov al, [fd_sfb]
    jmp short fd_stgp
fd_commp:
    mov al, [fd_scb]
fd_stgp:
    or al, al
    jnz .claim
%else                               ; ONE stage: the fill stage and the commit
fd_fillp:                           ; stage are the same buffer, so the pair is
fd_commp:                           ; one answer and the index never existed
fd_stgp:
%endif
    mov dx, [fd_bigseg]             ; STOR's 32KB stage (77.50.2, 77.50.3),
    or dx, dx                       ; which RETR shares (77.51): only those
    jz .own                         ; two reach this pair, and LIST, which
                                    ; names fd_stage, keeps 8KB
    xor ax, ax
    ret
.own:
    mov ax, fd_stage
    mov dx, ds
    ret
%if FD_STG2
.claim:
    xor ax, ax
    mov dx, [fd_stg2]
    ret
%endif

; --- fd_reloc - a stage claim moved (SPEC.md 66.2, NO-PINNING A3) -----------
; BX = where it was, DX = where it is now. ONE word names each stage, and
; fd_fillp/fd_commp above are the only readers: every caller turns DX:AX into
; ES for one call (a NETV_* verb through OSAPI_DRV_CALL_AT, or a file slot)
; and keeps it nowhere. So the stage is MOVABLE (SPEC.md 77.51.1) except:
;   * while the WORKER runs - a running worker pins every claim of ours
;     (inst_seg_parked), and it parks only inside OSAPI_TASK_ALIVE at the top
;     of fd_worker, where fd_step has returned and holds nothing (no
;     OSAPI_MEM_PARKSAFE). ETHER.DRV's send and receive copy synchronously and
;     keep no pointer to it past the call;
;   * across the UI task's file call into or out of it - fd_do_read and
;     fd_do_write pin it (fd_stgpin), because the kernel holds that ES:BX across
;     claims of its own before its transfer pin applies (SPEC.md 66.3 rule 5).
fd_reloc:
    cmp bx, [fd_bigseg]
    jne .s2
    mov [fd_bigseg], dx
.s2:
%if FD_STG2
    cmp bx, [fd_stg2]
    jne .o
    mov [fd_stg2], dx
.o:
%endif
    ret

; --- fd_stgpin - AX = 0 PINS STOR's stage, AX = fd_reloc lets it move again --
; Around a file call whose ES:BX it may be (fd_reloc's header). No stage, no
; call. Preserves every register and the flags.
fd_stgpin:
    pushf
    push dx
    mov dx, [fd_bigseg]
    or dx, dx
    jz .o
    call OSAPI_MEM_MOVABLE
.o:
%if FD_STG2                         ; the second stage is a commit stage too
    mov dx, [fd_stg2]               ; (fd_commp's .claim), so it is held the
    or dx, dx                       ; same way
    jz .o2
    call OSAPI_MEM_MOVABLE
.o2:
%endif
    pop dx
    popf
    ret

; --- fd_handoff - the fill stage becomes the commit stage, and we flip ------
; The worker's half of the two-buffer handshake (SPEC.md 77.41), and it runs
; BEFORE fd_post writes [fd_req] - which is the byte that lets the UI task in,
; so everything it will read must already be true.
fd_handoff:
    push ax
%if FD_STG2
    mov al, [fd_sfb]
    mov [fd_scb], al
%endif
    mov ax, [fd_sfill]
    mov [fd_scnt], ax
    mov word [fd_sfill], 0
%if FD_STG2
    cmp word [fd_stg2], 0           ; no second stage: stay on 0 and the next
    je .out                         ; .commit waits, exactly as it always did
    mov al, [fd_sfb]
    xor al, 1
    mov [fd_sfb], al
.out:
%endif
    pop ax
    ret

; --- fd_log_clear - blank the ring and ask for a full repaint ---------------
; Every slot becomes FD_LOGW spaces and a NUL, so the rows are DRAWN blank
; rather than left holding old pixels that nothing will paint over - an empty
; string letters nothing at all. [fd_lognew] is set to FD_LOGN, which is
; fd_draw_log_inc's own "more than the band holds" case and takes the whole
; redraw path.
fd_log_clear:
    push ax
    push cx
    push di
    push es
    push ds
    pop es
    cld
    mov di, fd_log_b
    mov cx, FD_LOGSZ
    mov al, ' '
    rep stosb
    mov di, fd_log_b + FD_LOGW      ; ...and the terminator of each slot
    mov cx, FD_LOGN
.t:
    mov byte [di], 0
    add di, FD_LOGW + 1
    loop .t
    mov byte [fd_lognext], 0
    mov byte [fd_lognew], FD_LOGN
    or byte [fd_dirty], FDD_LOG
    pop es
    pop di
    pop cx
    pop ax
    ret

; --- fd_kick - ask for a UI-task turn ---------------------------------------
fd_kick:
    push ax
    push bx
    mov bx, [fd_win]
    call OSAPI_WM_WAKE              ; ISR- and worker-safe, no lock. At most one
    pop bx                          ; is queued per window, so kicking from
    pop ax                          ; every turn is free and cannot fill the
    ret                             ; 16-record ring

; --- fd_flush_glass - the log or the status changed, so put them on screen ---
; **THE LOCK IS TAKEN HERE AND NOWHERE ELSE IN THE WORKER**, and never across
; a wire exchange: a NETV_RECV is up to 274 ms on the cable and the cursor
; would stop dead for it (SPEC.md 20.6 rule 3). The whole of it is
; fd_paint_now, which the wake path shares (77.33) - so it is a NAME for
; that and not a routine: fd_step's one call goes there direct, and a pass
; no longer spends a `jmp` on the way (apps size pass 2).
fd_flush_glass equ fd_paint_now

; -----------------------------------------------------------------------------
; fd_promise - "the glass matches the face" / "it does not"
; in:  [fd_dirty]; THE GFX LOCK HELD BY THE CALLER
; out: nothing (every register and the flags preserved)
;
; SPEC.md 77.47, which is SPEC.md 11.96.1's promise answered per DEBT rather
; than per session - Telnet's 70.7 in a second window, and for the same
; reason a size larger. A file server spends its whole life RUNNING AND
; QUIET: the thing the browser's per-fetch promise (71.11) would call live is
; the state this window is in from the moment somebody starts it until they
; stop it, which is to say always.
;
; [fd_dirty] already answers the finer question, and it is the byte this file
; has always used for it - "what says the glass is behind". Zero means the
; four things on the face (the button, the Read Only box, the status line and
; the log) are all on the glass, and a cache taken then is exactly what a
; repaint would draw. It is set by a log line arriving, a start, a stop and a
; page change, and by nothing periodic: an idle server sets it never.
;
; Called at both edges of fd_paint_now's lock hold - on the way in, where the
; guard above has already established [fd_dirty] is non-zero and this
; WITHDRAWS (taking the cache with it, 11.96), and after fd_spend, which
; zeroes it. A clip that refuses leaves through .unlock instead and the
; promise stays withdrawn, which is right: 77.33's rule is that the bit stays
; SET and the next flush tries again, so the debt is still owed.
;
; This window is the one that most wants it. 400x176 is 32,670 bytes at four
; planes and its face is nine CBLACK and nine CWHITE - nothing else - so the
; depth claim rides along (11.96.17) and the cache is 8,178. What it saves is
; a repaint of the log ring, which is the densest lettering here.
;
; WHAT IT DOES NOT CLOSE is one worker pass: fd_log sets the bit with no lock
; held, so a raise between that and the next flush restores the frame before
; it. 77.33's own rule is what heals it - the bit survives, so the next flush
; draws the line. Up to one tick of a stale log against a whole-face repaint
; every time the window is uncovered.
; -----------------------------------------------------------------------------
fd_promise:
    pushf
    push ax
    push bx
    mov bx, [fd_win]
    or bx, bx                       ; before wm_create, and after a refused
    jz .out                         ; one: nothing to promise about
    mov ax, WFB_SAVEU * 256         ; something is owed: withdraw
    cmp byte [fd_dirty], 0
    jne .say
    inc ax                          ; (two colours for good: fd_cls's WF_1BPP)
.say:
    call OSAPI_WM_FLAG              ; BX is [fd_win] and not whatever was in it
.out:                               ; (SPEC.md 11.96.11.4)
    pop bx
    pop ax
    popf
    ret

; -----------------------------------------------------------------------------
; fd_paint_now - take the lock, ARM THE CLIP, spend what changed, unlock
;
; THE ONE BODY for every path that draws WITHOUT being a paint callback: the
; second-tick flush above and the UI-task wake that answers the worker. Two
; copies of this is two chances to forget the clip, and one of them already
; had.
; -----------------------------------------------------------------------------
fd_paint_now:
    push ax
    push bx
    push si
    cmp byte [fd_dirty], 0
    je .out
    mov bx, [fd_win]
    call OSAPI_WM_GEOM              ; CF=1 = not visible at all, so there is
    jc .out                         ; nothing to draw on and the ring keeps
                                    ; the lines
    call OSAPI_GFX_LOCK
    call fd_promise                 ; [fd_dirty] is non-zero by construction
                                    ; here (it is what got us past the guard),
                                    ; so this WITHDRAWS and the raise cache
                                    ; goes with it - before the clip below,
                                    ; because a clip that refuses is exactly
                                    ; the case where the debt is not about to
                                    ; be settled (SPEC.md 77.47)
    mov bx, [fd_win]                ; **AND THE CLIP, WHICH WAS MISSING.** A
    call OSAPI_WM_CLIP_SET          ; NOTHING has armed a clip for us. An
    jc .unlock                      ; earlier version of this comment said a
                                    ; W_PAINT callback is entered with one
                                    ; already armed by the window manager and
                                    ; that this was merely not a W_PAINT. The
                                    ; second half is true and the first is not:
                                    ; wm_draw_win KILLS the region before the
                                    ; title bar (`mov word [wm_clip_n], 0`,
                                    ; kernel/wm.inc) and never re-arms it, and
                                    ; the kernel's only two `call wm_clip_set`
                                    ; sites are kernel/apps.inc's background
                                    ; painters. So a W_PAINT arms its own too.
                                    ; This one takes the lock itself,
                                    ; from a wake and from the second-tick
                                    ; flush - so nothing has armed anything and
                                    ; the gfx_* primitives take ABSOLUTE screen
                                    ; coordinates. Without this the log lines
                                    ; are drawn straight over whatever window
                                    ; is on top, which is what the field saw:
                                    ; the FTP log printed across the front of a
                                    ; Disk window sitting over it (SPEC.md
                                    ; 77.33). os88api.inc says so at the
                                    ; OSAPI_WM_OBSCURED entry, in as many
                                    ; words.
                                    ;
                                    ; CF=1 is "not one pixel of your content
                                    ; shows": draw nothing, leave [fd_dirty]
                                    ; SET, and the next flush tries again. The
                                    ; clip dies at the unlock below, so there
                                    ; is nothing to undo.
    mov si, [fd_win]
    call fd_layout
    call fd_spend
    call fd_promise                 ; ...and fd_spend zeroed [fd_dirty], so the
                                    ; glass matches the face again: promise
.unlock:
    call OSAPI_GFX_UNLOCK
.out:
    pop si
    pop bx
    pop ax
    ret

; =============================================================================
; THE CONTROL CONNECTION
; =============================================================================

; --- fd_reply - send the NUL string at SI, then CRLF -------------------------
; **A REPLY IS BEST-EFFORT AND THAT IS DELIBERATE.** NETV_SEND takes what it
; can and says how much, and a control reply is tens of bytes against a
; NET_SKMAX of 1024, so a short take here means the far side has stopped
; reading - which the next poll will see as NSK_CLOSING anyway. Looping until
; it all went would be a blocking call on a worker (netpkg.inc).
fd_reply:
    push ax
    mov al, [fd_chnd]
    call fd_reply_h
    pop ax
    ret

; --- fd_reply_h - the same reply, in AL the socket to send it ON -------------
; **THE HANDLE IS AN ARGUMENT AND NOT A CELL** (SPEC.md 77.29). The loop below
; yields, and [fd_chnd] is read by the UI task's fd_shutdown: borrowing that
; cell for a foreign handle across the yields let a Stop or a close land on
; the wrong socket, and the session's own then leaked (SPEC.md 77.28's class).
fd_reply_h:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ax                         ; the handle, banked past fd_dcat - which
                                    ; owns DI until the buffer is built
    push ds
    pop es                          ; **ES IS SET HERE AND NOT LEFT TO THE
                                    ; CALLER.** NETV_SEND reads ES:SI, and two
                                    ; of the callers - fd_do_read and
                                    ; fd_do_write on their failure paths - are
                                    ; still holding the STAGE's segment when
                                    ; they report. The reply would have been
                                    ; sent out of the transfer buffer
    mov di, fd_outb
    call fd_dcat
    mov byte [di], 13
    inc di
    mov byte [di], 10
    inc di
    mov cx, di
    sub cx, fd_outb
    mov si, fd_outb
    pop di                          ; ...and DI carries it from here: the loop
                                    ; spends AX on the count that was taken
    ; -----------------------------------------------------------------------
    ; **SENT IN FULL, OR IT WAS NEVER SENT AT ALL** (SPEC.md 77.27).
    ;
    ; This used to be one NETV_SEND whose CARRY AND COUNT WERE BOTH THROWN
    ; AWAY, and netpkg.inc is explicit about each: NETE_BUSY is an ordinary
    ; answer rather than an error, and the count "may be less than asked and
    ; may be 0". So any reply could be dropped or cut in half, silently.
    ;
    ; The data path always knew this - fd_send_stage advances [fd_sout] "BY
    ; WHAT WAS TAKEN" - and the control path, written beside it, did not.
    ; A dropped 220 is a client sitting on "waiting for welcome message"; a
    ; dropped 226 is one waiting at the end of a transfer that has already
    ; finished, which it eventually calls a control-connection timeout.
    ;
    ; BOUNDED, because this runs on the UI task as well as the worker: a
    ; reply is tens of bytes against SK_TXCAP's 512, so the loop is there for
    ; a wire that is momentarily busy, not for a peer that has gone. The
    ; yield is what lets the driver's own pump run between attempts.
    ; -----------------------------------------------------------------------
    mov dx, FD_TXTRY
.tx:
    push cx
    mov ax, di                      ; AL = the socket this reply goes on
    mov bl, NETV_SEND               ; out CX = what was TAKEN
    call fd_net
    jc .busy
    pop ax                          ; AX = what was asked
    sub ax, cx                      ; ...and what is left
    jz .sent
    add si, cx                      ; the rest, from where it stopped
    mov cx, ax
    dec dx
    jz .sent                        ; out of patience: the reply is lost, and
    jmp short .yield                ; there is nowhere to report that to
.busy:
    pop cx                          ; NETE_BUSY and friends: nothing moved
    dec dx
    jz .sent
.yield:
    call OSAPI_TASK_YIELD           ; let the stack pump before asking again
    jmp short .tx
.sent:
    jmp fd_x7

; -----------------------------------------------------------------------------
; fd_ctl_poll - take what has arrived and run any COMPLETE line
; out: CF=1 = the control connection is finished
;
; ONE LINE PER TURN, deliberately: a command may post a file request, and
; nothing else may run until that comes back, so draining two commands out of
; one buffer would run the second against a stage the first still owns.
; -----------------------------------------------------------------------------
fd_ctl_poll:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call fd_line_ready              ; is a whole line already buffered?
    jnc .run
    mov al, [fd_chnd]
    mov di, fd_ctlb
    add di, [fd_clen]
    mov cx, FD_CTL
    sub cx, [fd_clen]
    cmp cx, 2
    jb .overflow
    mov bh, NET_CLASS
    mov bl, NETV_RECV
    call OSAPI_DRV_CALL
    jc .rerr
    or cx, cx
    jz .empty
    add [fd_clen], cx
    call fd_line_ready
    jc .none
.run:
    call fd_cidle_stamp             ; a COMMAND is what "not idle" means
    call fd_command
    jmp short .none
.empty:
    mov al, [fd_chnd]
    mov bh, NET_CLASS
    mov bl, NETV_STATUS
    call OSAPI_DRV_CALL
    jc .rerr
    cmp ah, NSK_UP
    je .none
    cmp ah, NSK_CONNECT
    je .none
    or cx, cx
    jnz .none                       ; closing, and there is still data behind:
    jmp short .gone                 ; NOTHING READ IS NOT AN END (netpkg.inc)
.overflow:
    mov word [fd_clen], 0           ; a line longer than the buffer is not a
    mov si, fd_r500                 ; command, so the buffer is thrown away
    call fd_reply                   ; rather than being run as one
.none:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.rerr:
    cmp ax, NETE_BUSY
    je .none
.gone:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; --- fd_line_ready - is there a CR or LF in the buffer? CF=0 = yes, at [fd_lend]
fd_line_ready:
    push ax
    push cx
    push si
    mov si, fd_ctlb
    mov cx, [fd_clen]
    jcxz .no
.l:
    mov al, [si]
    cmp al, 13
    je .yes
    cmp al, 10
    je .yes
    inc si
    loop .l
.no:
    pop si
    pop cx
    pop ax
    stc
    ret
.yes:
    sub si, fd_ctlb
    mov [fd_lend], si
    pop si
    pop cx
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; fd_consume - drop the line at the front of fd_ctlb, EOL and all
; -----------------------------------------------------------------------------
fd_consume:
    push ax
    push cx
    push si
    push di
    mov si, [fd_lend]
.eat:
    cmp si, [fd_clen]               ; swallow the whole CR LF pair, and a bare
    jae .shift                      ; CR or LF on its own
    mov al, [fd_ctlb+si]
    cmp al, 13
    je .more
    cmp al, 10
    jne .shift
.more:
    inc si
    jmp short .eat
.shift:
    mov cx, [fd_clen]
    sub cx, si
    mov [fd_clen], cx
    jcxz .out
    mov di, fd_ctlb
    add si, fd_ctlb
.mv:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .mv
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret

; =============================================================================
; THE COMMANDS
; =============================================================================

; -----------------------------------------------------------------------------
; fd_command - split the buffered line into a verb and an argument, dispatch
;
; The verb is upper-cased into fd_verb (4 bytes, space padded) and compared as
; a pair of words, which is what makes the table a list of two `dw`s rather
; than a run of string compares. Four characters is every RFC 959 verb.
; -----------------------------------------------------------------------------
fd_command:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    ; --- the verb ---
    mov ax, 0x2020
    mov [fd_verb], ax
    mov [fd_verb+2], ax
    mov dx, [fd_lend]               ; DX = the line's end, for the whole parse
    xor si, si
    xor di, di
.v:
    cmp si, dx
    jae .varg
    mov al, [fd_ctlb+si]
    cmp al, ' '
    je .varg
    cmp di, 4
    jae .vnext
    cmp al, 'a'
    jb .vst
    cmp al, 'z'
    ja .vst
    sub al, 32                      ; RFC 959: a verb is case-insensitive
.vst:
    mov [fd_verb+di], al
    inc di
.vnext:
    inc si
    jmp short .v
.varg:
    ; --- the argument: everything after ONE space, to the end of the line ---
    cmp si, dx
    jae .noarg
    inc si                          ; the separator
.noarg:
    xor di, di
.a:
    cmp si, dx
    jae .adone
    cmp di, FD_PATHMAX - 1
    jae .adone
    mov al, [fd_ctlb+si]
    mov [fd_arg+di], al
    inc di
    inc si
    jmp short .a
.adone:
    mov byte [fd_arg+di], 0
    mov [fd_arglen], di
    call fd_logcmd
    call fd_consume                 ; **BEFORE THE HANDLER RUNS.** A handler may
                                    ; post a file request and return, and the
                                    ; next turn must not find the same line
                                    ; still at the front of the buffer
    ; --- dispatch ---
    mov ax, [fd_verb]
    mov dx, [fd_verb+2]
    mov bx, fd_ctab
.d:
    cmp word [bx], 0
    je .unknown
    cmp ax, [bx]
    jne .dn
    cmp dx, [bx+2]
    jne .dn
    cmp bx, fd_ctab_login           ; past this row, a login is required
    jb .go
    cmp byte [fd_auth], 0
    jne .go
    mov si, fd_r530
    jmp short .say
.go:
    call word [bx+4]
    jmp short .out
.dn:
    add bx, FD_CTSZ
    jmp short .d
.unknown:
    mov si, fd_r502
.say:
    call fd_reply
.out:
    jmp fd_x6

; --- fd_logcmd - the command, as the window shows it -------------------------
; PASS is logged as its verb alone. A password is not something to put on a
; screen anybody walking past can read, and this window is a log.
fd_logcmd:
    push ax
    push cx
    push si
    push di
    mov di, fd_tmp
    mov cx, 4
    mov si, fd_verb
.v:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .v
    mov ax, [fd_verb]
    cmp ax, 'PA'
    jne .arg
    cmp word [fd_verb+2], 'SS'
    je .term
.arg:
    mov byte [di], ' '
    inc di
    mov si, fd_arg
    mov cx, fd_tmp + FD_LOGW        ; the compose stops where the SLOT would:
    sub cx, di                      ; fd_arg holds up to 127 bytes of HOSTILE
    call fd_dcatn                   ; wire input and fd_tmp is one 45-byte
                                    ; log line - the unbounded cat ran up to
                                    ; 88 bytes into the ring's first slots
.term:
    mov byte [di], 0
    mov si, fd_tmp
    call fd_log
    pop di
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; THE TABLE: verb (two words), handler - and ORDERED by login: every row from
; fd_ctab_login on needs one, which is RFC 959's rule and the whole of this
; server's access control (see fd_c_pass). It was a flags word per row, 64
; bytes of table to carry one bit that the row's POSITION already could.
; -----------------------------------------------------------------------------
FD_CTSZ     equ 6
fd_ctab:
    dw 'US','ER', fd_c_user
    dw 'PA','SS', fd_c_pass
    dw 'QU','IT', fd_c_quit
    dw 'NO','OP', fd_c_noop
    dw 'SY','ST', fd_c_syst
    dw 'FE','AT', fd_c_feat
fd_ctab_login:
    dw 'TY','PE', fd_c_type
    dw 'MO','DE', fd_c_mode
    dw 'ST','RU', fd_c_stru
    dw 'PA','SV', fd_c_pasv
    dw 'EP','SV', fd_c_epsv
    dw 'PO','RT', fd_c_port
    dw 'PW','D ', fd_c_pwd
    dw 'XP','WD', fd_c_pwd
    dw 'CW','D ', fd_c_cwd
    dw 'XC','WD', fd_c_cwd
    dw 'CD','UP', fd_c_cdup
    dw 'XC','UP', fd_c_cdup
    dw 'LI','ST', fd_c_list
    dw 'NL','ST', fd_c_nlst
    dw 'RE','TR', fd_c_retr
    dw 'ST','OR', fd_c_stor
    dw 'DE','LE', fd_c_dele
    dw 'MK','D ', fd_c_mkd
    dw 'XM','KD', fd_c_mkd
    dw 'RN','FR', fd_c_rnfr
    dw 'RN','TO', fd_c_rnto
    dw 'SI','ZE', fd_c_size
    dw 'AL','LO', fd_c_noop
    dw 'AB','OR', fd_c_abor
    dw 'RM','D ', fd_c_rmd
    dw 'XR','MD', fd_c_rmd
    dw 0                            ; the end: no verb is two NULs

; --- the simple ones ---------------------------------------------------------
fd_c_user:
    mov byte [fd_auth], 0
    mov si, fd_arg                  ; BANKED, because the command buffer is the
    mov di, fd_userin               ; next command's and PASS arrives later
    mov cx, FD_USERMAX
    call fd_copyn
    mov si, fd_r331
    jmp fd_reply

; -----------------------------------------------------------------------------
; fd_c_pass - and what this server means by access control (SPEC.md 77.15)
;
; **AN EMPTY USER SETTING ACCEPTS ANYONE**, which is what this shipped with and
; what a disk with no FTPD.CFG on it still does. Set one and both halves must
; match: the name case-INSENSITIVELY, because a user types it and FTP has no
; opinion, and the password EXACTLY, because it is a secret and folding its
; case throws bits away.
;
; **THE WINDOW IS STILL THE REAL GATE.** A password here is stored in clear in
; a file on the very disk the server hands out, so it is a courtesy against the
; casual and not a secret against anyone who can read the volume - which is
; every client this server has just given a LIST to, if the file is inside the
; served root. What actually decides whether anyone can reach these files is
; the Start button, which the person at the machine presses, and the Read Only
; box beside it.
;
; It is still checked BEFORE the greeting's verbs do anything, because every
; command that touches the volume is gated on [fd_auth] - so a stray connection
; that never logs in cannot list a directory.
; -----------------------------------------------------------------------------
fd_c_pass:
    cmp byte [fd_users], 0
    je .open                        ; no user configured: anyone, as before
    mov si, fd_userin
    mov di, fd_users
    call fd_ieq                     ; the NAME, case-insensitively
    jc .no
    mov si, fd_arg
    mov di, fd_passs
    call fd_eqz                     ; ...and the PASSWORD, exactly
    jc .no
.open:
    mov byte [fd_auth], 1
    mov si, fd_r230
    jmp fd_reply
.no:
    mov byte [fd_auth], 0
    mov si, fd_r530b
    jmp fd_reply

; --- fd_copyn - SI -> DI, NUL included, at most CX bytes --------------------
fd_copyn:
    push ax
    push cx
    push si
    push di
    dec cx
.c:
    mov al, [si]
    or al, al
    jz .term
    mov [di], al
    inc si
    inc di
    loop .c
.term:
    mov byte [di], 0
    pop di
    pop si
    pop cx
    pop ax
    ret

; --- fd_eqz - SI vs DI, EXACTLY, NUL-terminated. CF=0 = equal ---------------
fd_eqz:
    push ax
    push si
    push di
.c:
    mov al, [si]
    cmp al, [di]
    stc                             ; a difference answers CF=1 - stc leaves ZF
    jne .out
    or al, al                       ; ...and the NUL both share, CF=0 (or clears
    jz .out                         ; it)
    inc si
    inc di
    jmp short .c
.out:
    pop di
    pop si
    pop ax
    ret

fd_c_quit:
    mov si, fd_r221
    call fd_reply
    jmp fd_bye

fd_c_noop:
    mov si, fd_r200
    jmp fd_reply

; -----------------------------------------------------------------------------
; fd_c_syst - and why it says UNIX when this is manifestly not Unix
;
; SYST's answer is what a client uses to pick a LIST PARSER, and there are two
; in practice: the `ls -l` shape and DOS's. Answering honestly - `215 OS8088` -
; makes every client fall back to guessing, and a guess that goes wrong shows
; the user an empty directory on a machine that listed it perfectly.
;
; So `UNIX Type: L8` is a statement about the FORMAT OF THE LISTING this
; server emits (fd_list_line writes `ls -l` rows and nothing else), which is
; the question the client is really asking. The About panel and this window
; both say what the machine is; no client reads either.
; -----------------------------------------------------------------------------
fd_c_syst:
    mov si, fd_r215
    jmp fd_reply

fd_c_feat:
    mov si, fd_r211a
    call fd_reply
    mov si, fd_r211b
    call fd_reply
    mov si, fd_r211c
    jmp fd_reply

; -----------------------------------------------------------------------------
; fd_c_type - A and I are both taken and BOTH MEAN BINARY
;
; A DOS text file already has its CRLFs, so an ASCII transfer to another CRLF
; machine is byte-for-byte identical to a binary one - and translating to LF
; would corrupt every file going the other way. Refusing TYPE A instead would
; break the clients that send it out of habit before every transfer.
; -----------------------------------------------------------------------------
; ...and `and al, 0xDF` folds the case exactly as the a-z test it replaced:
; the only bytes it maps onto 'A', 'I' or 'L' are those letters and their
; lower case, bit 7 surviving it.
;
; **A COMMAND HANDLER KEEPS NO REGISTER** (apps size pass 2): every fd_c_* is
; reached from fd_command's `call word [bx+4]` alone, and fd_command pushed
; AX..DI before the dispatch and pops them after, so each handler is free to
; spend all six and to end in a tail jump to fd_reply.
fd_c_type:
    mov si, fd_r200t
    mov al, [fd_arg]
    and al, 0xDF
    cmp al, 'A'
    je .ok
    cmp al, 'I'
    je .ok
    cmp al, 'L'
    je .ok
    mov si, fd_r504
.ok:
    jmp fd_reply

; --- MODE S and STRU F: one letter each, the same 200 or 504 -----------------
fd_c_mode:
    mov ah, 'S'
    jmp short fd_c_one
fd_c_stru:
    mov ah, 'F'
fd_c_one:
    mov si, fd_r200
    mov al, [fd_arg]
    and al, 0xDF
    cmp al, ah
    je .ok
    mov si, fd_r504
.ok:
    jmp fd_reply

fd_c_abor:
    call fd_data_drop
    call fd_reset_xfer
    mov si, fd_r226a
    jmp fd_reply

; -----------------------------------------------------------------------------
; fd_c_rmd - and it is a real command now (SPEC.md 18.90.2)
;
; It used to refuse with "RMD needs a kernel that has one", which was true:
; the kernel had dskw_rmdir and no slot published it, and the SDK's own note
; by OSAPI_FILE_MKDIR recorded the absence as deliberate. This server is what
; wanted it, so the cell exists and this is an ordinary one-shot.
;
; **AL = 0, THE STRICT FORM.** RFC 959's RMD is specified to FAIL on a
; non-empty directory, and a server that quietly emptied one would be
; destroying data the client believed it was protecting. The recursive form is
; there (AL non-zero) and this deliberately does not reach for it - FTP has no
; standard way for a client to ASK for a recursive delete, so using it here
; would make RMD mean something no client expects.
; -----------------------------------------------------------------------------
; (its code is in the one-shot chain above fd_one)

; =============================================================================
; THE DATA CONNECTION
;
; FOUR HANDLES IS THE FLOOR AND THIS IS THE THING THAT SPENDS THEM (netpkg.inc,
; docs/plans/completed/NET-STACK-PLAN.md 1.2): the port-21 listener, the control connection,
; the passive listener and the data connection itself. All four are live at
; once for exactly as long as it takes a client to answer a 227 - and
; fd_data_ready CLOSES THE PASSIVE LISTENER the moment it has accepted, both
; because a passive listener is single-use by definition and because holding a
; fourth handle through a whole transfer would leave a second client unable to
; so much as reach the greeting.
; =============================================================================

; --- fd_pasv_port - the next passive port, rotating --------------------------
; ROTATING because a client that finishes one transfer and immediately starts
; another leaves the previous port in TIME_WAIT at ITS end, and a connect to a
; port in that state is refused for reasons the server cannot see.
fd_pasv_port:
    push bx
    mov al, [fd_pasvn]
    inc al
    cmp al, FD_PASVN
    jb .st
    xor al, al
.st:
    mov [fd_pasvn], al
    xor ah, ah
    add ax, FD_PASVP
    pop bx
    ret

; =============================================================================
; THE TRANSFER TIMER (SPEC.md 77.23)
;
; A field instrument, and the reason it exists is that every estimate in
; SPEC.md 77.21 was arithmetic: seeks priced from a datasheet, multiplied by
; an append count. The machine can measure it directly and the estimate
; cannot argue with the measurement.
;
; `Got 129430 bytes in 31s (4175 B/s)` - the three numbers that decide
; whether a chunk-size change did anything, on the only hardware where the
; question is real.
; =============================================================================
; -----------------------------------------------------------------------------
; fd_count - CX bytes have crossed the wire, in either direction
; out: nothing; every register preserved, flags included
;
; **COUNTED AT THE SOURCE AND NOT SAMPLED.** The first version of this
; watched [fd_sfill] + [fd_sout] from the watchdog and added the difference
; between polls, which loses a whole chunk whenever one fills AND commits
; between two samples - the stage is back to 0 by the time the next poll
; looks, and the fall reads as "no progress". It under-reported a 129,430
; byte upload as 114,070, which is exactly the kind of quiet 12% that a
; measurement nobody checks is made of. The two places bytes actually move
; are the RECV and the SEND, and they are three instructions each.
;
; The flags are preserved because both call sites sit in the middle of a
; sequence that tests CX afterwards.
; -----------------------------------------------------------------------------
fd_count:
    pushf
    push ax
    push dx
    add [fd_xbytes], cx
    adc word [fd_xbytes+2], 0
%ifdef FTPDBG
    ; --- and HOW LONG SINCE THE LAST TIME (SPEC.md 77.26) -----------------
    ; The client watches its DATA connection, so what decides whether it
    ; gives up is the LONGEST single silence, not the average rate. That is
    ; a number nothing here could otherwise produce: the average is 7 KB/s
    ; either way, and 7 KB/s in steady 1-second bursts is a transfer that
    ; finishes where 7 KB/s with one 40-second hole is a transfer that does
    ; not. Measured on the machine, reported at the end.
    call OSAPI_GET_TICKS
    mov dx, ax
    sub ax, [fd_tlast]              ; modular, so the tick counter's own wrap
    cmp ax, [fd_gapmax]             ; cannot invent a gap
    jbe .keep
    mov [fd_gapmax], ax
.keep:
    mov [fd_tlast], dx
%endif                              ; FTPDBG: the gap is the knob's (77.43)
    pop dx
    pop ax
    popf
    ret

fd_xstart:
    push ax
%ifdef FTPDBG
    call fd_tzero                   ; the split is one transfer's, not the
%endif                              ; session's (SPEC.md 77.32)
    call OSAPI_GET_TICKS
    mov [fd_t0], ax
%ifdef FTPDBG
    mov [fd_tlast], ax              ; the first gap is measured from the 150,
    mov word [fd_gapmax], 0         ; which is when the client starts watching
    mov word [fd_npass], 0
    mov word [fd_npass+2], 0
    mov word [fd_nwake], 0
    mov word [fd_nwake+2], 0
    mov word [fd_ncmt], 0
    mov word [fd_nck], 0
%endif
    mov word [fd_xbytes], 0
    mov word [fd_xbytes+2], 0
    call fd_wdog_stamp              ; the 90-second clock starts when the
                                    ; TRANSFER does (77.19) - stamped only at
                                    ; fd_reset_xfer, a session that browsed
                                    ; for 90s and then asked for a file got
                                    ; 426 on the first poll, before a byte
                                    ; moved. AFTER the zeroing, so fd_wprog's
                                    ; fold matches the fresh counters
    pop ax
    ret

; --- fd_log_rate - SI = 'Got ' or 'Sent ', and the clock since fd_xstart ----
; Ticks are 18.2065 Hz, and seconds are `ticks * 4 / 73` - 18.25, which is
; 0.24% off where a bare /18 is 1.1%, and both halves stay in 16 bits for any
; transfer under a quarter of an hour. The subtraction is modular, so a
; transfer spanning the tick counter's own wrap still measures right.
fd_log_rate:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push si
    mov di, fd_outb2
    pop si
    call fd_dcat
    mov ax, [fd_xbytes]
    mov dx, [fd_xbytes+2]
    call fd_dnum32
    mov si, fd_l_in
    call fd_dcat
    call OSAPI_GET_TICKS
    sub ax, [fd_t0]
    cmp ax, 16000                   ; past this `ticks * 4` leaves 16 bits, and
    jb .ok                          ; a quarter-hour transfer has bigger
    mov ax, 16000                   ; problems than a wrong rate
.ok:
    shl ax, 1
    shl ax, 1
    xor dx, dx
    mov bx, 73
    div bx                          ; AX = seconds
    mov bx, ax
    or bx, bx
    jnz .sec
    mov bx, 1                       ; under a second: call it one, so the
.sec:                               ; divide below has a divisor
    mov ax, bx
    call fd_dnum
    mov si, fd_l_sec
    call fd_dcat
    ; --- and the rate: a 32-bit dividend over a 16-bit divisor -------------
    mov ax, [fd_xbytes+2]           ; the two-step form, for the reason
    xor dx, dx                      ; fd_dnum32's own comment gives: `div bx`
    div bx                          ; on a 32-bit DX:AX traps whenever the
    push ax                         ; quotient will not fit AX
    mov ax, [fd_xbytes]
    div bx
    pop dx                          ; DX:AX = bytes per second
    call fd_dnum32
    mov si, fd_l_bps
    call fd_dcat
%ifdef FTPDBG
    mov si, fd_l_gap                ; ...and the longest hole in it. GATED: it
    call fd_dcat                    ; is a diagnostic and the RATE is what a
    mov ax, [fd_gapmax]             ; user of this server wants (SPEC.md 77.43)
    cmp ax, 16000
    jb .g
    mov ax, 16000
.g:
    shl ax, 1
    shl ax, 1
    xor dx, dx
    mov bx, 73
    div bx                          ; whole seconds, the same 4/73 as above
    call fd_dnum
    mov si, fd_l_gs
    call fd_dcat
%endif
    call fd_log2
%ifdef FTPDBG
    call fd_log_split               ; ...and where it went (SPEC.md 77.32)
%endif
    jmp fd_x6

%ifdef FTPDBG
; -----------------------------------------------------------------------------
; fd_log_split - the second line: where the transfer's time went ABOVE the
;                driver (SPEC.md 77.32)
;
; `disk 8123 net 2310 draw 1105`, in milliseconds, beside the rate line that
; says how long the whole thing took. Subtract the three from the seconds on
; the line above and the remainder is the SCHEDULER - time this package was
; not running at all - which is a number nothing else on the machine reports.
;
; It is the same clock netbench's stages use, so the two reports add up.
; -----------------------------------------------------------------------------
fd_log_split:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov di, fd_outb2
    mov si, fd_l_disk
    call fd_dcat
    xor bx, bx
    call fd_tms_ms
    call fd_dnum32
    mov si, fd_l_net
    call fd_dcat
    mov bx, FT_STEP * 4
    call fd_tms_ms
    call fd_dnum32
    mov si, fd_l_draw
    call fd_dcat
    mov bx, FT_DRAW * 4
    call fd_tms_ms
    call fd_dnum32
    call fd_log2
    ; --- ...and the second line, which is the SCHEDULER block named --------
    mov di, fd_outb2
    mov si, fd_l_wait
    call fd_dcat
    mov bx, FT_WAIT * 4
    call fd_tms_ms
    call fd_dnum32
    mov si, fd_l_wake
    call fd_dcat
    mov bx, FT_WAKE * 4
    call fd_tms_ms
    call fd_dnum32
    mov si, fd_l_idle
    call fd_dcat
    mov bx, FT_IDLE * 4
    call fd_tms_ms
    call fd_dnum32
    mov si, fd_l_pass
    call fd_dcat
    mov ax, [fd_npass]
    mov dx, [fd_npass+2]
    call fd_dnum32
    call fd_log2
    ; --- ...and the third, which bisects fd_wake itself -------------------
    mov di, fd_outb2
    mov si, fd_l_dfree
    call fd_dcat
    mov bx, FT_DFREE * 4
    call fd_tms_ms
    call fd_dnum32
    mov si, fd_l_glass
    call fd_dcat
    mov bx, FT_GLASS * 4
    call fd_tms_ms
    call fd_dnum32
    mov si, fd_l_wk
    call fd_dcat
    mov ax, [fd_nwake]
    mov dx, [fd_nwake+2]
    call fd_dnum32
    call fd_log2
%ifdef FTPDBG
    ; --- ...and the fourth: the COMMITS (SPEC.md 77.50) ----------------
    mov di, fd_outb2
    mov si, fd_l_stg
    call fd_dcat
    mov ax, [fd_wstg]
    call fd_dnum
    mov si, fd_l_cm
    call fd_dcat
    mov ax, [fd_ncmt]
    call fd_dnum
    mov si, fd_l_max
    call fd_dcat
    mov bx, FT_CMAX * 4
    call fd_tms_ms
    call fd_dnum32
    mov si, fd_l_ck
    call fd_dcat
    mov ax, [fd_nck]
    call fd_dnum
    call fd_log2
%endif
    jmp fd_x6
%endif                              ; FTPDBG

; --- fd_log_pasv - the endpoint the 227 just named --------------------------
; `Data port 2048` in the window, at the moment it matters. A passive
; transfer needs the DATA port reachable as well as port 21, and behind a
; port forward or a NAT that is a second rule somebody has to write - so the
; number goes on the glass rather than only into a reply the user never sees.
fd_log_pasv:
    push ax
    push dx
    push di
    push si
    mov di, fd_outb2
    mov si, fd_l_dport
    call fd_dcat
    mov ax, [fd_dport]
    call fd_dnum
    call fd_log2
    pop si
    pop di
    pop dx
    pop ax
    ret

; --- fd_data_listen - open a passive listener. out CF=1 = it could not -------
fd_data_listen:
    push bx
    push cx
    call fd_data_drop               ; whatever the last transfer left
    call fd_pasv_port
    mov [fd_dport], ax
    mov cx, ax
    mov bl, NETV_LISTEN
    call fd_net
    jc .no
    mov [fd_dlhnd], al
    mov byte [fd_dmode], DM_PASV
    ; **THE TRANSFER'S RING, ASKED FOR ON THE LISTENER** (SPEC.md 72.21.1).
    ; The data connection does not exist yet - it is whatever this listener
    ; accepts - so the wish is recorded here and inherited by the child. The
    ; control connection deliberately does NOT ask: it carries command lines,
    ; and a first-come rule would give it the one big ring in the pool.
    mov bl, NETV_BULK               ; CF is not tested: a driver without the
    call fd_net
                                    ; verb, or a pool with the ring already
                                    ; out, means a slower transfer and not a
                                    ; failed one
    pop cx
    pop bx
    clc
    ret
.no:
    call fd_log_sockfail            ; **WHICH REFUSAL**, because 425 covers
    pop cx                          ; several and only one of them is a leak
    pop bx
    stc
    ret

; -----------------------------------------------------------------------------
; fd_log_sockfail - AX = a NETE_*, and the log says which one it was
;
; `No data socket: err 4` - and 4 is NETE_FULL, all NET_SOCKS handles in use,
; which is the only one of these that means something is being HELD. The
; others are a missing driver, a dead link or a busy wire, and telling them
; apart from the outside is impossible: the client sees `425 Cannot open a
; data connection` for every one of them.
;
; A PASV transfer uses FOUR sockets at once - the port-21 listener, the
; control connection, the passive data listener and the connection it
; accepts - and NET_SOCKS is four. So NETE_FULL here is expected to be the
; common answer when anything at all is left over from a previous session,
; and distinguishing "expected" from "leaked" needs the number.
; -----------------------------------------------------------------------------
fd_log_sockfail:
    push ax
    push dx
    push si
    push di
    mov di, fd_outb2
    mov si, fd_l_nosock
    call fd_dcat
    call fd_dnum
    call fd_log2
    pop di
    pop si
    pop dx
    pop ax
    ret

; --- fd_c_pasv - 227, with our own address ----------------------------------
; The address comes from NETV_ADDR, which exists for this reply and nothing
; else (netpkg.inc). On the cable it is the DOS machine's, which is the true
; answer there: that is the machine an inbound connection reaches.
fd_c_pasv:
    call fd_pasv_addr               ; the OVERRIDE if one is set, else our own
    mov si, fd_r425a
    jc .say
    call fd_data_listen
    mov si, fd_r425
    jc .say
    mov di, fd_outb2
    mov si, fd_r227
    call fd_dcat
    mov si, fd_ip
    mov dl, ','
    call fd_quad
    mov ax, [fd_dport]
    push ax
    mov al, ah                      ; p1 = the HIGH byte: the pair is
    call fd_cnum                    ; big-endian, p1*256 + p2
    pop ax
    call fd_cnum                    ; ...and p2 the low
    mov byte [di], ')'
    inc di
    call fd_say2
    jmp fd_log_pasv                 ; **AND SAY WHICH PORT.** The log said
                                    ; `PASV` and nothing else, so a client
                                    ; refused at the data port looked like a
                                    ; server fault when it was a port that
                                    ; nothing forwarded (SPEC.md 77.22)
.say:
    jmp fd_reply

; --- fd_cnum - append ',' and then AL as unsigned decimal. DI advances -------
fd_cnum:
    mov byte [di], ','
    inc di
    xor ah, ah
    jmp fd_dnum

; --- fd_quad - append the four BYTES at SI as decimals, DL between them ------
; One loop for all four of the server's dotted quads: our own address
; (fd_getaddr), the PASV override as typed back (fd_pasv_str), PORT's host
; (fd_c_port) and the 227's first four fields (fd_c_pasv, DL = ','). DI
; advances past what it wrote and no terminator is written.
fd_quad:
    push ax
    push cx
    push si
    mov cx, 4
    jmp short .n
.q:
    mov [di], dl
    inc di
.n:
    lodsb
    xor ah, ah
    call fd_dnum
    loop .q
    pop si
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_pasv_addr - the address to put in a 227, into fd_ip
; out: CF=1 there is none to be had
;
; **THE OVERRIDE EXISTS BECAUSE THE SERVER CANNOT WORK THIS OUT** (SPEC.md
; 77.12.2). Behind NAT - 86Box or QEMU with port forwarding, a router, a
; container - the address a client must dial is one the guest has never seen
; and cannot derive: our own is 10.0.2.15 or similar, which is unroutable from
; the far side, and a 227 carrying it tells the client to connect somewhere
; nothing is listening. It is the same feature as vsftpd's `pasv_address` and
; ProFTPD's `MasqueradeAddress`, and it is configuration for the same reason
; they made it configuration.
;
; EPSV needs none of this, carrying only a port - so a client that speaks it
; works behind NAT with no setting at all, and fd_c_pasv's refusal says so.
; -----------------------------------------------------------------------------
; fd_c_pasv is its one caller, so AX is spent rather than kept.
fd_pasv_addr:
    mov ax, [fd_pasv]
    or ax, [fd_pasv+2]              ; CF=0 either way
    jz .own
    mov ax, [fd_pasv]               ; the configured one, straight across
    mov [fd_ip], ax
    mov ax, [fd_pasv+2]
    mov [fd_ip+2], ax
    ret                             ; ...with the `or`'s CF=0
.own:
    jmp fd_getaddr                  ; ...and its CF is the answer

; --- fd_c_epsv - 229, and NO address at all ----------------------------------
; RFC 2428's reply carries only the port, which is why the clients that prefer
; it work on a machine whose address the server cannot name. It is offered
; second rather than first because PASV is what everything understands.
fd_c_epsv:
    call fd_data_listen
    mov si, fd_r425
    jc .say
    mov di, fd_outb2
    mov si, fd_r229
    call fd_dcat
    mov ax, [fd_dport]
    call fd_dnum
    mov si, fd_r229b
    call fd_dcat
    jmp fd_say2
.say:
    jmp fd_reply

; -----------------------------------------------------------------------------
; fd_c_port - active mode: WE connect out to the address the client names
;
; `PORT h1,h2,h3,h4,p1,p2` is rebuilt into a dotted quad, because NETV_OPEN
; takes a host STRING - a name or a quad - and never a packed address, since
; resolution is part of connecting (netpkg.inc).
;
; Six fields are parsed into fd_pf FIRST and the string is built afterwards.
; Doing both in one pass is what the first version tried, and the port's two
; fields have to be combined while the host's four have to be punctuated - so
; one loop ends up carrying two unrelated state machines and a `mul` whose DX
; collides with the flag tracking whether a field had any digits at all.
; -----------------------------------------------------------------------------
fd_c_port:
    call fd_data_drop
    mov si, fd_arg
    mov di, fd_pf
    xor cx, cx                      ; fields taken
.nf:
    cmp cx, 6
    jae .built
    call fd_pbyte                   ; a field that is empty, or cannot be a
    jc .bad                         ; byte, is not a PORT argument
    mov [di], bl                    ; ...so a BYTE is what is kept
    inc di
    inc cx
    mov al, [si]
    cmp al, ','
    jne .built
    inc si
    jmp short .nf
.built:
    cmp cx, 6
    jne .bad
    ; --- the dotted quad ---
    mov di, fd_dhost
    mov si, fd_pf
    mov dl, '.'
    call fd_quad
    mov byte [di], 0
    ; --- the port: p1 * 256 + p2, big-endian on the wire ---
    mov ah, [fd_pf+4]
    mov al, [fd_pf+5]
    mov [fd_dport], ax
    or ax, ax
    jz .bad                         ; port 0 is not a port
    mov si, fd_dhost
    mov cx, ax
    mov bl, NETV_OPEN
    call fd_net
    jc .noconn                      ; **NOT 501.** The argument parsed; what
                                    ; failed is the CONNECTION
    mov [fd_dhnd], al
    mov byte [fd_dmode], DM_PORT
    mov bl, NETV_BULK               ; ACTIVE mode dials out, so the socket is
    call fd_net                     ; here rather than accepted later - and it
                                    ; is still empty, so the swap is free
                                    ; (SPEC.md 72.21.1)
    mov si, fd_r200
    jmp fd_reply
.noconn:
    ; 425 IS TRANSIENT AND 501 IS PERMANENT, and the difference decides
    ; whether the client retries. The commonest cause here is NETE_FULL: four
    ; handles (netpkg.inc), and a session that has just ended still holds one
    ; while TCP finishes its close - so a client reconnecting immediately
    ; finds nothing free. Answered 501 it gives up and reports a malformed
    ; command; answered 425 it tries again a moment later and succeeds.
    mov si, fd_r425
    jmp short .drop
.bad:
    mov si, fd_r501
.drop:
    call fd_data_drop
    jmp fd_reply

; --- fd_session - AL = a control handle just accepted, SI = what the log says
; The one place a session BEGINS: fd_step's accept in FD_LISTEN and
; fd_second's takeover of a stale one both arrive here, so the two cannot
; drift about what a new session resets. Clobbers SI.
fd_session:
    mov [fd_chnd], al
    mov byte [fd_st], FD_CTRL
    mov byte [fd_auth], 0
    mov word [fd_clen], 0
    mov byte [fd_rowed], 1          ; **A NEW SESSION STARTS AT THE ROOT**, and
                                    ; this is a FLAG rather than the work: a
                                    ; worker may not touch a file (SPEC.md
                                    ; 20.6 rule 7) and standing in a folder is
                                    ; OSAPI_FILE_GOTO_QM. fd_wake spends it, ahead
                                    ; of any request, and there is time for
                                    ; several UI passes before the client's
                                    ; first command arrives - it has to read
                                    ; the 220 and log in first
    call fd_reset_xfer
    call fd_cidle_stamp             ; the session's clock starts at the 220
    call fd_log
    mov si, fd_r220
    jmp fd_reply

; --- fd_stale - is the session holding the server worth keeping? ------------
; out: CF=1 = yes, keep it (refuse the newcomer); CF=0 = it is stale
;
; A TRANSFER IS ALWAYS WORTH KEEPING, whatever the control connection has
; been saying - a STOR moves megabytes while it says nothing at all, which is
; SPEC.md 77.24's protocol and not a symptom.
fd_stale:
    push ax
    push bx
    push cx
    cmp byte [fd_xf], FX_NONE
    stc                             ; CF=1, keep - stc leaves ZF alone
    jne .x
    ; --- ALREADY CLOSED beats any clock -----------------------------------
    ; A client that closes without QUIT - which is most of them, and every
    ; reconnect in the field's FileZilla log - leaves a control socket that
    ; is no longer UP. The session is over the moment that is true, whatever
    ; [fd_cidle] says: waiting FD_YIELD_T to agree with the socket would
    ; refuse the reconnect that FOLLOWS a close, which is the commonest
    ; sequence there is.
    mov al, [fd_chnd]
    or al, al                       ; CF=0
    jz .x                           ; no control socket at all: gone
    mov bl, NETV_STATUS
    call fd_net
    jc .clock                       ; the driver would not say: fall back on
    cmp ah, NSK_UP                  ; the clock rather than guess
    je .clock
    cmp ah, NSK_CONNECT
    je .clock
    clc                             ; the peer has gone: not stale, FINISHED
    jmp short .x
.clock:
    call OSAPI_GET_TICKS
    sub ax, [fd_cidle]              ; modular, across the counter's wrap
    cmp ax, FD_YIELD_T              ; ...and THE COMPARE IS THE ANSWER: CF=1,
.x:                                 ; below FD_YIELD_T, is keep
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; fd_second - a SECOND client knocked while we are serving one (SPEC.md 77.29)
;
; **A CONNECTION NOBODY ACCEPTS IS NOT REFUSED, IT IS IGNORED**, and from the
; other end those look nothing alike. The stack completes the handshake into a
; pending child on its own, so the client's connect() SUCCEEDS; ftpd then
; never calls NETV_ACCEPT, because it only does that in FD_LISTEN - and the
; client sits on an established socket waiting for a greeting that cannot
; come. FileZilla found this in the field: it opens a second control
; connection to transfer with while the first browses, and hung on
; "Connection established, waiting for welcome message" for ever. WinSCP uses
; one connection and never saw it.
;
; So the knock is answered: accept, say 421, close. The client gets an error
; it can act on in the same instant instead of a twenty-second silence.
;
; NOT DURING A TRANSFER. Accepting costs a socket, and a passive transfer is
; already holding all four (77.28) - so the accept would fail anyway, and
; trying spends a driver call per poll to find that out. The window this
; leaves open is a second client knocking mid-transfer, which is exactly when
; there is nothing to give it.
; =============================================================================
fd_second:
    push ax
    push bx
    push si
    cmp byte [fd_xf], FX_NONE
    jne .out                        ; mid-transfer: no slot to spare anyway
    mov al, [fd_lhnd]
    or al, al
    jz .out
    mov bh, NET_CLASS
    mov bl, NETV_ACCEPT
    call OSAPI_DRV_CALL
    jc .out
    or ax, ax
    jz .out                         ; nobody knocked, which is the usual answer
    mov [fd_rjhnd], al
    ; -----------------------------------------------------------------------
    ; **A STALE SESSION YIELDS; A LIVE ONE DOES NOT** (SPEC.md 77.29.1).
    ; Refusing unconditionally was the first version and the gate caught what
    ; it costs: a client that VANISHED still owns the server until a watchdog
    ; notices, so every honest reconnect in that window got 421 - which is an
    ; error where there used to be a hang, but is still the server refusing
    ; the only client that is actually there.
    ;
    ; A knock is EVIDENCE. If the session holding the server has said nothing
    ; for FD_YIELD_T and has no transfer running, it is far more likely gone
    ; than thinking, so it is dropped and the newcomer takes its place.
    ; FileZilla's second connection arrives while the first is mid-command,
    ; which is exactly the case this does NOT displace.
    ; -----------------------------------------------------------------------
    call fd_stale
    jc  .refuse
    push ax
    call fd_bye                     ; the old one is gone: let it go, and the
    pop ax                          ; next pass accepts this handle properly
    mov si, fd_l_took
    call fd_session
    jmp short .out
.refuse:
    ; --- the bounded send, ON THE REFUSED HANDLE - fd_reply_h takes it in AL
    ; rather than through [fd_chnd], because that cell yields to the UI task
    ; (SPEC.md 77.29) ---
    mov si, fd_r421
    call fd_reply_h
    mov al, [fd_rjhnd]
    mov bl, NETV_ABORT              ; refused before it said a word: there is
    call fd_net                     ; nothing in flight for it to lose
    mov si, fd_l_busy
    call fd_log
.out:
    pop si
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_data_drop / fd_data_abort - let the data handles go
;
; **WHICH VERB IS NOT A DETAIL** (SPEC.md 77.25). NETV_CLOSE is right when
; the transfer SUCCEEDED: closing the data connection is how FTP signals
; end-of-file, and the peer has to be able to read what is still in flight.
; NETV_ABORT is right when it FAILED: the peer has gone, a close against one
; that never answers holds its slot for the retransmit timer's whole run, and
; NET_SOCKS is four - so that one slot is the difference between the next
; session listing a directory and sitting at its 150 until it times out too.
;
; The two share a body and differ by the verb in [fd_dverb], because a second
; copy of this walk is a second place to forget a handle.
; -----------------------------------------------------------------------------
fd_data_abort:
    push ax
    mov al, NETV_ABORT
    jmp short fd_data_drop_v
fd_data_drop:
    push ax
    mov al, NETV_CLOSE
fd_data_drop_v:                     ; AL = the verb; AX was pushed above
    push bx
    push si
    mov [fd_dverb], al              ; banked: fd_hverb leaves BX the driver's
    mov bl, al
    mov si, fd_dhnd
    call fd_hverb
    mov si, fd_dlhnd
    mov bl, [fd_dverb]
    call fd_hverb
    mov byte [fd_dmode], DM_NONE
    pop si
    jmp fd_x2

; --- fd_hclose / fd_hverb - one socket handle byte, given back --------------
; in:  SI -> the handle byte (0 = none, and then nothing happens); fd_hverb
;      takes the verb in BL, fd_hclose is NETV_CLOSE
; out: the byte is 0. AX and BX are the driver's; everything else preserved
fd_hclose:
    mov bl, NETV_CLOSE
fd_hverb:
    mov al, [si]
    or al, al
    jz .none
    call fd_net
    mov byte [si], 0
.none:
    ret

; --- fd_run - OSAPI_FONT_RUN, black on white: SI = text, CX,DX = the pen -----
; Every run this window letters is the same pair, and eight sites carried it.
; AX is clobbered (it was the colour pair at every one of them).
fd_run:
    mov ax, CWHITE * 256 + CBLACK
    call OSAPI_FONT_RUN
    ret

; --- fd_net - OSAPI_DRV_CALL on NET_CLASS, verb in BL -----------------------
; Every register as OSAPI_DRV_CALL takes and leaves it; BH is NET_CLASS after.
; The ONE-OFF verbs come through here - listen, open, close, the reply's send.
; What a transfer does per pass (fd_send_stage, fd_recv_stage, fd_data_ready,
; fd_ctl_poll, fd_second's knock) keeps the inline far call, so the loop the
; KB/s is measured on gains no near call.
fd_net:
    mov bh, NET_CLASS
    call OSAPI_DRV_CALL
    ret

; --- fd_reset_xfer - forget everything about a transfer ----------------------
fd_reset_xfer:
    mov byte [fd_xf], FX_NONE
    mov word [fd_sfill], 0
    mov word [fd_sout], 0
%if FD_STG2
    mov byte [fd_sfb], 0            ; **BOTH STAGES BACK TO THE START**
    mov byte [fd_scb], 0            ; (SPEC.md 77.41): LIST and RETR use stage
%endif
    mov word [fd_scnt], 0           ; 0 only, so every transfer begins there
    mov word [fd_foff], 0
    mov word [fd_foff+2], 0
    mov byte [fd_created], 0
    mov word [fd_lord], 0
    mov byte [fd_lmore], 0
    mov byte [fd_lfail], 0
    mov word [fd_xbytes], 0
    mov word [fd_xbytes+2], 0
    jmp fd_wdog_stamp              ; LAST, so the stamp records the counters
                                    ; this routine just zeroed rather than the
                                    ; finished transfer's - a fresh deadline
                                    ; for whatever comes next

; -----------------------------------------------------------------------------
; fd_data_ready - is the data connection usable yet?
; out: CF=0 = yes; CF=1 = not yet (or it failed: 425 sent, [fd_xf] FX_NONE)
; -----------------------------------------------------------------------------
fd_data_ready:
    push ax
    push bx
    push cx
    mov al, [fd_dmode]
    cmp al, DM_UP
    je .yes
    cmp al, DM_PASV
    je .pasv
    cmp al, DM_PORT
    je .port
    jmp short .no                   ; DM_NONE: nothing was ever arranged
.pasv:
    mov al, [fd_dlhnd]
    mov bh, NET_CLASS
    mov bl, NETV_ACCEPT
    call OSAPI_DRV_CALL
    jc .busy
    or ax, ax
    jz .no                          ; nobody yet - the ordinary answer
    mov [fd_dhnd], al
    mov al, [fd_dlhnd]              ; **THE LISTENER GOES NOW.** It is single-use
    mov bl, NETV_CLOSE              ; and it is the fourth of four handles
    call fd_net
    mov byte [fd_dlhnd], 0
    mov byte [fd_dmode], DM_UP
    jmp short .yes
.port:
    mov al, [fd_dhnd]
    mov bh, NET_CLASS
    mov bl, NETV_STATUS
    call OSAPI_DRV_CALL
    jc .busy
    cmp ah, NSK_UP
    je .isup
    cmp ah, NSK_CONNECT
    je .no
    cmp ah, NSK_CLOSING             ; **CONNECTED, SENT AND CLOSED BEFORE WE
    je .isup                        ; LOOKED** (SPEC.md 77.53): a small STOR's
    jmp short .failed               ; client is done in one window, and its
                                    ; FIN is its end-of-file - so the bytes
                                    ; are readable and fd_recv_stage drains
.isup:                              ; them to CX = 0 like any other close
    mov byte [fd_dmode], DM_UP
.yes:
    pop cx
    pop bx
    pop ax
    clc
    ret
.busy:
    cmp ax, NETE_BUSY
    je .no
.failed:
    push si                         ; **SAID, NOT SILENT** (SPEC.md 77.53):
    mov si, fd_r425                 ; this dropped the socket and forgot the
    call fd_xfail                   ; transfer with no reply, and the client
    pop si                          ; waited for a 226 that could not come
.no:
    pop cx
    pop bx
    pop ax
    stc
    ret

; =============================================================================
; THE TRANSFERS - and every one of them is a stage-and-commit loop
;
; Nothing here touches a file. Each of these fills the stage or drains it and
; asks the UI task for the disk half through [fd_req] (see the file header),
; then does nothing at all until the answer comes back.
; =============================================================================

; --- fd_post - hand a request to the UI task and stop -----------------------
; in: AL = an FR_*. **THE FLAG IS WRITTEN LAST**: every argument is already in
; place, and the UI task may run the instant this byte lands.
fd_post:
    mov [fd_req], al
    jmp fd_kick

; -----------------------------------------------------------------------------
; fd_xfer_poll - push whatever transfer is running along by one step
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; fd_log_stall - one line naming WHERE a transfer died and what the wire said
;
; The field cannot attach a debugger, and the one thing every report of this
; failure agreed on was a byte count - "always the exact same 106KB" - which
; is the observation that ruled out a timing race and sent this looking at
; the stack instead. So the server writes that number down itself, with the
; socket's own state beside it: `Stalled: 106496 bytes, sk 3 q 0`.
;
; NSK_* is what NETV_STATUS answers in AH and the queued count in CX, so a
; stall with the socket still UP and nothing queued is a different bug from
; one with the socket already CLOSING - and telling those apart is most of
; the remaining work (SPEC.md 77.19.1).
; -----------------------------------------------------------------------------
fd_log_stall:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov di, fd_outb2
    mov si, fd_l_stall
    call fd_dcat
    mov ax, [fd_xbytes]
    mov dx, [fd_xbytes+2]
    call fd_dnum32
    mov si, fd_l_stb
    call fd_dcat
    mov al, [fd_dhnd]               ; ...and what the DRIVER thinks of it
    mov bl, NETV_STATUS
    call fd_net
    jc .nost
    push cx
    mov al, ah                      ; AH = NSK_*
    xor ah, ah
    call fd_dnum
    mov si, fd_l_stq
    call fd_dcat
    pop ax                          ; CX = what is still queued
    call fd_dnum
.nost:
    call fd_log2
    jmp fd_x6

; -----------------------------------------------------------------------------
; fd_cidle_stamp / fd_cidle_check - the control connection's idle clock
; out (check): CF=1 = this client has said nothing for FD_CIDLE_T and is gone
;
; A TRANSFER IN PROGRESS IS NOT IDLE, and that is the whole subtlety: a STOR
; moves megabytes over the data connection while the control connection says
; precisely nothing, which is the protocol (77.24) and not a symptom. So the
; check stands down whenever [fd_xf] is running and leaves that case to
; FD_WDOG_T, which measures the thing that IS moving.
; -----------------------------------------------------------------------------
fd_cidle_stamp:
    push ax
    call OSAPI_GET_TICKS
    mov [fd_cidle], ax
    pop ax
    ret

fd_cidle_check:
    push ax
    cmp byte [fd_xf], FX_NONE
    jne .live                       ; a transfer is running: the data
    call OSAPI_GET_TICKS            ; connection's own watchdog owns this
    sub ax, [fd_cidle]              ; modular, across the counter's wrap
    cmp ax, FD_CIDLE_T
    jb .live
    pop ax
    stc
    ret
.live:
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; fd_wdog_stamp / fd_wdog_check - the transfer watchdog (SPEC.md 77.19)
;
; PROGRESS IS MEASURED, NOT ASSUMED. The stamp is taken against a PROGRESS
; COUNTER rather than on every poll, because fd_xfer_poll runs on the worker
; many times a second whether or not a byte has moved - stamping there would
; make the watchdog a clock that can never expire, which is the shape this
; kind of guard usually fails in.
;
; What counts as progress is the same number for both directions: the stage's
; fill for a receive and its drain for a send. Either one changing means the
; wire is alive.
;
; The comparison is `sub` and `cmp`, which is modular in 16 bits and therefore
; correct across the tick counter's own wrap - the discipline SPEC.md 13.9's
; timer and sch_isr's wake scan both use.
; -----------------------------------------------------------------------------
; **THE PROGRESS METRIC IS fd_xbytes, NOT THE STAGE** (SPEC.md 77.41). It was
; [fd_sfill] + [fd_sout] - "one of them moves on every byte, in either
; direction" - and that stopped being true the moment there were two stages:
; fd_handoff RESETS fd_sfill on every commit, so a check landing after two
; handoffs can read the same value across real progress and abort a transfer
; that is working perfectly. fd_xbytes is what fd_count already maintains for
; both directions and it only ever goes up; the halves are folded so a word
; comparison still sees every byte.
fd_wdog_stamp:
    push ax
    call OSAPI_GET_TICKS
    mov [fd_wdog], ax
    mov ax, [fd_xbytes]
    add ax, [fd_xbytes+2]
    mov [fd_wprog], ax
    pop ax
    ret

fd_wdog_check:
    push ax
    push bx
    mov ax, [fd_xbytes]
    add ax, [fd_xbytes+2]
    cmp ax, [fd_wprog]
    jne .moved
    call OSAPI_GET_TICKS
    sub ax, [fd_wdog]
    cmp ax, FD_WDOG_T
    jb .ok
    pop bx                          ; EXPIRED: the socket goes back, which is
    pop ax                          ; the whole point - the reply is a courtesy
    stc                             ; to a client that may not still be there
    ret
.moved:
    call fd_wdog_stamp
.ok:
    pop bx
    pop ax
    clc
    ret

fd_xfer_poll:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov al, [fd_xf]
    cmp al, FX_NONE
    je .out
    call fd_wdog_check              ; **BEFORE the work, not after**: a poll
    jc .stalled                     ; that refuses to send must still be able
    cmp al, FX_LIST                 ; to expire, and every branch below can
    je .list                        ; return without moving a byte
    cmp al, FX_RETR
    je .retr
    cmp al, FX_STOR
    je .stor
    jmp .out
.stalled:
    push si
    mov si, fd_l_part
    call fd_log_rate                ; how far, and how fast, before the stall
    pop si
    call fd_log_stall               ; **THE LOG IS THE INSTRUMENT.** A stall
    mov si, fd_r426                 ; that only says "it stopped" leaves the
    call fd_xfail                   ; next person guessing; one that names the
    jmp .out                        ; byte it stopped at, and what the socket
                                    ; thought, is a measurement (SPEC.md 77.19.1)
.list:
    call fd_send_stage
    jc .out                         ; still draining, or the wire is busy
    cmp byte [fd_lmore], 0
    je .lend
    mov al, FR_LIST                 ; more entries: refill the stage
    call fd_post
    jmp short .out
.lend:
    call fd_xdone
    jmp short .out
.retr:
    call fd_send_stage
    jc .out
    cmp byte [fd_lmore], 0          ; FR_READ sets it when the chunk it
    je .lend                        ; delivered was a full one, so there may
    mov al, FR_READ                 ; be more
    call fd_post
    jmp short .out
.stor:
    call fd_recv_stage
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_send_stage - push [fd_sout]..[fd_sfill] of the stage at the data socket
; out: CF=1 = there is more to send (or the wire was busy); CF=0 = it is empty
; -----------------------------------------------------------------------------
fd_send_stage:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call fd_data_ready
    jc .later
.more:                              ; the same drain as fd_recv_stage, and for
    mov ax, [fd_sfill]              ; the same reason (SPEC.md 77.30): one
    sub ax, [fd_sout]               ; NET_SKMAX per worker pass is ~1KB a tick
    jz .empty
    cmp ax, NET_SKMAX
    jbe .n
    mov ax, NET_SKMAX
.n:
    mov cx, ax
    mov si, fd_stage                ; a LIST's rows are in our own segment...
    cmp byte [fd_xf], FX_RETR
    jne .own
    call fd_fillp                   ; ...and a RETR's file is wherever fd_do_
    mov si, ax                      ; read put it - STOR's 32KB stage when it
    mov es, dx                      ; was claimed (SPEC.md 77.51)
.own:
    add si, [fd_sout]
    mov al, [fd_dhnd]
    mov bh, NET_CLASS
    mov bl, NETV_SEND
    call OSAPI_DRV_CALL_AT          ; **_AT: ES IS OURS TO SET** (SPEC.md
    push ds                         ; 20.11.2) - the plain door would put our
    pop es                          ; segment back over the claim's
    jc .later
    call fd_count                   ; COUNTED HERE, where the bytes really move
    add [fd_sout], cx               ; **BY WHAT WAS TAKEN**, which may be less
    or cx, cx                       ; than asked and may be 0 (netpkg.inc)
    jz .later                       ; ...and a zero means the wire is full: the
    mov ax, [fd_sout]               ; loop must END on it or it spins
    cmp ax, [fd_sfill]
    jb .more
.empty:
    mov word [fd_sout], 0
    mov word [fd_sfill], 0
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.later:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; fd_recv_stage - take bytes into the stage; commit whenever a CHUNK is full
;
; **A COMMIT IS A WHOLE NUMBER OF CLUSTERS AND THE LAST ONE IS WHATEVER IS
; LEFT** - OSAPI_FILE_APPEND's precondition, and the reason this buffers
; instead of writing what each recv happened to deliver (SPEC.md 18.4.4).
; -----------------------------------------------------------------------------
fd_recv_stage:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    call fd_data_ready
    jc .out
    ; -----------------------------------------------------------------------
    ; **DRAIN, DO NOT SIP** (SPEC.md 77.30). This read ONE NET_SKMAX buffer
    ; and returned to the scheduler, so the transfer moved at most 1KB per
    ; worker pass - and a worker pass is about a system tick. 1024 bytes at
    ; 18.2 Hz is ~18 KB/s of ceiling before anything else is counted, and the
    ; field measured 7. The per-BYTE work cannot explain that: checksum plus
    ; two copies at ~30 cycles a byte is a 155 KB/s ceiling on a 4.77MHz
    ; 8088. The cost was per PASS, and the fix is to keep asking while the
    ; socket keeps answering, until the stage is full or the wire goes quiet.
    ;
    ; It is bounded by the STAGE, which is the point: the loop cannot run
    ; longer than one chunk's worth of bytes, and it ends the moment a RECV
    ; returns nothing - which is what "the wire is empty for now" looks like.
    ; -----------------------------------------------------------------------
.more:
    mov ax, [fd_chunk]
    sub ax, [fd_sfill]
    jz .commit                      ; a full chunk is waiting to go to disk
    cmp ax, NET_SKMAX
    jbe .n
    mov ax, NET_SKMAX
.n:
    mov cx, ax
    push cx
    call fd_fillp                   ; THE STAGE THE WORKER OWNS, far: it is not
    mov di, ax                      ; the one the UI task may be writing, and
    mov es, dx                      ; stage 1 is not even in our segment
    pop cx
    add di, [fd_sfill]
    mov al, [fd_dhnd]
    mov bh, NET_CLASS
    mov bl, NETV_RECV
    call OSAPI_DRV_CALL_AT          ; **_AT: ES IS OURS TO SET** (SPEC.md
    push ds                         ; 20.11.2), and it goes straight back
    pop es                          ; because everything else here expects it
    jc .busyq
    or cx, cx
    jz .quiet
    call fd_count                   ; ...and here, for the other direction
    add [fd_sfill], cx
    mov ax, [fd_sfill]
    cmp ax, [fd_chunk]
    jb .more                        ; ...and ASK AGAIN rather than waiting for
.commit:                            ; the next pass to ask
    ; -----------------------------------------------------------------------
    ; **THE PREVIOUS COMMIT IS THE BACK PRESSURE** (SPEC.md 77.41). With one
    ; stage there is nowhere to put the next byte until the UI task gives this
    ; one back, and that is the 31% the field measured. With two, the handoff
    ; below flips us onto the other stage and the loop keeps reading - until
    ; THAT one fills too, which is this test and is the point the buffering
    ; genuinely runs out.
    ; -----------------------------------------------------------------------
    cmp byte [fd_req], FR_NONE
    jne .out                        ; still with the UI task: nothing to hand
    call fd_handoff                 ; ...ours becomes theirs, and we flip
    mov al, FR_WCREATE
    cmp byte [fd_created], 0
    je .p
    mov al, FR_WAPPEND
.p:
    call fd_post
%if FD_STG2
    cmp word [fd_stg2], 0
    je .out                         ; one stage: this pass is done, as before
    jmp .more                       ; ...AND KEEP READING, into the stage the
                                    ; handoff just moved us to. Bounded: the
                                    ; next .commit finds [fd_req] set
%else
    jmp short .out                  ; one stage: this pass is done
%endif
.quiet:
    ; NOTHING READ IS NOT AN END (netpkg.inc): the end is NSK_CLOSING with
    ; nothing left to read, and a transfer that believed a zero would truncate
    ; every file that arrived in more than one piece.
    mov al, [fd_dhnd]
    mov bh, NET_CLASS
    mov bl, NETV_STATUS
    call OSAPI_DRV_CALL
    jc .busyq
    cmp ah, NSK_UP
    je .out
    cmp ah, NSK_CONNECT
    je .out
    or cx, cx
    jnz .out                        ; closing, and there is still data behind
    ; --- the client has finished. Commit the tail, whatever size it is ---
    cmp byte [fd_req], FR_NONE      ; a commit is still out: the tail waits for
    jne .out                        ; it, and this pass has nothing to do
    cmp word [fd_sfill], 0
    jne .last
    cmp byte [fd_created], 0
    je .last
%if FD_WSEQF
    cmp byte [fd_noseq], 0          ; A HELD STREAM OWES ITS CLOSE (SPEC.md
    je .last                        ; 77.50.1): a file that is a whole number
%endif                              ; of chunks ends with nothing staged, and
    jmp short .fin                  ; finishing here sent the 226 with the last
.last:                              ; up-to-256KB still unlinked
    call fd_handoff                 ; the tail is a commit like any other
    mov al, FR_WCREATE
    cmp byte [fd_created], 0
    je .lp
    mov al, FR_WAPPEND
.lp:
    mov byte [fd_lmore], 2          ; ...and this was the LAST one, so fd_wake
    call fd_post                    ; finishes the transfer rather than asking
    jmp short .out                  ; for more
.fin:
    call fd_xdone
.busyq:
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_xrefuse - say no to a transfer the client has ALREADY dialled in for
;
; **A REFUSAL MUST RELEASE THE DATA CONNECTION.** By the time RETR or STOR
; arrives the client has answered the 227 and its end is connected, so a
; refusal that only sends a reply leaves a passive listener armed with a
; connection waiting on it that nothing will ever accept.
;
; It is not merely untidy: those handles are FOUR (netpkg.inc), and a leaked
; one is the fourth. Measured, a read-only STOR followed by an ordinary LIST
; left the listener, the control connection, the stranded socket and the new
; passive listener all live - so NETV_ACCEPT had no handle to make the data
; connection from, and the LIST sat at its 150 until the client timed out. A
; refusal one command earlier is what a hung transfer two commands later
; looked like.
; -----------------------------------------------------------------------------
; --- fd_xdone - a transfer finished cleanly ----------------------------------
fd_xdone:
    push si
    cmp byte [fd_xf], FX_STOR       ; ...BEFORE fd_reset_xfer, which is what
    mov si, fd_l_got                ; clears both the counter and the state
    je .say                         ; this is choosing between
    mov si, fd_l_sent
.say:
    call fd_log_rate
    ; **AFTER A STOR THE CLIENT HAS ALREADY CLOSED** (SPEC.md 77.28): its
    ; close is how it signalled end-of-file, so our socket is in CLOSE_WAIT
    ; and there is nothing in flight for it to lose. Aborting returns the
    ; slot at once where a graceful close holds it for a FIN round trip -
    ; and back-to-back uploads were running the four-socket pool dry on
    ; SUCCESS, which is how the gate found this.
    ;
    ; A RETR or a LIST is the other way round and MUST close: the close IS
    ; the end-of-file, and an abort truncates whatever the client has not
    ; read yet.
    cmp byte [fd_xf], FX_STOR
    jne .close
    call fd_data_abort
    jmp short .dropped
.close:
    call fd_data_drop
.dropped:
    mov si, fd_r226
    cmp byte [fd_lfail], 0          ; a LIST of a folder that is not there
    je .reply                       ; ends here too, its data connection
    mov si, fd_r550                 ; closed empty (SPEC.md 77.25.1)
.reply:
    call fd_reset_xfer              ; (moves no SI)
    call fd_reply
    pop si
    ret

; --- the one-shots' reply tails ---------------------------------------------
; Every fd_do_* ends by putting the folder back (fd_unbank, which keeps AX
; and SI) and answering: a fixed reply, 550, or the FERR_* in AX translated.
fd_unb550:
    mov si, fd_r550
fd_unbreply:
    call fd_unbank
    jmp fd_reply
fd_unbferr:
    call fd_unbank
    call fd_ferr_sel
    jmp fd_reply

; -----------------------------------------------------------------------------
; fd_ferr_sel - AX = a FERR_* -> SI = the reply that is TRUE about it
; out: SI = the string; preserves everything else
;
; **THE SERVER USED TO ANSWER 552 "disk full or protected" TO EVERY WRITE
; FAILURE**, and the field found out the hard way what that costs. Uploading
; `banana split.mod` failed instantly with "disk full or protected" on a
; volume with 20MB free; the name was the problem - 8.3 has no room for
; twelve characters and a space - and the reply sent the investigation at the
; disk instead. Renaming it to `banana.mod` worked.
;
; The kernel has said which it was all along (FERR_NAME 3, FERR_FULL 6,
; FERR_PROT 8 - os88api.inc); this package threw the distinction away one
; instruction after receiving it. A reply that names the wrong cause is worse
; than a vague one, because it is ACTED on: SPEC.md 47 rule 3's rule about
; greying a fact rather than a guess, one layer out at the wire.
; -----------------------------------------------------------------------------
fd_ferr_sel:
    ; ONE WORD PER CODE, indexed by it: FERR_NOENT, _EXIST and _WPROT are
    ; the three the ONE-SHOTS bring - DELE, RNTO and RMD reach here too, and
    ; for them "no such file" is the COMMON answer rather than an oddity.
    ; FERR_EXIST is "550 That name is already in use" and NOT "no such
    ; file", which is the exact inversion: it demonstrably exists. FERR_IO,
    ; FERR_NODISK, FERR_BIG and anything new take the honest catch-all, "it
    ; failed" - which a table one code short of a new FERR_* falls to.
    mov si, fd_r552
    cmp ax, FD_NFERR
    jae .out
    mov si, ax
    shl si, 1
    mov si, [fd_ferr_tab+si]
.out:
    ret
fd_ferr_tab:
    dw fd_r552                      ; FERR_OK (never an error here)
    dw fd_r552                      ; FERR_NODISK
    dw fd_r552                      ; FERR_IO
    dw fd_r553                      ; FERR_NAME
    dw fd_r550                      ; FERR_NOENT
    dw fd_r550e                     ; FERR_EXIST
    dw fd_r552f                     ; FERR_FULL
    dw fd_r552f                     ; FERR_DIRFULL
    dw fd_r550w                     ; FERR_PROT
    dw fd_r552w                     ; FERR_WPROT
FD_NFERR    equ ($ - fd_ferr_tab) / 2
%if FERR_NAME != 3 || FERR_NOENT != 4 || FERR_EXIST != 5 || FERR_FULL != 6 || FERR_DIRFULL != 7 || FERR_PROT != 8 || FERR_WPROT != 9
  %error "fd_ferr_tab is indexed by FERR_* - os88api.inc renumbered one"
%endif

; --- fd_xfail - it did not. SI = the reply to send ---------------------------
; ...and fd_xrefuse, a transfer REFUSED before a byte moved, is the same
; three instructions: nothing is in flight for the peer to lose either way,
; so the abort is right for both. It was a second copy of them.
fd_xrefuse:
fd_xfail:
    call fd_data_abort              ; FAILED: the peer is gone, so the slot
                                    ; comes back now (SPEC.md 77.25)
    call fd_reset_xfer
    jmp fd_reply

; =============================================================================
; THE COMMANDS THAT MOVE DATA
; =============================================================================

; --- fd_have_data - is a PASV or PORT still armed? CF=1 = no, and 425 sent ---
; Its three callers are command handlers, so SI is spent (fd_c_type says why).
fd_have_data:
    cmp byte [fd_dmode], DM_NONE    ; CF=0: nothing is below DM_NONE
    jne .ok
    mov si, fd_r425n
    call fd_reply
    stc
.ok:
    ret

; --- fd_c_list / fd_c_nlst ---------------------------------------------------
; NLST is the same walk with only the name on each line, which is one byte of
; state rather than a second builder - and the two CANNOT drift about which
; entries they show, which is the part that matters.
fd_c_list:
    mov byte [fd_lstyle], 0
    jmp short fd_list_go
fd_c_nlst:
    mov byte [fd_lstyle], 1
fd_list_go:
    call fd_have_data
    jc .out
    mov byte [fd_lsdir], 0
    call fd_lsopts                  ; `LIST -a` is a LISTING (SPEC.md 77.46)
    cmp word [fd_arglen], 0
    je .noarg
    call fd_keepname                ; **THE NAME IS BANKED HERE TOO** - the
                                    ; walk below re-runs once per stage and
                                    ; the control buffer is reused by the
                                    ; next command, RETR's reason exactly
    mov di, fd_xname                ; ...with a '/' appended ONCE, so the
.z:                                 ; WHOLE argument is fd_split's directory
    cmp byte [di], 0                ; half: each pass walks INTO the named
    je .z0                          ; folder and fd_leaf is left empty,
    inc di                          ; never looked up
    jmp short .z
.z0:
    cmp di, fd_xname + FD_PATHMAX - 2
    jae .toolong                    ; no room for the slash: refuse, never
    mov word [di], '/'              ; truncate into a DIFFERENT directory
    mov byte [fd_lsdir], 1
.noarg:
    mov word [fd_lord], 0
    mov word [fd_sfill], 0
    mov word [fd_sout], 0
    mov byte [fd_lmore], 0
    mov si, fd_r150
    call fd_reply
    mov byte [fd_xf], FX_LIST
    call fd_xstart              ; the clock (SPEC.md 77.23)
    mov al, FR_LIST
    jmp fd_post
.toolong:
    mov si, fd_r550
    jmp fd_reply
.out:
    ret

; --- fd_c_retr ---------------------------------------------------------------
fd_c_retr:
    call fd_have_data
    jc .out
    cmp word [fd_arglen], 0
    je .noname
    mov word [fd_foff], 0
    mov word [fd_foff+2], 0
    mov word [fd_sfill], 0
    mov word [fd_sout], 0
    mov byte [fd_lmore], 0
    mov di, fd_rcur                 ; a new file: the cursor names none
    call os88_rseq_new
    call fd_keepname                ; **THE NAME IS BANKED HERE TOO.** A RETR
                                    ; runs for as long as the download takes
                                    ; and the control buffer is reused by the
                                    ; next command, exactly as it is for STOR
    mov al, FR_RDCHK                ; **THE CHECK COMES FIRST**: a 150 sent
    jmp fd_post                     ; before the file is known to exist has to
                                    ; be followed by a 550, and some clients
                                    ; have already opened their end by then
.noname:
    mov si, fd_r501
    jmp fd_reply
.out:
    ret

; --- fd_c_stor ---------------------------------------------------------------
fd_c_stor:
    call fd_have_data
    jc .out
    mov si, fd_r501
    cmp word [fd_arglen], 0
    je .refuse
    mov si, fd_r550w
    cmp byte [fd_ro], 0
    je .allowed
.refuse:
    jmp fd_xrefuse
.allowed:
    mov word [fd_sfill], 0
    mov word [fd_sout], 0
%if FD_STG2
    mov byte [fd_sfb], 0            ; ...and the stages, for the same reason
    mov byte [fd_scb], 0
%endif
    mov word [fd_scnt], 0
    mov byte [fd_created], 0
    mov byte [fd_lmore], 0
    mov cx, [fd_wstg]               ; STOR's stage, 32KB if claimed (77.50.3)
    call fd_setchunk                ; the cluster-rounded commit size, for THIS
                                    ; volume, now (SPEC.md 52.3)
    mov si, fd_r452
    jc .say
    call fd_keepname
    mov si, fd_r150
    call fd_reply
    mov byte [fd_xf], FX_STOR
    jmp fd_xstart               ; the clock (SPEC.md 77.23)
.say:
    jmp fd_reply
.out:
    ret

; -----------------------------------------------------------------------------
; fd_setchunk - the commit size for the volume we are standing on
; out: CF=1 = the stage cannot hold even one cluster
;
; **DERIVED PER TRANSFER AND NEVER BAKED IN.** A floppy's cluster is 512 and a
; hard-disk partition's is chosen from its capacity, up to 8KB (SPEC.md 52.3),
; and a CWD between two transfers can move between them - so a chunk sized
; once at startup is wrong on the second volume. OSAPI_FILE_DFREE answers
; SECTORS per cluster in BX and does NO disk I/O, which is why asking every
; time is free.
;
; It runs on the UI task's side of the fence by being called from a COMMAND
; handler - those run on the worker. So it does not call DFREE itself; the
; wake handler banks the answer in [fd_spc] whenever it does file work, and
; this rounds against that. [fd_spc] starts at 1 (a 512-byte cluster), which
; is every floppy and the safe assumption for a volume nothing has asked
; about yet: too SMALL a chunk is merely more commits, where too large a one
; is an append that FERR_NAMEs.
; -----------------------------------------------------------------------------
fd_setchunk:
    push ax
    push bx
    push dx
    mov al, [fd_spc]
    xor ah, ah
    or ax, ax
    jnz .n
    mov ax, 1
.n:
    mov bx, 512
    mul bx                          ; DX:AX = the cluster in bytes; a cluster
    or dx, dx                       ; over 64KB is not a thing this kernel
    jnz .no                         ; mounts (SPEC.md 18.7), so DX set is junk
    mov bx, ax
    or bx, bx
    jz .no
    mov ax, cx                      ; the STAGE's bytes, which differ by verb
    xor dx, dx
    div bx                          ; how many whole clusters fit the stage
    or ax, ax
    jz .no
    mul bx
    mov [fd_chunk], ax
    pop dx
    pop bx
    pop ax
    clc
    ret
.no:
    pop dx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; fd_socks - the DRIVER'S WHOLE SOCKET TABLE, into the log (SPEC.md 72.20)
;
; **NETV_STATUS ANSWERS ABOUT A HANDLE WE HOLD**, and the sockets that cause
; trouble are the ones nobody holds: a stranded child of a closed listener, a
; TIME-WAIT that has not let go, a data connection finishing a handshake with
; a client that left. Three separate bugs in this server (SPEC.md 77.25,
; 77.28, 72.4.2) were all "the table is full of things I cannot see from
; here", and every one of them was diagnosed by reasoning rather than by
; looking. This is the looking.
;
; One line per slot, and `rx` over two dumps is the question worth asking:
; a receive ring that stays full is a server that is not draining it, where
; one that stays empty is a peer that is not sending.
;
; UI-task context (a menu command), so the log is ours to write.
; -----------------------------------------------------------------------------
fd_socks:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es                          ; **OURS**: OSAPI_DRV_CALL is the X stub and
                                    ; puts our segment in ES for the driver to
                                    ; write through (SPEC.md 20.11)
    mov di, fd_skbuf
    mov cx, FD_SKBSZ
    mov bl, NETV_SKTAB
    call fd_net
    jnc .have
    mov si, fd_l_nosk               ; an older driver, or no card: say so
    call fd_log                     ; rather than printing an empty table
    jmp .out                        ; NEAR: the table below is past 128 bytes
.have:
    mov ax, cx
    mov cl, SKI_SZ                  ; records, not bytes - the driver decides
    xor dx, dx                      ; how many it gave us
    div cl                          ; AL = the count (AH = the remainder)
    mov [fd_skn], al
    or al, al
    jz .out
    mov si, fd_l_skhd
    call fd_log
    xor bx, bx                      ; BX = the record offset
    xor cl, cl                      ; CL = the slot number
.row:
    cld
    mov di, fd_skrow                ; NOT fd_outb2, which is the WORKER'S reply
    mov si, fd_l_sk                 ; buffer: this runs on the UI task, from a
                                    ; menu pick, at any moment - and a pick
                                    ; landing mid-PASV lettered over the 227
                                    ; the worker was composing (apps size
                                    ; pass 1 found it, pass 2 fixed it)
    call fd_dcat
    mov al, cl
    xor ah, ah
    call fd_dnum
    mov si, fd_l_sp
    call fd_dcat
    ; --- the TCP state BY NAME, because a number is not a diagnosis ---------
    mov al, [fd_skbuf+bx+SKI_TS]
    cmp al, FD_NTS
    jb .ts
    xor al, al                      ; a state this build has no name for reads
.ts:                                ; as 'closed' rather than walking off the
    xor ah, ah                      ; end of the table
    shl ax, 1
    xchg ax, bx                     ; BX = the table index, AX = the record's
    mov si, [fd_ts_tab+bx]
    xchg ax, bx                     ; ...and back
    call fd_dcat
    mov si, fd_sk_flds              ; the five WORD fields, label then value,
.fld:                               ; out of fd_sk_flds rather than five
    lodsw                           ; copies of the same four lines
    push si
    xchg ax, si
    call fd_dcat
    pop si
    lodsb                           ; AL = the field's offset in the record
    cbw
    push bx
    add bx, ax
    mov ax, [fd_skbuf+bx]
    pop bx
    call fd_dnum
    cmp si, fd_sk_flds + 5*3
    jb .fld
    ; --- THE FLAGS, AND NOT ON A CLOSED SLOT --------------------------------
    ; ORPH and ACPT are the stranded-socket tell, so a column of ' f0' would
    ; bury them - but a slot that is TS_CLOSED is FREE, and sk_alloc zeroes
    ; the record when it hands it out rather than when it takes it back. So a
    ; closed slot still carries the flags of whoever had it LAST, and printing
    ; those is a live-looking `f32` on a socket that is not there. That is the
    ; exact wrong diagnosis this whole verb exists to prevent (SPEC.md 72.20).
    cmp byte [fd_skbuf+bx+SKI_TS], TS_CLOSED
    je .noflg
    mov al, [fd_skbuf+bx+SKI_FL]
    or al, al
    jz .noflg
    push ax
    mov si, fd_l_skf
    call fd_dcat
    pop ax
    xor ah, ah
    call fd_dnum
.noflg:
    mov byte [di], 0
    mov si, fd_skrow
    call fd_log                     ; ...which keeps CX and never names BX, the
    add bx, SKI_SZ                  ; loop's two
    inc cl
    cmp cl, [fd_skn]
    jb .row
.out:
    jmp fd_x7

; -----------------------------------------------------------------------------
; fd_lsopts - drop leading `-x` option words from the LIST/NLST argument
;
; **EVERY WinSCP SESSION OPENED WITH A 550** (SPEC.md 77.46): it asks `LIST -a`
; first, this banked `-a` as a path, and the lookup failed. The client retries
; a bare LIST and nothing looks broken - the cost is a round trip and a whole
; DATA CONNECTION, set up and torn down for a refusal, on every connection.
; NET_SOCKS has no room to spare for that (SPEC.md 72.4.2).
;
; RFC 959 gives LIST no options and real servers hand the line to `ls`, so a
; leading flag is a flag. A name that begins with '-' was never reachable here
; regardless: an 8.3 name cannot start with one.
; -----------------------------------------------------------------------------
fd_lsopts:
    push ax
    push cx
    push si
    push di
    cld
.again:
    cmp byte [fd_arg], '-'
    jne .len
    mov si, fd_arg
.word:                              ; to the end of this option word...
    lodsb
    or al, al
    jz .empty
    cmp al, ' '
    jne .word
.sp:                                ; ...and past the spaces behind it
    cmp byte [si], ' '
    jne .shift
    inc si
    jmp short .sp
.shift:
    mov di, fd_arg                  ; what is left moves down to the front, so
    mov cx, FD_PATHMAX              ; everything downstream sees a plain path
.m:
    lodsb
    mov [di], al
    inc di
    or al, al
    jz .again                       ; `LIST -a -l` is two of them
    loop .m
    mov byte [fd_arg + FD_PATHMAX - 1], 0
    jmp short .again
.empty:
    mov byte [fd_arg], 0
.len:
    mov si, fd_arg                  ; the length is recomputed, never adjusted:
    xor cx, cx                      ; one place decides it and it cannot drift
.c:
    cmp byte [si], 0
    je .done
    inc si
    inc cx
    cmp cx, FD_PATHMAX
    jb .c
.done:
    mov [fd_arglen], cx
    pop di
    pop si
    pop cx
    pop ax
    ret

; --- fd_keepname - bank the argument as the transfer's name ------------------
; The command line buffer is reused by the next command, and a STOR runs for
; as long as the upload takes - so the name has to be copied out of it.
fd_keepname:
    push ax
    push cx
    push si
    push di
    mov si, fd_arg
    mov di, fd_xname
    mov cx, FD_PATHMAX
.c:
    lodsb
    mov [di], al
    inc di
    or al, al
    jz .out
    loop .c
    mov byte [fd_xname + FD_PATHMAX - 1], 0
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret

; --- the one-shot file commands: all of them are a request and a wait --------
; --- THE ONE-SHOT CHAIN: each loads its FR_* and falls into fd_one ----------
; **FD_SKIP2 IS `cmp ax, imm16`'s OPCODE AND NOTHING ELSE**: it takes the next
; handler's two-byte `mov al, imm8` as its operand, so a handler entered at
; the top runs its own load, then one harmless compare, then the next skip -
; and arrives at fd_one with ITS request in AL. Three bytes a handler where a
; `jmp short fd_one` made four. fd_one reads no flag, which is what makes a
; compare free to stand there.
FD_SKIP2    equ 0x3D
fd_c_cdup:
    mov word [fd_arg], '..'         ; CDUP is CWD .. and shares its walker, so
    mov byte [fd_arg+2], 0          ; the parent link is resolved in exactly
    mov byte [fd_arglen], 2         ; one place (SPEC.md 19.5's type-3 row)
fd_c_cwd:
    mov al, FR_CWD
    db FD_SKIP2
fd_c_dele:
    mov al, FR_DELE
    db FD_SKIP2
fd_c_mkd:
    mov al, FR_MKD
    db FD_SKIP2
fd_c_rnfr:
    mov al, FR_RNFR
    db FD_SKIP2
fd_c_rnto:
    mov al, FR_RNTO
    db FD_SKIP2
fd_c_size:
    mov al, FR_SIZE
    db FD_SKIP2
fd_c_pwd:
    mov al, FR_PWD
    db FD_SKIP2
fd_c_rmd:                           ; fd_c_rmd's own header says why AL = 0
    mov al, FR_RMD                  ; is the STRICT RMD
; --- fd_one - post a request whose whole answer is one reply -----------------
; ...unless the Read Only box is ticked and AL is one of the four requests
; that WRITE, which are refused here with a 550 rather than posted.
fd_one:
    cmp byte [fd_ro], 0
    je .go
    cmp al, FR_DELE
    je .no
    cmp al, FR_MKD
    je .no
    cmp al, FR_RMD
    je .no
    cmp al, FR_RNTO
    jne .go
.no:
    mov si, fd_r550w
    jmp fd_reply
.go:
    jmp fd_post

; =============================================================================
; THE UI TASK'S HALF - everything in this system that touches a disk
;
; OSAPI_WM_ONWAKE's handler: called SI = our window, on the UI task, billed to
; this instance, **WITHOUT THE GFX LOCK**. That last part is the whole reason
; the design works - it is the one callback allowed to call the file slots,
; and it must take the lock itself before it draws anything.
;
; It is a KICK and not a message: nothing is delivered with it, a stale one is
; possible, and one may arrive with nothing to do - so the first thing it does
; is look at [fd_req] and the commonest answer is "nothing".
; =============================================================================
fd_wake:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    FT_B FT_WAKE
%ifdef FTPDBG
    inc word [fd_nwake]             ; ...and HOW MANY, because the worker kicks
    jnz .wkc                        ; on every waiting pass and a total over an
    inc word [fd_nwake+2]           ; unknown count is not a cost
.wkc:
%endif
    cmp byte [fd_rowed], 0          ; the session reset, BEFORE the request -
    je .noroot                      ; a LIST posted in the same pass has to
    mov byte [fd_rowed], 0          ; find the root already stood in
    call fd_goroot
    call fd_pathroot
    mov byte [fd_cdepth], 0
    FT_B FT_DFREE                   ; ...and the cluster size ONCE for the
    call fd_dfree_bank              ; session, so a client that connects and
    FT_E FT_DFREE                   ; STORs with no command in between still
                                    ; has one (SPEC.md 77.40)
.noroot:
    mov al, [fd_req]
    cmp al, FR_NONE
    je .glass
    ; -----------------------------------------------------------------------
    ; **NOT WHILE A TRANSFER IS RUNNING** (SPEC.md 77.40). This banks one
    ; byte - sectors per cluster - and it was asked on EVERY request behind a
    ; comment reading "No disk I/O (the SDK says so), so this is free to ask
    ; on every request". The SDK does say that, and it is true, and it is not
    ; what the word free means here: dskw_dfree answers from the resident FAT
    ; snapshot without touching the disk, by COUNTING EVERY ENTRY IN IT. On
    ; the field's hard disk the instrument measured `dfree 7914` against a
    ; `wk` of 75 - about 105ms a call, and 44% of an eighteen-second upload.
    ;
    ; A volume cannot be swapped under a transfer that is already running, so
    ; its cluster size cannot change either: bank it at the session's root
    ; above and on any request that is NOT part of a transfer, and the hot
    ; path asks nothing.
    ; -----------------------------------------------------------------------
    cmp byte [fd_xf], FX_NONE
    jne .nodfree
    FT_B FT_DFREE
    call fd_dfree_bank              ; the volume's cluster size, banked for
    FT_E FT_DFREE                   ; fd_setchunk on the worker's side
.nodfree:
    mov al, [fd_req]                ; (AL = the request, as it always was on
    cmp al, FR_RMD                  ; the way into every handler)
    ja .clear
    mov bl, al                      ; ONE TABLE, indexed by FR_* (1..FR_RMD),
    xor bh, bh                      ; where a thirteen-arm compare chain and
    shl bx, 1                       ; thirteen call/jmp pairs were
    call [fd_rqtab - 2 + bx]

.clear:
    mov byte [fd_req], FR_NONE      ; **LAST, AND AFTER EVERY RESULT IS
                                    ; WRITTEN.** The worker is watching this
                                    ; byte and reads the stage the moment it
                                    ; goes to zero
.glass:
    cmp byte [fd_xf], FX_RETR       ; A RETR'S BAR (fd_do_rdchk) comes down
    jne .opend                      ; with its LAST READ, [fd_lmore] 0, rather
    cmp byte [fd_lmore], 0          ; than with the send behind it, which is
    jne .opkeep                     ; the worker's; and on any wake once the
.opend:                             ; worker has dropped the RETR (an abort, a
    xor cx, cx                      ; stall, the client gone). An end that is
    xor dx, dx                      ; not ours is refused, so there is no
    call OSAPI_FS_OP                ; flag (SPEC.md 12.8.10)
.opkeep:
    FT_B FT_GLASS                   ; **THE WHOLE OF IT**, gfx lock and unlock
    call fd_paint_now               ; included: FT_DRAW inside only ever timed
    FT_E FT_GLASS                   ; the drawing (SPEC.md 77.39)
.out:
    FT_E FT_WAKE
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- fd_rqtab - fd_wake's handlers, by FR_* (FR_LIST = 1 is the first word) --
fd_rqtab:
    dw fd_do_list, fd_do_rdchk, fd_do_read, fd_do_write, fd_do_write
    dw fd_do_dele, fd_do_mkd, fd_do_rnfr, fd_do_rnto, fd_do_cwd, fd_do_pwd
    dw fd_do_size, fd_do_rmd
%if FR_LIST != 1 || FR_WAPPEND != 5 || FR_RMD != 13
  %error "fd_rqtab's order is FR_*'s - renumber one and the table moves with it"
%endif

; --- fd_dfree_bank - the volume's cluster size, for fd_setchunk --------------
; No disk I/O (the SDK says so), so this is free to ask on every request.
fd_dfree_bank:
    push ax
    push bx
    push dx
    call OSAPI_FILE_DFREE           ; BX = SECTORS per cluster
    jc .out
    or bl, bl
    jz .out
    mov [fd_spc], bl
.out:
    pop dx
    pop bx
    pop ax
    ret

; =============================================================================
; PATHS
;
; **A NAME RESOLVES IN THE INSTANCE'S OWN DIRECTORY** (SPEC.md 19.2.1), so the
; FTP session's working directory IS this instance's - the kernel banks and
; restores it underneath every file cell, and no Disk window, driver or other
; application can move it. That is why there is no path state here beyond the
; string PWD prints.
;
; A path with a '/' in it is walked with OSAPI_FILE_GOTO_QM and walked back
; afterwards. It has to be GOTO and not GOTO_Q: the quiet twin deliberately
; does not move the app's own folder, so inst_vol_enter would stand us back in
; it before the very next file cell resolved anything.
; =============================================================================

; -----------------------------------------------------------------------------
; fd_split - SI = a path; leave the LEAF in fd_leaf and walk to its directory
; out: CF=1 = a component did not exist; [fd_banked] says whether to walk back
; -----------------------------------------------------------------------------
; --- fd_argsplit / fd_xfersplit - point fd_pathp at the argument (or at the
; transfer's banked name) and split it: fd_split's own entry, with the
; `call fd_argpath / mov si, [fd_pathp]` every caller carried folded in
fd_argsplit:
    mov si, fd_arg
    jmp short fd_psplit
fd_xfersplit:
    mov si, fd_xname
fd_psplit:
    mov [fd_pathp], si              ; ...and falls into fd_split, SI = the path
fd_split:
    push ax
    push bx
    push cx
    push dx
    push di
    mov byte [fd_banked], 0
    call fd_lastsep                 ; AX -> the last '/' , or 0
    or ax, ax
    jz .bare
    call fd_bank
    mov si, [fd_pathp]
    cmp byte [si], '/'
    jne .rel
    inc si
    push si
    call fd_goroot
    pop si
    jc .fail
.rel:
    ; walk every component up to (but not including) the leaf
.comp:
    mov di, fd_comp
    xor cx, cx
.cc:
    mov al, [si]
    or al, al
    jz .cdone
    cmp al, '/'
    je .cdone
    cmp cx, FD_NAMEMAX - 1
    jae .skip
    mov [di], al
    inc di
    inc cx
.skip:
    inc si
    jmp short .cc
.cdone:
    mov byte [di], 0
    cmp byte [si], '/'
    jne .leaf                       ; no separator left: this was the LEAF
    inc si
    jcxz .comp                      ; an empty component ('//') is nothing
    push si
    mov si, fd_comp
    call fd_enter
    pop si
    jc .fail
    jmp short .comp
.bare:
    cmp byte [fd_mlevel], 0         ; A BARE NAME AT THE MACHINE ROOT IS NOT A
    jne .fail                       ; FILE. There is no directory to resolve it
                                    ; in, and resolving it in whichever volume
                                    ; happened to be current last would serve a
                                    ; folder the client was never shown
.leaf:
    ; THE LEAF IS MANGLED OUT OF THE WHOLE PATH (SPEC.md 77.20), on both
    ; exits - the bare name too, or `STOR long name.mod` in the served root
    ; would still refuse. m83_mangle cuts at the last separator itself, so
    ; the leaf is never fd_comp's copy: that one stops at FD_NAMEMAX - 1, and
    ; `/pub/banana split.mod` reached the mangle as `banana split` - BANANA~1
    ; with no extension - while the bare name came out BANANA~1.MOD.
    mov si, [fd_pathp]
    mov di, fd_leaf
    call m83_mangle                 ; apps/os88m83.inc, Telnet's Zmodem too
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.fail:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; THE 8.3 MANGLE (SPEC.md 77.20) is apps/os88m83.inc's m83_mangle, the one
; Telnet's Zmodem receive runs too: `banana split.mod` becomes `BANANA~1.MOD`,
; a name that is already legal is left alone (which is what makes LIST ->
; RETR round-trip), and it is always `~1` (a counter resolved against the
; directory would land the same upload differently on two disks, and DELE
; could not compute the name it listed). The why is SPEC.md 77.20; the rule's
; reference is tools/os88bbs.py's mangle83 and tests/m83.py runs this code
; against it.

; --- fd_lastsep - AX = non-zero if the path at [fd_pathp] holds a '/' --------
fd_lastsep:
    push si
    mov si, [fd_pathp]
    xor ax, ax
.l:
    cmp byte [si], 0
    je .out
    cmp byte [si], '/'
    jne .n
    mov ax, si
.n:
    inc si
    jmp short .l
.out:
    pop si
    ret

; --- fd_copyz - SI -> DI, NUL included, at most FD_PATHMAX -------------------
fd_copyz:
    push ax
    push cx
    mov cx, FD_PATHMAX
.c:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    or al, al
    jz .out
    loop .c
    mov byte [di-1], 0
.out:
    pop cx
    pop ax
    ret

; --- fd_bank / fd_unbank - remember where we stand, and go back --------------
fd_bank:
    push ax
    push bx
    push dx
    call OSAPI_FILE_HERE            ; DX = the cluster, BL = the drive
    mov [fd_bclus], dx
    mov [fd_bdrv], bl
    mov al, [fd_mlevel]             ; ...AND WHETHER WE WERE ABOVE EVERY VOLUME
    mov [fd_bmlevel], al            ; at all, which no file cell can answer
    mov byte [fd_banked], 1
    pop dx
    pop bx
    pop ax
    ret

fd_unbank:
    push ax
    push bx
    push dx
    cmp byte [fd_banked], 0
    je .out
    mov byte [fd_banked], 0
    mov al, [fd_bmlevel]
    mov [fd_mlevel], al
    mov dx, [fd_bclus]
    mov bl, [fd_bdrv]
    call OSAPI_FILE_GOTO_QM
.out:
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_goroot - stand in the SESSION's root, which is not always the volume's
;
; Three things it can be, and the session never sees above it: the folder this
; instance was launched from (the default), the folder the Setup page names, or
; - in whole-machine mode - nothing at all, because the level above every
; volume is synthetic and there is no directory to stand in (SPEC.md 77.16).
; -----------------------------------------------------------------------------
fd_goroot:
    push ax
    push bx
    push dx
    cmp byte [fd_mach], 0
    je .real
    mov byte [fd_mlevel], 1         ; the machine level: no volume is current,
    pop dx                          ; and nothing is moved
    pop bx
    pop ax
    clc
    ret
.real:
    mov byte [fd_mlevel], 0
    mov dx, [fd_rclus]
    mov bl, [fd_rdrv]
    call OSAPI_FILE_GOTO_QM
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_root_resolve - the configured root into (fd_rdrv, fd_rclus). UI task.
;
; **A PATH AND NEVER A CLUSTER IN THE FILE.** A cluster is meaningless once the
; disk is swapped - Cyclone's own note (SPEC.md 19.9) - so FTPD.CFG carries the
; text and this walks it once, at Start, into the pair the session then uses.
;
; `X:/A/B` or `/A/B` or `A/B`; empty means where we are, which is where the app
; was launched (SPEC.md 19.2.1). It leaves the instance standing at the root it
; resolved, which is exactly where the first client should find itself.
; -----------------------------------------------------------------------------
fd_root_resolve:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    call OSAPI_FILE_HERE            ; BANKED, because .bad has to put us back
    mov [fd_rrclus], dx             ; EXACTLY here - falling back to the
    mov [fd_rrdrv], bl              ; volume's root instead would move the
                                    ; instance out of its launch folder, and
                                    ; the next resolve would then fall back to
                                    ; somewhere further away again
    cmp byte [fd_mach], 0
    jne .here                       ; whole machine: there is no root path
    mov byte [fd_mlevel], 0         ; **AND WE ARE NO LONGER ABOVE A VOLUME.**
                                    ; Everything below stands in a real one,
                                    ; and fd_enter routes a component to a
                                    ; DRIVE while this byte is set (SPEC.md
                                    ; 77.16.2) - so turning whole-machine mode
                                    ; off and setting a root in the same visit
                                    ; to the page left the walk asking for a
                                    ; volume called `DEEP` and refusing
    mov si, fd_roots
    cmp byte [si], 0
    je .here
    ; --- a leading drive letter? ---
    mov al, [si]
    cmp byte [si+1], ':'
    jne .nodrv
    call fd_upcase
    sub al, 'A'
    jb .bad
    cmp al, FD_VOLMAX
    jae .bad
    mov bl, al
    xor dx, dx                      ; that volume's ROOT
    call OSAPI_FILE_GOTO_QM
    jc .bad
    add si, 2
    jmp short .walk
.nodrv:
    call OSAPI_FILE_HERE            ; this volume, from its root
    xor dx, dx
    call OSAPI_FILE_GOTO_QM
    jc .bad
.walk:
    mov al, [si]
    call fd_issep                   ; **'/' OR '\' HERE, AND ONLY HERE.** This
    jc .comp                        ; is the one path in the system a PERSON
    inc si                          ; types at the machine, and the person is
.comp:                              ; looking at a DOS prompt: `A:\DOCS` is what
    cmp byte [si], 0                ; they will write. An FTP path stays '/'
    je .here                        ; alone - that is the protocol's, not ours
    mov di, fd_comp
    xor cx, cx
.cc:
    mov al, [si]
    or al, al
    jz .cdone
    call fd_issep
    jnc .cdone
    cmp cx, FD_NAMEMAX - 1
    jae .skip
    mov [di], al
    inc di
    inc cx
.skip:
    inc si
    jmp short .cc
.cdone:
    mov byte [di], 0
    jcxz .walk
    push si
    mov si, fd_comp
    call fd_enter
    pop si
    jc .bad
    jmp short .walk
.here:
    call OSAPI_FILE_HERE            ; wherever we now stand IS the root
    mov [fd_rclus], dx
    mov [fd_rdrv], bl
    mov byte [fd_mlevel], 0
    cmp byte [fd_mach], 0
    je .out
    mov byte [fd_mlevel], 1
.out:
    clc
    jmp fd_x7
.bad:
    ; **A ROOT THAT WILL NOT RESOLVE IS A REFUSAL, and this used to fall back**
    ; - to the folder the app was launched from, silently. That is the worst
    ; available outcome and the field reported it in one sentence: a typed
    ; `A:\` served `B:\APPS`, and nothing on screen said the setting had not
    ; taken. A server that will not start says exactly what is wrong; a server
    ; quietly handing out a DIFFERENT directory is one the user cannot even
    ; tell has gone wrong (SPEC.md 77.16.1).
    mov dx, [fd_rrclus]             ; ...and we go back where we started, so a
    mov bl, [fd_rrdrv]              ; refused Start leaves the instance exactly
    call OSAPI_FILE_GOTO_QM            ; where it was - in a real volume, which is
    mov byte [fd_mlevel], 0         ; what that byte has to agree with
    stc
    jmp fd_x7

; --- fd_issep - AL. CF=0 = it is a path separator ---------------------------
fd_issep:
    cmp al, '/'
    je .yes
    cmp al, '\'
    je .yes
    stc
    ret
.yes:
    clc
    ret

; --- fd_upcase - AL ---------------------------------------------------------
fd_upcase:
    cmp al, 'a'
    jb .out
    cmp al, 'z'
    ja .out
    sub al, 32
.out:
    ret

; -----------------------------------------------------------------------------
; fd_enter - SI = one component; step into it. out CF=1 = there is no such folder
;
; A folder's first cluster comes out of OSAPI_FILE_FIND's +16, which is what
; OSAPI_FILE_GOTO_QM takes.
;
; **'..' NEVER ARRIVES HERE, AND THIS COMMENT USED TO SAY IT DID.** It claimed
; the up-entry was a real row (type OSAPI_FT_UP) that the walk found like any
; other, so stepping up needed no special case. It is not and it does not:
; dsk_find_x drops every on-disk dot link outright (`cmp al, '.' / je .skip`),
; and the synthesized type-3 parent row belongs to disk_mount's LISTING (SPEC.md
; 19.5), which is a different thing a package cannot reach. FD_CDMAX's comment
; at the top of this file has said so correctly all along, and fd_walk handles
; '..' BEFORE it ever reaches here (see its `cmp ax, '..'`), which is why the
; wrong comment never became a wrong program.
;
; The OSAPI_FT_UP compare below is therefore defensive and unreachable. It is
; left in place because it costs four bytes and is right if the fence ever
; moves; what was costing was the sentence above it, which sent a reader
; looking for an up-row that the kernel does not hand out.
; -----------------------------------------------------------------------------
fd_enter:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    cmp byte [fd_mlevel], 0         ; **ONE CHOKE POINT FOR THE MACHINE ROOT.**
    jne .vol                        ; Above every volume a component names a
                                    ; DRIVE, and putting that here rather than
                                    ; at each caller is what makes an absolute
                                    ; `/A/DOCS/X.TXT` work for RETR, STOR,
                                    ; DELE, SIZE and the rest with no line of
                                    ; code in any of them (SPEC.md 77.16.2)
    call fd_find                    ; CF=0 and fd_fbuf filled
    jc .no
    mov ax, [fd_fbuf+14]
    cmp ax, OSAPI_FT_DIR
    je .go
    cmp ax, OSAPI_FT_UP
    jne .no
.go:
    call OSAPI_FILE_HERE            ; BL = the drive it answers with...
    mov dx, [fd_fbuf+16]            ; ...and the folder's own first cluster
    call OSAPI_FILE_GOTO_QM
    jc .no
.done:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.vol:
    call fd_volgo                   ; it moves the DIRECTORY and nothing else;
    jc .no                          ; the session's own bookkeeping is
    mov byte [fd_mlevel], 0         ; fd_entervol's, because fd_split descends
    jmp short .done                 ; temporarily and must not move it
.no:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; fd_find - SI = a name; walk the directory for it. out CF=0 and fd_fbuf filled
;
; BY ORDINAL, because OSAPI_FILE_FIND keeps no cursor in the kernel: the loop
; it exists for is find -> read -> write -> find, and every middle step walks
; directories itself, so a shared cursor would be destroyed by the very work
; it was feeding.
;
; **THE _RAW CELL** (SPEC.md 20.14.3, 77.48): a compressed file has two sizes
; and this server is a COPIER - RETR delivers what OSAPI_FILE_READ_AT hands
; over, which is the packed bytes - so the number that describes a file here is
; what it OCCUPIES. The plain cell answers what it expands to, and SIZE was
; announcing that while RETR sent the other one.
; -----------------------------------------------------------------------------
fd_find:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    xor cx, cx
.l:
    mov di, fd_fbuf
    mov al, 1                       ; by TOKEN (SPEC.md 19.7.1.1), the raw
    call OSAPI_FILE_FIND_SEQ        ; the size RETR will deliver (SPEC.md 77.48)
    jc .no                          ; FERR_NOENT: the end of the directory
    push cx
    push si
    mov di, fd_fbuf
    call fd_ieq
    pop si
    pop cx
    jnc .yes
    jmp short .l
.yes:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    clc
    ret
.no:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    stc
    ret

; --- fd_ieq - SI vs DI, case-insensitive, NUL-terminated. CF=0 = equal -------
; CASE-INSENSITIVE because a FAT name is upper case and an FTP client sends
; whatever the user typed. A case-sensitive compare here means `get readme.txt`
; failing on a disk that plainly has README.TXT on it.
fd_ieq:
    push ax
    push bx
    push si
    push di
.l:
    mov al, [si]
    mov bl, [di]
    cmp al, 'a'
    jb .u1
    cmp al, 'z'
    ja .u1
    sub al, 32
.u1:
    cmp bl, 'a'
    jb .u2
    cmp bl, 'z'
    ja .u2
    sub bl, 32
.u2:
    cmp al, bl
    jne .no
    or al, al
    jz .yes
    inc si
    inc di
    jmp short .l
.yes:
    pop di
    pop si
    pop bx
    pop ax
    clc
    ret
.no:
    pop di
    pop si
    pop bx
    pop ax
    stc
    ret

; =============================================================================
; THE FILE OPERATIONS THEMSELVES - UI task, and nowhere else
; =============================================================================

; --- fd_argpath - point fd_pathp at the right string for this request --------
; A transfer's name was banked at STOR/RETR time (fd_keepname) because the
; command buffer is reused by the next command while the upload runs; a
; one-shot's is still sitting in fd_arg.
fd_argpath:
    mov word [fd_pathp], fd_arg
    ret
fd_xferpath:
    mov word [fd_pathp], fd_xname
    ret

; -----------------------------------------------------------------------------
; fd_do_list - fill the stage with as many listing rows as fit
;
; RESUMABLE: [fd_lord] is the next ordinal to ask for, so a directory bigger
; than the stage is several passes and the worker sends each one before asking
; for the next. That is the same stage-and-commit loop a file transfer is.
; -----------------------------------------------------------------------------
fd_do_list:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov byte [fd_lmore], 0
    cmp byte [fd_lsdir], 0          ; an ARGUMENT names the directory to list:
    je .here                        ; walk to it now, THIS pass - the session
    call fd_xfersplit               ; stands wherever the last command left it,
                                    ; and the walk banks/unbanks around every
                                    ; stage exactly as fd_do_read's does
    jc .nodir
.here:
    cmp byte [fd_mlevel], 0         ; **THE MACHINE ROOT IS ANSWERED FIRST AND
    je .dir                         ; IS NOT A DIRECTORY AT ALL** - os88net's
    call fd_list_vols               ; srv_list makes the same move for the same
    jmp .out                        ; reason: the walk below has nothing to
.dir:                               ; walk at this level (SPEC.md 77.16)
    mov di, fd_stage                ; DI is an ABSOLUTE offset in our segment
    add di, [fd_sfill]              ; and fd_sfill is relative to fd_stage
    mov cx, [fd_lord]
.l:
    push cx
    push di
    mov di, fd_fbuf
    mov al, 1                       ; by TOKEN (SPEC.md 19.7.1.1), the raw
    call OSAPI_FILE_FIND_SEQ        ; CX = the token in, the NEXT one out -
                                    ; and the size a LIST row prints is what
                                    ; the file occupies, which is what RETR
                                    ; will send (SPEC.md 77.48)
    pop di
    jc .end
    mov [fd_lord], cx
    pop cx
    ; will the row fit? A row is at most FD_ROWMAX bytes.
    mov ax, fd_stage + FD_STGSZ - FD_ROWMAX
    cmp di, ax
    jae .more
    call fd_list_row                ; appends at ES:DI
    mov cx, [fd_lord]
    jmp short .l
.end:
    pop cx                          ; the ordinal that ran off the end
    sub di, fd_stage
    mov [fd_sfill], di
    jmp short .out
.more:
    mov [fd_lord], cx               ; resume AT this entry: CX is still its
                                    ; OWN ordinal (the pop above), and the
                                    ; NEXT one was already committed before
                                    ; the fit test - so the row that did not
                                    ; fit was skipped on resume, one file
                                    ; lost per stage boundary, invisibly
    mov byte [fd_lmore], 1          ; the stage is full and the walk is not
    sub di, fd_stage                ; done: the worker will ask again
    mov [fd_sfill], di
    jmp short .out
.nodir:
    mov byte [fd_lfail], 1          ; **AN EMPTY LISTING THAT ENDS IN 550**
                                    ; (SPEC.md 77.25.1). The 150 is out, and
                                    ; this used to abort the data connection
                                    ; WITH the refusal - but this runs on the
                                    ; UI task, and the worker ACCEPTS a PASV
                                    ; connection only when it first sends
                                    ; (fd_data_ready), so there was no data
                                    ; socket yet: the abort took the LISTENER,
                                    ; and the client's connection - made
                                    ; before it sent LIST - was left open
                                    ; with nothing on it. The client read it
                                    ; for ever and never saw the 550. Now the
                                    ; stage is simply empty: the worker
                                    ; accepts, sends nothing, CLOSES (the
                                    ; client's end-of-file) and fd_xdone
                                    ; answers 550 where it would say 226
.out:
    call fd_unbank                  ; every path: a no-op unless fd_split
    jmp fd_x7                       ; moved us this pass

; -----------------------------------------------------------------------------
; fd_list_vols - the whole-machine root: one folder row per mounted volume
;
; Named for the DRIVE LETTER os8088 shows (SPEC.md 26.4) - `A`, `B`, `C` - so
; the name a client sees is the name on the desktop. OSAPI_VOL_KIND is the
; enumerator: it answers CF=1 for a volume index that is not mounted, and it is
; the only thing a package can ask about a volume without USING it.
;
; It fits the stage in one pass by construction - six volumes at ~60 bytes a
; row against 8KB - so unlike the directory walk it is never resumable.
; -----------------------------------------------------------------------------
fd_list_vols:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov di, fd_stage
    xor bx, bx                      ; the volume index
.v:
    mov al, bl
    call OSAPI_VOL_KIND
    jc .next                        ; not mounted
    cmp byte [fd_lstyle], 0
    jne .short
    mov si, fd_ls_dir
    call fd_dcat
    mov si, fd_ls_zero
    call fd_dcat
.short:
    mov al, bl
    add al, 'A'
    mov [di], al
    inc di
    mov byte [di], 13
    inc di
    mov byte [di], 10
    inc di
.next:
    inc bx
    cmp bx, FD_VOLMAX
    jb .v
    sub di, fd_stage
    mov [fd_sfill], di
    mov word [fd_sout], 0
    mov byte [fd_lmore], 0
    jmp fd_x6

; -----------------------------------------------------------------------------
; fd_list_row - one listing line from fd_fbuf, appended at ES:DI
;
; **UNIX `ls -l` SHAPE, AND fd_c_syst SAYS WHY**: it is the format every FTP
; client can parse, and the SYST reply that names it is a statement about this
; row and not a claim about the machine.
;
; The date is FIXED. OSAPI_FILE_FIND's record carries a name, an attribute, a
; type, a first cluster and a size - and no timestamp - so inventing one from
; the clock would be a lie about the FILE rather than about the format. Every
; client shows the same date for everything, which is honest and which no
; client depends on.
; -----------------------------------------------------------------------------
fd_list_row:
    push ax
    push bx
    push cx
    push dx
    push si
    cmp byte [fd_lstyle], 0
    jne .short
    mov ax, [fd_fbuf+14]
    cmp ax, OSAPI_FT_DIR
    je .dir
    cmp ax, OSAPI_FT_UP
    je .dir
    mov si, fd_ls_file
    jmp short .pfx
.dir:
    mov si, fd_ls_dir
.pfx:
    call fd_dcat
    ; the size, right-aligned in a field of 10
    mov ax, [fd_fbuf+18]
    mov dx, [fd_fbuf+20]
    call fd_ewidth32                ; CX = how many digits it will take
    mov ax, 10
    sub ax, cx
    jbe .num
    mov cx, ax
.sp:
    mov byte [di], ' '
    inc di
    loop .sp
.num:
    mov ax, [fd_fbuf+18]
    mov dx, [fd_fbuf+20]
    call fd_dnum32
    mov si, fd_ls_date
    call fd_dcat
.short:
    mov si, fd_fbuf                 ; the display name, NUL-terminated 8.3
    call fd_dcat
    mov byte [di], 13
    inc di
    mov byte [di], 10
    inc di
    jmp fd_x5

; --- fd_ewidth32 - how many decimal digits DX:AX takes. out CX --------------
; So the size column can be right-aligned, which is what an `ls -l` parser
; expects and what makes the listing readable in the client's own window.
fd_ewidth32:
    push ax
    push bx
    push dx
    push si
    xor cx, cx
    mov bx, 10
.d:
    inc cx
    push ax
    mov ax, dx
    xor dx, dx
    div bx                          ; AX = the high quotient, DX = its remainder
    mov si, ax
    pop ax
    div bx                          ; ...which is the low half's high word
    mov dx, si                      ; DX:AX = the quotient
    mov si, dx
    or  si, ax
    jnz .d
    pop si
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_do_rdchk - does the file exist, and how big is it?
;
; **THE CHECK IS SEPARATE FROM THE FIRST READ ON PURPOSE.** A 150 is a promise
; that bytes are coming, and some clients open their end of the data
; connection the moment they see one - so a 150 followed by a 550 leaves them
; waiting on a connection that will never carry anything. This answers 550
; before any 150 is sent.
; -----------------------------------------------------------------------------
; **A REQUEST HANDLER KEEPS NO REGISTER** (apps size pass 2): every fd_do_*
; is reached from fd_wake's `call [fd_rqtab - 2 + bx]` alone, and fd_wake
; pushed all seven before the dispatch and pops them after - fd_do_rnto was
; already spending AX, BX and CX on that contract. The cold ones lean on it;
; fd_do_read, _write and _list run once a STAGE and keep their own frames.
fd_do_rdchk:
    call fd_xfersplit
    jc .no
    mov si, fd_leaf
    call fd_find
    jc .no
    mov ax, [fd_fbuf+14]
    cmp ax, OSAPI_FT_DIR            ; a directory is not a file to RETR, and
    jae .no                         ; 'type < OSAPI_FT_DIR' is the SDK's own
                                    ; way of asking (type 1 is a PACKAGE, not
                                    ; "a file")
    call fd_unbank
    mov cx, [fd_wstg]               ; RETR reads into STOR's stage, 32KB if
    call fd_setchunk                ; claimed (SPEC.md 77.51)
    mov si, fd_r452
    jc .fail                        ; (the unbank again is a no-op: it is
                                    ; spent once [fd_banked] is clear)
    mov si, fd_r150
    call fd_reply
    mov byte [fd_xf], FX_RETR
    call fd_xstart              ; the clock (SPEC.md 77.23)
    mov byte [fd_lmore], 1          ; ...so the worker's first act is FR_READ
    mov cx, [fd_fbuf+18]            ; ONE BAR FOR THE FILE'S READS (SPEC.md
    mov dx, [fd_fbuf+20]            ; 12.8.10): a chunk a wake, so the widget
    call OSAPI_FS_OP                ; blinked per chunk. The size FIND gave is
    ret                             ; exact; fd_wake's .glass ends it. A STOR
                                    ; has none: no ALLO is parsed, so nothing
                                    ; knows its size before its last byte
.no:
    mov si, fd_r550
.fail:
    call fd_unbank
    jmp fd_xfail

; -----------------------------------------------------------------------------
; fd_do_read - one chunk of the file at [fd_foff] into the stage
;
; OSAPI_FILE_READ_SEQ through os88_rseq (SPEC.md 18.4.8.1): the offset is
; still the whole argument and the name still goes in on every call, which is
; what this loop needs, because between two of these the worker has been out
; on the wire and anything at all may have walked a directory (SPEC.md 18.4.4)
; - the cursor is only a cache of the walk, and a mount or a write in between
; makes the kernel re-seed it from the name. What it buys is the walk: READ_AT
; re-walked the chain from the front on every chunk, so a RETR's CPU grew
; with the square of the file.
;
; **THE OFFSET AND THE CAPACITY MUST BOTH BE CLUSTER MULTIPLES** or the slot
; answers FERR_NAME and reads nothing. fd_chunk is rounded for this volume and
; [fd_foff] only ever advances by it, so both hold by construction.
; -----------------------------------------------------------------------------
fd_do_read:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    FT_B FT_DISK                    ; **THE WHOLE BODY** (SPEC.md 77.37): the
                                    ; bracket used to sit on the file call
                                    ; alone, and the STANDING either side of it
                                    ; - fd_split's goroot, fd_unbank's move
                                    ; back - cost more than the call did and
                                    ; was invisible
    call fd_xfersplit
    jc .no
    xor ax, ax
    call fd_stgpin                  ; pinned for the read (fd_reloc's header)
    mov si, fd_leaf
    call fd_commp                   ; ES:BX - STOR's 32KB stage when there is
    mov bx, ax                      ; one, else fd_stage (SPEC.md 77.51); a
    mov es, dx                      ; file slot is an N stub that keeps ES
    mov cx, [fd_chunk]
    mov ax, [fd_foff]
    mov dx, [fd_foff+2]
    mov di, fd_rcur                 ; one FAT link a chunk rather than a walk
    call os88_rseq                  ; from the front (SPEC.md 18.4.8.1): out
                                    ; DX:AX = bytes delivered, 0 = the end
    jc .no
    mov [fd_sfill], ax
    mov word [fd_sout], 0
    or ax, ax
    jnz .some
    or dx, dx
    jz .done                        ; 0 delivered IS the end of the file, which
                                    ; is how this loop terminates
.some:
    add [fd_foff], ax
    adc word [fd_foff+2], 0
    mov byte [fd_lmore], 1
    cmp ax, [fd_chunk]
    je .fin                         ; a FULL chunk, so there may be more
    mov byte [fd_lmore], 0          ; a short one is the last
.fin:
    call fd_unbank
    jmp short .out
.done:
    mov byte [fd_lmore], 0
    mov word [fd_sfill], 0
    call fd_unbank
    jmp short .out
.no:
    call fd_unbank
    mov si, fd_r551
    call fd_xfail
.out:
    mov ax, fd_reloc
    call fd_stgpin                  ; free to move again
    FT_E FT_DISK
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_do_write - commit the stage: create the file, or append to it
;
; **EVERY COMMIT BUT THE LAST IS A WHOLE NUMBER OF CLUSTERS** - the shared
; precondition of OSAPI_FILE_WRITE-then-APPEND, and the reason fd_recv_stage
; buffers to [fd_chunk] instead of writing whatever a recv happened to bring.
; The last one is whatever is left, which is the one size the rule exempts.
; -----------------------------------------------------------------------------
fd_do_write:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    FT_B FT_DISK                    ; the whole body, for fd_do_read's reason
%ifdef FTPDBG
    FT_B FT_CMAX                    ; ...and this commit alone (SPEC.md 77.50)
%endif
    call fd_xfersplit
    jc .nopath                      ; NOT .no: AX here is fd_wake's dispatch
                                    ; value (FR_WCREATE/FR_WAPPEND), and fed
                                    ; to fd_ferr_sel it matched no FERR_* and
                                    ; answered '552 disk full or protected'
                                    ; for a directory that does not exist -
                                    ; 77.20's misleading-cause class exactly
    xor ax, ax
    call fd_stgpin                  ; pinned for the write (fd_reloc's header)
    call fd_commp                   ; the stage the worker HANDED US, far: not
    mov bx, ax                      ; the one it is filling now, and possibly
    mov es, dx                      ; not in our segment at all. The file API
                                    ; takes ES:BX as given - OSAPI_NSTUB hands
                                    ; it straight through - so this needs no
                                    ; special cell, only the right ES
    mov cx, [fd_scnt]               ; ...and its own count (SPEC.md 77.41)
    mov si, fd_leaf
    cmp byte [fd_created], 0
    jne .append
    xor dx, dx
    call OSAPI_FILE_WRITE           ; creates or REPLACES, which is what STOR
    jc .no                          ; means
    mov byte [fd_created], 1
    mov word [fd_wtok], 0           ; a NEW file: no older token may be hot
    mov byte [fd_ckn], 0
    jmp short .last                 ; the whole file, if it was one chunk
.append:
    jcxz .last                      ; an empty tail needs no append at all -
                                    ; and APPEND's own contract wants CX >= 1
    cmp byte [fd_noseq], 0          ; A STREAMING APPEND (SPEC.md 77.49): the
    jne .app                        ; kernel keeps the file's entry and last
    mov di, [fd_wtok]               ; cluster under this token, so a chunk is
    mov al, FD_WSEQF                ; no lookup and no walk of the chain from
    call OSAPI_FILE_WRITE_SEQ       ; its front - which made a long STOR
    mov [fd_wtok], di               ; QUADRATIC. HELD AND KEPT (SPEC.md
    jnc .held                       ; 77.50): the FAT and the entry are not
                                    ; written per chunk at all
    cmp ax, FERR_NAME               ; kern_small's cell answers this - and so
    jne .no                         ; does APPEND, for the arguments it would
    mov byte [fd_noseq], 1          ; refuse, so falling back to it is exact
.app:
    mov dx, -1                      ; at the file's END (SPEC.md 18.4.7.3)
    call OSAPI_FILE_WRITE_AT
    jc .no
    jmp short .ok
.held:
%if FD_WSEQF
    inc byte [fd_ckn]               ; ...BUT EVERY [fd_ckpn] CHUNKS, A
    mov al, [fd_ckn]                ; CHECKPOINT: the stream so far committed
    cmp al, [fd_ckpn]
    jb .last                        ; and the token still hot, so what a crash
    mov al, FD_WSEQF | WSEQF_CKPT   ; can lose is bounded by FD_CKPT and not
    jmp short .seal                 ; by the file
%endif
.last:
%if FD_WSEQF
    cmp byte [fd_lmore], 2          ; the LAST commit closes the stream, so
    jne .ok                         ; the 226 goes out with the file whole on
    cmp byte [fd_noseq], 0          ; the disk
    jne .ok
    xor al, al
.seal:
    mov byte [fd_ckn], 0
    xor cx, cx                      ; CX = 0: a close, or with WSEQF_CKPT a
    mov di, [fd_wtok]               ; checkpoint
    call OSAPI_FILE_WRITE_SEQ
    mov [fd_wtok], di
    jnc .sealed
    cmp ax, FERR_NAME               ; a kernel with no WRITE_SEQ has nothing
    jne .no                         ; held to close - a one-chunk file never
    mov byte [fd_noseq], 1          ; asked it before
    jmp short .ok
.sealed:
%ifdef FTPDBG
    inc word [fd_nck]
%endif
%endif
.ok:
    call fd_unbank
    mov word [fd_scnt], 0           ; **NOT fd_sfill** - the worker owns that
    mov word [fd_sout], 0           ; one and may have put bytes in it while
                                    ; this was writing (SPEC.md 77.41)
    cmp byte [fd_lmore], 2          ; fd_recv_stage marks the final commit, so
    jne .out                        ; the transfer ends here rather than after
    mov byte [fd_lmore], 0          ; one more empty round trip
%ifdef FTPDBG
    call fd_cmax_end                ; ...and THIS commit is in the split it
%endif                              ; prints: fd_xdone letters it, so both
    FT_E FT_DISK                    ; brackets close first (SPEC.md 77.50.1)
    call fd_xdone
    jmp short .pops
.nopath:
    call fd_unbank
    mov si, fd_r550                 ; a static 'No such file or directory'
    call fd_xfail
    jmp short .out
.no:
    call fd_unbank                  ; THE FERR, and fd_unbank must not eat it -
    call fd_ferr_sel
    call fd_xfail
                                    ; it is the whole difference between "your
                                    ; name is wrong" and "my disk is full"
.out:
%ifdef FTPDBG
    call fd_cmax_end
%endif
    FT_E FT_DISK
.pops:
    mov ax, fd_reloc
    call fd_stgpin                  ; free to move again (a no-op re-declare
    pop es                          ; on .nopath, which never pinned it)
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

%ifdef FTPDBG
; --- fd_cmax_end - one commit is over: count it, and keep the LONGEST --------
; A seek-bound disk shows in the worst commit and not in the total (SPEC.md
; 77.50): `disk` over `cm` is the mean, and this is the tail
fd_cmax_end:
    push ax
    push dx
    call pit_now
    sub ax, [fd_t0s+FT_CMAX*4]
    sbb dx, [fd_t0s+FT_CMAX*4+2]
    cmp dx, [fd_tms+FT_CMAX*4+2]
    jb .n
    ja .s
    cmp ax, [fd_tms+FT_CMAX*4]
    jbe .n
.s:
    mov [fd_tms+FT_CMAX*4], ax
    mov [fd_tms+FT_CMAX*4+2], dx
.n:
    inc word [fd_ncmt]
    pop dx
    pop ax
    ret
%endif

; --- the one-shots -----------------------------------------------------------
fd_do_dele:
    call fd_argsplit
    jc fd_do_no
    mov si, fd_leaf
    call OSAPI_FILE_DELETE
    jc fd_do_ferr
    jmp short fd_do_250

; -----------------------------------------------------------------------------
; fd_do_rmd - remove an EMPTY folder (SPEC.md 18.90.2)
;
; **A NON-EMPTY FOLDER ANSWERS FERR_PROT**, from dskw_isempty, and it is worth
; its own reply because it is the one failure the user can act on. That code
; also covers a read-only, hidden or system entry - but a package cannot SEE a
; hidden or system one at all (SPEC.md 19.6.1 fences the walk), so the cause a
; client can actually reach here is a folder with something in it.
; -----------------------------------------------------------------------------
fd_do_rmd:
    call fd_argsplit
    jc fd_do_no                     ; fd_split's own failure: AX is not a FERR
    mov si, fd_leaf
    xor al, al                      ; STRICT - see fd_c_rmd
    call OSAPI_FILE_RMDIR
    jnc fd_do_250
    cmp ax, FERR_PROT
    jne fd_do_ferr                  ; everything else - FERR_WPROT, FERR_IO -
                                    ; the kernel named, and "no such directory"
                                    ; named none of them
    mov si, fd_r550n
    jmp fd_unbreply

fd_do_mkd:
    call fd_argsplit
    jc fd_do_no
    mov si, fd_leaf
    call OSAPI_FILE_MKDIR
    jc fd_do_ferr                   ; MKD fails for the SAME two reasons STOR
                                    ; does - a name 8.3 cannot hold, or a full
                                    ; volume - and said "no such directory" to
                                    ; both, which is true of neither
    call fd_unbank
    ; **257 CARRIES THE NAME, QUOTED**, which is PWD's format and not a
    ; decoration: RFC 959 gives MKD the same reply type, and a client parses
    ; the quoted path back out of it. ftplib's parse257 answers an empty
    ; string rather than raising when it is missing, so the omission is
    ; TOLERATED by the one client that would have caught it - which is exactly
    ; the kind of thing that ships.
    mov di, fd_outb2
    mov si, fd_r257
    call fd_dcat
    mov si, fd_leaf
    call fd_dcat
    mov si, fd_r257c
    call fd_dcat
    jmp fd_say2

; --- the one-shots' three tails ------------------------------------------------
; DELE, RMD, MKD and RNTO reach these by a conditional jump rather than each
; carrying its own copy - which is why they sit HERE, between the four, where
; every one of those jumps is short.
fd_do_250:
    mov si, fd_r250
    jmp fd_unbreply
fd_do_ferr:
    jmp fd_unbferr                  ; THE KERNEL SAID WHICH IT WAS - a
                                    ; write-protected disk answered "no such
                                    ; file" to DELE, which is not even close
fd_do_no:
    jmp fd_unb550                   ; fd_split's own failure: AX is not a FERR

; --- RNFR / RNTO -------------------------------------------------------------
; **BOTH NAMES MUST LAND IN ONE DIRECTORY**, because OSAPI_FILE_RENAME takes
; two leaf names and renames within the current one. So RNFR banks the leaf
; and RNTO does the whole job: checking a source at RNFR time and then walking
; somewhere else at RNTO time would rename a file that was never looked at.
fd_do_rnfr:
    call fd_argsplit
    jc .no
    mov si, fd_leaf
    call fd_find
    jc .no
    call fd_unbank
    mov si, fd_arg
    mov di, fd_rnfrom
    call fd_copyz
    mov byte [fd_havern], 1
    mov si, fd_r350
    jmp fd_reply
.no:
    mov byte [fd_havern], 0
    jmp fd_unb550                   ; = unbank, then 550

fd_do_rnto:
    mov si, fd_r503
    cmp byte [fd_havern], 0
    jne .have
    jmp fd_reply                    ; RNTO with no RNFR before it
.have:
    mov byte [fd_havern], 0
    call fd_argpath
    ; **THE SOURCE MUST LIVE IN THE DESTINATION'S DIRECTORY** (SPEC.md 77.6):
    ; the rename below resolves the source's LEAF in the directory the
    ; destination's split stands in, so `RNFR /A/X` + `RNTO /B/Y` renamed
    ; B's X - a file RNFR never looked at - and answered 250. The test is
    ; the two arguments' directory SPELLINGS, byte for byte, and it fails
    ; CLOSED: a mismatch is a clean 550, never the wrong file.
    call fd_lastsep                 ; AX -> the RNTO argument's last '/'
    mov di, ax
    push word [fd_pathp]
    mov word [fd_pathp], fd_rnfrom
    call fd_lastsep                 ; ...and the banked RNFR's
    pop word [fd_pathp]
    mov cx, di
    or di, di
    jz .dd0
    sub cx, [fd_pathp]              ; CX = the destination's dir length
.dd0:
    mov bx, ax
    or ax, ax
    jz .ds0
    sub bx, fd_rnfrom               ; BX = the source's
.ds0:
    cmp cx, bx
    jne fd_do_no
    jcxz .samedir                   ; both bare names: the CWD, the usual case
    mov si, fd_rnfrom
    mov di, [fd_pathp]
.dcmp:
    mov al, [si]
    cmp al, [di]
    jne .no
    inc si
    inc di
    loop .dcmp
.samedir:
    mov si, [fd_pathp]
    call fd_split                   ; the DESTINATION decides the directory
    jc .no                          ; ...fd_split, or the two names
                                    ; disagreeing about their directory above:
                                    ; AX is not a FERR either way
    mov si, fd_leaf
    mov di, fd_rnto_l
    call fd_copyz
    mov word [fd_pathp], fd_rnfrom
    mov si, fd_rnfrom
    mov di, fd_leaf
    call m83_mangle                 ; ...and the source contributes its leaf,
                                    ; through 77.20's mapping, the same one
                                    ; RNFR's find answered 350 for - a long
                                    ; source name otherwise failed here after
                                    ; succeeding there
    mov si, fd_leaf
    mov di, fd_rnto_l
    call OSAPI_FILE_RENAME
    jc .ferr
    jmp fd_do_250
.no:
    jmp fd_do_no
.ferr:
    jmp fd_unbferr                  ; FERR_EXIST is the one a client MEETS
                                    ; here, and "no such file" is its exact
                                    ; inversion - the name is taken, not absent

; --- CWD ---------------------------------------------------------------------
; The path string PWD prints is maintained HERE, beside the navigation that
; changes it, rather than being derived: the kernel can say which CLUSTER we
; are standing in but there is no slot that answers "what is the path to it",
; and walking back up to build one would be a mount per component.
fd_do_cwd:
    mov si, fd_arg
    cmp byte [si], 0
    jne .go
.bad0:
    jmp .bad                        ; ...and the root walk's failure below,
.go:                                ; which a short jump to .bad cannot reach
    call fd_pbank                   ; **A FAILED WALK IS UNDONE.** A multi-
                                    ; component CWD that dies on its third
                                    ; component has already moved twice, and
                                    ; leaving the session standing somewhere
                                    ; the client was never told about makes
                                    ; every later bare name resolve in the
                                    ; wrong folder - silently, which is
                                    ; docs/FIELD-NOTES.md 4's whole family
    cmp byte [si], '/'
    jne .rel
    inc si
    push si
    call fd_goroot
    pop si
    jc .bad0
    call fd_pathroot
    mov byte [fd_cdepth], 0         ; the root has nothing above it
.rel:
    cmp byte [si], 0
    je .ok                          ; a bare '/' is the root and nothing more
.comp:
    mov di, fd_comp
    xor cx, cx
.cc:
    mov al, [si]
    or al, al
    jz .cdone
    cmp al, '/'
    je .cdone
    cmp cx, FD_NAMEMAX - 1
    jae .skip
    mov [di], al
    inc di
    inc cx
.skip:
    inc si
    jmp short .cc
.cdone:
    mov byte [di], 0
    jcxz .next
    mov ax, [fd_comp]               ; '..' does not go through fd_enter, which
    cmp ax, '..'                    ; could never find it (FD_CDMAX's comment)
    jne .notup
    cmp byte [fd_comp+2], 0
    jne .notup
    call fd_up
    jc .bad
    jmp .rec
.notup:
    cmp byte [fd_mlevel], 0         ; AT THE MACHINE LEVEL a component names a
    je .down                        ; VOLUME and not a folder in one
    push si
    mov si, fd_comp
    call fd_entervol
    pop si
    jc .bad
    jmp .rec
.down:
    call OSAPI_FILE_HERE            ; DX = the folder we are about to LEAVE,
    mov [fd_utmp], dx               ; banked before anything moves
    push si
    mov si, fd_comp
    call fd_enter
    pop si
    jc .bad
    mov dx, [fd_utmp]
    call fd_cpush                   ; ...and recorded only now that it worked
    jc .bad
.rec:
    push si
    mov si, fd_comp
    call fd_pathpush
    pop si
.next:
    cmp byte [si], 0
    je .ok
    inc si                          ; the separator
    jmp short .comp
.ok:
    mov byte [fd_banked], 0         ; it worked, so the bank is not spent -
                                    ; CWD is the one navigation that MEANS to
                                    ; move the instance (SPEC.md 19.2.1), and
                                    ; the path and the depth stand as walked
    mov si, fd_r250c
    jmp fd_reply
.bad:
    call fd_punbank
    mov si, fd_r550d
    jmp fd_reply

; -----------------------------------------------------------------------------
; fd_cpush / fd_up - the parent stack, and why the kernel cannot keep it
;
; See FD_CDMAX. A package has no way to ask what is above the folder it is
; standing in, so the walk that went down has to remember. It is maintained
; HERE and not in fd_enter, because fd_enter is also how a PATHED file
; operation steps into a directory it is about to step straight back out of
; (fd_split) - and those must not move the session's idea of where it is.
; -----------------------------------------------------------------------------
fd_cpush:
    push ax
    push bx
    mov al, [fd_cdepth]
    cmp al, FD_CDMAX
    jae .full
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov [fd_cstack+bx], dx
    inc byte [fd_cdepth]
    pop bx
    pop ax
    clc
    ret
.full:
    pop bx
    pop ax
    stc
    ret

; --- fd_up - one level. CF=1 only on a real failure -------------------------
; At the root this SUCCEEDS and stays put, which is what every FTP server
; does: there is nothing above the volume, and answering 550 to a CDUP that
; simply had nowhere to go makes a client's "go to the top" loop fail.
fd_up:
    push ax
    push bx
    push dx
    cmp byte [fd_mlevel], 0
    jne .ok                         ; already above every volume
    mov al, [fd_cdepth]
    or al, al
    jnz .pop
    cmp byte [fd_mach], 0
    je .ok                          ; folder mode: the root has nothing above
    mov byte [fd_mlevel], 1         ; ...and in machine mode it has the MACHINE
    call fd_pathroot
    jmp short .ok
.pop:
    mov al, [fd_cdepth]
    dec al
    mov [fd_cdepth], al
    xor ah, ah
    shl ax, 1
    mov bx, ax
    mov dx, [fd_cstack+bx]
    push dx                         ; FILE_HERE answers in DX as well as BL, and
    call OSAPI_FILE_HERE            ; BL is the drive we are ACTUALLY standing
    pop dx                          ; on: a folder and its parent are one
    call OSAPI_FILE_GOTO_QM         ; volume, but a mid-walk fd_volgo has
    jc .no                          ; already moved us off fd_pbank's drive
.ok:
    pop dx
    pop bx
    pop ax
    clc
    ret
.no:
    pop dx
    pop bx
    pop ax
    stc
    ret

; -----------------------------------------------------------------------------
; fd_entervol - SI = a drive letter; stand in that volume's root
; out: CF=1 = there is no such mounted volume
;
; The name is the LETTER os8088 shows on the desktop (SPEC.md 26.4), which is
; the volume index plus 'A' - and OSAPI_VOL_KIND is what says whether that
; index is mounted, without using it.
; -----------------------------------------------------------------------------
fd_entervol:
    call fd_volgo
    jc .no
    mov byte [fd_mlevel], 0
    mov byte [fd_cdepth], 0         ; a volume root IS the session root now, so
    clc                             ; CDUP from it goes back to the machine
    ret
.no:
    stc
    ret

; --- fd_volgo - SI = a one-letter drive name; stand in its root --------------
; **THE MOVE ONLY.** fd_mlevel, fd_cdepth and the printed path belong to the
; caller, because fd_enter reaches this on a temporary descent (fd_split) that
; must put every one of them back afterwards.
fd_volgo:
    push ax
    push bx
    push dx
    mov al, [si]
    cmp byte [si+1], 0
    jne .no                         ; more than one character is not a drive
    call fd_upcase
    sub al, 'A'
    jb .no
    cmp al, FD_VOLMAX
    jae .no
    mov bl, al
    push bx
    call OSAPI_VOL_KIND             ; AL is still the index
    pop bx
    jc .no                          ; not mounted
    xor dx, dx                      ; that volume's ROOT
    call OSAPI_FILE_GOTO_QM
    jc .no
    pop dx
    pop bx
    pop ax
    clc
    ret
.no:
    pop dx
    pop bx
    pop ax
    stc
    ret

; --- fd_pbank / fd_punbank - the directory, the depth AND the printed path ---
; Three things move together in a CWD and all three have to come back, or a
; failed walk leaves PWD naming a folder the session is not in - which is a
; worse answer than the 550 it is reporting.
fd_pbank:
    push ax
    push cx
    push si
    push di
    call fd_bank
    mov al, [fd_cdepth]
    mov [fd_bdepth], al
    mov si, fd_path
    mov di, fd_path2
    call fd_copyz
    pop di
    pop si
    pop cx
    pop ax
    ret

fd_punbank:
    push ax
    push cx
    push si
    push di
    call fd_unbank
    mov al, [fd_bdepth]
    mov [fd_cdepth], al
    mov si, fd_path2
    mov di, fd_path
    call fd_copyz
    pop di
    pop si
    pop cx
    pop ax
    ret

; --- fd_pathroot / fd_pathpush - the printable path -------------------------
fd_pathroot:
    mov word [fd_path], '/'         ; '/' and a NUL, in one store
    ret

fd_pathpush:
    push ax
    push cx
    push si
    push di
    mov ax, [fd_comp]
    cmp ax, '..'                    ; up: strip the last component instead
    jne .down
    cmp byte [fd_comp+2], 0
    je .up
.down:
    mov di, fd_path
    xor cx, cx
.e:
    cmp byte [di], 0
    je .at
    inc di
    inc cx
    jmp short .e
.at:
    cmp cx, FD_PATHMAX - FD_NAMEMAX - 2
    jae .out                        ; too deep to record: the NAVIGATION still
                                    ; worked, and PWD stops being able to say
                                    ; where - which is better than overrunning
    cmp cx, 1
    je .sep                         ; the root already ends in '/'
    mov byte [di], '/'
    inc di
.sep:
    mov si, fd_comp                 ; SPELLED OUT: every caller happens to have
                                    ; SI here already, which is exactly the
                                    ; kind of thing that stops being true
    call fd_copyz
    jmp short .out
.up:
    mov di, fd_path
    xor cx, cx
.e2:
    cmp byte [di], 0
    je .at2
    inc di
    inc cx
    jmp short .e2
.at2:
    cmp cx, 2
    jb .out                         ; already at the root
.back:
    dec di
    cmp di, fd_path
    jbe .rootify
    cmp byte [di], '/'
    jne .back
    mov byte [di], 0
    cmp di, fd_path
    ja .out
.rootify:
    call fd_pathroot
.out:
    pop di
    pop si
    pop cx
    pop ax
    ret

; --- PWD / SIZE --------------------------------------------------------------
fd_do_pwd:
    mov di, fd_outb2
    mov si, fd_r257
    call fd_dcat
    mov si, fd_path
    cmp byte [si], 0
    jne .have
    call fd_pathroot
    mov si, fd_path
.have:
    call fd_dcat
    mov byte [di], '"'
    inc di
    jmp short fd_say2

fd_do_size:
    call fd_argsplit
    jnc .split
.no:
    jmp fd_unb550
.split:
    mov si, fd_leaf
    call fd_find
    jc .no
    cmp word [fd_fbuf+14], OSAPI_FT_DIR
    jae .no
    call fd_unbank
    mov di, fd_outb2
    mov si, fd_r213
    call fd_dcat
    mov ax, [fd_fbuf+18]
    mov dx, [fd_fbuf+20]
    call fd_dnum32
; --- fd_say2 - terminate the reply composed at fd_outb2 and send it ----------
; DI is past its last byte. Five composed replies end this way (PWD, SIZE,
; MKD, PASV, EPSV); the first two fall into it.
fd_say2:
    mov byte [di], 0
    mov si, fd_outb2
    jmp fd_reply

; =============================================================================
; STARTING AND STOPPING
; =============================================================================

; --- fd_getaddr - our own IPv4 into fd_ip, and its dotted form into fd_ipstr -
fd_getaddr:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    call net_find
    jc .no
    mov di, fd_ip
    mov bl, NETV_ADDR
    call fd_net
    jc .no
    mov di, fd_ipstr
    mov si, fd_ip
    mov dl, '.'
    call fd_quad
    mov byte [di], 0
    clc
    jmp fd_x7
.no:
    mov si, fd_s_noaddr             ; **NOT A FAILURE TO START.** A machine
    mov di, fd_ipstr                ; whose DHCP has not bound yet still serves
    call fd_copyz                   ; perfectly to a client that knows where to
    stc
    jmp fd_x7                       ; find it; what it cannot do is answer PASV,
                                    ; and fd_c_pasv says so at the moment it is
                                    ; asked (netpkg.inc's NETV_ADDR)

; -----------------------------------------------------------------------------
; fd_start - open the listener
; -----------------------------------------------------------------------------
fd_start:
    push ax
    push bx
    push cx
    push si
    push es
    push ds
    pop es
    call net_find                   ; WHICH DRIVER: the card's class or the
    jc .nodrv                       ; cable's, and not the RAM disk sharing the
                                    ; second (apps/os88sock.inc, SPEC.md 20.11.1)
    mov bl, NETV_STATE
    call fd_net
    jc .nodrv
    test al, NSTF_SOCK
    jz .nolink
    mov cx, FTP_PORT
    mov bl, NETV_LISTEN
    call fd_net
    jc .noport
    mov [fd_lhnd], al
    mov byte [fd_st], FD_LISTEN
    call fd_getaddr                 ; for the status line and for PASV. Its CF
                                    ; is deliberately ignored: no address is a
                                    ; thing to SAY, not a reason to refuse
    call fd_root_resolve            ; THE ROOT IS WALKED ONCE, HERE - a path in
                                    ; the file, a (drive, cluster) for the
                                    ; session (SPEC.md 77.16.1)
    jc .badroot                     ; ...and a root that will not walk STOPS
                                    ; the server. The listener is already open
                                    ; at this point, so it has to be shut
    call fd_pathroot
    ; **THE LOG STARTS THE SESSION EMPTY** (SPEC.md 77.43). "Ready - press
    ; Start" is an instruction, and leaving it above "Listening on port 21"
    ; reads as though it were still waiting to be pressed. Only on the path
    ; where the listener actually opened: a start that FAILED has just
    ; written the reason, and that has to stay on the glass.
    ;
    ; Safe without a lock because fd_hire is below - there is no worker yet,
    ; so nothing else can be inside fd_log (SPEC.md 77.42).
    call fd_log_clear
    mov si, fd_l_listen
    call fd_log
    mov si, fd_l_prange             ; the range a passive transfer will use,
    call fd_log                     ; said ONCE and before anything needs it -
                                    ; forwarding port 21 alone is the single
                                    ; commonest way to make PASV unreachable
    call fd_hire                    ; ...and the worker is what ACCEPTS: with
    jc .noworker                    ; none of it, the window says Listening
                                    ; and every client is ignored (SPEC.md 77.1)
    mov al, 1                       ; **A SERVING SERVER ASKS FOR A QUIET
    call fd_quiet                   ; SAVER** (SPEC.md 79.10): an animation
    jmp short .out                  ; draws on the UI task, which is our disk
                                    ; half, and took a RETR from 125 KB/s to 40
.noworker:
    mov si, fd_lhnd                 ; so the port goes back, exactly as .badroot
    call fd_hclose                  ; gives it back - one of NET_SOCKS held for
                                    ; the window's life is the SPEC.md 77.28 leak
    mov si, fd_e_nowork             ; ...and the log has just said "Listening",
    jmp short .fail                 ; which this contradicts - so .fail says
                                    ; so there too, before fd_msg carries it
.badroot:
    mov si, fd_lhnd                 ; the port is open and nothing is going to
    call fd_hclose                  ; serve on it, so it goes back rather than
                                    ; being held for the session
    mov si, fd_e_root
    jmp short .fail
.nodrv:
    mov si, fd_e_nodrv
    jmp short .fail
.nolink:
    mov si, fd_e_nolink
    jmp short .fail
.noport:
    mov si, fd_e_noport
.fail:
    call fd_log                     ; **EVERY REFUSAL IS LOGGED**, not only the
                                    ; one after "Listening": the status line
                                    ; said `No network driver` while the log's
                                    ; last line still said `Ready - press
                                    ; Start`, the two disagreeing about one
                                    ; click. No worker yet, so no lock is owed
    mov [fd_msg], si
    mov byte [fd_st], FD_ERR
.out:
    or byte [fd_dirty], FDD_BTN | FDD_STAT
    pop es
    pop si
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_onclose - W_ONCLOSE: the settings' last chance to reach the disk
;
; **MARK ON CLICK, WRITE ON CLOSE** is SPEC.md 31.8's rule for the Control
; Panel and this is the same trade: a FTPD.CFG write is a walk to
; SYSTEM\APPDATA, a data sector, a FAT sector, a directory sector and a walk
; back, which on the machine this is for is a second or more of frozen UI -
; unaffordable on the click of a check box and entirely affordable once, on
; the way out. (os88data.inc has made a REPEAT save a banked GOTO_QM and one
; data sector, but the first of a session is still the full write.)
;
; It NEVER refuses. There is nothing here a user could lose by closing the
; window - the log is a log and a transfer in flight is the client's problem,
; not a document - so an alert would be a question with no wrong answer.
; -----------------------------------------------------------------------------
fd_onclose:
    cmp byte [fd_st], FD_OFF        ; a server still LISTENING owes its
    je .cfg                         ; sockets back before the window goes:
    call fd_stop                    ; the worker dies at OSAPI_TASK_ALIVE
                                    ; with no cleanup and nothing kernel-side
                                    ; reaps a dead package's handles, so a
                                    ; close while serving wedged port 21 (and
                                    ; up to all four sockets) until reboot -
                                    ; the exact leak class 77.19/77.25/77.28
                                    ; fought. fd_stop is idempotent and runs
                                    ; in W_ONCLOSE's environment the way the
                                    ; Control Panel already makes driver
                                    ; calls from a click's
.cfg:
    cmp byte [fd_cdirty], 0
    je .out                         ; nothing changed, so no floppy is touched
    call fd_cfg_save
.out:
    clc                             ; ...and the close happens either way
    ret

; --- fd_bye - the client has gone; go back to listening ----------------------
fd_bye:
    push ax
    push bx
    push si
    cmp byte [fd_xf], FX_NONE       ; **A TRANSFER THAT DIED STILL MEASURED
    je .clean                       ; SOMETHING**, and it is the one anybody
    mov si, fd_l_part               ; wants the number for: a client that gives
    call fd_log_rate                ; up mid-upload leaves by this door, not by
                                    ; fd_xdone's, so the rate line was printed
                                    ; for every transfer EXCEPT the failures
    call fd_data_abort              ; a transfer was RUNNING when the client
    jmp short .dropped              ; left: abort, or its slot lingers
.clean:
    call fd_data_drop
.dropped:
    call fd_endsess
    mov byte [fd_havern], 0
    cmp byte [fd_st], FD_CTRL
    jne .done
    mov byte [fd_st], FD_LISTEN     ; **THE LISTENER OUTLIVES THE CONNECTION**,
                                    ; which is what NETV_ACCEPT being separate
                                    ; from NETV_LISTEN is for (netpkg.inc)
.done:
    mov si, fd_l_bye
    call fd_log
    pop si
    pop bx
    pop ax
    ret

; --- fd_quiet - AL = 1 / 0: ask for a blank saver while we serve, or stop ---
fd_quiet:
    push ax
    push bx
    mov bx, [fd_win]
    mov ah, WFB_QUIET
    call OSAPI_WM_FLAG              ; (SPEC.md 79.10) - keeps every register
    pop bx
    pop ax
    ret

; --- fd_shutdown - stop serving entirely -------------------------------------
fd_shutdown:
    push ax
    push bx
    push si
    call fd_data_drop
    call fd_endsess
    mov si, fd_lhnd
    call fd_hclose
    mov byte [fd_req], FR_NONE
    or byte [fd_dirty], FDD_BTN | FDD_STAT
    pop si
    pop bx
    pop ax
    ret

fd_stop:
    push ax
    push si
    call fd_shutdown
    xor al, al                      ; not serving: the user's saver again
    call fd_quiet
    mov byte [fd_st], FD_OFF
    mov si, fd_l_stop
    call fd_log
    pop si
    pop ax
    ret

; --- fd_endsess - the control session is over, whatever ended it ------------
; What fd_bye (the client left) and fd_shutdown (we stopped) both do once the
; data handles are gone: the transfer state, the control handle, the login and
; the half-read command line. Clobbers AX, BX and SI (fd_hclose's).
fd_endsess:
    call fd_reset_xfer
    mov si, fd_chnd
    call fd_hclose
    mov byte [fd_auth], 0
    mov word [fd_clen], 0
    ret

; =============================================================================
; INPUT
; =============================================================================

; --- fd_onclick - W_ONCLICK: SI = window, CX = x, DX = y, lock held ----------
; -----------------------------------------------------------------------------
; fd_onclick - W_ONCLICK: the PRESS. It arms and it draws; it does not act
; in:  CX = x, DX = y (screen), SI = window; UI task, gfx lock held
; out: nothing; preserves all registers
;
; Three things happen on a press and none of them is the command: the credits
; come down if they are up, a field takes the caret if one was hit, and
; otherwise the control under the pointer is armed and drawn pressed. What it
; DOES waits for fd_onup.
; -----------------------------------------------------------------------------
fd_onclick:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call fd_layout
    cmp byte [fd_page], FP_ABOUT
    jne .nab
    mov byte [fd_page], FP_LOG      ; any press dismisses the credits, and it
    or byte [fd_dirty], FDD_PAGE    ; is SPENT doing that - nothing is armed,
    call fd_spend                   ; so the release that follows fires
    jmp short .out                  ; nothing (Calculator's cal_abdismiss)
.nab:
    cmp byte [fd_page], FP_SETUP
    jne .find
    call fd_setup_rects             ; the fields' rects and the two ticks,
    call fd_setup_press             ; DERIVED; then the fields, which keep the
    jnc .out                        ; press (SPEC.md 13.8.8)
.find:
    call fd_ctlfind                 ; AX = the control under the pointer
    call os88ui_arm
    mov [fd_dnb], ax                ; ...and SEED the drag's comparand with it,
                                    ; so the first delivery after a press that
                                    ; has not moved off compares equal and
                                    ; draws nothing
    call fd_setdown                 ; ...and the pressed look, through the one
.out:                               ; writer - 0 is a legal argument, so a
    jmp fd_x6                       ; press that lands on nothing needs no test
                                    ; near: dispatched (SPEC.md 20.5)

; -----------------------------------------------------------------------------
; fd_ondrag - W_ONDRAG (SPEC.md 13.8.2): the pointer moved, the press is live
; in:  CX = x, DX = y (screen, and possibly outside the window), SI = window
; out: nothing; preserves all registers
;
; THE PRESSED CONTROL FOLLOWS THE POINTER: down while it is over the control
; the press landed on, up the moment it is not, down again on the way back.
; That is what says the gesture is CANCELLED before the user commits to it,
; and it is the same two calls fd_onup makes at the release, one pass early,
; so what is lit is exactly what would fire.
;
; os88ui_armed and not os88ui_fire: the arm has to survive this and still be
; there for the release. Spending it here would leave the release with
; nothing armed and no control in this window would ever act.
; -----------------------------------------------------------------------------
fd_ondrag:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call os88ui_armed               ; AX = what the press armed, still armed
    or ax, ax
    jz .out                         ; the press landed on nothing - or on a
    mov di, ax                      ; field, which arms nothing: no repaint
    call fd_layout                  ; the window can have been dragged since
    cmp byte [fd_page], FP_SETUP    ; the press, so the rects are recomputed
    jne .find                       ; rather than trusted
    call fd_setup_rects
.find:
    call fd_ctlfind                 ; AX = what is under the pointer NOW
    cmp ax, [fd_dnb]
    je .out                         ; ...and it has not moved between controls
    mov [fd_dnb], ax                ; since the last delivery: nothing owed
    cmp ax, di
    je .set                         ; back on it (or never left)
    xor ax, ax                      ; off it: nothing down
.set:
    call fd_setdown                 ; ...which draws only if that CHANGED
.out:
    jmp fd_x6                       ; near: dispatched (SPEC.md 20.5)

; -----------------------------------------------------------------------------
; fd_onup - W_ONMOUSEUP (SPEC.md 13.7): the control FIRES here
; in:  CX = x, DX = y (screen, and possibly outside the window), SI = window
; out: nothing; preserves all registers
;
; The armed control is put back up FIRST and unconditionally, before anything
; decides whether the gesture fired, because every other way out of this
; routine is a jmp to .out and a control left down is left down for the rest
; of the session (SPEC.md 13.8.2's second consequence).
; -----------------------------------------------------------------------------
fd_onup:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call fd_layout
    cmp byte [fd_page], FP_SETUP
    jne .fire
    call fd_setup_rects
.fire:
    call os88ui_fire                ; AX = what the press armed, and it is
    mov word [fd_dnb], 0            ; CLEARED - one release per press
    or ax, ax
    jz .out
    mov di, ax
    push ax
    xor ax, ax
    call fd_setdown                 ; ...upright again, FIRST and whatever
    pop ax                          ; happens next
    push di
    call fd_ctlfind                 ; AX = the control under the RELEASE
    pop di
    cmp ax, di
    jne .out                        ; a different one, or none: cancelled
    cmp byte [fd_page], FP_SETUP
    je .setup
    ; --- the LOG page ------------------------------------------------------
    cmp ax, FD_R_MAIN
    je .startstop
    cmp ax, FD_R_C1
    je .ro
    call fd_setup_toggle            ; Setup: into the page
    jmp short .paint
.startstop:
    cmp byte [fd_st], FD_OFF
    je .go
    cmp byte [fd_st], FD_ERR        ; an error is a state to RETRY out of, not
    je .go                          ; a dead end (SPEC.md 48.5)
    call fd_stop
    jmp short .paint
.go:
    call fd_start
    jmp short .paint
.ro:
    xor byte [fd_ro], 1
    mov byte [fd_cdirty], 1         ; MARKED, not written (SPEC.md 77.17.1)
    or byte [fd_dirty], FDD_RO      ; ONE 12px box
    jmp short .paint
    ; --- the SETUP page ----------------------------------------------------
.setup:
    cmp ax, FD_R_MAIN
    je .done
    cmp ax, FD_R_C1
    je .rtick
    xor byte [fd_mach], 1
    mov ah, FDD_MACH
    jmp short .tick
.rtick:
    xor byte [fd_ro], 1
    mov ah, FDD_RO
.tick:
    ; **ONE 12px BOX, NOT THE PAGE** (SPEC.md 77.44). This was FDD_PAGE, which
    ; on the Setup page means fd_clear_content and every field, label, tick and
    ; help line again - for a tick. A field that HAD focus and has just lost it
    ; used to widen it back to the page; it costs ONE CELL now, drawn here and
    ; not asked for through a dirty bit at all (SPEC.md 77.45).
    mov byte [fd_cdirty], 1
    call fd_setup_uncaret
    call fd_setup_defoc
    or [fd_dirty], ah
    jmp short .paint
.done:
    call fd_setup_toggle
.paint:
    call fd_layout
    call fd_spend
.out:
    jmp fd_x6                       ; near: dispatched (SPEC.md 20.5)

; =============================================================================
; THE PRESS/DRAG/RELEASE GESTURE (SPEC.md 13.7, 13.8.2, 77.18)
;
; Every control in this window is a STANDARD one now: os88ui_btn and
; os88ui_glyph draw it, os88ui_bfind finds it, os88ui_arm/armed/fire carry the
; press across the three edges, and it FIRES ON THE RELEASE over the control
; the press landed on. That is SPEC.md 13.6's rule - a control with no safe
; prefix action wants the release - and none of these has one: starting a
; server, writing a setting and changing pages are all things a mis-aimed
; press should be able to slide off.
;
; The four Setup FIELDS are the exception and keep the press, because
; focusing a field is selecting and SPEC.md 13.8.8 keeps the press for
; exactly that. They are not in either rect table.
;
; W_ONDRAG is kern_big's alone and answers CF = 1 on the 128KB kernel
; (SPEC.md 13.8.2). NOTHING here tests that carry, and that is deliberate:
; with no drag edge the control still goes down on the press and up on the
; release, which is the static down state that section asks a package to fall
; back to. The half that is lost is the slide-off preview, and losing it
; costs correctness nothing - the release still re-finds the control and
; still refuses to fire if the pointer has moved off it.
; =============================================================================

FD_R_MAIN   equ 1                   ; bfind's answers are index PLUS ONE, so
FD_R_C1     equ 2                   ; these are the answers themselves and not
FD_R_C2     equ 3                   ; the indices - there is no dec anywhere
FD_NR       equ 3

; -----------------------------------------------------------------------------
; fd_rtab - the rect table for the page that is up
; out: BX = the table, AX = FD_NR; preserves everything else
;
; The page cannot change mid-gesture: only a release on Setup/Done or a menu
; item moves it, and neither can happen between a press and its release - the
; kernel owns the pointer for the whole of a menu tracking pass (SPEC.md
; 12.4). So the press, the drags and the release all read the same table.
; -----------------------------------------------------------------------------
fd_rtab:
    mov bx, fd_rects
    cmp byte [fd_page], FP_SETUP
    jne .l
    mov bx, fd_srects
.l:
    mov ax, FD_NR
    ret

; -----------------------------------------------------------------------------
; fd_ctlfind - which control is the SCREEN point CX,DX in?
; in:  CX = x, DX = y (screen); out: AX = FD_R_* or 0; preserves everything else
; -----------------------------------------------------------------------------
fd_ctlfind:
    push bx
    call fd_rtab
    call os88ui_bfind
    pop bx
    ret

; -----------------------------------------------------------------------------
; fd_setdown - THE ONE WRITER OF [fd_down], and the only thing that draws it
; in:  AX = the control to draw pressed (FD_R_* or 0 for none)
; out: nothing; preserves all registers
;
; It redraws the control that was down and the one that is now down, one
; call each, and IT RETURNS HAVING DRAWN NOTHING IF THE ANSWER DID NOT
; CHANGE. That early-out is not an optimisation here: W_ONDRAG is delivered
; once per pointer movement, so a handler that repainted every time would
; spend two os88ui_btn calls - PERFORMANCE.md Part 2's 756us apiece, plus the
; caption - on every mouse packet, which is the flicker the down state exists
; to avoid arriving through the other door.
;
; Because [fd_down] is what the painters read, a W_PAINT landing mid-gesture
; draws the pressed control pressed, and the release then puts it up rather
; than "back" to a state it was never in (SPEC.md 13.8.2).
; -----------------------------------------------------------------------------
fd_setdown:
    push ax
    push bx
    cmp ax, [fd_down]
    je .out
    mov bx, ax                      ; BX = the new one
    xchg ax, [fd_down]              ; AX = the OLD one, and the variable is
    call fd_drawctl                 ; already right for both of these draws
    mov ax, bx
    call fd_drawctl
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; fd_drawctl - draw ONE control in its current state. AX = FD_R_*, 0 = nothing
; in:  the layout is current and the gfx lock is held
; out: nothing; preserves all registers
;
; Six controls over two pages, and every one of them is drawn by the same
; routine that draws it in a full repaint - there is no second painter that
; could disagree with the first about what a pressed Start looks like.
; -----------------------------------------------------------------------------
fd_drawctl:
    push ax
    or ax, ax
    jz .out
    cmp byte [fd_page], FP_SETUP
    je .setup
    cmp ax, FD_R_MAIN
    je .btn
    cmp ax, FD_R_C1
    je .ro
    call fd_draw_setb
    jmp short .out
.btn:
    call fd_draw_btn
    jmp short .out
.ro:
    call fd_draw_ro
    jmp short .out
.setup:
    cmp ax, FD_R_MAIN
    je .done
    cmp ax, FD_R_C1
    je .rchk
    call fd_draw_mchk
    jmp short .out
.done:
    call fd_draw_done
    jmp short .out
.rchk:
    call fd_draw_rchk
.out:
    pop ax
    ret

; --- fd_onkey - W_ONKEY: AL = ASCII, AH = scan -------------------------------
; --- fd_onkey - W_ONKEY: AL = ASCII, AH = scan. Lock held ------------------
; The LOG face takes no typed text at all - it is two controls and a list - so
; this is the Setup field's and nothing else's.
fd_onkey:
    push si
    cmp byte [fd_page], FP_SETUP
    jne .out
    call fd_setup_key               ; ...which does nothing unless a field has
.out:                               ; been CLICKED: a stray keystroke must not
    pop si                          ; edit a setting the user is not looking at
    ret

; --- fd_oncmd - AL = the menu cell, AH = the item ----------------------------
fd_oncmd:
    push si
    or ah, ah                       ; **AL IS THE ITEM AND AH IS THE MENU**, and
    jnz .out                        ; this had them the other way round - which
                                    ; is the THIRD time in this tree: telnet's
                                    ; te_oncmd carries the same note and the
                                    ; browser's Go menu had it at the same place
                                    ; (SPEC.md 71.8).
                                    ;
                                    ; It fails in the way that survives review:
                                    ; there is exactly one menu here, so the
                                    ; menu index is always 0 - the FIRST item
                                    ; worked perfectly and every other one was
                                    ; unreachable, which reads as "the new item
                                    ; does nothing" rather than as a swapped
                                    ; pair.
    or al, al
    jne .clr
    cmp byte [fd_st], FD_OFF
    je .start
    call fd_stop
    jmp short .paint
.start:
    call fd_start
    jmp short .paint
.clr:
    cmp al, 1
    jne .setup
    call fd_log_clear           ; the Start path's clear - spaces, lognew and
    jmp short .paint            ; FDD_LOG, so the band actually blanks. A
                                ; second clear lived here that zeroed the ring
                                ; to NULs and marked nothing dirty: the menu
                                ; item repainted nothing at all (77.43.1)
.setup:
    cmp al, 2
    jne .sock
    call fd_setup_toggle
    jmp short .paint
.sock:
    cmp al, 3
    jne .out
    call fd_socks               ; the whole socket table, into the log (72.20)
.paint:
    mov si, [fd_win]
    call fd_layout
    call fd_spend
.out:
    pop si
    ret

; =============================================================================
; THE SETUP PAGE, AND FTPD.CFG (SPEC.md 77.12)
;
; **IT IS A PAGE OF THE MAIN WINDOW AND NOT A SECOND WINDOW**, and that is a
; decision about what comes next rather than about what is here now. A package
; may have more than one window, but `fdlg_open` fences on `inst_win_owner`:
; the window it is handed must belong to a live instance, and a package's
; SECOND window is deliberately unbound, so its close box reduces to wm_hide
; (SPEC.md 56 is the worked example - ModPlug's PlayList has to pass the
; PLAYER's window to open a file dialog at all). The settings that are coming -
; a root folder to serve - want a folder PICKER, so the page that hosts them
; has to be in the bound window. Doing it now costs nothing; discovering it
; later costs the window.
; =============================================================================
FD_IPMAX    equ 16                  ; '255.255.255.255' and its NUL
FD_ROOTMAX  equ 48                  ; a served-root path and its NUL
FD_USERMAX  equ 17                  ; a user or a password and its NUL
FD_SETX     equ FD_TEXTX            ; the labels' inset - ALIGNED, like every
                                    ; other pen on this window
FD_SETY     equ 22                  ; the first row's top - BELOW the Done
                                    ; button, which sits at FD_PAD and is
                                    ; FD_BTNH tall, so 4+14 = 18 is the floor
FD_SROW     equ 16                  ; ...and the pitch. LABEL AND FIELD SHARE A
                                    ; ROW rather than stacking, because the
                                    ; content box on CGA is ~117 rows once
                                    ; wm_fit has clamped the window (SPEC.md
                                    ; 39.7) and four stacked pairs do not fit
FD_FLDX     equ 112                 ; where the fields start, 8-aligned
FD_FLDW     equ 160
FD_FN       equ 4                   ; how many text fields there are
FD_VOLMAX   equ 8                   ; DVOL_MAX, mirrored - the volume table's
                                    ; size, so A: to H:. IT SAID 6, and the
                                    ; comment claiming to mirror DVOL_MAX was
                                    ; simply wrong: G: and H: were refused by
                                    ; a drive-letter root and skipped by
                                    ; whole-machine mode, silently, on the
                                    ; only machines that can have them (four
                                    ; primaries plus floppies, SPEC.md 52.2).
                                    ; The REAL fence is OSAPI_VOL_KIND's carry
                                    ; and every walk here tests it; this only
                                    ; bounds the loop, which is why being
                                    ; wrong cost nothing visible until now

; --- the Setup page's fields, as a TABLE -------------------------------------
; They are homogeneous - four one-line text boxes - so a table is the honest
; shape here where it was not for one field (the note that said so is gone with
; the guess it was warning about). The CHECK BOX is not in it, because it is
; not a text box and forcing it in would be the shape guessed again.
FDF_LBL     equ 0                   ; word: -> the label
FDF_BUF     equ 2                   ; word: -> the buffer, in our segment
FDF_MAX     equ 4                   ; word: its capacity, NUL included
FDF_SZ      equ 6

; --- fd_setup_toggle - in and out of the page, saving on the way out --------
; **THE SAVE IS ON LEAVING, NOT ON EVERY KEYSTROKE.** SPEC.md 31.8's rule for
; the Control Panel, and for its reason: a write here is a mount, a data
; sector, a FAT sector, a directory sector and a remount, which on the machine
; this is for is seconds of frozen UI - landing in the middle of typing an
; address, once per character.
;
; Three callers and they are three CONTROLS, not three code paths: the toolbar
; Setup button on the way in, the Done button on the way out, and the menu
; item either way (SPEC.md 77.17). The two buttons are in different corners
; deliberately - Done sits where Start does, because that corner is the
; primary action of whichever page is up - and the harness found the cost of
; getting that wrong the expensive way: clicking the way-IN button to come
; back out lands on empty desktop, the page never leaves, and since leaving is
; what COMMITS, the setting is typed, visible on screen, and never saved.
fd_setup_toggle:
    push si
    cmp byte [fd_page], FP_SETUP
    je .leave
    call fd_line_init
    mov byte [fd_page], FP_SETUP
    jmp short .out
.leave:
    call fd_setup_commit
    mov byte [fd_page], FP_LOG
.out:
    or byte [fd_dirty], FDD_PAGE    ; the face is a different face now
    call fd_setup_defoc             ; ...and BOTH halves of the focus go with
                                    ; it. This zeroed [fd_pfoc] alone and left
                                    ; LN_FOCUS set, so the next visit drew a
                                    ; caret in a field fd_setup_key would not
                                    ; type into (SPEC.md 77.45.4)
    pop si
    ret

; --- fd_line_init - point each editor at its own buffer ---------------------
; **THE BLOCK'S BUFFER WORDS ARE NOT OPTIONAL**: bss arrives zeroed (SPEC.md
; 21 step 5), so an unset LN_BUF points at offset 0 - this package's own
; header - and the first keystroke writes into it. Telnet's te_entry carries
; the same note for the same reason.
fd_line_init:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    xor bx, bx                      ; the field index
.f:
    call fd_fblock                  ; SI = its line block, DI = its table row
    mov ax, [di+FDF_BUF]
    mov [si + LN_BUF], ax
    mov cx, [di+FDF_MAX]
    mov [si + LN_MAX], cx
    mov di, ax
    call os88line_set               ; LN_LEN/LN_CAR/LN_VIEW from the text
    inc bx
    cmp bx, FD_FN
    jb .f
    jmp fd_x6

; --- fd_fblock - in BX = a field index; out SI = its block, DI = its row ------
fd_fblock:
    push ax
    push dx
    mov ax, OS88LINE_SZ
    mul bx
    add ax, fd_lines
    mov si, ax
    mov ax, FDF_SZ
    mul bx
    add ax, fd_ftab
    mov di, ax
    pop dx
    pop ax
    ret

; --- fd_setup_commit - parse what was typed, keep it, write it out ----------
; A field that will not parse is REFUSED and the old value stands, because the
; alternative - storing 0.0.0.0 and carrying on - is a server that answers
; PASV with an address telling the client to connect to itself.
fd_setup_commit:
    push ax
    push si
    push di
    ; --- the PASV address, which is the one field that PARSES ---------------
    mov si, fd_pasvs
    cmp byte [si], 0
    jne .parse
    xor ax, ax                      ; an EMPTY field clears the override, which
    mov [fd_pasv+0], ax             ; is how a user goes back to "use my own
    mov [fd_pasv+2], ax             ; address" without knowing what it is
    jmp short .save
.parse:
    mov di, fd_pasv
    call fd_parseip
    jnc .save
    call fd_pasv_str                ; refused: the old address goes back on
    jmp short .out                  ; screen and NOTHING is saved, so a typo
                                    ; cannot quietly take the rest with it
.save:
    ; the other three are strings and are already in their buffers, edited in
    ; place by os88line - there is nothing to parse and nothing to validate
    call fd_cfg_save
    mov byte [fd_cdirty], 0         ; spent: the close has nothing left to write
    cmp byte [fd_st], FD_CTRL       ; **NOT WHILE A CLIENT IS CONNECTED.** The
    je .nore                        ; root is where that session is standing,
    call fd_root_resolve            ; and re-walking it underneath them would
                                    ; move a client that asked for nothing.
                                    ; ITS CF IS DROPPED ON PURPOSE: a root
                                    ; that will not walk is a refusal to
                                    ; START, said on the status line at the
                                    ; moment it matters, and a page that
                                    ; erased the typing on the way out would
                                    ; teach nothing and lose the setting
.nore:
                                    ; Idle or stopped, the new setting is live
                                    ; at once rather than at the next Start
    call fd_pasv_str
.out:
    pop di
    pop si
    pop ax
    ret

; --- fd_parseip - SI = dotted quad -> DI = four bytes. CF=1 = it is not one --
; --- fd_pbyte - one decimal field, 0..255, at SI ------------------------------
; out: BX = the value, SI past its digits; CF = 1 if there was no digit or
;      the value passed 255 (SI is then wherever the walk stopped). Every
;      other register preserved. PORT's six fields and the PASV override's
;      four are the same grammar and were the same loop, twice.
fd_pbyte:
    push ax
    push dx
    xor bx, bx                      ; the accumulator
    xor dh, dh                      ; ...and whether it saw a digit
.d:
    mov al, [si]
    sub al, '0'
    cmp al, 9
    ja .end
    inc si
    xor ah, ah
    xchg ax, bx                     ; AX = the value so far, BX = the digit
    mov dl, 10
    mul dl                          ; < 2560: AX alone is the answer
    add bx, ax
    mov dh, 1
    cmp bx, 255
    jbe .d
    stc                             ; not a byte
    jmp short .out
.end:
    cmp dh, 1                       ; CF = 1 exactly when no digit was seen
.out:
    pop dx
    pop ax
    ret

fd_parseip:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    xor cx, cx                      ; fields taken
.f:
    call fd_pbyte                   ; empty, or not a byte: not a quad
    jc .no
    mov [di], bl
    inc di
    inc cx
    mov al, [si]
    or al, al
    jz .end
    cmp al, '.'
    jne .no
    inc si
    cmp cx, 4
    jae .no                         ; a fifth field
    jmp short .f
.end:
    cmp cx, 4
    jne .no
    clc
    jmp fd_x6
.no:
    stc
    jmp fd_x6

; --- fd_pasv_str - render [fd_pasv] into the field, or empty when it is unset
fd_pasv_str:
    push ax
    push dx
    push si
    push di
    mov di, fd_pasvs
    mov ax, [fd_pasv]
    or ax, [fd_pasv+2]
    jz .none                        ; unset: the field is EMPTY, not 0.0.0.0
    mov si, fd_pasv
    mov dl, '.'
    call fd_quad
.none:
    mov byte [di], 0
    call fd_line_init
    pop di
    pop si
    pop dx
    pop ax
    ret

; --- fd_setup_click - CX,DX are the click. Lock held ------------------------
; -----------------------------------------------------------------------------
; fd_setup_press - the Setup page's PRESS half: the four fields, and only them
; in:  CX = x, DX = y (screen); the rects are current
; out: CF = 0 = a field took the press and nothing else may look at it
;      CF = 1 = it was not on a field; preserves all registers
;
; THE FIELDS KEEP THE PRESS and the three buttons do not. SPEC.md 13.8.8's
; test is about the control and not the app: putting the caret in a field is
; SELECTING, which that table keeps the press for, and a caret that waited
; for the release would feel late under a drag-select. The three that FIRE -
; Done and the two ticks - have no safe prefix action and take the release,
; through the rect table.
;
; A press on the page background is still a defocus, and it still returns
; CF = 1, so the release path sees "no control" and does nothing.
; -----------------------------------------------------------------------------
fd_setup_press:
    push ax
    push bx
    push si
    push di                         ; ...DI too, because fd_fblock writes it
                                    ; and this routine claims to preserve
                                    ; everything
    xor bx, bx
.f:
    call fd_fblock
    call os88line_hit               ; CF=0 = it landed in THIS field - and it
    jnc .got                        ; is the HIT and not the click, because
    inc bx                          ; the click would move the caret before
    cmp bx, FD_FN                   ; the old one had been taken off the glass
    jb .f                           ; (SPEC.md 77.45.1)
    call fd_ctlfind                 ; not a field: a tick or Done takes the
    or ax, ax                       ; release, and anything else is a press on
    jnz .no                         ; the background, which takes the caret
    cmp byte [fd_pfoc], 0           ; away - but only if something HAD it, or
    je .no                          ; every stray press repaints
    mov bx, FD_FN                   ; ...and NOTHING takes it (which is what
    call fd_setup_refoc             ; the loop above exited on, said out loud)
.no:
    pop di
    pop si
    pop bx
    pop ax
    stc
    ret
.got:
    call fd_setup_refoc             ; BX = the field, SI = its block
    pop di
    pop si
    pop bx
    pop ax
    clc
    ret

; -----------------------------------------------------------------------------
; fd_setup_refoc - the caret moves to field BX, from wherever it is
; in:  BX = the field taking it and SI = that field's block, with
;      os88line_click NOT yet called; or BX = FD_FN for "nothing takes it"
; out: nothing; preserves all registers
;
; **UNCARET, DEFOCUS, CLICK, CARET, and in that order.** Two cells change on
; the whole page - the one the bar leaves and the one it arrives at - and
; nothing between those two calls draws anything, so the bar is never in two
; places and the gap where it is in none is one drawing call long. This was
; FDD_PAGE and fd_spend: fd_clear_content plus every field, label, tick and
; help line, to move a 1px bar (SPEC.md 77.45).
; -----------------------------------------------------------------------------
fd_setup_refoc:
    push ax
%ifdef FTPDSLOW
    ; **THE REFERENCE BUILD** (make FTPDSLOW=1, SPEC.md 77.14): the focus
    ; change repaints the whole content box, which is what every one of them
    ; did before SPEC.md 77.45. tests/ftpdflick.py is the A/B it exists for -
    ; the claim being "the picture is the same, only the number of times it
    ; was drawn changed", and a capture of ONE build cannot check that.
    call fd_setup_defoc
    cmp bx, FD_FN
    jae .slow
    call os88line_click
    mov al, bl
    inc al
    mov [fd_pfoc], al
.slow:
    or byte [fd_dirty], FDD_PAGE
    call fd_spend
%else
    call fd_setup_uncaret           ; the old bar off - one opaque cell...
    call fd_setup_defoc             ; ...and the flags follow it
    cmp bx, FD_FN
    jae .out                        ; a press on the background: nothing takes
    call os88line_click             ; it, and one cell is the whole cost
    mov ax, [si + LN_CAR]           ; the caret is where the press landed and
    call os88line_caron             ; LN_FOCUS with it: ONE 1px fill
    mov al, bl
    inc al                          ; 0 means NO field, so the index is +1
    mov [fd_pfoc], al
.out:
%endif
    pop ax
    ret

; --- fd_setup_uncaret - take the bar off the field that HAS it --------------
; The caret is 1px wide inside one 8px cell, so putting back what it covered
; is ONE drawing call and not the field, let alone the page (SPEC.md 77.45).
;
; It changes no state at all: fd_setup_defoc still owns LN_FOCUS and
; [fd_pfoc], and the two are called in this order because this one reads the
; variable that one clears.
fd_setup_uncaret:
%ifdef FTPDSLOW
    ret                             ; the reference build repaints the page,
                                    ; so a cell drawn here would only be a
                                    ; double draw of its own making
%endif
    push ax
    push bx
    push si
    push di
    mov bl, [fd_pfoc]
    or bl, bl
    jz .out                         ; nothing has it, so nothing is on the
    dec bl                          ; glass to take off
    xor bh, bh
    call fd_fblock
    mov ax, [si + LN_CAR]
    call os88line_caroff
.out:
    pop di
    pop si
    pop bx
    pop ax
    ret

; --- fd_setup_rects - every Setup rect, from the live content box ------------
fd_setup_rects:
    push ax
    push bx
    push si
    mov si, fd_btn                  ; Done stands exactly where Start does -
    mov bx, fd_done                 ; the same corner is the primary action of
    mov ax, [si]                    ; whichever page is up - but it gets its
    mov [bx], ax                    ; OWN four words, because a table shared
    mov ax, [si+2]                  ; between the pages would be a stale rect
    mov [bx+2], ax                  ; waiting for an ordering change
    mov ax, [si+4]
    mov [bx+4], ax
    mov ax, [si+6]
    mov [bx+6], ax
    pop si
    xor bx, bx
.f:
    call fd_field_rect
    inc bx
    cmp bx, FD_FN
    jb .f
    call fd_box_rects
    pop bx
    pop ax
    ret

; --- fd_setup_defoc - take the caret off whichever field has it -------------
; out: nothing; preserves all registers
;
; **BOTH HALVES OF THE STATE, AND IT IS THE ONLY ROUTINE THAT OWNS BOTH**: the
; per-field LN_FOCUS the painter reads and the [fd_pfoc] index fd_setup_key
; types into. fd_setup_toggle cleared only the second on the way out of the
; page, which left a caret drawn in a field the keyboard no longer reached
; (SPEC.md 77.45.4).
;
; It answered a CARRY until SPEC.md 77.45 - "something was focused, so the
; caller owes the page a repaint". Nothing owes the page anything now: the
; field losing the caret costs one cell, drawn by fd_setup_uncaret before this
; is called, so the carry had no consumer left and a documented output nothing
; reads is a trap for the next caller.
fd_setup_defoc:
    push bx
    push si
    push di
    xor bx, bx
.f:
    call fd_fblock
    mov byte [si + LN_FOCUS], 0
    inc bx
    cmp bx, FD_FN
    jb .f
    mov byte [fd_pfoc], 0
    pop di
    pop si
    pop bx
    ret

; --- fd_setup_key - AL/AH from W_ONKEY. CF=0 = the field took it -------------
fd_setup_key:
    push bx
    push si
    push di
    mov bl, [fd_pfoc]
    or bl, bl
    jz .no                          ; nothing has the caret
    dec bl
    xor bh, bh
    call fd_fblock
    call os88line_key
    jc .no
    call fd_fblock
    call os88line_draw
    pop di
    pop si
    pop bx
    clc
    ret
.no:
    pop di
    pop si
    pop bx
    stc
    ret

; -----------------------------------------------------------------------------
; fd_draw_setup - the page. Lock held, fd_layout already run
;
; Every rect is derived from the LIVE content box on every paint, never stored:
; a window can be resized, moved across an extended desktop's seam or find
; itself on an adapter of a different size (SPEC.md 39.7/11.98), and a control
; drawn from a remembered rect is one the hit-test cannot find.
; -----------------------------------------------------------------------------
fd_draw_setup:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call fd_clear_content
    ; --- the way OUT, in the same corner the way IN was clicked from --------
    push di
    call fd_setup_rects             ; Done's rect and the ticks', DERIVED from
    call fd_draw_done               ; the live box before anything draws
    pop di
    mov cx, [fd_ox]
    add cx, FD_PAD + FD_BTNW + 8
    mov dx, [fd_oy]
    add dx, FD_PAD + 3
    mov si, fd_s_sethd
    call fd_run
    xor bx, bx                      ; (the rects were derived above, with
                                    ; Done's - one call for the whole page)
.f:
    call fd_fblock
    push bx
    mov cx, [fd_ox]
    add cx, FD_SETX
    mov dx, [si + LN_Y1]
    add dx, 3
    mov si, [di+FDF_LBL]
    call fd_run
    pop bx
    call fd_fblock
    call os88line_draw
    inc bx
    cmp bx, FD_FN
    jb .f
    ; --- the two check boxes, which are not fields --------------------------
    mov bx, fd_rchk
    mov si, fd_s_ro
    mov al, [fd_ro]
    call fd_setup_box
    mov bx, fd_mchk
    mov si, fd_s_mach
    mov al, [fd_mach]
    call fd_setup_box
    mov cx, [fd_ox]
    add cx, FD_SETX
    mov dx, [fd_mchk+2]
    add dx, 18
    mov si, fd_s_sethelp
    call fd_run
    jmp fd_x6

; --- fd_setup_box - BX = a rect, SI = its label, AL = its state -------------
fd_setup_box:
    push ax
    push cx
    push dx
    push si
    push di
    mov cx, [bx]                    ; the glyph takes a TOP-LEFT, not a rect -
    mov dx, [bx+2]                  ; the rect is kept for the hit-test alone
    or al, al                       ; the STATE, tested here...
    mov al, OS88UI_GCHECK           ; ...and `mov` does not touch the flags, so
    jz .nz                          ; this still branches on it
    or al, OS88UI_GON
.nz:
    ; --- and the PRESSED look, from WHICH RECT this is ----------------------
    ; The caller passes the rect and not the control's number: there are
    ; exactly two boxes on this page and the rect already names them, so a
    ; second argument would be a second thing to keep in step for nothing.
    push cx
    mov cx, FD_R_C1
    cmp bx, fd_rchk
    je .which
    mov cx, FD_R_C2
.which:
    cmp cx, [fd_down]
    pop cx
    jne .nd
    or al, OS88UI_GDOWN
.nd:
    xor ah, ah
    push bx
    call os88ui_glyph
    pop bx
    mov cx, [bx+4]
    add cx, 6
    mov dx, [bx+2]
    add dx, 2
    call fd_run
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    ret

; --- fd_field_rect - fill field BX's block with its rect --------------------
fd_field_rect:
    push ax
    push bx
    push dx
    push si
    push di
    call fd_fblock
    push si
    mov ax, FD_SROW
    mul bx
    add ax, FD_SETY
    add ax, [fd_oy]
    pop si
    mov [si + LN_Y1], ax
    add ax, 13
    mov [si + LN_Y2], ax
    mov ax, [fd_ox]
    add ax, FD_FLDX
    mov [si + LN_X1], ax
    add ax, FD_FLDW
    mov [si + LN_X2], ax
    pop di
    pop si
    pop dx
    pop bx
    pop ax
    ret

; --- fd_box_rects - the two check boxes, stacked under the fields -----------
fd_box_rects:
    push ax
    push bx
    push cx
    mov bx, fd_rchk
    xor cx, cx
    call fd_box_rect
    mov bx, fd_mchk
    mov cx, 1
    call fd_box_rect
    jmp fd_x3

; --- fd_box_rect - BX = the rect, CX = which row under the fields ------------
fd_box_rect:
    push ax
    push dx
    mov ax, [fd_ox]
    add ax, FD_SETX
    mov [bx], ax
    add ax, OS88UI_GW - 1
    mov [bx+4], ax
    mov ax, FD_SROW
    mul cx
    add ax, [fd_oy]
    add ax, FD_SETY + FD_FN * FD_SROW + 4
    mov [bx+2], ax
    add ax, OS88UI_GW - 1
    mov [bx+6], ax
    pop dx
    pop ax
    ret

; =============================================================================
; FTPD.CFG - SYSTEM/APPDATA, and a format built to GROW (SPEC.md 77.12.1)
;
; **A KEYED FILE AND NOT A STRUCT**, because the settings that are coming - a
; root folder to serve, a single user and password - are not known yet and a
; fixed layout would have to be versioned for each of them. Every record is
; key, length, payload, so a reader SKIPS what it does not know using the
; length it was given: an old FTPD.CFG loads into a new build with the missing
; settings at their defaults, and a new one loads into an old build with the
; extra settings ignored. That is SPEC.md 51.5's rule for SYSTEM.CFG applied
; to a package's own file.
;
;   +0   8   'O88FTPD' and a NUL - byte for byte, or the file is not ours
;   +8   2   the format version, currently 1
;   +10  ..  records, until a key of 0:
;              +0 1  key
;              +1 1  payload length
;              +2 n  the payload
;
; A truncated record ends the parse with what has been read so far, rather
; than refusing the whole file: a half-written settings file should cost the
; setting, not the session.
; =============================================================================
FC_END      equ 0
FC_PASV     equ 'A'                 ; 4 bytes, the PASV address in wire order
FC_ROOT     equ 'R'                 ; the folder to serve, as a PATH
FC_USER     equ 'U'                 ; a user name; NO record = accept anyone
FC_PASS     equ 'P'                 ; a password
                                    ; ...and the three carry NO terminator:
                                    ; the record's own length byte is what
                                    ; bounds them, so an empty string is an
                                    ; ABSENT record and never a 1-byte one
FC_MACH     equ 'M'                 ; 1 byte: serve the WHOLE MACHINE
FC_RO       equ 'O'                 ; 1 byte: refuse every write

fd_cfg_name: db 'FTPD.CFG', 0
fd_cfg_sig:  db 'O88FTPD', 0        ; 8 bytes, and compared as 8
; --- SYSTEM\APPDATA on OUR volume: apps/os88data.inc ---------------------------
; od_read / od_write stand in SYSTEM\APPDATA on the instance's own volume with
; OSAPI_FILE_GOTO_QM - the quiet stand that MOVES THE INSTANCE, so the
; FIND/READ/WRITE after it resolve there (GOTO_Q moves only the global cwd and
; the very next file cell would undo it; that was Cyclone's trap, SPEC.md
; 67.20, and this file's own walker documented it) - and put us back where we
; stood on every answer. What the shared walker adds over the copy this file
; carried (docs/plans/NAV-COST-PLAN.md, SPEC.md 19.9.1):
;
;  - THE FOLDER IS BANKED after the first walk, so a later visit is one
;    GOTO_QM and not root -> SYSTEM -> APPDATA. A banked visit that finds no
;    FTPD.CFG walks once more and asks again, and a full OSAPI_FILE_WRITE -
;    which creates or replaces - only ever goes where a FRESH walk says, never
;    through a bank nothing has re-checked.
;  - A SAVE CAN BE ONE SECTOR. The file is variable-length (at most FD_CFGSZ),
;    and od_write's in-place arm is OSAPI_FILE_WRITE_AT at offset 0, which is
;    still correct for us: the same length is SPEC.md 18.4.7's INSIDE arm,
;    a LONGER one grows inside the cluster the file already owns (18.4.7.2,
;    the size word set to the new end), and a SHORTER one is refused - a count
;    below the size must be a multiple of 512, and ours never is - so it falls
;    back to the full write that truncates. [fd_cfgip] is the per-file stamp
;    that says this program wrote the file in full, plain, this session.
;    kern_small has no WRITE_AT and every save there is the full write, with
;    no display remount in it.
;
; A DISK WITHOUT THE FOLDER IS NOT AN ERROR (SPEC.md 19.9) - it is a user's
; own disk. od_read / od_write refuse with FERR_NOENT and the volume back where
; it was; the caller keeps its state in memory and says nothing.
%include "os88data.inc"
%include "os88m83.inc"               ; m83_mangle, SPEC.md 77.20 - Telnet's too

; --- fd_cfg_load - read FTPD.CFG if it is there. Never fails visibly --------
fd_cfg_load:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    mov si, fd_cfg_name
    mov bx, fd_cfgb
    mov cx, FD_CFGSZ
    xor dx, dx
    call od_read                    ; DX:AX = the size, and we stand where we
    jc .out                         ; stood whatever it answered
    or dx, dx
    jnz .out                        ; longer than our buffer: not ours
    cmp ax, 10
    jb .out                         ; too short to hold a header
    mov [fd_cfgn], ax
    call fd_cfg_parse
.out:
    call fd_pasv_str                ; the field shows whatever survived
    jmp fd_x7

; --- fd_cfg_keys - every key this build knows, IN THE ORDER IT WRITES THEM ----
; key, the setting's address, and what it holds: FK_STR | capacity for a
; string (NUL-terminated here, carried WITHOUT one in the file), or a byte
; count for a fixed value - the PASV address (4) and the two flags (1). One
; table for both directions, so the reader and the writer cannot disagree
; about a key: fd_cfg_parse looks a record's key up in it, and fd_cfg_save
; walks it top to bottom, which is what keeps a saved file BYTE-IDENTICAL to
; the one the per-key code wrote (A, R, U, P, M, O).
FK_STR      equ 0x80
FD_CFGK     equ 4                   ; bytes a row
fd_cfg_keys:
    db FC_PASV
    dw fd_pasv
    db 4
    db FC_ROOT
    dw fd_roots
    db FK_STR | FD_ROOTMAX
    db FC_USER
    dw fd_users
    db FK_STR | FD_USERMAX
    db FC_PASS
    dw fd_passs
    db FK_STR | FD_USERMAX
    db FC_MACH
    dw fd_mach
    db 1
    db FC_RO
    dw fd_ro
    db 1
    db FC_END
%if FD_ROOTMAX > 127 || FD_USERMAX > 127
  %error "fd_cfg_keys: a capacity has to fit beside FK_STR in seven bits"
%endif

; --- fd_cfg_parse - the records, skipping what this build does not know -----
; fd_cfg_load is the one caller and keeps every register itself.
fd_cfg_parse:
    mov si, fd_cfgb
    mov di, fd_cfg_sig
    mov cx, 8
.sig:
    mov al, [si]
    cmp al, [di]
    jne .out                        ; not our file: leave every default alone
    inc si
    inc di
    loop .sig
    inc si                          ; the version: nothing branches on it YET,
    inc si                          ; because the KEYS carry compatibility and
                                    ; a version bump is for the day a key has
                                    ; to change MEANING rather than appear
    mov dx, fd_cfgb
    add dx, [fd_cfgn]               ; DX = the end of what was read
.rec:
    lea bx, [si+2]
    cmp bx, dx
    ja .out                         ; a truncated record: keep what we have
    mov ax, [si]                    ; AL = the key, AH = its length
    or al, al                       ; FC_END
    jz .out
    mov si, bx
    mov bl, ah
    xor bh, bh
    add bx, si
    cmp bx, dx
    ja .out                         ; the payload runs off the end
    mov bx, fd_cfg_keys
.k:
    cmp byte [bx], FC_END
    je .skip                        ; a key this build has never heard of
    cmp al, [bx]
    je .hit
    add bx, FD_CFGK
    jmp short .k
.hit:
    mov di, [bx+1]
    mov cl, [bx+3]
    test cl, FK_STR
    jnz .str
    ; --- a FIXED value: the PASV address only whole, a flag from any record
    ; that carries a byte at all - the two rules the per-key arms had
    cmp ah, cl
    je .fix
    cmp cl, 1
    jne .skip
    or ah, ah
    jz .skip
.fix:
    xor ch, ch
    push si
.f:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .f
    pop si
    jmp short .skip
.str:
    and cx, 0x7F                    ; the capacity, CH = 0
    call fd_cfg_getstr
.skip:
    mov al, ah                      ; **SKIP BY THE LENGTH**, which is the whole
    xor ah, ah                      ; of what makes this format grow: a key
    add si, ax                      ; this build has never heard of costs it
    jmp short .rec                  ; nothing at all
.out:
    ret

; --- fd_cfg_getstr - a record's payload into DI, CX = its capacity ----------
; in: SI -> the payload, AH = its length. Clamped and always terminated: a
; length from a file is a number somebody else wrote.
fd_cfg_getstr:
    push ax
    push cx
    push si
    push di
    mov al, ah
    xor ah, ah
    dec cx                          ; leave room for the NUL
    cmp ax, cx
    jbe .n
    mov ax, cx                      ; a longer string than this build's buffer
.n:                                 ; is TRUNCATED, not refused
    mov cx, ax
    jcxz .term
.c:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .c
.term:
    mov byte [di], 0
    pop di
    pop si                          ; SI BEFORE CX - the pair was crossed here
    pop cx                          ; (SPEC.md 77.12.3), and SI is fd_cfg_load's
                                    ; RECORD CURSOR: it came back holding the
                                    ; capacity the caller had just put in CX,
                                    ; so the walk left the buffer at the first
                                    ; ROOT, USER or PASS record in the file
    pop ax
    ret

; --- fd_cfg_putstr - AL = the key, SI = a NUL string, appended at DI --------
; An empty string writes NO RECORD: the absent key is the default, so a file
; carries only what was actually set.
fd_cfg_putstr:
    push ax
    push bx
    push cx
    push si
    cmp byte [si], 0
    je .out
    mov bx, di                      ; the length byte's slot, filled after
    mov [di], al
    add di, 2
    xor cx, cx
.c:
    mov al, [si]
    or al, al
    jz .done
    mov [di], al
    inc di
    inc si
    inc cx
    jmp short .c
.done:
    mov [bx+1], cl
.out:
    pop si
    pop cx
    pop bx
    pop ax
    ret

; --- fd_cfg_save - compose and write. A refusal is silent (SPEC.md 19.9) ----
fd_cfg_save:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es
    mov di, fd_cfgb
    mov si, fd_cfg_sig
    mov cx, 8
.sig:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .sig
    mov word [di], 1                ; the version
    inc di
    inc di
    mov bx, fd_cfg_keys
.k:
    mov al, [bx]
    or al, al
    jz .fin
    mov si, [bx+1]
    mov cl, [bx+3]
    test cl, FK_STR
    jz .fix
    call fd_cfg_putstr              ; an EMPTY string is omitted rather than
    jmp short .next                 ; written as a record with nothing in it -
                                    ; the absent key IS the default
.fix:
    ; ...and a fixed value is omitted when every byte of it is zero: an
    ; unset PASV address rather than four zeroes, a flag that is off
    xor ch, ch
    xor ah, ah
    push cx
    push si
.z:
    or ah, [si]
    inc si
    loop .z
    pop si
    pop cx
    or ah, ah
    jz .next
    mov [di], al
    mov [di+1], cl
    inc di
    inc di
.c:
    mov al, [si]
    mov [di], al
    inc si
    inc di
    loop .c
.next:
    add bx, FD_CFGK
    jmp short .k
.fin:
    mov byte [di], FC_END
    inc di
    mov cx, di
    sub cx, fd_cfgb
    mov si, fd_cfg_name
    mov bx, fd_cfgb
    mov di, fd_cfgip                ; in place once a full write has landed
    call od_write                   ; (a refusal is silent, as it always was)
    jmp fd_x7

; -----------------------------------------------------------------------------
; fd_about - the credits, as a MODE of the window rather than a second window
;
; A flag the painter honours, cleared by the next click anywhere. That is
; Arkanoid's shape (SPEC.md 44) and it is what keeps the panel out of the
; window manager entirely: there is no second window to own, hide, or have a
; file dialog refuse (SPEC.md 56's PlayList is the cautionary case).
; -----------------------------------------------------------------------------
fd_about:
    push si
    mov byte [fd_page], FP_ABOUT
    mov si, [fd_win]
    call fd_layout
    call fd_draw_all                ; a PAGE change is the whole content box
    pop si
    ret

; --- fd_draw_about - the panel, over the whole content box -------------------
fd_draw_about:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    call fd_clear_content
    mov di, fd_ab_l
    mov bx, [fd_oy]
    add bx, FD_PAD
.l:
    mov si, [di]
    or si, si
    jz .out
    mov cx, [fd_ox]
    add cx, FD_PAD
    mov dx, bx
    call fd_run
    add bx, FD_ROWH + 2
    add di, 2
    jmp short .l
.out:
    jmp fd_x6

; =============================================================================
; STRINGS
;
; Every reply is an RFC 959 three-digit code and a line of text. The codes are
; not decoration: a client branches on the digits and shows the text to a
; person, so both halves have to be right.
; =============================================================================
fd_ttl:     db 'FTP Server', 0
fd_name_s:  db 'Ftpd', 0
fd_m_srv    equ fd_ttl + 4          ; 'Server' - the tail of fd_ttl (shared)
fd_i_srv:   dw fd_it_run, fd_it_clr, fd_it_set, fd_it_sk
fd_it_run:  db 'Start / Stop', 0
fd_it_clr:  db 'Clear Log', 0
fd_it_set:  db 'Setup...', 0
fd_it_sk:   db 'Sockets', 0

; --- the socket dump's strings (SPEC.md 72.20) -------------------------------
fd_l_skhd:  db '-- sockets --', 0
fd_l_nosk:  db 'Sockets: the driver refused', 0
fd_l_sk     equ fd_l_bps + 2        ; 's' - the tail of fd_l_bps (shared)
fd_l_sp     equ fd_s_at + 3         ; ' ' - the tail of fd_s_at (shared)
fd_l_skl:   db ' L', 0
fd_l_skr:   db ' R', 0
fd_l_skrx:  db ' rx', 0
fd_l_skc:   db '/', 0
fd_l_sktx:  db ' tx', 0
; --- fd_sk_flds - fd_socks' word fields: label, then the offset in a record --
; The ring it holds is RXC, as its size: 0 for a listener, lean for a control
; connection, the bulk rung for a transfer (72.21).
fd_sk_flds:
    dw fd_l_skl
    db SKI_LP
    dw fd_l_skr
    db SKI_RP
    dw fd_l_skrx
    db SKI_RXN
    dw fd_l_skc
    db SKI_RXC
    dw fd_l_sktx
    db SKI_TXN
%if SKI_TXN > 127
  %error "fd_sk_flds' offsets are sign-extended with cbw"
%endif
fd_l_skf:   db ' f', 0
FD_NTS      equ 11
%if FD_NTS != TS_CLOSEW + 1     ; the driver's TS_* range is what sizes this
    %error "fd_ts_tab no longer matches the driver's TS_* range"
%endif                          ; table (netpkg.inc). A state INSERTED or
                                ; REMOVED lands here; a pure reorder renames
                                ; rows and nothing cheap catches it
fd_ts_tab:  dw fd_ts0, fd_ts1, fd_ts2, fd_ts3, fd_ts4, fd_ts5
            dw fd_ts6, fd_ts7, fd_ts8, fd_ts9, fd_ts10
fd_ts0:     db 'closed', 0
fd_ts1:     db 'listen', 0
fd_ts2:     db 'synsnt', 0
fd_ts3:     db 'synrcv', 0
fd_ts4:     db 'estab', 0
fd_ts5:     db 'finw1', 0
fd_ts6:     db 'finw2', 0
fd_ts7:     db 'closng', 0
fd_ts8:     db 'timewt', 0
fd_ts9:     db 'lastak', 0
fd_ts10:    db 'closew', 0

; --- the status line ---------------------------------------------------------
fd_s_state: dw fd_s_off, fd_s_lis, fd_s_ctl, fd_s_err
fd_s_off:   db 'Stopped', 0
fd_s_lis:   db 'Listening', 0
fd_s_ctl:   db 'Client connected', 0
fd_s_err    equ fd_l_bps + 3        ; '' - the tail of fd_l_bps (shared)
fd_s_onport equ fd_l_dport + 4      ; ' port ' - the tail of fd_l_dport (shared)
fd_s_at:    db ' at ', 0
fd_l_dport: db 'Data port ', 0
fd_l_nosock: db 'No data socket: err ', 0
fd_l_got:   db 'Got ', 0
fd_l_part:  db 'Partial: ', 0
fd_l_sent:  db 'Sent ', 0
; **THESE ARE SIZED TO FD_LOGW**, which is 44 characters. The first cut of
; this line read `Incomplete: 204800 bytes in 29s (7062 B/s) gap 12s` - FIFTY
; characters - so the field got the report with the gap sliced off at the
; window's edge, which was the one number the line existed to carry. The
; longest form now is `Partial: 1234567 in 999s 65535B/s gap 999s` at 42.
fd_l_in:    db ' in ', 0
fd_l_sec:   db 's ', 0
fd_l_bps:   db 'B/s', 0
%ifdef FTPDBG
fd_l_gap:   db ' gap ', 0
fd_l_disk:  db 'disk ', 0            ; the split line (SPEC.md 77.32), 28
fd_l_net:   db ' net ', 0            ; characters at its widest - inside
fd_l_draw:  db ' draw ', 0           ; FD_LOGW
fd_l_wait:  db 'wait ', 0            ; ...and the second one (SPEC.md 77.35),
fd_l_idle:  db ' idle ', 0           ; which names what the first one's
fd_l_wake:  db ' wake ', 0           ; leftover actually was
fd_l_dfree: db 'dfree ', 0           ; ...and the third line, which bisects
fd_l_glass: db ' glass ', 0          ; fd_wake itself (SPEC.md 77.39)
fd_l_wk:    db ' wk ', 0
fd_l_stg:   db 'stage ', 0           ; ...and the fourth (SPEC.md 77.50)
fd_l_cm:    db ' cm ', 0
fd_l_max:   db ' max ', 0
fd_l_ck:    db ' ck ', 0
fd_l_pass:  db ' pass ', 0
fd_l_gs:    db 's', 0
%endif                              ; FTPDBG: the gap suffix and the split
fd_l_prange: db 'Passive data ports 2048-2055', 0
fd_s_noaddr: db '(no address)', 0
fd_s_start  equ fd_l_ready + 14     ; 'Start' - the tail of fd_l_ready (shared)
fd_s_stop   equ fd_it_run + 8       ; 'Stop' - the tail of fd_it_run (shared)
fd_s_ro:    db 'Read Only', 0
fd_s_setup: db 'Setup', 0
fd_s_done   equ fd_r250 + 4         ; 'Done' - the tail of fd_r250 (shared)

; --- what the log says -------------------------------------------------------
fd_l_ready: db 'Ready - press Start', 0
fd_l_listen: db 'Listening on port 21', 0
fd_l_conn   equ fd_s_ctl + 0        ; 'Client connected' - the tail of fd_s_ctl (shared)
fd_l_bye:   db 'Client disconnected', 0
fd_l_stop   equ fd_s_off + 0        ; 'Stopped' - the tail of fd_s_off (shared)

; --- why it would not start --------------------------------------------------
fd_e_nodrv: db 'No network driver', 0
fd_e_nolink: db 'No network', 0
fd_e_noport: db 'Port 21 is in use', 0
fd_e_root:  db 'No such Root folder', 0
fd_e_nowork: db 'No free task - close an app and retry', 0
fd_e_lost:  db 'Link lost', 0

; --- the replies -------------------------------------------------------------
fd_r220:    db '220 os8088 FTP server ready', 0
fd_r221:    db '221 Goodbye', 0
fd_r331:    db '331 Password required', 0
fd_r230:    db '230 Logged in', 0
fd_r530:    db '530 Log in first', 0
fd_r530b:   db '530 Login incorrect', 0
fd_r200:    db '200 Ok', 0
fd_r200t:   db '200 Type set to binary', 0
fd_r215:    db '215 UNIX Type: L8', 0
fd_r211a:   db '211-Features:', 0
fd_r211b:   db ' SIZE', 0
fd_r211c:   db '211 End', 0
fd_r150:    db '150 Opening data connection', 0
fd_r226:    db '226 Transfer complete', 0
fd_r226a:   db '226 Aborted', 0
fd_r227:    db '227 Entering Passive Mode (', 0
fd_r229:    db '229 Entering Extended Passive Mode (|||', 0
fd_r229b:   db '|)', 0
fd_r250:    db '250 Done', 0
fd_r250c:   db '250 Directory changed', 0
fd_r257:    db '257 "', 0
fd_r257c:   db '" created', 0
fd_r213:    db '213 ', 0
fd_r350:    db '350 Ready for RNTO', 0
fd_r425:    db '425 Cannot open a data connection', 0
fd_r425a:   db '425 No address yet - PASV needs one, try EPSV', 0
fd_r425n:   db '425 Use PASV or PORT first', 0
fd_r452:    db '452 No buffer for a transfer on this disk', 0
fd_r500:    db '500 Line too long', 0
fd_r501:    db '501 Bad argument', 0
fd_r502:    db '502 Not implemented', 0
fd_r503:    db '503 RNFR first', 0
fd_r504:    db '504 Not supported for that parameter', 0
fd_r550:    db '550 No such file or directory', 0
fd_r550d:   db '550 No such directory', 0
fd_r550n:   db '550 Directory not empty', 0
fd_r550w:   db '550 The server is read only', 0
fd_r550e:   db '550 That name is already in use', 0
fd_r551:    db '551 Read failed', 0
fd_r552:    db '552 Write failed - disk full or protected', 0
fd_r552w:   db '552 The disk is write-protected', 0
fd_r426:    db '426 Transfer stalled - no data for 90 seconds', 0
fd_r421:    db '421 Busy - this server takes one client at a time', 0
fd_l_busy:  db 'Refused a second client (421)', 0
fd_l_took:  db 'Took over from a silent client', 0
fd_r553:    db '553 File name not allowed - 8.3 only, no spaces', 0
fd_l_stall: db 'Stalled: ', 0
fd_l_stb:   db ' bytes, sk ', 0
fd_l_stq:   db ' q ', 0
fd_r552f:   db '552 No free space on the volume', 0

; --- the listing's fixed columns ---------------------------------------------
; The permission bits are what an `ls -l` parser reads to tell a file from a
; directory, and they are the only part of the row a client acts on.
fd_ls_file: db '-rw-rw-rw-   1 os8088   os8088   ', 0
fd_ls_dir:  db 'drwxrwxrwx   1 os8088   os8088   ', 0
fd_ls_date  equ fd_ls_zero + 10     ; ' Jan  1  1980 ' - the tail of fd_ls_zero (shared)
fd_ls_zero: db '         0 Jan  1  1980 ', 0
FD_ROWMAX   equ 80                  ; the longest row fd_list_row can emit: the
                                    ; 32-byte prefix, 10 of size, 14 of date,
                                    ; 12 of name and a CRLF, with room over

; --- the Setup page ----------------------------------------------------------
fd_s_sethd:  db 'An empty field is the default', 0
fd_s_mach:   db 'Serve every drive (ignores Root)', 0
fd_s_sethelp: db 'Root:  A:/DOCS   /DOCS   or blank', 0
fd_s_f0:     db 'PASV addr', 0
fd_s_f1:     db 'Root', 0
fd_s_f2:     db 'User', 0
fd_s_f3:     db 'Password', 0

fd_ftab:
    dw fd_s_f0, fd_pasvs, FD_IPMAX
    dw fd_s_f1, fd_roots, FD_ROOTMAX
    dw fd_s_f2, fd_users, FD_USERMAX
    dw fd_s_f3, fd_passs, FD_USERMAX

; --- the About panel ---------------------------------------------------------
; WHAT IT IS AND WHO WROTE IT, and nothing about what it is DOING. The served
; folder and who can reach it are CONFIGURED (SPEC.md 77), so a card that
; states either is a help screen with a stale answer in it - and this is an
; About box.
fd_ab_l:    dw fd_ab1, fd_ab2, fd_ab3, fd_ab4, fd_ab5, 0
fd_ab1:     db 'FTP Server for os8088', 0
fd_ab2      equ fd_l_bps + 3        ; '' - the tail of fd_l_bps (shared)
fd_ab3:     db 'RFC 959, one client at a time.', 0
fd_ab4      equ fd_l_bps + 3        ; '' - the tail of fd_l_bps (shared)
fd_ab5:     db 'Contributed by Elendilon', 0

    OS88_MENUSET fd_menus, fd_name_s, fd_oncmd
        OS88_MENU fd_m_srv, fd_i_srv, 4
    OS88_MENUSET_END fd_menus

fd_tpl:
    dw 40, 40, FD_W, FD_H
    dw fd_ttl, fd_cls
; its CLASS (SPEC.md 11.104): every handler, and the flags it is born with
; EVERY control here fires on the RELEASE (SPEC.md 13.7) and FOLLOWS the
; pointer between the edges (13.8.2) - kern_small dispatches no drag, which
; leaves the static down state that section asks for; the close is the last
; chance to write the settings out (77.17). WF_1BPP: two colours for good,
; and fd_promise answers the SAVEU half per tick
    OS88_CLASS fd_cls, WF_1BPP, PAINT, fd_paint, ONKEY, fd_onkey, \
               ONCLICK, fd_onclick, ABOUT, fd_about, ONWAKE, fd_wake, \
               ONCLOSE, fd_onclose, ONMOUSEUP, fd_onup, ONDRAG, fd_ondrag

%define OS88UI_NOGEST           ; presses routed by hand: no gesture install (SPEC.md 20.5.1.3.4)
%define OS88UI_NOGRADIO       ; check boxes only: no radio ring/dot (SPEC.md 13.15.3)
%define OS88UI_1BPP             ; OSAPI_SAVEU_1BPP: a greyed caption keeps its ink (SPEC.md 13.8.11)
%include "os88ui.inc"
%define OS88LINE_NOEDIT         ; nothing here calls os88line_edit (SPEC.md 83.1.2)
%include "os88line.inc"             ; the Setup page's address field. AFTER
                                    ; os88ui.inc, which it needs the UI_*
                                    ; macros from (its own header says so)
%include "os88sock.inc"             ; net_find (SPEC.md 72, SPEC.md 20.11.1)

    OS88_BSS FD_BSS
    OS88_IMAGE_END

; --- loader-zeroed bss (SPEC.md 21 step 5) -----------------------------------
; **TWO TESTS READ THIS BLOCK BY NUMBER**: tests/ftpd.py's FD_ST_OFF and
; FD_PAGE_OFF, and tests/ftpdpix.py's twelve bytes from fd_st - move fd_st,
; fd_page or anything between fd_st and fd_lognext and move them too.
fd_win      equ os88_image_end + 0   ; word
fd_ox       equ os88_image_end + 2   ; word
fd_oy       equ os88_image_end + 4   ; word
fd_cw       equ os88_image_end + 6   ; word
fd_ch       equ os88_image_end + 8   ; word
fd_leny     equ os88_image_end + 10  ; word: the log's first pen y, banked
fd_chunk    equ os88_image_end + 16  ; word: the cluster-rounded commit size
fd_sfill    equ os88_image_end + 18  ; word: bytes in the stage
fd_sout     equ os88_image_end + 20  ; word: ...and how many have been sent
fd_clen     equ os88_image_end + 22  ; word: bytes in the control buffer
fd_lend     equ os88_image_end + 24  ; word: where its first line ends
fd_arglen   equ os88_image_end + 26  ; word
fd_dport    equ os88_image_end + 28  ; word
fd_lord     equ os88_image_end + 30  ; word: the listing's next ordinal
fd_foff     equ os88_image_end + 32  ; dword: the read offset
fd_bclus    equ os88_image_end + 36  ; word: the banked directory
fd_pathp    equ os88_image_end + 38  ; word: which string fd_split is walking
fd_utmp     equ os88_image_end + 12  ; word: the folder a descent is leaving
                                     ; (the two words fd_sseg/fd_ssz freed
                                     ; when the stage moved into bss)
fd_bdepth   equ os88_image_end + 14  ; byte: the banked depth
fd_cdepth   equ os88_image_end + 15  ; byte: how deep the session has walked
fd_msg      equ os88_image_end + 40  ; word: -> why it will not start
fd_st       equ os88_image_end + 42  ; byte: FD_*
fd_xf       equ os88_image_end + 43  ; byte: FX_* - WHAT is moving
fd_dmode    equ os88_image_end + 65  ; byte: DM_* - HOW the data connection
                                     ; is made. A SEPARATE BYTE, and the
                                     ; comment by DM_NONE says what sharing
                                     ; one cost
fd_req      equ os88_image_end + 44  ; byte: FR_* - **THE HANDSHAKE**
fd_spawned  equ os88_image_end + 45  ; byte
fd_lhnd     equ os88_image_end + 46  ; byte: the port-21 listener
fd_chnd     equ os88_image_end + 47  ; byte: the control connection
fd_dlhnd    equ os88_image_end + 48  ; byte: the passive listener
fd_dhnd     equ os88_image_end + 49  ; byte: the data connection
fd_auth     equ os88_image_end + 50  ; byte: PASS has been seen
fd_ro       equ os88_image_end + 51  ; byte: the Read Only box
fd_dirty    equ os88_image_end + 52  ; byte: FDD_* - what on the face is
                                     ; behind the glass
fd_lognext  equ os88_image_end + 53  ; byte: the ring's write slot
fd_lstyle   equ os88_image_end + 54  ; byte: 0 = LIST, 1 = NLST
fd_lmore    equ os88_image_end + 55  ; byte: there is more to come (2 = last)
fd_created  equ os88_image_end + 56  ; byte: STOR has made the file
fd_banked   equ os88_image_end + 57  ; byte: fd_split moved us
fd_bdrv     equ os88_image_end + 58  ; byte: ...and the drive it moved from
fd_spc      equ os88_image_end + 59  ; byte: sectors per cluster, banked
fd_havern   equ os88_image_end + 60  ; byte: RNFR has been accepted
fd_pasvn    equ os88_image_end + 61  ; byte: the rotating passive port
fd_page     equ os88_image_end + 62  ; byte: FP_* - which face is drawn
fd_pfoc     equ os88_image_end + 63  ; byte: the Setup field has the caret
fd_lfail    equ os88_image_end + 64  ; byte: this LIST's folder is not there,
                                     ; so its end is a 550 (SPEC.md 77.25.1)
fd_lsdir    equ os88_image_end + 70  ; byte: LIST/NLST carried a path, banked
                                     ; in fd_xname with a '/' appended - each
                                     ; fd_do_list pass walks it (SPEC.md 77.16)
fd_down     equ os88_image_end + 66  ; word: WHICH CONTROL IS DRAWN PRESSED,
                                     ; as bfind's index+1 on the page that is
                                     ; up, 0 = none. The PAINTER reads it, so
                                     ; a W_PAINT arriving mid-gesture draws
                                     ; the control the way it actually is
                                     ; (SPEC.md 13.8.2's first consequence)
fd_dnb      equ os88_image_end + 68  ; word: what os88ui_bfind answered last
                                     ; time fd_ondrag ran - the drag handler
                                     ; redraws ONLY on a change, and this is
                                     ; what "a change" is measured against
                                     ; (SPEC.md 13.8.2's third consequence)
fd_verb     equ os88_image_end + 71  ; 4, space padded
fd_pf       equ os88_image_end + 75  ; 6 bytes: PORT's fields (12 laid out:
                                     ; they were words)
fd_ip       equ os88_image_end + 87  ; 4: our own address
fd_fbuf     equ os88_image_end + 91  ; OSAPI_FIND_SZ
fd_sline    equ fd_fbuf + OSAPI_FIND_SZ         ; FD_LOGW + 1
fd_ipstr    equ fd_sline + FD_LOGW + 1          ; 16
fd_tmp      equ fd_ipstr + 16                   ; FD_LOGW + 1
fd_log_b    equ fd_tmp + FD_LOGW + 1            ; FD_LOGSZ
fd_ctlb     equ fd_log_b + FD_LOGSZ             ; FD_CTL
fd_outb     equ fd_ctlb + FD_CTL                ; FD_OUT
fd_outb2    equ fd_outb + FD_OUT                ; FD_OUT: a composed reply
fd_arg      equ fd_outb2 + FD_OUT               ; FD_PATHMAX
fd_xname    equ fd_arg + FD_PATHMAX             ; FD_PATHMAX: the transfer's
fd_path     equ fd_xname + FD_PATHMAX           ; FD_PATHMAX: what PWD prints
fd_rnfrom   equ fd_path + FD_PATHMAX            ; FD_PATHMAX
fd_leaf     equ fd_rnfrom + FD_PATHMAX          ; FD_PATHMAX
fd_comp     equ fd_leaf + FD_PATHMAX            ; FD_NAMEMAX
fd_dhost    equ fd_comp + FD_NAMEMAX            ; 20: PORT's dotted quad
fd_cstack   equ fd_dhost + 20                   ; FD_CDMAX words: the clusters
                                     ; a CWD descended through, so CDUP has
                                     ; somewhere to go back to
fd_pasv     equ fd_cstack + FD_CDMAX*2          ; 4: the PASV override, wire
                                     ; order. All zero = unset, use our own
fd_pasvs    equ fd_pasv + 4                     ; FD_IPMAX: ...as typed
fd_roots    equ fd_pasvs + FD_IPMAX             ; FD_ROOTMAX: the folder to
                                     ; serve, as a PATH and never as a cluster
                                     ; - a cached cluster plus a swapped disk
                                     ; is somebody else's folder (SPEC.md 19.9)
fd_users    equ fd_roots + FD_ROOTMAX           ; FD_USERMAX: empty = anyone
fd_passs    equ fd_users + FD_USERMAX           ; FD_USERMAX
fd_userin   equ fd_passs + FD_USERMAX           ; FD_USERMAX: what THIS client
                                     ; sent, banked across USER -> PASS
fd_lines    equ fd_userin + FD_USERMAX          ; FD_FN * OS88LINE_SZ
fd_mach     equ fd_lines + FD_FN*OS88LINE_SZ    ; byte: serve every drive
fd_mlevel   equ fd_mach + 1                     ; byte: the session is AT the
                                     ; machine level, above any volume
fd_rrclus   equ fd_mlevel + 1                   ; word: where fd_root_resolve
fd_rrdrv    equ fd_rrclus + 2                   ; byte: ...started, so a root
                                     ; that will not walk goes back there
fd_rowed    equ fd_rrdrv + 1                    ; byte: a session has begun and
                                     ; owes a walk back to the root
fd_bmlevel  equ fd_rowed + 1                    ; byte: ...banked with the
                                     ; folder, because a temporary descent out
                                     ; of the machine root has to come back up
fd_rdrv     equ fd_bmlevel + 1                  ; byte: the resolved root...
fd_rclus    equ fd_rdrv + 1                     ; word: ...as (drive, cluster)
fd_cfgb     equ fd_rclus + 2                    ; FD_CFGSZ: FTPD.CFG, whole
; -----------------------------------------------------------------------------
; fd_cfgb IS A SCRATCH, AND THREE OTHER BUFFERS LIVE IN IT
;
; Nothing in it outlives the call that filled it: fd_cfg_load reads and parses
; it at entry, fd_cfg_save composes and writes it whole, and neither keeps a
; byte for next time (the in-place stamp is fd_cfgip, beside it). Three more
; buffers have exactly that shape, and every one of the five is the UI TASK's
; alone - fd_wake, fd_oncmd, fd_onclose and fd_setup_commit are callbacks, the
; UI task runs one at a time, and none of the five calls another's owner:
;
;   fd_rnto_l  RNTO's target leaf, filled and handed to OSAPI_FILE_RENAME
;              inside one fd_do_rnto (fd_wake)
;   fd_path2   CWD's banked path, filled by fd_pbank and read back by
;              fd_punbank inside one fd_do_cwd (fd_wake)
;   fd_skbuf   the NETV_SKTAB snapshot, filled and lettered inside one
;              fd_socks (fd_oncmd) - and fd_skrow, the row it letters, just
;              past it in the same buffer
;
; The WORKER never names any of them. 368 bytes of every instance's region.
; -----------------------------------------------------------------------------
fd_rnto_l   equ fd_cfgb                         ; FD_PATHMAX, in fd_cfgb
fd_path2    equ fd_cfgb                         ; FD_PATHMAX, in fd_cfgb
%if FD_PATHMAX > FD_CFGSZ
  %error "ftpd: fd_rnto_l and fd_path2 no longer fit inside fd_cfgb"
%endif
fd_cfgip    equ fd_cfgb + FD_CFGSZ              ; byte: os88data.inc's in-place
                                     ; stamp for FTPD.CFG (0 at load)
fd_cfgn     equ fd_cfgip + 1                    ; word: bytes read
fd_wtok     equ fd_cfgn + 2                     ; word: STOR's WRITE_SEQ token
                                     ; (SPEC.md 77.49), PLAIN: every chunk
                                     ; committed, as APPEND's were
fd_noseq    equ fd_wtok + 2                    ; byte: the kernel has no
                                     ; WRITE_SEQ (kern_small): APPEND instead
fd_ckn      equ fd_noseq + 1                    ; byte: chunks held since the
                                     ; last checkpoint (SPEC.md 77.50)
fd_ckpn     equ fd_ckn + 1                      ; byte: ...and how many make one
fd_bigseg   equ fd_ckpn + 1                     ; word: STOR's 32KB stage, 0 =
                                     ; none (the claim refused: 77.50.3)
fd_wstg     equ fd_bigseg + 2                   ; word: STOR's stage in bytes
; -----------------------------------------------------------------------------
; THE TWO RECT TABLES - CONTIGUOUS, because os88ui_bfind strides an array
;
; One table per page, three 4-word rects each, laid out in the order
; FD_R_* names. They are separate rather than one table rebuilt per page so
; that no ORDER of layout calls can leave a stale rect behind: fd_onclick
; runs fd_layout unconditionally, and a shared table would have the log
; page's coordinates land on top of the Setup page's between that call and
; fd_setup_rects.
;
; A control that is not in a table is one that does NOT fire on the release:
; the four Setup fields keep the press, because focusing a field is
; SELECTING and SPEC.md 13.8.8 keeps the press for exactly that.
; -----------------------------------------------------------------------------
fd_rcur     equ fd_wstg + 2                     ; FSEQ_SIZE: RETR's READ_SEQ
                                     ; cursor (SPEC.md 18.4.8.1)
fd_rects    equ fd_rcur + FSEQ_SIZE              ; 24: the LOG page's three
fd_btn      equ fd_rects + 0                    ; ...Start/Stop
fd_rob      equ fd_rects + 8                    ; ...the Read Only box
fd_setb     equ fd_rects + 16                   ; ...and Setup
fd_srects   equ fd_rects + 24                   ; 24: the SETUP page's three
fd_done     equ fd_srects + 0                   ; ...Done, in Start's corner
fd_rchk     equ fd_srects + 8                   ; ...the Read Only tick - the
                                     ; same SETTING fd_rob shows, drawn twice
                                     ; because it is reachable from two pages
fd_mchk     equ fd_srects + 16                  ; ...and Serve every drive
fd_cdirty   equ fd_srects + 24                  ; byte: a setting changed and
                                     ; the file owes a write (SPEC.md 77.17)
fd_lognew   equ fd_cdirty + 1                   ; byte: rows appended since the
                                     ; glass last agreed with the ring
fd_scrn     equ fd_lognew + 1                   ; word: ...as rows, banked
fd_scry     equ fd_scrn + 2                     ; word: ...and as pixels
fd_xbytes   equ fd_scry + 2                     ; 32-bit: bytes this transfer
                                     ; has actually MOVED, for the stall log
fd_xlast    equ fd_xbytes + 4                   ; word: the low half of the above
                                     ; as it stood at the TOP of this worker
                                     ; pass - the whole of "did that pass move
                                     ; anything", which is what decides between
                                     ; a yield and a tick (SPEC.md 77.34)
fd_stg2     equ fd_xlast + 2                    ; word: the second stage's SEGMENT
                                     ; (SPEC.md 77.41), 0 = this machine had no
                                     ; room and the server runs on one stage
fd_sfb      equ fd_stg2 + 2                     ; byte: which stage the WORKER is
                                     ; filling (SPEC.md 77.41)
fd_scb      equ fd_sfb + 1                      ; byte: ...and which one it has
                                     ; handed to the UI task
fd_scnt     equ fd_stg2 + 4*FD_STG2                     ; word: how many bytes are in
                                     ; that one. NOT fd_sfill - the worker has
                                     ; already reset that and moved on, which
                                     ; is the entire point
fd_nwake    equ fd_scnt + 2                     ; 32-bit: fd_wake CALLS this
                                     ; transfer - the worker kicks on every
                                     ; waiting pass, so `wake` over an unknown
                                     ; count is a total and not a cost
fd_npass    equ fd_nwake + 4                    ; 32-bit: worker passes this
                                     ; transfer. A pass count and `step` give a
                                     ; cost PER pass, which is the difference
                                     ; between cheap-and-often and dear-and-rare
                                     ; and is not recoverable from either alone
fd_rjhnd    equ fd_nwake + 8*FD_DBG                     ; byte: the second client's
                                     ; handle. Ours is NOT banked beside it -
                                     ; fd_reply_h takes the socket in AL
fd_cidle    equ fd_rjhnd + 1                    ; word: the tick the control
                                     ; connection last said anything
fd_tlast    equ fd_cidle + 2                    ; word: the tick a byte last
                                     ; crossed, for the gap
fd_gapmax   equ fd_tlast + 2                    ; word: ...and the longest hole
fd_ncmt     equ fd_gapmax + 2                   ; word: how many commits
                                     ; (fd_do_write calls) this transfer...
fd_nck      equ fd_ncmt + 2                     ; word: ...and checkpoints
fd_t0s      equ fd_nck + 2                      ; FT_N dwords: each stage's
fd_tms      equ fd_t0s + FT_N * 4               ; open bracket, and the total
                                     ; it accumulates into. CONTIGUOUS and in
                                     ; that order - fd_tzero clears both with
                                     ; one rep stosb of FT_N * 8
fd_dverb    equ fd_tlast + FD_DBG*(8 + FT_N*8)               ; byte: NETV_CLOSE or NETV_ABORT
fd_t0       equ fd_dverb + 2                    ; word: the tick a transfer
                                     ; STARTED, for the rate line
fd_wdog     equ fd_t0 + 2                       ; word: the tick the transfer
                                     ; last MOVED A BYTE (SPEC.md 77.19)
fd_wprog    equ fd_wdog + 2                     ; word: how far it had got when
                                     ; that was stamped, so "moved" is measured
                                     ; and not assumed
; -----------------------------------------------------------------------------
; fd_stage - FD_STGSZ bytes, and the ONE buffer here that int 13h touches
;
; IN OUR OWN SEGMENT, for the reason FD_STGSZ's own comment gives: the package
; door hands a driver the CALLER's segment in ES, so a socket buffer anywhere
; else is unreachable.
;
; **AND 512-ALIGNED, WHICH IT WAS NOT** (SPEC.md 2.4, 77.31). This landed at
; offset 0x4233 - fifty-one bytes into a sector - and a region base is a whole
; number of KB, so its LINEAR address was 51 mod 512 too. int 13h moves a
; sector and does not stop that sector straddling a 64KB physical page; only
; starting 512-aligned does. dsk_runcap caps a run at the page, but from an
; unaligned base the page boundary does not fall on a sector edge, so the run
; before it stops short and the next transfer is the one sector that crosses -
; which is the case its own `mov ax, 1` is commented as "only reachable from a
; base that is not 512-aligned, which SPEC.md 2.4 forbids".
;
; It was harmless until the socket rings became a 37KB heap claim (SPEC.md
; 72.13): that moved every region above it, and where in a 64KB page this
; buffer lands is what decides whether an 8KB write crosses one. The field
; found it by asking exactly that question.
;
; The `& ~511` is the fix and the `%error` below is the guard: a scalar added
; anywhere above moves this offset, and nothing else in the package would
; notice.
; -----------------------------------------------------------------------------
fd_skn      equ fd_wprog + 2                    ; byte: how many socket records
                                     ; the last NETV_SKTAB actually gave us -
                                     ; the DRIVER decides, not NET_SOCKS here,
                                     ; so a package built against a smaller
                                     ; table still reads whole records
fd_xtick    equ fd_skn + 1                      ; word: the tick a worker pass
                                     ; last moved bytes - how long a STOR
                                     ; keeps polling a quiet wire (SPEC.md
                                     ; 77.55)
FD_SKBSZ    equ NET_SOCKS * SKI_SZ
fd_skbuf    equ fd_cfgb                         ; FD_SKBSZ, in fd_cfgb (above)
fd_skrow    equ fd_skbuf + FD_SKBSZ             ; FD_LOGW + 1: ...and the row
                                     ; lettered from it, which is fd_socks'
                                     ; alone for the same reason
%if FD_SKBSZ + FD_LOGW + 1 > FD_CFGSZ
  %error "ftpd: the socket snapshot and its row no longer fit inside fd_cfgb"
%endif                      ; the snapshot itself (72.20)

FD_SOFF     equ ((fd_xtick + 2 - $$) + 511) & ~511
fd_stage    equ $$ + FD_SOFF     ; ...and the rounding is done on the offset
                                 ; from the section base, because that is the
                                 ; only form of it NASM will let `&` touch
%if (FD_SOFF & 511) != 0
  %error "ftpd: fd_stage must be 512-aligned - int 13h reads it (SPEC.md 2.4)"
%endif
%if fd_cdirty < fd_srects + FD_NR*8
  %error "ftpd: fd_cdirty overlaps the Setup rect table - os88ui_bfind strides it"
%endif
FD_BSS      equ fd_stage + FD_STGSZ - os88_image_end
