; =============================================================================
; os8088 - apps/flipper/fftab.inc - A TABLE'S OWN CODE, and how it and the engine
; meet (FLIPPER-SPEC 84, 85). Included by the engine, by every table's code and by
; the load module.
;
; THE PACKAGE KNOWS NO TABLE. A table's file carries its code: one chunk
; (FFC_CODE), an image that is put into the ENGINE'S SEGMENT behind the engine
; and linked there when the table is launched. So a call either way is a near
; call, and a word either has is a word of one data segment.
;
;   A TABLE TO THE ENGINE  by the engine's own names. tools/fftlink.py finds
;       every place in the image that holds one (it assembles the table twice, the
;       names moved, and compares) and writes it down as the NUMBER of the name
;       in ffexp.inc; the load module puts this engine's address there. An
;       engine may move anything. What it may not do is give a number another
;       meaning: THE LIST IS APPEND-ONLY, and a name goes out of use by staying.
;   THE ENGINE TO A TABLE  by the near pointers in the image's head, FFTH_*, which
;       the engine keeps a copy of ([ffth]). They too are only added to.
; =============================================================================
FF_IFACE    equ 1               ; the interface. Another number: a launch is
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
FFTH_SFXEV   equ 48              ; a step's events ([ffs_ev]), to be seen and heard
FFTH_FLIPDN  equ 50              ; a flipper's key went down: BX = 2 x FFSO_*
FFTH_DISPLAY equ 52              ; an image that is not long: the displays
FFTH_HELD    equ 54              ; -> CL = 1: no ball moves
FFTH_DLINE1  equ 56              ; the score's line, now
FFTH_DOWE    equ 58              ; the displays' lines are all owed again
FFTH_MUSWANT equ 60              ; a frame: [ffe_mus], the song the state wants
FFTH_CLIPTGT equ 62              ; a clip's camera: CF = 0, AX, DI; 1: the ball's
FFTH_AIMAGE  equ 64              ; ATTRACT: its image. CF = 1: this was one
FFTH_AKEYS   equ 66              ; ...its keys
FFTH_AINPUT  equ 68              ; ...its inputs, the frame's bits in AL
FFTH_ACODE   equ 70              ; ...AL = FFE_FRAME's answer as it leaves
FFTH_SIZE    equ 72
