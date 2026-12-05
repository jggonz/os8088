; =============================================================================
; os8088 - apps/cyclone/cyclone.asm
;
; Cyclone 88 (SPEC.md 67) - a Tempest 2000 clone, and the tree's second
; vector-ish arcade game after Missile Command. A .o88 at org 0 that owns a
; segment (SPEC.md 20.1), prefix `cy_`, embedded icon, one worker task.
;
; WHAT MAKES A TUBE SHOOTER AFFORDABLE ON A 4.77MHz 8088
;
; Tempest is a vector game: the arcade redraws its whole web every frame
; because a vector monitor has no other mode of operation. This machine
; cannot - PERFORMANCE.md Part 2 prices a `gfx_*` call at ~756us of ARRIVING
; whatever it draws, a `gfx_fill` at ~1.16ms nearly all of which is that
; floor, and a line-walk pixel at ~175us. A 16-lane web is 49 line segments
; of 40-80 pixels: drawing it ONCE is ~180ms. Per frame it is impossible, and
; no amount of tuning inside the primitives changes that by the order of
; magnitude required.
;
; So the web is drawn ONCE and never again, and the four decisions below all
; fall out of that:
;
;  - **The playfield is STATIC and the movers never touch it.** Every enemy,
;    shot and the player's claw is drawn strictly INSIDE its lane, clear of
;    the spoke lines that bound it - so erasing a mover to the background
;    colour cannot cut the web, and an erase is therefore one `gfx_fill`
;    rather than a repair. That single constraint is what removes the whole
;    save-under/repair machinery a sprite over static art would otherwise
;    need. The depth rings are drawn only at the far end, where nothing
;    travels. **It has to be ENFORCED at both ends of the tube**: inside it
;    by `cy_lanecap`, which bounds a mover by its lane rather than by the
;    depth ramp, and on the lip by `cy_lip_build`, because CY_TOPD is a SCALE
;    and a scale clears nothing on a web whose rim edge runs radially - the
;    flat ribbon put the claw exactly on the web at every window size.
;
;  - **A mover that did not move is not drawn.** `cy_mv_step` compares the
;    rounded screen rect against the one on the glass and returns early when
;    they match, which at low depth (where an enemy advances a fraction of a
;    pixel a frame) is most frames and most enemies.
;
;  - **A mover that DID move writes every pixel once** (SPEC.md 7.1.2's rule,
;    as Arkanoid's `ark_rsub` and Paint's `pt_ptr_sub` apply it): the new rect
;    is drawn FIRST and then only the part of the old rect the new one does
;    not cover is erased. Erase-then-draw would leave the shared pixels dark
;    for the length of the gap, which is PERFORMANCE.md's double-draw flash
;    and is plainly visible on the target machine.
;
;  - **The warp is the one thing that draws the web, and it PAYS ITSELF OFF.**
;    Level entry does not zoom a finished web; it EXTRUDES one, a few pixels
;    of every spoke per frame, through SPEC.md 5.6.7's resumable walk batched
;    into ONE `OSAPI_GFX_LSTEPV` call a frame. Nothing is ever erased during
;    it - the animation ACCUMULATES - so the frame cost is 17 block setups
;    plus the pixels actually laid (~20ms), it is smooth at 18fps, and when
;    it finishes the static playfield is already on the glass because drawing
;    it WAS the animation. The 180ms full-web draw is never paid as a lump.
;    Leaving a level replays the identical walks in the background colour, so
;    the erase visits exactly the pixels the draw visited (5.6.7's whole
;    point) and no remnant is possible.
;
; Everything else is bookkeeping around those four.
;
; WHAT CAME FROM TEMPEST 2000 (Jeff Minter / Llamasoft, Atari Jaguar, 1994)
; rather than from the 1981 arcade: the powerup progression is T2K's - the
; particle laser, the AI droid, the jump and the zapper are its four, they
; arrive as pickups dropped by kills rather than as a fixed loadout, and they
; ramp with the level so the player is measurably stronger at 10 than at 1.
; The score-attack furniture (the bonus at level end, the high-score scroll on
; the attract screen) is T2K's shape too. The enemy roster - flipper, tanker,
; spiker, fuseball, pulsar - and the web geometry are the original's, because
; T2K keeps them.
;
; Keys: left/right or A/D move, Space/Ctrl fire, Z superzapper, J jump,
;       F full screen, Esc leave it, P pause, N new game, Enter start.
; Mouse: the pointer picks the lane and the button fires. Both fire keys and
;       the button are read as LEVELS, so holding any of them repeats at
;       cy_fire's cooldown and holding the button steers as well (67.11.3).
; =============================================================================

%include "os88api.inc"

    OS88_HEADER 'CYCLONE 88', cy_entry, 1, OS88_STACK_256 | OS88_HIGH | OS88_HIGHMEM
                                ; THE WORKER'S STACK, declared
                                ; rather than defaulted (SPEC.md 8.7):
                                ; static 66 for cy_worker
                                ; over the 64-byte interrupt floor
                                ; that is 130, and 192 gives 1.48x

; --- embedded 16x16 icon (SPEC.md 20.2, flags bit 0) --------------------------
; The tube seen down its own axis: concentric rings converging on a vanishing
; point, which is the one picture that says "Tempest" at 16 pixels. The mask is
; the full square, so it sits on a clean white tile over the desktop dither
; rather than letting the dither show between the rings.
;
;   ################
;   #..............#
;   #.############.#
;   #.#..........#.#
;   #.#.########.#.#
;   #.#.#......#.#.#
;   #.#.#.####.#.#.#
;   #.#.#.#..#.#.#.#
;   #.#.#.#..#.#.#.#
;   #.#.#.####.#.#.#
;   #.#.#......#.#.#
;   #.#.########.#.#
;   #.#..........#.#
;   #.############.#
;   #..............#
;   ################
    OS88_ICON16
    dw 0xFFFF                       ; 16 mask rows - a solid white underlay
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF
    dw 0xFFFF                       ; 16 data rows - the black pixels
    dw 0x8001
    dw 0xBFFD
    dw 0xA005
    dw 0xAFF5
    dw 0xA815
    dw 0xABD5
    dw 0xAA55
    dw 0xAA55
    dw 0xABD5
    dw 0xA815
    dw 0xAFF5
    dw 0xA005
    dw 0xBFFD
    dw 0x8001
    dw 0xFFFF
    OS88_ICON16_END

; =============================================================================
; Constants
; =============================================================================

CY_MAXV     equ 16                  ; vertices in the widest web: a closed
                                    ; one has one a lane and wraps lane 15 onto
                                    ; vertex 0, an open one has one more than
                                    ; its lanes - so 16 lanes closed or 15 open,
                                    ; and CYSHAPE refuses anything wider. 16 is
                                    ; also what makes a vertex-table row 32
                                    ; bytes, a shift where it was a multiply
%if CY_MAXV * 2 != 32
  %error "cyclone: cy_vert and cy_lanepos shift by 5 (cy_build_verts by 4) for a CY_MAXV*2 row"
%endif
CY_PTMAX    equ 96                  ; the point list os88gfx.inc steps into
CY_MAXLANE  equ 16
CY_DEPTH    equ 16                  ; depth steps: 0 = the far end, 16 = the rim
CY_NDEPTH   equ 18                  ; ...plus CY_TOPD above it = 18 table rows

; THE DEPTHS A MOVER MAY OCCUPY. The two rings that ARE drawn - the far ring
; at depth 0 and the rim polygon at CY_DEPTH - are static art, and 67.1's
; whole scheme depends on a mover's erase never reaching either.
;
; So there is a depth ABOVE the rim, and the player sits there: CY_TOPD is
; outside the web looking down into it, which is Tempest 2000's claw rather
; than the original's, and it leaves the playfield cleaner because nothing the
; player does ever happens among the spokes. A fully ascended enemy arrives
; there too - it has climbed out of the tube and is on the lip with you.
;
; Nothing is ever DRAWN at CY_DEPTH itself (cy_dmap maps it to CY_TOPD), so a
; mover crossing the rim hops it in a single frame and the rim polygon is
; never touched.
CY_TOPD     equ 17                  ; on the lip: the player, and arrivals
; ...and the far end. FOUR, not two, and the two pixels are the whole reason:
; a lane's width is proportional to its ring's radius, so at depth 2 it is
; about 4px across while a mover with cy_lanecap's one pixel of air is still
; 3px wide - and the rounding put it on the spoke often enough to nibble the
; web. At depth 4 the lane is ~6px and the clearance is a pixel and a half
; either side. Verified by the incremental-vs-full-repaint diff, which is what
; this constant is really tuned against.
CY_FARD     equ 4

CY_HUD_H    equ 10                  ; score strip: an 8px cell and 2 of air
CY_MARGIN   equ 3

; The window this opens as. Deliberately smaller than the desktop band on
; every adapter (CGA's is 200-20-1 = 179 rows), because wm_fit clamps a
; template that does not fit and a clamped window is one whose layout the app
; did not choose. The playfield scales to whatever it actually gets.
CY_WIN_W    equ 320
CY_WIN_H    equ 200

CY_MINR     equ 12                  ; below this the web is unreadable; the
                                    ; layout refuses and the app says so

; --- movers -------------------------------------------------------------------
CY_MAXENEM  equ 10                  ; live enemies. The arcade's on-screen cap
CY_MAXSHOT  equ 6                   ; player shots in flight
CY_MAXESHOT equ 6                   ; enemy shots
CY_MAXPU    equ 3                   ; powerup pickups on the web at once
CY_PUGRACE  equ 4                   ; SPEC.md 67.24: frames a pickup stays
                                    ; collectable after it has left the glass -
                                    ; under a quarter second at 18fps. It was
                                    ; 15, and 0.8s is long enough to cross the
                                    ; web and collect from the far side, which
                                    ; is not sweeping by (67.24.2)
CY_PUNEAR   equ 0                   ; ...and how many lanes either side count.
                                    ; ZERO: the exact lane only (67.24.3). The
                                    ; reach below the lip turned out to be the
                                    ; half that was wanted, and this one was
                                    ; the half that made a sweep feel loose.
                                    ; Set it to 1 to have it back - the code is
                                    ; %if'd rather than deleted, so it costs
                                    ; nothing while it is off
CY_PUREACH  equ 1                   ; ...and how many DEPTH STEPS short of the
                                    ; lip it can already be taken, so the
                                    ; window is an AREA and not an instant
                                    ; with a timer bolted to it
CY_RIMSTEP  equ 14                  ; frames between rim steps: slow enough
                                    ; to be shootable, fast enough to matter
CY_MAXDBR   equ 8                   ; debris particles in the game-over burst
%ifndef CY_DRSTEP                   ; frames between the droid's hunting steps
CY_DRSTEP   equ 6                   ; - a third of a second at 18fps. `make
%endif                              ; DRSTEP=n` tries another

; Every mover on the web has a 10-byte "what is on the glass" block, and they
; live in one array so a full repaint can forget all of them in one loop.
CY_OB_E     equ 0
CY_OB_S     equ CY_OB_E  + CY_MAXENEM
CY_OB_ES    equ CY_OB_S  + CY_MAXSHOT
CY_OB_PU    equ CY_OB_ES + CY_MAXESHOT
CY_OB_D     equ CY_OB_PU + CY_MAXPU
CY_OB_PL    equ CY_OB_D  + CY_MAXDBR
CY_OB_DR    equ CY_OB_PL + 1       ; the AI droid - a claw, so it is drawn and
CY_NOBJ     equ CY_OB_DR + 1       ; repaired by exactly the player's code

; The droid is A SMALLER US (SPEC.md 67.9.3). Not a sixth aspect ratio - 67.9's
; five were spoken for and 67.9.1 had to fall back on hollow-vs-solid - but the
; claw's OWN silhouette at a smaller scale, which no enemy can ever collide
; with however many kinds arrive. Scale normally reads badly on a 1bpp adapter
; because there is nothing to judge it against; here there is, because both
; claws are pinned to the rim ring at CY_TOPD and are always side by side.
;
; 0x0203 against the claw's 0x0305: 7x5 against 11x7, with the SAME 2px walls,
; so it is plainly the same object and plainly smaller. Do not go below this.
; At half-width 2 the notch is 1px, and cy_lanecap's floor of 1 turns it into a
; 3x3 blob with no notch at all - which is exactly the "movers that are not
; there" the quarter-cap lesson in cy_lanecap records.
CY_DROIDEXT equ 0x0203
CY_OBSZ     equ 10                  ; bytes of "what is on the glass" per object

; Pixels of every walk laid per warp frame. 4 puts a 60-pixel spoke on screen
; in 15 frames - a little under a second at 18fps - and costs at most
; CY_MAXV block setups plus CY_MAXV*4 walk pixels, ~20ms of a 55ms tick.
CY_WARPK    equ 4

CY_HUDW     equ 24                  ; cells in the status strip
CY_MSGW     equ 24                  ; ...and in the banner
; The scroll's row PITCH, and it is 12 rather than the glyph's 8 so that
; consecutive lines have leading between them - at 8 the rows abut and two
; lines read as one overlapping block. 12 is also a multiple of 4, which is
; what keeps gfx_scroll on its fast path on Hercules (4 banks) and CGA (2)
; alike; an odd delta misses it on both (SPEC.md 5.5.1, and Note Pad's find
; panel is the precedent for choosing the height around that).
CY_SCRROW   equ 12
CY_SCRN     equ 4                   ; rows in the band
CY_SCRH     equ CY_SCRROW * CY_SCRN
CY_FIRECD   equ 3                   ; frames between shots while fire is held
CY_SCRT     equ 12                  ; frames between scroll steps. It was 3,
                                    ; which is a row every 165ms and faster
                                    ; than a name-and-score line can be read;
                                    ; then 6, and 12 is that halved AGAIN once
                                    ; SPEC.md 67.21.1's nineteen lines started
                                    ; arriving. A row every 660ms, so a line is
                                    ; on the glass for 2.6s of its four-row
                                    ; crossing and a whole cycle is ~16s
CY_SCRMAXC  equ 40                  ; the widest scroll row we will letter

; --- the model swatches (SPEC.md 67.21.2) ------------------------------------
; A scroll line may carry a PICTURE of the thing it names, and which picture is
; in the line's own first byte: 1..CYE_KINDS is that enemy kind, CY_SCRM_PU is
; the powerup box. In the text rather than in a parallel table indexed by line,
; because a table is a second place that has to agree about which line is which
; and this tree has paid for that shape twice already.
;
; The shapes are NOT redrawn here. cy_ekext and cy_ekcol are the tables the
; game itself draws an enemy from - and cy_pal REWRITES two of those pens for
; the live adapter (a dither class on VGA, white on 1bpp) - so reading them is
; what makes a swatch a picture of what you will actually meet rather than a
; second artist's impression of it.
CY_SCRM_PU  equ CYE_KINDS + 1       ; ...and the powerup, which is not a kind
CY_SCRMW    equ 2                   ; glyph cells a swatch reserves at the pen
CY_SCRM_SPL equ 0xFE                ; a line that IS the high-score table
CY_SCRM_END equ 0xFF                ; ...and the one that ends the list
CY_NHS      equ 5
CY_HSFSZ    equ 4 + CY_NHS * 7       ; magic, then a score and a name per row
CY_INITW    equ 12                  ; glyph cells the initials prompt spans

; enemy kinds, in the order the difficulty ramp introduces them
CYE_FLIPPER equ 0
CYE_TANKER  equ 1
CYE_SPIKER  equ 2
CYE_FUSEBALL equ 3
CYE_PULSAR  equ 4
CYE_KINDS   equ 5

; powerup kinds - Tempest 2000's four
CYP_LASER   equ 0                   ; particle laser: shots pierce
CYP_DROID   equ 1                   ; AI droid: an autonomous second gun
CYP_JUMP    equ 2                   ; jump: hop over what is on your lane
CYP_ZAP     equ 3                   ; an extra superzapper charge
CYP_LIFE    equ 4                   ; a spare life (SPEC.md 67.23.2)
CYP_KINDS   equ 5
CY_ZAPMAX   equ 3                   ; superzapper charges the HUD can show
CY_LIVEMAX  equ 9                   ; ...and lives, which is one HUD digit

; game states
CYS_TITLE   equ 0                   ; attract screen, animating
CYS_WARPIN  equ 1                   ; the web extruding into view
CYS_PLAY    equ 2
CYS_WARPOUT equ 3                   ; flying down the tube, web draining
CYS_DIE     equ 4                   ; the player's death throe
CYS_OVER    equ 5                   ; game over animation
CYS_PAUSE   equ 6

; --- the colour plan (SPEC.md 39.4) -------------------------------------------
; Everything is drawn on a black field, so a colour from the BLACK class
; (0..6) is INVISIBLE on Hercules and CGA - the trap SPEC.md 44.6 records and
; Missile Command's wave counter fell into. Every ink here is therefore from
; the WHITE class (12/14/15) or the DITHER class (7..11, 13), and the four
; things a player must tell apart - web, player, enemy, shot - are drawn from
; classes that stay apart once colour has reduced to three inks.
;
; A dithered 8x8 GLYPH loses half of each stroke, so text is white-class only.
CY_C_WEB    equ CLBLUE              ; dither - the web recedes behind everything
CY_C_WEBFAR equ CDGRAY              ; dither - the far rings, fainter still
CY_C_PLAYER equ CYELLOW             ; white
CY_C_SHOT   equ CWHITE              ; white
CY_C_ENEMY  equ CLRED               ; white
; ...AND A SMALL MOVER MUST NOT BE DITHERED AT ALL. These two are dither-class
; on purpose so that a 4bpp screen gets four distinguishable inks - but on the
; two 1bpp adapters a dither is a checkerboard keyed on (x+y)&1, so an object
; three pixels across loses half of itself and CHANGES WHICH HALF as it moves.
; It reads as movers flashing in and out of existence, which is what it is.
; SPEC.md 48.21 is the same finding about a one-pixel trail - "not a second
; ink, half a line" - and 39.4's classes are about big flat areas, not about
; objects this size. cy_pal swaps both for the white class on 1bpp, where the
; SHAPES (67.9's aspect ratios) are what tell the kinds apart anyway.
CY_C_ENEMY2 equ CLGRAY              ; dither - VGA only, see cy_pal
CY_C_ESHOT  equ CLMAGENTA           ; dither - VGA only, see cy_pal
CY_C_PU     equ CYELLOW             ; white
CY_C_TEXT   equ CWHITE              ; white - glyphs must never dither
CY_C_BG     equ CBLACK

; =============================================================================
; The web shapes (SPEC.md 67.2)
;
; A level's web is a closed or open polygon of rim vertices in a normalised
; -128..127 space with (0,0) at the vanishing point. The far end of the tube
; is the same polygon scaled toward that point, and every depth between is a
; scale in `cy_scale` - so ONE table of rim vertices describes the whole
; three-dimensional tube and there is no 3D arithmetic anywhere in this app.
;
; Descriptor: db nlanes, closed | form; then the STORED pairs of (db x, db y).
; nverts = nlanes for a closed web and nlanes+1 for an open one. A closed web
; wraps lane nlanes-1 back onto vertex 0; an open one does not, and the player
; hits a wall at each end.
;
; THE FORM IS WHAT SHIPS ONLY PART OF A WEB (SPEC.md 67.26). Seven of the eight
; are symmetric, and cy_build_verts' pass 0 derives the rest of the vertices
; from the stored ones, in the normalised space and before any scaling, so the
; table it scales is byte for byte the one a full listing would have given:
;
;  - CY_SH_ROT: a quarter turn. nlanes/4 pairs are stored and every later
;    vertex is the one nlanes/4 back turned by 90 degrees, (x,y) -> (-y,x).
;    The circle, the square, the plus and the star.
;  - CY_SH_MIR: a mirror in the vertical axis. nlanes/2 + 1 pairs are stored
;    and vertex i past them is vertex nlanes-i with x negated. The triangle
;    (closed) and the vee, the ribbon and the horseshoe (open).
;
; CYSHEND asserts the stored count against the form, so a pair added or lost
; is an assembly error and not a web with a vertex read out of the next one.
; =============================================================================
CY_SH_ROT   equ 2
CY_SH_MIR   equ 4

%macro CYSHAPE 3-4 0                ; label, nlanes, closed, form
  %if %2 + (%3 == 0) > CY_MAXV
    %error "cyclone: a web with more vertices than the tables hold (CY_MAXV)"
  %endif
  %if %4 == CY_SH_ROT
    %if %3 == 0 || (%2 % 4) != 0
      %error "cyclone: a quarter-turn web is closed and has 4n lanes"
    %endif
    %assign CYSH_K %2 / 4
  %elif %4 == CY_SH_MIR
    %if (%2 % 2) != 0
      %error "cyclone: a mirrored web has an even lane count"
    %endif
    %assign CYSH_K %2 / 2 + 1
  %else
    %assign CYSH_K %2 + (%3 == 0)
  %endif
  %xdefine CYSH_CUR %1
%1:
    db %2, %3 | %4
%endmacro
%macro CYSHEND 0
%[CYSH_CUR]_end:
  %if (%[CYSH_CUR]_end - CYSH_CUR - 2) != 2 * CYSH_K
    %error "cyclone: a web's stored pairs disagree with its form"
  %endif
%endmacro

; --- 0: the circle. Tempest's level 1, and the one every player learns on ----
    CYSHAPE cy_sh_circle, 16, 1, CY_SH_ROT
    db  100,   0
    db   92,  38
    db   71,  71
    db   38,  92
    CYSHEND                         ; ...then (0,100) round to (92,-38)

; --- 1: the square -----------------------------------------------------------
    CYSHAPE cy_sh_square, 16, 1, CY_SH_ROT
    db -100,-100
    db  -50,-100
    db    0,-100
    db   50,-100
    CYSHEND                         ; ...then (100,-100) round to (-100,-50)

; --- 2: the plus. Four inside corners, so a flipper can hide -----------------
    CYSHAPE cy_sh_plus, 12, 1, CY_SH_ROT
    db  -33,-100
    db   33,-100
    db   33, -33
    CYSHEND                         ; ...then (100,-33) round to (-33,-33)

; --- 3: the triangle ---------------------------------------------------------
    CYSHAPE cy_sh_tri, 12, 1, CY_SH_MIR
    db    0,-100
    db   25, -55
    db   50, -10
    db   75,  35
    db  100,  80
    db   50,  80
    db    0,  80
    CYSHEND                         ; ...then (-50,80) back up to (-25,-55)

; --- 4: the star -------------------------------------------------------------
    CYSHAPE cy_sh_star, 16, 1, CY_SH_ROT
    db  100,   0
    db   41,  17
    db   71,  71
    db   17,  41
    CYSHEND                         ; ...then (0,100) round to (41,-17)

; --- 5: the vee. OPEN - the player hits a wall at both ends ------------------
    CYSHAPE cy_sh_vee, 12, 0, CY_SH_MIR
    db -100, -80
    db  -83, -52
    db  -67, -23
    db  -50,   5
    db  -33,  33
    db  -17,  62
    db    0,  90
    CYSHEND                         ; ...then (17,62) up to (100,-80)

; --- 6: the flat ribbon. OPEN, and the level that reads most like falling ----
    CYSHAPE cy_sh_flat, 12, 0, CY_SH_MIR
    db -100,   0
    db  -83,   0
    db  -67,   0
    db  -50,   0
    db  -33,   0
    db  -17,   0
    db    0,   0
    CYSHEND                         ; ...then (17,0) out to (100,0)

; --- 7: the horseshoe. OPEN ---------------------------------------------------
    CYSHAPE cy_sh_uu, 12, 0, CY_SH_MIR
    db -100, -70
    db -100, -25
    db -100,  20
    db  -88,  55
    db  -60,  80
    db  -25,  92
    db    0,  95
    CYSHEND                         ; ...then (25,92) round to (100,-70)

CY_NSHAPE   equ 8
cy_shapes:
    dw cy_sh_circle, cy_sh_square, cy_sh_plus, cy_sh_tri
    dw cy_sh_star,   cy_sh_vee,    cy_sh_flat, cy_sh_uu

; --- cy_pal -------------------------------------------------------------------
; Pick the mover inks for the display THIS WINDOW is on.
;
; OSAPI_FSX_CAPS rather than OSAPI_VIDEO's DH, because DH answers about the
; PRIMARY display (SPEC.md 39.2.1) and on an extended desktop we may not be on
; it. EVERY BRANCH WRITES BOTH WAYS, which is Missile Command's mc_adapter
; rule: this is re-run when the window changes display, and a body that only
; ever SET the mono case would leave a machine that moved back to VGA on the
; mono palette for ever.
; -----------------------------------------------------------------------------
cy_pal:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).
    ; TWO DISPLAYS (SPEC.md 67.28): the WINDOW draws for its
    ; more restrictive display (OSAPI_WM_DISPLAY), and the full screen - a
    ; same-mode bracket on the display the window is mostly on - for that
    ; one, which OSAPI_FSX_CAPS answers. [cy_fsx] is set before the call
    ; that precedes the bracket
    mov bx, [cy_win]
    cmp byte [cy_fsx], 0
    je .win
    call OSAPI_FSX_CAPS             ; DL = that display's VID_* kind (no
                                    ; depth here: the bracket's own mode is
                                    ; 4bpp or better; a VESA desktop answers
                                    ; VID_VGA here, SPEC.md 120.5)
    cmp dl, VID_VGA
    je .colour
    cmp dl, VID_EGA                 ; planar at 640x350 too (SPEC.md 39.24)
    je .colour
    jmp short .mono
.win:
    push si
    call OSAPI_WM_DISPLAY           ; DH = the window's display's depth:
    pop si                          ; COLOUR IS DH >= 4, never the kind
    cmp dh, 4                       ; (SPEC.md 120.5, 39.35.7)
    jae .colour
.mono:
    mov al, CWHITE
    mov ah, CWHITE
    jmp short .have
.colour:
    mov al, CY_C_ENEMY2
    mov ah, CY_C_ESHOT
.have:
    mov [cy_c_e2], al
    mov [cy_c_es], ah
    mov [cy_ekcol + CYE_TANKER], al
    mov [cy_ekcol + CYE_SPIKER], al
    ret

; --- the perspective ladder ---------------------------------------------------
; scale[d] as a fraction of 256. Geometric at about 1.15 a step, which is what
; makes the far end crowd together and the tube read as depth rather than as a
; stack of rings. scale[16] = 256 puts the rim at the full radius.
; scale[d] as a fraction of 256, and 256 IS THE RIM. The last entry is above
; it: that is the lip the player stands on, and cy_layout shrinks the radius
; so the whole ladder including that entry fits the playfield.
CY_TOPSCALE equ 296
cy_scale:
    dw 26, 30, 35, 41, 48, 56, 65, 76, 88, 102, 118, 137, 158, 183, 208, 230
    dw 256                          ; CY_DEPTH  - the rim polygon
    dw CY_TOPSCALE                  ; CY_TOPD   - the lip, outside it

; =============================================================================
; Strings
; =============================================================================
cy_title        db 'Cyclone 88', 0  ; the window's title AND the menu's name
cy_s_name       equ cy_scroll_txt   ; 'CYCLONE 88', the scroll's first line
cy_s_press      db 'PRESS ENTER TO START', 0
cy_s_hiscore    db 'HIGH SCORES', 0
cy_s_over       db 'GAME OVER', 0
cy_s_bonus      db 'BONUS', 0
cy_s_small      db 'Window too small', 0
cy_s_paused     db 'PAUSED', 0
cy_s_superzap   db 'SUPERZAPPER RECHARGE', 0
cy_s_zapfired   db 'SUPERZAPPER!', 0

; the powerup names, indexed by CYP_*
cy_pu_names:
    dw cy_pn_laser, cy_pn_droid, cy_pn_jump, cy_pn_zap, cy_pn_life
cy_pn_laser     db 'PARTICLE LASER', 0
cy_pn_droid     db 'AI DROID', 0
cy_pn_jump      db 'JUMP', 0
cy_pn_zap       db 'ZAPPER CHARGE', 0
cy_pn_life      db 'SPARE LIFE', 0

; The attract screen's scrolling text. One line per row, an empty string is a
; blank line, and the list ends with 0FFh.
;
; THE TERMINATOR IS 0FFh AND NOT A BARE NUL, for cy_ab_text's reason four
; hundred lines below - and this list is where that bug actually shipped. A
; blank separator line IS an empty string, so it is a single 0 byte, and
; `cy_scroll_next` read the first of them as the end of the list: the attract
; screen showed CYCLONE 88 and then went straight to the high scores for ever.
; Every line from here down had never been on screen. The panel next door
; carries the same warning because the same mistake was found there first and
; fixed only there.
;
; The bound is 40 glyphs (CY_SCRMAXC), which is the widest row the scroller
; will letter; cy_scroll_row CLAMPS rather than overflowing, so a longer line
; is silently cut off at both ends by the centring.
; A line beginning with a byte under 0x20 carries a model swatch (above); the
; two spaces after it are the room the picture is drawn in, so the centring
; counts them and the line and its picture cannot part company.
cy_scroll_txt:
    db 'CYCLONE 88', 0
    db '', 0
    db 'A TUBE SHOOTER FOR THE 8088', 0
    db '', 0
    db 'AFTER TEMPEST 2000', 0
    db '', 0
    db CY_SCRM_SPL                  ; THE HIGH SCORES GO HERE, which is above
    db '', 0                        ; the enemies now: the table is what a
                                    ; player comes back for and the bestiary is
                                    ; read once, so the table should not be at
                                    ; the far end of a 25-line cycle
    db 'ENEMIES', 0
    db CYE_FLIPPER  + 1, '  FLIPPER  CLIMBS THE WEB', 0
    db CYE_TANKER   + 1, '  TANKER   SPLITS WHEN SHOT', 0
    db CYE_SPIKER   + 1, '  SPIKER   BUILDS THE SPIKES', 0
    db CYE_FUSEBALL + 1, '  FUSEBALL WALKS THE RIM', 0
    db CYE_PULSAR   + 1, '  PULSAR   ELECTRIFIES A LANE', 0
    db '', 0
    ; ...and the powerups get a line each rather than a bare name, the way the
    ; enemies do: the names are the ones the pickup banner says when you take
    ; one, so the scroll and the game agree on what to call them. The hollow
    ; box is 67.9.1 - the one thing on the web that is not solid - and it is
    ; drawn on the HEADER and not on all four, because all four arrive as the
    ; same box and four copies of one picture is noise rather than information.
    db CY_SCRM_PU, '  POWERUPS - THE HOLLOW BOX', 0
    db 'PARTICLE LASER  SHOTS PIERCE', 0
    db 'AI DROID        A SECOND GUN', 0
    db 'JUMP            HOP A LANE', 0
    db 'ZAPPER CHARGE   ONE MORE ZAP', 0
    db '', 0
    db CY_SCRM_END

