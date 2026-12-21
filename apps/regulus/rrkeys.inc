; =============================================================================
; os8088 - apps/regulus/rrkeys.inc - THE TYPED KEYS (REGULUS-SPEC 19.12.2):
; one equate a command key, its SET-1 SCANCODE - int 16h's AH, compared as
; AH, so a key answers with Ctrl (the alt mount), Alt or Shift held and with
; Caps Lock on. A typed key is ONE line here: SHL, SCR and STN assemble the
; compares out of it, tools/rrtext.py names it in the tutorial's {NAME}
; ({HELP} reads F1/H: an equate with a 2 is a second key for the command),
; and tools/rrprobe.py presses it for the rows (K["RRKY_*"], keyname()).
;
; The HELD keys are not here: they are the spine's rr_keys (regulus.asm),
; scancode -> input bit, and the throttle's two settings beside it. Esc,
; Enter, Tab and the arrows are the screens' grammar and not rebound.
; =============================================================================
%ifndef RRKEYS_INC
%define RRKEYS_INC

; --- flying modes: SCR's nv_ksys (SYSTEM) -----------------------------------
RRKY_MAP        equ 32h         ; M   the system map (M again: back)
RRKY_GALAXY     equ 22h         ; G   the galaxy map (G again: back)
RRKY_SCAN       equ 2Dh         ; X   scan; again: in full; closes a scan
RRKY_HAIL       equ 2Eh         ; C   hail / answer; closes a hail
RRKY_SALVAGE    equ 13h         ; R   salvage a wreck, mine a belt
RRKY_HOLD       equ 17h         ; I   the hold and status (I again: back)
RRKY_HELP       equ 3Bh         ; F1  the tutorial pages, in every mode of a run
RRKY_HELP_2      equ 23h         ; H   ...the same
; --- flying modes: SHL's sh_flight -------------------------------------------
RRKY_ROUTE      equ 2Ch         ; Z   power routing SHD -> BAL -> WPN (the HUD's next)
RRKY_UTIL1      equ 02h         ; 1   utility slot 1
RRKY_UTIL2      equ 03h         ; 2   utility slot 2
RRKY_PAUSE      equ 42h         ; F8  PAUSE; any key resumes
RRKY_PAUSE_2     equ 19h         ; P   ...the same
; --- SHL's, in every mode SHL reads keys (19.12.2) ---------------------------
RRKY_OPT1       equ 3Ch         ; F2  the first graphics option (sh_otab: F2-F5)
RRKY_SOUND      equ 40h         ; F6  SOUND on/off (RRO_SOUND)
RRKY_FPS        equ 41h         ; F7  frames a second (the spine's: held, edge)
RRKY_REC        equ 43h         ; F9  save the flight's recording
RRKY_SAVE       equ 44h         ; F10 save the run now, in place
; --- the screens --------------------------------------------------------------
RRKY_TALK       equ 14h         ; T   (unbound since 2026-12-15: was the station menu's backstory talk)
RRKY_EJECT      equ 12h         ; E   the hold: eject the stack (then Y)
RRKY_LIVERY     equ 26h         ; L   SETUP's enemy row: the livery
RRKY_LOG        equ 26h         ; L   a run's MISSIONS log (24.13; L again: back)
RRKY_ENGAGE     equ 24h         ; J   the system map: engage the choice
RRKY_YES        equ 15h         ; Y   a question's YES (Enter too; N, Esc: no)
RRKY_BACK       equ 30h         ; B   the station menu: ASK AROUND / the BACK ROOM
                                ;     (28.11.11; the lo panel's 14 lines are full)
RRKY_HIDE       equ RRKY_HELP_2 ; H   the hold, a PRIESTHOLE fitted: the swap
                                ;     with the hidden cell (28.11.10)

%endif
