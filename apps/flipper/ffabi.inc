; =============================================================================
; os8088 - apps/flipper/ffabi.inc - Floppy Flipper's ONE ABI (docs/FLIPPER-SPEC.md)
;
; Every number two separately built things must agree on: the module header
; (FLIPPER-SPEC 5.3), the verbs (5.4, 5.5, 5.6), the link block the spine
; writes into the engine (5.7), the table file (section 6) and the card
; record (6.4). tools/fftable.py READS the FFT_/FFC_/FFD_/FFP_/FFB_ values
; from this file - it holds no copy - and tools/ffsize.py checks each built
; module's header against FF_ABI.
;
; ONE NUMBER, FF_ABI, for all of it (the plan, 13.2 rule 8): bump it when any
; layout below moves, and a module or a table built before is refused at
; load with a sentence.
; =============================================================================

FF_ABI      equ 1

; --- the module header: the first bytes of every part ------------------------
FFM_MAGIC   equ 0               ; 'FFM'
FFM_KIND    equ 3               ; 'E' engine, 'V' video, 'L' load
FFM_ABI     equ 4               ; byte FF_ABI
FFM_NVERB   equ 5               ; byte: verbs in the table that follows
FFM_SIZE    equ 6               ; word: image + bss, bytes (derived: the
                                ; module's own end label)
FFM_VERB    equ 8               ; word offsets, FFM_NVERB of them
FFM_CARD    equ 32              ; a VIDEO module's card block (FFK_*)

; --- how a verb is entered (FLIPPER-SPEC 5.2) --------------------------------
; A FAR call. BX = the CALLEE's data segment; the verb saves the caller's DS,
; loads its own from BX and returns with RETF, DS restored. AX, CX, DX, SI,
; DI are the verb's arguments and results; ES and BP are the verb's to use.
; A module reads and writes nothing through CS.
%macro FF_VERB_IN 0
    push ds
    mov ds, bx
%endmacro
%macro FF_VERB_OUT 0
    pop ds
    retf
%endmacro

; --- the engine's verbs (FFM_KIND 'E') ---------------------------------------
FFE_INIT    equ 0               ; ES:DI = the link block: state from it and
                                ; the table's head. -> AX = the first top line
FFE_FRAME   equ 1               ; one displayed frame. -> AL = FFX_*
FFE_NVERB   equ 2
FFE_HEADP   equ FFM_VERB + 2 * FFE_NVERB ; the engine's header: word, the
                                ; offset of its FFE_HEADSZ-byte buffer for
                                ; the table's head
FFE_KMAPP   equ FFE_HEADP + 2   ; ...and of the 16 bytes OSAPI_KEY_MAP fills
                                ; before every FFE_FRAME
FFE_HEADSZ  equ 6144            ; 12 sectors: the head is read in one read
FFX_GO      equ 0               ; FFE_FRAME: go on
FFX_LEAVE   equ 1               ; ...Esc or F: leave the bracket
FFX_WINDOW  equ 2               ; ...Alt+Enter: back to the window

; --- a video module's verbs (FFM_KIND 'V'): ONE table for every card ----------
FFV_INIT    equ 0               ; after the mode set. ES:DI = the link block
                                ; (FFL_*) -> CF = 1 refused
FFV_SHOW    equ 1               ; AX = the top line: the first picture, whole
FFV_ROWS    equ 2               ; AX = the next image's top line, CX = the
                                ; settings (FFS_*): entering rows, into the
                                ; slack. BEFORE the wait
FFV_FLIP    equ 3               ; the start address, the fine scroll, rows
                                ; the slack had no room for: right after the
                                ; rise - or, on a FFKF_PRE card, before the
                                ; wait for it
FFV_BALLC   equ 4               ; AX = the centre's x (world pixels), DX = its
                                ; line (card lines), CX = the frame (0.. roll,
                                ; FFB_BLUR0.. blur), SI = FFG_*: compose the
                                ; ball's box off the glass. -> AL = FFR_*
FFV_BALLW   equ 5               ; the composed box, onto the glass, once
FFV_PAL     equ 6               ; AL = the field (0: the frame's tick), AH = 1
                                ; to hold: palette steps that are due
FFV_DONE    equ 7               ; before the mode goes: registers home
FFV_NVERB   equ 8
FFG_NEWVIEW equ 1               ; FFV_BALLC SI bit 0: clip to the view
                                ; FFV_ROWS was last told (else the one shown)
FFG_HIDE    equ 2               ; ...bit 1: no ball; restore what it covered
FFR_ROW0    equ 1               ; FFV_BALLC's AL bit 0: the box is near the
                                ; view's top; write it first, interrupts off
FFR_NONE    equ 2               ; ...bit 1: nothing to write this image

; --- the load module's verbs (FFM_KIND 'L'), dropped after loading ------------
FFLD_CHECK  equ 0               ; ES:SI = the table's head, CX = its bytes read
                                ; -> CF = 1: not a table this build can read
FFLD_FIND   equ 1               ; ES:SI = the head, AL = FFC_*, AH = the card
                                ; (FFK_VGA..), DL = which of them (0..)
                                ; -> CF = 0, ES:DI = its directory entry
FFLD_SHIFT  equ 2               ; ES = a raw 6845 ball chunk, DX = the roll
                                ; segment, CX = the blur segment (may be the
                                ; same): the four pre-shifted copies
                                ; -> AX = bytes used in the roll segment
FFLD_UPLOAD equ 3               ; ES = a band of VGA art (planar), AX = the
                                ; video segment, DI = its first address,
                                ; CX = bytes a plane
FFLD_BSIZE  equ 4               ; ES = a raw 6845 ball chunk -> AX = the roll
                                ; segment's paragraphs, DX = the blur
                                ; segment's (0: the roll segment holds both)
FFLD_NVERB  equ 5

; --- cards --------------------------------------------------------------------
FFK_VGA     equ 0
FFK_CGA     equ 1
FFK_HERC    equ 2
FFK_ALL     equ 0FFh            ; (a chunk every card reads)

; --- a video module's card block, at FFM_CARD: what the ENGINE needs to know
; of the hardware, as data, so it never tests which card it is on --------------
FFK_KIND    equ 0               ; word: FFK_*
FFK_VRPORT  equ 2               ; word: the status port
FFK_VRBITS  equ 4               ; word: low byte the mask, high byte the XOR
                                ; that makes "in vertical sync" a set bit
FFK_REFP    equ 6               ; word: one refresh, PIT counts (838 ns)
FFK_FLAGS   equ 8               ; word: FFKF_*
FFK_VRHOLD  equ 10              ; word: reads running the bit must stay set
                                ; (1: it is the sync; more: it is "no
                                ; display" and also set in each line's blank)
FFK_SIZE    equ 12
FFKF_PAL    equ 1               ; has palette steps (FFV_PAL is worth calling)
FFKF_CLI    equ 2               ; interrupts off from the rise through the
                                ; palette, every image (the VGA)
FFKF_PRE    equ 4               ; FFV_FLIP goes BEFORE the wait: the card
                                ; takes its start address at the retrace's
                                ; start or earlier (the VGA: FLIPPER-SPEC 7)

; --- the link block: 32 words the spine fills and hands to FFE_INIT and
; FFV_INIT. Segments are asked for at the launch, after the last claim -------
FFL_EDS     equ 0               ; the engine's data segment
FFL_VCS     equ 2               ; the video module: code selector...
FFL_VDS     equ 4               ; ...and data segment
FFL_HEAD    equ 6               ; the offset, IN THE ENGINE'S SEGMENT, of the
                                ; table's head (header, directory, inline
                                ; chunks): the spine reads it there
FFL_DESC    equ 8               ; offset in that segment: this card's FFC_DESC
FFL_POLE    equ 10              ; ...FFC_POLE's bytes
FFL_PATH    equ 12              ; ...FFC_PATH's bytes
FFL_PAL     equ 14              ; ...FFC_PAL's bytes (0: none)
FFL_VSEG    equ 16              ; the card's framebuffer segment (FSI_SEG)
FFL_IMG0    equ 18              ; the table image in RAM (the 6845 cards)...
FFL_IMG1    equ 20              ; ...and its second half (the Hercules)
FFL_BALL0   equ 22              ; the ball's frames...
FFL_BALL1   equ 24              ; ...and the blur frames' segment
FFL_SPLIT   equ 26              ; the first line held in FFL_IMG1
FFL_SET     equ 28              ; the settings (FFS_*), low byte
FFL_VVERB   equ 30              ; FFV_NVERB word offsets of the video verbs
FFL_SIZE    equ 30 + 2 * FFV_NVERB

; --- settings (FLIPPER-SPEC 8.3) ------------------------------------------------
FFS_RATE2   equ 1               ; the ball drawn every refresh (else half)
FFS_FINE    equ 2               ; fine scroll by R5 (the 6845 cards)
FFS_SLOW    equ 4               ; the scripted path at half speed
FFS_STILL   equ 8               ; the scripted path paused

; =============================================================================
; THE TABLE FILE (FLIPPER-SPEC 6): a header, a directory, chunks
; =============================================================================
FFT_MAGIC   equ 0               ; 'FFT1'
FFT_ABI     equ 4               ; byte FF_ABI
FFT_NCARD   equ 5               ; byte: cards the file carries art for
FFT_NCHUNK  equ 6               ; word: directory entries
FFT_HEADLEN equ 8               ; word: bytes of the HEAD - this header, the
                                ; directory and every inline chunk: ONE read
FFT_W       equ 10              ; word: the table's width, world pixels
FFT_H       equ 12              ; word: ...and height, world lines
FFT_NAME    equ 14              ; 16 bytes, NUL padded
FFT_RSVD    equ 30
FFT_DIR     equ 32              ; the directory: FFD_SIZE bytes an entry

FFD_ID      equ 0               ; byte FFC_*
FFD_CARD    equ 1               ; byte FFK_*
FFD_FLAGS   equ 2               ; byte FFDF_*
FFD_SEQ     equ 3               ; byte: which of several (an art band)
FFD_OFF     equ 4               ; dword: where in the file
FFD_PLEN    equ 8               ; word: bytes stored
FFD_ULEN    equ 10              ; word: bytes unpacked
FFD_A       equ 12              ; word: the chunk's own (art: first line)
FFD_B       equ 14              ; word: ...(art: lines)
FFD_SIZE    equ 16
FFDF_LZ4    equ 1               ; an OSAPI_DECOMP LZ4 stream (SPEC.md 20.13)
FFDF_INLINE equ 2               ; inside the head: no read of its own

; chunk ids. 1-15 are read by milestone E1; 16.. are RESERVED for later ones
FFC_DESC    equ 1               ; a card's camera record (FFP_*), inline
FFC_PAL     equ 2               ; VGA: the DAC and the colour cycles, inline
FFC_ART     equ 3               ; a card's picture, in bands
FFC_BALL    equ 4               ; a card's ball frames
FFC_POLE    equ 5               ; the pole map: 2 x 32 x 32 frame numbers
FFC_PATH    equ 6               ; E1's scripted path (a development chunk)
FFC_COLL    equ 16              ; reserved: the collision map and layers
FFC_PROPS   equ 17              ; reserved: the prop list and pose sheets
FFC_RULES   equ 18              ; reserved: the compiled rules script
FFC_SCENES  equ 19              ; reserved: display scenes and clips
FFC_MUSIC   equ 20              ; reserved: music
FFC_LAMPS   equ 21              ; reserved: the lamp list

; --- FFC_DESC: a card's table and camera record, all words, card LINES -------
FFP_TLINES  equ 0               ; the table's lines on this card
FFP_VIEW    equ 2               ; lines shown
FFP_ROWL    equ 4               ; lines a scroll row (1, 2, 4)
FFP_MAXLINE equ 6               ; the camera's last top line
FFP_NFR     equ 8               ; framings...
FFP_FR      equ 10              ; ...up to 6 top lines
FFP_KEEP    equ 22              ; a framing is kept until the ball is this
                                ; near its edge
FFP_SHOW    equ 24              ; a framing shows a ball this far inside it
FFP_EDGE    equ 26              ; following starts this near the view's edge
FFP_EDGE2   equ 28              ; ...and ends this far inside
FFP_TURN    equ 30              ; frames before a move against the last one
FFP_AGAINST equ 32              ; no move toward a framing while the ball
                                ; goes the other way faster than this
FFP_FAR     equ 34              ; 4 distances: beyond FAR[i], SPEED[i]
FFP_SPEED1  equ 42              ; 4 speeds and the chase, lines an image, at
                                ; half refresh...
FFP_SPEED2  equ 52              ; ...and at every refresh
FFP_SLACK   equ 62              ; lines an image the ring's slack takes with
                                ; no row left for after the sync (0: no limit)
FFP_TOPG    equ 64              ; a ball this near the new view's top holds
                                ; an upward step to FFP_SLACK
FFP_YK      equ 66              ; 16.16: card line = square y times this
FFP_SIZE    equ 70

; --- FFC_PATH: the scripted path (square units, 8.8 a HALF step) ---------------
FFA_NSEG    equ 0               ; word
FFA_POLE    equ 2               ; 3 words, 1.14: the pole at the start
FFA_SEG     equ 8               ; FFA_SSIZE bytes a segment:
FFA_N       equ 0               ; word: half steps in the segment
FFA_X0      equ 2               ; word: where it starts, square units
FFA_Y0      equ 4
FFA_HVX     equ 6               ; word: 8.8 a half step
FFA_HVY     equ 8
FFA_TX      equ 10              ; word 1.14: the unit direction of travel
FFA_TY      equ 12
FFA_C1      equ 14              ; cos and sin of a FULL step's turn, 1.14...
FFA_S1      equ 16
FFA_C2      equ 18              ; ...and of a half step's
FFA_S2      equ 20
FFA_SPEED   equ 22              ; byte: pixels a full step
FFA_DIR     equ 23              ; byte: the blur direction, 0..7
FFA_SSIZE   equ 24

; --- FFC_BALL ------------------------------------------------------------------
FFB_NROLL   equ 128             ; pole frames
FFB_NBLUR   equ 24              ; 8 directions x 3 variants
FFB_BLUR0   equ FFB_NROLL       ; the first blur frame's number
FFB_ON      equ 16              ; blur at this many pixels an image...
FFB_OFF     equ 13              ; ...and back below this
; the head of every card's ball chunk
FFB_RW      equ 0               ; byte: a roll frame's bytes a row (4)
FFB_RH      equ 1               ; byte: its lines
FFB_RHX     equ 2               ; byte: the centre in it, world pixels...
FFB_RHY     equ 3               ; ...and card lines
FFB_BW      equ 4               ; byte: a blur frame's bytes a row (5)
FFB_BH      equ 5               ; byte: its lines
FFB_BHOT    equ 6               ; 8 x (hot x, hot y): a blur direction's
FFB_HEAD    equ 22              ; ...then the card's own layout (6.6, 6.7)
; the VGA's: words at FFB_HEAD
FFBV_RUNS   equ FFB_HEAD        ; offset of the roll shape's run lists
FFBV_RLEN   equ FFB_HEAD + 2    ; bytes of pixel data a roll frame
FFBV_ROLL   equ FFB_HEAD + 4    ; offset of roll frame 0's data
FFBV_BLUR   equ FFB_HEAD + 6    ; FFB_NBLUR x (runs offset, data offset)
; the 6845 cards', after FFLD_SHIFT: the head above, then 6 bytes a row and
; 4 shifts a frame - the roll masks, the roll frames, and (here or in a
; segment of their own) each blur frame's mask and pixels
FFB6_ROWB   equ 6