; =============================================================================
; The panels - About and How To Play (SPEC.md 67.14)
;
; ONE panel with two texts, because they are the same object: a box drawn last
; over a frozen game, taken down by any key or click. Each is CY_*LINE lines of
; at most CY_*COL glyphs, and the box is sized from those two numbers rather
; than measured - a panel that grows when a string does is a panel whose frame
; and whose text can disagree.
;
; THE LINE COUNT IS BOUNDED BY CGA AND NOT BY TASTE. The content box there is
; 136 rows (dock 176, less MBAR_H, TITLE_H and wm_fit's row), so a panel is
; lines*9 + 12 <= 136 - thirteen lines. The primitives clamp to the content box
; (cy_clamp), so a fourteenth would not draw through the frame; it would be cut
; off, which is worse, because nothing says so.
; =============================================================================
CY_ABCOL    equ 24                  ; glyph columns the widest line may use
CY_ABLINE   equ 9                   ; ...and lines, both asserted below
CY_ABW      equ CY_ABCOL * 8 + 16   ; ...plus an 8px inset each side
CY_ABH      equ CY_ABLINE * 9 + 12

CY_HPCOL    equ 29                  ; the same two numbers for How To Play
CY_HPLINE   equ 13
CY_HPW      equ CY_HPCOL * 8 + 16
CY_HPH      equ CY_HPLINE * 9 + 12

; THE TERMINATOR IS 0FFh AND NOT A BARE NUL, because a blank separator line
; IS an empty string: with 0 ending the block the panel stopped at its own
; first gap and drew one line of four.
cy_ab_text:
    db 'CYCLONE 88', 0
    db '', 0
    db 'A Tempest 2000 for the', 0
    db 'Intel 8088.', 0
    db '', 0
    db 'Arrows steer, Space', 0
    db 'fires, Z zaps, J jumps', 0
    db '', 0
    db 'Contributed by Elendilon', 0
    db 0xFF
cy_ab_end:
; The box is sized from CY_ABLINE and CY_ABCOL and the strings are NOT
; measured, so the two have to be tied together here: a line added later would
; otherwise run out through the frame, and the gfx primitives clip to the
; SCREEN and will not stop it. The bound is aggregate - every line plus its
; NUL, plus the block terminator - which catches a tenth line and catches
; the lines getting longer, together.
%if (cy_ab_end - cy_ab_text) > CY_ABLINE * (CY_ABCOL + 1) + 1
  %error "cy_ab_text no longer fits the CY_ABLINE x CY_ABCOL box it is drawn in"
%endif

; The Help menu's one item. The keys FIRST, because that is what a player who
; has just opened the window cannot guess, and the rules under them - the
; attract screen's scroll (SPEC.md 67.10) lists the enemies and the powerups
; and this does not repeat it. It could not, when this was written: the scroll
; stopped at its second line and nineteen of its lines had never been on screen
; (SPEC.md 67.21.1), so this panel was deferring to a list nobody could see.
cy_hp_text:
    db 'HOW TO PLAY', 0
    db '', 0
    db 'ARROWS   move round the rim', 0
    db 'SPACE    fire down the web', 0
    db 'MOUSE    aim - hold to fire', 0
    db 'Z  zap   J  jump   P  pause', 0
    db 'F        full screen', 0
    db 'ENTER    start a game', 0
    db '', 0
    db 'Shoot every enemy to warp on;', 0
    db 'one at the rim shoots back -', 0
    db 'jump clear or kill it first.', 0
    db 'Grab the powerups on the web.', 0
    db 0xFF
cy_hp_end:
%if (cy_hp_end - cy_hp_text) > CY_HPLINE * (CY_HPCOL + 1) + 1
  %error "cy_hp_text no longer fits the CY_HPLINE x CY_HPCOL box it is drawn in"
%endif

; =============================================================================
; The menu set (SPEC.md 12)
; =============================================================================
; EVERY ONE OF THESE IS A POINTER. The macros emit `dw %1` for the app name,
; each menu title and each item array, and AMENU_ITEMS is an array of WORD
; pointers to NUL strings - not the strings laid end to end. Written with the
; strings inline, `dw 'Game'` assembles cleanly as the word 0x6147 and the
; kernel then letters whatever lives at that offset: the bar came up as a row
; of garbage glyphs with one item's text loose in it, on every adapter, for as
; long as this app has had a menu.
cy_m_name   equ cy_title            ; the same 'Cyclone 88' the title bar says
cy_m_game:  db 'Game', 0
cy_m_help:  db 'Help', 0
cy_i_new:   db 'New Game', 0
cy_i_pause: db 'Pause', 0
cy_i_full:  db 'Full Screen', 0
cy_i_how:   db 'How To Play', 0

cy_mi_game: dw cy_i_new, cy_i_pause, cy_i_full
cy_mi_help: dw cy_i_how

    OS88_MENUSET cy_menus, cy_m_name, cy_oncmd
        OS88_MENU cy_m_game, cy_mi_game, 3
        OS88_MENU cy_m_help, cy_mi_help, 1
    OS88_MENUSET_END cy_menus

; =============================================================================
; The window template
; =============================================================================
cy_tpl:
    dw 40                           ; WT_X   - fixed up by cy_entry
    dw 40                           ; WT_Y
    dw CY_WIN_W + 2                 ; WT_W   - content + the 1px sides
    dw CY_WIN_H + TITLE_H + 1       ; WT_H
    dw cy_title                     ; WT_TITLE
    dw cy_cls                       ; WT_CLASS
; ...and its CLASS (SPEC.md 11.104): every pixel of the content is ours (the
; field is black - the kernel's white fill would be a full-content flash on
; every repaint) and the content origin is snapped, the default, for the HUD's
; font_run; the About; and the extended desktop's resize notice (39.11)
    OS88_CLASS cy_cls, WF_OWNBG, PAINT, cy_paint, ONKEY, cy_onkey, \
               ONCLICK, cy_onclick, ABOUT, cy_about, ONRESIZE, cy_onresize

; =============================================================================
; cy_entry - the package entry point (SPEC.md 20.2)
;
; Sizes the window against the live screen, creates it, registers the menus,
; the About handler and the resize callback, and returns CF to the loader. It
; does NOT spawn the worker: OSAPI_TASK_SPAWN wants the gfx lock held and is
; not callable from here, so the first W_PAINT hires it (tamegram's shape).
; =============================================================================
cy_entry:
    push si
    push di

    call OSAPI_VIDEO                ; AX=w BX=h CX=dock top DL=kind DH=bpp
    mov [cy_scrw], ax
    mov [cy_scrh], bx
    mov [cy_dock], cx

    ; Seed the stream once. Every wave, drop and debris vector runs off it.
    call OSAPI_GET_TICKS
    call OSAPI_SRAND

    ; The content height wm_fit will actually allow: the desktop band is
    ; MBAR_H .. dock-1 and wm_fit shaves one more row, because the drop
    ; shadow is on y+h and a frame that merely REACHES the dock strip is
    ; already on it (CLAUDE.md's wm_fit note). Taking the pixel here keeps
    ; our template in step with the window the kernel will actually make -
    ; otherwise the kernel clamps and our layout is one row out for ever.
    mov ax, cx
    sub ax, MBAR_H + TITLE_H + 2
    jns .havh
    xor ax, ax
.havh:
    cmp ax, CY_WIN_H
    jbe .hok
    mov ax, CY_WIN_H
.hok:
    add ax, TITLE_H + 1
    mov [cy_tpl + WT_H], ax

    mov ax, [cy_scrw]               ; content width: the window, or the screen
    cmp ax, CY_WIN_W + 2            ; if the screen is narrower than it (the
    jbe .wok                        ; 1px sides are in both)
    mov ax, CY_WIN_W + 2
.wok:
    mov [cy_tpl + WT_W], ax

    neg ax                          ; centred horizontally - and never past the
    add ax, [cy_scrw]               ; left edge, the width being at most the
    shr ax, 1                       ; screen's own
    mov [cy_tpl + WT_X], ax

    mov ax, [cy_dock]               ; ...and centred in the desktop band
    sub ax, MBAR_H
    sub ax, [cy_tpl + WT_H]
    jns .yok
    xor ax, ax
.yok:
    shr ax, 1
    add ax, MBAR_H
    mov [cy_tpl + WT_Y], ax

    mov si, cy_tpl
    call OSAPI_WM_CREATE
    jc .fail
    mov [cy_win], bx
    ; OUR REGION MAY MOVE (SPEC.md 66.6.1). Here, where the window
    ; exists, and not beside any worker's declaration: a package with
    ; NO worker is the case that moves most easily, and putting it at
    ; the spawn left exactly those runs declaring nothing - measured,
    ; by the row that reads MC_RLOC back out of the kernel's own table.
    OS88_REGION_MOVABLE

    ; Aim by lane, not by pixel: the arrow is the wrong pointer over a tube.
    mov al, OSAPI_CUR_CROSS
    call OSAPI_WM_CURSOR

    call cy_pal                     ; the inks for the display we opened on
    mov bx, [cy_win]                ; both take BX explicitly rather than
    mov si, cy_menus                ; trusting six intervening slots to have
    call OSAPI_MENU_SET             ; left it alone

    ; Arm the key-state map (SPEC.md 9.7). Asking is what arms it, and the
    ; first answer is always "up" - so ask now and throw it away, or the
    ; first arrow of the session reads up until its first repeat.
    mov al, KSC_LEFT
    call OSAPI_KEY_DOWN

    mov byte [cy_needlay], 1        ; ([cy_state] is CYS_TITLE already: it
                                    ; is 0, and the loader zeroes the bss)
%if CYS_TITLE != 0
  %error "cyclone: cy_entry leaves [cy_state] as the zeroed bss left it"
%endif

    ; THE ATTRACT SCREEN NEEDS A WEB BEFORE ANY LEVEL HAS STARTED. Only
    ; cy_startlevel and cy_title_nextshape set this, and neither has run yet -
    ; so the first cy_layout read its descriptor from offset 0, which is the
    ; package HEADER (SPEC.md 20.2). 'O','8' decodes as 79 lanes and a closed
    ; flag of 56, which is not merely a wrong picture: 79 vertices is well
    ; past CY_MAXV and cy_build_verts wrote through the end of the vertex
    ; tables. It showed as a small tangle in the corner on the very first
    ; frame of the attract screen and nowhere else.
    mov word [cy_shape], cy_sh_circle   ; ...which is [cy_tshape] 0, as zeroed
    call cy_hs_init

    mov bx, [cy_win]
    call OSAPI_WM_SHOW
    pop di
    pop si
    clc
    ret
.fail:
    pop di
    pop si
    stc
    ret

; =============================================================================
; THE PANELS (SPEC.md 67.14)
;
; Two menu items put a page of text over the game: `About Cyclone 88` on the
; app-name cell (SPEC.md 12.7) and `How To Play` on the Help menu. Both used to
; be a bare cy_full_repaint - a menu item that visibly does nothing, in the two
; cells whose whole purpose is to say something.
;
; ONE panel serves both, because the drawing, the freeze and the dismissal are
; the same three things and a second copy of them is a second opinion about
; when the box comes down. What differs is a text pointer and two dimensions,
; banked at arm time; nothing re-derives which panel is up.
;
; Arkanoid's shape (SPEC.md 44): a flag, drawn LAST by the ordinary render so
; there is no second window and no second paint path, and any key or click
; takes it down. A live game is frozen underneath it, because a dropped frame
; does not stop the enemies and a player would lose a life reading the rules.
; =============================================================================

; cy_about / cy_help - the two arms. Each names its text and its box and falls
; into the body.
cy_about:
    mov si, cy_ab_text
    mov ax, CY_ABW
    mov bx, CY_ABH
    mov cl, CY_ABLINE
    jmp short cy_panel_up

cy_help:
    mov si, cy_hp_text
    mov ax, CY_HPW
    mov bx, CY_HPH
    mov cl, CY_HPLINE
    ; ...and fall through

; cy_panel_up - arm the panel. SI = text, AX/BX = box size, CL = its line cap.
; UI task, gfx lock held.
cy_panel_up:
    call cy_unpromise               ; it draws HERE, without a clip, and a menu
    push si                         ; pick can reach a window only partly
                                    ; visible - which is when a cache of it
                                    ; exists. The worker promises again once
                                    ; the panel is on the glass (SPEC.md 67.27)
    mov [cy_pntxt], si
    mov [cy_pnw], ax
    mov [cy_pnh], bx
    mov [cy_pnln], cl
    mov byte [cy_pnon], 1
    mov byte [cy_pndirty], 1
    cmp byte [cy_state], CYS_PLAY
    jne .draw
    mov byte [cy_state], CYS_PAUSE
    mov byte [cy_wasplay], 1
.draw:
    mov byte [cy_full], 1           ; the panel covers the playfield, so what
    call cy_full_repaint            ; takes it down owes a whole one anyway
    pop si
    ret

; cy_pn_off - clear the panel state and put a game the panel paused back, and
; draw NOTHING. For a caller that is about to repaint the world anyway.
; out: CF = 1 a panel was up. Preserves everything else.
cy_pn_off:
    cmp byte [cy_pnon], 0
    je .none
    mov byte [cy_pnon], 0
    cmp byte [cy_wasplay], 0
    je .yes
    mov byte [cy_wasplay], 0
    mov byte [cy_state], CYS_PLAY   ; the panel paused it; taking it down
.yes:                               ; puts it back, which is not a resume
    stc                             ; the player asked for separately
    ret
.none:
    clc
    ret

; cy_pn_dismiss - take the panel down if it is up, and repaint over it.
; out: CF = 1 the key or click was spent doing it. CF = 0 (no panel) preserves
;      every register; CF = 1 keeps SI here and AX, CX in cy_full_repaint and
;      promises nothing else - the repaint does not, and both callers are done
;      with the event by then. (It said "preserves everything", and never did.)
cy_pn_dismiss:
    call cy_pn_off
    jnc .none
    push si
    mov byte [cy_full], 1
    call cy_full_repaint
    pop si
    stc
    ret
.none:
    clc
    ret

; cy_panel_draw - the panel itself, drawn last and over everything.
cy_panel_draw:
    cmp byte [cy_pnon], 0
    je .out
    cmp byte [cy_pndirty], 0
    je .out                         ; already on the glass, and nothing under
    mov byte [cy_pndirty], 0        ; it has drawn since
    mov ax, [cy_cwid]               ; a centred box, sized to the widest line
    sub ax, [cy_pnw]
    jns .x
    xor ax, ax
.x:
    shr ax, 1
    and al, 0xF8                    ; the pen on a multiple of 8 earns
    mov [cy_pnx], ax                ; font_run's single-store path (SPEC.md 6.1)
    mov ax, [cy_chgt]
    sub ax, [cy_pnh]
    jns .y
    xor ax, ax
.y:
    shr ax, 1
    mov [cy_pny], ax

    call cy_setbg                   ; a bed, then a frame, then the lines: the
                                    ; run is opaque so there is no second fill
    call cy_pn_rect
    call cy_fillc
    mov al, CY_C_TEXT               ; SOLID, not the web's dither: a 1px frame
    call cy_setcol                  ; in the dither class is a dotted line on
    call cy_pn_rect                 ; both mono adapters (SPEC.md 39.4)
    call cy_framec

    mov si, [cy_pntxt]
    mov cx, [cy_pnx]                ; the pen: x = pnx + 8...
    add cx, 8
    mov dx, [cy_pny]                ; ...and y = pny + 6 + 9*line, stepped.
    add dx, 6                       ; CX and DX are what cy_textw PROMISES to
    mov byte [cy_pnrow], 0          ; keep; the row INDEX is in bss - the pen
.line:                              ; used to be carried in BX across a far
    cmp byte [si], 0xFF             ; call into the kernel, which is a register
    je .done                        ; this loop cannot afford to be wrong about
    push si
    call cy_textw
    pop si
    call cy_strskip
    add dx, 9
    inc byte [cy_pnrow]
    mov al, [cy_pnrow]
    cmp al, [cy_pnln]
    jb .line
.done:
    ; the panel is not a mover and nothing repairs what it covered, so the
    ; blocks must stop claiming pixels it took (Missile Command's rule)
    call cy_obj_forget
.out:
    ret

; cy_pn_rect - the banked box as (AX,BX)-(CX,DX), inclusive. The bed and the
; frame are the same rectangle and derived once, because two derivations of one
; rect are two chances for the frame to sit a pixel off the fill it lines.
cy_pn_rect:
    mov ax, [cy_pnx]
    mov bx, [cy_pny]
    mov cx, ax
    add cx, [cy_pnw]
    dec cx
    mov dx, bx
    add dx, [cy_pnh]
    dec dx
    ret

; cy_strskip - SI to just past the NUL.
cy_strskip:
    push ax
.n:
    lodsb
    or al, al
    jnz .n
    pop ax
    ret

; =============================================================================
; cy_onresize - the content box changed underneath us (SPEC.md 39.11)
;
; in:  SI = our window, CX/DX = the new content size. UI task, gfx lock HELD.
; out: nothing. WE MUST NOT DRAW HERE - so it marks and the worker relays out
;      on its next frame, which is also where the web has to be redrawn from.
; =============================================================================
cy_onresize:
    call cy_pal                     ; the box changed because the DISPLAY did
    mov byte [cy_needlay], 1        ; (SPEC.md 39.11), so the inks may have too
    ret

; =============================================================================
; cy_paint - W_PAINT. Content only; the gfx lock is held.
;
; Also where the worker is hired, because OSAPI_TASK_SPAWN requires the lock
; and refuses from the entry proc. The refusal is transient (the 12-slot task
; table may be full), so this retries on every paint rather than giving up.
; =============================================================================
cy_paint:
    push si
    mov bx, [cy_win]
    call cy_hs_load                 ; a UI-task callback, which the entry proc
    call cy_hire                    ; is not a safe place to read a file from
    call cy_full_repaint
    call cy_promise                 ; a whole picture is the present (67.27)
    pop si
    ret

cy_hire:
    cmp byte [cy_hired], 0
    jne .out
    push ax
    push bx
    mov ax, cy_worker
    mov bx, [cy_win]
    call OSAPI_TASK_SPAWN
    jc .nope                        ; transient - try again next paint
    mov byte [cy_hired], 1
    ; ...AND THE REGION CANNOT MOVE WITHOUT THIS (SPEC.md 66.6.2): the
    ; kernel wrote our segment into this worker's frame before its
    ; first instruction, so mem_frameless pins a region with an
    ; undeclared worker however that region is declared. What a restart
    ; costs is one pass of the loop - the park is inside
    ; OSAPI_TASK_ALIVE and nowhere else (this package is not
    ; OSAPI_MEM_PARKSAFE), which is the TOP of the loop, and every byte
    ; that outlives a pass is a static and moves with us.
    OS88_WORKER_RESTARTABLE cy_worker
.nope:
    pop bx
    pop ax
.out:
    ret

; =============================================================================
; cy_onkey - W_ONKEY. AL = ascii, AH = scan, SI = our window.
;
; Typed keys only. The arrows a player HOLDS are read from the key-state map
; in the worker (SPEC.md 9.7) rather than from here, because int 16h has no
; key-up and the typematic gap is visible as a stutter - SPEC.md 44.2 is the
; worked example and Arkanoid is the precedent.
; =============================================================================
cy_onkey:
    push si
    ; --- ALT+ENTER IS AHEAD OF THE PANEL, AND OF cy_pn_dismiss (11.2.1.1) ---
    ; TWO reasons, and the second is a defect this found rather than a
    ; preference: SPEC.md 11.2.1.1's door is unconditional, which is where
    ; apps/paint and apps/apple2 put theirs - a panel that swallowed it would
    ; be a full screen with no way back and one more step in front of it. And
    ; cy_pn_dismiss SPENDS the key when a panel is up (CF=1), and the chord
    ; must reach .fs whatever is on the glass. (This said the dismiss lost AH
    ; for cy_key_common; that is reached only on CF=0, which preserves every
    ; register, and cy_full_repaint keeps AX - the reason above stands alone.)
    cmp ax, KEY_ALTENTER
    je .fs
    call cy_pn_dismiss              ; any key takes a panel down, and is spent
    jc .spent                       ; doing it
    call cy_key_common
    jmp short .spent
.fs:
    call cy_key_common.fs           ; ...the SAME body `f` reaches, by its
                                    ; qualified name: one door, and no second
                                    ; copy of the enter/leave decision
.spent:
    call cy_kbdrain                 ; the UI task takes ONE key per pass, so
    pop si                          ; this is the second drain point and the
    ret                             ; one whose rate tracks the arrivals

; The body, shared with the fullscreen-exclusive loop's own polling so that
; every key does the same thing in both worlds (Paint's rule, SPEC.md 42.7).
; in: AL = ascii, AH = scan. Assumes the gfx lock is held.
cy_key_common:
    call cy_init_key                ; FIRST: while initials are being typed the
    jc .taken                       ; letters are not the game's, and neither
    cmp ah, KSC_ESC                 ; is Enter
    je .esc
    or al, al
    jz .noascii                     ; AN ARROW HAS AL = 0, and `or al, 0x20`
                                    ; turns 0 into 0x20 - which is SPACE. So
                                    ; every arrow keypress fired, and holding
                                    ; one fired continuously. Test AL before
                                    ; folding anything, and let the arrows
                                    ; reach the key-state map (SPEC.md 9.7)
                                    ; where they belong.
    cmp al, ' '
    je .fire
    cmp al, 13
    je .start
    or al, 0x20                     ; fold case: a bare letter must work under
    cmp al, 'f'                     ; Caps Lock (SPEC.md 11.2.1)
    je .fs
    cmp al, 'p'
    je .pause
    cmp al, 'n'
    je .new
    cmp al, 'z'
    je .zap
    cmp al, 'j'
    je .jump
    ret
.noascii:
    cmp ah, KSC_ENTER
    je .start
.taken:
    ret

.esc:
    ; Esc is the escape hatch out of fullscreen and nothing else - in a
    ; window there is a close box, and quitting a game on a stray Esc is the
    ; worst available outcome.
    cmp byte [cy_fsx], 0
    je .ret0
    mov byte [cy_fsxq], 1           ; the bracket's own loop reads this
    ret
.fs:
    cmp byte [cy_fsx], 0
    je .fs_in
    mov byte [cy_fsxq], 1           ; F leaves as well as enters (11.2.1)
    ret
.fs_in:
    jmp cy_go_fsx
.pause:
    cmp byte [cy_state], CYS_PLAY
    jne .p2
    mov byte [cy_state], CYS_PAUSE
    mov byte [cy_msgdirty], 1
    ret
.p2:
    cmp byte [cy_state], CYS_PAUSE
    jne .ret0
    call cy_unpromise               ; BEFORE the game moves (SPEC.md 67.27)
    mov byte [cy_state], CYS_PLAY
    mov byte [cy_full], 1
    ret
.start:
    cmp byte [cy_state], CYS_TITLE
    jne .ret0
.new:
    jmp cy_newgame
.zap:
    jmp cy_superzap
.jump:
    jmp cy_do_jump
.fire:
    mov byte [cy_firereq], 1
    ret
.ret0:
    ret

; =============================================================================
; cy_onclick - W_ONCLICK. CX/DX = screen x/y, SI = our window.
;
; A click fires. Aiming is by lane and the mouse picks one: the pointer's
; angle about the tube's centre is the lane the player wants, which is the
; trackball of the original in the only form this machine has.
;
; IT ALSO ARMS THE HOLD (SPEC.md 67.11.3). W_ONCLICK is a press EDGE, so it can
; say one shot and never a stream; cy_input reads the button as a LEVEL from
; the worker and this is what tells it the press was OURS. A bare level would
; fire the gun for the button the player is holding down on somebody else's
; window - the kernel only dispatches this for a press in our own content, on
; the frontmost window, and not for the press that merely raised us, which is
; exactly the question a level cannot ask.
;
; The TITLE click does not arm: it starts a game, and a player who keeps the
; button down would otherwise open the first wave with the gun already going.
; =============================================================================
cy_onclick:
    push si
    call cy_pn_dismiss
    jc .out
    mov byte [cy_firereq], 1
    cmp byte [cy_state], CYS_TITLE
    jne .aim
    call cy_newgame
    jmp .out
.aim:
    mov byte [cy_mheld], 1
    call cy_aim_mouse
.out:
    pop si
    ret

; =============================================================================
; cy_oncmd - the menu handler. AL = item, AH = menu, SI = our window.
; UI task, gfx lock held, billed to our instance.
; =============================================================================
cy_oncmd:
    push si
    or ah, ah                       ; BOTH indices are tested, menu and item.
    jnz .helpm                      ; A menu with one item today is a menu with
    or al, al                       ; two tomorrow, and the second one then
    je .new                         ; dispatches as the first with nothing
    dec ax                          ; saying so (tamegram's trap). AH is 0
    je .pause                       ; here, so AX steps through the items
    dec ax
    jne .out
    call cy_go_fsx                  ; item 2
    jmp short .out
.new:
    call cy_newgame
    jmp short .out
.pause:
    mov ax, 'p'
    call cy_key_common
    jmp short .out
.helpm:
    cmp ax, 0x0100                  ; menu 1, item 0: How To Play
    jne .out
    ; It used to be `cy_state = CYS_TITLE` plus a repaint, which is wrong in
    ; both directions: from the attract screen - where a player who has just
    ; opened the window IS - it drew the same screen again and the item did
    ; nothing at all, and from a live game it threw the game away to show one.
    call cy_help
.out:
    pop si
    ret

; =============================================================================
; GEOMETRY (SPEC.md 67.2)
;
; cy_layout - rebuild every derived coordinate from the live content box.
;
; Called whenever the box moved or resized (the extended-desktop case), on a
; level change, and on entry to and exit from the fullscreen bracket. It fills
; cy_vx/cy_vy - the screen position of every vertex at every depth - and after
; it has run NOTHING in the drawing path does any perspective arithmetic: a
; mover's position is two table reads and an average.
;
; in:  gfx lock held (it reads the window record).
; out: CF=1 the box is too small to hold a readable web; the caller says so
;      and draws no playfield. CF=0 and the tables are current.
; =============================================================================
cy_layout:
    push ax
    push bx
    push cx
    push dx
    push si                         ; (DI: nothing here or below touches it)

    call cy_org                     ; AX/DX = content origin, CX/BX = size
    mov [cy_ox], ax
    mov [cy_oy], dx
    mov [cy_cwid], cx
    mov [cy_chgt], bx

    ; The playfield is the content less the HUD strip along the top - and,
    ; on the attract screen, less the prompt line and the high-score band as
    ; well, so the web and the scroll never share a pixel and neither has to
    ; repair the other.
    sub bx, CY_HUD_H
    jns .ph
    xor bx, bx
.ph:
    cmp byte [cy_state], CYS_TITLE
    jne .noscr
    sub bx, CY_SCRH + 10
    jns .noscr
    xor bx, bx
.noscr:
    mov [cy_pfh], bx
    mov ax, bx
    add ax, CY_HUD_H + 10
    mov [cy_scry0], ax

    ; Radius: half the smaller side, less a margin. The web is a polygon in
    ; -128..127 so 128 units map onto R.
    mov ax, cx
    cmp ax, bx
    jbe .minok
    mov ax, bx
.minok:
    shr ax, 1
    sub ax, CY_MARGIN
    jns .rok
    xor ax, ax
.rok:
    ; cy_rad is the radius AT THE RIM (scale 256), and the ladder now runs
    ; past it to CY_TOPSCALE - so the space that has to fit is the lip, not
    ; the rim. Scaling here rather than at every read keeps the whole drawing
    ; path ignorant of it.
    cmp ax, 255
    jbe .rfit
    mov ax, 255
.rfit:
    mov cl, 8
    shl ax, cl                      ; * 256, and <= 65280 by the clamp above
    xor dx, dx
    mov cx, CY_TOPSCALE
    div cx
    mov [cy_rad], ax
    cmp ax, CY_MINR
    jb .toosmall

    ; The vanishing point, in CONTENT coordinates - which is the space the
    ; whole app works in, because cy_fillc is what adds the origin. The one
    ; exception is cy_walk_one: the walk takes ABSOLUTE screen
    ; coordinates, so it adds the origin itself.
    mov ax, [cy_cwid]
    shr ax, 1
    mov [cy_cx], ax
    mov ax, [cy_pfh]
    shr ax, 1
    add ax, CY_HUD_H
    mov [cy_cy], ax

    call cy_build_verts
    mov byte [cy_needlay], 0
    clc
    jmp .out
.toosmall:
    mov word [cy_nlane], 0
    stc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- cy_build_verts -----------------------------------------------------------
; Fill cy_vx/cy_vy for the current shape.
;
; Two passes rather than one, and that is the whole performance argument here:
; scaling each normalised vertex to the radius ONCE (nverts multiplies) and
; then walking the depth ladder against that (nverts x ndepth multiplies)
; costs half what doing both multiplies per cell would, and this runs on every
; window move on a 4.77MHz machine.
; -----------------------------------------------------------------------------
cy_build_verts:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp                         ; BP is the dispatcher's register and it
                                    ; addresses SS - it is borrowed here as a
                                    ; plain scalar and must go back

    mov si, [cy_shape]              ; the descriptor
    lodsw                           ; AL = nlanes, AH = closed | form; SI ->
    mov dh, ah                      ; the stored pairs. DH = the form, for
    and ah, 1                       ; pass 0
    mov bl, ah
    mov bh, 0
    mov [cy_closed], bx
    mov ah, 0
    mov cx, CY_MAXV                 ; CLAMPED, not trusted. The tables are
    or bx, bx                       ; CY_MAXV wide and cy_build_verts writes
    jnz .cap                        ; one entry per vertex per depth; a
    dec cx                          ; descriptor claiming more does not draw
.cap:                               ; a wrong web, it writes through the end
    cmp ax, cx                      ; of them. An OPEN web has a vertex more
    jbe .nl                         ; than it has lanes, so one lane fewer
    mov ax, cx
.nl:
    or ax, ax
    jnz .nl2
    mov al, 3                       ; (AH is already 0)
.nl2:
    mov [cy_nlane], ax

    mov cx, ax                      ; nverts = nlanes (+1 when open)
    or bx, bx
    jnz .nv
    inc cx
.nv:
    mov [cy_nvert], cx

    ; --- pass 0: the stored pairs -> all nverts of them ---------------------
    ; Into the TOP half of cy_rsx, which pass 1 then scales into the whole of
    ; it in place: byte j is read from rsx+32+j before word j is written at
    ; rsx+2j, and 2j+1 < 32+k for every byte k not yet read, so the two never
    ; meet. The forms are at the shape table (SPEC.md 67.26).
    push es
    push ds
    pop es
    mov di, cy_rsx + CY_MAXV * 2
    mov bx, cx                      ; BX = nverts; AX = nlanes, still
    test dh, CY_SH_ROT
    jz .nrot
    shr al, 1
    shr al, 1                       ; k = nlanes / 4
    jmp short .k
.nrot:
    test dh, CY_SH_MIR
    jz .copy                        ; whole: k = nverts, which CX holds
    shr al, 1
    inc ax                          ; k = nlanes / 2 + 1
.k:
    mov cx, ax
.copy:
    sub bx, cx                      ; BX = the pairs still to derive
    rep movsw
    mov cx, bx
    jcxz .p0done
    mov si, cy_rsx + CY_MAXV * 2    ; a quarter turn reads k pairs back...
    test dh, CY_SH_ROT
    jnz .rot
    lea si, [di - 4]                ; ...and a mirror walks back from k-2
.mir:
    mov ax, [si]
    neg al                          ; (x, y) -> (-x, y)
    stosw
    dec si
    dec si
    loop .mir
    jmp short .p0done
.rot:
    lodsw
    xchg al, ah
    neg al                          ; (x, y) -> (-y, x)
    stosw
    loop .rot
.p0done:
    pop es

    ; --- pass 1: normalised (-128..127) -> pixels at the rim ----------------
    ; ONE body for x and y: the pairs are just 2*nverts signed bytes in a row,
    ; each scaled the same way into the next word of cy_rsx.
    mov si, cy_rsx + CY_MAXV * 2
    mov di, cy_rsx
    mov cx, [cy_nvert]
    shl cx, 1
.p1:
    lodsb
    cbw
    imul word [cy_rad]              ; DX:AX = v * R
    ; >> 7, because the normalised space is 128 units to the radius. The high
    ; word is live (R can be 200, v can be 100), so shift the pair: << 1, then
    ; the middle two bytes of the 32-bit result are the answer.
    shl ax, 1
    rcl dx, 1
    mov al, ah
    mov ah, dl
    mov [di], ax
    inc di
    inc di
    loop .p1

    ; --- pass 2: the depth ladder -------------------------------------------
    ; vx[d][v] = cx + (rsx[v] * scale[d]) >> 8
    xor bx, bx                      ; BX = depth * 2, the cy_scale index
.p2d:
    mov bp, [cy_scale + bx]         ; the scale for this depth

    mov di, bx                      ; row base = d * CY_MAXV * 2 = BX * 16
    mov cl, 4
    shl di, cl                      ; DI = byte offset of row d
    mov si, cy_rsx
    mov cx, [cy_nvert]
.p2v:
    mov ax, [si]                    ; rsx
    imul bp
    mov al, ah                      ; (DX:AX) >> 8
    mov ah, dl
    add ax, [cy_cx]
    mov [cy_vx + di], ax

    mov ax, [si + 2]                ; rsy
    imul bp
    mov al, ah
    mov ah, dl
    add ax, [cy_cy]
    mov [cy_vy + di], ax

    add si, 4
    add di, 2
    loop .p2v

    inc bx
    inc bx
    cmp bx, CY_NDEPTH * 2
    jb .p2d

    call cy_lip_build               ; ...and then the lip, which is the one
                                    ; row that is NOT a scale of the rim
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; THE LIP HAS TO CLEAR THE RIM, AND A RADIAL SCALE DOES NOT DO IT (67.5.3.1)
;
; 67.5.3 puts the claw and every fully ascended enemy at CY_TOPD - a depth
; OUTSIDE the rim - so that nothing the player does happens among the spokes.
; 67.1's whole scheme rests on that: a mover's erase is one gfx_fill in the
; background colour, so a mover overlapping the web takes the web's pixels
; with it and nothing puts them back.
;
; CY_TOPD IS A SCALE ABOUT THE VANISHING POINT, and a scale separates nothing
; where the rim edge runs radially. It is right for the circle and the square,
; whose edges are roughly perpendicular to the radius, and it fails on:
;
;   - the FLAT ribbon, where every vertex has y = 0, so scaling slides the lip
;     ALONG the rim line: the claw is drawn ON the web at every window size and
;     on every adapter, and eats it on every lane it crosses;
;   - the STAR's inner vertices and the PLUS's inner corners, which sit at 0.44
;     and 0.47 of the radius, so 296/256 of that is a few pixels and the
;     NEIGHBOURING edge is inside the claw's own rect;
;   - the VEE and the TRIANGLE near their ends, the same thing in miniature.
;
; Measured with tests/cycweb.py - one sweep of the claw over every lane with
; 67.19's repair stubbed, so what is counted is what the claw ate rather than
; how fast the repair paints it back: 256 web pixels over the eight shapes,
; 85 of them on the star and 48 on the plus.
;
; So a lane's lip is pushed along its rim edge's own OUTWARD NORMAL - and only
; where it has to be, the scaled position being kept wherever it already
; clears. That is what keeps this a repair rather than a redesign: on a
; full-screen VGA only the star (<=3px) and the flat ribbon (<=7px) move at
; all, the square never moves at any size, and the circle and the horseshoe
; move only in a small window and only by 1-3px.
;
; What it clears by is the rect's OWN support along that normal, which is
; (|ey|*hw + |ex|*hh) / |e| - what an axis-aligned rect actually reaches in
; that direction - plus two pixels of air, one for the web line and one for
; the WALK (see below). The half-extents come from cy_lanecap, so a narrow
; lane asks for less rather than for more.
;
; It is a TABLE and not a formula at the call site because it is layout-time
; work: three or four divides a lane, sixteen lanes, once per window change,
; against a claw drawn eighteen times a second with an arrival beside it.
; =============================================================================
CY_LIPEXT   equ 5                   ; the widest half-extent anything at the
                                    ; lip is drawn with: the claw's own 5 (the
                                    ; ramp at CY_TOPD is 21/20, so 5 stays 5),
                                    ; and no kind in cy_ekext is wider
CY_LIPKMAX  equ 12                  ; ...so a push past twice that is a shape
                                    ; nothing can clear, and walking the claw
                                    ; off the playfield is not the better of
                                    ; the two wrong answers

; cy_lip_build - fill cy_lipx/cy_lipy for the current shape. Layout-time only,
; and called from cy_build_verts because it reads the rows that builds.
cy_lip_build:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    xor si, si                      ; SI = the lane, the one loop counter
.each:
    cmp si, [cy_nlane]
    jae .out
    mov di, si
    shl di, 1                       ; DI = its slot in the two tables

    ; --- the rim edge this lane is drawn against ---------------------------
    mov ax, CY_DEPTH
    call cy_lp_edge
    mov [cy_lpex], cx               ; e = B - A
    mov [cy_lpey], dx
    mov [cy_lpmx], ax               ; ...and the edge's midpoint, which is the
    mov [cy_lpmy], bx               ; point on the line the lip is measured from

    ; --- where the scaled lip put it, and how wide the lane is there -------
    mov ax, CY_TOPD
    call cy_lp_edge
    mov [cy_lipx + di], ax          ; the scaled position IS the answer until
    mov [cy_lipy + di], bx          ; something below says otherwise
    sub ax, [cy_lpmx]               ; d = lip - rim: the lean it already has
    mov [cy_lpdx], ax
    sub bx, [cy_lpmy]
    mov [cy_lpdy], bx
    or cx, cx
    jns .sx
    neg cx
.sx:
    or dx, dx
    jns .sy
    neg dx
.sy:
    cmp cx, dx                      ; the dominant span, which is what
    jae .sm                         ; cy_lanecap bounds a mover by
    mov cx, dx
.sm:
    mov [cy_lspm], cx

    ; --- |e|, near enough: max + min/2, which is up to 12% LONG ------------
    mov ax, [cy_lpex]
    or ax, ax
    jns .ax
    neg ax
.ax:
    mov bx, [cy_lpey]
    or bx, bx
    jns .ay
    neg bx
.ay:
    mov [cy_lpax], ax               ; |ex| and |ey|, both wanted again below
    mov [cy_lpay], bx
    cmp ax, bx
    jae .lmax
    xchg ax, bx
.lmax:
    shr bx, 1
    add ax, bx
    jnz .lok
    inc ax                          ; a zero-length edge cannot happen; a
.lok:                               ; divide by zero only has to happen once
    mov [cy_lpl], ax

    ; --- what the lane NEEDS: the rect's support along that normal ---------
    mov ax, CY_LIPEXT
    call cy_lanecap                 ; ...at THIS lane's width, not the ramp's
    mov bx, [cy_lpax]
    add bx, [cy_lpay]
    mul bx                          ; cap * (|ex| + |ey|) - all of it scaled
    add ax, [cy_lpl]                ; by |e|, plus TWO pixels of air: one is
    add ax, [cy_lpl]                ; the web line's own pixel and the second
    mov [cy_lpn], ax                ; is the WALK's, because SPEC.md 5.6.7
                                    ; lays a line where Bresenham puts it and
                                    ; not where the ideal one runs. One pixel
                                    ; was measured and was one short: the vee
                                    ; kept a single pixel of its own rim edge
                                    ; inside the corner of the claw's rect,
                                    ; where the ideal line misses that corner
                                    ; by 0.7 of one

    ; --- what it HAS, and the push if that is not enough -------------------
    ; THE TEST IS EXACT AND THE ESTIMATE IS NOT, which is the whole shape of
    ; what follows. |e| is max + min/2 - within 12% and always long - so a
    ; push computed from it lands up to a tenth short, and the two roundings
    ; into whole pixels take more; measured, the first version left the star
    ; still eating 4 pixels of its own edge on three lanes. So the distance is
    ; re-measured from the CROSS PRODUCT of the offset actually applied, and
    ; the push grows a pixel at a time until that says it clears. It converges
    ; in one or two passes, it is bounded by CY_LIPKMAX, and it needs no
    ; square root anywhere.
    xor ax, ax
    mov [cy_lpox], ax
    mov [cy_lpoy], ax
    call cy_lp_cross                ; CX = the distance the scale already has
    cmp cx, [cy_lpn]
    jae .next                       ; ...and it clears this edge: leave it
    mov al, [cy_lpdir]              ; the sign of THIS cross is the direction
    mov [cy_lpdir0], al             ; to push in, and the loop overwrites it

    mov ax, [cy_lpn]                ; k = ceil((need - dist) / |e|), which is
    sub ax, cx                      ; at least 1 because need - dist is: this
    add ax, [cy_lpl]                ; is only reached when dist < need
    dec ax
    xor dx, dx
    div word [cy_lpl]
    mov [cy_lpk], ax
.try:
    mov cx, [cy_lpk]                ; (cy_lp_scale keeps CX, for both)
    mov ax, [cy_lpey]               ; the normal is (ey, -ex)...
    call cy_lp_scale
    mov [cy_lpox], ax
    mov ax, [cy_lpex]
    neg ax
    call cy_lp_scale
    mov [cy_lpoy], ax
    mov al, [cy_lpdir0]
    cmp al, 1                       ; ...whose sign is the cross product's:
    je .test                        ; negative and it already leans the way
    cmp al, 2                       ; the scaled lip does, positive and it is
    je .flip                        ; the other one
    ; A FLAT WEB LEANS NOWHERE. Every vertex has y = 0, so the lip is ON the
    ; rim line and the cross product is zero: up is as good an answer as down,
    ; and it is the one that puts the claw between the HUD and the tube rather
    ; than underneath it.
    cmp word [cy_lpoy], 0
    jl .test
    jg .flip
    cmp word [cy_lpox], 0           ; ...and a vertical ribbon, to the right
    jg .test
.flip:
    neg word [cy_lpox]
    neg word [cy_lpoy]
.test:
    call cy_lp_cross                ; the distance with THIS offset on it
    cmp cx, [cy_lpn]
    jae .apply
    inc word [cy_lpk]
    cmp word [cy_lpk], CY_LIPKMAX
    jbe .try                        ; ...and a shape nothing clears keeps the
.apply:                             ; last one rather than walking away
    mov ax, [cy_lpox]
    add [cy_lipx + di], ax
    mov ax, [cy_lpoy]
    add [cy_lipy + di], ax
.next:
    inc si
    jmp .each
.out:
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_lp_edge - lane SI's edge at depth AX, from its vertex A to the next one
; round, B. out: CX/DX = B - A, AX/BX = the midpoint (A + B) / 2; A is left
; in cy_lptx/cy_lpty. Preserves SI and DI.
cy_lp_edge:
    push ax
    mov bx, si
    call cy_vert                    ; A
    mov [cy_lptx], cx
    mov [cy_lpty], dx
    mov ax, si
    call cy_web_next
    mov bx, ax
    pop ax
    call cy_vert                    ; B
    mov ax, cx
    add ax, [cy_lptx]
    sar ax, 1
    mov bx, dx
    add bx, [cy_lpty]
    sar bx, 1
    sub cx, [cy_lptx]
    sub dx, [cy_lpty]
    ret

; cy_lp_cross - the perpendicular distance from the lip to the rim edge's
; LINE, times |e| so that nothing has to be divided to compare it with
; cy_lpn. In 32 bits, because a lip that is miles clear must not wrap into
; one that reads as too close.
; out: CX = |ex*(dy+oy) - ey*(dx+ox)|, 0FFFFh when that will not fit a word;
;      [cy_lpdir] = 0 on the line, 1 negative, 2 positive. Preserves the rest.
cy_lp_cross:
    push ax
    push bx
    push dx
    mov ax, [cy_lpdy]
    add ax, [cy_lpoy]
    imul word [cy_lpex]
    mov cx, ax
    mov bx, dx
    mov ax, [cy_lpdx]
    add ax, [cy_lpox]
    imul word [cy_lpey]
    sub cx, ax
    sbb bx, dx
    mov byte [cy_lpdir], 2
    or bx, bx
    js .neg
    jnz .big
    or cx, cx
    jnz .out
    mov byte [cy_lpdir], 0          ; ON the line, and leaning nowhere
    jmp short .out
.neg:
    mov byte [cy_lpdir], 1
    cmp bx, -1
    jne .big
    neg cx
    jnz .out
.big:
    mov cx, 0xFFFF
.out:
    pop dx
    pop bx
    pop ax
    ret

; cy_lp_scale - AX = (AX * CX) / [cy_lpl], signed, rounded to nearest.
cy_lp_scale:
    push bx
    push cx
    push dx
    push si
    xor si, si
    or ax, ax
    jns .pos
    neg ax
    inc si
.pos:
    mul cx
    mov bx, [cy_lpl]
    shr bx, 1
    add ax, bx
    adc dx, 0
    div word [cy_lpl]
    or si, si
    jz .out
    neg ax
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; --- cy_vert ------------------------------------------------------------------
; The screen position of vertex BX at depth AX.
; in:  AX = depth 0..CY_DEPTH, BX = vertex index (already wrapped)
; out: CX = x, DX = y. Clobbers nothing else.
; -----------------------------------------------------------------------------
cy_vert:
    push ax
    push bx
    mov cl, 5                       ; (CX is an output)
    shl ax, cl                      ; AX = row offset, depth * CY_MAXV * 2
    shl bx, 1
    add bx, ax
    mov cx, [cy_vx + bx]
    mov dx, [cy_vy + bx]
    pop bx
    pop ax
    ret

; --- cy_wrap ------------------------------------------------------------------
; Wrap a lane index into range for the current web.
; in:  AX = a lane index, possibly -1 or nlanes
; out: AX = the lane actually stepped to. For an OPEN web this clamps (the
;      player hits a wall); for a closed one it wraps.
; -----------------------------------------------------------------------------
cy_wrap:
    cmp word [cy_closed], 0
    je .open
    or ax, ax
    jns .hi
    mov ax, [cy_nlane]
    dec ax
    ret
.hi:
    cmp ax, [cy_nlane]
    jb .out
    xor ax, ax
    ret
.open:
    or ax, ax
    jns .ohi
    xor ax, ax
    ret
.ohi:
    cmp ax, [cy_nlane]
    jb .out
    mov ax, [cy_nlane]
    dec ax
.out:
    ret

; cy_dmap - AH = the depth a mover IS at -> AH = the depth to DRAW it at.
; Only CY_DEPTH is remapped: that row is the rim polygon's own, and a mover
; centred on it would erase the rim - so it, and anything above it, draws at
; CY_TOPD. A compare: it was an 18-byte table behind a bounds check, which is
; longer AND slower than the one test it encodes. Preserves everything else.
cy_dmap:
    cmp ah, CY_DEPTH
    jb .ok
    mov ah, CY_TOPD
.ok:
    ret

; --- cy_lanepos ---------------------------------------------------------------
; The centre of lane AL at depth AH - where a mover on that lane sits.
;
; This is the routine the whole drawing path leans on, and it is deliberately
; two table reads and an average: all of the perspective was spent once in
; cy_layout.
;
; in:  AL = lane, AH = depth
; out: CX = x, DX = y. Preserves everything else.
; -----------------------------------------------------------------------------
cy_lanepos:
    push ax
    push bx
    push si
    push di

    mov bl, al                      ; lane
    mov bh, 0
    mov al, ah                      ; depth
    mov ah, 0
    mov cl, 5                       ; (CX is an output)
    shl ax, cl                      ; * CY_MAXV * 2, a shift and not a MUL:
    mov di, ax                      ; DI = row offset - ~90 clocks a call off
                                    ; the routine every mover is placed by

    mov ax, bx                      ; the far vertex of the lane
    shl ax, 1
    add ax, di
    mov si, ax
    mov cx, [cy_vx + si]
    mov dx, [cy_vy + si]

    mov ax, bx                      ; ...and the next one round
    inc ax
    cmp word [cy_closed], 0
    je .nowrap
    cmp ax, [cy_nlane]
    jb .nowrap
    xor ax, ax
.nowrap:
    shl ax, 1
    add ax, di
    mov si, ax
    ; ...and publish the lane's SPAN as well as its centre, because that is
    ; what bounds a mover (cy_setrect). Both vertices are already in hand
    ; here; asking for them again anywhere else would be a second opinion
    ; about how wide a lane is. (AX is spent here: the entry push restores it.)
    mov ax, [cy_vx + si]
    sub ax, cx
    jns .sx
    neg ax
.sx:
    mov [cy_lspx], ax
    mov ax, [cy_vy + si]
    sub ax, dx
    jns .sy
    neg ax
.sy:
    cmp ax, [cy_lspx]               ; ...and the dominant of the two, which is
    ja .sm                          ; what cy_lanecap bounds BOTH axes by
    mov ax, [cy_lspx]
.sm:
    mov [cy_lspm], ax

    add cx, [cy_vx + si]
    add dx, [cy_vy + si]
    sar cx, 1
    sar dx, 1

    ; THE LIP IS NOT THE RING (67.5.3.1). Every other depth is a scale about
    ; the vanishing point and its midpoint is the answer; CY_TOPD's is where
    ; the claw and the arrivals are DRAWN, and cy_lip_build has already moved
    ; it clear of the rim edge on the webs a scale does not clear. The SPAN
    ; above is still the ring's, because that is the lane a mover is bounded
    ; by and the push does not widen it.
    ; DI is still the row offset and BX is still the lane, so the test needs
    ; NO scratch word - which matters, because cy_bottom_lane calls this from
    ; the worker's update phase with no gfx lock held and a UI callback can
    ; be inside it at the same time.
    cmp di, CY_TOPD * CY_MAXV * 2
    jne .out
    cmp bx, [cy_nlane]
    jae .out
    shl bx, 1
    mov cx, [cy_lipx + bx]
    mov dx, [cy_lipy + bx]
.out:
    pop di
    pop si
    pop bx
    pop ax
    ret

; --- cy_org -------------------------------------------------------------------
; Where our content box is and how big it is - the ONE place that answers it,
; so the fullscreen-exclusive case is a branch here rather than at forty call
; sites (Paint's `pt_org`, SPEC.md 42.7).
;
; out: AX = content left, DX = content top, CX = width, BX = height
; -----------------------------------------------------------------------------
cy_org:
    cmp byte [cy_fsx], 0
    jne .fs
    push si
    mov bx, [cy_win]
    call OSAPI_WM_CONTENT           ; AX = left, DX = top
    push ax
    push dx
    mov bx, [cy_win]
    call OSAPI_WM_GEOM              ; CX = width, DX = height
    mov bx, dx
    pop dx
    pop ax
    pop si
    ret
.fs:
    mov ax, [cy_scrx]               ; **NOT (0,0)** - a same-mode bracket does
    mov dx, [cy_scry]               ; not collapse a two-display desktop
    mov cx, [cy_scrw]               ; (SPEC.md 39.18.3), so the coordinates are
    mov bx, [cy_scrh]               ; still the whole virtual desktop's and
    ret                             ; (0,0) is the PRIMARY. cy_fsx_main asks
                                    ; OSAPI_FSX_SURF for these four

; =============================================================================
; THE CONTENT-COORDINATE PRIMITIVES (SPEC.md 67.3)
;
; Everything above measures from the content origin; only these add it, and
; only these CLAMP. The clamp is not decoration: `gfx_fill` clips to the
; SCREEN and not to our window, so a mover erased at the edge of a small
; window would otherwise paint over the desktop - or, inside a W_PAINT with
; no clip armed, over another window entirely. Missile Command's `mc_fillc`
; is the precedent and the reason.
; =============================================================================

; cy_setcol - every pen change goes through here, because [gfx_color] cannot
; be read back and several paths want to know what the pen currently is.
;
; THE CACHE IS ONE LOCK HOLD LONG, and cy_pen_forget is what says so. The pen
; is ONE GLOBAL shared by the whole machine (SPEC.md 5): between our lock
; holds the kernel has drawn window chrome, the menu bar and the dock with it,
; so what it holds when we come back is not what we left. Cached across the
; gap, the first cy_setcol of a frame compares equal to a pen we no longer own
; and skips the write.
;
; That is not a hypothetical. [cy_col] is 0 out of bss and CY_C_BG is CBLACK,
; which is also 0 - so the very first thing this app ever drew, cy_draw_all's
; background fill, was skipped and the content was filled in whatever the
; kernel had left. On CGA and Hercules that was black often enough to look
; right; on VGA it was WHITE, and the whole game drew on a white field.
; in: AL = colour. Clobbers nothing.
cy_setbg:                           ; ...the background, which is most of them
    mov al, CY_C_BG
cy_setcol:
    cmp al, [cy_col]
    je .out                         ; the pen is already this: a far call saved
    mov [cy_col], al
    call OSAPI_SET_COLOR
.out:
    ret

; cy_pen_forget - a lock hold is beginning and the pen is not ours. 0FFh is
; not a colour, so the next cy_setcol always writes.
cy_pen_forget:
    mov byte [cy_col], 0xFF
    ret

; cy_clamp - cut (AX,BX)-(CX,DX) to the content box.
; out: CF=1 nothing is left of it.
cy_clamp:
    or ax, ax
    jns .x1
    xor ax, ax
.x1:
    or bx, bx
    jns .y1
    xor bx, bx
.y1:
    push si
    mov si, [cy_cwid]
    dec si
    cmp cx, si
    jle .x2
    mov cx, si
.x2:
    mov si, [cy_chgt]
    dec si
    cmp dx, si
    jle .y2
    mov dx, si
.y2:
    pop si
    cmp ax, cx
    jg .empty
    cmp bx, dx
    jg .empty
    clc
    ret
.empty:
    stc
    ret

; cy_fillx - a filled rect in content coordinates, preserving SI/DI and
; NOTHING else. This is the drawing spine's leaf (SPEC.md 67.5.5): every one
; of its callers reloads all four corners from bss on the next line, and the
; eight bytes cy_fillc spends banking them are eight bytes of a 384-byte
; worker stack held for the whole of the kernel's gfx_fill underneath.
; in: AX/BX/CX/DX = x1/y1/x2/y2 inclusive.
cy_fillx:
    call cy_clamp
    jc .out
    add ax, [cy_ox]
    add cx, [cy_ox]
    add bx, [cy_oy]
    add dx, [cy_oy]
%ifdef CYTRACE
    call cy_trace
%endif
%ifdef CYPROF
    inc word [cy_pf_fill]           ; SPEC.md 67.22: count the CALLS, because
%endif                              ; that is what a redraw is priced in
    call OSAPI_GFX_FILL             ; NOT a `jmp`, tempting as one is here:
                                    ; an OSAPI cell is a FAR entry ending in
                                    ; retf, so a tail jump would pop this
                                    ; routine's own near return address as
                                    ; CS:IP - the kernel's own .cold-shim
                                    ; trap (SPEC.md 2.6) seen from a package
.out:
    ret

; cy_fillc - the same thing, preserving everything, for the call sites that
; are not on the spine and do want their rect back.
cy_fillc:
    push ax
    push bx
    push cx
    push dx
    call cy_fillx
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_framec - a 1px outline in content coordinates.
cy_framec:
    push ax
    push bx
    push cx
    push dx
    call cy_clamp
    jc .out
    add ax, [cy_ox]
    add cx, [cy_ox]
    add bx, [cy_oy]
    add dx, [cy_oy]
%ifdef CYPROF
    inc word [cy_pf_frame]
%endif
    call OSAPI_GFX_FRAME
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_textc - an OPAQUE run in content coordinates (SPEC.md 6.1).
;
; Opaque and never a fill-then-letter pair, for the two reasons SPEC.md 6.1
; gives: the pair leaves the run blank between the fill and the last glyph,
; which on the target machine is tens of milliseconds of visible flash, and
; the pair clips at two different granularities so a clip edge crossing it
; blanks the line rather than leaving it stale.
; in: CX = x, DX = y (content), SI = string, AL = ink, AH = background
; cy_textw is the one every caller wants - CY_C_TEXT on CY_C_BG.
cy_textw:
    mov ax, CY_C_TEXT | (CY_C_BG << 8)
cy_textc:
    push cx
    push dx
    add cx, [cy_ox]
    add dx, [cy_oy]
%ifdef CYPROF
    inc word [cy_pf_font]
%endif
    call OSAPI_FONT_RUN
    pop dx
    pop cx
    ret

; --- cy_rsub ------------------------------------------------------------------
; Erase the part of the OLD rect that the NEW rect does not cover.
;
; SPEC.md 7.1.2's rule, in Arkanoid's `ark_rsub` shape: the new rect is drawn
; FIRST and this gives back only what is left over, so nothing is ever absent
; and no pixel is written twice. Erase-then-draw would leave every shared
; pixel dark for the length of the gap, which is PERFORMANCE.md's double-draw
; flash - about 15ms on the target machine and plainly visible.
;
; A move that clears its old place entirely degenerates to one whole-rect
; erase by itself, so there is no gate on how far the thing moved.
;
; in:  cy_sol..cy_sob = the old rect, cy_snl..cy_snb = the new one (inclusive)
; out: nothing; sets the pen to the background itself, because every caller
;      wants exactly that.
; -----------------------------------------------------------------------------
cy_rsub:
    ; Preserves SI/DI and nothing else: it is on the drawing spine
    ; (SPEC.md 67.5.5) and its one caller reloads from cy_snl.. afterwards.
    call cy_setbg

    ; the overlap
    mov ax, [cy_sol]
    cmp ax, [cy_snl]
    jge .l1
    mov ax, [cy_snl]
.l1:
    mov [cy_ovl], ax
    mov ax, [cy_sor]
    cmp ax, [cy_snr]
    jle .r1
    mov ax, [cy_snr]
.r1:
    mov [cy_ovr], ax
    mov ax, [cy_sot]
    cmp ax, [cy_snt]
    jge .t1
    mov ax, [cy_snt]
.t1:
    mov [cy_ovt], ax
    mov ax, [cy_sob]
    cmp ax, [cy_snb]
    jle .b1
    mov ax, [cy_snb]
.b1:
    mov [cy_ovb], ax

    mov ax, [cy_ovl]
    cmp ax, [cy_ovr]
    jg .whole
    mov ax, [cy_ovt]
    cmp ax, [cy_ovb]
    jg .whole

    ; left strip, full height of the old rect
    mov ax, [cy_sol]
    mov cx, [cy_ovl]
    dec cx
    cmp ax, cx
    jg .right
    mov bx, [cy_sot]
    mov dx, [cy_sob]
    call cy_fillx
.right:
    mov ax, [cy_ovr]
    inc ax
    mov cx, [cy_sor]
    cmp ax, cx
    jg .top
    mov bx, [cy_sot]
    mov dx, [cy_sob]
    call cy_fillx
.top:
    ; above and below the overlap, between the two vertical strips
    mov ax, [cy_ovl]
    mov cx, [cy_ovr]
    mov bx, [cy_sot]
    mov dx, [cy_ovt]
    dec dx
    cmp bx, dx
    jg .bot
    call cy_fillx
.bot:
    mov ax, [cy_ovl]
    mov cx, [cy_ovr]
    mov bx, [cy_ovb]
    inc bx
    mov dx, [cy_sob]
    cmp bx, dx
    jg .out
    call cy_fillx
    ret
.whole:
    mov ax, [cy_sol]
    mov bx, [cy_sot]
    mov cx, [cy_sor]
    mov dx, [cy_sob]
    call cy_fillx
.out:
    ret

; =============================================================================
; THE BATCHED WALK (SPEC.md 5.6.8)
;
; A walk step's ARRIVING is ~128.7us and its per-block setup ~480us, so a
; caller with 17 live spokes that steps them one call each pays 17 arrivals a
; frame to lay a few pixels. One array, one call, same pixels.
; =============================================================================

; cy_dsc_add - queue walk DI for CX pixels.
cy_dsc_add:
    or cx, cx
    jz .out                         ; a zero count is legal and skipped, but
    push bx                         ; queueing one wastes a slot
    cmp word [cy_dscn], CY_MAXV
    jb .room
    call cy_dsc_run                 ; full: spend it and start again
.room:
    mov bx, [cy_dscn]
    shl bx, 1
    shl bx, 1
    mov [cy_dsc + bx], di
    mov [cy_dsc + bx + 2], cx
    inc word [cy_dscn]
    pop bx
.out:
    ret

; cy_dsc_run - spend the batch. MUST be called before the pen changes: a
; descriptor carries no colour and the whole array draws in one ink.
cy_dsc_run:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    mov cx, [cy_dscn]
    jcxz .out
    mov word [cy_dscn], 0
    mov si, cy_dsc
%ifdef CYPROF
    inc word [cy_pf_lstep]
%endif
    call gfxe_wstepv                ; SPEC.md 5.12.5: the WALK is ours now -
    call gfxe_pput                  ; pure arithmetic over our own blocks -
.out:                               ; and the pixels go up in one arrival
    pop bp                          ; through OSAPI_GFX_POINTS, which is what
    pop di                          ; carries the clip, the cursor, the
    pop si                          ; adapter and the second display
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; THE WARP (SPEC.md 67.4)
;
; Level entry does not zoom a finished web - it EXTRUDES one. Every spoke is
; a resumable walk (SPEC.md 5.6.7) advanced a few pixels a frame, all of them
; in one `OSAPI_GFX_LSTEPV`, and NOTHING IS ERASED: the animation accumulates,
; so when it finishes the static playfield is already on the glass because
; drawing it WAS the animation. A frame costs the block setups plus the pixels
; actually laid, which is ~20ms - smooth at 18fps on a 4.77MHz 8088 - and the
; ~180ms a whole web costs is never paid as a lump.
;
; Leaving a level re-inits the identical walks from the identical endpoints in
; the identical order and replays them in the background colour, so the erase
; visits exactly the pixels the draw visited (5.6.7's whole point) and no
; remnant is possible. That is why the endpoints are re-derived from the
; vertex tables rather than banked: same table, same line, same pixel set.
;
; Two phases, not one, and that is a frame-cost decision: 17 spokes and 16 rim
; segments in one batch is 33 block setups a frame (~16ms before a pixel is
; laid). Run them one after the other and each frame sets up at most 17. It
; also reads better - the tube extrudes, then the rim lights up around it.
; =============================================================================

CY_WARP_SPOKE equ 0
CY_WARP_RIM   equ 1
CY_WARP_FAR   equ 2                 ; the far ring: the rim's walks at depth 0

; cy_warp_lay - initialise the walks for phase AL, and their pixel counts.
; in:  AL = CY_WARP_SPOKE, CY_WARP_RIM or CY_WARP_FAR
; out: [cy_wn] = how many walks are live
cy_warp_lay:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    push ds
    pop es

    mov word [cy_wn], 0
    cmp word [cy_nlane], 0
    je .out
    xor si, si                      ; vertex index
    mov cx, CY_DEPTH                ; the far end of a spoke, or the rim's ring
    cmp al, CY_WARP_SPOKE
    jne .ring

    ; --- the spokes: far vertex -> rim vertex, one per vertex ---------------
.sp:
    xor ax, ax                      ; from depth 0...
    mov bx, si
    mov dx, si                      ; ...to CY_DEPTH, on the same vertex
    call cy_web_seg
    inc si
    cmp si, [cy_nvert]
    jb .sp
    jmp short .out

    ; --- a ring: vertex v -> vertex v+1, at depth CY_DEPTH or 0 ---------------
.ring:
    cmp al, CY_WARP_RIM
    je .rm
    xor cx, cx                      ; CY_WARP_FAR
.rm:
    mov ax, si
    call cy_web_next
    mov dx, ax                      ; to the next vertex round...
    mov ax, cx                      ; ...at the same depth
    mov bx, si
    call cy_web_seg
    inc si
    cmp si, [cy_nlane]
    jb .rm
.out:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_web_seg - lay walk [cy_wn] from vertex BX at depth AX to vertex DX at
; depth CX, the vertices already wrapped. ES = DS (cy_walk_one builds
; through it). Preserves everything. Every web line is one of these: a spoke
; is (0, v) -> (CY_DEPTH, v) and a ring edge (d, v) -> (d, v+1), for the warp,
; the repaint and the repair alike - which is what keeps the three on the
; same pixels (cy_web_lane).
cy_web_seg:
    push ax
    push bx
    push cx
    push dx
    call cy_vert                    ; the first end
    mov [cy_wx1], cx
    mov [cy_wy1], dx
    pop bx                          ; DX in: the second vertex
    pop ax                          ; CX in: its depth
    push ax
    push bx
    call cy_vert                    ; ...and the second end
    mov [cy_wx2], cx
    mov [cy_wy2], dx
    call cy_walk_one
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_walk_one - init walk number [cy_wn] over (wx1,wy1)-(wx2,wy2) and record
; its pixel length. The length is max(|dx|,|dy|)+1, which is exactly how many
; pixels a Bresenham lays - so a walk asked for its own length is complete and
; one asked for more would step past its end.
cy_walk_one:
    push ax
    push bx
    push cx
    push dx
    push di

    mov di, [cy_wn]
    cmp di, CY_MAXV
    jae .out
    mov ax, di
    mov bx, GLS_SZ
    mul bx
    add ax, cy_walk
    mov di, ax                      ; ES:DI = the block (ES = DS, set by caller)

    mov ax, [cy_wx1]                ; content -> ABSOLUTE: gfx_linit is the
    add ax, [cy_ox]                 ; one primitive here that is not reached
    mov bx, [cy_wy1]                ; through cy_fillc
    add bx, [cy_oy]
    mov cx, [cy_wx2]
    add cx, [cy_ox]
    mov dx, [cy_wy2]
    add dx, [cy_oy]
    call gfxe_winit                 ; SPEC.md 5.12.5: the block is ours

    mov ax, [cy_wx2]
    sub ax, [cy_wx1]
    jns .adx
    neg ax
.adx:
    mov bx, [cy_wy2]
    sub bx, [cy_wy1]
    jns .ady
    neg bx
.ady:
    cmp ax, bx
    jae .have
    mov ax, bx
.have:
    inc ax
    mov di, [cy_wn]
    shl di, 1
    mov [cy_wrem + di], ax
    inc word [cy_wn]
.out:
    pop di
    pop dx                          ; DX BEFORE CX - the pair was crossed here.
    pop cx                          ; No caller reads either across the call
                                    ; today, so this one was latent; the next
                                    ; one to trust the header would not be
    pop bx
    pop ax
    ret

; cy_warp_step - advance every live walk by AX pixels in the current pen.
; out: CF=1 every walk is finished (the phase is complete).
cy_warp_step:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp

    mov [cy_wk], ax
    mov word [cy_dscn], 0
    xor si, si                      ; walk index
    xor bp, bp                      ; how many still have pixels owing
.each:
    cmp si, [cy_wn]
    jae .go
    mov di, si
    shl di, 1
    mov cx, [cy_wrem + di]
    or cx, cx
    jz .next
    cmp cx, [cy_wk]
    jbe .last
    mov cx, [cy_wk]
.last:
    sub [cy_wrem + di], cx
    jz .noowe
    inc bp
.noowe:
    mov ax, si
    mov bx, GLS_SZ
    mul bx
    add ax, cy_walk
    mov di, ax
    call cy_dsc_add
.next:
    inc si
    jmp short .each
.go:
    call cy_dsc_run
    or bp, bp
    jnz .more
    stc
    jmp short .out
.more:
    clc
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_web_far - the far ring, drawn whole in one go at the start of a warp.
;
; It is affordable as a lump precisely because it is FAR: at scale 26/256 its
; perimeter is a tenth of the rim's, so this is a handful of very short walks
; where the rim would be ~500 pixels. It is also the only ring drawn at all -
; the depth rings a tube "should" have are exactly where enemies travel, and
; a mover crossing static art is what would force the whole erase-and-repair
; machinery this app is built to avoid (SPEC.md 67.1).
; in: AL = the pen. IT IS AN ARGUMENT, and it has to be: the warp-out and the
; attract loop both call this to ERASE the ring, and a body that set its own
; colour drew it again instead - so the far ring survived every level exit and
; every attract cycle, accumulating on the glass where nothing would ever
; erase it.
cy_web_far:
    push ax
    call cy_setcol
    mov al, CY_WARP_FAR
    call cy_warp_lay
    mov ax, 0x7FFF                  ; every walk, to its end, in one call
    call cy_warp_step
    pop ax
    ret

; =============================================================================
; THE OBJECT LAYER (SPEC.md 67.5)
;
; Every mover on the web - enemy, shot, powerup, the player's claw, a piece of
; game-over debris - is a RECT, and the only thing the drawing path knows
; about it is a 10-byte state block: whether it is on the glass and the rect
; it is on the glass AS.
;
;   +0 shown (byte)  +1 pen (byte)  +2 left  +4 top  +6 right  +8 bottom
;
; The pen is in there because of cy_obj_dmg: putting a damaged object back
; means drawing it again, and the thing that damaged it has no idea what
; colour it was.
;
; "Where it is" and "where it is DRAWN" are two different things and only
; these two routines may write the second (Missile Command's rule, and the
; reason its erases stayed exact across skipped frames). A frame that is
; dropped - covered window, refused clip - leaves the block naming what is
; genuinely still on the glass, so the next frame's erase is still right.
; =============================================================================

; cy_obj_show - put the rect in cy_snl..cy_snb on the glass for object DI.
; in:  DI = the state block, cy_snl/snt/snr/snb = the new rect, AL = the pen.
; out: CF=1 nothing was touched. Preserves SI and DI and NOTHING ELSE: it is
;      on the drawing spine (SPEC.md 67.5.5), and all six call sites are loops
;      that keep their cursor in SI and reload everything else from the arrays
;      on the next line.
cy_obj_show:
    mov [di + 1], al                ; the pen, for cy_obj_dmg's repair

    cmp byte [di], 0
    je .draw                        ; not on the glass: nothing to compare
    mov ax, [cy_snl]
    cmp ax, [di + 2]
    jne .draw
    mov ax, [cy_snt]
    cmp ax, [di + 4]
    jne .draw
    mov ax, [cy_snr]
    cmp ax, [di + 6]
    jne .draw
    mov ax, [cy_snb]
    cmp ax, [di + 8]
    je .same                        ; IT DID NOT MOVE. At low depth this is
                                    ; most enemies most frames, and it is the
                                    ; single biggest saving in the game loop
.draw:
    mov al, [di + 1]                ; THE PEN, BACK OUT OF THE BLOCK. Three of
                                    ; the four ways into .draw are the compares
                                    ; above, and every one of them has just
                                    ; loaded a COORDINATE into AX - so AL was
                                    ; the low byte of cy_snl/snt/snr/snb and
                                    ; cy_setcol dutifully made that the colour.
                                    ; SPEC.md 67.5.7.
    call cy_setcol
    mov ax, [cy_snl]
    mov bx, [cy_snt]
    mov cx, [cy_snr]
    mov dx, [cy_snb]
    call cy_fillx

    cmp byte [di], 0
    je .store
    mov ax, [di + 2]                ; the old rect, for the subtraction
    mov [cy_sol], ax
    mov ax, [di + 4]
    mov [cy_sot], ax
    mov ax, [di + 6]
    mov [cy_sor], ax
    mov ax, [di + 8]
    mov [cy_sob], ax
    call cy_rsub
    call cy_obj_dmg                 ; ...and put back whatever it cut into,
                                    ; on the spot (SPEC.md 67.5.4)
.store:
    mov byte [di], 1
    mov ax, [cy_snl]
    mov [di + 2], ax
    mov ax, [cy_snt]
    mov [di + 4], ax
    mov ax, [cy_snr]
    mov [di + 6], ax
    mov ax, [cy_snb]
    mov [di + 8], ax
    clc                             ; CF=0: it was drawn, so anything layered
    ret                             ; inside the rect owes itself a redraw
.same:
    stc                             ; CF=1: nothing was touched
    ret

; cy_obj_hide - take object DI off the glass. Preserves everything.
cy_obj_hide:
    push ax
    push bx
    push cx
    push dx
    cmp byte [di], 0
    je .out
    call cy_setbg
    mov ax, [di + 2]
    mov bx, [di + 4]
    mov cx, [di + 6]
    mov dx, [di + 8]
    call cy_fillc
    mov ax, [di + 2]                ; ...and put back whatever else was in it
    mov [cy_sol], ax
    mov ax, [di + 4]
    mov [cy_sot], ax
    mov ax, [di + 6]
    mov [cy_sor], ax
    mov ax, [di + 8]
    mov [cy_sob], ax
    mov byte [di], 0
    call cy_obj_dmg
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- cy_obj_dmg ---------------------------------------------------------------
; The rect in cy_sol..cy_sob has just been given back to the background. Any
; OTHER object standing in it lost pixels, and it will not get them back on
; its own: it did not move, so its own cy_obj_show takes the did-not-move exit
; and draws nothing (67.5 rule 2).
;
; That is what "the movers appear and disappear" was. Shots run down the SAME
; lane the enemies climb, so a shot's erase passes straight over every enemy
; in that lane on its way to the far end - and each one it clipped stayed
; clipped until it happened to move a whole pixel. The lanes being shot at
; were the ones that looked empty.
;
; Repair rather than reorder: there is no draw order that fixes it, because
; the damage is done by an ERASE and the erased object may be anywhere in the
; pass. The whole OLD rect is used as the damage rather than cy_rsub's four
; strips - a superset, so an object that overlapped only the covered part is
; redrawn identically for nothing, which is cheaper than deciding.
;
; IT REPAIRS ON THE SPOT, and getting there is SPEC.md 67.5.5.
;
; It marked a byte and left a sweep at the end of the frame to spend the marks,
; and that is 55ms - a whole frame on the target machine - with the damaged
; mover dark. The raster catches it: pausing the emulator at random instants
; measured ~39% of the movers on the web absent at any given moment, which is
; exactly the "appearing and disappearing" this routine exists to fix, moved
; from most of a second down to one frame rather than removed.
;
; Repairing here instead is a fill under an already deep chain, and the first
; attempt HUNG: cy_obj_put + cy_fillc + a far call, five frames below a worker
; that got 256 BYTES then (SPEC.md 8 is 384 now), overran the slice and the
; kernel halted the
; machine in sch_stkdie exactly as it is meant to. Moving the call one frame
; shallower was not enough - four runs of four still hung - because the spine
; above it was 76 bytes of politeness. Flattening that (67.5.5) took the whole
; chain to 24 and this call is affordable out of what is left.
;
; The cost is that an object damaged TWICE in one frame is now drawn twice
; where the sweep drew it once. Both are correct; the second draw is not
; waste, because between them the object really was cut into again.
;
; in:  DI = the object that did the erasing (skipped), cy_sol..cy_sob = the
;      rect it gave back. Preserves SI, CX and DI; AX/BX/DX and the flags are
;      scratch, which every one of the four call sites is (each either ends
;      the routine or reloads on the next line).
; -----------------------------------------------------------------------------
cy_obj_dmg:
%ifdef CYPROF
    inc word [cy_pf_dmg]            ; scans: each walks all CY_NOBJ blocks
%endif
    push si
    push cx
    mov si, cy_ost
    mov cx, CY_NOBJ
.each:
    cmp si, di
    je .next                        ; the one that just drew is already right
    cmp byte [si], 0
    je .next                        ; not on the glass
    mov ax, [si + 6]                ; its right vs the damage's left
    cmp ax, [cy_sol]
    jl .next
    mov ax, [si + 2]
    cmp ax, [cy_sor]
    jg .next
    mov ax, [si + 8]
    cmp ax, [cy_sot]
    jl .next
    mov ax, [si + 4]
    cmp ax, [cy_sob]
    jg .next
    call cy_obj_put                 ; it lost pixels and it will not get them
.next:                              ; back on its own: it did not move, so its
                                    ; own cy_obj_show takes the did-not-move
                                    ; exit and draws nothing
    add si, CY_OBSZ
    loop .each
    pop cx
    pop si
    ret

; cy_dmg_rect - AX/BX/CX/DX is a rect that has just been painted BACKGROUND by
; something that is not a mover. Mark whatever stood in it.
;
; Every background write in the playfield has to come through here or through
; cy_rsub, or the thing it erased is gone until it happens to move. The two
; that did not were the claw's own NOTCH and the message banner - and both sit
; exactly where the player is, now that CY_TOPD put the claw and the arrived
; enemies on the same ring.
cy_dmg_rect:
    push di
    mov [cy_sol], ax
    mov [cy_sot], bx
    mov [cy_sor], cx
    mov [cy_sob], dx
    xor di, di                      ; no self to skip
    call cy_obj_dmg
    pop di
    ret

; cy_obj_put - draw block SI again, from what it says is on the glass.
; Preserves CX (cy_obj_dmg, its one caller, is counting the table down in it)
; and SI; AX/BX/DX are scratch.
cy_obj_put:
%ifdef CYPROF
    inc word [cy_pf_put]            ; ...and the repairs they actually cause
%endif
    push cx
    mov al, [si + 1] 
    call cy_setcol
    mov ax, [si + 2]
    mov bx, [si + 4]
    mov cx, [si + 6]
    mov dx, [si + 8]
    call cy_fillx
    mov ax, si                      ; EITHER claw carries a notch inside its
    sub ax, cy_ost                  ; own rect (67.5), and a plain refill would
    cmp ax, CY_OB_PL * CY_OBSZ      ; fill it in. The droid is the player's
    je .notch                       ; shape at another scale (67.9.3), so it
    cmp ax, CY_OB_DR * CY_OBSZ      ; is repaired by the identical arithmetic -
    jne .out                        ; the insets are absolute, not proportional
.notch:
    call cy_setbg
    mov ax, [si + 2]
    add ax, 2
    mov cx, [si + 6]
    sub cx, 2
    cmp ax, cx
    jg .out
    mov bx, [si + 4]
    mov dx, [si + 8]
    dec dx
    cmp bx, dx
    jg .out
    call cy_fillx                   ; NO cy_dmg_rect here. This routine is
                                    ; what cy_obj_dmg calls, so damaging from
                                    ; inside it is unbounded recursion - and
                                    ; it hangs the game rather than drawing
                                    ; anything wrong. Whatever this notch
                                    ; erases was already covered by the erase
                                    ; that caused the repair.
.out:
    pop cx
    ret

; cy_obj_forget - the glass was cleared under us (a full repaint), so every
; block must stop claiming pixels it no longer owns. Missile Command's
; `mc_draw_all` invalidator: an erase against a stale rect would cut a hole in
; whatever the repaint just drew.
cy_obj_forget:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    mov di, cy_ost
    mov cx, CY_NOBJ
.each:
    mov byte [di], 0
    add di, CY_OBSZ
    loop .each
    ret

; --- cy_setrect ---------------------------------------------------------------
; The new rect for a mover on (lane AL, depth AH) with half-extents BL/BH at
; full depth. The extents shrink with depth so an object genuinely recedes:
; (extent * (depth + 4)) / 20, which is the extent at the rim and a fifth of
; it at the far end, never negative and never rounded away to nothing.
; out: cy_snl..cy_snb
; -----------------------------------------------------------------------------
cy_setrect:
    push ax
    push bx
    push cx
    push dx
    push si

    mov [cy_tmpk], bx               ; the extents, out of the way of the mul
    mov bl, ah
    mov bh, 0
    add bx, 4
    mov [cy_tmpd], bx               ; the depth term

    call cy_lanepos                 ; CX/DX = the centre
    mov [cy_tmpx], cx
    mov [cy_tmpy], dx

    mov al, [cy_tmpk]               ; half width
    mov ah, 0
    mul word [cy_tmpd]
    mov bx, 20
    xor dx, dx
    div bx
    call cy_lanecap
    mov si, ax
    mov ax, [cy_tmpx]
    sub ax, si
    mov [cy_snl], ax
    mov ax, [cy_tmpx]
    add ax, si
    mov [cy_snr], ax

    mov al, [cy_tmpk + 1]           ; half height
    mov ah, 0
    mul word [cy_tmpd]
    mov bx, 20
    xor dx, dx
    div bx
    call cy_lanecap
    mov si, ax
    mov ax, [cy_tmpy]
    sub ax, si
    mov [cy_snt], ax
    mov ax, [cy_tmpy]
    add ax, si
    mov [cy_snb], ax

    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- cy_lanecap ---------------------------------------------------------------
; Bound a half-extent by the LANE, so a mover cannot reach the spokes that
; bound it - which is what 67.1's "the movers never touch the web" actually
; requires, and what a fixed depth ramp does not deliver. Near the far end a
; lane is a few pixels across while the ramp still wants four, and on the flat
; and vee webs it is narrow at every depth.
;
; A THIRD OF THE LANE'S DOMINANT SPAN, ON BOTH AXES, WITH A FLOOR OF ONE.
; Three earlier rules were wrong, and what said so was the diff against a full
; repaint for the first two and LOOKING AT IT for the third:
;
;   - HALF the span left the mover as wide as its lane, and rounding put it on
;     the spoke.
;   - Bounding only the axis the lane mostly runs along, and leaving the other
;     free as "radial", is exact for an axis-aligned lane and WRONG NEAR 45
;     DEGREES, where neither screen axis is radial. The free one then reached
;     straight through the spokes.
;
;   - A QUARTER kept every mover strictly inside its lane and made them ONE
;     OR TWO PIXELS for most of the tube - which, against a web whose spokes
;     are a dither and therefore already a row of dots, is indistinguishable
;     from the web itself. It reads as movers that are not there, and it is
;     what "still flashing in and out" turned out to be: they were never
;     flashing, they were too small to see.
;
; A third is the compromise, with a floor of one so a mover is never smaller
; than 3x3. The corner of an axis-aligned rect reaches half-extent * sqrt(2),
; so a third of the dominant span is 0.471 of it - inside the chord's half
; for an axis-aligned lane and marginal on a diagonal one. What that buys
; back is a mover you can see; what it costs is the occasional pixel of spoke,
; which 67.1's own accounting has to live with.
;
; in:  AX = the half-extent the ramp wants
; out: AX = the one it may have, never less than 1.
; -----------------------------------------------------------------------------
cy_lanecap:
    push bx
    push cx
    push dx
    mov bx, [cy_lspm]
    cmp bx, 255                     ; the byte multiply below wants it small,
    jbe .sm                         ; and a span this big never binds anyway
    mov bx, 255
.sm:
    push ax
    mov al, bl                      ; span * 85 / 256 == span / 3.01, and no
    mov ah, 0                       ; divide: an 8086 DIV here would cost more
    mov cl, 85                      ; than the whole cap saves
    mul cl
    mov bl, ah
    mov bh, 0
    pop ax
    or bx, bx
    jnz .have
    mov bx, 1                       ; never smaller than one pixel either side
.have:
    cmp ax, bx
    jbe .out
    mov ax, bx
.out:
    or ax, ax
    jnz .done
    mov ax, 1
.done:
    pop dx
    pop cx
    pop bx
    ret

; =============================================================================
; SCORE
;
; A dword, because Tempest 2000 is a score-attack game and six figures is a
; single good level. The formatter is the standard 32-bit long division by
; ten: the high word first, then the remainder joined to the low word.
; =============================================================================

; cy_score_add - add AX to the score, and pay a bonus life every 20,000.
cy_score_add:
    push ax
    push bx
    push dx
    add [cy_score], ax
    adc word [cy_score + 2], 0
    mov ax, [cy_score]
    mov dx, [cy_score + 2]
    mov bx, 20000
    div bx                          ; AX = score / 20000
    cmp ax, [cy_bonus]
    jbe .out
    mov [cy_bonus], ax
    cmp byte [cy_lives], 9
    jae .out
    inc byte [cy_lives]
    mov byte [cy_huddirty], 1
.out:
    pop dx
    pop bx
    pop ax
    ret

; cy_fmt - format the dword at SI into CX digits at DI, leading zeros.
cy_fmt:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov ax, [si]
    mov [cy_fnum], ax
    mov ax, [si + 2]
    mov [cy_fnum + 2], ax
    add di, cx
    dec di
.digit:
    mov ax, [cy_fnum + 2]
    xor dx, dx
    mov bx, 10
    div bx                          ; AX = hi/10, DX = remainder
    mov [cy_fnum + 2], ax
    mov ax, [cy_fnum]
    div bx                          ; DX:AX / 10 with DX carried in
    mov [cy_fnum], ax
    add dl, '0'
    mov [di], dl
    dec di
    loop .digit
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_fmt2 - the same for a plain word in AX, CX digits at DI.
cy_fmt2:
    push ax
    push bx
    push cx
    push dx
    push di
    add di, cx
    dec di
    mov bx, 10
.digit:
    xor dx, dx
    div bx
    add dl, '0'
    mov [di], dl
    dec di
    loop .digit
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; THE HUD (SPEC.md 67.6)
;
; One strip, one opaque `font_run`, and only the cells that CHANGED go out.
;
; Missile Command's SPEC.md 48.17 is the precedent and the measurement: its
; status strip re-lettered all 29 cells on every kill - ~29ms on a 4.77MHz
; Hercules machine, several times a second - when only the score's last digit
; had moved. Keeping the text the strip was last DRAWN with and emitting the
; span from the first differing cell to the last subsumes a per-field dirty
; bit rather than needing one: a field whose text has not changed draws
; nothing, whatever any flag said.
; =============================================================================

cy_hud_build:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).

    mov di, cy_hudbuf               ; blank the whole strip first, so a field
    mov cx, CY_HUDW                 ; that got SHORTER is erased by its own
    mov al, ' '                     ; padding rather than by a fill
    push es
    push ds
    pop es
    rep stosb
    pop es

    mov si, cy_score
    mov di, cy_hudbuf
    mov cx, 7
    call cy_fmt

    mov word [cy_hudbuf + 8], 'L' | ('V' << 8)
    mov ax, [cy_level]
    mov di, cy_hudbuf + 10
    mov cx, 2
    call cy_fmt2

    mov byte [cy_hudbuf + 13], 'x'
    mov al, [cy_lives]
    mov ah, 0
    mov di, cy_hudbuf + 14
    mov cx, 1
    call cy_fmt2

    ; The superzapper: one glyph per charge, so its state is legible at a
    ; glance and on every adapter - a colour would collapse on 1bpp.
    mov al, [cy_zap]
    mov ah, 0
    or ax, ax
    jz .pu
    mov cx, ax
    cmp cx, 3
    jbe .zn
    mov cx, 3
.zn:
    mov di, cy_hudbuf + 16
.zl:
    mov byte [di], 'Z'
    inc di
    loop .zl
.pu:
    ; the live powerups, one letter each - L(aser) D(roid) J(ump)
    mov di, cy_hudbuf + 20
    cmp word [cy_pw_laser], 0
    je .nd
    mov byte [di], 'L'
    inc di
.nd:
    cmp word [cy_pw_droid], 0
    je .nj
    mov byte [di], 'D'
    inc di
.nj:
    cmp byte [cy_pw_jump], 0
    je .done
    mov byte [di], 'J'
.done:
    ret

; cy_hud_emit - compare against the shadow and letter only what moved.
cy_hud_emit:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).

    mov cx, [cy_hudw]               ; how many cells this window can show
    or cx, cx
    jz .out
    mov word [cy_hf0], -1
    mov word [cy_hf1], -1
    xor bx, bx
.scan:
    cmp bx, cx
    jae .done
    mov al, [cy_hudbuf + bx]
    cmp al, [cy_hudsh + bx]
    je .nx
    cmp word [cy_hf0], -1
    jne .lo
    mov [cy_hf0], bx
.lo:
    mov [cy_hf1], bx
.nx:
    inc bx
    jmp short .scan
.done:
    cmp word [cy_hf0], -1
    je .out                         ; unchanged: nothing goes out at all

    mov si, [cy_hf0]                ; refresh the shadow over the span
    mov cx, [cy_hf1]
    sub cx, si
    inc cx
    mov di, si
    add di, cy_hudsh
    add si, cy_hudbuf
    push es
    push ds
    pop es
    push cx
    rep movsb
    pop cx
    pop es

    mov si, [cy_hf0]                ; ...and letter it as ONE opaque run
    add si, cy_hudbuf
    mov di, si
    add di, cx
    mov al, [di]
    mov [cy_hsav], al
    mov byte [di], 0                ; NUL-terminate the span in place, and put
                                    ; the byte back after: font_run takes a
    mov cx, [cy_hf0]                ; string and the strip is not one
    shl cx, 1
    shl cx, 1
    shl cx, 1                       ; cell -> pixels (8086: no shl reg, imm)
    mov dx, 1
    call cy_textw
    mov al, [cy_hsav]
    mov [di], al
.out:
    ret

; cy_hud_clr - invalidate the shadow with a byte no field can contain, so
; every cell reads as changed. Called by every full repaint.
cy_hud_clr:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    mov di, cy_hudsh
    mov cx, CY_HUDW
    mov al, 0xFF
    push es
    push ds
    pop es
    rep stosb
    pop es
    ret

cy_hud_draw:
    call cy_hud_build
    call cy_hud_emit
    mov byte [cy_huddirty], 0
    ret

; =============================================================================
; THE SPIKES (SPEC.md 67.7)
;
; The one thing in this game that breaks the "movers never touch static art"
; invariant, and it is worth stating why it is allowed to.
;
; A spiker builds a spike UP ITS OWN LANE, which is exactly where everything
; else travels - so a mover's erase cuts it, and there is no arrangement of
; the drawing that avoids that. SPEC.md 48.9.1's rule applies instead: an
; optimisation that stops something being redrawn every frame inherits every
; place that used to rely on that redraw, so the fix is a damage MARK. A
; mover that erased over a spiked lane marks it, and at most CY_SPKREP lanes
; are repaired per frame - a bound, because a flipper descending a fully
; spiked lane would otherwise repair sixteen segments every frame for ever.
; A repair one frame late is invisible; an unbounded one is a stutter.
; =============================================================================

CY_SPKREP   equ 2

; cy_spk_mark - a mover at (lane AL, depth AH) is about to erase. Mark the
; lane if it has a spike that reaches that depth.
cy_spk_mark:
    call cy_web_mark                ; every caller is a mover with its lane in
                                    ; AL, so the web mark rides along rather
                                    ; than being threaded through four loops
    push bx
    mov bl, al
    mov bh, 0
    cmp bl, CY_MAXLANE
    jae .out
    mov al, [cy_spk + bx]
    or al, al
    jz .out
    cmp ah, al
    ja .out                         ; above the spike's tip: nothing to repair
    mov byte [cy_spkd + bx], 1
.out:
    pop bx
    ret

; cy_spk_draw - draw lane BL's spike, whole, in the enemy-secondary pen.
;
; A chain of small marks, one per depth step it has reached, because a lane
; is not axis-aligned and one rect cannot follow it. The chain is why the
; repair is BOUNDED (CY_SPKREP a frame): a full-height spike is CY_DEPTH
; fills, and repairing several of those every frame would be the stutter the
; bound exists to prevent.
cy_spk_draw:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    mov bh, 0
    mov [cy_tmpn], bx               ; the lane, out of the way of cy_lanepos
    mov bl, [cy_spk + bx]
    mov bh, 0
    mov [cy_tmpd], bx               ; how far up it has reached
    or bx, bx
    jz .clean
    mov al, [cy_c_e2]
    call cy_setcol
    xor si, si
.each:
    mov bx, [cy_tmpn]
    mov ax, si                      ; SI < CY_NDEPTH, so AH is already 0
    mov ah, al                      ; AH = depth
    mov al, bl                      ; AL = lane
    call cy_lanepos                 ; CX/DX = the lane centre at that depth
    mov ax, cx
    dec ax
    mov bx, dx
    dec bx
    mov cx, ax
    inc cx
    inc cx
    mov dx, bx
    inc dx
    inc dx
    call cy_fillc
    inc si
    cmp si, [cy_tmpd]
    jb .each
.clean:
    mov bx, [cy_tmpn]
    mov byte [cy_spkd + bx], 0
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_spk_repair - spend up to CY_SPKREP marks.
cy_spk_repair:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    mov cx, CY_SPKREP
    xor bx, bx
.each:
    cmp bx, [cy_nlane]
    jae .out
    cmp byte [cy_spkd + bx], 0
    je .next
    call cy_spk_draw                ; (which preserves everything)
    dec cx
    jz .out
.next:
    inc bx
    jmp short .each
.out:
    ret

%ifdef CYTRACE
; =============================================================================
; cy_trace (make CYTRACE=1) - WHO painted background over the watch rect?
;
; Every theory about a vanishing mover so far has been a reading of the source,
; and every one has been wrong. This asks the machine instead: the host writes
; a rect into cy_twl..cy_twb, and every background fill that lands in it
; records ITS CALLER'S RETURN ADDRESS - which maps straight back to a symbol
; with nasm's listing, exactly as tools/cyunwind does for the stack.
;
; No tagging of call sites, so it cannot miss one that was added later.
; Called from cy_fillx with the final content rect in AX/BX/CX/DX.
; =============================================================================
cy_trace:
    push bp
    push ax
    push bx
    push cx
    push dx
    mov bp, sp                      ; [bp+0]=dx +2=cx +4=bx +6=ax +8=bp
                                    ; [bp+10] = return into cy_fillx
                                    ; [bp+12] = cy_fillx's OWN caller
    cmp byte [cy_col], CY_C_BG
    jne .out
    mov ax, [ss:bp + 2]             ; x2 vs watch left
    cmp ax, [cy_twl]
    jl .out
    mov ax, [ss:bp + 6]             ; x1 vs watch right
    cmp ax, [cy_twr]
    jg .out
    mov ax, [ss:bp + 0]             ; y2 vs watch top
    cmp ax, [cy_twt]
    jl .out
    mov ax, [ss:bp + 4]             ; y1 vs watch bottom
    cmp ax, [cy_twb]
    jg .out
    inc word [cy_tn]
    ; COPY A WINDOW OF THE STACK, not a fixed frame. cy_fillx's callers push
    ; different numbers of registers before calling it, so "the caller's
    ; caller" is at a different offset for each - the first attempt read
    ; cy_fillc's saved DX as a return address. The host picks the code
    ; addresses out of the window.
    push si
    push di
    mov si, bp
    add si, 10
    mov di, [cy_ti]
    add di, cy_tbuf
    mov cx, CY_TWORDS
.cp:
    mov ax, [ss:si]                 ; NOT `rep movsw`: its source is DS:SI and
    mov [di], ax                    ; the stack is in SS, which is a different
    add si, 2                       ; segment here (SPEC.md 2.1)
    add di, 2
    loop .cp
    pop di
    pop si
    mov bx, [cy_ti]
    add bx, CY_TWORDS * 2
    cmp bx, CY_TBUF * CY_TWORDS * 2
    jb .keep
    xor bx, bx
.keep:
    mov [cy_ti], bx
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    pop bp
    ret
%endif

; =============================================================================
; THE FULLSCREEN CURSOR (SPEC.md 67.17)
;
; A bracket holds the gfx lock for the whole session, so the kernel's arrow is
; off the screen and the aim-by-click that works in a window has nothing to aim
; WITH. The app draws its own.
;
; It is XOR, so the erase is the draw, and it is bracketed around the frame:
; erased FIRST, before the update and the render, and drawn LAST. That is what
; makes it correct without any knowledge of what the frame is going to draw -
; nothing runs between the draw and the next erase, so the pixels it inverts
; are exactly the pixels it un-inverts. The alternative, drawing it once and
; taking it off only where something is about to overlap, is Missile Command's
; SPEC.md 48.11 and it needs a hook in every primitive; here the frame already
; costs a hundred rects and two more do not show.
;
; The position is BANKED rather than re-read at erase time. Re-reading is the
; classic XOR smear: the mouse moves between the draw and the erase, the erase
; lands somewhere the draw never did, and the marker leaves a permanent trail.
; =============================================================================
CY_CURR     equ 3                   ; half-size: a 7x7 open square

cy_cur_erase:
    cmp byte [cy_curon], 0
    je .out
    mov byte [cy_curon], 0
    mov ax, [cy_curx]
    mov bx, [cy_cury]
    jmp short cy_cur_xor
.out:
    ret

cy_cur_draw:
    cmp byte [cy_inbr], 0
    je .out                         ; windowed: the kernel's arrow is there
    call OSAPI_MOUSE                ; CX/DX = SCREEN x/y
    mov ax, cx
    sub ax, [cy_ox]
    mov bx, dx
    sub bx, [cy_oy]
    mov [cy_curx], ax
    mov [cy_cury], bx
    mov byte [cy_curon], 1
    jmp short cy_cur_xor
.out:
    ret

; cy_cur_xor - invert the marker at content (AX,BX).
cy_cur_xor:
    ; Preserves nothing: cy_fsx_main's loop is its only caller and reloads.
    mov cx, ax
    add cx, CY_CURR
    sub ax, CY_CURR
    mov dx, bx
    add dx, CY_CURR
    sub bx, CY_CURR
    call cy_clamp                   ; content coords, and the box is the
    jc .out                         ; playfield, not the screen
    add ax, [cy_ox]
    add cx, [cy_ox]
    add bx, [cy_oy]
    add dx, [cy_oy]
    call OSAPI_GFX_XOR_RECT         ; an OUTLINE, not a fill: a solid block
.out:                               ; hides whatever it is being aimed at
    ret

; --- cy_bottom_lane -----------------------------------------------------------
; The lane whose spot on the lip is lowest on screen - where a Tempest player
; expects to start, and the anchor SPEC.md 67.16's arrow winding is chosen for.
; out: AX = the lane. Preserves everything else.
; -----------------------------------------------------------------------------
; cy_home_ck - spend a new level's claim on the claw's start lane, if the web
; exists yet. It cannot live inside cy_layout: cy_startlevel does not force a
; relayout, so the flag would sit unspent until the next resize.
cy_home_ck:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    cmp byte [cy_phome], 0
    je .out
    cmp word [cy_nlane], 0
    je .out                         ; no web yet - ask again next frame
    mov byte [cy_phome], 0
    call cy_bottom_lane
    mov [cy_plane], ax
    mov ax, [cy_dlane]              ; ...AND THE DROID WITH IT (SPEC.md 67.9).
    cmp ax, [cy_nlane]              ; cy_clearboard does not touch [cy_pw_droid]
    jb .dok                         ; or [cy_dlane], so a droid still out when
    mov ax, [cy_nlane]              ; the level changes keeps a lane number the
    dec ax                          ; OLD web had - and the eight shapes are 16
    mov [cy_dlane], ax              ; or 12 lanes, so on a 12-lane web it drew
.dok:                               ; itself from rows 12..15 of cy_vx/cy_vy,
                                    ; which still hold the previous shape's
                                    ; coordinates: in bounds, wrong geometry,
                                    ; and a claw that cannot be reached where
                                    ; it appears to be. HERE and not in
                                    ; cy_startlevel for this routine's own
                                    ; stated reason - [cy_nlane] is not the new
                                    ; web's until cy_build_verts has run
.out:
    ret

cy_bottom_lane:
    push bx
    push cx
    push dx
    push si
    xor si, si
    xor bx, bx                      ; best lane
    mov word [cy_tmpbest], 0x8000   ; ...and its y, as low as a word goes
.each:
    cmp si, [cy_nlane]
    jae .done
    mov ax, si
    mov ah, CY_TOPD
    call cy_lanepos                 ; CX/DX = that lane's spot on the lip
    cmp dx, [cy_tmpbest]
    jle .next                       ; SIGNED: a content y can be negative on a
    mov [cy_tmpbest], dx            ; box too small for the web
    mov bx, si
.next:
    inc si
    jmp short .each
.done:
    mov ax, bx
    pop si
    pop dx
    pop cx
    pop bx
    ret

; =============================================================================
; SOUND (SPEC.md 67.15)
;
; One tone channel, one table, and the pitches chosen so the four things a
; player needs to hear cannot be confused with each other. Reported from the
; field as "I can't tell what is missing, what is hitting, and when they die":
; a kill made no sound at all, and death was one 120 Hz blip that a burst of
; fire walked straight over.
;
; The rule the table exists to enforce is that PRIORITY has to agree with what
; the sound is FOR. Fire happens every few frames and is the least important
; thing on the channel; a kill has to be audible over a stream of it; a death
; has to be audible over everything. OSAPI_SND_TONE refuses a request from
; below the current owner's priority (SPEC.md 34), so the ordering here IS the
; mixing policy, and getting it upside down is a kill sound nobody ever hears.
;
; A tone is worker-safe by construction (SPEC.md 20.6 rule 7): snd_req_inst
; stamps the grant with the running task's own instance when no callback is
; being dispatched, so it is attributed to us and released at teardown.
; in: AL = CYS_* index. Preserves everything.
; =============================================================================
CYSFX_FIRE  equ 0
CYSFX_KILL  equ 1
CYSFX_SPLIT equ 2
CYSFX_PU    equ 3
CYSFX_ZAP   equ 4
CYSFX_JUMP  equ 5
CYSFX_DIE1  equ 6
CYSFX_DIE2  equ 7
CYSFX_DIE3  equ 8

; freq, ticks, priority
cy_sfxtab:
    dw 1400
    db 1, 0x40                      ; FIRE  - short, high, and the lowest
    dw  700                         ;         priority on the channel
    db 3, 0x58                      ; KILL  - an octave down from the blip and
                                    ;         three times as long: it lands ON
                                    ;         a fire and wins
    dw  990                         ; SPLIT - a tanker coming apart is not a
    db 2, 0x58                      ;         kill, and says so by going UP
    dw 1800
    db 3, 0x50                      ; PU    - the reward, brightest of all
    dw  220
    db 6, 0x60                      ; ZAP   - the lowest thing you can do on
    dw  900
    db 2, 0x40                      ; JUMP
    dw  400
    db 8, 0x78                      ; DIE   - three steps FALLING across the
    dw  260                         ;         death animation. A sweep is what
    db 8, 0x78                      ;         a single tone cannot be, and the
    dw  160                         ;         one shape nothing else here has
    db 9, 0x78
cy_sfxtab_end:
%if (cy_sfxtab_end - cy_sfxtab) != (CYSFX_DIE3 + 1) * 4
  %error "cy_sfxtab is not one 4-byte row per CYSFX_* index"
%endif

cy_sfx:
    push ax
    push bx
    push cx
    push dx
    mov bl, al
    mov bh, 0
    shl bx, 1
    shl bx, 1                       ; 4 bytes a row
    mov ax, [cy_sfxtab + bx]
    mov cl, [cy_sfxtab + bx + 2]
    mov ch, 0
    mov dl, [cy_sfxtab + bx + 3]
    call OSAPI_SND_TONE
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; LEVEL AND GAME SET-UP
; =============================================================================

cy_newgame:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).
    call cy_unpromise               ; a new game moves: withdrawn first (67.27)
    mov byte [cy_ient], 0           ; ABANDON a half-typed name. cy_init_key
                                    ; swallows every key while the prompt is
                                    ; up, so the player cannot reach here with
                                    ; the keyboard - but Game > New Game can,
                                    ; and a prompt left standing into the new
                                    ; game would eat every keystroke of it
    mov word [cy_score], 0
    mov word [cy_score + 2], 0
    mov word [cy_bonus], 0
    mov byte [cy_lives], 3
    mov word [cy_level], 1
    mov byte [cy_zap], 0            ; ...and cy_startlevel's recharge below is
                                    ; what makes it 1, so level 1 is told about
                                    ; its charge exactly as every later one is
    mov word [cy_pw_laser], 0
    mov word [cy_pw_droid], 0
%ifdef DROIDNOW
    mov word [cy_pw_droid], 30000   ; THE PLAY-TEST INSTRUMENT (SPEC.md 67.9.5)
%endif                              ; and it never ships: see the Makefile
    mov byte [cy_pw_jump], 0
                                    ; ...and into cy_startlevel

; cy_startlevel - pick the shape, clear the board, and begin the warp.
cy_startlevel:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).

    mov ax, [cy_level]              ; the shape cycles through the eight
    dec ax
    xor dx, dx
    mov bx, CY_NSHAPE
    div bx
    mov bx, dx
    shl bx, 1
    mov ax, [cy_shapes + bx]
    mov [cy_shape], ax

    call cy_clearboard              ; ...which zeroes cy_left for us
    mov word [cy_needlay], CY_LAYFULL
    mov byte [cy_state], CYS_WARPIN
    mov byte [cy_wpha], CY_WARP_SPOKE
    mov byte [cy_wstarted], 0
    mov byte [cy_huddirty], 1
    mov word [cy_spawnt], 0
    call cy_zap_recharge            ; SPEC.md 67.23.3: one charge on the house,
                                    ; every level, and the line that says so
    jmp cy_wavesize

; cy_wavesize - how many enemies this level owes, and how fast they come.
;
; The ramp is the whole difficulty curve: 8 at level 1 rising by three a
; level to a cap of 40, and the kinds unlock one at a time so the first level
; is flippers and nothing else.
cy_wavesize:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).
    mov ax, [cy_level]
    dec ax
    mov bx, 3
    mul bx                          ; AX = (level - 1) * 3, which both ramps
    push ax                         ; below are built on
    add ax, 8
    cmp ax, 40
    jbe .cap
    mov ax, 40
.cap:
    mov [cy_towave], ax
    mov [cy_wleft], ax

    mov bx, [cy_level]              ; the kinds available, by level (a level
    cmp bx, 7                       ; is never 0: cy_newgame starts it at 1)
    jbe .k
    mov bx, 7
.k:
    mov al, [cy_kindlv - 1 + bx]
    mov [cy_kinds], al

    ; Base climb speed, in depth-units a frame. The tube is
    ; (CY_TOPD - CY_FARD) * 256 = 3,328 units, so 15 a frame is 222 frames -
    ; TWELVE SECONDS at 18.2fps - for a level-1 flipper end to end, rising to
    ; about three seconds by level 15. Each kind then scales this by its own
    ; trait (cy_ekspd), which is where "some enemies ascend faster" lives.
    pop ax                          ; (level - 1) * 3 again
    add ax, 15
    cmp ax, 55
    jbe .sc
    mov ax, 55
.sc:
    mov [cy_espd], ax
    ret

; cy_kindspd - AL = kind; out AX = the depth-units a frame that kind climbs.
;
; The trait table is in EIGHTHS of the level's base speed, so it is one
; multiply and one shift and no division. A fuseball is the fast one and a
; spiker the slow one, which is what makes meeting a new kind feel like a new
; problem rather than more of the same - and both unlock late (67.8), so the
; variety arrives with the difficulty.
cy_kindspd:
    push bx
    push cx
    push dx
    mov bl, al
    mov bh, 0
    cmp bx, CYE_KINDS
    jb .ok
    xor bx, bx
.ok:
    mov al, [cy_ekspd + bx]
    mov ah, 0
    mul word [cy_espd]
    mov cl, 3
    shr ax, cl                      ; / 8
    or ax, ax
    jnz .out
    mov ax, 1                       ; never zero: an enemy that cannot climb
.out:                               ; is one the wave can never be rid of
    pop dx
    pop cx
    pop bx
    ret

cy_clearboard:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).
    push es
    push ds
    pop es
    mov di, cy_e_kind               ; every enemy slot free...
    mov cx, CY_MAXENEM
    mov al, 0xFF
    rep stosb
    ; ...and then ONE run of zeros, which DI is already at: the rim walks'
    ; phases, every shot, enemy shot, powerup, grace window, debris particle
    ; and both spike arrays. They are one CBUF on purpose (.bss), because
    ; this used to be one pass PER ARRAY - and before that a single run over
    ; buffers that were not adjacent, which cleared cy_s_act and ran on
    ; through cy_s_lane, cy_s_pierce and half of cy_s_dp while enemy shots,
    ; powerups and DEBRIS were never cleared at all. Debris is what showed:
    ; it is drawn by the play pass and moved only by the death pass, so the
    ; particles from one death sat on the web as motionless dots for the rest
    ; of the game. A grace window left open is a pickup filed on the last
    ; level and taken on the first frame of the next one.
    mov cl, CY_CLRSZ                ; (CH is 0 out of the run above)
    xor al, al
    rep stosb
    pop es
    ; AND FORGET WHAT IS ON THE GLASS. Freeing the slots above does not erase
    ; anything - the caller's full repaint does that - but a block still
    ; claiming shown=1 for a slot nothing renders any more is a PHANTOM: no
    ; pass will ever hide it, and cy_obj_dmg will faithfully "repair" it back
    ; onto the web every time something erases nearby. Eight dead debris
    ; particles from one death did exactly that, appearing and vanishing as
    ; dots for the rest of the game.
    call cy_obj_forget
    mov word [cy_plane], 0
    mov byte [cy_phome], 1          ; ...and cy_layout puts it at the BOTTOM
    mov word [cy_pjump], 0
    mov byte [cy_firereq], 0
    mov byte [cy_firecd], 0
    mov word [cy_dietim], 0
    ; ...AND THE ALIVE COUNT. This is what hung the game after a death: the
    ; enemies were freed here without ever being counted out, so cy_left kept
    ; the tally of whatever had been on the web when the player died, and
    ; cy_wave_ck - which needs cy_wleft AND cy_left at zero - could never
    ; fire again. The level simply never ended.
    mov word [cy_left], 0
    ret

; =============================================================================
; THE WORKER (SPEC.md 20.6)
;
; The game IS the worker task, for Arkanoid's reason (SPEC.md 44): an enemy
; has to keep climbing between keystrokes, and a window callback only runs
; when something happens to the window.
;
; It sleeps to a DEADLINE rather than for a duration, and MISSES a frame
; rather than chasing one: chasing the deadline IS the judder, because motion
; here is per-frame and a catch-up frame moves everything at double speed.
; =============================================================================
cy_worker:
    call OSAPI_GET_TICKS
    mov [cy_due], ax
.loop:
    mov bx, [cy_win]
    call OSAPI_TASK_ALIVE           ; the lock must NOT be held here (rule 4);
                                    ; if our close box was clicked this never
                                    ; returns and the task ends inside it
    inc word [cy_due]
    call OSAPI_GET_TICKS
    mov bx, [cy_due]
    sub bx, ax                      ; signed, and wrap-safe by subtraction
    jle .behind
    mov ax, bx
    call OSAPI_TASK_SLEEP
    jmp short .frame
.behind:
    mov [cy_due], ax                ; late: re-anchor rather than catch up
.frame:
    call cy_focus_ck
    call cy_update
    call cy_render
    jmp .loop

; --- cy_focus_ck --------------------------------------------------------------
; A real-time game is told when it GAINS the front and never when it loses it,
; so it has to ask - and it takes TWO questions (SPEC.md 12.6/44.8).
; OSAPI_WM_TOP answers who is frontmost; OSAPI_MENU_OWNER answers who the
; active APPLICATION is, and only the second catches a click on the bare
; desktop, which hands the menu bar to Locator without moving the z-order.
; Neither takes a lock, so both are legal from here.
; -----------------------------------------------------------------------------
cy_focus_ck:
    cmp byte [cy_inbr], 0
    jne .out                        ; inside a bracket we ARE the machine
    call OSAPI_WM_TOP
    cmp bx, [cy_win]
    jne .away
    call OSAPI_MENU_OWNER
    cmp bx, [cy_win]
    jne .away
    jmp short .out
.away:
    cmp byte [cy_state], CYS_PLAY
    jne .out
    mov byte [cy_state], CYS_PAUSE  ; sticky: a game that restarts the instant
    mov byte [cy_msgdirty], 1       ; a window is raised is one nobody was
.out:                               ; watching yet (SPEC.md 44.8)
    ret

; =============================================================================
; UPDATE - lock-free. It may not draw and it may not take the gfx lock.
; =============================================================================
cy_update:
    ; Preserves nothing: it is on the worker's spine (SPEC.md 67.5.5), and
    ; both callers reload every register they use on the next line.
    call cy_kbdrain                 ; EVERY state, not just play: it lived in
                                    ; cy_input, which cy_play_update alone
                                    ; calls, so the drain stopped at the game
                                    ; over screen and the machine died 18
                                    ; seconds in instead of 1 (SPEC.md 67.11.2)
    mov al, [cy_state]
    cmp al, CYS_TITLE
    je .title
    cmp al, CYS_PLAY
    je .play
    cmp al, CYS_DIE
    je .die
    cmp al, CYS_OVER
    je .over
    jmp short .out
.title:
    call cy_title_update
    jmp short .out
.play:
    call cy_play_update
    jmp short .out
.die:
    call cy_die_update
    jmp short .out
.over:
    call cy_over_update
.out:
    ret

; =============================================================================
; RENDER - takes the lock, arms the clip, and draws.
;
; Inside a fullscreen-exclusive bracket the lock is already held for the whole
; session and there is no clip region to arm (nothing can be on top of us), so
; both are a branch here rather than at every call site.
;
; IT PRESERVES NOTHING, AND NEITHER DOES ANYTHING ON THE DRAWING SPINE BELOW
; IT. That is SPEC.md 67.5.5 and it is a stack decision, not a style: a worker
; gets 384 BYTES (SPEC.md 8) and this app's spine is seven frames deep, so six
; routines each politely banking AX..DX cost 60 of them for nothing. Both
; callers - cy_worker's loop and the fullscreen bracket's - reload every
; register they use from memory on the next line, so there was never anything
; to preserve.
; =============================================================================
cy_render:
    cmp byte [cy_inbr], 0
    jne .draw                       ; the bracket holds the lock already

    call OSAPI_GFX_LOCK
    cmp byte [cy_prom], 0           ; A PROMISED, STILL PAUSE DOES NOT ARM
    je .look                        ; (SPEC.md 67.27, 11.96.1): arming drops
    call cy_still                   ; the raise cache, so a paused game that
    jnc .unlk                       ; armed every tick would destroy the cache
.look:                              ; it promised for whenever it is partly
                                    ; visible - and there is nothing to draw
    mov ax, KERNEL_SEG              ; A WORKER MUST LOAD ES ITSELF. Only a
    mov es, ax                      ; CALLBACK arrives with ES = KERNEL_SEG
                                    ; (SPEC.md 20.1); a worker is entered
                                    ; through the dispatcher and ES is
                                    ; whatever the last slot left. Without
                                    ; this the visible test reads our own
                                    ; image at W_FLAGS - it assembles, it
                                    ; runs, and the frame is silently skipped
    mov bx, [cy_win]
    test word [es:bx + W_FLAGS], 2  ; still visible?
    jz .skip
    call OSAPI_WM_CLIP_SET
    jc .skip                        ; not one pixel of us is visible
.draw:
    call cy_pen_forget              ; the hold starts here
    call cy_track
    call cy_home_ck
    cmp word [cy_nlane], 0
    je .small

    cmp byte [cy_full], 0
    je .nofull
    call cy_draw_all                ; ...and FALL THROUGH. A repaint used to
                                    ; end the frame here (SPEC.md 67.5.6), and
                                    ; cy_draw_all draws the web, the spikes,
                                    ; the HUD and the banner and NOT ONE
                                    ; MOVER - so every repaint was a frame
                                    ; with no enemies and no player in it, and
                                    ; a repaint on the target machine is ~200ms
.nofull:
    cmp byte [cy_pnon], 0
    jne .fin                        ; THE PANEL OWNS THE SCREEN. Without this
                                    ; the state render runs underneath it and
                                    ; cy_panel_draw puts the whole box back on
                                    ; top - a bed fill, a frame and a dozen
                                    ; opaque runs EVERY FRAME, which is
                                    ; PERFORMANCE.md's double-draw with the
                                    ; panel as the second layer
.parts:
    call cy_state_render
    jmp short .fin
.small:
    call cy_small_render
.fin:
    call cy_panel_draw              ; LAST and over everything, whatever the
                                    ; state drew underneath it
    cmp byte [cy_inbr], 0
    jne .out
    call cy_promise                 ; the glass is the present: still or not.
.unlk:                              ; (NOT in the bracket: no wm_* setter is
    call OSAPI_GFX_UNLOCK           ; a bracket's call, SPEC.md 53.7)
    jmp short .out
.skip:
    ; The update ran and the screen did not follow, so every "where it is
    ; DRAWN" rect is now a claim about pixels nobody can see. The next frame
    ; that CAN draw owes a whole one (Missile Command's skipped-frame rule).
    mov byte [cy_full], 1
    call cy_unpromise               ; ...and what the kernel banked is the past
    call OSAPI_GFX_UNLOCK
.out:
    ret

; --- cy_still / cy_promise / cy_unpromise (SPEC.md 67.27) ---------------------
; cy_still: CF = 0 when the glass will stay right until the player does
; something - a PAUSED game, outside the bracket, with its PAUSED banner on
; the glass and no repaint, layout, HUD or panel owed - and CF = 1 otherwise.
; PAUSE is the only such state: the attract screen and the warps animate, the
; game-over screen runs its debris and its clock, and PLAY is never promised
; because cy_focus_ck's pause is noticed by the WORKER a frame after the
; window over us came up - after the kernel banked us - and its banner's draw
; is then skipped while covered. Withdrawn through play, the raise repaints
; with the banner, and the still face after it is promised then.
;
; cy_promise says that to the kernel as WF_SAVEU, cy_unpromise withdraws it,
; and [cy_prom] is what the kernel was last told, so OSAPI_WM_FLAG is called
; on a CHANGE (the class is born without the flag, as bss is born zero). Gfx
; lock held (SPEC.md 20.6 rule 7: the clear frees the cache). In the bracket
; [cy_prom] is always 0 - cy_go_fsx withdrew it and cy_still answers CF = 1
; there - so cy_key_common, which the bracket's loop shares, never reaches
; the kernel from inside one. All three preserve every register; cy_promise
; and cy_unpromise the flags too.
; -----------------------------------------------------------------------------
cy_still:
    cmp byte [cy_inbr], 0
    jne .no
    cmp byte [cy_state], CYS_PAUSE
    jne .no
    cmp word [cy_needlay], 0        ; ...and cy_full, the byte after it
    jne .no
    cmp byte [cy_huddirty], 0
    jne .no
    cmp word [cy_msgp], cy_s_paused ; the banner ON THE GLASS (cy_msg_render)
    jne .no
    cmp byte [cy_pnon], 0
    je .yes
    cmp byte [cy_pndirty], 0
    jne .no
.yes:
    clc
    ret
.no:
    stc
    ret

cy_promise:
    pushf
    push ax
    xor al, al
    call cy_still
    jc cy_unpromise.say
    inc ax
    jmp short cy_unpromise.say
cy_unpromise:
    pushf
    push ax
    xor al, al
.say:
    cmp al, [cy_prom]
    je .out
    push bx
    mov bx, [cy_win]
    mov [cy_prom], al
    mov ah, WFB_SAVEU
    call OSAPI_WM_FLAG              ; BX is [cy_win], never a stray register
    pop bx                          ; (SPEC.md 11.96.11.4)
.out:
    pop ax
    popf
    ret


; --- cy_state_render ----------------------------------------------------------
; Whatever the current state draws on top of the web. Factored out of cy_render
; because BOTH repaint paths owe it: a frame that clears the field and does not
; run this hands back a picture with no movers in it at all (SPEC.md 67.5.6).
; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
; -----------------------------------------------------------------------------
cy_state_render:
    mov al, [cy_state]
    cmp al, CYS_TITLE
    je .rtitle
    cmp al, CYS_WARPIN
    je .rwarp
    cmp al, CYS_WARPOUT
    je .rwarpo
    cmp al, CYS_PLAY
    je .rplay
    cmp al, CYS_DIE
    je .rplay
    cmp al, CYS_OVER
    je .rover
    cmp al, CYS_PAUSE
    je .rpause
    ret
.rtitle:
    jmp cy_title_render
.rwarp:
    jmp cy_warpin_render
.rwarpo:
    jmp cy_warpout_render
.rover:
    jmp cy_over_render
.rpause:
    ; cy_play_render, not cy_msg_render. A full repaint forgets every mover
    ; (cy_obj_forget), and the movers are put back by the PLAY pass and
    ; nowhere else - so a paused game that got repainted (covered and
    ; uncovered, minimised and restored) would sit there with its web and its
    ; HUD and no enemies at all until the player unpaused. Nothing moves
    ; while paused, so every object takes cy_obj_show's did-not-move exit and
    ; the pass costs a compare each.
.rplay:
    jmp cy_play_render

; --- cy_track -----------------------------------------------------------------
; Poll the content box. There is no "your window moved" callback that fires on
; a DRAG, and everything in this app is derived from the box - so it is asked
; every frame, which is Missile Command's SPEC.md 44.8 pattern and costs two
; far calls against a 55ms tick.
;
; A MOVE matters as much as a resize here, and more subtly: the warp's walk
; blocks hold SCREEN coordinates, so a window that moved invalidates every one
; of them at once.
; -----------------------------------------------------------------------------
cy_track:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    call cy_org                     ; AX/DX = origin, CX/BX = size
    cmp ax, [cy_ox]
    jne .moved
    cmp dx, [cy_oy]
    jne .moved
    cmp cx, [cy_cwid]
    jne .moved
    cmp bx, [cy_chgt]
    je .same
.moved:
    mov byte [cy_needlay], 1
.same:
    cmp byte [cy_needlay], 0
    je .out
    call cy_layout                  ; refuses (CF=1) when the box is too small
    mov byte [cy_full], 1
    call cy_hudw_calc
.out:
    ret

; how many HUD cells this window can actually show
cy_hudw_calc:
    push ax
    push cx
    push dx
    mov ax, [cy_cwid]
    mov cl, 3
    shr ax, cl
    cmp ax, CY_HUDW
    jbe .ok
    mov ax, CY_HUDW
.ok:
    mov [cy_hudw], ax
    pop dx
    pop cx
    pop ax
    ret

; --- cy_draw_all --------------------------------------------------------------
; A whole content repaint, and the single invalidation point for everything
; that caches what is on the glass.
; -----------------------------------------------------------------------------
cy_draw_all:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    mov byte [cy_full], 0

    call cy_setbg                   ; the field
    xor ax, ax
    xor bx, bx
    mov cx, [cy_cwid]
    dec cx
    mov dx, [cy_chgt]
    dec dx
    call cy_fillc

    inc word [cy_nfull]             ; how many whole repaints this session -
                                    ; a rate rather than a total, and the one
                                    ; number that says whether the incremental
                                    ; paths are being used at all
    call cy_obj_forget              ; the fill took every mover with it
    mov byte [cy_pndirty], 1        ; ...and the panel, if one is up
    call cy_hud_clr                 ; ...and the status strip's shadow
    mov word [cy_msgp], 0           ; ...and the banner
    mov byte [cy_msgdirty], 1

    mov al, [cy_state]
    cmp al, CYS_TITLE
    je .title
    cmp al, CYS_WARPIN
    je .warp
    cmp al, CYS_WARPOUT
    je .warp

    ; PLAY, DIE, OVER and PAUSE all sit on a finished web
    call cy_web_all
    call cy_spk_all
    call cy_hud_draw
    call cy_msg_render
    jmp short .out
.warp:
    ; A warp interrupted by a repaint restarts: the walks are the only record
    ; of how far it got and they cannot be replayed from the middle onto a
    ; blank field. Restarting is a fifth of a second and is always correct.
    mov byte [cy_wstarted], 0
    mov byte [cy_wpha], CY_WARP_SPOKE
    call cy_hud_draw
    jmp short .out
.title:
    call cy_title_static
.out:
    ret

; cy_web_all - the finished web, drawn whole. Only a full repaint calls this,
; and it is ~180ms on the target machine: it is the cost the warp exists to
; avoid paying as a lump, and it is paid here because a repaint has no
; animation to hide it behind.
; THE ORDER IS THE WARP'S ORDER, and it has to be. The far ring and the first
; pixels of every spoke land on the same vertices, so whichever is drawn
; SECOND owns those pixels - and the two are different colours. Drawn the
; other way round this produced a small ring of differing pixels at the
; vanishing point whenever a repaint replaced what the warp had laid: correct
; both times, and not the same picture.
cy_web_all:
    push ax
    mov al, CY_C_WEBFAR
    call cy_web_far
    mov al, CY_C_WEB
    call cy_setcol
    mov al, CY_WARP_SPOKE
    call cy_warp_lay
    mov ax, 0x7FFF
    call cy_warp_step
    mov al, CY_WARP_RIM
    call cy_warp_lay
    mov ax, 0x7FFF
    call cy_warp_step
    pop ax
    ret

cy_spk_all:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    xor bx, bx
.each:
    cmp bx, [cy_nlane]
    jae .out
    cmp byte [cy_spk + bx], 0
    je .next
    call cy_spk_draw                ; (which preserves everything)
.next:
    inc bx
    jmp short .each
.out:
    ret

cy_small_render:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    call cy_setbg
    xor ax, ax
    xor bx, bx
    mov cx, [cy_cwid]
    dec cx
    mov dx, [cy_chgt]
    dec dx
    call cy_fillc
    mov si, cy_s_small
    mov cx, 2
    mov dx, 2
    call cy_textw
    mov byte [cy_full], 0
    ret

; cy_full_repaint - a whole repaint from a CALLBACK, where the gfx lock is
; ALREADY held. It must not go through cy_render: gfx_lock is not reentrant
; (SPEC.md 20.6 rule 4) and taking it here deadlocks the machine with the UI
; task inside our own paint.
cy_full_repaint:
    push ax
    push cx
    call cy_pen_forget              ; a callback's hold is somebody else's
    mov byte [cy_full], 1
    call cy_track
    call cy_home_ck
    cmp word [cy_nlane], 0
    je .small
    call cy_draw_all
    call cy_state_render            ; the movers, in the SAME frame - a
    jmp short .out                  ; W_PAINT owes a whole picture and this
.small:                             ; used to hand back one with nothing
    call cy_small_render            ; moving in it (SPEC.md 67.5.6)
.out:
    pop cx
    pop ax
    ret

; =============================================================================
; PLAY (SPEC.md 67.8)
; =============================================================================

cy_play_update:
    ; The frame counter is bumped HERE and not in cy_update, because the only
    ; two things that read it - the AI droid's cadence and the powerup's
    ; pulse - are play-only, and a counter that kept running while paused made
    ; a paused screen change under a player who had stopped it.
    inc word [cy_frame]
    cmp byte [cy_firecd], 0
    je .cd
    dec byte [cy_firecd]
.cd:
    call cy_input
    call cy_player_move
    call cy_enemies_update
    call cy_shots_update
    call cy_eshots_update
    call cy_pu_update
    call cy_spawn_tick
    call cy_droid_lane              ; AFTER cy_player_move: the same-lane guard
    call cy_droid_tick              ; has to see where the player ended up
    call cy_laser_tick
    call cy_wave_ck
    ret

; --- cy_input -----------------------------------------------------------------
; The arrows a player HOLDS come from the key-state map (SPEC.md 9.7), never
; from int 16h: int 16h has no key-up, so a held arrow is a typematic stream
; with a delay before the first repeat - the paddle stutter SPEC.md 44.2
; measures and Arkanoid shipped twice before diagnosing. This call takes no
; lock and touches no port, so it is legal from the worker.
; -----------------------------------------------------------------------------
cy_input:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    mov word [cy_dir], 0
    mov al, KSC_LEFT
    call OSAPI_KEY_DOWN
    jnc .r
    mov word [cy_dir], -1
.r:
    mov al, KSC_RIGHT
    call OSAPI_KEY_DOWN
    jnc .wind
    mov word [cy_dir], 1
.wind:
    ; ON A CLOSED WEB THE LANE INDEX IS NOT A SCREEN DIRECTION (SPEC.md
    ; 67.16). The descriptors wind clockwise - lane 0 at 3 o'clock, then down
    ; and round - so a step of +1 moves RIGHT at the top of the ring and LEFT
    ; at the bottom, and the claw lives at the bottom: measured, it sits at
    ; content (222,115) in a 320x130 box, which is the near rim. So the arrows
    ; read backwards for the whole of where the game is played, and that is
    ; what was reported.
    ;
    ; The near rim is the anchor, so the sign is flipped there and nowhere
    ; else. An OPEN web (flat, vee, uu) needs no flip at all: its vertices run
    ; left to right, so +1 already means rightwards, and flipping it globally
    ; would break those exactly as badly.
    ;
    ; A tangent-following rule was considered and is wrong: at the left and
    ; right extremes of a ring the tangent is vertical, so "the neighbour with
    ; the greater x" cannot say which way to go, and holding a key bounces the
    ; claw between two lanes instead of carrying it round.
    cmp word [cy_closed], 0
    je .fire
    neg word [cy_dir]
.fire:
    ; FIRE IS A LEVEL TOO, and for the same reason the arrows are (SPEC.md
    ; 9.7): int 16h repeats only the LAST key pressed, so holding space and
    ; then touching an arrow stopped the repeats and the gun went quiet until
    ; space was released and pressed again. The map has no such rule - it
    ; answers about every key at once - so holding both works.
    ;
    ; The typed space in cy_key_common is kept as well, and cannot double up:
    ; both paths go through cy_fire's cooldown. That matters because
    ; OSAPI_KEY_DOWN is advice rather than an oracle - a break code lost in a
    ; long interrupts-off window leaves a key reading down - and a machine
    ; where the map never worked at all would otherwise have no gun.
    mov al, KSC_SPACE
    call OSAPI_KEY_DOWN
    jnc .mouse
    mov byte [cy_firereq], 1
.mouse:
    ; AND SO IS THE MOUSE BUTTON (SPEC.md 67.11.3), for the same reason and
    ; through the same cooldown: an input that can be HELD is asked once a
    ; frame whether the player is asking, and W_ONCLICK - a press edge - could
    ; only ever say one shot. The level is armed by that edge and read here;
    ; [cy_mheld] is cy_onclick's answer to "was the press ours", without which
    ; this would fire the gun for a button held down on another window.
    ;
    ; The release needs no W_ONMOUSEUP: the state is re-read rather than
    ; remembered, so the first frame the button is up ends the hold wherever
    ; the pointer happens to be, and a lost release is not a thing that can
    ; happen. OSAPI_MOUSE is on SPEC.md 20.6's worker-legal list and this costs
    ; one far call a frame, only while a hold is live.
    ;
    ; THE AIM FOLLOWS THE POINTER while it is held, and that is the feature
    ; rather than a garnish: aiming on the press edge alone would freeze the
    ; claw on the lane the press landed on, so sweeping the mouse would do
    ; nothing and the hold would be WORSE than the repeated clicking it
    ; replaces. Held, this is the trackball of the original.
    cmp byte [cy_mheld], 0
    je .done
    call OSAPI_MOUSE                ; AL = buttons; CX/DX ignored, cy_aim_mouse
    test al, 1                      ; re-reads them
    jnz .mfire
    mov byte [cy_mheld], 0          ; up: the gesture is over, and only another
    jmp short .done                 ; W_ONCLICK starts one
.mfire:
    mov byte [cy_firereq], 1
    call cy_aim_mouse
.done:
    ret

; --- cy_kbdrain ---------------------------------------------------------------
; Drop the surplus typematic of the three keys read above AS STATE.
;
; A held key still goes into the BIOS's 16-entry buffer at ~10 a second, and
; os8088's UI task takes exactly ONE key per pass (kernel/ui.inc), dispatching
; each through gfx_lock and W_ONKEY. Two keys held is ~20 a second against a
; pass rate this game's own lock holds put near 18, so the buffer FILLS - and
; a full buffer makes the BIOS BEEP.
;
; That beep is the bug, not the noise. It is `call F000:E8C0`, two `loop $`
; delays run with INTERRUPTS ENABLED, so every IRQ1 that arrives inside it
; nests another int 09h - and another beep - on whichever task stack happens
; to be current. A worker gets 384 BYTES (SPEC.md 8; it was 256 when this was
; measured). Measured on a
; cycle-accurate 5150: the buffer went 0 -> 9 -> 15 pending inside one second
; of held arrow-plus-fire, and the machine halted in sch_stkdie with a stack
; holding SEVEN nested copies of the same 26-byte beep frame. It reads as a
; hang in the game and it is a keyboard buffer nobody emptied.
;
; THERE IS NO SAFE THRESHOLD, which is the part worth writing down. The first
; version drained only above a high-water mark, on the reasoning that the
; buffer merely had to be kept off full; measured, that lasted 1.5 seconds
; instead of 1.0. The delay is `mov ch, 0x20` + `loop $` TWICE with CL left
; over, so a beep is up to ~60ms - LONGER than the ~50ms gap between two held
; keys - and once one beep starts every following key arrives inside it. The
; nesting is not something a margin can absorb: the buffer must never fill at
; all, so every repeat of these three keys is taken every time we look.
;
; Nothing is lost by taking them:
;
;   - the arrows do nothing in cy_key_common at all (its `.noascii` handles
;     Enter and returns), because they are read as state;
;   - a space raises [cy_firereq] here, which is exactly what cy_key_common
;     would have done with it, and cy_fire's cooldown dedupes it against the
;     state read - so the typed-space fallback moves INTO the drain rather
;     than being given up;
;   - the head is examined and left alone if it is anything else, so Esc, P,
;     F, N, Z, J and Enter always reach W_ONKEY untouched. It stops there too:
;     taking a key from behind one it left would deliver them out of order.
;
; The peek and the fetch are ONE IF=0 window, or the UI task takes the key
; between them and this eats the one after it. Both callers are task context -
; the worker through cy_input, and cy_onkey, which the UI task reaches once
; per pass - so the drain rate tracks the arrival rate from both sides.
;
; Preserves everything but the flags.
; -----------------------------------------------------------------------------
cy_kbdrain:
    push ax
    push es
    mov ax, 0x0040                  ; the BIOS data area, for int 16h's own
    mov es, ax                      ; buffer - head 001A, tail 001C
.again:
    mov ax, [es:0x1A]
    cmp ax, [es:0x1C]
    je .out                         ; empty: the common case, and no int at all
    pushf
    cli
    mov ah, 0x01                    ; peek: AH = scan, and the key stays put
    int 0x16
    jz .pop                         ; emptied under us after all
    cmp ah, KSC_LEFT
    je .eat
    cmp ah, KSC_RIGHT
    je .eat
    cmp ah, KSC_SPACE
    jne .pop
    mov byte [cy_firereq], 1        ; the typed-space fallback, kept
.eat:
    xor ah, ah
    int 0x16
    popf
    jmp short .again
.pop:
    popf
.out:
    pop es
    pop ax
    ret

; --- cy_player_move -----------------------------------------------------------
; The claw slides along the rim. It accelerates while a key is held and the
; ramp RESETS on a direction change, so a correction is precise and a long
; sweep is fast - the same shape SPEC.md 9.6.3 uses for the mouseless pointer.
; -----------------------------------------------------------------------------
cy_player_move:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.

    cmp word [cy_pjump], 0          ; a jump keeps its lane
    je .ground
    dec word [cy_pjump]
.ground:
    mov ax, [cy_dir]
    or ax, ax
    jz .stop
    cmp ax, [cy_lastdir]
    je .ramp
    mov word [cy_accel], 0          ; a change of direction starts again
.ramp:
    mov [cy_lastdir], ax
    inc word [cy_accel]
    mov bx, [cy_accel]
    cmp bx, 4
    jae .move
    ; the first three frames of a press move one lane and then wait, so a tap
    ; is exactly one lane and a hold runs
    cmp bx, 1
    jne .out
.move:
    mov ax, [cy_plane]
    add ax, [cy_dir]
    call cy_wrap
    mov [cy_plane], ax
    jmp short .out
.stop:
    mov word [cy_accel], 0
    mov word [cy_lastdir], 0
.out:
    cmp byte [cy_firereq], 0
    je .nf
    mov byte [cy_firereq], 0
    call cy_fire
.nf:
    ret

; --- cy_aim_mouse -------------------------------------------------------------
; The trackball of the original, in the only form this machine has: the
; pointer's position about the tube's centre picks the lane. It compares
; against every lane's rim midpoint rather than doing any trigonometry - at
; sixteen lanes that is sixteen compares and no arctangent, and it is correct
; for the non-circular webs where an angle would not be.
;
; IT TOUCHES NO SHARED WORD, and that is load-bearing rather than tidy (SPEC.md
; 67.11.3). It used to keep the pointer in [cy_tmpx]/[cy_tmpy] - which are
; cy_setrect's - and its running best in [cy_tmpbest], which is
; cy_bottom_lane's. That survived while the UI task and the bracket were the
; only callers; cy_input calls it from the WORKER every frame the button is
; held now, so a click landing inside the worker's sweep would pick the wrong
; lane, and a mover's rect computed inside that click would be bounded by the
; pointer. All four values live in registers instead - DI the pointer x, BX its
; y, BP the running best, SI the lane. BP is used as a plain data register and
; never dereferenced, which is legal and necessary: [bp+disp] would address SS.
; cy_lanepos is NOT reentrant, and this line used to say it was - generalising
; the tail comment at cy_lanepos, which claims something narrower and true (the
; LIP TEST needs no scratch word, because DI and BX still hold the row offset
; and the lane). Eighty lines above that tail the routine writes [cy_lspx]
; and [cy_lspm] unconditionally, on every call.
;
; That matters here because THIS routine is the clobberer: cy_setrect calls
; cy_lanepos and reads [cy_lspm] eighty lines later, and cy_aim_mouse calls it
; once per lane, up to sixteen times, each one overwriting that span - and at
; CY_TOPD, the lip, where cy_setrect's call is at the mover's own depth. After
; perspective that is not a slightly wrong rect, it is a different lane's span
; at a different order of magnitude.
;
; WHAT CLOSES IT IS THE GFX LOCK, not "one worker": this routine has two
; callers and they are on different tasks - cy_input (the worker, no lock) and
; cy_onclick (the UI task). The mutex is what keeps the two sweeps apart, so
; anything that moves either caller out from under it reopens this.
; -----------------------------------------------------------------------------
cy_aim_mouse:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push bp
    cmp word [cy_nlane], 0
    je .out
    call cy_org                     ; AX/DX = the content origin NOW, and
    mov di, ax                      ; not [cy_ox]/[cy_oy]: those are the last
    mov bp, dx                      ; FRAME's, and a title-bar drag replays
                                    ; the window without one (SPEC.md
                                    ; 11.96.12.0), so a click straight after a
                                    ; drop aimed at where the window WAS
    call OSAPI_MOUSE                ; CX/DX = screen x/y
    sub cx, di
    sub dx, bp
    mov di, cx                      ; DI = the pointer, in content coordinates
    mov bx, dx
    mov bp, 0x7FFF                  ; BP = the best distance seen so far
    xor si, si
.each:
    cmp si, [cy_nlane]
    jae .out
    mov ax, si
    mov ah, CY_TOPD
    call cy_lanepos                 ; CX/DX = that lane's own spot on the lip
    sub cx, di
    jns .ax
    neg cx
.ax:
    sub dx, bx
    jns .ay
    neg dx
.ay:
    add cx, dx                      ; Manhattan distance: an ordering, not a
    cmp cx, bp                      ; measurement, and the cheapest one that
    jae .next                       ; gets the ordering right
    mov bp, cx
    mov [cy_plane], si
.next:
    inc si
    jmp short .each
.out:
    pop bp
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; --- cy_fire ------------------------------------------------------------------
cy_fire:
    cmp byte [cy_firecd], 0
    jne .nope                       ; one gun, one rate, whichever path asked
    push ax
    push bx
    push si
    mov byte [cy_firecd], CY_FIRECD
    xor si, si
.find:
    cmp si, CY_MAXSHOT
    jae .out
    cmp byte [cy_s_act + si], 0
    je .got
    inc si
    jmp short .find
.got:
    mov byte [cy_s_act + si], 1
    mov ax, [cy_plane]
    mov [cy_s_lane + si], al
    mov bx, si
    shl bx, 1
    mov word [cy_s_dp + bx], CY_TOPD * 256
    mov al, 0
    cmp word [cy_pw_laser], 0
    je .np
    mov al, 1                       ; the particle laser pierces: the shot
.np:                                ; survives its first kill
    mov [cy_s_pierce + si], al
    mov al, CYSFX_FIRE              ; a short blip - the arcade's fire sound
    call cy_sfx
.out:
    pop si
    pop bx
    pop ax
.nope:
    ret

; --- cy_superzap --------------------------------------------------------------
; Tempest's superzapper: the first use kills everything on the web, and the
; charge is spent. Powerups grant more.
; -----------------------------------------------------------------------------
cy_superzap:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).
    cmp byte [cy_state], CYS_PLAY
    jne .out
    cmp byte [cy_zap], 0
    je .out
    dec byte [cy_zap]
    xor si, si
.each:
    cmp si, CY_MAXENEM
    jae .done
    cmp byte [cy_e_kind + si], 0xFF
    je .next
    mov al, [cy_e_kind + si]
    call cy_score_kind
    mov byte [cy_e_kind + si], 0xFE ; 0FEh = dead but still on the glass. The
                                    ; update may not draw, so "dead" and
                                    ; "erased" are two states one frame apart
    dec word [cy_left]              ; the ALIVE tally, not the still-to-spawn
                                    ; one - decrementing cy_wleft here took it
                                    ; below zero, where it wrapped to 65535
                                    ; and the wave never ended
.next:
    inc si
    jmp short .each
.done:
    mov al, CYSFX_ZAP
    call cy_sfx
    mov byte [cy_huddirty], 1
    mov si, cy_s_zapfired           ; SPEC.md 67.23.3: what a zapper FIRING
                                    ; says. 'SUPERZAPPER RECHARGE' is what a
                                    ; level start says, and using one to
                                    ; announce a charge being SPENT was the
                                    ; one line the game had for both
    call cy_msg_set
.out:
    ret

; --- cy_zap_recharge ----------------------------------------------------------
; SPEC.md 67.23.3: one free charge at the top of every level, and the line that
; announces it. It is SILENT when the player is already at the cap, because a
; 'SUPERZAPPER RECHARGE' that recharged nothing is a message that lies - and
; the cap is reachable, the powerup granting charges too.
; -----------------------------------------------------------------------------
cy_zap_recharge:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).
    cmp byte [cy_zap], CY_ZAPMAX
    jae .out
    inc byte [cy_zap]
    mov byte [cy_huddirty], 1
    mov si, cy_s_superzap
    call cy_msg_set
.out:
    ret

; --- cy_do_jump ---------------------------------------------------------------
; Tempest 2000's jump: the claw hops off the rim for a few frames and nothing
; on the web can reach it.
; -----------------------------------------------------------------------------
cy_do_jump:
    cmp byte [cy_state], CYS_PLAY
    jne .out
    cmp byte [cy_pw_jump], 0
    je .out
    cmp word [cy_pjump], 0
    jne .out
    dec byte [cy_pw_jump]
    mov word [cy_pjump], 12
    mov al, CYSFX_JUMP
    call cy_sfx
    mov byte [cy_huddirty], 1
.out:
    ret

; --- cy_spawn_tick ------------------------------------------------------------
; Feed the wave in. The interval shortens with the level, which together with
; cy_wavesize's count is the whole difficulty ramp.
; -----------------------------------------------------------------------------
cy_spawn_tick:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    cmp word [cy_wleft], 0
    je .out
    inc word [cy_spawnt]
    mov ax, 30
    mov bx, [cy_level]
    cmp bx, 12
    jbe .lv
    mov bx, 12
.lv:
    sub ax, bx
    sub ax, bx                      ; 28 frames at L1 down to 6 at L12+
    cmp word [cy_spawnt], ax
    jb .out
    mov word [cy_spawnt], 0
    call cy_spawn_one
.out:
    ret

cy_spawn_one:
    push ax
    push bx
    push dx
    push si
    xor si, si
.find:
    cmp si, CY_MAXENEM
    jae .out
    cmp byte [cy_e_kind + si], 0xFF
    je .got
    inc si
    jmp short .find
.got:
    call OSAPI_RAND
    xor dx, dx
    mov bx, [cy_nlane]
    div bx
    mov [cy_e_lane + si], dl

    call OSAPI_RAND                 ; the kind, from those this level unlocks
    xor dx, dx
    mov bl, [cy_kinds]
    mov bh, 0
    div bx
    mov [cy_e_kind + si], dl

    mov bx, si
    shl bx, 1
    mov word [cy_e_dp + bx], CY_FARD * 256   ; born just inside the far ring
    mov al, [cy_e_kind + si]
    call cy_kindspd                 ; AX = this kind's own climb speed
    mov [cy_e_sp + bx], ax
    mov byte [cy_e_tim + si], 0
    dec word [cy_wleft]
    inc word [cy_left]
.out:
    pop si
    pop dx
    pop bx
    pop ax
    ret

; --- cy_enemies_update --------------------------------------------------------
cy_enemies_update:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    xor si, si
.each:
    cmp si, CY_MAXENEM
    jae .out
    mov al, [cy_e_kind + si]
    cmp al, 0xFE
    jae .next                       ; free, or dead awaiting its erase
    mov bx, si
    shl bx, 1

    ; climb
    mov ax, [cy_e_dp + bx]
    add ax, [cy_e_sp + bx]
    cmp ax, CY_TOPD * 256
    jb .store
    mov ax, CY_TOPD * 256
.store:
    mov [cy_e_dp + bx], ax

    ; kind behaviour
    mov al, [cy_e_kind + si]
    cmp al, CYE_FLIPPER
    je .flip
    cmp al, CYE_SPIKER
    je .spike
    cmp al, CYE_FUSEBALL
    je .flip                        ; a fuseball walks the web too, faster
    cmp al, CYE_PULSAR
    je .pulse
    jmp short .atrim
.flip:
    ; flippers change lane on a timer, and faster as they near the rim
    inc byte [cy_e_tim + si]
    mov al, [cy_e_tim + si]
    cmp al, 10
    jb .atrim
    mov byte [cy_e_tim + si], 0
    call OSAPI_RAND
    test al, 1                      ; a coin: one lane up or one down
    mov al, [cy_e_lane + si]        ; (`mov` leaves the flags alone)
    mov ah, 0
    jz .fl
    inc ax
    inc ax
.fl:
    dec ax
    call cy_wrap
    mov [cy_e_lane + si], al
    jmp short .atrim
.spike:
    ; a spiker builds its lane's spike up behind it as it climbs
    mov bx, si
    shl bx, 1
    mov ax, [cy_e_dp + bx]
    mov cl, 8
    shr ax, cl                      ; AX = its depth
    mov bl, [cy_e_lane + si]
    mov bh, 0
    cmp al, [cy_spk + bx]
    jbe .atrim
    cmp al, CY_DEPTH - 2            ; a spike stops short of the rim polygon
    ja .atrim
    mov [cy_spk + bx], al
    mov byte [cy_spkd + bx], 1
    jmp short .atrim
.pulse:
    ; a pulsar electrifies its lane on a cycle; the player dies on that lane
    inc byte [cy_e_tim + si]
    mov al, [cy_e_tim + si]
    cmp al, 18
    jb .atrim
    mov byte [cy_e_tim + si], 0
.atrim:
    ; reached the rim?
    mov bx, si
    shl bx, 1
    cmp word [cy_e_dp + bx], CY_TOPD * 256
    jb .next

    ; AT THE RIM IT WALKS THE RIM TOWARDS YOU (SPEC.md 67.18). It used to
    ; clamp its depth here and do nothing else ever again: a flipper wandered
    ; because .flip runs at every depth, but a tanker, a spiker or a pulsar
    ; that arrived simply PARKED, firing down its own lane now and then. They
    ; accumulate, and a cluster of parked enemies on the rim is what was
    ; reported as things sticking around forever. The arcade's rim is where an
    ; enemy becomes the threat that ends the standoff, not furniture.
    inc byte [cy_e_rtm + si]
    mov al, [cy_e_rtm + si]
    cmp al, CY_RIMSTEP
    jb .hitck
    mov byte [cy_e_rtm + si], 0
    call cy_rim_step
.hitck:
    mov al, [cy_e_lane + si]
    cmp al, [cy_plane]
    jne .fire
    cmp word [cy_pjump], 0
    jne .fire                       ; jumped clear of it
    call cy_player_hit
    jmp short .next
.fire:
    ; an enemy at the rim shoots down its own lane
    call OSAPI_RAND
    and al, 31
    jnz .next
    mov al, [cy_e_lane + si]
    call cy_eshot_fire
.next:
    inc si
    jmp .each
.out:
    ret

; --- cy_rim_step --------------------------------------------------------------
; Move enemy SI one lane along the rim towards the player, the short way round.
;
; The short way is what makes it a threat rather than a coin toss: on a closed
; web the two directions differ, and an enemy that picks at random takes twice
; as long on average and sometimes walks away. d = (player - mine) mod n, and
; the step is +1 while d is in the near half.
; -----------------------------------------------------------------------------
cy_rim_step:
    push ax
    push bx
    push cx
    push dx
    mov cx, [cy_nlane]
    or cx, cx
    jz .out
    mov al, [cy_e_lane + si]
    mov ah, 0
    mov bx, [cy_plane]
    sub bx, ax                      ; d = player - mine
    jns .pos
    add bx, cx                      ; ...mod n, and n is small so one add does
.pos:
    or bx, bx
    jz .out                         ; already on the player's lane
    cmp word [cy_closed], 0
    je .open
    mov dx, cx
    shr dx, 1
    cmp bx, dx
    ja .down                        ; the far half: go the other way round
.up:
    inc ax                          ; +1 is +2 then the -1 below
    inc ax
.down:
    dec ax
    call cy_wrap
    mov [cy_e_lane + si], al
    jmp short .out
.open:
    ; an open web has no short way: just close the gap
    cmp bx, 0
    jg .up
    jmp short .down
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; WEB REPAIR (SPEC.md 67.19)
;
; A mover is bounded to a third of its lane's span (67.5.2) and that is a
; compromise, not a guarantee: the corner of an axis-aligned rect still reaches
; the spoke now and then, and the erase takes the web's pixels with it. The web
; is drawn ONCE and nothing puts them back, so the damage accumulates - measured
; against a forced repaint after 45 seconds of play, 116 pixels in 17 small
; clusters spread over the whole tube.
;
; Same shape as the spike repair, for the same reason: mark cheaply where the
; damage can be, and spend the marks on a BUDGET so a busy frame cannot turn
; into a redraw. A lane's two bounding spokes and the rim edge between them are
; three OSAPI_GFX_LINE calls, and CY_WEBREP of them a frame is the bound.
;
; The mark is per LANE and is taken at the sites that already know one - every
; cy_spk_mark caller is a mover with its lane in AL - so nothing new has to be
; threaded anywhere. It marks whether or not it really cut anything, which is
; why the budget matters: a wrong mark costs three lines eventually, and a
; missed one costs pixels for ever.
;
; WHAT IT IS NOT IS A FIX FOR SOMETHING THAT SITS ON THE WEB (67.5.3.1). A
; sweep at one lane every fourth frame is a few hundred milliseconds behind
; the damage and costs three line walks when it fires; it is affordable
; because it is cleaning up after the occasional corner of a rect. The claw
; used to be drawn ON the rim edge for the whole of a flat, star, plus or vee
; level - damage on every lane, on every frame it moved - and no budget makes
; that look right. That is a GEOMETRY bug and cy_lip_build is where it is
; fixed; nothing here was made to work harder for it.
; =============================================================================
CY_WEBREP   equ 1                   ; lanes repaired per repair frame...
CY_WEBEVERY equ 4                   ; ...and only every 4th frame is one.
                                    ; Two spokes and a rim edge is ~90 line
                                    ; pixels plus three arrivals - about 16ms
                                    ; on the target machine, which is a third
                                    ; of a frame for a cosmetic repair. At a
                                    ; quarter of the frames it is ~4ms
                                    ; amortised and a 16-lane web still sweeps
                                    ; clean in about three seconds. Redrawing
                                    ; an undamaged lane is invisible rather
                                    ; than a flicker - same pixels, same pen -
                                    ; so an over-eager mark costs time and
                                    ; never looks wrong.

; cy_web_mark - lane AL may have lost web pixels. Preserves everything.
cy_web_mark:
    push bx
    mov bl, al
    mov bh, 0
    cmp bx, CY_MAXLANE
    jae .out
    mov byte [cy_wdmg + bx], 1
.out:
    pop bx
    ret

; cy_web_repair - spend up to CY_WEBREP marks, round robin so no lane starves.
cy_web_repair:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    test word [cy_frame], CY_WEBEVERY - 1
    jnz .out
    mov cx, [cy_nlane]
    or cx, cx
    jz .out
    mov dx, CY_WEBREP
.each:
    mov bx, [cy_wnext]
    inc word [cy_wnext]
    mov ax, [cy_wnext]
    cmp ax, cx
    jb .in
    mov word [cy_wnext], 0
.in:
    cmp bx, cx
    jae .next
    cmp byte [cy_wdmg + bx], 0
    je .next
    mov byte [cy_wdmg + bx], 0
    call cy_web_lane
    dec dx
    jz .out
.next:
    loop .each
.out:
    ret

; cy_web_lane - redraw lane BX's two spokes and the rim edge between them.
;
; IT USES THE WARP'S OWN WALKER, not OSAPI_GFX_LINE, and that is the whole
; correctness argument. The web is drawn by SPEC.md 5.6.7's resumable walk and
; gfx_line is a different rasteriser - measured, repairing with gfx_line laid
; its line a pixel off the original in places, so the screen GAINED 86 pixels
; the web does not have while still missing some it does. A repair has to be
; the same walk over the same endpoints, which is what cy_web_all already does.
;
; The warp is not running during play, so its walk blocks are free; three are
; laid here and stepped to completion in one go. [cy_wstarted] is cleared
; afterwards so a later warp re-lays from scratch rather than inheriting these.
cy_web_lane:
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    push ds
    pop es                          ; cy_walk_one builds through ES
    mov si, bx                      ; the lane
    mov al, CY_C_WEB
    call cy_setcol
    mov word [cy_wn], 0

    xor ax, ax                      ; the spoke at this lane's own vertex
    mov cx, CY_DEPTH
    mov dx, bx
    call cy_web_seg
    mov ax, si                      ; ...and the next one round
    call cy_web_next
    mov dx, ax
    mov bx, ax
    xor ax, ax
    call cy_web_seg
    mov ax, CY_DEPTH                ; the rim edge between the two (CX and DX
    mov bx, si                      ; still name its far end)
    call cy_web_seg

    mov ax, 0x7FFF                  ; ...and spend all three at once
    call cy_warp_step
    mov byte [cy_wstarted], 0
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_web_next - AX = the vertex after AX, wrapping on a closed web.
cy_web_next:
    inc ax
    cmp word [cy_closed], 0
    je .out
    cmp ax, [cy_nvert]
    jb .out
    xor ax, ax
.out:
    ret

; --- cy_shots_update ----------------------------------------------------------
cy_shots_update:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    xor si, si
.each:
    cmp si, CY_MAXSHOT
    jae .out
    cmp byte [cy_s_act + si], 1
    jne .next
    mov bx, si
    shl bx, 1
    call cy_shot_hit                ; TEST WHERE IT IS, THEN MOVE IT. The other
                                    ; order cost this game a whole class of
                                    ; kill - SPEC.md 67.8.2
    cmp byte [cy_s_act + si], 1     ; ...and it may have spent itself doing so
    jne .next
    mov ax, [cy_s_dp + bx]
    sub ax, 380                     ; shots run down the tube fast
    cmp ax, CY_FARD * 256
    jge .live
    mov byte [cy_s_act + si], 2     ; spent: erase next frame
    ; a shot that reaches the far end takes a segment off that lane's spike
    mov bl, [cy_s_lane + si]
    mov bh, 0
    cmp byte [cy_spk + bx], 0
    je .next
    dec byte [cy_spk + bx]
    mov byte [cy_spkd + bx], 1
    jmp short .next
.live:
    mov [cy_s_dp + bx], ax
.next:
    inc si
    jmp short .each
.out:
    ret

; cy_shot_hit - does shot SI overlap an enemy? Same lane, and within half a
; depth step - which is the whole collision model, and it is exact because
; both live on the same integer lane/depth grid.
cy_shot_hit:
    push ax
    push bx
    push cx
    push dx
    push di
    mov bx, si
    shl bx, 1
    mov cx, [cy_s_dp + bx]          ; the shot's depth
    mov dl, [cy_s_lane + si]
    xor di, di
.each:
    cmp di, CY_MAXENEM
    jae .out
    cmp byte [cy_e_kind + di], 0xFE
    jae .next
    cmp dl, [cy_e_lane + di]
    jne .next
    mov bx, di
    shl bx, 1
    mov ax, [cy_e_dp + bx]
    sub ax, cx
    jns .abs
    neg ax
.abs:
    cmp ax, 300
    ja .next
    ; hit
    mov al, [cy_e_kind + di]
    call cy_score_kind
    call cy_maybe_drop
    cmp byte [cy_e_kind + di], CYE_TANKER
    jne .bang
    call cy_tanker_split            ; a tanker splits into two flippers
    mov al, CYSFX_SPLIT             ; ...which is not a kill, and must not
    jmp short .say                  ; sound like one - there are still two
.bang:                              ; things coming at you
    mov al, CYSFX_KILL
.say:
    call cy_sfx
.kill:
    mov byte [cy_e_kind + di], 0xFE
    dec word [cy_left]
    mov byte [cy_huddirty], 1
    cmp byte [cy_s_pierce + si], 0
    jne .out                        ; the particle laser carries on through
    mov byte [cy_s_act + si], 2
    jmp short .out
.next:
    inc di
    jmp short .each
.out:
    pop di
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_score_kind - AL = the kind that died. The arcade's values, times the
; level multiplier capped at six.
cy_score_kind:
    push ax
    push bx
    push dx
    mov bl, al
    mov bh, 0
    shl bx, 1                       ; **cy_kindsc IS A WORD TABLE** (SPEC.md
                                    ; 67.23). Without this the kind is a BYTE
                                    ; offset into it, so three of the five
                                    ; kinds read a word straddling two entries:
                                    ; a tanker paid 25,600 where the table says
                                    ; 100 and a fuseball 12,800 where it says
                                    ; 250. cy_ekext beside it is the same shape
                                    ; and always had the shift; cy_ekcol is
                                    ; `db` and rightly has none
    mov ax, [cy_kindsc + bx]
    mov bx, [cy_level]
    inc bx
    shr bx, 1
    cmp bx, 6
    jbe .m
    mov bx, 6
.m:
    or bx, bx
    jnz .mul
    mov bx, 1
.mul:
    mul bx
    call cy_score_add
    mov byte [cy_huddirty], 1
    pop dx
    pop bx
    pop ax
    ret

cy_tanker_split:
    push ax
    push bx
    push cx
    push si
    mov cx, 2
.two:
    xor si, si
.find:
    cmp si, CY_MAXENEM
    jae .next
    cmp byte [cy_e_kind + si], 0xFF
    je .got
    inc si
    jmp short .find
.got:
    mov byte [cy_e_kind + si], CYE_FLIPPER
    mov al, [cy_e_lane + di]
    mov ah, 0
    add ax, cx
    dec ax                          ; one either side
    call cy_wrap
    mov [cy_e_lane + si], al
    mov bx, si
    shl bx, 1
    push bx
    mov bx, di
    shl bx, 1
    mov ax, [cy_e_dp + bx]
    pop bx
    mov [cy_e_dp + bx], ax
    mov al, CYE_FLIPPER
    call cy_kindspd
    mov [cy_e_sp + bx], ax
    mov byte [cy_e_tim + si], 0
    inc word [cy_left]
.next:
    loop .two
    pop si
    pop cx
    pop bx
    pop ax
    ret

; --- enemy shots --------------------------------------------------------------
cy_eshot_fire:
    push ax
    push bx
    push si
    mov ah, al                      ; the lane
    xor si, si
.find:
    cmp si, CY_MAXESHOT
    jae .out
    cmp byte [cy_x_act + si], 0
    je .got
    inc si
    jmp short .find
.got:
    mov byte [cy_x_act + si], 1
    mov [cy_x_lane + si], ah
    mov bx, si
    shl bx, 1
    mov word [cy_x_dp + bx], CY_FARD * 256   ; from the far end, climbing at us
.out:
    pop si
    pop bx
    pop ax
    ret

cy_eshots_update:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    xor si, si
.each:
    cmp si, CY_MAXESHOT
    jae .out
    cmp byte [cy_x_act + si], 1
    jne .next
    mov bx, si
    shl bx, 1
    mov ax, [cy_x_dp + bx]
    add ax, 200
    cmp ax, CY_TOPD * 256
    jb .live
    mov byte [cy_x_act + si], 2
    mov al, [cy_x_lane + si]
    cmp al, [cy_plane]
    jne .next
    cmp word [cy_pjump], 0
    jne .next
    call cy_player_hit
    jmp short .next
.live:
    mov [cy_x_dp + bx], ax
.next:
    inc si
    jmp short .each
.out:
    ret

; --- powerups (SPEC.md 67.9) --------------------------------------------------
; Tempest 2000's four, and they RAMP: the early levels drop only the two that
; keep you alive (a zapper charge, a jump), and the two that make you stronger
; - the particle laser and the AI droid - unlock at 4 and 6. That progression
; is the reward curve, and it is why a level-10 player feels different from a
; level-1 one rather than merely busier.
;
; THE DROID WAS UNREACHABLE FOR ITS WHOLE LIFE, and the cause was two adjacent
; `OSAPI_RAND` calls reading the SAME bits. `osapi_rand` is an LCG mod 2^16
; (seed = seed*25173 + 13849), so bit k of it has period 2^(k+1): the low three
; bits repeat every EIGHT calls. The old gate was `and ax, 7`, which therefore
; did not sample anything - it fired on exactly every eighth kill, for ever -
; and because it passed only when the seed was 0 mod 8, the very next word was
; pinned to 25173*0 + 13849 = 13849 (mod 4) = 1. `div bx` reads that as the
; kind, so EVERY powerup this game has ever dropped was a JUMP, except on
; levels 4 and 5 where the divisor is 3 and a power-of-two lattice cannot pin
; it. The laser and the spare zapper charge were lost the same way; only the
; droid was lost completely, because 6 is where the divisor becomes 4 again.
;
; Three things fix it, and none of them is "call RAND again":
;
;  - **The gate reads bits 8..10, not 0..2.** Same three bytes, and it is what
;    unpins the kind draw. It also makes the drop RATE a distribution rather
;    than a metronome - still one kill in eight on average, but 1 to 50 apart
;    instead of always exactly 8.
;  - **The kind reads the high byte** (`xchg al, ah`), because a 2-bit slice of
;    the low end of this generator is worth nothing whatever the gate does.
;  - **`cy_frame` is stirred in.** The two above are enough to make the kinds
;    uniform, but NOT to make them unpredictable: a fixed-phase slice of a
;    16-bit LCG still repeats every 128 drops, which is about a thousand kills
;    and inside one good session. The frame counter is free entropy that is
;    already here and is driven by WHEN THE PLAYER SHOT, so folding its low
;    byte in takes the period past 20,000 drops. It is the low byte on purpose
;    - `cy_frame` is small for the first fourteen seconds of a game, so stirring
;    the whole word would leave the high byte we actually use untouched exactly
;    when a new player is watching.
;
; Measured over 160,000 drops against four independent play-timing seeds, chi2
; against uniform and against lag-1 independence, all six inside p=0.001:
; levels 1-3 49.8/50.2, levels 4-5 33.4/33.5/33.1, levels 6+ 24.9/25.2/24.9/
; 25.0. The droid's median drought is 2 drops and its worst over 200,000 was
; 48. `div bx` cannot overflow: DX is 0 and the dividend is one word.
; -----------------------------------------------------------------------------
cy_maybe_drop:
    push ax
    push bx
    push dx
    push si
    call OSAPI_RAND
    test ax, 0x0700                 ; one kill in eight - and the SLICE matters:
    jnz .out                        ;   see the note above cy_maybe_drop
    xor si, si
.find:
    cmp si, CY_MAXPU
    jae .out
    cmp byte [cy_u_act + si], 0
    je .got
    inc si
    jmp short .find
.got:
    call OSAPI_RAND                 ; which kinds this level offers
    xchg al, ah                     ; the HIGH byte, and stir the frame counter
    xor al, [cy_frame]              ;   into it - both for the reason above
    mov bl, 2                       ; zapper charge and jump
    cmp word [cy_level], 4
    jb .k
    mov bl, 3                       ; + the particle laser
    cmp word [cy_level], 6
    jb .k
    mov bl, 5                       ; + the AI droid and the SPARE LIFE, which
                                    ; takes an equal slice like every other
                                    ; kind (SPEC.md 67.23.2)
.k:
    mov bh, 0
    xor dx, dx
    div bx
    mov bx, dx                      ; 0,1 -> ZAP,JUMP, 2 -> LASER, then DROID
    mov al, [cy_pu_draw + bx]       ; and LIFE: cy_pu_draw
    mov [cy_u_kind + si], al
    mov byte [cy_u_act + si], 1
    mov al, [cy_e_lane + di]
    mov [cy_u_lane + si], al
    mov bx, si
    shl bx, 1
    push bx
    mov bx, di
    shl bx, 1
    mov ax, [cy_e_dp + bx]
    pop bx
    mov [cy_u_dp + bx], ax
.out:
    pop si
    pop dx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; cy_pu_update - drift every pickup, and take the ones the claw reached
;
; SPEC.md 67.24.4: it brackets itself with [cy_psweep0], so the take tests
; below see the ARC the claw swept since the last time pickups were looked at
; rather than the single lane it happens to be on now. The capture is at the
; END and not the top of the frame on purpose - "since we last looked" covers
; the motion whatever caused it, and cy_aim_mouse is not the only mover.
; -----------------------------------------------------------------------------
cy_pu_update:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    call cy_pu_grace                ; SPEC.md 67.24, and BEFORE the drift loop
    xor si, si
.each:
    cmp si, CY_MAXPU
    jae .out
    cmp byte [cy_u_act + si], 1
    jne .next
    mov bx, si
    shl bx, 1
    mov ax, [cy_u_dp + bx]
    add ax, 90                      ; a pickup drifts out toward the lip
    cmp ax, CY_TOPD * 256
    jb .live
    mov byte [cy_u_act + si], 2     ; reached the rim
    mov al, [cy_u_lane + si]
    call cy_pu_near                 ; SPEC.md 67.24: the claw's lane OR either
    jc .miss                        ; neighbour, not the one exact lane
    mov al, [cy_u_kind + si]
    call cy_pu_take
    jmp short .next
.miss:
    ; ...and it is not gone yet. The claw may still sweep onto it, which is
    ; what the arcade lets you do and what one frame on one lane does not.
    mov al, [cy_u_lane + si]
    mov [cy_g_lane + si], al
    mov al, [cy_u_kind + si]
    mov [cy_g_kind + si], al
    mov byte [cy_g_t + si], CY_PUGRACE
    jmp short .next
.live:
    mov [cy_u_dp + bx], ax
    ; --- SPEC.md 67.24.2: IT IS TAKEABLE A STEP BEFORE THE LIP --------------
    ; The grace window alone makes the collect point an INSTANT with a timer
    ; after it; this makes it an AREA. One drawing position short of the lip is
    ; where a sweeping claw and a rising pickup actually meet, and taking it
    ; there is what "sweep by" means - the pickup leaves the glass when it is
    ; collected, which is the feedback, rather than at a fixed depth.
    cmp ax, (CY_TOPD - CY_PUREACH) * 256
    jb .next
    mov al, [cy_u_lane + si]
    call cy_pu_near
    jc .next
    mov byte [cy_u_act + si], 2
    mov al, [cy_u_kind + si]
    call cy_pu_take
.next:
    inc si
    jmp short .each
.out:
    mov ax, [cy_plane]              ; ...and the arc starts again HERE
    mov [cy_psweep0], ax
    ret

; -----------------------------------------------------------------------------
; cy_pu_near - is the claw close enough to take a pickup on lane AL?
; in:   AL = the pickup's lane
; out:  CF = 0 close enough, CF = 1 not. Preserves every register.
;
; THE NEIGHBOURS COME FROM cy_wrap (SPEC.md 67.16), which is the web's own
; topology and not arithmetic on the index: on a CLOSED web lane 0's left
; neighbour is the last lane, and on an OPEN one - the flat ribbon, the vee -
; it is lane 0 itself, so the ends of an open web do not wrap round the back.
; Asking cy_wrap is how that stays true when a shape is added.
; -----------------------------------------------------------------------------
cy_pu_near:
    push ax
    push bx
    push cx
    push dx
    push si
    mov bl, al
    mov bh, 0                       ; BX = the pickup's lane
    mov cx, [cy_plane]              ; CX = where the claw is NOW
    cmp bx, cx
    je .yes
%if CY_PUNEAR
    mov ax, bx
    sub ax, CY_PUNEAR
    call cy_wrap
    cmp ax, cx
    je .yes
    mov ax, bx
    add ax, CY_PUNEAR
    call cy_wrap
    cmp ax, cx
    je .yes
%endif
    ; --- SPEC.md 67.24.4: THE ARC, not the sample -------------------------
    ; cy_aim_mouse puts the claw on the lane NEAREST the pointer, so a sweep
    ; moves it several lanes in one frame and every lane in between is never
    ; [cy_plane] on any frame boundary. Testing that word alone therefore
    ; misses a pickup the claw demonstrably went over, which is why sweeping
    ; worked on some boards and not others: the more lanes a shape has, the
    ; more of them one flick of the pointer steps across.
    mov dx, [cy_psweep0]
    cmp dx, cx
    je .no                          ; it has not moved since we last looked
    cmp word [cy_closed], 0
    je .open
    ; CLOSED: it went the SHORT way round, so the arc is measured that way -
    ; 15 -> 2 on a sixteen-lane web is three lanes forward and not thirteen
    ; backward, and taking the long reading would make every pickup on the
    ; board collectable on any flick.
    mov ax, cx
    sub ax, dx
    jns .fwd
    add ax, [cy_nlane]
.fwd:                               ; AX = the forward distance
    mov si, [cy_nlane]
    shr si, 1
    cmp ax, si
    jbe .arc                        ; forward IS the short way
    xchg cx, dx                     ; ...otherwise the arc runs the other way,
    mov ax, cx                      ; so start it at where the claw ended up
    sub ax, dx
    jns .arc
    add ax, [cy_nlane]
.arc:                               ; DX = the arc's start, AX = its length
    mov si, bx
    sub si, dx
    jns .arcc
    add si, [cy_nlane]
.arcc:
    cmp si, ax
    jbe .yes
    jmp short .no
.open:
    ; OPEN: the claw cannot wrap, so the arc is simply the range between them
    cmp dx, cx
    jb .olo
    xchg dx, cx
.olo:                               ; DX <= CX now
    cmp bx, dx
    jb .no
    cmp bx, cx
    jbe .yes
.no:
    stc
    jmp short .out
.yes:
    clc
.out:
    pop si                          ; `pop` touches no flag on an 8086, so the
    pop dx                          ; answer above survives all five
    pop cx
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; cy_pu_grace - spend the windows SPEC.md 67.24 opened
;
; A pickup that reached the lip with the claw elsewhere left the glass on that
; frame - the look is unchanged - but stays TAKEABLE for CY_PUGRACE frames, so
; sweeping onto its lane just after it landed collects it. Called once a frame
; from cy_pu_update, above the drift loop, so a window filed this frame is
; first tested on the next one rather than twice on this one.
; -----------------------------------------------------------------------------
cy_pu_grace:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    xor si, si
.each:
    cmp si, CY_MAXPU
    jae .out
    cmp byte [cy_g_t + si], 0
    je .next
    mov al, [cy_g_lane + si]
    call cy_pu_near
    jc .tick
    mov byte [cy_g_t + si], 0
    mov al, [cy_g_kind + si]
    call cy_pu_take
    jmp short .next
.tick:
    dec byte [cy_g_t + si]
.next:
    inc si
    jmp short .each
.out:
    ret

cy_pu_take:
    push ax
    push bx
    push si
    mov bl, al
    mov bh, 0
    cmp al, CYP_LASER
    jne .d
    add word [cy_pw_laser], 300     ; frames of pierce
    jmp short .say
.d:
    cmp al, CYP_DROID
    jne .j
    cmp word [cy_pw_droid], 0       ; a FRESH droid is placed; a second pickup
    jne .dadd                       ; only extends the one already out there
    push ax
    mov ax, [cy_plane]
    add ax, 2
    call cy_wrap                    ; touches AX only, so BL keeps the kind
    mov [cy_dlane], ax
    mov word [cy_ddir], 1
    mov byte [cy_dstep], CY_DRSTEP
    pop ax
.dadd:
    add word [cy_pw_droid], 300
    jmp short .say
.j:
    cmp al, CYP_JUMP
    jne .z
    cmp byte [cy_pw_jump], 8
    jae .say
    inc byte [cy_pw_jump]
    jmp short .say
.z:
    cmp al, CYP_ZAP
    jne .life
    cmp byte [cy_zap], CY_ZAPMAX
    jae .say
    inc byte [cy_zap]
    jmp short .say
.life:
    ; SPEC.md 67.23.2: the SPARE LIFE. It is the only deliberate source of one
    ; now - 67.23.1 took the accidental source away - and it caps where the HUD
    ; does, the counter being a single digit.
    cmp byte [cy_lives], CY_LIVEMAX
    jae .say
    inc byte [cy_lives]
.say:
    shl bx, 1
    mov si, [cy_pu_names + bx]
    call cy_msg_set
    mov ax, 500
    call cy_score_add
    mov byte [cy_huddirty], 1
    mov al, CYSFX_PU
    call cy_sfx
    pop si
    pop bx
    pop ax
    ret

; --- WHERE THE DROID IS (SPEC.md 67.9.4) --------------------------------------
; It HUNTS. Every CY_DRSTEP frames it looks for the nearest lane with something
; alive in it and takes ONE step that way - never a jump, so it is always a
; single-lane move and costs what any other single-lane move costs.
;
; It was an A/B for a cycle: FIXED two lanes off the claw against a droid that
; drifted the web on its own clock. Drift won on the glass and the fixed arm is
; gone rather than kept as a knob, so this is the only behaviour there is
; (PERFORMANCE.md Set 111 priced them the same: 4.95 fills a play frame against
; 5.41, both inside the scene noise, so nothing was riding on frames).
;
; Costs nothing new. Lanes are DISCRETE, so it redraws only on the frames it
; actually steps, never on the ones between; an adjacent-lane rect does not
; touch this one (cy_lanecap bounds every mover to a third of its lane), so
; cy_rsub takes its `.whole` path and a step is TWO fills. Hunting is the same
; step drifting was - only the direction is chosen differently - so Set 111's
; measurement carries over unchanged.
;
; TWO REASONS IT HOLDS STILL, and holding is free (the rect does not change, so
; cy_obj_show takes the did-not-move exit):
;
;  - nothing is alive to shoot at, between waves;
;  - the nearest thing is in the lane we are already on, which is the whole
;    point of having gone there.
;
; THE ONE OVERLAP cy_lanecap DOES NOT PREVENT is two claws in the SAME lane,
; whose rects genuinely coincide and merge into one unreadable blob on a 1bpp
; adapter. It is handled twice, because the two ways into it are different:
; the hunt REFUSES to step onto the player (it holds beside him instead of
; stepping on and being shoved off again next frame, which would be a redraw
; every step), and the guard below runs EVERY frame because the player can
; walk onto the droid and no step-time check would ever see that.
; -----------------------------------------------------------------------------
cy_droid_lane:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    cmp word [cy_pw_droid], 0
    je .out                         ; no droid, no lane to keep
    cmp word [cy_ddir], 0           ; ddir out of a zeroed bss is a droid that
    jne .dir                        ; never moves and then parks on top of us,
    mov word [cy_ddir], 1           ; so it is healed HERE rather than trusted
.dir:                               ; to whichever path armed the droid
    cmp byte [cy_dstep], 0
    je .step
    dec byte [cy_dstep]
    jmp short .guard
.step:
    mov byte [cy_dstep], CY_DRSTEP
    call cy_droid_seek              ; CF=1: nothing alive, so hold
    jc .guard
    or ax, ax                       ; 0: already on the nearest one's lane
    jz .guard
    mov [cy_ddir], ax
    mov ax, [cy_dlane]
    add ax, [cy_ddir]
    call cy_wrap                    ; cy_wrap, not cy_wrapd: the hunt cannot
                                    ; ask to leave an open web - every target
                                    ; lane is on it - so there is nothing to
                                    ; bounce off, and cy_wrapd has a SIDE
                                    ; EFFECT (it flips cy_ddir) that must not
                                    ; fire on a step that may not be taken
    cmp ax, [cy_plane]
    je .guard                       ; never step ONTO the player
    mov [cy_dlane], ax
.guard:
    mov ax, [cy_dlane]              ; ...and if HE walked onto US, get off
    cmp ax, [cy_plane]
    jne .done
    call cy_droid_step
.done:
.out:
    ret

; cy_droid_seek - which way is the nearest thing worth shooting?
; out: CF=1 nothing alive anywhere. CF=0 and AX = -1, 0 or +1 - the single step
;      that closes on the nearest live enemy, 0 when we are on its lane already.
; Preserves BX, CX, DX and SI.
cy_droid_seek:
    push bx
    push cx
    push dx
    push si
    mov cx, 0x7FFF                  ; the nearest distance found so far
    xor dx, dx                      ; ...and the way to it
    xor si, si
.each:
    cmp si, CY_MAXENEM
    jae .done
    cmp byte [cy_e_kind + si], 0xFE ; 0FFh free, 0FEh dead-but-still-drawn:
    jae .next                       ; neither is worth a shot
    mov al, [cy_e_lane + si]
    mov ah, 0
    sub ax, [cy_dlane]
    call cy_shortway                ; the delta, by the shorter way round
    mov bx, ax
    or bx, bx
    jns .abs
    neg bx
.abs:
    cmp bx, cx
    jae .next                       ; no nearer than what we have
    mov cx, bx
    xor dx, dx                      ; a new nearest, and the way to it - `mov`
    or ax, ax                       ; leaves the flags of this `or` alone, so
    jz .next                        ; the two below still read it
    mov dx, 1
    jns .next
    mov dx, -1
.next:
    inc si
    jmp short .each
.done:
    cmp cx, 0x7FFF
    je .none
    mov ax, dx
    clc
    jmp short .out
.none:
    stc
.out:
    pop si
    pop dx
    pop cx
    pop bx
    ret

; cy_shortway - AX is a lane delta; fold it to the SHORTER way round a CLOSED
; web, so a droid at lane 0 with a target at lane 15 of 16 goes DOWN one rather
; than up fifteen. An open web has no way round, so it is left alone.
cy_shortway:
    cmp word [cy_closed], 0
    je .out
    push bx
    push cx
    mov bx, [cy_nlane]
    mov cx, bx
    shr cx, 1
    cmp ax, cx
    jle .lo
    sub ax, bx
    jmp short .fin
.lo:
    neg cx
    cmp ax, cx
    jge .fin
    add ax, bx
.fin:
    pop cx
    pop bx
.out:
    ret

; cy_droid_step - one lane along cy_ddir, wrapping or bouncing. Preserves all.
; Only the same-lane guard uses this now: the hunt does its own step, because
; it must be able to decline one.
cy_droid_step:
    push ax
    mov ax, [cy_dlane]
    add ax, [cy_ddir]
    call cy_wrapd
    mov [cy_dlane], ax
    pop ax
    ret

; cy_wrapd - cy_wrap for the guard's step: on an OPEN web it BOUNCES rather
; than clamping, because a clamp leaves the droid on the player's lane - which
; is the one thing the guard exists to prevent - instead of moving it off.
; in: AX = the lane wanted. out: AX = the lane it may have.
cy_wrapd:
    cmp word [cy_closed], 0
    je .ends
    jmp cy_wrap                     ; near, and cy_wrap is thousands of bytes
.ends:                              ; away: a short jcc cannot reach it
    or ax, ax
    js .rev
    cmp ax, [cy_nlane]
    jb .ok
.rev:
    neg word [cy_ddir]              ; turn round, and step the other way from
    mov ax, [cy_dlane]              ; where we ACTUALLY are rather than from
    add ax, [cy_ddir]               ; the lane that fell off the end
    jmp cy_wrap
.ok:
    ret

; the AI droid: an autonomous second gun on cy_dlane, firing on its own
cy_droid_tick:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    cmp word [cy_pw_droid], 0
    je .out
    dec word [cy_pw_droid]
    jnz .live
    mov byte [cy_huddirty], 1
.live:
    test word [cy_frame], 7
    jnz .out
    mov ax, [cy_dlane]              ; wherever cy_droid_lane put it
    push ax
    xor si, si
.find:
    cmp si, CY_MAXSHOT
    jae .none
    cmp byte [cy_s_act + si], 0
    je .got
    inc si
    jmp short .find
.got:
    pop ax
    mov byte [cy_s_act + si], 1
    mov [cy_s_lane + si], al
    mov bx, si
    shl bx, 1
    mov word [cy_s_dp + bx], CY_TOPD * 256
    mov byte [cy_s_pierce + si], 0
    jmp short .out
.none:
    pop ax
.out:
    ret

; the particle laser's life
cy_laser_tick:
    cmp word [cy_pw_laser], 0
    je .out
    dec word [cy_pw_laser]
    jnz .out
    mov byte [cy_huddirty], 1
.out:
    ret

; --- cy_wave_ck ---------------------------------------------------------------
cy_wave_ck:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    cmp word [cy_wleft], 0
    jne .out
    cmp word [cy_left], 0
    jne .out
    ; the level is clear: fly down the tube
    mov ax, [cy_level]
    mov bx, 100
    mul bx
    call cy_score_add
    mov byte [cy_state], CYS_WARPOUT
    mov byte [cy_wpha], CY_WARP_RIM
    mov byte [cy_wstarted], 0
    mov si, cy_s_bonus
    call cy_msg_set
.out:
    ret

; --- cy_player_hit ------------------------------------------------------------
cy_player_hit:
    cmp byte [cy_state], CYS_PLAY
    jne .out
    mov byte [cy_state], CYS_DIE
    mov word [cy_dietim], 24
    call cy_debris_burst
    mov byte [cy_dieph], 0          ; the sweep is stepped by cy_die_update:
    call cy_die_sfx                 ; a single blip is what a burst of fire
                                    ; walked straight over
.out:
    ret

cy_die_update:
    call cy_debris_update
    call cy_die_sweep
    dec word [cy_dietim]
    jnz .out
    cmp byte [cy_lives], 0
    je .over
    dec byte [cy_lives]
    mov byte [cy_huddirty], 1
    call cy_clearboard              ; ...which zeroes cy_left: the scene goes
    ; --- SPEC.md 67.25: AND cy_wavesize IS NOT CALLED HERE -------------------
    ; It was, and it sets [cy_wleft] to the FULL wave for the level - so every
    ; death put the still-to-spawn count back to 40 from level 13 on, and a
    ; player who died twice could play for a long time and never reach the end
    ; of the level. The only other things it sets are [cy_kinds] and [cy_espd],
    ; which are LEVEL constants written nowhere else, so they are already right
    ; and re-deriving them was the whole of what the call legitimately did.
    ;
    ; What cy_clearboard took off the web is FORGIVEN rather than put back on
    ; the to-spawn pile: the scene clears as it always did, and the enemies
    ; that killed the player do not have to be killed again.
    mov byte [cy_state], CYS_WARPIN
    mov byte [cy_wpha], CY_WARP_SPOKE
    mov byte [cy_wstarted], 0
    mov byte [cy_full], 1
    jmp short .out
.over:
    call cy_hs_submit
    jc .noinit                      ; did not make the table: nothing to name
    call cy_init_begin
.noinit:
    mov byte [cy_state], CYS_OVER
    mov word [cy_overt], 90
    mov si, cy_s_over
    call cy_msg_set
    call cy_debris_burst
.out:
    ret

; cy_die_sweep - the next step of the falling death tone, if it is due.
;
; [cy_dietim] runs 24 down to 0 at a frame each, so the thirds of it are the
; three steps. It is stepped from the UPDATE and not queued at the moment of
; death because OSAPI_SND_TONE plays ONE tone: a sweep is three requests
; spread over the animation, and the priority in the table is what stops a
; fire blip landing between them.
cy_die_sweep:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    mov al, 0
    cmp word [cy_dietim], 16
    ja .have
    inc al
    cmp word [cy_dietim], 8
    ja .have
    inc al
.have:
    cmp al, [cy_dieph]
    jbe .out                        ; this step has already played
    mov [cy_dieph], al
    call cy_die_sfx
.out:
    ret

; cy_die_sfx - play death step [cy_dieph].
cy_die_sfx:
    push ax
    mov al, [cy_dieph]
    add al, CYSFX_DIE1
    call cy_sfx
    pop ax
    ret

; =============================================================================
; THE PLAY RENDER
;
; One pass over every mover. Each one computes its rect, hands it to
; cy_obj_show and is done: the "did it move" test and the erase-only-the-
; difference subtraction both live in there, so no caller can get either
; wrong and no caller repeats them.
; =============================================================================
cy_play_render:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    cmp byte [cy_huddirty], 0
    je .en
    call cy_hud_draw
.en:
    ; --- enemies ---------------------------------------------------------
    ; DI walks the state blocks beside SI: every routine in these loops
    ; preserves it, so it is stepped rather than re-derived by a multiply
    xor si, si
    mov di, cy_ost + CY_OB_E * CY_OBSZ
.eloop:
    cmp si, CY_MAXENEM
    jae .sh
    mov al, [cy_e_kind + si]
    cmp al, 0xFF
    je .enext
    cmp al, 0xFE
    jne .elive
    ; dead: erase it, mark the lane's spike, and free the slot
    mov al, [cy_e_lane + si]
    mov bx, si
    shl bx, 1
    mov ah, [cy_e_dp + bx + 1]      ; the high byte IS the depth
    call cy_spk_mark
    call cy_obj_hide
    mov byte [cy_e_kind + si], 0xFF
    jmp short .enext
.elive:
    mov bx, si
    shl bx, 1
    mov ah, [cy_e_dp + bx + 1]
    mov bl, al                      ; AL is still the kind
    mov bh, 0
    shl bx, 1
    mov bx, [cy_ekext + bx]         ; the kind's half-extents
    mov al, [cy_e_lane + si]
    call cy_dmap                    ; the drawing wants the MAPPED depth
    call cy_setrect
    mov bl, [cy_e_kind + si]
    mov bh, 0
    mov al, [cy_ekcol + bx]
    call cy_obj_show
    ; --- SPEC.md 67.23.4: THE MARK IS OWED BY AN ERASE, NOT BY EXISTING -----
    ; This stood ABOVE the draw and fired for every live enemy every frame,
    ; which is exactly the enemies that did not move - the header's own "most
    ; enemies most frames" and the single biggest saving in the game loop. A
    ; mover that did not move erased nothing, so the spike under it and the web
    ; around it are still whole and marking them dirty spends cy_spk_draw's
    ; whole chain - one gfx_fill a depth step, up to sixteen - on a repair of
    ; undamaged pixels. The dead branch above keeps its mark: cy_obj_hide
    ; really does erase.
    jc .enext
    mov al, [cy_e_lane + si]        ; ...and the spike wants the REAL depth,
    mov bx, si                      ; which is why it is re-read here rather
    shl bx, 1                       ; than banked across the draw
    mov ah, [cy_e_dp + bx + 1]
    call cy_spk_mark
.enext:
    add di, CY_OBSZ
    inc si
    jmp short .eloop

    ; --- player shots -----------------------------------------------------
.sh:
    xor si, si                      ; (DI ran on to CY_OB_S's block)
.sloop:
    cmp si, CY_MAXSHOT
    jae .xs
    mov al, [cy_s_act + si]
    or al, al
    jz .snext
    cmp al, 2
    jne .slive
    mov al, [cy_s_lane + si]
    mov bx, si
    shl bx, 1
    mov ah, [cy_s_dp + bx + 1]
    call cy_spk_mark
    call cy_obj_hide
    mov byte [cy_s_act + si], 0
    jmp short .snext
.slive:
    mov bx, si
    shl bx, 1
    mov al, [cy_s_lane + si]
    mov ah, [cy_s_dp + bx + 1]
    push ax
    call cy_spk_mark
    pop ax
    call cy_dmap
    mov bx, 0x0202                  ; a 2x2 blip
    call cy_setrect
    mov al, CY_C_SHOT
    call cy_obj_show
.snext:
    add di, CY_OBSZ
    inc si
    jmp short .sloop

    ; --- enemy shots ------------------------------------------------------
.xs:
    xor si, si
.xloop:
    cmp si, CY_MAXESHOT
    jae .pu
    mov al, [cy_x_act + si]
    or al, al
    jz .xnext
    cmp al, 2
    jne .xlive
    mov al, [cy_x_lane + si]
    mov bx, si
    shl bx, 1
    mov ah, [cy_x_dp + bx + 1]
    call cy_spk_mark
    call cy_obj_hide
    mov byte [cy_x_act + si], 0
    jmp short .xnext
.xlive:
    mov bx, si
    shl bx, 1
    mov al, [cy_x_lane + si]
    mov ah, [cy_x_dp + bx + 1]
    push ax
    call cy_spk_mark
    pop ax
    call cy_dmap
    mov bx, 0x0302
    call cy_setrect
    mov al, [cy_c_es]
    call cy_obj_show
.xnext:
    add di, CY_OBSZ
    inc si
    jmp short .xloop

    ; --- powerups ---------------------------------------------------------
.pu:
    xor si, si
.uloop:
    cmp si, CY_MAXPU
    jae .pl
    mov al, [cy_u_act + si]
    or al, al
    jz .unext
    cmp al, 2
    jne .ulive
    mov al, [cy_u_lane + si]
    mov bx, si
    shl bx, 1
    mov ah, [cy_u_dp + bx + 1]
    call cy_spk_mark
    call cy_obj_hide
    mov byte [cy_u_act + si], 0
    jmp .unext
.ulive:
    mov bx, si
    shl bx, 1
    mov al, [cy_u_lane + si]
    mov ah, [cy_u_dp + bx + 1]
    push ax
    call cy_spk_mark
    pop ax
    call cy_dmap
    mov bx, 0x0304
    test word [cy_frame], 4         ; it pulses, so the eye finds it - and a
    jz .usz                         ; pulse is free: the rect changed, so the
    mov bx, 0x0405                  ; frame was going to redraw it anyway
.usz:
    call cy_setrect
    mov al, CY_C_PU
    call cy_obj_show
    jc .unext                       ; it did not move: the hole is still there

    ; THE HOLE (SPEC.md 67.9.1). A powerup was a solid white square pulsing
    ; between 0303h and 0404h - which are the FUSEBALL's and the TANKER's own
    ; footprints - and CY_C_PU and the fuseball's pen are both 39.4's white
    ; class, so on Hercules and CGA a powerup and a fuseball were the same
    ; pixels. Colour cannot separate them on a 1bpp adapter and the aspect
    ; ratios were already taken, so what is left is SOLID against HOLLOW:
    ; nothing else on the web is hollow, and that is a property no enemy can
    ; collide with however many kinds arrive later.
    ;
    ; The claw's notch is the shape and the reason (cy_player_draw): the whole
    ; rect goes down first, so every pixel inside it is written on every draw
    ; and cy_rsub stays exact; the hole is an ordinary background erase and is
    ; reported as one; and DI is still this powerup's own block, so cy_obj_dmg
    ; skips it and cannot recurse. Gated on cy_obj_show having drawn, or a
    ; parked powerup would cost a fill a frame for a hole already on the glass.
    ;
    ; THE WALLS ARE 2px WIDE AND 1px TALL, which are the claw's own numbers and
    ; are not a compromise: a CGA pixel is 2.4:1 TALL and a Hercules one 1.55:1
    ; (SPEC.md 39), so one row is thicker on the glass than one column is wide -
    ; and 1px on the sides is what the file already calls spindly. The 1 is also
    ; what opens the hole EARLY: an inset of 2 on both axes needs half-extents
    ; of 3, which the depth ramp only reaches at the rim, so the box would have
    ; been solid for the whole climb and hollow only where you grab it.
    call cy_setbg
    mov ax, [cy_snl]
    add ax, 2
    mov cx, [cy_snr]
    sub cx, 2
    cmp ax, cx                      ; A DISTANT ONE STAYS SOLID, and that is
    jg .unext                       ; the right answer rather than a fallback:
    mov bx, [cy_snt]                ; cy_setrect scales the extents by depth,
    add bx, 1                       ; so far out this is a 1px dot - and so is
    mov dx, [cy_snb]                ; every enemy. The confusion is at grab
    sub dx, 1                       ; range and that is where the hole opens
    cmp bx, dx
    jg .unext
    call cy_fillc
    mov ax, [cy_snl]                ; the hole is an erase like any other
    add ax, 2
    mov [cy_sol], ax
    mov ax, [cy_snt]
    inc ax
    mov [cy_sot], ax
    mov ax, [cy_snr]
    sub ax, 2
    mov [cy_sor], ax
    mov ax, [cy_snb]
    dec ax
    mov [cy_sob], ax
    call cy_obj_dmg
.unext:
    add di, CY_OBSZ
    inc si
    jmp .uloop                      ; NOT `jmp short`: the hole above put the
                                    ; loop body past 127 bytes

    ; --- the claws, the droid's first so ours is the one drawn over ---------
.pl:
    call cy_droid_draw
    call cy_player_draw
    call cy_debris_render
    call cy_spk_repair
    call cy_web_repair
    jmp cy_msg_render               ; ...last, and in its own ret

; --- cy_player_draw -----------------------------------------------------------
; The claw is drawn as its whole bounding rect in the player pen and THEN a
; notch in the background - so every pixel of the rect is written on every
; draw, which is what keeps cy_rsub exact. A shape that left holes inside its
; own bounding rect would leave stale pixels in the overlap when it moved, and
; that is the one way this scheme can go wrong.
; -----------------------------------------------------------------------------
cy_player_draw:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    cmp byte [cy_state], CYS_OVER
    je .hide
    cmp byte [cy_state], CYS_DIE
    je .hide

    mov al, [cy_plane]
    mov ah, CY_TOPD
    mov bx, 0x0305                  ; wide and shallow: it straddles the lane
    call cy_setrect

    cmp word [cy_pjump], 0          ; a jump lifts it clear of the rim, out
    je .noj                         ; along the ray from the vanishing point
    mov ax, [cy_snl]
    add ax, [cy_snr]
    sar ax, 1
    sub ax, [cy_cx]
    call cy_sgn3
    add [cy_snl], ax
    add [cy_snr], ax
    mov ax, [cy_snt]
    add ax, [cy_snb]
    sar ax, 1
    sub ax, [cy_cy]
    call cy_sgn3
    add [cy_snt], ax
    add [cy_snb], ax
.noj:
    mov di, cy_ost + CY_OB_PL * CY_OBSZ
    mov al, CY_C_PLAYER
    call cy_obj_show
    jc .out                         ; it did not move: the notch is still there

    call cy_claw_notch              ; ...and the notch, DI still being ours
.out:
    ret
.hide:
    mov di, cy_ost + CY_OB_PL * CY_OBSZ
    jmp cy_obj_hide

; --- cy_droid_draw ------------------------------------------------------------
; A SMALLER US (SPEC.md 67.9.3). The same bounding-rect-then-notch construction
; as the claw, for the same reason - every pixel of the rect written on every
; draw is what keeps cy_rsub exact - and in the same pen, because the point of
; the shape is that it reads as one of ours rather than as a sixth enemy. On a
; 1bpp adapter the pen is gone anyway and the SCALE is the whole signal, which
; is legible here only because both claws sit on the rim ring together.
;
; Drawn BEFORE the player, so on the one frame a guard has not yet separated
; them the claw is the one left whole.
; -----------------------------------------------------------------------------
cy_droid_draw:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    cmp word [cy_pw_droid], 0
    je .hide                        ; the powerup ran out
    cmp byte [cy_state], CYS_OVER
    je .hide
    cmp byte [cy_state], CYS_DIE
    je .hide

    mov ax, [cy_dlane]
    mov ah, CY_TOPD
    mov bx, CY_DROIDEXT
    call cy_setrect

    mov di, cy_ost + CY_OB_DR * CY_OBSZ
    mov al, CY_C_PLAYER
    call cy_obj_show
    jc .out                         ; it did not move: the notch is still there
    call cy_claw_notch
.out:
    ret
.hide:
    mov di, cy_ost + CY_OB_DR * CY_OBSZ
    jmp cy_obj_hide

; cy_claw_notch - cut the notch inside the rect still in cy_snl..cy_snb and
; report the erase. BOTH claws are this shape (67.9.3), and the insets are
; absolute rather than proportional, so the smaller one simply has a smaller
; hole and the walls stay 2px on each.
;
; DI MUST STILL BE THE DRAWING CLAW'S OWN BLOCK: the notch is an erase like any
; other and goes through cy_obj_dmg, which skips DI - that is what stops it
; recursing into the object that just cut it. cy_obj_show preserves DI, so the
; caller has it still. Preserves nothing: it is on the drawing spine (67.5.5).
cy_claw_notch:
    call cy_setbg
    mov ax, [cy_snl]
    add ax, 2
    mov cx, [cy_snr]
    sub cx, 2
    cmp ax, cx
    jg .out
    mov bx, [cy_snt]
    mov dx, [cy_snb]
    sub dx, 1
    cmp bx, dx
    jg .out
    call cy_fillc
    mov ax, [cy_snl]
    add ax, 2
    mov [cy_sol], ax
    mov ax, [cy_snt]
    mov [cy_sot], ax
    mov ax, [cy_snr]
    sub ax, 2
    mov [cy_sor], ax
    mov ax, [cy_snb]
    dec ax
    mov [cy_sob], ax
    call cy_obj_dmg
.out:
    ret

; cy_sgn3 - AX = 3 with the sign of AX (0 stays 0). The jump's offset.
cy_sgn3:
    or ax, ax
    jz .z
    jns .p
    mov ax, -3
    ret
.p:
    mov ax, 3
.z:
    ret

; =============================================================================
; THE WARP RENDERS
; =============================================================================

; cy_warpin_render - the tube extruding into view. One LSTEPV a frame.
cy_warpin_render:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    cmp byte [cy_wstarted], 0
    jne .step
    mov byte [cy_wstarted], 1
    cmp byte [cy_wpha], CY_WARP_SPOKE
    jne .lay
    mov al, CY_C_WEBFAR             ; the far ring first, whole: it is a tenth
    call cy_web_far                 ; of the rim's perimeter and it gives the
                                    ; extrusion something to grow out of
.lay:
    mov al, [cy_wpha]
    call cy_warp_lay
.step:
    mov al, CY_C_WEB
    call cy_setcol
    mov ax, CY_WARPK
    call cy_warp_step
    jnc .out                        ; still laying pixels
    cmp byte [cy_wpha], CY_WARP_RIM
    je .done
    mov byte [cy_wpha], CY_WARP_RIM ; spokes finished: light the rim round
    mov byte [cy_wstarted], 0
    jmp short .out
.done:
    mov byte [cy_state], CYS_PLAY   ; ...and the static playfield is already
    mov byte [cy_huddirty], 1       ; on the glass, because drawing it WAS
    call cy_spk_all                 ; the animation
.out:
    ret

; cy_warpout_render - flying down the tube. The identical walks, replayed in
; the background colour, so the erase visits exactly the pixels the draw
; visited and no remnant is possible (SPEC.md 5.6.7).
cy_warpout_render:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).

    cmp byte [cy_wstarted], 0
    jne .step
    mov byte [cy_wstarted], 1
    call cy_hideall                 ; the movers come off first, or their
                                    ; rects outlive the web they sat on
    mov al, [cy_wpha]
    call cy_warp_lay
.step:
    call cy_setbg
    mov ax, CY_WARPK
    call cy_warp_step
    jnc .out
    cmp byte [cy_wpha], CY_WARP_SPOKE
    je .done
    mov byte [cy_wpha], CY_WARP_SPOKE
    mov byte [cy_wstarted], 0
    jmp short .out
.done:
    mov al, CY_C_BG                 ; the far ring last of all
    call cy_web_far
    inc word [cy_level]
    call cy_startlevel
.out:
    ret

cy_hideall:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    mov di, cy_ost
    mov cx, CY_NOBJ
.each:
    call cy_obj_hide                ; (which preserves everything)
    add di, CY_OBSZ
    loop .each
    ret

; =============================================================================
; MESSAGES - the one-line banner across the foot of the playfield
;
; [cy_msgp] is the banner ACTUALLY on screen, so an unchanged one costs a
; compare and nothing else, which is most frames. When it does change it is
; ONE opaque centred run inside a fixed span of spaces, so the padding erases
; whatever was there and no cell is ever momentarily blank - Missile Command's
; SPEC.md 48.9.3, where the same strip re-lettered every frame and strobed at
; 18Hz for the whole time a banner was up.
; =============================================================================
cy_msg_set:
    mov [cy_msgs], si
    mov word [cy_msgt], 40
    mov byte [cy_msgdirty], 1
    ret

cy_msg_render:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).

    cmp word [cy_msgt], 0
    je .none
    dec word [cy_msgt]
    mov si, [cy_msgs]
    jmp short .have
