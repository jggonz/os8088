; =============================================================================
; os8088 - apps/frotz/zbss.inc
;
; Every byte of Frotz's loader-zeroed bss, in one file, because OS88_BSS needs
; a constant with no forward references (apps/os88api.inc: the macro %errors
; otherwise) and a total scattered across ten modules is not one.
;
; The locations are `%define`s, not `equ`s, and that is the whole trick: a
; %define is expanded where it is USED, so `mov ax, [zf_sseg]` becomes
; `mov ax, [os88_image_end + 0]` at the use site and the forward reference to
; os88_image_end is an ordinary one NASM resolves on the second pass. An `equ`
; here would have to be evaluated at definition time, before OS88_IMAGE_END has
; planted the label.
;
; ALL-ZERO MUST BE A VALID FRESH STATE (SPEC.md 21 step 5: the loader zeroes
; this and nothing else does). It is: ZFS_NONE is 0, no claim is held, the
; worker is not hired, every ring is empty and every cursor is at the origin.
;
; Nothing outside a module touches that module's block. The two exceptions are
; deliberate and named here rather than discovered: the UI task writes
; [zf_req]/[zf_reqres]/[zi_*] that the worker reads (the handshake in zio.inc,
; docs/plans/completed/FROTZ-PLAN.md 4.1), and zexec.inc reads the whole story-header block
; because that IS the machine's configuration.
; =============================================================================

; --- 1. UI and lifecycle (frotz.asm) -----------------------------------------
%define zf_win        (os88_image_end + 0)    ; word: our window pointer
%define zf_state      (os88_image_end + 2)    ; byte: ZFS_NONE/LOAD/RUN
%define zf_hired      (os88_image_end + 3)    ; byte: the worker exists
%define zf_req        (os88_image_end + 4)    ; byte: ZREQ_* the worker posted
%define zf_reqres     (os88_image_end + 5)    ; byte: ZRES_* the UI task answered
%define zi_scrdirty   (os88_image_end + 6)    ; byte: the transcript has
                                              ;   text SCRIPT.TXT does not
                                              ;   (zio.inc). It was zf_script, a
                                              ;   Transcript flag nothing read:
                                              ;   stream 2 is [zt_s2on]
%define zf_pendok     (os88_image_end + 7)    ; byte: zf_pend holds a name
%define zf_pend       (os88_image_end + 8)    ; 13 bytes: OSAPI_ARG_FILE's name
%define zf_dead       (os88_image_end + 21)   ; byte: @quit ran; the VM parks
                                              ;   (zx_boot zeroes it and zf_err
                                              ;   as one word: keep them paired)
%define zf_err        (os88_image_end + 22)   ; byte: a fatal ZERR_*
%define zf_showabout  (os88_image_end + 23)   ; byte: the About card is up

; --- 2. The story image and its header (zmem.inc) ----------------------------
; Every one of these except zf_sseg/zf_spara/zf_slen is a word read straight out
; of the story header (SS 59.2) and cached because it is read constantly.
; zf_himem..zf_static are in the HEADER's order ($04..$0E) and must stay so:
; zmem.inc's zm_setup reads the six of them in one loop.
; Byte addresses below 64KB fit a word by construction: the header's tables
; all live in dynamic or static memory, which the Standard caps at 64KB.
%define zf_sseg       (os88_image_end + 24)   ; word: story claim base segment
%define zf_spara      (os88_image_end + 26)   ; word: its size in PARAGRAPHS
%define zf_slen_l     (os88_image_end + 28)   ; word: story length, low
%define zf_slen_h     (os88_image_end + 30)   ; word: story length, high
%define zf_ver        (os88_image_end + 32)   ; byte: 1..8
%define zf_pshift     (os88_image_end + 33)   ; byte: packed-address shift
                                              ;       1 (v1-3), 2 (v4-7), 3 (v8)
%define zf_flags1     (os88_image_end + 34)   ; byte: header byte 1, as we set it
%define zf_himem      (os88_image_end + 36)   ; word: base of high memory
%define zf_initpc     (os88_image_end + 38)   ; word: initial PC / main routine
%define zf_dict       (os88_image_end + 40)   ; word: dictionary
%define zf_objtab     (os88_image_end + 42)   ; word: object table
%define zf_gvar       (os88_image_end + 44)   ; word: global variables
%define zf_static     (os88_image_end + 46)   ; word: base of static memory
%define zf_abbrev     (os88_image_end + 48)   ; word: abbreviations table
%define zf_hdrext     (os88_image_end + 50)   ; word: header extension (v5+)
%define zf_alpha      (os88_image_end + 52)   ; word: alphabet table (v5+, 0 =
                                              ;       the built-in one)
