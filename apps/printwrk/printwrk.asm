; PrintWorks XT - native C package shim (SPEC.md 73, docs/PRINTWORKS-SPEC.md).
; Declares package metadata, callbacks, embedded parts (overlay + art/font banks),
; and includes shared os8088 libraries (draw.inc, gk.inc, os88ui.inc, os88img.inc)
; plus focused PrintWorks XT assembly helpers.
%define OS88UI_ARM
%define OS88UI_ALERT
%define OS88UI_ABOUT
%define OS88UI_NOGEST
%define CC_PKG_NAME 'PRINTWRK'
%define CC_ICON "printwrk/icon.inc"
%define CC_ASSOC "printwrk/assoc.inc"
%define CC_DOCGLYPH "printwrk/glyph.inc"
%define CC_STACK_CLASS OS88_HIGH | OS88_HIGHMEM
%define CC_HAS_ONKEY
%define CC_HAS_ONCLICK
%define CC_HAS_ONMOUSEUP
%define CC_HAS_ONRESIZE
%define CC_HAS_MENUS
%define CC_HAS_ABOUT
%define CC_HAS_FDLG
%define CC_HAS_ONCLOSE
%define CC_HAS_ONTIMER
%define CC_HAS_ONWAKE
%define CC_HAS_ONWHEEL
%define CC_HAS_ONMOVE
%define CC_HAS_PARTS
%define CC_ONMOVE_PARTS
%define CC_HAS_OVL
%define CC_OVL_PART
%assign CC_PARTS_AFTER_OVL 5
%include "cc/crt0.asm"
; Eager parts first, then eager overlay, then 5 lazy LZ4 asset parts:
;   0 PWCORE.BIN   - UI fonts, 18 tool icons, 16 borders, indexed UI strings
;   1 PRINTWRK.OVL - cold code (chooser, templates, PWX/SVG/vector, dialogs, print)
;   2 PWFONT.BIN   - 16 Small/Med hinted optical fonts (~18 KB, fits 256 KB XT!)
;   3 PWVEC.BIN    - 64 clipart items as resolution-independent PWV1 vectors (4.4 KB!)
;   4 PWTHUMB.BIN  - 64 color + 64 mono 24x20 thumbnails (bx_setart2)
;   5 PWCHOOS.BIN  - 9 high-res project chooser cards (112x62 VGA, 84x44 EGA/Herc)
;   6 PWFONTHD.BIN - 8 Large 24..34px EPX-smoothed HD display headline strikes
    CC_PARTS_BEGIN 7
      OS88_PART OP_ASSET, OP_COMP              ; 0 PWCORE.BIN
      CC_OVL_ROW                               ; 1 PRINTWRK.OVL
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP    ; 2 PWFONT.BIN
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP    ; 3 PWVEC.BIN
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP    ; 4 PWTHUMB.BIN
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP    ; 5 PWCHOOS.BIN
      OS88_PART OP_ASSET, OP_LAZY | OP_COMP    ; 6 PWFONTHD.BIN
    CC_PARTS_END
%define OS88IMG_CONSTS_ONLY
%include "os88img.inc"
%undef  OS88IMG_CONSTS_ONLY
%include "printwrk.gen.asm"
%include "os88ui.inc"
%define BX_CORE_ONLY
%define BX_ART2
%define BX_TXID 96
%include "breadxt/draw.inc"
%include "cc/gk.inc"
%include "printwrk/pw_native.inc"
%include "printwrk/pw_lpt.inc"
%include "printwrk/pw_draw.inc"
%include "os88img.inc"
CC_IMAGE_END