.none:
    mov si, 0
.have:
    cmp byte [cy_state], CYS_PAUSE
    jne .p2
    mov si, cy_s_paused
.p2:
    cmp si, [cy_msgp]
    je .out                         ; already on the glass
    mov [cy_msgp], si

    mov di, cy_msgbuf               ; a fixed span of spaces, centred
    mov cx, CY_MSGW
    mov al, ' '
    push es
    push ds
    pop es
    rep stosb
    mov byte [cy_msgbuf + CY_MSGW], 0
    pop es
    or si, si
    jz .draw
    call cy_strlen                  ; CX = length
    cmp cx, CY_MSGW
    jbe .fit
    mov cx, CY_MSGW
.fit:
    mov ax, CY_MSGW
    sub ax, cx
    shr ax, 1
    mov di, cy_msgbuf
    add di, ax
    push es
    push ds
    pop es
    rep movsb
    pop es
.draw:
    mov si, cy_msgbuf
    mov bx, CY_MSGW
    mov dx, 9                       ; the foot of the content
    call cy_band_txt
.out:
    ret

; CX = the length of the NUL string at SI. Preserves SI.
cy_strlen:
    push ax
    push si
    xor cx, cx
.each:
    mov al, [si]
    or al, al
    jz .out
    inc cx
    inc si
    jmp short .each
