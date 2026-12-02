/* XMASCGA - Christmas Tree Decorator, the full-screen colour-CGA program
 * (SPEC.md 140, docs/XMASTREE-SPEC.md section 14). The ONE translation unit
 * (SPEC.md 73). The windowed app's OS-free scene, history and codec, its save
 * transport, pack reader and audio are included AS SOURCE (the WEAVE/LOOM
 * rule, CLAUDE.md): a scene saved by either program opens in the other, and
 * the rules are the same rules. XT_CGA4 asks xt_pack.c for its fifth pack and
 * depth 2. Colour-CGA lane. */
#include "os88.h"
#include "gk.h"
#include "../xmastree/xt_audio.h"
#include "../xmastree/xt.h"
#include "../xmastree/xt_art.h"
#define XT_CGA4
#define xt_look ovl_xt_look     /* qa1-12: an item's look, from the overlay (toppers ask) */
/* the one decoration bank is XTDEC4.BIN, laid out as XTDECM (every sprite,
 * one bank) at depth 2, and xt_depth_mono() answers 2: the pack reader's
 * mono arm opens it */
#undef XT_P_DECM
#define XT_P_DECM XC_P_DEC4
#include "xc.h"
#include "../xmastree/xt_scene.c"
#include "../xmastree/xt_undo.c"
#include "../xmastree/xt_codec.c"
#include "../xmastree/xt_files.c"
#include "../xmastree/xt_pack.c"
#include "../xmastree/xt_audio.c"
/* the hand-off is a menu command's path: its C goes to the overlay, as
 * XMASTREE.O88 does it (resident image + bss is within ~1 KB of the cap) */
#define xt_swap_give ovl_xt_swap_give
#define xt_swap_take ovl_xt_swap_take
#define xt_swap_arg ovl_xt_swap_arg
#define xt_sw_read ovl_xt_sw_read
#define xt_sw_why ovl_xt_sw_why
#include "../xmastree/xt_cgaswap.c"
#include "xc_load.c"
#include "xc_view.c"
#include "xc_ui.c"
#include "xc_main.c"
