; =============================================================================
; os8088 - apps/flipper/fflook.inc - PROTOTYPES of the tables' page (ffshell.asm
; FFW_LOOK; make FFLOOK=n). One look's three layouts and what is drawn under
; their fields. Nothing here is in the shipped build (FFLOOK= is 0).
;   1  lined up: one grid, a frame round each thing, the read-out the column's width
;   2  a backbox: black, the read-out trimmed in yellow between two speakers
;   3  cards: white cards and their shadows on a dotted apron
; =============================================================================
%macro FLD 5                    ; an op (ffw_deco's), and its rect
    db %1
    dw %2, %3, %4, %5
%endmacro
%macro FLT 4                    ; a string in a pair of colours, at x, y
    db %1
    dw %2, %3, %4
%endmacro
FL_BLACK    equ 1
FL_WHITE    equ 2
FL_PAT      equ 3
FL_FRAME    equ 5
FL_YFRAME   equ 6
FL_TBW      equ 7               ; black on white, white on black, yellow on black
FL_TWB      equ 8
FL_TYB      equ 9

%if FFW_LOOK == 1
ffw_ltall:
    dw FFSH_HT, 54, 6, 5, 0201h,  62, 208, 144, 168,  0, 76, 12,  148, 4, 3
    dw 234, 20, 262,  66, 16, 188, 8,  54, 108, 168,  168, 236, ffl_t
ffw_lmid:
    dw FFSH_HM, 36, 4, 3, 0101h,  42, 156, 160, 184,  0, 54, 10,  111, 3, 2
    dw 174, 16, 195,  42, 13, 150, 7,  52, 104, 184,  184, 174, ffl_m
ffw_lshort:
    dw FFSH_HS, 18, 2, 2, 0100h,  20, 96, 192, 216,  0, 22, 9,  69, 2, 2
    dw 110, 13, 125,  20, 13, 0, 6,  48, 96, 216,  8, 118, ffl_s
ffl_t:
    FLD FL_FRAME, 6, 60, 153, 271
    FLD FL_FRAME, 166, 60, 601, 138
    FLT FL_TBW, 176, 63, ffw_s_cap
    FLT FL_TBW, 512, 63, ffl_best
    FLD FL_BLACK, 167, 72, 600, 72
    FLD FL_FRAME, 166, 146, 601, 225
    db 0
ffl_m:
    FLD FL_FRAME, 6, 40, 169, 195
    FLD FL_FRAME, 182, 40, 601, 105
    FLT FL_TBW, 192, 42, ffw_s_cap
    FLT FL_TBW, 512, 42, ffl_best
    FLD FL_BLACK, 183, 50, 600, 50
    FLD FL_FRAME, 182, 109, 601, 169
    db 0
ffl_s:
    FLD FL_FRAME, 7, 19, 200, 116
    FLD FL_FRAME, 214, 19, 601, 67
    db 0
%elif FFW_LOOK == 2
ffw_ltall:
    dw FFSH_HT, 54, 6, 5, 0201h,  62, 208, 144, 168,  0, 78, 12,  148, 4, 3
    dw 237, 20, 264,  66, 16, 188, 8,  54, 80, 224,  168, 238, ffl_t
ffw_lmid:
    dw FFSH_HM, 36, 4, 3, 0101h,  42, 156, 160, 184,  0, 55, 10,  111, 3, 2
    dw 176, 16, 196,  42, 13, 150, 7,  52, 80, 232,  184, 176, ffl_m
ffw_lshort:
    dw FFSH_HS, 18, 2, 2, 0100h,  20, 96, 192, 216,  0, 21, 9,  69, 2, 2
    dw 111, 12, 125,  20, 13, 0, 6,  48, 96, 216,  8, 118, ffl_s
ffl_t:
    FLD FL_BLACK, 0, 54, 607, 230
    FLD FL_BLACK, 0, 231, 159, FFSH_HT - 1
    FLD FL_YFRAME, 6, 60, 153, 271
    FLT FL_TYB, 176, 62, ffw_s_cap
    FLT FL_TYB, 512, 62, ffl_best
    FLD FL_YFRAME, 168, 72, 599, 73
    FLD FL_YFRAME, 221, 145, 546, 226
    db 0
ffl_m:
    FLD FL_BLACK, 0, 36, 607, 171
    FLD FL_BLACK, 0, 172, 175, FFSH_HM - 1
    FLD FL_YFRAME, 6, 40, 169, 195
    FLT FL_TYB, 192, 41, ffw_s_cap
    FLT FL_TYB, 512, 41, ffl_best
    FLD FL_YFRAME, 184, 50, 599, 51
    FLD FL_YFRAME, 230, 109, 553, 169
    db 0
ffl_s:
    FLD FL_BLACK, 0, 18, 607, 109
    FLD FL_BLACK, 0, 110, 207, FFSH_HS - 1
    FLD FL_YFRAME, 7, 19, 200, 116
    FLD FL_YFRAME, 214, 67, 601, 108
    db 0
%elif FFW_LOOK == 3
ffw_ltall:
    dw FFSH_HT, 54, 6, 5, 0201h,  62, 208, 144, 176,  0, 81, 11,  148, 4, 3
    dw 234, 20, 263,  66, 16, 188, 8,  52, 104, 176,  168, 236, ffl_t
ffw_lmid:
    dw FFSH_HM, 36, 4, 3, 0101h,  42, 156, 160, 192,  0, 57, 9,  111, 3, 2
    dw 173, 16, 194,  42, 13, 150, 7,  50, 100, 192,  184, 173, ffl_m
ffw_lshort:
    dw FFSH_HS, 18, 2, 2, 0100h,  20, 96, 192, 216,  0, 22, 9,  69, 2, 2
    dw 110, 12, 125,  20, 13, 0, 6,  48, 96, 216,  8, 118, ffl_s
ffl_t:
    FLD FL_PAT, 0, 54, 607, FFSH_HT - 1
    FLD FL_BLACK, 10, 64, 157, 275
    FLD FL_WHITE, 6, 60, 153, 271
    FLD FL_FRAME, 6, 60, 153, 271
    FLD FL_BLACK, 170, 64, 605, 142
    FLD FL_WHITE, 166, 60, 601, 138
    FLD FL_FRAME, 166, 60, 601, 138
    FLD FL_FRAME, 168, 62, 599, 136
    FLT FL_TBW, 184, 66, ffw_s_cap
    FLT FL_TBW, 504, 66, ffl_best
    FLD FL_BLACK, 176, 76, 591, 76
    FLD FL_BLACK, 166, 145, 601, 226
    FLD FL_YFRAME, 168, 147, 599, 224
    FLD FL_WHITE, 166, 259, 601, 274
    FLD FL_FRAME, 166, 259, 601, 274
    db 0
ffl_m:
    FLD FL_PAT, 0, 36, 607, FFSH_HM - 1
    FLD FL_BLACK, 9, 42, 172, 197
    FLD FL_WHITE, 6, 40, 169, 195
    FLD FL_FRAME, 6, 40, 169, 195
    FLD FL_BLACK, 185, 42, 604, 106
    FLD FL_WHITE, 182, 40, 601, 104
    FLD FL_FRAME, 182, 40, 601, 104
    FLT FL_TBW, 200, 43, ffw_s_cap
    FLT FL_TBW, 504, 43, ffl_best
    FLD FL_BLACK, 192, 53, 591, 53
    FLD FL_BLACK, 182, 108, 601, 170
    FLD FL_YFRAME, 185, 110, 598, 168
    FLD FL_WHITE, 182, 191, 601, 203
    FLD FL_FRAME, 182, 191, 601, 203
    db 0
ffl_s:
    FLD FL_PAT, 0, 18, 607, FFSH_HS - 1
    FLD FL_BLACK, 9, 20, 202, 117
    FLD FL_FRAME, 7, 19, 200, 116
    FLD FL_WHITE, 214, 19, 601, 67
    FLD FL_FRAME, 214, 19, 601, 67
    FLD FL_WHITE, 214, 123, 601, 133
    FLD FL_FRAME, 214, 123, 601, 133
    db 0
%else
 %error "FFW_LOOK is 0 to 3"
%endif
ffl_best:   db 'Best score', 0
