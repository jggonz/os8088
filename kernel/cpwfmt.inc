; kernel/cpwfmt.inc - CPWIDE.DAT's layout (SPEC.md 135.6, 135.7).
;
; Shared by the wide Control Panel (kernel/cpw*.inc, assembled into
; CPWIDE.DRV) and checked by tools/cpwdat.py, which builds the assets from
; kernel/cpwart/*.png and drivers/catalog.toml - build/cpwdat.bin, which
; cpwide.inc assembles into the module's image - and refuses to write them if
; they disagree with these numbers. Constants only: no code, no data, no
; section.

; ---- no header ---------------------------------------------------------------
; The file has none (kern_mega size pass 3): the module is assembled WITH it,
; so every offset below is a constant of this file, and the one count the
; code read from the old 16-byte header - the catalog's - became an empty
; FILE after the last record. It starts with the icons' keys.

; ---- icons ------------------------------------------------------------------
; 4bpp packed, high nibble leftmost (SPEC.md 5.4), and NO MASK: each icon has
; a KEY, a colour none of its opaque pixels uses (every icon leaves several
; unused), and every nibble is stored XORed with it - so a transparent pixel
; is a 0 nibble and an opaque one is never 0. The drawer substitutes the
; ground for a 0 nibble and XORs the key back out (cpw_icond). The keys are a
; byte an icon at CWD_OFFKEY, the 16x16 slots' then the 32x32s'. (Size pass:
; the masks were 2,688 bytes of the image and about 1KB packed; the keys are
; 42 bytes, and a pixel costs the drawer no more than a mask bit did.)
CWD_I16_PIX  equ 128           ; 16 rows x 8 bytes
CWD_I16_STR  equ 8             ; stride
CWD_I16_SZ   equ CWD_I16_PIX   ; an icon is its pixels
CWD_I32_PIX  equ 512           ; 32 rows x 16 bytes
CWD_I32_STR  equ 16
CWD_I32_SZ   equ CWD_I32_PIX

; 16x16 SLOTS of the 16x16 block. The sheet (kernel/cpwart/cp-icons-16.png,
; row-major, at most 16 across; the joystick and the Wallpaper fill the third
; row's first two cells, the rest of it is the key) has CWD_S16_N cells, and
; six of its category cells are pixel for pixel a page icon - Display, Sound, Storage, Input, Memory and System are
; the Display, Sound, Hard disk, Mouse, Memory and gear pages' own - so the
; block stores each DISTINCT cell once, in sheet order (driver size pass 2,
; -960 bytes): those six names are the first cell's slot, and the cells after
; them move up. The `; cell N` after each name is its cell on the sheet, and
; tools/cpwdat.py refuses a file where a name's slot does not hold that cell -
; so a sheet edited into a new duplicate, or out of one, is a build error.
; The CWD_S16_SKN cells from CWD_S16_SKIP are the sheet's and no slot's
CWD_S16_N    equ 34            ; cells on the sheet
CWI16_SCHED  equ 0             ; cell 0
CWI16_TIME   equ 1             ; cell 1
CWI16_KEYB   equ 2             ; cell 2
CWI16_FLOPPY equ 3             ; cell 3
CWI16_DRV    equ 4             ; cell 4
CWI16_DISP   equ 5             ; cell 5
CWI16_SOUND  equ 6             ; cell 6
CWI16_THEME  equ 7             ; cell 7
CWI16_DOCK   equ 8             ; cell 8
CWI16_HDD    equ 9             ; cell 9
CWI16_NET    equ 10            ; cell 10
CWI16_DEBUG  equ 11            ; cell 11
CWI16_GEAR   equ 12            ; cell 12
CWI16_MOUSE  equ 13            ; cell 13
CWI16_MEM    equ 14            ; cell 14
CWI16_PORTS  equ 15            ; cell 15
CWI16_C_DISP equ CWI16_DISP    ; cell 16 - the driver categories and the
CWI16_C_SND  equ CWI16_SOUND   ; cell 17   status marks
CWI16_C_STOR equ CWI16_HDD     ; cell 18
CWI16_C_CD   equ 16            ; cell 19
CWI16_C_RAMD equ 17            ; cell 20
CWI16_C_NET  equ 18            ; cell 21
CWI16_C_INP  equ CWI16_MOUSE   ; cell 22
CWI16_C_MEM  equ CWI16_MEM     ; cell 23
CWI16_C_SYS  equ CWI16_GEAR    ; cell 24
CWI16_C_SAVR equ 19            ; cell 25
CWI16_C_USB  equ 20            ; cell 26
CWI16_C_VM   equ 21            ; cell 27
CWI16_C_UNK  equ 22            ; cell 28
CWD_S16_SKIP equ 29            ; cells 29-31, the OK / Error / Warning marks,
CWD_S16_SKN  equ 3             ; are on the sheet and stored in NO slot:
                               ; nothing has drawn them since cpk_badge went
                               ; (the CPWIDE size pass, -480 bytes)
CWI16_JOY    equ 23            ; cell 32 - the joystick (row 2, col 0; SPEC.md 135.6)
CWI16_WALL   equ 24            ; cell 33 - the Wallpaper page (row 2, col 1; SPEC.md 136.7)
CWI16_N      equ 25            ; slots: the sheet's distinct stored cells

; 32x32 indices = cells of kernel/cpwart/cp-icons-32.png
CWI32_SCHED  equ 0
CWI32_TIME   equ 1
CWI32_KEYB   equ 2
CWI32_FLOPPY equ 3
CWI32_DRV    equ 4
CWI32_DISP   equ 5
CWI32_SOUND  equ 6
CWI32_THEME  equ 7
CWI32_DOCK   equ 8
CWI32_HDD    equ 9
CWI32_NET    equ 10
CWI32_GEAR   equ 11
CWI32_JOY    equ 12            ; the joystick (cell 12 of the single row)
CWI32_WALL   equ 13            ; the Wallpaper page's header (SPEC.md 136.7)
CWI32_N      equ 14

; ---- the blocks' offsets, fixed by the counts --------------------------------
; The code is assembled WITH the assets (SPEC.md 135.6), so it reads every
; block at these constants; tools/cpwdat.py refuses a file that disagrees
CWD_OFFKEY   equ 0             ; db [CWI16_N + CWI32_N] the icons' keys
CWD_OFF32    equ CWD_OFFKEY + CWI16_N + CWI32_N    ; the 32x32s FIRST: the
CWD_OFF16    equ CWD_OFF32 + CWI32_N * CWD_I32_SZ  ; module's file packs 107
CWD_OFFCAT   equ CWD_OFF16 + CWI16_N * CWD_I16_SZ  ; bytes smaller that way

; ---- the driver catalog (SPEC.md 135.7) -------------------------------------
; Fixed records, one per driver FILE, then a 0 byte where the next one's FILE
; would start, then the string block. A record's TEXT is the offset from the
; file's start of its three NUL-terminated strings: the long name (<= 25),
; description line 1 and line 2 (empty = none). kern_mega size pass 3: the
; 44-byte records, their 26-byte name field and two offset words became 16
; bytes and one word. The records stay FIXED so cpw_cat steps over one with
; one add.
CWD_CAT_SZ   equ 16
CWD_C_FILE   equ 0             ; db [12]  8.3 name, NUL-padded: the key
CWD_C_CAT    equ 12            ; db       CWC_*
CWD_C_ICON   equ 13            ; db       16x16 slot (CWI16_*)
CWD_C_TEXT   equ 14            ; dw       its strings, from the file's start
CWD_DESC_MAX equ 46            ; a description line, characters, NUL-terminated

CWC_UNK      equ 0
CWC_DISP     equ 1
CWC_SOUND    equ 2
CWC_STOR     equ 3
CWC_NET      equ 4
CWC_INPUT    equ 5
CWC_MEM      equ 6
CWC_SYS      equ 7
CWC_N        equ 8