.out:
    pop si
    pop ax
    ret

; =============================================================================
; DEBRIS - the death and game-over burst
; =============================================================================
cy_debris_burst:
    push ax
    push bx
    push cx
    push dx
    push si
    mov al, [cy_plane]
    mov ah, CY_TOPD
    call cy_lanepos                 ; CX/DX = where the claw was
    xor si, si
.each:
    cmp si, CY_MAXDBR
    jae .out
    mov byte [cy_d_act + si], 1
    mov bx, si
    shl bx, 1
    mov ax, cx
    mov [cy_d_x + bx], ax
    mov ax, dx
    mov [cy_d_y + bx], ax
    push cx
    push dx
    call OSAPI_RAND
    and ax, 7
    sub ax, 3
    mov [cy_d_vx + bx], ax
    call OSAPI_RAND
    and ax, 7
    sub ax, 3
    mov [cy_d_vy + bx], ax
    pop dx
    pop cx
    inc si
    jmp short .each
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

cy_debris_update:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    xor si, si
.each:
    cmp si, CY_MAXDBR
    jae .out
    cmp byte [cy_d_act + si], 1
    jne .next
    mov bx, si
    shl bx, 1
    mov ax, [cy_d_vx + bx]
    add [cy_d_x + bx], ax
    mov ax, [cy_d_vy + bx]
    add [cy_d_y + bx], ax
    mov ax, [cy_d_x + bx]
    cmp ax, 0
    jl .kill
    cmp ax, [cy_cwid]
    jge .kill
    mov ax, [cy_d_y + bx]
    cmp ax, 0
    jl .kill
    cmp ax, [cy_chgt]
    jl .next
