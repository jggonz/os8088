; =============================================================================
; svrain.inc - MODES 6 and 7: rain, and rain on the wind (SPEC.md 79.5.13)
;
; ONE ENGINE, TWO PICTURES. Both modes are streaks of rain falling through the
; screen, and they differ in what the streaks may do:
;
;   * RAIN (`sv_rain_init`) falls straight down at three depths - far drops
;     short, slow and dim, near ones long, fast and bright - and each one
;     lands on a row its depth chooses and SPLASHES: a crown and a ripple
;     that widens over four frames. Near drops land low on the screen and far
;     ones high, which is all the perspective there is and all it needs.
;   * WIND AND RAIN (`sv_wind_init`) is a sheet of storm-grey streaks at ONE
;     speed, slanted by a wind that gusts: the slope walks toward a target
;     that is re-rolled every two to six seconds, and about one gust in five
;     turns the wind round. Drops come in over the top edge AND the upwind
;     side, in proportion to the rain each edge sees, so the whole screen is
;     covered at every angle (rule 1 in saver.asm's header).
;
; --- A DROP IS ONE ARRIVAL A FRAME, and it is the sea's union trick ----------
; Each drop is a 1bpp BAND covering what it left on the glass last frame AND
; what it puts there now, with only the new picture's bits set, and the band
; goes down in ONE OSAPI_GFX_BLIT1 (sv_bnd_put). Opaque, so drawing the new
; streak IS erasing the old one: nothing is ever absent, no pixel is written
; twice, and no remnant can survive. Points were priced and lose: a committed
; point is ~120us on the 4.77MHz 8088 (PERFORMANCE.md Set 143), and a fast
; streak moves a dozen of them a frame each way.
;
; --- AND ON THE 8088 THE ARITHMETIC AROUND IT COSTS AS MUCH AS THE ARRIVAL ---
; Measured on MartyPC's 5150 with a CGA: a BLIT1 is ~0.65ms and ~25us a row,
; and the first draft's own per-drop work - a union of two rects, a cleared
; band, a composed streak - was ANOTHER millisecond on top of it: rain's frame
; was 24.8ms of arithmetic beside 22.7ms of blits. So neither picture composes
; a band in the general case any more:
;
;   * A falling RAIN drop's band is ALWAYS v rows of nothing over L rows of its
;     one bit - the same bytes every frame - so it is a POINTER into a column
;     built at init (sv_rn_col), and its splash's four frames and the erase
;     after them are bands built at init too (sv_rn_spb, sv_rn_zero). A rain
;     frame composes nothing at all.
;   * WIND AND RAIN moves rigidly (below), so the box a drop's band covers is
;     the same box about its head for every drop of a depth, every frame - it
;     is worked out ONCE a frame for each of the three depths (sv_rn_wcalc),
;     and a drop's own work is its streak's L rows and the blit.
;
; --- AN OPAQUE BAND WIPES WHATEVER ELSE IS UNDER IT, so drops are KEPT APART --
; Two bands that overlap cut each other's streaks for as long as they do, and
; that is a visible defect rather than a cost. Each picture keeps its drops
; apart by its own construction rather than by a test every frame:
;
;   * RAIN owns BYTE LANES. A drop's x never changes, its streak is one pixel
;     wide, and its splash reaches one byte either side - so a drop takes the
;     lane its x is in, and is born only where neither neighbour lane holds a
;     drop. Two streaks therefore never share a byte. The one contact left is
;     two splashes in the byte between them at the same rows on the same
;     frames, which is a few pixels for one frame, and rare.
;   * WIND AND RAIN moves RIGIDLY: every drop has the same speed and the same
;     slope at every instant, so the whole sheet moves by one (dx, dy) a frame
;     and no two drops ever move relative to each other. A drop is born only
;     where no living one is within a band's reach - one test a BIRTH, a few a
;     frame, and never one a frame per pair.
;
; --- THE COUNT IS PRICED ON THE 8088, per adapter ---------------------------
; sv_rn_cnt holds two numbers a mode, the 8088's and every faster CPU's
; (OSAPI_CPU_INFO, rule 47's measured capability), and on the 8088 and the 286
; the count is cut by the screen's height with a constant MEASURED per mode
; (sv_rn_ck): every mode keeps 25-35% of the tick idle on MartyPC's 5150 with
; a CGA, a Hercules and a VGA (SPEC.md 79.5.13's table).
; =============================================================================

SV_RNMAX    equ 40              ; drop records: the most any machine runs
SV_RNBW     equ 10              ; the wind's band: bytes a row at most...
SV_RNBH     equ 72              ; ...and rows (a near VGA drop: 52 + 18)
SV_RNVMAX   equ 32              ; a falling rain drop's static band: v rows of
SV_RNLMAX   equ 48              ; nothing above L rows of its bit (sv_rn_drop)
SV_RNCOLSZ  equ SV_RNVMAX + SV_RNLMAX
SV_RNSPN    equ 4               ; a splash's frames
SV_RNSPH    equ 6               ; ...its rows: GY - 4 .. GY + 1...
SV_RNSPB    equ 3 * SV_RNSPH    ; ...and a frame's band: 3 bytes a row
SV_RNLN     equ 130             ; lane bytes: 128 lanes on VESA's 1024, and a
                                ; guard either side so lane - 1 and lane + 1
                                ; are always inside the array
SV_RNHMAX   equ 480             ; lengths and speeds stop growing here (sv_rn_hk)
SV_WNB      equ 128             ; the wind's x is biased by this many px, so
                                ; 1/32 px reaches VESA's 1024 + margins
                                ; UNSIGNED: (1024 + 64 + 128) * 32 < 65,536
SV_RNWAIT   equ 80h             ; DR_ST: waiting, the low bits a countdown

DR_X        equ 0               ; dw: the head's x in 1/32 px (fixed point);
                                ; the wind's is px + SV_WNB, and unsigned
DR_Y        equ 2               ; dw: the head's y, px, signed
DR_GY       equ 4               ; dw: rain - the row it splashes on
DR_C        equ 4               ; db: wind - its depth's row in sv_rn_wc
DR_OX       equ 6               ; dw: rain - its lane's x, a multiple of 8
DR_SPB      equ 8               ; dw: rain - its splash bands, for its bit
DR_V        equ 10              ; db: px a frame
DR_L        equ 11              ; db: streak rows
DR_INK      equ 12              ; db: the COLOUR, sv_ink's answer kept at birth
DR_ST       equ 13              ; db: 0 falling, 1..SV_RNSPN + 1 the splash,
                                ; SV_RNWAIT + n waiting n frames
DR_SRC      equ 14              ; dw: rain - its static band, at the streak
DR_SZ       equ 16

WC_T        equ 0               ; dw: the tail's x behind the head, 1/32 px
WC_MIN      equ 2               ; dw: the band's left, from the head's x, 1/32
WC_MAX      equ 4               ; dw: ...and its right
WC_Y0       equ 6               ; dw: the band's top, from the head's row
WC_ROWS     equ 8               ; db: ...and its rows, L + v
WC_SZ       equ 10
%if WC_SZ != 2 * 5
 %error "svrain.inc: sv_rn_wborn finds a depth's box as twice its sv_rn_dep row"
%endif

; -----------------------------------------------------------------------------
; sv_rn_init - a whole sky, already falling: RAIN and WIND AND RAIN both
; in:  BX = the mode * 2, sv_pick's own index into sv_initp - which is how one
;      entry serves both table rows - and the gfx lock is HELD and the screen
;      has just been cleared. Which picture it is, is [sv_mode] from here on
; -----------------------------------------------------------------------------
sv_rn_init:
    sub bx, SV_RAIN * 2         ; BX = 0 rain, 2 wind: the mode's pair in
    mov cx, [bx + sv_rn_ck]     ; sv_rn_cnt, and CX = its cut's K
    call OSAPI_CPU_INFO         ; AL = the tier. CF = 1 below CPU_286, so
    cmp al, CPU_8086 + 1        ; past the 8088 BX names the faster count
    sbb bx, -1                  ; (a 286's is cut, below)
    cmp al, CPU_386             ; ...and a 386 and every later CPU takes it
    mov al, [bx + sv_rn_cnt]    ; as it is (SPEC.md 141.2)
    jae .n
    mov dx, cx                  ; cut to the screen: a band's rows grow with
    add dx, 200                 ; its height and so does the arrival, so
    mov ah, 0                   ; n * (K + 200) / (K + h), K the mode's
    mul dx
    add cx, [sv_h]
    div cx
.n:
    mov [sv_rn_n], al

                                ; the union is NOT zero: the last mode's state
                                ; is under it, and the lane map must start
    cld                         ; empty (ES is ours: sv_pick) - and so, since
    mov di, SV_RN_Z0            ; driver size pass 3, does the whole run from
    mov cx, SV_RN_ZN            ; sv_rn_s to the end of the buffers: rain's
    xor al, al                  ; bands are then only their lit bytes, the
    rep stosb                   ; erase band is there already, rain's slope
                                ; and step are 0, the gust walk's every-other-
                                ; frame byte starts even (nothing else writes
                                ; it, and at a last mode's 2..255 `xor 1`
                                ; never reached zero: the wind walked EVERY
                                ; frame) and every drop record is zero, which
                                ; is how sv_rn_born knows a birth is the
                                ; init's - and a zero record is a drop at
                                ; x = -128 px, which never refuses the wind's
                                ; room test, where a last mode's bytes could
    cmp byte [sv_mode], SV_RAIN
    jne .nocols
    ; --- RAIN'S STATIC BANDS (sv_rn_rain). Built at every start of the mode,
    ; in well under a millisecond, and only read after
    mov di, sv_rn_col           ; for each bit of a byte: SV_RNVMAX rows of
    mov ah, 80h                 ; nothing, then SV_RNLMAX rows of that bit
.cols:
    add di, SV_RNVMAX           ; (zero already, and CH is: rep spent CX)
    mov cl, SV_RNLMAX
    mov al, ah
    rep stosb
    shr ah, 1
    jnz .cols
    mov si, sv_rn_spr           ; each splash frame at each bit offset: the
.sfr:                           ; 16-pixel row shifted across three bytes
    xor cx, cx                  ; CL = the shift
.sbit:
    push si
    mov ch, SV_RNSPH
.srow:                          ; the row: its left half, and the right is
    lodsb                       ; that half mirrored (sv_rn_spr), BL walking
    mov ah, al                  ; the bits in from BH behind a sentinel that
    mov bh, al                  ; falls out as the carry after the eighth
    mov bl, 1
.rv:
    shr bh, 1
    rcl bl, 1
    jnc .rv
    mov al, bl                  ; ...then shifted right CL across 3 bytes:
                                ; the two high ones are AX >> CL, and the bits
    mov dx, ax                  ; that leave are what a rotate carries round
    shr ax, cl                  ; to the top of DH - over AH's own bits, which
    ror dx, cl                  ; the XOR takes back off (they cannot overlap:
    xor dh, ah                  ; AH holds 8 - CL bits, the carry CL)
    xchg al, ah
    stosw
    mov al, dh
    stosb
    dec ch
    jnz .srow
    pop si
    inc cx
    cmp cl, 8
    jb .sbit
    add si, SV_RNSPH
    cmp si, sv_rn_spr + SV_RNSPN * SV_RNSPH
    jb .sfr                     ; (and the nothing an erase puts down, after
.nocols:                        ; them, is zero already)

    cmp byte [sv_mode], SV_RAIN
    je .births
    mov al, SV_WNKV             ; THE WIND: its one speed...
    call sv_rn_hk
    mov [sv_rn_v], al
    mov si, sv_rn_dep + 15 + 1  ; ...the three depths' streak lengths...
    mov di, sv_rn_wl
.wl:
    mov al, [si]
    call sv_rn_hk
    mov [di], al
    add si, 5
    inc di
    cmp di, sv_rn_wl + 3
    jb .wl
    call OSAPI_RAND             ; ...a direction for it to blow...
    mov al, 12
    or ah, ah
    jns .dir
    neg al
.dir:
    mov [sv_rn_s], al
    mov [sv_rn_tgt], al
    mov byte [sv_rn_gc], 54
    call sv_rn_wcalc
    ; ...and how far apart two births must be, for the WHOLE session: a
    ; band reaches back from its head by the streak's slant and a frame's
    ; step, (L + v) * |s| / 32, and up to 10 more either side to its bytes
    ; and its margin - so heads at least that plus 22 apart across, OR L + v
    ; + 1 apart down, have bands that cannot meet. Priced at the steepest slope the wind ever reaches, so a
    ; gust cannot push two drops together
    mov al, [sv_rn_wc + 2 * WC_SZ + WC_ROWS]
    mov ah, 0                   ; AX = L + v, the longest depth's (a byte:
    inc ax                      ; SV_RNBH, asserted below)
    mov [sv_rn_hsep], ax
    dec ax
    mov dx, SV_WNSMAX
    mul dx                      ; ...* |s| in 1/32 px
    add ax, 22 * 32
    shr ax, 1                   ; (halved: compared with a halved difference)
    mov [sv_rn_wsep], ax
.births:                        ; births SCATTERED over the screen, not at
    mov si, sv_rn_tab           ; the top: a sky that starts empty and fills
    mov cl, [sv_rn_n]           ; from the top for a second reads as a
    mov ch, 0                   ; screen that is loading. A record still zero
.one:                           ; is how sv_rn_born tells (a waiting one is
    push cx                     ; SV_RNWAIT and up)
    call sv_rn_born
    pop cx
    add si, DR_SZ
    loop .one
    ret

; -----------------------------------------------------------------------------
; sv_rn_hk - AL = k -> AX = max(1, h * k / 256): a length in 256ths of the
; screen's height, so a picture is the same picture on every adapter - h at
; most SV_RNHMAX. sv_rn_hkr - the same of the whole height, for a row
; clobbers: DX
; -----------------------------------------------------------------------------
sv_rn_hk:
    mov dx, SV_RNHMAX           ; a length or a speed: a VESA 768 lines gets
    cmp dx, [sv_h]              ; VGA's, which the static bands are built for
    jbe sv_rn_hk1
sv_rn_hkr:                      ; a ROW: the whole screen's
    mov dx, [sv_h]
sv_rn_hk1:
    xor ah, ah
    mul dx                      ; DX:AX = h * k, at most 768 * 255
    mov al, ah
    mov ah, dl
    or ax, ax
    jnz .r
    inc ax
.r:
    ret

; -----------------------------------------------------------------------------
; sv_rn_born - drop SI gets a depth and a place, or waits
; in:  SI = the record: zero (sv_rn_init's) to scatter it over the screen,
;      or waiting (DR_ST = SV_RNWAIT) to come in over an edge
; out: DR_ST = 0 born, or SV_RNWAIT + n to try again in n frames.
;      Nothing is on the glass for it either way
; clobbers: AX, BX, CX, DX, DI, BP
; -----------------------------------------------------------------------------
sv_rn_born:
    call OSAPI_RAND             ; THE DEPTH: far 40%, middle 35%, near 25%
    mov bx, sv_rn_dep           ; (AH, never the low bits: sv_rndn's header)
    cmp ah, 102
    jb .dep
    add bx, 5
    cmp ah, 192
    jb .dep
    add bx, 5
.dep:
    cmp byte [sv_mode], SV_RAIN
    je .dw
    add bx, 15                  ; the wind's three rows follow the rain's
.dw:
    mov al, [bx + 2]
    call sv_ink                 ; the colour, ONCE: a frame reads it as is
    mov [si + DR_INK], al
    mov al, [bx]                ; v and L, in 256ths of h (asserted to fit
    call sv_rn_hk               ; the static bands at SV_RNHMAX) - the wind's
    mov [si + DR_V], al         ; too, which are its one speed and the depth's
    mov al, [bx + 1]            ; length (sv_rn_v and sv_rn_wl are these same
    call sv_rn_hk               ; numbers, worked out once for sv_rn_wcalc)
    mov [si + DR_L], al
    cmp byte [sv_mode], SV_RAIN
    je .rain
    jmp sv_rn_wborn
.rain:

    ; --- RAIN: a ground row by depth, and a lane of its own -----------------
    mov cl, [bx + 4]
    mov ch, 0
    call sv_rndn
    add al, [bx + 3]
    call sv_rn_hkr
    mov [si + DR_GY], ax

    mov cl, [sv_ncol]           ; a random lane, and a walk from it to the
    mov ch, 0                   ; first one whose neighbours are both empty
    call sv_rndn
    mov bx, ax
    mov cl, [sv_ncol]
.lane:
    mov al, [bx + sv_rn_occ]    ; occ is offset by one: [occ + l + 1] is lane
    or al, [bx + sv_rn_occ + 1] ; l, so this ORs lanes l - 1, l and l + 1
    or al, [bx + sv_rn_occ + 2]
    jz .free
    inc bx
    cmp bl, [sv_ncol]
    jb .nwrap
    xor bx, bx
.nwrap:
    loop .lane
    jmp sv_rn_wait              ; a full sky: try again shortly
.free:
    mov byte [bx + sv_rn_occ + 1], 1
    mov cx, 8                   ; x anywhere in the lane's byte
    call sv_rndn
    mov cl, 3
    shl bx, cl
    mov [si + DR_OX], bx        ; the band's x: the lane, whatever the bit
    mov dx, ax
    mov cl, SV_RNCOLSZ          ; its static column, at the streak...
    mul cl
    add ax, sv_rn_col + SV_RNVMAX
    mov [si + DR_SRC], ax
    mov ax, dx
    mov cl, SV_RNSPB            ; ...and its splash frames
    mul cl
    add ax, sv_rn_spb
    mov [si + DR_SPB], ax
    lea ax, [bx + 0]
    add ax, dx                  ; AX = px
    mov cl, 5
    shl ax, cl
    or al, 16                   ; the middle of the pixel, in 1/32
    mov [si + DR_X], ax         ; ...so X's HIGH BYTE IS THE LANE: px * 32
                                ; / 256 = px / 8, which is what the release
                                ; reads back
    mov cx, [sv_h]              ; the head starts above the glass, staggered
    shr cx, 1                   ; by up to a quarter screen so births in one
    shr cx, 1                   ; frame do not arrive in a row...
    xor bx, bx
    cmp byte [si + DR_ST], 0    ; zero: the init's birth (sv_rn_init)
    jne .above
    mov bx, [si + DR_GY]        ; ...or, at the start, ANYWHERE above its
    add cx, bx                  ; ground, so the sky is already falling
.above:
    call sv_rndn
    sub bx, ax
    dec bx
    mov [si + DR_Y], bx
    mov byte [si + DR_ST], 0
    ret

; --- WIND: the sheet's one speed, a place on an inflow edge, and room -------
; The rain crossing the top edge is w * v and the rain crossing the upwind
; side is h * v * |s|/32, so a birth takes the side with probability
; h|s| / (32w + h|s|) - which keeps the sheet uniform at every angle rather
; than thinning out toward the downwind corner.
sv_rn_wborn:
    lea ax, [bx - (sv_rn_dep + 15)] ; the depth's row of sv_rn_wc: its row
    shl ax, 1                   ; of sv_rn_dep is 5 bytes and a box WC_SZ
    mov [si + DR_C], al
    cmp byte [si + DR_ST], 0    ; zero: the init's birth (sv_rn_init)
    jne .edge
    mov cx, [sv_w]              ; at the start: anywhere on the glass
    call sv_rndn
    xchg ax, bx
    mov cx, [sv_h]
    call sv_rndn
    xchg ax, bx                 ; AX = px, BX = y
    jmp short .room
.edge:
    mov al, [sv_rn_s]
    cbw
    cwd
    xor ax, dx
    sub ax, dx                  ; AX = |s|
    mul word [sv_h]
    mov bp, ax                  ; BP = h|s|
    mov dx, [sv_w]
    mov cl, 5
    shl dx, cl                  ; 32w (720 * 32 = 23,040: a word)
    add dx, bp
    mov cx, dx
    call sv_rndn
    cmp ax, bp
    jb .side
    mov cx, [sv_w]              ; --- the TOP: anywhere across, the whole
    call sv_rndn                ; streak above the glass
    mov cl, [si + DR_V]
    mov ch, 0
    push ax
    call sv_rndn
    xchg ax, bx
    pop ax
    not bx                      ; BX = -1 - rnd(v)
    jmp short .room
.side:
    mov cx, [sv_h]              ; --- the UPWIND SIDE: any height, the head
    call sv_rndn                ; one pixel off the edge. The tail is upwind
    xchg ax, bx                 ; of the head, so the streak is off too
    mov ax, -1
    cmp byte [sv_rn_s], 0
    jge .room
    mov ax, [sv_w]
.room:
    ; AX = the head's px, BX = its y. NO LIVING DROP WITHIN REACH: the sheet
    ; moves rigidly, so two drops that start a band apart stay a band apart
    add ax, SV_WNB
    mov cl, 5
    shl ax, cl
    or al, 16
    mov [si + DR_X], ax
    mov [si + DR_Y], bx
    mov di, sv_rn_tab
    mov cl, [sv_rn_n]
    mov ch, 0
.near:
    cmp di, si
    je .next
    cmp byte [di + DR_ST], 0
    jne .next                   ; waiting: nothing to keep away from
    mov dx, [di + DR_Y]
    sub dx, bx
    jns .dyp
    neg dx
.dyp:
    cmp dx, [sv_rn_hsep]
    jae .next
    mov dx, [di + DR_X]
    sub dx, ax                  ; two UNSIGNED x: the borrow is the 17th bit,
    rcr dx, 1                   ; and the halved difference a signed word
    jns .dxp
    neg dx
.dxp:
    cmp dx, [sv_rn_wsep]
    jb sv_rn_wait               ; too close: let the sheet move on first
.next:
    add di, DR_SZ
    loop .near
    mov byte [si + DR_ST], 0
    ret

; --- sv_rn_wait - drop SI waits 1..4 frames to be born again. HERE, after the
; wind's room test, so that test's `jb` reaches it short
sv_rn_wait:
    mov cx, 4
    call sv_rndn
    add al, SV_RNWAIT + 1
    mov [si + DR_ST], al
    ret

; -----------------------------------------------------------------------------
; sv_rn_step - one frame of either picture
; in:  the gfx lock is HELD
; -----------------------------------------------------------------------------
sv_rn_step:
    cmp byte [sv_mode], SV_RAIN
    je .drops
    ; --- THE WIND. The slope walks one 32nd of a pixel a row toward its
    ; target every other frame - a full swing from one side to the other is
    ; about five seconds - and the target is re-rolled every two to six
    dec byte [sv_rn_gc]
    jnz .walk
    mov cx, 72
    call sv_rndn
    add al, 36
    mov [sv_rn_gc], al
    call OSAPI_RAND
    mov dl, [sv_rn_tgt]         ; the direction it is blowing...
    cmp ah, 52                  ; ...and about one gust in five turns it
    jae .keep
    neg dl
.keep:
    mov cx, SV_WNSMAX - 5
    call sv_rndn
    add al, 6                   ; 6..SV_WNSMAX: a gentle slant to 3 in 4
    or dl, dl
    jns .tpos
    neg al
.tpos:
    mov [sv_rn_tgt], al
.walk:
    xor byte [sv_rn_odd], 1
    jz .drops
    mov al, [sv_rn_s]
    cmp al, [sv_rn_tgt]
    je .drops
    jl .up
    dec ax
    dec ax
.up:
    inc ax
    mov [sv_rn_s], al
    call sv_rn_wcalc
.drops:
    mov si, sv_rn_tab
    mov cl, [sv_rn_n]
    mov ch, 0
.one:
    push cx
    call sv_rn_drop
    pop cx
    add si, DR_SZ
    loop .one
    ret

; -----------------------------------------------------------------------------
; sv_rn_wcalc - the wind's step across a frame, and each depth's band box
;
; THE SHEET MOVES RIGIDLY, so where a drop's band reaches is the same about
; its head for every drop of one depth: the new streak runs back (L - 1) * s
; 32nds from the head, the old one is the same streak a frame's step (dx, v)
; behind it, and the band is the box round both. Worked out here when the
; slope changes - every other frame of a gust, never otherwise - and only
; READ per drop. The box is two pixels wider each side than the two streaks,
; and more than what a slope that changed by one 32nd since the last frame
; moves a tail by: (L - 1) / 32, a pixel and a sixteenth for VGA's longest.
; clobbers: AX, BX, CX, DX, SI
; -----------------------------------------------------------------------------
sv_rn_wcalc:
    mov al, [sv_rn_v]
    cbw
    xchg ax, cx
    mov al, [sv_rn_s]
    cbw
    imul cx
    mov [sv_rn_dx], ax          ; dx = v * s
    mov si, sv_rn_wl
    mov bx, sv_rn_wc
.c:
    mov al, [si]                ; L
    dec ax
    cbw
    xchg ax, cx
    mov al, [sv_rn_s]
    cbw
    imul cx                     ; T = (L - 1) * s
    mov [bx + WC_T], ax
    add ax, [sv_rn_dx]          ; the four ends about the new head are 0, -T,
    neg ax                      ; -dx and -dx - T, and T and dx have s's sign
    cwd                         ; (L - 1 >= 0, v > 0): so the least is
    mov cx, ax                  ; Q = -(T + dx) when that is negative and the
    and cx, dx                  ; most is Q when it is positive, the other 0
    not dx                      ; (driver size pass 3: it was a min/max over
    and dx, ax                  ; all four)
    mov [bx + WC_MIN], cx
    mov [bx + WC_MAX], dx
    mov al, [si]                ; the rows: the old tail to the new head,
    mov ah, 0                   ; L + v of them from -(L - 1) - v
    add al, [sv_rn_v]
    mov [bx + WC_ROWS], al
    dec ax
    neg ax
    mov [bx + WC_Y0], ax
    inc si
    add bx, WC_SZ
    cmp si, sv_rn_wl + 3
    jb .c
    ret

; -----------------------------------------------------------------------------
; sv_rn_drop - drop SI, one frame
; clobbers: everything but SI and the segment registers
; -----------------------------------------------------------------------------
sv_rn_drop:
    mov al, [si + DR_ST]
    or al, al
    jns .live
    dec ax                      ; waiting
    mov [si + DR_ST], al
    test al, ~SV_RNWAIT & 0FFh
    jnz .ret
    call sv_rn_born
    cmp byte [sv_mode], SV_RAIN      ; RAIN draws a newborn on its next frame;
    je .ret                     ; the wind draws it on this one
    cmp byte [si + DR_ST], 0
    je sv_rn_wdrop.draw
.ret:
    ret
.live:
    cmp byte [sv_mode], SV_RAIN
    jne sv_rn_wdrop
    or al, al
    jnz sv_rn_spl

    ; --- RAIN, FALLING: NOTHING IS COMPOSED. A straight streak in a lane of
    ; its own is, as a band, v rows of nothing over L rows of its one bit -
    ; the old streak's top v rows going out and the new one coming in - and
    ; that is the SAME BYTES EVERY FRAME. So the band is a pointer into a
    ; column built at init, and a frame is a compare, two stores and an
    ; arrival. (The first draft composed it: most of a millisecond a drop of
    ; the 8088's, as much as the blit itself)
    mov al, [si + DR_V]
    mov ah, 0
    mov bx, ax                  ; BX = v
    mov cx, [si + DR_Y]         ; CX = where the head was
    add ax, cx
    cmp ax, [si + DR_GY]
    jge .land
    mov [si + DR_Y], ax
    or ax, ax
    js .ret                     ; the head still above the glass: nothing yet
    mov dl, [si + DR_L]
    mov dh, 0
    sub ax, dx
    inc ax                      ; AX = the new tail's row...
    sub ax, bx                  ; ...and the band starts v rows above it
    add dx, bx                  ; DX = L + v rows
    mov di, [si + DR_SRC]
    sub di, bx                  ; ...from v bytes before the streak's bits
    jmp short sv_rn_put1

.land:
    ; --- LANDED. The last streak comes off - the zero band, a byte by L
    ; rows, wherever it was on the glass - and the splash goes down on its
    ; ground row. Two arrivals, once a drop's life: the splash is three bytes
    ; wide and the streak's column above it is not, and one band over both
    ; would have to be composed
    mov ax, [si + DR_GY]
    mov [si + DR_Y], ax
    mov byte [si + DR_ST], 1
    or cx, cx
    js sv_rn_spl                ; it never reached the glass
    mov dl, [si + DR_L]
    mov dh, 0
    sub cx, dx
    inc cx
    xchg ax, cx                 ; AX = the old tail's row
    mov di, sv_rn_zero
    call sv_rn_put1
    ; ...and falls into the splash's first frame

; -----------------------------------------------------------------------------
; sv_rn_spl - rain drop SI's splash: frame DR_ST - 1, or the erase after the
; last. Every one is a band built at init: three bytes by six rows, from the
; lane before the drop's, at the bit its x is on
; -----------------------------------------------------------------------------
sv_rn_spl:
    mov al, [si + DR_ST]
    inc byte [si + DR_ST]
    mov di, sv_rn_zero
    cmp al, SV_RNSPN
    ja .put                     ; past the last frame: the erase...
    dec ax
    mov ah, SV_RNSPB * 8
    mul ah
    add ax, [si + DR_SPB]
    xchg ax, di
.put:
    mov ax, [si + DR_GY]
    sub ax, SV_RNSPH - 2
    mov dx, SV_RNSPH
    mov bx, [si + DR_OX]
    sub bx, 8
    mov bp, 3
    call sv_rn_put
    cmp byte [si + DR_ST], SV_RNSPN + 1 ; ...and after the erase the drop is
    jbe .r                      ; over: its lane goes back, and it waits a
                                ; moment to be born again
    mov bl, [si + DR_X + 1]     ; (the lane is X's high byte: sv_rn_born)
    mov bh, 0
    mov byte [bx + sv_rn_occ + 1], 0
    jmp sv_rn_wait
.r:
    ret

; --- sv_rn_put1 - a ONE-byte band of drop SI: DI -> it, AX = y, DX = rows,
; at the drop's lane. sv_rn_put - any band: DI -> it, AX = y, DX = rows,
; BX = x, BP = bytes a row. Both put it down in the drop's colour, keep SI
; and DX, and clobber AX, BX, CX and BP
sv_rn_put1:
    mov bx, [si + DR_OX]
    mov bp, 1
sv_rn_put:
    mov cl, [si + DR_INK]
    mov [sv_bink], cl
    push si
    mov si, di
    xchg ax, bx                 ; AX = x, BX = y
    call sv_bnd_putb            ; (ES:SI: ES is ours, sv_do_frame)
    pop si
sv_rn_wret:                     ; (sv_rn_wdrop's early way out, in reach)
    ret
sv_rn_wgone:                    ; ...and its other one: the drop is over
    jmp sv_rn_wait

; -----------------------------------------------------------------------------
; sv_rn_wdrop - wind drop SI, one frame: move it, then its band
;
; The box comes off the depth's row of sv_rn_wc (sv_rn_wcalc), so a drop's
; own work is the box's corner, a cleared band, its streak's L rows and the
; arrival. A drop whose box is wholly past the bottom or well past a side is
; over - and since the box holds last frame's streak as well as this one's,
; nothing of it is left on the glass when that happens.
; -----------------------------------------------------------------------------
sv_rn_wdrop:
    mov al, [si + DR_V]
    mov ah, 0
    add [si + DR_Y], ax
    mov ax, [sv_rn_dx]
    add [si + DR_X], ax
.draw:
    mov bl, [si + DR_C]
    mov bh, 0
    add bx, sv_rn_wc
    mov ax, [si + DR_Y]
    add ax, [bx + WC_Y0]
    cmp ax, [sv_h]
    jge sv_rn_wgone                   ; wholly past the bottom
    mov [sv_rn_by], ax
    mov cl, 5
    mov dx, [si + DR_X]
    add dx, [bx + WC_MIN]
    shr dx, cl
    sub dx, SV_WNB + 2          ; DX = the box's left px
    mov ax, [si + DR_X]
    add ax, [bx + WC_MAX]
    shr ax, cl
    sub ax, SV_WNB - 2          ; AX = its right
    cmp ax, -64
    jl sv_rn_wgone                    ; well past a side
    mov di, [sv_w]
    lea bp, [di + 64]
    cmp dx, bp
    jge sv_rn_wgone
    or ax, ax                   ; ...on the glass at all?
    js sv_rn_wret
    cmp dx, di
    jge sv_rn_wret
    cmp word [si + DR_Y], 0     ; (the head is the band's last row)
    jl sv_rn_wret
    and dx, 0FFF8h              ; the box's left down to a byte
    mov [sv_rn_bx], dx
    sub ax, dx
    mov cl, 3
    shr ax, cl
    inc ax
    mov bp, ax                  ; BP = bytes a row, the stride (AH is 0:
                                ; at most SV_RNBW)
    mul byte [bx + WC_ROWS]     ; the band's bytes...
    xchg ax, cx                 ; ...cleared
    mov di, sv_rn_bnd
    xor ax, ax
    cld
    shr cx, 1
    rep stosw
    adc cx, cx
    rep stosb

    mov ax, bp                  ; --- THE STREAK
    mul byte [sv_rn_v]
    add ax, sv_rn_bnd
    xchg ax, di                 ; DI = its tail's row: v rows into the band,
    mov ax, [si + DR_X]         ; which starts at the OLD tail
    ; The x rides as a bit mask and a fraction: a row is an OR and an add, a
    ; slanted step a rotate - `ror` carries out exactly when the bit leaves
    ; the byte (01h -> 80h), which `adc` turns into the next byte, and `rol`
    ; / `sbb` the other way. |s| < 32, so a row moves at most one pixel and
    ; one test is enough
    sub ax, [bx + WC_T]         ; the tail
    mov dl, al
    and dl, 31                  ; DL = the fraction
    mov cl, 5
    shr ax, cl
    sub ax, SV_WNB
    sub ax, [sv_rn_bx]          ; AX = the column inside the band
    mov cl, al
    and cl, 7
    shr ax, 1
    shr ax, 1
    shr ax, 1
    add di, ax
    mov al, 80h
    shr al, cl                  ; AL = the bit
    mov dh, [sv_rn_s]
    mov cl, [si + DR_L]
    mov ch, 0
.row:
    or [di], al
    add di, bp
    add dl, dh
    js .left
    cmp dl, 32
    jb .next
    sub dl, 32
    ror al, 1
    adc di, 0
    loop .row
    jmp short .put
.left:
    add dl, 32
    rol al, 1
    sbb di, 0
.next:
    loop .row

.put:
    mov di, sv_rn_bnd           ; ...and down the band goes: BX is still the
    mov ax, [sv_rn_by]          ; depth's row of sv_rn_wc and BP the stride
    mov dl, [bx + WC_ROWS]
    mov dh, 0
    mov bx, [sv_rn_bx]
    jmp sv_rn_put

; --- the depths: v, L, ink, ground row (lowest, and its spread), in 256ths
; of the screen's height. Far drops are short, slow and land high; near ones
; long, fast and low - which is all the perspective the picture has.
sv_rn_dep:
    db  6,  9, SV_DIM,  128, 72 ; rain: far, lands 50%..78% of the way down
    db  9, 14, SV_MAIN, 166, 64 ; ...middle, 65%..90%
    db 13, 21, SV_HOT,  204, 50 ; ...near, 80%..99% - low enough that the
                                ; streaks cross the whole screen (rule 1):
                                ; at 37%..97% VGA's lower third sat empty
    db SV_WNKV, 14, SV_DIM,  0, 1   ; the wind: one speed for every depth
    db SV_WNKV, 21, SV_MAIN, 0, 1   ; (rigid motion), so only the length
    db SV_WNKV, SV_WNKL, SV_HOT, 0, 1 ; and the ink say near or far. LONG:
                                    ; a row is ~17us of an arrival's ~1ms
                                    ; (MartyPC, CGA), so length is the
                                    ; cheap way to fill the sky
SV_WNKV     equ 10              ; the wind's speed, in 256ths of h a frame
SV_WNSMAX   equ 24              ; the steepest slope, 1/32 px a row: 3 in 4
SV_WNKL     equ 28              ; the near drops' length
%if (SV_RNHMAX * (SV_WNKL + SV_WNKV) / 256 * SV_WNSMAX / 32 + 4 + 7 + 7) / 8 > SV_RNBW
 %error "svrain.inc: a VGA wind drop is wider than its band"
%endif
%if SV_RNHMAX * (SV_WNKL + SV_WNKV) / 256 > SV_RNBH || SV_RNHMAX * 21 / 256 > SV_RNLMAX || SV_RNHMAX * 13 / 256 > SV_RNVMAX
 %error "svrain.inc: a VGA drop does not fit its band"
%endif

; --- how many drops on a 200-line screen - the 8088's count and every faster
; CPU's, rain then wind - and fewer on a taller one, where every band has
; more rows (sv_rn_init). The wind's band is wider, taller and composed, so
; it gets fewer: ~1.95ms a drop on CGA to rain's 1.2
sv_rn_cnt:  db 30, 40, 19, 36
; ...and the cut's K, a mode. Measured, not modelled (MartyPC, XT 4.77): a
; rain drop costs 1.2ms on CGA, 1.3 on a Hercules and 1.45 on VGA, so K = 800
; keeps 7/8 of them on a Hercules and 4/5 on VGA; a wind drop 1.95, 2.5 and
; 3.2 - and 4 in a steep gust, whose bands are wide - so K = 100 keeps 2/3
; and 1/2
sv_rn_ck:   dw 800, 100
%if 40 > SV_RNMAX
 %error "svrain.inc: sv_rn_cnt asks for more drops than SV_RNMAX records"
%endif

; --- the splash, 16 x 6 a frame: a crown of droplets and a ripple that
; widens and breaks up. Every row is symmetric, so only its LEFT eight pixels
; ship, leftmost in bit 7, and sv_rn_init mirrors the right ones (driver size
; pass 3). The rows were 00000h, 00240h, 00420h, 00000h, 003C0h, 00000h /
; 00420h, 00810h, 00000h, 007E0h, 00810h, 007E0h / 00000h, 02004h, 00000h,
; 01FF8h, 02004h, 01FF8h / 00000h, 00000h, 00000h, 0700Eh, 08001h, 0700Eh
sv_rn_spr:
    db 000h, 002h, 004h, 000h, 003h, 000h
    db 004h, 008h, 000h, 007h, 008h, 007h
    db 000h, 020h, 000h, 01Fh, 020h, 01Fh
    db 000h, 000h, 000h, 070h, 080h, 070h

; The mode's state, emitted into saver.asm's mode union. sv_rn_init writes
; every global and every buffer the picture reads, and sv_rn_born every field
; of a record a frame reads, before the first frame.
%macro SV_RAIN_STATE 0
sv_rn_n:    resb 1              ; drops in this session
sv_rn_v:    resb 1              ; the wind's one speed
sv_rn_tgt:  resb 1              ; ...the slope it is walking toward
sv_rn_gc:   resb 1              ; ...frames to the next gust
sv_rn_wl:   resb 3              ; ...each depth's streak length
sv_rn_wsep: resw 1              ; how far apart two births must be, 1/32 px
sv_rn_hsep: resw 1              ; ...and in rows
sv_rn_bx:   resw 1              ; the band's corner
sv_rn_by:   resw 1
sv_rn_wc:   resb 3 * WC_SZ      ; each depth's band box (sv_rn_wcalc)
; --- FROM HERE TO THE END sv_rn_init ZEROES, in one rep stosb (SV_RN_Z0)
sv_rn_s:    resb 1              ; the wind's slope, 1/32 px a row, signed
sv_rn_dx:   resw 1              ; the wind's step across a frame, 1/32 px
sv_rn_odd:  resb 1              ; ...the walk's every-other-frame
sv_rn_occ:  resb SV_RNLN        ; lane l's drop is at [sv_rn_occ + l + 1]
sv_rn_tab:  resb SV_RNMAX * DR_SZ
; ...and ONE buffer two ways, since a session runs one picture: rain's static
; bands, or the wind's composed one
sv_rn_col:  resb 8 * SV_RNCOLSZ ; rain: the falling bands, one a bit
sv_rn_spb:  resb SV_RNSPN * 8 * SV_RNSPB ; ...the splash, a frame by a bit
sv_rn_zero: resb SV_RNLMAX      ; ...and nothing, for the erases
sv_rn_bnd   equ sv_rn_col       ; the wind: its band
%if SV_RNBW * SV_RNBH > 8 * SV_RNCOLSZ + SV_RNSPN * 8 * SV_RNSPB + SV_RNLMAX
 %error "svrain.inc: the wind's band outgrows the buffer it shares"
%endif
SV_RN_Z0    equ sv_rn_s
SV_RN_ZN    equ sv_rn_zero + SV_RNLMAX - sv_rn_s
%endmacro
