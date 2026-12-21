; =============================================================================
; os8088 - apps/midirack/mrdef.inc
;
; What is OPEN (MRO_*) and the real-time outputs' two numbers. MIDIRack's and
; Music Wire's (SPEC.md 147.12): the sequencer, the clock and the pass read them.
; =============================================================================

MRO_NONE    equ 0                   ; [mr_out]: what is OPEN
MRO_FM      equ 1
MRO_SB      equ 2
MRO_SPK     equ 3                   ; the synth, in a bracket
MRO_TONE    equ 4                   ; one square wave, on the desktop
MRO_MIDI    equ 5                   ; the song's events, to an MPU-401
MRO_WT      equ 6                   ; the bank's samples, mixed for the card
MRO_LPT     equ 7                   ; the synth, in a bracket, to a Covox

MRW_URATE   equ 18643               ; FM / tone units a second: PIT / 64
MRW_TAIL    equ 18                  ; ticks a finished song rings on (~1 s)