%define zf_termtab    (os88_image_end + 54)   ; word: terminating chars (v5+)
%define zf_roff       (os88_image_end + 56)   ; word: routine offset (v6/v7)
%define zf_soff       (os88_image_end + 58)   ; word: string offset (v6/v7)

; --- 3. Execution state (zexec.inc) ------------------------------------------
; The PC lives in ES:SI while the VM runs and is spilled here across anything
; that needs ES back (a kernel call, the input wait). zf_pcseg is a SEGMENT,
; not a story address - re-forming a 20-bit address from it is zm_pcaddr's job.
%define zf_pcseg      (os88_image_end + 60)   ; word: PC segment
%define zf_pcoff      (os88_image_end + 62)   ; word: PC offset within it
%define zf_stkseg     (os88_image_end + 64)   ; word: the Z-stack claim
%define zf_sp         (os88_image_end + 66)   ; word: stack pointer, BYTE offset
%define zf_fp         (os88_image_end + 68)   ; word: current frame base
%define zf_nlocals    (os88_image_end + 70)   ; byte: locals in the current frame
%define zf_opn        (os88_image_end + 71)   ; byte: operand count this insn
%define zf_ops        (os88_image_end + 72)   ; 8 words: the decoded operands
%define zf_optype     (os88_image_end + 88)   ; 8 bytes: their types
%define zf_store      (os88_image_end + 96)   ; byte: store variable this insn
%define zf_rndlo      (os88_image_end + 98)   ; word: RNG state, low
%define zf_rndhi      (os88_image_end + 100)  ; word: RNG state, high
%define zf_rndseq     (os88_image_end + 102)  ; word: 0 = random, else the
                                              ;       predictable sequence's max
%define zf_rndctr     (os88_image_end + 104)  ; word: where that sequence is

; --- 4. The text window, v1-v5/v7/v8 (zwin.inc) ------------------------------
%define zw_x0         (os88_image_end + 106)  ; word: content rect, absolute
%define zw_y0         (os88_image_end + 108)
%define zw_w          (os88_image_end + 110)
%define zw_h          (os88_image_end + 112)
%define zw_cols       (os88_image_end + 114)  ; word: text columns that fit
%define zw_rows       (os88_image_end + 116)  ; word: text rows that fit
%define zw_upper      (os88_image_end + 118)  ; word: rows the upper window owns
%define zw_cur        (os88_image_end + 120)  ; byte: 0 = lower, 1 = upper
%define zw_col        (os88_image_end + 122)  ; word: cursor column, lower
%define zw_row        (os88_image_end + 124)  ; word: cursor row, lower
%define zw_ucol       (os88_image_end + 126)  ; word: cursor column, upper
%define zw_urow       (os88_image_end + 128)  ; word: cursor row, upper
%define zw_style      (os88_image_end + 130)  ; byte: ZST_* bits, live
%define zw_fg         (os88_image_end + 131)  ; byte: foreground colour index
%define zw_bg         (os88_image_end + 132)  ; byte: background colour index
%define zw_more       (os88_image_end + 134)  ; word: rows since the last input,
                                              ;       for the [MORE] prompt
%define zw_sbseg      (os88_image_end + 136)  ; word: scrollback claim segment
%define zw_sbhead     (os88_image_end + 138)  ; word: ring write cursor, in lines
%define zw_sbcount    (os88_image_end + 140)  ; word: lines held
%define zw_sbtop      (os88_image_end + 142)  ; word: first line on screen
%define zw_dirty      (os88_image_end + 144)  ; byte: the window needs a repaint
%define zw_lbuf       (os88_image_end + 146)  ; 128: the line being assembled -
                                              ;      [zw_lbn] <= ZW_LMAX (126)
%define zw_lbn        (os88_image_end + 274)  ; word: bytes in it
%define zw_wbuf       (os88_image_end + 276)  ; 128: the word being wrapped
%define zw_wbn        (os88_image_end + 404)  ; word: bytes in it

; --- 5. v6: eight windows in pixel coordinates (zwin6.inc) -------------------
; ZW6_REC is a whole window record; there are eight, indexed by the story.
ZW6_X       equ 0                             ; word: left, pixels
ZW6_Y       equ 2                             ; word: top
ZW6_W       equ 4                             ; word: width
ZW6_H       equ 6                             ; word: height
ZW6_CX      equ 8                             ; word: cursor x within it
ZW6_CY      equ 10                            ; word: cursor y
ZW6_ML      equ 12                            ; word: left margin
ZW6_MR      equ 14                            ; word: right margin
ZW6_STYLE   equ 16                            ; byte: ZST_* bits
ZW6_FG      equ 17                            ; byte
ZW6_BG      equ 18                            ; byte
ZW6_FONT    equ 19                            ; byte
ZW6_ATTR    equ 20                            ; word: wrapping/scrolling flags
ZW6_CNT     equ 22                            ; word: line count for [MORE]
ZW6_REC     equ 24
%define zw6_wins      (os88_image_end + 406)  ; 8 * ZW6_REC = 192
%define zw6_cur       (os88_image_end + 598)  ; byte: the selected window