.kill:
    mov byte [cy_d_act + si], 2
.next:
    inc si
    jmp short .each
.out:
    ret

cy_debris_render:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    xor si, si
    mov di, cy_ost + CY_OB_D * CY_OBSZ  ; stepped beside SI, as the play pass
.each:
    cmp si, CY_MAXDBR
    jae .out
    mov al, [cy_d_act + si]
    or al, al
    jz .next
    cmp al, 2
    jne .live
    call cy_obj_hide
    mov byte [cy_d_act + si], 0
    jmp short .next
.live:
    mov bx, si
    shl bx, 1
    mov ax, [cy_d_x + bx]
    mov [cy_snl], ax
    add ax, 2
    mov [cy_snr], ax
    mov ax, [cy_d_y + bx]
    mov [cy_snt], ax
    add ax, 2
    mov [cy_snb], ax
    mov al, CY_C_PLAYER
    call cy_obj_show
.next:
    add di, CY_OBSZ
    inc si
    jmp short .each
.out:
    ret

; =============================================================================
; GAME OVER
; =============================================================================
cy_over_update:
    call cy_debris_update
    cmp byte [cy_ient], 0
    jne .out                        ; the clock does not run while the player
                                    ; is typing: the attract screen taking the
                                    ; entry away mid-word is the one way this
    dec word [cy_overt]             ; feature can be worse than not having it
    jnz .out
    mov byte [cy_state], CYS_TITLE
    mov word [cy_needlay], CY_LAYFULL ; the title screen's playfield stops above
    mov byte [cy_tphase], 0         ; the scroll band, so the geometry differs
    mov byte [cy_wstarted], 0
