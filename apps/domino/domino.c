/* Cuban Dominoes for os8088 (SPEC.md 153). One translation unit (73.1): the
 * rules and the cable know nothing of the system and are what hosttest/ runs. */
#include "os88.h"
#include "dm.h"
int op_quiet;                   /* OP_HUSH's word: set, a fetch is silent */
#include "dm_rules.c"
#include "dm_link.c"
#include "dm_ui.c"
#include "dm_win.c"
