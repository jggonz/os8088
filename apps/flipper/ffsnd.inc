; =============================================================================
; os8088 - apps/flipper/ffsnd.inc - FLOPPY FLIPPER's sound: the music and the
; effect channel (docs/plans/floppy-flipper/music/MUSIC.md)
;
; PORTED, not written (docs/plans/completed/FLOPPY-FLIPPER-REUSE.md section 8). Every
; routine here is Bounce Bonanza's apps/bonanza/bzsound.inc (branch
; bounce-bonanza, its contract, section 148.20) under the fs_ prefix, instruction for
; instruction where this header does not say CHANGED. The songs and the bank
; are tools/ffmusic.py's parts (EHSND.BIN, EHM<n>.BIN), Bonanza's formats;
; that tool's Seq and Chip classes are this file in Python, step for step and
; register for register, and tests/ffprobe/ffp4.py holds the guest to them.
;
; ONE SCORE, TWO RENDERERS, ONE CLOCK. The clock is Bonanza's SUB-TICK, 54.6 Hz
; (FS_SUB = 21,845 PIT counts), so its tempos and macros carry over. The ARMS:
; the AdLib - SOUND.DRV's whole chip claimed (SND_FM_CLAIM) and at most ONE
; SNDV_OPLW batch a frame of only the registers the voices that changed need,
; capped at FS_FMCAP - or the speaker, OSAPI_SND_TONE, ONE voice folded from
; the effect, a drum's blip, the lead and the bass, sent only when its pitch
; or its note changes. Channel 2 and the OPL ports are never touched here
; (SPEC.md 53.7). A NOTE IS TWO STAMPS: the sub-tick it was keyed and the one
; its key goes up; a sub-tick does nothing for a held note unless its pitch
; moves.
;
; THE CHANNELS, which is all there are:
;   the song    lead (1 voice), bass (1), chord (up to 3 notes), drums (1)
;   the AdLib   lead 0, bass 1, chord 2 - 4, drums 5 (kick, toms) and 6 (an
;               `alt` instrument: the noise), THE EFFECT 7; 8 is the OS's
;               tone voice and no claim covers it
;   the speaker ONE voice: the effect, else a drum's blip, else the lead, else
;               (a song marked `spkbass`) the bass in the lead's rests; the
;               chord channel is never played there
;
; ENTRY POINTS, all near, DS = the including segment (the spine's), each
; preserving every register but the flags:
;   fs_open     AX = the sound part's segment (EHSND.BIN at offset 0; 0 none).
;               Call it INSIDE the bracket. [fs_mode] (FS_M_AUTO, _SPK, _FX,
;               _OFF) picks the arm; [fs_arm] says which opened (FS_A_*)
;   fs_song     DX = a song part's segment (EHM<n>.BIN at offset 0): from its
;               top.  DX = 0 stops the music
;   fs_stop     the music's keys up; the effect channel goes on
;   fs_vol      AL = the music's volume, 0 - 15 (15 as written; the AdLib's
;               alone - the speaker has no level)
;   fs_sfx      AL = an effect (ffsndgen.inc's FSX_*), AH = its priority (0:
;               the effect's own), DX = its strength (0: as written). It
;               plays unless the channel holds one of a HIGHER priority
;   fs_frame    DX:AX = PIT counts (838 ns) since the last call: the frame's
;               period, which the engine already has (ffe_per). Steps one
;               sub-tick for every FS_SUB counts and sends the arm's output
;               ONCE. Once a displayed frame
;   fs_close    silence, and the chip given back. Every way out
; ADDED for the modes' cut-ins and the stings (INTERFACE.md; none of the
; above changed):
;   fs_cut      DX = a song's segment, AL = FSC_ flags: to that song from its
;               top - at the NEXT BAR (FSC_BAR: when the pattern playing
;               ends; every song here is a bar a pattern) or at once (0).
;               FSC_HOLD keeps the song being left, and the bar it would
;               have played next, for fs_back
;   fs_back     AL = FSC_ flags: back to the held song WHERE IT LEFT OFF (the
;               bar after the one it was cut in) or, FSC_TOP, from its top;
;               at the next bar (FSC_BAR) or at once
;   fs_sting    DX = a song's segment: that song ONCE, at once; at its end
;               the song it interrupted resumes at its next bar - or the
;               song an fs_cut or fs_back has named since (so "sting, then
;               the mode's music" is fs_sting and fs_cut, in that order)
; ADDED for the game's pause (INTERFACE.md):
;   fs_pause    silence at once and everything frozen where it is: the
;               speaker off, every AdLib key up (one batch of at most 8
;               registers). While paused fs_frame does nothing - it may be
;               called, and the time is not owed afterwards - and fs_sfx is
;               dropped; fs_song, fs_cut, fs_back, fs_sting and fs_vol are
;               taken and are heard from fs_resume. Twice is once
;   fs_resume   on from where it stopped: the same row, the same sub-tick,
;               a cut still waiting for its bar, an effect where it was.
;               On the speaker the tone that was sounding sounds again. On
;               the AdLib a SUSTAINED note (organ, bass, an alarm) is keyed
;               again and a STRUCK one (drums, stabs, a bumper's ding) is
;               not: it rang when it was struck, and striking it again at
;               the resume would be a hit that never happened
; ADDED for a table whose tune is dressed by what the player has (640K;
; k640/music/KMUSIC.md, whose KSeq is the model; a bank and a song without them
; play as before):
;   [fs_fit]    a byte, 0 to 3, the includer's to write at any time: a sound part
;               of version 3 has a table of four FITTINGS - what becomes of the
;               lead's instrument, the bass's, the chords', and which channels
;               play - and a song may have four order tables (flag bit 2). It is
;               read as a pattern's phrases are loaded, so it is heard from the
;               next bar line; it is not a cut
;   fs_hang     DX = sub-ticks: the song stands that long, its lead held at the
;               pitch it has (struck again if it was between notes); effects play
;   fs_after    AL = an effect to play when the channel is next idle: one waits,
;               the last asked for
; The includer defines FSVAR (name, bytes) and places FS_VARS in its bss, and
; includes drivers/sound/sndpkg.inc first.
;
; EACH ROUTINE'S ANCESTOR (bzsound.inc, line), and what changed:
;   fs_open     bzs_open :413      CHANGED: takes the part's segment and
;                                  starts no song (fs_song does)
;   fs_close    bzs_close :489
;   fs_frame    bzs_frame :519     CHANGED: the clock. Bonanza's bracket ran
;                                  FASTTICK and counted sub-ticks (bz_subs);
;                                  Flipper's is plain (FLIPPER-SPEC 8.5), so
;                                  the frame's PIT counts are accumulated and
;                                  a sub-tick stepped for every 21,845. No
;                                  event counters (bzs_events): the rules call
;                                  fs_sfx
;   fs_sfx,     bzs_trig :816      CHANGED: an effect by its number, with a
;   fs_trig                        priority the caller may give; no material x
;                                  event map; ONE slot (Bonanza's bzs_nfx was
;                                  always 1 and its second slot never used)
;   fs_song,    bzs_rstart :893    (bzs_gfetch/bzs_csong found the song in a
;   fs_stop,                       course part; here the caller hands the
;   fs_rstart                      segment over)
;   fs_ptab     bzs_ptab :300
;   fs_run, fs_steps  :969, :977   fs_pattern :1003   fs_mtick :1056
;   fs_offs :1134   fs_read :1164   fs_key :1217
;   fs_kv       bzs_kv :1261       CHANGED: +5 instructions - an instrument
;                                  marked `spkonly` (FSN_SPKMAC) moves its
;                                  pitch on the speaker alone
;   fs_vpitch :1339   fs_clamp :1378   fs_fxtick, fs_fx1 :1391 (one slot)
;   fs_rand :1500   fs_output :1515   fs_spk :1532   fs_hz :1638
;   fs_tab :1666   fs_fnum :1702   fs_fm :1738   fs_patch :1981
;   fs_fmv      bzs_fmv :1806      CHANGED: +4 instructions - the music's
;                                  volume (fs_vol) taken off a music voice's
;   fs_vol      NEW, no ancestor
;   fs_cut, fs_back, fs_sting, fs_nxord, fs_ctx   NEW, no ancestor: they set
;               up fs_rstart, which now starts at an order row (fs_ord0), and
;               fs_mtick's bar line, which now ends a sting and takes a cut
;               that waited (+12 instructions on the bar's sub-tick, 2 tests)
;   fs_pause, fs_resume   NEW, no ancestor; fs_frame and fs_sfx test fs_paus
;               (+2 instructions each), fs_fmv's effect tests fs_fxmute (+2)
;   fs_trig     also: the effect's number is looked up in the part's ARM MAP
;               (where Bonanza's event map was) - the record the AdLib plays
;               or the one the speaker plays (+3 instructions)
;
; WHAT IT COSTS, MEASURED (tests/ffprobe/ffp4.py: fs_frame to ..@fs_t_end by
; breakpoints, guest cycles, MartyPC's 4.77 MHz 5150s, one whole pass of each
; of the four songs; the range is over the songs).  Bonanza's figures are a
; frame of ITS bracket, one refresh (59.9 a second on the CGA) holding 0.9
; sub-ticks: speaker 3,319 clk mean / 13,446 worst, AdLib 6,433 / 29,909 (its
; contract, section 148.20.7).  A Flipper frame is TWO refreshes and holds 1.6 to 2.1
; sub-ticks, so one call here does about twice a Bonanza frame's sequencing:
;
;   a call a...            sub-ticks  SPEAKER mean / p95 / worst      ADLIB mean / p95 / worst
;   frame, VGA (35 a s)       1.56    3.8-4.6k / 10.8-13.0k / 17.6k   6.2-8.0k / 19.7-23.1k / 32.1k
;   frame, CGA (30)           1.82    4.3-5.1k / 11.3-13.2k / 17.7k   7.1-9.2k / 21.0-23.4k / 32.2k
;   frame, Hercules (25)      2.15    4.8-5.8k / 11.7-13.3k / 17.7k   8.1-10.6k / 21.7-24.1k / 32.8k
;   refresh, VGA (70)         0.78    2.4-2.8k / 6.8-10.6k / 15.8k    3.5-4.4k / 14.7-20.8k / 29.2k
;   Bonanza, a refresh (60)   0.91    3.3k     /    -       / 13.4k   6.4k     /    -       / 29.9k
;
; By the SECOND, which is what the game pays: the speaker 2.6 - 3.4% of the
; machine and the AdLib 4.3 - 5.8% at a call a frame (3.5 - 4.1% and 5.1 -
; 6.5% at a call a refresh), against Bonanza's 4.2% and 8.1%.  HELD TO IT:
; like for like (the 70 row, a call a refresh) the means are under Bonanza's
; on both arms and the AdLib's worst is at it; the SPEAKER'S WORST is 15.8k
; against 13.4k - a downbeat of these songs keys more than FIRST's did.  (A
; worst frame is one the 18.2 Hz tick also landed in; it moves by a thousand
; clocks or so between two runs of one song.)  A
; call a frame is over Bonanza's per-call mean on the speaker by 15 - 75%,
; which is the frame being two refreshes and nothing else.  The AdLib's worst
; frame is the driver: a full batch of 8 registers measures 12.7 - 14.6k of
; it (SOUND.DRV's write delays), a batch 5.4 - 6.3k on average.
; WITH THE EFFECTS AND THE SWITCHES (the second round: 45 s of Gravity Well
; under a recorded stretch of play - 48 effects, a mode's stings and its
; cut-in - a call a frame at 35): AdLib mean 6,658 / 95% 21,690 / worst
; 28,650 clk; speaker 3,894 / 11,579 / 17,310.  At twice that rate of events:
; AdLib 7,250 / 22,002 / 32,226, speaker 4,060 / 11,560 / 17,310.  The
; effects alone: AdLib 2,558 mean, 17,706 worst; speaker 1,582 and 7,629.
; So the worst call is the same with effects as without: about 32k on the
; AdLib (two sub-ticks of a bar's first row, about 20k, and the capped
; batch) and 17k on the speaker.  An effect's registers go into the same
; batch of 8, first.
; The image: 3,517 bytes of code (2,736 before the switches and the arm map,
; 3,230 before the pause; Bonanza's module with its events, 3.5KB), 352
; bytes of bss (FS_VARS).
; =============================================================================

FS_SUB      equ 21845           ; a sub-tick, PIT counts: 54.6 Hz (Bonanza's BZ_SUB)
FS_FMCAP    equ 8               ; OPL registers a frame, at most
FS_FMBUF    equ FS_FMCAP        ; ...the batch: a patch is written a cap's
                                ; worth a frame (FSV_HPPOS), so nothing passes it
%if FS_FMCAP < 4
 %error "FS_FMCAP must hold one voice's note: four registers"
%endif
FS_MAXT     equ 8               ; sub-ticks a call steps, at most (the rest of
                                ; a long stall is dropped, not chased)
FS_PRI      equ 40h             ; the tone priority: the package default

FS_M_AUTO   equ 0               ; [fs_mode]: the AdLib where there is one
FS_M_SPK    equ 1               ; the speaker (or the driver's tone voice)
FS_M_FX     equ 2               ; effects only: fs_song plays nothing
FS_M_OFF    equ 3
FSC_BAR     equ 1               ; fs_cut, fs_back: at the next bar, not at once
FSC_HOLD    equ 2               ; fs_cut: keep the song being left for fs_back
FSC_TOP     equ 4               ; fs_back: from the held song's top
FS_A_NONE   equ 0               ; [fs_arm]
FS_A_SPK    equ 1
FS_A_FM     equ 2

; the sound part's header (Bonanza's contract, section 148.20.3)
FSP_VER     equ 2               ; byte: 3, a bank with FITTINGS behind its header
FSP_HZT     equ 4
FSP_OPT     equ 6
FSP_INS     equ 8
FSP_FXT     equ 10
FSP_EMAP    equ 12              ; THE ARM MAP (where Bonanza's event map was):
                                ; two bytes an effect, the record the AdLib
                                ; plays and the record the speaker plays
FSP_MAC     equ 14
FSP_FIT     equ 16              ; four bytes a fitting: what is added to the lead's
                                ; instrument (bit 7: that one always), the bass's,
                                ; the chords', and the channels that play, a bit each
FSP_FAM     equ 9               ; ...the instruments of the lead that it is added to
; an instrument record
FSN_CAR20   equ 5
FSN_CAR40   equ 6
FSN_MAC     equ 11              ; byte: from the macro pool, 0FFh none
FSN_PID     equ 12              ; the patch's id: instruments that share one
FSN_VDL     equ 13
FSN_VDP     equ 14              ; bits 0 - 3 the vibrato's depth, bit 4
FSN_RING    equ 10h             ; `ring`: its macro LOOPS (fs_spk, `spkring`)
FSN_SPKMAC  equ 20h             ; bit 5, NEW: `spkonly`, the macro is the speaker's
FSN_SPK     equ 15              ; bits 0 - 6 a drum's blip, bit 7 `alt`: the
                                ; AdLib's second drum channel (6)
; the song part's header
FSM_GLEN    equ 3               ; ...then the groove (4), the rows, the order's
FSM_OORD    equ 12              ; length, the loop row and the flags, copied
FSM_OPH     equ 14              ; whole into fs_glen..fs_flags
FSM_OSH     equ 16
FSM_INST    equ 18
FSM_FITTED  equ 4               ; fs_flags: four order tables, a fitting's each

; a CHANNEL's record (fs_ch, four of them)
FSC_PTR     equ 0               ; word: the next event, 0 silent this pattern
FSC_WAIT    equ 2               ; rows to the next read, 255 none this pattern
FSC_INST    equ 3
FSC_VOL     equ 4
FSC_SHAPE   equ 5
FSC_SLUR    equ 6
FSC_SIZE    equ 8
; a VOICE's record (fs_v, eight: 0 - 5 the music's; 6 and 7 hold only the
; chip's shadows of channels 6 and 7).  A note is two STAMPS in song
; sub-ticks (fs_nsub), not two counters: nothing is done for it between its
; key and its key-off unless its pitch moves (FSV_DYN).
FSV_ON      equ 0
FSV_RETRIG  equ 1
FSV_NOTE    equ 2
FSV_INST    equ 3
FSV_VOL     equ 4
FSV_MPOS    equ 5
FSV_T0      equ 6               ; word: the sub-tick it was keyed
FSV_END     equ 8               ; word: the sub-tick its key goes up
FSV_PITCH   equ 10              ; word
FSV_HPITCH  equ 12              ; word: THE CHIP'S (what was last written):
FSV_HTL     equ 14              ;   its pitch (0FFFFh unknown), the carrier's
FSV_HA0     equ 15              ;   40h, A0h, B0h and the instrument whose
FSV_HB0     equ 16              ;   patch it holds (0FFh none)
FSV_HINST   equ 17
FSV_KEYS    equ 18              ; notes keyed, a byte: the speaker's re-send
FSV_SPARE   equ 19              ; (free)
FSV_IREC    equ 20              ; word: its instrument's record, set when keyed
FSV_DYN     equ 22              ; 1: its pitch moves (a macro): worked out
                                ; every sub-tick
FSV_BIT     equ 23              ; 1 << the voice (fs_dynm, fs_dirty)
FSV_HPPID   equ 24              ; the CHANNEL's patch being written, a frame's
FSV_HPPOS   equ 25              ; registers at a time: its id, the next one
FSV_SIZE    equ 26
; THE EFFECT's slot (fs_fx)
FSF_PTR     equ 0               ; word: the next segment, 0 idle
FSF_LEFT    equ 2
FSF_PITCH   equ 3               ; word
FSF_SLIDE   equ 5               ; word
FSF_VOL     equ 7               ; 4.4
FSF_DECAY   equ 8
FSF_JIT     equ 9
FSF_TRANS   equ 10
FSF_BOOST   equ 11
FSF_PRIO    equ 12
FSF_INST    equ 13
FSF_RETRIG  equ 14
FSF_OUT     equ 15              ; word: this sub-tick's pitch, 0 silent
FSF_SEQ     equ 17              ; word: when it started
FSF_REST    equ 19
FSF_SEGN    equ 20              ; segments begun, a byte: the speaker's re-send
FSF_SVOL    equ 21              ; the segment's own volume: the AdLib's level
FSF_SIZE    equ 22

%macro FS_VARS 0
FSVAR fs_mode,1                 ; the player's choice: FS_M_* (the includer's to set)
FSVAR fs_arm,1                  ; the arm open now: FS_A_*
FSVAR fs_live,1                 ; 1: a song is playing
FSVAR fs_matt,1                 ; the music's volume, as steps taken OFF (15 - fs_vol's AL)
FSVAR fs_pseg,2                 ; the sound part's segment, 0 none
FSVAR fs_mseg,2                 ; the song's segment, 0 none
FSVAR fs_acc,2                  ; PIT counts not yet stepped (under FS_SUB)
FSVAR fs_hzt,2                  ; the sound part's tables (its header, copied)
FSVAR fs_opt,2
FSVAR fs_ins,2
FSVAR fs_fxt,2
FSVAR fs_emap,2
FSVAR fs_mac,2                  ; ...the macro pool
FSVAR fs_glen,1                 ; THE SONG: its header +3 .. +11, copied whole
FSVAR fs_groove,4
FSVAR fs_rows,1
FSVAR fs_olen,1
FSVAR fs_loop,1
FSVAR fs_flags,1
FSVAR fs_ooff,2                 ; ...+12 .. +17
FSVAR fs_poff,2
FSVAR fs_soff,2
FSVAR fs_ord,1                  ; the order row playing
FSVAR fs_row,1                  ; rows begun in this pattern
FSVAR fs_gi,1                   ; the groove's step
FSVAR fs_rtick,1                ; sub-ticks left in the row
FSVAR fs_start,1                ; 0 until the first pattern is loaded
FSVAR fs_nsub,2                 ; the song's sub-ticks since its top: NOW
FSVAR fs_next,2                 ; the next sub-tick a key goes up
FSVAR fs_dynm,1                 ; the voices whose pitch moves (FSV_BIT)
FSVAR fs_dirty,1                ; the voices the AdLib has not caught up with
FSVAR fs_ch,4 * FSC_SIZE
FSVAR fs_v,8 * FSV_SIZE
FSVAR fs_fx,FSF_SIZE
FSVAR fs_lfsr,2
FSVAR fs_fxseq,2
FSVAR fs_shz,2                  ; the speaker's last tone, Hz (0 off)
FSVAR fs_stok,2                 ; ...and what sounded it: a source and its note
FSVAR fs_spit,2                 ; ...and its pitch word (0 off): the compare
FSVAR fs_fmn,2                  ; the batch's registers
FSVAR fs_fmb,2 * FS_FMBUF
FSVAR fs_stg,1                  ; 1: the song playing is a STING (fs_sting)
FSVAR fs_nfl,1                  ; a cut waiting for the bar: 80h | its FSC_ flags
FSVAR fs_ord0,1                 ; the order row fs_rstart starts at
FSVAR fs_cord,1                 ; the CONTEXT (what a sting interrupted): its order row...
FSVAR fs_hord,1                 ; the HELD song's (fs_back's)
FSVAR fs_nord,1                 ; the waiting cut's
FSVAR fs_cseg,2                 ; ...and their segments
FSVAR fs_hseg,2
FSVAR fs_nseg,2
FSVAR fs_fit,1                  ; THE FITTING a bank that has them plays in, 0 - 3 (the
                                ; includer's to write at any time: heard at the bar)
FSVAR fs_fitn,1                 ; ...this bar's
FSVAR fs_fits,2                 ; the four's table in the sound part, 0: it has none
FSVAR fs_hung,2                 ; fs_hang: sub-ticks the song still stands
FSVAR fs_hungf,1                ; ...and 1: its lead was put down for it
FSVAR fs_late,1                 ; an effect that waits for the channel, + 1 (fs_after)
FSVAR fs_paus,1                 ; 1: paused (fs_pause .. fs_resume)
FSVAR fs_fxmute,1               ; 1: the effect running was STRUCK before a pause:
                                ; the AdLib does not key it again (fs_resume)
%if fs_nfl != fs_stg + 1
 %error "fs_song clears fs_stg and fs_nfl as one word"
%endif
%if fs_fxmute != fs_paus + 1
 %error "fs_open clears fs_paus and fs_fxmute as one word"
%endif
%if fs_dirty != fs_dynm + 1
 %error "fs_kv moves fs_dynm and fs_dirty as one word"
%endif
%if fs_groove != fs_glen + 1 || fs_rows != fs_glen + 5 || fs_flags != fs_glen + 8 || fs_ooff != fs_glen + 9 || fs_soff != fs_glen + 13
 %error "fs_rstart copies the song's header +3 .. +17 onto fs_glen whole"
%endif
%endmacro

; -----------------------------------------------------------------------------
; THE BRACKET: open, the song, a frame, close
; -----------------------------------------------------------------------------

; fs_open - an arm, from OSAPI_SND_CAPS and the player's choice [fs_mode]
; (bzs_open): the AdLib where SND_CAP_FM is published AND the tone route is
; not the Control Panel's speaker (BL = 0), SOUND.DRV answers and the claim
; succeeds; else the speaker.  AX = the sound part's segment (0: no sound).
; No song plays until fs_song.  Preserves all.
fs_open:
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov [fs_pseg], ax
    xor bx, bx
    mov [fs_arm], bl            ; FS_A_NONE
    mov [fs_mseg], bx
    mov [fs_acc], bx
    mov [fs_paus], bx           ; (fs_paus, fs_fxmute: not paused)
    mov [fs_stg], bx            ; (fs_stg, fs_nfl: no sting, no cut waiting)
    mov [fs_ord0], bl
    mov [fs_cseg], bx
    mov [fs_hseg], bx
    mov [fs_hung], bx
    mov [fs_late], bl
    mov [fs_fits], bx
    or ax, ax
    jz .out
    call fs_ptab
    mov al, [fs_mode]
    cmp al, FS_M_OFF
    je .out
    cmp al, FS_M_SPK
    je .spk
    call OSAPI_SND_CAPS
    test ax, SND_CAP_FM
    jz .spk
    or bl, bl
    jz .spk
    mov bh, DRVC_SOUND          ; ASK IT FIRST (SPEC.md 20.11.1)
    mov bl, SNDV_IDENT
    call OSAPI_DRV_CALL
    jc .spk
    cmp ax, SND_SIG
    jne .spk
    mov al, SND_FM_CLAIM
    xor cl, cl                  ; OPL2 mode
    call OSAPI_SND_FM
    jc .spk
    mov byte [fs_arm], FS_A_FM
    mov di, fs_v                ; the chip's shadows: nothing known
    mov cx, 8
.h:
    mov word [di + FSV_HPITCH], 0FFFFh
    mov word [di + FSV_HTL], 0FFFFh ; FSV_HTL and FSV_HA0
    mov byte [di + FSV_HPPID], 0FFh
    mov byte [di + FSV_HB0], 0
    mov byte [di + FSV_HINST], 0FFh
    add di, FSV_SIZE
    loop .h
    jmp short .fx
.spk:
    mov byte [fs_arm], FS_A_SPK
    mov word [fs_shz], 0
    mov word [fs_spit], 0
.fx:
    mov di, fs_v                ; each voice's bit
    mov al, 1
.bt:
    mov [di + FSV_BIT], al
    add di, FSV_SIZE
    shl al, 1
    jnc .bt
    mov byte [fs_dirty], 0FFh   ; the chip: nothing known
    mov byte [fs_dynm], 0
    mov word [fs_fmn], 0
    mov word [fs_fx + FSF_PTR], 0
    mov word [fs_lfsr], 0ACE1h
    call fs_rstart              ; (no song yet: the voices cleared)
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
    ret

; fs_song - the song at segment DX from its top; DX = 0, or fs_stop: the music
; stops (its keys go up at the next fs_frame) and the effect channel goes on.
; Under FS_M_FX a song is taken and not played.  Preserves all.
fs_stop:
    push dx
    xor dx, dx
    call fs_song
    pop dx
    ret
fs_song:
    mov [fs_mseg], dx
    mov word [fs_stg], 0        ; (it ends a sting and forgets a waiting cut;
    mov byte [fs_ord0], 0       ; the held song is kept), and a hang
    mov word [fs_hung], 0
    cmp byte [fs_arm], FS_A_NONE
    je .r
    call fs_rstart
.r:
    ret

; -----------------------------------------------------------------------------
; fs_hang, fs_after (the header).  Each preserves all
; -----------------------------------------------------------------------------
fs_hang:
    cmp byte [fs_live], 0
    je .r
    cmp byte [fs_stg], 0
    jne .r
    mov [fs_hung], dx
    cmp byte [fs_v + FSV_ON], 0
    jne .r
    cmp byte [fs_v + FSV_NOTE], 0
    je .r
    push ax
    mov word [fs_v + FSV_ON], 0101h ; FSV_ON and FSV_RETRIG
    inc byte [fs_v + FSV_KEYS]
    mov ah, [fs_v + FSV_NOTE]
    xor al, al
    mov [fs_v + FSV_PITCH], ax
    or byte [fs_dirty], 1
    mov byte [fs_hungf], 1
    pop ax
.r:
    ret
fs_after:
    push ax
    inc ax
    mov [fs_late], al
    pop ax
    ret

; -----------------------------------------------------------------------------
; THE SWITCHES (NEW): fs_cut, fs_back, fs_sting.  Three songs are remembered
; besides the one playing: the CONTEXT (what a sting interrupted, and the
; order row it resumes at), the HELD song (what fs_cut's FSC_HOLD kept, for
; fs_back) and a cut WAITING for the bar.  A pattern is a bar in every song
; of this game, so "the next bar" is the end of the pattern playing
; (fs_mtick); "where it left off" is the bar after the one it was left in.
; Each preserves all.  Nothing with no arm open.
; -----------------------------------------------------------------------------

; fs_nxord - AL = the order row the playing song would play next (0 with no
; song playing).  Clobbers AX.
fs_nxord:
    xor al, al
    cmp byte [fs_live], 0
    je .r
    mov al, [fs_ord]
    inc ax
    cmp al, [fs_olen]
    jb .r
    mov al, [fs_loop]
.r:
    ret

; fs_cut - to the song at segment DX (0: silence) from its top; AL = FSC_BAR
; at the next bar, else at once; FSC_HOLD keeps the song being left for
; fs_back.  While a sting plays the cut is to what follows the sting.
fs_cut:
    cmp byte [fs_arm], FS_A_NONE
    je .q
    push ax
    push bx
    mov bl, al                  ; BL = the flags
    cmp byte [fs_stg], 0
    je .play
    test bl, FSC_HOLD           ; a sting is playing: the context is what is
    jz .s1                      ; left, and what is cut to
    mov ax, [fs_cseg]
    mov [fs_hseg], ax
    mov al, [fs_cord]
    mov [fs_hord], al
.s1:
    mov [fs_cseg], dx
    mov byte [fs_cord], 0
    jmp short fs_ctx
.play:
    test bl, FSC_BAR
    jz .now
    cmp byte [fs_live], 0
    je .now
    mov [fs_nseg], dx           ; at the bar: it waits (fs_mtick takes it)
    mov byte [fs_nord], 0
    or bl, 80h
    mov [fs_nfl], bl
    jmp short .out
.now:
    test bl, FSC_HOLD
    jz .n1
    call fs_nxord
    mov [fs_hord], al
    mov ax, [fs_mseg]
    mov [fs_hseg], ax
.n1:
    mov [fs_mseg], dx
    mov byte [fs_nfl], 0
    mov byte [fs_ord0], 0
    call fs_rstart
.out:
    pop bx
    pop ax
.q:
    ret

; fs_ctx - fs_cut's and fs_back's tail while a sting plays (AX and BX pushed,
; BL = the flags): at the bar the new context waits for the sting's end; at
; once, the sting ends here and the context plays.
fs_ctx:
    test bl, FSC_BAR
    jnz .out
    mov byte [fs_stg], 0
    mov ax, [fs_cseg]
    mov [fs_mseg], ax
    mov al, [fs_cord]
    mov [fs_ord0], al
    call fs_rstart
.out:
    pop bx
    pop ax
    ret

; fs_back - back to the held song: where it left off or (FSC_TOP) from its
; top; at the next bar (FSC_BAR) or at once.  AL = the flags.
fs_back:
    cmp byte [fs_arm], FS_A_NONE
    je .q
    push ax
    push bx
    mov bl, al
    mov bh, [fs_hord]           ; BH = the order row to start at
    test bl, FSC_TOP
    jz .o
    xor bh, bh
.o:
    mov ax, [fs_hseg]
    cmp byte [fs_stg], 0
    je .play
    mov [fs_cseg], ax           ; a sting is playing: the held song follows it
    mov [fs_cord], bh
    jmp short fs_ctx
.play:
    test bl, FSC_BAR
    jz .now
    cmp byte [fs_live], 0
    je .now
    mov [fs_nseg], ax
    mov [fs_nord], bh
    mov byte [fs_nfl], 80h | FSC_BAR
    jmp short .out
.now:
    mov [fs_mseg], ax
    mov byte [fs_nfl], 0
    mov [fs_ord0], bh
    call fs_rstart
.out:
    pop bx
    pop ax
.q:
    ret

; fs_sting - the song at segment DX ONCE, at once: when its order ends, the
; song it interrupted resumes at its next bar (the context), or the song a
; cut or a back has named since.  A cut that was waiting for the bar becomes
; the context.  A sting over a sting replaces it.
fs_sting:
    cmp byte [fs_arm], FS_A_NONE
    je .q
    push ax
    cmp byte [fs_stg], 0
    jne .go
    call fs_nxord               ; AL = the playing song's next bar
    test byte [fs_nfl], 80h
    jz .ctx
    test byte [fs_nfl], FSC_HOLD ; a cut was waiting: it is what follows, and
    jz .p1                      ; its hold is taken now
    mov [fs_hord], al
    mov ax, [fs_mseg]
    mov [fs_hseg], ax
.p1:
    mov byte [fs_nfl], 0
    mov ax, [fs_nseg]
    mov [fs_cseg], ax
    mov al, [fs_nord]
    mov [fs_cord], al
    jmp short .go
.ctx:
    mov [fs_cord], al
    mov ax, [fs_mseg]
    mov [fs_cseg], ax
.go:
    mov byte [fs_stg], 1
    mov [fs_mseg], dx
    mov byte [fs_ord0], 0
    call fs_rstart
    pop ax
.q:
    ret

; -----------------------------------------------------------------------------
; THE PAUSE (NEW): fs_pause, fs_resume.  Nothing of the sequencer is touched:
; fs_frame simply does nothing while fs_paus is set, so the song's clock, the
; rows, the notes' stamps, a sting, a cut waiting for its bar and the effect
; are all exactly where they were, and the PIT counts of the pause are never
; added (no catching up).  Each preserves all.
; -----------------------------------------------------------------------------

; fs_pause - silence at once.  The speaker: the tone off, and the fold made to
; forget it (so fs_resume's first frame sends the tone that should sound).
; The AdLib: every channel whose key is down keyed up, in one batch of at
; most 8 registers sent here - a note ends by its own release, which is no
; click and no hanging note, but is a FADE and not a cut: MEASURED on
; Gravity Well, 10 dB down 0.2 s after the call, 20 dB at 0.37 s, 40 dB at
; 0.72 s (the organ lead's release rate, 5; the rest is gone sooner).
fs_pause:
    cmp byte [fs_arm], FS_A_NONE
    je .q
    cmp byte [fs_paus], 0
    jne .q
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    mov byte [fs_paus], 1
    cmp byte [fs_arm], FS_A_FM
    je .fm
    xor ax, ax
    mov [fs_spit], ax
    mov [fs_shz], ax
    xor cx, cx
    mov dl, FS_PRI
    call OSAPI_SND_TONE
    jmp short .out
.fm:
    mov si, fs_v
    mov di, fs_fmb
    mov al, 0B0h                ; AL = B0h + the channel
.c:
    test byte [si + FSV_HB0], 20h
    jz .n
    and byte [si + FSV_HB0], 0DFh
    mov ah, [si + FSV_HB0]
    mov [di], ax
    inc di
    inc di
.n:
    add si, FSV_SIZE
    inc al
    cmp al, 0B8h
    jb .c
    mov cx, di
    sub cx, fs_fmb
    shr cx, 1
    jcxz .out
    push ds
    pop es
    mov si, fs_fmb
    mov bh, DRVC_SOUND
    mov bl, SNDV_OPLW
    call OSAPI_DRV_CALL
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.q:
    ret

; fs_resume - on from where it stopped.  The speaker needs nothing: its next
; frame finds no tone remembered and sends the one that should sound.  The
; AdLib: a voice that is on with a SUSTAINED instrument (its carrier's EGT
; bit) is left for the chip to key again; one with a STRUCK instrument is
; not struck again - its channel's shadow is given its key back, so nothing
; is written until its next note - and a struck EFFECT runs out unheard
; (fs_fxmute; a sustained one, an alarm, sounds on by itself).
fs_resume:
    cmp byte [fs_paus], 0
    je .q
    mov byte [fs_paus], 0
    cmp byte [fs_arm], FS_A_FM
    jne .q
    cmp word [fs_pseg], 0
    je .q
    push ax
    push bx
    push cx
    push si
    push di
    push es
    mov es, [fs_pseg]
    mov di, fs_v
    mov cx, 6
.v:
    cmp byte [di + FSV_ON], 0
    je .n
    mov si, [di + FSV_IREC]
    test byte [es:si + FSN_CAR20], 20h
    jz .perc
    mov al, [di + FSV_BIT]      ; sustained: keyed again at the next frame
    or [fs_dirty], al
    jmp short .n
.perc:
    mov bx, di                  ; struck: its channel (an `alt` drum's is 6)
    cmp cx, 1                   ; (CX = 1: the drum voice, the last)
    jne .p1
    test byte [es:si + FSN_SPK], 80h
    jz .p1
    add bx, FSV_SIZE
.p1:
    or byte [bx + FSV_HB0], 20h
.n:
    add di, FSV_SIZE
    loop .v
    mov bx, fs_fx
    cmp word [bx + FSF_PTR], 0
    je .out
    mov al, [bx + FSF_INST]
    xor ah, ah
    mov cl, 4
    shl ax, cl
    add ax, [fs_ins]
    mov si, ax
    test byte [es:si + FSN_CAR20], 20h
    jnz .out
    mov byte [fs_fxmute], 1
.out:
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
.q:
    ret

; fs_vol - the music's volume AL, 0 - 15 (15: as written).  On the AdLib each
; step under 15 is a step off every music voice's own volume (1.5 dB), down
; to its 0; the effect keeps its level.  The speaker has no level.
; Preserves all.
fs_vol:
    push ax
    cmp al, 15
    jbe .v
    mov al, 15
.v:
    sub al, 15
    neg al
    mov [fs_matt], al
    or byte [fs_dirty], 3Fh     ; the voices sounding now take it too
    pop ax
    ret

; fs_close - silence, and the chip given back (bzs_close).  Every way out.
; Preserves all.
fs_close:
    push ax
    push cx
    push dx
    mov al, [fs_arm]
    mov byte [fs_arm], FS_A_NONE
    mov byte [fs_live], 0
    mov byte [fs_paus], 0       ; (a close while paused is a close)
    cmp al, FS_A_FM
    jne .spk
    mov al, 3                   ; every voice off, the default patches, the
    call OSAPI_SND_FM           ; claim given back
    jmp short .out
.spk:
    cmp al, FS_A_SPK
    jne .out
    xor ax, ax
    xor cx, cx
    mov dl, FS_PRI
    call OSAPI_SND_TONE
.out:
    pop dx
    pop cx
    pop ax
    ret

; fs_frame - once a displayed frame: DX:AX PIT counts have passed since the
; last call (the frame's period).  They join [fs_acc]; a sub-tick is stepped
; for every FS_SUB in it (at most FS_MAXT: the rest of a long stall is
; dropped, not chased), then the arm's output is sent ONCE.  Preserves all.
; (tests/ffprobe/ffp4.py prices a frame's sound from here to ..@fs_t_end.)
fs_frame:
    cmp byte [fs_arm], FS_A_NONE
    je .r
    cmp byte [fs_paus], 0       ; (paused: nothing, and the time is not kept)
    jne .r
    push ax
    push bx
    push cx
    push dx
    push si
    push di
    push es
    add ax, [fs_acc]
    adc dx, 0
    xor cx, cx
.q:
    or dx, dx
    jnz .sub
    cmp ax, FS_SUB
    jb .have
.sub:
    sub ax, FS_SUB
    sbb dx, 0
    inc cx
    cmp cl, FS_MAXT
    jb .q
    xor ax, ax                  ; (a stall: what is left is dropped)
    cwd
.have:
    mov [fs_acc], ax
    cmp byte [fs_late], 0       ; (an effect that waited, and the channel idle)
    je .run
    cmp word [fs_fx + FSF_PTR], 0
    jne .run
    xor ax, ax
    xchg al, [fs_late]
    dec ax
    push cx
    xor dx, dx
    call fs_trig
    pop cx
.run:
    call fs_run
..@fs_t_end:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop bx
    pop ax
.r:
    ret

; -----------------------------------------------------------------------------
; fs_sfx - THE EFFECT CHANNEL: effect AL (ffsndgen.inc's FSX_*; packages are
; trusted, the number is not checked), priority AH (0: the effect's own),
; strength DX (0: as written; an effect with a `sens` is raised strength >>
; sens semitones, at most 7, and half that in volume).  It takes the channel
; when that is idle or holds nothing of a HIGHER priority - an equal one is
; replaced - and starts at the next sub-tick.  Nothing with no arm open.
; Preserves all.
; -----------------------------------------------------------------------------
fs_sfx:
    cmp byte [fs_arm], FS_A_NONE
    je .r
    cmp byte [fs_paus], 0       ; (paused: an effect is dropped)
    jne .r
    push ax
    push bx
    push cx
    push si
    push di
    push es
    call fs_trig
    pop es
    pop di
    pop si
    pop cx
    pop bx
    pop ax
.r:
    ret

; fs_trig - fs_sfx's (bzs_trig, Seq.trigger).  Clobbers AX, BX, CX, SI, DI, ES.
fs_trig:
    cmp word [fs_pseg], 0
    je .r
    mov es, [fs_pseg]
    mov bl, al
    xor bh, bh
    shl bx, 1
    cmp byte [fs_arm], FS_A_SPK ; (NEW) THE ARM MAP: the record the AdLib
    jne .fmr                    ; plays, or the one the speaker plays
    inc bx
.fmr:
    add bx, [fs_emap]
    mov bl, [es:bx]
    cmp bl, 0FFh                ; (none on this arm)
    je .r
    xor bh, bh
    shl bx, 1
    add bx, [fs_fxt]
    mov si, [es:bx]             ; SI = its record: instrument, priority, sens
    mov di, fs_fx
    mov al, [es:si + 1]         ; AL = the priority: its own, or the caller's
    or ah, ah
    jz .own
    mov al, ah
.own:
    cmp word [di + FSF_PTR], 0  ; the channel idle, or holding nothing above
    je .slot
    cmp [di + FSF_PRIO], al
    ja .r
.slot:
    mov byte [fs_fxmute], 0     ; (a new effect is heard)
    mov [di + FSF_PRIO], al
    mov al, [es:si]
    mov [di + FSF_INST], al
    xor ax, ax                  ; the transpose: strength >> sens, at most 7
    mov cl, [es:si + 2]
    cmp cl, 16
    jae .tr
    mov ax, dx
    shr ax, cl
    cmp ax, 7
    jbe .tr
    mov ax, 7
.tr:
    mov [di + FSF_TRANS], al
    shr al, 1
    mov [di + FSF_BOOST], al
    inc word [fs_fxseq]
    mov ax, [fs_fxseq]
    mov [di + FSF_SEQ], ax
    add si, 3
    mov [di + FSF_PTR], si
    mov byte [di + FSF_LEFT], 0
    mov word [di + FSF_OUT], 0
.r:
    ret

; fs_ptab - the sound part's tables (its header) copied (bzs_ptab): fs_pseg
; not 0.  Preserves all but the flags.
fs_ptab:
    cmp word [fs_pseg], 0
    je .r
    push ax
    push cx
    push si
    push di
    push ds
    push es
    push ds
    pop es
    mov di, fs_hzt
    mov si, FSP_HZT
    mov cx, 6
    mov ds, [fs_pseg]
    cld
    rep movsw
    cmp byte [FSP_VER], 3       ; (its fittings are behind its header)
    pop es
    pop ds
    jne .nf
    mov word [fs_fits], FSP_FIT
.nf:
    pop di
    pop si
    pop cx
    pop ax
.r:
    ret

; -----------------------------------------------------------------------------
; THE SEQUENCER (Seq.music_tick, Seq.fx_tick)
; -----------------------------------------------------------------------------

; fs_rstart - the song [fs_mseg] from its top (bzs_rstart, Seq.restart): its
; header copied, every channel and voice cleared.  A song only with a song
; part and the choice that plays music.  Preserves all.
fs_rstart:
    push ax
    push cx
    push dx
    push si
    push di
    push es
    mov byte [fs_live], 0
    push ds
    pop es
    mov di, fs_v               ; the music's voices (0 - 5) cleared whole
    mov dx, 6                   ; (Seq.restart); the chip's shadows (FSV_H*)
    xor ax, ax                  ; stay, and every voice is the chip's to
    cld                         ; catch up with (a key held goes up)
.v:
    mov cx, FSV_PITCH + 2
    rep stosb
    mov [di + FSV_KEYS - (FSV_PITCH + 2)], al
    mov [di + FSV_DYN - (FSV_PITCH + 2)], al
    add di, FSV_SIZE - (FSV_PITCH + 2)
    dec dx
    jnz .v
    mov [fs_dynm], al
    or byte [fs_dirty], 3Fh
    dec ax
    mov [fs_next], ax
    cmp word [fs_mseg], 0
    je .out
    mov al, [fs_mode]
    cmp al, FS_M_FX
    jae .out
    push ds
    mov si, FSM_GLEN           ; +3 .. +17: glen, the groove, rows, the
    mov di, fs_glen            ; order's length, loop, flags, then the three
    mov cx, FSM_INST - FSM_GLEN ; offsets
    mov ds, [fs_mseg]
    cld
    rep movsb
    pop ds
    mov es, [fs_mseg]
    mov di, fs_ch
    mov si, FSM_INST
    mov cx, 4
.ch:
    mov word [di + FSC_PTR], 0
    mov byte [di + FSC_WAIT], 0
    mov al, [es:si]
    mov [di + FSC_INST], al
    mov byte [di + FSC_VOL], 12
    mov byte [di + FSC_SHAPE], 0
    mov byte [di + FSC_SLUR], 0
    inc si
    add di, FSC_SIZE
    loop .ch
    xor ax, ax
    mov [fs_row], al
    mov [fs_gi], al
    mov [fs_rtick], al
    mov [fs_start], al
    mov al, [fs_ord0]           ; (NEW) from the order row asked for (fs_back's
    cmp al, [fs_olen]           ; "where it left off"), 0 if the song has not
    jb .o0                      ; that many
    xor al, al
.o0:
    mov [fs_ord], al
    mov word [fs_nsub], 0
    mov byte [fs_live], 1
.out:
    pop es
    pop di
    pop si
    pop dx
    pop cx
    pop ax
    ret


; fs_run - CX sub-ticks stepped, then the arm's output (bzs_run).  fs_tp is
; where tests/ffprobe/ffp4.py stops a guest to hold its state to the model's.
; Clobbers AX, BX, CX, DX, SI, DI, ES.
fs_run:
    call fs_steps
    call fs_output
fs_tp:
    ret

; fs_steps - CX sub-ticks (at most FS_MAXT): the song's and the effects'.
; Clobbers AX, BX, CX, DX, SI, DI, ES.
fs_steps:
    jcxz .r
    cmp cx, FS_MAXT
    jbe .s
    mov cx, FS_MAXT
.s:
    push cx
    cmp word [fs_hung], 0
    jne .hung
    cmp byte [fs_live], 0
    je .fx
    inc word [fs_nsub]
    call fs_mtick
.fx:
    cmp word [fs_fx + FSF_PTR], 0 ; the effect idle (the usual case): nothing
    je .n
    call fs_fxtick
.n:
    pop cx
    loop .s
.r:
    ret
.hung:                          ; THE SONG STANDS (fs_hang): its clock with it
    dec word [fs_hung]
    jnz .fx
    xor al, al
    xchg al, [fs_hungf]
    or al, al
    jz .fx
    mov byte [fs_v + FSV_ON], 0 ; the lead put down for it goes up
    mov ax, [fs_nsub]
    mov [fs_v + FSV_END], ax
    or byte [fs_dirty], 1
    jmp short .fx

; fs_pattern - the order row [fs_ord]'s phrases into the channels (ES = the
; song).  The channels are filled by STOSW with the segments swapped for the
; loop (DS the song, ES ours): a pattern begins on the row every channel
; reads, the sequencer's dearest sub-tick.  Clobbers AX, BX, CX, DX, SI, DI.
fs_pattern:
    mov al, [fs_ord]
    mov ah, [fs_fit]            ; THE FITTING IS TAKEN HERE and nowhere else: of a
    mov [fs_fitn], ah           ; fitted song, its own order table
    test byte [fs_flags], FSM_FITTED
    jz .o
    push ax
    mov al, ah
    mul byte [fs_olen]
    mov bx, ax
    pop ax
    xor ah, ah
    add ax, bx
    jmp short .o1
.o:
    xor ah, ah
.o1:
    shl ax, 1
    shl ax, 1
    mov si, ax
    add si, [fs_ooff]
    mov dx, [fs_poff]
    mov di, fs_ch
    mov bx, FSM_INST
    mov cx, 4
    cld
    push ds
    push es
    push ds
    pop es                      ; ES = ours
    pop ds                      ; DS = the song, to .e
.c:
    lodsb                       ; the channel's phrase, 0FFh none
    cmp al, 0FFh
    jne .ph
    xor ax, ax
    jmp short .p
.ph:
    xor ah, ah
    shl ax, 1
    add ax, dx
    xchg ax, bx
    mov bx, [bx]                ; its events
    xchg ax, bx
.p:
    stosw                       ; FSC_PTR
    mov ah, [bx]                ; EVERY PATTERN STARTS FROM THE VOICE'S OWN
    inc bx                      ; instrument, v12 and a single note: the
    xor al, al                  ; state the tool packs every phrase from
    stosw                       ; FSC_WAIT 0, FSC_INST
    mov ax, 12
    stosw                       ; FSC_VOL 12, FSC_SHAPE 0
    mov [es:di], ah             ; FSC_SLUR 0
    inc di
    inc di
    loop .c
.e:
    push ds
    pop es                      ; ES = the song again
    pop ds
    test byte [fs_flags], FSM_FITTED
    jnz .r
    mov bx, [fs_fits]           ; any other song: the channels its fitting has
    or bx, bx
    jz .r
    push es
    mov es, [fs_pseg]
    mov al, [fs_fitn]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add bx, ax
    mov al, [es:bx + 3]
    pop es
    mov di, fs_ch
    mov cx, 4
.m:
    shr al, 1
    jc .m1
    mov word [di + FSC_PTR], 0
.m1:
    add di, FSC_SIZE
    loop .m
.r:
    ret
%if FSC_PTR != 0 || FSC_WAIT != 2 || FSC_INST != 3 || FSC_VOL != 4 || FSC_SHAPE != 5 || FSC_SLUR != 6 || FSC_SIZE != 8
 %error "fs_pattern stores a channel's record in its order"
%endif

; fs_mtick - one sub-tick of the song (Seq.music_tick).  Clobbers AX, BX, CX,
; DX, SI, DI, ES.
fs_mtick:
    cmp byte [fs_rtick], 0     ; (the song's first sub-tick begins a row too:
    jne .age                    ; fs_rstart leaves fs_rtick 0 with fs_start)
    mov es, [fs_mseg]
    cmp byte [fs_start], 0
    jne .row
    mov byte [fs_start], 1
    call fs_pattern
.row:
    mov al, [fs_row]           ; A ROW BEGINS: past the pattern's last, the
    cmp al, [fs_rows]          ; next order row (the loop row after the last)
    jne .rd
    mov al, [fs_ord]           ; A BAR LINE
    inc ax
    cmp al, [fs_olen]
    jb .o
    cmp byte [fs_stg], 0        ; (NEW) the order's end, and it was a sting:
    jne .stend                  ; what it interrupted resumes
    mov al, [fs_loop]
.o:
    test byte [fs_nfl], 80h     ; (NEW) a cut waited for this bar
    jnz .cut
    mov byte [fs_row], 0
    mov [fs_ord], al
    call fs_pattern
.rd:
    mov bx, fs_ch              ; every channel whose wait has run out reads
    xor cl, cl                  ; to its next note or rest
.ch:
    cmp byte [bx + FSC_WAIT], 0
    jne .dec
    push cx
    call fs_read
    pop cx
.dec:
    cmp byte [bx + FSC_WAIT], 255
    je .nx
    dec byte [bx + FSC_WAIT]
.nx:
    add bx, FSC_SIZE
    inc cx
    cmp cl, 4
    jb .ch
    mov bl, [fs_gi]            ; the row's length, the groove's next count
    xor bh, bh
    mov al, [fs_groove + bx]
    mov [fs_rtick], al
    inc bx
    cmp bl, [fs_glen]
    jb .g
    xor bl, bl
.g:
    mov [fs_gi], bl
    inc byte [fs_row]
.age:
    dec byte [fs_rtick]
    mov ax, [fs_nsub]          ; THE NOTES (Seq.music_tick's loop): a key
    cmp ax, [fs_next]          ; goes up only at the deadline, and only a
    jne .dyn                    ; voice whose pitch moves is worked on
    call fs_offs
.dyn:
    mov al, [fs_dynm]
    or al, al
    jz .r
    mov es, [fs_pseg]
    mov di, fs_v
.d:
    shr al, 1
    jnc .dn
    push ax
    call fs_vpitch
    pop ax
.dn:
    add di, FSV_SIZE
    or al, al
    jnz .d
.r:
    ret

; ...fs_mtick's bar line, continued (NEW): a sting's end, a cut that waited.
; The new song starts in THIS sub-tick: its first.
.stend:
    mov byte [fs_stg], 0
    mov ax, [fs_cseg]
    mov bl, [fs_cord]
    jmp short .swap
.cut:                           ; AL = the bar the song being left would play next
    test byte [fs_nfl], FSC_HOLD
    jz .c1
    mov [fs_hord], al
    mov ax, [fs_mseg]
    mov [fs_hseg], ax
.c1:
    mov byte [fs_nfl], 0
    mov ax, [fs_nseg]
    mov bl, [fs_nord]
.swap:
    mov [fs_mseg], ax
    mov [fs_ord0], bl
    call fs_rstart
    cmp byte [fs_live], 0       ; (no song there: silence)
    je .sw0
    mov word [fs_nsub], 1
    jmp fs_mtick
.sw0:
    ret

; fs_offs - the deadline: every key whose end is now goes up (its pitch
; stops moving, the chip has to catch up), and the next deadline is the
; nearest end of those still down.  Clobbers AX, BX, CX, DX, DI.
fs_offs:
    mov bx, [fs_nsub]
    mov dx, 0FFFFh              ; DX: the nearest end, as a distance
    mov di, fs_v
    mov cx, 6
.o:
    cmp byte [di + FSV_ON], 0
    je .n
    mov ax, [di + FSV_END]
    sub ax, bx
    jnz .k
    mov byte [di + FSV_ON], 0     ; up
    mov al, [di + FSV_BIT]
    or [fs_dirty], al
    not al
    and [fs_dynm], al
    jmp short .n
.k:
    cmp ax, dx
    jae .n
    mov dx, ax
.n:
    add di, FSV_SIZE
    loop .o
    add dx, bx
    mov [fs_next], dx
    ret

; fs_read - channel BX (index CL) reads events to its next note or rest
; (Seq.read).  ES = the song.  Clobbers AX, CX, DX, SI, DI.
fs_read:
    mov si, [bx + FSC_PTR]
    or si, si
    jz .sil
    cld
.ev:
    es lodsb
    cmp al, 80h
    jb .note
    cmp al, 0A0h
    jb .ins
    cmp al, 0C0h
    jb .shp
    cmp al, 0FFh
    je .sil
    and al, 1Fh                 ; C0 | v, or D0: the low five bits are 10h
    cmp al, 10h
    je .slur
    and al, 0Fh
    mov [bx + FSC_VOL], al
    jmp .ev
.slur:
    mov byte [bx + FSC_SLUR], 1
    jmp .ev
.ins:
    and al, 1Fh
    mov [bx + FSC_INST], al      ; 80 | i
    jmp .ev
.shp:
    and al, 1Fh
    mov [bx + FSC_SHAPE], al     ; A0 | s
    jmp .ev
.sil:
    mov byte [bx + FSC_WAIT], 255
    ret
.note:
    or al, al
    jz .rest
    mov ch, al                  ; a NOTE: rows, then the gate
    es lodsw
    mov [bx + FSC_WAIT], al
    mov al, ch                  ; AL = the note, AH = the gate
    mov [bx + FSC_PTR], si
    jmp short fs_key
.rest:
    es lodsb
    mov [bx + FSC_WAIT], al
    mov [bx + FSC_PTR], si
    ret

; fs_key - channel BX (index CL) keys note AL with gate AH (Seq.key): the
; chord's shape fans it to three voices.  ES = the song, in and out.
; Clobbers AX, CX, DX, SI, DI.
; The instrument is the fitting's: the lead's one of the first nine and so many on,
; or always the one; the bass's and the chords' their own (KSeq.key)
fs_key:
    cmp word [fs_fits], 0
    je fs_key0
    cmp cl, 3
    je fs_key0
    push es
    push ax
    mov es, [fs_pseg]
    mov al, [fs_fitn]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add al, cl
    mov si, [fs_fits]
    add si, ax
    mov dl, [es:si]             ; DL = the fitting's, DH = as written
    mov dh, [bx + FSC_INST]
    or cl, cl
    jnz .set
    or dl, dl
    js .one
    cmp dh, FSP_FAM
    jb .fam
    xor dl, dl
.fam:
    add dl, dh
.one:
    and dl, 7Fh
.set:
    pop ax
    pop es
    mov [bx + FSC_INST], dl
    push dx
    call fs_key0
    pop dx
    mov [bx + FSC_INST], dh
    ret
fs_key0:
    xor dl, dl                  ; DL = the slur, taken
    xchg dl, [bx + FSC_SLUR]
    mov di, fs_v               ; the channel's first voice: 0, 1, 2, 5
    or cl, cl
    jz .one
    mov di, fs_v + FSV_SIZE
    cmp cl, 2
    jb .one
    mov di, fs_v + 5 * FSV_SIZE
    jne .one
    cmp byte [fs_arm], FS_A_FM ; the chord on the speaker: never played by
    jne .r                      ; the fold, so never keyed (Seq.key)
    mov dh, al                  ; DH = the root
    mov cl, [bx + FSC_SHAPE]     ; the two intervals of its shape (0: no note)
    xor ch, ch
    shl cx, 1
    mov si, cx
    add si, [fs_soff]
    mov cx, [es:si]
    mov di, fs_v + 2 * FSV_SIZE
    call fs_kv
    add di, FSV_SIZE
    mov al, cl
    or al, al
    jz .a
    add al, dh
.a:
    call fs_kv
    add di, FSV_SIZE
    mov al, ch
    or al, al
    jz .one
    add al, dh
.one:
    call fs_kv
    mov es, [fs_mseg]          ; (fs_kv leaves ES the sound part)
.r:
    ret

; fs_kv - voice DI keys note AL (0: the voice off) with gate AH, slurred when
; DL; channel BX's instrument and volume (Seq.key).  Its stamps, its record,
; whether its pitch moves (the sound part's instrument), the deadline, and the
; chip told.  Preserves AH, BX, CX, DX, DI; clobbers AL, SI, ES.
fs_kv:
    or al, al
    jnz .on
    cmp byte [di + FSV_ON], 0     ; (a chord's missing note: its voice up)
    je .r
    mov byte [di + FSV_ON], 0
    mov al, [di + FSV_BIT]
    or [fs_dirty], al
    not al
    and [fs_dynm], al
.r:
    ret
.on:
    push ax
    push cx
    mov [di + FSV_NOTE], al
    mov [di + FSV_PITCH + 1], al  ; the note's own pitch; a macro moves it from
    mov byte [di + FSV_PITCH], 0  ; fs_mtick's loop, this sub-tick included
    inc byte [di + FSV_KEYS]
    mov cx, [bx + FSC_INST]      ; CL = the instrument, CH = the volume
    mov [di + FSV_INST], cx
    xor ch, ch                  ; its record, once (fs_vpitch, fs_spk)
    shl cx, 1
    shl cx, 1
    shl cx, 1
    shl cx, 1
    add cx, [fs_ins]
    mov [di + FSV_IREC], cx
    mov si, cx
    mov es, [fs_pseg]
    mov al, [di + FSV_BIT]        ; the chip has to catch up; its pitch moves
    mov cx, [fs_dynm]          ; only under a macro (no vibrato is written:
    or ch, al                   ; Bonanza's 148.20.4).  CL = fs_dynm, CH = fs_dirty
    cmp byte [es:si + FSN_MAC], 0FFh
    je .still
    test byte [es:si + FSN_VDP], FSN_SPKMAC ; (NEW) a macro that is the
    jz .moves                   ; speaker's alone: the AdLib holds the note
    cmp byte [fs_arm], FS_A_FM
    je .still
.moves:
    or cl, al
    mov al, 1
    jmp short .dm
.still:
    not al
    and cl, al
    xor al, al
.dm:
    mov [di + FSV_DYN], al
    mov [fs_dynm], cx
    mov cx, [fs_nsub]          ; CX = now
    mov si, [fs_next]
    sub si, cx                  ; SI = sub-ticks to the deadline
    mov al, ah
    xor ah, ah                  ; AX = the gate
    cmp ax, si
    jae .dl
    add ax, cx                  ; the end: now + the gate, and the deadline
    mov [fs_next], ax          ; when it is the nearest
    jmp short .end
.dl:
    add ax, cx
.end:
    mov [di + FSV_END], ax
    or dl, dl                   ; slurred onto a sounding voice: re-pitched,
    jz .new                     ; not re-keyed
    cmp byte [di + FSV_ON], 0
    jne .out
.new:
    mov word [di + FSV_ON], 0101h ; FSV_ON and FSV_RETRIG
    mov byte [di + FSV_MPOS], 0
    mov [di + FSV_T0], cx
.out:
    pop cx
    pop ax
    ret
%if FSV_RETRIG != FSV_ON + 1 || FSV_VOL != FSV_INST + 1 || FSC_VOL != FSC_INST + 1
 %error "fs_kv moves these pairs as words"
%endif

; fs_vpitch - a voice whose pitch moves, DI, this sub-tick: the note and its
; instrument's macro at the macro's place.  A macro run out and held takes the
; voice out of fs_dynm.  ES = the sound part.  Clobbers AX, BX, CX, DX, SI.
fs_vpitch:
    mov si, [di + FSV_IREC]       ; SI = the instrument
    mov bl, [es:si + FSN_MAC]
    xor bh, bh
    add bx, [fs_mac]           ; BX = its macro: length, loop, the semitones
    mov al, [di + FSV_MPOS]
    xor ah, ah
    mov si, ax
    mov dh, [es:bx + si + 2]    ; the macro's semitones at its place, onto
    add dh, [di + FSV_NOTE]       ; the note
    xor dl, dl                  ; DX = the pitch
    inc ax
    mov cx, [es:bx]             ; CL = its length, CH = its loop
    cmp al, cl                  ; past its length: the loop, else the last
    jne .mp
    mov al, ch
    cmp al, cl
    jb .mp
    mov al, cl
    dec ax
    cmp al, [di + FSV_MPOS]       ; a macro run out and held: the pitch moves
    jne .mp                     ; no more
    mov byte [di + FSV_DYN], 0
    mov ah, [di + FSV_BIT]
    not ah
    and [fs_dynm], ah
.mp:
    mov [di + FSV_MPOS], al
    xchg ax, dx
    call fs_clamp
    cmp ax, [di + FSV_PITCH]
    je .r
    mov [di + FSV_PITCH], ax
    mov al, [di + FSV_BIT]
    or [fs_dirty], al
.r:
    ret

; fs_clamp - pitch AX into C0 .. G9 less a step: 12 x 256 .. 127 x 256 - 1
fs_clamp:
    cmp ax, 12 * 256
    jge .hi
    mov ax, 12 * 256
.hi:
    cmp ax, 127 * 256 - 1
    jle .r
    mov ax, 127 * 256 - 1
.r:
    ret

; fs_fxtick - one sub-tick of the effect (bzs_fxtick and bzs_fx1, Seq.fx_tick;
; ONE slot).  Clobbers AX, BX, CX, DX, SI, DI, ES.
fs_fxtick:                      ; (fs_steps calls it only with the effect running)
    cmp word [fs_pseg], 0
    je fs_fx1.r
    mov es, [fs_pseg]
    mov di, fs_fx
fs_fx1:
    mov si, [di + FSF_PTR]
    or si, si
    jz .r
    or byte [fs_dirty], 40h     ; its AdLib voice has to catch up
    cmp byte [di + FSF_LEFT], 0
    jne .run
    mov al, [es:si]             ; a SEGMENT: its sub-ticks, 0 the end
    or al, al
    jnz .seg
    mov word [di + FSF_PTR], 0
    mov word [di + FSF_OUT], 0
.r:
    ret
.seg:
    mov [di + FSF_LEFT], al
    mov al, [es:si + 1]         ; the note: 0 silent, bit 7 legato
    mov byte [di + FSF_REST], 1
    mov ah, al
    and ah, 7Fh
    jz .sl
    mov byte [di + FSF_REST], 0
    add ah, [di + FSF_TRANS]
    mov [di + FSF_PITCH + 1], ah
    mov byte [di + FSF_PITCH], 0
    test al, 80h
    jnz .sl
    mov byte [di + FSF_RETRIG], 1
.sl:
    inc byte [di + FSF_SEGN]
    mov al, [es:si + 2]         ; the slide, 1/16 semitone: x 16
    cbw
    mov cl, 4
    shl ax, cl
    mov [di + FSF_SLIDE], ax
    mov al, [es:si + 3]         ; the volume, with the strength's boost, x 16
    add al, [di + FSF_BOOST]
    cmp al, 15
    jbe .v
    mov al, 15
.v:
    mov [di + FSF_SVOL], al
    mov cl, 4
    shl al, cl
    mov [di + FSF_VOL], al
    mov ax, [es:si + 4]
    mov [di + FSF_DECAY], ax      ; FSF_DECAY and FSF_JIT
    add si, 6
    mov [di + FSF_PTR], si
.run:
    xor ax, ax                  ; this sub-tick's output: silent on a rest or
    cmp byte [di + FSF_REST], 0   ; a volume under 1
    jne .out
    cmp byte [di + FSF_VOL], 16
    jb .out
    mov ax, [di + FSF_PITCH]
    mov cl, [di + FSF_JIT]
    or cl, cl
    jz .clamp
    push ax
    call fs_rand
    and al, cl                  ; ((r & jit) - (jit >> 1)) x 16
    shr cl, 1
    sub al, cl
    cbw
    mov cl, 4
    shl ax, cl
    pop dx
    add ax, dx
.clamp:
    call fs_clamp
.out:
    mov [di + FSF_OUT], ax
    mov ax, [di + FSF_PITCH]      ; then the slide and the decay
    add ax, [di + FSF_SLIDE]
    call fs_clamp
    mov [di + FSF_PITCH], ax
    mov al, [di + FSF_VOL]
    sub al, [di + FSF_DECAY]
    jnb .dk
    xor al, al
.dk:
    mov [di + FSF_VOL], al
    dec byte [di + FSF_LEFT]
    ret

; fs_rand - the effects' 16-bit Galois LFSR (Seq.rand): AL = its low byte.
; Clobbers AX.
fs_rand:
    mov ax, [fs_lfsr]
    shr ax, 1
    jnc .n
    xor ax, 0B400h
.n:
    mov [fs_lfsr], ax
    ret

; -----------------------------------------------------------------------------
; THE ARMS (Bonanza's contract, section 148.20.4)
; -----------------------------------------------------------------------------

; fs_output - what the arm open makes of this frame's state.  Clobbers AX,
; BX, CX, DX, SI, DI, ES.
fs_output:
    mov ax, [fs_pseg]
    or ax, ax
    jz .r
    mov es, ax
    mov al, [fs_arm]
    cmp al, FS_A_SPK
    je fs_spk
    cmp al, FS_A_FM
    je fs_fm
.r:
    ret

; fs_spk - THE SPEAKER: one voice, folded (Seq.spk_choice, Seq.spk_out): an
; effect (its silence too), else a drum's blip, else the lead, else - with
; the song's flag - the bass.  A tone only when the Hz changes, lasting the
; source's sub-ticks left in system ticks plus one.  ES = the sound part.
fs_spk:
    mov di, fs_fx
    cmp word [di + FSF_PTR], 0
    je .mus
    mov ax, [di + FSF_OUT]
    or ax, ax
    jz .off
    mov cl, [di + FSF_LEFT]
    xor ch, ch
    inc cx
    mov bl, [di + FSF_SEGN]       ; the token: 1, the segment
    mov bh, 1
    jmp .on
.mus:
    mov cx, [fs_hung]
    or cx, cx
    jnz .hung
    cmp byte [fs_live], 0
    je .off
    mov di, fs_v + 5 * FSV_SIZE  ; the drum: its instrument's blip, while the
    cmp byte [di + FSV_ON], 0     ; note is no older than it
    je .lead
    mov si, [di + FSV_IREC]
    mov cl, [es:si + FSN_SPK]
    and cx, 7Fh
    jcxz .lead
    mov ax, [fs_nsub]          ; younger than its blip: now - t0 < spk, and
    sub ax, [di + FSV_T0]         ; spk - (now - t0) left
    cmp ax, cx
    jae .lead
    test byte [fs_flags], 2    ; `spkring`: a drum keyed AFTER an arpeggiated
    jz .blip                    ; lead note began is the chip's alone, or its
    cmp byte [fs_v + FSV_ON], 0  ; blip breaks the ring (Seq.spk_choice)
    je .blip
    mov si, [fs_v + FSV_IREC]    ; ...whose instrument's macro LOOPS (an
    test byte [es:si + FSN_VDP], FSN_RING   ; arpeggio): its record says so,
    jz .blip                    ; where FSV_DYN goes 0 when a macro runs out
    mov bx, [di + FSV_T0]
    sub bx, [fs_v + FSV_T0]
    jg .lead
.blip:
    sub cx, ax
    mov bh, 2
    jmp short .vk
.lead:
    mov di, fs_v               ; the lead
    mov bh, 3
    cmp byte [di + FSV_ON], 0
    jne .vo
    test byte [fs_flags], 1    ; the BASS, where the song says so and the
    jz .off                     ; lead has been silent past an articulation
    mov ax, [fs_nsub]          ; gap: now - its end >= 2
    sub ax, [di + FSV_END]
    cmp ax, 2
    jb .off
    add di, FSV_SIZE
    mov bh, 4
    cmp byte [di + FSV_ON], 0
    je .off
.vo:                            ; (its gate left: only for a tone sent)
.vk:
    mov bl, [di + FSV_KEYS]       ; the token: the source, its note
    mov ax, [di + FSV_PITCH]
.on:
    cmp ax, [fs_spit]          ; the same pitch from the same note: nothing
    jne .send
    cmp bx, [fs_stok]
    je .r
.send:
    mov [fs_spit], ax
    mov [fs_stok], bx
    cmp bh, 3                   ; the lead or the bass: its gate left, end -
    jb .left                    ; now (the effect's and the drum's are in CX,
    cmp bh, 5                   ; and a hang's)
    je .left
    mov cx, [di + FSV_END]
    sub cx, [fs_nsub]
.left:
    push cx
    call fs_hz                 ; AX = Hz (only for a tone that is sent)
    pop cx
    mov [fs_shz], ax
    push ax                     ; the duration: (left + 2) / 3 + 1 ticks
    mov ax, cx
    inc ax
    inc ax
    mov cl, 3
    div cl
    xor ah, ah
    inc ax
    mov cx, ax
    pop ax
    jmp short .tone
.off:
    xor ax, ax
    cmp [fs_spit], ax
    je .r
    mov [fs_spit], ax
    mov [fs_shz], ax
    xor cx, cx
.tone:
    mov dl, FS_PRI
    call OSAPI_SND_TONE
.r:
    ret
.hung:                          ; the song stands: its lead, that long
    mov ax, [fs_v + FSV_PITCH]
    mov bx, 0500h
    or ax, ax
    jnz .hon
    jmp .off
.hon:
    jmp .on

; fs_hz - pitch AX -> AX = Hz (pitch_hz): ONE division for the octave and
; the semitone, the fraction interpolated in the top octave's table (C7..B7,
; B's next a C7 doubled), then shifted to the octave, rounded down there, and
; kept in 19 .. 20,000.  DIV, not AAM 12: a V20 ignores AAM's base.  ES = the
; sound part.  Clobbers BX, CX, DX.
fs_hz:
    mov dl, al                  ; DL = the fraction
    mov bx, [fs_hzt]
    call fs_tab                ; AX = the entry, interpolated; CL = the octave
    sub cl, 8
    jb .dn
    shl ax, cl
    jmp short .c
.dn:
    neg cl                      ; (h >> (s - 1) + 1) >> 1: rounded
    dec cl
    shr ax, cl
    inc ax
    shr ax, 1
.c:
    cmp ax, 19
    jae .h
    mov ax, 19
.h:
    cmp ax, 20000
    jbe .r
    mov ax, 20000
.r:
    ret

; fs_tab - note AH, fraction DL, in the octave table at ES:BX: AX = its
; entry interpolated toward the next semitone's (B's next: C's doubled), CL =
; the note's octave.  Clobbers BX, CH, DX.
fs_tab:
    mov al, ah
    xor ah, ah
    mov cl, 12
    div cl                      ; AL = the octave, AH = the semitone
    mov cx, ax                  ; CL = the octave, CH = the semitone
    mov al, ah
    xor ah, ah
    shl ax, 1
    add bx, ax
    mov ax, [es:bx]             ; this semitone's entry
    or dl, dl
    jz .r
    push ax
    cmp ch, 11
    jne .nx
    sub bx, 22
    mov ax, [es:bx]
    shl ax, 1                   ; B: the next is C, an octave up
    jmp short .d
.nx:
    mov ax, [es:bx + 2]
.d:
    pop bx                      ; BX = this entry
    sub ax, bx
    xor dh, dh
    mul dx                      ; (next - this) x the fraction
    mov al, ah
    mov ah, dl                  ; >> 8
    add ax, bx
.r:
    ret

; fs_fnum - pitch AX -> AL = A0h, AH = B0h without the key (pitch_opl): the
; F-number interpolated in C4..B4's, the block the octave less one, kept in
; 0 .. 7.  ES = the sound part.  Clobbers BX, CX, DX.
fs_fnum:
    mov dl, al
    mov bx, [fs_opt]
    call fs_tab                ; AX = f, CL = the octave
    dec cl                      ; the block
    jns .hi
    shr ax, 1                   ; (octave 0: block 0, an octave down)
    xor cl, cl
    jmp short .k
.hi:
    cmp cl, 7
    jbe .k
    sub cl, 7
    shl ax, cl
    mov cl, 7
    cmp ax, 1023
    jbe .k
    mov ax, 1023
.k:
    shl cl, 1
    shl cl, 1
    or ah, cl                   ; AH = block << 2 | f >> 8, AL = f's low 8
    ret

; fs_fm - THE ADLIB: the logical voices the chip has not caught up with
; (fs_dirty), in the serving order, against the shadows of the CHANNEL each
; plays on; the registers that differ onto the batch, capped (Chip.voice_regs);
; the batch sent.  BP is the batch's next register while it is built (DS:BP,
; said at each use: BP alone would address the stack), so nothing is counted
; a register; [fs_fmn] is worked out once, for the driver.  ES = the sound
; part.
%macro FS_PUT 0                ; register AL, value AH onto the batch
    mov [ds:bp], ax
    inc bp
    inc bp
%endmacro
fs_fm:
    mov word [fs_fmn], 0
    test byte [fs_dirty], 7Fh  ; (the usual frame: the chip has caught up)
    jz .r
    push bp
    mov bp, fs_fmb
    mov si, fs_order
    cld
.v:
    lodsw                       ; AL = the voice, AH = its bit (0: the end)
    or ah, ah
    jz .send
    test [fs_dirty], ah        ; only a voice the chip has not caught up with
    jz .v
    push si
    push ax
    call fs_fmv
    pop ax
    pop si
    jc .send                    ; (the cap: it and the rest stay dirty)
    not ah
    and [fs_dirty], ah
    jmp short .v
.send:
    mov cx, bp
    pop bp
    sub cx, fs_fmb
    shr cx, 1
    mov [fs_fmn], cx
    jcxz .r
    push es
    push ds
    pop es
    mov si, fs_fmb
    mov bh, DRVC_SOUND
    mov bl, SNDV_OPLW
..@fs_t_call:                   ; (ffp4.py prices the driver's batch)
    call OSAPI_DRV_CALL
..@fs_t_back:
    pop es
    jnc .r
    mov byte [fs_arm], FS_A_SPK ; the claim is gone: the speaker from here
    mov word [fs_shz], 0
    mov word [fs_spit], 0
.r:
    ret

; the serving order - the effect, lead, drums, bass, chord - each voice with
; its bit of fs_dirty; the music voices' records; a channel's modulator slot
fs_order:  dw 6 | 40h << 8, 0 | 01h << 8, 5 | 20h << 8, 1 | 02h << 8
            dw 2 | 04h << 8, 3 | 08h << 8, 4 | 10h << 8, 0
fs_vrec:
%assign FS_I 0
%rep 6
            dw fs_v + FS_I * FSV_SIZE
 %assign FS_I FS_I + 1
%endrep
fs_slot:   db 0, 1, 2, 8, 9, 10, 16, 17, 18
fs_opreg:  db 20h, 40h, 60h, 80h, 0E0h

; fs_fmv - logical voice AL (0 - 5 the music's, 6 the effect) onto the batch,
; on its channel: its own for 0 - 4, 5 or (an `alt` drum) 6 for the drums, 7
; for the effect (Chip.voice_regs).  CF = 1: the cap is reached and the
; serving stops (this voice and the rest keep their state for the next
; frame).  A voice puts at most FOUR registers after its patch - the key off
; of a note struck again, A0h, the carrier's 40h, B0h - and .cap leaves room
; for the four, so nothing here tests the batch's end.  ES = the sound part.
; Clobbers AX, BX, CX, DX, SI, DI.
fs_fmv:
    cmp al, 6
    jb .mus
    mov bx, fs_fx              ; THE EFFECT: on while running and sounding
    xor ch, ch
    mov dx, [bx + FSF_OUT]
    cmp word [bx + FSF_PTR], 0
    je .f0
    or dx, dx
    jz .f0
    cmp byte [fs_fxmute], 0     ; (a struck effect a pause interrupted runs
    jne .f0                     ; out unheard: fs_resume)
    inc ch
.f0:
    mov al, [bx + FSF_INST]
    xor ah, ah
    mov cl, 4
    shl ax, cl
    add ax, [fs_ins]
    mov si, ax
    mov al, [bx + FSF_SVOL]       ; its SEGMENT's level: the chip decays it
    add bx, FSF_RETRIG
    mov cl, 7
    mov di, fs_v + 7 * FSV_SIZE
    jmp short .want
.mus:
    mov cl, al                  ; CL = the channel: the voice's own, but
    mov bl, al
    xor bh, bh
    shl bx, 1
    mov bx, [fs_vrec + bx]
    mov di, bx
    mov ch, [bx + FSV_ON]
    mov dx, [bx + FSV_PITCH]
    mov si, [bx + FSV_IREC]
    cmp cl, 5                   ; ...an `alt` drum's on 6
    jne .vv
    test byte [es:si + FSN_SPK], 80h
    jz .vv
    inc cx
    add di, FSV_SIZE
.vv:
    mov al, [bx + FSV_VOL]
    sub al, [fs_matt]           ; (NEW) the music's volume: fs_vol's steps off
    jnc .va                     ; the note's own, down to 0
    xor al, al
.va:
    add bx, FSV_RETRIG
.want:                          ; CH on, DX the pitch, ES:SI the instrument,
    or ch, ch                   ; AL the volume, CL the channel, BX -> the
    jz .cap                     ; retrigger flag, DI -> the CHANNEL's shadows
    mov ah, [es:si + FSN_PID]   ; ANOTHER PATCH: written first, as much of it
    cmp ah, [di + FSV_HINST]       ; as the cap leaves room for this frame; a
    je .cap                     ; patch not finished stops the serving (the
    cmp ah, [di + FSV_HPPID]       ; note follows it, a frame or so late)
    je .more
    mov [di + FSV_HPPID], ah
    mov byte [di + FSV_HPPOS], 0
.more:
    push ax
    mov ax, bp
    sub ax, fs_fmb
    shr ax, 1                   ; AL = the registers on the batch
    mov ah, FS_FMCAP
    sub ah, al
    mov al, 11
    sub al, [di + FSV_HPPOS]
    cmp ah, al
    jbe .k
    mov ah, al
.k:
    mov al, [di + FSV_HPPOS]       ; AL = from, AH = how many
    add [di + FSV_HPPOS], ah
    call fs_patch
    pop ax
    cmp byte [di + FSV_HPPOS], 11
    jb .stop
    mov ah, [di + FSV_HPPID]       ; written whole: the channel holds it
    mov [di + FSV_HINST], ah
    mov byte [di + FSV_HTL], 0FFh
    mov byte [di + FSV_HPPID], 0FFh
.cap:                           ; THE CAP: the note needs at most 4 more
    cmp bp, fs_fmb + 2 * (FS_FMCAP - 4)
    jbe .go
.stop:
    stc
    ret
.go:
    or ch, ch
    jz .off
    mov ch, [es:si + FSN_CAR40] ; CH = the carrier's 40h: its TL + (15 - vol)
    mov ah, ch                  ; x 2, at most 63, under its KSL bits
    and ah, 3Fh
    and ch, 0C0h
    sub al, 15
    neg al
    shl al, 1
    add al, ah
    cmp al, 63
    jbe .t6
    mov al, 63
.t6:
    or ch, al
    xchg ax, dx                 ; AX = the pitch
    mov si, bx                  ; SI -> the retrigger flag
    cmp byte [si], 0            ; struck again while keyed: the key off first
    je .pitch
    test byte [di + FSV_HB0], 20h
    jz .pitch
    and byte [di + FSV_HB0], 0DFh
    mov dx, ax
    mov ah, [di + FSV_HB0]
    mov al, 0B0h
    add al, cl
    FS_PUT
    mov ax, dx
.pitch:
    cmp ax, [di + FSV_HPITCH]      ; the same pitch: the registers it made
    je .same
    mov [di + FSV_HPITCH], ax
    push cx
    call fs_fnum
    pop cx
    or ah, 20h
    cmp al, [di + FSV_HA0]         ; A0h
    je .t
    mov [di + FSV_HA0], al
    mov dx, ax
    mov ah, al
    mov al, 0A0h
    add al, cl
    FS_PUT
    mov ax, dx
    jmp short .t
.same:
    mov ax, [di + FSV_HA0]         ; AL = its A0h, AH = its B0h
    or ah, 20h
.t:
    cmp ch, [di + FSV_HTL]         ; the carrier's 40h
    je .b
    mov [di + FSV_HTL], ch
    mov dx, ax
    mov bl, cl
    xor bh, bh
    mov al, [fs_slot + bx]
    add al, 43h
    mov ah, ch
    FS_PUT
    mov ax, dx
.b:
    cmp ah, [di + FSV_HB0]         ; B0h: the key, the block, F's top 2
    je .clr
    mov [di + FSV_HB0], ah
    mov al, 0B0h
    add al, cl
    FS_PUT
.clr:
    mov byte [si], 0
    clc
    ret
.off:                           ; OFF: the key released, if it is held (the
    test byte [di + FSV_HB0], 20h  ; retrigger flag is left as it is)
    jz .r
    and byte [di + FSV_HB0], 0DFh
    mov ah, [di + FSV_HB0]
    mov al, 0B0h
    add al, cl
    FS_PUT
.r:
    clc
    ret
%if FSV_HB0 != FSV_HA0 + 1 || FS_FMBUF < FS_FMCAP
 %error "fs_fmv reads FSV_HA0 and FSV_HB0 as one word, and the batch holds the cap"
%endif

; fs_patch - AH of channel CL's patch registers from the AL-th, the
; instrument's at ES:SI, in SOUND.DRV's order: the modulator's five (0 - 4),
; the carrier's five (5 - 9), C0h (10) - the carrier's 20h with the VIB bit
; where the instrument has a vibrato, the chip's own (Chip.patch).  The caller
; has left room for AH (fs_fmv.more).  Preserves all but the flags and BP,
; the batch's.
fs_patch:
    push ax
    push bx
    push cx
    push dx
    or ah, ah
    jz .out
    mov dx, ax                  ; DL = the index, DH = how many
    mov bl, cl
    xor bh, bh
    mov ch, [fs_slot + bx]     ; CH = the modulator's slot
.r:
    mov bl, dl
    xor bh, bh
    mov ah, [es:si + bx]        ; the value
    cmp dl, 10
    jb .op
    mov al, 0C0h                ; C0h
    add al, cl
    jmp short .w
.op:
    mov al, ch                  ; the operator's slot: the carrier's 3 on
    cmp dl, 5
    jb .md
    add al, 3
    sub bl, 5
    jnz .md
    test byte [es:si + FSN_VDP], 0Fh ; the carrier's 20h: its VIB (the
    jz .md                      ; depth's bits; bit 4 is FSN_RING)
    or ah, 40h
.md:
    add al, [fs_opreg + bx]
.w:
    FS_PUT
    inc dx
    dec dh
    jnz .r
.out:
    pop dx
    pop cx
    pop bx
    pop ax
    ret
