; =============================================================================
; os8088 - apps/regulus/rrstncd.inc - THE STATION CORE's OWN TABLES AND WORDS
; (REGULUS-SPEC 19.13.3): the roles' colours, the hull's patterns, CGA's
; expansion tables, the two screen forms' layouts, the words the core puts -
; THE FRONT's first part (rrstcf.inc), at one offset in STN, TLK and the core.
; =============================================================================
st_col1:    db ST_PAPER0, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh, 0FFh
st_col2:    db ST_PAPER0, 1, 3, 1, 1, 2, 2, 3, 2, 1
st_col4:    db ST_PAPER0, 13, 15, 5, 13, 8, 10, 9, 8, 2
%if ST_PAPER0 != 0
 %error "rrstn: st_hrow and st_hset take the paper's colour as 0"
%endif
st_hpat:    db 0AAh, 0, 0AAh, 055h, 0FFh, 0FFh  ; the hull's rows: 1bpp's 25%
                                ; dots, CGA's checker, mode 0Dh's flat navy
%define ST_E4(n) ((((n) >> 3) & 1) * 0C0h + (((n) >> 2) & 1) * 30h + (((n) >> 1) & 1) * 0Ch + ((n) & 1) * 3)
st_e16l:                        ; CGA: a byte's 8 pixels -> two card bytes'
%assign st_v 0                  ; masks (2 bits a pixel): the first byte by
%rep 256                        ; the byte's value (BH 0), and the second
    db ST_E4(st_v >> 4)         ; (st_e16h) - two byte tables, so that BX is
 %assign st_v st_v + 1          ; the value with no shift
%endrep
st_e16h:
%assign st_v 0
%rep 256
    db ST_E4(st_v & 15)
 %assign st_v st_v + 1
%endrep
st_lylo:    dw 8, 14, 64, 192, 115, 68, 11, 185, 104, 118, 24, 32, STN_MSGX0, STN_MSGY0, 2, STNC_OUT0
            dw 1, 9, 11, 116, 9, 108, 1, 128, st_bklo
st_lyh:     dw 14, 24, 112, 336, 190, 120, 24, 320, 160, 196, 42, 56, STN_MSGX1, STN_MSGY1, 4, STNC_OUT1
            dw 2, 11, 14, 192, 11, 182, 1, 208, st_bkh
st_bklo:    dw 0, 256, 0, 1,  0, 256, 10, 1,  0, 64, 123, 5,  64, 256, 115, 1
            dw 64, 256, 117, 1,  64, 256, 126, 2,  64, 66, 11, 104,  67, 72, 11, 104, 0FFFFh
st_bkh:     dw 0, 448, 0, 2,  0, 448, 10, 1,  0, 448, 12, 2,  0, 112, 206, 2
            dw 112, 448, 190, 2,  112, 448, 193, 3,  112, 448, 204, 4
            dw 112, 114, 14, 176,  115, 120, 14, 176, 0FFFFh
st_gsq:     db 0, 1, 4, 9
st_ulamp:                       ; a utility kind's lamp, its cooldown 0
    db 0, RRUL_MNT, RRUL_JAM, RRUL_BRN, 0, RRUL_THS, 0, 0, RRUL_RPV
    times 7 db 0
st_s_cr:    db 'CR', 0
st_s_stn:   db ' STATION', 0
st_s_tnk:   db ' TANKER', 0, 0    ; (F2: the tanker's, 9 bytes as above)
st_s_yards: db 'YARDS'          ; (19.18.12: the word, rrship.YARD_WORD)
st_s_recy:  db ' RECYCLER', 0  ; (YARDS runs on into it: keep them together)
st_s_mslalt: db 'MISSILES GO ON THE ALT', 0
st_s_toobig: db 'TOO BIG FOR THIS MOUNT', 0
st_s_gauge: db 'ONE GAUGE WEAPON ONLY', 0
st_s_large: db 'LARGE HULLS ONLY', 0

st_pnames:  db FS_PNAMES        ; rrship CLASS_NAMES (rrsim's generated table,
                                ; SHL's sh_pnames'), 7 a class
st_pnames_end:                  ; (held to STN_NCLASS after rrstn.inc: ST_PNCHK)

; ST_PNCHK - after rrstn.inc, in each module: the names' table the classes'
