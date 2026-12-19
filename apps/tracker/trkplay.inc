; =============================================================================
; os8088 - apps/tracker/trkplay.inc
;
; The Tracker's replayer third (SPEC.md 45): ProTracker MOD loader/validator,
; the 4-channel replayer, and the 8-bit mono mixer. Prefix mp_. Included by
; tracker.asm AFTER the TRKB/TRKW/TRKBUF bss macros; all state is package
; bss declared through them at the end of this file.
;
; Register contract (pinned): near procs, DS = ES = package segment on
; entry; DS and SS are always preserved, every other register may be
; clobbered unless a proc documents an output. Every proc except mp_insname
; (which returns ES:SI into the blob by contract) leaves ES = DS.
;
; THE BLOB IS HOSTILE (SPEC.md 18's rule, applied to a file a stranger
; wrote): mp_load validates per the 13-point checklist in the research
; before anything is trusted - magic, song length, the pattern count
; derived from ALL 128 order bytes bounded against the real 32-bit file
; size, per-sample extents clamped to the bytes actually present, loop
; fix-ups, volume clamps. At play time every period is clamped to
; [113..856] BEFORE the DIV (the clamp IS the #DE guard) and every sample
; fetch is bounded by a precomputed limit.
;
; Addressing a blob that exceeds 64KB (BEVERLY.MOD is 116,085 bytes) on an
; 8086: nothing ever offsets more than 64KB from one base, and NO base is a
; sum (KERN-MEGA-MEMORY-PLAN MC7): on kern_mega in protected mode the blob's
; segment is an LDT selector, where `blobseg + N` names some other
; descriptor, so every base past the first 64KB is an OSAPI_SEG SEG_SUB made
; once at load - and a real-mode kernel answers SEG_SUB with DX + AX, the
; very sum this file used to do itself, so it is one path on every kernel.
; The header is within blobseg's first 1084 bytes. The patterns are read
; through eight WINDOWS (mp_pwin), 32 patterns each: window w is a SEG_SUB at
; paragraph MP_PSEG + 2048w, and pattern p is window p >> 5 at offset
; MP_POFF + 1024 * (p & 31) (1084 + 1024p = ((64 + 2048w) << 4) + 60 +
; 1024(p & 31)), its last byte 32,827 into the window. Not 64 a window: 64
; patterns are the whole 64KB, so with a 60-byte origin the 64th would wrap
; the 16-bit cell offset onto the order table. Each PLAYABLE sample
; gets a SEG_SUB of its own at paragraph start >> 4, off = start & 15, with
; its play length capped at MP_MAXSMP bytes so off + position (+ one mix
; step) can never wrap a 16-bit offset - nor reach past the window, which
; runs 64KB or to the claim's end, and the sample's bytes are in the file.
; At most 31 + 8 LDT entries an instance, and fewer: an unplayable sample
; takes none, and two samples at one paragraph share one (SEG_SUB answers
; the same window asked again). They go with the claim, at the next load.
;
; Timing (research-ft2-reference): tick rate = BPM*2/5 Hz, speed = ticks
; per row; mp_gen renders [mp_spt] = mixrate*5/(2*BPM) samples per tick.
; The tick model counts UP: tick 0 reads the row and runs tick-0 effects,
; ticks 1..speed-1 run the per-tick effects, the row advances when the
; count wraps. Mixing is per-channel accumulate into a 16-bit chunk
; buffer through the volume table (built at load), then one
; conversion pass: out = 128 + (sum >> 2).
; =============================================================================

MP_PSEG    equ 64               ; pattern window 0, paragraphs into the blob,
MP_POFF    equ 60               ; and pattern 0's offset in it (1084 = 64 x 16
                                ; + 60); window w is 2048w paragraphs on
MP_MAXSMP  equ 60000            ; per-sample play-length cap, bytes: keeps
                                ; off + pos + step*chunk < 65536 in the mixer
                                ; even at a 4000 Hz mix rate (step int <= 7)
MP_CHUNK   equ 512              ; mix chunk cap, samples (mp_mixbuf = 2x)
MP_VROWS   equ 64 >> TRK_VSH    ; volume-table rows, SILENCE NOT STORED:
                                ; mp_volsel answers ZF for it, and the mixers
                                ; skip the channel (TRK_VSH: tracker.asm)

; --- the position stamps (SPEC.md 45.15): what the LISTENER is hearing ---------
; Every mp_* readout above is the position being MIXED, and the mixer runs a
; whole ring buffer ahead of the DAC - up to 16KB, which at XT mode's 5,500 Hz
; is nearly three seconds. So the row a stamp names is recorded against the
; STREAM BYTE its first sample lands on, and the display asks which stamp the
; card has reached rather than which row the mixer is on.
MP_ST_N    equ 64               ; stamps: 64 rows of history, ~1.19*BPM/speed
MP_ST_MASK equ MP_ST_N - 1      ; rows fit in a full ring at the XT rate, so
                                ; this covers everything down to speed 3 at
                                ; BPM 125. Faster than that the ring laps and
                                ; the display degrades TOWARDS the mixer -
                                ; never behind the music, only less late
MP_ST_SIZE equ 16               ; ...and a power of two, so the index is shifts
MP_SP_POS  equ 0                ; w: stream byte this row's first sample is at
MP_SP_SPOS equ 2                ; b: order position
MP_SP_PAT  equ 3                ; b: pattern
MP_SP_ROW  equ 4                ; b: row
MP_SP_BPM  equ 5                ; b: tempo, so a tempo change is heard and
MP_SP_SPD  equ 6                ; b: ...ticks per row, shown at the same moment
MP_SP_VOL  equ 8                ; 4b: the channel volumes, so the VU needles
                                ; move with the note rather than ahead of it
MP_SP_HIT  equ 12               ; 4b: which channels STRUCK a note in this row
                                ; (SPEC.md 45.12.1). The volumes above cannot
                                ; say it - a MOD's volume column changes only
                                ; when a volume command does, so a channel
                                ; holding one value is indistinguishable from
                                ; a silent one. Fits because MP_ST_SIZE is 16
                                ; and VOL ends at 11

; --- channel record (bss, MP_CHSZ bytes each, 4 of them) -----------------------
MP_PER    equ 0                 ; w: real period (persistent)
MP_OPER   equ 2                 ; w: output period (vibrato/arp write this)
MP_TARG   equ 4                 ; w: 3xx tone-porta target
MP_SEG    equ 6                 ; w: playing sample's base segment
MP_OFF    equ 8                 ; w: ...base offset (0..15)
MP_PLEN   equ 10                ; w: play length, bytes (loop end / one-shot end)
MP_LLEN   equ 12                ; w: loop length, bytes (0 = one-shot)
MP_POSI   equ 14                ; w: position = MP_OFF + byte index (int part)
MP_POSF   equ 16                ; w: position fraction (16.16 low word)
MP_STEPI  equ 18                ; w: step int
MP_STEPF  equ 20                ; w: step fraction
MP_VOL    equ 22                ; b: real volume 0..64
MP_OVOL   equ 23                ; b: output volume (tremolo writes this)
MP_ACT    equ 24                ; b: 1 = sample playing
MP_SMP    equ 25                ; b: current instrument 1..31 (0 = none)
MP_EFF    equ 26                ; b: this row's effect
MP_PARM   equ 27                ; b: ...and param
MP_VIBP   equ 28                ; b: vibrato table position (signed byte)
MP_VIBC   equ 29                ; b: vibrato speed<<4 | depth (sticky nibbles)
MP_TREP   equ 30                ; b: tremolo position
MP_TREC   equ 31                ; b: tremolo speed<<4 | depth
MP_PSPD   equ 32                ; b: 3xx porta speed (sticky)
MP_OFFM   equ 33                ; b: 9xx offset memory
MP_LROW   equ 34                ; b: E6x loop start row
MP_LCNT   equ 35                ; b: E6x loop counter
MP_DPER   equ 36                ; w: EDx delayed cell's period
MP_DSMP   equ 38                ; b: ...and sample
MP_CHSZ   equ 40

; --- sample table entry (bss, 12 bytes x 31) -----------------------------------
MS_SEG    equ 0                 ; w: its window (a SEG_SUB at start >> 4)
MS_OFF    equ 2                 ; w: base offset 0..15 in it
MS_PLEN   equ 4                 ; w: play length, bytes (0 = unplayable)
MS_LLEN   equ 6                 ; w: loop length, bytes (0 = one-shot)
MS_LSTART equ 8                 ; w: loop start, bytes (kept for reference)
MS_VOL    equ 10                ; b: header volume, clamped 0..64
MS_FINE   equ 11                ; b: finetune nibble (stored, ignored in v1)
MS_SZ     equ 12

; =============================================================================
; mp_init - once, from the entry proc. The loader zeroed the bss; only the
; nonzero defaults are set here.
; =============================================================================
mp_init:
    mov word [mp_speed], (125 << 8) | 6 ; ProTracker's defaults: speed 6, and
                                    ; mp_bpm, the byte after it, 125
    mov word [mp_mixrate], 11000
    mov byte [mp_master], 64        ; unity: the master volume is an
    ret                             ; ATTENUATOR, never a gain (mp_volsel)