; --- 6. Input and the request handshake (zio.inc) ----------------------------
; zi_ring is written by the UI task's key callback and read by the worker.
; A byte ring with separate head and tail indices needs no lock on an 8086:
; each side writes exactly one of the two cursors and byte writes are atomic
; against an interrupt.
ZI_RING_N   equ 32
%define zi_ring       (os88_image_end + 600)  ; ZI_RING_N bytes: ASCII
%define zi_rings      (os88_image_end + 632)  ; ZI_RING_N bytes: scan codes
%define zi_rhead      (os88_image_end + 664)  ; byte: UI writes here
%define zi_rtail      (os88_image_end + 665)  ; byte: the worker reads here
%define zi_line       (os88_image_end + 666)  ; 250: the line being typed -
                                              ;      zi_readline caps it at 250
%define zi_linen      (os88_image_end + 916)  ; word: characters in it
%define zi_lmax       (os88_image_end + 918)  ; word: what the story will take
%define zi_want       (os88_image_end + 920)  ; byte: ZIW_* the worker is after
%define zi_savseg     (os88_image_end + 922)  ; word: save staging claim
%define zi_savpara    (os88_image_end + 924)  ; word: its size in paragraphs
%define zi_savlen_l   (os88_image_end + 926)  ; word: bytes staged, low
%define zi_savlen_h   (os88_image_end + 928)  ; word: bytes staged, high
%define zi_undoseg    (os88_image_end + 930)  ; word: @save_undo snapshot claim
%define zi_undook     (os88_image_end + 932)  ; byte: a snapshot is held
%define zi_name       (os88_image_end + 934)  ; 13: the file the dialog named
%define zi_story      (os88_image_end + 947)  ; 13: the story's own file name,
                                              ;     which seeds the save name

; --- 7. Pictures (zpic.inc) --------------------------------------------------
%define zp_seg        (os88_image_end + 960)  ; word: .PIX claim, 0 = none
%define zp_para       (os88_image_end + 962)  ; word: its size in paragraphs
%define zp_count      (os88_image_end + 964)  ; word: pictures in the archive
%define zp_dirlen     (os88_image_end + 966)  ; word: bytes of directory

; --- 8. Sound (zsnd.inc) -----------------------------------------------------
%define zs_caps       (os88_image_end + 968)  ; word: OSAPI_SND_CAPS, cached
%define zs_capsok     (os88_image_end + 970)  ; byte: we have asked

; --- 9. (there was a 64-byte shared scratch here; nothing ever used it) -------
; A module that needs a buffer takes it from its own range below, not from SP:
; the worker's own stack is 384 bytes (SCH_STACK) and shared with the tick,
; the mouse and any sound IRQ.

; --- 10. Per-module private ranges -------------------------------------------
; A module's state lives in ITS OWN range and in no other. The ranges exist
; because the alternative - every module appending to the end - makes the
; total a thing you can only compute by assembling, and OS88_BSS needs it
; before that (SPEC.md 20.5). EACH RANGE IS EXACTLY WHAT ITS MODULE USES: they
; were cut with a quarter to three quarters spare apiece, which was 1,192
; bytes of every instance's RAM held against state nobody had written, and
; the loader zeroes every one of them. A module that needs more must come
; back HERE and move every range after it up in the same edit that raises
; ZF_BSS_TOTAL - which is exactly the review this arrangement is for.
; What a halt reports. Shared, because zmem.inc refuses a seek off the end of
; the story and zexec.inc refuses an opcode it does not know, and zmem is
; included first - a %define must precede its use even though it expands at
; the use site.
%define zx_badop   (os88_image_end + 974)           ; byte: the opcode (and +975
                                                    ;   is never written: zx_report
                                                    ;   reads the pair as a word), or
                                                    ;   0xFD a bad seek
                                                    ;   0xFE a bad return
%define zx_badpc_l (os88_image_end + 976)           ; word: and the address
%define zx_badpc_h (os88_image_end + 978)
%define zx_badseg  (os88_image_end + 972)           ; word: ES at the fault

ZMEM_SLACK   equ 980                          ; 6
ZTEXT_SLACK  equ 986                          ; 116
ZOBJ_SLACK   equ 1102                         ; 6
ZDICT_SLACK  equ 1108                         ; 56
ZWIN_SLACK   equ 1164                         ; 232
ZWIN6_SLACK  equ 1396                         ; 116
ZPIC_SLACK   equ 1512                         ; 68
ZSND_SLACK   equ 1580                         ; 16
ZIO_SLACK    equ 1596                         ; 88
ZEXEC_SLACK  equ 1684                         ; 84

