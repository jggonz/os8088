; =============================================================================
; os8088 - apps/wiregames/wgproto.inc
;
; WIREGAMES' NUMBERS (SPEC.md 155.3-155.7): the datagrams' offsets, the
; periods, and the layout of every table one file of this package keeps and
; another reads. Equates and one macro: it emits nothing and is included above
; the header. tools/wgproto.py holds the same numbers for the PC's server and
; the tests.
;
; **FROZEN WITH SPEC.md 155.12.** wgserv.inc, wgclient.inc, wglaunch.inc and
; wgui.inc are separate stories against what is here.
; =============================================================================

WG_PORT     equ 30155           ; the lobby's, the server's and the games'
WG_MAGIC    equ 0xB7            ; +0 of a lobby datagram, and of no game frame
WG_MAGICW   equ 0x47B7          ; ...+0 and +1 as a word
WG_VERSION  equ 1
WG_DMAX     equ 64              ; the longest datagram (72.24's queue slot)
WG_REV      equ 1               ; the link revision of every game (155.3)

; --- periods, in ticks of 1/18.2 s (155.4, 155.5) ----------------------------
WG_BEAT     equ 18              ; the beacon, and the client's repeats
WG_SEEK     equ 91              ; a broadcast SEEK while nothing is heard
WG_GONE     equ 273             ; silence that empties a seat
WG_GOMAX    equ 364             ; the longest STARTING
WG_ARMED    equ 1092            ; ARMED without a GO
WG_CLOSING  equ 54              ; a closed room's slot is kept
WG_SEATGAP  equ 9               ; one SEAT a member in this many
WG_MINUTE   equ 1092
WG_LONG     equ 240             ; minutes: a PLAYING room nobody is heard from
WG_SPARE    equ 30              ; minutes: ...when its slot is wanted
WG_STALL    equ 36              ; the most that passes between two looks at the
                                ; clock: a machine held up times nobody out

WG_ROOMS    equ 8               ; the rooms this server can hold
WG_LROOMS   equ 16              ; a slot number the client takes is below this
WG_ROWS     equ 16              ; the rooms the client can list...
WG_SRVS     equ 4               ; ...from this many servers

; --- the types (155.3) ---------------------------------------------------------
WGT_SEEK    equ 1               ; client to server...
WGT_MAKE    equ 2
WGT_JOIN    equ 3
WGT_STAY    equ 4
WGT_START   equ 5
WGT_LEAVE   equ 6
WGT_GOT     equ 7
WGT_HERE    equ 16              ; ...and server to client
WGT_LIST    equ 17
WGT_SEAT    equ 18
WGT_NO      equ 19
WGT_GO      equ 20
WGT_RUN     equ 21
WGT_TOCL    equ 16              ; a type from here up is the client's

; --- the header, and where each body's fields lie ------------------------------
D_MAGIC     equ 0
D_VER       equ 2
D_TYPE      equ 3
D_SID       equ 4               ; (w)
D_W         equ 6               ; (w) by type: rid, live mask, page and flags
D_BODY      equ 8
D_KEY       equ 8               ; 4: in every type but SEEK, HERE, LIST, SEAT

SEEK_PAGE   equ 6
SEEK_FLAGS  equ 7               ; bit 0: answer by unicast
MAKE_GAME   equ 6
MAKE_REV    equ 7
MAKE_NICK   equ 12              ; 8
MAKE_NAME   equ 20              ; 12
MAKE_SEATS  equ 32
JOIN_NICK   equ 12              ; 8
JOIN_GAME   equ 20
JOIN_REV    equ 21
STAY_FLAGS  equ 12              ; bit 0: ready
STAY_GEN    equ 13
START_GEN   equ 12
GOT_RESULT  equ 12
GOT_TAG     equ 14              ; (w)
HERE_NAME   equ 8               ; 12
HERE_ROOMS  equ 20
HERE_MOST   equ 21
HERE_FLAGS  equ 22              ; bit 0 takes MAKE, bit 1 may relay
HERE_PAGES  equ 23
LIST_REC    equ 8               ; two of ROW_SIZE
SEAT_STATE  equ 8
SEAT_GAME   equ 9
SEAT_SEATS  equ 10
SEAT_YOU    equ 11
SEAT_NAME   equ 12              ; 12
SEAT_MEMB   equ 24              ; four of 9: the nick (8), then M_*
SEAT_MSZ    equ 9
SEAT_MST    equ 8
SEAT_GEN    equ 60
SEAT_REASON equ 61
SEAT_KEY2   equ 62              ; (w) the key's first two bytes
NO_REASON   equ 12
NO_WHAT     equ 13              ; the type refused, 0 = out of the room
GO_TAG      equ 12              ; (w)
GO_SEAT     equ 14
GO_N        equ 15
GO_GAME     equ 16
GO_FLAGS    equ 17              ; bit 0 listen, bit 1 relayed
GO_ADDR     equ 18              ; 6
GO_GEN      equ 24
RUN_TAG     equ 12              ; (w)

; --- states ----------------------------------------------------------------------
RS_OPEN     equ 0               ; a room's, as the wire has it
RS_START    equ 1
RS_PLAY     equ 2
RS_CLOSING  equ 3               ; (the server's own, never on the wire)
M_EMPTY     equ 0               ; a member's
M_HERE      equ 1
M_READY     equ 2
M_PLAY      equ 3

; --- reasons (155.3) ---------------------------------------------------------------
R_NOROOM    equ 1
R_FULL      equ 2
R_STARTED   equ 3
R_REVISION  equ 4
R_SLOTS     equ 5
R_CLOSED    equ 6
R_MAKERLEFT equ 7
R_TOOFEW    equ 8
R_NOTREADY  equ 9
R_NOFILE    equ 10
R_NOANSWER  equ 11
R_SILENT    equ 12
R_RESTART   equ 13
R_STOPPED   equ 14
R_FAR       equ 15
R_NOTMAKER  equ 16
R_NOGAME    equ 17
R_MAX       equ 17
R_NOREPLY   equ 0x80            ; the client's own: nobody answered

WG_GAMES    equ 5               ; ids 1..5
WG_NICKN    equ 8
WG_NAMEN    equ 12
WG_ARENA    equ 3               ; the game that seats more than two

; --- a room in the client's list (cl_rows): LIST's own record, but for +7 ----
ROW_RID     equ 0               ; (w)
ROW_GAME    equ 2
ROW_REV     equ 3
ROW_TAKEN   equ 4
ROW_SEATS   equ 5
ROW_STATE   equ 6               ; RS_*
ROW_SRV     equ 7               ; which of cl_srv it is on (reserved on the wire)
ROW_NAME    equ 8               ; 12
ROW_NICK    equ 20              ; 8: its maker
ROW_SIZE    equ 28

; --- a server the client has heard (cl_srv) ------------------------------------
SRV_ADDR    equ 0               ; 6
SRV_SID     equ 6               ; (w) 0: no server here
SRV_HEARD   equ 8               ; (w) the tick
SRV_MASK    equ 10              ; (w) its live mask
SRV_NAME    equ 12              ; 12
SRV_FLAGS   equ 24              ; HERE_FLAGS
SRV_PAGES   equ 25
SRV_SIZE    equ 26

; --- cl_state (155.5) ------------------------------------------------------------
CLS_BROWSE  equ 0
CLS_ASKING  equ 1
CLS_ROOM    equ 2
CLS_ARMED   equ 3
CLS_AWAY    equ 4

; --- [wg_dirty]: what the next ui_update has to look at --------------------------
WGD_LIST    equ 1               ; cl_rows, cl_srv, the selection
WGD_ROOM    equ 2               ; cl_seat, cl_state
WGD_STAT    equ 4               ; the status lines, the buttons, the menus
WGD_ALL     equ 7

; --- what wl_find answers (155.7) ----------------------------------------------
WLE_NOGAME  equ 1               ; not on any disk: Locate... is offered
WLE_LONG    equ 2               ; its path does not fit beside a ticket
WLE_NOFILE  equ 3               ; found, and the start file cannot be written
WL_DIRN     equ 24              ; a folder's path in wl_dir, its NUL included
WG_TICKETN  equ 20              ; a ticket's characters

; -----------------------------------------------------------------------------
; WGV name, bytes - one field of this package's zeroed bss, after the last.
; Each file declares its own beside its code; wiregames.asm gives the total to
; OS88_BSS. (A running TEXT offset, WireChat's WCV: half the sizes are equates)
; -----------------------------------------------------------------------------
%xdefine WGB 0
%macro WGV 2
%1 equ os88_image_end + WGB
%xdefine WGB (WGB + (%2))
%endmacro
