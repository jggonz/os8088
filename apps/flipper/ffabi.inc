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

FF_ABI      equ 19

; WHAT A TABLE ADDS (its constants, props, regions, events) is a file of its own,
; FF_TABINC, which the table's program names (ffeh.asm, ffk640.asm) and nothing
; in the package does: FLIPPER-SPEC 85

; --- the module header: the first bytes of every part ------------------------
FFM_MAGIC   equ 0               ; 'FFM'
FFM_KIND    equ 3               ; 'E' engine, 'V' video, 'S' the shell
FFM_ABI     equ 4               ; byte FF_ABI
FFM_NVERB   equ 5               ; byte: verbs in the table that follows
FFM_SIZE    equ 6               ; word: image + bss, bytes (derived: the
                                ; module's own end label)
FFM_VERB    equ 8               ; word offsets, FFM_NVERB of them
FFM_HROOM   equ 44              ; a VIDEO module's ROOM for the help pages
                                ; (FLIPPER-SPEC 66): word, its offset (on a
                                ; paragraph), and word, its bytes
FFM_CARD    equ 48              ; a VIDEO module's card block (FFK_*)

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
                                ; and CL = the song to open the sound with
                                ; (0FFh: the table's own; FLIPPER-SPEC 68)
FFE_FRAME   equ 1               ; one displayed frame. DL = the song that is HEARD, by the
                                ; table's numbers (FFUC_NONE none, or a sting; 0FEh the
                                ; music is off), DH its fitting, AL its order row, AH
                                ; the row of that, 1 up. -> AL = FFX_*; BL = the
                                ; effect the frame's events ask for (0FFh:
                                ; none), BH = its priority (FFC_SFX), 1 to 7,
                                ; and over it, bits 3 up, a quarter of its
                                ; strength (fs_sfx; 0: as written);
                                ; DX:CX = the frame's period, PIT counts;
                                ; SI = what the music does (FFC_MUSIC): low
                                ; a song to play ONCE over whatever plays (a
                                ; sting; 0FFh none), high THE SONG THE GAME'S
                                ; STATE WANTS playing (FLIPPER-SPEC 28; 0FFh:
                                ; no opinion this frame), or FFUC_CUT and what a
                                ; table asks for itself; AH = the FITTING the
                                ; music is to play in (ffsnd.inc's fs_fit), DI
                                ; low an effect for when the one that plays is
                                ; over (0FFh none), high the sub-ticks the song
                                ; is to stand on its note (fs_hang; 0 none)
FFE_NVERB   equ 2
FFE_TABP    equ FFM_VERB + 2 * FFE_NVERB ; the engine's header: word, the
                                ; offset of the FFE_TABSZ bytes it keeps for a
                                ; table's code and head (FLIPPER-SPEC 85), the
                                ; last of its segment
FFE_TABSZ   equ 34816           ; (the whole head is read there first)
FFE_KMAPP   equ FFE_TABP + 2    ; ...and of the 16 bytes OSAPI_KEY_MAP fills
                                ; before every FFE_FRAME
FFE_SCOREP  equ FFE_KMAPP + 2   ; ...and two words: where the score is, and the
                                ; best since the game was opened (dwords)
FFE_NOTEP   equ FFE_SCOREP + 4  ; ...and of a word the spine sets to have the
                                ; display say a line of the engine's own: low
                                ; which (FFEN_*), high the frames it stays
FFE_HSP     equ FFE_NOTEP + 2   ; ...and where THE THREE BEST are (FLIPPER-SPEC 95.3):
FFE_HSLEN   equ 21              ; a dword and three letters each, the best first; the
                                ; spine's to write before FFE_INIT and to read after a
                                ; game. The byte behind them: 2 and up, every key is a
                                ; name's
FFEN_DISK   equ 1               ; help is not on the disk in the drive
FFEN_MEM    equ 2               ; no memory for it
FFE_OWNLEAST equ 8200           ; PIT counts [ffe_dleft] has when a table's page has its
                                ; turn whether there is time or not (FLIPPER-SPEC 86)
FFE_HEADSZ  equ 21504           ; the most a head takes, unpacked
FFX_GO      equ 0               ; FFE_FRAME: go on
FFX_LEAVE   equ 1               ; ...Esc or F: leave the bracket
FFX_WINDOW  equ 2               ; ...Alt+Enter: back to the window
FFX_SND     equ 3               ; ...N: the next sound device (and go on)
FFX_MUS     equ 4               ; ...U: the music on or off (and go on)
FFX_PAUSE   equ 5               ; ...P: paused - the sound is to be silenced
FFX_RESUME  equ 6               ; ...P again: on from where it stopped
FFX_NEW     equ 7               ; ...a new game after game over: the table's
                                ; song from its top (and go on)

; --- a video module's verbs (FFM_KIND 'V'): ONE table for every card ----------
FFV_INIT    equ 0               ; after the mode set, ONCE to a module as it was
                                ; fetched (the VGA's lays its map over what does
                                ; this). ES:DI = the link block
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
FFV_PAL     equ 6               ; AL = the field (0: the frame's TICK, and CL
                                ; = the refreshes gone since the last one),
                                ; AH = FFVP_*: palette steps that are due
                                ; (FLIPPER-SPEC 54: a cycle is time's)
                                ; DX = how late in the blank this window is, PIT
                                ; counts, over a present's usual (a palette by
                                ; state's: FLIPPER-SPEC 82)
FFVP_HOLD   equ 1               ; ...AH: nothing is written (the tick falls)
FFVP_CYC    equ 83h             ; ...AL, and ES:SI = FFCY_*: A CYCLE TOLD WHAT TO DO
                                ; (FLIPPER-SPEC 94.3), any time but in a window
FFCY_NO     equ 0               ; bytes: which of the file's...
FFCY_TURN   equ 1               ; ...its turn (1 winds down the indices, 0FFh up)...
FFCY_PER    equ 2               ; ...its period, REFRESHES...
FFCY_LEVEL  equ 3               ; ...its colours' light, 0 to 16 sixteenths...
FFCY_COL    equ 4               ; ...word: where they are in ES, 3 bytes each as the DAC
FFCY_SIZE   equ 6               ; takes them, or 0: the file's own
FFVP_LONG   equ 2               ; ...a long image: the cycles due since this
                                ; tick wait a window - one
FFV_DONE    equ 7               ; before the mode goes: registers home
FFV_POSE    equ 8               ; AX = a flipper, DX = the pose it is to be
                                ; shown in (FLIPPER-SPEC 13): before FFV_ROWS
                                ; and FFV_BALLC of the image it changes in
FFV_DSHOW   equ 9               ; THE DISPLAY, once a frame, before FFV_ROWS
                                ; (FLIPPER-SPEC 15): the clip decoded on to
                                ; its frame CX - 1 (CX = how many of its
                                ; frames are to have been decoded by now, the
                                ; ENGINE's reckoning off the model's steps,
                                ; FLIPPER-SPEC 43; 0 with no clip), then dirty
                                ; rows to AX units of budget.
                                ; -> AL = ffdmd's fd_play (0 no clip), AH =
                                ; the rows still waiting, both displays
FFV_DTEXT   equ 10              ; AL = a line, AH = its shade (1..3), ES:SI =
                                ; FFW_COLS characters: onto the text layer,
                                ; only what changed (FLIPPER-SPEC 29), and IN
                                ; THE MIDDLE by its own dots, wherever it is
                                ; among blanks ('_' is a blank that counts:
                                ; 107). Line 0 is FFW_LINE at most of the
                                ; 5 x 7 font (the score); lines 1 and 2 are of
                                ; the 3 x 5. AL = 3: the mode's clock, CX of its
                                ; FFW_BAR dots lit (nothing at ES:SI)
                                ; AL = 4: dot rows 16 to 23 as they are to
                                ; be, 16 canvas bytes each at ES:SI (the skill
                                ; shot's page's picture, or dark): only the
                                ; bytes that differ are marked, and line 2's
                                ; words are forgotten (FLIPPER-SPEC 58.5)
                                ; AL = 5: CX dot rows from row DH, the same way
                                ; (a table's own pages, 86). 6: the layer as it
                                ; began - dark, the rule, no line - for the
                                ; lines after such a page. 7: -> AX, DX, CX =
                                ; the 3 x 5 letters, the 5 x 7 and fd_dbl, in
                                ; the module's segment (ffdmd.inc). 8: CH rows
                                ; from DH, CL bytes of each from DL, ES:SI the
                                ; first of them in a canvas of 16 a row: stored
                                ; and marked, nothing compared
FFV_DCLIP   equ 11              ; AL = a clip to start (FFCL_*; AH: 0) -> AX = its frames, 0 when the card
                                ; has not got it; 0FFh stop the clip (the
                                ; words show again), 0FEh the next line mode
FFV_COMMIT  equ 12              ; THE WHEEL's (FLIPPER-SPEC 19): AX = a sprite,
                                ; DX = its pose - onto the glass NOW, in the
                                ; wait's time, by the engine's deadline test
FFV_WCAL    equ 13              ; the calibration: AX = a card line of the view
                                ; shown, CX = lines, DX = bytes from the
                                ; line's first: that rectangle through the commit's own path
                                ; onto itself (the engine times the call)
FFV_PEEK    equ 14              ; while the table loads (FLIPPER-SPEC 20): AX =
                                ; a top line to show as it is, no ball - the
                                ; VGA's bands arrive in the bracket, and the
                                ; player watches the table come down the glass.
                                ; Nothing on a card whose picture is in RAM
FFV_DLATE   equ 15              ; THE DISPLAYS IN THE TIME A FRAME HAS LEFT
                                ; (FLIPPER-SPEC 55), before the wait for the
                                ; image's sync: AX = the budget (FFV_DSHOW's
                                ; units), DX = 1 when a ball's box is by a
                                ; display in this image (the engine's
                                ; ffe_dbox), CX = the lines the view moves in
                                ; it. The display shown unless DX, then
                                ; the OTHER display, which nobody sees. ->
                                ; AL bit 0: rows are owed to the glass
                                ; (FFV_BALLW), bit 1: rows were written, bit
                                ; 2: rows of the display shown were; AH =
                                ; the rows still waiting, both displays
FFV_HALF    equ 16              ; THE SCROLL IN HALF-STEPS (FLIPPER-SPEC 67; the
                                ; ring cards). CX = 0: the next FFV_FLIP shows
                                ; the view from line AX, not FFV_ROWS's; 1:
                                ; FFV_ROWS's, from the next refresh (written
                                ; with the half-view's frame begun); 2: the
                                ; box FFG_BOX2 composed, onto the glass, AX =
                                ; the PIT counts since the present's rise: CF
                                ; = 1 and nothing written while the beam is
                                ; in the way; 3 (after a halved image): AX =
                                ; the line FFV_ROWS will be told -> AX = the
                                ; count its rows must wait for (0: none)
                                ; 4: ROWS AHEAD (90), AX = the PIT counts there
                                ; are: one thing done, or CF = 1
FFV_HELP    equ 17              ; THE HELP PAGES (FLIPPER-SPEC 66), AH = FFHV_*,
                                ; from the spine's own loop with no FFE_FRAME
                                ; between OPEN and SHUT. The chunk is in the
                                ; module's room (FFM_HROOM) at its first byte
                                ; and the kernel's glyphs 32 to 126 at its last
                                ; FFH_GLYB
FFHV_OPEN   equ 0               ; DX = the claim (the VGA's: FFH_VGAB bytes)
                                ; -> CF = 1: no chunk of ours, nothing done;
                                ; else AL = its pages
FFHV_PAGE   equ 1               ; AL = a page, from 0
FFHV_SHUT   equ 2               ; the game's screen again, and the room's map
FFHV_MEND   equ 3               ; the room's map alone
FFHV_TICK   equ 4               ; the next retrace waited for, and the
                                ; palette's cycles in it
FFV_NVERB   equ 18
FFH_GLYB    equ 95 * 8
FFH_TAIL    equ 1024            ; the room's end: the glyphs, the module's notes
FFH_ROOMV   equ 8192            ; the least the VGA's room is, with that
FFH_VGAB    equ 64384           ; 200 lines of 320, and the ball's box
FFV_DALL    equ 576             ; a budget that writes the whole display
                                ; (ffdmd.inc's FD_ALL: ffvdisp.inc checks)
FFG_NEWVIEW equ 1               ; FFV_BALLC SI bit 0: clip to the view
                                ; FFV_ROWS was last told (else the one shown)
FFG_HIDE    equ 2               ; ...bit 1: no ball; restore what it covered
FFG_FLOOR   equ 4               ; ...bit 2: the ball is ON THE FLOOR, under
                                ; what the table's cover says stands above it
                                ; (FLIPPER-SPEC 60). Clear on the ramp - and
                                ; in a long image, which has no room for it
FFG_HALF    equ 8               ; ...bit 3: clip to FFV_HALF's view
FFG_BOX2    equ 16              ; ...bit 4: compose the SECOND box: the first
                                ; stays FFV_BALLW's, this one is FFV_HALF's
FFR_ROW0    equ 1               ; FFV_BALLC's AL bit 0: the box is near the
                                ; view's top; write it first, interrupts off
FFR_NONE    equ 2               ; ...bit 1: nothing to write this image

; --- a video module's header, up to its card block: the same in every one, by
; the names each gives its verbs -----------------------------------------------
%macro FFV_HEADER 0
    db 'FFM', 'V', FF_ABI, FFV_NVERB
    dw ffv_end
    dw ffv_v_init, ffv_v_show, ffv_v_rows, ffv_v_flip
    dw ffv_v_ballc, ffv_v_ballw, ffv_v_pal, ffv_v_done
    dw ffv_v_pose, ffv_v_dshow, ffv_v_dtext, ffv_v_dclip
    dw ffv_v_commit, ffv_v_wcal, ffv_v_peek, ffv_v_dlate, ffv_v_half
    dw ffv_v_help
    times FFM_HROOM - ($ - $$) db 0
    dw ffv_cov, FFCOV_HROOM     ; (help's room: FLIPPER-SPEC 66)
 %if $ - $$ != FFM_CARD
  %error "a video module's card block follows FFM_HROOM's two words"
 %endif
%endmacro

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
FFK_B0      equ 12              ; word: scan lines from the rise the wait
                                ; takes to the view's first line
FFK_LINE    equ 14              ; word: a scan line, in 1/16 PIT counts
FFK_HMAX    equ 16              ; word: the largest HALF-step, in lines, a view
                                ; is given under a ball that moves
                                ; (FLIPPER-SPEC 67; 0: none)
FFK_SIZE    equ 18
FFKF_PAL    equ 1               ; has palette steps (FFV_PAL is worth calling)
FFKF_CLI    equ 2               ; interrupts off from the rise through the
                                ; palette, every image (the VGA)
FFKF_PRE    equ 4               ; FFV_FLIP goes BEFORE the wait: the card
                                ; takes its start address at the retrace's
                                ; start or earlier (the VGA: FLIPPER-SPEC 7)

; --- the link block: the words the spine fills and hands to FFE_INIT and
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
FFL_BALL1   equ 24              ; ...and the blur frames' segment; on the VGA a
                                ; table's second ball (0: it has one)
FFL_SPLIT   equ 26              ; the first line held in FFL_IMG1
FFL_SET     equ 28              ; the settings: FFS_*, and in the high byte FFYO_*
FFL_MAP0    equ 30              ; the collision map, level 0 (48,000 bytes)
FFL_MAP1    equ 32              ; ...level 1, and the regions grid after it
FFL_KONST   equ 34              ; offset in the engine's segment: this card's
                                ; FFC_KONST, FFC_PROPS and FFC_TRIG bytes
FFL_PROPS   equ 36
FFL_TRIG    equ 38
FFL_FLIP    equ 40              ; ...this card's FFC_FLIP (the flippers' poses)
FFL_SFX     equ 42              ; ...FFC_SFX: an event's effect and priority
FFL_TEXT    equ 44              ; ...FFC_SCENES: the display's words (FFW_*)
FFL_CLIPS   equ 46              ; the display's clip blob: its segment...
FFL_CLIPO   equ 48              ; ...and its offset there (0FFFFh: none)
FFL_MUS     equ 50              ; offset in the engine's segment: FFC_MUSIC
FFL_KCB     equ 52              ; THE SPINE'S KEY SAMPLER (FLIPPER-SPEC 27): a
FFL_SCS     equ 54              ; far proc, its offset and its code segment
FFL_SDS     equ 56              ; (adjacent: one far pointer), entered with BX
                                ; = the spine's data segment. It keeps every
                                ; register; the engine calls it from its waits.
                                ; Its offset 0: there is none (real mode has int
                                ; 09h instead, FLIPPER-SPEC 100)
FFL_POSE    equ 58              ; THE POSE STORE's segment (the 6845 cards;
                                ; FFJ_STORE is an offset in it): the CGA's
                                ; second claim, and on the Hercules a segment
                                ; over the store where it rides the ball's
                                ; blur frames' claim (FLIPPER-SPEC 31)
FFL_VVERB   equ 60              ; FFV_NVERB word offsets of the video verbs
FFL_EGA     equ 60 + 2 * FFV_NVERB ; word: 1 where the CGA's module runs on an EGA
FFL_SIZE    equ FFL_EGA + 2     ; (FLIPPER-SPEC 97.6)

; --- settings (FLIPPER-SPEC 8.3) ------------------------------------------------
FFS_RATE2   equ 1               ; the ball drawn every refresh (else half)
FFS_FINE    equ 2               ; fine scroll by R5 (the 6845 cards)
FFS_SLOW    equ 4               ; the scripted path at half speed
FFS_STILL   equ 8               ; the ball paused
FFS_PATH    equ 16              ; the scripted path in place of the game

; =============================================================================
; THE TABLE FILE (FLIPPER-SPEC 6): a header, a directory, chunks
; =============================================================================
FFT_MAGIC   equ 0               ; 'FFT1'
FFT_ABI     equ 4               ; byte FF_ABI
FFT_NCARD   equ 5               ; byte: cards the file carries art for
FFT_NCHUNK  equ 6               ; word: directory entries
FFT_HEADLEN equ 8               ; word: bytes of the HEAD as it is in memory: this
                                ; header, the directory and every inline chunk. In
                                ; the file those chunks are packed behind the
                                ; table's code, in FFC_CODE (FLIPPER-SPEC 102)
FFT_W       equ 10              ; word: the table's width, world pixels
FFT_H       equ 12              ; word: ...and height, world lines
FFT_NAME    equ 14              ; 16 bytes, NUL padded
FFT_SUM     equ 30              ; word: makes the header's and the directory's
                                ; words add up to 0
FFT_NEED    equ 32              ; a byte a card (FFK_*): what a launch claims, in
                                ; 2KB, the engine apart; and a byte, the KB of a
                                ; launch's first read: the head and FFC_CODE
FFT_DIR     equ 36              ; the directory: FFD_SIZE bytes an entry

FFD_ID      equ 0               ; byte FFC_*
FFD_CARD    equ 1               ; byte FFK_*
FFD_FLAGS   equ 2               ; byte FFDF_*
FFD_SEQ     equ 3               ; byte: which of several (an art band)
FFD_OFF     equ 4               ; dword: where in the file
FFD_PLEN    equ 8               ; word: bytes stored
FFD_ULEN    equ 10              ; word: bytes unpacked
FFD_A       equ 12              ; word: the chunk's own (art: first line; FFC_CODE:
                                ; its first bytes, the code's, unpacked)
FFD_B       equ 14              ; word: ...(art: lines)
FFD_SUM     equ 16              ; word: the stored bytes as words, added (an odd
                                ; one with a 0; an inline chunk: 0, the head has
                                ; its own) - a launch after "Reload tables" checks
FFD_SIZE    equ 18
FFDF_PACKED equ 1               ; a stream of tools/ffpack.py (FLIPPER-SPEC 117)
FFDF_INLINE equ 2               ; one of the head's: FFD_OFF is where in it

FFDF_GROUP  equ 4               ; a launch's read begins here (FLIPPER-SPEC 102.2)
FFDF_LIST   equ 0F8h            ; A TURNED CHUNK (102.3): it begins with so many bytes
                                ; of records - byte W, byte N, word H: N boxes of W
                                ; bytes by H rows, stored by columns; W = 0: H bytes
                                ; as they are. FFD_ULEN is without them

; chunk ids. 1-15 are read by milestone E1; 16.. are RESERVED for later ones
FFC_DESC    equ 1               ; a card's camera record (FFP_*), inline
FFC_PAL     equ 2               ; VGA: the DAC and the colour cycles, inline
FFC_ART     equ 3               ; a card's picture, in bands
FFC_BALL    equ 4               ; a card's ball frames
FFC_POLE    equ 5               ; the pole map: 2 x 32 x 32 frame numbers
FFC_PATH    equ 6               ; E1's scripted path (a development chunk)
FFC_COLL    equ 16              ; the collision map: #0 level 0; #1 level 1
                                ; and then the regions grid (FLIPPER-SPEC 6.9)
FFC_PROPS   equ 17              ; the props the physics reads (FFO_*), inline
FFC_KONST   equ 22              ; a card's physics constants (FFQ_*), inline
FFC_TRIG    equ 23              ; SIN, ATAN and the 64 normals, inline
FFC_FLIP    equ 24              ; a card's flipper pose frames
FFC_SFX     equ 25              ; two bytes an event code, 0 to FFEV_LAST:
                                ; the effect it plays (ffsnd.inc's number;
                                ; 0FFh none) and its priority (1 up) - then
                                ; the same pair for each of THE ENGINE'S OWN
                                ; (sfx.map's rows with no number), FFSO_*
FFSO_FLIPL  equ 0               ; a flipper's key going down, left...
FFSO_FLIPR  equ 1               ; ...and right
FFSO_FLIPDN equ 2               ; a flipper's key coming up
FFSO_LANECHG equ 3              ; the top lanes turned by a flipper's press
FFSO_WORMOUT equ 4              ; a wormhole's eject (FFEV_EJECT, argument 1, 2)
FFSO_TILTWARN equ 5             ; a nudge that leaves one more before the tilt
FFSO_BONUS  equ 6               ; a tick of the bonus counted out (95.2)
FFSO_EXTRA  equ 7               ; (no caller yet: the rules award no extra ball)
FFSO_N      equ 8
; FFC_MUSIC (20), inline: where the sound is. The bank and every song RIDE the
; first collision map's chunk, after its 48,000 bytes, each on a paragraph;
; the spine asks OSAPI_SEG for a segment over each (no claim of their own:
; FLIPPER-SPEC 14)
FFU_BANK    equ 0               ; word: the bank's paragraph in FFL_MAP0's claim
FFU_BANKP   equ 2               ; ...and its paragraphs
FFU_NSONG   equ 4               ; word: songs
FFU_PLAY    equ 6               ; word: the song the table plays
FFU_EVM     equ 8               ; word: offset in the chunk of two bytes an
                                ; event code - a song to play ONCE (a sting;
                                ; 0FFh none), and a song to cut to at the
                                ; next bar, or FFUC_*
FFU_MODE0   equ 10              ; word: the first mode's song (mode M's is
                                ; this + M - 1)
FFU_ATTR    equ 12              ; word: the song of a game that is over (the
                                ; attract loop)
FFU_SINGT   equ 14              ; word: steps of the model's clock an event's
                                ; OWN song (FFU_EVM's second byte a song's
                                ; number: the Singularity's) stays wanted -
                                ; one pass of it
FFU_SONG    equ 16              ; a pair of words a song: paragraph, paragraphs
FFU_MAXSONG equ 24
; what the frame's answer says of the music (FFE_FRAME's SI, high), beside a song's number:
FFUC_CUT    equ 040h            ; + a song: TO IT, FROM ITS TOP, whatever played and even
                                ; if it did - at once, or after a sting that plays
                                ; (this frame's among them)
FFUC_NOW    equ 020h            ; ...and with this, over a sting too
FFUC_STOP   equ 01Fh            ; ...and this for a song: silence (FLIPPER-SPEC 115.2)
FFUC_NONE   equ 0FFh
FFUC_BACK   equ 0FEh            ; (sfx.map's `back` and `mode`: the engine
FFUC_MODE   equ 0FDh            ; reads neither - what plays in a mode and
                                ; after it is the STATE's, FLIPPER-SPEC 28)
; FFC_SCENES (19): #0 inline, the display's WORDS (below); #1 the clip blob
; tools/ffdmd.py packs, in a claim of its own - on the Hercules, whose launch
; has no claim left, it rides the picture's first band instead, without the
; clip the owner named first to go (tilt)
FFW_OBJ     equ 0               ; word: offset of the objectives, FFW_LINE x 2
                                ; bytes each (FFOB_*)
FFW_MSG     equ 2               ; word: offset of the messages, the same shape
FFW_EV      equ 4               ; word: offset of 3 bytes an event code: its
                                ; message (0FFh none; 0FEh: the one showing
                                ; comes down), FFWF_*, its clip (0FFh)
FFW_WARN    equ 6               ; word: the tilt warning's message (the
                                ; engine's own: no event has it)
FFW_SKILL   equ 8               ; word: offset of THE SKILL SHOT'S PAGE
                                ; (sim/DISPLAY-SKILL.md): its line of words,
                                ; FFW_COLS; six cells of 8 rows x 4 canvas
                                ; bytes - hollow, bright, dim, and each with
                                ; the aim in it; the arrow, 8 rows x 2 bytes
FFW_SIZE    equ 10
FFW_LINE    equ 10              ; characters of the score's line (5 x 7 on 6)
FFW_COLS    equ 16              ; ...and of a line of words (3 x 5 on 4): an
                                ; objective or a message is two of these
FFW_BAR     equ 60              ; dots of the mode's clock (FFV_DTEXT, AL = 3)
; WHERE THEY LIE of the 24 dot rows (FLIPPER-SPEC 107), each its first row
FFW_YSCORE  equ 1               ; the score's line, seven rows
FFW_YTOP    equ 2               ; ...five of small letters in the middle of them
FFW_YRULE   equ 9
FFW_YA      equ 11              ; the two lines of words, five rows each
FFW_YB      equ 17
FFW_YBAR    equ 23              ; the mode's clock, one row
; the clips, in the blob's order (tools/fftable.py CLIPS, which the tool
; holds to these), and ffeng.asm's ffe_cliprk: which of two asked for in one
; step is shown (sim/CLIPS-RULE.md's table)
FFCL_BLACKHOL equ 0
FFCL_JACKPOT equ 1
FFCL_LAUNCH equ 2
FFCL_LOCK   equ 3
FFCL_SINGULAR equ 4
FFCL_TILT   equ 5
FFCL_WORMHOLE equ 6
FFCL_N      equ 7
FFWF_ARG    equ 1               ; the message is this one + the event's argument
FFWF_ARG1   equ 4               ; the event shows - message and clip - only
                                ; with argument 1 (the jackpot that is not
                                ; the Singularity's, which has its own)
; a character of 80h up in a line of words is a FIGURE the engine fills in
FFWC_BALL   equ 080h            ; the ball's number
FFWC_BALL1  equ 081h            ; ...the one that has just ended (in the Singularity
                                ; the probe: FLIPPER-SPEC 94)
FFWC_LOCKS  equ 082h            ; probes locked
FFWC_MULT   equ 083h            ; the bonus multiplier
FFWC_SEC10  equ 084h            ; a mode's seconds left: tens (blank for 0)...
FFWC_SEC1   equ 085h            ; ...and units
FFWC_NUM    equ 086h            ; from here to the line's end, in figures with
FFWC_BONUS  equ 086h            ; commas: the bonus just counted (in the Singularity
                                ; what the hole pays, and its total)...
FFWC_HIGH   equ 087h            ; ...the best score since the game was opened
FFWC_SCORE  equ 088h            ; ...the score
FFOB_OVER   equ 0               ; the objectives, in sim/RULES.md's order
FFOB_BONUS  equ 1               ; (its second line is the bonus, in figures)
FFOB_TILT   equ 2
FFOB_PLUNGE equ 3
FFOB_MODE   equ 4               ; ...+ the mode - 1; its first line ends in
                                ; the seconds left
FFOB_LOCK   equ 9
FFOB_HOLE   equ 10
FFOB_SKILL  equ 11
FFOB_RAMP   equ 12
FFOB_FIN    equ 13              ; the Singularity (FLIPPER-SPEC 94): a probe in play,
FFOB_FINW   equ 14              ; ...the beat before one,
FFOB_FINT   equ 15              ; ...its total
FFOB_STAT   equ 16              ; (not an objective: the status page that
                                ; takes turns with it - ball, locks, the best)
FFOB_N      equ 17
FFC_RULES   equ 18              ; reserved: the compiled rules script
FFC_SCENES  equ 19              ; the displays' words, and the clips with a table's pages
FFC_MUSIC   equ 20              ; where the sound's bank and songs are
FFC_LAMPS   equ 21              ; reserved: the lamp list
; --- ATTRACT (FLIPPER-SPEC 64; apps/flipper/ffattr.inc) -------------------------
FFC_ATTRACT equ 27              ; a table's ATTRACT SHOW, inline, every card's:
                                ; sim/ATTRACT.md's bytes as sim/ffattract.py
                                ; wrote them - byte 1 (the format), byte G,
                                ; then G groups (FFAG_*) - and after the last
                                ; group THE DISPLAY'S PAGES: byte P, then P
                                ; pages of FFAP_SIZE bytes. A table file with
                                ; no such chunk has no lamp show and no pages
FFAG_N      equ 0               ; byte: the group's lamps (1 to 16)
FFAG_PERIOD equ 1               ; byte: images between two steps
FFAG_PHASE  equ 2               ; byte: 0 to the period - 1
FFAG_STEPS  equ 3               ; byte: its steps
FFAG_PAY    equ 4               ; byte: the image of attract its lamps are
                                ; first set on (1 first: the entry is spread)
FFAG_LAMPS  equ 5               ; FFAG_N lamp numbers, then FFAG_STEPS words
                                ; of mask: bit i set = lamp i of the list lit
FFA_MAXG    equ 16              ; groups the engine runs
FFAP_OWN    equ 80h             ; in the count of pages: THEY ARE THE TABLE'S, and no
                                ; bytes of them are here - it shows which the
                                ; engine says ([ffa_pgi]) by its FFTH_PAGEQ
FFAP_WHEN   equ 0               ; byte: 1 = only once a game has been played
FFAP_TEXT   equ 1               ; two lines of FFW_COLS, as an objective's
FFAP_SIZE   equ 1 + 2 * FFW_COLS
FFC_CODE    equ 29              ; THE TABLE'S OWN CODE, every card's: an image and
                                ; its fixups (tools/fftlink.py, fftab.inc), read
                                ; into a claim, linked, and the claim given back
; --- HELP (FLIPPER-SPEC 66; sim/HELP.md has the bytes) -------------------------
FFC_HELP    equ 28              ; the help pages, stored, every card's: read
                                ; when H is pressed, by no launch
FFHC_N      equ 1               ; byte: pages (byte 0 is the format, 1)
FFHC_OWN    equ 3               ; byte: 2, EACH PAGE IN A LOOK OF THE TABLE'S OWN
                                ; (FLIPPER-SPEC 66.8); else its colours are here
FFHC_RGB    equ 4               ; 12 bytes: the VGA's four, for 240 to 243 -
FFHC_LOOKS  equ 4               ; or a word, where FFHL_SIZE bytes a page are:
FFHL_LOOK   equ 0               ; ...byte: the look (FFPL_LOOK's; FFV_CSET's)
FFHL_VGA    equ 1               ; ...and the four as entries of the VGA's palette
FFHL_SIZE   equ 5
FFHC_FOOT   equ 16              ; word: the foot line
FFHC_PAGE   equ 18              ; a word a page; behind them the glyphs, 80h up
FFHG_LEFT   equ 80h             ; the first of the glyphs, every table's (sim/ffhelp.py)
FFHG_RIGHT  equ 81h
FFHG_UP     equ 82h
FFHI_PICT   equ 1               ; an item's kind
FFHI_BOX    equ 2
FFHI_TAG    equ 3
FFHI_TEXT   equ 4
FFC_REGIONS equ FFC_COLL        ; (the regions ride in FFC_COLL #1)
FFT_MAPB    equ 48000           ; a level's map bytes: 160 x 300 cells
FFT_REGB    equ 12000           ; the regions grid's: 80 x 150

; --- FFC_DESC: a card's table and camera record, all words, card LINES -------
; THE CAMERA is the owner's DEAD ZONE (sim/CAMERA.md; FLIPPER-SPEC 49): the
; view stands while the ball is in the zone and moves, in whole scroll rows
; at one of four speeds, when it is not. tools/fftable.py card_desc has each
; card's numbers and why.
FFP_TLINES  equ 0               ; the table's lines on this card
FFP_VIEW    equ 2               ; lines shown
FFP_ROWL    equ 4               ; lines a scroll row (1, 2, 4)
FFP_MAXLINE equ 6               ; the camera's last top line (the rule's bottom)
FFP_TOP     equ 8               ; ...and its first (the rule's top)
FFP_ZT      equ 10              ; THE ZONE: the view's lines from this...
FFP_ZB      equ 12              ; ...to this (its middle half)
FFP_NEAR    equ 14              ; the screen's edge (the rule's step 6): a ball
                                ; this near the view's top or foot is gone
                                ; after at the fourth speed
FFP_EDGEU   equ 16              ; THE CHASE (step 7): a ball faster than
FFP_EDGED   equ 18              ; FFPC_FASTU within EDGEU lines of the view's
                                ; top - FFPC_FASTD, EDGED of its foot - is
                                ; followed at the card's top speed that way
FFP_CUT     equ 20              ; a ball in play this far OUTSIDE the view was
                                ; moved, not rolled: the view is centred on
                                ; it (step 9)
FFP_KEEP    equ 22              ; the clip's camera (FLIPPER-SPEC 43): a line
                                ; is good with the place this far inside...
FFP_SHOW    equ 24              ; ...and the view stands with it this far in
FFP_SLACK   equ 26              ; lines an image the ring's slack takes with
                                ; no row left for after the sync (0: no limit)
FFP_TOPG    equ 28              ; a ball this near the new view's top holds
                                ; an upward step to FFP_SLACK
FFP_CAM1    equ 30              ; the speeds (FFPC_*) at half refresh...
FFP_CAM2    equ 52              ; ...and at every refresh
FFP_YK      equ 74              ; 16.16: card line = square y times this
FFP_RATE    equ 78              ; the model's steps a second on this card
FFP_FPS     equ 80              ; displayed frames a second
FFP_DRES    equ 82              ; THE DISPLAY'S RESERVE (FLIPPER-SPEC 15): PIT
                                ; counts of a frame kept for what follows
                                ; the display's write - rows, the ball, the
                                ; sound - from the frame's measured parts
FFP_DMODE   equ 84              ; the display's lines to begin with (ffdmd's
                                ; FDM_*: 0 every line, 1 every other)
FFP_DISP    equ 86              ; two displays, upper then lower: a pair of
                                ; words each - its first byte in a line
                                ; (a VGA address), its first card line
FFP_DPOSE   equ 94              ; ...and the reserve MORE in a frame a flipper
                                ; changes pose in
FFP_DSHIFT  equ 96              ; ...and what a unit of fd_write's budget is
                                ; taken to cost: 4 << this clocks (the
                                ; module's unit, and on the 6845 cards the
                                ; row's lines to the ring after it)
FFP_DLINES  equ 98              ; a display's lines on this card (48, or the
                                ; Hercules's 72): with FFP_DISP its box, for
                                ; "a display is whole in view" (FLIPPER-SPEC 43)
FFP_ART     equ 100             ; lines of the table a display is shown with,
                                ; above and below its dots: its frame and two
                                ; more (sim/CLIPS-RULE.md's ART: 6; on the
                                ; Hercules 12, whole rows)
FFP_COV     equ 102             ; THE COVER (FLIPPER-SPEC 60): the offset of the
                                ; card's cover block (FFCV_*) in the segment
                                ; it rides - the VGA's ball chunk (FFL_BALL0),
                                ; the picture's first band on the others
                                ; (FFL_IMG0), behind what that chunk held. 0:
                                ; the table has no cover
FFP_CAM3    equ 104             ; the speeds at every refresh WITH THE FINE SCROLL
FFP_SIZE    equ 126             ; (FLIPPER-SPEC 101.4): by lines and not by rows

; --- THE COVER BLOCK (FLIPPER-SPEC 60): what stands above the floor, a bit a
; pixel in the card's own bytes. A ball ON THE FLOOR is not drawn where a bit
; is set. The block is the tail of a chunk the card reads anyway (FFP_COV)
FFCV_NY0    equ 0               ; word: the near map's first line (a
                                ; multiple of 4)...
FFCV_NYH    equ 2               ; word: ...and the lines it has rows for
FFCV_ROWS   equ 4               ; word: offset in the block of the packed
                                ; lines, zone after zone - for each line:
                                ; byte n, then n runs of (byte place in the
                                ; line, byte bytes, the bytes). The module
                                ; unpacks them once
FFCV_AGAIN  equ 0FFh            ; (n: the line above, again. A table of more zones than
                                ; FFCV_MAXZ alone has them)
FFCV_NZONE  equ 6               ; word: zones (FFCV_ZONES at most)
FFCV_ZONE   equ 8               ; the zones, FFCZ_SIZE each, top one first,
                                ; none beginning before the last ended
FFCV_MAXZ   equ 2               ; (...room for so many at the least)
FFCV_ZONES  equ 20              ; what a module has room for
FFCV_NEAR   equ 36              ; (FFCV_ZONE + FFCV_MAXZ x FFCZ_SIZE; behind them
                                ; all, where there are more)
                                ; THE NEAR MAP, here: FFCV_NEARB bytes for
                                ; every 4 lines from FFCV_NY0, a bit an
                                ; address (bit 0 the first of eight): SET
                                ; where a ball's box whose first address and
                                ; line are there can lie on cover. A box
                                ; that begins outside its lines cannot. It
                                ; is read where it is
FFCV_NEARB  equ 16              ; (10 hold the 80 addresses: 16, so that a row
                                ; is found by shifts)
; A ZONE: lines of the fine map kept with one layout. The ramp goes round the
; table, so under its top crossing the map is two rails with nothing between:
; the second zone keeps the two sides and not the middle (FLIPPER-SPEC 60.7)
FFCZ_Y0     equ 0               ; word: its first line...
FFCZ_LINES  equ 2               ; ...and its lines
FFCZ_STRIDE equ 4               ; word: bytes a line as the module keeps it
FFCZ_XL     equ 6               ; word: a box whose first address A is under
                                ; FFCZ_MID reads its line at A - FFCZ_XL...
FFCZ_MID    equ 8               ; word: ...from FFCZ_MID to under FFCZ_SPLIT
                                ; there is no cover in this zone...
FFCZ_SPLIT  equ 10              ; word: ...and from FFCZ_SPLIT at
FFCZ_XR     equ 12              ; word: A - FFCZ_XR
FFCZ_SIZE   equ 14
FFCV_PAD    equ 5               ; (a box is 6 addresses at most)
FFCV_BOXW   equ 6
; a VGA map byte: bit p = the address's pixel p (its plane). CGA: the two
; bits of each covered pixel. Hercules: a bit a pixel
FFCV_FINEV  equ 11392           ; the unpacked map's room in each module,
FFCV_FINEC  equ 10368           ; bytes: FFCV_PAD and every zone's lines
FFCV_FINEH  equ 16256           ; must fit (tools/fftable.py refuses)
; the camera's speeds at one ball rate, lines an IMAGE: multiples of FFPC_ROW
FFPC_S      equ 0               ; the four steps (the rule's 2, 4, 8, 16)
FFPC_UP     equ 8               ; THE TOP SPEED going up: the chase's, and a
FFPC_DN     equ 10              ; held ball's or a clip's move - and down
FFPC_FASTU  equ 12              ; a ball faster than this, in 1/256 line an
FFPC_FASTD  equ 14              ; image, is chased (the rule's 16; less on a
                                ; card whose top speed no ball is slower than)
FFPC_TV     equ 16              ; ...and one faster than this may turn the
                                ; camera back at once (step 8's 4), 1/256 line
FFPC_TURN   equ 18              ; images before a move against the last one
FFPC_ROW    equ 20              ; what a line the view goes to is brought to: a scroll
                                ; row's lines, or fewer (a power of 2)
FFPC_SIZE   equ 22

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
FFBV_RUNS   equ FFB_HEAD        ; offset of the roll shape (89), or 0: it is the
                                ; disc the module has straight code for
FFBV_RLEN   equ FFB_HEAD + 2    ; bytes of pixel data a roll frame
FFBV_ROLL   equ FFB_HEAD + 4    ; offset of roll frame 0's data
FFBV_BLUR   equ FFB_HEAD + 6    ; FFB_NBLUR x (shape offset, data offset)
FFBV_AREA   equ FFBV_BLUR + 4 * FFB_NBLUR ; FFBV_NAREA x (offset, records): where
FFBV_NAREA  equ 2               ; the chunk's shapes are, for ffv_shinit
FFBV_PAIR   equ FFBV_AREA + 4 * FFBV_NAREA ; words: where THE FLIPPERS' CHANGES OF
                                ; POSE are (0: none), its words, its copies:
                                ; for each flipper FFJ_NPOSE x FFJ_NPOSE words,
                                ; by (the pose showing, the pose wanted), a
                                ; list's place from there; then the lists, of
                                ; FFBC_SIZE a copy, one of no rows the last.
                                ; None holds an address another does
FFBV_BODY   equ FFBV_PAIR + 6
FFBV_SHW    equ 5               ; a shape's rectangle: addresses a row, at most...
FFBV_SHH    equ 16              ; ...and rows
; the 6845 cards', after ffl_v_shift: the head above, then 6 bytes a row and
; 4 shifts a frame - the roll masks, the roll frames, and (here or in a
; segment of their own) each blur frame's mask and pixels
FFB6_ROWB   equ 6

; =============================================================================
; THE PHYSICS'S NUMBERS (FLIPPER-SPEC 6.9). NOTHING here is a value: these are
; the PLACES tools/fftable.py puts the model's own numbers at. It reads the
; FFQ and FFO lines below, in order, and fills each from
; docs/plans/floppy-flipper/sim/ (ffsim.build_constants(rate) and the
; compiled table), so retuning the model and running `make flipperdisk` is
; the whole of a change. A name here that the model does not have fails the
; build.
; =============================================================================
; --- FFC_KONST: one word each, ffsim.build_constants()'s key of that name ------
%assign FFQ_N 0
%macro FFQ 1-*
 %rep %0
FFQ_%1 equ FFQ_N
  %assign FFQ_N FFQ_N + 2
  %rotate 1
 %endrep
%endmacro
; THE LIST BEGINS WITH WHAT THE ENGINE READS, for every table alike; a table's
; own follow (FF_TABINC: its half of this file). A name here is never moved
    FFQ STEPS                   ; (ours: steps a displayed frame, rate / fps)
    FFQ G, DRAG_SH, VMAX, SUB_V
    FFQ E_WALL, E_RUBBER, E_KICK, E_FLIP, SKIN, FLIP_REST, FRIC_N
    FFQ KICK_MIN, BUMP_V, SLING_MIN, SLING_V, REST_V, CREEP_V
    FFQ PUSH_SH, PUSH_MAX, SWING0, SWING1, SWING2, SWING3
    FFQ W_UP, ACC_UP, W_DN, ACC_DN, W_SOFT, ACC_UP2, K_W, FBOX
    FFQ CAP0, CAP_U1, CAP_K1, CAP_K2, WCAP_K, WCAP_MIN
    FFQ NUDGE, NUDGE_COOL, TILT_ADD, TILT_MAX
    ; the model's cheaper-strike switches (sim/CHANGES.md, seventh pass).
    ; FBOX_FIT is ported: ffphys.inc builds either box from these (FLIPPER-SPEC
    ; 25), so the switch is the model's (on since 2026-12-22). CAP_SCALE is not, and
    ; tools/fftable.py refuses a table built with it on
    FFQ FBOX_FIT, FBOX_PAD, CAP_SCALE
FFQ_SHARED  equ FFQ_N
FFQ_CAP     equ 320             ; the room the engine has for a table's

; --- FFC_PROPS: the table's props, as the model's compiled table has them ------
; a flipper (FFO_FLIP, three of them)
FFF_PX      equ 0               ; dword: the pivot, 16.8
FFF_PY      equ 4
FFF_LEN     equ 8               ; words from here
FFF_REST    equ 10
FFF_DIR     equ 12
FFF_RB      equ 14
FFF_RT      equ 16
FFF_TAPER   equ 18
FFF_TSIN    equ 20
FFF_TCOS    equ 22
FFF_KEY     equ 24              ; its key's bit (K_LEFT 1, K_RIGHT 2)
FFF_SIZE    equ 26
; a patch (the plunger gate, a drop target): cells, and its bytes' offset
FFH_CX0     equ 0
FFH_CY0     equ 2
FFH_CW      equ 4
FFH_CH      equ 6
FFH_BLOB    equ 8               ; offset from the chunk's start
FFH_SIZE    equ 10

; --- FFC_FLIP, a card's own: the flippers as sprites (FLIPPER-SPEC 13). Each
; flipper has a BOX - in the card's bytes (a VGA address) and lines - that
; holds every pose of it, and a pose is the PLATE WITH THE FLIPPER IN IT over
; that box, so one copy takes the last pose away and puts the new one down.
; The poses are kept box after box, flipper after flipper, at FFJ_STORE: on
; the VGA an offset in VRAM (one more FFC_ART band puts them there), on the
; CGA and the Hercules an offset in FFL_POSE's segment ---------------------------
; THE PROPS ARE THE SAME THING (FLIPPER-SPEC 16): after the three flippers the
; chunk lists every prop the card shows - a slingshot, a bumper, a drop target
; - as a SPRITE of the same record, with its own poses; and on the VGA a
; sprite may be a LAMP instead, whose "pose" is the colour of two palette
; entries (FFJF_W = 0). FFJ_DRV says what moves each.
FFJ_NPOSE   equ 0               ; word: poses a flipper, rest first
FFJ_STORE   equ 2               ; word: where flipper 0's pose 0 is
FFJ_NSPR    equ 4               ; word: sprites, the three flippers first
FFJ_DRV     equ 6               ; word: offset in the chunk of FFJD_SIZE
                                ; bytes a sprite - FFJD_*: what moves it
FFJ_FLIP    equ 40              ; FFJ_NSPR records of FFJF_SIZE
FFJ_BLINK   equ 8               ; word: steps the wanted shot's lamps are on,
                                ; and off (3 times a second, sim/ffui.js)
FFJ_SPINQ   equ 10              ; word: a quarter turn of a spinner (spin_a)
FFJ_SPINB   equ 12              ; word: the spin_v over which it is a blur
FFJ_PLDY    equ 14              ; word: offset in the chunk of nine bytes, a
                                ; pull of the plunger each (0 at rest .. 8):
                                ; the card's lines the BALL is drawn lower
                                ; while that pose shows and it lies on the
                                ; plunger (props.json's ball_dy; FLIPPER-SPEC
                                ; 58.3)
FFJ_FLS     equ 16              ; word: offset in the chunk of FFBK_* (FLIPPER-
                                ; SPEC 80), or 0: the first FFJ_NFLIP sprites
                                ; are not on the plate, in whole boxes
FFJ_PAIR    equ 18              ; word: offset in the chunk of the sprites
                                ; whose boxes MEET: a count byte, then a
                                ; pair of sprite numbers each, low first
FFJ_FL      equ 20              ; five rows of 4 bytes: an event, the first
                                ; lamp it flashes (+ its argument; with bit 7
                                ; that lamp whatever the argument), word: the
                                ; steps the flash lasts
FFJ_NFLIP   equ 3               ; the flippers
FFJ_NLAMP   equ 44              ; the lamps, in sim/ffui.js's numbering
FFJ_MAXSPR  equ 72              ; sprites a card may have
FFJ_MAXSPR2 equ 104             ; ...and a CGA or a Hercules, whose lamps are
                                ; boxes, in a table with 640K's engine
FFJ_BYTES   equ 3072            ; ...and the most the chunk may be (a video
                                ; module keeps a copy)...
FFJ_BYTESV  equ 1928            ; ...and the most of it the VGA's module does: up to
                                ; FFBK_PLAY's bytes, or all (Event Horizon's 1,927;
                                ; tools/fftable.py refuses more)
FFBK_N      equ 0               ; word: how many sprites are not on the plate, the
                                ; first ones, flippers all (FFJ_MAXFL at most)
FFBK_PAIR   equ 2               ; word: 0, or - the VGA alone - THEIR POSES ARE
                                ; KEPT IN BANDS (ffband.inc): FFJF_AT of one is
                                ; its box CLEAN, the plate with no flipper, and
                                ; after the pairs at FFJF_ROWS come FFBD_SIZE
                                ; bytes a pose
FFBK_LOOSE  equ 4               ; word: 0, or offset of THE LOOSE SPRITES
                                ; (FLIPPER-SPEC 81; ffloose.inc), FFLO_*
FFBK_PLAY   equ 6               ; word: what only the engine reads (past what
                                ; a module copies: FFKY_*, ffk640a.inc)
FFBK_SEG    equ 8               ; word: 1, on the Hercules: those sprites' poses
                                ; are in FFL_MAP1's segment, behind the regions;
                                ; n: and those of the n - 1 props after them
FFBK_PAL    equ 10              ; word: the VGA: 0, or THE PALETTE BY STATE's
                                ; block in the ball's chunk (FLIPPER-SPEC 82;
                                ; ffvpal.inc). The CGA: 0, or offset here of a
                                ; pair of bytes a look - 3D8h, 3D9h
FFBK_SIZE   equ 12
; THE SPLIT PALETTE (FLIPPER-SPEC 111, 114; ffvsplit.inc): FFBK_PAL = 0FFFFh, and the
; block is at the front of FFL_BALL1's segment, which has no second ball in it. Entries
; 48 to 63 and 192 to 255 are one end of the table's in the lines above FFZ_TOP1, the
; other's from FFZ_LOW0 on
FFZ_TOP1    equ 200
FFZ_LOW0    equ 424
FFZ_LOW     equ 1               ; an end...
FFZ_TOP     equ 2               ; ...and the other; 0 is both
FFZB_ROOM   equ 0               ; words, places in the block: room for A BANK, an end's
                                ; 80 colours as the DAC takes them (48 up, then 192
                                ; up), and behind it for the lamps' own
FFZB_ON     equ 2               ; ...the lamps' colours lit, and dark: every group's,
FFZB_OFF    equ 4               ; one after another
FFZB_BALL   equ 6               ; ...the ball's sixteen, and those of its flare,
FFZB_FLARE  equ 8               ; FFZB_NFL frames of them (bytes: how many, and the
FFZB_NFL    equ 10              ; refreshes one stands)
FFZB_TFL    equ 11
FFZB_GRP    equ 12              ; FFZ_NG groups, FFZU_SIZE bytes each; behind them the
                                ; LOOKS, FFZL_SIZE bytes a group each
FFZU_AT     equ 0               ; bytes: its first entry, its colours (24 at most),
FFZU_N      equ 1
FFZU_END    equ 2               ; ...whose it is: FFZ_LOW, FFZ_TOP or 0
FFZU_FR     equ 3               ; ...its frames
FFZU_SIZE   equ 4
FFZL_SRC    equ 0               ; word: its first frame's colours in this look...
FFZL_TICKS  equ 2               ; ...byte: the refreshes one stands
FFZL_SIZE   equ 4
; the groups, in their order (tools/ffesc.py GROUPS)
FFZ_NART    equ 5               ; the art, in three; its sixteen of the low end, of the
FFZ_GBALL   equ 5               ; top; the ball
FFZ_GLAMP   equ 6               ; the lamps' groups
FFZ_NLG     equ 9
FFZ_GCYC    equ FFZ_GLAMP + FFZ_NLG ; what turns by the clock
FFZ_NCYC    equ 9
FFZ_GST     equ FFZ_GCYC + FFZ_NCYC ; what is shown by the state
FFZ_NST     equ 15
FFZ_NG      equ FFZ_GST + FFZ_NST
FFZ_NLOOK   equ 5
FFZB_LOOK0  equ FFZB_GRP + FFZ_NG * FFZU_SIZE
FFZ_NLAMP   equ 34
FFVP_LOOK   equ 80h             ; FFV_PAL with AL this, before the sync: ES:SI =
                                ; FFPL_*, what the state wants of the colours
FFPL_LOOK   equ 0               ; byte: 0 to 3 VIDEO's four, 4 Turbo, 5 BOOT, 6 to
                                ; 9 SCREEN SAVER by VIDEO, 10 tilt
FFPL_HOLD   equ 1               ; byte: no run moves (HALT)
FFPL_WAKE   equ 2               ; word: the runs awake, a bit each
FFPL_HIT    equ 4               ; byte: another number each time the ball is struck
FFPL_HEAT   equ 5               ; byte: 0 to 3
FFPL_NEW    equ 6               ; byte: what may differ from the last image's -
FFPL_NRUN   equ 1               ; ...the runs, their times
FFPL_NLAMP  equ 2               ; ...the lamps
FFPL_BUSY   equ 4               ; ...and this image has much to do: no run steps in
                                ; it, and one group of the rest is made
FFPL_MARCH  equ 16              ; ...and, there: runs that go by the engine (FFPL_MF)
FFPL_SAME   equ 8               ; ...and, a table with ends: all else is as it was told
FFPL_MUL    equ 7               ; 13 bytes: a run's time a step, in sixteenths
FFPL_Q      equ 20              ; 98 bytes: entries 158 up, how lit: 0 to
FFPL_LIT    equ 16              ; ...this; more: halfway to white
FFPL_SIZE   equ FFPL_Q + 98
; ...and to a table with ends, whose looks and runs are FFZ_*'s:
FFPL_BACK   equ FFPL_HEAT       ; byte: 1, what turns turns the other way
FFPL_FR     equ FFPL_Q          ; FFZ_NST bytes: the frame each group by state shows
FFPL_ON     equ FFPL_FR + FFZ_NST ; a byte a group of lamps, a bit each: lit...
FFPL_WHITE  equ FFPL_ON + FFZ_NLG ; ...and, of the first two, white
FFPL_ZSIZE  equ FFPL_WHITE + 2 + (FFZ_NST + FFZ_NLG) % 2
FFPL_MF     equ FFPL_ZSIZE      ; FFZ_NCYC bytes, with FFPL_MARCH: 0, or the frame a run is
                                ; to show and 1, in every image (its WAKE bit is off)
FFV_SKIN    equ 82h             ; FFV_POSE with AH this, the VGA's: AL = which ball
                                ; is drawn from this image on, 0 or 1 (FLIPPER-
                                ; SPEC 83; FFL_BALL1 is the second's frames, the
                                ; same poles). Before FFV_BALLC
FFV_CSET    equ 81h             ; FFV_POSE with AH this, the CGA's: AL = the look,
                                ; whose two registers go at the next sync
FFLO_FIRST  equ 0               ; word: the first sprite of theirs, two a slot
FFLO_NSLOT  equ 2               ; byte: slots (FFLO_MAX at most)
FFLO_NPIC   equ 3               ; byte: pictures
FFLO_PICS   equ 4               ; word: offset of FFLP_SIZE bytes a picture
FFLO_SLOTS  equ 6               ; ...then the slots, FFLS_SIZE bytes each
FFLO_MAX    equ 5
FFLS_CW     equ 0               ; byte: THE CELL, where a slot's picture is made:
FFLS_CH     equ 1               ; ...bytes a line, lines...
FFLS_C      equ 2               ; ...word: its place - on the VGA in VRAM, 80 to
                                ; a line; else in the pose store's segment
FFLS_S0     equ 4               ; words, the VGA's: two places, in turn, for the
FFLS_S1     equ 6               ; plate under the thing
FFLS_SIZE   equ 8
FFLP_W      equ 0               ; a picture: bytes a line, lines...
FFLP_H      equ 1
FFLP_HX     equ 2               ; signed bytes: from its left edge to its place,
FFLP_HY     equ 3               ; world pixels; from its first line, card lines
FFLP_DATA   equ 4               ; word: the VGA, in the ball's chunk: two words,
                                ; its shape and its pixels, as ffv_planes reads
                                ; a frame of the ball's (89). The others, in
                                ; the pose store's segment: W x H of mask (a
                                ; set bit keeps the table), then of picture
FFLP_SIZE   equ 6
FFV_LOOSE   equ 80h             ; FFV_POSE with AH this: AL = a slot, DX = the
                                ; picture (0FFh: away; FFLX_BALL + n: frame n
                                ; of the ball), CX = its place's x, world
                                ; pixels, SI = its card line. BEFORE FFV_ROWS
                                ; and FFV_BALLC, as a pose is
FFLX_BALL   equ 0100h
FFBC_SRC    equ 0               ; word: from FFJ_STORE (once in, from 0)
FFBC_DST    equ 2               ; word: on the glass (VRAM)
FFBC_W      equ 4               ; byte: addresses a row, FFBC_MAXW at most, and
FFBC_H      equ 5               ; byte: rows, FFBC_MAXH (once in, a word: its code)
FFBC_SA     equ 6               ; byte: from a row's end to the next, in the store
FFBC_DA     equ 7               ; byte: ...and on the glass
FFBC_SIZE   equ 8
FFBC_MAXW   equ 14
FFBC_MAXH   equ 16
FFBD_N      equ 0               ; a pose's bands: byte, how many (1 up)
FFBD_B      equ 2               ; ...FFBD_MAX of FFBB_SIZE, top first
FFBD_MAX    equ 3
FFBB_X      equ 0               ; a band: byte, byte: its first byte and line
FFBB_Y      equ 1               ; in the flipper's box...
FFBB_W      equ 2               ; ...its bytes a line, its lines
FFBB_H      equ 3
FFBB_AT     equ 4               ; ...word: its bytes, from FFJ_STORE
FFBB_SIZE   equ 6
FFBD_SIZE   equ FFBD_B + FFBD_MAX * FFBB_SIZE
FFJ_MAXFL   equ 4               ; sprites that are not on the plate, at most
FFJD_KIND   equ 0               ; FFJK_*
FFJD_A      equ 1               ; EVENT: the event's code. DROP: the target
FFJD_B      equ 2               ; EVENT: its argument
FFJD_C      equ 3               ; EVENT: frames it is shown in pose 1
FFJD_CLASS  equ 4               ; FFJC_*: how soon a change must be on the glass
FFJD_MEETS  equ 5               ; 1: its box meets another sprite's - never
                                ; the wheel's, and promoted with its fellows
FFJD_SIZE   equ 6
FFJC_MUST   equ 0               ; in the image it happens in (it changes what
                                ; the ball can hit, or it is a flipper)
FFJC_FAST   equ 1               ; the next image at the latest (a struck prop)
FFJC_SLOW   equ 2               ; from the wheel's time; promoted after
FFJC_AMB    equ 3               ; FFW_PRO frames due (SLOW), twice that (AMBIENT)
FFJK_FLIP   equ 0               ; a flipper: its pose is the model's angle
FFJK_EVENT  equ 1               ; pose 1 for FFJD_C frames after the event
FFJK_DROP   equ 2               ; pose 1 while its bit of the bank is set
FFJK_LAMP   equ 3               ; lamp FFJD_A: its pose is ffe_lamps's answer
FFJK_SPIN   equ 4               ; spinner FFJD_A: a quarter by spin_a, or a blur
FFJK_PLUNGE equ 5               ; the plunger: nine poses, by the charge; and
                                ; its way back after a launch (58.3)
FFJK_MOON   equ 6               ; the moon at place FFJD_A: away, here, and hit
                                ; for FFJD_C frames after FFEV_MOON
FFJK_HOLE   equ 7               ; the hole's ring: open, blinking for a lock
FFJK_MOOD   equ 8               ; THE TABLE'S MOOD (FLIPPER-SPEC 32): pose 1
                                ; while mode FFJD_A runs (Lights Out). Not a
                                ; box: FFJF_W = 0, and on the VGA FFJF_H =
                                ; 0FFFFh - FFJF_X the first palette entry,
                                ; FFJF_Y how many, each taken to FFJF_AT >>
                                ; FFJF_ROWS of itself over a few palette
                                ; windows; on the CGA the colour select's
                                ; intensity; the Hercules has none
FFJK_SCOOP  equ 9               ; an orbit foot's scoop, FFJD_A its side: pose
                                ; 1 for FFJD_C frames from a ball being fed -
                                ; over that foot and going down
FFJK_LOCK   equ 10              ; a LOCKED PROBE beside the hole, FFJD_A which:
                                ; pose 1 while FFJD_A < locks (FLIPPER-SPEC 62)
FFJK_DISK   equ 11              ; the accretion disk, where no palette turns it: its
                                ; FFJD_A poses in turn, FFJD_B steps each, while the
                                ; Singularity runs and no ball moves (94.4)
FFJF_X      equ 0               ; the box: its first byte...
FFJF_Y      equ 2               ; ...its first line (whole card rows)...
FFJF_W      equ 4               ; ...bytes a line...
FFJF_H      equ 6               ; ...and lines
FFJF_AT     equ 8               ; its pose 0, from FFJ_STORE; W x H a pose
FFJF_ROWS   equ 10              ; offset in the chunk: a pair of bytes a pose,
                                ; the lines of the box the flipper itself is
                                ; on - the first, and the one past the last
; ...and a LAMP (the VGA; FFJF_W = 0): FFJF_X and FFJF_Y are its two palette
; entries, core and halo; FFJF_AT the offset in the chunk of six bytes a pose,
; the two colours as the DAC takes them
FFJF_SIZE   equ 12
%assign FFO_N 0
%macro FFO 2                    ; a name and its bytes
FFO_%1 equ FFO_N
 %assign FFO_N FFO_N + (%2)
%endmacro
    ; what the engine reads, for every table alike; a table's own follow
    FFO FLIP, 4 * FFF_SIZE      ; (a table with three leaves the last)
    FFO GATE, FFH_SIZE          ; a patch over the map that comes and goes: its
                                ; rows are the ones a fast move asks about...
    FFO BANK, 8                 ; ...and the drop bank's: x0, y0, x1, y1
; the region ids the model names (ehcollide.REG), a byte each
%macro FFOR 1-*
 %rep %0
    FFO R_%1, 1
  %rotate 1
 %endrep
%endmacro
    FFOR SLING_L, SLING_R, BUMPER1, STANDUP1, STANDUP4
    FFO PAD0, FFO_N & 1
FFO_SHARED  equ FFO_N
FFO_CAP     equ 640             ; the room the engine has for a table's

; --- FFC_TRIG ------------------------------------------------------------------
FFG_SIN     equ 0               ; 1024 words, 1.14 (COS is SIN a quarter on)
FFG_ATAN    equ 2048            ; 1024 bytes: [(ay << 5) | ax] -> 0..16
FFG_NORMX   equ 3072            ; 64 words, 1.14
FFG_NORMY   equ 3200
FFG_SIZE    equ 3328

; --- the model's input byte and its states (ffsim.py) --------------------------
FFI_LEFT    equ 1
FFI_RIGHT   equ 2
FFI_PLUNGE  equ 4
FFI_NL      equ 8
FFI_NR      equ 16
FFI_NU      equ 32
FFST_PLAY   equ 0
FFST_HOLE   equ 1
FFST_WORM   equ 2
FFST_DRAINED equ 3
FFST_OVER   equ 4

; the model's events (ffsim.py's EV_*; tools/fftable.py refuses a table when
; one of these has moved there)
%assign FFEV_N 1
%macro FFEV 1-*
 %rep %0
FFEV_%1 equ FFEV_N
  %assign FFEV_N FFEV_N + 1
  %rotate 1
 %endrep
%endmacro
    FFEV WALL, BUMPER, SLING, STANDUP, DROP, TOPLANE, SPIN, ORBIT, ARCH, HOLE
    FFEV WORM, RAMP_IN, RAMP_DONE, RAMP_BACK, INLANE, OUTLANE, KICKBACK, DRAIN
    FFEV LAUNCH, MOON, FLIP, FEED, NUDGE, EJECT, SERVE, LOCK, MODE, SINGULARITY
    FFEV HORIZON, LANES, ORBIT_DONE, OVER, SAVED, TILT, PLUNGE, SKILL, MODE_END
    FFEV BALL_END, JACKPOT
%ifdef FF_TABINC
%include FF_TABINC              ; the table's half: its constants, its props' places,
%endif                          ; its events from 40
FFMAT_WALL  equ 1               ; a cell's material (bits 7-6)
FFMAT_RUBBER equ 2
FFMAT_KICK  equ 3

; =============================================================================
; SHELL - THE DESKTOP WINDOW (FLIPPER-SPEC 57). Everything from here to the
; file's end is the shell's: its part (apps/flipper/ffshell.asm, kind 'S'),
; the block the spine keeps for it, the settings file and the table file's
; picture chunk. tools/ffshart.py and tools/fftable.py read these values.
; =============================================================================
FFC_SHOT    equ 26              ; a table's PICTURE for the window, one a
                                ; desktop: FFD_CARD = FFK_VGA four planes of
                                ; FFD_A x FFD_B pixels in the desktop's
                                ; sixteen colours (plane 0 first, a row
                                ; FFD_A / 8 bytes), FFK_CGA and FFK_HERC one
                                ; bit a pixel, a set bit lit. They are the
                                ; file's LAST chunks (tools/ffshart.py relies
                                ; on it to write a preview table)

; --- the shell's verbs (FFM_KIND 'S'). Every one: ES:DI = the spine's block
; (FFSB_*), SI = the window; -> AX = FFSA_*, what the spine is to do next ----
FFSH_PAINT  equ 0               ; W_PAINT: the whole face (the kernel has
                                ; laid the ground and armed the clip). AX = 1
                                ; from the spine: its own ground first
FFSH_KEY    equ 1               ; W_ONKEY: AX = the key
FFSH_CLICK  equ 2               ; W_ONCLICK: CX, DX = the point
FFSH_DRAG   equ 3               ; W_ONDRAG: CX, DX = the point
FFSH_UP     equ 4               ; W_ONMOUSEUP: CX, DX = the point
FFSH_ABOUT  equ 5               ; WC_ABOUT: the About card, up
FFSH_NEWPIC equ 6               ; the picture in the buffer changed (or went):
                                ; the selection's parts of the face, again
FFSH_NVERB  equ 7
FFSH_BUFP   equ FFM_VERB + 2 * FFSH_NVERB ; the shell's header: word, the
                                ; offset of its FFSH_BUFSZ-byte buffer - a
                                ; table's first sectors while the spine
                                ; reads them, then the picture, unpacked
FFSH_BUFSZ  equ 17408           ; the biggest picture (15,360 bytes: 160 x
                                ; 192 in four planes) and a 2KB read above it
FFSH_HEADB  equ 2048            ; a table's first bytes, read for its name and
                                ; its directory (126 entries: one read)
FFSH_CW     equ 608             ; the window's content: its width on every
FFSH_HT     equ 280             ; desktop, and its rows on a 480-line one...
FFSH_HM     equ 210             ; ...a 350 (the Hercules's 348)...
FFSH_HS     equ 155             ; ...and a 200
FFSH_BARX   equ 168             ; the launch's bar, on the status line: this
FFSH_BARR   equ 592             ; far in from its text, to this x
FFSA_NONE   equ 0               ; FFSH_*'s answers: nothing
FFSA_PLAY   equ 1               ; ...play the selected table
FFSA_SEL    equ 2               ; ...the selection moved: its picture, please
                                ; (then FFSH_NEWPIC)
FFSA_SAVE   equ 3               ; ...the settings changed: write them
FFSA_RELOAD equ 4               ; ..."Reload tables" (FLIPPER-SPEC 85.5)

; --- the spine's block for the shell: what outlives the shell part, which is
; dropped for a game's length ---------------------------------------------------
FFSB_CARD   equ 0               ; byte: FFK_* the game runs on here (0FFh: no
                                ; display here can run it)
FFSB_ART    equ 1               ; byte: FFK_* of the picture this desktop
                                ; shows (VGA: four planes; an EGA shows it too)
FFSB_NTAB   equ 2               ; byte: tables found beside the package
FFSB_SEL    equ 3               ; byte: the one selected
FFSB_FLAGS  equ 4               ; byte: FFSBF_*
FFSB_ERR    equ 5               ; byte: the last launch's answer (FFERR_*)
FFSB_PAGE   equ 6               ; byte: 0 the tables, 1 the options
FFSB_DMODES equ 7               ; byte: the card's ways of writing the
                                ; display's lines (2; the Hercules 3)
FFSB_LAST   equ 8               ; dword: the last game's score
FFSB_PICW   equ 12              ; word: the picture in the shell's buffer...
FFSB_PICH   equ 14              ; ...its rows (0: there is none)
FFSB_EMSG   equ 16              ; word: offset IN THE SPINE of the launch's
                                ; answer as a sentence (FFSB_ERR not 0)
FFSB_STX    equ 18              ; word, word: where the status line is in the
FFSB_STY    equ 20              ; content - the SHELL's, written at every verb:
                                ; a launch's "Loading" and its bar go there
FFSB_TIDX   equ 22              ; FFSB_MAXTAB bytes: a listed table's record
                                ; in the settings (FFY_TAB)
FFSB_MAXTAB equ 8
FFSB_MSG    equ 30              ; byte: the status line's sentence, the shell's own
                                ; (FFSM_*; 0 none)
FFSB_AWAY   equ 31              ; byte: 1 the disk in the drive is not the game's
FFSB_RATE   equ 32              ; byte: the ball's rate for this launch, FFS_RATE2 or
                                ; 0, and byte: FFYO_QUICK or 0 - the SHELL's, as it
                                ; answers FFSA_PLAY
FFSB_CFG    equ 34              ; the settings file's image (FFY_*)
FFSM_CHANGE equ 1               ; ...change the disk, press again
FFSM_GAME   equ 2               ; ...the game's own is wanted first
FFSM_NODISK equ 3               ; ...none that can be read
FFSM_BAD    equ 4               ; ...a .FFT here is not one this build reads
FFSM_KEPT   equ 5               ; ...scores wait for the game's disk
FFSM_CLOSE  equ 6               ; ...and the window is closing on them
FFSM_PART   equ 7               ; ...the game's parts would not come
FFSM_NOWR   equ 8               ; ...a score was not written: the disk would not take it
FFSM_N      equ 8
FFSBF_PLAYED equ 1              ; FFSB_LAST is a game's
FFSBF_NOFINE equ 4              ; the card has no fine scroll: an EGA
FFSBF_EGA   equ 2               ; the desktop is 350 lines: the picture's rows
                                ; were thinned to three in four
FFSBF_SET   equ 8               ; an option was changed and is not owed a write yet: the
                                ; page's Done says so, or the close (ff_onclose)

; --- the settings file, SYSTEM\APPDATA\FLIPPER.CFG (SPEC.md 19.9) --------------
FFY_MAGIC   equ 0               ; 'FFY', then FFY_VER
FFY_VER     equ 1
FFY_SND     equ 4               ; byte: ffsnd.inc's FS_M_* (the device)
FFY_MUS     equ 5               ; byte: 1 the music plays
FFY_SET     equ 6               ; byte: FFS_RATE2 | FFS_FINE, as the link takes,
FFYO_BALL5  equ 16              ; and the options a game is made with, the high
FFYO_STRICT equ 32              ; four bits (FLIPPER-SPEC 95.5; FFL_SET's high
FFYO_LOOSE  equ 64              ; byte): five balls; the tilt, one of two or
FFYO_KEYS2  equ 128             ; neither; the arrows flip
FFYO_HALF   equ 4               ; THE BALL EVERY REFRESH: FFS_RATE2 the player's yes,
                                ; this their no, neither: by the machine
                                ; (FLIPPER-SPEC 101.3)
FFYO_QUICK  equ 1               ; (FFL_SET's high byte alone: not fast enough for
                                ; every refresh, and time to spare at half)
FFY_DLINE   equ 7               ; byte: the display's lines - 0 as the table
                                ; has them for the card (FFP_DMODE), else 1 +
                                ; the way: every line, every other, one in
                                ; three
FFY_SELN    equ 8               ; 8 bytes: the table last selected (its stem)
FFY_TAB     equ 16              ; FFY_NTAB records of FFYT_SIZE
FFY_NTAB    equ 20              ; (8 before FLIPPER-SPEC 85.5: FFY_SIZE8, read still)
FFY_SIZE8   equ FFY_TAB + 8 * FFYT_SIZE
FFYT_FILE   equ 0               ; 8 bytes: the file's stem, space padded (a 0
                                ; first: the record is free)
FFYT_FSIZE  equ 8               ; dword: the file's size when the name was read
FFYT_BEST   equ 12              ; dword: the best score on it
FFYT_NAME   equ 16              ; 16 bytes: the table's name, NUL padded
FFYT_SIZE   equ 32
; ...and behind the records, ONE table's picture and needs: the one the window opens
; on, so that an opening reads its picture and not its head first (FLIPPER-SPEC 93.5)
FFY_PICR    equ FFY_TAB + FFY_NTAB * FFYT_SIZE ; word: its record's number + 1; 0 none
FFY_PICN    equ FFY_PICR + 2    ; 4 bytes: the file's FFT_NEED
FFY_PICE    equ FFY_PICN + 4    ; FFD_SIZE bytes: the directory entry of its picture,
                                ; for the desktop that last read it
FFY_SIZE20  equ FFY_PICR        ; (a file of before: 656 bytes, read still)
FFY_HI      equ FFY_PICE + FFD_SIZE ; ...and behind that THE REST OF THE THREE BEST, a
FFYH_SIZE   equ 17              ; record's 17 bytes (FLIPPER-SPEC 95.4): the best's
                                ; three letters (0: no name), the second score and
                                ; its letters, the third and its
FFY_SIZE680 equ FFY_HI          ; (a file of before)
FFY_SIZE    equ FFY_HI + FFY_NTAB * FFYH_SIZE ; 1,020: not a sector multiple, so a
                                ; rewrite is in place (apps/os88data.inc)
FFSB_SIZE   equ FFSB_CFG + FFY_SIZE
