/* XMASTREE - Christmas Tree Decorator (SPEC.md 140, docs/XMASTREE-SPEC.md).
 * The ONE translation unit (SPEC.md 73: nasm -f bin has no linker). The
 * include order is the module map: OS-free modules first, so a host harness
 * can include them with XT_HOST defined; the OS-facing shell last.
 * Lead-owned. */
#include "os88.h"
#include "gk.h"
#include "xt_audio.h"
#include "xt.h"
#include "xt_art.h"
#include "xt_scene.c"
#include "xt_undo.c"
#include "xt_codec.c"
#include "xt_files.c"
/* the hand-off to and from XMASCGA.O88 (SPEC 14.5): once a launch or a menu
 * item, so overlay code here (XMASCGA keeps it resident) */
#define xt_swap_give ovl_xt_swap_give
#define xt_swap_take ovl_xt_swap_take
#define xt_swap_arg ovl_xt_swap_arg
#define xt_sw_read ovl_xt_sw_read
#include "xt_cgaswap.c"
#include "xt_layout.c"
#ifndef XT_HOST
#include "xt_pack.c"
#include "xt_render.c"
#include "xt_fx.c"
#include "xt_audio.c"
#include "xt_ui.c"
#include "xt_platform.c"
#endif