.out:
    ret

cy_over_render:
    call cy_debris_render
    call cy_init_render
    jmp cy_msg_render

; --- cy_init_render -----------------------------------------------------------
; The initials prompt, one opaque run under the banner (SPEC.md 6.1), redrawn
; only when a key changed it. A caret is a '_' in the next slot rather than a
; blinking cell: there is no timer here worth spending on it, and a static one
; is unambiguous about where the next letter goes.
; -----------------------------------------------------------------------------
cy_init_render:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).
    cmp byte [cy_ient], 0
    je .out
    cmp byte [cy_msgdirty], 0
    je .out
    mov di, cy_ibuf2                ; 'NAME: A B C' padded to a fixed span, so
    mov si, cy_s_initp              ; the run erases its own previous width
    call cy_scopy
    mov bx, 0
.ch:
    cmp bx, 3
    jae .pad
    mov al, [cy_ibuf + bx]
    cmp bl, [cy_ipos]
    jne .put
    mov al, '_'                     ; the caret sits ON the next empty slot
.put:
    mov [di], al
    inc di
    mov byte [di], ' '
    inc di
    inc bx
    jmp short .ch
.pad:
    mov byte [di], 0
    mov si, cy_ibuf2
    mov bx, CY_INITW
    mov dx, 19                      ; a line above the banner
    call cy_band_txt