; =============================================================================
; mp_volsel - a channel's output volume, through the MASTER volume, as the
;             volume table slice the mixer xlats through
; in:  AL = the channel's output volume 0..64
; out: AX = mp_voltab + vol' * 256, ZF = 0; or ZF = 1 when vol' is 0 and the
;      channel is silent this chunk. Preserves everything else.
;
; THE VOLUME TABLE IS NOT REBUILT, and that is the whole design (it is the
; one ModPlug's mixer had, SPEC.md 56.3): the master scales which of the 65
; slices a channel reads, so it costs ONE multiply per channel per CHUNK -
; up to 512 samples - where scaling the output would cost one per sample, and
; a rebuild would be 16,640 imuls every time a slider moved. At unity the
; multiply is skipped altogether, so the default path pays a compare.
; =============================================================================
mp_volsel:
    push cx
    mov ah, [mp_master]
    cmp ah, 64
    jae .unity
    mul ah                          ; AX = vol * master, <= 64 * 63
    mov cl, 6
    shr ax, cl                      ; AL = vol * master / 64
.unity:
    xor ah, ah
%if TRK_VSH                         ; the nearest ROW: vol' rounded to a
    add al, 1 << (TRK_VSH - 1)      ; multiple of 1 << TRK_VSH, once per
  %rep TRK_VSH                      ; channel per chunk and never per sample
    shr al, 1
  %endrep
%endif
    or al, al
    jz .out                         ; ZF = 1: silence
    mov cl, 8
    shl ax, cl
    add ax, mp_voltab - 256         ; row 1 is the table's first: never 0,
                                    ; so ZF = 0
.out:
    pop cx
    ret

; =============================================================================
; mp_load - parse + validate the blob at [mp_blobseg] (32-bit length in
; [mp_bloblen_hi]:[mp_bloblen_lo]), build the sample table and the volume
; tables, set mp_loaded = 1.
; out: CF=0 loaded; CF=1 AX = offset of a NUL error string. ES = DS.
; =============================================================================
mp_load:
    mov byte [mp_loaded], 0
    ; -- 1: L >= 1084 ------------------------------------------------------
    mov ax, [mp_bloblen_lo]
    sub ax, 1084
    mov ax, [mp_bloblen_hi]
    sbb ax, 0
    jc .e_notmod                ; a borrow out of the 32-bit L - 1084
    mov es, [mp_blobseg]
    ; -- 3: magic at 1080 in {M.K., M!K!, 4CHN, FLT4} ------------------------
    mov ax, [es:1080]
    mov dx, [es:1082]
    mov si, mp_magics
    mov cx, 4
.mg:
    cmp ax, [si]
    jne .mgn
    cmp dx, [si+2]
    je .magic
.mgn:
    add si, 4
    loop .mg
.e_notmod:
    mov ax, mpe_notmod
.err:
    push ds
    pop es
    stc
    ret
.magic:
    ; -- title: 20 hostile bytes -> mp_title, printable, NUL-terminated ------
    ; (the reads are `es lodsb`: DF = 0 is every callback's (SPEC.md 1))
    xor si, si
    mov di, mp_title
    mov cx, 20
.tl:
    es lodsb
    cmp al, 32
    jb .tdone                   ; NUL (or any control byte) ends the title
    cmp al, 126
    jbe .tkeep
    mov al, '.'
.tkeep:
    mov [di], al
    inc di
    loop .tl
.tdone:
    mov byte [di], 0
    ; -- 4/5: song length 1..128, restart < songlen else 0 -------------------
    mov al, [es:950]
    dec al                      ; 1..128 -> 0..127, the only values that
    js .e_song                  ; leave the sign clear
    inc ax
    mov [mp_songlen], al
    mov ah, [es:951]
    cmp ah, al
    jb .rsok
    xor ah, ah
.rsok:
    mov [mp_restart], ah
    ; -- 6: copy the order table, P = max over ALL 128 entries + 1 -----------
    mov si, 952
    mov di, mp_orders
    mov cx, 128
    xor dx, dx                  ; DL = running max, DH = 0
.ol:
    es lodsb
    mov [di], al
    inc di
    cmp al, dl
    jbe .onx
    mov dl, al
.onx:
    loop .ol
    xchg ax, dx
    inc ax                      ; AX = P (1..256)
    mov bp, ax                  ; BP = P, until the extent has passed
    ; extent = 1084 + 1024*P (32-bit), must be <= L
    call trk_tobytes            ; DX:AX = P<<10
    add ax, 1084
    adc dx, 0                   ; DX:AX = pattern-block end = sample start
    cmp dx, [mp_bloblen_hi]
    ja .e_trunc
    jb .extok
    cmp ax, [mp_bloblen_lo]
    jbe .extok
.e_trunc:
    mov ax, mpe_trunc
    jmp short .err
.e_song:
    mov ax, mpe_song
    jmp short .err
.extok:
    mov [mp_run_lo], ax         ; 32-bit running sample start offset
    mov [mp_run_hi], dx
    mov [mp_npat], bp           ; P is 1..256 and the count is a WORD for the
                                ; 256 (SPEC.md 45.5.1). It read AL while the
                                ; app refused any file over 128KB, because
                                ; 1084 + 1024*P <= 131072 forces P <= 126 -
                                ; a byte held it only by way of that cap
    ; -- the pattern windows: ceil(P / 32) SEG_SUBs, 64KB each or to the end
    mov si, mp_pwin
    mov ax, MP_PSEG
.pw:
    mov dx, [mp_blobseg]
    call mp_sub
    jc .e_mem
    mov [si], dx
    inc si
    inc si
    add ax, 2048
    sub bp, 32                  ; (BP = P is spent: mp_npat holds it)
    ja .pw
    ; -- 7..10: the 31 sample headers -> mp_smptab ---------------------------
    mov si, 20                  ; SI = the header in the blob, 30 bytes each
    mov di, mp_smptab           ; DI = its table entry; neither is written by
.sm:                            ; the body, so both just walk
    ; the start's paragraph and offset, from the running 32-bit start; the
    ; paragraph is made a window at .capok, once the sample is known to play
    mov ax, [mp_run_lo]
    mov dx, [mp_run_hi]
    mov bx, ax
    and bx, 15
    mov [di+MS_OFF], bx
    mov cx, 4
.sh4:
    shr dx, 1
    rcr ax, 1
    loop .sh4                   ; DX:AX = start >> 4, paragraphs
    or dx, dx
    jz .para
    mov ax, 0FFFFh              ; 1MB or more in: no SEG_SUB names it (only a
.para:                          ; hostile file, or a pool block's), unplayable
    mov [di+MS_SEG], ax         ; (the PARAGRAPH, until .capok)
    ; available = bytes remaining in the file from the start, capped 0xFFFF
    mov ax, [mp_bloblen_lo]
    mov dx, [mp_bloblen_hi]
    sub ax, [mp_run_lo]
    sbb dx, [mp_run_hi]
    jc .zavail                  ; start already past EOF: nothing here
    or dx, dx
    jz .haveav
    mov ax, 0xFFFF              ; >= 64K available: the cap below decides
    jmp short .haveav
.zavail:
    xor ax, ax
.haveav:
    xchg ax, bp                 ; BP = available
    ; length in words, big-endian -> DX:AX = bytes (17-bit), and the running
    ; start advances by this STATED length (the file layout)
    mov ax, [es:si+22]
    xchg al, ah
    xor dx, dx
    shl ax, 1
    rcl dx, 1                   ; DX:AX = stated byte length
    add [mp_run_lo], ax
    adc [mp_run_hi], dx
    ; effective length = min(stated, available, MP_MAXSMP)
    or dx, dx
    jnz .lenav                  ; stated >= 64K: available wins
    cmp ax, bp
    jb .lenset                  ; ...and so it does when it is the smaller
.lenav:
    mov ax, bp
.lenset:
    cmp ax, MP_MAXSMP
    jbe .capok
    mov ax, MP_MAXSMP
.capok:
    xchg ax, bp                 ; BP = elen
    ; the sample's WINDOW (KERN-MEGA-MEMORY-PLAN MC7): a SEG_SUB at its
    ; start's paragraph, 64KB or to the claim's end - blobseg + paragraph on
    ; a real-mode kernel. An unplayable one takes no LDT entry: the blob
    ; itself at 0, which nothing reads (MS_PLEN 0 is never indexed)
    mov ax, [di+MS_SEG]
    mov dx, [mp_blobseg]
    or bp, bp
    jz .nowin
    cmp ax, 0FFFFh
    je .unplay
    call mp_sub
    jnc .win
.e_mem:
    mov ax, trk_s_nomem         ; no LDT entry free: the claim goes with
    jmp .err                    ; this refusal, and every window with it
.unplay:
    xor bp, bp
.nowin:
    mov word [di+MS_OFF], 0
.win:
    mov [di+MS_SEG], dx
    ; finetune + volume
    mov al, [es:si+24]
    and al, 0x0F
    mov [di+MS_FINE], al
    mov al, [es:si+25]
    cmp al, 64
    jbe .vok
    mov al, 64
.vok:
    mov [di+MS_VOL], al
    ; loop start / length, words BE -> bytes, each capped at 0xFFFF
    mov cx, [es:si+26]
    xchg cl, ch
    shl cx, 1
    jnc .lsok
    mov cx, 0xFFFF              ; >64K start: lands >= plen -> loop disabled
.lsok:                          ; CX = ls bytes
    mov bx, [es:si+28]
    xchg bl, bh
    shl bx, 1
    jnc .llok
    mov bx, 0xFFFF
.llok:                          ; BX = ll bytes
    ; loop fix-ups on elen
    cmp cx, bp
    jae .oneshot                ; loop starts past the data: no loop
    mov ax, cx
    add ax, bx                  ; ls + ll (17-bit possible)
    jc .trim
    cmp ax, bp
    jbe .lfit
.trim:
    mov bx, bp
    sub bx, cx                  ; ll = elen - ls
    mov ax, bp                  ; loop end = elen
.lfit:
    or bx, bx
    jz .oneshot                 ; zero loop length: one-shot over full elen
    cmp ax, 2                   ; AX = loop end (ls+ll, or elen after .trim)
    jbe .oneshot                ; ft2 rule (ft2_load_mod.c:308): looping iff
                                ; loopStart + loopLength > 2 bytes - a
                                ; 1-word loop at a nonzero start DOES loop
    mov [di+MS_PLEN], ax        ; play length = loop end
    mov [di+MS_LLEN], bx
    mov [di+MS_LSTART], cx
    jmp short .snext
.oneshot:
    mov [di+MS_PLEN], bp
    xor ax, ax
    mov [di+MS_LLEN], ax
    mov [di+MS_LSTART], ax
.snext:
    add si, 30
    add di, MS_SZ
    cmp di, mp_smptab + 31 * MS_SZ
    jae .smdone
    jmp .sm
.smdone:
    push ds
    pop es
    call mp_vtbuild             ; the volume table, in the current
                                ; mode's format (SPEC.md 45.9)
    ; -- done ----------------------------------------------------------------
    mov word [mp_songpos], 0    ; ...and mp_row, the byte after it
    mov al, [mp_orders]
    mov [mp_pattern], al
    mov byte [mp_loaded], 1
    clc
    ret

; -----------------------------------------------------------------------------
; mp_vtbuild - the volume table for the current mode (SPEC.md 45.9, 45.4.1):
;   MP_VROWS rows of 256, row r being vol = r << TRK_VSH, r = 1..MP_VROWS
;   default: vt[vol][b] = (int8)b * vol >> 6 (+/-127; 16-bit accumulate,
;            out = 128 + (sum >> 2))
;   XT:      vt[vol][b] = (int8)b * vol >> 8 (+/-31; four channels sum in
;            a byte around the 0x80 bias - the output stage pre-scaled away)
; clobbers AX/BX/CX/DI
; -----------------------------------------------------------------------------
mp_vtbuild:
    mov di, mp_voltab
    mov ch, 1 << TRK_VSH        ; CH = the row's volume; row 1: silence is
    mov cl, 6                   ; not stored
    cmp byte [mp_xt], 0
    je .vt_v
    mov cl, 8
.vt_v:
    xor bx, bx                  ; BL = source byte 0..255
.vt_b:
    mov al, bl
    imul ch                     ; AX = (int8)b * vol
    sar ax, cl
    mov [di], al
    inc di
    inc bl
    jnz .vt_b
%if TRK_VSH
    add ch, 1 << TRK_VSH        ; one row per 1 << TRK_VSH volumes
%else
    inc ch
%endif
    cmp ch, 65
    jb .vt_v
    ret

; -----------------------------------------------------------------------------
; mp_setxt - set XT mode (AL = 0/1; SPEC.md 45.9) and rebuild the volume
; table to the mode's format when a module is loaded. UI context, playback
; stopped by the caller: the MP_VROWS * 256-imul rebuild (4,096 as shipped)
; is a deliberate short freeze on the machines the mode exists for. Clobbers AX/BX/CX/DI.
; -----------------------------------------------------------------------------
mp_setxt:
    mov [mp_xt], al
    cmp byte [mp_loaded], 0
    je .out
    call mp_vtbuild
.out:
    ret

; =============================================================================
; mp_start - reset the replayer and start playing
; in: AL = 0 play song from position 0 / 1 loop the current pattern
;          / 2 RESUME where a stop parked it (SPEC.md 45.17)
;
; MODE 2 IS WHAT MAKES PAUSE A PAUSE. trk_play_stop already parks songpos, the
; pattern and the row at the row the LISTENER last heard - it has to, or
; stopping jumps the display three seconds forward (SPEC.md 45.15) - and every
; play path then threw that away and started at position 0. Resume keeps all
; three, and keeps the SPEED and TEMPO with them: an Fxx earlier in the pattern
; is not on the row being resumed, so re-reading the row cannot put it back and
; a resumed song would run at 125 BPM until the next one.
;
; It is not a third [mp_ploop] value. That byte is a FLAG - two readers test it
; non-zero for "never leave this pattern" - so a 2 stored there would resume
; into a pattern loop, which is the shape of bug that assembles and sounds
; nearly right.
; =============================================================================
mp_start:
    cmp byte [mp_loaded], 0
    jne .ok
    ret
.ok:
    mov ah, al                  ; AH = the mode, kept across the wipe below
    cmp al, 2
    jne .mode
    xor al, al                  ; resume is not pattern loop - see the header
.mode:
    mov [mp_ploop], al
    or al, al
    jnz .keep
    cmp ah, 2
    je .keep                    ; ...and resume keeps the position too
    mov byte [mp_songpos], 0
.keep:
    ; zero the four channel records
    push ax
    push ds
    pop es
    cld
    mov di, mp_chans
    mov cx, (MP_CHSZ * 4) / 2
    xor ax, ax
    rep stosw
    pop ax
    cmp ah, 2
    je .tempo                   ; resume: the row, the speed and the tempo are
    mov byte [mp_row], 0        ; the ones that were playing
    mov word [mp_speed], (125 << 8) | 6 ; speed 6, BPM 125 (mp_init's word)
.tempo:
    xor ax, ax                      ; mp_tick, mp_patdel, mp_patdel2,
    mov [mp_tick], ax               ; mp_pbreak, mp_pbrow and mp_posjmp: six
    mov [mp_tick + 2], ax           ; bytes in a row (asserted at the bss)
    mov [mp_tick + 4], ax
    mov bl, [mp_songpos]
    xor bh, bh
    and bx, 127                 ; load-bearing, not hygiene: a Bxx row holds
                                ; songpos at param-1 (0xFF when the clamped
                                ; target is 0) for its remaining ticks, and
                                ; P pressed in that window reaches here -
                                ; unmasked it indexes 127 bytes past
                                ; mp_orders. Every orders byte names a
                                ; validated pattern (mp_load's P is the max
                                ; over all 128), so the mask is safe
    mov al, [mp_orders + bx]
    mov [mp_pattern], al
    mov [mp_curpos], bl         ; the position this row is IN (mp_nextrow)
    mov byte [mp_songend], 0
    call mp_calc_spt
    mov ax, [mp_spt]
    mov [mp_tickrem], ax
    call mp_readrow             ; row 0 tick 0 happens NOW; the first
    call mp_chupd               ; mp_gen samples already carry it
    mov byte [mp_playing], 1
    ret

; =============================================================================
; mp_stop
; =============================================================================
mp_stop:
    mov byte [mp_playing], 0
    xor ax, ax
    mov [mp_chvol], ax
    mov [mp_chvol + 2], ax
    mov [mp_chper], ax
    mov [mp_chper + 2], ax
    mov [mp_chper + 4], ax
    mov [mp_chper + 6], ax
    ret

; =============================================================================
; mp_setposn - AL = an ABSOLUTE order position, clamped to 0..songlen-1
;
; The scrubber's (SPEC.md 45.21): a click or a drag names a position, and
; expressing it as a delta would mean computing `target - current` from a
; [mp_songpos] the worker moves underneath it. It shares mp_setpos's tail, so
; the two cannot disagree about what a seek resets.
; =============================================================================
mp_setposn:
    cmp byte [mp_loaded], 0
    je mp_setpos.out
    mov ah, al
    cmp ah, [mp_songlen]
    jb mp_setpos.have
    jmp short mp_setpos.top

; =============================================================================
; mp_setpos - AL = signed delta to song position, clamped to 0..songlen-1
; =============================================================================
mp_setpos:
    cmp byte [mp_loaded], 0
    je .out
    mov ah, [mp_songpos]
    add ah, al                  ; signed byte math; clamp BOTH ends below
    js .wrap
    cmp ah, [mp_songlen]
    jb .have
.top:
    mov ah, [mp_songlen]
    dec ah
    jmp .have
.wrap:
    or al, al                   ; AL survives the add: sign set by a positive
    jns .top                    ; delta means 127+1 overflowed (songlen=128 -
    xor ah, ah                  ; the one legal length that can) - clamp to
                                ; songlen-1, not position 0
.have:
    mov [mp_songpos], ah
    mov [mp_curpos], ah         ; a seek is a new place to END from, too
    mov bl, ah
    xor bh, bh
    mov al, [mp_orders + bx]
    mov [mp_pattern], al
    xor ax, ax
    mov [mp_pbreak], ax             ; ...and mp_pbrow, the byte after it
    mov [mp_posjmp], al
    cmp byte [mp_playing], 0
    jne .out                    ; playing: the row chain continues there
    mov [mp_row], al
.out:
    ret

; =============================================================================
; mp_timeat - AL = an order position -> DX:AX = stream samples, at the current
; [mp_mixrate], from the top of the song to that position's first row; and
; [mp_speed]/[mp_bpm]/[mp_spt] left as they stand there, so a resume (mp_start
; mode 2) plays at the tempo the clock was priced at. The ORDER LIST is walked
; in sequence, every row priced speed * spt, an Fxx changing the tempo on its
; own row and a Dxx (or a Bxx, as a break to row 0) ending the pattern. The
; walk follows the order list and not the jump, and E6x/EEx are not modelled:
; exact for a song that plays its orders in order, an estimate for one that
; loops inside itself. Preserves all but AX, DX.
; =============================================================================
mp_timeat:
    push bx
    push cx
    push di
    push es
    mov [mp_tpos], al
    xor ax, ax
    mov [mp_tacc], ax
    mov [mp_tacc + 2], ax
    mov word [mp_speed], (125 << 8) | 6 ; speed 6, BPM 125 (mp_init's word)
    call mp_calc_spt
    xor bx, bx                  ; BL = the order, BH = the row it starts on
.ord:
    cmp bl, [mp_tpos]
    jae .done
    push bx
    xor bh, bh
    mov al, [mp_orders + bx]
    xor ah, ah
    cmp ax, [mp_npat]           ; mp_readrow's guard, for the same reason
    jb .pok
    xor ax, ax
.pok:
    call mp_patseg
    mov [mp_tbase], ax          ; (its own word: mp_patseg's note)
    pop bx
    mov al, bh
    mov bh, 0FFh                ; no break seen in this pattern yet
.row:
    push ax
    xor ah, ah
    mov cl, 4
    shl ax, cl
    add ax, [mp_tbase]
    mov di, ax                  ; ES:DI = the row's first cell
    mov ch, 4
.cell:
    mov al, [es:di + 2]
    and al, 0Fh
    mov cl, [es:di + 3]
    cmp al, 0Fh
    jne .nf
    or cl, cl
    jz .next                    ; F00 is a stop, not a tempo
    cmp cl, 20h
    jae .bpm
    mov [mp_speed], cl
    jmp short .next
.bpm:
    mov [mp_bpm], cl
    push bx
    call mp_calc_spt
    pop bx
    jmp short .next
.nf:
    cmp al, 0Bh
    jne .nd
    cmp bh, 0FFh
    jne .next
    mov bh, 0
    jmp short .next
.nd:
    cmp al, 0Dh
    jne .next
    mov al, cl                  ; BCD row, as mp_readrow's .fD
    shr al, 1
    shr al, 1
    shr al, 1
    shr al, 1
    mov ah, 10
    mul ah
    and cl, 0Fh
    add al, cl
    cmp al, 63
    jbe .dok
    xor al, al
.dok:
    mov bh, al
.next:
    add di, 4
    dec ch
    jnz .cell
    mov al, [mp_speed]          ; the row, at the tempo it set
    xor ah, ah
    mul word [mp_spt]
    add [mp_tacc], ax
    adc [mp_tacc + 2], dx
    pop ax
    cmp bh, 0FFh
    jne .brk
    inc al
    cmp al, 64
    jb .row
    mov bh, 0
.brk:
    inc bl
    jmp .ord
.done:
    mov ax, [mp_tacc]
    mov dx, [mp_tacc + 2]
    pop es
    pop di
    pop cx
    pop bx
    ret

; =============================================================================
; mp_mutetog - AL = channel 0..3
; =============================================================================
mp_mutetog:
    cmp al, 3
    ja .out
    mov bl, al
    xor bh, bh
    xor byte [mp_mute + bx], 1
.out:
    ret

; =============================================================================
; The position stamps (SPEC.md 45.15). Three routines, and the whole point of
; them is that mp_row is the row being MIXED: trk_feed keeps the ring topped
; up to TRK_RING - TRK_HALF, so on a 5,500 Hz XT mode stream the mixer is
; 2.2-3.0 s ahead of the card. Every readout that quotes mp_* is that far
; ahead of the music - measured, not modelled: press Enter and screendump
; 0.4 s later and the grid is already on row 21.
;
; A stamp is written where a row's first sample lands in the stream, and
; mp_at_pos answers with the stamp the DAC is inside. The app supplies
; [mp_stampbase] - the stream position mp_outbuf's first byte occupies - and
; that is the only thing the replayer needs to know about the stream.
; =============================================================================

; -----------------------------------------------------------------------------
; mp_stamp_at - record the current replayer state at stream position AX
; -----------------------------------------------------------------------------
mp_stamp_at:
    push ax
    push bx
    mov byte [mp_rowadv], 0
    mov bl, [mp_stw]
    and bl, MP_ST_MASK          ; the cursors are FREE-RUNNING bytes and are
    xor bh, bh                  ; masked here rather than stored masked: the
    shl bx, 1                   ; writer is trk_feed's lock-free worker and
    shl bx, 1                   ; the reader is the UI task, so both advances
    shl bx, 1                   ; have to be one indivisible `inc` - a
    shl bx, 1                   ; read-mask-store pair can rewind the other
    add bx, mp_stamps           ; task's (8086: shift one bit at a time)
    mov [bx + MP_SP_POS], ax
    mov al, [mp_pendpos]        ; the position as it was BEFORE this row's
    mov [bx + MP_SP_SPOS], al   ; effects ran - a Bxx parks the live one
    mov al, [mp_pendpat]
    mov [bx + MP_SP_PAT], al
    mov al, [mp_row]
    mov [bx + MP_SP_ROW], al
    mov al, [mp_bpm]
    mov [bx + MP_SP_BPM], al
    mov al, [mp_speed]
    mov [bx + MP_SP_SPD], al
    mov ax, [mp_chvol]
    mov [bx + MP_SP_VOL], ax
    mov ax, [mp_chvol + 2]
    mov [bx + MP_SP_VOL + 2], ax
    mov ax, [mp_hit]            ; ...and the strikes since the last stamp,
    mov [bx + MP_SP_HIT], ax    ; READ AND CLEARED: a strike belongs to the
    mov word [mp_hit], 0        ; row that made it and to no later one
    mov ax, [mp_hit + 2]
    mov [bx + MP_SP_HIT + 2], ax
    mov word [mp_hit + 2], 0
    inc byte [mp_stw]
    mov al, [mp_stw]
    sub al, [mp_str]            ; the ring is full: the next stamp overwrites
    cmp al, MP_ST_N             ; the oldest, so the reader moves with it. The
    jb .out                     ; display then runs LESS late than the music,
    inc byte [mp_str]           ; never early against it (SPEC.md 45.15)
.out:
    pop bx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mp_stamp - the same, at the position mp_gen's cursor has reached. Called
;            from inside mp_gen, where a row has just begun.
; -----------------------------------------------------------------------------
mp_stamp:
    push ax
    mov ax, [mp_outp]
    sub ax, mp_outbuf           ; bytes into this buffer...
    add ax, [mp_stampbase]      ; ...and where the buffer starts in the stream
    call mp_stamp_at
    pop ax
    ret

; -----------------------------------------------------------------------------
; mp_stclear - drop the history and seed it with the state at [mp_stampbase].
;              Called by the app when a stream's byte counter restarts.
; -----------------------------------------------------------------------------
mp_stclear:
    push ax
    xor ax, ax
    mov [mp_stw], ax                ; ...and mp_str, the byte after it
    mov [mp_hit], ax                ; strikes belong to the stream that made
    mov [mp_hit + 2], ax            ; them: a restart must not carry one over
    mov al, [mp_songpos]        ; no row has begun since mp_start, so the
    mov [mp_pendpos], al        ; live position IS the pending one
    mov al, [mp_pattern]
    mov [mp_pendpat], al
    mov ax, [mp_stampbase]
    call mp_stamp_at            ; ...which leaves stw = 1, str = 0: one stamp
    pop ax                      ; held, and it is the one being played
    ret

; -----------------------------------------------------------------------------
; mp_at_pos - in AX = the stream byte the card has reached (the driver's
;             free-running consumed count)
; out: SI = the stamp being heard. The read cursor only ever moves forward,
;      so this is O(rows crossed since the last frame) - normally 0 or 1.
;
; The comparison is the kernel's own wrap-safe idiom (sch_isr's wake scan):
; both counters are free-running 16-bit, the lead is bounded by the 16KB ring
; so the true difference can never reach 32768, and THE SIGN OF THE RESULT
; decides. It has to be `js` and not `jg`: jg is a signed compare of the two
; OPERANDS and so honours the overflow flag, which is precisely what modular
; arithmetic must ignore. With jg the reader stopped dead whenever consumed
; sat in the upper half of the range and the stamp in the lower - six seconds
; out of every twelve at the XT rate - and the display froze there and then
; jumped, which is what a field report of "the scroll updates every couple of
; seconds" looks like from the inside.
; -----------------------------------------------------------------------------
mp_at_pos:
    push ax
    push bx
    push cx
.adv:
    mov bl, [mp_stw]
    sub bl, [mp_str]            ; free-running distance, exact mod 256
    cmp bl, 1
    jbe .have                   ; str is the newest stamp there is
    mov bl, [mp_str]
    inc bl
    and bl, MP_ST_MASK
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, mp_stamps
    mov cx, [bx + MP_SP_POS]
    sub cx, ax                  ; wrap-safe: the SIGN of the result decides,
    jz .step                    ; and the card is exactly on this row
    jns .have                   ; ...positive: the row is still in the future
.step:
    inc byte [mp_str]
    jmp short .adv
.have:
    mov bl, [mp_str]
    and bl, MP_ST_MASK
    xor bh, bh
    shl bx, 1
    shl bx, 1
    shl bx, 1
    shl bx, 1
    add bx, mp_stamps
    mov si, bx
    pop cx
    pop bx
    pop ax
    ret

; =============================================================================
; mp_order - AL = order index -> AL = pattern number there
; =============================================================================
mp_order:
    mov bl, al
    xor bh, bh
    and bx, 127
    mov al, [mp_orders + bx]
    ret

; =============================================================================
; mp_insname - AL = instrument 1..31 -> ES:SI = its 22-byte name field in
; the blob (raw, not NUL-guaranteed), CF=1 none/invalid. CALLER restores ES.
; =============================================================================
mp_insname:
    cmp byte [mp_loaded], 0
    je .no
    or al, al
    jz .no
    cmp al, 31
    ja .no
    dec al
    xor ah, ah
    mov si, ax
    mov bx, ax
    mov cl, 5
    shl si, cl                  ; *32
    shl bx, 1                   ; *2
    sub si, bx                  ; *30
    add si, 20
    mov es, [mp_blobseg]
    clc
    ret
.no:
    stc
    ret

; =============================================================================
; mp_cellptr - in AL = row 0..63, AH = channel 0..3, DI = pattern number;
;              out ES:SI = that cell's four bytes, CF = 1 no module or out of
;              range. BX, CX clobbered. The face's spectrum reads the note the
;              listener is hearing through it (SPEC.md 45.21.5)
; =============================================================================
mp_cellptr:
    cmp byte [mp_loaded], 0
    je .no
    cmp al, 63
    ja .no
    cmp ah, 3
    ja .no
    cmp di, [mp_npat]
    jae .no
    call mp_cellp
    clc
    ret
.no:
    stc
    ret

; mp_cellp - the address arithmetic, unchecked (both callers have checked)
mp_cellp:
    push ax
    mov ax, di
    call mp_patseg
    mov si, ax                  ; SI = the pattern's first cell
    pop ax
    mov bl, al
    xor bh, bh
    mov cl, 4
    shl bx, cl                  ; row * 16
    add si, bx
    mov bl, ah
    xor bh, bh
    shl bx, 1
    shl bx, 1                   ; ch * 4
    add si, bx
    ret

; mp_patseg - pattern AX's window, and the offset of its first cell
; (KERN-MEGA-MEMORY-PLAN MC7): window p >> 5 of mp_load's eight, offset
; MP_POFF + 1024 * (p & 31). One shape on every kernel - the windows are
; SEG_SUBs, today's sums on a real-mode kernel - and next to no slower on the
; XT than the sum it replaces (22 bytes against 19; it runs once a row).
; THE OFFSET COMES BACK IN A REGISTER and each caller keeps its own: the UI
; task (mp_cellp, mp_timeat) and the worker (mp_readrow) both ask, and a
; shared word would hand one of them the other's pattern after a switch.
; in:  AX = a pattern number already checked against [mp_npat] (so AH = 0)
; out: ES = its window, AX = row 0 channel 0's offset in it; clobbers BX
mp_patseg:
    shl ax, 1
    shl ax, 1
    shl ax, 1                   ; AH = p >> 5, AL = (p & 31) x 8
    mov bl, ah
    xor bh, bh
    shl bx, 1
    mov es, [mp_pwin + bx]
    mov ah, al
    shr ah, 1
    mov al, MP_POFF             ; AX = (p & 31) x 1024 + MP_POFF
    ret

; mp_sub - DX = the blob (or any segment of ours), AX = a PARAGRAPH offset ->
; DX = an OSAPI_SEG SEG_SUB window there, 64KB or to the claim's end: DX + AX
; on a real-mode kernel. CF = 1 no LDT entry free (AX = the reason). Every
; other register kept
mp_sub:
    push bx
    push cx
    mov bl, SEG_SUB
    xor cx, cx
    call OSAPI_SEG
    pop cx
    pop bx
    ret

%ifndef TRK_STREAM_ONLY             ; the pattern view's, through trkui.inc's
                                    ; hex digits: not a player-only includer's
; =============================================================================
; mp_cell2txt - in AL = row 0..63, AH = channel 0..3, DI = pattern number;
; fills mp_celltxt with 'C-2 01 A0F' + NUL. CF=1 no module / out of range.
; =============================================================================
mp_cell2txt:
    cmp byte [mp_loaded], 0
    je .no
    cmp al, 63
    ja .no
    cmp ah, 3
    ja .no
    cmp di, [mp_npat]           ; DI = pattern number against the WORD count
    jae .no
    call mp_cellp               ; ES:SI = the cell
    ; decode
    mov al, [es:si]             ; b0
    mov ah, [es:si+1]           ; b1
    mov bl, [es:si+2]           ; b2
    mov cl, [es:si+3]           ; b3 = param
    push ds
    pop es
    mov ch, al
    and ch, 0xF0
    mov dl, bl
    push cx
    mov cl, 4
    shr dl, cl
    pop cx
    or ch, dl
    and ch, 0x1F                ; CH = sample 0..31
    and bl, 0x0F                ; BL = effect
    and al, 0x0F
    xchg al, ah                 ; AX = period (hi nibble from b0)
    mov di, mp_celltxt
    ; --- note ---
    or ax, ax
    jnz .note
    mov byte [di], '.'
    mov byte [di+1], '.'
    mov byte [di+2], '.'
    jmp .ins
.note:
    push bx
    push cx
    call mp_pfind               ; AX period -> BX = note index 0..35
    mov ax, bx
    mov bl, 12
    div bl                      ; AL = octave, AH = semitone
    mov dl, al
    mov al, ah
    xor ah, ah
    shl ax, 1
    mov si, ax
    mov al, [mp_ntab + si]
    mov [di], al
    mov al, [mp_ntab + si + 1]
    mov [di+1], al
    mov al, dl
    add al, '1'
    mov [di+2], al
    pop cx
    pop bx
.ins:
    mov byte [di+3], ' '
    mov al, ch
    or al, al
    jnz .insn
    mov byte [di+4], '.'
    mov byte [di+5], '.'
    jmp .fx
.insn:
    push di
    add di, 4
    call tui_hexb
    pop di
.fx:
    mov byte [di+6], ' '
    or bl, bl
    jnz .fxn
    or cl, cl
    jnz .fxn
    mov byte [di+7], '.'
    mov byte [di+8], '.'
    mov byte [di+9], '.'
    jmp .done
.fxn:
    xor bh, bh                  ; BL = the effect, masked above
    mov al, [tui_hexd + bx]
    mov [di+7], al
    mov al, cl
    push di
    add di, 8
    call tui_hexb
    pop di
.done:
    mov byte [di+10], 0
    clc
    ret
.no:
    stc
    ret
%endif

; mp_pfind - AX = period -> BX = note index 0..35 (first entry <= period;
; nonstandard periods match nearest below, per the ft2 loader)
mp_pfind:
    xor bx, bx
.l:
    cmp bx, 35
    jae .out
    push bx
    shl bx, 1
    cmp ax, [mp_pertab + bx]
    pop bx
    jae .out
    inc bx
    jmp .l
.out:
    ret

; =============================================================================
; mp_gen - render CX bytes (even, <= 2048) of unsigned 8-bit mono into
; mp_outbuf and advance the replayer. Silence when not playing.
; mp_genc - the same, CONTINUING at [mp_outp] rather than at the buffer's
; start: a half mixed in several pieces (SPEC.md 45.16.7), each stamped
; against the one [mp_stampbase] the first piece set. CX <= what is left.
; =============================================================================
mp_gen:
    mov word [mp_outp], mp_outbuf
mp_genc:
    cld
    push bp                     ; mp_mixch_xt keeps the frac step in BP
    push ds
    pop es
    or cx, cx
    jnz .have
    jmp .done
.have:
    cmp cx, 2048
    jbe .cxok
    mov cx, 2048
.cxok:
    mov [mp_need], cx
.big:
    mov cx, [mp_need]
    or cx, cx
    jz .done
    cmp byte [mp_playing], 0
    je .silence
    cmp byte [mp_loaded], 0
    je .silence
    ; chunk = min(need, tickrem, MP_CHUNK)
    mov ax, cx
    cmp ax, [mp_tickrem]
    jbe .c1
    mov ax, [mp_tickrem]
.c1:
    cmp ax, MP_CHUNK
    jbe .c2
    mov ax, MP_CHUNK
.c2:
    mov [mp_chunk], ax
    cmp byte [mp_xt], 0         ; XT mode mixes straight into the outbuf
    jne .xtmix                  ; (SPEC.md 45.9) - no zero, no convert
    ; zero the accumulator
    mov di, mp_mixbuf
    mov cx, ax
    xor ax, ax
    rep stosw
    ; mix the four channels
    mov word [mp_crec], mp_chans
    mov byte [mp_curc], 0
.mixc:
    call mp_mixch
    add word [mp_crec], MP_CHSZ
    inc byte [mp_curc]
    cmp byte [mp_curc], 4
    jb .mixc
    ; convert: out = 128 + (sum >> 2)
    mov si, mp_mixbuf
    mov di, [mp_outp]
    mov cx, [mp_chunk]
.cv:
    lodsw
    sar ax, 1
    sar ax, 1
    add ax, 128
    stosb
    loop .cv
.adv:
    mov [mp_outp], di
    mov ax, [mp_chunk]
    sub [mp_need], ax
    sub [mp_tickrem], ax
    jnz .big
    call mp_dotick              ; a tick boundary
    cmp byte [mp_rowadv], 0     ; ...and if a ROW began on it, stamp the
    je .norow                   ; stream byte its first sample lands on
    call mp_stamp               ; (SPEC.md 45.15); mp_stamp clears the flag
.norow:
    mov ax, [mp_spt]
    mov [mp_tickrem], ax
    jmp .big
.xtmix:
    mov byte [mp_first], 1      ; the first audible channel STORES the
    mov word [mp_crec], mp_chans; biased byte, later ones ADD (45.9)
    mov byte [mp_curc], 0
.xmc:
    call mp_mixch_xt
    add word [mp_crec], MP_CHSZ
    inc byte [mp_curc]
    cmp byte [mp_curc], 4
    jb .xmc
    cmp byte [mp_first], 0      ; nothing audible rendered: the chunk is
    je .xdone                   ; the bias alone
    mov di, [mp_outp]
    mov cx, [mp_chunk]
    mov al, 0x80
    rep stosb
.xdone:
    mov di, [mp_outp]
    add di, [mp_chunk]
    jmp .adv
.silence:
    mov di, [mp_outp]
    mov al, 0x80
    rep stosb                   ; CX = remaining need
    mov word [mp_need], 0
.done:
    push ds
    pop es
    pop bp
    ret

; -----------------------------------------------------------------------------
; mp_mixch - accumulate [mp_chunk] samples of channel [mp_crec] into
; mp_mixbuf (16-bit words). Advances the channel position; a muted or
; silent channel advances without fetching; an ended one-shot goes inactive.
; -----------------------------------------------------------------------------
mp_mixch:
    mov si, [mp_crec]
    cmp byte [si+MP_ACT], 0
    je .out
    ; limit + loop + step scratch
    mov ax, [si+MP_OFF]
    add ax, [si+MP_PLEN]
    mov [mp_climit], ax
    mov ax, [si+MP_LLEN]
    mov [mp_cloopl], ax
    mov ax, [si+MP_STEPI]
    mov [mp_cstepi], ax
    mov ax, [si+MP_STEPF]
    mov [mp_cstepf], ax
    ; silent? (muted channels keep their position moving)
    mov bl, [mp_curc]
    xor bh, bh
    cmp byte [mp_mute + bx], 0
    jne .silent
    mov al, [si+MP_OVOL]
    call mp_volsel              ; AX = the table slice, through the master
    jz .silent                  ; volume; ZF = 1 when it rounds to silence
    mov bx, ax
    ; the inner loop
    mov es, [si+MP_SEG]
    mov dx, [si+MP_POSF]
    mov cx, [mp_chunk]
    mov di, mp_mixbuf
    push si
    mov si, [si+MP_POSI]
.mx:
    mov al, [es:si]
    xlat                        ; AL = vt[vol][sample]
    cbw
    add [di], ax
    inc di
    inc di
    add dx, [mp_cstepf]
    adc si, [mp_cstepi]
    cmp si, [mp_climit]
    jae .wrap
.mnext:
    loop .mx
.mdone:
    mov ax, si
    pop si
    mov [si+MP_POSI], ax
    mov [si+MP_POSF], dx
    push ds
    pop es
.out:
    ret
.wrap:
    mov ax, [mp_cloopl]
    or ax, ax
    jz .oend
.wl:
    sub si, ax
    cmp si, [mp_climit]
    jae .wl
    jmp .mnext
.oend:
    mov ax, si
    pop si
    mov [si+MP_POSI], ax
    mov [si+MP_POSF], dx
    mov byte [si+MP_ACT], 0     ; one-shot ended mid-chunk
    push ds
    pop es
    ret
.silent:
    ; position += step * chunk, then wrap
    push si
    mov ax, [mp_cstepf]
    mul word [mp_chunk]         ; DX:AX = frac advance
    mov cx, dx
    pop si
    add ax, [si+MP_POSF]
    adc cx, 0
    mov [si+MP_POSF], ax
    push si
    mov ax, [mp_cstepi]
    mul word [mp_chunk]         ; DX:AX, DX = 0 (step*chunk bounded)
    pop si
    add ax, cx
    add ax, [si+MP_POSI]        ; cannot wrap: limit <= 64015, adv <= 1520
.swl:
    cmp ax, [mp_climit]
    jb .sst
    mov cx, [mp_cloopl]
    or cx, cx
    jz .soend
    sub ax, cx
    jmp .swl
.sst:
    mov [si+MP_POSI], ax
    ret
.soend:
    mov byte [si+MP_ACT], 0
    ret

; -----------------------------------------------------------------------------
; mp_mixch_xt - one channel's chunk in XT mode (SPEC.md 45.9), straight into
; the outbuf at [mp_outp]. [mp_first] = 1: this is the first audible channel,
; STORE 128 + vt[b]; 0: ADD vt[b]. The bounds check leaves the inner loop:
; one DIV cuts a conservative run ((limit-1-pos)/(stepint+1) samples cannot
; reach the limit), the run mixes unchecked, and only the boundary approach
; walks the checked/wrapping path a sample at a time. Muted/silent channels
; take mp_mixch's shared advance. BP carries the frac step as a register -
; never a memory base, so SS != DS cannot bite.
; -----------------------------------------------------------------------------
; -----------------------------------------------------------------------------
; MIXADD - one channel-sample of the XT mixer's ADD pass (PERFORMANCE.md Set
;          20, SPEC.md 45.9.4). %1 is this copy's PATCHED step immediate - a
;          LOCAL label. The STORE pass is MIXSTORE, below.
;
; in:  ES:SI = the sample, DS:BX = the volume-table slice (xlat), DI = the
;      output, DX = the fractional position, BP = the fractional step, DF = 0.
;      Advances SI, DI and DX; leaves CX alone, so the caller owns the loop.
;
; WHY THE STEP IS AN IMMEDIATE AND NOT A MEMORY OPERAND. On an 8088 the bus is
; EIGHT BITS: every byte fetched or accessed is 4 clocks and they serialise, so
; what a loop costs is its BYTE TRAFFIC - instruction bytes and data bytes
; alike - and not its instruction count. This body was 15 instruction bytes and
; 6 data bytes = 21 = 84 clocks, and 84 x 4 channels x 5,500 Hz is 38.7% of a
; 4.77MHz machine, which is what PERFORMANCE.md Set 20 profiled. The integer
; step is LOOP-INVARIANT and cost 2 of those data bytes as
; `adc si, [mp_cstepi]`; as an immediate it cost no read at all. SPEC.md
; 45.9.4 took it to 11 instruction bytes and 4 data bytes: `es lodsb` loads
; and steps SI in 2 bytes where `mov al, [es:si]` was 3, and the step is a
; sign-extended BYTE (at most 31,388 Hz / the mix rate - 5 at 5,500), patched
; as the step LESS ONE because lodsb has moved SI one already.
;
; mp_stepi_set patches every copy, once per channel per chunk - hundreds of
; samples before the prefetch queue could be holding a stale one, which is the
; only thing that makes self-modifying code delicate on this CPU.
; -----------------------------------------------------------------------------
%macro MIXADD 1
    es lodsb                        ; `mov al, [es:si]` in 2 bytes, not 3
    xlat
    add [di], al
    inc di
    add dx, bp
    db 0x83, 0xD6                   ; adc si, imm8 (sign-extended): the step
%1: db 0                            ; less one, patched by mp_stepi_set
%endmacro

; -----------------------------------------------------------------------------
; MIXSTORE - the STORE pass, with the segments SWAPPED (SPEC.md 45.9.4)
;
; in:  DS:SI = the sample, ES:BX = the volume-table slice, ES:DI = the
;      output, DX/BP as MIXADD; DF = 0. %1 is this copy's patched step,
;      which is the integer step LESS ONE: lodsb has already moved SI by one.
;
; The first audible channel WRITES, and a write is what the string
; instructions are for: `lodsb` is the old `mov al, [es:si]` in 1 byte
; instead of 3, and `stosb` is its `mov [di], al` / `inc di` in 1 instead of
; 3, against `es xlat` costing one byte more than a plain one. 11 instruction
; bytes and 3 data bytes a sample where the old store was 14 and 3: ~56 clocks
; against ~68 on an 8-bit bus. The ADD pass gains nothing from the same swap
; - `add [es:di], al` pays the byte `mov` saved - so MIXADD keeps DS ours.
; -----------------------------------------------------------------------------
%macro MIXSTORE 1
    lodsb
    es xlatb
    add al, 0x80
    stosb
    add dx, bp
    db 0x83, 0xD6                   ; adc si, imm8 (sign-extended): the
%1: db 0                            ; step less one, patched by mp_stepi_set
%endmacro

; -----------------------------------------------------------------------------
; mp_stepi_set - AL = the integer step (< 128, see MIXADD), into every
;                MIXADD and MIXSTORE copy LESS ONE, because both load with
;                a lodsb that steps one itself. Preserves every register.
; -----------------------------------------------------------------------------
mp_stepi_set:                       ; STRAIGHT LINE, not a table walk: this runs
    dec ax                          ; once per channel per chunk (up to 512
    mov [mp_mixch_xt.pa0], al       ; samples) and the loop it replaced profiled
    mov [mp_mixch_xt.pa1], al       ; at 3.1% of the whole machine. `mov
    mov [mp_mixch_xt.pa2], al       ; [imm16], al` is the accumulator-direct
    mov [mp_mixch_xt.pa3], al       ; form - 3 instruction bytes and a 1-byte
    mov [mp_mixch_xt.pa4], al       ; write, 14 clocks - so eighteen of them are
    mov [mp_mixch_xt.pa5], al       ; ~250, and it touches no register but AX,
    mov [mp_mixch_xt.pa6], al       ; which the inc gives back
    mov [mp_mixch_xt.pa7], al
    mov [mp_mixch_xt.par], al
    mov [mp_mixch_xt.ps0], al
    mov [mp_mixch_xt.ps1], al
    mov [mp_mixch_xt.ps2], al
    mov [mp_mixch_xt.ps3], al
    mov [mp_mixch_xt.ps4], al
    mov [mp_mixch_xt.ps5], al
    mov [mp_mixch_xt.ps6], al
    mov [mp_mixch_xt.ps7], al
    mov [mp_mixch_xt.psr], al
    inc ax
    ret

mp_mixch_xt:
    mov si, [mp_crec]
    cmp byte [si+MP_ACT], 0
    je .ret0
    mov ax, [si+MP_OFF]
    add ax, [si+MP_PLEN]
    mov [mp_climit], ax
    mov ax, [si+MP_LLEN]
    mov [mp_cloopl], ax
    mov ax, [si+MP_STEPI]
    mov [mp_cstepi], ax
    call mp_stepi_set           ; ...and into every MIXADD/MIXSTORE copy, once per
    mov ax, [si+MP_STEPF]       ; channel rather than once per sample
    mov [mp_cstepf], ax
    mov bl, [mp_curc]
    xor bh, bh
    cmp byte [mp_mute + bx], 0
    jne mp_mixch.silent         ; the shared advance-only path: same scratch,
    mov al, [si+MP_OVOL]        ; same [mp_crec] in SI, ends in ret
    call mp_volsel
    jz mp_mixch.silent
    mov bx, ax                  ; BX = the volume table slice (xlat)
    mov es, [si+MP_SEG]
    mov dx, [si+MP_POSF]
    mov bp, [mp_cstepf]         ; BP = frac step, register-resident
    mov di, [mp_outp]
    mov cx, [mp_chunk]          ; CX = samples remaining
    push si
    mov si, [si+MP_POSI]
.runs:
    mov ax, [mp_climit]         ; conservative unchecked run
    dec ax
    sub ax, si
    jb .edge                    ; at/past limit-1: checked path decides
    push cx
    push dx
    xor dx, dx
    mov cx, [mp_cstepi]
    inc cx                      ; stepint+1 >= step always, so n samples
    div cx                      ; cannot reach the limit
    pop dx
    pop cx
    or ax, ax
    jz .edge
    cmp ax, cx
    jbe .runn
    mov ax, cx
.runn:
    sub cx, ax
    xchg cx, ax                 ; CX = run length, AX = remaining
    push ax
    mov ax, cx                  ; the run is walked EIGHT samples at a time
    shr cx, 1                   ; and then the 0..7 that are left, which
    shr cx, 1                   ; amortises `loop` - 17 clocks and a flushed
    shr cx, 1                   ; prefetch queue - over eight (SPEC.md
    and ax, 7                   ; 45.9.4; it was four, PERFORMANCE.md Set
    mov [mp_crem], ax           ; 20: on an 8-bit bus the bytes ARE the cost)
    cld                         ; both passes load with lodsb
    cmp byte [mp_first], 0
    je .addq
    push ax                     ; the 0..7 remainder, off the stack below:
    push ds                     ; nothing of ours is readable once the
    push es                     ; segments swap (SPEC.md 45.9.4) - DS the
    pop ds                      ; sample for lodsb, ES us for the table and
    pop es                      ; for stosb
    jcxz .strem
.stq:
    MIXSTORE .ps0             ; store pass: out = 128 + vt[b]
    MIXSTORE .ps1
    MIXSTORE .ps2
    MIXSTORE .ps3
    MIXSTORE .ps4
    MIXSTORE .ps5
    MIXSTORE .ps6
    MIXSTORE .ps7
    loop .stq
.strem:
    pop cx
    jcxz .stx
.stl:
    MIXSTORE .psr
    loop .stl
.stx:
    push ds                     ; ...and back: DS us, ES the sample, which
    push es                     ; is what .runs, .edge and .fin read
    pop ds
    pop es
    jmp .rejoin
.addq:
    jcxz .addrem
.addq1:
    MIXADD .pa0           ; add pass: out += vt[b]
    MIXADD .pa1
    MIXADD .pa2
    MIXADD .pa3
    MIXADD .pa4
    MIXADD .pa5
    MIXADD .pa6
    MIXADD .pa7
    loop .addq1
.addrem:
    mov cx, [mp_crem]
    jcxz .rejoin
.addl:
    MIXADD .par
    loop .addl
.rejoin:
    pop cx                      ; CX = remaining
    or cx, cx
    jnz .runs
    jmp .fin
.edge:
    cmp si, [mp_climit]         ; the boundary approach, one checked sample
    jae .wrap
    mov al, [es:si]
    xlat
    cmp byte [mp_first], 0
    je .eadd
    add al, 0x80
    mov [di], al
    jmp .estep
.eadd:
    add [di], al
.estep:
    inc di
    add dx, bp
    adc si, [mp_cstepi]
    dec cx                      ; one sample consumed: recut the run. NOT
    jz .fin                     ; `loop` - the unrolled bodies put .runs past
    jmp .runs                   ; its 128-byte reach
.wrap:
    mov ax, [mp_cloopl]
    or ax, ax
    jz .oend
.wl:
    sub si, ax
    cmp si, [mp_climit]
    jae .wl
    jmp .runs                   ; wrapped, nothing consumed: recut
.fin:
    mov ax, si
    pop si
    mov [si+MP_POSI], ax
    mov [si+MP_POSF], dx
    mov byte [mp_first], 0      ; this channel rendered: later ones add
    push ds
    pop es
    ret
.oend:                          ; one-shot ended mid-chunk
    push ds
    pop es                      ; BEFORE any stosb: ES was the sample seg
    cmp byte [mp_first], 0
    je .of
    mov al, 0x80                ; the store channel owes the bias under
    rep stosb                   ; the tail it never rendered
    mov byte [mp_first], 0
.of:
    pop si
    mov byte [si+MP_ACT], 0
.ret0:
    ret

; =============================================================================
; The replayer: one tick
; =============================================================================
mp_dotick:
    cmp byte [mp_playing], 0
    je .out
    inc byte [mp_tick]
    mov al, [mp_tick]
    cmp al, [mp_speed]
    jb .pertick
    mov byte [mp_tick], 0
    ; pattern delay (EEx): transfer, then hold held rows
    mov al, [mp_patdel]
    or al, al
    jz .nd
    mov [mp_patdel2], al
    mov byte [mp_patdel], 0
.nd:
    mov al, [mp_patdel2]
    or al, al
    jz .advance
    dec al
    mov [mp_patdel2], al
    or al, al
    jz .advance
    jmp .upd                    ; held row: no note re-read
.advance:
    call mp_nextrow
    cmp byte [mp_songend], 0    ; the order list went back (mp_nextrow): with
    je .onrow                   ; [mp_endstop] set that is F00's exit - the
    mov byte [mp_songend], 0    ; replayer stops, mp_gen pads silence and the
    cmp byte [mp_endstop], 0    ; worker latches trk_ended once the card has
    je .onrow                   ; played the tail - and without it the song
    mov byte [mp_playing], 0    ; loops as it always did (SPEC.md 45.21.3)
    ret
.onrow:
    mov al, [mp_songpos]        ; BEFORE the effects: a Bxx parks songpos at
    mov [mp_pendpos], al        ; target-1 for the rest of its row (mp_start's
    mov al, [mp_pattern]        ; note), and a stamp taken after mp_readrow
    mov [mp_pendpat], al        ; would carry that instead of the position
    call mp_readrow             ; this row actually belongs to
    mov byte [mp_rowadv], 1     ; mp_gen stamps it where it stands in the
    jmp .upd                    ; output (SPEC.md 45.15)
.pertick:
    call mp_tickfx
.upd:
    call mp_chupd
.out:
    ret

; -----------------------------------------------------------------------------
; mp_nextrow - row/position advance (the ft2 getNextPos shape)
; -----------------------------------------------------------------------------
mp_nextrow:
    mov al, [mp_row]
    inc al
    cmp byte [mp_pbreak], 0
    je .nf
    mov al, [mp_pbrow]          ; E6x: jump within this pattern
    mov byte [mp_pbreak], 0
.nf:
    cmp byte [mp_posjmp], 0
    jne .adv
    cmp al, 64
    jb .set
.adv:
    mov al, [mp_pbrow]
    mov word [mp_pbrow], 0      ; ...and mp_posjmp, the byte after it
    cmp al, 64
    jb .r0
    xor al, al
.r0:
    cmp byte [mp_ploop], 0      ; pattern-loop mode: never leave the pattern
    jne .set
    inc byte [mp_songpos]
    mov ah, [mp_songpos]
    cmp ah, [mp_songlen]
    jb .pat
    mov ah, [mp_restart]
    mov [mp_songpos], ah
.pat:
    cmp ah, [mp_curpos]         ; THE SONG IS OVER when the order list goes
    ja .fwd                     ; BACK - the wrap to the restart position
    mov byte [mp_songend], 1    ; above, or a Bxx to where we already are or
.fwd:                           ; were. A replayer that only knew F00 never
    mov [mp_curpos], ah         ; ended at all, and a playlist hangs off this
    push ax
    mov bl, [mp_songpos]
    xor bh, bh
    mov al, [mp_orders + bx]
    mov [mp_pattern], al
    pop ax
.set:
    mov [mp_row], al
    ret

; -----------------------------------------------------------------------------
; mp_readrow - tick 0: read the four cells of (pattern, row), trigger notes,
; run tick-0 effects
; -----------------------------------------------------------------------------
mp_readrow:
    ; ES = pattern segment for the whole row
    mov al, [mp_pattern]
    xor ah, ah                  ; defense-in-depth (the hostile-blob rule):
    cmp ax, [mp_npat]           ; no state corruption may ever select a
    jb .pok                     ; pattern segment past the validated extent.
    xor ax, ax                  ; The count is a word, so this compare is one
.pok:                           ; too - a byte compare against P = 256 reads
                                ; as 0 and forces EVERY pattern to 0
    call mp_patseg
    mov [mp_pbase], ax          ; the worker's own (mp_patseg's note)
    mov word [mp_crec], mp_chans
    mov byte [mp_curc], 0
.ch:
    mov di, [mp_crec]
    ; SI = cell
    mov al, [mp_row]
    xor ah, ah
    mov cl, 4
    shl ax, cl
    mov si, ax
    mov al, [mp_curc]
    xor ah, ah
    shl ax, 1
    shl ax, 1
    add si, ax
    add si, [mp_pbase]
    ; decode into mp_wper / mp_wsmp / MP_EFF / MP_PARM
    mov al, [es:si]             ; b0
    mov ah, [es:si+1]
    mov bl, [es:si+2]
    mov cl, [es:si+3]
    mov ch, al
    and ch, 0xF0
    mov dl, bl
    push cx
    mov cl, 4
    shr dl, cl
    pop cx
    or ch, dl
    and ch, 0x1F
    mov [mp_wsmp], ch
    and bl, 0x0F
    mov [di+MP_EFF], bl
    mov [di+MP_PARM], cl
    and al, 0x0F
    xchg al, ah
    mov [mp_wper], ax
    ; --- EDx (x>0): store the whole cell, skip note+instrument now ---------
    cmp bl, 0x0E
    jne .noted
    mov al, cl
    and al, 0xF0
    cmp al, 0xD0
    jne .noted
    mov al, cl
    and al, 0x0F
    jz .noted                   ; ED0 = play normally
    mov ax, [mp_wper]
    mov [di+MP_DPER], ax
    mov al, [mp_wsmp]
    mov [di+MP_DSMP], al
    jmp .fx0                    ; note delay: nothing else happens at tick 0
.noted:
    ; --- instrument: set current sample + reset volume ----------------------
    mov al, [mp_wsmp]
    or al, al
    jz .noinst
    mov [di+MP_SMP], al
    push bx
    call mp_smpent              ; AL 1..31 -> BX = sample table entry
    mov al, [bx+MS_VOL]
    mov [di+MP_VOL], al
    pop bx
.noinst:
    ; --- note ---------------------------------------------------------------
    mov ax, [mp_wper]
    or ax, ax
    jz .fx0
    cmp bl, 3                   ; 3xx/5xy: set the porta target, no retrigger
    je .porta
    cmp bl, 5
    je .porta
    ; 9xx computes the start offset before the trigger
    xor cx, cx
    cmp bl, 9
    jne .trig
    mov cl, [di+MP_PARM]
    or cl, cl
    jz .offold
    mov [di+MP_OFFM], cl
.offold:
    mov cl, [di+MP_OFFM]
    xor ch, ch
    push ax
    mov ax, cx
    mov cl, 8
    shl ax, cl                  ; offset memory << 8 = start bytes
    mov cx, ax
    pop ax
.trig:
    call mp_trig
    jmp .fx0
.porta:
    call mp_pclamp              ; AX -> clamped 113..856
    mov [di+MP_TARG], ax
.fx0:
    ; --- tick-0 effects -----------------------------------------------------
    mov bl, [di+MP_EFF]
    mov cl, [di+MP_PARM]
    cmp bl, 3
    je .f3
    cmp bl, 4
    je .f4
    cmp bl, 7
    je .f7
    cmp bl, 0x0B
    je .fB
    cmp bl, 0x0C
    je .fC
    cmp bl, 0x0D
    je .fD
    cmp bl, 0x0E
    je .fE
    cmp bl, 0x0F
    je .fF
    jmp .fxdone
.f3:
    or cl, cl
    jz .fxdone
    mov [di+MP_PSPD], cl
    jmp .fxdone
.f4:                            ; 4xy and 7xy store the same sticky
    lea si, [di+MP_VIBC]            ; nibbles into their own byte: SI names
    jmp short .f47                  ; it (SI is the row's cell pointer, read
.f7:                                ; out already and recomputed per channel)
    lea si, [di+MP_TREC]
.f47:
    mov al, cl
    and al, 0xF0
    jz .f47y
    mov ah, [si]
    and ah, 0x0F
    or ah, al
    mov [si], ah
.f47y:
    mov al, cl
    and al, 0x0F
    jz .fxdone
    mov ah, [si]
    and ah, 0xF0
    or ah, al
    mov [si], ah
    jmp .fxdone
.fB:
    mov word [mp_pbrow], 0100h  ; Bxx position jump: row 0, and mp_posjmp
    cmp byte [mp_ploop], 0      ; pattern-loop mode never leaves the pattern
    jne .fxdone                 ; (mp_nextrow's contract): Bxx restarts the
                                ; looped pattern from row 0, and the songpos
                                ; store is SKIPPED - the advance never ++s
                                ; it back, so param-1 (0xFF for a clamped
                                ; target of 0) would park there forever
    mov al, cl
    cmp al, [mp_songlen]
    jb .bok
    xor al, al
.bok:
    dec al                      ; songpos = target - 1; the advance ++s it
    mov [mp_songpos], al
    jmp .fxdone
.fC:
    mov al, cl                  ; Cxx set volume
    cmp al, 64
    jbe .cok
    mov al, 64
.cok:
    mov [di+MP_VOL], al
    jmp .fxdone
.fD:
    mov al, cl                  ; Dxx pattern break, BCD row
    push cx
    mov cl, 4
    shr al, cl
    pop cx
    mov ah, 10
    mul ah
    mov ah, cl
    and ah, 0x0F
    add al, ah
    cmp al, 63
    jbe .dok
    xor al, al
.dok:
    mov [mp_pbrow], al
    mov byte [mp_posjmp], 1
    jmp .fxdone
.fE:
    mov al, cl
    and cl, 0x0F                ; CL = x
    xor al, cl                  ; AL = sub << 4, unshifted: compared as is
    cmp al, 0x10
    je .e1
    cmp al, 0x20
    je .e2
    cmp al, 0x60
    je .e6
    cmp al, 0xA0
    je .eA
    cmp al, 0xB0
    je .eB
    cmp al, 0xC0
    je .eC
    cmp al, 0xE0
    je .eE
    jmp .fxdone
.e1:
    xor ch, ch                  ; fine porta up: the period LESS x, which is
    neg cx                      ; the same 16 bits as adding -x
    jmp short .e12
.e2:
    xor ch, ch                  ; fine porta down
.e12:
    mov ax, [di+MP_PER]
    add ax, cx
    call mp_pclamp
    mov [di+MP_PER], ax
    jmp .fxdone
.e6:
    or cl, cl                   ; E60: set loop start
    jnz .e6j
    mov al, [mp_row]
    mov [di+MP_LROW], al
    jmp .fxdone
.e6j:
    mov al, [di+MP_LCNT]
    or al, al
    jnz .e6c
    mov [di+MP_LCNT], cl        ; first pass: arm the counter, jump
    jmp .e6go
.e6c:
    dec al
    mov [di+MP_LCNT], al
    or al, al
    jz .fxdone                  ; loop spent
.e6go:
    mov al, [di+MP_LROW]
    mov [mp_pbrow], al
    mov byte [mp_pbreak], 1
    jmp .fxdone
.eA:
    mov al, [di+MP_VOL]         ; fine vol up
    add al, cl
    cmp al, 64
    jbe .eas
    mov al, 64
.eas:
    mov [di+MP_VOL], al
    jmp .fxdone
.eB:
    mov al, [di+MP_VOL]         ; fine vol down
    sub al, cl
    jnc .ebs
    xor al, al
.ebs:
    mov [di+MP_VOL], al
    jmp .fxdone
.eC:
    or cl, cl                   ; EC0: cut now
    jnz .fxdone
    mov byte [di+MP_VOL], 0
    jmp .fxdone
.eE:
    cmp byte [mp_patdel2], 0    ; EEx pattern delay (not while held)
    jne .fxdone
    or cl, cl
    jz .fxdone
    inc cl
    mov [mp_patdel], cl
    jmp .fxdone
.fF:
    or cl, cl                   ; F00 = stop
    jnz .fs
    mov byte [mp_playing], 0
    jmp .fxdone
.fs:
    cmp cl, 0x20
    jae .fbpm
    mov [mp_speed], cl
    jmp .fxdone
.fbpm:
    mov [mp_bpm], cl
    call mp_calc_spt
.fxdone:
    ; defaults: what the mixer hears this tick
    mov ax, [di+MP_PER]
    mov [di+MP_OPER], ax
    mov al, [di+MP_VOL]
    mov [di+MP_OVOL], al
    add word [mp_crec], MP_CHSZ
    inc byte [mp_curc]
    cmp byte [mp_curc], 4
    jae .rowdone
    jmp .ch
.rowdone:
    push ds
    pop es
    ret

; -----------------------------------------------------------------------------
; mp_smpent - AL = sample number 1..31 -> BX = its table entry
; -----------------------------------------------------------------------------
mp_smpent:
    push ax
    push cx
    dec al
    xor ah, ah
    mov bx, ax
    mov cl, 3
    shl ax, cl                  ; *8
    shl bx, 1
    shl bx, 1                   ; *4
    add bx, ax                  ; *12
    add bx, mp_smptab
    pop cx
    pop ax
    ret

; -----------------------------------------------------------------------------
; mp_pclamp - AX = period -> clamped to [113..856]
; -----------------------------------------------------------------------------
mp_pclamp:
    cmp ax, 113
    jae .lo
    mov ax, 113
.lo:
    cmp ax, 856
    jbe .out
    mov ax, 856
.out:
    ret

; -----------------------------------------------------------------------------
; mp_trig - trigger a note on channel DI: AX = raw period, CX = sample start
; offset (9xx; 0 otherwise). Loads the channel's sample fields from its
; current instrument, resets position and the vibrato/tremolo phases.
; -----------------------------------------------------------------------------
mp_trig:
    call mp_pclamp
    mov [di+MP_PER], ax
    mov byte [di+MP_VIBP], 0
    mov byte [di+MP_TREP], 0
    mov al, [di+MP_SMP]
    or al, al
    jz .dead
    cmp al, 31
    ja .dead
    push bx
    call mp_smpent
    mov ax, [bx+MS_SEG]
    mov [di+MP_SEG], ax
    mov ax, [bx+MS_OFF]
    mov [di+MP_OFF], ax
    mov ax, [bx+MS_PLEN]
    mov [di+MP_PLEN], ax
    mov dx, [bx+MS_LLEN]
    mov [di+MP_LLEN], dx
    pop bx
    or ax, ax
    jz .dead                    ; zero-length sample: silence, never indexed
    cmp cx, ax
    jae .dead                   ; 9xx start past the data: silence (no wrap)
    mov ax, [di+MP_OFF]
    add ax, cx
    mov [di+MP_POSI], ax
    mov word [di+MP_POSF], 0
    mov byte [di+MP_ACT], 1
    push bx                     ; the needle's impulse (SPEC.md 45.12.1), on
    mov bl, [mp_curc]           ; the SUCCESS path only - a trigger that fell
    xor bh, bh                  ; through to .dead makes no sound and must
    mov byte [mp_hit + bx], 1   ; light nothing. Here rather than at the three
    pop bx                      ; call sites because this is the one place a
    ret                         ; note actually starts: the initial trigger,
                                ; EDx's delayed one and E9x's retrigger all
                                ; arrive through it, each inside a loop that
                                ; maintains [mp_curc]
.dead:
    mov byte [di+MP_ACT], 0
    ret

; -----------------------------------------------------------------------------
; mp_tickfx - ticks 1..speed-1: the per-tick effects, all four channels
; -----------------------------------------------------------------------------
mp_tickfx:
    mov word [mp_crec], mp_chans
    mov byte [mp_curc], 0
.ch:
    mov di, [mp_crec]
    ; defaults first; the handlers below override
    mov ax, [di+MP_PER]
    mov [di+MP_OPER], ax
    mov al, [di+MP_VOL]
    mov [di+MP_OVOL], al
    mov bl, [di+MP_EFF]
    mov cl, [di+MP_PARM]
    or bl, bl                   ; 0xy stays inline: the empty cell is most of
    jz .f0                      ; every song, and it pays no table call
    xor bh, bh
    shl bx, 1
    call [mp_tfxtab - 2 + bx]   ; 1..F: a near proc each, DI = the channel,
    jmp short .next             ; CL = the parameter
.f0:
    or cl, cl                   ; 0xy arpeggio (000 = empty cell)
    jz .next
    call mp_arp
.next:
    add word [mp_crec], MP_CHSZ
    inc byte [mp_curc]
    cmp byte [mp_curc], 4
    jae .done
    jmp .ch
.done:
    ret

; mp_tfxtab - mp_tickfx's effects 1..F. A table and not a compare ladder:
; the ladder was ten compares to reach Exy and a `jmp .next` behind every
; handler; here the handlers that are a routine already ARE the entry
mp_tfxtab:
    dw mp_tfx1, mp_tfx2, mp_portastep, mp_vibrato, mp_tfx5, mp_tfx6
    dw mp_tremolo, mp_tfx0, mp_tfx0, mp_volslide, mp_tfx0, mp_tfx0
    dw mp_tfx0, mp_tfxE, mp_tfx0

mp_tfx1:
    xor ch, ch                  ; 1xx porta up: the period LESS xx, the same
    neg cx                      ; 16 bits as adding -xx
    jmp short mp_tfx2.add
mp_tfx2:
    xor ch, ch                  ; 2xx porta down
.add:
    mov ax, [di+MP_PER]
    add ax, cx
    call mp_pclamp
    mov [di+MP_PER], ax
    mov [di+MP_OPER], ax
    ret
mp_tfx5:
    call mp_portastep           ; 5xy = porta (memory) + volume slide xy
    jmp mp_volslide
mp_tfx6:
    call mp_vibrato             ; 6xy = vibrato (memory) + volume slide xy
    jmp mp_volslide

mp_tfxE:
    mov al, cl
    and cl, 0x0F                ; CL = x
    xor al, cl                  ; AL = sub << 4, compared unshifted
    cmp al, 0x90
    je .e9
    cmp al, 0xC0
    je .eC
    cmp al, 0xD0
    jne mp_tfx0
    cmp cl, [mp_tick]           ; EDx delayed trigger at tick x
    jne mp_tfx0
    mov al, [di+MP_DSMP]
    or al, al
    jz .edper
    cmp al, 31
    ja .edper
    mov [di+MP_SMP], al
    call mp_smpent
    mov al, [bx+MS_VOL]
    mov [di+MP_VOL], al
    mov [di+MP_OVOL], al
.edper:
    mov ax, [di+MP_DPER]
    or ax, ax
    jz mp_tfx0
    xor cx, cx
    call mp_trig
    mov ax, [di+MP_PER]
    mov [di+MP_OPER], ax
    ret
.e9:
    or cl, cl                   ; E9x retrig every x ticks
    jz mp_tfx0
    mov al, [mp_tick]
    xor ah, ah
    div cl
    or ah, ah
    jnz mp_tfx0
    mov ax, [di+MP_PER]
    xor cx, cx
    jmp mp_trig
.eC:
    cmp cl, [mp_tick]           ; ECx note cut at tick x
    jne mp_tfx0
    mov byte [di+MP_VOL], 0
    mov byte [di+MP_OVOL], 0
mp_tfx0:                        ; 8, 9, B, C, D, F: nothing per tick
    ret

; --- per-tick effect bodies (DI = channel record; may clobber AX/CX/DX/SI) -----

; Axy / 5xy / 6xy volume slide: x up (wins), else y down; clamp 0..64
mp_volslide:
    mov al, [di+MP_PARM]
    mov ah, al
    mov cl, 4
    shr ah, cl
    and al, 0x0F
    mov dl, [di+MP_VOL]
    or ah, ah
    jz .down
    add dl, ah
    cmp dl, 64
    jbe .st
    mov dl, 64
    jmp .st
.down:
    sub dl, al
    jnc .st
    xor dl, dl
.st:
    mov [di+MP_VOL], dl
    mov [di+MP_OVOL], dl
    ret

; 3xx tone portamento step toward MP_TARG
mp_portastep:
    mov ax, [di+MP_PER]
    mov dx, [di+MP_TARG]
    or dx, dx
    jz .out                     ; no target yet
    mov cl, [di+MP_PSPD]        ; load the speed BEFORE the compare: an XOR
    xor ch, ch                  ; between cmp and jb clears CF and turns the
    cmp ax, dx                  ; slide-down branch into dead code (every
    je .out                     ; glide toward a larger period snapped)
    jb .up                      ; period below target: slide down (larger)
    sub ax, cx
    jc .snap
    cmp ax, dx
    jae .st
.snap:
    mov ax, dx
    jmp .st
.up:
    add ax, cx
    cmp ax, dx
    jbe .st
    mov ax, dx
.st:
    mov [di+MP_PER], ax
    mov [di+MP_OPER], ax
.out:
    ret

; 7xy tremolo: delta = (vibtab[(pos>>2)&31] * depth) >> 6 on OVOL only
mp_tremolo:
    lea si, [di+MP_TREP]
    mov cl, 6
    jmp short mp_wave
; 4xy vibrato: delta = (vibtab[(pos>>2)&31] * depth) >> 7 on OPER only
mp_vibrato:
    lea si, [di+MP_VIBP]
    mov cl, 7
; mp_wave - the two are one walk of the same table: SI -> the position byte,
; [si+1] its speed<<4 | depth, CL the shift (7 a period, 6 a volume)
mp_wave:
%if MP_VIBC != MP_VIBP + 1 || MP_TREC != MP_TREP + 1
  %error "mp_wave: each wave's control byte must follow its position byte"
%endif
    mov al, [si]
    mov ch, al                  ; CH = the position: its sign is the half
    shr al, 1
    shr al, 1
    and al, 31
    mov bl, al
    xor bh, bh
    mov dl, [si+1]
    mov al, dl
    and al, 0xF0
    shr al, 1
    shr al, 1                   ; pos += speed * 4, the old pos read above
    add [si], al
    mov al, [mp_vibtab + bx]
    and dl, 0x0F
    mul dl                      ; AX = tab * depth (<= 3825)
    shr ax, cl
    cmp cl, 7
    jne .vol
    mov dx, [di+MP_PER]         ; vibrato: the delta in PT period units
    test ch, 0x80
    jnz .pminus
    add dx, ax
    jmp short .clip
.pminus:
    sub dx, ax
.clip:
    mov ax, dx
    call mp_pclamp
    mov [di+MP_OPER], ax
    ret
.vol:
    mov dl, [di+MP_VOL]         ; tremolo: the delta (<= 59) in volume
    xor dh, dh
    test ch, 0x80
    jnz .vminus
    add dx, ax
    cmp dx, 64
    jbe .st
    mov dx, 64
    jmp short .st
.vminus:
    sub dx, ax
    jnc .st
    xor dx, dx
.st:
    mov [di+MP_OVOL], dl
    ret

; 0xy arpeggio: tick%3 = 0 base note / 1 +x semitones / 2 +y semitones
mp_arp:
    mov al, [mp_tick]
    xor ah, ah
    mov dl, 3
    div dl
    or ah, ah
    jz .out                     ; base tick: OPER = PER (the default)
    mov dl, [di+MP_PARM]
    cmp ah, 1
    je .hi
    and dl, 0x0F                ; +y
    jmp .have
.hi:
    mov cl, 4
    shr dl, cl                  ; +x
.have:
    mov ax, [di+MP_PER]
    call mp_pfind               ; BX = note index of the playing period
    add bl, dl
    cmp bl, 35
    jbe .idx
    mov bl, 35
.idx:
    xor bh, bh
    shl bx, 1
    mov ax, [mp_pertab + bx]
    mov [di+MP_OPER], ax
.out:
    ret

; -----------------------------------------------------------------------------
; mp_chupd - after every tick: recompute each channel's mixer step from its
; output period (3 DIVs, the research recipe - the [113..856] clamp is the
; #DE guard) and publish the UI-visible volume/period.
; -----------------------------------------------------------------------------
mp_chupd:
    mov ax, [mp_mixrate]        ; THE STEP IS CACHED (SPEC.md 45.9.4): it is a
    cmp ax, [mp_chrate]         ; function of the clamped period and the rate
    je .rate                    ; and nothing else, and [mp_chper] is last
    mov [mp_chrate], ax         ; tick's period - so a new rate invalidates
    xor ax, ax                  ; every slot, and 0 is never a clamped period
    mov [mp_chper], ax
    mov [mp_chper + 2], ax
    mov [mp_chper + 4], ax
    mov [mp_chper + 6], ax
.rate:
    mov word [mp_crec], mp_chans
    mov byte [mp_curc], 0
.ch:
    mov di, [mp_crec]
    mov bl, [mp_curc]
    xor bh, bh
    cmp byte [di+MP_ACT], 0
    je .quiet
    mov ax, [di+MP_OPER]
    call mp_pclamp
    push bx
    shl bx, 1
    cmp ax, [mp_chper + bx]     ; the same period as last tick...
    mov [mp_chper + bx], ax     ; word slot (mov and pop keep the flags)
    pop bx
    jne .calc
    mov dx, [di+MP_STEPI]       ; ...and a step already worked out for it -
    or dx, [di+MP_STEPF]        ; mp_start zeroes the records, and no clamped
    jnz .pubv                   ; period has a step of 0 - costs no DIVs
.calc:
    push bx
    mov bx, ax
    mov dx, 0x0036
    mov ax, 0x1F0F              ; DX:AX = 3,546,895 (PAL clock / 2)
    div bx                      ; AX = playback Hz (<= 31388)
    xor dx, dx
    div word [mp_mixrate]       ; AX = step int, DX = rem
    mov [di+MP_STEPI], ax
    xor ax, ax                  ; DX:AX = rem << 16
    div word [mp_mixrate]
    mov [di+MP_STEPF], ax
    pop bx
.pubv:
    ; publish volume: 0 when muted, else the tick's output volume
    cmp byte [mp_mute + bx], 0
    jne .quietv
    mov al, [di+MP_OVOL]
    mov [mp_chvol + bx], al
    jmp .next
.quiet:
    shl bx, 1
    mov word [mp_chper + bx], 0
    shr bx, 1
.quietv:
    mov byte [mp_chvol + bx], 0
.next:
    add word [mp_crec], MP_CHSZ
    inc byte [mp_curc]
    cmp byte [mp_curc], 4
    jb .ch
    ret

; -----------------------------------------------------------------------------
; mp_calc_spt - samples per tick = mixrate * 5 / (2 * BPM)
; -----------------------------------------------------------------------------
mp_calc_spt:
    mov ax, [mp_mixrate]
    mov bx, 5
    mul bx                      ; DX:AX = mixrate * 5
    mov bl, [mp_bpm]
    xor bh, bh
    cmp bx, 32
    jae .bok
    mov bx, 32                  ; BPM floor guards the DIV (< 32 is
.bok:                           ; unreachable by encoding, F20 is BPM 32)
    shl bx, 1
    div bx                      ; AX = samples per tick (<= 5120)
    or ax, ax
    jnz .nz
    inc ax
.nz:
    mov [mp_spt], ax
    ret

; =============================================================================
; Tables
; =============================================================================

; finetune-0 ProTracker period table, 3 octaves (ft2_tables.c ptPeriods)
mp_pertab:
    dw 856, 808, 762, 720, 678, 640, 604, 570, 538, 508, 480, 453
    dw 428, 404, 381, 360, 339, 320, 302, 285, 269, 254, 240, 226
    dw 214, 202, 190, 180, 170, 160, 151, 143, 135, 127, 120, 113

; the PT/FT2 vibrato half-sine (vibratoTab, exact)
mp_vibtab:
    db   0,  24,  49,  74,  97, 120, 141, 161
    db 180, 197, 212, 224, 235, 244, 250, 253
    db 255, 253, 250, 244, 235, 224, 212, 197
    db 180, 161, 141, 120,  97,  74,  49,  24

mp_ntab:    db 'C-C#D-D#E-F-F#G-G#A-A#B-'

; the four magics at 1080 mp_load accepts, as the two words it reads there
mp_magics:  db 'M.K.', 'M!K!', '4CHN', 'FLT4'

; the mp_load verdict strings (returned by offset in AX)
mpe_notmod: db 'Not a MOD', 0
mpe_trunc:  db 'Truncated file', 0
mpe_song:   db 'Bad song data', 0

; =============================================================================
; trkplay bss (through tracker.asm's TRKB/TRKW/TRKBUF accumulator)
; =============================================================================

; --- the pinned UI-visible state (interface order) -----------------------------
    TRKB mp_loaded                  ; a module is parsed and playable
    TRKB mp_playing                 ; the replayer is advancing
    TRKB mp_songpos                 ; order position
    TRKB mp_row                     ; row 0..63
    TRKB mp_pattern                 ; playing pattern number
    TRKB mp_speed                   ; ticks per row
    TRKB mp_bpm                     ; tempo
%if mp_row != mp_songpos + 1 || mp_bpm != mp_speed + 1
  %error "mp_row follows mp_songpos and mp_bpm follows mp_speed: both pairs are written as words"
%endif
    TRKB mp_songlen                 ; order entries played
    TRKW mp_npat                    ; pattern count P - 1..256, so a WORD
                                    ; (SPEC.md 45.5.1)
    TRKBUF mp_mute, 4               ; per-channel mute flags
    TRKBUF mp_chvol, 4              ; current output volumes 0..64 (0 = quiet)
    TRKBUF mp_hit, 4                ; a note STRUCK on this channel since the
                                    ; last stamp (SPEC.md 45.12.1) - mp_trig
                                    ; sets, mp_stamp_at reads and clears
    TRKBUF mp_chper, 8              ; current playing periods (0 = silent)
    TRKW mp_chrate                  ; the rate mp_chupd's cached steps are for
    TRKBUF mp_title, 21             ; module title, NUL-terminated
    TRKBUF mp_outbuf, 2048          ; mp_gen's rendered output

; --- the position stamps (SPEC.md 45.15) ---------------------------------------
    TRKBUF mp_stamps, MP_ST_N * MP_ST_SIZE
    TRKB mp_stw                     ; next stamp to write
    TRKB mp_str                     ; the one being heard (only moves forward)
%if mp_str != mp_stw + 1
  %error "mp_str must follow mp_stw: mp_stclear zeroes both in one word"
%endif
    TRKB mp_rowadv                  ; mp_dotick began a row; mp_gen owes a
                                    ; stamp at its current output cursor
    TRKB mp_pendpos                 ; that row's order position and pattern,
    TRKB mp_pendpat                 ; caught before its effects could park them
    TRKW mp_stampbase               ; the stream position mp_outbuf[0] holds -
                                    ; the app's, because the replayer knows
                                    ; nothing about the stream
    TRKBUF mp_celltxt, 11           ; mp_cell2txt's 'C-2 01 A0F' + NUL
    TRKW mp_blobseg                 ; the module blob (set by tracker.asm)
    TRKW mp_bloblen_lo              ; ...and its 32-bit byte length
    TRKW mp_bloblen_hi
    TRKW mp_mixrate                 ; mixer output rate, Hz

; --- replayer internals --------------------------------------------------------
    TRKB mp_restart                 ; validated restart position
    TRKB mp_ploop                   ; 1 = pattern-loop mode (P key)
    TRKB mp_master                  ; master volume 0..64, 64 = unity (mp_volsel)
    TRKB mp_curpos                  ; the order position the current row is in
    TRKB mp_tpos                    ; mp_timeat's target position
    TRKBUF mp_tacc, 4               ; ...and its sum (32-bit)
    TRKB mp_songend                 ; mp_nextrow saw the order list go BACK
    TRKB mp_endstop                 ; ...and 1 = that stops the replayer (the
                                    ; app's Repeat setting, SPEC.md 45.21.3)
    TRKB mp_tick                    ; tick 0..speed-1
    TRKB mp_patdel                  ; EEx pending delay
    TRKB mp_patdel2                 ; ...and the held-row counter
    TRKB mp_pbreak                  ; E6x same-pattern jump flag
    TRKB mp_pbrow                   ; break/loop target row
    TRKB mp_posjmp                  ; Bxx/Dxx position advance flag
%if mp_patdel != mp_tick + 1 || mp_patdel2 != mp_tick + 2 || mp_pbreak != mp_tick + 3 || mp_pbrow != mp_tick + 4 || mp_posjmp != mp_tick + 5
  %error "mp_tick..mp_posjmp must be six bytes in a row: mp_start and mp_setpos zero them in words"
%endif
    TRKB mp_curc                    ; channel loop counter
    TRKB mp_xt                      ; XT mode (SPEC.md 45.9): 0 = default
    TRKB mp_first                   ; XT chunk: next audible channel stores
    TRKW mp_spt                     ; samples per tick
    TRKW mp_tickrem                 ; samples left in the current tick
    TRKW mp_need                    ; mp_gen bytes remaining
    TRKW mp_outp                    ; mp_gen output cursor
    TRKW mp_chunk                   ; current mix chunk, samples
    TRKW mp_crec                    ; current channel record
    TRKW mp_pbase                   ; mp_readrow's pattern's first cell
    TRKW mp_tbase                   ; ...and mp_timeat's (mp_patseg's note)
    TRKBUF mp_pwin, 16              ; the eight pattern windows (mp_load)
    TRKW mp_climit                  ; mixer scratch: position limit
    TRKW mp_cloopl                  ;   loop length
    TRKW mp_cstepi                  ;   step int
    TRKW mp_crem                    ;   samples left after the 4-at-a-time run
    TRKW mp_cstepf                  ;   step fraction
    TRKW mp_wper                    ; row decode scratch: period
    TRKB mp_wsmp                    ;   sample
    TRKW mp_run_lo                  ; loader: running 32-bit sample offset
    TRKW mp_run_hi
    TRKBUF mp_orders, 128           ; the order table, copied out of the blob
    TRKBUF mp_smptab, MS_SZ * 31    ; the validated sample table
    TRKBUF mp_chans, MP_CHSZ * 4    ; the four channel records
    TRKBUF mp_mixbuf, MP_CHUNK * 2  ; 16-bit accumulator
    TRKBUF mp_voltab, MP_VROWS * 256    ; vt[row-1][byte] = (int8)byte * vol >> 6

; =============================================================================
; MP_REBASE - THE BLOB MOVED BY AX PARAGRAPHS (a real-mode kernel's heap
; compactor, SPEC.md 66): every word the replayer reads it through is the
; blob's base plus a constant, so each gets AX added - [mp_blobseg], the 31
; sample windows, the four channels' playing windows (0 = playing nothing,
; and left alone) and the eight pattern windows. A MACRO and not a proc so
; Tracker's trk_reloc, whose body this was, assembles to the same bytes, and
; a second includer's relocation proc (Music Wire, SPEC.md 147.11) reads the
; same list. in: AX = the delta; clobbers CX, SI. Under kern_mega's
; protected mode a move is a rebase and no proc is called at all.
; =============================================================================
%macro MP_REBASE 0
    add [mp_blobseg], ax
    mov si, mp_smptab
    mov cx, 31
%%smp:
    add [si+MS_SEG], ax
    add si, MS_SZ
    loop %%smp
    mov si, mp_chans
    mov cx, 4
%%ch:
    cmp word [si+MP_SEG], 0     ; 0 = this channel is playing NOTHING, and it
    je %%chnext                  ; is not a base to be adjusted - adding the
    add [si+MP_SEG], ax         ; delta to it invents an address out of
%%chnext:                        ; nowhere. Found by tests/trackmove.py on a
    add si, MP_CHSZ             ; machine with no sound card, where all four
    loop %%ch                    ; channels sit at 0 and every one of them came
                                ; out pointing outside the module
    mov si, mp_pwin
    mov cl, 8                   ; (CH = 0: the loop above ran CX out)
%%pw:
    add [si], ax                ; all eight, the unused ones too: those are
    inc si                      ; never read (a pattern is < [mp_npat])
    inc si
    loop %%pw
%endmacro