; zio.inc's zi_yield reads this and zexec.inc owns the region, but the define
; has to be HERE: zbss is included first and a %define must precede its use.
; zx_rsm likewise: zwin.inc's zw_morechk reads it, and zwin precedes zexec.
%define zx_rsm     (os88_image_end + ZEXEC_SLACK + 1)   ; byte: ZXR_*, the
                                    ; wait a restart resumes (zx_restart), 0 =
                                    ; none - and, being set by zx_park as the
                                    ; lock goes and cleared by zx_relock once
                                    ; it is back, the one fact that says the
                                    ; worker is NOT holding the gfx lock
%define zf_sdelta  (os88_image_end + ZEXEC_SLACK + 76)  ; word: the RUNNING
                                    ; total of paragraphs the heap compactor
                                    ; has slid the story by (SPEC.md 66.5.9).
                                    ; Only ever DIFFERENCED across one wait,
                                    ; so wrapping is not a case to handle
%define zf_pglim   (os88_image_end + ZEXEC_SLACK + 80)  ; word: the PC's
                                    ; last legal PAGE, x2 - the story's last
                                    ; byte's 32KB page (zmem.inc, zf_stab).
                                    ; An INDEX and not a segment: it was
                                    ; zx_seglim, the last ES zx_step accepted,
                                    ; and an order compare on a segment means
                                    ; nothing once a segment is a selector
                                    ; (KERN-MEGA-MEMORY-PLAN MC7)

; --- the tail: frotz.asm's, added after every block above was laid out -----
%define zf_why     (os88_image_end + 1768)  ; word: the refusal the no-story
                                            ;   screen shows under its lines,
                                            ;   0 = none (zw_notice, zf_splash)

%define zp_boff    (os88_image_end + 1770)  ; word: zp_find's block OFFSET
                                            ;   in [zp_bseg] (zpic.inc)

; THE STORY'S PAGE TABLE (zmem.inc): one segment per 32KB of the claim, 16
; of them for the Standard's 512KB. On kern_mega each is a SEG_SUB selector
; (SPEC.md 50.6.11), and on every other kernel [zf_sseg] + 0x800 x k, which
; is what SEG_SUB answers there. Pages past the claim hold [zf_sseg]: a read
; at a nonsense address lands in the story rather than off its end.
%define zf_stab    (os88_image_end + 1772)  ; 16 words
%define zf_pcpg    (os88_image_end + 1804)  ; word: the PC's page, x2 - the
                                            ;   authority zm_pcaddr reads, so
                                            ;   [zf_pcseg] is [zf_stab+this]
%define zp_win     (os88_image_end + 1806)  ; word: zp_place's SEG_AT window
                                            ;   into the .PIX claim, 0 = none
                                            ;   yet (zpic.inc)

%define zf_prom    (os88_image_end + 1808)  ; byte: what the kernel was last
                                            ;   told about WF_SAVEU - 1 = the
                                            ;   raise cache is PROMISED, the
                                            ;   worker blocked on a key with
                                            ;   nothing owed (zio.inc's
                                            ;   zi_promise, SPEC.md 61.16).
                                            ;   0 is the class's own answer,
                                            ;   as bss is born zero
%define zw_tint    (os88_image_end + 1809)  ; byte: this story has asked for a
                                            ;   colour (zw_colour) since it was
                                            ;   loaded, so its glass may hold a
                                            ;   third one and WF_1BPP would be
                                            ;   a lie (SPEC.md 11.96.17)

%define zt_busy    (os88_image_end + 1810)  ; byte: 1 while zt_print_ret is
                                            ;   decoding. Its cursor is bss and
                                            ;   it is NOT reentrant, so
                                            ;   zw_status does not re-capture
                                            ;   the name under it (SPEC.md
                                            ;   61.17)

; Fullscreen scrollback. Only a single glyph row is staged; the document
; stays in the existing history ring. DS and ES remain valid on kern_mega.
%define zr_fsi        (os88_image_end + 1811)          ; FSI_SIZE
%define zr_fontseg    (zr_fsi + FSI_SIZE)
%define zr_font       (zr_fontseg + 2)
%define zr_range      (zr_font + 2)
%define zr_livelen    (zr_range + 2)
%define zr_live       (zr_livelen + 2)                 ; ZW_MAXCOL bytes
%define zr_top        (zr_live + ZW_MAXCOL)
%define zr_last       (zr_top + 2)
%define zr_origin     (zr_last + 2)
%define zr_soft       (zr_origin + 2)
%define zr_chars      (zr_soft + 1)                    ; ZR_COLS
%define zr_band       (zr_chars + ZR_COLS)             ; ZR_COLS * 8

%define ZF_BSS_TOTAL (1811 + FSI_SIZE + 8 + ZW_MAXCOL + 6 + 1 + ZR_COLS*9)
