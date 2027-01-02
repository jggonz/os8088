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
%include "parlor/ckfile.inc"
%endif
%ifdef PARLOR_STAR
%include "parlor/shfile.inc"
%endif
%ifdef PARLOR_REEF
%include "parlor/rffile.inc"
%endif
    CC_IMAGE_END
