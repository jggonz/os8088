; =============================================================================
; os8088 - apps/flipper/ffescb.inc - ESCAPEMENT's SHOW BY NUMBER (docs/FLIPPER-SPEC.md
; 115, 116): its displays' pages and the values they have, its songs, the effects no event
; makes, its lamps as attract counts them. Included by ffesc.asm; tools/ffescshow.py reads
; these lines and packs the pages, the songs and the effects in this order, and refuses
; when a name here is not in their sources (escenes.json, emusic.py's SONGS, sfx.map).
; =============================================================================

; --- the pages (esc/clips/escenes.json's, by its names), in the order the file has them
%assign FFWP_K 0
%macro FFWP 1-*
 %rep %0
FFWP_%1 equ FFWP_K
  %assign FFWP_K FFWP_K + 1
  %rotate 1
 %endrep
%endmacro
    FFWP OPEN1, OPEN2, OPEN3, HOLD, STAND, JOB1, JOB2, JOB3, JOB4, JOB5, WORK
    FFWP OCLOCK, OCLOCK2, CATCHSET, HOOT, SONG1, SONG2, SONG3, PLAYING
    FFWP RAIL1, RAIL2, RAIL3, SLIP, CLIMB, TOOWL, CLAW, SIDING, HUNT, TICKS
    FFWP MOUSEP, UNDER, LATCHED, UNLATCHED, MICE, MSTART, STRIKE, UP, AGAIN
    FFWP CAUGHT, TURNBACK, FORWARD, SAVED, WARN, TILTED, OVER, HIGH, NEWHIGH
    FFWP ATITLE, ATPLAY, ATHELP
    FFWP AWAKE, BEGUN, AWAY

; --- the values they show: long numbers, then short ones, then words
FFWV_SCORE  equ 080h
FFWV_HIGH   equ 081h
FFWV_POINTS equ 082h
FFWV_BALL   equ 083h            ; (no comma from here)
FFWV_BALLS  equ 084h            ; a game's: the options
FFWV_DID    equ 085h            ; the page's job, or the one she asks for
FFWV_NEED   equ 086h
FFWV_HOUR   equ 087h
FFWV_WORK   equ 088h            ; the night's work, of 60
FFWV_SECS   equ 089h
FFWV_TIME   equ 08Ah            ; what is left of midnight, of 60
FFWV_STROKES equ 08Bh
FFWV_NIGHT  equ 08Ch
FFWV_BACK   equ 08Dh
FFWV_LEFT   equ 08Eh
FFWV_PULL   equ 08Fh            ; how far the shaft is wound, of 60
FFWV_N      equ 090h
FFWV_J0     equ 091h            ; 1: that job is done
FFWV_J1     equ 092h
FFWV_J2     equ 093h
FFWV_J3     equ 094h
FFWV_J4     equ 095h
FFWV_JOB    equ 096h            ; (words from here)
FFWV_SONG   equ 097h
FFWV_COUNT  equ 098h            ; never shown: a "word" that is another when DID or NEED is
FFWV_WHEN   equ 099h            ; ...when NIGHT or HOUR is

; --- its songs (esc/music/emusic.py's SONGS). The first three are the box's, PICK's 0 to
; 2, and have an order table for each of FFZM_NFIT fittings: the lid down, the song's
; thirty seconds, and that again. `midnight` has one for each of the three.
; EVERY FITTED SONG HAS FFZM_NFIT TABLES (tools/ffescshow.py), and [ffe_fit] is never
; more than FFZM_NFIT - 1: there is no pair of a song and a fitting that plays garbage
FFZM_CLOCK  equ 0
FFZM_KING   equ 1
FFZM_MIDNIGHT equ 3
FFZM_ATTRACT equ 4
FFZM_BEST   equ 9
FFZM_BACK0  equ 12              ; ...+ the song last chosen
FFZM_NFIT   equ 3
FFZM_UNDER  equ 0               ; the box's songs' fittings
FFZM_PLAY   equ 1

; --- the effects of sfx.map's rows with no event: FFC_SFX's pairs behind the events',
; the engine's three first (FFSO_FLIPL, _FLIPR, _FLIPDN)
FFZE_TOP    equ 3               ; the left key, when the high flipper is the one in view
FFZE_CLAW   equ 4               ; ...and the right one
FFZE_WIND   equ 5
FFZE_JOINT  equ 6
FFZE_STOPPED equ 7              ; a game's first launch

; --- attract's lamps (FFC_ATTRACT; esc/eshow.py), a byte each in [ffzq_lit]: 1, lit. In
; the order esc/out/esc-props.json has them on the floor
FFZL_LEVER  equ 0               ; 3: the lamp over each lever
FFZL_DEST   equ 3               ; 3: the same, by the lower display
FFZL_WISH   equ 6               ; 3: what she wants
FFZL_SONG   equ 9               ; 3
FFZL_BACK   equ 12              ; 3: the turn backs
FFZL_JOB    equ 15              ; 5: the night's work
FFZL_KEYL   equ 20              ; 3, top to bottom
FFZL_KEYR   equ 23              ; 3
FFZL_N      equ 26
