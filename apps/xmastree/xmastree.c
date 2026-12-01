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
#include "xt_layout.c"
#ifndef XT_HOST
#include "xt_pack.c"
#include "xt_render.c"
#include "xt_fx.c"
#include "xt_audio.c"
#include "xt_stub.c"
#include "xt_platform.c"
#endif
