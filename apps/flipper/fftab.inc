; =============================================================================
; os8088 - apps/flipper/fftab.inc - A TABLE'S OWN CODE, and how it and the engine
; meet (FLIPPER-SPEC 84, 85). Included by the engine, by every table's code and by
; the spine, whose ffload.inc links one.
;
; THE PACKAGE KNOWS NO TABLE. A table's file carries its code: one chunk
; (FFC_CODE), an image that is put into the ENGINE'S SEGMENT behind the engine
; and linked there when the table is launched. So a call either way is a near
; call, and a word either has is a word of one data segment.
;
;   A TABLE TO THE ENGINE  by the engine's own names. tools/fftlink.py finds
;       every place in the image that holds one (it assembles the table three times, the
;       names moved, and compares) and writes it down as the NUMBER of the name
;       in ffexp.inc; the spine's linker (ffload.inc) puts this engine's address there. An
;       engine may move anything. What it may not do is give a number another
;       meaning: THE LIST IS APPEND-ONLY, and a name goes out of use by staying.
;   THE ENGINE TO A TABLE  by the near pointers in the image's head, FFTH_*, which
;       the engine keeps a copy of ([ffth]). They too are only added to.
; =============================================================================
FF_IFACE    equ 2               ; the interface. Another number: a launch is
                                ; refused with a sentence. It moves when an old
                                ; table can no longer run, not when a name or a
                                ; hook is added

; --- the image's head: words ------------------------------------------------------
FFTH_IFACE   equ 0               ; FF_IFACE
FFTH_NEXP    equ 2               ; exports the table was built against: more than
                                ; this engine has is a newer engine's table
FFTH_LEN     equ 4               ; bytes of the image that are in the file...
FFTH_BSS     equ 6               ; ...and of zeros behind it
FFTH_NFL     equ 8               ; flippers (FFE_NFLMAX at most)
FFTH_FFQ     equ 10              ; FFQ_SIZE, FFO_SIZE: what it has of the two
FFTH_FFO     equ 12
FFTH_REGO    equ 14              ; where the regions grid is in FFL_MAP1's segment
FFTH_EVLAST  equ 16              ; its last event's number
FFTH_NTAB    equ 18              ; the flippers' faces' normals: 8 bytes a place, in
FFTH_NTSZ    equ 20              ; the table's room, and their bytes
FFTH_Z0      equ 22              ; its model's state, zeroed by a new game: where,
FFTH_ZN      equ 24              ; and its bytes
; the hooks: near procs. DS the engine's, nothing kept but DS and SP unless said
FFTH_INIT    equ 26              ; FFE_INIT's end: SI = this card's FFC_FLIP
FFTH_SETUP   equ 28              ; ffp_setup's end: what its step reads made ready
FFTH_RESET   equ 30              ; a new game: the state is all 0
FFTH_STEP    equ 32              ; ONE STEP of the model, AL = the inputs (FFI_*)
FFTH_CELL    equ 34              ; a cell of the map that is free, SI, DI its column
                                ; and row: AL = what the table has there, ZF of it
FFTH_DROPQ   equ 36              ; AL = a drop target: ZF = 1, it is down. Keeps AX
FFTH_DROPDN  equ 38              ; AL = one, struck: it goes down. Keeps AX
FFTH_NEWGAME equ 40              ; the frame's half of a new game
FFTH_PROPS   equ 42              ; an image: every pose that is due (ffe_due)
FFTH_RIDE    equ 44              ; an image, after the camera: the ball's line
FFTH_WHERE   equ 46              ; -> [ffe_hide], SI = the place the ball is drawn at
FFTH_EVENT   equ 48              ; an event, AH its code and AL its argument, after its
                                ; sound, words, clip and song: what it strikes
FFTH_FLIPDN  equ 50              ; a flipper's key went down: BX = 2 x FFSO_*
FFTH_SFX     equ 52              ; ...and before: DX = the code's effect and priority,
                                ; which its argument may change. Keeps AX, SI
FFTH_HELD    equ 54              ; -> CL = 1: no ball moves; 2: one does, but a clip
                                ; may play (a bus that will not let go of it)
; the displays (ffdisp.inc): FFTH_WORDS 0 = no words yet, and none of these asked
FFTH_WORDS   equ 56              ; -> AL = what to shoot: its place in the text
FFTH_FIGS    equ 58              ; -> DX = every figure the words may show, in one
FFTH_FIG     equ 60              ; AH, AL = a figure's code (FFWC_*, not a second's,
                                ; the best score's, the score's) -> AL = its
                                ; digit, or from FFWC_NUM DX:AX
FFTH_PAGEQ   equ 62              ; -> CF = 1: a page of its own is up, AX = 0400h and
                                ; DX its signature; AH = 6, THE WHOLE DISPLAY is
                                ; the table's (FLIPPER-SPEC 86): none of the
                                ; engine's lines are sent
FFTH_PAGE    equ 64              ; that page's picture sent (or its rows dark); for
                                ; AH = 6, every image: what it wants of its page
                                ; drawn and sent, out of [ffe_dleft]
                                ; PIT counts -> AL = 0: nothing of it waits. Asked
                                ; again before the sync when something does
FFTH_CLIPQ   equ 66              ; a clip shows: CF = 1, it ends now; else ZF = 1, its
                                ; last frame stays when it is past it
FFTH_SECS    equ 68              ; -> AX = the seconds a mode has left (0: none runs)
FFTH_CLIPPL  equ 70              ; its camera: CF = 0, [ffe_ctp] the lines to be in view
                                ; and [ffe_ctn] 2 for each; 1, the ordinary camera.
                                ; Keeps BX, DI
FFTH_MUSWANT equ 72              ; a frame: [ffe_mus], the song the state wants
; attract (ffattr.inc), asked when the file has a show (FFC_ATTRACT)
FFTH_ABEGIN  equ 74              ; it begins: the props to rest
FFTH_ALAMP   equ 76              ; lamp BX asked lit (AL = 1) or dark
FFTH_ATARGET equ 78              ; -> AX = the table's line it leaves for. Keeps BX, SI
; and two words
FFTH_CLIPS   equ 80              ; its clips: a byte, how many; a byte, the one that
                                ; may WAIT for the ball to stop (0FFh none); then
                                ; a byte each, its rank when two are asked for
FFTH_STAT    equ 82              ; the status page's place in the text (FFTH_WORDS)
; ...and for a table that draws its displays itself (FFTH_PAGEQ's AH = 6)
FFTH_ASK     equ 84              ; 0, or a step's events are done: -> AL = the clip
                                ; they ask for, 0FFh none; the events are not
                                ; looked up in the words then (FFW_EV)
FFTH_SIZE    equ 86