.out:
    ret

; cy_band_txt - letter SI, a fixed span of BX cells, as ONE opaque run
; centred on a multiple of 8 (which earns font_run's single-store path,
; SPEC.md 6.1) and DX rows up from the content's foot - and report the band
; it erased. An opaque run paints its own background, so it erases everything
; in its band, and both bands - the banner and the initials prompt - overlap
; the bottom of CY_TOPD's ring, which is where the claw and every arrived
; enemy are (SPEC.md 67.5). Clobbers AX, BX, CX, DX.
cy_band_txt:
    mov cx, bx
    call cy_centre                  ; CX = the pen
    neg dx
    add dx, [cy_chgt]
    jns .go
    xor dx, dx
.go:
    push bx
    call cy_textw                   ; keeps CX/DX, and NOT promised BX
    pop bx
    mov ax, cx                      ; the band: x1...
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add cx, bx
    dec cx                          ; ...x2
    mov bx, dx                      ; y1...
    add dx, 7                       ; ...y2
    jmp cy_dmg_rect

; cy_scopy - copy the NUL-terminated string at SI to DI, leaving DI on the NUL.
cy_scopy:
    push ax
.each:
    mov al, [si]
    or al, al
    jz .out
    mov [di], al
    inc si
    inc di
    jmp short .each
.out:
    pop ax
    ret

; =============================================================================
; HIGH SCORES
; =============================================================================
cy_hs_init:
    push ax
    push bx
    push cx
    push di
    mov word [cy_hstab], CY_HSMAG0  ; the file's magic leads the table, so the
    mov word [cy_hstab + 2], CY_HSMAG1  ; write sends it from where it lives
    mov bx, cy_hs                   ; BX walks the scores, four bytes a row...
    mov di, cy_hsn                  ; ...and DI the names, three
    mov cx, CY_NHS
    mov ax, 5000
.each:
    mov [bx], ax
    mov word [bx + 2], 0
    mov word [di], '--'             ; a placeholder name
    mov byte [di + 2], '-'
    add bx, 4
    add di, 3
    sub ax, 1000
    loop .each
    pop di
    pop cx
    pop bx
    pop ax
    ret

; cy_hs_submit - offer [cy_score] to the table.
; out: CF = 0 and [cy_hsidx] = the row it took, CF = 1 if it did not make it.
cy_hs_submit:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).
    xor si, si                      ; SI = the row...
    mov bx, cy_hs                   ; ...and BX its score, to the end
.find:
    cmp si, CY_NHS
    jae .out
    mov ax, [cy_score + 2]
    cmp ax, [bx + 2]
    ja .ins
    jb .next
    mov ax, [cy_score]
    cmp ax, [bx]
    ja .ins
.next:
    inc si
    add bx, 4
    jmp short .find
.ins:
    ; Shuffle the tail down one row: the rows from SI to CY_NHS-2 move up an
    ; index, the NAMES with the scores (or the table would keep the scores in
    ; order and leave every name one row behind). Two backward block moves -
    ; std, so a row is read before the move overwrites it.
    push es
    push ds
    pop es
    push si
    mov dx, CY_NHS - 1
    sub dx, si                      ; DX = rows to move, 0..CY_NHS-1
    std
    mov cx, dx
    add cx, cx
    add cx, dx                      ; three bytes a name
    mov si, cy_hsn + (CY_NHS - 1) * 3 - 1
    mov di, cy_hsn + CY_NHS * 3 - 1
    rep movsb
    mov cx, dx
    shl cx, 1
    shl cx, 1                       ; four bytes a score
    mov si, cy_hs + (CY_NHS - 1) * 4 - 1
    mov di, cy_hs + CY_NHS * 4 - 1
    rep movsb
    cld
    pop si
    pop es
.put:
    mov ax, [cy_score]              ; BX is still this row's score
    mov [bx], ax
    mov ax, [cy_score + 2]
    mov [bx + 2], ax
    mov bx, si                      ; a blank name until the player types one
    add bx, bx
    add bx, si
    mov word [cy_hsn + bx], '  '
    mov byte [cy_hsn + bx + 2], ' '
    mov [cy_hsidx], si              ; the row, in bss: cy_init_commit is
    clc                             ; where it is read, a whole name later
    jmp short .done
.out:
    stc
.done:
    ret

; =============================================================================
; INITIALS AND THE SCORE FILE (SPEC.md 67.23)
; =============================================================================

cy_hs_file: db 'CYCLONE.HS', 0
cy_s_initp: db 'NAME ', 0
CY_HSMAG0   equ 'CY'                ; the format, so a stale or foreign file is
CY_HSMAG1   equ '8' | (1 << 8)      ; refused rather than decoded: 'CY8', 1

; --- SYSTEM\APPDATA (SPEC.md 19.9) -------------------------------------------
; The table used to be written wherever this instance was standing, which is
; the folder it was launched from - GAMES, next to the games. The file browser
; is the whole of how a user reaches an application here, so a data file in an
; app folder is a misclick waiting to happen and one more row to scroll past.
;
; apps/os88data.inc stands us in SYSTEM\APPDATA on OUR OWN volume - the disk
; we were launched from, which is in the drive by definition, where the boot
; volume may well have been swapped out on a one-floppy machine - and puts us
; back on every path out, refusals included.
;
; This file carried its own walker until then, built out of OSAPI_FILE_GOTO
; because the quiet twin GOTO_Q is undone by the next file cell. That reason
; was right and the slot was wrong: GOTO_QM (SPEC.md 74.1) is the quiet move
; that sticks, and FILE_GOTO was a REMOUNT FOR DISPLAY at every step - four a
; save, and seconds of floppy (docs/plans/NAV-COST-PLAN.md). The include also
; banks APPDATA's cluster and rewrites an unchanged-length file in one sector.
%include "os88data.inc"
cy_hs_ip: db 0                      ; os88data.inc's in-place stamp, CYCLONE.HS

; cy_hs_load - read the table, once, from the first paint. Anything wrong with
; the file leaves the built-in defaults standing: a high score table is not
; worth an error box, and the first run has no file at all.
;
; It reads STRAIGHT INTO cy_hstab, which is the file's own layout, and puts
; the defaults back on any refusal - so a short or foreign file cannot leave a
; half-read table. The defaults are what was there: this runs on the first
; paint, before the worker is hired, and nothing has touched the table since
; cy_hs_init built it. A file longer than the table never reaches it at all
; (FERR_BIG is decided before any I/O, SPEC.md 18.4).
; UI task only (SPEC.md 20.6 rule 7). Preserves everything.
cy_hs_load:
    cmp byte [cy_hsload], 0
    jne .out
    mov byte [cy_hsload], 1
    push ax
    push bx
    push cx
    push dx
    push si
    push es
    push ds
    pop es
    mov si, cy_hs_file              ; SPEC.md 19.9: the table lives in
    mov bx, cy_hstab                ; SYSTEM\APPDATA, not beside the games
    mov cx, CY_HSFSZ
    xor dx, dx
    call od_read                    ; ...and we stand where we started again,
    jc .bad                         ; whatever the read answered
    or dx, dx
    jnz .bad                        ; longer than a word: not ours
    cmp ax, CY_HSFSZ
    jne .bad
    cmp word [cy_hstab], CY_HSMAG0  ; the magic, all four bytes of it
    jne .bad
    cmp word [cy_hstab + 2], CY_HSMAG1
    je .done
.bad:
    call cy_hs_init
.done:
    pop es
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.out:
    ret

; cy_hs_save - write it back, if anything changed. UI task only.
; Straight out of cy_hstab, which is 512-aligned for exactly this (.bss).
cy_hs_save:
    cmp byte [cy_hsdirty], 0
    je .out
    push ax
    push bx
    push cx
    push si
    push di
    push es
    push ds
    pop es
    mov byte [cy_hsdirty], 0        ; cleared FIRST: a refused write must not
                                    ; leave the app trying again on every
                                    ; keystroke, and the table is still right
                                    ; in memory either way
    mov si, cy_hs_file
    mov bx, cy_hstab
    mov cx, CY_HSFSZ
    mov di, cy_hs_ip
    call od_write                   ; one sector, after the session's first
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
.out:
    ret

; --- cy_init_begin ------------------------------------------------------------
; The score made the table: take three initials for it.
;
; It is a MODE rather than a state (SPEC.md 67.23): CYS_OVER already draws the
; debris and the banner, and a sixth state would have to be added to the render
; dispatch, cy_draw_all's list and cy_track's layout branch for the sake of one
; text line.
; -----------------------------------------------------------------------------
cy_init_begin:
    mov byte [cy_ient], 1
    mov byte [cy_ipos], 0
    mov word [cy_ibuf], '  '
    mov word [cy_ibuf + 2], ' '     ; ...and the NUL after the third
    mov byte [cy_msgdirty], 1
    ret

; cy_init_key - AL = ascii, AH = scan, while initials entry is up.
; out: CF = 1 the key was ours. Preserves everything else.
cy_init_key:
    cmp byte [cy_ient], 0
    je .no
    push ax
    push bx
    cmp al, 13
    je .commit
    cmp ah, KSC_ENTER
    je .commit
    cmp al, 8
    je .back
    cmp al, ' '
    jb .eat                         ; a control key that is not ours: swallow
    cmp al, 'z'                     ; it, because everything else on this
    ja .eat                         ; screen would restart the game
    cmp al, 'a'
    jb .up
    sub al, 0x20                    ; fold to upper case
.up:
    cmp byte [cy_ipos], 3
    jae .eat
    mov bl, [cy_ipos]
    mov bh, 0
    mov [cy_ibuf + bx], al
    inc byte [cy_ipos]
    mov byte [cy_msgdirty], 1
    jmp short .eat
.back:
    cmp byte [cy_ipos], 0
    je .eat
    dec byte [cy_ipos]
    mov bl, [cy_ipos]
    mov bh, 0
    mov byte [cy_ibuf + bx], ' '
    mov byte [cy_msgdirty], 1
    jmp short .eat
.commit:
    call cy_init_commit
.eat:
    pop bx
    pop ax
    stc
    ret
.no:
    clc
    ret

; cy_init_commit - stamp the initials into the row and WRITE THE FILE.
;
; This is the flush point, and it is the nearest thing a package has to the
; Control Panel's close (SPEC.md 31.8/67.20): a package gets NO close
; callback - the kernel answers the Close item itself and OSAPI_TASK_ALIVE
; never returns once the box is clicked - so there is no "on exit" to hang a
; write on. What there is instead is the one UI-task moment that ends a game,
; which is rarer than a panel close: at most one floppy write per game, and
; none at all for a game that did not make the table.
cy_init_commit:
    push ax
    push bx
    mov bx, [cy_hsidx]
    cmp bx, CY_NHS
    jae .done
    mov ax, bx
    add bx, bx
    add bx, ax                      ; row * 3
    mov ax, [cy_ibuf]               ; the three initials, a word and a byte
    mov [cy_hsn + bx], ax
    mov al, [cy_ibuf + 2]
    mov [cy_hsn + bx + 2], al
.done:
    mov byte [cy_ient], 0
    mov byte [cy_hsdirty], 1
    mov byte [cy_msgdirty], 1
    call cy_hs_save
    pop bx
    pop ax
    ret

; =============================================================================
; THE TITLE SCREEN (SPEC.md 67.10)
;
; Three things at once, and each one costs about one drawing call a frame:
;
;  - a tube that warps in, holds, warps out and comes back as the NEXT shape,
;    which is the warp engine driven in a loop and therefore free of any code
;    of its own;
;  - a high-score scroll, which is ONE `OSAPI_GFX_SCROLL` plus ONE `font_run`
;    every few frames - the whole band moves as a blit and only the row that
;    just appeared is lettered;
;  - the prompt.
;
; The scroll is why the title screen re-lays the geometry: the web is drawn
; into a playfield that stops above the band, so the two never share a pixel
; and neither has to repair the other.
; =============================================================================

CY_TP_SPOKE equ 0
CY_TP_RIM   equ 1
CY_TP_HOLD  equ 2
CY_TP_ERIM  equ 3
CY_TP_ESPK  equ 4

cy_title_update:
    ; Preserves nothing: it is on the worker's update spine (SPEC.md 67.5.5)
    ; and its one caller reloads everything it uses.
    cmp word [cy_holdt], 0
    je .out
    dec word [cy_holdt]
.out:
    ret

; cy_title_static - the parts that do not move. Called by cy_draw_all only.
cy_title_static:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).

    mov si, cy_s_name               ; the name, across the top strip
    call cy_strlen
    call cy_centre                  ; CX = a pen on a multiple of 8
    mov dx, 1
    call cy_textw

    mov si, cy_s_press              ; ...and the prompt, just above the band
    call cy_strlen
    call cy_centre
    mov dx, [cy_scry0]
    sub dx, 9
    jns .p
    xor dx, dx
.p:
    call cy_textw

    mov byte [cy_tphase], CY_TP_SPOKE
    mov byte [cy_wstarted], 0
    mov word [cy_scrt], 0
    jmp cy_scroll_reset


; CX = string length in cells -> CX = the x that centres it, on a multiple of
; 8 so font_run takes its single-store path (SPEC.md 6.1).
cy_centre:
    push ax
    mov ax, cx
    shl ax, 1
    shl ax, 1
    shl ax, 1
    mov cx, [cy_cwid]
    sub cx, ax
    jae .fit
    xor cx, cx                      ; wider than the window: the left edge
.fit:
    shr cx, 1
    and cx, 0xFFF8
    pop ax
    ret

cy_title_render:
    ; Preserves nothing: it is on the drawing spine (SPEC.md 67.5.5).

    mov al, [cy_tphase]
    cmp al, CY_TP_HOLD
    je .hold

    cmp byte [cy_wstarted], 0
    jne .step
    mov byte [cy_wstarted], 1
    cmp al, CY_TP_SPOKE
    jne .l2
    mov al, CY_C_WEBFAR
    call cy_web_far
.l2:
    mov al, CY_WARP_SPOKE
    cmp byte [cy_tphase], CY_TP_SPOKE
    je .lay
    cmp byte [cy_tphase], CY_TP_ESPK
    je .lay
    mov al, CY_WARP_RIM
.lay:
    call cy_warp_lay
.step:
    mov al, CY_C_WEB                ; drawing phases use the web pen, erasing
    cmp byte [cy_tphase], CY_TP_ERIM ; ones the background - same walks
    jb .pen
    mov al, CY_C_BG
.pen:
    call cy_setcol
    mov ax, CY_WARPK
    call cy_warp_step
    jnc .scroll
    ; this phase is done - advance
    inc byte [cy_tphase]
    mov byte [cy_wstarted], 0
    cmp byte [cy_tphase], CY_TP_HOLD
    jne .chk
    mov word [cy_holdt], 30
    jmp short .scroll
.chk:
    cmp byte [cy_tphase], CY_TP_ESPK + 1
    jb .scroll
    mov al, CY_C_BG                 ; the far ring goes with the spokes
    call cy_web_far
    mov byte [cy_tphase], CY_TP_SPOKE
    call cy_title_nextshape
    jmp short .scroll
.hold:
    cmp word [cy_holdt], 0
    jne .scroll
    mov byte [cy_tphase], CY_TP_ERIM
    mov byte [cy_wstarted], 0
.scroll:
    call cy_scroll_step
    ret

cy_title_nextshape:
    push ax
    push bx
    inc word [cy_tshape]
    mov ax, [cy_tshape]
    xor dx, dx
    mov bx, CY_NSHAPE
    div bx
    mov [cy_tshape], dx
    mov bx, dx
    shl bx, 1
    mov ax, [cy_shapes + bx]
    mov [cy_shape], ax
    call cy_build_verts             ; the shape changed, not the box, so this
    pop bx                          ; is a rebuild and not a whole relayout
    pop ax
    ret

; --- cy_scroll_span -----------------------------------------------------------
; The band's x span, in CONTENT coordinates: a CENTRED window of whole byte
; columns, no wider than the widest line the scroller emits.
;
; It is narrowed on purpose. `gfx_scroll` MOVES pixels and invents none, so
; between the blit and the `font_run` that letters the row it exposed, that
; row still holds the OLD bottom row - and the raster does not wait for our
; lock, so the glass can catch the band showing its last line twice. The gap
; is the blit's own duration, and the blit is priced by area (SPEC.md 5.5.1
; measures 256x128 at 34ms on a 4.77MHz Hercules), so halving the width
; halves the window in which that double image can be seen. Centring it also
; fixes the wide-window case, where the text was centred in the CONTENT and
; the band was blitted from x=0.
;
; out: AX = x1, CX = width, both multiples of 8. CF=1 = no usable band.
; -----------------------------------------------------------------------------
cy_scroll_span:
    push bx
    mov cx, [cy_cwid]
    and cx, 0xFFF8
    cmp cx, CY_SCRMAXC * 8
    jbe .have
    mov cx, CY_SCRMAXC * 8
.have:
    or cx, cx
    jz .none
    mov ax, [cy_cwid]
    sub ax, cx
    shr ax, 1
    and ax, 0xFFF8
    pop bx
    clc
    ret
.none:
    pop bx
    stc
    ret

; --- the scroll ---------------------------------------------------------------
cy_scroll_reset:
    mov word [cy_scrp], cy_scroll_txt
    mov byte [cy_scrm], 0
    mov byte [cy_scrsp], 0          ; the table has not been spliced this pass
    ret

cy_scroll_step:
    push ax
    push bx
    push cx
    push dx
    push si

    inc word [cy_scrt]
    cmp word [cy_scrt], CY_SCRT
    jb .out
    mov word [cy_scrt], 0

    call cy_scroll_span             ; AX = x1, CX = width (both x8)
    jc .out
    mov [cy_tmpw], cx
    mov [cy_tmpn], ax

    add ax, [cy_ox]
    mov bx, [cy_scry0]
    add bx, [cy_oy]
    mov cx, [cy_tmpw]
    add cx, [cy_tmpn]
    add cx, [cy_ox]
    dec cx
    mov dx, [cy_chgt]
    add dx, [cy_oy]
    dec dx
    mov si, CY_SCRROW               ; one row of the band, and a multiple of
                                    ; 4 so the blit takes its fast path on
                                    ; every adapter (SPEC.md 5.5.1)
    call OSAPI_GFX_SCROLL
    jc .out                         ; refused: partly covered, or the clip
                                    ; region does not contain us. Skip the
                                    ; frame; the text simply waits
    call cy_scroll_next             ; ...and letter the row it exposed
    call cy_scroll_row
.out:
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_scroll_row - letter SI across the WHOLE band width, centred, as one
; opaque run.
;
; It has to be the whole width, not just the text: gfx_scroll MOVES pixels and
; invents none, so what is in the row it vacated is unspecified - and a run
; that covers only its own span leaves whatever was there on either side of
; it. That showed as a stray letter at the start of every scrolled row, which
; reads as a font bug rather than as an un-erased band. Padding the line to
; the band and drawing it opaque erases and letters in ONE call, with no fill
; in front of it and so no moment when the row is blank (SPEC.md 6.1).
cy_scroll_row:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    push ds
    pop es

    call cy_scroll_span             ; the SAME span the blit moves, so the
    jc .out                         ; text and the band cannot disagree
    mov [cy_tmpn], ax
    shr cx, 1
    shr cx, 1
    shr cx, 1                       ; pixels -> cells
    or cx, cx
    jz .out
    mov [cy_tmpw], cx

    ; A MODEL BYTE IS PEELED OFF THE FRONT, so the length below - and therefore
    ; the centring - is the TEXT's. Peeling it after measuring would centre the
    ; line one cell left of where its picture goes.
    ;
    ; THE ZERO TEST IS NOT OPTIONAL AND IT IS SPEC.md 67.21.1's BUG A THIRD
    ; TIME: an empty line is a LONE NUL, which is under 20h, so `cmp byte [si],
    ; 0x20 / jae` peeled a blank separator's own terminator and stepped SI onto
    ; the NEXT line - which then rendered RAW, model byte lettered as a glyph
    ; and one cell out of centre, while the real row drew properly a moment
    ; later. Two adjacent band rows holding the same line, one with a swatch
    ; and one without. At the END of the list it was worse: the terminator row
    ; peeled the last blank's NUL, ran cy_strlen straight past 0FFh and
    ; lettered the About panel's first line out of the image behind it.
    mov byte [cy_scrmid], 0
    mov al, [si]
    or al, al
    jz .nomod                       ; an empty line, not a model
    cmp al, 0x20
    jae .nomod
    mov [cy_scrmid], al
    inc si
.nomod:

    mov di, cy_scrline              ; blank it, then centre the text in it
    mov al, ' '
    push cx
    rep stosb
    pop cx
    mov bx, cy_scrline
    add bx, cx
    mov byte [bx], 0

    push cx
    call cy_strlen                  ; CX = the text's length
    mov bx, cx
    pop cx
    cmp bx, cx
    jbe .fit
    mov bx, cx
