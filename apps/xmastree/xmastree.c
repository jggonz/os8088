/* XMASTREE - Christmas Tree Decorator (SPEC.md 140, docs/XMASTREE-SPEC.md).
 * The ONE translation unit (SPEC.md 73: nasm -f bin has no linker). The
 * include order is the module map: OS-free modules first, so a host harness
 * can include them with XT_HOST defined; the OS-facing shell last.
 * Lead-owned. */
#include "os88.h"
#include "gk.h"
#include "xt.h"
#include "xt_art.h"
#ifndef XT_HOST
#include "xt_stub.c"
#include "xt_platform.c"
#endif
