; =============================================================================
; os8088 - apps/flipper/ffdisp.inc - what the engine does for the displays: the
; director, a clip's start and stop and its camera, a line of words with its
; figures, and a step's events as sound, words, clips and songs. The table says
; WHAT (fftab.inc: WORDS, FIGS, FIG, PAGEQ, PAGE, SECS, CLIPQ, CLIPPL, HELD,
; SFX, EVENT); this says when, and pays for it. Included by ffeng.asm
; =============================================================================
; =============================================================================
; THE DISPLAY'S DIRECTOR (FLIPPER-SPEC 15). The video module has the display
; (apps/flipper/ffdmd.inc); this says what is on it and how much of the
; frame it may take.
;   clips    an event's clip (FFC_SCENES) starts only while NO BALL MOVES -
;            the ball held, or at rest in the plunger lane - and is stopped
;            when one does: a clip frame's decode is 3k to 18k clocks, which
;            a frame of play has not got
;   text     line 0 the score; lines 1 and 2 an event's message for three
;            seconds, else the OBJECTIVE (sim/RULES.md's table, first row that
;            applies). Each is sent only when its small signature changes
;            (Excitebike's and WireBall's HUD rule), and the module draws
;            only the pairs of characters that differ
;   budget   what fd_write may take is what the frame has LEFT, off the
;            clock: two refreshes less the time since the last present less
;            the card's reserve for what is still to come (FFP_DRES), in
;            units of 256 clocks - so a held ball's frame gives the display
;            nearly all of itself and a busy frame gives it nothing
;   late     ...which is why the rows a frame of play owes are written by
;            ffe_dlate, in the time the frame has LEFT before its sync, and
;            the display the view does not show with them (FLIPPER-SPEC 55)
; Clobbers everything but DS
; =============================================================================
ffe_display:
    cmp word [ffth + FFTH_WORDS], 0
    jne .on                     ; (a table with no words yet: its displays dark)
    mov byte [ffe_dpend], 0
    mov byte [ffe_note], 0      ; (nor has it one to show help's refusal on)
    ret
.on:
    ; --- THE CLIP (sim/CLIPS-RULE.md "Start, wait, stop, end", ported:
    ; FLIPPER-SPEC 43). What the steps asked for is ffe_clipreq's; here, once
    ; an image: it STARTS (the step it was asked for is its first), one that
    ; waited for the ball to stop starts, a ball that moves STOPS it, and
    ; outside a timed hold it ENDS when its last frame has had its twelfth
    ; of a second - in the hole or a wormhole the last frame stays
    call [ffth + FFTH_HELD]     ; CL = 1: no ball moves
    mov [ffe_dheld], cl
    mov al, [ffe_clipq]
    mov dx, [ffe_clipqt]
    mov byte [ffe_clipq], 0FFh
    or cl, cl
    jz .cmv
    cmp al, 0FFh
    jne .cst
    mov al, [ffe_clipwant]      ; (the tilt's, and the ball has drained)
    cmp al, 0FFh
    je .cfr
    mov dx, [ffs_t]
.cst:
    mov byte [ffe_clipwant], 0FFh
    mov [ffe_clipt0], dx
    push ax
    xor ah, ah
    FFE_VCALL FFV_DCLIP         ; -> AX = its frames (0: this card has not
    pop dx                      ; got it - the Hercules's tilt)
    mov [ffe_clipn], ax
    or ax, ax
    jz .cstop
    mov [ffe_clip], dl
    jmp short .cfr
.cmv:
    cmp byte [ffe_clip], 0FFh
    je .text
.cstop:
    mov byte [ffe_clip], 0FFh   ; no clip: the words show again - THE CLEAR
    mov word [ffe_clipk], 0     ; IS OURS, whatever the clip's last frame was
    mov al, 0FFh                ; (FLIPPER-SPEC 55): the module owes the glass
    FFE_VCALL FFV_DCLIP         ; every row of the text layer, and every line
    call ffe_dowe               ; is sent again
    jmp short .text
.cfr:
    cmp byte [ffe_clip], 0FFh
    je .text
    call [ffth + FFTH_CLIPQ]    ; (the table's: a clip may be ended early)
    jc .cstop
    mov ax, [ffs_t]             ; THE FRAME IT SHOWS is the model's clock's:
    sub ax, [ffe_clipt0]        ; floor(steps x 12 / RATE), its last at most
    cmp ax, 2048                ; (a hold the test made long: no overflow)
    jb .cf1
    mov ax, 2048
.cf1:
    mov dx, FFE_CLIPFPS
    mul dx
    div word [ffe_rate]
    inc ax                      ; AX = frames that are to have been decoded
    cmp ax, [ffe_clipn]
    jbe .ck
    call [ffth + FFTH_CLIPQ]    ; past its last: it ends - but in a TIMED HOLD
    jnz .cstop                  ; the last frame stays until the ball is let go
    mov ax, [ffe_clipn]
.ck:
    mov [ffe_clipk], ax
.text:
    ; --- THE CLIP'S FRAME FIRST (FLIPPER-SPEC 50). FFV_DSHOW decodes a frame of
    ; the clip that is due before it writes, and what that cost was in no
    ; budget: the display was given what the frame had left as the clock
    ; stood BEFORE the decode, wrote all of it, and a frame a clip's frame
    ; fell in ran 6k to 13k clocks over (the CGA, the VGA: a retrace missed
    ; with no ball moving). So when a frame is due the module is asked for
    ; it alone - a budget of nothing writes nothing - and the clock is looked
    ; at after. One compare an image with no frame due
    mov cx, [ffe_clipk]
    cmp cx, [ffe_clipkd]
    je .tk
    mov [ffe_clipkd], cx
    jcxz .tk
    xor ax, ax
    FFE_VCALL FFV_DSHOW
.tk:
    ; --- what the frame has left (PIT counts) ---------------------------------
    call ffe_clk
    mov ax, [ffe_ppit]          ; counts since the last present (they run DOWN)
    sub ax, [ffe_pitl]
    mov dx, [ffe_subs]
    sbb dx, [ffe_psubs]
    jnz .none                   ; (over a tick: nothing is left)
    mov dx, [ffe_k + FFK_REFP]
    mov bx, [ffe_dres]
    ; NO BALL MOVES (ffe_held: held, lost, at rest in the plunger's lane): a
    ; quarter of the reserve. The reserve is the compose, the ball's write
    ; and the pose copies at their 95th centile, and none is coming: a ball
    ; at rest in the lane left 60k clocks of a VGA frame idle while the
    ; display was given 2k, and a line of words - five dot rows that go
    ; together or not at all, FLIPPER-SPEC 48 - never fitted (measured:
    ; FLIPPER-SPEC 43). These are the frames a clip plays in
    ; BUT A BALL ON A PLUNGER THAT IS PULLED IS DRAWN, lower each image: then it is
    ; a compose after all, 20k to 30k clocks on the VGA, and half the reserve (four
    ; of eleven late frames of 768 were these: FLIPPER-SPEC 92.7)
    cmp byte [ffe_dheld], 1
    jne .b2
    shr bx, 1
    push ax
    mov ax, [ffe_bcy]
    cmp ax, [ffe_dcy]
    pop ax
    jne .b2
    shr bx, 1
.b2:
    cmp byte [ffe_posed], 0     ; (a flipper changes pose in this frame)
    je .b2a
    mov byte [ffe_posed], 0
    add bx, [ffe_dpose]
.b2a:
    test byte [ffe_set], FFS_RATE2
    jnz .b4                     ; (every refresh: one refresh to an image, and
    shl dx, 1                   ; the image's own work after this is the same)
.b4:
    sub dx, bx
    jbe .none
    sub dx, ax
    ja .left
.none:
    xor dx, dx
.left:
    mov [ffe_dleft], dx
    cmp byte [ffe_long], 0      ; (a long image: what the display says waits an
    je .txt                     ; image, as the pole and the props' walk do -
    jmp .show                   ; FLIPPER-SPEC 24; its rows still go)
.txt:
    ; WITH A BALL ON THE MOVE A TABLE'S OWN PAGES (FLIPPER-SPEC 86) have nothing
    ; here: the time is not known yet - what is left is less a reserve that one
    ; frame in twenty goes over - so which page, and what of it is drawn, is
    ; looked at in what the frame turns out to have, before its sync (ffe_dlate)
    cmp byte [ffe_dsig + 1], 6
    jne .txt1
    mov byte [ffe_dpend], 1
    mov al, [ffe_dheld]
    or al, [ffe_note]           ; (attract's pages too: a view that pans)
    or al, [ffn_on]             ; (and what the engine puts up in its place: 95)
    or al, [ffn_pg]
    jnz .txt1
    test byte [ffe_set], FFS_STILL
    jnz .txt1
    jmp .show
.txt1:
    ; EVERY OTHER FRAME of play is enough of a look, when no step of this one had an
    ; event, nothing is owed and the ball moves (FLIPPER-SPEC 92.6): what the
    ; words say changes by events, but for the seconds, which are a frame late
    mov al, [ffe_evf]
    mov byte [ffe_evf], 0
    or al, [ffe_dheld]
    or al, [ffe_dpend]
    or al, [ffe_note]
    or al, [ffe_attr]
    jnz .look
    test byte [ffe_frames], 1
    jz .look
    test byte [ffe_set], FFS_STILL
    jnz .look
    mov ax, [ffe_msgt]          ; (a message's time is counted in frames)
    cmp ax, 1
    je .look
    jb .show1
    cmp byte [ffe_clip], 0FFh
    jne .show1
    dec word [ffe_msgt]
.show1:
    jmp .show
.look:
    ; --- the text (FLIPPER-SPEC 29): what is not what the display holds -------
    call ffn_score              ; (less a bonus that is not counted yet: 95.2)
    cmp ax, [ffe_dscore]
    jne .sc
    cmp dx, [ffe_dscore + 2]
    je .l11
.sc:
    or byte [ffe_dpend], 1
.l11:
    call [ffth + FFTH_SECS]     ; AX = a mode's seconds left
    mov [ffe_dsecs], ax
    mov dx, ax                  ; ...and its clock: three dots a second
    shl ax, 1
    add ax, dx
    cmp ax, FFW_BAR
    jbe .br
    mov ax, FFW_BAR
.br:
    cmp ax, [ffe_dbar]
    je .l12
    mov [ffe_dbar], ax
    or byte [ffe_dpend], 8
.l12:
    test byte [ffe_set], FFS_STILL ; paused: the display says so (and a
    jz .l13                     ; message's seconds do not run)
    mov ax, 0200h
    jmp .sig
.l13:
    mov al, [ffe_note]          ; help could not be had (FLIPPER-SPEC 66): why,
    or al, al                   ; for as long as the spine said
    jz .l13n
    mov ah, 5
    dec byte [ffe_note + 1]
    jz .l13m
    jmp .sig
.l13m:
    mov byte [ffe_note], 0
.l13n:
    cmp byte [ffn_on], 0        ; THE BONUS COUNTED, A NAME ASKED FOR (ffhigh.inc)
    je .l13a
    call ffn_words
    jnc .l13a
    jmp .sigc
.l13a:
    call ffa_words              ; ATTRACT (ffattr.inc): its page of words
    jc .sig
    call [ffth + FFTH_PAGEQ]    ; A PAGE OF THE TABLE'S OWN, for a ball that waits:
    jnc .noq                    ; no message shows or waits then
    cmp ah, 6
    jne .sigc
    mov [ffe_dsig], ax          ; ...or THE WHOLE DISPLAY is its own, always
    call [ffth + FFTH_PAGE]     ; (FLIPPER-SPEC 86)
    mov [ffe_dpend], al         ; (what is not done yet: ffe_dlate's to ask)
    jmp .show
.noq:
    cmp word [ffe_msgt], 0
    je .obj
    cmp byte [ffe_clip], 0FFh   ; (a message is not spent behind a clip: its
    jne .msg                    ; seconds do not run - CLIPS-RULE, What shows)
    dec word [ffe_msgt]
    jz .obj0
.msg:
    mov al, [ffe_msg]
    mov ah, 1
    jmp short .sig
.obj0:
    mov byte [ffe_msg], 0FFh
    mov word [ffe_rot], 0       ; (after a message: the objective first)
.obj:
    call [ffth + FFTH_WORDS]    ; AL = the objective (the text's line of it)
    xor ah, ah
    cmp al, [ffe_robj]          ; THE STATUS PAGE TAKES TURNS WITH IT: the
    je .rt                      ; objective for four seconds, then the ball,
    mov [ffe_robj], al          ; the locks and the best score for two (the
    mov word [ffe_rot], 0       ; page's scanner line). A new objective starts
.rt:                            ; the turn again
    mov dx, [ffe_rot]           ; (the turn's clock is the frame's periods:
    cmp dx, [ffe_rot4]          ; ffe_v_frame)
    jb .sig
    cmp dx, [ffe_rot6]
    jae .rt0
    mov al, [ffth + FFTH_STAT]
    jmp short .sig
.rt0:
    mov word [ffe_rot], 0
.sig:
    push ax                     ; AX = which text; DX = its figures as one word
    call [ffth + FFTH_FIGS]     ; (a change in any changes it): the table's...
    pop ax
    add dx, [ffe_dsecs]         ; ...a mode's seconds, the best score
    add dx, [ffe_hi]
.sigc:
    cmp ax, [ffe_dsig]
    jne .new
    cmp dx, [ffe_dsig + 2]
    je .draw
.new:
    mov bl, [ffe_dsig + 1]      ; AFTER A TABLE'S OWN PAGE, and into and out of the three
    cmp ah, 8                   ; best scores': the layer as it began, and every line
    je .anew                    ; on it
    cmp bl, 8
    je .anew
    cmp bl, 6
    jne .n0
.anew:
    push ax
    push dx
    mov al, 6
    FFE_VCALL FFV_DTEXT
    call ffe_dowe
    mov word [ffe_dleft], 0     ; (its lines from the next image, or the time left)
    pop dx
    pop ax
.n0:
    mov bl, 6                   ; the two lines of words...
    cmp ah, 4
    jne .n1
    mov bl, 16                  ; ...or the page's picture - and, as it comes
    cmp byte [ffe_dsig + 1], 4  ; up, its words
    je .n2
    mov bl, 16 | 2
    jmp short .n2
.n1:
    cmp byte [ffe_dsig + 1], 4  ; THE PAGE COMES DOWN: its rows dark first,
    jne .n2                     ; then both lines and the mode's clock (which
    mov bl, 16 | 6 | 8          ; were not written while it was up)
.n2:
    mov [ffe_dsig], ax
    mov [ffe_dsig + 2], dx
    or [ffe_dpend], bl
    cmp bl, 16 | 2              ; THE PAGE COMES UP: its picture and its words
    jne .draw                   ; go onto the text layer NOW, whatever the
    and byte [ffe_dpend], ~(16 | 2) ; frame has left (no ball moves: it has).
    call [ffth + FFTH_PAGE]     ; After a clip the module owes the glass every
    mov si, [ffe_l + FFL_TEXT]  ; row, and a row written before these came
    add si, [si + FFW_SKILL]    ; showed what the last words left there - and
    call ffe_dcomp              ; on the CGA the words, a line at a time by
    mov ax, 0301h               ; the frame's budget behind the blink's
    call ffe_dsend              ; picture, took over a second
    jmp .tk                     ; (...and WHAT THE FRAME HAS LEFT IS READ AGAIN:
                                ; the rows' budget was reckoned before these
                                ; 26k clocks, and three serves of 768 frames
                                ; ran late on the VGA. The signature stands
                                ; now: this comes round once)
.draw:
    ; --- ONE of them, and only in a frame with room for it ---------------------
    call ffe_dline1
.show:
    ; --- the rest is fd_write's: counts of 4 clocks -> units of 256 -----------
    mov ax, [ffe_dleft]
    mov cl, [ffe_dshift]
    shr ax, cl
    cmp ax, FFV_DALL
    jbe .s1
    mov ax, FFV_DALL
.s1:
    ; A WAIT IS BOUNDED WHATEVER THE FRAMES HAVE (FLIPPER-SPEC 55). fd_write's
    ; own bound - a line goes after half a second of calls that wrote nothing
    ; - counts calls that had SOME budget, and a frame with none is not a
    ; call: on a machine whose frames of play have nothing left, here or
    ; before the sync, nothing was ever written (the owner's VGA: a mode's
    ; words standing for the whole mode). So: rows that have waited half a
    ; second of images with none written anywhere are given ONE GROUP's
    ; budget, whatever the clock says - one frame in that half second may
    ; run over
    cmp byte [ffe_dwait], 0
    je .s3
    inc byte [ffe_dage]
    mov cl, [ffe_dage]
    xor ch, ch
    mov dx, cx
    shl cx, 1
    add cx, dx
    shl cx, 1                   ; (x 6 against three seconds of images: half
    cmp cx, [ffe_msgf]          ; a second)
    jb .s2
    cmp ax, FFE_DLCHUNK
    jae .s3
    mov ax, FFE_DLCHUNK
.s3:
    mov byte [ffe_dage], 0
.s2:
    mov [ffe_dbud], ax
    mov cx, [ffe_clipk]         ; (the clip's frame: the engine's reckoning)
    FFE_VCALL FFV_DSHOW
    or ah, ah                   ; (NOTHING waits: the wait's age starts again.
    jnz .s4                     ; It began again whenever FEWER rows waited -
    mov byte [ffe_dage], 0      ; and under the skill shot's page, whose blink
.s4:                            ; is a few rows written six times a second,
                                ; the score's seven owed after a clip never
                                ; aged: a pull's frames give 160 units and
                                ; the group is 168 - FLIPPER-SPEC 63)
    mov [ffe_dwait], ah
    ret

; ffe_dowe - EVERY LINE OF THE DISPLAY IS OWED AGAIN, IN FULL (a clip has
; ended, for whatever reason: FLIPPER-SPEC 55): the score, the two lines of
; words, the mode's clock are each sent again (the module draws what is not
; what its text layer holds, and owes the glass every row of that layer:
; FFV_DCLIP's stop).
ffe_dowe:
    cmp word [ffth + FFTH_WORDS], 0
    je .r
    or byte [ffe_dpend], 0Fh
.r:
    ret

; -----------------------------------------------------------------------------
; ffe_dline1 - ONE LINE THAT IS OWED, SENT ([ffe_dpend]: the score, then each
; line of words, then the mode's clock), when the frame has FFE_DLINEC counts
; for it ([ffe_dleft], which gives them up). Clobbers everything but DS
; -----------------------------------------------------------------------------
ffe_dline1:
.draw:
    mov al, [ffe_dpend]
    cmp byte [ffe_dsig + 1], 4  ; (the skill shot's page: line B and the
    jne .d00                    ; mode's clock are not written - its picture
    and al, ~0Ch                ; has their rows)
    mov [ffe_dpend], al
.d00:
    or al, al
    jnz .d0
.dno:
    ret
.d0:
    cmp word [ffe_dleft], FFE_DLINEC
    jb .dno
    test al, 1
    jz .d1
    sub word [ffe_dleft], FFE_DLINEC
    and byte [ffe_dpend], ~1    ; the score
    call ffn_big                ; (or what stands in its place: 95)
    jc .dno
    call ffn_score
    push ax
    push dx
    call ffe_fmt                ; SI = its figures, CX = how many
    pop dx
    pop ax
    cmp cl, [ffe_dlen]          ; ANOTHER LENGTH is all its letters in new places (107):
    je .len                     ; it waits for an image that has the time, and the words
    cmp word [ffe_dleft], FFE_DWIDEC ; do not wait for it
    jae .len
    add word [ffe_dleft], FFE_DLINEC
    mov al, [ffe_dpend]
    or byte [ffe_dpend], 1
    or al, al
    jnz .d1
.dno1:
    ret
.len:
    mov [ffe_dlen], cl
    mov [ffe_dscore], ax
    mov [ffe_dscore + 2], dx
    push ds
    pop es
    mov di, ffe_dline
    mov bx, FFW_COLS            ; (the module puts it in the middle: 107)
    sub bx, cx
    cmp cx, FFW_LINE
    jbe .f1
    add si, cx                  ; (over 99,999,999: its last ten)
    mov cl, FFW_LINE
    sub si, cx
    mov bl, FFW_COLS - FFW_LINE
.f1:
    rep movsb
    mov cx, bx
    mov al, ' '
    rep stosb
    mov ax, 0300h
    call ffe_dsend
    ret
.d1:
    test al, 16
    jz .d1p
    sub word [ffe_dleft], FFE_DLINEC
    and byte [ffe_dpend], ~16   ; the page's picture, or its rows dark
    jmp [ffth + FFTH_PAGE]
.d1p:
    test al, 6
    jz .d3
    cmp word [ffe_dleft], FFE_DWORDC
    jb .dno1
    sub word [ffe_dleft], FFE_DWORDC
    mov si, [ffe_l + FFL_TEXT]  ; SI = the text's two lines: an objective's or
    mov bx, [si + FFW_OBJ]      ; a message's, by the signature's high byte
    cmp byte [ffe_dsig + 1], 0
    je .d1a
    mov bx, [si + FFW_MSG]
.d1a:
    add si, bx
    mov al, [ffe_dsig]
    mov bl, 2 * FFW_COLS
    mul bl
    add si, ax
    cmp byte [ffe_dsig + 1], 2  ; (the pause's two lines are ours)
    jb .d1b
    mov si, ffe_ptext
    je .d1b
    mov si, [ffe_l + FFL_TEXT]  ; (the page's one: PLUNGE FOR)
    add si, [si + FFW_SKILL]
.d1b:
    cmp byte [ffe_dsig + 1], 5
    jne .d1c
    mov si, ffe_ntext
    cmp byte [ffe_dsig], FFEN_DISK
    je .d1c
    add si, 2 * FFW_COLS
.d1c:
    call ffa_text               ; ATTRACT (ffattr.inc): a page's two lines
    cmp byte [ffe_dsig + 1], 7
    jb .d1e
    call ffn_lines              ; (the count's, the name's, the best scores')
.d1e:
    mov ax, 0301h               ; the first line, bright...
    test byte [ffe_dpend], 2
    jnz .d2
    add si, FFW_COLS
    mov ax, 0202h               ; ...the second
.d2:
    mov bl, al
    shl bl, 1
    not bl
    and [ffe_dpend], bl
    push ax
    call ffe_dcomp
    pop ax
    call ffe_dsend
    ret
.d3:
    sub word [ffe_dleft], FFE_DLINEC
    and byte [ffe_dpend], ~8    ; the mode's clock
    mov cx, [ffe_dbar]
    mov al, 3
    FFE_VCALL FFV_DTEXT
    ret

; ffe_clipreq - THE CLIP A STEP'S EVENTS ASK FOR ([ffe_creq], ffe_sfxev's: of
; two in one step the one sim/CLIPS-RULE.md's table puts first), with the
; state as that step left it: anything waiting is forgotten; if no ball moves
; it is to start, and this step is its first ([ffe_clipq], [ffe_clipqt]:
; ffe_display starts it, in this image); if one moves it is dropped - but the
; tilt's, which WAITS for the drain. Clobbers AX, BX, CX, DX
ffe_clipreq:
    mov al, [ffe_creq]
    cmp word [ffth + FFTH_ASK], 0
    je .q
    call [ffth + FFTH_ASK]
.q:
    cmp al, 0FFh
    je .r
    mov byte [ffe_clipwant], 0FFh
    call [ffth + FFTH_HELD]
    or cl, cl
    jz .mv
    mov [ffe_clipq], al
    mov dx, [ffs_t]
    mov [ffe_clipqt], dx
    ret
.mv:
    mov byte [ffe_clipq], 0FFh
    mov bx, [ffth + FFTH_CLIPS]
    cmp al, [bx + 1]
    jne .r
    mov [ffe_clipwant], al
.r:
    ret
; ffe_dsend - AL = the display's line, AH = its shade: [ffe_dline] to it
ffe_dsend:
    push ds
    pop es
    mov si, ffe_dline
    FFE_VCALL FFV_DTEXT
    ret

; -----------------------------------------------------------------------------
; ffe_dcomp - a line of words as the table has it - SI, FFW_COLS bytes - into
; [ffe_dline] with its FIGURES filled in: a byte of 80h up is one (ffabi.inc's
; FFWC_*): the ball's number, the locks, the multiplier, a mode's seconds, or
; a number in figures that runs to the line's end. Clobbers AX, BX, CX, DX,
; SI, DI, ES
; -----------------------------------------------------------------------------
ffe_dcomp:
    push ds
    pop es
    mov di, ffe_dline
    mov cx, FFW_COLS
.c:
    lodsb
    or al, al
    js .f
.p:
    stosb
    loop .c
    ret
.f:
    cmp al, FFWC_NUM
    jae .num
    mov ah, al                  ; AH = which
    cmp ah, FFWC_SEC10
    je .sec
    cmp ah, FFWC_SEC1
    je .sec
    push cx                     ; (the table's: AL = the digit)
    push si
    push di
    call [ffth + FFTH_FIG]
    pop di
    pop si
    pop cx
    push ds
    pop es
    jmp short .dg
.sec:
    mov bl, ah                  ; a mode's seconds: tens (blank for none), units
    mov al, [ffe_dsecs]
    xor ah, ah
    mov bh, 10
    div bh
    cmp bl, FFWC_SEC1
    jne .t10
    mov al, ah
    jmp short .dg
.t10:
    or al, al
    jnz .dg
    mov al, ' ' - '0'
.dg:
    add al, '0'
    jmp short .p
.num:
    push cx                     ; (the room: this place to the line's end)
    push di
    cmp al, FFWC_HIGH
    jae .n0
    call [ffth + FFTH_FIG]      ; (DX:AX: a number of the table's own)
    jmp short .n1
.n0:
    mov ax, [ffe_hi]
    mov dx, [ffe_hi + 2]
    je .n1
    mov ax, [ffs_score]
    mov dx, [ffs_score + 2]
.n1:
    call ffe_fmt                ; SI = its figures, CX = how many
    pop di
    pop bx
    cmp cx, bx
    jbe .n2
    mov cx, bx
.n2:
    sub bx, cx
    rep movsb
    mov cx, bx
    mov al, ' '
    rep stosb
    ret

FFE_CLIPFPS equ 12              ; a clip's frames a second (tools/fftable.py
                                ; refuses a clip made at another rate)


; -----------------------------------------------------------------------------
; ffe_sfxev - THE STEP'S EVENTS AS SOUND (FLIPPER-SPEC 14): each event's
; effect and priority from the table's FFC_SFX, the frame keeping the one of
; the highest priority (the later of two equal). NOTHING SOUNDS HERE: the
; frame hands the choice back to the spine, which calls the sound after the
; frame's work (Bonanza's rule: bzgame.inc counts events in the step and
; bzs_events turns them into sound once a frame). Clobbers AX, BX, SI
; -----------------------------------------------------------------------------
ffe_sfxev:
    mov byte [ffe_evf], 1       ; (the display looks at what it says: ffe_display)
    mov byte [ffe_creq], 0FFh
    xor si, si
.e:
    mov ax, [ffs_ev + si]       ; AH = the code, AL = its argument
    cmp ah, [ffth + FFTH_EVLAST]
    jbe .e0
    jmp .n3
.e0:
    mov bl, ah
    xor bh, bh
    shl bx, 1
    add bx, [ffe_l + FFL_SFX]
    mov dx, [bx]                ; DL = the effect, DH = its priority
    call [ffth + FFTH_SFX]      ; (an argument may have an effect of its own)
    cmp dl, 0FFh
    je .n
    cmp dh, [ffe_sfx + 1]
    jb .n
    mov [ffe_sfx], dx
.n:
    cmp word [ffth + FFTH_WORDS], 0
    je .n2
    cmp word [ffth + FFTH_ASK], 0
    jne .n2                     ; (its displays are its own)
    mov bl, ah                  ; ...what the display says of it (FFC_SCENES:
    xor bh, bh                  ; a message, a clip)
    mov di, bx
    shl bx, 1
    add bx, di
    mov di, [ffe_l + FFL_TEXT]
    add bx, [di + FFW_EV]
    add bx, di
    mov dx, [bx]                ; DL = the message, DH = FFWF_*
    test dh, FFWF_ARG1
    jz .m0
    cmp al, 1
    jne .n2
.m0:
    cmp dl, 0FEh
    jb .mm
    jne .nm                     ; (0FFh: it has no words)
    mov word [ffe_msgt], 1      ; 0FEh: the message showing comes down (a
    call ffn_down               ; ball's end: the page empties its queue), and
    jmp short .nm               ; its bonus is counted out
.mm:
    test dh, FFWF_ARG
    jz .m1
    add dl, al
.m1:
    mov [ffe_msg], dl
    mov dx, [ffe_msgf]
    mov [ffe_msgt], dx
.nm:
    mov dl, [bx + 2]            ; its clip: the step keeps the one the rule's
    mov di, [ffth + FFTH_CLIPS] ; table puts first (its list: how many, the one
    cmp dl, [di]                ; that may wait, and each one's rank)
    jae .n2
    mov bl, dl
    xor bh, bh
    mov dh, [di + 2 + bx]
    mov bl, [ffe_creq]
    cmp bl, [di]
    jae .nq
    cmp dh, [di + 2 + bx]
    jae .n2
.nq:
    mov [ffe_creq], dl
.n2:
    mov bl, ah                  ; ...what the music does (FFC_MUSIC): a song
    xor bh, bh                  ; ONCE over whatever plays - the frame keeps
    shl bx, 1                   ; the last - and, for an event with a song of
    mov di, [ffe_l + FFL_MUS]   ; its own (the Singularity), that song wanted
    add bx, [di + FFU_EVM]      ; for one pass of it (ffe_muswant)
    mov cx, [bx + di]           ; CL = the sting, CH = the song
    cmp cl, FFUC_NONE
    je .u1
    mov [ffe_mus], cl
.u1:
    cmp ch, FFUC_MODE
    jae .u2
    mov [ffe_csong], ch
    push ax
    mov ax, [di + FFU_SINGT]
    mul word [ffe_rate]
    add ax, [ffs_t]
    mov [ffe_cend], ax
    pop ax
.u2:
    push si
    call [ffth + FFTH_EVENT]    ; ...and what of the table's it strikes
    pop si
.n3:
    inc si
    inc si
    cmp si, [ffs_nev]
    jb .e
    jmp ffe_clipreq

; =============================================================================
; ffe_cliptgt - THE CAMERA FRAMES A DISPLAY FOR A CLIP (the owner's rule of
; 2026-12-22; sim/CLIPS-RULE.md "The camera" and sim/ffui.js clipTarget,
; ported line for line; FLIPPER-SPEC 43). Asked once an image while a clip
; shows; it holds nothing from image to image. BX = the card's FFC_DESC, DI =
; the line of the place ffe_play chose (a wormhole's exit; the plunger for a
; lock). -> CF = 1: the ordinary camera; else AX = the line the view's top
; goes to:
;   places   ST_WORM: the exit. ST_HOLE: the hole - and for a lock the
;            plunger too, until a second of the hold is left, when the
;            ordinary camera takes it to the plunger. Any other state: the
;            ordinary camera (the plunger's line is in its zone at the foot)
;   rule 3   a display is whole in view and a place is in view, SHOW inside:
;            the line it is on. No move
;   rule 4   else, of every display and place, lo = max(top, y1 + ART - VIEW,
;            p - VIEW + KEEP + 1) and hi = min(bottom, y0 - ART, p - KEEP) - each
;            brought to a whole scroll row - and the camera's line brought
;            into lo..hi; the nearest of them, the first found of two as near
;   rule 5   no display and place share a view: the ordinary camera
; A DISPLAY IS SHOWN WITH ITS FRAME (the owner: at the dots' own edge the
; panel "looks cut off even though it isn't"): whole in view is from line
; y1 + ART - VIEW to line y0 - ART (FFP_DISP, FFP_DLINES, FFP_ART). Clobbers
; CX, DX, SI
; =============================================================================
ffe_cliptgt:
    call [ffth + FFTH_CLIPPL]   ; the places ([ffe_ctp], [ffe_ctn]: two bytes each)
    jc .ord
    ; rule 3
    lea si, [bx + FFP_DISP + 2]
    mov cx, 2
.w:
    mov ax, [ffe_cam]
    add ax, [bx + FFP_ART]
    cmp ax, [si]                ; cam <= y0 - ART ...
    ja .wn
    sub ax, [bx + FFP_ART]
    add ax, [bx + FFP_VIEW]
    mov dx, [si]
    add dx, [bx + FFP_DLINES]
    add dx, [bx + FFP_ART]
    cmp ax, dx                  ; ... and cam + VIEW >= y1 + ART
    jb .wn
    push si
    xor si, si
.wp:
    mov dx, [ffe_ctp + si]
    mov ax, [ffe_cam]
    add ax, [bx + FFP_SHOW]
    cmp dx, ax
    jl .wpn
    sub ax, [bx + FFP_SHOW]
    sub ax, [bx + FFP_SHOW]
    add ax, [bx + FFP_VIEW]
    cmp dx, ax
    jge .wpn
    pop si
    mov ax, [ffe_cam]
    clc
    ret
.wpn:
    inc si
    inc si
    cmp si, [ffe_ctn]
    jb .wp
    pop si
.wn:
    add si, 4
    loop .w
    ; rule 4
    mov word [ffe_ctd], 7FFFh
    lea si, [bx + FFP_DISP + 2]
    mov cx, 2
.d:
    push cx
    push si
    xor di, di
.p:
    mov dx, [ffe_ctp + di]      ; DX = the place
    mov ax, [si]
    add ax, [bx + FFP_DLINES]
    add ax, [bx + FFP_ART]
    sub ax, [bx + FFP_VIEW]     ; y1 + ART - VIEW
    mov cx, dx
    sub cx, [bx + FFP_VIEW]
    add cx, [bx + FFP_KEEP]
    inc cx                      ; p - VIEW + KEEP + 1
    cmp ax, cx
    jge .l1
    mov ax, cx
.l1:
    cmp ax, [bx + FFP_TOP]      ; the camera's first top line
    jge .l2
    mov ax, [bx + FFP_TOP]
.l2:
    mov cx, [bx + FFP_ROWL]     ; (up to a whole row)
    dec cx
    add ax, cx
    not cx
    and ax, cx
    mov [ffe_ctlo], ax
    mov ax, [si]                ; y0 - ART
    sub ax, [bx + FFP_ART]
    sub dx, [bx + FFP_KEEP]     ; p - KEEP
    cmp ax, dx
    jle .h1
    mov ax, dx
.h1:
    cmp ax, [bx + FFP_MAXLINE]  ; ...and its last
    jle .h2
    mov ax, [bx + FFP_MAXLINE]
.h2:
    and ax, cx                  ; (down to a whole row)
    cmp ax, [ffe_ctlo]
    jl .pn                      ; they cannot share a view
    mov dx, [ffe_cam]
    cmp dx, ax
    jg .t1                      ; above hi: hi
    mov ax, [ffe_ctlo]
    cmp dx, ax
    jl .t1                      ; below lo: lo
    mov ax, dx
.t1:
    sub dx, ax
    jns .t2
    neg dx
.t2:
    cmp dx, [ffe_ctd]
    jae .pn
    mov [ffe_ctd], dx
    mov [ffe_ctb], ax
.pn:
    inc di
    inc di
    cmp di, [ffe_ctn]
    jb .p
    pop si
    pop cx
    add si, 4
    dec cx
    jz .dd
    jmp .d
.dd:
    mov di, [ffe_bcy]
    cmp word [ffe_ctd], 7FFFh
    je .ord
    mov ax, [ffe_ctb]
    clc
    ret
.ord:
    mov di, [ffe_bcy]
    stc
    ret

