/* Target compile check for the scene lane: NOT a shipped package. One
 * translation unit of the four production modules plus stub hooks, through
 * the real chain (smlrcc -tiny -S, tools/cc8086.py gate, nasm under cpu 8086)
 * so every gate refusal and every size is the real one. See the lane report
 * for the commands. */
#include "os88.h"
#define XT_SCENE_OVL
#include "../xt_scene.h"

int xt_defrec(XTWord id, XTByte *dst) { os88_memset(dst, 0, 16); dst[0] = (XTByte)id; return id < 40; }
XTWord xt_hook_meta(XTWord kind, XTWord id, XTByte *dst, XTWord cap) { (void)kind; (void)id; (void)dst; return cap ? 0 : 1; }
int xt_hook_activate(XTWord room, XTWord tree) { (void)room; (void)tree; return 0; }
int xt_art_have(XTWord kind, XTWord id) { (void)kind; (void)id; return 0; }
/* xt_pack.c's xt_look without a bank: every item at its def's size */
unsigned xt_look_spr;
int xt_look_x, xt_look_y, xt_look_w, xt_look_h;
int xt_look(XTDef *d, int var, int surf, int x, int y)
{
    (void)surf;
    xt_look_spr = d->spr0 + (unsigned)(var * d->nframes);
    xt_look_x = x - d->px; xt_look_y = y - d->py; xt_look_w = d->w; xt_look_h = d->h;
    return 0;
}
void xt_dirty(XTInt x1, XTInt y1, XTInt x2, XTInt y2) { (void)x1; (void)y1; (void)x2; (void)y2; }
int xt_px_opaque(XTWord slot, XTInt x, XTInt y) { (void)slot; (void)x; (void)y; return 1; }
struct os88_place xt_home;
int xt_data_enter(void) { return 0; }
void xt_data_back(void) { }

#include "../xt_scene.c"
#include "../xt_undo.c"
#include "../xt_codec.c"
#include "../xt_files.c"

void *os88_main(void) { return 0; }
void os88_paint(void *win) { (void)win; }
