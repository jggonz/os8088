; Six independent windows, same §73 runtime and private sprite table.
%define CC_HAS_ONKEY
%define CC_HAS_ONCLICK
%define CC_HAS_ONMOUSEUP
%define CC_HAS_ONTIMER
%define CC_STACK_CLASS OS88_HIGH | OS88_HIGHMEM
%include "cc/crt0.asm"
%include PARLOR_C
section .data
_parlor_title: db CC_PKG_NAME,0
%include PARLOR_ART
section .text
%include "parlor/paint.inc"
%ifdef PARLOR_LINK
%include "parlor/lexlink.inc"
%endif
%ifdef PARLOR_CHECKERS
%define SAVE_FILE 'CHECKERS.SAV'
%define SAVE_PROC _ck_transfer
%endif
%ifdef PARLOR_STAR
%define SAVE_FILE 'STARHOP.SAV'
%define SAVE_PROC _sh_transfer
%endif
%ifdef PARLOR_REEF
%define SAVE_FILE 'REEFLINE.SAV'
%define SAVE_PROC _rf_transfer
%endif
%ifdef PARLOR_HANGMAN
%define SAVE_FILE 'HANGMAN.SAV'
%define SAVE_PROC _hm_transfer
%include "parlor/hmtype.inc"
%endif
%ifdef SAVE_PROC
%include "parlor/save.inc"
%endif
    CC_IMAGE_END
