; =============================================================================
; os8088 - apps/wiregames/wglaunch.inc
;
; STARTING A GAME (SPEC.md 155.7): finding it, the start file, the starter.
;
; **A STUB (docs/plans/WIREGAMES-PLAN.md W1.3).** The entries, their registers
; and wl_vol / wl_dir are FROZEN by SPEC.md 155.12; W2.3 writes the rest and
; owns this file alone. Until then every game is "not on your disks".
;
; EVERY ENTRY: DS = ES = this package, DF = 0. It may change every register
; but BP and the segments. All but wl_locate and its completion run from the
; core's wake handler: the UI task, the gfx lock NOT held, the file cells and
; OSAPI_PKG_START legal. Stand where the instance stood when you return.
; =============================================================================

; --- the bss, zero at load --------------------------------------------------------
    ; read and written by wgcfg.inc, frozen: where each game is, by id - 1
    WGV wl_vol, WG_GAMES        ; its volume + 1, 0 = not known
    WGV wl_dir, WG_GAMES * WL_DIRN      ; its folder, a NUL text with no
                                ; backslash at either end ("" the root)
    ; W2.3's own, from here:

; the packages, by game id - 1: their 8.3 names, which no datagram ever gives
wl_files:
    db 'WIREBALL.O88', 0
    db 'WIREFLET.O88', 0
    db 'WIRERENA.O88', 0
    db 'BYTEOPLY.O88', 0
    db 'DOMINO.O88', 0, 0, 0
%if $ - wl_files != WG_GAMES * 13
  %error "wl_files: thirteen bytes a game"
%endif

; wl_find - find game AL (remembered place first, then 155.7's) and try the
; start file with no parameter. Called once, as its player creates or joins
; out: CF=0 found and the file can be written. CF=1 AL = WLE_*: WLE_NOFILE is
;      found all the same, and only Ready and Start are greyed by it
; A place found goes into wl_vol and wl_dir, and [wg_cfgowed] = 1 saves it
wl_find:
    mov al, WLE_NOGAME
    stc
    ret

; wl_locate - Locate...: the chooser, for game AL. Called from a button's
; release with the gfx LOCK HELD (OSAPI_FILE_DLG's context). Its completion is
; a callback of the kernel's: it loads ES from DS itself and gives it back. It
; stores the place and calls wg_located with AL = the game, or, when what was
; chosen is not that game, wg_note with a line that says so and then wg_draw
wl_locate:
    ret

; wl_arm - write the start file with a ticket. AL = the game, SI = the ticket,
; 20 characters and a NUL. out: AL = 0, else the reason a GOT carries:
; R_NOFILE or R_NOGAME
wl_arm:
    mov al, R_NOFILE
    ret

; wl_go - open the start file by the starter. The port is already let go.
; out: CF=0 the starter ran (which is all anybody can know, 155.7). CF=1 SI =
; a NUL line to say: at most 92 characters, with a space by the 47th
wl_go:
    mov si, .why
    stc
    ret
.why:   db 'The game could not be started.', 0

; wl_clean - the start file deleted, if this session wrote one. Called at Back
; to the Room and when the window closes (the LOCK IS HELD then)
wl_clean:
    ret
