; Cuban Dominoes (SPEC.md 152): the shim around domino.c.
%define CC_PKG_NAME 'Cuban Dominoes'
%define CC_ICON "domino/icon.inc"
%define CC_STACK_CLASS OS88_HIGH | OS88_HIGHMEM
%define OS88UI_ARM
%define OS88UI_ABOUT
%define OS88UI_NOGEST
%define CC_HAS_ONKEY
%define CC_HAS_ONCLICK
%define CC_HAS_MENUS
%define CC_HAS_ABOUT
%define CC_HAS_ONWAKE
%define CC_HAS_ONTIMER
%define CC_HAS_ONCLOSE
%define CC_HAS_ONMOVE
%define CC_HAS_FSX
%define CC_HAS_PARTS
%define CC_ONMOVE_PARTS
%define OP_HUSH _op_quiet       ; a picture that does not fit is no toast

%include "cc/crt0.asm"
    CC_PARTS_BEGIN 11                           ; (DOMINO_PARTS' order)
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 0 the table: VGA
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 1 EGA
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 2 Hercules
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 3 CGA
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 4..6 the title: VGA
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 7..8 EGA
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 9 Hercules
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP     ; 10 CGA
    CC_PARTS_END
%include "domino.gen.asm"
%include "os88ui.inc"
%include "byteopoly/bp_cable.inc"               ; the cable, its bridge as it is
%include "domino/dm_file.inc"
%include "domino/dm_video.inc"
CC_IMAGE_END