.fit:
    mov ax, cx
    sub ax, bx
    shr ax, 1
    mov di, cy_scrline
    add di, ax
    mov cx, bx
    rep movsb

    shl ax, 1                       ; where the TEXT starts on the glass: the
    shl ax, 1                       ; run is emitted at the band's left edge
    shl ax, 1                       ; and the centring lives inside the buffer,
    add ax, [cy_tmpn]               ; so the swatch has to be told
    mov [cy_scrmx], ax

    ; THE LEADING HAS TO BE ERASED TOO. font_run is opaque over its own 8px
    ; cell and no further, so with a 12-row pitch the two rows above the
    ; glyphs and the two below are still holding what the blit shifted into
    ; them - fragments of the line before, which accumulate up the band as
    ; every later scroll carries them along. Two thin fills, on rows the run
    ; will not touch, so no pixel is written twice and there is no
    ; double-draw (PERFORMANCE.md Part 1).
    call cy_setbg
    mov ax, [cy_tmpn]
    mov cx, [cy_tmpw]               ; width in cells -> pixels
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add cx, ax
    dec cx
    mov bx, [cy_chgt]
    sub bx, CY_SCRROW
    mov dx, bx
    inc dx
    call cy_fillc                   ; the two rows above the glyphs
    mov bx, [cy_chgt]
    sub bx, 2
    mov dx, [cy_chgt]
    dec dx
    call cy_fillc                   ; ...and the two below

    mov si, cy_scrline
    mov cx, [cy_tmpn]
    mov dx, [cy_chgt]
    sub dx, CY_SCRROW - 2           ; 2px of leading above the glyphs
    call cy_textw
    call cy_scroll_model            ; ...and the picture LAST, over the two
.out:                               ; cells the opaque run just blanked for it
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; cy_scroll_model - the picture beside the row just lettered (SPEC.md 67.21.2).
;
; [cy_scrmid] is 0 for a line with no model, 1..CYE_KINDS for that enemy kind,
; CY_SCRM_PU for the powerup box. The shape and the pen come out of cy_ekext
; and cy_ekcol - THE GAME'S OWN TABLES - so a swatch cannot become a picture of
; something the web does not contain, and it follows cy_pal's per-adapter
; rewrite of the two dither pens for free.
;
; It draws in the two cells the opaque run reserved at the text's pen, centred
; on the glyph rows. Nothing else draws in the band (the playfield stops above
; it, SPEC.md 67.10), so there is no object block, no damage mark and no
; repair - the band is the scroller's alone and the next blit carries the
; swatch up with the text as ordinary pixels.
;
; Preserves nothing but the flags' irrelevance: it is the last thing in
; cy_scroll_row, which has pushed everything.
cy_scroll_model:
    mov al, [cy_scrmid]
    or al, al
    jz .out
    mov bl, al
    mov bh, 0
    dec bx                          ; 1..CYE_KINDS -> the kind index
    cmp bl, CYE_KINDS
    jb .kind
    cmp al, CY_SCRM_PU
    jne .out                        ; not a model we know: draw nothing
    mov bx, 0x0405                  ; the powerup's larger pulse phase, and its
    mov al, CY_C_PU                 ; pen; the hole is cut below
    mov byte [cy_scrmh], 1
    jmp short .have
.kind:
    mov byte [cy_scrmh], 0
    mov al, [cy_ekcol + bx]         ; the live pen for THIS adapter
    add bx, bx
    mov bx, [cy_ekext + bx]
.have:
    ; The centre: half way across the reserved cells, and on the middle of the
    ; 8 glyph rows. The 12-row pitch is cleared by the run and the two leading
    ; fills, so a model up to 11 rows tall has somewhere to be. SI and DI are
    ; free here - cy_scroll_row pushed both and this is the last thing it does -
    ; and cy_tmpx/cy_tmpy are deliberately NOT borrowed: those are cy_setrect's
    ; scratch, and a routine on the drawing spine reaching into another one's
    ; temporaries is how this file's worst bugs have started.
    call cy_setcol                  ; (a store in the kernel: BX survives it)
    mov si, [cy_scrmx]
    add si, CY_SCRMW * 8 / 2        ; SI = centre x
    mov di, [cy_chgt]
    sub di, CY_SCRROW - 2 - 3       ; DI = centre y (the glyphs start 10 up)

    mov dl, bl                      ; half WIDTH
    mov dh, 0
    mov ax, si
    sub ax, dx                      ; AX = x1
    mov cx, si
    add cx, dx                      ; CX = x2
    mov dl, bh                      ; ...then half HEIGHT, before BX is spent
    mov dh, 0
    mov bx, di
    sub bx, dx                      ; BX = y1
    add dx, di                      ; DX = y2
    call cy_fillc                   ; preserves all four, which the hole needs

    cmp byte [cy_scrmh], 0
    je .out
    ; ...and the hole, on 67.9.1's terms and with its numbers: 2px of wall each
    ; side, 1px top and bottom. The whole rect was written just above, so this
    ; is the claw's shape here too.
    push ax
    call cy_setbg                   ; AL is all the pen change touches
    pop ax
    add ax, 2
    sub cx, 2
    cmp ax, cx
    jg .out
    inc bx
    dec dx
    cmp bx, dx
    jg .out
    call cy_fillc
.out:
    ret

; cy_scroll_next - SI = the next line. Walks the static list, then the high
; scores WHERE THE LIST ASKS FOR THEM, then round again.
;
; The table used to come after the whole static list, because the list simply
; ran out; it is spliced at a CY_SCRM_SPL marker now, so where it appears is a
; property of the text and not of this routine. [cy_scrsp] is what makes that
; safe: the marker is honoured once per pass, so two markers in a row - or one
; left where the table returns to - cannot bounce between the list and the
; table for ever. That would spin with the gfx lock held, which is SPEC.md
; 59.7's hang: a machine that looks alive and never draws again.
cy_scroll_next:
    push ax
    push bx
    push cx
    push di
.top:
    mov al, [cy_scrm]
    or al, al
    jnz .hs
    mov si, [cy_scrp]
    mov al, [si]
    cmp al, CY_SCRM_END             ; 0FFh, NOT 0: a blank separator line is an
    je .wrap                        ; empty string and so is a lone 0 byte
    cmp al, CY_SCRM_SPL
    jne .plain
    cmp byte [cy_scrsp], 0
    jne .plain                      ; already spliced: step over it below
    inc si                          ; past the marker, which is where the
    mov [cy_scrp], si               ; table returns to
    mov byte [cy_scrsp], 1
    mov byte [cy_scrm], 1
    jmp short .hs
.plain:
    push si
    call cy_strlen
    add si, cx
    inc si
    mov [cy_scrp], si
    pop si
    cmp byte [si], CY_SCRM_SPL      ; a marker reached a second time. It cannot
    je .spent                       ; be, [cy_scrp] having stepped past it - but
    jmp .out                        ; 0FEh is not under 20h, so cy_scroll_row
.spent:                             ; would letter it as a glyph rather than
    mov si, cy_scr_blank            ; peel it, and an unreachable garbage
    jmp .out                        ; character is not worth leaving reachable
.hs:
    mov al, [cy_scrm]
    cmp al, 1
    jne .line
    mov si, cy_s_hiscore
    mov byte [cy_scrm], 2
    jmp .out
.line:
    mov bl, al
    sub bl, 2
    cmp bl, CY_NHS
    jae .back                       ; the table is spent: back to the LIST,
    mov bh, 0                       ; which is where the marker left off
    mov al, '1'                     ; 'n. ABC ' in words, then the score
    add al, bl
    mov ah, '.'
    mov [cy_scrbuf], ax
    mov si, bx
    add si, si
    add si, bx                      ; SI = row * 3, the NAME
    mov al, ' '
    mov ah, [cy_hsn + si]
    mov [cy_scrbuf + 2], ax
    mov ax, [cy_hsn + si + 1]
    mov [cy_scrbuf + 4], ax
    mov byte [cy_scrbuf + 6], ' '
    mov si, bx
    shl si, 1
    shl si, 1
    add si, cy_hs
    mov di, cy_scrbuf + 7
    mov cx, 7
    call cy_fmt
    mov byte [cy_scrbuf + 14], 0
    inc byte [cy_scrm]
    mov si, cy_scrbuf
    jmp short .out
.back:
    mov byte [cy_scrm], 0           ; and round .top once. [cy_scrp] was stepped
    jmp .top                        ; PAST the marker when the table was
                                    ; spliced, so this reads the line after it
                                    ; and cannot splice again
.wrap:
    mov byte [cy_scrm], 0
    call cy_scroll_reset
    mov si, cy_scr_blank
.out:
    pop di
    pop cx
    pop bx
    pop ax
    ret

cy_scr_blank db ' ', 0

; =============================================================================
; FULLSCREEN (SPEC.md 53.7 - the SAME-MODE bracket)
;
; This game sets no video mode. It does not need one: the web is derived from
; whatever content box it is given, so the desktop's own geometry is as good
; a playfield as any raster it could ask for - and a bracket that switches no
; mode needs no caps bit, so ONE body runs on VGA, Hercules and CGA and the
; menu item never greys (SPEC.md 47 rule 3: there is no fact about modes to
; grey on).
;
; What it takes the machine FOR is the LOCK. Windowed, every frame is an
; unlock/yield/lock round trip, which PERFORMANCE.md Set 4 priced at 21.8% of
; a Missile Command session with no pixel of the game in it - plus the system
; arrow erased and redrawn inside each one. In the bracket the lock is held
; for the whole session and that cost is zero, not smaller.
;
; It deliberately does NOT sit on SPEC.md 11.2's fullscreen window as well.
; Paint's 42.7 measured what that costs on the way out: the window is still
; WF_FULL when fsx_restore's wm_paint_all runs, so the repaint draws the
; fullscreen app and the FULLSCREEN AL=0 after it throws that away and
; repaints as a window - three full content draws where the bracket alone
; costs one. Here a full content draw includes the ~180ms web.
;
; The worker is NOT kept (no FSXF_KEEPWORKER): the worker IS the game loop,
; and two loops driving one screen is two writers. The bracket runs the same
; cy_update / cy_render the worker runs, with [cy_inbr] telling cy_render the
; lock is already held.
; =============================================================================
cy_go_fsx:
    ; Preserves nothing: every caller is a spine or a callback that reloads
    ; what it uses on the next line (SPEC.md 67.5.5).
    cmp byte [cy_fsx], 0
    jne .out
    call cy_unpromise               ; the game moves on in the bracket, and
                                    ; fsx_restore's wm_paint_all may put a
                                    ; covered window back from its cache: off
                                    ; until the worker finds it still again
                                    ; (SPEC.md 67.27)
    ; A PANEL MAY NOT CROSS INTO THE BRACKET. Every windowed way to take one
    ; down is a key or a click through W_ONKEY/W_ONCLICK, and neither is
    ; dispatched in a bracket (SPEC.md 53.1) - the exclusive loop polls int 16h
    ; straight into cy_key_common. The menu is the one path that reaches here
    ; with a panel up (Help, then Game > Full Screen), and it would arrive on
    ; the exclusive surface with no way at all to dismiss it. Off, not
    ; dismissed: the entry below already owes a whole repaint.
    call cy_pn_off
    mov byte [cy_fsxq], 0
    mov word [cy_fsx], 0x0101       ; and cy_inbr: BEFORE the call - fsx_restore's
                                    ; wm_paint_all runs INSIDE fsx_run and
                                    ; re-enters our own W_PAINT
                                    ; the rect this bracket will own is asked
                                    ; INSIDE it, with OSAPI_FSX_SURF - there is
                                    ; no way to know it out here, and the
                                    ; OSAPI_VIDEO that used to stand in for it
                                    ; answered the PRIMARY's size and an origin
                                    ; of (0,0) (SPEC.md 53.7.1)
    call cy_pal
    mov word [cy_needlay], CY_LAYFULL
    mov ax, cy_fsx_main
    mov bx, [cy_win]
    xor cx, cx                      ; no flags: the worker freezes, and the
    call OSAPI_FSX_RUN              ; bracket runs the game itself
    ; whether it ran or was refused, we are back on the desktop
    mov word [cy_fsx], 0            ; and cy_inbr
                                    ; ...and NOTHING is re-banked here: those
                                    ; four words describe the rect a BRACKET
                                    ; owns and cy_org only reads them while one
                                    ; is up. Re-filling them from OSAPI_VIDEO
                                    ; on the way out put the primary's size
                                    ; back into a variable the next bracket
                                    ; re-asks for anyway - and left a pattern
                                    ; for somebody to copy
    call cy_pal
    mov word [cy_needlay], CY_LAYFULL
.out:
    ret

; The exclusive main. SI = our window, ES = KERNEL_SEG, DS = CS = ours, gfx
; lock held for the whole session, every other task frozen. A near ret is the
; only way out.
cy_fsx_main:
    push si
    call OSAPI_FSX_SURF             ; **THE RECT THIS BRACKET OWNS** (SPEC.md
    jc .nosurf                      ; 53.7.1): AX = x, BX = y, CX = w, DX = h.
    mov [cy_scrx], ax               ; This sets no video mode (53.7), so the
    mov [cy_scry], bx               ; desktop is NOT collapsed and "fullscreen"
    mov [cy_scrw], cx               ; is this display's rect rather than (0,0)
    mov [cy_scrh], dx               ; plus OSAPI_VIDEO's size - which on a
    mov word [cy_needlay], CY_LAYFULL ; two-card machine drew the whole game
                                    ; onto the monitor we were not on
.nosurf:                            ; (CF=1 is impossible here - we ARE the
                                    ; bracket, and since SPEC.md 120.16 the
                                    ; packed VESA desktop answers too - and
                                    ; leaves what cy_entry banked)
    OS88_ALTENTER_SEED              ; ...and the Alt+Enter that got us here is
                                    ; the same thought one key along: still
                                    ; held, and a level read cannot tell that
                                    ; hold from the press that would leave
    call OSAPI_MOUSE
    mov [cy_pbtn], al               ; seed the button, or the click that got
    mov byte [cy_mheld], 0          ; us here fires the moment we arrive
.loop:
.keys:
    call os88alt_edge               ; ...and in HERE it arrives by neither
    jnc .k16                        ; route int 16h below serves: no XT BIOS
    mov byte [cy_fsxq], 1           ; enqueues the combination (SPEC.md 9.7.1)
                                    ; and a bracket dispatches no events
                                    ; (53.1). The SAME byte cy_key_common's
                                    ; .fs sets, so the two worlds leave by one
.k16:                               ; path
    mov ah, 1                       ; no events are dispatched in a bracket:
    int 0x16                        ; this IS the UI task, so poll int 16h
    jz .nokey
    xor ah, ah
    int 0x16                        ; AL = ascii, AH = scan - the arguments
    call cy_key_common              ; W_ONKEY would have been handed
    cmp byte [cy_fsxq], 0
    jne .done
    jmp short .keys
.nokey:
    ; ARM THE HOLD, and nothing else (SPEC.md 67.11.3). No events are
    ; dispatched in a bracket, so there is no W_ONCLICK to do what it does
    ; windowed and this edge stands in for it - but the FIRING is cy_input's in
    ; both worlds, one place with one cooldown, and cy_update runs it a few
    ; lines below. Setting the request here as well would only ask twice.
    ;
    ; The edge is what the seed above exists for: the menu click that opened
    ; this bracket may still be down, and on a bare level the session would
    ; open firing.
    call OSAPI_MOUSE
    mov ah, [cy_pbtn]
    mov [cy_pbtn], al
    test al, 1
    jz .mup
    not ah
    and ah, al
    test ah, 1
    jz .nofire
    mov byte [cy_mheld], 1          ; a press edge: this gesture is ours
    jmp short .nofire
.mup:
    mov byte [cy_mheld], 0
.nofire:
    call cy_cur_erase               ; FIRST, while the glass still holds what
                                    ; the draw inverted (SPEC.md 67.17)
    call cy_update
    call cy_render
    call cy_cur_draw                ; ...and LAST, over the finished frame
    mov al, FSXW_TICK
    call OSAPI_FSX_WAIT
    cmp byte [cy_fsxq], 0
    je .loop
.done:
    ; Clear the overlay state INSIDE the bracket, before fsx_restore's
    ; wm_paint_all runs - or the thawed worker draws the fullscreen geometry
    ; over the desktop (Tracker's [trk_fs] and Missile's [mc_fsx], the one bug
    ; both of them found).
    call cy_cur_erase               ; before the geometry changes under it
    mov word [cy_fsx], 0            ; cy_fsx and cy_inbr...
    mov word [cy_fsxq], 0           ; ...cy_fsxq, and cy_mheld: the hold does
                                    ; not cross the boundary, the windowed
                                    ; side arms from W_ONCLICK only
    mov word [cy_needlay], CY_LAYFULL
    pop si
    ret

; =============================================================================
; TABLES
; =============================================================================

; what a drop's draw (cy_maybe_drop's remainder) turns into: the two that keep
; you alive first, so the early levels - which draw from the first two only -
; offer exactly those (SPEC.md 67.9)
cy_pu_draw:
    db CYP_ZAP, CYP_JUMP, CYP_LASER, CYP_DROID, CYP_LIFE

; how many kinds a level unlocks (cy_wavesize), for levels 1..7 and on: L1
; flippers, L2 + tankers, L3 + spikers, L5 + fuseballs, L7 + pulsars
cy_kindlv:
    db 1, 2, 3, 3, 4, 4, 5

; the points a kill is worth, by kind, before the level multiplier
cy_kindsc:
    dw 150                          ; flipper
    dw 100                          ; tanker
    dw 50                           ; spiker
    dw 250                          ; fuseball
    dw 200                          ; pulsar

; the half-extents each kind is drawn at, at the rim: low byte width, high
; byte height. THE SHAPES DIFFER, not just the colours - on Hercules and CGA
; the colour is all that collapses and the aspect is all that is left, which
; is Missile Command's satellite/bomber lesson (SPEC.md 48, mc_sat_shape).
cy_ekext:
    dw 0x0204                       ; flipper  - wide and shallow
    dw 0x0404                       ; tanker   - a big square
    dw 0x0401                       ; spiker   - narrow and tall
    dw 0x0303                       ; fuseball - a small square
    dw 0x0105                       ; pulsar   - a wide bar

; ...and their pens. Two classes only (SPEC.md 39.4): everything here is on a
; black field, so a black-class colour would be invisible on both 1bpp
; adapters - the trap SPEC.md 44.6 records.
; ...and how fast each climbs, in EIGHTHS of the level's base speed.
cy_ekspd:
    db 8                            ; flipper  - the baseline
    db 6                            ; tanker   - heavy, and it splits
    db 5                            ; spiker   - slowest; it is building
    db 13                           ; fuseball - the fast one (arrives L5)
    db 10                           ; pulsar   - quick (arrives L7)

cy_ekcol:
    db CY_C_ENEMY                   ; flipper  - white class
    db CY_C_ENEMY2                  ; tanker   - dither class
    db CY_C_ENEMY2                  ; spiker   - dither class
    db CY_C_ENEMY                   ; fuseball - white class
    db CY_C_ENEMY                   ; pulsar   - white class

; =============================================================================
; .bss - offsets from os88_image_end, which the loader zeroes for us
;
; ONE THING IN HERE HAS TO BE 512-ALIGNED, and it is the high-score table,
; because int 13h moves it (SPEC.md 2.4, 77.31): od_write's in-place rewrite
; is OSAPI_FILE_WRITE_AT's INSIDE arm, which hands dsk_write_chain_x a whole
; SECTOR straight out of our buffer - a sector that straddles a 64KB physical
; page from an unaligned base is error 09h on a BIOS volume that does not
; bounce it. So cy_hstab sits at the first 512-byte boundary past the image,
; and it is the file's own layout - magic, scores, names - so the read lands
; in it and the write leaves from it with no staging copy either way.
;
; THE GAP IN FRONT OF IT IS NOT WASTED: os88api.inc's OS88_BSS_ALIGNED places
; every variable by an EXPRESSION - in the gap if it ends inside it, after the
; table otherwise - so the variables fill the gap in list order and what is
; lost is at most the one that straddles the boundary. The list is small
; things first and the big tables last for that reason. (This was Cyclone's
; own CY_PAD/CY_FIT arithmetic until the macro was lifted out of it.)
;
; A group of variables that one routine walks as ONE RUN must therefore be
; ONE CBUF with its members equ'd inside it - the cut can fall between any two
; CBUFs (cy_spk/cy_spkd and the cy_clearboard run below are the two).
; =============================================================================
%define CBUF  OS88_ABUF
%define CWORD OS88_AWORD
%define CBYTE OS88_ABYTE

    CWORD cy_win
    CWORD cy_scrx                   ; the ORIGIN of the rect our bracket owns
    CWORD cy_scry                   ; (SPEC.md 53.7.1) - NOT (0,0) on a
    CWORD cy_scrw                   ; two-display machine
    CWORD cy_scrh
    CWORD cy_dock

    ; --- the live content box, and everything derived from it -------------
    CWORD cy_ox
    CWORD cy_oy
    CWORD cy_cwid
    CWORD cy_chgt
    CWORD cy_pfh                    ; playfield height: content less the HUD
    CWORD cy_rad                    ; the rim's radius in pixels
    CWORD cy_cx                     ; the vanishing point, in SCREEN coords
    CWORD cy_cy
    CWORD cy_scry0                  ; the scroll band's top (title screen)
    CWORD cy_hudw                   ; HUD cells this window can show

    ; --- the web ----------------------------------------------------------
    CWORD cy_shape                  ; -> the descriptor in use
    CWORD cy_nlane
    CWORD cy_nvert
    CWORD cy_closed

    ; --- the warp ---------------------------------------------------------
    CWORD cy_wn                     ; live walks
    CWORD cy_wk                     ; pixels asked of each this frame
    CWORD cy_wx1
    CWORD cy_wy1
    CWORD cy_wx2
    CWORD cy_wy2
    CBYTE cy_wpha                   ; the phase the state machine is in
    CBYTE cy_wstarted               ; ...and whether its walks are laid
    CWORD cy_dscn                   ; entries in the LSTEPV batch

    ; --- game state -------------------------------------------------------
    CWORD cy_frame
    CWORD cy_nfull                  ; whole repaints (diagnostic)
%ifdef CYPROF
    CWORD cy_pf_fill                ; gfx_fill CALLS this session (make CYPROF=1)
    CWORD cy_pf_dmg                 ; cy_obj_dmg scans (each walks CY_NOBJ)
    CWORD cy_pf_put                 ; cy_obj_put repairs those scans caused
    CWORD cy_pf_lstep               ; the web walker - NOT counted by cy_fillx
    CWORD cy_pf_frame               ; gfx_frame calls
    CWORD cy_pf_font                ; font_run calls (the HUD)
%endif
%ifdef CYTRACE
CY_TBUF equ 6
CY_TWORDS equ 14
    CWORD cy_twl
    CWORD cy_twt
    CWORD cy_twr
    CWORD cy_twb
    CWORD cy_tn
    CWORD cy_ti
    CBUF  cy_tbuf, CY_TBUF * CY_TWORDS * 2
%endif
    CWORD cy_due                    ; the worker's frame deadline
    CBYTE cy_state
    CBYTE cy_hired
    CBYTE cy_pnon                   ; a panel (About or How To Play) is up
    CBYTE cy_wasplay                ; ...and it was a live game it paused
    CWORD cy_pnx                    ; where it was drawn, so nothing re-derives
    CWORD cy_pny
    CBYTE cy_pnrow                  ; the panel's row cursor
    CBYTE cy_pndirty                ; ...and whether it is owed pixels
    CWORD cy_pntxt                  ; WHICH panel: its text block, its box and
    CWORD cy_pnw                    ; its line cap, banked at arm time. Nothing
    CWORD cy_pnh                    ; downstream asks which of the two it is -
    CBYTE cy_pnln                   ; there is one panel and it has content
    CBYTE cy_dieph                  ; which step of the death sweep has played
    CBYTE cy_curon                  ; the fullscreen cursor is on the glass
    CWORD cy_curx                   ; ...and WHERE, banked - an XOR erased at a
    CWORD cy_cury                   ; re-read position smears permanently
    CBYTE cy_phome                  ; a new level owes the claw its start lane
    CBYTE cy_col                    ; the pen we last set (it cannot be read)
    CBYTE cy_huddirty
    CBYTE cy_msgdirty
    CBYTE cy_prom                   ; WF_SAVEU as the kernel was last told
    CBYTE cy_firereq
    CBYTE cy_firecd
    CBYTE cy_c_e2                   ; the mover inks for THIS display (cy_pal)
    CBYTE cy_c_es
    CBYTE cy_hsav

    CWORD cy_level
    CBUF  cy_score, 4               ; a dword: six figures is one good level
    CWORD cy_bonus                  ; the last 20,000 paid
    CBYTE cy_lives
    CBYTE cy_zap
    CWORD cy_towave
    CWORD cy_wleft                  ; still to be fed in
    CWORD cy_left                   ; still alive on the web
    CWORD cy_espd
    CWORD cy_spawnt
    CBYTE cy_kinds                  ; how many kinds this level unlocks

    ; --- the player -------------------------------------------------------
    CWORD cy_plane                  ; the lane the claw is on
    CWORD cy_dlane                  ; ...and the lane the AI droid is on
    CWORD cy_ddir                   ; the way it last stepped: +1 or -1
    CBYTE cy_dstep                  ; frames left before it hunts again
    CWORD cy_pjump
    CWORD cy_dir
    CWORD cy_accel
    CWORD cy_lastdir
    CWORD cy_pw_laser
    CWORD cy_pw_droid
    CBYTE cy_pw_jump
    CWORD cy_dietim
    CWORD cy_overt

    ; --- fullscreen -------------------------------------------------------
    ; ONE CBUF, because the bracket's edges set them in WORDS (SPEC.md
    ; 67.26.2) and the bss split (above) may not fall between two of them
    CBUF  cy_fsx, 6                 ; the content box IS the screen
cy_inbr     equ cy_fsx + 1          ; ...and the gfx lock is already held
cy_fsxq     equ cy_fsx + 2          ; the bracket has been asked to leave
cy_mheld    equ cy_fsx + 3          ; the mouse button is down and the press
                                    ; that put it there was ours (67.11.3)
cy_needlay  equ cy_fsx + 4          ; the geometry is owed a cy_layout...
cy_full     equ cy_fsx + 5          ; ...and the content a whole repaint
CY_LAYFULL  equ 0x0101              ; ...so `mov word [cy_needlay], CY_LAYFULL`
                                    ; owes both in one store
    CBYTE cy_pbtn

    ; --- the banner -------------------------------------------------------
    CWORD cy_msgs
    CWORD cy_msgt
    CWORD cy_msgp                   ; the banner ACTUALLY on the glass


    ; --- the title screen -------------------------------------------------
    CBYTE cy_tphase
    CBYTE cy_scrm
    CWORD cy_holdt
    CWORD cy_tshape
    CWORD cy_scrt
    CWORD cy_scrp
    CBYTE cy_scrsp                  ; the high-score table has been spliced in
    CBYTE cy_scrmid                 ; this row's model, 0 = none (67.21.2)
    CBYTE cy_scrmh                  ; ...and whether it is cut hollow
    CWORD cy_scrmx                  ; where the row's TEXT starts on the glass
    CBUF  cy_scrbuf, 16             ; (cy_scroll_next's line: the INPUT to
                                    ; cy_scroll_row, so not in cy_txt)

    ; --- the HUD ----------------------------------------------------------
    CWORD cy_hf0
    CWORD cy_hf1

    ; --- scratch that will not fit in registers ---------------------------
    CWORD cy_tmpx
    CWORD cy_tmpy
    CWORD cy_tmpk
    CWORD cy_tmpd
    CWORD cy_tmpn
    CWORD cy_tmpw
    CWORD cy_tmpbest
    CWORD cy_lspx                   ; the lane's span, published by cy_lanepos
    CWORD cy_lspm                   ; ...and the dominant of the two

    ; --- the lip (67.5.3.1): cy_lip_build's own scratch, which
    CWORD cy_lptx                   ; (its tables, cy_lipx and cy_lipy, are
    CWORD cy_lpty                   ; with the middle-sized ones below) runs
                                    ; once per window change and so keeps none
                                    ; of it in registers
    CWORD cy_lpex
    CWORD cy_lpey
    CWORD cy_lpmx
    CWORD cy_lpmy
    CWORD cy_lpdx
    CWORD cy_lpdy
    CWORD cy_lpax
    CWORD cy_lpay
    CWORD cy_lpl
    CWORD cy_lpn
    CWORD cy_lpox
    CWORD cy_lpoy
    CWORD cy_lpk
    CBYTE cy_lpdir
    CBYTE cy_lpdir0
    CBUF  cy_fnum, 4

    ; --- cy_rsub's three rects --------------------------------------------
    CWORD cy_sol
    CWORD cy_sot
    CWORD cy_sor
    CWORD cy_sob
    CWORD cy_snl
    CWORD cy_snt
    CWORD cy_snr
    CWORD cy_snb
    CWORD cy_ovl
    CWORD cy_ovt
    CWORD cy_ovr
    CWORD cy_ovb

    ; --- the movers -------------------------------------------------------

    CBUF  cy_e_lane, CY_MAXENEM
    CBUF  cy_e_tim, CY_MAXENEM
    CBUF  cy_e_dp, CY_MAXENEM * 2   ; depth in 8.8: the high byte IS the depth
    CBUF  cy_e_sp, CY_MAXENEM * 2

    CBUF  cy_s_lane, CY_MAXSHOT
    CBUF  cy_s_pierce, CY_MAXSHOT
    CBUF  cy_s_dp, CY_MAXSHOT * 2

    CBUF  cy_wdmg, CY_MAXLANE       ; lanes owing a web repair
    CWORD cy_wnext                  ; ...and the round robin's cursor
    CBUF  cy_x_lane, CY_MAXESHOT
    CBUF  cy_x_dp, CY_MAXESHOT * 2

    CBUF  cy_u_kind, CY_MAXPU
    CBUF  cy_u_lane, CY_MAXPU
    CBUF  cy_u_dp, CY_MAXPU * 2
    CBUF  cy_g_lane, CY_MAXPU
    CBUF  cy_g_kind, CY_MAXPU
    CWORD cy_psweep0                ; SPEC.md 67.24.4: where the claw was when
                                    ; pickups were last tested, which with
                                    ; [cy_plane] is the ARC it swept since

    CBUF  cy_d_x, CY_MAXDBR * 2
    CBUF  cy_d_y, CY_MAXDBR * 2
    CBUF  cy_d_vx, CY_MAXDBR * 2
    CBUF  cy_d_vy, CY_MAXDBR * 2

    ; --- the high-score table ---------------------------------------------
    ; (cy_hs and cy_hsn are the 512-aligned table at the foot of this list)
    CWORD cy_hsidx                  ; the row cy_hs_submit just filled
    CBYTE cy_hsdirty                ; the table has changed since it was read
    CBYTE cy_hsload                 ; ...and whether it has been read at all
    CBYTE cy_ient                   ; initials entry is up
    CBYTE cy_ipos                   ; ...and how many characters are in
    CBUF  cy_ibuf, 4

    ; --- THE MIDDLE-SIZED ONES, 25 to 78 bytes, after every scalar and small
    ; array: the bss split (see the head of .bss) lands somewhere in the
    ; first 511 bytes of this list, and what straddles it is what is lost, so
    ; everything up to here is 20 bytes or less
    ; cy_clearboard's ONE RUN: every enemy slot to 0FFh, then everything that
    ; a new board starts at zero - the rim-walk timers, the four "act" arrays,
    ; the grace windows and both spike arrays - in one `rep stosb` each. ONE
    ; CBUF, so the bss split (above) cannot fall inside it
CY_CLR0     equ CY_MAXENEM          ; ...the zero half starts after cy_e_kind
CY_CLRSZ    equ CY_MAXENEM + CY_MAXSHOT + CY_MAXESHOT + 2 * CY_MAXPU \
                + CY_MAXDBR + 2 * CY_MAXLANE
    CBUF  cy_e_kind, CY_CLR0 + CY_CLRSZ ; 0FFh free, 0FEh dead-awaiting-erase
cy_e_rtm    equ cy_e_kind + CY_CLR0 ; the rim walk's own timer - NOT cy_e_tim,
                                    ; which a flipper is already using to change
                                    ; lane as it climbs
cy_s_act    equ cy_e_rtm + CY_MAXENEM   ; 0 free, 1 live, 2 spent-awaiting-erase
cy_x_act    equ cy_s_act + CY_MAXSHOT
cy_u_act    equ cy_x_act + CY_MAXESHOT
    ; SPEC.md 67.24: a pickup that reached the lip while the claw was somewhere
    ; else stays COLLECTABLE for a while. cy_g_* are that window, one record
    ; per slot - the record is filed under the slot the pickup was leaving,
    ; which bounds the table for free
cy_g_t      equ cy_u_act + CY_MAXPU
cy_d_act    equ cy_g_t + CY_MAXPU
    ; the spikes: cy_spk_mark/cy_spk_repair index both with the same register
cy_spk      equ cy_d_act + CY_MAXDBR
cy_spkd     equ cy_spk + CY_MAXLANE
%if (cy_spkd + CY_MAXLANE) - (cy_e_kind + CY_CLR0) != CY_CLRSZ
  %error "cyclone: cy_clearboard's run and its members disagree"
%endif

    ; --- ONE TEXT LINE, FOUR USERS. The banner, the scroll's row, the HUD
    ; strip and the initials prompt are each composed here and lettered in
    ; the SAME call: cy_msg_render, cy_scroll_row, cy_hud_draw and
    ; cy_init_render. All four draw, so all four run under the gfx lock -
    ; which serialises them across tasks - and none calls another, so no two
    ; lines are ever live at once. A routine that composed here and drew
    ; later, or called one of the others in between, would break that
    CBUF  cy_txt, CY_SCRMAXC + 1
cy_msgbuf   equ cy_txt
cy_scrline  equ cy_txt
cy_hudbuf   equ cy_txt
cy_ibuf2    equ cy_txt              ; (cy_hudsh is NOT one of them: it persists)
%if CY_MSGW + 1 > CY_SCRMAXC + 1 || CY_HUDW + 1 > CY_SCRMAXC + 1 || CY_INITW + 2 > CY_SCRMAXC + 1
  %error "cyclone: a text line outgrew cy_txt"
%endif

    CBUF  cy_hudsh, CY_HUDW + 1     ; the HUD as it was last DRAWN
    CBUF  cy_lipx, CY_MAXLANE * 2   ; the lip: where a lane's CY_TOPD
    CBUF  cy_lipy, CY_MAXLANE * 2   ; movers actually sit (67.5.3.1)

    ; --- THE BIG TABLES, LAST

    ; --- the walks --------------------------------------------------------
    CBUF  cy_wrem, CY_MAXV * 2
    CBUF  cy_dsc, CY_MAXV * 4       ; the walk's `dw block, count` array...
cy_rsx      equ cy_dsc              ; ...and, at another time, the rim scaled
                                    ; to pixels (x,y pairs). cy_build_verts
                                    ; fills and spends cy_rsx in one call and
                                    ; cy_warp_step fills and spends cy_dsc in
                                    ; one call, neither calls the other, and
                                    ; both run under the gfx lock (layout and
                                    ; warp are drawing-time), so the two are
                                    ; never live together. Same size, too
    CBUF  cy_walk, CY_MAXV * GLS_SZ
    CBUF  cy_pts, CY_PTMAX * 4      ; ...and the points it steps into, which go
                                    ; up in one OSAPI_GFX_POINTS (SPEC.md
                                    ; 5.12.5). A full list commits itself, so
                                    ; this size is a tuning choice and never a
                                    ; correctness one - measured, a frame is
                                    ; 38.7 pixels on average and CY_PTMAX is
                                    ; sized off the worst rather than the mean

    ; --- what is on the glass ---------------------------------------------
    CBUF  cy_ost, CY_NOBJ * CY_OBSZ

    ; --- the vertex tables (SPEC.md 67.2) ---------------------------------
    ; The whole perspective, spent once per layout: after these are filled,
    ; nothing in the drawing path does any 3D arithmetic at all.
    CBUF  cy_vx, CY_NDEPTH * CY_MAXV * 2
    CBUF  cy_vy, CY_NDEPTH * CY_MAXV * 2

; --- the embeddable graphics library (SPEC.md 5.12) ---------------------------
; The resumable walk lives HERE now rather than in the kernel: it is pure
; arithmetic over blocks we own, and OSAPI_GFX_POINTS does the clip region,
; the cursor, the adapter and the second display at the commit.
%define GFXE_WALK                   ; ...which implies GFXE_POINTS
%define GFXE_PT_BUF cy_pts
%define GFXE_PT_MAX CY_PTMAX
%include "os88gfx.inc"
%include "os88alt.inc"              ; SPEC.md 11.2.1.1's edge, for the bracket

    ; the variables, the table, and whatever the straddler left of the gap -
    ; this closes the package (OS88_BSS + OS88_IMAGE_END) and asserts both the
    ; alignment and the fit
    OS88_BSS_ALIGNED cy_hstab, CY_HSFSZ
cy_hs       equ cy_hstab + 4        ; CY_NHS dword scores...
cy_hsn      equ cy_hs + CY_NHS * 4  ; ...then three initials per row
